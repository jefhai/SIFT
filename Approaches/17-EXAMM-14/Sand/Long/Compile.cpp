#define main old_builder
#include "../../../16-EXAMM-13/Compile.cpp"
#undef main
int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Expected output folder");
    Path folder(argv[1]);
    for(auto d:{"2","3"}){
        D3D_SHADER_MACRO defs[]={{"DIM",d},{nullptr,nullptr}};
        for(auto k:{"Index","Exchange"}){
            compileKernel(folder,L"Sand.hlsl",k,defs);
            // Sand's shared D3D11 allocator opens these slots on construction.
            auto slot=string(k)=="Index"?"Grid":"Points";
            filesystem::rename(folder/("Ball"+string(k)+".cso"),folder/(slot+string(d)+".cso"));
        }
    }
    return 0;
}catch(const exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
