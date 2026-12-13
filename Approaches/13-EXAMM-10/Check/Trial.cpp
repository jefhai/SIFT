// Same native GPU timestamps and particle readback checks as the graph study.
// Only the common DLL exports are required by the Grain baseline.
#define wmain archived_timing_host
#include "../../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#include <numeric>
#include "../../12-EXAMM-9/Check/Quality.cpp"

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
    {"EXAMM8","11-EXAMM-8","EXAMM8.dll",-1},
    {"EXAMM9","12-EXAMM-9","EXAMM9.dll",-1},
    {"EXAMM10","13-EXAMM-10","EXAMM10.dll",-1}
};
constexpr int frameCount=184,modelCount=int(size(models));
constexpr int focus[]={0,1,10,11};
static_assert(modelCount==12);
constexpr int samplesAt(int ticks){return ticks*5/6;}
static_assert(samplesAt(frameCount*8)==1226);

[[maybe_unused]] vector<int> sequence(bool focused,int repeat){
    vector<int> order;
    const int n=focused?int(size(focus)):modelCount;
    for(int slot=0;slot<n;slot++){
        int k=(3*repeat+slot)%n;
        order.push_back(focused?focus[k]:k);
    }
    return order;
}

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

struct Session {
    using Library=unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)>;
    Library lib{nullptr,FreeLibrary};
    decltype(Plugin::queue) queue=nullptr;
    Plugin::Draw draw=nullptr;
    uint64_t (*samples)(void*)=nullptr;
    // Read the host-side transition count only outside timing intervals.
    int verifySamples(int inputTicks)const{
        if(!samples)return 0;
        const auto actual=samples(world.get());
        require(actual==uint64_t(samplesAt(inputTicks)),
            "EXAMM10 phase mismatch at input tick "+to_string(inputTicks)+
            ", got "+to_string(actual)+" samples");
        return int(actual);
    }
    unique_ptr<void,Plugin::Destroy> world{nullptr,nullptr};
    Pose pose{.085f,.092f,.012f,.22f,-.15f,12};
    void drive(int steps){
        void* packet=queue(world.get(),&pose,steps);
        require(packet!=nullptr,"Failed to queue GPU step");
        draw(1,packet);
    }
    Session(const Path& root,GPU& gpu,const Arm& m,Pose initial={.085f,.092f,.012f,.22f,-.15f,12},int variant=-1):pose(initial){
        const auto folder=root/m.folder;
        lib.reset(LoadLibraryW((folder/m.dll).c_str()));
        require(bool(lib),string("Cannot load ")+m.dll);
        auto symbol=[&](const char* name){
            auto fn=GetProcAddress(lib.get(),name);
            require(fn!=nullptr,string("Missing export ")+name);
            return fn;
        };
        auto release=reinterpret_cast<Plugin::Destroy>(symbol("Destroy"));
        bool examm10=string(m.folder)=="13-EXAMM-10";
        if(examm10)samples=reinterpret_cast<decltype(samples)>(symbol("Samples"));
        queue=reinterpret_cast<decltype(Plugin::queue)>(symbol("Queue"));
        draw=reinterpret_cast<Plugin::Draw>(reinterpret_cast<void*(*)()>(symbol("Callback"))());
        require(draw!=nullptr,"Missing solver callback");
        if(variant>=0){
            require(examm10 && variant<=2,"Unknown model variant");
            using OpenVariant=void*(*)(ID3D11Buffer*,const wchar_t*,uint32_t);
            auto open=reinterpret_cast<OpenVariant>(symbol("OpenVariant"));
            world={open(gpu.output.Get(),folder.c_str(),uint32_t(variant)),release};
        }else{
            auto open=reinterpret_cast<decltype(Plugin::open)>(symbol("Open"));
            world={open(gpu.output.Get(),folder.c_str()),release};
        }
        if(!world)throw runtime_error(reinterpret_cast<const char*(*)()>(symbol("Error"))());
        drive(0);
        verifySamples(0);
        if(m.policy>=0)reinterpret_cast<decltype(Plugin::substeps)>(symbol("Substeps"))(world.get(),1);
        if(string(m.name)=="EXAMM5" || string(m.name)=="EXAMM6" || string(m.name)=="EXAMM7")
            reinterpret_cast<void(*)(void*,int)>(symbol("Learned"))(world.get(),1);
    }
};

[[maybe_unused]] void measure(const Path& root,GPU& gpu,Observations& obs,int repeat,int slot,
             const Arm& m,ostream& frames,ostream& summary,ostream& quality,ostream& host,const Path& out,int variant=-1){
    Session scene(root,gpu,m,{.085f,.092f,.012f,.22f,-.15f,12},variant);
    const double mass=validateBed(gpu,obs,0);
    const string label=string(m.name)+"-"+to_string(repeat);
    cout<<"Begin "<<label<<" slot "<<slot<<endl;
    vector<pair<string,Bed>> samples;
    vector<double> times;
    times.reserve(frameCount);
    samples.reserve(7);
    for(int f=0;f<frameCount;f++){
        moveTool(scene.pose,f);
        const auto t0=Clock::now();
        gpu.ctx->Begin(gpu.q[0].Get());gpu.ctx->End(gpu.q[1].Get());
        scene.drive(8);
        gpu.ctx->End(gpu.q[2].Get());gpu.ctx->End(gpu.q[0].Get());
        const auto t1=Clock::now();
        const auto span=gpu.wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
        const auto a=gpu.wait<UINT64>(1),b=gpu.wait<UINT64>(2);
        const auto t2=Clock::now();
        require(!span.Disjoint&&span.Frequency&&b>a,"Invalid GPU timing");
        const double ms=1000.*double(b-a)/span.Frequency;
        times.push_back(ms);
        frames<<m.name<<','<<repeat<<','<<slot<<','<<f+1<<','<<ms<<','<<scene.verifySamples(8*(f+1))<<'\n';
        host<<m.name<<','<<repeat<<','<<f+1<<','<<chrono::duration<double,milli>(t1-t0).count()<<','
            <<chrono::duration<double,milli>(t2-t0).count()<<','<<span.Frequency<<','<<a<<','<<b<<'\n';
        if(f==73||f==100||f==183||(repeat==1&&(f==0||f==16||f==41||f==123))){
            gpu.read(obs.p);
            for(unsigned i=0;i<N;i++){
                const auto& g=obs.p[i];
                if(!isfinite(g.x)||!isfinite(g.y)||!isfinite(g.z)||g.r!=obs.bed[i].r)
                    throw runtime_error(label+" invalid output at frame "+to_string(f+1)+" ID "+to_string(i));
            }
            samples.emplace_back("F"+to_string(1001+f).substr(1),metricBed(obs.p));
        }
    }
    scene.world.reset();
    check(gpu.dev->GetDeviceRemovedReason(),"Lost GPU");
    double mean=accumulate(times.begin(),times.end(),0.)/times.size();
    sort(times.begin(),times.end());
    summary<<m.name<<','<<repeat<<','<<slot<<','<<N<<','<<mass<<','<<frameCount<<','
           <<mean<<','<<times[(95*frameCount+99)/100-1]<<endl;
    frames.flush();host.flush();
    cout<<label<<" mean GPU ms "<<mean<<", checking "<<samples.size()<<" snapshots"<<endl;
    // No CPU geometry processing during timing. Store only the resulting CSV.
    const Bed bed=metricBed(obs.bed);
    History previous(bed);
    ofstream detail(out/(label+".csv"));
    detail.exceptions(ios::badbit|ios::failbit);
    detail<<qualityFields;
    for(auto& [tag,positions]:samples){
        ostringstream line;
        line<<setprecision(13);
        inspect(line,tag,bed,previous,std::move(positions));
        detail<<line.str();
        quality<<m.name<<','<<repeat<<','<<line.str();
    }
    detail.close();quality.flush();
}
}

#ifndef SIFT_TRIAL_LIBRARY
#include "TrialDense.h"
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Usage Trial.exe APPROACHES OUTPUT_FOLDER 0|focus1|focus3|1|3|variants|variants3|dense|denseNative10|dense10|dense9|denseTRACE|denseGrain|denseCheck");
    const auto root=filesystem::absolute(argv[1]),out=filesystem::absolute(argv[2]);
    wstring mode=argv[3];
    require(!filesystem::exists(out)||filesystem::is_empty(out),"Choose a fresh directory");
    Observations obs(root/models[0].folder/"Bed.bin");
    selfTest();
    filesystem::create_directories(out);
    if(mode.starts_with(L"dense"))return monitor(root,out,mode,obs);
    bool focused=mode==L"focus1" || mode==L"focus3";
    bool variants=mode==L"variants" || mode==L"variants3";
    require(variants||focused||mode==L"0"||mode==L"1"||mode==L"3","Unknown mode");
    int repeats=mode==L"variants"?1:mode.back()-L'0';
    GPU gpu;
    ofstream frames(out/"frames.csv"),summary(out/"summary.csv"),quality(out/"quality.csv"),host(out/"host.csv");
    for(auto stream:{&frames,&summary,&quality,&host}){
        stream->exceptions(ios::badbit|ios::failbit);
        *stream<<setprecision(13);
    }
    frames<<"model,repeat,slot,frame,gpu_ms,examm10_samples\n";
    host<<"model,repeat,frame,submit_ms,through_wait_ms,frequency_hz,start_tick,end_tick\n";
    summary<<"model,repeat,slot,grains,mass_kg,frames,mean_gpu_ms,p95_gpu_ms\n";
    quality<<"model,repeat,"<<qualityFields;
    auto run=[&](int repeat,int slot,int index){
        measure(root,gpu,obs,repeat,slot,models[index],frames,summary,quality,host,out);
    };
    if(!repeats)run(1,1,modelCount-1);
    int completed=!repeats;
    for(int r=0;r<repeats;r++){
        if(variants){
            constexpr const char* names[]={"Hybrid","DEM","MPM"};
            for(int i=0;i<3;i++){
                const int v=(r+i)%3;
                Arm m=models[11];m.name=names[v];
                measure(root,gpu,obs,r+1,i+1,m,frames,summary,quality,host,out,v);
                ++completed;
            }
            continue;
        }
        int slot=0;
        for(int model:sequence(focused,r)){
            run(r+1,++slot,model);
            ++completed;
        }
    }
    frames.close();summary.close();quality.close();host.close();
    cout<<"PASS "<<completed<<" runs of "<<frameCount<<" frames"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
#endif
