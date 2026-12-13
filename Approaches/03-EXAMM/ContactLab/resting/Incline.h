#pragma once
// A sphere moves vertically and rotates between two fixed vertical plates.
#include "../fitness/Impacts.h"
#include <array>
#include <ostream>
#include <string>

namespace rest {
namespace incline_detail {
using Teacher=fit::impact_detail::Teacher;
constexpr double kn=220., kt=121., zn=.15, zt=.065, mu=.50, g=9.80665;
constexpr int duration=20000, kick=7000, tail=4000;

struct Rig {
    double r,mass,inertia,weight,capacity,normal,compression,arm,damping,target,scaleV;
    Rig(int bin,double ratio){
        r=fit::impact_detail::radius(bin);
        mass=fit::impact_detail::mass(r);
        inertia=.4*mass*r*r;
        weight=g*mass;
        capacity=ratio;
        normal=ratio*weight/(2*mu);
        compression=normal/kn;
        arm=r-compression;
        damping=2*zt*std::sqrt(kt*mass);
        target=weight/(2*kt);
        scaleV=target*std::sqrt(2*kt/mass);
        if(!(arm>0 && ratio>1))throw std::invalid_argument("Invalid squeeze fixture");
    }
};

struct Result {
    const char* status="ok";
    double elapsed=0, peakDrop=0, peakSpin=0;
    int samples=0, clipped=0, tailClipped=0;
    double support=0,share=0,normal=0,speed=0,spin=0,surface=0,drop=0,dropError=0;
    bool settled=false;
};

template<class Model> Result solve(const Rig& c,const Model& prototype,int refinement=1,int length=duration){
    if(length<duration)throw std::invalid_argument("Short squeeze history");
    if(refinement!=1 && (!std::is_same_v<Model,Teacher> || refinement<1 || refinement>8))
        throw std::invalid_argument("Only the analytical law can be substepped");
    std::array<Model,2> contact{prototype,prototype};
    for(auto& model:contact)model.reset();
    const double dt=fit::impact_detail::dt/refinement;
    const int steps=length*refinement,window=tail*refinement;
    // The frozen sphere-pair API has no wall flag. Match the moving radius in
    // both radius slots, and use the infinite support limit for reduced mass.
    double x[11]={c.r/.0016,c.r/.0016,c.mass/.000013,c.compression/.000020,0,0,
                  kn/300.,kt/300.,zn/.25,zt/.25,mu};
    auto sq=[](double a){return a*a;};
    Result o;
    double y=0,v=0,w=0;
    for(int i=0;i<steps;i++){
        const bool late=i>=steps-window;
        double net=c.weight, torque=0;
        o.peakSpin=(std::max)(o.peakSpin,std::abs(w));
        for(int j=0;j<2;j++){
            // +y points down. The local tangent points up on the left and
            // down on the right. Torque is positive into the page.
            const double side=j?1.:-1., slip=side*v+c.arm*w;
            double n,trial;
            if constexpr(std::is_same_v<Model,Teacher>){
                n=kn*c.compression;
                trial=-kt*(contact[j].xi+dt*slip)-c.damping*slip;
            }else{
                x[5]=slip;
                auto f=contact[j].step(static_cast<const double*>(x));
                n=fit::impact_detail::scale*f.fn;
                trial=fit::impact_detail::scale*f.ft;
            }
            if(!std::isfinite(n)||!std::isfinite(trial)){
                o.status="nonfinite";return o;
            }
            n=(std::max)(0.,n);
            const double t=std::clamp(trial,-mu*n,mu*n);
            // A projected model can already have clipped the trial force.
            const bool clipped=t!=trial||std::abs(t)>=mu*n*(1.-1e-12);
            if constexpr(std::is_same_v<Model,Teacher>){
                auto& xi=contact[j].xi;
                xi=clipped?-(t+c.damping*slip)/kt:xi+slip*dt;
            }
            ++o.samples;o.clipped+=clipped;
            const double vertical=side*t;
            net+=vertical;
            torque+=c.arm*t;
            if(late){
                o.tailClipped+=clipped;
                o.share+=sq(1+2*vertical/c.weight);
                o.normal+=sq(n/c.normal-1);
                o.surface+=sq(slip);
            }
        }
        if(late){
            o.support+=sq(net/c.weight);
            o.drop+=y;o.dropError+=sq(y/c.target-1);
            o.speed+=sq(v);o.spin+=sq(w);
        }
        v+=dt*net/c.mass; w+=dt*torque/c.inertia;
        // Apply impulses before drift. The next slip sample then integrates
        // exactly the preceding drift, keeping shear history aligned with y.
        if(i==kick*refinement){
            v+=.28*c.scaleV;
            w+=.50*c.scaleV/c.arm;
        }
        y+=dt*v;
        o.elapsed=(i+1)*dt;
        if(!std::isfinite(y)||!std::isfinite(v)||!std::isfinite(w)){
            o.status="nonfinite";return o;
        }
        o.peakDrop=(std::max)(o.peakDrop,std::abs(y));
        o.peakSpin=(std::max)(o.peakSpin,std::abs(w));
        if(std::abs(y)>.5*c.r||std::abs(v)+std::abs(c.arm*w)>2.){
            o.status="runaway";return o;
        }
    }
    o.support=std::sqrt(o.support/window);
    o.share=std::sqrt(o.share/(2*window));
    o.normal=std::sqrt(o.normal/(2*window));
    o.speed=std::sqrt(o.speed/window);
    o.spin=std::sqrt(o.spin/window);
    o.surface=std::sqrt(o.surface/(2*window));
    o.drop/=window;
    o.dropError=std::sqrt(o.dropError/window);
    o.settled=!o.tailClipped && o.share<=.10 && o.normal<=.10 &&
              o.dropError<=.10 && o.surface<=.05*c.scaleV;
    return o;
}
} // namespace incline_detail

inline void inclineHeader(std::ostream& out){
    out<<"run,case,diameter_mm,compression_um,capacity_ratio,weight_uN,status,elapsed_ms,"
         "peak_drop_um,peak_spin_rad_s,sliding_fraction,tail_sliding_fraction,tail_support_rmse,"
         "tail_share_rmse,tail_normal_rmse,tail_speed_mm_s,tail_spin_rad_s,tail_surface_mm_s,"
         "tail_drop_um,target_um,tail_drop_rmse,settled\n";
}

template<class Model> void inclines(const std::string& name,const Model& prototype,std::ostream& out){
    const auto precision=out.precision(12);
    int id=0;
    for(int bin=0;bin<5;bin++)for(double ratio:{2.4,4.,8.}){
        const incline_detail::Rig c(bin,ratio);
        const auto r=incline_detail::solve(c,prototype);
        out<<name<<','<<id++<<','<<2e3*c.r<<','<<1e6*c.compression<<','<<ratio<<','<<1e6*c.weight
           <<','<<r.status<<','<<1e3*r.elapsed<<','<<1e6*r.peakDrop<<','<<r.peakSpin<<',';
        if(r.samples)out<<double(r.clipped)/r.samples;
        if(std::string(r.status)=="ok"){
            out<<','<<double(r.tailClipped)/(2*incline_detail::tail)<<','<<r.support<<','<<r.share
               <<','<<r.normal<<','<<1e3*r.speed<<','<<r.spin<<','<<1e3*r.surface<<','<<1e6*r.drop
               <<','<<1e6*c.target<<','<<r.dropError<<','<<int(r.settled)<<'\n';
        }else out<<",,,,,,,,,"<<1e6*c.target<<",,0\n";
    }
    out.precision(precision);
}
} // namespace rest
