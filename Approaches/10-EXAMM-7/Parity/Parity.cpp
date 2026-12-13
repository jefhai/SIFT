#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <iostream>
#include <stdexcept>
#include "Parity.hlsl"
using Microsoft::WRL::ComPtr;
void check(HRESULT hr){if(FAILED(hr))throw std::runtime_error("D3D failure "+std::to_string(hr));}
int main()try{
    ComPtr<ID3DBlob> code,error;
    HRESULT hr=D3DCompileFromFile(L"Parity.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        "main","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&error);
    if(error)std::cerr<<(char*)error->GetBufferPointer();
    check(hr);
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,
                            D3D11_SDK_VERSION,&dev,nullptr,&ctx));
    ComPtr<ID3D11ComputeShader> shader;
    check(dev->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&shader));
    D3D11_BUFFER_DESC d{};
    constexpr int count=64*32;
    d.ByteWidth=count*sizeof(Sample);
    d.StructureByteStride=sizeof(Sample);
    d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    ComPtr<ID3D11Buffer> gpu,cpu;
    check(dev->CreateBuffer(&d,nullptr,&gpu));
    ComPtr<ID3D11UnorderedAccessView> uav;
    check(dev->CreateUnorderedAccessView(gpu.Get(),nullptr,&uav));
    d.MiscFlags=0;d.BindFlags=0;d.StructureByteStride=0;
    d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    check(dev->CreateBuffer(&d,nullptr,&cpu));
    ctx->CSSetShader(shader.Get(),nullptr,0);
    ctx->CSSetUnorderedAccessViews(0,1,uav.GetAddressOf(),nullptr);
    ctx->Dispatch(1,1,1);
    ctx->CopyResource(cpu.Get(),gpu.Get());
    D3D11_MAPPED_SUBRESOURCE map{};
    check(ctx->Map(cpu.Get(),0,D3D11_MAP_READ,0,&map));
    auto rows=static_cast<const Sample*>(map.pData);
    const char* labels[]={"pair.normal","pair.tangent","pair.friction","pair.historyX","pair.historyY",
        "wall.normal","wall.tangent","wall.friction","wall.historyX","wall.historyY",
        "gravity.x","gravity.y","gravity.z","context.message","context.pool",
        "flight.dx","flight.dy","flight.dz","material.mass","material.spin"};
    constexpr int channels=sizeof(labels)/sizeof(*labels);
    static_assert(sizeof(Sample)==channels*sizeof(float));
    double peak[channels]{},sum[channels]{};
    for(int i=0;i<64;i++){
        float2 p{},s{};
        for(int j=0;j<32;j++){
            auto ref=probe(i,j,p,s);
            for(int k=0;k<channels;k++){
                double delta=std::abs(double(ref.v[k])-rows[32*i+j].v[k]);
                if(!std::isfinite(delta))throw std::runtime_error("non-finite output");
                peak[k]=std::max(peak[k],delta);sum[k]+=delta;
            }
        }
    }
    ctx->Unmap(cpu.Get(),0);
    bool ok=true;
    std::cout<<"channel,samples,max_absolute_error,mean_absolute_error\n";
    for(int k=0;k<channels;k++){
        std::cout<<labels[k]<<","<<count<<","<<peak[k]<<","<<sum[k]/count<<"\n";
        ok&=peak[k]<(k==18?1e-10:k>=15?1e-8:1e-5);
    }
    return ok?0:1;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 2;}
