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
void compileKernel(const Path& out,const wchar_t* file,const char *name,const char *dim,bool control){
    const D3D_SHADER_MACRO defs[]={{"DIM",dim},{control?"UNIT_RESPONSE":nullptr,"1"},{nullptr,nullptr}};
    ComPtr<ID3DBlob> shader,errors;
    HRESULT hr=D3DCompileFromFile(file,defs,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&errors);
    if(errors)fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
    if(FAILED(hr))throw runtime_error("Shader compilation failed");
    ofstream f(out/(string(name)+dim+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))
        throw runtime_error("Cannot write EXAMM - 6 shader");
}
int main(int argc,char** argv) try {
    if(argc!=2&&argc!=3)throw runtime_error("Expected bin directory and optional control flag");
    for(auto dim:{"2","3"})for(auto name:{"Grid","Points"})
        compileKernel(Path(argv[1]),L"Sand.hlsl",name,dim,argc==3);
    return 0;
} catch(const exception& e){fprintf(stderr,"EXAMM - 6 check failed: %s\n",e.what());return 1;}
