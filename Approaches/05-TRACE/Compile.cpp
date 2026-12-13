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
void compileKernel(const Path& out,const wchar_t* file,const char *name, bool evolved){
    D3D_SHADER_MACRO defs[]={{"EXAMM3","1"},{nullptr,nullptr}};
    ComPtr<ID3DBlob> shader,errors;
    HRESULT hr=D3DCompileFromFile(file,evolved?defs:nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&errors);
    if(errors)fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
    if(FAILED(hr))throw runtime_error("Shader compilation failed");
    ofstream f(out/(string(name)+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))
        throw runtime_error("Cannot write Graph shader");
}
int main(int argc,char** argv) try {
    if(argc!=3)throw runtime_error("Usage: Compile TRACE_DIR EXAMM3_DIR");
    for(int i=1;i<=2;i++){
        for(const char* name:{"IndexNodes","Encode","Memory","Advance","Neighbours","Project"})
            compileKernel(argv[i],L"Graph.hlsl",name,i==2);
        compileKernel(argv[i],L"../03-EXAMM/Assist.hlsl","Observe",false);
    }
    printf("Graph kernels built.\n");return 0;
} catch(const exception& e){fprintf(stderr,"Graph check failed: %s\n",e.what());return 1;}
