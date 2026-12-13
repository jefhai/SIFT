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
using Microsoft::WRL::ComPtr;
using namespace std;
using Path=std::filesystem::path;

namespace {
constexpr unsigned N=1850398, CELLS=164*116*104;
constexpr float h=1.f/480.f;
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
void check(HRESULT hr,const char *what){ if(FAILED(hr)) throw runtime_error(what); }
vector<char> readFile(const Path& f, size_t bytes=0){
    ifstream in(f, ios::binary|ios::ate);
    if(!in || in.tellg()<=0 || (bytes && size_t(in.tellg())!=bytes)) throw runtime_error("Missing or damaged Grain scene data");
    vector<char> data((size_t)in.tellg());
    if(!in.seekg(0).read(data.data(),data.size())) throw runtime_error("Failed to load Grain scene data");
    return data;
}
struct State {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11Buffer> output, buffers[7],constant;
    ComPtr<ID3D11UnorderedAccessView> uav[7];
    ComPtr<ID3D11ComputeShader> predict,solve;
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
        vector<Grain> empty(N);
        for(int i=0;i<7;i++){
            UINT size=(i==2 || i==3 || i==6)?4:16;
            D3D11_BUFFER_DESC d={};
            d.ByteWidth=(i==2?CELLS:N)*size;d.StructureByteStride=size;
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

    void advance(ID3D11DeviceContext* ctx,Pose target,int steps,int bake=0){
        if(first) {previous=target; first=false;}
        ID3D11UnorderedAccessView *list[7],*oldU[7]={},*none[7]={};
        ID3D11Buffer *oldC=nullptr;
        ID3D11ComputeShader *oldS=nullptr;
        ctx->CSGetShader(&oldS,nullptr,nullptr);
        ctx->CSGetConstantBuffers(0,1,&oldC);
        ctx->CSGetUnorderedAccessViews(0,7,oldU);
        for(int i=0;i<7;i++)list[i]=uav[i].Get();
        ctx->CSSetConstantBuffers(0,1,constant.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,7,list,nullptr);
        Pose a=previous;
        for(int k=0;k<steps;++k){
            Pose b=mix(previous,target,float(k+1)/steps);
            Constants c{frame(b),frame(a),N,(unsigned)bake,bake==1?0.f:9.80665f,.56f};
            c.prev.c.w=(a.x!=b.x || a.y!=b.y || a.z!=b.z || a.yaw!=b.yaw || a.pitch!=b.pitch || a.slats!=b.slats)?1.f:0.f;
            ctx->UpdateSubresource(constant.Get(),0,nullptr,&c,0,0);
            const UINT zero[4]={};
            ctx->ClearUnorderedAccessViewUint(list[2],zero);
            ctx->CSSetShader(predict.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
            ctx->CSSetShader(solve.Get(),nullptr,0);ctx->Dispatch((N+127)/128,1,1);
            a=b;
        }
        previous=target;
        ctx->CSSetUnorderedAccessViews(0,7,none,nullptr);
        if(output)ctx->CopyResource(output.Get(),buffers[0].Get());
        ctx->CSSetUnorderedAccessViews(0,7,oldU,nullptr);
        ctx->CSSetConstantBuffers(0,1,&oldC);
        ctx->CSSetShader(oldS,nullptr,0);
        if(oldS)oldS->Release();
        if(oldC)oldC->Release();
        for(auto *i:oldU)if(i)i->Release();
    }
};
}
#ifdef SIFT_BAKE
void compile(const Path& out,const char *name){
    ComPtr<ID3DBlob> shader,errors;
    HRESULT hr=D3DCompileFromFile(L"Contacts.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&errors);
    if(errors)printf("%s\n",(char*)errors->GetBufferPointer());
    check(hr,"HLSL compile");
    ofstream f(out/(string(name)+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))throw runtime_error("write shader");
}
vector<Grain> generate(){
    constexpr double bounds[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    constexpr double weight[]={.054,.083,.135,.192,.227,.191,.118};
    vector<float> radii;
    double sum=0;
    for(int k=0;k<7;++k){
        double diameter=sqrt(bounds[k]*bounds[k+1]);
        sum+=8706049.544*.6*weight[k]/(3.141592653589793/6*pow(diameter,3));
        radii.resize((int)round(sum),float(diameter*.0005));
    }
    if(radii.size()!=N)throw runtime_error("grain distribution");
    mt19937 rng(3931);
    shuffle(radii.begin(),radii.end(),rng);
    uniform_real_distribution<float> jitter(-.00037,.00037);
    vector<Grain> p;p.reserve(N);
    // Stagger layer positions and seed a low-amplitude uneven fill.
    for(int iy=0;p.size()<N;++iy){
        for(int iz=0;iz<188 && p.size()<N;iz++){
            for(int ix=0;ix<268 && p.size()<N;ix++){
                float x=(ix-133.5f)*.001855f+jitter(rng)+((iy+iz)%2-.5f)*.00078f;
                float z=(iz-93.5f)*.001849f+jitter(rng)+(iy%2-.5f)*.00078f;
                float dx=max(0.f,abs(x)-.218f),dz=max(0.f,abs(z)-.143f);
                if(dx*dx+dz*dz>.0309f*.0309f)continue;
                float y=.00088f+iy*.00136f+jitter(rng)+.00065f*sinf(x*70+z*48)*iy*.026f;
                p.push_back({x,y,z,radii[p.size()]});
            }
        }
    }
    return p;
}
int main(int argc,char**argv) try{
    if(argc<2)throw runtime_error("pass output directory");
    Path dest(argv[1]);filesystem::create_directories(dest);
    compile(dest,"Predict");compile(dest,"Solve");
    ComPtr<ID3D11Device> dev;ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"Hardware D3D11");
    ComPtr<ID3D11Buffer> copy;
    D3D11_BUFFER_DESC d={};d.ByteWidth=N*16;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    check(dev->CreateBuffer(&d,nullptr,&copy),"Readback");
    auto read=[&](State& sim,int i=0){
        ctx->CopyResource(copy.Get(),sim.buffers[i].Get());
        D3D11_MAPPED_SUBRESOURCE map={};
        check(ctx->Map(copy.Get(),0,D3D11_MAP_READ,0,&map),"GPU synchronization");
        vector<Grain> p((Grain*)map.pData,(Grain*)map.pData+N);
        ctx->Unmap(copy.Get(),0);
        return p;
    };
    const int slats=argc>3?clamp(atoi(argv[3]),5,23):12;
    Pose start{.085f,.092f,.012f,.22f,-.15f,slats};
    printf("Testing %d slats, clear opening %.3f mm\n",slats,109./(slats+1)-3);
    if(argc==2){
        vector<Grain> bed=generate();
        State prep(dev.Get(),nullptr,bed.data(),dest);
        for(int i=0;i<12;i++){
            prep.advance(ctx.Get(),start,20,1);
            bed=read(prep);
            double avg=0;float top=0;for(auto t:bed){avg+=t.y/N;top=max(top,t.y);} printf("settle %d / 240 avg=%f top=%f firstx=%f\n",20*i+20,avg,top,bed[0].x);fflush(stdout);
        }
        ofstream out(dest/"Bed.bin",ios::binary);
        if(!out.write((char*)bed.data(),N*16))throw runtime_error("Bed write");
    }

    auto file=readFile(dest/"Bed.bin",N*16);
    auto orig=(Grain*)file.data();
    State sim(dev.Get(),nullptr,orig,dest);
    ctx->UpdateSubresource(sim.buffers[1].Get(),0,nullptr,vector<Grain>(N,{0,0,0,36}).data(),0,0);
    Pose scoop=start;
    auto stage=[&](const char *label,Pose end,int frames){
        auto begin=chrono::steady_clock::now();
        for(int i=0;i<frames;i++)sim.advance(ctx.Get(),mix(scoop,end,float(i+1)/frames),8);
        auto grains=read(sim);
        double sec=chrono::duration<double>(chrono::steady_clock::now()-begin).count();
        scoop=end;
        double mass=0,mean=0; float top=0;int airborne=0,displaced=0;
        for(unsigned i=0;i<N;i++){
            auto p=grains[i];
            if(!isfinite(p.x+p.y+p.z+p.r)||abs(p.x)>.25001 || abs(p.z)>.17501 || p.y<0 || p.y>.35f || p.r!=orig[i].r)throw runtime_error("particle invariant");
            mass+=1600*4.188790204786*p.r*p.r*p.r;
            mean+=p.y/N;top=max(top,p.y);
            airborne+=(p.y>.075f);displaced+=abs(p.y-orig[i].y)>.002;
        }
        printf("%s %d frames of 8 steps, %.2f ms/frame, %.6f kg, mean %.2f mm, top %.2f mm, lifted %d moved vertically >2mm %d\n",label,frames,sec*1000/frames,mass,mean*1000,top*1000,airborne,displaced);
        fflush(stdout);
        return airborne;
    };
    stage("Rest",start,12);
    stage("Dig",{.085f,.025f,-.050f,.22f,-.15f,slats},24);
    stage("Push",{.066f,.018f,.050f,.10f,-.15f,slats},32);
    int lifted=stage("Lift",{.066f,.125f,.05f,-.09f,-.15f,slats},26);
    int left=stage("Drain",{.066f,.125f,.05f,-.09f,-.15f,slats},42);
    stage("Tip",{.066f,.125f,.05f,.98f,-.15f,slats},40);
    stage("Empty",{.066f,.125f,.05f,.98f,-.15f,slats},50);
    if(lifted<100 || (slats<=13 && left>=lifted))throw runtime_error("Expected lift and partial discharge");
    return 0;
}catch(exception&e){fprintf(stderr,"Failed: %s\n",e.what());return 1;}
#else
// One ownership reference per submitted event keeps the world alive until the
// graphics thread finishes, including across a scene switch.
struct Scene{ shared_ptr<State> state; };
struct Packet{ shared_ptr<State> keep; Pose target; int steps; };
static string problem;
#define API extern "C" __declspec(dllexport)
API const char* Error(){return problem.c_str();}
API Scene* Open(ID3D11Buffer* target,const wchar_t* folder) try{
    if(!target)throw runtime_error("D3D11 output target missing");
    ComPtr<ID3D11Device> dev; target->GetDevice(&dev);
    auto data=readFile(Path(folder)/"Bed.bin",N*16);
    auto s=make_shared<State>(dev.Get(),target,data.data(),folder);
    // Set the sleeping clock without changing grain positions. Upload initial
    // velocity through a replacement buffer without touching the immediate context.
    D3D11_BUFFER_DESC d={};s->buffers[1]->GetDesc(&d);
    vector<Grain> asleep(N,{0,0,0,36});
    D3D11_SUBRESOURCE_DATA init={asleep.data(),0,0};
    s->uav[1].Reset();s->buffers[1].Reset();
    check(dev->CreateBuffer(&d,&init,&s->buffers[1]),"Initial velocities failed");
    check(dev->CreateUnorderedAccessView(s->buffers[1].Get(),nullptr,&s->uav[1]),"Initial velocity view failed");
    return new Scene{s};
}catch(exception&e){problem=e.what();return nullptr;}
API Packet* Queue(Scene* s,const Pose* p,int steps){return new Packet{s->state,*p,clamp(steps,0,16)};}
static void __stdcall execute(int,void* data){
    unique_ptr<Packet> packet((Packet*)data);
    ComPtr<ID3D11DeviceContext> ctx;packet->keep->device->GetImmediateContext(&ctx);
    packet->keep->advance(ctx.Get(),packet->target,packet->steps);
}
API void* Callback(){return (void*)execute;}
API void Destroy(Scene* s){delete s;}
#endif




