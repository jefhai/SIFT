// Replay the frozen contact network on each recorded candidate episode.
#include "../Evolution/Pair.h"
#include <cstdio>
#include <cmath>
int main(){
    float dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu;
    int step; float2 h{};
    while(std::scanf("%d%f%f%f%f%f%f%f%f%f%f%f%f",&step,&dt,&ra,&rb,&m,&d,&u,&s,&kn,&kt,&zn,&zt,&mu)==13){
        if(!step)h={};
        auto p=pairImpulse(dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu,step!=0,h);
        if(!(std::isfinite(p.x+p.y+p.z)&&p.x>=0&&p.y>=0&&p.z>=0))return 1;
        std::printf("%.10g %.10g %.10g\n",p.x,p.y,p.z);
    }
    return 0;
}
