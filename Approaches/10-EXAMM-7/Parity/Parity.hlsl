// Shared probe. Each lane advances 32 contacts and restarts at steps 0 and 17.
#ifdef __cplusplus
#include "../Evolution/Pair.h"
float3 operator*(float a,float3 v){return {a*v.x,a*v.y,a*v.z};}
float3 operator+(float3 a,float3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
#define REF2 float2&
#else
#include "../Evolution/Pair.hlsl"
#define REF2 inout float2
#endif
#include "../External/Model.hlsl"
#include "../Context.h"
#include "../Data/Material.h"
#include "../External/Flight.hlsl"
struct Sample { float v[20]; };
Sample probe(int i,int j,REF2 pairState,REF2 surfaceState){
    float a=float((i*23+j*41)%97)/96.f,b=float((i*43+j*7)%83)/82.f;
    float dt=1.f/(480.f*float(1<<((i+j)%3)));
    float ra=.00055f+.0007f*a,rb=.0013f-.00065f*b;
    float m=1.0e-6f+6.e-6f*b;
    float depth=.00015f*(a-.38f);
    float c=j==0?0.f:1.4f*(b-.45f),s=j==0?0.f:.7f*a;
    float ny=2.f*b-1.f,mu=.25f+.46f*a;
    bool reuse=(j!=0&&j!=17);
    float3 p=pairImpulse(dt,ra,rb,m,depth,c,s,220.f,121.f,.15f,.065f,mu,reuse,pairState);
    float n=float((i+j)%9);
    float3 w=wallResponse(dt,ra,-depth,ny,c,s,24.f*b,.02f*a,n,a*.01f,mu,reuse,surfaceState);
    float3 g=bodyAcceleration();
    float h=messageWeight(depth/(ra+rb),c,s,ny);
    Sample q;
    q.v[0]=p.x;q.v[1]=p.y;q.v[2]=p.z;q.v[3]=pairState.x;q.v[4]=pairState.y;
    q.v[5]=w.x;q.v[6]=w.y;q.v[7]=w.z;q.v[8]=surfaceState.x;q.v[9]=surfaceState.y;
    q.v[10]=g.x;q.v[11]=g.y;q.v[12]=g.z;
    q.v[13]=h;q.v[14]=poolGain(n*h,n);
    float3 motion=flightDisplacement(extTriplet(c,s,b),dt*g,dt);
    q.v[15]=motion.x;q.v[16]=motion.y;q.v[17]=motion.z;
    q.v[18]=massScale()*materialShape(ra);q.v[19]=spinScale();
    return q;
}
#ifndef __cplusplus
RWStructuredBuffer<Sample> result:register(u0);
[numthreads(64,1,1)]
void main(uint3 id:SV_DispatchThreadID){
    float2 p=0,s=0;
    [loop] for(uint j=0;j<32;j++)result[id.x*32+j]=probe(id.x,j,p,s);
}
#endif
