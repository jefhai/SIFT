// Every ID indexed at 400 Hz. Samples consist of one recurrent proposal and
// two tied edge layers. Positions are published only after the final layer.
cbuffer Step : register(b0) {
    float4 center,right,up,front,last,lastRight,lastUp,lastFront;
    uint count;
    uint tick;
    uint2 pad;
    float4 material; // grain static, kinetic, surface ratio, rolling
}
RWStructuredBuffer<float4> pos : register(u0);
RWStructuredBuffer<float4> motion : register(u1);
RWStructuredBuffer<uint> grid : register(u2);
RWStructuredBuffer<uint> link : register(u3);
RWStructuredBuffer<float4> previous : register(u4);
RWStructuredBuffer<float4> travel : register(u5);
RWStructuredBuffer<float4> memory : register(u6);

RWStructuredBuffer<uint> activity : register(u7);

// Refit the evolved graph. The held and driven pulse branches share a decoder.
#include "../13-EXAMM-10/Features.h"
#include "../16-EXAMM-13/Train/Bed.hlsl"
#include "../14-EXAMM-11/Train/Learned.hlsl"
#include "../14-EXAMM-11/Train/Packing.hlsl"
#include "../15-EXAMM-12/Air/Release.hlsl"
#include "../16-EXAMM-13/Train/Motion.hlsl"
#include "../16-EXAMM-13/Train/Edge.hlsl"
#include "../15-EXAMM-12/Train/Pulse.hlsl"
#include "../15-EXAMM-12/Train/Policy.hlsl"

// A key is scoped to one receiving grain. A stale slot cannot match after a
// missed update, separation, sender switch or reset. Age is an integer tick.
float4 recall(uint id,uint peer){
    float4 key=memory[count+id];
    if(key.x!=float(peer+1) || asuint(key.y)!=tick)return 0;
    uint2 a=asuint(key.zw);
    return float4(f16tof32(a&65535),f16tof32(a>>16));
}
void remember(uint id,uint peer,float4 h){
    uint2 a=f32tof16(h.xy)|(f32tof16(h.zw)<<16);
    memory[count+id]=float4(float(peer+1),asfloat(tick+1),asfloat(a));
}

#define PAST(i) travel[i]
int3 cell(float3 p){return int3(floor(p/.00365));}
// Wrapped hash keeps addressing safe outside the tray. Distances are unwrapped.
uint address(int3 c){return (c.x+149*c.z+19667*c.y)&2097151;}
// The maximum operation only encodes observed displacement, never force.
uint corner(int3 c){return (c.x+128*c.z+16384*c.y)&2097151;}
uint cornerOffset(uint k){return (k&1)+((k&2)<<6)+((k&4)<<12);}
[numthreads(256,1,1)]
void IndexGrains(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 p=pos[id];
    previous[id]=p;
    float4 past=motion[id];
    PAST(id)=past;
    travel[count+id]=memory[2*count+id];
    uint magnitude=asuint(length(past.xyz));
    // A free group asks its neighbours to inspect support without
    // mistaking its fall for a high energy impact in the contact branch.
    if(past.w>=2.f)magnitude=past.w==3.f?1u:0u;
    else if(!activeBed(0.f,asfloat(magnitude),0.f) && length(past.xz)<=sendCut)magnitude=0u;
    if(magnitude!=0u){
        uint base=corner(int3(floor(p.xyz/.004)));
        [unroll]for(uint k=0;k<8;k++)
            InterlockedMax(activity[(base+cornerOffset(k))&2097151],magnitude);
    }
    uint old;
    InterlockedExchange(grid[address(cell(p.xyz))],id+1,old);
    link[id]=old;
}

float3 world(float3 q){return right.xyz*q.x+up.xyz*q.y+front.xyz*q.z;}
// Signed distance and direction for the actual tapered rail extrusion.
void side(inout Surface s,float3 q,float3 w){
    float k=.28125;
    float x=q.x-(q.x<0?-.0545:.0545);
    float z=clamp(q.z,-.064,.064);
    float y=clamp(q.y,-.003,.024-k*z);
    if(q.y>y){
        z=clamp((q.z-k*(q.y-.024))/(1+k*k),-.064,.064);
        y=.024-k*z;
    }
    float3 d=float3(x-clamp(x,-.0015,.0015),q.y-y,q.z-z);
    float a=length(d);
    if(a>1e-8){nearest(s,a,d/a,w);return;}
    float t=(.024-k*q.z-q.y)*rsqrt(1+k*k);
    float best=min(min(t,q.y+.003),min(.0015-abs(x),.064-abs(q.z)));
    float3 n=best==t?normalize(float3(0,1,k)):best==q.y+.003?float3(0,-1,0):
        best==.064-abs(q.z)?float3(0,0,q.z>=0?1:-1):float3(x>=0?1:-1,0,0);
    nearest(s,-best,n,w);
}
Surface tool(float3 p){
    Surface s=(Surface)0;
    s.distance=1;
    float3 d=p-center.xyz;
    if(all(abs(d)<.115)){
        float3 q=float3(dot(d,right.xyz),dot(d,up.xyz),dot(d,front.xyz));
        if(all(abs(q-float3(0,.019,0))<float3(.063,.031,.075))){
            float3 w=(p-(last.xyz+q.x*lastRight.xyz+q.y*lastUp.xyz+q.z*lastFront.xyz))*1000;
            measureBox(s,q-float3(0,.0195,-.0655),float3(.056,.0225,.0015),w);
            side(s,q,w);
            measureBox(s,q-float3(0,-.0015,.0585),float3(.053,.0015,.0055),w);
            measureBox(s,q-float3(0,-.0015,-.058),float3(.053,.0015,.006),w);
            measureBox(s,q-float3(0,-.0015,0),float3(.053,.0015,.0025),w);
            float x=clamp(round((q.x+.0545)/right.w),1.,up.w)*right.w-.0545;
            measureBox(s,q-float3(x,-.0015,0),float3(.0015,.0015,.064),w);
            s.normal=world(s.normal);
        }
    }
    return s;
}
Surface boundary(float3 p,out uint surfaceKey){
    Surface s=tool(p);
    surfaceKey=p.y<s.distance?1u:2u;
    nearest(s,p.y,float3(0,1,0),float3(0,0,0));
    float2 rim=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float l=length(rim);
    if(l>0){
        if(.032-l<s.distance)surfaceKey=3u;
        nearest(s,.032-l,float3(-rim.x/l,0,-rim.y/l),float3(0,0,0));
    }
    s.distance*=1000;
    return s;
}

#include "Friction.hlsl"

[numthreads(128,1,1)]
void StepGrains(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 p=previous[id];
    float3 u=PAST(id).xyz;
    uint surfaceKey;
    Surface s=boundary(p.xyz,surfaceKey);
    float gap=s.distance-p.w*1000;
    uint base=corner(int3(floor(p.xyz/.004)));
    uint largest=0;
    [unroll]for(uint k=0;k<8;k++)
        largest=max(largest,activity[(base+cornerOffset(k))&2097151]);
    // Even a completely quiet group is re-observed. A whole wave visits
    // the same branch. The initial pass includes every grain.
    bool visit=tick==0 || ((tick+(id>>7))&15u)==0;
    bool prior=activeBed(PAST(id).w>=2.f?0.f:length(u),asfloat(largest),gap<4.f?length(s.travel):0.f);
    if(!visit && !prior && largest==0u && !any(u!=0.f)){
        memory[id]=0;
        memory[2*count+id]=0;
        motion[id]=0;
        return;
    }
    float4 sender=0;
    bool receiver=length(u)<2.474243380e-02f && (gap>=4.f || !any(s.travel!=0.f));
    float bestRank=sendCut;
    uint winner=0;
    float3 peerTravel=0,orientation=0;
    float peerGap=0;
    float closest=2.f;
    float support=max(anchor(gap,s.normal.y),anchor((p.y-p.w)*1000.f,1.f));
    float span=p.w+.00206;
    int3 lo=cell(p.xyz-span),hi=cell(p.xyz+span);
    // Choose a single persistent friction contact. The inherited normal
    // layers still observe all neighbors. Prefer the support at a wall.
    float bestGap=.012f;
    uint partner=count;
    float3 normal=0;
    Graph g=(Graph)0;
    [loop]for(int y=lo.y;y<=hi.y;y++)
    [loop]for(int z=lo.z;z<=hi.z;z++)
    [loop]for(int x=lo.x;x<=hi.x;x++){
        uint next=grid[address(int3(x,y,z))];
        [loop]while(next){
            uint j=next-1;
            next=link[j];
            if(j==id)continue;
            float4 b=previous[j];
            float3 delta=p.xyz-b.xyz;
            float r=p.w+b.w+.00052;
            if(dot(delta,delta)<r*r){
                float len=sqrt(max(dot(delta,delta),1.e-18f));
                float margin=(len-p.w-b.w)*1000.f;
                if(margin<bestGap || (margin==bestGap && j<partner)){
                    bestGap=margin; partner=j; normal=delta/len;
                }
                float evidence=linkEvidence(margin,delta.y/len);
                float4 neighbour=PAST(j);
                if(neighbour.w==3.f){
                    if(!any(u!=0.f))sender+=airSignal(delta*1000.f,(p.w+b.w)*1000.f,u,neighbour.xyz);
                }else support=max(support,evidence);
                float rank=length(neighbour.xz)*saturate((.52f-margin)*1.5f);
                if(receiver && (rank>bestRank || (rank==bestRank && j<winner))){
                    bestRank=rank;
                    winner=j;
                    peerGap=margin;
                    orientation=delta/len;
                    peerTravel=neighbour.xyz;
                }
                closest=min(closest,len/(p.w+b.w));
                observe(g,delta*1000,(p.w+b.w)*1000,PAST(j).xyz);
            }
        }
    }
    Features f=encode(g,s,p.w*1000,u);
    bool release=support<=0.f;
    float4 h=memory[id];
    float3 step=0;
    float route=1.f;
    // Observe indirect arrivals independently of the costlier motion decoder.
    bool listen=bestRank>sendCut;
    float3 signal=0;
    if(listen){
        float4 history=recall(id,winner);
        signal=transmit(u,f.b[1],peerTravel,orientation,peerGap,bestRank,g.volume,history);
        remember(id,winner,history);
    }
    bool decode=prior && activeReceiver(length(u),length(f.b[1]),length(f.b[6]));
    if(release && sparseGroup(g.volume) && gap>4.f){
        route=3.f;
        if(PAST(id).w!=3.f)h=0;
        step=airMotion(u,sender,h);
    } else {
        if(PAST(id).w==3.f)h=0;
        if(decode)step=transportHead(network(f,h,1.f),f);
        else h=0;
        // A zero motion decision also needs positive learned support evidence.
        if(release && !any(step!=0.f)){
            route=2.f;
            step=bedHead(flight(u,any(u!=0.f)?0.f:1.f));
        }
        if(route==1.f && listen && accepts(signal,bestRank))step.xz=signal.xy;
    }
    // The inherited motion decision owns sleep and wake. Do not let a
    // stale spin or a neighbor's old displacement wake an inactive grain.
    float4 spin=travel[count+id];
    if(!any(step!=0.f))spin=0;
    else if(gap<=.012f || partner<count){
        bool wall=gap<=.012f;
        float3 n=wall?s.normal:normal;
        uint key=wall?count+surfaceKey:partner+1;
        float3 other=s.travel;
        float3 otherSpin=0;
        float peerRadius=0;
        if(!wall){
            other=PAST(partner).xyz;
            otherSpin=travel[count+partner].xyz;
            peerRadius=previous[partner].w*1000.f;
        }
        if(any(step!=other) || any(spin.xyz!=0.f) || any(otherSpin!=0.f)){
            float4 state=spin.w==float(key)?memory[3*count+id]:0.f;
            float3 omegaR=spin.xyz;
            applyFriction(step,omegaR,other,otherSpin,n,p.w*1000.f,peerRadius,wall?gap:bestGap,state);
            spin=float4(omegaR,float(key));
            memory[3*count+id]=state;
        } else spin.w=0;
    } else spin.w=0;
    memory[2*count+id]=spin;
    memory[id]=h;
    // Strong learned pair messages also need to reach resting recipients.
    motion[id]=float4(step,any(step!=0.f)?route:(pairMessage(closest)>alert?2.f:0.f));
}


[numthreads(256,1,1)]
void IndexEdges(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 p=pos[id];
    p.xyz+=motion[id].xyz*.001;
    previous[id]=p;
    uint old;
    InterlockedExchange(grid[address(cell(p.xyz))],id+1,old);
    link[id]=old;
}

// Read a common latent graph. Only this lane's displacement is writable.
void exchange(uint id,bool publish){
    if(id>=count)return;
    float4 outNode=motion[id];
    if(outNode.w==0.f)return;
    float4 p=previous[id];
    // The largest bed radius is 1.53134 mm. Add the learned message reach
    // for two such grains and round up, retaining pairs across cell faces.
    float span=p.w+.00157;
    int3 lo=cell(p.xyz-span),hi=cell(p.xyz+span);
    float4 agg=0;
    [loop]for(int y=lo.y;y<=hi.y;y++)
    [loop]for(int z=lo.z;z<=hi.z;z++)
    [loop]for(int x=lo.x;x<=hi.x;x++){
        uint next=grid[address(int3(x,y,z))];
        [loop]while(next){
            uint j=next-1;
            next=link[j];
            if(j==id)continue;
            float4 b=previous[j];
            float3 delta=p.xyz-b.xyz;
            float r=p.w+b.w;
            float d2=dot(delta,delta);
            // The outermost fitted radial unit has zero output beyond 1.01055.
            if(d2<r*r*1.0213f){
                float len=sqrt(max(d2,1e-18f));
                float a=pairMessage(len/r)*r*1000;
                agg+=float4(delta*(a/len),a);
            }
        }
    }
    float3 dx=agg.xyz/(1+attenuation*agg.w);
    // A corner contributes distinct edge messages. Use the same surface
    // network for the basket, the floor and the rounded side of the tray.
    float3 q=p.xyz+dx*.001;
    Surface wall=tool(q);
    float r=p.w*1000;
    float3 wallMessage=wall.normal*(surfaceMessage(wall.distance/p.w)*r);
    dx+=wallMessage;
    dx.y+=surfaceMessage(q.y/p.w)*r;
    float2 rim=q.xz-clamp(q.xz,-float2(.218,.143),float2(.218,.143));
    float l=length(rim);
    if(l>0)dx.xz+=(-rim/l)*(surfaceMessage((.032-l)/p.w)*r);
    outNode.xyz+=dx;
    if(publish){
        float4 start=pos[id];
        pos[id]=float4(start.xyz+outNode.xyz*.001,start.w);
        // Retain which learned expert emitted the current displacement.
    }
    motion[id]=outNode;
}

[numthreads(128,1,1)]
void Message(uint id:SV_DispatchThreadID){exchange(id,false);}
[numthreads(128,1,1)]
void Finish(uint id:SV_DispatchThreadID){
    exchange(id,true);
}
