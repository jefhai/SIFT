// Exercise the shipped DLL against a real hardware D3D11 device.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <vector>
#include "../Shared.h"

using Microsoft::WRL::ComPtr;
using namespace std;
constexpr int N=1850398;
void require(bool ok,const char* reason){if(!ok)throw runtime_error(reason);}
template<class T> T bindSymbol(HMODULE dll,const char* name){
    auto ptr=GetProcAddress(dll,name);
    require(ptr!=nullptr,name);
    return reinterpret_cast<T>(ptr);
}

int wmain(int argc,wchar_t** argv) try {
    require(argc==2,"Check <StreamingAssets/Approaches>");
    filesystem::path data=filesystem::absolute(argv[1]);
    auto folder=data/"02-Grain";
    vector<Grain> bed(N);
    ifstream file(folder/"Bed.bin",ios::binary);
    require(bool(file.read(reinterpret_cast<char*>(bed.data()),N*16)),"Bed.bin");
    HMODULE dll=LoadLibraryW((data/"Cleanup"/"Cleanup.dll").c_str());
    require(dll,"Cleanup.dll");
    auto open=bindSymbol<void*(*)(ID3D11Buffer*,const wchar_t*)>(dll,"Open");
    auto error=bindSymbol<const char*(*)()>(dll,"Error");
    auto active=bindSymbol<int(*)(void*)>(dll,"Active");
    auto queue=bindSymbol<void*(*)(void*,const Pose*,int)>(dll,"Queue");
    auto extract=bindSymbol<void*(*)(void*,const Pose*)>(dll,"Extract");
    auto collected=bindSymbol<int(*)(void*,Grain*,int)>(dll,"Collected");
    auto destroy=bindSymbol<void(*)(void*)>(dll,"Destroy");
    using Render=void(__stdcall*)(int,void*);
    auto render=bindSymbol<Render(*)()>(dll,"Callback")();
    auto issue=[&](void* packet){require(packet,error());render(1,packet);};
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    require(SUCCEEDED(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,
        D3D11_SDK_VERSION,&dev,nullptr,&ctx)),"Hardware D3D11");
    ComPtr<ID3D11Buffer> display,stage;
    D3D11_BUFFER_DESC d{};
    d.ByteWidth=N*16;
    d.StructureByteStride=16;
    d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    require(SUCCEEDED(dev->CreateBuffer(&d,nullptr,&display)),"Display");
    d={};
    d.ByteWidth=N*16;
    d.Usage=D3D11_USAGE_STAGING;
    d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    require(SUCCEEDED(dev->CreateBuffer(&d,nullptr,&stage)),"Staging");
    auto read=[&](){
        ctx->CopyResource(stage.Get(),display.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        require(SUCCEEDED(ctx->Map(stage.Get(),0,D3D11_MAP_READ,0,&map)),"Readback");
        auto p=static_cast<const Grain*>(map.pData);
        vector<Grain> copy(p,p+N);
        ctx->Unmap(stage.Get(),0);
        return copy;
    };
    void* scene=open(display.Get(),folder.c_str());
    require(scene,error());
    Pose parked{0,.85f,0,0,0,12};
    issue(queue(scene,&parked,0));
    require(active(scene)==N && !memcmp(read().data(),bed.data(),N*16),"Initial bed");
    issue(extract(scene,&parked));
    require(active(scene)==N && collected(scene,nullptr,0)==0,"Empty extraction");
    require(!memcmp(read().data(),bed.data(),N*16),"Empty transfer disturbed bed");
    Pose current=parked;
    auto go=[&](Pose next,int frames){
        Pose a=current;
        for(int i=1;i<=frames;++i) {
            auto mix=[&](float x,float y){return x+(y-x)*(float(i)/frames);};
            current={mix(a.x,next.x),mix(a.y,next.y),mix(a.z,next.z),
                     mix(a.pitch,next.pitch),mix(a.yaw,next.yaw),next.slats};
            issue(queue(scene,&current,8));
        }
    };
    for(int slats:{19,12}){
        float x=slats==19?.085f:-.085f;
        go({x,.092f,.012f,.22f,-.15f,slats},1);
        go({x,.025f,-.050f,.22f,-.15f,slats},24);
        go({x-.019f,.018f,.050f,.10f,-.15f,slats},32);
        go({x-.019f,.145f,.05f,-.22f,-.15f,slats},30);
        go(current,10);
        auto before=read();
        int n=active(scene);
        auto packet=extract(scene,&current);
        require(packet && active(scene)==-1 && !extract(scene,&current),"Pending state");
        auto start=chrono::steady_clock::now();
        issue(packet);
        double ms=chrono::duration<double,milli>(chrono::steady_clock::now()-start).count();
        int keep=active(scene);
        require(keep>0 && keep<n,"Expected carried grains");
        vector<Grain> cargo(n-keep);
        require(collected(scene,cargo.data(),n-keep-1)==-1,"Overflow guard");
        require(collected(scene,cargo.data(),n-keep)==n-keep,"Collected size");
        require(!memcmp(before.data(),read().data(),N*16),"Display changed during transfer");
        issue(queue(scene,&parked,0));
        auto after=read();
        for(int i=keep;i<N;++i)require(after[i].r==0.f,"Inactive radius");
        int j=0,k=0;
        double grams=0;
        float cy=cosf(current.yaw),sy=sinf(current.yaw),cx=cosf(current.pitch),sx=sinf(current.pitch);
        for(int i=0;i<n;++i){
            Grain g=before[i];
            float dx=g.x-current.x,dy=g.y-current.y,dz=g.z-current.z;
            Grain local{dx*cy-dz*sy,dx*(sx*sy)+dy*cx+dz*(sx*cy),
                        dx*(cx*sy)-dy*sx+dz*(cx*cy),g.r};
            if(abs(local.x)<=.056f && local.y>=-.003f && local.y<=.059f &&
               local.z>=-.067f && local.z<=.068f){
                require(k<n-keep && !memcmp(&local,&cargo[k++],16),"Scoop coordinates or radius");
                grams+=1.6e6*4.188790204786*g.r*g.r*g.r;
            }else{
                require(j<keep && !memcmp(&g,&after[j++],16),"Retained grain changed");
            }
        }
        require(k+j==n && j==keep,"Conservation");
        issue(queue(scene,&parked,16));
        current=parked;
        auto evolved=read();
        require(!memcmp(evolved.data()+keep,after.data()+keep,(N-keep)*16),"Inactive lanes simulated");
        for(int i=0;i<keep;++i) {
            Grain g=evolved[i];
            require(isfinite(g.x+g.y+g.z) && g.r==after[i].r,"Invalid live grain");
        }
        printf("%d slats, %d retained + %d collected, %.3f g, transfer %.1f ms\n",
               slats,j,k,grams,ms);
        fflush(stdout);
    }
    auto pending=queue(scene,&parked,8);
    destroy(scene);
    issue(pending);
    scene=open(display.Get(),folder.c_str());
    require(scene,error());
    issue(queue(scene,&parked,0));
    require(active(scene)==N && !memcmp(read().data(),bed.data(),N*16),"Reload");
    destroy(scene);
    FreeLibrary(dll);
    return 0;
} catch(const exception& ex){
    fprintf(stderr,"Cleanup test failed: %s\n",ex.what());
    return 1;
}
