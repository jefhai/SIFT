// x64 host for the actual scene DLLs. No private solver or Unity state.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include "../../Shared.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>

namespace {
using namespace std;
using Microsoft::WRL::ComPtr;
using Clock=chrono::steady_clock;
using Path=filesystem::path;
constexpr unsigned N=1850398,bytes=N*sizeof(Grain);
struct Telemetry {float grams,forecast;int level;unsigned passes,samples,dropped,waits;};
struct ContactStats {unsigned evaluations,retained,sliding,overflow;};
static_assert(sizeof(void*)==8&&sizeof(Telemetry)==28&&sizeof(ContactStats)==16);
struct Arm {const char *name,*folder,*dll;int policy;};
constexpr Arm arms[]={
    {"baseline","04-EXAMM-2","EXAMM2.dll",-1},
    {"trace","05-TRACE","TRACE.dll",0},
    {"examm3","06-EXAMM-3","EXAMM3.dll",0},
    {"trace-half","05-TRACE","TRACE.dll",1},
    {"examm3-half","06-EXAMM-3","EXAMM3.dll",1}
};
constexpr const char *paths[]={"straight","tilt","reverse"};
void require(bool ok,const string& msg){if(!ok)throw runtime_error(msg);}
void check(HRESULT result,const char* msg){
    if(FAILED(result)){cerr<<"D3D11 HRESULT 0x"<<hex<<result<<dec<<endl;throw runtime_error(msg);}
}
struct Plugin {
    using Draw=void(__stdcall*)(int,void*);
    using Destroy=void(*)(void*);
    Path dir;
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> dll;
    template<class F> F bind(const char* name){
        auto p=GetProcAddress(dll.get(),name);
        if(!p)throw runtime_error(string("Missing export ")+name);
        return reinterpret_cast<F>(p);
    }
    void* (*open)(ID3D11Buffer*,const wchar_t*);
    void* (*queue)(void*,const Pose*,int);
    Draw callback;
    Destroy destroy;
    void (*status)(void*,Telemetry*);
    void (*contacts)(void*,ContactStats*);
    void (*substeps)(void*,int)=nullptr;
    Plugin(const Path& root,const Arm& arm):dir(root/arm.folder),
        dll(LoadLibraryW((dir/arm.dll).c_str()),FreeLibrary){
        if(!dll)throw system_error(int(GetLastError()),system_category(),arm.dll);
        open=bind<decltype(open)>("Open");
        queue=bind<decltype(queue)>("Queue");
        callback=reinterpret_cast<Draw>(bind<void*(*)()>("Callback")());
        require(callback!=nullptr,"Missing render callback");
        destroy=bind<Destroy>("Destroy");
        status=bind<decltype(status)>("Status");
        contacts=bind<decltype(contacts)>("Contacts");
        if(arm.policy>=0)substeps=bind<decltype(substeps)>("Substeps");
    }
    void drive(void* scene,const Pose& p,int steps){
        void* packet=queue(scene,&p,steps);
        require(packet!=nullptr,"Null packet");callback(1,packet);
    }
};

struct GPU {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> output,staging;
    ComPtr<ID3D11Query> q[3];
    GPU(){
        D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,
              D3D11_SDK_VERSION,&dev,nullptr,&ctx),"Hardware D3D11 device required");
        ComPtr<IDXGIDevice> dxgi;ComPtr<IDXGIAdapter> adapter;DXGI_ADAPTER_DESC desc{};
        check(dev.As(&dxgi),"DXGI device");
        check(dxgi->GetAdapter(&adapter),"DXGI adapter");
        check(adapter->GetDesc(&desc),"DXGI adapter description");
        wcout<<L"D3D11 device "<<desc.Description<<endl;
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=bytes;d.StructureByteStride=sizeof(Grain);
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_UNORDERED_ACCESS|D3D11_BIND_SHADER_RESOURCE;
        check(dev->CreateBuffer(&d,nullptr,&output),"Output buffer");
        d={};d.ByteWidth=bytes;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&staging),"Staging buffer");
        for(int i=0;i<3;++i){
            D3D11_QUERY_DESC query{i?D3D11_QUERY_TIMESTAMP:D3D11_QUERY_TIMESTAMP_DISJOINT,0};
            check(dev->CreateQuery(&query,&q[i]),"Timestamp query");
        }
    }
    template<class T>T wait(int i){
        auto until=Clock::now()+chrono::seconds(20);
        T result{};
        for(;;){
            HRESULT hr=ctx->GetData(q[i].Get(),&result,sizeof(result),0);
            if(hr==S_OK)return result;
            check(hr,"Reading GPU timestamp");
            require(Clock::now()<until,"GPU query timeout");this_thread::yield();
        }
    }
    double timed(Plugin& api,void* scene,const Pose& p){
        ctx->Begin(q[0].Get());ctx->End(q[1].Get());
        api.drive(scene,p,8);
        ctx->End(q[2].Get());ctx->End(q[0].Get());
        auto span=wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
        auto a=wait<UINT64>(1),b=wait<UINT64>(2);
        require(!span.Disjoint&&span.Frequency&&b>a,"Unusable GPU timestamp span");
        // Consume the completed observation, outside the GPU interval.
        api.drive(scene,p,0);
        return 1000.*double(b-a)/span.Frequency;
    }
    void read(vector<Grain>& dest){
        ctx->CopyResource(staging.Get(),output.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Position readback");
        memcpy(dest.data(),map.pData,bytes);ctx->Unmap(staging.Get(),0);
    }
};

// Same path and floating point operation order as Dense3D/Bench.cpp.
Pose motion(int path,int f){
    auto ramp=[=](int a,int b){return clamp(float(f-a)/(b-a),0.f,1.f);};
    float down=ramp(17,41),sweep=ramp(41,73),lift=ramp(73,99),tip=ramp(123,164);
    float side=path==1?-.078f:path==2?-.015f:.085f;
    float u=path==2?-1.f:1.f;
    float y=.092f-.067f*down-.007f*sweep+.107f*lift;
    float pitch=.22f-.12f*sweep-.19f*lift+1.14f*tip;
    float yaw=path==1?.36f-.73f*sweep+.25f*lift:-.15f;
    if(path==2)yaw+=3.14159265f;
    return {side+(path==1?.044f:-.019f)*sweep,y,u*(.012f-.062f*down+.10f*sweep),pitch,yaw,12};
}
double sq(double v){return v*v;}
double dist(const Grain& a,const Grain& b){return sq(a.x-b.x)+sq(a.y-b.y)+sq(a.z-b.z);}
struct Observations {
    vector<Grain> bed,p,previous,release;
    explicit Observations(const Path& file):bed(N),p(N),previous(N),release(N){
        ifstream in(file,ios::binary|ios::ate);
        require(in&&in.tellg()==bytes&&in.seekg(0).read(reinterpret_cast<char*>(bed.data()),bytes),"Invalid Bed.bin");
        for(const auto& b:bed)require(b.r>.00054f&&b.r<.00154f,"Invalid bed radius");
    }
    void read(GPU& gpu,int frame){
        gpu.read(p);
        // Check every output ID every frame, including intermediate poses.
        for(unsigned i=0;i<N;i++){
            const auto& a=p[i];
            if(!(abs(a.x)<.252f&&abs(a.z)<.177f&&a.y>=0&&a.y<.5f&&a.r==bed[i].r))
                throw runtime_error("Invalid position or radius at frame "+to_string(frame)+" grain "+to_string(i));
        }
        if(!frame){
            require(memcmp(p.data(),bed.data(),bytes)==0,"Starting state differs from reference bed");
            previous=bed;
        }
    }
    void snapshot(int frame,const Path& captures,const string& label,ostream& csv){
        double mass=0,mean=0,com=0,top=0,step=0,hold=0,peak=0,initial=0;
        unsigned high=0,moved=0,drifting=0,changed=0;
        for(unsigned i=0;i<N;i++){
            const auto& a=p[i];
            double r=a.r,m=1600.*4.*3.141592653589793/3*r*r*r;
            mass+=m;mean+=a.y;com+=a.y*m;top=max(top,double(a.y));high+=a.y>.075f;
            double ds=dist(a,previous[i]),db=dist(a,bed[i]);
            step+=ds;moved+=ds>1e-8;initial+=db;changed+=db>1e-8;
            if(frame>184){
                double dh=dist(a,release[i]);hold+=dh;drifting+=dh>1e-8;peak=max(peak,dh);
            }
        }
        require(abs(mass-8.35780687692)<1e-7,"Unexpected total grain mass");
        if(frame==184)release=p;
        if(frame==74||frame==244){
            const auto file=captures/(label+"-"+to_string(frame)+".bin");
            require(!filesystem::exists(file),"Snapshot already exists");
            ofstream raw(file,ios::binary);raw.exceptions(ios::badbit|ios::failbit);
            raw.write(reinterpret_cast<const char*>(p.data()),bytes);raw.close();
        }
        csv<<N<<','<<mass<<','<<mean*1000/N<<','<<com*1000/mass<<','<<top*1000<<','<<high<<','
           <<1000*sqrt(step/N)<<','<<moved<<','<<1000*sqrt(hold/N)<<','<<drifting<<','<<1000*sqrt(peak)<<','
           <<1000*sqrt(initial/N)<<','<<changed;
        previous.swap(p);
    }
};
struct Run {
    int arm,path,repeat;
    string label()const{return string(arms[arm].name)+"-"+paths[path]+"-"+to_string(repeat);}
};
void run(const Run& trial,int end,const Path& root,const Path& dest,GPU& gpu,Observations& obs,
         ostream& csv,ostream& timings){
    auto label=trial.label();
    const Arm& arm=arms[trial.arm];
    cout<<"Starting "<<label<<" ("<<end<<" frames)"<<endl;
    Plugin api(root,arm);
    unique_ptr<void,Plugin::Destroy> scene(api.open(gpu.output.Get(),api.dir.c_str()),api.destroy);
    if(!scene)throw runtime_error(api.bind<const char*(*)()>("Error")());
    if(api.substeps)api.substeps(scene.get(),arm.policy);
    api.drive(scene.get(),motion(trial.path,0),0);
    obs.read(gpu,0);
    double span=0,total=0;
    uint64_t eval=0,kept=0,slid=0,overflow=0;
    for(int f=1;f<=end;f++){
        double ms=gpu.timed(api,scene.get(),motion(trial.path,f-1));
        span+=ms;total+=ms;
        Telemetry t{};ContactStats c{};
        api.status(scene.get(),&t);api.contacts(scene.get(),&c);
        require(t.samples==unsigned(f)&&!t.dropped,"Missing controller observation at frame "+to_string(f));
        require(t.grams>=0&&t.grams<8358&&t.forecast>=0&&t.forecast<=800,"Invalid basket telemetry");
        // TRACE counts a failed allocation before evaluation, so its overflow
        // count need not be bounded by successful evaluations.
        require(c.retained<=c.evaluations&&c.sliding<=c.evaluations,
                "Inconsistent directed contact counts");
        eval+=c.evaluations;kept+=c.retained;slid+=c.sliding;overflow+=c.overflow;
        obs.read(gpu,f);
        timings<<label<<','<<f<<','<<ms<<','<<t.grams<<','<<t.forecast<<','<<t.samples<<','<<t.passes<<','
               <<t.waits<<','<<c.evaluations<<','<<c.retained<<','<<c.sliding<<','<<c.overflow<<'\n';
        if(f==12||f==42||f==74||f==101||f==164||f==184||f==243||f==end){
            csv<<label<<','<<arm.name<<','<<paths[trial.path]<<','<<trial.repeat<<','<<f<<',';
            obs.snapshot(f,dest/"captures",label,csv);
            csv<<','<<t.grams<<','<<t.forecast<<','<<t.samples<<','<<t.passes<<','<<t.waits
               <<','<<eval<<','<<kept<<','<<slid<<','<<overflow<<','<<span<<endl;
            timings.flush();
            span=0;eval=kept=slid=overflow=0;
        }
    }
    scene.reset();
    check(gpu.dev->GetDeviceRemovedReason(),"D3D11 device lost");
    cout<<"Finished "<<label<<" GPU ms "<<total<<" mean "<<total/end<<endl;
}
} // namespace

int wmain(int argc,wchar_t** argv)try{
    require(argc>=3&&argc<=7,"Bench.exe APPROACHES DEST [REPEATS=1] [PATH_COUNT=3] [LAST_FRAME=244] [ARMS=all]");
    Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    auto arg=[&](int i,int fallback,int maximum){
        if(i>=argc)return fallback;
        size_t used=0;int v=stoi(argv[i],&used);
        require(!argv[i][used]&&v>=1&&v<=maximum,"Invalid positive integer argument "+to_string(i));
        return v;
    };
    int repeats=arg(3,1,20),pathCount=arg(4,3,3),last=arg(5,244,244);
    vector<int> selected;
    string list=argc==7?Path(argv[6]).string():"all";
    if(list=="all")selected={0,1,2,3,4};
    else{
        istringstream in(list);
        for(string name;getline(in,name,',');){
            auto it=find_if(begin(arms),end(arms),[&](const Arm& arm){return name==arm.name;});
            require(it!=end(arms),"Unknown arm "+name);
            int index=int(it-begin(arms));
            require(find(selected.begin(),selected.end(),index)==selected.end(),"Repeated arm "+name);
            selected.push_back(index);
        }
    }
    require(!selected.empty()&&list.back()!=',',"Empty arm name");
    vector<Run> plan;
    for(int r=1;r<=repeats;r++)for(int p=0;p<pathCount;p++)for(size_t j=0;j<selected.size();j++)
        plan.push_back({selected[(j+p+r-1)%selected.size()],p,r});
    require(!filesystem::exists(dest)||filesystem::is_empty(dest),"Select a fresh or empty destination");
    filesystem::create_directories(dest/"captures");
    ofstream manifest(dest/"plan.csv"),csv(dest/"frames.csv"),timings(dest/"timings.csv");
    for(auto stream:{&manifest,&csv,&timings}){
        stream->exceptions(ios::badbit|ios::failbit);*stream<<setprecision(13);
    }
    manifest<<"run,mode,path,repeat,last_frame,substeps\n";
    for(const auto& r:plan)manifest<<r.label()<<','<<arms[r.arm].name<<','<<paths[r.path]<<','<<r.repeat
                                    <<','<<last<<','<<arms[r.arm].policy<<'\n';
    manifest.close();
    csv<<"run,mode,path,repeat,frame,grains,mass_kg,mean_mm,com_mm,top_mm,above75,step_rms_mm,step_over_01,"
         "hold_rms_mm,hold_over_01,hold_max_mm,bed_rms_mm,bed_over_01,zone_g,forecast_g,samples,passes,waits,"
         "evaluations,retained,sliding,overflow,gpu_ms\n";
    timings<<"run,frame,gpu_ms,zone_g,forecast_g,samples,passes,waits,evaluations,retained,sliding,overflow\n";
    Observations obs(root/arms[selected[0]].folder/"Bed.bin");
    GPU gpu;
    for(const auto& trial:plan)run(trial,last,root,dest,gpu,obs,csv,timings);
    csv.close();timings.close();
    cout<<"PASS "<<plan.size()<<" runs x "<<last<<" frames x "<<N<<" grains"<<endl;
    return 0;
}catch(const exception& e){cerr<<"Bench failed: "<<e.what()<<endl;return 1;}
