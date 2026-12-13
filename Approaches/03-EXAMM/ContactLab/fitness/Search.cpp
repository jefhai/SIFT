// ContactLab training driver. Genome training and population operations use
// EXACT. Only the ranking metric differs between the two experimental arms.
#include "Device.h"
#undef ERROR
#include "Impacts.h"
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
    double mse=0;
    int live=0,stored=0,bytes=0;
    // All components are losses. Scale force MSE into the order of one
    // and charge extra for any gain, including frequent small gains.
    double objective()const{
        return 1000*mse+2.5*impact.energy+2*impact.penetration+
            2*impact.stability+2.*impact.gains/impact.n+.04*min(40.,device.us);
    }
};
struct Scoring {
    vector<float> features;
    unique_ptr<fit::Meter> meter;
    const Series &x,&y;
    Scoring(const Series& in,const Series& out):features(T*L*11),x(in),y(out){
        require(x.size()==T && y.size()==T,"Eight validation traces required");
        for(int t=0;t<T;t++)for(int f=0;f<L;f++)for(int k=0;k<11;k++){
            require(x.at(t).size()==11 && x[t][k].size()==L && y[t].size()==2,"Trace length or schema");
            features[(f*T+t)*11+k]=float(x[t][k][f]);
            if(k<3||k>=6)require(x[t][k][f]==x[t][k][0],"Nonconstant material");
        }
        meter=make_unique<fit::Meter>(features.data(),getenv("SIFT_GPU_TEMPLATE"));
    }
    Terms score(RNN_Genome& genome,int rounds=3){
        fit::Network net(genome);
        Batch predictions;
        double error=0;
        for(int t=0;t<T;t++){
            net.reset();
            for(int f=0;f<L;f++){
                double a[11];for(int k=0;k<11;k++)a[k]=x[t][k][f];
                auto p=net.step(a);
                predictions[f*T+t]={float(p.fn),float(p.ft)};
                auto en=p.fn-y[t][0][f],et=p.ft-y[t][1][f];error+=en*en+et*et;
            }
        }
        double mse=genome.get_best_validation_mse();
        require(isfinite(mse) && abs(error/(T*L)-mse)<1e-8,"Validation MSE disagrees with EXACT");
        auto impact=fit::evaluate(net,0);
        auto gpu=meter->measure(net,predictions,rounds);
        return {impact,gpu,mse,net.parameters,net.storedParameters,4*net.stateWords};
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
    require(mode=="physics"||mode=="force","Unknown objective");
    Series xTrain,yTrain,xValid,yValid;
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    get_train_validation_data(args,sets,xTrain,yTrain,xValid,yValid);
    require(xTrain.size()==36,"Expected 36 contact histories");
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* seed=get_seed_genome(args,sets,rules);
    auto* search=generate_examm_from_arguments(args,sets,rules,seed);
    Scoring scoring(xValid,yValid);
    Path out=search->get_output_directory();
    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(17)<<"order,id,validation_mse,energy,penetration,stability,failures,gains,gpu_us,bytes,live_params,stored_params,gpu_error,combined,selection,accepted,best_id\n";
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
            double score=mode=="physics"?t.objective():t.mse;
            // A kernel failing numerical parity must not win in either arm.
            if(!(t.device.drift<.001))score=1e6+t.mse;
            require(isfinite(score)&&score>=0,"Invalid score");
            g.selection_score=score;
            bool accepted=search->insert_genome(&g);
            best=min(best,score);
            require(search->get_best_fitness()==best,"Population ignored selection score");
            log<<++index<<','<<g.get_generation_id()<<','<<t.mse<<','<<m.energy<<','<<m.penetration<<','<<m.stability
               <<','<<m.failures<<','<<m.gains<<','<<t.device.us<<','<<t.bytes<<','<<t.live<<','<<t.stored
               <<','<<t.device.drift<<','<<t.objective()<<','<<score<<','<<accepted<<','<<search->get_best_genome()->get_generation_id()<<'\n';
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
