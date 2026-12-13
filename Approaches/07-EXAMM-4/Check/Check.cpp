// Reuse the archived hosts' public ABI driver and independent CPU grid.
// Rename only their command-line entry points and the scanner's float4 type.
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
constexpr Arm models[]={{"EXAMM2","04-EXAMM-2","EXAMM2.dll",-1},
                        {"EXAMM4","07-EXAMM-4","EXAMM4.dll",-1},
                        {"TRACE-Auto","05-TRACE","TRACE.dll",1}};
constexpr int lift=100,mid=160,endFrame=220;
Pose stroke(int path,int frame){
    // The straight path matches Research/ScoopWalls/Hold.cpp through release.
    int k=min(frame-1,99);
    Pose p=motion(path,k);
    float u=clamp((k-73)/26.f,0.f,1.f);
    p.y+=.001f*u;p.pitch-=.02f*u;p.slats=path?7:12;
    return p;
}
struct Scan {
    vector<float> um;
    uint64_t severe=0;
    double sum=0;
    explicit Scan(const vector<Grain>& p){
        Bed b(p.size());
        static_assert(sizeof(Grain)==sizeof(AuditGrain));
        memcpy(b.data(),p.data(),bytes);
        um.reserve(3*N);
        Grid(b).overlaps([&](Id,Id,double d,double rr){
            um.push_back(float(1e6*d));sum+=1e6*d;severe+=d>.5*rr;
        });
    }
    double p99(){
        if(um.empty())return 0;
        auto it=um.begin()+(um.size()*99+99)/100-1;
        nth_element(um.begin(),it,um.end());return *it;
    }
    void write(ostream& csv){
        csv<<','<<um.size()<<','<<(um.empty()?0.:sum/um.size())<<','<<p99()<<','<<severe;
    }
};
void trial(GPU& gpu,const Arm& model,const Path& root,const vector<Grain>& bed,
           int path,ostream& frames,ostream& summary){
    string label=string(model.name)+","+paths[path]+","+to_string(stroke(path,1).slats);
    cout<<"Running "<<label<<endl;
    Plugin api(root,model);
    unique_ptr<void,Plugin::Destroy> scene(api.open(gpu.output.Get(),api.dir.c_str()),api.destroy);
    if(!scene)throw runtime_error(api.bind<const char*(*)()>("Error")());
    if(api.substeps)api.substeps(scene.get(),model.policy);
    vector<Grain> p(N),held;
    api.drive(scene.get(),stroke(path,1),0);
    gpu.read(p);
    require(!memcmp(p.data(),bed.data(),bytes),"Initial state differs from EXAMM2 Bed.bin");
    double mass=0;
    for(auto& g:p){
        require(isfinite(g.r)&&g.r>0,"Invalid radius");
        mass+=1600.*4.*3.141592653589793/3.*g.r*g.r*g.r;
    }
    require(isfinite(mass)&&mass>0,"Invalid total mass");
    uint64_t eval=0,kept=0,slid=0,overflow=0;
    Telemetry t{};
    double total=0,liftZone=0,rms=0,dy=0,highRms=0;
    unsigned lifted=0,high=0,startHigh=0,remaining=0;
    unique_ptr<Scan> dig;
    for(int f=1;f<=endFrame;++f){
        const Pose pose=stroke(path,f);
        double ms=gpu.timed(api,scene.get(),pose);
        total+=ms;
        ContactStats c{};
        api.status(scene.get(),&t);api.contacts(scene.get(),&c);
        require(t.samples==unsigned(f)&&!t.dropped,"Missing controller observation");
        require(isfinite(t.grams)&&isfinite(t.forecast),"Nonfinite telemetry");
        require(c.retained<=c.evaluations&&c.sliding<=c.evaluations,"Contact counters inconsistent");
        eval+=c.evaluations;kept+=c.retained;slid+=c.sliding;overflow+=c.overflow;
        gpu.read(p);
        high=0;
        for(unsigned i=0;i<N;++i){
            const auto& g=p[i];
            if(!isfinite(g.x)||!isfinite(g.y)||!isfinite(g.z)||g.r!=bed[i].r)
                throw runtime_error("Invalid grain "+to_string(i)+" at frame "+to_string(f));
            high+=g.y>.075f;
        }
        frames<<label<<','<<f<<','<<ms<<','<<high<<','<<t.grams<<','<<t.forecast<<','<<t.passes
              <<','<<t.waits<<','<<c.evaluations<<','<<c.retained<<','<<c.sliding<<','<<c.overflow<<'\n';
        if(f==74)dig=make_unique<Scan>(p);
        if(f==lift){lifted=high;liftZone=t.grams;}
        if(f==mid){held=p;startHigh=high;}
    }
    scene.reset();
    check(gpu.dev->GetDeviceRemovedReason(),"D3D11 device lost");
    require(eval&&kept&&lifted,"Missing contact, retained history or lift activity");
    for(unsigned i=0;i<N;++i){
        const auto& a=held[i];const auto& b=p[i];
        rms+=dist(a,b);
        if(a.y>.075f){
            remaining+=b.y>.075f;
            highRms+=dist(a,b);
            dy+=b.y-a.y;
        }
    }
    rms=1000.*sqrt(rms/N);
    summary<<label<<','<<N<<','<<mass<<','<<endFrame<<','<<total<<','<<total/endFrame
           <<','<<eval<<','<<kept<<','<<100.*kept/eval<<','<<slid<<','<<overflow<<','<<t.passes
           <<','<<t.waits<<','<<lifted<<','<<liftZone<<','<<startHigh<<','<<high<<','<<remaining
           <<','<<t.grams<<','<<rms;
    if(startHigh)summary<<','<<1000.*sqrt(highRms/startHigh)<<','<<1000.*dy/startHigh;
    else summary<<",,";
    dig->write(summary);Scan(p).write(summary);summary<<endl;frames.flush();
    cout<<"Mean GPU ms/frame "<<total/endFrame<<", lifted "<<lifted<<", hold RMS mm "<<rms
        <<", reuse % "<<100.*kept/eval<<", overflow "<<overflow<<endl;
    if(overflow)cerr<<"WARNING "<<label<<" lost "<<overflow<<" history entries\n";
}
}
int wmain(int argc,wchar_t** argv)try{
    const wstring option=argc==4?argv[3]:L"";
    const bool trace=option==L"--trace"||option==L"--trace-reverse";
    require(argc==3||(argc==4&&(option==L"--baseline"||trace)),
            "Check.exe APPROACHES DEST [--baseline|--trace|--trace-reverse]");
    Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    require(!filesystem::exists(dest)||filesystem::is_empty(dest),"Use a fresh results directory");
    filesystem::create_directories(dest);
    selfTest();
    vector<Grain> bed(N);
    ifstream in(root/models[0].folder/"Bed.bin",ios::binary|ios::ate);
    require(in&&in.tellg()==bytes&&in.seekg(0).read(reinterpret_cast<char*>(bed.data()),bytes),"Invalid EXAMM2 bed");
    ofstream summary(dest/"summary.csv"),frames(dest/"frames.csv");
    for(auto stream:{&summary,&frames}){stream->exceptions(ios::badbit|ios::failbit);*stream<<setprecision(12);}
    summary<<"model,path,slats,grains,mass_kg,frames,gpu_ms,mean_gpu_ms,evaluations,retained,reuse_pct,"
             "sliding,overflow,passes,waits,lift_above75,lift_zone_g,mid_above75,end_above75,mid_still_above75,"
             "end_zone_g,hold_rms_mm,mid_cohort_rms_mm,mid_cohort_dy_mm";
    for(const char* phase:{"dig","end"})
        for(const char* name:{"pairs","mean_um","p99_um","over_50pct"})summary<<','<<phase<<'_'<<name;
    summary<<'\n';
    frames<<"model,path,slats,frame,gpu_ms,above75,zone_g,forecast_g,passes,waits,evaluations,retained,sliding,overflow\n";
    GPU gpu;
    int n=option==L"--baseline"?1:2;
    for(int path=0;path<2;path++)for(int i=0;i<n;i++){
        const int index=(i+path+int(option==L"--trace-reverse"))%n;
        trial(gpu,models[trace?2-index:index],root,bed,path,frames,summary);
    }
    summary.close();frames.close();
    cout<<"PASS "<<2*n<<" trials"<<endl;
    return 0;
}catch(const exception& e){cerr<<"Check failed: "<<e.what()<<endl;return 1;}
