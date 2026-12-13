#pragma once
#include "Loads.h"

namespace rest {
// Post-selection experiment. Preserve the EXAMM normal law. At low slip,
// the admissible tangential force collapses onto a stored spring reaction.
// At finite speed the learned force chooses the level of dissipative shear.
template<class Network> struct Stick {
    Network net;
    double xi=0;
    void reset(){net.reset();xi=0;}
    auto step(const double* x){
        auto y=decode(x,net.step(x),true);
        const double kt=x[7]*300.,vt=x[5],m=x[2]*.000013;
        const double ct=.5*x[9]*std::sqrt(kt*m);
        const double limit=.032*y.fn*x[10];
        if(!(limit>0)){xi=0;y.ft=0;return y;}
        xi+=fit::impact_detail::dt*vt;
        const double elastic=-kt*xi,d=-ct*vt;
        const double half=.5*std::abs(d);
        const double damp=std::clamp(.032*y.ft-elastic,d-half,d+half);
        const double trial=elastic+damp;
        const double shear=std::clamp(trial,-limit,limit);
        if(trial!=shear)xi=(damp-shear)/kt;
        y.ft=shear/.032;
        return y;
    }
};
} // namespace rest
