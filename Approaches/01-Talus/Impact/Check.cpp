// Exercise the actual DLL through the same public exports as the player.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "../../Shared.h"
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <vector>
#include <algorithm>

int main(){
    HMODULE lib=LoadLibraryW(L"TalusImpact.dll");
    assert(lib);
    auto create=reinterpret_cast<void*(*)(int)>(GetProcAddress(lib,"Create"));
    auto destroy=reinterpret_cast<void(*)(void*)>(GetProcAddress(lib,"Destroy"));
    auto step=reinterpret_cast<void(*)(void*,float,const Pose*)>(GetProcAddress(lib,"Step"));
    auto read=reinterpret_cast<int(*)(void*,Grain*,int)>(GetProcAddress(lib,"Read"));
    auto mass=reinterpret_cast<double(*)(void*)>(GetProcAddress(lib,"Mass"));
    auto ball=reinterpret_cast<void(*)(void*,float,const float*,float*)>(GetProcAddress(lib,"StepBall"));
    assert(create && destroy && step && read && mass && ball);
    auto world=create(29);
    const double start=mass(world);
    assert(std::abs(start-8.357807)<.00001);
    double maxError=0;
    std::vector<Grain> prev(700000),now(700000);
    auto capture=[&](std::vector<Grain>& dst){
        int n=read(world,dst.data(),int(dst.size()));
        assert(n>300000 && n<int(dst.size()));
        for(int i=0;i<n;i++){
            auto p=dst[i];
            assert(std::isfinite(p.x+p.y+p.z+p.r) && p.y>=-.01f && p.y<.5f);
            assert(p.r>0 && p.r<.003f && std::abs(p.x)<.252f && std::abs(p.z)<.177f);
        }
        return n;
    };
    float state[4]{},idle[8]{};
    Pose p{.085f,.16f,.012f,0.f,0.f,12};
    auto same=[&](int n){assert(capture(now)==n && std::memcmp(prev.data(),now.data(),n*sizeof(Grain))==0);};
    auto check=[&](){
        maxError=std::max(maxError,std::abs(mass(world)-start));
        assert(maxError<1.e-8);
    };
    step(world,0,&p);
    int initial=capture(prev);
    ball(world,0,idle,state);
    same(initial);
    assert(state[3]==0);
    // Mix oblique, vertical, grazing, rim and off-tray events.
    for(int j=0;j<15;j++){
        float x=std::cos(j*2.4f),z=std::sin(j*2.4f);
        float shot[8]={j?.20f*x:0,.29f,j?.15f*z:0,.032f,j?-.56f*x:0,-.85f,j?-.32f*z:0,0};
        if(j==3){shot[0]=.31f;shot[1]=.147f;shot[2]=0;shot[4]=-1.14f;shot[5]=-.14f;shot[6]=0;}
        if(j==9){shot[0]=.31f;shot[4]=.64f;}
        for(int i=0;i<24;i++){
            ball(world,1.f/60,i?idle:shot,state);
            assert(state[3]==.032f && state[1]>=.02099f && std::isfinite(state[0]+state[1]+state[2]));
            check();
            if(i==11 || i==23)capture(now);
        }
        if(!j) {
            assert(state[1]<.081f && state[1]>=.032f);
            int moved=0;
            for(int i=0;i<initial;++i)moved+=std::abs(prev[i].y-now[i].y)>.001f;
            assert(moved>1000);
            std::printf("First impact: %d surface samples moved by over 1 mm, centre %.3f mm\n",moved,1000*state[1]);
        }
        if(j%3==2){
            int n=capture(prev);
            step(world,0,&p);
            same(n);
            ball(world,0,idle,state);
            same(n);
            assert(state[3]==0);
        }
    }
    step(world,0,&p);
    for(int i=0;i<100;++i){
        p.y=std::max(.022f,.16f-.005f*i);
        p.z=.012f-.001f*i;
        step(world,1.f/60,&p);
        check();
    }
    for(int i=0;i<30;i++){
        p.y+=.003f;
        step(world,1.f/60,&p);
        check();
    }
    int loaded=capture(prev);
    assert(loaded>initial);
    ball(world,0,idle,state);
    assert(state[3]==0);
    same(loaded);
    for(int i=0;i<125;i++){
        ball(world,1.f/60,idle,state);
        check();
    }
    assert(capture(now)==initial);
    std::printf("PASS 15 impacts, 5 paired toggles, %d loose grains released and settled, peak mass error %.3g kg\n",loaded-initial,maxError);
    destroy(world);
    FreeLibrary(lib);
}
