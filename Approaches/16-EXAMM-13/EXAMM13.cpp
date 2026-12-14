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
struct Frame {Axis c,x,y,z;};
struct Constants{ Frame now,prev; unsigned total,padding[3]; };
static_assert(sizeof(Constants)==144);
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
    if(!in || in.tellg()<=0 || (bytes && size_t(in.tellg())!=bytes)) throw runtime_error("Missing or damaged EXAMM - 13 data");
    vector<char> data((size_t)in.tellg());
    if(!in.seekg(0).read(data.data(),data.size())) throw runtime_error("Failed to load EXAMM - 13 data");
    return data;
}
#ifdef SIFT_INTERACTIVE
#include "Impact/Bindings.h"
#endif
struct State {
#ifdef SIFT_INTERACTIVE
    Impact ball;
#endif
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
        // A second float4 bank holds a peer key, stamp and four binary16 values.
        vector<Grain> empty(2*N);
        for(int i=0;i<8;i++){
            UINT size=(i==2 || i==3 || i==7)?4:16;
            D3D11_BUFFER_DESC d={};
            d.ByteWidth=((i==2 || i==7)?CELLS:i==6?2*N:N)*size;d.StructureByteStride=size;
#ifdef SIFT_INTERACTIVE
            if(i==7)d.ByteWidth+=4*Impact::words;
#endif
            d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            D3D11_SUBRESOURCE_DATA init={i==0?bed:empty.data(),0,0};
            check(dev->CreateBuffer(&d,&init,&buffers[i]),"GPU particle allocation failed");
            check(dev->CreateUnorderedAccessView(buffers[i].Get(),nullptr,&uav[i]),"GPU view failed");
        }
        D3D11_BUFFER_DESC d={};
#ifdef SIFT_INTERACTIVE
        ball.initialize(dev,shader);
#endif
        d.ByteWidth=sizeof(Constants);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&d,nullptr,&constant),"Constant buffer failed");
    }

    void advance(ID3D11DeviceContext* ctx,Pose target,int steps
#ifdef SIFT_INTERACTIVE
        ,const Launch* request=nullptr
#endif
    ){
#ifdef SIFT_INTERACTIVE
        const bool sphere=request!=nullptr;
        const bool changed=ball.active!=sphere;
        if(changed){
            // Never sweep either tool from the other one's last position.
            first=true;
            ball.active=sphere;
            ball.pending={};
            const UINT clear[4]={};
            ctx->ClearUnorderedAccessViewUint(uav[7].Get(),clear);
        }
        if(sphere && request->body.w>0)ball.pending=*request;
#endif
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
#ifdef SIFT_INTERACTIVE
        if(sphere){
            decision=ball.step.Get();edge=ball.message.Get();finalEdge=ball.finish.Get();
        }
#endif
        for(int k=0;k<samples;++k){
            Pose b=mix(command,target,float(6*(k+1)-start)/float(5*steps));
            Constants c{frame(b),frame(a),N,{elapsed++,0,0}};
#ifdef SIFT_INTERACTIVE
            if(sphere){
                c.now.c=ball.pending.body;
                c.now.x=ball.pending.velocity;
                ball.pending={};
            }
#endif
            ctx->UpdateSubresource(constant.Get(),0,nullptr,&c,0,0);
            const UINT zero[4]={};
            ctx->ClearUnorderedAccessViewUint(list[2],zero);
#ifdef SIFT_INTERACTIVE
            if(sphere){ctx->CSSetShader(ball.begin.Get(),nullptr,0);ctx->Dispatch(CELLS/256,1,1);}
            else
#endif
                ctx->ClearUnorderedAccessViewUint(list[7],zero);
            ctx->CSSetShader(predict.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
            ctx->CSSetShader(decision,nullptr,0);ctx->Dispatch((N+127)/128,1,1);
            for(int layer=0;layer<2;++layer){
                ctx->ClearUnorderedAccessViewUint(list[2],zero);
                ctx->CSSetShader(indexEdges.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
                ctx->CSSetShader(layer==1?finalEdge:edge,nullptr,0);ctx->Dispatch((N+127)/128,1,1);
            }
#ifdef SIFT_INTERACTIVE
            if(sphere){ctx->CSSetShader(ball.end.Get(),nullptr,0);ctx->Dispatch(1,1,1);}
#endif
            a=b;
        }
        previous=a;
        command=target;
        completed.fetch_add(samples,memory_order_relaxed);
#ifdef SIFT_INTERACTIVE
        const bool publishBall=(sphere || changed) && ball.output;
        if(publishBall)ball.publish(ctx);
#endif
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);
#ifdef SIFT_INTERACTIVE
        if(publishBall)ctx->CopyResource(ball.output.Get(),ball.packet.Get());
#endif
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
    shared_ptr<State> keep; Pose target; int steps;
#ifdef SIFT_INTERACTIVE
    bool sphere=false;
    Launch launch{};
#endif
};
static string problem;
#define API extern "C" __declspec(dllexport)
API const char* Error(){return problem.c_str();}
API Scene* Open(ID3D11Buffer* target,const wchar_t* folder) try{
    if(!target)throw runtime_error("D3D11 output target missing");
    ComPtr<ID3D11Device> dev; target->GetDevice(&dev);
    auto data=readFile(Path(folder)/"Bed.bin",N*16);
    auto s=make_shared<State>(dev.Get(),target,data.data(),Path(folder));
    return new Scene{s};
}catch(exception&e){problem=e.what();return nullptr;}
API uint64_t Samples(Scene* scene){return scene?scene->state->completed.load(memory_order_relaxed):0;}
API Packet* Queue(Scene* s,const Pose* p,int steps){return new Packet{s->state,*p,clamp(steps,0,16)};}
#ifdef SIFT_INTERACTIVE
API int AttachBall(Scene* s,ID3D11Buffer* dest){
    if(!s || !dest)return 0;
    D3D11_BUFFER_DESC d={};dest->GetDesc(&d);
    ComPtr<ID3D11Device> dev;dest->GetDevice(&dev);
    if(d.ByteWidth!=16 || dev.Get()!=s->state->device.Get())return 0;
    s->state->ball.output=dest;
    return 1;
}
API Packet* QueueBall(Scene* s,const Launch* launch,int steps){
    return new Packet{s->state,Pose{0,0,0,0,0,12},clamp(steps,0,16),true,launch?*launch:Launch{}};
}
#endif
static void __stdcall execute(int,void* data){
    unique_ptr<Packet> packet((Packet*)data);
    ComPtr<ID3D11DeviceContext> ctx;packet->keep->device->GetImmediateContext(&ctx);
    packet->keep->advance(ctx.Get(),packet->target,packet->steps
#ifdef SIFT_INTERACTIVE
        ,packet->sphere?&packet->launch:nullptr
#endif
    );
}
API void* Callback(){return (void*)execute;}
API void Destroy(Scene* s){delete s;}
