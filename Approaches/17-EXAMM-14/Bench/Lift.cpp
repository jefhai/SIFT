// Compare identical lifts through the existing public DLL interface.
// Build with the include path pointing at Sift/Approaches/17-EXAMM-14.
#define SIFT_TRIAL_LIBRARY
#include "Bench/Trial.cpp"
struct Record {uint32_t id; float x,y,z,r;};
static_assert(sizeof(Record)==20);
float approach(float now,float end,float speed){return now+clamp(end-now,-speed,speed);}
int wmain(int argc,wchar_t** argv)try{
    require(argc>=6,"Lift.exe ASSETS OUTPUT TRACE|EXAMM12|EXAMM13|EXAMM14|Grain SLATS auto|script|level|pass|slow [brakeFrames] [repeat] [steps]");
    Path root=argv[1], out=argv[2];
    string name=Path(argv[3]).string(),path=Path(argv[5]).string();
    int slots=_wtoi(argv[4]),brake=argc>=7?_wtoi(argv[6]):0,rep=argc>=8?_wtoi(argv[7]):1, ticks=argc>=9?_wtoi(argv[8]):8;
    require(slots>=5&&slots<=23&&brake>=0&&brake<=16&&brake%2==0&&ticks>0&&ticks<=10,"bad parameters");
    const Arm& m=models[name=="TRACE"?1:name=="EXAMM12"?13:name=="EXAMM13"?14:name=="EXAMM14"?15:0];
    require(name==m.name,"Unknown solver");
    bool script=path=="script";
    require(script||path=="auto"||path=="level"||path=="pass"||path=="slow","Unknown lift");
    require(path!="pass"||(!brake&&ticks==8),"pass is a 60 Hz control with no brake");
    require(!script||ticks==8,"script requires 8 ticks");
    int lower=script?42:int(ceil(480*.36/ticks)),start=script?74:lower+int(ceil(480*.44/ticks));
    int rise=script?26:int(round(480*(path=="slow"?.80:.40)/ticks));
    int top=start+rise+brake/2;
    string tag=name+"-"+to_string(slots)+"-"+path+"-"+to_string(brake)+"-"+to_string(rep)+"-"+to_string(ticks);
    filesystem::create_directories(out);
    require(!filesystem::exists(out/(tag+".csv")),"use fresh repeat ID");
    cout<<tag<<", apex frame "<<top<<endl;
    ofstream log(out/(tag+".csv")),raw(out/(tag+".bin"),ios::binary);
    log.exceptions(ios::badbit|ios::failbit);raw.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(12)<<"frame,ms,x,y,z,pitch,yaw,slots,step,offset,records,above75,above75_g,world_count\n";
    GPU gpu;
    Pose p{.085f,.092f,.012f,.22f,-.15f,slots};
    Session sim(root,gpu,m,p);
    vector<Grain> bed(N),a(N);
    gpu.read(bed);
    vector<Record> kept;
    uint64_t offset=0;
    for(int frame=1;frame<=top+int(ceil(480*.52/ticks));frame++){
        if(frame<=start){
            if(script)moveTool(p,frame-1);
            else{
                float dt=ticks/480.f;
                p.y=approach(p.y,.022f,.26f*dt);
                p.pitch=approach(p.pitch,.21f,1.78f*dt);
                float target=frame<=lower?-.050f:clamp(-.05f+(frame-lower)*.235f*dt,-.05f,.05f);
                float tx=frame<=lower?.085f:.085f-(target+.05f)*.19f;
                float dx=tx-p.x,dz=target-p.z;
                float fac=min(1.f,.29f*dt/max(1e-9f,hypotf(dx,dz)));
                p.x+=dx*fac;p.z+=dz*fac;
            }
        }else{
            float k=frame-start;
            // Constant speed until the last brake/2 nominal frames. Decelerate
            // linearly for brake frames, covering exactly the remaining distance.
            if(brake && k>rise-brake/2)k=rise-powf(float(max(0,top-frame)),2)/(2*brake);
            // In the pass control, cross the normal top at t=0 without stopping.
            k=min(k,float(rise+(path=="pass"?9:0)));
            if(script){
                p.y=.018f+(.125f-.018f)*(k/rise);
                p.pitch=.10f+(-.09f-.10f)*(k/rise);
            }else{
                p.y=.022f+(.126f-.022f)*(k/rise);
                p.pitch=approach(p.pitch,path=="level"?0.f:-.11f,1.78f*ticks/480.f);
            }
        }
        sim.pose=p;sim.drive(ticks);sim.verifySamples(frame*ticks);
        if(frame<top-int(ceil(.24*480/ticks)))continue;
        gpu.read(a);
        kept.clear();
        unsigned above=0;double elevated=0;
        for(unsigned i=0;i<N;i++){
            auto g=a[i];
            if(!isfinite(g.x+g.y+g.z)||g.r!=bed[i].r||g.r<=0)throw runtime_error("invalid position or changed radius");
            if(g.y>.075f){above++;elevated+=g.r*g.r*g.r*(1600000.*4*3.141592653589793/3.);}
            if(g.y<p.y-.03f||abs(g.x-p.x)>.111f||abs(g.z-p.z)>.111f)continue;
            kept.push_back({i,g.x,g.y,g.z,g.r});
        }
        raw.write(reinterpret_cast<const char*>(kept.data()),kept.size()*sizeof(Record));
        log<<frame<<','<<(frame-top)*ticks/480.*1000<<','<<p.x<<','<<p.y<<','<<p.z<<','<<p.pitch<<','<<p.yaw<<','<<slots<<','<<sim.verifySamples(frame*ticks)<<','<<offset<<','<<kept.size()<<','<<above<<','<<elevated<<','<<N<<endl;
        offset+=kept.size();
    }
    check(gpu.dev->GetDeviceRemovedReason(),"GPU error");
    cout<<"PASS "<<tag<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
