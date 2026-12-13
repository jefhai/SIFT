// Offline forward passes through the unchanged EXAMM-7 exports. No stepping.
#include "../../10-EXAMM-7/Evolution/Pair.h"
#include "../../10-EXAMM-7/External/Model.hlsl"
#include <iostream>
#include <iomanip>
#include <array>
#include <string>
using namespace std;

int main(int argc,char** argv){
    if(argc!=2 || (string(argv[1])!="pair" && string(argv[1])!="wall"))return 2;
    bool pair_mode=string(argv[1])=="pair";
    cout<<setprecision(10);
    float2 memory{};
    int step;
    while(cin>>step){
        array<float,12> a{};
        for(int i=0;i<(pair_mode?12:11);i++) if(!(cin>>a[i])) return 3;
        auto evaluate=[&](bool reuse,float2& state){
            if(pair_mode)
                return pairImpulse(a[0],a[1],a[2],a[3],a[4],a[5],a[6],a[7],a[8],
                                   a[9],a[10],a[11],reuse,state);
            return wallResponse(a[0],a[1],a[2],a[3],a[4],a[5],a[6],a[7],a[8],
                                a[9],a[10],reuse,state);
        };
        if(!step)memory={};
        float2 fresh{},zero{};
        auto out=evaluate(step!=0,memory);
        auto cold=evaluate(false,fresh);
        auto no_value=evaluate(step!=0,zero);
        memory={float((_Float16)memory.x),float((_Float16)memory.y)};
        cout<<out.x<<" "<<out.y<<" "<<out.z<<" "<<cold.x<<" "<<cold.y<<" "
            <<no_value.x<<" "<<no_value.y<<" "<<memory.x<<" "<<memory.y<<"\n";
    }
    return cin.eof()&&cout?0:4;
}
