// Standalone D3D11 timing on held-out prescribed contacts. No Unity required.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>
#include <algorithm>
#include <string>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <filesystem>
#include <cmath>
#include <vector>
#include <memory>
#include <cstring>
#include <stdexcept>
#include <cstdio>
using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;
constexpr unsigned M=131072,L=64,T=8;
using Forces=array<float,2>;
using Batch=array<Forces,L*T>;
void require(bool yes,const string& message){ if(!yes)throw runtime_error(message); }
void ok(HRESULT hr,const string& where){ require(SUCCEEDED(hr),where); }
struct View{ComPtr<ID3D11Buffer> data;ComPtr<ID3D11UnorderedAccessView> uav;};
struct GPU{
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> in,constants,staging;
    ComPtr<ID3D11ShaderResourceView> input;
    View output,replay;
    View rw(unsigned num,unsigned stride){
        View v;
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=num*stride;d.StructureByteStride=stride;
        d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        ok(dev->CreateBuffer(&d,nullptr,&v.data),"State buffer");
        ok(dev->CreateUnorderedAccessView(v.data.Get(),nullptr,&v.uav),"State view");
        return v;
    }
    GPU(const float* features){
        ok(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"D3D11 hardware device");
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=L*T*11*4;d.StructureByteStride=4;d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA init{features,0,0};
        ok(dev->CreateBuffer(&d,&init,&in),"Features");
        ok(dev->CreateShaderResourceView(in.Get(),nullptr,&input),"Feature view");
        ctx->CSSetShaderResources(0,1,input.GetAddressOf());
        d={};d.ByteWidth=16;d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        ok(dev->CreateBuffer(&d,nullptr,&constants),"Step");
        ctx->CSSetConstantBuffers(0,1,constants.GetAddressOf());
        d={};d.ByteWidth=sizeof(Batch);d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        ok(dev->CreateBuffer(&d,nullptr,&staging),"Copy");
        output=rw(M,8);replay=rw(L*T,8);
    }
    ComPtr<ID3D11Query> newQuery(D3D11_QUERY type){
        ComPtr<ID3D11Query> q;
        D3D11_QUERY_DESC d{type,0};ok(dev->CreateQuery(&d,&q),"Timer");
        return q;
    }
    template<class R>R get(ID3D11Query* q){
        R result{};
        for(unsigned i=0;i<10000;i++){
            HRESULT hr=ctx->GetData(q,&result,sizeof(result),0);
            if(hr==S_OK)return result;
            ok(hr,"GPU measurement"); Sleep(1);
        }
        throw runtime_error("GPU timer expired");
    }
    Batch run(const Path& dir,const string& name){
        Path file=dir/(name+".hlsl");
        ifstream src(file);string line;getline(src,line);getline(src,line);
        require(line.rfind("#define WORDS ",0)==0,"Missing state size in "+name);
        unsigned words=stoul(line.substr(14));
        require(words<200,"State too large");
        ComPtr<ID3DBlob> bin,diag;
        HRESULT status=D3DCompileFromFile(file.c_str(),nullptr,nullptr,"Evaluate","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&bin,&diag);
        if(FAILED(status)&&diag)fprintf(stderr,"%s\n",(const char*)diag->GetBufferPointer());
        ok(status,name+" compilation");
        ComPtr<ID3D11ComputeShader> shader;
        ok(dev->CreateComputeShader(bin->GetBufferPointer(),bin->GetBufferSize(),nullptr,&shader),"Shader");
        ctx->CSSetShader(shader.Get(),nullptr,0);
        View mem=rw(max(words,1u)*M,4);
        auto range=newQuery(D3D11_QUERY_TIMESTAMP_DISJOINT);
        auto start=newQuery(D3D11_QUERY_TIMESTAMP),end=newQuery(D3D11_QUERY_TIMESTAMP);
        ID3D11UnorderedAccessView* views[]={mem.uav.Get(),output.uav.Get(),replay.uav.Get()};
        ctx->CSSetUnorderedAccessViews(0,3,views,nullptr);
        vector<double> timings;
        for(unsigned pass=0;pass<8;pass++){
            ctx->Begin(range.Get());ctx->End(start.Get());
            for(unsigned f=0;f<L;f++){
                unsigned step[]={M,f,0,0};
                ctx->UpdateSubresource(constants.Get(),0,nullptr,step,0,0);
                ctx->Dispatch(M/128,1,1);
            }
            ctx->End(end.Get());ctx->End(range.Get());
            auto r=get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(range.Get());
            auto a=get<UINT64>(start.Get()),b=get<UINT64>(end.Get());
            if(pass>0&&!r.Disjoint && b>a)timings.push_back(1e6*(b-a)/r.Frequency/L);
        }
        require(timings.size()>=4,"Too many disjoint timestamps");
        sort(timings.begin(),timings.end());
        printf("%s state_bytes=%u median_us=%.4f low_us=%.4f high_us=%.4f batches=%zu\n",name.c_str(),
            words*4,timings[timings.size()/2],timings.front(),timings.back(),timings.size());
        ID3D11UnorderedAccessView* none[3]{};
        ctx->CSSetUnorderedAccessViews(0,3,none,nullptr);
        ctx->CopyResource(staging.Get(),replay.data.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        ok(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Read replay");
        Batch result;
        memcpy(result.data(),map.pData,sizeof(result));ctx->Unmap(staging.Get(),0);
        for(auto& f:result)require(isfinite(f[0])&&isfinite(f[1]),"Bad prediction");
        return result;
    }
};
#ifndef SIFT_REPLAY_LIBRARY
int main(int argc,char** argv)try{
    require(argc==4,"Replay.exe reference/data shaders output.csv");
    array<float,L*T*11> x{};Batch y{};
    for(unsigned t=0;t<T;t++){
        ifstream in(Path(argv[1])/("test0"+to_string(t+1)+".csv"));string text;
        getline(in,text);
        require(text=="ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft","Schema");
        for(unsigned f=0;f<L;f++){
            require(bool(getline(in,text)),"Short input");
            replace(text.begin(),text.end(),',',' ');istringstream row(text);
            unsigned i=f*T+t;
            for(unsigned k=0;k<11;k++)row>>x[i*11+k];row>>y[i][0]>>y[i][1];require(bool(row),"Invalid feature");
            for(unsigned k:{0u,1u,2u,6u,7u,8u,9u,10u})
                require(x[i*11+k]==x[t*11+k],"This shader requires fixed properties over each contact");
        }
    }
    auto gpu=make_unique<GPU>(x.data());
    printf("Pairs=%u Steps=%u DistinctHistories=%u\n",M,L,T);
    Batch law=gpu->run(argv[2],"Law"),gru=gpu->run(argv[2],"Manual"),examm=gpu->run(argv[2],"Evolved"),
          compact=gpu->run(argv[2],"Short");
    ofstream out(argv[3]);out.exceptions(ios::failbit|ios::badbit);
    out<<"file,frame,fn,ft,law_fn,law_ft,gru_fn,gru_ft,examm_fn,examm_ft,short_fn,short_ft\n"<<setprecision(10);
    for(unsigned t=0;t<T;t++)for(unsigned f=0;f<L;f++){
        unsigned i=f*T+t;
        require(abs(y[i][0]-law[i][0])<2e-6f&&abs(y[i][1]-law[i][1])<2e-6f,"Law mismatch");
        out<<"test0"<<t+1<<','<<f;
        for(auto* b:{&y,&law,&gru,&examm,&compact})out<<','<<(*b)[i][0]<<','<<(*b)[i][1];
        out<<'\n';
    }
    return 0;
}catch(const exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
#endif
