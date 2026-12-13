// Run in this folder via Parity.ps1. No DLL or scene modifications required.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include "../03-EXAMM/ContactLab/resting/results/slope-5167/Model.h"

using namespace std;
using Microsoft::WRL::ComPtr;
static_assert(sizeof(void*)==8);
constexpr int traces=8, frames=64, rowCount=traces*frames;
constexpr double tolerance=2e-5;
using Sample=array<float,11>;
using Triple=array<float,3>;
struct Row {float slope,shear;Triple state;};
static_assert(sizeof(Row)==20 && sizeof(Triple)==12);
void require(bool valid,const char* reason){if(!valid)throw runtime_error(reason);}
void check(HRESULT hr,const char* reason){
    if(FAILED(hr)){fprintf(stderr,"HRESULT 0x%08lx\n",static_cast<unsigned long>(hr));throw runtime_error(reason);}
}

// Dispatch once per observation. Permute lane assignments every frame while
// preserving contact identity in the buffer. Parallel replicas start from
// cleared / deliberately stale memory. At frame 64 every slot changes owner.
constexpr char shader[]=R"(
#include "Genome.hlsl"
cbuffer Clock : register(b0) {uint tick;};
StructuredBuffer<float> inputs : register(t0);
RWStructuredBuffer<float3> history : register(u0);
struct Record {float2 raw; float3 state;};
RWStructuredBuffer<Record> records : register(u1);
[numthreads(16,1,1)]
void Replay(uint lane : SV_GroupIndex){
    uint f=tick%64, passNo=tick/64;
    uint slot=(lane+5*tick)%16;
    uint traceNo=(slot+3*passNo)%8;
    uint index=traceNo*64+f;
    float x[11];
    [unroll] for(uint j=0;j<11;++j)x[j]=inputs[11*index+j];
    float3 h=history[slot];
    Record r;
    r.raw=evaluate947(x,f!=0,h);
    r.state=h;
    history[slot]=h;
    records[(passNo*2+slot/8)*512+index]=r;
}
)";

struct Dataset {
    array<Sample,rowCount> input{};
    array<ContactModel::Force,rowCount> reference{};
    Dataset(){
        for(int t=0;t<traces;t++){
            ContactModel model;model.reset();
            ifstream file("../03-EXAMM/ContactLab/reference/data/test0"+to_string(t+1)+".csv");
            string line;
            require(bool(getline(file,line)) && line=="ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft",
                    "Missing trace or unexpected column order");
            for(int f=0;f<frames;f++){
                require(bool(getline(file,line)),"Short test trace");
                replace(line.begin(),line.end(),',',' ');
                istringstream row(line);
                double x[13];
                for(double& v:x)require(bool(row>>v)&&isfinite(v),"Invalid test row");
                string extra;require(!(row>>extra),"Extra test data");
                int index=t*frames+f;
                for(int j=0;j<11;j++){
                    input[index][j]=float(x[j]);
                    if((j<3||j>=6)&&f)require(input[index][j]==input[t*frames][j],"Changing material data");
                }
                reference[index]=model.step(x); // Full precision inputs. Leave both outputs undecoded.
            }
            require(!(file>>line),"Long test trace");
        }
    }
    void verify(const Row* gpu)const{
        double slope=0,shear=0,birth=0,replay=0,stateGap=0;
        for(int i=0;i<rowCount;i++)for(int run=0;run<4;run++){
            const Row& r=gpu[run*rowCount+i];
            double a=abs(r.slope-reference[i].fn),b=abs(r.shear-reference[i].ft);
            require(isfinite(a)&&isfinite(b),"Nonfinite prediction");
            slope=max(slope,a);shear=max(shear,b);
            if(i%frames==0)birth=max({birth,a,b});
            replay=max({replay,abs(double(r.slope)-gpu[i].slope),abs(double(r.shear)-gpu[i].shear)});
            for(int j=0;j<3;j++){
                require(isfinite(r.state[j]),"Nonfinite recurrent state");
                stateGap=max(stateGap,abs(double(r.state[j])-gpu[i].state[j]));
            }
        }
        int distinguishable=0;
        for(int t=0;t<traces;t+=2)for(int f=29;f<=35;f++){
            int a=t*frames+f,b=a+frames;
            require(input[a]==input[b],"Expected matching instantaneous observations");
            double gap=reference[a].ft-reference[b].ft;
            if(abs(gap)>2*tolerance){
                ++distinguishable;
                for(int run=0;run<4;run++)
                    require(gap*(gpu[run*rowCount+a].shear-gpu[run*rowCount+b].shear)>0,
                            "Shear histories no longer distinguishable");
            }
        }
        printf("genome=947 traces=8 frames=64 replicas=4 GPU_updates=%d births=32 matched_shear_pairs=%d/28\n",
               rowCount*4,distinguishable);
        printf("max_abs_raw_slope=%.10g max_abs_raw_shear=%.10g max_birth_error=%.10g "
               "max_replay_gap=%.10g max_state_gap=%.10g tolerance=%.10g\n",slope,shear,birth,replay,stateGap,tolerance);
        require(distinguishable>0,"No distinguishable paired histories");
        require(max({slope,shear,replay,stateGap})<=tolerance,"Genome parity mismatch");
    }
};

int main()try{
    Dataset data;
    ComPtr<ID3DBlob> code,diagnostics;
    auto hr=D3DCompile(shader,sizeof(shader)-1,"Parity.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
                       "Replay","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&diagnostics);
    if(diagnostics)fwrite(diagnostics->GetBufferPointer(),1,diagnostics->GetBufferSize(),stderr);
    check(hr,"Compiling Genome.hlsl");
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,
          D3D11_SDK_VERSION,&dev,nullptr,&ctx),"Hardware D3D11 device required");
    ComPtr<ID3D11ComputeShader> cs;
    check(dev->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&cs),"Parity shader");
    auto buffer=[&](UINT bytes,UINT stride,UINT bind,const void* init=nullptr){
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=bytes;d.BindFlags=bind;d.StructureByteStride=stride;
        if(stride)d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        if(!bind){d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;}
        D3D11_SUBRESOURCE_DATA seed{init,0,0};
        ComPtr<ID3D11Buffer> result;
        check(dev->CreateBuffer(&d,init?&seed:nullptr,&result),"Parity buffer");return result;
    };
    array<Triple,16> stale{};
    for(int j=8;j<16;j++)stale[j]={-.83f,.52f,.21f+.04f*j};
    auto features=buffer(sizeof(data.input),4,D3D11_BIND_SHADER_RESOURCE,data.input.data());
    auto state=buffer(sizeof(stale),sizeof(Triple),D3D11_BIND_UNORDERED_ACCESS,stale.data());
    auto clockBuffer=buffer(16,0,D3D11_BIND_CONSTANT_BUFFER);
    constexpr UINT bytes=4*rowCount*sizeof(Row);
    auto out=buffer(bytes,sizeof(Row),D3D11_BIND_UNORDERED_ACCESS),readback=buffer(bytes,0,0);
    ComPtr<ID3D11ShaderResourceView> srv;
    ComPtr<ID3D11UnorderedAccessView> history,records;
    check(dev->CreateShaderResourceView(features.Get(),nullptr,&srv),"Feature view");
    check(dev->CreateUnorderedAccessView(state.Get(),nullptr,&history),"History view");
    check(dev->CreateUnorderedAccessView(out.Get(),nullptr,&records),"Output view");
    ID3D11UnorderedAccessView* views[]={history.Get(),records.Get()};
    ctx->CSSetUnorderedAccessViews(0,2,views,nullptr);
    ctx->CSSetShaderResources(0,1,srv.GetAddressOf());
    ctx->CSSetConstantBuffers(0,1,clockBuffer.GetAddressOf());
    ctx->CSSetShader(cs.Get(),nullptr,0);
    for(unsigned f=0;f<2*frames;f++){
        const UINT time[4]={f,0,0,0};
        ctx->UpdateSubresource(clockBuffer.Get(),0,nullptr,time,0,0);
        ctx->Dispatch(1,1,1);
    }
    ctx->ClearState();ctx->CopyResource(readback.Get(),out.Get());
    D3D11_MAPPED_SUBRESOURCE map{};
    check(ctx->Map(readback.Get(),0,D3D11_MAP_READ,0,&map),"Parity readback");
    array<Row,rowCount*4> result;
    copy_n(static_cast<const Row*>(map.pData),result.size(),result.begin());
    ctx->Unmap(readback.Get(),0);
    data.verify(result.data());
    puts("PASS raw CPU/GPU predictions, dirty births and per-contact replay");
    return 0;
}catch(const exception& e){fprintf(stderr,"Parity FAILED: %s\n",e.what());return 1;}
