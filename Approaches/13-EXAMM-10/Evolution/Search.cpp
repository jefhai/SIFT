#define NOMINMAX
#include <windows.h>
#undef ERROR
#include "Graph.h"
#include "common/log.hxx"
#include "common/process_arguments.hxx"
#include "examm/examm.hxx"
#include "rnn/generate_nn.hxx"
#include "time_series/time_series.hxx"
#include "weights/weight_rules.hxx"
#include "weights/weight_update.hxx"
#include <fstream>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <tuple>
using namespace std;
using namespace cell;
using Path=filesystem::path;
void require(bool ok,const char* msg){if(!ok)throw runtime_error(msg);}
struct Dataset{
    using Tensor=vector<vector<vector<double>>>;
    Tensor x,y;
    using Frame=array<float,I+O>;
    using Episode=array<Frame,L>;
    vector<Episode> samples;
    vector<unsigned char> transmit;
    size_t events=0;
    explicit Dataset(Path path){
        auto bytes=filesystem::file_size(path);
        require(bytes>0 && bytes%sizeof(Episode)==0,"Invalid tensor length");
        samples.resize(bytes/sizeof(Episode));
        ifstream in(path,ios::binary);
        in.read(reinterpret_cast<char*>(samples.data()),bytes);
        require(bool(in),"Truncated tensor");
        if(path=="valid.bin"){
            const Path file="valid.mask";
            transmit.resize(samples.size()*L);
            require(filesystem::file_size(file)==transmit.size(),"Wrong transfer mask length");
            ifstream mask(file,ios::binary);
            mask.read(reinterpret_cast<char*>(transmit.data()),transmit.size());
            require(bool(mask),"Transfer mask unavailable");
            for(auto flag:transmit){
                require(flag<=1,"Transfer mask needs binary entries");
                events+=flag;
            }
            require(events>0,"Validation requires receiver events");
        }
        for(const auto& sequence:samples){
            auto& a=x.emplace_back(I,vector<double>(L));
            auto& b=y.emplace_back(O,vector<double>(L));
            for(int t=0;t<L;t++)for(int j=0;j<I+O;j++){
                double v=sequence[t][j];require(isfinite(v),"Nonfinite tensor entry");
                if(j<I)a[j][t]=v;
                else b[j-I][t]=v;
            }
        }
    }
    // Validate on four times the original horizon. Track late errors and
    // persistent signed bias in each of the directional auxiliary channels.
    struct Profile {double late=0, bias=0, gate=0, transmission=0, missed=0;};
    double mse(Network& net,bool memory=true,ostream* parity=nullptr,Profile* profile=nullptr)const{
        double err=0;
        for(size_t k=0;k<samples.size();k++){
            net.reset();
            array<double,O> residual{};
            int frame=0;
            for(const auto& row:samples[k]){
                array<double,I> features;
                copy_n(row.begin(),I,features.begin());
                auto pred=net.step(features.data(),memory);
                Frame r=row;
                for(int j=0;j<O;j++){
                    double d=pred[j]-row[I+j];
                    err+=d*d;r[I+j]=float(pred[j]);
                    if(profile){
                        if(transmit[k*L+frame]){
                            // Triply weight projection along neighbour transport and
                            // doubly weight the active-motion label on receivers.
                            profile->transmission+=d*d*(j==1 ? 3. : j==O-1 ? 2. : 1.);
                            if(j==O-1)profile->missed+=(pred[j]<=0);
                        }
                        if(frame>=L-8)profile->late+=d*d;
                        if(j==O-1)profile->gate+=((pred[j]>0)!=(row[I+j]>0));
                        else residual[j]+=d;
                    }
                }
                if(parity&&k<16&&frame<8)parity->write(reinterpret_cast<const char*>(&r),sizeof r);
                ++frame;
            }
            if(profile)for(double d:residual)profile->bias+=d*d;
        }
        if(profile){
            profile->transmission/=events*(O+3);
            profile->missed/=events;
            profile->late/=samples.size()*8*O;
            profile->gate/=samples.size()*L;
            profile->bias/=samples.size()*L*L*(O-1);
        }
        return err/(samples.size()*L*O);
    }
};
// Hash the active graph independent of weight changes, disabled genes,
 // innovation numbering and edge order. Storage order defines hidden IDs.
string fingerprint(const Network& net){
    vector<int> v;
    int h=0;
    for(const auto& n:net.nodes)v.push_back(n.input>=0?n.input:n.output>=0?100+n.output:200+h++);
    vector<uint32_t> keys;
    for(const auto* links:{&net.links,&net.skips})
        for(auto e:*links)keys.push_back((e.lag<<24)|(v[e.src]<<12)|v[e.dst]);
    sort(keys.begin(),keys.end());
    uint64_t code=14695981039346656037ull;
    for(uint32_t key:keys)for(int j=0;j<4;j++)
        code=(code^((key>>(8*j))&255u))*1099511628211ull;
    ostringstream text;text<<hex<<setfill('0')<<setw(16)<<code;
    return text.str();
}
void exportGraph(const Path& dest,Network& net,int id,double mse,double cold){
    ofstream out(dest/"winner.json");
    out.exceptions(ios::failbit|ios::badbit);
    out<<setprecision(17)<<"{\n  \"inputs\": "<<I<<", \"outputs\": "<<O<<", \"steps\": "<<8<<", \"fitness_steps\": "<<L
       <<", \"id\": "<<id<<", \"parameters\": "<<net.parameters<<", \"activation\": \"tanh\",\n"
       <<"  \"valid_mse\": "<<mse<<", \"reset_mse\": "<<cold<<",\n  \"state\": [";
    for(size_t i=0;i<net.state.size();i++)out<<(i?", ":"")<<net.state[i];
    out<<"],\n  \"nodes\": [\n";
    bool first=true;
    for(const auto& n:net.nodes){
        if(!first)out<<",\n";
        first=false;
        out<<"    {\"id\":"<<n.id<<",\"input\":"<<n.input<<",\"output\":"<<n.output<<",\"bias\":"<<n.w[0]<<"}";
    }
    out<<"\n  ],\n  \"edges\": [\n";first=true;
    for(const auto* links:{&net.links,&net.skips})for(auto& e:*links){
        if(!first)out<<",\n";
        first=false;
        out<<"    {\"src\":"<<e.src<<",\"dst\":"<<e.dst<<",\"lag\":"<<e.lag<<",\"weight\":"<<e.w<<"}";
    }
    out<<"\n  ]\n}\n";
}
RNN_Genome* initialGraph(TimeSeriesSets* sets,WeightRules* rules){
    // An EXAMM population starts from a dense readout with a one-word
    // recurrent route. All its edges remain mutable during island search.
    vector<RNN_Node_Interface*> nodes;
    vector<RNN_Edge*> links;
    vector<RNN_Recurrent_Edge*> delay;
    auto inputs=sets->get_input_parameter_names(),outputs=sets->get_output_parameter_names();
    int id=0,edge=0;
    for(const auto& name:inputs)
        nodes.push_back(new RNN_Node(++id,INPUT_LAYER,0.,SIMPLE_NODE,name));
    auto* hidden=new RNN_Node(++id,HIDDEN_LAYER,.5,SIMPLE_NODE);
    for(auto* n:nodes)links.push_back(new RNN_Edge(++edge,n,hidden));
    nodes.push_back(hidden);
    delay.push_back(new RNN_Recurrent_Edge(++edge,1,hidden,hidden));
    for(const auto& name:outputs){
        auto* result=new RNN_Node(++id,OUTPUT_LAYER,1.,SIMPLE_NODE,name);
        for(int j=0;j<=I;j++)links.push_back(new RNN_Edge(++edge,nodes[j],result));
        nodes.push_back(result);
    }
    auto* g=new RNN_Genome(nodes,links,delay,rules);
    g->set_parameter_names(inputs,outputs);
    g->initialize_randomly();
    return g;
}
int main(int argc,char** argv)try{
    SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
    vector<string> args(argv,argv+argc);
    Log::initialize(args);Log::set_id("main");
    int budget;
    get_argument(args,"--sift_budget",true,budget);
    require(budget>=16&&getenv("SIFT_SEARCH_SEED"),"Use Train.py");
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    Dataset train("train.bin"),valid("valid.bin");
    require(valid.x.size()>=16,"Need 16 validation sequences");
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* seed=initialGraph(sets,rules);
    auto* search=generate_examm_from_arguments(args,sets,rules,seed);
    Path out=search->get_output_directory();
    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(15)<<"order,id,valid_mse,reset_mse,hidden,depth,lag_edges,state_words,feedback,parameters,late_mse,bias_mse,gate_error,transmission_mse,transmission_missed,graph,selection,accepted,best_id\n";
    double best=numeric_limits<double>::infinity();
    for(int i=0;i<budget;i++){
        unique_ptr<RNN_Genome> g(search->generate_genome());
        require(bool(g),"Search terminated early");
        g->selection_score=-1;
        WeightUpdate optimizer;
        optimizer.generate_from_arguments(args);
        g->backpropagate_stochastic(train.x,train.y,valid.x,valid.y,&optimizer);
        Network net(*g);
        Dataset::Profile profile;
        double mse=valid.mse(net,true,nullptr,&profile),reset=valid.mse(net,false);
        require(isfinite(mse)&&abs(mse*O-g->get_best_validation_mse())<1e-7,"Checkpoint disagrees with EXACT");
        int words=net.stateWords;
        bool eligible=words>=1&&words<=4&&net.feedback&&net.hidden>=1&&net.hidden<=3&&net.levels<=3&&net.activeNodes==I+O+net.hidden;
        // Penalize the number of values that must persist per node on the device.
        double response=mse+.3*profile.late+.15*profile.bias+.025*profile.gate
                        +.25*profile.transmission+.01*profile.missed;
        double score=response*(1+.012*words+.004*net.hidden+.00005*net.parameters)
                     +.000001*words;
        if(!eligible)score+=1000.+(!net.feedback?5.:0.)+(net.hidden==0?1.:0.)+max(0,words-4)+max(0,net.hidden-3);
        require(isfinite(score)&&score>=0,"Bad candidate score");
        g->selection_score=score;
        bool accepted=search->insert_genome(g.get());
        best=min(best,score);
        require(best==search->get_best_fitness(),"Selection ignored score");
        log<<i+1<<','<<g->get_generation_id()<<','<<mse<<','<<reset<<','<<net.hidden<<','<<net.levels
           <<','<<net.delayedEdges<<','<<words<<','<<net.feedback<<','<<net.parameters
           <<','<<profile.late<<','<<profile.bias<<','<<profile.gate<<','<<profile.transmission<<','<<profile.missed<<','<<fingerprint(net)
           <<','<<score<<','<<accepted<<','<<search->get_best_genome()->get_generation_id()<<'\n';
        if(i%20==0)log.flush();
    }
    auto& winner=*search->get_best_genome();
    require(best<1000,"No eligible recurrent topology");
    winner.write_to_file((out/"winner.bin").string());
    RNN_Genome reloaded((out/"winner.bin").string());
    Network net(reloaded);
    ofstream parity(out/"parity.bin",ios::binary);
    parity.exceptions(ios::badbit|ios::failbit);
    double mse=valid.mse(net,true,&parity),cold=valid.mse(net,false);
    require(abs(mse*O-winner.get_best_validation_mse())<1.e-7,"Reload mismatch");
    exportGraph(out,net,winner.get_generation_id(),mse,cold);
    cout<<"Genome "<<winner.get_generation_id()<<"   hidden "<<net.hidden<<"   state "<<net.stateWords
        <<"   validation MSE "<<mse<<"   reset "<<cold<<endl;
    Log::release_id("main");
    return 0;
}catch(const exception& ex){cerr<<"EXAMM-10 search: "<<ex.what()<<endl;return 1;}
