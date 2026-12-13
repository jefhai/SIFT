// C++17 smoke test of the exported weights, independent of EXACT and D3D.
#include <Model.h>
#include "Stick.h"
#include "Incline.h"
#include "Pocket.h"
#include <iostream>
#include <iomanip>

namespace {
constexpr int steps=1000000;
// Use 100 ms as an early observation. Replaying its
// prefix from the same initial state leaves the long trajectory uninterrupted.
template<class M> void check(const std::string& name,const M& model){
    for(int i=0;i<3;++i){
        int bin=1+i*2;
        const double depth[]={.002,.020,.050};
        rest::pocket_detail::Pocket c(bin,depth[i]);
        auto early=rest::pocket_detail::solve(c,model,1,50000);
        auto end=rest::pocket_detail::solve(c,model,1,steps);
        bool ok=std::string(end.status)=="ok"&&std::string(early.status)=="ok";
        bool settled=ok && end.allThree>.99999 && end.residual<=.05 && end.speed<=.0001
                        && end.sinkError<=.10*(c.start.z-c.exact.z);
        std::cout<<name<<",pocket,"<<i<<','<<1e3*c.d<<','<<1e3*depth[i]<<",,"<<end.status<<','<<end.elapsed<<',';
        if(ok)std::cout<<1e6*early.sink<<','<<1e6*end.sink<<','<<1e9*(end.sink-early.sink)<<','
             <<1e3*end.speed<<','<<end.residual<<','<<end.sinkError/(c.start.z-c.exact.z);
        else std::cout<<",,,,,";
        std::cout<<','<<settled<<'\n';
    }
    for(int i=0;i<3;++i){
        const double capacity[]={2.6,4.6,7.6};
        rest::incline_detail::Rig c(2*i,capacity[i]);
        auto early=rest::incline_detail::solve(c,model,1,50000);
        auto end=rest::incline_detail::solve(c,model,1,steps);
        bool ok=std::string(end.status)=="ok"&&std::string(early.status)=="ok";
        std::cout<<name<<",squeeze,"<<i<<','<<2e3*c.r<<",,"<<capacity[i]<<','<<end.status<<','<<end.elapsed<<',';
        if(ok)std::cout<<1e6*early.drop<<','<<1e6*end.drop<<','<<1e9*(end.drop-early.drop)<<','
             <<1e3*end.surface<<','<<end.support<<','<<end.dropError;
        else std::cout<<",,,,,";
        std::cout<<','<<(ok&&end.settled)<<'\n';
    }
}
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    std::cout<<std::setprecision(12);
    if(std::string(argv[1])=="analytic")check("analytic",fit::impact_detail::Teacher{});
    else check(argv[1],rest::Stick<ContactModel>{});
}
