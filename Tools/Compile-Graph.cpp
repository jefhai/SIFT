// Compile one scene at a time. Each shader source selects its own model.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;

void kernel(const Path& source,const Path& output,const char* name){
    ComPtr<ID3DBlob> code,errors;
    const auto hr=D3DCompileFromFile(source.c_str(),nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&errors);
    if(errors)fprintf(stderr,"%s\n",(const char*)errors->GetBufferPointer());
    if(FAILED(hr))throw runtime_error(string("Failed to compile ")+name);
    ofstream out(output/(string(name)+".cso"),ios::binary);
    if(!out.write((const char*)code->GetBufferPointer(),code->GetBufferSize()))
        throw runtime_error(string("Failed to write ")+name);
}
int main(int argc,char** argv)try{
    if(argc!=3)throw runtime_error("Usage: Compile-Graph SCENE_SOURCE_DIR OUTPUT_DIR");
    const Path scene=filesystem::absolute(argv[1]);
    const Path output=filesystem::absolute(argv[2]);
    // FXC looks in the initial source folder and working directory for
    // nested includes. Preserve the original graph's Layout and Training paths.
    filesystem::current_path(scene.parent_path()/"05-TRACE");
    for(const char* name:{"IndexNodes","Encode","Memory","Advance","Neighbours","Project"})
        kernel(scene/"Graph.hlsl",output,name);
    kernel(scene.parent_path()/"03-EXAMM"/"Assist.hlsl",output,"Observe");
    return 0;
}catch(const exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
