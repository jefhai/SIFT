#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <vector>
#include "../Shared.h"
using Microsoft::WRL::ComPtr;
using namespace std;
using Path=std::filesystem::path;

namespace {
constexpr unsigned N=1850398, CELLS=2097152;

struct Axis {float x,y,z,w;};
// Snapshot settings when queuing an event. A later edit cannot affect an
// earlier render packet. The studio and the benchmark each have one producer.
thread_local Axis material={.56f,.448f,.68f,.02f};
struct Frame {Axis c,x,y,z;};
struct Constants{ Frame now,prev; unsigned total,padding[3]; Axis coefficients; };
static_assert(sizeof(Constants)==160);
Frame frame(Pose p){
    float cy=cosf(p.yaw),sy=sinf(p.yaw),cx=cosf(p.pitch),sx=sinf(p.pitch);
    return {{p.x,p.y,p.z,0},{cy,0,-sy,.109f/(p.slats+1)},{sx*sy,cx,sx*cy,float(p.slats)},{cx*sy,-sx,cx*cy,0}};
}
Pose mix(Pose a, Pose b, float t){
    return {a.x+t*(b.x-a.x),a.y+t*(b.y-a.y),a.z+t*(b.z-a.z),a.pitch+t*(b.pitch-a.pitch),a.yaw+t*(b.yaw-a.yaw),b.slats};
}
void check(HRESULT hr,const char *what){ if(FAILED(hr)) throw runtime_error(what); }
vector<char> readFile(const Path& f, size_t bytes=0){
    ifstream in(f, ios::binary|ios::ate);
    if(!in || in.tellg()<=0 || (bytes && size_t(in.tellg())!=bytes)) throw runtime_error("Missing or damaged EXAMM - 16 data");
    vector<char> data((size_t)in.tellg());
    if(!in.seekg(0).read(data.data(),data.size())) throw runtime_error("Failed to load EXAMM - 16 data");
    return data;
}
struct State {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11Buffer> output, buffers[8],constant;
    ComPtr<ID3D11UnorderedAccessView> uav[8];
    ComPtr<ID3D11ComputeShader> predict,solve,indexEdges,message,finish;
    Pose previous{},command{};
    atomic<uint64_t> completed{0};
    bool first=true;
    int phase=0;
    unsigned elapsed=0;
    State(ID3D11Device* dev,ID3D11Buffer* dest,const void* bed,const Path& folder):device(dev),output(dest){
        if(dest){
            D3D11_BUFFER_DESC dd={};dest->GetDesc(&dd);
            if(dd.ByteWidth!=N*sizeof(Grain)) throw runtime_error("Grain buffer length mismatch");
        }
        auto shader=[&](const char *name,ComPtr<ID3D11ComputeShader>& target){
            auto b=readFile(folder/name);
            check(dev->CreateComputeShader(b.data(),b.size(),nullptr,&target),"Compute shader unavailable");
        };
        shader("IndexGrains.cso",predict);shader("StepGrains.cso",solve);
        shader("IndexEdges.cso",indexEdges);shader("Message.cso",message);shader("Finish.cso",finish);
        // Banks 0 and 1 are the frozen EXAMM-13 state. Banks 2 and 3
        // store angular surface speed + contact ID, and the friction cell.
        // travel has an extra bank to snapshot spin before neighbor reads.
        vector<Grain> empty(4*N);
        for(int i=0;i<8;i++){
            UINT size=(i==2 || i==3 || i==7)?4:16;
            D3D11_BUFFER_DESC d={};
            d.ByteWidth=((i==2 || i==7)?CELLS:i==6?4*N:i==5?2*N:N)*size;d.StructureByteStride=size;
            d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            D3D11_SUBRESOURCE_DATA init={i==0?bed:empty.data(),0,0};
            check(dev->CreateBuffer(&d,&init,&buffers[i]),"GPU particle allocation failed");
            check(dev->CreateUnorderedAccessView(buffers[i].Get(),nullptr,&uav[i]),"GPU view failed");
        }
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=sizeof(Constants);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&d,nullptr,&constant),"Constant buffer failed");
    }

    void advance(ID3D11DeviceContext* ctx,Pose target,int steps,Axis coefficients){
        if(first) {command=previous=target; first=false;}
        ID3D11UnorderedAccessView *list[8],*oldU[8]={},*none[8]={};
        ID3D11Buffer *oldC=nullptr;
        ID3D11ComputeShader *oldS=nullptr;
        ctx->CSGetShader(&oldS,nullptr,nullptr);
        ctx->CSGetConstantBuffers(0,1,&oldC);
        ctx->CSGetUnorderedAccessViews(0,8,oldU);
        for(int i=0;i<8;i++)list[i]=uav[i].Get();
        ctx->CSSetConstantBuffers(0,1,constant.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,8,list,nullptr);
        // A nominal tick advances five sixths of a 400 Hz interval.
        // Sample each interpolated pose at its own exact time, including
        // the fractional remainder carried between render submissions.
        Pose a=previous;
        int start=phase;
        int samples=(start+5*steps)/6;
        phase=(start+5*steps)%6;
        auto* decision=solve.Get();
        auto* edge=message.Get();
        auto* finalEdge=finish.Get();
        for(int k=0;k<samples;++k){
            Pose b=mix(command,target,float(6*(k+1)-start)/float(5*steps));
            Constants c{frame(b),frame(a),N,{elapsed++,0,0},coefficients};
            ctx->UpdateSubresource(constant.Get(),0,nullptr,&c,0,0);
            const UINT zero[4]={};
            ctx->ClearUnorderedAccessViewUint(list[2],zero);
                ctx->ClearUnorderedAccessViewUint(list[7],zero);
            ctx->CSSetShader(predict.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
            ctx->CSSetShader(decision,nullptr,0);ctx->Dispatch((N+127)/128,1,1);
            for(int layer=0;layer<2;++layer){
                ctx->ClearUnorderedAccessViewUint(list[2],zero);
                ctx->CSSetShader(indexEdges.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
                ctx->CSSetShader(layer==1?finalEdge:edge,nullptr,0);ctx->Dispatch((N+127)/128,1,1);
            }
            a=b;
        }
        previous=a;
        command=target;
        completed.fetch_add(samples,memory_order_relaxed);
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);
        if(output)ctx->CopyResource(output.Get(),buffers[0].Get());
        ctx->CSSetUnorderedAccessViews(0,8,oldU,nullptr);
        ctx->CSSetConstantBuffers(0,1,&oldC);
        ctx->CSSetShader(oldS,nullptr,0);
        if(oldS)oldS->Release();
        if(oldC)oldC->Release();
        for(auto *i:oldU)if(i)i->Release();
    }
};
}
// One ownership reference per submitted event keeps the world alive until the
// graphics thread finishes, including across a scene switch.
struct Scene{ shared_ptr<State> state; };
struct Packet{
    shared_ptr<State> keep; Pose target; int steps; Axis coefficients;
};
static string problem;
#define API extern "C" __declspec(dllexport)
API const char* Error(){return problem.c_str();}
API void SiftSetFriction(float grainStatic,float grainSliding,float surfaceRatio,float rolling){
    if(!isfinite(grainStatic)||!isfinite(grainSliding)||!isfinite(surfaceRatio)||!isfinite(rolling))return;
    float a=clamp(grainStatic,.25f,.95f);
    material={a,clamp(grainSliding,.35f*a,a),clamp(surfaceRatio,.35f,1.35f),clamp(rolling,0.f,.12f)};
}
API Scene* Open(ID3D11Buffer* target,const wchar_t* folder) try{
    if(!target)throw runtime_error("D3D11 output target missing");
    ComPtr<ID3D11Device> dev; target->GetDevice(&dev);
    auto data=readFile(Path(folder)/"Bed.bin",N*16);
    auto s=make_shared<State>(dev.Get(),target,data.data(),Path(folder));
    return new Scene{s};
}catch(exception&e){problem=e.what();return nullptr;}
API uint64_t Samples(Scene* scene){return scene?scene->state->completed.load(memory_order_relaxed):0;}
API Packet* Queue(Scene* s,const Pose* p,int steps){return new Packet{s->state,*p,clamp(steps,0,16),material};}
static void __stdcall execute(int,void* data){
    unique_ptr<Packet> packet((Packet*)data);
    ComPtr<ID3D11DeviceContext> ctx;packet->keep->device->GetImmediateContext(&ctx);
    packet->keep->advance(ctx.Get(),packet->target,packet->steps,packet->coefficients);
}
API void* Callback(){return (void*)execute;}
API void Destroy(Scene* s){delete s;}
