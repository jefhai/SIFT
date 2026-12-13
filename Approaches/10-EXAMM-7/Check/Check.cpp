// Installed DLLs only. Reuse the public host and independent CPU geometry scanner.
#define wmain archived_graph_command
#include "../../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#undef near
#define main archived_geometry_command
#define Grain AuditGrain
#include "../../04-EXAMM-2/Dense3D/Geometry.cpp"
#undef Grain
#undef main

namespace {
constexpr int endFrame=220, liftFrame=100, midFrame=160, digFrame=74;
enum Model {Trace, Ex6, Ex7, Uniform, Unsplit, Models};
constexpr Arm solver[]={
    {"TRACE-Auto","05-TRACE","TRACE.dll",1},
    {"EXAMM6","09-EXAMM-6","EXAMM6.dll",1},
    {"EXAMM7","10-EXAMM-7","EXAMM7.dll",1},
    {"Uniform","10-EXAMM-7","EXAMM7.dll",1},
    {"Unsplit","10-EXAMM-7","EXAMM7.dll",0}
};
constexpr const char* strokes[]={"straight","tilt","arc"};
constexpr int nPaths=3;
Pose stroke(int path,int frame){
    // First two paths reproduce 07 Check. Stop motion at frame 100.
    int k=min(frame-1,99);
    Pose p=motion(path==2?2:path,k);
    float u=clamp((k-73)/26.f,0.f,1.f);
    p.y+=.001f*u;p.pitch-=.02f*u;p.slats=path?7:12;
    if(path==2){
        // A fresh return stroke from the far side with a curved sweep and 17 slats.
        float f=clamp((k-41)/32.f,0.f,1.f);
        p.x=.023f+.020f*sinf(3.14159265f*f)-.038f*f;
        p.yaw=3.14159265f-.34f+.70f*f-.20f*u;
        p.slats=17;
    }
    return p;
}
int order(int path,int repeat,int slot){
    // Each consecutive pair of repetitions is balanced in forward/reverse order.
    int offset=(path+(repeat-1)/2)%Models;
    return (offset+(repeat%2?slot:Models-1-slot))%Models;
}
void testSchedule(){
    selfTest();
    for(int path=0;path<nPaths;path++){
        Pose held=stroke(path,liftFrame);
        for(int f=1;f<=endFrame;f++){
            Pose p=stroke(path,f);
            require(p.slats==held.slats&&abs(p.x)<.11f&&p.y>.01f&&p.y<.15f&&abs(p.z)<.08f&&
                    isfinite(p.pitch)&&isfinite(p.yaw),"Invalid stroke");
            if(f>liftFrame)require(memcmp(&p,&held,sizeof(Pose))==0,"Hold pose changed");
        }
        for(int r=1;r<=19;r+=2){
            set<int> used;
            for(int slot=0;slot<Models;slot++){
                int m=order(path,r,slot);
                require(m>=0&&m<Models&&m==order(path,r+1,Models-1-slot),"Order mismatch");
                used.insert(m);
            }
            require(used.size()==Models,"Model not scheduled");
        }
    }
}
struct Overlap {
    size_t pairs=0;
    uint64_t severe=0;
    double p99=0,mean=0;
    explicit Overlap(const vector<Grain>& p){
        static_assert(sizeof(Grain)==sizeof(AuditGrain));
        Bed b(p.size());memcpy(b.data(),p.data(),p.size()*sizeof(Grain));
        vector<float> um;um.reserve(3*p.size());
        Grid(b).overlaps([&](Id,Id,double depth,double rr){
            um.push_back(float(depth*1e6));mean+=depth*1e6;severe+=depth>.5*rr;
        });
        pairs=um.size();
        if(pairs){
            auto it=um.begin()+(pairs*99+99)/100-1;
            nth_element(um.begin(),it,um.end());p99=*it;mean/=pairs;
        }
    }
    void write(ostream& s)const{s<<','<<pairs<<','<<mean<<','<<p99<<','<<severe;}
};
struct Output {
    ofstream frames,summary,profile;
    Output(const Path& folder,bool profiling):frames(folder/"frames.csv"),summary(folder/"summary.csv"){
        for(auto file:{&summary,&frames}){file->exceptions(ios::badbit|ios::failbit);*file<<setprecision(13);}
        string label="repeat,path,order,model,slats,";
        frames<<label<<"frame,gpu_ms,above75,zone_g,passes,waits,evaluations,retained,sliding,overflow,mean_y_mm\n";
        summary<<label<<"grains,mass_kg,frames,mean_gpu_ms,p95_gpu_ms,simulated_s_per_gpu_s,"
             "evaluations,retained,sliding,overflow,passes,waits,lift_above75,lift_zone_g,"
             "mid_above75,end_above75,mid_retained,hold_rms_mm,mid_dy_mm";
        for(const char* phase:{"dig","end"})
            for(const char* name:{"pairs","mean_um","p99_um","over_50pct"})summary<<','<<phase<<'_'<<name;
        summary<<'\n';
        if(profiling){
            profile.open(folder/"profile.csv");
            profile.exceptions(ios::badbit|ios::failbit);
            profile<<setprecision(13)<<"path,model,valid_frames,predict_grid_ms,solve_ms,extra_ms,observe_ms,copy_ms\n";
        }
    }
    void finish(){
        frames.close();summary.close();
        if(profile.is_open())profile.close();
    }
};
void provenance(const Path& dest,GPU& gpu,bool smoke){
    ComPtr<IDXGIDevice> dxgi;ComPtr<IDXGIAdapter> adapter;DXGI_ADAPTER_DESC desc{};
    check(gpu.dev.As(&dxgi),"DXGI device");
    check(dxgi->GetAdapter(&adapter),"DXGI adapter");
    check(adapter->GetDesc(&desc),"DXGI description");
    char name[512]={};
    require(WideCharToMultiByte(CP_UTF8,0,desc.Description,-1,name,sizeof name,nullptr,nullptr)>0,
            "Invalid GPU description");
    ofstream device(dest/"device.txt"),poses(dest/"strokes.csv");
    device.exceptions(ios::badbit|ios::failbit);poses.exceptions(ios::badbit|ios::failbit);
    device<<name<<"\nvendor="<<desc.VendorId<<"\ndevice="<<desc.DeviceId
          <<"\ndedicated_bytes="<<desc.DedicatedVideoMemory<<"\n";
    poses<<setprecision(10)<<"path,frame,x_m,y_m,z_m,pitch_rad,yaw_rad,slats\n";
    for(int path=0;path<(smoke?1:nPaths);path++)for(int f=1;f<=endFrame;f++){
        Pose p=stroke(path,f);
        poses<<strokes[path]<<','<<f<<','<<p.x<<','<<p.y<<','<<p.z<<','
             <<p.pitch<<','<<p.yaw<<','<<p.slats<<'\n';
    }
    device.close();poses.close();
}
using Toggle=void(*)(void*,int);
void controls(Plugin& api,void* scene,int model){
    if(api.substeps)api.substeps(scene,solver[model].policy);
    if(model>=Ex7)api.bind<Toggle>("Learned")(scene,model==Uniform?0:1);
}
void timedTrial(GPU& gpu,const Path& root,Observations& o,int path,int repeat,int slot,int model,Output& out){
    const Arm& arm=solver[model];
    string label=to_string(repeat)+","+strokes[path]+","+to_string(slot)+","+arm.name+","+to_string(stroke(path,1).slats);
    cout<<"Timing "<<label<<endl;
    Plugin api(root,arm);
    unique_ptr<void,Plugin::Destroy> scene(api.open(gpu.output.Get(),api.dir.c_str()),api.destroy);
    if(!scene)throw runtime_error(api.bind<const char*(*)()>("Error")());
    controls(api,scene.get(),model);
    api.drive(scene.get(),stroke(path,1),0);
    o.read(gpu,0);
    double mass=0;
    for(auto& g:o.bed)mass+=1600.*4.*3.141592653589793/3.*g.r*g.r*g.r;
    require(abs(mass-8.35780687692)<1e-7,"Unexpected bed mass");
    uint64_t eval=0,kept=0,slid=0,overflow=0;
    Telemetry t{};
    vector<double> ms;
    unsigned lifted=0,mid=0,high=0,retained=0;
    double liftZone=0,rms=0,dy=0,meanY=0;
    unique_ptr<Overlap> dig;
    for(int f=1;f<=endFrame;++f){
        ms.push_back(gpu.timed(api,scene.get(),stroke(path,f)));
        ContactStats c{};
        api.status(scene.get(),&t);api.contacts(scene.get(),&c);
        require(t.samples==unsigned(f)&&!t.dropped,"Missing controller observation");
        require(t.grams>=0&&t.grams<8358&&t.forecast>=0&&t.forecast<=800,"Invalid telemetry");
        require(c.retained<=c.evaluations&&c.sliding<=c.evaluations,"Inconsistent contact counts");
        eval+=c.evaluations;kept+=c.retained;slid+=c.sliding;overflow+=c.overflow;
        o.read(gpu,f);
        high=0;meanY=0;
        for(const auto& g:o.p){high+=g.y>.075f;meanY+=g.y;}
        meanY*=1000./N;
        if(f%25==0 || f==74 || f==220)
            cout<<"  "<<f<<" mean y (mm) "<<meanY<<" above "<<high<<" overflow "<<c.overflow<<endl;
        // A global collapse can preserve every ID and radius. Stop before
        // neighbours become so dense that the run exhausts the contact pool.
        require(meanY>20.,"Bed collapsed below the regression floor of 20 mm");
        out.frames<<label<<','<<f<<','<<ms.back()<<','<<high<<','<<t.grams<<','<<t.passes<<','<<t.waits
                  <<','<<c.evaluations<<','<<c.retained<<','<<c.sliding<<','<<c.overflow<<','<<meanY<<'\n';
        if(f==digFrame)dig=make_unique<Overlap>(o.p);
        if(f==liftFrame){lifted=high;liftZone=t.grams;}
        if(f==midFrame){mid=high;o.release=o.p;}
    }
    scene.reset();
    check(gpu.dev->GetDeviceRemovedReason(),"D3D11 device lost");
    require(eval&&kept&&lifted,"No contacts, retained history or lift");
    if(model==Ex7)require(!overflow,"Lost EXAMM - 7 contact history");
    if(model==Trace||model==Ex7||model==Uniform)require(t.passes>0,"Inactive Auto substeps");
    if(model==Unsplit)require(!t.passes,"Unexpected extra steps in control");
    for(unsigned i=0;i<N;i++){
        const auto& a=o.release[i];const auto& b=o.p[i];
        rms+=dist(a,b);
        if(a.y>.075f){retained+=b.y>.075f;dy+=b.y-a.y;}
    }
    double avg=accumulate(ms.begin(),ms.end(),0.)/ms.size();
    sort(ms.begin(),ms.end());
    auto& csv=out.summary;
    csv<<label<<','<<N<<','<<mass<<','<<endFrame<<','<<avg<<','<<ms[(ms.size()*95+99)/100-1]
       <<','<<1000./(60.*avg)<<','<<eval<<','<<kept<<','<<slid<<','<<overflow<<','<<t.passes<<','<<t.waits
       <<','<<lifted<<','<<liftZone<<','<<mid<<','<<high<<','<<retained<<','<<1000.*sqrt(rms/N)<<',';
    if(mid)csv<<1000.*dy/mid;
    dig->write(csv);Overlap(o.p).write(csv);csv<<endl;out.frames.flush();
    cout<<arm.name<<" mean ms "<<avg<<" dig p99 um "<<dig->p99<<" severe "<<dig->severe<<" overflow "<<overflow<<endl;
}
void profileTrial(GPU& gpu,const Path& root,Observations& o,int path,int model,Output& out){
    // Completely separate replay so instrumentation never contaminates a timed trial.
    cout<<"Profile "<<strokes[path]<<' '<<solver[model].name<<endl;
    const Arm& arm=solver[model];
    Plugin api(root,arm);
    unique_ptr<void,Plugin::Destroy> scene(api.open(gpu.output.Get(),api.dir.c_str()),api.destroy);
    if(!scene)throw runtime_error(api.bind<const char*(*)()>("Error")());
    controls(api,scene.get(),model);
    auto enable=api.bind<Toggle>("Profile");
    auto read=api.bind<void(*)(void*,double*)>("ReadProfile");
    api.drive(scene.get(),stroke(path,1),0);
    o.read(gpu,0);
    enable(scene.get(),1);
    for(int f=1;f<=endFrame;++f){
        Pose pose=stroke(path,f);
        api.drive(scene.get(),pose,8);
        o.read(gpu,f);
        api.drive(scene.get(),pose,0);
    }
    double totals[6]={};
    read(scene.get(),totals);
    enable(scene.get(),0);
    for(double x:totals)require(isfinite(x)&&x>=0,"Invalid kernel profile");
    require(totals[5]>0&&totals[5]<=endFrame&&totals[0]>0&&totals[1]>0,"No valid kernel profile");
    require(model==Unsplit?totals[2]==0:totals[2]>0,"Wrong substep profile mode");
    out.profile<<strokes[path]<<','<<arm.name<<','<<totals[5];
    for(int k=0;k<5;++k)out.profile<<','<<totals[k]/totals[5];
    out.profile<<endl;
}
} // namespace
int wmain(int argc,wchar_t** argv)try{
    testSchedule();
    if(argc==2&&wstring(argv[1])==L"--self-test"){
        cout<<"PASS CPU grid and paired schedule. No D3D11 device created."<<endl;return 0;
    }
    require(argc==5,"Check.exe ASSETS FRESH_DIRECTORY REPEATS [full|profile|smoke|screen]");
    const Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    const wstring mode=argv[4];
    int repeats=stoi(argv[3]);
    require(mode==L"full"||mode==L"profile"||mode==L"smoke"||mode==L"screen","Invalid mode");
    const bool profile=mode==L"profile",smoke=mode==L"smoke",screen=mode==L"screen";
    require(smoke||screen||(repeats>=2&&repeats<=40&&repeats%2==0),"Use 2 to 40 even repetitions");
    require(!filesystem::exists(dest)||filesystem::is_empty(dest),"Select a fresh directory");
    filesystem::create_directories(dest);
    Output out(dest,profile);
    Observations o(root/solver[Ex7].folder/"Bed.bin");
    GPU gpu;
    provenance(dest,gpu,smoke);
    if(smoke)timedTrial(gpu,root,o,0,1,0,Ex7,out);
    else if(screen){
        // Each release occupies each order slot once over the three strokes.
        constexpr int arms[]={Trace, Ex6, Ex7};
        for(int path=0;path<nPaths;++path)for(int slot=0;slot<3;++slot)
            timedTrial(gpu,root,o,path,1,slot,arms[(slot+path)%3],out);
    }
    else for(int r=1;r<=repeats;r++)for(int path=0;path<nPaths;++path)
        for(int slot=0;slot<Models;++slot)timedTrial(gpu,root,o,path,r,slot,order(path,r,slot),out);
    if(profile)for(int path=0;path<nPaths;++path)
        for(int model=Ex7;model<Models;++model)profileTrial(gpu,root,o,path,model,out);
    out.finish();
    cout<<"PASS "<<(smoke?1:screen?3*nPaths:repeats*nPaths*Models)<<" full-bed trials"<<endl;
    return 0;
}catch(const exception& e){cerr<<"Check failed: "<<e.what()<<endl;return 1;}
