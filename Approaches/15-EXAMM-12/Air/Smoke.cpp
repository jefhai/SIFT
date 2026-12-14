// Compile the generated functions independently of the runtime. No D3D device.
#define main previousCompiler
#include "../../14-EXAMM-11/Compile.cpp"
#undef main
int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Smoke.exe OUTPUT");
    compileKernel(argv[1],L"Smoke.hlsl","ReleaseCheck",nullptr);
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
