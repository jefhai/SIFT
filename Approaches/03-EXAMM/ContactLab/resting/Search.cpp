// Paired direct-force and learned-stiffness EXAMM search.
#include "../fitness/Device.h"
#undef ERROR
#include "Loads.h"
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
struct Terms {
    fit::Metrics impact;
    fit::Measurement device;
    rest::RestScore restScore;
    double mse=0,forceMse=0;
    int live=0,stored=0,bytes=0;
    // All components are losses. Scale force MSE into the order of one
    // and charge extra for any gain, including frequent small gains.
    double objective()const{
        return 4*restScore.loss+1000*forceMse+2.5*impact.energy+2*impact.penetration+
            2*impact.stability+2.*impact.gains/impact.n+.04*min(40.,device.us);
    }
};
struct Scoring {
    vector<float> features;
    unique_ptr<fit::Meter> meter;
    const Series &x,&y,&truth;
    bool slope;
    Scoring(const Series& in,const Series& out,const Series& forces,bool structured)
      :features(T*L*11),x(in),y(out),truth(forces),slope(structured){
        require(x.size()==12 && y.size()==12,"Twelve validation traces required");
        for(int t=0;t<12;t++)for(int f=0;f<L;f++)for(int k=0;k<11;k++){
            require(x.at(t).size()==11 && x[t][k].size()==L && y[t].size()==2,"Trace length or schema");
            if(t>=4)features[(f*T+t-4)*11+k]=float(x[t][k][f]);
            if(k<3||k>=6)require(x[t][k][f]==x[t][k][0],"Nonconstant material");
        }
        meter=make_unique<fit::Meter>(features.data(),getenv("SIFT_GPU_TEMPLATE"));
    }
    Terms score(RNN_Genome& genome){
        rest::Contact<fit::Network> model{fit::Network(genome),slope};
        auto& net=model.net;
        Batch predictions;
        double error=0,forces=0;
        for(int t=0;t<12;t++){
            net.reset();
            for(int f=0;f<L;f++){
                double a[11];for(int k=0;k<11;k++)a[k]=x[t][k][f];
                auto raw=net.step(a),p=rest::decode(a,raw,slope);
                if(t>=4)predictions[f*T+t-4]={float(p.fn),float(p.ft)};
                double en=raw.fn-y[t][0][f],et=p.ft-y[t][1][f],ef=p.fn-truth[t][0][f];
                error+=en*en+et*et;
                forces+=ef*ef+et*et;
            }
        }
        double mse=genome.get_best_validation_mse();
        require(isfinite(mse) && abs(error/(12*L)-mse)<1e-8,"Validation MSE disagrees with EXACT");
        auto impact=fit::evaluate(model,0);
        auto support=rest::rank(model);
        auto gpu=meter->measure(net,predictions,3);
        return {impact,gpu,support,mse,forces/(12*L),net.parameters,net.storedParameters,4*net.stateWords};
    }
};
struct Candidate {unique_ptr<RNN_Genome> genome;future<Terms> evaluation;};
}
int main(int argc,char** argv)try{
    if(!getenv("SIFT_SEARCH_SEED")||!getenv("SIFT_GPU_TEMPLATE")||!getenv("SIFT_OBJECTIVE"))
        throw runtime_error("Use Run.cjs to supply the seed, scoring rule and GPU template");
    vector<string> args(argv,argv+argc);
    Log::initialize(args);Log::set_id("main");
    int workers=0,budget=0;
    get_argument(args,"--number_threads",true,workers);
    get_argument(args,"--sift_budget",true,budget);
    require(workers>=1&&workers<=16&&budget>=workers,"Budget or worker count");
    string mode=getenv("SIFT_OBJECTIVE");
    require(mode=="slope"||mode=="direct","Unknown objective");
    Series xTrain,yTrain,xValid,yValid;
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    get_train_validation_data(args,sets,xTrain,yTrain,xValid,yValid);
    require(xTrain.size()==52 && xValid.size()==12,"Expected 52 + 12 contact histories");
    const Series rawForces=yValid;
    if(mode=="slope"){
        auto encode=[](const Series& x,Series& y){
            for(size_t i=0;i<x.size();++i)for(int f=0;f<L;f++)
                y[i][0][f]=(x[i][6][f]*300.-205.)/180.;
        };
        encode(xTrain,yTrain);encode(xValid,yValid);
    }
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* seed=get_seed_genome(args,sets,rules);
    auto* search=generate_examm_from_arguments(args,sets,rules,seed);
    Scoring scoring(xValid,yValid,rawForces,mode=="slope");
    Path out=search->get_output_directory();
    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(17)<<"order,id,validation_mse,energy,penetration,stability,failures,gains,gpu_us,bytes,live_params,stored_params,gpu_error,force_mse,rest_loss,settled,rest_failures,combined,selection,accepted,best_id\n";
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
            double score=t.objective();
            // A kernel failing numerical parity must not win in either arm.
            if(!(t.device.drift<.001))score=1e6+t.mse;
            require(isfinite(score)&&score>=0,"Invalid score");
            g.selection_score=score;
            bool accepted=search->insert_genome(&g);
            best=min(best,score);
            require(search->get_best_fitness()==best,"Population ignored selection score");
            log<<++index<<','<<g.get_generation_id()<<','<<t.mse<<','<<m.energy<<','<<m.penetration<<','<<m.stability
               <<','<<m.failures<<','<<m.gains<<','<<t.device.us<<','<<t.bytes<<','<<t.live<<','<<t.stored
               <<','<<t.device.drift<<','<<t.forceMse<<','<<t.restScore.loss<<','<<t.restScore.settled<<','<<t.restScore.failed
               <<','<<t.objective()<<','<<score<<','<<accepted<<','<<search->get_best_genome()->get_generation_id()<<'\n';
        }
        log.flush();
        if(index%100==0)cout<<mode<<" evaluated "<<index<<" best="<<best<<endl;
    }
    auto& winner=*search->get_best_genome();
    require(best<1e6,"No eligible genome");
    winner.write_to_file((out/"winner.bin").string());
    cout<<"SIFT winner "<<winner.get_generation_id()<<" selection "<<best<<" mse "<<winner.get_best_validation_mse()<<endl;
    Log::release_id("main");
    return 0;
}catch(const exception& e){cerr<<"Fitness run failed: "<<e.what()<<endl;return 1;}
