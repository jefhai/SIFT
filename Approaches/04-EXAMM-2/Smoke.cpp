// Standalone Windows x64 host for the Unity plug-in ABI. See Smoke.ps1.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include "../Shared.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <vector>

using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;
constexpr unsigned countGrains=1850398, bytes=countGrains*sizeof(Grain);
struct Telemetry {float grams,forecast;int level;unsigned passes,samples,dropped,waits;};
struct ContactStats {unsigned evaluations,retained,sliding,overflow;};
static_assert(sizeof(void*)==8 && sizeof(Telemetry)==28 && sizeof(ContactStats)==16);
void require(bool ok,const char* reason){if(!ok)throw runtime_error(reason);}
void check(HRESULT hr,const char* reason){
    if(FAILED(hr)){fprintf(stderr,"D3D11 HRESULT 0x%08lx\n",static_cast<unsigned long>(hr));throw runtime_error(reason);}
}

struct Plugin {
    Path folder;
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> dll;
    template<class F> F symbol(const char* name){
        auto fn=GetProcAddress(dll.get(),name);
        if(!fn)throw runtime_error(string("Missing DLL export ")+name);
        return reinterpret_cast<F>(fn);
    }
    using Draw=void(__stdcall*)(int,void*);
    using Release=void(*)(void*);
    using Stats=void(*)(void*,ContactStats*);
    void* (*open)(ID3D11Buffer*,const wchar_t*);
    void* (*queue)(void*,const Pose*,int);
    Draw draw;
    Release destroy;
    void (*status)(void*,Telemetry*);
    Stats contacts;
    Plugin(const Path& root,bool legacy):
        folder(root/(legacy?"03-EXAMM":"04-EXAMM-2")),
        dll(LoadLibraryW((folder/(legacy?"EXAMM.dll":"EXAMM2.dll")).c_str()),FreeLibrary){
        if(!dll)throw system_error(int(GetLastError()),system_category(),"LoadLibraryW");
        open=symbol<decltype(open)>("Open");
        queue=symbol<decltype(queue)>("Queue");
        draw=reinterpret_cast<Draw>(symbol<void*(*)()>("Callback")());
        require(draw!=nullptr,"Null callback");
        destroy=symbol<Release>("Destroy");
        status=symbol<decltype(status)>("Status");
        contacts=legacy?nullptr:symbol<Stats>("Contacts");
    }
};

// Studio.DriveCheck runs before Studio.Update increments frameNo. The player
// samples after that increment. Keep all untargeted pose fields unchanged.
void driveCheck(Pose& p,int f){
    auto lerp=[](float a,float b,float t){return a+(b-a)*t;};
    if(f<18)return;
    if(f<42){
        float t=(f-17)/24.f;
        p.y=lerp(.092f,.025f,t);p.z=lerp(.012f,-.050f,t);
    }else if(f<74){
        float t=(f-41)/32.f;
        p.x=lerp(.085f,.066f,t);p.z=lerp(-.05f,.05f,t);
        p.y=lerp(.025f,.018f,t);p.pitch=lerp(.22f,.10f,t);
    }else if(f<100){
        float t=(f-73)/26.f;
        p.y=lerp(.018f,.125f,t);p.pitch=lerp(.10f,-.09f,t);
    }else if(f>=124 && f<165)p.pitch=lerp(-.09f,1.05f,(f-123)/41.f);
}

struct Device {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> output,staging;
    vector<Grain> bed=vector<Grain>(countGrains);
    Device(){
        D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,
              D3D11_SDK_VERSION,&device,nullptr,&ctx),"Hardware D3D11 device required");
        D3D11_BUFFER_DESC desc{};
        desc.ByteWidth=bytes;desc.StructureByteStride=sizeof(Grain);
        desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        desc.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_UNORDERED_ACCESS;
        check(device->CreateBuffer(&desc,nullptr,&output),"Output buffer");
        desc={};desc.ByteWidth=bytes;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(device->CreateBuffer(&desc,nullptr,&staging),"Readback buffer");
    }
    unsigned inspect(const char* phase,bool pristine=false,int frame=0,vector<Grain>* hold=nullptr){
        ctx->CopyResource(staging.Get(),output.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Grain readback");
        auto grains=static_cast<const Grain*>(map.pData);
        unsigned bad=countGrains,moved=0,high=0,drifting=0;
        double maxD2=0,sumY=0,drift2=0,maxDrift2=0;
        float top=0;
        const bool compare=hold && !hold->empty();
        for(unsigned i=0;i<countGrains;i++){
            const auto &p=grains[i],&b=bed[i];
            if(!(abs(p.x)<.252f && abs(p.z)<.177f && p.y>=0 && p.y<.5f &&
                 p.r>0 && p.r<.0016f && p.r==b.r)){bad=i;break;}
            double x=p.x-b.x,y=p.y-b.y,z=p.z-b.z,d2=x*x+y*y+z*z;
            maxD2=max(maxD2,d2);
            moved+=d2>1e-8; // > 0.1 mm, compared with this grain's initial position
            if(frame){
                sumY+=p.y;top=max(top,p.y);high+=p.y>.075f;
                if(compare){
                    const Grain& q=(*hold)[i];
                    double dx=p.x-q.x,dy=p.y-q.y,dz=p.z-q.z;
                    double gap=dx*dx+dy*dy+dz*dz;
                    drift2+=gap;maxDrift2=max(maxDrift2,gap);drifting+=gap>1e-8;
                }
            }
        }
        bool identical=!pristine || memcmp(grains,bed.data(),bytes)==0;
        if(hold&&!compare)hold->assign(grains,grains+countGrains);
        ctx->Unmap(staging.Get(),0);
        if(bad!=countGrains)throw runtime_error("Invalid position or radius at grain "+to_string(bad));
        require(identical,"Zero-step output differs from Bed.bin");
        printf("  %s checked=%u moved_gt_0.1mm=%u max_mm=%.4f\n",phase,countGrains,moved,1000*sqrt(maxD2));
        if(frame)printf("  frame=%d mean_height_mm=%.6f max_height_mm=%.6f above_75mm=%u\n",
                        frame,1000*sumY/countGrains,1000.*top,high);
        if(compare){
            const double rms=1000*sqrt(drift2/countGrains);
            printf("  hold_s=1 drift_steps=8 rms_drift_mm=%.9g max_drift_mm=%.9g moved_gt_0.1mm=%u\n",
                   rms,1000*sqrt(maxDrift2),drifting);
            require(isfinite(rms),"Nonfinite hold drift");
        }
        return moved;
    }
    void run(Plugin& api,int steps,bool stroke){
        if(stroke)steps=8*(184+60);
        auto start=chrono::steady_clock::now();
        printf("Loading %s steps=%d\n",api.contacts?"EXAMM2.dll":"EXAMM.dll",steps);fflush(stdout);
        ifstream file(api.folder/"Bed.bin",ios::binary|ios::ate);
        require(file && file.tellg()==bytes && file.seekg(0).read(reinterpret_cast<char*>(bed.data()),bytes),"Invalid Bed.bin");
        auto create=[&](){
            auto scene=unique_ptr<void,Plugin::Release>(api.open(output.Get(),api.folder.c_str()),api.destroy);
            if(!scene)throw runtime_error(api.symbol<const char*(*)()>("Error")());
            return scene;
        };
        auto scene=create();
        Pose pose{.03f,.083f,-.05f,.21f,-.15f,16};
        if(stroke)pose={.085f,.092f,.012f,.22f,-.15f,12}; // ScenePhysics.Pose.Default
        Telemetry t{};
        ContactStats peak{};
        float maxHeld=0;
        auto advance=[&](int ticks){
            auto packet=api.queue(scene.get(),&pose,ticks);
            require(packet!=nullptr,"Queue returned a null packet");
            api.draw(1,packet);
            api.status(scene.get(),&t);
            require(isfinite(t.grams)&&isfinite(t.forecast),"Invalid telemetry");
            maxHeld=max(maxHeld,t.grams);
            if(api.contacts){
                ContactStats c{};
                api.contacts(scene.get(),&c);
                peak.evaluations=max(peak.evaluations,c.evaluations);
                peak.retained=max(peak.retained,c.retained);
                peak.sliding=max(peak.sliding,c.sliding);
                peak.overflow=max(peak.overflow,c.overflow);
            }
        };
        advance(0);inspect("initial",true);
        if(stroke){
            unsigned still=0,active=0,end=0;
            auto began=chrono::steady_clock::now();
            for(int f=0;f<184;f++){
                driveCheck(pose,f);
                advance(8);
                if(f+1==12)still=inspect("stationary",false,12);
                if(f+1==101)active=inspect("lift",false,101);
                if(f+1==184)end=inspect("release",false,184);
            }
            printf("  stroke_s=%.3f frames=184 slats=12 samples=%u passes=%u dropped=%u "
                   "peak_evaluations=%u peak_retained=%u peak_sliding=%u peak_overflow=%u\n",
                   chrono::duration<double>(chrono::steady_clock::now()-began).count(),
                   t.samples,t.passes,t.dropped,peak.evaluations,peak.retained,peak.sliding,peak.overflow);
            require(active>still && end>0,"No scoop-driven motion detected");
            require(t.samples>=175 && t.passes && !t.dropped && t.forecast>=0 && t.forecast<=800,
                    "Inactive or invalid player controller");
            if(api.contacts)require(peak.retained && peak.retained<=peak.evaluations,
                                    "Inactive or invalid player contact history");
            // Hold the *same* release pose for a simulated second, skipping
            // Unity's settings and reset checks. Compare persistent grain IDs.
            vector<Grain> before;
            before.reserve(countGrains);
            for(int f=185;f<=244;f++){
                advance(8);
                if(f>=243)inspect("hold",false,f,&before);
            }
            printf("  stroke_and_hold_s=%.3f frames=244\n",
                   chrono::duration<double>(chrono::steady_clock::now()-began).count());
        }else{
        advance(16);
        unsigned still=inspect("stationary");
        unsigned active=0;
        bool checked=false;
        for(int i=16;i<steps;){
            const int ticks=min(8,steps-i);
            i+=ticks;
            const float u=float(i-16)/(steps-16);
            const float down=min(1.f,u/.46f),sweep=clamp((u-.32f)/.43f,0.f,1.f),up=max(0.f,(u-.75f)/.25f);
            pose.y=.083f-.057f*down+.033f*up;
            pose.z=-.05f+.049f*sweep;pose.pitch=.21f-.22f*up;
            advance(ticks);
            if(!checked&&u>=.70f){active=inspect("sweep");checked=true;}
        }
        unsigned end=inspect("lift");
        require(active>still && end>0,"No scoop-driven motion detected");
        }
        advance(0); // drain ready staging samples after the blocking readback
        printf("  peak_zone_g=%.3f samples=%u passes=%u dropped=%u\n",maxHeld,t.samples,t.passes,t.dropped);
        if(api.contacts){
            printf("  interval_peaks evaluations=%u retained=%u sliding=%u overflow=%u\n",
                   peak.evaluations,peak.retained,peak.sliding,peak.overflow);
            require(peak.evaluations&&peak.retained,"No persistent EXAMM2 contact activity");
        }else require(maxHeld>0 && t.samples>0 && t.passes>0,"Inactive legacy scoop controller");
        scene.reset();
        scene=create();peak={};
        advance(0);inspect("reopened",true);
        require(!t.samples&&!t.passes&&!peak.evaluations&&!peak.retained&&!peak.sliding&&!peak.overflow,
                "Stale telemetry after reopen");
        scene.reset();
        check(device->GetDeviceRemovedReason(),"Device removed");
        printf("  PASS reset and destroy, %.3f s including readback\n",chrono::duration<double>(chrono::steady_clock::now()-start).count());
    }
};

int wmain(int argc,wchar_t** argv)try{
    bool stroke=argc==5 && wstring(argv[4])==L"stroke";
    require(argc==4||stroke,"Usage: Smoke.exe APPROACHES STEPS new|both|legacy [stroke]");
    const Path root=filesystem::absolute(argv[1]);
    const int steps=stoi(argv[2]);const wstring mode=argv[3];
    require(steps>=96 && steps<=4096 && (mode==L"new"||mode==L"both"||mode==L"legacy"),"Invalid steps or mode");
    Device host;
    unique_ptr<Plugin> old,current;
    if(mode!=L"new")old=make_unique<Plugin>(root,true);
    if(mode!=L"legacy")current=make_unique<Plugin>(root,false);
    if(old)host.run(*old,steps,stroke);
    if(current)host.run(*current,steps,stroke);
    return 0;
}catch(const exception& e){fprintf(stderr,"Smoke FAILED: %s\n",e.what());return 1;}
