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
    ofstream f(out/(string(defines?"Ball":"")+name+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))
        throw runtime_error("Cannot write EXAMM - 13 shader");
}
int main(int argc,char** argv) try {
    if(argc!=2)throw runtime_error("Expected path to scene binary folder");
    const Path folder(argv[1]);
#ifdef SIFT_INTERACTIVE
    const D3D_SHADER_MACRO ball[]={{"SIFT_BALL","1"},{nullptr,nullptr}};
    for(const char* name:{"Begin","StepGrains","Message","Finish","End","Display"})
        compileKernel(folder,L"Contacts.hlsl",name,ball);
#else
    for(const char* name:{"IndexGrains","StepGrains","IndexEdges","Message","Finish"})
        compileKernel(folder,L"Contacts.hlsl",name,nullptr);
#endif
    printf("Compiled EXAMM - 13 compute kernels.\n");
    return 0;
} catch(const exception& e){fprintf(stderr,"EXAMM - 13 check failed: %s\n",e.what());return 1;}
