// Compile the text of the selected deployment function as a CPU float replay.
// Audit.py maps "inout" to a reference, and decimal literals to float32.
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
        double x[11],z[14];for(auto& v:x)in>>v;for(auto& v:z)in>>v;
        if(!in)return 3;
        auto infer=[&](float2& state){
            return evolvedImpulse(z[2],x[0]*.0016,x[1]*.0016,z[6],z[3],z[4],z[5],
                                  z[7],x[7]*300.,x[8]*.25,0,z[8],step>0,state);
        };
        auto a=infer(exact),b=infer(packed);
        packed={float((_Float16)packed.x),float((_Float16)packed.y)};
        out<<a.x<<" "<<a.y<<" "<<b.x<<" "<<b.y<<"\n";
    }
    return in.eof()&&out?0:4;
}
