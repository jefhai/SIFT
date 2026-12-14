// EXAMM-14 Sand readout. Node coordinates and displacement use grain diameters.
// The network sees geometry and prior motion. No projection or MPM steps follow it.
#include "Graph.hlsl"
cbuffer Step:register(b0){
    uint size,tick,layer,rounds;
    float4 freeHead, transfer, surface, refine;
    float4 readout1, readout2, memoryWeights, shape;
}
RWStructuredBuffer<float4> position:register(u0);
RWStructuredBuffer<uint> head:register(u1);
RWStructuredBuffer<uint> link:register(u2);
RWStructuredBuffer<float4> nodes:register(u3);
RWStructuredBuffer<float4> recurrent:register(u4);
RWStructuredBuffer<float4> tape:register(u5);
RWStructuredBuffer<float4> current:register(u6);
RWStructuredBuffer<float4> proposal:register(u7);
#if DIM == 2
static const float diameter=.0072f, width=.8f/diameter;
uint key(int3 c){return (c.x+128*c.y)&16383;}
#else
static const float diameter=.0136f, width=.6f/diameter;
uint key(int3 c){return (c.x+32*c.z+1024*c.y)&32767;}
#endif
static const float span=1.84f;
int3 cell(float3 p){
    int3 c=(int3)floor(p/span);
#if DIM == 2
    c.z=0;
#endif
    return c;
}
[numthreads(128,1,1)]
void Index(uint i:SV_DispatchThreadID){
    if(i>=size)return;
    float3 p=position[i].xyz;
    if(layer)p+=proposal[i].xyz;
    nodes[i]=float4(p,layer?proposal[i].w:0);
    uint prev;
    InterlockedExchange(head[key(cell(p))],i+1,prev);
    link[i]=prev;
}
// Shared hinge units on signed surface distance, with independent weights for
// relative normal and tangential motion. No comparison with a target trajectory.
float3 decoder(float3 p,float3 u,float latent){
    float3 q=p+u;
    float3 k=min(q,width-q);
#if DIM == 2
    k.z=999;
#endif
    float3 side=sign(width*.5f-q);
    float3 wall=side*(surface.y*max(0,surface.x-k)+refine.w*max(0,-k));
    float3 gate=saturate(surface.w-k)*surface.z*(1+shape.z*latent);
    float3 drag=gate.yzx+gate.zxy;
    return u+wall-u*drag;
}
[numthreads(128,1,1)]
void Exchange(uint i:SV_DispatchThreadID){
    if(i>=size)return;
    float3 p=nodes[i].xyz;
    float3 u=layer?proposal[i].xyz:current[i].xyz;
    float3 mean=0,normal=0,pressure=0,inner=0;
    float count=0,mass=0,near=0;
    float radius=layer?freeHead.z:span;
    int3 lo=cell(p-radius),hi=cell(p+radius);
    [loop]for(int y=lo.y;y<=hi.y;y++)
    [loop]for(int z=lo.z;z<=hi.z;z++)
    [loop]for(int x=lo.x;x<=hi.x;x++){
        uint a=head[key(int3(x,y,z))];
        [loop]while(a){
            uint j=a-1;
            a=link[j];
            if(i==j)continue;
            float4 node=nodes[j];
            float3 d=p-node.xyz;
            float r2=dot(d,d);
            if(r2>=radius*radius)continue;
            float r=sqrt(max(r2,1.e-14f));
            float3 n=d/r;
            float h=max(0,freeHead.z-r);
            float w=max(0,transfer.w-r);
            if(layer){
                float g=.5f*(nodes[i].w+node.w);
                pressure+=n*(h+shape.x*max(0,h-.17f))*(1+refine.y*g);
            }else{
                float3 v=current[j].xyz-u;
                w*=w;
                mass+=w;
                count+=1;
                near+=h;
                mean+=w*v;
                normal+=n*(w*dot(v,n));
                inner+=h*n;
            }
        }
    }
    float3 origin=position[i].xyz;
    float latent=nodes[i].w;
    if(!layer){
        mean/=transfer.z+mass;
        normal/=transfer.z+mass;
        float3 gap=min(p,width-p);
        float3 wall=sign(width*.5f-p)*max(0,1-gap);
#if DIM==2
        wall.z=0;
        gap.z=999;
#endif
        float closest=min(gap.x,min(gap.y,gap.z));
        float3 avg=u+mean;
        float features[20]={
            diameter*100-1,count*.1f,near,normal.y,inner.y,length(inner),
            length(u),u.y,length(avg),avg.y,length(mean),dot(u,normal),
            mass,clamp(closest-1,-2,2),wall.y,dot(wall,avg),dot(wall,u),
            normal.y,length(normal),dot(inner,wall)
        };
        float4 state=recurrent[i];
        float2 h=state.xy;
        float4 f,b;
        graph(features,h,f,b);
        latent=tanh(dot(readout1,f)+dot(readout2,b)+dot(memoryWeights.xy,h)
                    +memoryWeights.z*state.z+memoryWeights.w);
        recurrent[i]=float4(h,latent,0);
        u=freeHead.x*u+float3(0,freeHead.y,0)
          +(transfer.x*mean+transfer.y*normal)*(1+shape.y*latent)
          +refine.z*inner;
    }else{
        u+=pressure*(freeHead.w*(layer==1?1.f:refine.x));
    }
    u=decoder(origin,u,latent);
    if(layer==rounds){
        float3 q=origin+u;
        position[i]=float4(q,0);
        current[i]=float4(u,0);
        tape[tick*size+i]=float4(q*diameter,0);
    }else proposal[i]=float4(u,latent);
}
