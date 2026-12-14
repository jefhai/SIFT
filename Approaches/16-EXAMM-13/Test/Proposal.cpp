// Compile a candidate's actual includes and execute only on Microsoft's software rasterizer.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wrl/client.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <cstdio>
#include <vector>

using Microsoft::WRL::ComPtr;
using namespace std;
static void check(HRESULT hr){
    if(FAILED(hr)){
        fprintf(stderr,"HRESULT 0x%lx\n",hr);
        throw runtime_error("D3D11 WARP component check failed");
    }
}
int wmain(int argc,wchar_t** argv) try{
    if(argc!=4)throw runtime_error("Proposal.exe Proposal.hlsl features.f32 result.f32");
    ifstream f(filesystem::path(argv[2]),ios::binary|ios::ate);
    auto bytes=streamoff(f.tellg());
    if(!f||bytes<=0||bytes>(1ll<<28)||bytes%(64*44*4))throw runtime_error("Invalid input shape");
    vector<float> samples(size_t(bytes)/4);
    if(!f.seekg(0).read(reinterpret_cast<char*>(samples.data()),bytes))throw runtime_error("Read failed");
    UINT histories=UINT(samples.size()/(64*44));
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&device,nullptr,&context));
    ComPtr<ID3DBlob> code,errors;
    auto hr=D3DCompileFromFile(argv[1],nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,"CheckProposal","cs_5_0",
                               D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&errors);
    if(errors)fprintf(stderr,"%s\n",static_cast<const char*>(errors->GetBufferPointer()));
    check(hr);
    ComPtr<ID3D11ComputeShader> shader;
    check(device->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&shader));
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=UINT(bytes);
    desc.StructureByteStride=4;
    desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    D3D11_SUBRESOURCE_DATA init{samples.data(),0,0};
    ComPtr<ID3D11Buffer> input,output,copy;
    ComPtr<ID3D11ShaderResourceView> view;
    check(device->CreateBuffer(&desc,&init,&input));
    check(device->CreateShaderResourceView(input.Get(),nullptr,&view));
    desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    desc.StructureByteStride=16;
    desc.ByteWidth=histories*64*3*16;
    ComPtr<ID3D11UnorderedAccessView> target;
    check(device->CreateBuffer(&desc,nullptr,&output));
    check(device->CreateUnorderedAccessView(output.Get(),nullptr,&target));
    context->CSSetShader(shader.Get(),nullptr,0);
    context->CSSetShaderResources(0,1,view.GetAddressOf());
    context->CSSetUnorderedAccessViews(0,1,target.GetAddressOf(),nullptr);
    context->Dispatch((histories+63)/64,1,1);
    desc.BindFlags=desc.MiscFlags=desc.StructureByteStride=0;
    desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    desc.Usage=D3D11_USAGE_STAGING;
    check(device->CreateBuffer(&desc,nullptr,&copy));
    context->CopyResource(copy.Get(),output.Get());
    D3D11_MAPPED_SUBRESOURCE map{};
    check(context->Map(copy.Get(),0,D3D11_MAP_READ,0,&map));
    ofstream dst(filesystem::path(argv[3]),ios::binary);
    if(!dst.write(static_cast<char*>(map.pData),desc.ByteWidth))throw runtime_error("Output failed");
    context->Unmap(copy.Get(),0);
    check(device->GetDeviceRemovedReason());
    printf("WARP replay complete. %u histories, %u observations.\n",histories,histories*64);
    return 0;
}catch(exception& e){
    fprintf(stderr,"%s\n",e.what());
    return 1;
}
