#include "Fitness.h"
#undef ERROR
#include "common/log.hxx"
#include "common/process_arguments.hxx"
#include "examm/examm.hxx"
#include "rnn/generate_nn.hxx"
#include "time_series/time_series.hxx"
#include "weights/weight_rules.hxx"
#include "weights/weight_update.hxx"
#include <future>

namespace {
using Series=vector<vector<vector<double>>>;

using namespace student;
struct Scoring {
    vector<float> features=vector<float>(T*L*11);
    unique_ptr<fit::Meter> meter;
    const Series &x,&y,&truth;
    double stream;
    Scoring(const Series& in,const Series& out,const Series& force):x(in),y(out),truth(force){
        require(x.size()>=8&&y.size()==x.size(),"At least eight validation sequences");
        for(size_t i=0;i<x.size();++i)for(unsigned t=0;t<L;++t)for(int k=0;k<11;++k){
            require(x[i].size()==11 && x[i][k].size()==L && y[i].size()==2,"Contact rows must have 64 steps");
            if(i<T)features[(t*T+i)*11+k]=float(x[i][k][t]);
            if(k<3||k>=6)require(x[i][k][t]==x[i][k][0],"Changed contact material within a sequence");
        }
        meter=make_unique<fit::Meter>(features.data(),getenv("SIFT_GPU_TEMPLATE"));
        stream=streamGBs(*meter);
    }
    Terms score(RNN_Genome& genome){
        Contact model{fit::Network(genome)};
        auto& net=model.net;
        Batch predictions;
        double error=0,forces=0;
        for(size_t t=0;t<x.size();t++){
            net.reset();
            for(unsigned f=0;f<L;f++){
                double a[11];for(int k=0;k<11;k++)a[k]=x[t][k][f];
                auto raw=net.step(a),p=decodeForce(a,raw);
                if(t<T)predictions[f*T+t]={float(p.fn),float(p.ft)};
                double en=raw.fn-y[t][0][f],et=raw.ft-y[t][1][f];
                double ef=p.fn-truth[t][0][f],es=p.ft-truth[t][1][f];
                error+=en*en+et*et; forces+=ef*ef+es*es;
            }
        }
        double mse=genome.get_best_validation_mse();
        require(isfinite(mse)&&abs(error/(x.size()*L)-mse)<1e-8,"Weight export does not match EXACT");
        auto impact=fit::evaluate(model,0);
        auto load=rest::rank(model);
        auto gpu=meter->measure(net,predictions,3);
        return {impact,gpu,load,mse,forces/(x.size()*L),trajectory(model,0),stream,net.stateWords,net.parameters};
    }
};
struct Candidate {unique_ptr<RNN_Genome> genome;future<Terms> evaluation;};
}
int main(int argc,char** argv)try{
    require(getenv("SIFT_SEARCH_SEED")&&getenv("SIFT_GPU_TEMPLATE"),"Use Run.cjs");
    vector<string> args(argv,argv+argc);
    Log::initialize(args);Log::set_id("main");
    int workers=0,budget=0;
    get_argument(args,"--number_threads",true,workers);
    get_argument(args,"--sift_budget",true,budget);
    require(workers>=1&&workers<=16&&budget>=workers,"Budget or worker count");
    Series xTrain,yTrain,xValid,yValid;
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    get_train_validation_data(args,sets,xTrain,yTrain,xValid,yValid);

    int minWords,maxWords,minParams,maxParams;
    get_argument(args,"--min_words",true,minWords);get_argument(args,"--max_words",true,maxWords);
    get_argument(args,"--min_params",true,minParams);get_argument(args,"--max_params",true,maxParams);
    require(xTrain.size()>=8&&xValid.size()>=8,"Incomplete dataset");
    const Series rawForces=yValid;
    // Training pairs already have mixed teacher and DEM targets. Validation
    // remains pure DEM. For the structured head use the known material slope.
    for(size_t i=0;i<xValid.size();++i)for(unsigned f=0;f<L;++f){
        yValid[i][0][f]=0.;
        const double cap=max(.0001,xValid[i][10][f]*rawForces[i][0][f]);
        yValid[i][1][f]=clamp(rawForces[i][1][f]/cap,-1.,1.);
    }
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* seed=get_seed_genome(args,sets,rules);
    auto* search=generate_examm_from_arguments(args,sets,rules,seed);
    Scoring scoring(xValid,yValid,rawForces);
    Path out=search->get_output_directory();

    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(12)<<"order,id,validation_mse,force_mse,trajectory,energy,penetration,stability,gains,failures,rest_loss,settled,gpu_us,gpu_error,state_words,parameters,stream_gbs,traffic_us,loss,selection,accepted,best_id\n";
    double best=numeric_limits<double>::infinity();
    int index=0;
    for(int base=0;base<budget;base+=workers){
        vector<Candidate> batch;
        // Synchronous generations of small batches make arrival order independent
        // of GPU timing. Each training task gets a private update object.
        for(int i=0;i<min(workers,budget-base);i++){
            unique_ptr<RNN_Genome> g(search->generate_genome());
            require(bool(g),"Search ended early");
            g->selection_score=-1;
            auto f=async(launch::async,[&,model=g.get()](){
                auto id="fit_"+to_string(model->get_generation_id());
                Log::set_id(id);
                WeightUpdate optimizer;auto options=args;
                optimizer.generate_from_arguments(options);
                model->backpropagate_stochastic(xTrain,yTrain,xValid,yValid,&optimizer);
                auto terms=scoring.score(*model);
                Log::release_id(id);
                return terms;
            });
            batch.push_back({std::move(g),std::move(f)});
        }
        for(auto& c:batch){
            auto& g=*c.genome;Terms t=c.evaluation.get();
            auto m=t.impact;

            int excess=max(0,t.words-maxWords)+max(0,minWords-t.words);
            int size=max(0,t.params-maxParams)+max(0,minParams-t.params);
            // Infeasible candidates can parent mutations but cannot win.
            double score=t.loss()+(excess||size?1000+20*excess+size:0);
            if(!(t.device.drift<.001))score=1e6+t.mse;
            require(isfinite(score)&&score>=0,"Invalid score");
            g.selection_score=score;
            bool accepted=search->insert_genome(&g);
            best=min(best,score);
            require(search->get_best_fitness()==best,"Population ignored selection");
            log<<++index<<','<<g.get_generation_id()<<','<<t.mse<<','<<t.force<<','<<t.track<<','<<m.energy
               <<','<<m.penetration<<','<<m.stability<<','<<m.gains<<','<<m.failures<<','<<t.load.loss
               <<','<<t.load.settled<<','<<t.device.us<<','<<t.device.drift<<','<<t.words<<','<<t.params
               <<','<<t.stream<<','<<t.trafficUs()<<','<<t.loss()<<','<<score<<','<<accepted<<','<<search->get_best_genome()->get_generation_id()<<'\n';
        }
        log.flush();
        if(index%100==0)cout<<"evaluated "<<index<<" best="<<best<<endl;
    }
    auto& winner=*search->get_best_genome();
    require(best<1000,"No feasible student in this search");
    winner.write_to_file((out/"winner.bin").string());
    Contact model{fit::Network(winner)};
    auto& net=model.net;
    exportKernel(net,out/"Genome.hlsl");
    // In-order raw outputs from training histories only for the next stage.
    ofstream preds(out/"next.csv");preds<<setprecision(12);
    for(auto& episode:xTrain){
        net.reset();
        for(unsigned f=0;f<L;f++){
            double x[11];for(int k=0;k<11;k++)x[k]=episode[k][f];
            auto v=net.step(x);
            preds<<v.fn<<','<<v.ft<<'\n';
        }
    }
    cout<<"winner "<<winner.get_generation_id()<<" parameters "<<net.parameters<<" state floats "<<net.stateWords<<" selection "<<best<<endl;
    Log::release_id("main");
    return 0;
}catch(const exception& e){cerr<<"Search failed: "<<e.what()<<endl;return 1;}
