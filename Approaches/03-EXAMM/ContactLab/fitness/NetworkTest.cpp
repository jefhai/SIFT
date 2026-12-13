// From the fitness directory, run NetworkTest.exe [other .bin files or folders].
#include "Network.h"
#include "common/log.hxx"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <set>

namespace {
namespace fs=std::filesystem;
using Frame=std::array<double,11>;
using Trace=std::array<Frame,64>;
using Batch=std::vector<std::vector<std::vector<double>>>;

struct Probe {
    Batch inputs, placeholders;
    std::vector<Trace> traces;
    std::set<int> kinds;
    int genomes=0, withDisabled=0;
    double maximum=0;

    Probe(){
        for(const std::string split:{"valid","test"})for(int i=1;i<=8;++i){
            const auto file="../reference/data/"+split+"0"+std::to_string(i)+".csv";
            std::ifstream in(file);
            std::string line;
            if(!std::getline(in,line))throw std::runtime_error("Cannot read "+file);
            auto& seq=traces.emplace_back();
            for(auto& r:seq){
                if(!std::getline(in,line))throw std::runtime_error("Incomplete "+file);
                std::replace(line.begin(),line.end(),',',' ');
                std::istringstream values(line);
                for(auto& x:r)if(!(values>>x))throw std::runtime_error("Invalid "+file);
            }
        }
        // Deliberately vary material fields to check CPU delays independently
        // of the constant-material optimization used to estimate GPU storage.
        auto& varying=traces.emplace_back();
        for(int t=0;t<64;++t)for(int j=0;j<11;++j)varying[t][j]=.5*std::sin(.253*t+.92*j);
        for(const auto& seq:traces){
            auto& input=inputs.emplace_back(11,std::vector<double>(64));
            for(int t=0;t<64;++t)for(int j=0;j<11;++j)input[j][t]=seq[t][j];
            placeholders.emplace_back(2,std::vector<double>(64));
        }
    }
    void run(const fs::path& file,int expectedWords=-1) {
        if(!fs::is_regular_file(file))throw std::runtime_error("Missing "+file.string());
        RNN_Genome g(file.string());
        fit::Network model(g);
        const auto batch=g.get_predictions(g.get_best_parameters(),inputs,placeholders);
        if(batch.size()!=traces.size())throw std::runtime_error("Prediction length mismatch");
        if(expectedWords>=0 && expectedWords!=model.stateWords)throw std::runtime_error("GPU storage count mismatch");
        double largest=0;
        for(size_t s=0;s<traces.size();++s){
            model.reset();
            for(int t=0;t<64;++t){
                const auto f=model.step(traces[s][t].data());
                const double n=std::abs(f.fn-batch[s].at(2*t)),b=std::abs(f.ft-batch[s].at(2*t+1));
                if(!(n<1e-10 && b<1e-10))throw std::runtime_error("Prediction mismatch at "+file.string()+
                    " sequence="+std::to_string(s)+" t="+std::to_string(t)+" err="+std::to_string(std::max(n,b)));
                largest=std::max({largest,n,b});
            }
        }
        maximum=std::max(maximum,largest);
        ++genomes;
        withDisabled+=(model.parameters<model.storedParameters);
        for(const auto& n:model.nodes)kinds.insert(n.kind);
        if(expectedWords<0)return;
        std::cout<<"candidate="<<g.get_generation_id()<<" live_nodes="<<model.activeNodes
            <<" direct="<<model.activeEdges<<" delayed="<<model.delayedEdges
            <<" parameters="<<model.parameters<<" stored="<<model.storedParameters
            <<" GPU_words="<<model.stateWords<<" tanh="<<model.tanhOps<<" sigmoid="<<model.sigmoidOps
            <<" multiply="<<model.multiplyOps<<" add="<<model.addOps<<" max_error="<<largest;
        using Clock=std::chrono::steady_clock;
        double sum=0;
        std::array<double,7> samples;
        for(double& ns:samples){
            const auto start=Clock::now();
            for(int repeat=0;repeat<256;++repeat)for(int i=8;i<16;++i){
                model.reset();
                for(const auto& r:traces[i]){
                    const auto f=model.step(r.data());sum+=f.fn+f.ft;
                }
            }
            ns=std::chrono::duration<double,std::nano>(Clock::now()-start).count()/(256*8*64);
        }
        std::sort(samples.begin(),samples.end());
        std::cout<<" median_ns="<<samples[3]<<" checksum="<<sum<<'\n';
    }
};
}

int main(int argc,char** argv)try{
    Log::initialize({"parity","--std_message_level","ERROR","--file_message_level","NONE","--output_directory","."});
    Log::set_id("parity");
    std::cout<<std::setprecision(12);
    Probe test;
    test.run("../evolution/winner.bin",36);
    test.run("../short/winner.bin",7);
    for(int i=1;i<argc;++i){
        std::filesystem::path path(argv[i]);
        if(std::filesystem::is_directory(path)){
            for(const auto& f:std::filesystem::recursive_directory_iterator(path))
                if(f.is_regular_file() && f.path().extension()==".bin")test.run(f.path());
        }else test.run(path);
    }
    std::cout<<"genomes="<<test.genomes<<" with_unused_parameters="<<test.withDisabled
             <<" steps_per_genome="<<test.traces.size()*64<<" max_error="<<test.maximum<<" kinds=";
    for(int k:test.kinds)std::cout<<k<<',';
    std::cout<<'\n';
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
