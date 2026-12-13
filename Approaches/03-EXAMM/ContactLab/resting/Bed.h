#pragma once
// Independent planar settling test. Only grain-to-grain contacts use the candidate.
#include "../fitness/Impacts.h"
#include <array>
#include <iomanip>
#include <ostream>
#include <string>

namespace rest {
inline void bedHeader(std::ostream& csv){
    csv<<"model,status,steps,grains,escapes,weight_uN,early_ke_nJ,late_ke_nJ,"
         "early_speed_rms_m_s,late_speed_rms_m_s,late_spin_rim_rms_m_s,late_floor_uN,"
         "late_floor_weight_ratio,late_floor_rmse_rel,peak_overlap_um,peak_overlap_radius_ratio,"
         "late_overlap_radius_ratio,starts,recontacts,peak_rebound_m_s,late_pairs,vertical_balance_error_Ns\n";
}
namespace bed_detail {
using fit::impact_detail::Vec;
using fit::impact_detail::dot;
using fit::impact_detail::Teacher;
constexpr int n=28, rows=4, columns=7, duration=40000, window=5000;
constexpr double gravity=9.80665,width=.0146,rim=.016;
constexpr double kn=220.,kt=.55*kn,zn=.15,zt=.05,mu=.50;
constexpr int sizes[rows][columns]={
    {4,1,5,2,6,0,3}, {2,6,3,0,1,4,5}, {5,0,2,4,3,6,1}, {1,3,6,5,0,2,4}
};
struct Grain {
    Vec p{},v{},force{};
    double r=0,m=0,I=0,w=0,torque=0,floorXi=0,cn=0,ct=0;
    bool escaped=false;
};
using Grains=std::array<Grain,n>;
inline Grains initial(){
    Grains grains{};
    double diam=0;
    for(int i=0;i<columns;i++)diam+=2*fit::impact_detail::radius(i);
    const double spacing=(width-diam)/(columns+1);
    if(!(spacing>0))throw std::logic_error("Insufficient tray width");
    for(int layer=0;layer<rows;++layer){
        double left=spacing*(layer%2?.7:1.3);
        for(int j=0;j<columns;++j){
            int i=layer*columns+j;
            auto& a=grains[i];
            a.r=fit::impact_detail::radius(sizes[layer][j]);
            a.m=fit::impact_detail::mass(a.r);
            a.I=.4*a.m*a.r*a.r;
            a.cn=2*zn*std::sqrt(kn*a.m);
            a.ct=2*zt*std::sqrt(kt*a.m);
            // Give each grain a small vertical gap above the previously
            // placed grains under it. All grains are released simultaneously.
            a.p={left+a.r,a.r};
            left+=2*a.r+spacing;
            for(int k=0;k<i;++k){
                const auto& b=grains[k];
                double dx=a.p.x-b.p.x, d=a.r+b.r;
                if(std::abs(dx)<d)a.p.y=(std::max)(a.p.y,b.p.y+std::sqrt(d*d-dx*dx));
            }
            a.p.y+=(90+(i*29)%95)*1e-6;
            if(a.p.x<=a.r||a.p.x+a.r>=width||a.p.y+a.r>=rim)
                throw std::logic_error("Invalid initial geometry");
        }
    }
    return grains;
}
struct Pair {
    int a,b;
    double span,cn,ct;
    std::array<double,11> x;
    bool active=false,seen=false;
};
struct Sample {
    double ke=0,speed2=0,spin2=0,floor=0,dev2=0,pairs=0,peakRatio=0;
    int count=0,particles=0;
    void add(const Grains& grains,double force,double weight,int contacts,double ratio){
        ++count;
        floor+=force;dev2+=(force-weight)*(force-weight);pairs+=contacts;
        peakRatio=(std::max)(peakRatio,ratio);
        for(auto& a:grains)if(!a.escaped){
            ++particles;
            const double s=dot(a.v,a.v);
            speed2+=s;
            spin2+=a.r*a.r*a.w*a.w;
            ke+=.5*(a.m*s+a.I*a.w*a.w);
        }
    }
};
struct Result {
    std::string status="ok";
    int steps=0,escapes=0,starts=0,recontacts=0;
    double weight=0,peakOverlap=0,peakRatio=0,rebound=0,balanceError=0;
    Sample early,late;
};
inline double shear(double& xi,double vt,double ct,double fn,double dt){
    if(fn<=0){xi=0;return 0;}
    xi+=vt*dt;
    const double trial=-kt*xi-ct*vt,cap=mu*fn;
    const double ft=std::clamp(trial,-cap,cap);
    if(ft!=trial)xi=-(ft+ct*vt)/kt;
    return ft;
}
template<class Model> Result run(const Model& prototype,int refinement=1){
    constexpr bool analytical=std::is_same_v<Model,Teacher>;
    if(refinement!=1&&(!analytical||refinement<2||refinement>8))
        throw std::invalid_argument("Only the analytical control can be refined");
    const double dt=fit::impact_detail::dt/refinement;
    Grains grains=initial();
    Result result;
    std::vector<Pair> pairs;
    for(int i=0;i<n;++i){
        auto& a=grains[i];result.weight+=gravity*a.m;
        for(int j=i+1;j<n;++j){
            auto& b=grains[j];
            double m=a.m*b.m/(a.m+b.m);
            pairs.push_back({i,j,a.r+b.r,2*zn*std::sqrt(kn*m),2*zt*std::sqrt(kt*m),
                {a.r/.0016,b.r/.0016,m/.000013,0,0,0,kn/300.,kt/300.,zn/.25,zt/.25,mu}});
        }
    }
    // One fixed slot per unordered pair, indexed by its original grain IDs.
    std::vector<Model> memory;
    if constexpr(analytical)memory.resize(pairs.size());
    else memory.assign(pairs.size(),prototype);
    double externalImpulse=0,escapedMomentum=0;
    for(int step=0;step<duration*refinement;++step){
        int contacts=0;
        double floor=0,ratio=0,weight=0;
        auto record=[&](double overlap,double radius){
            result.peakOverlap=(std::max)(result.peakOverlap,overlap);
            ratio=(std::max)(ratio,overlap/radius);
            result.peakRatio=(std::max)(result.peakRatio,ratio);
            if(overlap>=radius){result.status="deep_overlap";return false;}
            return true;
        };
        for(auto& a:grains)if(!a.escaped){
            a.force={0,-gravity*a.m};a.torque=0;
            weight+=gravity*a.m;
            // Analytical fixtures. Smooth sides carry no vertical load.
            const double left=a.r-a.p.x,right=a.p.x+a.r-width,base=a.r-a.p.y;
            if(!record((std::max)({left,right,base}),a.r))return result;
            if(left>0)a.force.x+=(std::max)(0.,kn*left-a.cn*a.v.x);
            if(right>0)a.force.x-=(std::max)(0.,kn*right+a.cn*a.v.x);
            if(base>0){
                const double fn=(std::max)(0.,kn*base-a.cn*a.v.y);
                const double ft=shear(a.floorXi,a.v.x+a.p.y*a.w,a.ct,fn,dt);
                a.force.x+=ft;a.force.y+=fn;a.torque+=a.p.y*ft;floor+=fn;
            }else a.floorXi=0;
        }
        for(size_t j=0;j<pairs.size();++j){
            auto& p=pairs[j];auto& a=grains[p.a];auto& b=grains[p.b];
            const Vec d=b.p-a.p;
            const double dist2=dot(d,d);
            if(a.escaped||b.escaped||dist2>=p.span*p.span){
                if(p.active&&!a.escaped&&!b.escaped){
                    double speed=dot(b.v-a.v,d)/std::sqrt(dist2);
                    result.rebound=(std::max)(result.rebound,speed);
                }
                p.active=false;
                continue;
            }
            const double length=std::sqrt(dist2),delta=p.span-length;
            if(!record(delta,(std::min)(a.r,b.r)))return result;
            auto& state=memory[j];
            if(!p.active){
                ++result.starts;
                result.recontacts+=p.seen;
                state.reset();p.active=true;p.seen=true;
            }
            ++contacts;
            const Vec normal=d*(1/length),tangent{-normal.y,normal.x};
            // Both moment arms end at the same point, including during overlap.
            const double u=a.r-.5*delta,v=b.r-.5*delta;
            const double vn=dot(a.v-b.v,normal),vt=dot(a.v-b.v,tangent)+u*a.w+v*b.w;
            double fn,ft;
            if constexpr(analytical){
                fn=(std::max)(0.,kn*delta+p.cn*vn);
                ft=shear(state.xi,vt,p.ct,fn,dt);
            }else{
                p.x[3]=delta/.000020;p.x[4]=vn;p.x[5]=vt;
                const auto y=state.step(p.x.data());
                if(!std::isfinite(y.fn)||!std::isfinite(y.ft)){result.status="nonfinite";return result;}
                fn=(std::max)(0.,fit::impact_detail::scale*y.fn);
                ft=std::clamp(fit::impact_detail::scale*y.ft,-mu*fn,mu*fn);
            }
            const Vec force=tangent*ft-normal*fn;
            a.force=a.force+force;b.force=b.force-force;
            a.torque+=u*ft;b.torque+=v*ft;
        }
        // Sample simultaneous pre-step states, then update velocities and positions.
        if(step<window*refinement)result.early.add(grains,floor,result.weight,contacts,ratio);
        if(step>=(duration-window)*refinement)result.late.add(grains,floor,result.weight,contacts,ratio);
        externalImpulse+=(floor-weight)*dt;
        double py=0;
        for(auto& a:grains)if(!a.escaped){
            a.v=a.v+a.force*(dt/a.m);a.w+=dt*a.torque/a.I;
            a.p=a.p+a.v*dt;
            if(!std::isfinite(a.p.x)||!std::isfinite(a.p.y)||!std::isfinite(a.w)){
                result.status="nonfinite";return result;
            }
            // Count each exit once. Never reinsert lost grains.
            if(a.p.y-a.r>=rim){
                a.escaped=true;++result.escapes;escapedMomentum+=a.m*a.v.y;
            }else py+=a.m*a.v.y;
        }
        result.balanceError=(std::max)(result.balanceError,std::abs(externalImpulse-py-escapedMomentum));
        ++result.steps;
        if(result.escapes==n){result.status="all_escaped";break;}
    }
    return result;
}
} // namespace bed_detail

template<class Model> void bed(const std::string& name,const Model& prototype,std::ostream& csv){
    using namespace bed_detail;
    auto digits=csv.precision();
    const auto r=run(prototype);
    const auto& a=r.early;const auto& b=r.late;
    csv<<std::setprecision(12)<<name<<','<<r.status<<','<<r.steps<<','<<n<<','<<r.escapes<<','<<r.weight*1e6;
    // Incomplete runs have no complete tail. Use empty fields for missing metrics.
    const bool early=a.count==window && a.particles>0;
    const bool late=r.steps==duration && b.count==window && b.particles>0;
    auto value=[&](bool present,double v){csv<<',';if(present)csv<<v;};
    value(early,1e9*a.ke/window);value(late,1e9*b.ke/window);
    value(early,std::sqrt(a.speed2/(std::max)(1,a.particles)));
    value(late,std::sqrt(b.speed2/(std::max)(1,b.particles)));
    value(late,std::sqrt(b.spin2/(std::max)(1,b.particles)));
    value(late,1e6*b.floor/window);
    value(late,b.floor/(window*r.weight));
    value(late,std::sqrt(b.dev2/window)/r.weight);
    csv<<','<<1e6*r.peakOverlap<<','<<r.peakRatio;
    value(late,b.peakRatio);
    csv<<','<<r.starts<<','<<r.recontacts<<','<<r.rebound;
    value(late,b.pairs/window);
    csv<<','<<r.balanceError<<'\n';
    csv.precision(digits);
}
} // namespace rest
