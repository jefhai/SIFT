#pragma once
#include "../../03-EXAMM/ContactLab/fitness/Device.h"
#undef ERROR
namespace surface {
using Vec=array<double,11>;
using Pair=array<double,2>;
using Series=vector<vector<vector<double>>>;
struct Record {
    Vec x;
    Pair target;
    double dt,gap,approach,slip,mass,mu,jn,jt;
};
struct Evaluation {
    double normal=0,shear=0,energy=0,drift=0,penetration=0,rest=0,n=0,slow=0,mse=0;
    double loss()const{
        return normal+shear+.25*energy+.10*drift+.1*penetration+.15*rest;
    }
};
// SI surface labels. A prescribed trajectory conditions each timestep.
struct Dataset {
    vector<vector<Record>> episodes;
    Series x,y;
    explicit Dataset(Path file){
        ifstream in(file);
        require(bool(in),"Missing prepared sequences");
        int t=0;
        while(in>>t){
            if(t==0)episodes.emplace_back();
            require(!episodes.empty()&&int(episodes.back().size())==t,"Invalid episode index");
            Record r;
            for(auto& v:r.x)in>>v;
            in>>r.target[0]>>r.target[1]>>r.dt>>r.gap>>r.approach>>r.slip>>r.mass>>r.mu>>r.jn>>r.jt;
            require(bool(in)&&r.dt>0&&r.mass>0&&r.mu>0,"Invalid surface record");
            episodes.back().push_back(r);
        }
        require(in.eof()&&!episodes.empty(),"Truncated sequences");
        for(const auto& episode:episodes){
            x.emplace_back(11); y.emplace_back(2);
            for(const auto& r:episode){
                for(int k=0;k<11;k++) x.back()[k].push_back(r.x[k]);
                for(int k=0;k<2;k++) y.back()[k].push_back(r.target[k]);
                for(int k:{0,2})
                    require(r.x[k]==episode[0].x[k],"Nonstationary radius or friction in episode");
            }
        }
    }
    Evaluation score(fit::Network& net)const{
        Evaluation e;
        for(auto& seq:episodes){
            net.reset();
            double mse=0,du=0,dd=0;
            int steps=0;
            for(auto& r:seq){
                auto v=net.step(r.x.data());
                mse+=pow(v.fn-r.target[0],2)+pow(v.ft-r.target[1],2);
                double u=r.approach,d=max(0.,-r.gap),m=r.mass;
                double cap=max(0.,u+sqrt(u*u+220./m*d*d));
                double j=min(cap,max(0.,1.035*u+.1*d/r.dt)*(1+.35*v.fn));
                double t=min(r.mu*j,(r.slip/3.5)*(1+.5*v.ft));
                double refN=r.jn/m,refT=r.jt/m,dj=j-refN;
                e.normal+=abs(dj);
                e.shear+=abs(t-refT);
                // Isolated change of kinetic energy per mass in the
                // instantaneous wall frame, assuming opposing shear.
                auto work=[&](double a,double b){
                    return -a*u-b*r.slip+.5*(a*a+3.5*b*b);
                };
                e.energy+=abs(work(j,t)-work(refN,refT));
                if(abs(u)<.015&&r.slip<.015){e.rest+=abs(dj);e.slow++;}
                // Open-loop impulse-error integration on a short normal path.
                du-=dj;dd+=du*r.dt;
                e.drift+=abs(dd)/r.dt;
                e.penetration+=max(0.,dd)/r.dt;
                if(++steps==8){du=dd=0;steps=0;}
                e.n++;
            }
            e.mse+=mse/seq.size();
        }
        e.mse/=episodes.size();
        e.normal/=e.n;e.shear/=e.n;e.energy/=e.n;
        e.drift/=e.n;e.penetration/=e.n;e.rest/=max(1.,e.slow);
        return e;
    }
};
inline bool movableDelay(const fit::Network& net){
    // The inherited emitter reconstructs fixed inputs from the current row.
    // Radius and solid friction alone are guaranteed constant across calls.
    // Direct edges have no delay. Slots 3 to 5 have explicit lag storage.
    for(auto& edge:net.skips){
        int f=net.nodes[edge.src].input;
        if(f==1||f>=6)return true;
    }
    return false;
}
inline void emitSource(const fit::Network& net,const Path& file){
    require(!movableDelay(net)&&net.stateWords<=2,"Selected genome exceeds state layout");
    auto kernel=fit::emit(net,"/*NETWORK*/");
    auto rep=[&](string before,string after){
        for(size_t i=0;(i=kernel.find(before,i))!=string::npos;i+=after.size())
            kernel.replace(i,before.size(),after);
    };
    for(int i=0;i<net.stateWords;i++)rep("history["+to_string(i)+"*count+slot]",string("hidden.")+"xy"[i]);
    rep("sig(","wallSig(");
    require(kernel.find("history[")==string::npos,"Incompatible HLSL state mapping");
    ofstream os(file);
    os.exceptions(ios::failbit|ios::badbit);
        bool blind=std::getenv("SIFT_WALL_BLIND")!=nullptr;
        os<<"// EXAMM - 6. Exported wall response. Geometry inputs "<<(blind?"masked":"enabled")<<".\n";
        os<<R"(float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
)";
        if(blind)os<<"x[3]=0.;x[6]=0.;x[8]=0.;\n";
        os<<kernel<<R"(
return 1.+float2(.35,.5)*force;
}
)";
}
struct Timing {
    unique_ptr<fit::Meter> gpu;
    array<float,T*L*11> x{};
    explicit Timing(const Dataset& sample){
        const auto path=getenv("SIFT_WALL_METER");
        if(!path||!*path)return;
        for(unsigned i=0;i<T;i++){
            auto& seq=sample.episodes[i*sample.episodes.size()/T];
            for(unsigned t=0;t<L;t++)for(int k=0;k<11;k++)x[(t*T+i)*11+k]=float(seq[t%seq.size()].x[k]);
        }
        gpu=make_unique<fit::Meter>(x.data(),path);
    }
    double cost(fit::Network& net){
        if(!gpu)return 0;
        Batch expected;
        for(unsigned i=0;i<T;i++){
            net.reset();
            for(unsigned t=0;t<L;t++){
                Vec raw;
                copy_n(x.begin()+(t*T+i)*11,11,raw.begin());
                auto v=net.step(raw.data());
                expected[t*T+i]={float(v.fn),float(v.ft)};
            }
        }
        auto result=gpu->measure(net,expected,3);
        require(result.drift<.001,"GPU network mismatch");
        return result.us;
    }
};
}
