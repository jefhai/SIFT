#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <memory>
#include <random>
#include <stdexcept>
#include <vector>
#include <atomic>
#include <chrono>
#include "../Shared.h"
#include "Storage.h"
#include "Data/Material.h"
#include <mutex>
#include "../03-EXAMM/Model.h"
using Microsoft::WRL::ComPtr;
using namespace std;
using Path=std::filesystem::path;

namespace {
#include "../09-EXAMM-6/Profile.h"
#ifdef SIFT_SOFTWARE_TEST
constexpr unsigned N=96;
#else
constexpr unsigned N=1850398;
#endif
constexpr unsigned CELLS=164*116*104;
constexpr float h=1.f/480.f;
// Source, destination, and intermediate spin/history for the moving region.
constexpr UINT cacheRows=EX7_ROWS(N);
static_assert(N<0x1fffffu);
static_assert(cacheRows<(1u<<27));
struct ContactStats {UINT evaluations,retained,sliding,overflow;};
static_assert(sizeof(ContactStats)==16);
struct Axis {float x,y,z,w;};
struct Frame {Axis c,x,y,z;};
struct Constants{ Frame now,prev; unsigned total,settling;float g,mu; };
static_assert(sizeof(Constants)==144);
Frame frame(Pose p){
    float cy=cosf(p.yaw),sy=sinf(p.yaw),cx=cosf(p.pitch),sx=sinf(p.pitch);
    return {{p.x,p.y,p.z,h},{cy,0,-sy,.109f/(p.slats+1)},{sx*sy,cx,sx*cy,float(p.slats)},{cx*sy,-sx,cx*cy,0}};
}
Pose mix(Pose a, Pose b, float t){
    return {a.x+t*(b.x-a.x),a.y+t*(b.y-a.y),a.z+t*(b.z-a.z),a.pitch+t*(b.pitch-a.pitch),a.yaw+t*(b.yaw-a.yaw),b.slats};
}
unsigned intervals(const Pose& a,const Pose& b,bool adaptive){
    if(!adaptive)return 1;
    const float dx=b.x-a.x,dy=b.y-a.y,dz=b.z-a.z;
    const float sweep=sqrtf(dx*dx+dy*dy+dz*dz)+.100f*(abs(b.pitch-a.pitch)+abs(b.yaw-a.yaw));
    // Bounding sphere for the tray-facing edge. Ignore motion clear of the bed.
    auto low=[](Pose p){return p.y-.067f*abs(sinf(p.pitch))-.003f;};
    if(min(low(a),low(b))>.065f || sweep<.00006f)return 1;
    // Quarter steps when the tool sweeps more than 0.85 mm.
    return sweep>.00085f?4:2;
}
void check(HRESULT hr,const char *what){ if(FAILED(hr)) throw runtime_error(what); }
vector<char> readFile(const Path& f, size_t bytes=0){
    ifstream in(f, ios::binary|ios::ate);
    if(!in || in.tellg()<=0 || (bytes && size_t(in.tellg())!=bytes)) throw runtime_error("Missing or damaged EXAMM - 7 scene data");
    vector<char> data((size_t)in.tellg());
    if(!in.seekg(0).read(data.data(),data.size())) throw runtime_error("Failed to load EXAMM - 7 scene data");
    return data;
}
struct State {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11Buffer> output, buffers[7],constant;
    ComPtr<ID3D11UnorderedAccessView> uav[7];
    ComPtr<ID3D11ComputeShader> predict,solve,localPredict,gather;
    ComPtr<ID3D11Buffer> indirect;
    ComPtr<ID3D11UnorderedAccessView> pageCounters;
    ProfileTimers profiler;
    atomic<bool> adaptive{true},learned{true};
    unsigned extra=0;
    Pose previous{};
    bool first=true;
    State(ID3D11Device* dev,ID3D11Buffer* dest,const void* bed,const Path& folder):device(dev),output(dest){
        if(dest){
            D3D11_BUFFER_DESC dd={};dest->GetDesc(&dd);
            if(dd.ByteWidth!=N*sizeof(Grain)) throw runtime_error("Grain buffer length mismatch");
        }
        auto shader=[&](const char *name,ComPtr<ID3D11ComputeShader>& target){
            auto b=readFile(folder/name);
            check(dev->CreateComputeShader(b.data(),b.size(),nullptr,&target),"Compute shader unavailable");
        };
        shader("Predict.cso",predict);shader("Solve.cso",solve);
        shader("LocalPredict.cso",localPredict);shader("Gather.cso",gather);
        vector<Grain> empty(max(N,(CELLS+3)/4)),sleeping(N,{0,0,0,36});
        for(int i=0;i<7;i++){
            UINT size=(i==2 || i==3 || i==6)?4:16;
            D3D11_BUFFER_DESC d={};
            d.ByteWidth=(i==2?CELLS:N)*size;d.StructureByteStride=size;
            d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            D3D11_SUBRESOURCE_DATA init={i==0?bed:(i==1?sleeping.data():empty.data()),0,0};
            check(dev->CreateBuffer(&d,&init,&buffers[i]),"GPU particle allocation failed");
            check(dev->CreateUnorderedAccessView(buffers[i].Get(),nullptr,&uav[i]),"GPU view failed");
        }
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=sizeof(Constants);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&d,nullptr,&constant),"Constant buffer failed");
        initializeAssist(folder);
    }

    ComPtr<ID3D11ComputeShader> observe;
    // Contact IDs, packed normals, wall contexts and learned state share a 16-byte row.
    ComPtr<ID3D11Buffer> histories;
    ComPtr<ID3D11UnorderedAccessView> historyView;
    ContactStats latest{},previousCounts{};
    mutex statisticLock;
    ComPtr<ID3D11Buffer> counts;
    ComPtr<ID3D11UnorderedAccessView> countView;
    struct Sample {
        ComPtr<ID3D11Buffer> copy;
        Pose pose;
        uint64_t step=0;
    };
    static constexpr unsigned ringSize=8;
    Sample samples[ringSize];
    uint64_t read=0,written=0,tick=0,lastSeen=0;
    Pose prevObservation{};
    ExammModel model;

    atomic<unsigned> passes{0},observations{0},skipped{0},waits{0};
    atomic<float> grams{0},forecast{0};
    atomic<int> refinement{0};

    void initializeAssist(const Path& folder){
        auto load=[&](const char *filename,ComPtr<ID3D11ComputeShader>& cs){
            auto b=readFile(folder/filename);
            check(device->CreateComputeShader(b.data(),b.size(),nullptr,&cs),"EXAMM kernels unavailable");
        };
        load("Observe.cso",observe);
        D3D11_BUFFER_DESC d={};
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
        d.ByteWidth=cacheRows*16;d.StructureByteStride=16;
        check(device->CreateBuffer(&d,nullptr,&histories),"EXAMM - 7 contact cache allocation failed");
        check(device->CreateUnorderedAccessView(histories.Get(),nullptr,&historyView),"Contact view failed");
        D3D11_UNORDERED_ACCESS_VIEW_DESC u{};
        u.ViewDimension=D3D11_UAV_DIMENSION_BUFFER;
        u.Buffer.FirstElement=2;u.Buffer.NumElements=EX5_POOL;
        check(device->CreateUnorderedAccessView(histories.Get(),&u,&pageCounters),"Page counter view failed");
        D3D11_BUFFER_DESC args{};
        args.ByteWidth=16;args.MiscFlags=D3D11_RESOURCE_MISC_DRAWINDIRECT_ARGS;
        check(device->CreateBuffer(&args,nullptr,&indirect),"Indirect dispatch arguments failed");
        d.ByteWidth=7*sizeof(UINT);d.StructureByteStride=sizeof(UINT);
        check(device->CreateBuffer(&d,nullptr,&counts),"EXAMM counter failed");
        check(device->CreateUnorderedAccessView(counts.Get(),nullptr,&countView),"EXAMM counter view failed");
        d.StructureByteStride=0;d.MiscFlags=0;d.BindFlags=0;
        d.ByteWidth+=sizeof(ContactStats);
        d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        for(auto& entry:samples)
            check(device->CreateBuffer(&d,nullptr,&entry.copy),"EXAMM sample allocation failed");
    }
    static double massOf(const UINT* bins){
        // Match the seven single-precision radii in Bed.bin, in increasing order.
        static const auto masses=[](){
            constexpr double size[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
            vector<double> table;
            for(int i=0;i<7;i++){
                double r=float(sqrt(size[i]*size[i+1])*.0005);
                table.push_back(r*r*r*calibratedMassScale*1000.);
            }
            return table;
        }();
        double g=0;
        for(int i=0;i<7;i++)g+=masses[i]*bins[i];
        return g;
    }
    void updateModel(const Sample& s, double held){
        const Pose& p=s.pose;
        if(lastSeen==0 || s.step!=lastSeen+8 || p.slats!=prevObservation.slats){
            model.reset();prevObservation=p;
        }
        double input[]={double(p.slats),p.y,p.z,p.pitch,60.*(p.y-prevObservation.y),
                        60.*(p.z-prevObservation.z),60.*(p.pitch-prevObservation.pitch),held};
        double raw=model.step(input);
        if(!isfinite(raw)){model.reset();raw=held;}
        // Genome 916 predicts a six-frame change. Model.h adds it to held.
        double future=clamp(raw,0.,800.);
        // Forecast is for the HUD only. Scoop motion sets the physical step.
        prevObservation=p;
        lastSeen=s.step;
        grams.store(float(held));forecast.store(float(future));
        observations++;
    }
    void consume(ID3D11DeviceContext* ctx){
        while(read<written){
            Sample& s=samples[read%ringSize];
            D3D11_MAPPED_SUBRESOURCE m={};
            // The driver can buffer many dispatches when rendering offscreen.
            // Fence the oldest copy only when a prediction would grow stale.
            bool fence=tick>=s.step+16;
            if(fence)waits++;
            HRESULT hr=ctx->Map(s.copy.Get(),0,D3D11_MAP_READ,fence?0:D3D11_MAP_FLAG_DO_NOT_WAIT,&m);
            if(hr==DXGI_ERROR_WAS_STILL_DRAWING)break;
            if(SUCCEEDED(hr)){
                double held=massOf(static_cast<const UINT*>(m.pData));
                ContactStats totals;
                memcpy(&totals,static_cast<const UINT*>(m.pData)+7,sizeof(totals));
                ctx->Unmap(s.copy.Get(),0);
                {
                    lock_guard<mutex> guard(statisticLock);
                    latest={totals.evaluations-previousCounts.evaluations,totals.retained-previousCounts.retained,
                            totals.sliding-previousCounts.sliding,totals.overflow-previousCounts.overflow};
                    previousCounts=totals;
                }
                updateModel(s,held);
            }else{skipped++;}
            read++;
        }
    }
    void advance(ID3D11DeviceContext* ctx,Pose target,int steps){
        if(first){
            const UINT empty[4]={};
            ctx->ClearUnorderedAccessViewUint(historyView.Get(),empty);
            previous=target;first=false;
        }
        ID3D11UnorderedAccessView *list[8],*oldU[8]={},*none[8]={};
        ID3D11Buffer *oldC=nullptr;
        ID3D11ComputeShader *oldS=nullptr;
        ctx->CSGetShader(&oldS,nullptr,nullptr);
        ctx->CSGetConstantBuffers(0,1,&oldC);
        ctx->CSGetUnorderedAccessViews(0,8,oldU);
        for(int i=0;i<7;i++)list[i]=uav[i].Get();
        list[7]=historyView.Get();
        ctx->CSSetConstantBuffers(0,1,constant.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,8,list,nullptr);
        const UINT zero[4]={};
        auto run=[&](ID3D11ComputeShader* kernel,unsigned group){
            ctx->CSSetShader(kernel,nullptr,0);ctx->Dispatch((N+group-1)/group,1,1);
        };
        consume(ctx);
        profiler.begin(device.Get(),ctx,steps>0);
        bool split=adaptive.load();
        // Bit 4 enables the compact solve. At the endpoint the local
        // list is retired, so the active list can reuse its storage.
        unsigned controls=16u|(learned.load()?0u:8u);
        Pose a=previous;
        for(int k=0;k<steps;++k){
            Pose b=mix(previous,target,float(k+1)/steps);
            unsigned div=intervals(a,b,split);
            Pose from=a;
            for(unsigned q=1;q<=div;q++){
                Pose to=q==div?b:mix(a,b,float(q)/div);
                bool last=q==div;
                unsigned phase=div==1?0u:last?4u:q;
                Constants c{frame(to),frame(from),N,controls|phase,0.f,.55f};
                c.now.z.w=float(tick&1);
                c.now.c.w=h/float(div);
                c.prev.c.w=(from.x!=to.x || from.y!=to.y || from.z!=to.z ||
                    from.yaw!=to.yaw || from.pitch!=to.pitch || from.slats!=to.slats)?1.f:0.f;
                ctx->UpdateSubresource(constant.Get(),0,nullptr,&c,0,0);
                ctx->ClearUnorderedAccessViewUint(list[2],zero);
                ctx->ClearUnorderedAccessViewUint(pageCounters.Get(),zero);
                const D3D11_BOX dispatchRow{16,0,0,32,1,1};
                if(last || q==1){
                    const UINT emptyList[]={0,1,1,0};
                    ctx->UpdateSubresource(histories.Get(),0,&dispatchRow,emptyList,0,0);
                }
                if(last || q==1)run(predict.Get(),256);
                else{
                    ctx->CSSetShader(localPredict.Get(),nullptr,0);
                    ctx->DispatchIndirect(indirect.Get(),0);
                }
                if(last){
                    profiler.mark(ctx,0);
                    ctx->CopySubresourceRegion(indirect.Get(),0,0,0,0,histories.Get(),0,&dispatchRow);
                    ctx->CSSetShader(gather.Get(),nullptr,0);
                    ctx->DispatchIndirect(indirect.Get(),0);
                    ctx->CSSetShader(solve.Get(),nullptr,0);
                    ctx->DispatchIndirect(indirect.Get(),0);
                    profiler.mark(ctx,1);
                }else{
                    if(q==1)ctx->CopySubresourceRegion(indirect.Get(),0,0,0,0,histories.Get(),0,&dispatchRow);
                    ctx->CSSetShader(gather.Get(),nullptr,0);
                    ctx->DispatchIndirect(indirect.Get(),0);
                    ctx->CSSetShader(solve.Get(),nullptr,0);
                    ctx->DispatchIndirect(indirect.Get(),0);
                    passes++;extra++;
                    profiler.mark(ctx,2);
                }
                from=to;
            }
            ++tick;
            if(tick%8==0){
                refinement=extra;extra=0;
                if(written-read<ringSize){
                    Sample& slot=samples[written%ringSize];
                    slot.step=tick;slot.pose=b;
                    ctx->CSSetUnorderedAccessViews(7,1,countView.GetAddressOf(),nullptr);
                    ctx->ClearUnorderedAccessViewUint(countView.Get(),zero);
                    run(observe.Get(),256);
                    ctx->CSSetUnorderedAccessViews(7,1,none,nullptr);
                    ctx->CopySubresourceRegion(slot.copy.Get(),0,0,0,0,counts.Get(),0,nullptr);
                    D3D11_BOX box{0,0,0,16,1,1};
                    ctx->CopySubresourceRegion(slot.copy.Get(),0,7*sizeof(UINT),0,0,histories.Get(),0,&box);
                    ctx->CSSetUnorderedAccessViews(7,1,list+7,nullptr);
                    written++;
                }else{skipped++;}
                profiler.mark(ctx,3);
            }
            a=b;
        }
        previous=target;
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);
        if(output)ctx->CopyResource(output.Get(),buffers[0].Get());
        profiler.mark(ctx,4);profiler.finish(ctx);
        ctx->CSSetUnorderedAccessViews(0,8,oldU,nullptr);
        ctx->CSSetConstantBuffers(0,1,&oldC);
        ctx->CSSetShader(oldS,nullptr,0);
        if(oldS)oldS->Release();
        if(oldC)oldC->Release();
        for(auto *i:oldU)if(i)i->Release();
    }
};
}

// Each queued command holds its own world reference through a scene switch.
struct Scene{ shared_ptr<State> state; };
struct Packet{ shared_ptr<State> keep; Pose target; int steps; };
static string problem;
#define API extern "C" __declspec(dllexport)
API const char* Architecture(){return "EXAMM-7-neural-contact-graph";}
API const char* Error(){return problem.c_str();}
API Scene* Open(ID3D11Buffer* target,const wchar_t* folder) try{
    if(!target)throw runtime_error("D3D11 output target missing");
    ComPtr<ID3D11Device> dev; target->GetDevice(&dev);
    auto data=readFile(Path(folder)/"Bed.bin",N*16);
    return new Scene{make_shared<State>(dev.Get(),target,data.data(),folder)};
}catch(exception&e){problem=e.what();return nullptr;}
API Packet* Queue(Scene* s,const Pose* p,int steps){return new Packet{s->state,*p,clamp(steps,0,16)};}
static void __stdcall execute(int,void* data){
    unique_ptr<Packet> packet((Packet*)data);
    ComPtr<ID3D11DeviceContext> ctx;packet->keep->device->GetImmediateContext(&ctx);
    packet->keep->advance(ctx.Get(),packet->target,packet->steps);
}
API void* Callback(){return (void*)execute;}
struct Telemetry{float grams,forecast;int level;unsigned passes,samples,dropped,waits;};
API void Status(Scene* scene,Telemetry* t){
    auto& s=*scene->state;
    *t={s.grams.load(),s.forecast.load(),s.refinement.load(),s.passes.load(),s.observations.load(),s.skipped.load(),s.waits.load()};
}
API void Contacts(Scene* scene,ContactStats* out){
    lock_guard<mutex> guard(scene->state->statisticLock);
    *out=scene->state->latest;
}
API void Substeps(Scene* scene,int enabled){scene->state->adaptive=enabled!=0;}
API void Learned(Scene* scene,int enabled){scene->state->learned=enabled!=0;}
API void Profile(Scene* scene,int enabled){
    auto& p=scene->state->profiler;
    lock_guard<mutex> guard(p.lock);
    if(enabled)fill_n(p.totals,6,0.);
    p.enabled=enabled!=0;
}
API void ReadProfile(Scene* scene,double* out){
    auto& p=scene->state->profiler;
    lock_guard<mutex> guard(p.lock);
    copy_n(p.totals,6,out);
}
API void Destroy(Scene* s){delete s;}
