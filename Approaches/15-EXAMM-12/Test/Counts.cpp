// Untimed diagnostic. Open the same solver and instrument its receiver decisions
// in a private D3D11 device. No counter code is shipped in the runtime kernels.
#include "../EXAMM12.cpp"
#include <d3dcompiler.h>
#include <iostream>
#include <string>
void insertBefore(string& s,const string& tag,const string& body){
    auto a=s.find(tag);
    if(a==string::npos || s.find(tag,a+1)!=string::npos)throw runtime_error("Unexpected shader source");
    s.insert(a,body);
}
// Use the timing host's exact pose generator. The build script extracts this function.
#include "Stroke.h"
int main(int argc,char** argv)try{
    if(argc!=3)throw runtime_error("Counts.exe ASSET_DIR OUTPUT.csv");
    const Path folder(argv[1]);
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"No GPU");
    auto bed=readFile(folder/"Bed.bin",N*16);
    State state(dev.Get(),nullptr,bed.data(),folder);
    const auto blob=readFile("Contacts.hlsl");
    string code(blob.begin(),blob.end());
    insertBefore(code,"float4 recall(",R"(
        void mark(uint i){uint old;InterlockedAdd(activity[2097152+i],1,old);}
    )");
    insertBefore(code,"uint2 a=asuint(key.zw);","mark(1);");
    insertBefore(code,"float4 history=recall", "mark(0);");
    insertBefore(code,"if(route==1.f && listen && accepts",R"(
        if(decode)mark(2);
        if(route==1.f && listen && accepts(signal,bestRank)){
            mark(3);
            if(!decode)mark(4);
            if(!any(u!=0.f))mark(5);
        }
    )");
    ComPtr<ID3DBlob> b,m;
    auto hr=D3DCompile(code.data(),code.size(),"Contacts.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
                   "StepGrains","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&b,&m);
    if(m)cerr<<(char*)m->GetBufferPointer()<<endl;
    check(hr,"Compiler error");
    check(dev->CreateComputeShader(b->GetBufferPointer(),b->GetBufferSize(),nullptr,state.solve.ReleaseAndGetAddressOf()),"Shader failure");
    D3D11_BUFFER_DESC d{};
    state.buffers[7]->GetDesc(&d);
    constexpr unsigned fields=6;
    d.ByteWidth=(CELLS+fields)*4;
    check(dev->CreateBuffer(&d,nullptr,state.buffers[7].ReleaseAndGetAddressOf()),"Buffer failure");
    check(dev->CreateUnorderedAccessView(state.buffers[7].Get(),nullptr,state.uav[7].ReleaseAndGetAddressOf()),"View failure");
    d={};d.ByteWidth=fields*4;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    ComPtr<ID3D11Buffer> results;
    check(dev->CreateBuffer(&d,nullptr,&results),"Readback");
    Pose p{.085f,.092f,.012f,.22f,-.15f,12};
    state.advance(ctx.Get(),p,0);
    ofstream out(argv[2]);
    out.exceptions(ios::badbit|ios::failbit);
    out<<"frame,sample,receiver_calls,retained_keys,ordinary_decode,accepted,accepted_without_decode,accepted_from_zero\n";
    for(int f=0;f<184;f++){
        moveTool(p,f);
        state.advance(ctx.Get(),p,8);
        // The activity map clears every tick. Read the last tick in each frame.
        D3D11_BOX box{CELLS*4,0,0,(CELLS+fields)*4,1,1};
        ctx->CopySubresourceRegion(results.Get(),0,0,0,0,state.buffers[7].Get(),0,&box);
        D3D11_MAPPED_SUBRESOURCE read{};
        check(ctx->Map(results.Get(),0,D3D11_MAP_READ,0,&read),"Map failure");
        out<<f+1<<','<<state.elapsed;
        for(unsigned j=0;j<fields;j++)out<<','<<static_cast<unsigned*>(read.pData)[j];
        ctx->Unmap(results.Get(),0);
        out<<'\n';
    }
    check(dev->GetDeviceRemovedReason(),"GPU failure");
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
