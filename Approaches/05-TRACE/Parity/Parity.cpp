// Standalone parity for exported per-edge graph functions, no scene or DLL.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Microsoft::WRL::ComPtr;
namespace fs=std::filesystem;
constexpr int inputs=50, outputs=45;
constexpr double absolute=1e-4, relative=2e-5, forceScale=4.5e-5;
using Input=std::array<float,inputs>;
using Reference=std::array<double,outputs>;
static_assert(sizeof(Input)==inputs*sizeof(float));
struct Head {const char* label;int width; double unit=1.;};
constexpr Head heads[]={
    {"node",4},{"edge",4},{"init",4},{"score",1},{"value",4},{"update",4},
    {"msg0",4},{"next0",4},{"msg1",4},{"next1",4},{"external",3},
    {"fn_N",1,forceScale},{"ft_N",3,forceScale},{"mu",1}
};
constexpr int width(){int n=0;for(auto h:heads)n+=h.width;return n;}
static_assert(width()==outputs);
void check(HRESULT code,const char* message){
    if(FAILED(code)){
        std::ostringstream info;
        info<<message<<" (HRESULT 0x"<<std::hex<<static_cast<unsigned long>(code)<<')';
        throw std::runtime_error(info.str());
    }
}

// Scalar addressing avoids cbuffer packing assumptions at float3 boundaries.
// Only the 50 input fields of each row are bound to the graphics device.
constexpr char probe[]=R"HLSL(
StructuredBuffer<float> parityX : register(t0);
RWStructuredBuffer<float> parityY : register(u0);
float3 pRead3(uint i){return float3(parityX[i],parityX[i+1],parityX[i+2]);}
float4 pRead4(uint i){return float4(pRead3(i),parityX[i+3]);}
void pStore3(uint i,float3 v){parityY[i]=v.x;parityY[i+1]=v.y;parityY[i+2]=v.z;}
void pStore4(uint i,float4 v){pStore3(i,v.xyz);parityY[i+3]=v.w;}
[numthreads(64,1,1)]
void Probe(uint id:SV_DispatchThreadID){
    uint size,stride;
    parityX.GetDimensions(size,stride);
    uint i=50*id, o=45*id;
    if(i>=size)return;
    float3 dx=pRead3(i+7),dv=pRead3(i+10);
    float dist=parityX[i+13];
    float4 edge=gEdge(dx,dv,dist);
    float4 mem=gUpdate(edge,pRead4(i+14),pRead4(i+18));
    float4 self0=pRead4(i+22), self1=pRead4(i+34);
    pStore4(o,gNode(pRead3(i),pRead3(i+3),parityX[i+6]));
    pStore4(o+4,edge);
    pStore4(o+8,gInit(dx,dv,dist));
    parityY[o+12]=gScore(edge);
    pStore4(o+13,gValue(edge));
    pStore4(o+17,mem);
    pStore4(o+21,gMsg0(edge,mem,self0,pRead4(i+26)));
    pStore4(o+25,gNext0(self0,pRead4(i+30)));
    pStore4(o+29,gMsg1(edge,mem,self1,pRead4(i+38)));
    pStore4(o+33,gNext1(self1,pRead4(i+42)));
    pStore3(o+37,gExternal(pRead4(i+46)));
    float fn,mu;float3 ft;
    gForce(edge,mem,fn,ft,mu);
    parityY[o+40]=fn;
    pStore3(o+41,ft);
    parityY[o+44]=mu;
}
)HLSL";

struct Model {
    std::string name;
    std::vector<Input> x;
    std::vector<Reference> y;
    ComPtr<ID3DBlob> code;
    Model(const fs::path& dir,const std::string& source,const char* label,bool evolved):name(label){
        const auto path=dir/(name+".txt");
        std::ifstream in(path);
        if(!in)throw std::runtime_error("Missing "+path.string());
        std::string line;
        while(std::getline(in,line)){
            std::istringstream row(line);
            const auto at=path.string()+" row "+std::to_string(x.size()+1);
            auto& features=x.emplace_back();
            auto& expected=y.emplace_back();
            for(float& v:features)
                if(!(row>>v)||!std::isfinite(v))throw std::runtime_error(at+" invalid input");
            for(double& v:expected)
                if(!(row>>v)||!std::isfinite(v))throw std::runtime_error(at+" invalid reference");
            std::string extra;
            if(row>>extra)throw std::runtime_error(at+" more than 95 values");
            if(expected[40]<0 || expected[44]<.099999 || expected[44]>1.000001)
                throw std::runtime_error(at+" reference normal force or friction coefficient outside model bounds");
        }
        if(!in.eof()||x.size()!=32)throw std::runtime_error("Expected 32 exported probes for "+name);
        const D3D_SHADER_MACRO macros[]={{"EXAMM3","1"},{nullptr,nullptr}};
        ComPtr<ID3DBlob> messages;
        const auto hr=D3DCompile(source.data(),source.size(),"Networks.hlsl",evolved?macros:nullptr,nullptr,
                                 "Probe","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&messages);
        if(messages)std::cerr.write(static_cast<const char*>(messages->GetBufferPointer()),messages->GetBufferSize());
        check(hr,"Compiling parity probe");
        std::cout<<name<<" rows="<<x.size()<<" checked_scalars="<<x.size()*outputs
                 <<" shader_bytes="<<code->GetBufferSize()<<'\n';
    }
    bool verify(const std::vector<float>& values)const{
        bool ok=true;
        int first=0;
        for(const auto& head:heads){
            double square=0,peak=0,ratio=-1;
            std::size_t failures=0,worst=0;
            int component=0;
            for(std::size_t i=0;i<x.size();++i)for(int j=0;j<head.width;++j){
                const auto actual=values[i*outputs+first+j];
                if(!std::isfinite(actual))
                    throw std::runtime_error(name+" "+head.label+" nonfinite output, row "+std::to_string(i+1));
                if((first==40 && actual<0) || (first==44 && (actual<.099999f || actual>1.000001f)))
                    throw std::runtime_error(name+" "+head.label+" outside model bounds, row "+std::to_string(i+1));
                const double expected=y[i][first+j],delta=std::abs(actual-expected);
                const double allowed=absolute*head.unit+relative*std::abs(expected);
                peak=std::max(peak,delta);square+=delta*delta;
                if(delta>allowed)++failures;
                if(delta/allowed>ratio){ratio=delta/allowed;worst=i;component=j;}
            }
            std::cout<<name<<" "<<head.label<<" max_abs="<<peak<<" rms="<<std::sqrt(square/(x.size()*head.width))
                     <<" max_tolerance_fraction="<<ratio<<" failed="<<failures<<'\n';
            if(failures){
                ok=false;
                std::cerr<<name<<' '<<head.label<<" worst row "<<worst+1<<" component "<<component
                         <<" expected "<<y[worst][first+component]<<" observed "<<values[worst*outputs+first+component]<<'\n';
            }
            first+=head.width;
        }
        return ok;
    }
};

struct Device {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    Device(){
        const D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,D3D11_SDK_VERSION,
                                 &device,nullptr,&ctx),"Hardware Direct3D 11 required");
    }
    ComPtr<ID3D11Buffer> buffer(UINT bytes,UINT binding,const void* initial=nullptr){
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=bytes;d.BindFlags=binding;
        if(binding){
            d.StructureByteStride=sizeof(float);
            d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        }else{
            d.Usage=D3D11_USAGE_STAGING;
            d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        }
        D3D11_SUBRESOURCE_DATA seed{initial,0,0};
        ComPtr<ID3D11Buffer> result;
        check(device->CreateBuffer(&d,initial?&seed:nullptr,&result),"Probe buffer");
        return result;
    }
    bool replay(const Model& model){
        ComPtr<ID3D11ComputeShader> shader;
        check(device->CreateComputeShader(model.code->GetBufferPointer(),model.code->GetBufferSize(),nullptr,&shader),
              "Create parity shader");
        // Poison every output. An omitted component or incomplete dispatch fails.
        std::vector<float> values(model.x.size()*outputs,std::numeric_limits<float>::quiet_NaN());
        const auto bytes=UINT(values.size()*sizeof(float));
        auto x=buffer(UINT(model.x.size()*sizeof(Input)),D3D11_BIND_SHADER_RESOURCE,model.x.data());
        auto y=buffer(bytes,D3D11_BIND_UNORDERED_ACCESS,values.data());
        auto stage=buffer(bytes,0);
        ComPtr<ID3D11ShaderResourceView> srv;
        ComPtr<ID3D11UnorderedAccessView> uav;
        check(device->CreateShaderResourceView(x.Get(),nullptr,&srv),"Input view");
        check(device->CreateUnorderedAccessView(y.Get(),nullptr,&uav),"Output view");
        ctx->CSSetShaderResources(0,1,srv.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,1,uav.GetAddressOf(),nullptr);
        ctx->CSSetShader(shader.Get(),nullptr,0);
        ctx->Dispatch(UINT((model.x.size()+63)/64),1,1);
        ctx->ClearState();
        ctx->CopyResource(stage.Get(),y.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(stage.Get(),0,D3D11_MAP_READ,0,&map),"Read back graph predictions");
        std::copy_n(static_cast<const float*>(map.pData),values.size(),values.begin());
        ctx->Unmap(stage.Get(),0);
        return model.verify(values);
    }
};
} // namespace

int main(int argc,char** argv)try{
    if(argc<2||argc>3||(argc==3 && std::string(argv[2])!="--compile-only"))
        throw std::invalid_argument("Usage: Parity.exe TRAINING_DIRECTORY [--compile-only]");
    const fs::path dir=argv[1];
    std::ifstream shader(dir/"Networks.hlsl",std::ios::binary);
    if(!shader)throw std::runtime_error("Missing Networks.hlsl");
    std::ostringstream text;
    text<<shader.rdbuf()<<"\n"<<probe;
    const std::string source=text.str();
    std::cout<<std::setprecision(10);
    const Model gru(dir,source,"GRU",false), evolved(dir,source,"EXAMM3",true);
    if(argc==3){std::cout<<"Compiled both probes, GPU comparison skipped\n";return 0;}
    std::cout<<"absolute="<<absolute<<" relative="<<relative<<" force_scale_N="<<forceScale<<'\n';
    Device gpu;
    const bool a=gpu.replay(gru),b=gpu.replay(evolved);
    if(!a||!b)throw std::runtime_error("Exported graph exceeded numerical tolerance");
    std::cout<<"PASS both graph exports, "<<(gru.x.size()+evolved.x.size())*outputs<<" scalar comparisons\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"Parity FAILED: "<<e.what()<<'\n';return 1;}
