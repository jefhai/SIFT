#define SIFT_EXAMM_TEST
#include "EXAMM.cpp"
#ifdef BENCHMARK
#include "Benchmark.h"
#endif

void compileKernel(const Path& out,const wchar_t* file,const char *name){
    ComPtr<ID3DBlob> shader,errors;
    HRESULT hr=D3DCompileFromFile(file,nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&errors);
    if(errors)fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
    check(hr,"Shader compilation failed");
    ofstream f(out/(string(name)+".cso"),ios::binary);
    if(!f.write((const char*)shader->GetBufferPointer(),shader->GetBufferSize()))
        throw runtime_error("Cannot write EXAMM shader");
}
int main(int argc,char** argv) try {
    if(argc!=2)throw runtime_error("Expected path to scene binary folder");
    const Path folder(argv[1]);
    for(const char* name:{"Predict","Solve"})compileKernel(folder,L"Contacts.hlsl",name);
    for(const char* name:{"Observe","Nearby","Refine"})compileKernel(folder,L"Assist.hlsl",name);
    printf("Compiled five EXAMM compute kernels.\n");
#ifdef BENCHMARK
    benchmark(folder);
#endif
    return 0;
} catch(const exception& e){fprintf(stderr,"EXAMM check failed: %s\n",e.what());return 1;}
