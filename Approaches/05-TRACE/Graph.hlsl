// TRACE equations 1-28, specialized to the active grains of Sift's D3D11 bed.
// Reuse the original tray basis, exact slot geometry and spatial hash layout.
#include "../03-EXAMM/Contacts.hlsl"
#include "Layout.h"
#include "Training/Networks.hlsl"

RWStructuredBuffer<uint4> graph : register(u7);
uint headAt(uint id){return 1+GRAPH_POOLS+id;}
uint latentAt(uint id){return headAt(id)+count;}
uint forceAt(uint id){return latentAt(id)+count;}
uint pageFor(uint id){
    uint pool=id&(GRAPH_POOLS-1),block;
    InterlockedAdd(graph[1+pool].x,1,block);
    if(block>=GRAPH_BLOCKS)return 0;
    return GRAPH_START(count)+GRAPH_PAGE*((uint(front.w)*GRAPH_BLOCKS+block)*GRAPH_POOLS+pool);
}
uint memoryFor(uint oldHead,uint key){
    uint page=oldHead;
    [loop]while(page){
        uint4 keys=graph[page];
        if(keys.x==key)return page+6;
        if(keys.y==key)return page+7;
        if(keys.z==key)return page+8;
        if(keys.w==key)return page+9;
        page=graph[page+1].x;
    }
    return 0;
}
void insertGrain(uint id,float3 p){
    uint prior;
    InterlockedExchange(grid[indexOf(cell(p))],id+1,prior);
    link[id]=prior;
}
bool inToolRegion(float3 p){
    return all(abs(localSpace(p-center.xyz)-float3(0,.016,0))<float3(.068,.040,.078));
}
[numthreads(256,1,1)]
void IndexNodes(uint id:SV_DispatchThreadID){
    if(id<GRAPH_POOLS)graph[1+id]=0;
    if(id>=count)return;
    float4 a=pos[id],v=vel[id];
    bool activate=wake[id]!=0;
    if(last.w>0 && all(abs(a.xyz-center.xyz)<.112)){
        float3 t=localSpace(a.xyz-center.xyz);
        if(abs(t.x)<.061 && abs(t.z)<.070 && t.y>-.008 && t.y<.047 &&
          (t.y<.005 || t.z<-.059 || abs(t.x)>.049))activate=true;
    }
    wake[id]=0;
    if(activate){
        if(v.w>=Rest)graph[headAt(id)]=0;
        v.w=0;vel[id]=v;
    }
    if(v.w<Rest){
        speed[id]=gNode(a.xyz,v.xyz,a.w);
        insertGrain(id,a.xyz);
    }else graph[headAt(id)]=0;
}
// Duplicate the canonical edge representation for the two directed gathers.
// Static geometry and a canonical feature order keep both copies identical.
// Each owner writes its own pages, without atomic float scatter.
[numthreads(128,1,1)]
void Encode(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 v=vel[id];
    if(v.w>=Rest)return;
    float4 a=pos[id];
    const float skin=1.04;
    float extent=skin*(a.w+.001533);
    int3 lo=cell(a.xyz-extent),hi=cell(a.xyz+extent);
    uint head=0,used=0,lost=0;
    uint4 keys=0;
    float4 weighted=0;
    float sum=0;
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;++x){
            uint next=grid[start+x-lo.x];
            [loop]while(next){
                uint j=next-1; next=link[j];
                float4 b=pos[j];
                float3 dx=id<j?b.xyz-a.xyz:a.xyz-b.xyz;
                float d2=dot(dx,dx),rr=skin*(a.w+b.w);
                if(j==id||d2>=rr*rr)continue;
                uint lane=used&3;
                if(lane==0){
                    uint page=pageFor(id);
                    if(!page){++lost;continue;}
                    graph[page+1]=uint4(head,0,0,0);
                    head=page;keys=0;
                }
                float3 dv=id<j?vel[j].xyz-v.xyz:v.xyz-vel[j].xyz;
                float4 edge=gEdge(dx,dv,sqrt(d2));
                float weight=exp(clamp(gScore(edge),-30.,30.));
                weighted+=weight*gValue(edge); sum+=weight;
                if(lane==0)keys.x=j+1;
                if(lane==1)keys.y=j+1;
                if(lane==2)keys.z=j+1;
                if(lane==3)keys.w=j+1;
                graph[head+2+lane]=asuint(edge);
                if(lane==3)graph[head]=keys;
                ++used;
            }
        }
    }
    if((used&3)!=0)graph[head]=keys;
    if(lost)InterlockedAdd(graph[0].w,lost);
    uint previous=graph[headAt(id)].x;
    graph[headAt(id)]=uint4(head,used,previous,0);
    pred[id]=weighted/max(1.e-20,sum);
}
[numthreads(128,1,1)]
void Memory(uint id:SV_DispatchThreadID){
    if(id>=count || vel[id].w>=Rest)return;
    uint4 list=graph[headAt(id)];
    float4 context=pred[id],selfNode=speed[id],messages=0;
    float3 total=0;
    uint hits=0,slides=0,page=list.x;
    [loop]while(page){
        uint4 keys=graph[page];
        [loop]for(uint i=0;i<4;++i){
            uint key=i==0?keys.x:i==1?keys.y:i==2?keys.z:keys.w;
            if(!key)break;
            uint j=key-1;
            float3 dx=id<j?pos[j].xyz-pos[id].xyz:pos[id].xyz-pos[j].xyz;
            float d=length(dx);
            float4 edge=asfloat(graph[page+2+i]);
            uint old=memoryFor(list.z,key);
            float4 m;
            [branch]if(old){m=asfloat(graph[old]);++hits;}
            else{
                float3 dv=id<j?vel[j].xyz-vel[id].xyz:vel[id].xyz-vel[j].xyz;
                m=gInit(dx,dv,d);
            }
            m=gUpdate(edge,.5*(context+pred[j]),m);
            graph[page+6+i]=asuint(m);
            messages+=gMsg0(edge,m,selfNode,speed[j]);
            float fn,mu;float3 ft;
            gForce(edge,m,fn,ft,mu);
            float3 n=d>1.e-9?-dx/d:float3(1,0,0);
            ft-=n*dot(n,ft);
            slides+=dot(ft,ft)>(mu*fn)*(mu*fn);
            float3 force=n*fn+limitLength(ft,mu*fn);
            total+=id<j?force:-force;
        }
        page=graph[page+1].x;
    }
    graph[latentAt(id)]=asuint(gNext0(selfNode,messages));
    graph[forceAt(id)]=uint4(asuint(total),0);
    if(list.y){
        InterlockedAdd(graph[0].x,list.y);
        InterlockedAdd(graph[0].y,hits);
        InterlockedAdd(graph[0].z,slides);
    }
}
// Two half steps in the tool neighbourhood reuse one graph acceleration.
// Both steps advance velocity and position, interpolate the moving basket,
// rebuild local geometry and correct fresh contacts, including sleeping peers.
void drift(uint id,float4 a,float4 s,float3 accel,float dt,bool localSolve){
    float3 v=limitLength(s.xyz+dt*accel,1.24);
    float3 p=a.xyz+dt*v;
    if(localSolve)tool(p,v,a.w);
    pred[id]=float4(p,a.w);
    speed[id]=float4(v,s.w);
}
[numthreads(128,1,1)]
void Advance(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 a=pos[id],s=vel[id];
    if(s.w>=Rest){pred[id]=a;speed[id]=s;return;}
    float4 node=asfloat(graph[latentAt(id)]),messages=0;
    uint page=graph[headAt(id)].x;
    [loop]while(page){
        uint4 keys=graph[page];
        [loop]for(uint i=0;i<4;++i){
            uint key=i==0?keys.x:i==1?keys.y:i==2?keys.z:keys.w;
            if(!key)break;
            uint j=key-1;
            messages+=gMsg1(asfloat(graph[page+2+i]),asfloat(graph[page+6+i]),node,asfloat(graph[latentAt(j)]));
        }
        page=graph[page+1].x;
    }
    float mass=6702.0643*a.w*a.w*a.w;
    float3 acc=gExternal(gNext1(node,messages))+asfloat(graph[forceAt(id)].xyz)/mass;
    bool localSolve=inToolRegion(a.xyz);
    graph[forceAt(id)]=uint4(asuint(acc),localSolve?1:0);
    drift(id,a,s,acc,settling==1&&!localSolve?2*DT:DT,localSolve);
}
[numthreads(256,1,1)]
void Neighbours(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    if(settling==2){
        float4 a=pos[id];
        // The fixed split mask comes from the beginning of the nominal tick.
        if(any(abs(a.xyz-center.xyz)>.145))return;
        float4 s=vel[id];
        if(s.w<Rest && graph[forceAt(id)].w!=0)
            drift(id,a,s,asfloat(graph[forceAt(id)].xyz),DT,true);
        else{pred[id]=a;speed[id]=s;}
    }
    insertGrain(id,pred[id].xyz);
}
[numthreads(128,1,1)]
void Project(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    if(settling==2 && (vel[id].w>=Rest||!graph[forceAt(id)].w))return;
    float4 s=speed[id];
    if(s.w>=Rest)return;
    float4 a=pred[id];
    float3 p=a.xyz,v=s.xyz;
    float r=a.w,extent=r+.001533;
    float3 dp=0;
    float contacts=0,support=0;
    int3 lo=cell(p-extent),hi=cell(p+extent);
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;++x){
            uint next=grid[start+x-lo.x];
            [loop]while(next){
                uint j=next-1;next=link[j];
                float4 b=pred[j];
                float3 d=p-b.xyz;
                float l2=dot(d,d),rr=r+b.w;
                if(j==id||l2>=rr*rr)continue;
                float len=sqrt(l2);
                float3 n=len>1.e-8?d/len:(id<j?-right.xyz:right.xyz);
                bool fixedPeer=speed[j].w>=Rest;
                float depth=rr-len;
                if(fixedPeer && (depth>.000120 || (n.y<-.35 && dot(v,n)>.04) ||
                   (dot(v,v)>.0225 && depth>.00006)))InterlockedOr(wake[j],1);
                dp+=(fixedPeer?1.:.5)*depth*n;
                if(speed[j].y>-.085 && dot(speed[j].xyz,speed[j].xyz)<.018)
                    support+=max(0.,n.y);
                ++contacts;
            }
        }
    }
    bool localSolve=graph[forceAt(id)].w!=0;
    bool halfStep=settling!=0 && localSolve;
    float dt=halfStep?DT:1./480.;
    // Bound the sum only for crowded multi-contact configurations.
    float3 correction=limitLength(dp*min(1.,4./max(1.,contacts)),.00072);
    p+=correction;
    // Record a fraction of the constraint impulse. A position-only correction
    // leaves velocities pointing into the bed under a sustained compressive load.
    v+=.55*correction/dt;
    // A near-static load can otherwise integrate another gravity drift on
    // each tick before the buried particles regain their support. Only undo
    // the downward part of this drift, at most one gravity increment.
    if((!localSolve || last.w==0) && support>.81 && v.y<0 && v.y>-.068 && dot(v,v)<.011){
        p.y+=min(gravity*dt*dt,max(0.,-s.y*dt));
        v.y=0;
        v.xz*=halfStep?.86:.74;
    }
    if(localSolve){
        float3 ignored=0;
        tool(p,ignored,r);
    }
    float2 offset=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float rim=.032-r;
    if(dot(offset,offset)>rim*rim){
        float2 n=normalize(offset);p.xz-=n*(length(offset)-rim);
        v.xz-=n*max(0,dot(v.xz,n))*1.04;v*=.95;
    }
    if(p.y<r){
        p.y=r;
        v.xz*=max(0,1-.53*abs(v.y)/max(.0001,length(v.xz)));
        v.y=max(0,-v.y*.025);support=1;
    }
    v*=contacts>0?(halfStep?.98387:.968):(halfStep?.99985:.9997);
    v=limitLength(v,contacts>0?.71:1.24);
    float still=s.w;
    if(!(settling==1 && localSolve)){
        still=(p.y<.068 && dot(v,v)<.0011 && support>.45)?s.w+1:0;
        if(still>=Rest)v=0;
    }
    pos[id]=float4(p,r);vel[id]=float4(v,still);
}
