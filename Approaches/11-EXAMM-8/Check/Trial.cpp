// Same native GPU timestamps and particle readback checks as the graph study.
// Only the common DLL exports are required by the Grain baseline.
#define wmain archived_timing_host
#include "../../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#include <numeric>

namespace {
constexpr Arm models[]={
    {"Grain","02-Grain","Grain.dll",-1},
    {"TRACE","05-TRACE","TRACE.dll",1},
    {"EXAMM","03-EXAMM","EXAMM.dll",-1},
    {"EXAMM2","04-EXAMM-2","EXAMM2.dll",-1},
    {"EXAMM3","06-EXAMM-3","EXAMM3.dll",1},
    {"EXAMM4","07-EXAMM-4","EXAMM4.dll",-1},
    {"EXAMM5","08-EXAMM-5","EXAMM5.dll",1},
    {"EXAMM6","09-EXAMM-6","EXAMM6.dll",1},
    {"EXAMM7","10-EXAMM-7","EXAMM7.dll",1},
    {"EXAMM8","11-EXAMM-8","EXAMM8.dll",-1}
};
constexpr int frameCount=184,modelCount=int(size(models));

// DriveCheck in Assets/Scripts/Studio.cs operates on a persistent Pose.
void moveTool(Pose& p,int f){
    auto interpolate=[](float a,float b,float t){return a+(b-a)*t;};
    if(f<18)return;
    if(f<42){
        float t=(f-17)/24.f;
        p.y=interpolate(.092f,.025f,t);p.z=interpolate(.012f,-.050f,t);
    }else if(f<74){
        float t=(f-41)/32.f;
        p.x=interpolate(.085f,.066f,t);p.z=interpolate(-.05f,.05f,t);
        p.y=interpolate(.025f,.018f,t);p.pitch=interpolate(.22f,.10f,t);
    }else if(f<100){
        float t=(f-73)/26.f;
        p.y=interpolate(.018f,.125f,t);p.pitch=interpolate(.10f,-.09f,t);
    }else if(f>=124&&f<165)p.pitch=interpolate(-.09f,1.05f,(f-123)/41.f);
}
double validateBed(GPU& gpu,Observations& obs,int f){
    obs.read(gpu,f);
    double mass=0;
    unsigned above=0;
    for(const auto& g:obs.p){
        mass+=1600.*4.*3.141592653589793/3.*g.r*g.r*g.r;
        above+=g.y>.075f;
    }
    require(abs(mass-8.35780687692)<1e-7,"Mass differs from reference");
    if(f==101)require(above>0,"Scoop failed to lift any grains");
    return mass;
}

void measure(const Path& root,GPU& gpu,Observations& obs,int repeat,int slot,
             const Arm& m,ostream& frames,ostream& summary,const Path& captures){
    const auto folder=root/m.folder;
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> lib(
        LoadLibraryW((folder/m.dll).c_str()),FreeLibrary);
    require(bool(lib),string("Cannot load ")+m.dll);
    auto symbol=[&](const char* name){
        auto fn=GetProcAddress(lib.get(),name);
        require(fn!=nullptr,string("Missing export ")+name);
        return fn;
    };
    auto open=reinterpret_cast<decltype(Plugin::open)>(symbol("Open"));
    auto queue=reinterpret_cast<decltype(Plugin::queue)>(symbol("Queue"));
    auto draw=reinterpret_cast<Plugin::Draw>(reinterpret_cast<void*(*)()>(symbol("Callback"))());
    require(draw!=nullptr,"Missing solver callback");
    unique_ptr<void,Plugin::Destroy> world(open(gpu.output.Get(),folder.c_str()),
                                         reinterpret_cast<Plugin::Destroy>(symbol("Destroy")));
    if(!world)throw runtime_error(reinterpret_cast<const char*(*)()>(symbol("Error"))());
    Pose pose{.085f,.092f,.012f,.22f,-.15f,12};
    auto drive=[&](int steps){
        void* packet=queue(world.get(),&pose,steps);
        require(packet!=nullptr,"Failed to queue GPU step");
        draw(1,packet);
    };
    drive(0);
    if(m.policy>=0)reinterpret_cast<decltype(Plugin::substeps)>(symbol("Substeps"))(world.get(),1);
    if(string(m.name)=="EXAMM5" || string(m.name)=="EXAMM6" || string(m.name)=="EXAMM7")
        reinterpret_cast<void(*)(void*,int)>(symbol("Learned"))(world.get(),1);
    const double mass=validateBed(gpu,obs,0);
    auto snapshots=captures/(string(m.name)+"-"+to_string(repeat));
    filesystem::create_directories(snapshots);
    vector<double> times;
    for(int f=0;f<frameCount;f++){
        moveTool(pose,f);
        gpu.ctx->Begin(gpu.q[0].Get());gpu.ctx->End(gpu.q[1].Get());
        drive(8);
        gpu.ctx->End(gpu.q[2].Get());gpu.ctx->End(gpu.q[0].Get());
        const auto span=gpu.wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
        const auto a=gpu.wait<UINT64>(1),b=gpu.wait<UINT64>(2);
        require(!span.Disjoint&&span.Frequency&&b>a,"Invalid GPU timing");
        const double ms=1000.*double(b-a)/span.Frequency;
        times.push_back(ms);
        frames<<m.name<<','<<repeat<<','<<slot<<','<<f+1<<','<<ms<<'\n';
        if(f==0||f==16||f==41||f==73||f==100||f==123||f==frameCount-1){
            gpu.read(obs.p);
            float top=-10,low=10;
            unsigned high=0,changed=0,leaks=0;
            for(unsigned i=0;i<N;i++){
                auto g=obs.p[i];
                require(isfinite(g.x+g.y+g.z)&&g.r==obs.bed[i].r,"Invalid output");
                top=max(top,g.y);low=min(low,g.y);
                changed+=dist(g,obs.bed[i])>1e-6;
                high+=g.y>.075;
                leaks+=g.y<0||abs(g.x)>.250||abs(g.z)>.175;
            }
            if(repeat==1 || f==73 || f==100 || f==frameCount-1){
                cout<<m.name<<" F"<<f+1<<" range "<<low<<" .. "<<top<<" lifted "<<high
                    <<" changed "<<changed<<" outside "<<leaks<<" ms "<<ms<<endl;
                auto path=snapshots/("F"+to_string(1001+f).substr(1)+".bin");
                ofstream file(path,ios::binary);
                require(bool(file.write((char*)obs.p.data(),bytes)),"Cannot save snapshot");
            }
        }
    }
    world.reset();
    check(gpu.dev->GetDeviceRemovedReason(),"Lost GPU");
    double mean=accumulate(times.begin(),times.end(),0.)/times.size();
    sort(times.begin(),times.end());
    summary<<m.name<<','<<repeat<<','<<slot<<','<<N<<','<<mass<<','<<frameCount<<','
           <<mean<<','<<times[(95*frameCount+99)/100-1]<<endl;
    frames.flush();
    cout<<m.name<<" run "<<repeat<<" mean GPU ms "<<mean<<endl;
}
}

int wmain(int argc,wchar_t** argv)try{
    require(argc==4&&(wstring(argv[3])==L"0"||wstring(argv[3])==L"1"||wstring(argv[3])==L"3"),
            "Usage Trial.exe APPROACHES OUTPUT_FOLDER 0|1|3");
    const auto root=filesystem::absolute(argv[1]),out=filesystem::absolute(argv[2]);
    int repeats=stoi(argv[3]);
    require(!filesystem::exists(out)||filesystem::is_empty(out),"Choose a fresh directory");
    filesystem::create_directories(out);
    Observations obs(root/models[0].folder/"Bed.bin");
    GPU gpu;
    ofstream frames(out/"frames.csv"),summary(out/"summary.csv");
    for(auto stream:{&frames,&summary}){
        stream->exceptions(ios::badbit|ios::failbit);
        *stream<<setprecision(13);
    }
    frames<<"model,repeat,slot,frame,gpu_ms\n";
    summary<<"model,repeat,slot,grains,mass_kg,frames,mean_gpu_ms,p95_gpu_ms\n";
    if(!repeats)measure(root,gpu,obs,1,1,models[modelCount-1],frames,summary,out);
    for(int r=0;r<repeats;r++)for(int i=0;i<modelCount;i++)
        measure(root,gpu,obs,r+1,i+1,models[(r*3+i)%modelCount],frames,summary,out);
    frames.close();summary.close();
    cout<<"PASS "<<max(1,repeats*modelCount)<<" runs of "<<frameCount<<" frames"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
