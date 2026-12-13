// Inherit indexing, attention, recurrent pair forces, tool drift and the second
// half-step from the original graph. Keep the TRACE entry points frozen.
#define EXAMM3 1
#define SIFT_EXAMM3_CONTACTS 1
#define Advance ArchivedAdvance
#define Project ArchivedProject
#include "../05-TRACE/Graph.hlsl"
#undef Advance
#undef Project

// The learned external decoder mixes gravity with training-box reactions.
// Apply the configured gravity once, independently of location, radius and
// graph degree. Memory still decodes contact forces with opposite pair signs.
[numthreads(128,1,1)]
void Advance(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 a=pos[id],s=vel[id];
    if(s.w>=Rest){pred[id]=a;speed[id]=s;return;}
    float4 node=asfloat(graph[latentAt(id)]),messages=0;
    bool loaded=false; // Same supporting direction threshold as Grain.
    uint page=graph[headAt(id)].x;
    [loop]while(page){
        uint4 keys=graph[page];
        [loop]for(uint i=0;i<4;++i){
            uint key=i==0?keys.x:i==1?keys.y:i==2?keys.z:keys.w;
            if(!key)break;
            uint j=key-1;
            float4 b=pos[j];
            float3 d=a.xyz-b.xyz;
            float rr=a.w+b.w;
            if(d.y>.18*rr && dot(d,d)<rr*rr)loaded=true;
            messages+=gMsg1(asfloat(graph[page+2+i]),asfloat(graph[page+6+i]),node,asfloat(graph[latentAt(j)]));
        }
        page=graph[page+1].x;
    }
    float mass=6702.0643*a.w*a.w*a.w;
    float3 acc=float3(0,-gravity,0)+asfloat(graph[forceAt(id)].xyz)/mass;
    // Only a touching grain underneath can supply learned load support.
    // Subtract the same node's no-neighbour prediction to remove position bias.
    // No horizontal component, no lift and no more than one gravity increment.
    [branch]if(loaded){
        float4 empty=gNext0(gNode(a.xyz,s.xyz,a.w),0);
        float supportY=gExternal(gNext1(node,messages)).y-gExternal(gNext1(empty,0)).y;
        acc.y+=clamp(supportY,0.,clamp(-acc.y,0.,gravity));
    }
    bool localSolve=inToolRegion(a.xyz);
    graph[forceAt(id)]=uint4(asuint(acc),localSolve?1:0);
    drift(id,a,s,acc,settling==1&&!localSolve?2*DT:DT,localSolve);
}

// Keep the graph's equal-and-opposite contact projection, then limit the
// extra support term by the distance still below the pre-drift position.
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
        p.y+=remainingSupport(pos[id].y,p.y,s.y,dt);
        v.y=0;
        v.xz*=halfStep?.86:.74;
    }
    if(localSolve){
        float3 ignored=0;
        applyScoop(p,ignored,r,0,false);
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
