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

// Adapted from 03-EXAMM/ContactLab/fitness/Network.h. Preserve the full
// innovation stream when reading weights, then export only reachable paths.
namespace cell {
constexpr int I=20,O=8,L=32;
using Output=std::array<double,O>;

// Construct once per trained candidate. Only reset() and step() touch the
// simulation loop. Node and edge vectors are read-only after construction.
class Network {
public:
    std::array<int,O> outputs;
    std::vector<int> state;
    int hidden=0,levels=0;
    bool feedback=false;
    struct Node {
        int id, kind, layer, input=-1, output=-1;
        double depth;
        std::string name;
        std::array<double,1> w{};
    };
    // src and dst index nodes[], while id is the original innovation number.
    struct Edge { int id, src, dst, lag; double w; };
    std::vector<Node> nodes;
    std::vector<Edge> links, skips;
    int activeNodes=0, activeEdges=0, delayedEdges=0, parameters=0, storedParameters=0, stateWords=0;
    int maxLag=0;

    explicit Network(RNN_Genome& genome) {
        const auto in=genome.get_input_parameter_names(), out=genome.get_output_parameter_names();
        outputs.fill(-1);
        if(in.size()!=I||out.size()!=O)throw std::runtime_error("Bad feature count");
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
            if(n.output<0&&n.input<0)hidden++;
        }
        for(int q:outputs)if(q<0)throw std::invalid_argument("Unreachable output");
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
        if(maxLag>1)throw std::runtime_error("Only one-step lag allowed");
        std::vector<int> level(activeNodes);
        direct.resize(activeNodes);
        for(int i=0;i<activeNodes;++i){
            if(lagBySource[i])state.push_back(i);
            for(const auto& e:links)if(e.dst==i){
                direct[i].push_back({e.src,e.w});
                level[i]=std::max(level[i],level[e.src]+1);
            }
            levels=std::max(levels,level[i]);
        }
        stateWords=int(state.size());
        // Require a delayed edge that closes a path. A lagged raw input
        // alone is a finite history tap, with no recurrent feedback.
        for(const auto& lag:skips){
            std::vector<bool> path(activeNodes);
            path[lag.dst]=true;
            for(int i=lag.dst+1;i<activeNodes;++i)
                for(auto [src,w]:direct[i])if(path[src])path[i]=true;
            if(path[lag.src])feedback=true;
        }
        values.resize(activeNodes);
        incoming.resize(activeNodes);
    }

    void reset(){std::fill(values.begin(),values.end(),0.);}
    Output step(const double* raw,bool reuse=true){
        std::fill(incoming.begin(),incoming.end(),0.);
        if(reuse)for(const auto& e:skips)incoming[e.dst]+=values[e.src]*e.w;
        for(int i=0;i<activeNodes;++i){
            const auto& n=nodes[i];
            double x=n.input<0?incoming[i]:raw[n.input];
            for(auto [src,weight]:direct[i])x+=values[src]*weight;
            values[i]=std::tanh(x+n.w[0]);
        }
        Output y{};
        for(int i=0;i<O;++i)y[i]=values[outputs[i]];
        return y;
    }
private:
    std::vector<double> values,incoming;
    std::vector<std::vector<std::pair<int,double>>> direct;
    static int width(int kind){
        if(kind!=SIMPLE_NODE)throw std::invalid_argument("Only simple tanh nodes are enabled");
        return 1;
    }
    static int feature(const std::vector<std::string>& fields,const std::string& name){
        const auto pos=std::find(fields.begin(),fields.end(),name);
        if(pos==fields.end())throw std::invalid_argument("Unknown feature");
        return int(pos-fields.begin());
    }
};
}
