#include "Pair.h"
#include <iostream>
#include <fstream>
#include <iomanip>
#include <array>
using namespace std;
int main(int argc,char** argv){
    if(argc!=3)return 2;
    ifstream in(argv[1]);
    ofstream out(argv[2]);
    out<<setprecision(12);
    float2 state{},packed{},other{};
    int step;
    while(in>>step){
        array<double,17> a{};
        for(auto& v:a)in>>v;
        if(!in)return 3;
        auto run=[&](float2& h,bool reverse){
            return pairImpulse(a[0],a[reverse?2:1],a[reverse?1:2],a[3],a[4],a[5],a[6],
                               a[7],a[8],a[9],a[10],a[11],step!=0,h);
        };
        float3 full=run(state,false),half=run(packed,false),swap=run(other,true);
        if(full.x!=swap.x||full.y!=swap.y||full.z!=swap.z)return 5;
        packed={float((_Float16)packed.x),float((_Float16)packed.y)};
        out<<full.x<<" "<<full.y<<" "<<full.z<<" "<<half.x<<" "<<half.y<<"\n";
    }
    return in.eof()&&out?0:4;
}
