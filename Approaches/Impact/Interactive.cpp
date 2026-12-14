// Compile one extension per scene. Include the actual archived solver,
// with its model selection, telemetry and kernels, unchanged. The wrapper
// only owns the new body and selects which boundary is active per packet.
#define Open ArchivedOpen
#define OpenVariant ArchivedOpenVariant
#define Queue ArchivedQueue
#define Callback ArchivedCallback
#define Destroy ArchivedDestroy
#if SIFT_SCENE == 2
#include "../02-Grain/Grain.cpp"
#elif SIFT_SCENE == 3
#include "../03-EXAMM/EXAMM.cpp"
#elif SIFT_SCENE == 4
#include "../04-EXAMM-2/EXAMM2.cpp"
#elif SIFT_SCENE == 5
#include "../05-TRACE/TRACE.cpp"
#elif SIFT_SCENE == 6
#include "../06-EXAMM-3/EXAMM3.cpp"
#elif SIFT_SCENE == 7
#include "../07-EXAMM-4/EXAMM4.cpp"
#elif SIFT_SCENE == 8
#include "../08-EXAMM-5/EXAMM5.cpp"
#elif SIFT_SCENE == 9
#include "../09-EXAMM-6/EXAMM6.cpp"
#elif SIFT_SCENE == 10
#include "../10-EXAMM-7/EXAMM7.cpp"
#elif SIFT_SCENE == 11
#include "../11-EXAMM-8/EXAMM8.cpp"
#elif SIFT_SCENE == 12
#include "../12-EXAMM-9/EXAMM9.cpp"
#elif SIFT_SCENE == 13
#include "../13-EXAMM-10/EXAMM10.cpp"
#elif SIFT_SCENE == 14
#include "../14-EXAMM-11/EXAMM11.cpp"
#elif SIFT_SCENE == 15
#include "../15-EXAMM-12/EXAMM12.cpp"
#else
#error Select one archived D3D11 solver
#endif
#undef Open
#undef OpenVariant
#undef Queue
#undef Callback
#undef Destroy

namespace {
#include "ImpactKernels.h"
struct Launch {float xyzr[4]{},movement[4]{};};
struct Params {Launch input;unsigned count=N;float scale,maxSpeed;unsigned flag;};
static_assert(sizeof(Params)==48);
constexpr Pose parked{0,.85f,0,0,0,12};

struct Body {
    ComPtr<ID3D11Buffer> values,display,output,args;
    ComPtr<ID3D11UnorderedAccessView> stateView,displayView;
    ComPtr<ID3D11ComputeShader> start,couple,finish;
    bool active=false;
    Launch pending{};
    explicit Body(ID3D11Device* dev){
        auto make=[&](UINT size,UINT stride,auto& buffer,auto& view){
            D3D11_BUFFER_DESC desc{};
            desc.ByteWidth=size;
            desc.StructureByteStride=stride;
            desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            UINT empty[16]{};
            D3D11_SUBRESOURCE_DATA init{empty,0,0};
            check(dev->CreateBuffer(&desc,&init,&buffer),"Impact state buffer");
            check(dev->CreateUnorderedAccessView(buffer.Get(),nullptr,&view),"Impact state view");
        };
        make(64,4,values,stateView);
        make(16,16,display,displayView);
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=sizeof(Params);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&d,nullptr,&args),"Impact constants");
        check(dev->CreateComputeShader(shaderBegin,sizeof(shaderBegin),nullptr,&start),"Impact begin");
        check(dev->CreateComputeShader(shaderCouple,sizeof(shaderCouple),nullptr,&couple),"Impact coupling");
        check(dev->CreateComputeShader(shaderFinish,sizeof(shaderFinish),nullptr,&finish),"Impact finish");
    }
    void select(State& sim,ID3D11DeviceContext* ctx,bool enable,Pose next){
        if(active==enable)return;
        active=enable;
        pending={};
        const UINT empty[4]{};
        ctx->ClearUnorderedAccessViewUint(stateView.Get(),empty);
        ctx->ClearUnorderedAccessViewUint(displayView.Get(),empty);
        if(output)ctx->CopyResource(output.Get(),display.Get());
        // Do not sweep the old tool through the bed or trigger first-time
        // initialization. Some archived hosts clear recurrent pages on first.
        sim.previous=next;
#if SIFT_SCENE >= 13
        sim.command=next;
#endif
    }
    void tick(State& sim,ID3D11DeviceContext* ctx){
        Params p{};
        p.input=pending;pending={};
#if SIFT_SCENE <= 10
        p.scale=1.f;p.maxSpeed=.68f;p.flag=0;     // metres per second
#elif SIFT_SCENE <= 12
        p.scale=1000.f/120.f;p.maxSpeed=.20f;p.flag=0; // mm per 120 Hz update
#else
        p.scale=1000.f/400.f;p.maxSpeed=.44f;p.flag=1; // active motion route
#endif
        ctx->UpdateSubresource(args.Get(),0,nullptr,&p,0,0);
        ID3D11UnorderedAccessView* list[]={sim.uav[0].Get(),sim.uav[1].Get(),stateView.Get(),displayView.Get()};
        ctx->CSSetUnorderedAccessViews(0,4,list,nullptr);
        ctx->CSSetConstantBuffers(0,1,args.GetAddressOf());
        ctx->CSSetShader(start.Get(),nullptr,0);ctx->Dispatch(1,1,1);
        ctx->CSSetShader(couple.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
        ctx->CSSetShader(finish.Get(),nullptr,0);ctx->Dispatch(1,1,1);
        ID3D11UnorderedAccessView* none[4]{};
        ctx->CSSetUnorderedAccessViews(0,4,none,nullptr);
    }
    void run(State& sim,ID3D11DeviceContext* ctx,const Launch& shot,int steps){
        if(shot.xyzr[3]>0)pending=shot;
        // Each native step retains its own fractional sample phase. Redirect
        // the display copy until the final tick of this render submission.
        auto dest=std::move(sim.output);
        ComPtr<ID3D11ComputeShader> oldShader;
        ComPtr<ID3D11Buffer> oldBuffer;
        ID3D11UnorderedAccessView* oldUAV[4]{};
        ctx->CSGetShader(&oldShader,nullptr,nullptr);
        ctx->CSGetConstantBuffers(0,1,&oldBuffer);
        ctx->CSGetUnorderedAccessViews(0,4,oldUAV);
        for(int k=0;k<steps;k++){
            sim.advance(ctx,parked,1);
            tick(sim,ctx);
        }
        sim.output=std::move(dest);
        if(sim.output)ctx->CopyResource(sim.output.Get(),sim.buffers[0].Get());
        if(output)ctx->CopyResource(output.Get(),display.Get());
        ctx->CSSetUnorderedAccessViews(0,4,oldUAV,nullptr);
        ctx->CSSetConstantBuffers(0,1,oldBuffer.GetAddressOf());
        ctx->CSSetShader(oldShader.Get(),nullptr,0);
        for(auto* view:oldUAV)if(view)view->Release();
    }
};
struct Interactive:Scene {shared_ptr<Body> body;};
struct EventData {
    shared_ptr<State> solver;
    shared_ptr<Body> body;
    Pose target;
    int steps;
    bool sphere;
    Launch shot;
};
Scene* extend(Scene* src)try{
    if(!src)return nullptr;
    unique_ptr<Scene> original(src);
    return new Interactive{*src,make_shared<Body>(src->state->device.Get())};
}catch(const exception& e){problem=e.what();return nullptr;}
void __stdcall renderEvent(int,void* data){
    unique_ptr<EventData> e(static_cast<EventData*>(data));
    ComPtr<ID3D11DeviceContext> ctx;
    e->solver->device->GetImmediateContext(&ctx);
    e->body->select(*e->solver,ctx.Get(),e->sphere,e->target);
    if(e->sphere)e->body->run(*e->solver,ctx.Get(),e->shot,e->steps);
    else e->solver->advance(ctx.Get(),e->target,e->steps);
}
}
API Scene* Open(ID3D11Buffer* target,const wchar_t* path){
    return extend(ArchivedOpen(target,path));
}
#if SIFT_SCENE == 13
API Scene* OpenVariant(ID3D11Buffer* target,const wchar_t* path,uint32_t variant){
    return extend(ArchivedOpenVariant(target,path,variant));
}
#endif
API void Destroy(Scene* s){delete static_cast<Interactive*>(s);}
API int AttachBall(Scene* s,ID3D11Buffer* output){
    if(!s || !output)return 0;
    D3D11_BUFFER_DESC d{};output->GetDesc(&d);
    ComPtr<ID3D11Device> dev;output->GetDevice(&dev);
    if(d.ByteWidth!=16 || dev.Get()!=s->state->device.Get())return 0;
    static_cast<Interactive*>(s)->body->output=output;
    return 1;
}
API void* Queue(Scene* s,const Pose* p,int steps){
    return new EventData{s->state,static_cast<Interactive*>(s)->body,*p,clamp(steps,0,16),false,{}};
}
API void* QueueBall(Scene* s,const Launch* shot,int steps){
    return new EventData{s->state,static_cast<Interactive*>(s)->body,parked,clamp(steps,0,16),true,shot?*shot:Launch{}};
}
API void* Callback(){return (void*)renderEvent;}
