// The same host and compiled model kernels as each native SIFT scene.
// Limit direct dispatch to a contiguous active prefix. The constant N MUST
// stay unchanged because several recurrent banks use it as an address stride.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <memory>
#include <vector>
#include <cmath>
#include <algorithm>
#include <filesystem>
#include <stdexcept>
#include <cstdint>

namespace {
constexpr UINT capacity=1850398u;
thread_local UINT activeGrains=0;
UINT particleGroups(UINT groups) {
    if(groups==(capacity+255)/256) return (activeGrains+255)/256;
    if(groups==(capacity+127)/128) return (activeGrains+127)/128;
    return groups;
}
}

// Only the X group counts of the direct particle passes change. EXAMM 5–7
// build the compact list from Predict and keep their indirect calls intact.
#define Dispatch(x,y,z) Dispatch(particleGroups(x),y,z)
#define Open ArchivedOpen
#define OpenVariant ArchivedOpenVariant
#define Queue ArchivedQueue
#define Callback ArchivedCallback
#define Destroy ArchivedDestroy
#if SIFT_SCENE==2
#include "../02-Grain/Grain.cpp"
#elif SIFT_SCENE==3
#include "../03-EXAMM/EXAMM.cpp"
#elif SIFT_SCENE==4
#include "../04-EXAMM-2/EXAMM2.cpp"
#elif SIFT_SCENE==5
#include "../05-TRACE/TRACE.cpp"
#elif SIFT_SCENE==6
#include "../06-EXAMM-3/EXAMM3.cpp"
#elif SIFT_SCENE==7
#include "../07-EXAMM-4/EXAMM4.cpp"
#elif SIFT_SCENE==8
#include "../08-EXAMM-5/EXAMM5.cpp"
#elif SIFT_SCENE==9
#include "../09-EXAMM-6/EXAMM6.cpp"
#elif SIFT_SCENE==10
#include "../10-EXAMM-7/EXAMM7.cpp"
#elif SIFT_SCENE==11
#include "../11-EXAMM-8/EXAMM8.cpp"
#elif SIFT_SCENE==12
#include "../12-EXAMM-9/EXAMM9.cpp"
#elif SIFT_SCENE==13
#include "../13-EXAMM-10/EXAMM10.cpp"
#elif SIFT_SCENE==14
#include "../14-EXAMM-11/EXAMM11.cpp"
#elif SIFT_SCENE==15
#include "../15-EXAMM-12/EXAMM12.cpp"
#elif SIFT_SCENE==16
#include "../16-EXAMM-13/EXAMM13.cpp"
#elif SIFT_SCENE==17
#include "../17-EXAMM-14/EXAMM14.cpp"
#else
#error Unknown solver
#endif
#undef Dispatch
#undef Open
#undef OpenVariant
#undef Queue
#undef Callback
#undef Destroy

namespace {
static_assert(N==capacity && sizeof(Grain)==16);
constexpr Pose parked{0,.85f,0,0,0,12};
// The producer owns active. GPU events retain the model independently so
// pending work is safe during a switch, reset or scene close.
struct FunScene : Scene { UINT active=0; };
struct Event {
    shared_ptr<State> keep;
    UINT active=0, offset=0;
    int steps=0;
    bool replacing=false;
    vector<Grain> spawn, motion;
};

Scene* createEmpty(ID3D11Buffer* target,const wchar_t* dir,unsigned variant) try {
    if(!target || !dir) throw runtime_error("Missing D3D11 target or scene directory");
    Path folder(dir);
#if SIFT_SCENE==13
    const char* choices[]={"Hybrid","DEM","MPM"};
    if(variant>=3) throw runtime_error("Unknown EXAMM-10 variant");
    folder/=choices[variant];
#else
    (void)variant;
#endif
    ComPtr<ID3D11Device> dev;
    target->GetDevice(&dev);
    vector<Grain> blank(N);
    auto s=make_unique<FunScene>();
    s->state=make_shared<State>(dev.Get(),target,blank.data(),folder);
    return s.release();
} catch(const exception& e) {problem=e.what();return nullptr;}

void inject(ID3D11DeviceContext* ctx,State& s,Event& e) {
    const UINT start=e.offset, count=UINT(e.spawn.size());
    auto upload=[&](ID3D11Buffer* buffer,UINT first,UINT stride,const void* values) {
        const D3D11_BOX bytes{first*stride,0,0,(first+count)*stride,1,1};
        ctx->UpdateSubresource(buffer,0,&bytes,values,0,0);
    };
    upload(s.buffers[0].Get(),start,16,e.spawn.data());
    upload(s.buffers[1].Get(),start,16,e.motion.data());
    if(!e.replacing) return;

    // On reuse discard the retired owners' state. Invalidating the owner
    // header detaches all old pages without resetting unrelated grains.
    std::fill(e.motion.begin(),e.motion.end(),Grain{});
    const auto zero=e.motion.data();
#if SIFT_SCENE<=10
    // Retiring a batch removes possible supports from anywhere in the pile.
    // Ask the original contact kernels to reconsider all sleeping particles.
    const UINT awake[4]={1,1,1,1};
    ctx->ClearUnorderedAccessViewUint(s.uav[6].Get(),awake);
#else
    upload(s.buffers[6].Get(),start,16,zero);
#if SIFT_SCENE>=15
    upload(s.buffers[6].Get(),N+start,16,zero); // peer key, timestamp and recurrent value
#endif
#endif
#if SIFT_SCENE>=4 && SIFT_SCENE<=10
    auto clear=[&](UINT base){upload(s.histories.Get(),base+start,16,zero);};
#if SIFT_SCENE==5 || SIFT_SCENE==6
    clear(1+GRAPH_POOLS);
    clear(1+GRAPH_POOLS+N);
    clear(1+GRAPH_POOLS+2*N);
#elif SIFT_SCENE==4 || SIFT_SCENE==7
    clear(1+SIFT_PARTITIONS);
#if SIFT_SCENE==7
    for(UINT b=0;b<2;b++)clear(EX4_SPIN(N,b));
#endif
#else
    clear(EX5_HEADER(0u));
    for(UINT b=0;b<3;b++)clear(EX5_SPIN(N,b));
#if SIFT_SCENE>=9
    clear(EX6_SURFACE(N,0u));
#endif
#if SIFT_SCENE==10
    clear(EX7_WALL(N,0u));
#endif
#endif
#endif
}

void __stdcall renderFun(int,void* data) {
    unique_ptr<Event> e(static_cast<Event*>(data));
    if(!e) return;
    State& s=*e->keep;
    ComPtr<ID3D11DeviceContext> ctx;
    s.device->GetImmediateContext(&ctx);
    if(!e->spawn.empty())inject(ctx.Get(),s,*e);
    if(e->active && e->steps>0){
        activeGrains=e->active;
        s.advance(ctx.Get(),parked,e->steps);
        activeGrains=0;
    } else if(s.output) {
        // Publish new positions immediately, including a completely empty reset.
        ctx->CopyResource(s.output.Get(),s.buffers[0].Get());
    }
}
}

API Scene* Open(ID3D11Buffer* target,const wchar_t* folder){return createEmpty(target,folder,1);}
#if SIFT_SCENE==13
API Scene* OpenVariant(ID3D11Buffer* target,const wchar_t* folder,uint32_t variant){
    return createEmpty(target,folder,variant);
}
#endif

API Event* Queue(Scene* scene,const Pose*,int steps) try {
    if(!scene)throw runtime_error("Missing Fun world");
    auto e=make_unique<Event>();
    e->keep=scene->state;
    e->active=static_cast<FunScene*>(scene)->active;
    e->steps=clamp(steps,0,16);
    return e.release();
} catch(const exception& e){problem=e.what();return nullptr;}

API Event* Drop(Scene* scene,int offset,int count,const Grain* points) try {
    if(!scene || !points || offset<0 || count<=0 || UINT(offset)>N || UINT(count)>N-UINT(offset))
        throw runtime_error("Invalid drop range or null positions");
    auto& active=static_cast<FunScene*>(scene)->active;
    const UINT end=UINT(offset)+UINT(count);
    const UINT next=max(active,end);
    if(UINT(offset)>active || next<2048 || (next!=N && next%256!=0))
        throw runtime_error("Drops must extend a contiguous prefix of at least 2048 grains aligned to 256, or fill capacity");
    auto e=make_unique<Event>();
    e->keep=scene->state;
    e->active=next;
    e->offset=UINT(offset);
    e->replacing=UINT(offset)<active;
    e->spawn.assign(points,points+count);
    for(const Grain& g:e->spawn)
        if(!(std::isfinite(g.x) && std::isfinite(g.y) && std::isfinite(g.z) &&
             std::isfinite(g.r) && g.r>0.f))
            throw runtime_error("Each grain needs finite xyz and positive radius in metres");
    // Give a gentle downward release so the stationary-state shortcut in
    // the later learned models doesn't delay a newly introduced grain.
#if SIFT_SCENE<=10
    constexpr Grain motion{0,-.08f,0,0};                   // m/s, awake
#elif SIFT_SCENE<=12
    constexpr Grain motion{0,-.08f*1000.f/120.f,0,0};      // mm / 120 Hz sample
#else
    constexpr Grain motion{0,-.08f*1000.f/400.f,0,1};      // mm / 400 Hz sample
#endif
    e->motion.assign(count,motion);
    active=next;
    return e.release();
} catch(const exception& e){problem=e.what();return nullptr;}

API void* Callback(){return reinterpret_cast<void*>(renderFun);}
API void Destroy(Scene* s){delete static_cast<FunScene*>(s);}
