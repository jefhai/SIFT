#include "Surface.h"
#include "../../07-EXAMM-4/Evolution/Fitness.h"
#include "common/log.hxx"
#include "common/process_arguments.hxx"
#include "examm/examm.hxx"
#include "rnn/generate_nn.hxx"
#include "time_series/time_series.hxx"
#include "weights/weight_rules.hxx"
#include "weights/weight_update.hxx"
using namespace surface;

int main(int argc,char** argv)try{
    SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
    vector<string> args(argv,argv+argc);
    if(argc==6&&args[1]=="--audit")
        Log::initialize({"audit","--std_message_level","ERROR","--file_message_level","NONE","--output_directory","."});
    else Log::initialize(args);
    Log::set_id("main");
    if(argc==6&&args[1]=="--audit"){
        RNN_Genome winner(args[2]);fit::Network net(winner);
        Dataset data(args[3]);
        emitSource(net,args[5]);
        ofstream out(args[4]);out.exceptions(ios::failbit|ios::badbit);
        out<<setprecision(12)<<"normal,shear\n";
        for(auto& seq:data.episodes){
            net.reset();
            for(auto& r:seq){
                auto v=net.step(r.x.data());
                out<<v.fn<<','<<v.ft<<'\n';
            }
        }
        Log::release_id("main");return 0;
    }
    int budget;
    get_argument(args,"--sift_budget",true,budget);
    require(budget>=16&&getenv("SIFT_SEARCH_SEED"),"Use Train.py");
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    Dataset train("train.txt"),valid("valid.txt");
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* seed=get_seed_genome(args,sets,rules);
    auto* search=generate_examm_from_arguments(args,sets,rules,seed);
    Path out=search->get_output_directory();
    Timing meter(valid);
    const double stream=meter.gpu?student::streamGBs(*meter.gpu):0.;
    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(12)<<"order,id,mse,normal,shear,energy,drift,penetration,rest,state_words,parameters,transcendentals,gpu_us,copy_GBs,traffic_us,loss,selection,accepted,best_id\n";
    double best=numeric_limits<double>::infinity();
    for(int i=0;i<budget;i++){
        unique_ptr<RNN_Genome> g(search->generate_genome());
        require(bool(g),"Search terminated early");
        g->selection_score=-1;
        WeightUpdate optimizer;
        optimizer.generate_from_arguments(args);
        g->backpropagate_stochastic(train.x,train.y,valid.x,valid.y,&optimizer);
        fit::Network net(*g);
        auto e=valid.score(net);
        require(isfinite(e.mse)&&abs(e.mse-g->get_best_validation_mse())<1e-7,"Checkpoint disagrees with EXACT");
        int words=net.stateWords,params=net.parameters,ops=net.tanhOps+net.sigmoidOps;
        bool compatible=!movableDelay(net);
        double us=compatible?meter.cost(net):0.;
        const double traffic=stream>0?M*(52.+8.*words)/(1000.*stream):0.;
        double loss=e.loss()+.00002*words+.000001*params+.000005*ops+.00008*us+.000012*traffic;
        bool feasible=words>=1&&words<=2&&params<=76&&compatible;
        double score=loss+(feasible?0.:1000.+max(0,words-2)+max(0,params-76));
        require(isfinite(score)&&score>=0,"Bad candidate score");
        g->selection_score=score;
        bool accepted=search->insert_genome(g.get());
        best=min(best,score);
        require(best==search->get_best_fitness(),"Selection ignored score");
        log<<i+1<<','<<g->get_generation_id()<<','<<e.mse<<','<<e.normal<<','<<e.shear<<','<<e.energy<<','<<e.drift
           <<','<<e.penetration<<','<<e.rest<<','<<words<<','<<params<<','<<ops<<',';
        if(meter.gpu&&compatible)log<<us;
        log<<',';if(meter.gpu)log<<stream;
        log<<',';if(meter.gpu)log<<traffic;
        log<<','<<loss<<','<<score<<','<<accepted<<','<<search->get_best_genome()->get_generation_id()<<'\n';
        if(i%25==0)log.flush();
    }
    auto& winner=*search->get_best_genome();
    require(best<1000,"No feasible winner");
    winner.write_to_file((out/"winner.bin").string());
    fit::Network net(winner);
    emitSource(net,out/"Genome.hlsl");
    cout<<"Genome "<<winner.get_generation_id()<<", "<<net.parameters<<" parameters, "<<net.stateWords<<" state floats, score "<<best<<endl;
    Log::release_id("main");
    return 0;
}catch(const exception& ex){cerr<<"EXAMM-6 search: "<<ex.what()<<endl;return 1;}
