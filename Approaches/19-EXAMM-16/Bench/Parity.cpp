// Standalone D3D11 contact kernel replay. Run from the solver via parity.py.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wrl/client.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
using Microsoft::WRL::ComPtr;
void check(HRESULT hr,const char* name){
    if(FAILED(hr)){cerr<<"HRESULT 0x"<<hex<<hr<<dec<<" ";throw runtime_error(name);}
}
int wmain(int argc,wchar_t** argv)try{
    if(argc!=3)throw runtime_error("Parity.exe INPUT OUTPUT");
    constexpr UINT count=330*48,bytes=2*count*8*sizeof(float);
    vector<float> rows(count*12);
    ifstream input(filesystem::path(argv[1]),ios::binary|ios::ate);
    if(!input||input.tellg()!=streamoff(rows.size()*4)||
       !input.seekg(0).read(reinterpret_cast<char*>(rows.data()),rows.size()*4))
        throw runtime_error("Incorrect fixture data");
    ComPtr<ID3DBlob> code,errors;
    ifstream source("Bench/Parity.hlsl");
    string program((istreambuf_iterator<char>(source)),istreambuf_iterator<char>());
    if(program.empty())throw runtime_error("Cannot load Bench/Parity.hlsl");
    HRESULT hr=D3DCompile(program.data(),program.size(),"Parity.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        "TestContact","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&errors);
    if(errors)cerr<<static_cast<char*>(errors->GetBufferPointer())<<endl;
    check(hr,"HLSL compilation");
    ComPtr<ID3D11Device> d;
    ComPtr<ID3D11DeviceContext> ctx;
    D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,
                            D3D11_SDK_VERSION,&d,nullptr,&ctx),"D3D11 hardware device");
    ComPtr<IDXGIDevice> dxgi;
    ComPtr<IDXGIAdapter> adapter;
    DXGI_ADAPTER_DESC desc{};
    check(d.As(&dxgi),"DXGI device");
    check(dxgi->GetAdapter(&adapter),"Adapter");
    check(adapter->GetDesc(&desc),"Adapter name");
    wcout<<desc.Description<<endl;
    ComPtr<ID3D11ComputeShader> shader;
    check(d->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&shader),"Create shader");
    ComPtr<ID3D11Buffer> data,output,staging;
    ComPtr<ID3D11ShaderResourceView> srv;
    ComPtr<ID3D11UnorderedAccessView> uav;
    D3D11_BUFFER_DESC b{};
    b.ByteWidth=count*12*4;b.StructureByteStride=12*4;
    b.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;b.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA init{rows.data(),0,0};
    check(d->CreateBuffer(&b,&init,&data),"Inputs");
    check(d->CreateShaderResourceView(data.Get(),nullptr,&srv),"Input view");
    b.ByteWidth=bytes;b.StructureByteStride=8*4;b.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    check(d->CreateBuffer(&b,nullptr,&output),"Outputs");
    check(d->CreateUnorderedAccessView(output.Get(),nullptr,&uav),"Output view");
    b={};b.ByteWidth=bytes;b.Usage=D3D11_USAGE_STAGING;b.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    check(d->CreateBuffer(&b,nullptr,&staging),"Staging");
    ctx->CSSetShader(shader.Get(),nullptr,0);
    ctx->CSSetShaderResources(0,1,srv.GetAddressOf());
    ctx->CSSetUnorderedAccessViews(0,1,uav.GetAddressOf(),nullptr);
    ctx->Dispatch((330+63)/64,1,1);
    ctx->CopyResource(staging.Get(),output.Get());
    D3D11_MAPPED_SUBRESOURCE map{};
    check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Result readback");
    ofstream out(filesystem::path(argv[2]),ios::binary);
    out.write(reinterpret_cast<const char*>(map.pData),bytes);
    ctx->Unmap(staging.Get(),0);
    out.close();
    if(!out)throw runtime_error("Writing output failed");
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
