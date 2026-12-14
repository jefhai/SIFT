// Exercise the same fp16 recurrent message functions through D3D11 software.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wrl/client.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <cstdio>
#include <stdexcept>
#include <fstream>
#include <vector>
using namespace std;
using Microsoft::WRL::ComPtr;
void ok(HRESULT h){if(FAILED(h)){fprintf(stderr,"0x%lx\n",h);throw runtime_error("D3D11 failure");}}
int main(int argc,char** argv)try{
    if(argc!=3)throw runtime_error("Replay.exe recorded.f32 results.f32");
    ifstream f(argv[1],ios::binary|ios::ate);
    if(!f||f.tellg()<=0||f.tellg()%(32*49*4))throw runtime_error("Invalid sequence shape");
    vector<float> data(size_t(f.tellg())/4);
    unsigned n=unsigned(data.size()/(32*49));
    if(!f.seekg(0).read(reinterpret_cast<char*>(data.data()),data.size()*4))throw runtime_error("Read failed");
    ComPtr<ID3D11Device> d;
    ComPtr<ID3D11DeviceContext> c;
    ok(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&d,nullptr,&c));
    ComPtr<ID3DBlob> b,e;
    HRESULT h=D3DCompileFromFile(L"Test/Replay.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,"Replay","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&b,&e);
    if(e)fprintf(stderr,"%s\n",(char*)e->GetBufferPointer());
    ok(h);
    ComPtr<ID3D11ComputeShader> net;
    ok(d->CreateComputeShader(b->GetBufferPointer(),b->GetBufferSize(),nullptr,&net));
    c->CSSetShader(net.Get(),nullptr,0);
    ComPtr<ID3D11Buffer> config,in,mem,out,read;
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=144;
    desc.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
    ok(d->CreateBuffer(&desc,nullptr,&config));
    c->CSSetConstantBuffers(0,1,config.GetAddressOf());
    desc.ByteWidth=UINT(data.size()*4);desc.StructureByteStride=4;
    desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    D3D11_SUBRESOURCE_DATA init{data.data(),0,0};
    ok(d->CreateBuffer(&desc,&init,&in));
    ComPtr<ID3D11ShaderResourceView> samples;
    ok(d->CreateShaderResourceView(in.Get(),nullptr,&samples));
    c->CSSetShaderResources(0,1,samples.GetAddressOf());
    desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    desc.StructureByteStride=16;desc.ByteWidth=n*2*16;
    vector<unsigned> zero(8*n);
    init.pSysMem=zero.data();
    ok(d->CreateBuffer(&desc,&init,&mem));
    desc.ByteWidth=n*32*16;
    ok(d->CreateBuffer(&desc,nullptr,&out));
    ComPtr<ID3D11UnorderedAccessView> states,output;
    ok(d->CreateUnorderedAccessView(mem.Get(),nullptr,&states));
    ok(d->CreateUnorderedAccessView(out.Get(),nullptr,&output));
    c->CSSetUnorderedAccessViews(6,1,states.GetAddressOf(),nullptr);
    c->CSSetUnorderedAccessViews(1,1,output.GetAddressOf(),nullptr);
    unsigned block[36]={};block[32]=n;
    for(unsigned i=0;i<32;i++){
        block[33]=i;
        c->UpdateSubresource(config.Get(),0,nullptr,block,0,0);
        c->Dispatch((n+63)/64,1,1);
    }
    desc.BindFlags=desc.MiscFlags=desc.StructureByteStride=0;
    desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    ok(d->CreateBuffer(&desc,nullptr,&read));
    c->CopyResource(read.Get(),out.Get());
    D3D11_MAPPED_SUBRESOURCE mapping{};
    ok(c->Map(read.Get(),0,D3D11_MAP_READ,0,&mapping));
    ofstream file(argv[2],ios::binary);
    if(!file.write(static_cast<char*>(mapping.pData),desc.ByteWidth))throw runtime_error("Write failed");
    c->Unmap(read.Get(),0);
    printf("Checked %u 32-step histories on WARP.\n",n);
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
