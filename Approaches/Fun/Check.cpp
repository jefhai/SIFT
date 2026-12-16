// Hardware D3D11 regression test. No Unity, scene source edits or saved frames.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <cstdio>
#include <filesystem>
#include <vector>
#include <stdexcept>
#include <cmath>
#include <cstring>
#include "../Shared.h"

using Microsoft::WRL::ComPtr;
using std::vector;
using Path=std::filesystem::path;
constexpr UINT count=1850398, batch=4096;
struct Module {
    HMODULE handle;
    explicit Module(const Path& p):handle(LoadLibraryW(p.c_str())){
        if(!handle)throw std::runtime_error("Could not load DLL");
    }
    ~Module(){FreeLibrary(handle);}
    template<class T> T bind(const char* name){
        auto fn=GetProcAddress(handle,name);
        if(!fn)throw std::runtime_error(name);
        return reinterpret_cast<T>(fn);
    }
};

void require(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
int wmain(int argc,wchar_t** argv) try{
    require(argc==2,"Check <StreamingAssets/Approaches>");
    Path data=std::filesystem::absolute(argv[1]);
    const char* names[]={"Grain","EXAMM","EXAMM2","TRACE","EXAMM3","EXAMM4","EXAMM5","EXAMM6",
                         "EXAMM7","EXAMM8","EXAMM9","EXAMM10","EXAMM11","EXAMM12","EXAMM13","EXAMM14"};
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    require(SUCCEEDED(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,
                D3D11_SDK_VERSION,&dev,nullptr,&ctx)),"D3D11 unavailable");
    ComPtr<ID3D11Buffer> display,stage;
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=count*16;
    desc.StructureByteStride=16;
    desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    require(SUCCEEDED(dev->CreateBuffer(&desc,nullptr,&display)),"Display buffer");
    desc={};
    desc.ByteWidth=(2*batch+16)*16;
    desc.Usage=D3D11_USAGE_STAGING;
    desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    require(SUCCEEDED(dev->CreateBuffer(&desc,nullptr,&stage)),"Readback");
    auto read=[&](){
        D3D11_BOX box{0,0,0,desc.ByteWidth,1,1};
        ctx->CopySubresourceRegion(stage.Get(),0,0,0,0,display.Get(),0,&box);
        D3D11_MAPPED_SUBRESOURCE map{};
        require(SUCCEEDED(ctx->Map(stage.Get(),0,D3D11_MAP_READ,0,&map)),"Map failed");
        auto* a=static_cast<const Grain*>(map.pData);
        vector<Grain> values(a,a+2*batch+16);
        ctx->Unmap(stage.Get(),0);
        return values;
    };
    vector<Grain> seed(batch);
    for(UINT i=0;i<batch;++i)
        seed[i]={.0031f*(float(i%64)-31.5f),.175f,.0031f*(float(i/64)-31.5f),.0009f};
    int stalled=0;
    for(int i=0;i<16;++i){
        std::string model=names[i];
        Module dll(data/"Fun"/(model+"Fun.dll"));
        char number[8];
        std::snprintf(number,sizeof number,"%02d-",i+2);
        std::string folder=model;
        if(model.starts_with("EXAMM") && model.size()>5)folder.insert(5,"-");
        auto path=data/(number+folder);
        auto open=dll.bind<void*(*)(ID3D11Buffer*,const wchar_t*)>("Open");
        auto drop=dll.bind<void*(*)(void*,int,int,const Grain*)>("Drop");
        auto queue=dll.bind<void*(*)(void*,const Pose*,int)>("Queue");
        auto destroy=dll.bind<void(*)(void*)>("Destroy");
        auto error=dll.bind<const char*(*)()>("Error");
        using Render=void(__stdcall*)(int,void*);
        auto render=dll.bind<Render(*)()>("Callback")();
        void* world=open(display.Get(),path.c_str());
        require(world!=nullptr,error());
        auto issue=[&](void* event){require(event!=nullptr,error());render(1,event);};
        issue(queue(world,nullptr,0));
        for(auto g:read())require(g.r==0.f,"Nonempty reset");
        require(!drop(world,40,batch,seed.data()),"Accepted a gap");
        require(!drop(world,0,513,seed.data()),"Accepted invalid initial count");
        issue(drop(world,0,batch,seed.data()));
        auto inserted=read();
        require(!std::memcmp(inserted.data(),seed.data(),batch*16),"Bad first upload");
        issue(queue(world,nullptr,16));
        auto falling=read();
        for(UINT j=batch;j<falling.size();j++)require(falling[j].r==0.f && falling[j].y==0.f,"Inactive grain changed");
        vector<Grain> extra=seed;
        for(auto& g:extra)g.y+=.04f;
        issue(drop(world,batch,batch,extra.data()));
        auto both=read();
        require(!std::memcmp(both.data(),falling.data(),batch*16),"Append damaged active range");
        require(!std::memcmp(both.data()+batch,extra.data(),batch*16),"Append failed");
        issue(queue(world,nullptr,8));
        issue(drop(world,0,batch,seed.data()));
        auto replaced=read();
        require(!std::memcmp(replaced.data(),seed.data(),batch*16),"Recycle failed");
        issue(queue(world,nullptr,16));
        auto final=read();
        double y=0;
        for(UINT j=0;j<2*batch;++j){
            auto g=final[j];
            require(g.r==seed[j%batch].r && std::isfinite(g.x+g.y+g.z),"Invalid particle");
            if(j<batch)y+=g.y;
        }
        double dy=1000*(y/batch-seed[0].y);
        if(dy>=-.001)stalled++;
        // A second, tighter 16-cubed sample exercises dense contact and floor
        // response over half a second. Keep the first layer under it.
        for(UINT j=0;j<batch;j++)extra[j]={
            .00187f*(float(j%16)-7.5f), .087f+.00187f*float(j/256),
            .00187f*(float((j/16)%16)-7.5f),.0009f};
        issue(drop(world,batch,batch,extra.data()));
        for(int k=0;k<14;k++)issue(queue(world,nullptr,16));
        auto pending=queue(world,nullptr,16);
        destroy(world);
        issue(pending);
        auto landed=read();
        double low=10,high=-10,sum=0;
        for(UINT j=batch;j<2*batch;++j) {
            auto g=landed[j];
            require(g.r==.0009f && std::isfinite(g.x+g.y+g.z),"Invalid dense particle");
            low=std::min(low,double(g.y));
            high=std::max(high,double(g.y));
            sum+=g.y;
        }
        std::printf("%-9s fall %.4f mm, dense y min/avg/max %.2f/%.2f/%.2f mm\n",
                    names[i],dy,1000*low,1000*sum/batch,1000*high);
        std::fflush(stdout);
        ctx->ClearState();
        ctx->Flush();
    }
    require(stalled==0,"No downward displacement in one or more models");
    return 0;
} catch(const std::exception& e){
    std::fprintf(stderr,"Fun smoke failed: %s\n",e.what());
    return 1;
}
