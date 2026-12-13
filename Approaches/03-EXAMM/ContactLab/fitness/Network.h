#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "rnn/rnn_genome.hxx"

namespace fit {

// Construct once per trained candidate. Only reset() and step() touch the
// simulation loop. Node and edge vectors are read-only after construction.
class Network {
public:
    struct Force { double fn, ft; };
    struct Node {
        int id, kind, layer, input=-1, output=-1;
        double depth;
        std::string name;
        std::array<double,9> w{};
    };
    // src and dst index nodes[], while id is the original innovation number.
    struct Edge { int id, src, dst, lag; double w; };
    std::vector<Node> nodes;
    std::vector<Edge> links, skips;
    int activeNodes=0, activeEdges=0, delayedEdges=0, parameters=0, storedParameters=0, stateWords=0;
    int simpleNodes=0, ugrnnNodes=0, mguNodes=0, gruNodes=0, deltaNodes=0;
    int tanhOps=0, sigmoidOps=0, multiplyOps=0, addOps=0, maxLag=0;

    explicit Network(RNN_Genome& genome) {
        const auto in=genome.get_input_parameter_names(), out=genome.get_output_parameter_names();
        if(in!=std::vector<std::string>{"ra","rb","mred","compression","vn","vt","kn","kt","zn","zt","mu"}
           || out!=std::vector<std::string>{"fn","ft"})
            throw std::invalid_argument("Unexpected contact features or force outputs");
        const auto best=genome.get_best_parameters();
        storedParameters=int(best.size());
        if(storedParameters!=genome.get_number_weights())throw std::invalid_argument("Incomplete best parameters");

        // get_input_edges() omits disabled links, which still occupy slots in
        // best_parameters. Read the native stream to align ALL weight slots.
        std::ostringstream encoded(std::ios::binary);
        genome.write_to_stream(encoded);
        std::istringstream data(encoded.str(),std::ios::binary);
        data.exceptions(std::ios::badbit|std::ios::failbit);
        auto get=[&](auto& value){data.read(reinterpret_cast<char*>(&value),sizeof value);};
        auto integer=[&](){int32_t i;get(i);return i;};
        auto flag=[&](){bool value;get(value);return value;};
        auto skip=[&](std::streamoff bytes){data.seekg(bytes,std::ios::cur);};
        auto record=[&](int width){skip(std::streamoff(integer())*width);};
        skip(3*sizeof(int32_t));
        if(flag())throw std::invalid_argument("Dropout is unsupported");
        skip(2*sizeof(double)+3*sizeof(int32_t)+sizeof(long)+sizeof(bool));
        record(1); record(1); record(sizeof(int32_t)); record(1);
        skip(2*sizeof(double)); record(sizeof(double)); record(sizeof(double));
        for(int j=0;j<2;++j)for(int i=integer();i>0;--i)record(1);

        int offset=0;
        std::vector<Node> candidates;
        std::unordered_set<int> live, directIds, delayedIds;
        for(int i=integer();i>0;--i){
            Node n;
            n.id=integer(); n.layer=integer(); n.kind=integer(); get(n.depth);
            const bool enabled=flag();
            n.name.resize(integer()); data.read(n.name.data(),std::streamsize(n.name.size()));
            for(int k=0;k<width(n.kind);++k)n.w[k]=std::clamp(best.at(offset++),-10.,10.);
            if(!enabled)continue;
            if(n.layer==INPUT_LAYER)n.input=feature(in,n.name);
            if(n.layer==OUTPUT_LAYER)n.output=feature(out,n.name);
            candidates.push_back(n);
            // Only connections on paths from an input to an output can fire.
            std::vector<RNN_Edge*> direct;
            std::vector<RNN_Recurrent_Edge*> delayed;
            genome.get_input_edges(n.id,direct,delayed);
            auto mark=[&](auto* edge,auto& ids){
                if(!edge->is_enabled() || !edge->is_reachable())return;
                ids.insert(edge->get_innovation_number());
                live.insert(n.id); live.insert(edge->get_input_innovation_number());
            };
            for(auto* e:direct)mark(e,directIds);
            for(auto* e:delayed)mark(e,delayedIds);
        }
        std::stable_sort(candidates.begin(),candidates.end(),[](const Node& a,const Node& b){return a.depth<b.depth;});
        std::unordered_map<int,int> index;
        for(const auto& n:candidates)if(live.count(n.id)){
            index.emplace(n.id,int(nodes.size()));
            if(n.output>=0)outputs[n.output]=int(nodes.size());
            nodes.push_back(n);
            parameters+=width(n.kind);
            switch(n.kind){
                case SIMPLE_NODE:++simpleNodes; break;
                case UGRNN_NODE:++ugrnnNodes; break;
                case MGU_NODE:++mguNodes; break;
                case GRU_NODE:++gruNodes; break;
                case DELTA_NODE:++deltaNodes; break;
            }
        }
        if(outputs[0]<0 || outputs[1]<0)throw std::invalid_argument("Unreachable force output");
        activeNodes=int(nodes.size());
        std::vector<int> lagBySource(activeNodes);
        for(int recurrent=0;recurrent<2;++recurrent){
            for(int left=integer();left>0;--left){
                const int id=integer(), lag=recurrent?integer():0, src=integer(), dst=integer();
                const bool enabled=flag();
                const double w=best.at(offset++);
                if(!enabled || !(recurrent?delayedIds:directIds).count(id))continue;
                Edge e{id,index.at(src),index.at(dst),lag,w};
                if(nodes[e.dst].input>=0 || (recurrent ? lag<=0 : e.src>=e.dst))
                    throw std::invalid_argument("Noncausal contact graph");
                (recurrent?skips:links).push_back(e);
                lagBySource[e.src]=std::max(lagBySource[e.src],lag);
                maxLag=std::max(maxLag,lag);
            }
        }
        if(offset!=storedParameters)throw std::invalid_argument("Weight mapping mismatch");
        activeEdges=int(links.size());
        delayedEdges=int(skips.size());
        parameters+=activeEdges+delayedEdges;
        // Float locations in the compact GPU design. CPU state below instead
        // retains exact chronological accumulation even for changing features.
        stateWords=activeNodes-simpleNodes;
        for(int i=0;i<activeNodes;++i){
            const int f=nodes[i].input;
            const bool constant=f>=0 && (f<=2 || f>=6);
            if(!constant && !(nodes[i].kind!=0 && lagBySource[i]==1))stateWords+=lagBySource[i];
        }
        tanhOps=activeNodes+deltaNodes;
        sigmoidOps=ugrnnNodes+mguNodes+2*gruNodes+deltaNodes;
        multiplyOps=activeEdges+delayedEdges+6*ugrnnNodes+7*mguNodes+9*gruNodes+7*deltaNodes;
        addOps=activeEdges+delayedEdges+simpleNodes+6*ugrnnNodes+6*mguNodes+8*gruNodes+6*deltaNodes;

        values.resize(activeNodes);
        due.resize((size_t(maxLag)+1)*activeNodes);
        // Preserve the exact upstream order for each destination.
        for(int i=0;i<activeNodes;++i){
            for(const auto& e:links)if(e.dst==i)fanin.push_back({e.src,e.w});
            ends.push_back(int(fanin.size()));
        }
    }

    void reset() noexcept {
        std::fill(values.begin(),values.end(),0.);
        std::fill(due.begin(),due.end(),0.);
        slot=0;
    }

    Force step(const double* raw) noexcept {
        double* incoming=due.data()+slot*activeNodes;
        int k=0;
        for(int i=0;i<activeNodes;++i){
            const auto& n=nodes[i];
            double x=(n.input>=0)?raw[n.input]:incoming[i];
            incoming[i]=0.;
            for(;k<ends[i];++k)x+=values[fanin[k].src]*fanin[k].w;
            const auto& w=n.w;
            const double h=values[i];
            switch(n.kind){
                case SIMPLE_NODE: values[i]=std::tanh(x+w[0]); break;
                case UGRNN_NODE:{
                    const double z=sig(x*w[3]+h*w[4]+w[5]);
                    values[i]=z*h+(1-z)*std::tanh(x*w[0]+h*w[1]+w[2]);
                    break;
                }
                case MGU_NODE:{
                    const double z=sig(w[2]+h*w[1]+x*w[0]);
                    values[i]=(1-z)*h+z*std::tanh(w[5]+x*w[3]+w[4]*z*h);
                    break;
                }
                case GRU_NODE:{
                    const double z=sig(w[2]+h*w[1]+x*w[0]),r=sig(w[5]+x*w[3]+h*w[4]);
                    values[i]=h*z+(1-z)*std::tanh(w[8]+x*w[6]+w[7]*r*h);
                    break;
                }
                case DELTA_NODE:{
                    const double z=sig(x+w[4]),q=h*w[3];
                    const double candidate=std::tanh(q*x*(w[0]+2)+q*(w[1]+1)+x*(w[2]+1)+w[5]);
                    values[i]=std::tanh(candidate*(1-z)+z*h);
                    break;
                }
            }
        }
        for(const auto& e:skips){
            int target=slot+e.lag;
            if(target>maxLag)target-=maxLag+1;
            due[target*activeNodes+e.dst]+=values[e.src]*e.w;
        }
        if(++slot>maxLag)slot=0;
        return {values[outputs[0]],values[outputs[1]]};
    }

private:
    struct Contribution { int src; double w; };
    std::vector<Contribution> fanin;
    std::vector<int> ends;
    std::vector<double> values, due;
    int slot=0, outputs[2]={-1,-1};
    static double sig(double x) noexcept {return 1./(1.+std::exp(-x));}
    static int width(int kind){
        switch(kind){
            case SIMPLE_NODE:return 1;
            case UGRNN_NODE: case MGU_NODE: case DELTA_NODE:return 6;
            case GRU_NODE:return 9;
            default:throw std::invalid_argument("Unsupported EXAMM contact cell");
        }
    }
    static int feature(const std::vector<std::string>& fields,const std::string& name){
        const auto pos=std::find(fields.begin(),fields.end(),name);
        if(pos==fields.end())throw std::invalid_argument("Unknown contact field");
        return int(pos-fields.begin());
    }
};

} // namespace fit
