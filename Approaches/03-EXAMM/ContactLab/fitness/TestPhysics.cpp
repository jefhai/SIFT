// Standalone regression checks. Compile without fast-math.
#include "Impacts.h"
#include "../evolution/Model.h"
#define ContactModel ShortContactModel
#include "../short/Model.h"
#undef ContactModel
#include <cstdio>
#include <limits>
#include <thread>

namespace {
void require(bool ok,const char* message){
    if(!ok)throw std::runtime_error(message);
}
struct Fault {
    double f;
    void reset(){}
    ContactModel::Force step(const double*){return {f,f};}
};
template<class M> fit::Metrics check(M& model,int split,const char* name){
    auto m=fit::evaluate(model,split);
    std::printf("%d %6s %.5f %.5f %.5f %d %d %.5f %.6f %.8f %.6f\n",
        split,name,m.energy,m.penetration,m.stability,m.failures,m.gains,
        m.worstRatio,m.peakUm,m.velocityError,m.spinError);
    require(m.n==(split==0?12:128),"suite size");
    return m;
}
void original(const fit::Metrics& m,int failed,int gains,double peak,double dv,double dw){
    require(m.failures==failed && m.gains==gains,"archived outcomes");
    require(std::abs(m.peakUm-peak)<1e-7 && std::abs(m.velocityError-dv)<1e-9
            && std::abs(m.spinError-dw)<1e-7,"archived separation diagnostics");
}
}
int main() try{
    fit::impact_detail::Teacher teacher;
    ContactModel a;
    ShortContactModel b;
    std::puts("split model  energy  penetration stability failures gains worstR peakUm dv dw");
    for(int i=0;i<3;i++){
        auto x=check(teacher,i,"ref");
        require(x.failures==0 && x.gains==0 && x.energy==0 && x.penetration==0
                && x.stability==0,"analytical reference");
        auto y=check(a,i,"955");
        auto z=check(b,i,"965");
        if(i==2){
            original(y,7,1,142.832624043,.0352538302932,60.1603079225);
            original(z,0,16,38.9751722425,.0312043171678,69.8811417194);
        }
        fit::Metrics u;
        std::thread worker([&](){
            ShortContactModel fresh;
            u=fit::evaluate(fresh,i);
        });
        worker.join();
        require(u.energy==z.energy && u.penetration==z.penetration && u.stability==z.stability,
                "independent thread changed scores");
    }
    for(double f:{std::numeric_limits<double>::quiet_NaN(),1e100,0.}){
        Fault fault{f};
        auto m=check(fault,0,std::isnan(f)?"nan":(f?"huge":"zero"));
        require(m.failures==m.n && m.energy==5 && m.stability==5 && m.penetration==5,
                "failed model received credit");
    }
    std::puts("Impact checks passed.");
    return 0;
}catch(const std::exception& e){
    std::fprintf(stderr,"Impact check failed: %s\n",e.what());
    return 1;
}
