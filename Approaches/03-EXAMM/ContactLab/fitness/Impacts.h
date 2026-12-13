#pragma once
// Closed-loop, two-body validation for the normalized ContactLab model API.
// Standalone C++17. Keep split 1 out of all training and ranking loops.
#include <algorithm>
#include <cmath>
#include <random>
#include <stdexcept>
#include <type_traits>
#include <vector>

namespace fit {
struct Metrics {
    double energy=0, penetration=0, stability=0;
    int n=0, failures=0, gains=0;
    double worstRatio=0, peakUm=0, velocityError=0, spinError=0;
};
namespace impact_detail {
constexpr double dt=2e-6, scale=.032;
constexpr int limit=2000;
struct Vec {
    double x,y;
    Vec operator+(Vec q)const{return {x+q.x,y+q.y};}
    Vec operator-(Vec q)const{return {x-q.x,y-q.y};}
    Vec operator*(double k)const{return {x*k,y*k};}
    double length()const{return std::hypot(x,y);}
};
inline double dot(Vec p,Vec q){return p.x*q.x+p.y*q.y;}
struct Body {
    Vec p,v;
    double w,m,I;
    double energy()const{return .5*(m*dot(v,v)+I*w*w);}
};
inline double radius(int i){
    constexpr double sieve[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    return std::sqrt(sieve[i]*sieve[i+1])*.0005;
}
inline double mass(double r){return 1600.*4*3.14159265358979323846/3*r*r*r;}
struct Case {
    Body a,b;
    double ra,rb,m,kn,kt,zn,zt,mu,cn,ct,E0,speed;
    Case(int split,int i){
        // The short suite has twelve independent draws. Full suites use
        // paired mirrors of the same 64 configurations as in Collide.cpp.
        constexpr int sizes[]={0,5,10,15,27,32,2,6,8,19,28,38};
        constexpr unsigned material[]={492817u,815021u,127317u};
        constexpr unsigned motion[]={619387u,903817u,372891u};
        int j=split==0 ? i : i/2, id=split==0 ? sizes[i] : j;
        std::mt19937 rng(material[split]+j);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
        ra=radius(id%7);
        rb=radius(id<7?id:(id*3+id/7)%7);
        double ma=mass(ra),mb=mass(rb);
        m=ma*mb/(ma+mb);
        kn=U(115,295);kt=kn*U(.42,.78);
        zn=U(.065,.19);zt=U(.018,.075);mu=U(.31,.72);
        cn=2*zn*std::sqrt(kn*m);ct=2*zt*std::sqrt(kt*m);
        rng.seed(motion[split]+j);
        int sign=i%2?-1:1;
        double proxy=i<(split==0?6:64)?U(6,18):U(24,44);
        double approach=proxy*1e-6*std::sqrt(kn/m), lateral=sign*U(.025,.34);
        Vec d{ra+rb,0},v{approach,lateral};
        double sa=mb/(ma+mb),sb=ma/(ma+mb);
        a={d*(-sa),v*sa,sign*U(-.105,.105)/ra,ma,.4*ma*ra*ra};
        b={d*sb,v*(-sb),sign*U(-.105,.105)/rb,mb,.4*mb*rb*rb};
        E0=a.energy()+b.energy();
        speed=v.length();
    }
};
struct Result {
    Vec va{},vb{};
    double wa=0,wb=0,peak=0,ratio=0;
    int steps=0; // zero means timeout, invalid state or catastrophic excursion
};
struct Teacher {
    double xi;
    void reset(){xi=0;}
};
template<class M> Result run(const Case& c,M& model){
    Body a=c.a,b=c.b;
    Result r;
    model.reset();
    double x[11]={c.ra/.0016,c.rb/.0016,c.m/.000013,0,0,0,
                  c.kn/300.,c.kt/300.,c.zn/.25,c.zt/.25,c.mu};
    Vec d=b.p-a.p;
    double len=d.length(), overlap=0;
    for(int k=0;k<limit;++k){
        if(k>0){ // starts exactly touching, followed by one free drift
            Vec normal=d*(1/len),tangent{-normal.y,normal.x};
            double u=c.ra-.5*overlap,v=c.rb-.5*overlap;
            double vn=dot(a.v-b.v,normal),vt=dot(a.v-b.v,tangent)+u*a.w+v*b.w;
            double fn,ft;
            if constexpr(std::is_same_v<M,Teacher>){
                fn=(std::max)(0.,c.kn*overlap+c.cn*vn);
                double trialXi=model.xi+vt*dt,trial=-c.kt*trialXi-c.ct*vt;
                ft=std::clamp(trial,-c.mu*fn,c.mu*fn);
                model.xi=fn==0?0:(std::abs(trial)>c.mu*fn?-(ft+c.ct*vt)/c.kt:trialXi);
            }else{
                x[3]=overlap/.000020;x[4]=vn;x[5]=vt;
                const auto f=model.step(static_cast<const double*>(x));
                double n=f.fn*scale,t=f.ft*scale;
                if(!std::isfinite(n)||!std::isfinite(t))return r;
                fn=(std::max)(0.,n);
                ft=std::clamp(t,-c.mu*fn,c.mu*fn);
            }
            Vec impulse=(tangent*ft-normal*fn)*dt;
            a.v=a.v+impulse*(1/a.m);
            b.v=b.v-impulse*(1/b.m);
            a.w+=u*ft*dt/a.I;
            b.w+=v*ft*dt/b.I;
            double E=a.energy()+b.energy();
            if(!std::isfinite(E)||E>100*c.E0)return r;
        }
        a.p=a.p+a.v*dt;b.p=b.p+b.v*dt;
        d=b.p-a.p;len=d.length();
        if(!std::isfinite(len))return r;
        overlap=c.ra+c.rb-len;
        r.peak=(std::max)(r.peak,overlap);
        if(len<=(std::max)(c.ra,c.rb))return r;
        if(overlap<=0){
            r.steps=k+1;r.va=a.v;r.vb=b.v;r.wa=a.w;r.wb=b.w;
            r.ratio=(a.energy()+b.energy())/c.E0;
            return r;
        }
    }
    return r;
}
struct Trial { Case c; Result ref; };
inline const std::vector<Trial>& suite(int split){
    if(split<0 || split>2)throw std::invalid_argument("impact split must be 0, 1 or 2");
    static thread_local std::vector<Trial> cache[3];
    auto& tests=cache[split];
    if(tests.empty()){
        Teacher law;
        int count=split==0?12:128;
        std::vector<Trial> fresh;
        fresh.reserve(count);
        for(int i=0;i<count;++i){
            Case c(split,i);
            auto ref=run(c,law);
            if(!ref.steps||ref.peak<=0)throw std::logic_error("invalid analytical impact");
            fresh.push_back({c,ref});
        }
        tests.swap(fresh);
    }
    return tests;
}
} // namespace impact_detail

template<class M> Metrics evaluate(M& model,int split){
    Metrics m;
    for(const auto& test:impact_detail::suite(split)){
        const auto& c=test.c;
        const auto& ref=test.ref;
        const auto r=impact_detail::run(c,model);
        ++m.n;
        m.peakUm=(std::max)(m.peakUm,1e6*r.peak);
        if(!r.steps){
            ++m.failures;
            m.energy+=5;m.penetration+=5;m.stability+=5;
            continue;
        }
        double dv=.5*((r.va-ref.va).length()+(r.vb-ref.vb).length());
        double da=std::abs(r.wa-ref.wa),db=std::abs(r.wb-ref.wb);
        m.velocityError+=dv;m.spinError+=.5*(da+db);
        m.gains+=r.ratio>1.000001;
        m.worstRatio=(std::max)(m.worstRatio,r.ratio);
        m.energy+=(std::min)(4.,std::abs(r.ratio-ref.ratio)+4*(std::max)(0.,r.ratio-1));
        m.penetration+=(std::min)(4.,std::abs(r.peak-ref.peak)/ref.peak);
        double endpoint=(dv+.5*(c.ra*da+c.rb*db))/c.speed;
        m.stability+=(std::min)(4.,endpoint+.25*std::abs(double(r.steps)/ref.steps-1));
    }
    m.energy/=m.n;m.penetration/=m.n;m.stability/=m.n;
    int separated=m.n-m.failures;
    if(separated){m.velocityError/=separated;m.spinError/=separated;}
    return m;
}
} // namespace fit
