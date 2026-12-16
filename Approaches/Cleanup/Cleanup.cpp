// Cleanup keeps the original Grain kernels, timestep, bed and scoop. Only the
// number of active particles changes after the user commits a transfer.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <atomic>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <mutex>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
constexpr UINT capacity=1850398;
thread_local UINT limit=capacity;
UINT groups(UINT n) {
    if(n==(capacity+255)/256) return (limit+255)/256;
    if(n==(capacity+127)/128) return (limit+127)/128;
    return n;
}
// Limit the shaders' own count guard as well as the dispatch. A retained
// prefix seldom ends on an exact multiple of the workgroup size.
template<class T> T* limitCount(T* data) {
    static_assert(sizeof(T)==144);
    data->total=limit;
    return data;
}
}

#define Dispatch(x,y,z) Dispatch(groups(x),y,z)
#define UpdateSubresource(r,i,b,p,s,t) UpdateSubresource(r,i,b,limitCount(p),s,t)
#define Open ArchivedOpen
#define Queue ArchivedQueue
#define Callback ArchivedCallback
#define Destroy ArchivedDestroy
#include "../02-Grain/Grain.cpp"
#undef Destroy
#undef Callback
#undef Queue
#undef Open
#undef UpdateSubresource
#undef Dispatch

namespace {
static_assert(N==capacity && sizeof(Grain)==16);
struct World {
    shared_ptr<State> state;
    UINT active=N;                        // owned by the render thread
    atomic<int> published{int(N)};        // -1 pending, -2 failed
    mutex lock;
    vector<Grain> cargo;
};
struct Cleanup { shared_ptr<World> world; };
struct Event { shared_ptr<World> world; Pose pose; int steps; bool extract; };

// Use one staging resource per field so the device can enqueue all copies
// before we wait. No readbacks or scratch allocations during normal stepping.
struct Readback {
    ComPtr<ID3D11Buffer> stage;
    ID3D11DeviceContext* ctx;
    void* data=nullptr;
    Readback(State& s,ID3D11DeviceContext* context,int field):ctx(context) {
        D3D11_BUFFER_DESC desc{};
        auto source=s.buffers[field].Get();
        source->GetDesc(&desc);
        desc.Usage=D3D11_USAGE_STAGING;
        desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        desc.BindFlags=desc.MiscFlags=desc.StructureByteStride=0;
        check(s.device->CreateBuffer(&desc,nullptr,&stage),"Cleanup staging allocation");
        ctx->CopyResource(stage.Get(),source);
    }
    template<class T> const T* read() {
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(stage.Get(),0,D3D11_MAP_READ,0,&map),"Cleanup staging readback");
        data=map.pData;
        return static_cast<const T*>(data);
    }
    ~Readback(){if(data)ctx->Unmap(stage.Get(),0);}
};

void transfer(ID3D11DeviceContext* ctx,World& w,Pose pose) {
    State& s=*w.state;
    const UINT before=w.active;
    const Frame f=frame(pose);
    Readback srcP(s,ctx,0),srcV(s,ctx,1),srcW(s,ctx,6);
    const auto p=srcP.read<Grain>();
    const auto v=srcV.read<Grain>();
    const auto wake=srcW.read<UINT>();
    vector<Grain> kept,motion,removed;
    vector<UINT> flags;
    kept.reserve(before);
    motion.reserve(before);
    flags.reserve(before);
    for(UINT i=0;i<before;++i) {
        const Grain g=p[i];
        const float x=g.x-pose.x,y=g.y-pose.y,z=g.z-pose.z;
        bool nearby=false;
        if(abs(x)<.125f && abs(z)<.125f && abs(y)<.125f) {
            auto project=[&](Axis a){return x*a.x+y*a.y+z*a.z;};
            Grain local{project(f.x),project(f.y),project(f.z),g.r};
            if(abs(local.x)<=.056f && local.z>=-.067f && local.z<=.068f &&
               local.y>=-.003f && local.y<=.059f) {
                removed.push_back(local);
                continue;
            }
            // The basket and its load are leaving together. Wake their
            // immediate neighbours, preserving sleeping grains in the bed.
            nearby=abs(local.x)<=.061f && abs(local.z)<=.073f &&
                   local.y>=-.008f && local.y<=.064f;
        }
        kept.push_back(g);
        motion.push_back(v[i]);
        flags.push_back(nearby?1u:wake[i]);
    }
    const UINT after=UINT(kept.size());
    kept.resize(before,Grain{});
    auto upload=[&](int field,UINT bytes,const void* values){
        if(!bytes)return;
        D3D11_BOX region{0,0,0,bytes,1,1};
        ctx->UpdateSubresource(s.buffers[field].Get(),0,&region,values,0,0);
    };
    upload(0,before*16,kept.data());
    upload(1,after*16,motion.data());
    upload(6,after*4,flags.data());
    // Grid heads, links, predictions and predicted velocities are fully
    // rebuilt by Grain for the active prefix on the following substep.
    // The display stays unchanged until the host has received the cargo
    // and queued its next pose. No scoop-local points appear in the bed.
    s.first=true;
    w.active=after;
    lock_guard guard(w.lock);
    w.cargo.swap(removed);
    w.published.store(int(after));
}

void __stdcall render(int,void* data) {
    unique_ptr<Event> e(static_cast<Event*>(data));
    if(!e)return;
    auto& w=*e->world;
    auto& s=*w.state;
    ComPtr<ID3D11DeviceContext> ctx;
    s.device->GetImmediateContext(&ctx);
    try {
        if(e->extract) {
            transfer(ctx.Get(),w,e->pose);
        } else {
            // Parked during the carry animation. Never interpolate across
            // the whole tray when the physical scoop reappears.
            if(e->pose.y>.45f || s.previous.y>.45f)s.first=true;
            limit=w.active;
            s.advance(ctx.Get(),e->pose,w.active?e->steps:0);
            limit=capacity;
        }
    } catch(...) {
        limit=capacity;
        w.published.store(-2);
    }
}

Event* submit(Cleanup* scene,const Pose* p,int steps,bool extract) try {
    if(!scene || !p || !isfinite(p->x+p->y+p->z+p->pitch+p->yaw) || p->slats<1)
        throw runtime_error("Cleanup needs a valid world and pose");
    auto e=make_unique<Event>(Event{scene->world,*p,clamp(steps,0,16),extract});
    if(extract) {
        lock_guard guard(e->world->lock);
        if(e->world->published.load()<0)
            throw runtime_error("Cleanup transfer pending or failed");
        e->world->published.store(-1);
    }
    return e.release();
} catch(const exception& ex){problem=ex.what();return nullptr;}
}

API Cleanup* Open(ID3D11Buffer* target,const wchar_t* dir) try {
    if(!dir) throw runtime_error("Missing 02-Grain directory");
    unique_ptr<Scene> base(ArchivedOpen(target,dir));
    if(!base)return nullptr;
    auto world=make_shared<World>();
    world->state=std::move(base->state);
    return new Cleanup{std::move(world)};
} catch(const exception& ex){problem=ex.what();return nullptr;}
API Event* Queue(Cleanup* scene,const Pose* p,int steps){return submit(scene,p,steps,false);}
API Event* Extract(Cleanup* scene,const Pose* p){return submit(scene,p,0,true);}
API int Active(Cleanup* scene){return scene?scene->world->published.load():-2;}
API int Collected(Cleanup* scene,Grain* dest,int capacity) {
    if(!scene || capacity<0)return -1;
    auto& w=*scene->world;
    lock_guard guard(w.lock);
    if(w.published.load()<0 || size_t(capacity)<w.cargo.size())return -1;
    if(w.cargo.empty())return 0;
    if(!dest)return -1;
    memcpy(dest,w.cargo.data(),sizeof(Grain)*w.cargo.size());
    return int(w.cargo.size());
}
API void* Callback(){return reinterpret_cast<void*>(render);}
API void Destroy(Cleanup* s){delete s;}
