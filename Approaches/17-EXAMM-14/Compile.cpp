// Use the same SM5 flags and output naming as the previous frozen scene.
#define main archived_compiler
#include "../16-EXAMM-13/Compile.cpp"
#undef main

int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Expected a build directory");
    const Path folder(argv[1]);
    for(auto k:{"IndexGrains","StepGrains","IndexEdges","Message","Finish"})
        compileKernel(folder,L"Contacts.hlsl",k,nullptr);
    const D3D_SHADER_MACRO ball[]={{"SIFT_BALL","1"},{nullptr,nullptr}};
    for(auto k:{"Begin","StepGrains","Message","Finish","End","Display"})
        compileKernel(folder,L"Contacts.hlsl",k,ball);
    return 0;
}catch(const exception& e){fprintf(stderr,"EXAMM - 14 compile error: %s\n",e.what());return 1;}
