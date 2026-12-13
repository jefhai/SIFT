// A separate, post-selection test of 1D contact under a constant axial load.
#include "Network.h"
#include "common/log.hxx"
#include "Impacts.h"
#include "../gru/Inference.h"
#include "../evolution/Model.h"
#define ContactModel ShortContactModel
#include "../short/Model.h"
#undef ContactModel
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>

namespace {
namespace fs=std::filesystem;
using namespace fit::impact_detail;
constexpr int cases=48, horizon=8000, tail=2000;
struct FixedGRU {
    ContactGRU::Params weights;
    ContactGRU::Hidden h;
    FixedGRU(){
        std::ifstream file("../gru/weights.txt");
        for(double& w:weights)if(!(file>>w)||!std::isfinite(w))
            throw std::runtime_error("Run from fitness/ with ../gru/weights.txt");
    }
    void reset(){h.fill(0);}
    fit::Network::Force step(const double* x){
        ContactGRU::Vec<11> inputs;
        std::copy_n(x,11,inputs.begin());
        auto f=ContactGRU::update(weights,inputs,h);
        return {f[0],f[1]};
    }
};
struct Pair {
    double ra,rb,m,kn,kt,zn,zt,mu,cn,eq,load;
    explicit Pair(int i){
        std::mt19937 rng(579211u+i);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
        ra=radius(i%7);rb=radius((3*i+i/7)%7);
        double ma=mass(ra),mb=mass(rb);
        m=ma*mb/(ma+mb);
        kn=U(115,295);kt=kn*U(.42,.78);
        zn=U(.065,.19);zt=U(.018,.075);mu=U(.31,.72);
        cn=2*zn*std::sqrt(kn*m);
        eq=1e-6*U(3,14);load=kn*eq;
    }
};
struct Result {
    int steps=0,openings=0,openTail=0;
    double peak=0,mean=0,rmse=0,vrms=0,vrel=0,excess=0;
    bool settled=false;
};
template<class M> Result simulate(const Pair& p,M& model){
    // Signed overlap x and relative approach speed v. The COM is stationary.
    double x=0,v=0,scaleV=p.eq*std::sqrt(p.kn/p.m),scaleE=.5*p.load*p.eq;
    if(!(scaleV>0 && scaleE>0))throw std::logic_error("Invalid load scale");
    Result r;
    double inputs[11]={p.ra/.0016,p.rb/.0016,p.m/.000013,0,0,0,
                       p.kn/300,p.kt/300,p.zn/.25,p.zt/.25,p.mu};
    model.reset();
    for(int k=0;k<horizon;++k){
        double fn=0;
        if(x>0){
            if constexpr(std::is_same_v<M,Teacher>)fn=p.kn*x+p.cn*v;
            else{
                inputs[3]=x/.000020;inputs[4]=v;
                fn=scale*model.step(inputs).fn;
                if(!std::isfinite(fn))return r;
            }
            fn=(std::max)(0.,fn);
        }
        v+=(p.load-fn)*dt/p.m;
        double next=x+dt*v;
        if(!std::isfinite(next)||!std::isfinite(v))return r;
        if(x>0 && next<=0){++r.openings;model.reset();}
        x=next;
        r.peak=(std::max)(r.peak,x);
        // A state beyond the cutoff is not a completed integration step.
        if(std::abs(x)>=(std::min)(p.ra,p.rb) || std::abs(v)>100*scaleV)return r;
        ++r.steps;
        r.excess=(std::max)(r.excess,(.5*p.m*v*v-p.load*x)/scaleE);
        if(k>=horizon-tail){
            r.openTail+=x<=0;
            r.mean+=x;r.rmse+=(x-p.eq)*(x-p.eq);r.vrms+=v*v;
        }
    }
    r.mean/=tail;
    r.rmse=std::sqrt(r.rmse/tail)/p.eq;
    r.vrms=std::sqrt(r.vrms/tail);r.vrel=r.vrms/scaleV;
    r.settled=!r.openTail && r.rmse<=.10 && r.vrel<=.05;
    return r;
}
template<class M> void report(std::ostream& csv,const std::string& name,M& model){
    int settled=0,opened=0,failed=0,excess=0;
    for(int i=0;i<cases;++i){
        Pair p(i);
        auto r=simulate(p,model);
        bool bad=r.steps!=horizon;
        failed+=bad;opened+=r.openings>0;settled+=r.settled;excess+=r.excess>.001;
        csv<<name<<','<<i<<','<<p.eq*1e6<<','<<p.kn<<','<<p.m<<','<<p.load*1000
           <<','<<r.steps<<','<<bad<<','<<r.openings<<',';
        if(!bad)csv<<double(r.openTail)/tail;
        csv<<','<<r.peak*1e6<<',';
        if(!bad)csv<<r.mean*1e6<<','<<r.rmse<<','<<r.vrms<<','<<r.vrel;
        else csv<<",,,";
        csv<<','<<r.excess<<','<<r.settled<<'\n';
    }
    std::cout<<name<<" n="<<cases<<" failed="<<failed<<" opened="<<opened
             <<" excess>0.001="<<excess<<" settled="<<settled<<'\n';
    if constexpr(std::is_same_v<M,Teacher>){
        if(settled!=cases||opened||failed||excess)throw std::runtime_error("Analytical control failed");
    }
}
}
int main(int argc,char** argv)try{
    if(argc<3)throw std::runtime_error("Use Sustained.exe RESULTS_DIR trial1 [trial2 ...]");
    fs::path dir=argv[1];
    Log::initialize({"sustained","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dir.string()});
    Log::set_id("sustained");
    std::ofstream csv(dir/"sustained.csv",std::ios::binary);
    csv.exceptions(std::ios::badbit|std::ios::failbit);
    csv<<std::setprecision(12)<<"model,case,eq_um,kn_n_m,mred_kg,load_mN,steps,failed,openings,tail_open_fraction,"
       <<"peak_um,tail_mean_um,tail_rmse_rel,tail_vrms_m_s,tail_vrms_rel,max_excess,settled\n";
    Teacher law;
    ContactModel old;
    ShortContactModel recent;
    FixedGRU gru;
    report(csv,"analytic",law);report(csv,"EXAMM955",old);report(csv,"EXAMM965",recent);
    report(csv,"GRU",gru);
    for(int i=2;i<argc;++i){
        fs::path file=dir/argv[i]/"winner.bin";
        if(!fs::is_regular_file(file))throw std::runtime_error("Missing "+file.string());
        RNN_Genome genome(file.string());
        fit::Network net(genome);
        report(csv,argv[i],net);
    }
    csv.close();
    Log::release_id("sustained");
    return 0;
}catch(const std::exception& e){std::cerr<<"Sustained test failed: "<<e.what()<<'\n';return 1;}
