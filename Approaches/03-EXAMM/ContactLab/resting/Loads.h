#pragma once
#include "../fitness/Impacts.h"

namespace rest {
// Normal contact with a trainable positive elastic slope. The raw EXAMM
// output is centered on 205 N/m. The second output remains a shear force.
template<class Force> Force decode(const double* x, Force y, bool slope){
    if(slope){
        double k=205.+180.*y.fn;
        double damping=.5*x[8]*std::sqrt(k*x[2]*.000013);
        y.fn=(k*x[3]*.000020+damping*x[4])/.032;
        if(y.fn<0)y.fn=0;
    }
    return y;
}
template<class Network> struct Contact {
    Network net;
    bool slope;
    void reset(){net.reset();}
    auto step(const double* x){return decode(x,net.step(x),slope);}
};

namespace axial {
using namespace fit::impact_detail;
constexpr int horizon=8000,tail=2000;
struct Pair {
    double ra,rb,m,kn,kt,zn,zt,mu,cn,eq,load;
    double depth=-1;
    // Bank 0 reproduces the original challenge. 1 ranks candidates and 2 is blind.
    explicit Pair(int i,int bank){
        std::mt19937 rng((bank==0?579211u:bank==1?713183u:328677u)+i);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
        ra=radius(i%7);rb=radius((3*i+i/7)%7);
        double ma=mass(ra),mb=mass(rb);
        m=ma*mb/(ma+mb);
        kn=U(115,295);kt=kn*U(.42,.78);
        zn=U(.065,.19);zt=U(.018,.075);mu=U(.31,.72);
        cn=2*zn*std::sqrt(kn*m);
        if(bank==0){
            eq=1e-6*U(3,14);load=kn*eq;
        }else{
            // A tributary area estimate. Grain a carries material above it.
            const double levels[]={0.,.001,.003,.007,.014,.026,.038,.050};
            depth=bank==1?levels[i%8]:levels[i/7];
            load=9.80665*(ma+960.*depth*3.141592653589793*ra*ra);
            eq=load/kn;
        }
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

} // namespace axial

struct RestScore {double loss=0;int settled=0,failed=0;};
template<class Model> RestScore rank(Model& model){
    RestScore s;
    for(int i=0;i<8;++i){
        const auto r=axial::simulate(axial::Pair(i,1),model);
        if(r.steps!=axial::horizon){s.loss+=8.;++s.failed;continue;}
        s.settled+=r.settled;
        // Dimensionless displacement and velocity errors. Open gaps and
        // intermittent loss of contact incur separate penalties.
        s.loss+=(std::min)(3.,r.rmse)+(std::min)(2.,2*r.vrel)
             +double(r.openTail)/axial::tail+(r.openings?.3:0.)+(r.settled?0.:.30);
    }
    s.loss/=8;
    return s;
}
} // namespace rest
