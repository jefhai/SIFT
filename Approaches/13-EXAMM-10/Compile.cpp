#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdio>
#include <stdexcept>
#include <filesystem>
#include <fstream>
using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;
void compileKernel(const Path& out,const wchar_t* file,const char *name,const D3D_SHADER_MACRO *defines){
    ComPtr<ID3DBlob> shader,errors;
    HRESULT hr=D3DCompileFromFile(file,defines,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&errors);
    if(errors)fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
    if(FAILED(hr))throw runtime_error("Shader compilation failed");
    ofstream f(out/(string(name)+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))
        throw runtime_error("Cannot write EXAMM - 10 shader");
}
int main(int argc,char** argv) try {
    if(argc!=2)throw runtime_error("Expected path to scene binary folder");
    const Path folder(argv[1]);
    for(const char* arm:{"Hybrid","DEM","MPM"}){
        const auto dest=folder/arm;
        filesystem::create_directories(dest);
        const string key=string("ARM_")+arm;
        D3D_SHADER_MACRO macros[]={{key.c_str(),"1"},{nullptr,nullptr}};
        for(const char* name:{"IndexGrains","StepGrains","IndexEdges","Message","Finish"})
            compileKernel(dest,L"BedContacts.hlsl",name,macros);
    }
    printf("Compiled three sets of five EXAMM - 10 compute kernels.\n");
    return 0;
} catch(const exception& e){fprintf(stderr,"EXAMM - 10 check failed: %s\n",e.what());return 1;}
