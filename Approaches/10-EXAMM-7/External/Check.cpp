// Standalone CPU probe of the exact exported scalar include and external constraints.
// Build as C++17. It does not launch a shader or depend on the Unity runtime.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <random>
#include <stdexcept>
struct float2{float x,y;};
struct float3{float x,y,z;};
#include "Model.hlsl"
using namespace std;
int main(){
    mt19937 gen(7183);
    auto randomUnit=[&]{return (gen()>>8)*(1.f/16777216.f);};
    float2 state{};
    double worst=0;
    int rawViolations=0;
    for(int i=0;i<100000;i++){
        float c=4*randomUnit()-1,s=3*randomUnit();
        float3 y=wallResponse(.002083333f,.00055f+.0008f*randomUnit(),
            .003f*randomUnit()-.0015f,2*randomUnit()-1,c,s,
            randomUnit()*150,.02f*randomUnit(),randomUnit()*12,randomUnit()*.12f,
            .25f+randomUnit()*.46f,(i%32)!=0,state);
        if(!(isfinite(y.x)&&isfinite(y.y)&&isfinite(y.z)&&y.x>=0&&y.y>=0&&y.z>=0&&y.z<=1
             &&abs(state.x)<=1.000001f&&abs(state.y)<=1.000001f))throw runtime_error("unbounded output");
        float n=clamp(y.x,0.f,2*max(0.f,c));
        float t=min({y.y,n*y.z,s/3.5f});
        rawViolations+=(n!=y.x||t!=y.y);
        // Change of kinetic energy per mass in the moving plane frame for a solid sphere.
        double change=n*(.5*n-c)+t*(1.75*t-s);
        worst=max(worst,change);
        if(change>1e-6)throw runtime_error("energy gain after constraints");
    }
    cout<<"stress rows=100000 raw constraints activated="<<rawViolations
        <<" max bounded energy gain="<<worst<<" J/kg\n";
    float dt=1.f/480, gap=.07f, speed=0, high=0, peak=0;
    bool reuse=false;
    for(int i=0;i<4800;i++){
        speed+=bodyAcceleration().y*dt;
        float next=gap+dt*speed;
        if(next<=0){
            float3 y=wallResponse(dt,.001f,gap,1,-speed,0,0,.02f,0,0,.53f,reuse,state);
            speed+=clamp(y.x,0.f,2*max(0.f,-speed));
            next=0;reuse=true;
        }else reuse=false;
        gap=next;
        if(!isfinite(gap)||gap>.08f||abs(speed)>2.f)throw runtime_error("unstable floor drop");
        if(i>=4320){high=max(high,gap);peak=max(peak,abs(speed));}
    }
    cout<<"10s floor drop last 1s peak gap="<<high<<" m, speed="<<peak<<" m/s\n";
}
