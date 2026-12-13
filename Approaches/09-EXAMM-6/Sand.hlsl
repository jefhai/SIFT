// GPU counterpart of Continuum.cpp. A grid thread gathers a quadratic
// stencil from particle base-cell lists. No contended float accumulators.
#include "Evolution/Winners/Genome.hlsl"
cbuffer Settings : register(b0){uint N, frameIndex, microIndex, spare;};
struct Particle {float4 pos,vel,A[3],B[3];};
RWStructuredBuffer<Particle> pts : register(u0);
RWStructuredBuffer<uint> bins : register(u1);
RWStructuredBuffer<uint> links : register(u2);
RWStructuredBuffer<float4> gridV : register(u3);
RWStructuredBuffer<uint4> history : register(u4);
RWStructuredBuffer<float4> frames : register(u5);

static const uint RES=DIM==2?80:36, SIDE=RES+7;
static const uint CELLS=SIDE*SIDE*(DIM==2?1:SIDE);
static const float invDx=DIM==2?100.:60.,h=.0001,wall=DIM==2?.2:.5;
static const float box=DIM==2?.8:.6;
static const float3x3 I=float3x3(1,0,0,0,1,0,0,0,DIM==2?0:1);
uint cellKey(uint3 c){return c.x+SIDE*(c.y+SIDE*c.z);}
float3 kernel(float3 v){
    v=abs(v);
    float3 outer=.5*(1.5-v)*(1.5-v);
    return float3(v.x<.5?.75-v.x*v.x:outer.x,
                  v.y<.5?.75-v.y*v.y:outer.y,
                  DIM==2?1:(v.z<.5?.75-v.z*v.z:outer.z));
}
float3 project(uint key,int3 node,float3 v,float mass){
    uint4 prev=history[key],next=0;
    [unroll]for(int k=0;k<DIM;k++){
        float signN=node[k]<=0?1:-1;
        float approach=-v[k]*signN;
        if((node[k]>0&&node[k]<int(RES))||approach<=0||mass<1.e-10)continue;
        float3 vt=v;
        if(k==0)vt.x=0;else if(k==1)vt.y=0;else vt.z=0;
        float slip=length(vt);
        float2 gains=1;
#ifndef UNIT_RESPONSE
        float2 memory=float2(f16tof32(prev[k]&65535),f16tof32(prev[k]>>16));
        float scale=sqrt(.001/(DIM==2?.0036:.0068));
        gains=surfaceGains(.0025*scale,.001,0,k==1?signN:0,approach*scale,slip*scale,0,
                           .020,mass,0,wall,(prev.w&(1u<<k))!=0,memory);
        uint packed=f32tof16(memory.x)|(f32tof16(memory.y)<<16);
        if(k==0)next.x=packed;else if(k==1)next.y=packed;else next.z=packed;
        next.w|=1u<<k;
#endif
        float push=approach*(1+.035*gains.x);
        float drag=min(wall*push,slip*min(gains.y,1.));
        v=vt*(1-drag/max(slip,1.e-12));
        float vn=signN*max(0.,push-approach);
        if(k==0)v.x=vn;else if(k==1)v.y=vn;else v.z=vn;
    }
    history[key]=next;
    return v;
}
[numthreads(128,1,1)]
void Grid(uint id:SV_DispatchThreadID){
    if(id>=CELLS)return;
    int3 c=int3(id%SIDE,id/SIDE%SIDE,id/(SIDE*SIDE));
    int3 p=c-3;
    if(DIM==2)p.z=0;
    float3 momentum=0;
    float mass=0;
    [unroll]for(int z=0;z<(DIM==2?1:3);z++)
    [loop]for(int y=0;y<3;y++)
    [loop]for(int x=0;x<3;x++){
        int3 b=c-int3(x,y,z);
        if(any(b<0))continue;
        uint i=bins[cellKey(b)];
        [allow_uav_condition]while(i){
            uint j=i-1;
            float3 d=p-pts[j].pos.xyz*invDx;
            float3 w=kernel(d);
            float f=w.x*w.y*w.z;
            float3 dv=float3(dot(pts[j].A[0].xyz,d),dot(pts[j].A[1].xyz,d),0);
            if(DIM==3)dv.z=dot(pts[j].A[2].xyz,d);
            momentum+=f*(pts[j].vel.xyz+dv);
            mass+=f;
            i=links[j];
        }
    }
    float3 v=mass>1.e-10?momentum/max(mass,1.e-10):0;
    if(mass>1.e-10)v.y-=9.81*h;
    if(p.x<=0||p.x>=int(RES)||p.y<=0||p.y>=int(RES)||(DIM==3&&(p.z<=0||p.z>=int(RES))))
        v=project(id,p,v,mass);
    gridV[id]=float4(v,mass);
}
float trace3(float3x3 a){return a[0][0]+a[1][1]+a[2][2];}
float3x3 constitutive(float3x3 H,inout float3x3 B,inout float dilation){
    float3x3 T=H+mul(H,B);
    float3x3 G=B+T+transpose(T)+mul(T,transpose(H));
    float3x3 G2=mul(G,G);
    float3x3 E=.5*G-.25*G2+mul(G2,G)/6.-.125*mul(G2,G2);
    float z=trace3(E)+dilation;
    dilation=max(0.,z);
    if(z>=0)E=(float3x3)0;
    z=min(0.,z);
    float3x3 dev=E-I*(z/DIM);
    float q=dot(dev[0],dev[0])+dot(dev[1],dev[1])+dot(dev[2],dev[2]);
    E-=dev*max(0.,1+(1+.75*DIM)*.5036*z*rsqrt(max(q,1.e-20)));
    float3x3 E2=mul(E,E);
    B=2*(E+E2)+(4./3)*mul(E2,E)+(2./3)*mul(E2,E2);
    return 136.038*(2*E+I*(1.5*trace3(E)));
}
[numthreads(128,1,1)]
void Points(uint id:SV_DispatchThreadID){
    if(id>=N)return;
    float3 p=pts[id].pos.xyz;
    int3 b=int3(floor(p*invDx-.5));
    if(DIM==2)b.z=-3;
    float3 v=0;
    float3x3 C=(float3x3)0;
    [unroll]for(int z=0;z<(DIM==2?1:3);z++)
    [unroll]for(int y=0;y<3;y++)
    [unroll]for(int x=0;x<3;x++){
        int3 node=b+int3(x,y,z);
        float3 d=node-p*invDx;
        if(DIM==2)d.z=0;
        float3 w=kernel(d);
        float3 u=gridV[cellKey(node+3)].xyz*(w.x*w.y*w.z);
        v+=u;
        C+=float3x3(u.x*d,u.y*d,u.z*d);
    }
    C*=4;
    float3x3 B=float3x3(pts[id].B[0].xyz,pts[id].B[1].xyz,pts[id].B[2].xyz);
    float dilation=pts[id].B[0].w;
    float3x3 tau=constitutive(C*(h*invDx),B,dilation);
    float3x3 A=C-(4*h*invDx)*tau;
    p=clamp(p+h*v,0.,box);
    [unroll]for(int k=0;k<3;k++){
        pts[id].A[k]=float4(A[k],0);
        pts[id].B[k]=float4(B[k],k==0?dilation:0);
    }
    pts[id].pos.xyz=p;
    pts[id].vel=float4(v,0);
    b=int3(floor(p*invDx-.5))+3;
    if(DIM==2)b.z=0;
    uint prev;
    InterlockedExchange(bins[cellKey(b)],id+1,prev);
    links[id]=prev;
    if(any(abs(v)>100)||!all(isfinite(v))||!isfinite(dilation))pts[id].pos.w=1;
    if(microIndex==24)frames[frameIndex*N+id]=float4(p,pts[id].pos.w);
}
