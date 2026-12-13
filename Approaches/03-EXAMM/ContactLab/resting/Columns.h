#pragma once
// Held-out gravity stacks. One independent recurrent state per contact.
#include "../fitness/Impacts.h"
#include <array>
#include <iomanip>
#include <ostream>
#include <string>

namespace rest {
inline void columnHeader(std::ostream& out){
    out<<"model,column,phase,layer,n_moving,lower_radius_mm,upper_radius_mm,upper_mass_mg,"
         "above_mass_mg,kn_n_m,top_uN,target_uN,target_um,steps,failed,openings,"
         "tail_open_fraction,tail_mean_uN,tail_force_rmse_rel,tail_mean_um,"
         "tail_compression_rmse_rel,tail_speed_rms_m_s,settled\n";
}
namespace column_detail {
constexpr double g=9.80665,dt=fit::impact_detail::dt;
constexpr int duration=20000,ramp=10000,tail=4000;
constexpr int sizes[3][7]={{2,5,3,0,4,0,0},{6,2,0,4,5,1,0},{1,4,6,2,0,3,5}};
struct Grain {
    double radius,mass,down=0,speed=0,net=0;
};
struct Contact {
    double above,kn,cn;
    std::array<double,11> x;
    bool active=false;
};
struct Window {
    int openings=0,openSamples=0;
    double sumF=0,sumD=0,errF=0,errD=0,speed2=0;
    void sample(double f,double d,double v,double targetF,double targetD){
        openSamples+=d<=0;
        sumF+=f;sumD+=d;
        errF+=(f-targetF)*(f-targetF);errD+=(d-targetD)*(d-targetD);
        speed2+=v*v;
    }
};
inline double rampFraction(int k){
    if(k>=ramp)return 1;
    // Zero slope and curvature at both ends to avoid an abrupt change in
    // acceleration of the quasi-static equilibrium configuration.
    double t=double(k)/ramp;
    return t*t*t*(10+t*(-15+6*t));
}
template<class Model> void stack(int id,const std::string& name,const Model& prototype,std::ostream& out){
    constexpr bool teacher=std::is_same_v<Model,fit::impact_detail::Teacher>;
    const int n=4+id;
    std::array<Grain,7> grains{};
    std::array<Contact,6> pairs{};
    std::vector<Model> states(n,prototype);
    for(int i=0;i<=n;++i){
        double r=fit::impact_detail::radius(sizes[id][i]);
        grains[i]={r,fit::impact_detail::mass(r)};
    }
    double total=0;
    std::mt19937 rng(761993u+id);
    auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
    for(int i=n-1;i>=0;--i){
        const auto& a=grains[i];const auto& b=grains[i+1];
        total+=b.mass;
        double m=a.mass*b.mass/(a.mass+b.mass);
        double kn=U(115,295),kt=kn*U(.42,.78),zn=U(.065,.19),zt=U(.018,.075),mu=U(.31,.72);
        pairs[i]={total,kn,2*zn*std::sqrt(kn*m),
                  {a.radius/.0016,b.radius/.0016,m/.000013,0,0,0,
                   kn/300,kt/300,zn/.25,zt/.25,mu}};
    }
    // Downward displacements from just-touching centre positions. The fixed
    // base has zero displacement. Initialize only once, never between phases.
    for(int i=0;i<n;++i)
        grains[i+1].down=grains[i].down+g*pairs[i].above/pairs[i].kn;
    bool failed=false;
    constexpr const char* labels[]={"gravity","loaded","unloaded"};
    for(int phase=0;phase<3;++phase){
        std::array<Window,6> windows{};
        double top=phase==1?total*g:0;
        int steps=0;
        for(int k=0;k<duration&&!failed;++k){
            for(int j=1;j<=n;++j)grains[j].net=grains[j].mass*g;
            double load=phase==0?0:total*g*(phase==1?rampFraction(k):1-rampFraction(k));
            grains[n].net+=load;
            // Assemble equal and opposite forces at the same pre-step state.
            for(int i=0;i<n;++i){
                auto& a=grains[i];auto& b=grains[i+1];
                auto& p=pairs[i];auto& memory=states[i];auto& w=windows[i];
                double d=b.down-a.down,v=b.speed-a.speed,f=0;
                if(d>0){
                    if(!p.active)memory.reset();
                    if constexpr(teacher)f=p.kn*d+p.cn*v;
                    else{
                        p.x[3]=d/.000020;p.x[4]=v;
                        f=fit::impact_detail::scale*memory.step(p.x.data()).fn;
                    }
                    if(!std::isfinite(f)){failed=true;break;}
                    f=(std::max)(0.,f);
                }else if(p.active)++w.openings;
                p.active=d>0;
                if(i>0)a.net+=f; // reaction on grain zero is absorbed by its fixture
                b.net-=f;
                if(k>=duration-tail){
                    double target=p.above*g+top;
                    w.sample(f,d,b.speed,target,target/p.kn);
                }
            }
            if(failed)break;
            for(int j=1;j<=n;++j){
                auto& b=grains[j];const auto& a=grains[j-1];
                b.speed+=dt*b.net/b.mass;
                b.down+=dt*b.speed;
                double d=b.down-a.down;
                if(!std::isfinite(d)||!std::isfinite(b.speed)||std::abs(b.speed)>2||
                   d>=(std::min)(a.radius,b.radius)||d<-.005){failed=true;break;}
            }
            if(!failed)++steps;
        }
        for(int i=0;i<n;++i){
            auto& a=grains[i];auto& b=grains[i+1];
            auto& p=pairs[i];auto& w=windows[i];
            double target=p.above*g+top,eq=target/p.kn;
            out<<name<<','<<id<<','<<labels[phase]<<','<<i<<','<<n<<','
               <<a.radius*1e3<<','<<b.radius*1e3<<','<<b.mass*1e6<<','<<p.above*1e6<<','
               <<p.kn<<','<<top*1e6<<','<<target*1e6<<','<<eq*1e6<<','<<steps<<','
               <<int(failed)<<','<<w.openings<<',';
            if(failed){out<<",,,,,,0\n";continue;}
            double ef=std::sqrt(w.errF/tail)/target,ed=std::sqrt(w.errD/tail)/eq;
            double vrms=std::sqrt(w.speed2/tail);
            bool settled=w.openSamples==0&&ef<=.10&&ed<=.10&&vrms<=.0001;
            out<<double(w.openSamples)/tail<<','<<1e6*w.sumF/tail<<','<<ef<<','
               <<1e6*w.sumD/tail<<','<<ed<<','<<vrms<<','<<int(settled)<<'\n';
        }
    }
}
} // namespace column_detail
template<class Model> void columns(const std::string& name,const Model& prototype,std::ostream& csv){
    auto digits=csv.precision();
    csv<<std::setprecision(12);
    for(int id=0;id<3;++id)column_detail::stack(id,name,prototype,csv);
    csv.precision(digits);
}
} // namespace rest
