// Float CPU replay of the exported HLSL source. Audit.py maps reference syntax.
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
using namespace std;
struct float2{float x,y;};
float2 operator+(float a,float2 b){return {a+b.x,a+b.y};}
float2 operator*(float2 a,float2 b){return {a.x*b.x,a.y*b.y};}
#include "Replay.inc"
int main(int argc,char** argv){
    if(argc!=3)return 2;
    ifstream in(argv[1]);ofstream out(argv[2]);
    float2 exact{},packed{};
    int step;out<<setprecision(10);
    while(in>>step){
        double z[14];for(auto& v:z)in>>v;
        if(!in)return 3;
        auto infer=[&](float2& state){
            return surfaceGains(z[0],z[1],z[3],z[4],z[5],z[6],z[7],z[8],z[9],z[10],z[11],step>0,state);
        };
        auto a=infer(exact),b=infer(packed);
        packed={float((_Float16)packed.x),float((_Float16)packed.y)};
        out<<a.x<<" "<<a.y<<" "<<b.x<<" "<<b.y<<"\n";
    }
    return in.eof()&&out?0:4;
}
