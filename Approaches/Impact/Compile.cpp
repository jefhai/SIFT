#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <fstream>
#include <cstdio>
#include <stdexcept>
using Microsoft::WRL::ComPtr;
int main(int argc,char** argv)try{
    if(argc!=2)throw std::runtime_error("Expected path for compiled shader include");
    std::ofstream out(argv[1]);
    out.exceptions(std::ios::badbit|std::ios::failbit);
    for(auto name:{"Begin","Couple","Finish"}){
        ComPtr<ID3DBlob> bytes,errors;
        HRESULT hr=D3DCompileFromFile(L"Sphere.hlsl",nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,name,
            "cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&bytes,&errors);
        if(errors)std::fprintf(stderr,"%s\n",static_cast<char*>(errors->GetBufferPointer()));
        if(FAILED(hr))throw std::runtime_error("Sphere shader compilation failed");
        out<<"static constexpr unsigned char shader"<<name<<"[]={\n";
        auto data=static_cast<const unsigned char*>(bytes->GetBufferPointer());
        for(size_t i=0;i<bytes->GetBufferSize();i++)out<<unsigned(data[i])<<(i%32==31?",\n":",");
        out<<"\n};\n";
    }
    out.close();
    return 0;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
