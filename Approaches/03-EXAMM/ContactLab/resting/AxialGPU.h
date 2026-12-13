#pragma once
#include "Loads.h"
#include "../fitness/Device.h"
namespace rest {
inline string source(Path file){
    ifstream in(file);require(in.good(),"Missing "+file.string());
    return string(istreambuf_iterator<char>(in),{});
}
inline axial::Pair challenge(int slot){
    return slot<48?axial::Pair(slot,0):axial::Pair(slot-48,2);
}
struct AxialGPU {
    static constexpr unsigned count=104;
    string shader;
    ofstream table;
    array<float,11*L*T> packed{};
    unique_ptr<GPU> gpu;
    View history,output;
    ComPtr<ID3D11Buffer> staging;
    AxialGPU(Path lab,Path dest):shader(source(lab/"resting/Axial.hlsl")){
        table.exceptions(ios::badbit|ios::failbit);
        table.open(dest/"gpu_loads.csv");
        table<<setprecision(12)<<"run,bank,case,steps,gaps,rmse_rel,speed_rel,settled\n";
        for(int i=0;i<count;i++){
            auto p=challenge(i);
            double x[]={p.ra/.0016,p.rb/.0016,p.m/.000013,0,0,0,p.kn/300,p.kt/300,p.zn/.25,p.zt/.25,p.mu,p.load};
            copy_n(x,12,packed.data()+12*i);
        }
        gpu=make_unique<GPU>(packed.data());
        history=gpu->rw(64*count,4);output=gpu->rw(count,16);
        D3D11_BUFFER_DESC d{};d.ByteWidth=count*16;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        ok(gpu->dev->CreateBuffer(&d,nullptr,&staging),"Axial staging");
    }
    void check(const string& name,const fit::Network& net,const string& program){
        string code=shader,marker="/*RESOLVER*/";
        size_t start=program.find("/*NETWORK*/"),end=program.find("outputForce[slot]");
        require(start<end&&end!=string::npos,"Missing resolver body");
        code.replace(code.find(marker),marker.size(),program.substr(start,end-start));
        code=fit::emit(net,code);
        ComPtr<ID3DBlob> bin,diag;
        HRESULT hr=D3DCompile(code.data(),code.size(),"axial",nullptr,nullptr,"Evaluate","cs_5_0",
                              D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&bin,&diag);
        if(FAILED(hr)&&diag)throw runtime_error((const char*)diag->GetBufferPointer());
        ok(hr,"Compile axial");
        ComPtr<ID3D11ComputeShader> kernel;
        ok(gpu->dev->CreateComputeShader(bin->GetBufferPointer(),bin->GetBufferSize(),nullptr,&kernel),"Axial shader");
        auto ctx=gpu->ctx;
        ctx->CSSetShader(kernel.Get(),nullptr,0);
        ID3D11UnorderedAccessView* views[]={history.uav.Get(),output.uav.Get()};
        ctx->CSSetUnorderedAccessViews(0,2,views,nullptr);
        ctx->Dispatch((count+31)/32,1,1);
        ID3D11UnorderedAccessView* empty[2]{};
        ctx->CSSetUnorderedAccessViews(0,2,empty,nullptr);
        ctx->CopyResource(staging.Get(),output.data.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        ok(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Read axial");
        array<float,4*count> data;
        copy_n(static_cast<const float*>(map.pData),data.size(),data.begin());
        ctx->Unmap(staging.Get(),0);
        for(int i=0;i<count;++i){
            const auto* a=&data[4*i];
            const bool completed=a[0]==axial::horizon;
            table<<name<<','<<(i<48?"legacy":"depth")<<','<<(i<48?i:i-48)<<','<<a[0]<<',';
            if(completed)table<<a[1]<<','<<a[2]<<','<<a[3];
            else table<<",,";
            table<<','<<(completed&&a[1]==0&&a[2]<=.10f&&a[3]<=.05f)<<'\n';
        }
    }
};
} // namespace rest
