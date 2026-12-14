#define main frozen_builder
#include "../Compile.cpp"
#undef main
int main(int argc,char** argv) try{
    if(argc!=2)throw runtime_error("Expected output folder");
    for(auto dim:{"2","3"}){
        auto folder=Path(argv[1])/dim;
        std::filesystem::create_directories(folder);
        D3D_SHADER_MACRO defs[]={{"SIFT_SAND","1"},{"DIM",dim},{nullptr,nullptr}};
        for(auto k:{"IndexGrains","StepGrains","IndexEdges","Message","Finish"}){
            compileKernel(folder,L"../Contacts.hlsl",k,defs);
            // The shared compiler prefixes kernels built with extra definitions.
            std::filesystem::rename(folder/("Ball"+string(k)+".cso"),folder/(string(k)+".cso"));
        }
    }
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
