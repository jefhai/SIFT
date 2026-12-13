#include <algorithm>
#include <cmath>
#include <vector>
using namespace std;
struct float3{
    float x,y,z;
    float3(float a=0,float b=0,float c=0):x(a),y(b),z(c){}
    float3 operator+(float3 q)const{return {x+q.x,y+q.y,z+q.z};}
    float3 operator-(float3 q)const{return {x-q.x,y-q.y,z-q.z};}
    float3 operator*(float s)const{return {x*s,y*s,z*s};}
    float3 operator*(float3 q)const{return {x*q.x,y*q.y,z*q.z};}
    float3 operator/(float s)const{return {x/s,y/s,z/s};}
    void operator+=(float3 q){*this=*this+q;}
};
float3 abs(float3 a){return {abs(a.x),abs(a.y),abs(a.z)};}
float3 max(float3 a,float3 b){return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
float length(float3 a){return sqrt(dot(a,a));}
float saturate(float a){return clamp(a,0.f,1.f);}
#include "../Features.h"
struct Point {float3 p;float r;};
struct Pose{float3 p;float pitch,yaw;};
struct Frame{
    float3 x,y,z;
    Frame(Pose p){
        float c=cos(p.yaw),s=sin(p.yaw),a=cos(p.pitch),b=sin(p.pitch);
        x={c,0,-s};y={s*b,a,c*b};z={s*a,-b,c*a};
    }
    float3 local(float3 p){return {dot(p,x),dot(p,y),dot(p,z)};}
    float3 world(float3 p){return x*p.x+y*p.y+z*p.z;}
};
struct Box {float3 c,h;};
struct Row {Features f;float3 target;};
static_assert(sizeof(Row)==47*4);
struct Sample {int start,id;};
constexpr int mask=(1<<18)-1;
int hashCell(int x,int y,int z){return (x+149*z+19667*y)&mask;}
int bucket(float a){return int(floor(a/.00365f));}
extern "C" __declspec(dllexport) void perturbed(int T,int N,int B,int K,const Point* grains,
        const Pose* tool,const Box* boxes,const Sample* samples,Row* result,const float3* noise){
    vector<int> head(mask+1,-1),next(N);
    for(int t=0;t<T-1;t++){
        const Point *now=grains+N*t,*last=now-(t?N:0);
        Frame old(tool[t]),frame(tool[t+1]);
        fill(head.begin(),head.end(),-1);
        for(int i=0;i<N;i++){
            auto p=now[i].p;
            int &h=head[hashCell(bucket(p.x),bucket(p.y),bucket(p.z))];
            next[i]=h;h=i;
        }
        for(int k=0;k<K;k++){
            int id=samples[k].id,s=t-samples[k].start;
            if(s<0||s>=8)continue;
            float3 p=now[id].p;
            if(noise)p+=noise[k*8+s];
            float r=now[id].r;
            int x=bucket(p.x),y=bucket(p.y),z=bucket(p.z);
            Graph graph{};
            for(int b=y-1;b<=y+1;b++)for(int c=z-1;c<=z+1;c++)for(int a=x-1;a<=x+1;a++)
                for(int j=head[hashCell(a,b,c)];j!=-1;j=next[j]){
                    if(j==id)continue;
                    observe(graph,(p-now[j].p)*1000.f,(r+now[j].r)*1000.f,(now[j].p-last[j].p)*1000.f);
                }
            float3 q=frame.local(p-tool[t+1].p);
            Surface wall{1,{},{}};
            for(int i=0;i<B;i++)measureBox(wall,q-boxes[i].c,boxes[i].h,
                (p-(tool[t].p+old.world(q)))*1000.f);
            wall.normal=frame.world(wall.normal);
            nearest(wall,p.y,{0,1,0},{});
            wall.distance*=1000;
            result[k*8+s]={encode(graph,wall,r*1000.f,(now[id].p-last[id].p)*1000.f),(now[id+N].p-p)*1000.f};
        }
    }
}
extern "C" __declspec(dllexport) void extract(int T,int N,int B,int K,const Point* grains,
        const Pose* tool,const Box* boxes,const Sample* samples,Row* result){
    perturbed(T,N,B,K,grains,tool,boxes,samples,result,nullptr);
}
