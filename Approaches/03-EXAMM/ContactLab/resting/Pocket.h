#pragma once
// Independent three-support test. All dimensions in SI except CSV output.
#include "../fitness/Impacts.h"
#include <array>
#include <iomanip>
#include <ostream>
#include <string>

namespace rest {
namespace pocket_detail {
using Teacher=fit::impact_detail::Teacher;
constexpr double kn=220., zn=.15, gravity=9.80665;
struct V {
    double x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double s)const{return {x*s,y*s,z*s};}
    double square()const{return x*x+y*y+z*z;}
    double length()const{return std::sqrt(square());}
};
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}

struct Pocket {
    double d,mass,weight,damping;
    std::array<V,3> anchors;
    V start,load,exact;
    std::array<double,3> shares{};
    Pocket(int bin,double depth){
        d=2*fit::impact_detail::radius(bin);
        mass=fit::impact_detail::mass(.5*d);
        weight=gravity*(mass+960.*depth*(.25*3.14159265358979323846*d*d));
        damping=2*zn*std::sqrt(kn*mass);
        const double arm=d/std::sqrt(3.);
        anchors={V{arm,0,0},V{-.5*arm,.5*d,0},V{-.5*arm,-.5*d,0}};
        start={0,0,d*std::sqrt(2./3.)};
        load=V{.08,.03,-1}*weight;
        equilibrium();
    }

    // Solve the fully loaded, three-contact analytical equilibrium independently
    // of time integration. Columns are the negative force Jacobian.
    void equilibrium(){
        exact=start;
        for(int k=0;k<12;k++){
            V net=load;
            std::array<V,3> K{};
            for(int j=0;j<3;j++){
                V r=exact-anchors[j];
                double l=r.length(),delta=d-l;
                if(k>0 && !(delta>0))throw std::logic_error("Unloaded analytical support");
                V n=r*(1/l), f=n*(kn*delta);
                net=net+f;
                shares[j]=f.z/weight;
                auto column=[&](V e){return (n*(dot(n,e)*d)-e*delta)*(kn/l);};
                K[0]=K[0]+column({1,0,0});K[1]=K[1]+column({0,1,0});K[2]=K[2]+column({0,0,1});
            }
            if(net.length()<weight*1e-9)return;
            double det=dot(K[0],cross(K[1],K[2]));
            if(!(det>0))throw std::logic_error("Singular pocket stiffness");
            exact=exact+V{dot(net,cross(K[1],K[2])),dot(net,cross(K[2],K[0])),
                          dot(net,cross(K[0],K[1]))}*(1/det);
        }
        throw std::logic_error("Pocket equilibrium did not converge");
    }
};

struct Outcome {
    const char* status="ok";
    double elapsed=0, peak=0;
    int reentries=0;
    double speed=0,ripple=0,residual=0,allThree=0;
    std::array<double,3> shares{};
    double shareMae=0,sink=0,sinkError=0;
};

template<class Model> Outcome solve(const Pocket& c,const Model& prototype,int refinement=1,int length=16000){
    if(length<16000)throw std::invalid_argument("Short support history");
    if(refinement!=1 && (!std::is_same_v<Model,Teacher> || refinement<1 || refinement>8))
        throw std::invalid_argument("Only the analytical law can be substepped");
    const double dt=2e-6/refinement;
    const int steps=length*refinement, tail=4000*refinement;
    const double inv=1./tail;
    std::array<Model,3> pair{prototype,prototype,prototype};
    for(auto& model:pair)model.reset();
    bool active[3]{},seen[3]{};
    Outcome o;
    V p=c.start,v{};
    double low=1.,high=-1.;
    double x[11]={c.d/.0032,c.d/.0032,c.mass/.000013,0,0,0,
                  kn/300.,.55*kn/300.,zn/.25,.05/.25,.50};
    for(int i=0;i<steps;i++){
        o.elapsed=i*dt;
        V force=i<4000*refinement?V{0,0,-c.weight}:c.load;
        double support[3]{};
        for(int j=0;j<3;j++){
            const V d=p-c.anchors[j];
            const double len=d.length(), delta=c.d-len;
            if(!i || delta<=0){ // all three are exactly tangent at t=0
                if(active[j]){pair[j].reset();active[j]=false;}
                continue;
            }
            o.peak=(std::max)(o.peak,delta);
            if(delta>.1*c.d){o.status="overlap";return o;}
            if(!active[j]){
                if(seen[j])++o.reentries;
                active[j]=seen[j]=true;
            }
            const V n=d*(1/len);
            const double approach=-dot(v,n);
            double fn;
            if constexpr(std::is_same_v<Model,Teacher>)fn=kn*delta+c.damping*approach;
            else{
                x[3]=delta/.000020;x[4]=approach;
                fn=.032*pair[j].step(static_cast<const double*>(x)).fn;
            }
            if(!std::isfinite(fn)){o.status="nonfinite";return o;}
            fn=(std::max)(0.,fn);
            force=force+n*fn;
            support[j]=n.z*fn/c.weight;
        }
        // Observe all three reactions and the state at the same instant.
        if(i>=steps-tail){
            low=(std::min)(low,p.z);high=(std::max)(high,p.z);
            o.speed+=v.square()*inv;
            o.residual+=force.square()/(c.weight*c.weight)*inv;
            o.allThree+=(support[0]>0 && support[1]>0 && support[2]>0)*inv;
            o.sink+=(c.start.z-p.z)*inv;
            for(int j=0;j<3;j++){
                o.shares[j]+=support[j]*inv;
                o.shareMae+=std::abs(support[j]-c.shares[j])*inv/3;
            }
        }
        v=v+force*(dt/c.mass);
        p=p+v*dt;
        o.elapsed=(i+1)*dt;
        if(!std::isfinite(p.square()+v.square())){o.status="nonfinite";return o;}
        if((p-c.start).length()>.25*c.d){o.status="escape";return o;}
    }
    o.speed=std::sqrt(o.speed);o.ripple=high-low;o.residual=std::sqrt(o.residual);
    o.sinkError=std::abs(o.sink-(c.start.z-c.exact.z));
    return o;
}
} // namespace pocket_detail

inline void pocketHeader(std::ostream& csv){
    csv<<"run,case,diameter_mm,depth_mm,load_mN,status,elapsed_ms,peak_um,reentries,"
          "tail_speed_mm_s,tail_ripple_um,tail_residual,tail_all_three,share_a,share_b,share_c,"
          "share_mae,sink_um,sink_error_um\n";
}
template<class Model> void pockets(const std::string& name,const Model& prototype,std::ostream& csv){
    const auto precision=csv.precision(12);
    int index=0;
    for(int bin:{1,3,4})for(int depth:{0,5,25,45}){
        pocket_detail::Pocket c(bin,.001*depth);
        const auto r=pocket_detail::solve(c,prototype);
        csv<<name<<','<<index++<<','<<c.d*1000<<','<<depth<<','<<c.weight*1000<<','<<r.status
           <<','<<r.elapsed*1000<<','<<r.peak*1e6<<','<<r.reentries;
        if(std::string(r.status)=="ok"){
            csv<<','<<r.speed*1000<<','<<r.ripple*1e6<<','<<r.residual<<','<<r.allThree;
            for(double f:r.shares)csv<<','<<f;
            csv<<','<<r.shareMae<<','<<r.sink*1e6<<','<<r.sinkError*1e6;
        }else csv<<",,,,,,,,,,";
        csv<<'\n';
    }
    csv.precision(precision);
}
} // namespace rest
