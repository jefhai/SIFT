// Reuse identical capture, geometry and ID checks across the two releases.
#include "../../14-EXAMM-11/Air/Protocol.h"
namespace {
constexpr Arm variant12={"EXAMM12","15-EXAMM-12","EXAMM12.dll",-1};
Path scratch;
void verifyClock(Session& session,const Arm&){
    auto symbol=GetProcAddress(session.lib.get(),"Samples");
    require(symbol!=nullptr,"Missing Samples");
    session.samples=reinterpret_cast<decltype(session.samples)>(symbol);
    session.verifySamples(0);
}
}
// The same one-stroke scratch area is reused after the first CPU audit.
// Only diagnostic CSVs are published. Each capture gets its own CSV folder.
#define checkClock verifyClock
#define samplePath(directory,frame) samplePath(scratch,frame)
#define travelPath(directory,frame) travelPath(scratch,frame)
#define wmain archivedCold
#include "../../14-EXAMM-11/Air/Cold.cpp"
#undef wmain
#define wmain archivedCapture
#include "../../14-EXAMM-11/Air/Air.cpp"
#undef wmain
#define wmain archivedInspect
#include "../../14-EXAMM-11/Air/Inspect.cpp"
#undef wmain
#undef travelPath
#undef samplePath
#undef checkClock

namespace {
void columns(Cold& prep,vector<Grain>& bed){
    prep.members.clear();
    unsigned id=0;
    for(int n=0;n<6;n++)for(int k=0;k<3;k++)for(int j=0;j<4;j++){
        int height=heights[k+1];
        const int depths[]={2,5,8,12,18,22};
        int depth=depths[n];
        float y=height*.001f;
        for(int i=0;i<depth;i++){
            for(;id<N;id++){
                auto& p=bed[id];
                if(p.x>.205f&&abs(p.z)<.12f&&p.y-p.r>.044f&&p.r>.0009f&&p.r<.0011f)break;
            }
            require(id<N,"Insufficient donors");
            auto& p=bed[id];
            p.x=(n-2.5f)*.047f;
            p.z=(k*4+j-5.5f)*.020f;
            if(i)y+=p.r+bed[prep.members.back().id].r;
            p.y=y;
            prep.members.push_back({id,height,2,10*depth+j,i});
            ++id;
        }
    }
    require(prep.members.size()==804,"Column size mismatch");
    unsigned contacts=0;
    for(auto a:prep.members)for(auto b:prep.members)if(a.id<b.id){
        auto p=bed[a.id],q=bed[b.id];
        double gap=sqrt(dist(p,q))-p.r-q.r;
        require(gap>=-1e-7,"Initial column overlap");
        contacts+=gap<1e-7;
    }
    require(contacts==732,"Initial column contact count");
}
void cold(const Path& assets,const Path& out,bool extended,bool cpuOnly){
    Observations env(assets/"02-Grain"/"Bed.bin");
    auto original=env.bed;
    Cold seed(env.bed);
    if(extended){
        env.bed=original;
        columns(seed,env.bed);
    }
    cout<<seed.members.size()<<" IDs prepared"<<endl;
    if(cpuOnly)return;
    require(filesystem::create_directory(out),"Use fresh cold directory");
    vector<Arm> arms;
    if(extended)arms.push_back(airModels[2]);
    arms.push_back(variant12);
    for(auto model:arms)sandbox(assets,out,model,env.bed);
    ofstream trace(out/"drops.csv"),table(out/"cold.csv"),tail(out/"tail.csv");
    for(auto f:{&trace,&table,&tail}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(12);}
    trace<<"model,id,shape,height_mm,replica,index,frame,seconds,x0_mm,y0_mm,z0_mm,r_mm,x_mm,y_mm,z_mm,drop_mm,max_motion_um,clearance0_mm,reference_drop_mm,pre_impact,above_bed_all,suspended\n";
    table<<"model,frame,seconds,injected,above_bed_all,suspended,exact,singles,raft_members,stack_members,mean_drop_mm,reference_drop_mm,pre_impact_ids,pre_impact_rmse_mm\n";
    tail<<"model,id,shape,height_mm,y900_mm,y1000_mm,max_drift_um,clear_last100,still_last100\n";
    GPU gpu;
    for(auto& model:arms)evaluate(out,model,gpu,env,seed,trace,table,tail);
}
void withdrawal(const Path& assets,const Path& root,bool stress){
    Path out=root/(stress?"Shake":"Withdraw");
    scratch=root/"Snapshots";
    if(stress){
        require(filesystem::exists(root/"Withdraw"/"complete.txt")&&filesystem::is_directory(scratch),"Complete ordinary audit first");
    }else require(filesystem::create_directory(scratch),"Choose fresh scratch folder");
    require(filesystem::create_directory(out),"Choose a fresh audit folder");
    if(stress){ofstream tag(out/"shake.txt");tag<<"21 slats\n";}
    Observations env(assets/"02-Grain"/"Bed.bin");
    {
        GPU gpu;
        capture(assets,out,variant12,gpu,env,stress);
    }
    cout<<"GPU released. Beginning connectivity audit."<<endl;
    auto grounded=initialSupport(env.bed);
    ofstream table(out/"support.csv"),held(out/"windows.csv"),evidence(out/"frozen.csv");
    for(auto* f:{&table,&held,&evidence}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(11);}
    table<<"model,frame,seconds,above75,tray_connected,tool_only,detached,detached_above75,components,singletons,largest_component,clear5,detached_same_endpoints,same_above75,same_clear5\n";
    held<<"model,start,end,seconds,support_samples,motion_samples,still,still_above75,frozen_detached,detached_exact,isolated_all,clear5_frozen,clear5_exact,clear5_above75,clear5_mass_g,highest_clear5_mm,seed_detached,seed_detached_identical,initially_connected,offset_over_1mm,clear1_frozen,clear2_frozen,detached_above75,max_clearance_capped_mm,highest_detached_mm\n";
    evidence<<"model,frame,id,x_mm,y_mm,z_mm,radius_mm,max_drift_um,component_size,isolated_all,offset_from_seed_mm,initially_connected,min_clearance_capped_mm,clear5\n";
    arm(out/variant12.name,table,held,evidence,variant12.name,env.bed,grounded);
    table.close();held.close();evidence.close();
    ofstream(out/"complete.txt")<<"Connectivity audit complete\n";
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Check.exe APPROACHES RUN_ROOT check|cold|withdraw|shake");
    Path assets=filesystem::absolute(argv[1]),root=filesystem::absolute(argv[2]);
    wstring task=argv[3];
    auditCheck();
    if(task==L"check"||task==L"cold"){
        if(task==L"cold")require(filesystem::create_directories(root),"Choose a new run root");
        cold(assets,root/"Cold",false,task==L"check");
        cold(assets,root/"Long",true,task==L"check");
    }else if(task==L"withdraw"||task==L"shake")withdrawal(assets,root,task==L"shake");
    else throw runtime_error("Unknown mode");
    cout<<"PASS"<<endl;
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
