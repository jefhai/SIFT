// Software-only Direct3D 11 test of the deployed network.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
using Microsoft::WRL::ComPtr;

void check(HRESULT hr,const char* msg){
    if(FAILED(hr))throw runtime_error(string(msg)+" (HRESULT "+to_string(hr)+")");
}
int main(int argc,char** argv)try{
    if(argc!=5)throw runtime_error("Parity.exe Parity.hlsl rows.bin predictions.bin ARM");
    SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
    constexpr unsigned windowBytes=56*32*sizeof(float);
    auto bytes=filesystem::file_size(argv[2]);
    if(!bytes || bytes%windowBytes || bytes>windowBytes*65536ull)
        throw runtime_error("Invalid input length");
    unsigned count=unsigned(bytes/windowBytes);
    vector<float> x(bytes/sizeof(float));
    ifstream input(argv[2],ios::binary);
    if(!input.read(reinterpret_cast<char*>(x.data()),bytes))
        throw runtime_error("Input read failed");
    ComPtr<ID3DBlob> kernel,errors;
    const string arm=argv[4];
    if(arm!="DEM"&&arm!="MPM"&&arm!="Hybrid")throw runtime_error("Unknown arm");
    D3D_SHADER_MACRO flags[]={{arm.c_str(),"1"},{nullptr,nullptr}};
    HRESULT hr=D3DCompileFromFile(filesystem::path(argv[1]).c_str(),flags,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        "Replay","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&kernel,&errors);
    if(errors)cerr<<static_cast<const char*>(errors->GetBufferPointer())<<endl;
    check(hr,"Compile replay shader");
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,D3D11_CREATE_DEVICE_SINGLETHREADED,
        &level,1,D3D11_SDK_VERSION,&device,nullptr,&context),"WARP device");
    ComPtr<ID3D11ComputeShader> shader;
    check(device->CreateComputeShader(kernel->GetBufferPointer(),kernel->GetBufferSize(),
        nullptr,&shader),"Create shader");
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=UINT(bytes);
    desc.Usage=D3D11_USAGE_IMMUTABLE;
    desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    desc.StructureByteStride=4;
    D3D11_SUBRESOURCE_DATA data{x.data(),0,0};
    ComPtr<ID3D11Buffer> rows,out,stage;
    check(device->CreateBuffer(&desc,&data,&rows),"Create input");
    D3D11_SHADER_RESOURCE_VIEW_DESC src{};
    src.ViewDimension=D3D11_SRV_DIMENSION_BUFFER;
    src.Buffer.NumElements=UINT(x.size());
    ComPtr<ID3D11ShaderResourceView> read;
    check(device->CreateShaderResourceView(rows.Get(),&src,&read),"Input view");
    desc.ByteWidth=count*32*8*16;
    desc.StructureByteStride=16;
    desc.Usage=D3D11_USAGE_DEFAULT;
    desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    check(device->CreateBuffer(&desc,nullptr,&out),"Create output");
    ComPtr<ID3D11UnorderedAccessView> write;
    D3D11_UNORDERED_ACCESS_VIEW_DESC dst{};
    dst.ViewDimension=D3D11_UAV_DIMENSION_BUFFER;
    dst.Buffer.NumElements=count*32*8;
    check(device->CreateUnorderedAccessView(out.Get(),&dst,&write),"Output view");
    desc.Usage=D3D11_USAGE_STAGING;
    desc.BindFlags=0;
    desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    desc.MiscFlags=desc.StructureByteStride=0;
    check(device->CreateBuffer(&desc,nullptr,&stage),"Create staging buffer");
    context->CSSetShader(shader.Get(),nullptr,0);
    context->CSSetShaderResources(0,1,read.GetAddressOf());
    context->CSSetUnorderedAccessViews(0,1,write.GetAddressOf(),nullptr);
    context->Dispatch((count+63)/64,1,1);
    context->CopyResource(stage.Get(),out.Get());
    D3D11_MAPPED_SUBRESOURCE mapped{};
    check(context->Map(stage.Get(),0,D3D11_MAP_READ,0,&mapped),"Read shader results");
    ofstream result(argv[3],ios::binary);
    result.write(static_cast<const char*>(mapped.pData),desc.ByteWidth);
    context->Unmap(stage.Get(),0);
    result.close();
    if(!result)throw runtime_error("Output write failed");
    return 0;
}catch(const exception& ex){cerr<<"Parity: "<<ex.what()<<endl;return 1;}
