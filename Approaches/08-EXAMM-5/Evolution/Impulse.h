#pragma once
#include "../../03-EXAMM/ContactLab/fitness/Device.h"
#undef ERROR
namespace impulse {
using Vec=array<double,11>;
using Pair=array<double,2>;
using Series=vector<vector<vector<double>>>;
struct Record {
    Vec x;
    Pair target;
    double dt,depth,approach,slip,mred,kn,mu,trial1,trial2,jn,jt,js;
};
struct Evaluation {
    double normal=0,shear=0,energy=0,drift=0,penetration=0,rest=0,n=0,slow=0,mse=0;
    double loss()const{
        return normal+shear+.25*energy+.10*drift+.1*penetration+.15*rest;
    }
};
// Trial impulses use two tangential components and the pre-step spring.
// Outside forces are replayed from the data through reference differences.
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
            in>>r.target[0]>>r.target[1]>>r.dt>>r.depth>>r.approach>>r.slip>>r.mred>>r.kn>>r.mu>>
                r.trial1>>r.trial2>>r.jn>>r.jt>>r.js;
            require(bool(in)&&r.dt>0&&r.mred>0&&r.kn>0&&r.mu>0,"Incorrect physical fields");
            episodes.back().push_back(r);
        }
        require(in.eof()&&!episodes.empty(),"Truncated sequences");
        for(const auto& episode:episodes){
            x.emplace_back(11); y.emplace_back(2);
            for(const auto& r:episode){
                for(int k=0;k<11;k++) x.back()[k].push_back(r.x[k]);
                for(int k=0;k<2;k++) y.back()[k].push_back(r.target[k]);
                for(int k=0;k<11;k++) if(k<3||k>5)
                    require(r.x[k]==episode[0].x[k],"Nonstationary material or timestep in episode");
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
                double u=r.approach,d=max(0.,r.depth),m=r.mred;
                double cap=m*max(0.,u+sqrt(u*u+r.kn/m*d*d));
                double j=min(cap,m*max(0.,1.25*u+min(.08,.2*d/r.dt))*(1+.35*v.fn));
                double speed=hypot(r.trial1,r.trial2);
                double k=min(1+.5*v.ft,r.mu*j/max(1.e-30,speed));
                double t=r.trial1*k,s=r.trial2*k;
                double dj=(j-r.jn)/m;
                e.normal+=abs(dj);
                e.shear+=hypot(t-r.jt,s-r.js)/m;
                // Change of the pair-relative kinetic energy from the isolated
                // impulse, normalized by reduced mass. Positive u is closing.
                auto work=[&](double a,double b,double c){
                    return (-a*u+b*r.slip+.5*(a*a+3.5*(b*b+c*c))/m)/m;
                };
                e.energy+=abs(work(j,t,s)-work(r.jn,r.jt,r.js));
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
    // Feature slot 9 contains dt. Direct references are always valid.
    // EXAMM's inherited emitter recomputes delayed material inputs. Reject
    // a delayed dt reference because dt may vary during a stroke.
    for(auto& edge:net.skips)if(net.nodes[edge.src].input==9)return true;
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
    rep("sig(","impulseSig(");
    require(kernel.find("history[")==string::npos,"Incompatible HLSL state mapping");
    ofstream os(file);
    os.exceptions(ios::failbit|ios::badbit);
    os<<R"(// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
)"<<kernel<<R"(
return 1.+float2(.35,.5)*force;
}
)";
}
struct Timing {
    unique_ptr<fit::Meter> gpu;
    array<float,T*L*11> x{};
    explicit Timing(const Dataset& sample){
        const auto path=getenv("SIFT_IMPULSE_METER");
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
