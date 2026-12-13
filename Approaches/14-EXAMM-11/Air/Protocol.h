#pragma once
#define SIFT_TRIAL_LIBRARY
#include "../../13-EXAMM-10/Check/Trial.cpp"

namespace {
constexpr Arm airModels[]={
    {"EXAMM9","12-EXAMM-9","EXAMM9.dll",-1},
    {"EXAMM10","13-EXAMM-10","EXAMM10.dll",-1},
    {"EXAMM11","14-EXAMM-11","EXAMM11.dll",-1}
};
constexpr int timesAt[]={90,93,96,99,102,108,114,120,123,165,183,222,258,306,354,384,414,444,474};
constexpr int stopFrame=474;
constexpr int frozenStarts[]={90,102,354};
constexpr int frozenEnds[]={99,123,474};
// The shared host already checks EXAMM - 10. Attach the same counter for 11.
[[maybe_unused]] void checkClock(Session& session,const Arm& model){
    if(string(model.name)!="EXAMM11")return;
    auto symbol=GetProcAddress(session.lib.get(),"Samples");
    require(symbol!=nullptr,"EXAMM11.dll missing Samples");
    session.samples=reinterpret_cast<decltype(session.samples)>(symbol);
    session.verifySamples(0);
}
[[maybe_unused]] void commandAt(Pose& p,int frame,bool stress=false){
    if(frame<=184)moveTool(p,frame-1);
    else if(frame<=258)p.y=stress?.175f+.230f*((frame-184)/74.f):.125f+.280f*((frame-184)/74.f);
    else if(frame<=354)p.x=.066f+.384f*((frame-258)/96.f);
    if(stress && frame>74 && frame<=184){
        // Shake while rising, then again as the scoop tips. The middle
        // hold has a constant pose from F100 through F124.
        p.y=.018f+.157f*min(1.f,(frame-74)/26.f);
        double t=frame<=100?(frame-74)/26.:frame>124&&frame<=164?(frame-124)/40.:0.;
        int cycles=frame<=100?2:3;
        double phi=2*3.141592653589793*t;
        p.x=.066f+float(.015*sin(cycles*phi));
        p.z=.050f+float(.005*sin((cycles+1)*phi));
    }
}
[[maybe_unused]] Path samplePath(const Path& base,int f){return base/("F"+to_string(f)+".bin");}
[[maybe_unused]] Path travelPath(const Path& base,int f){return base/("travel"+to_string(f)+".bin");}
}
