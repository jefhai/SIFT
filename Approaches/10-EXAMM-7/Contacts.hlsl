// Same b0 and u0..u6 as Grain. The phase selector occupies settling.
// phase 0 is a normal step. Local phases 1,2,3 precede a final global phase 4.
// The immutable first-phase membership covers the scoop and a guard region.
#define Predict PriorPredict
#define Solve PriorSolve
#include "../03-EXAMM/Contacts.hlsl"
#undef Predict
#undef Solve
#include "Storage.h"
#include "Evolution/Pair.hlsl"
#include "External/Model.hlsl"
#include "Context.h"
#include "Data/Material.h"
#include "External/Flight.hlsl"
#include "../04-EXAMM-2/Dense3D/Rotation.hlsl"
RWStructuredBuffer<uint4> cache : register(u7);
#define nominal (1./480.)
#define phase (settling&7u)
#define uniformGate ((settling&8u)!=0u)
#define micro (phase>=1u && phase<=3u)
uint writeBank(){return phase==1u || phase==3u ? 2u:uint(front.w);}
uint readBank(bool inner){
    if(phase==2u || (phase==4u && inner))return 2u;
    return phase==3u ? uint(front.w):1u-uint(front.w);
}
uint subId(uint i){return cache[EX5_LIST(count)+i].x;}
#define compact ((settling&16u)!=0u)
uint half2bits(float2 a){return f32tof16(a.x)|(f32tof16(a.y)<<16u);}
float2 unpack2(uint a){return float2(f16tof32(a&65535u),f16tof32(a>>16u));}
#include "Surface.hlsl"
bool predictOne(uint id,float4 a,bool inner){
    float4 v=vel[id];
    if(wake[id])v.w=0;
    wake[id]=0;
    if(last.w>0 && all(abs(a.xyz-center.xyz)<.115)){
        float3 q=localSpace(a.xyz-center.xyz);
        if(abs(q.x)<.061 && abs(q.z)<.071 && q.y>-.009 && q.y<.048 &&
            (q.y<.006 || q.z<-.058 || abs(q.x)>.048))v.w=0;
    }
    bool awake=v.w<Rest;
    if(awake){
        // A newly woken sleeper was carrying load in the previous
        // interval. Retain that support for the first prediction only.
        if(vel[id].w>=Rest)cache[EX5_SPIN(count,readBank(inner))+id]=uint4(0,0,0,1);
        float dt=inner?DT:nominal;
        float3 increment=bodyAcceleration()*dt;
        float3 was=a.xyz;
        // Conservative contact predictor. The learned free-flight endpoint
        // is accepted only after all candidate constraints have been tested.
        v.xyz+=increment;
        a.xyz+=v.xyz*dt;
        // Apply the moving solid *before* looking up grain neighbours.
        // Re-project only geometry after the Jacobi displacement.
        if(inner || phase==0u)surfaceStep(id,readBank(inner),a.xyz,v.xyz,a.w,was,dt,vel[id].w>=Rest);
        else cache[EX6_SURFACE(count,id)].xy=0u;
    }
    // The sign tags the local region without losing the sleep counter.
    if(inner)v.w=-1.-v.w;
    pred[id]=a; speed[id]=v;
    uint head;
    InterlockedExchange(grid[indexOf(cell(a.xyz))],id+1u,head);
    link[id]=head;
    return awake;
}
bool scoopRegion(float3 p){
    return all(abs(p-center.xyz)<.140) &&
        all(abs(localSpace(p-center.xyz)-float3(0,.018,0))<float3(.070,.041,.082));
}
groupshared uint taken,offset;
[numthreads(256,1,1)]
void Predict(uint id:SV_DispatchThreadID,uint lane:SV_GroupIndex){
    // Direct mode is used by the standalone one-sphere probes.
    if(phase!=1u && !compact){
        if(id<count)predictOne(id,pos[id],phase==4u && cache[EX5_HEADER(id)].z!=0u);
        return;
    }
    if(lane==0)taken=0;
    GroupMemoryBarrierWithGroupSync();
    bool chosen=false; uint rank=0;
    float4 a=0;
    if(id<count){
        a=pos[id];
        if(phase==1u){
            chosen=scoopRegion(a.xyz);
            cache[EX5_HEADER(id)].z=chosen?1u:0u;
        }else{
            // Index every owner, including sleepers. Only the active
            // owners need lanes in the expensive contact solve.
            chosen=predictOne(id,a,phase==4u && cache[EX5_HEADER(id)].z!=0u);
        }
        if(chosen)InterlockedAdd(taken,1u,rank);
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane==0 && taken){
        uint old;
        InterlockedAdd(cache[1].w,taken,old);
        offset=old;
        uint groups=(old+taken+127u)/128u-(old+127u)/128u;
        if(groups)InterlockedAdd(cache[1].x,groups);
    }
    GroupMemoryBarrierWithGroupSync();
    if(chosen){
        cache[EX5_LIST(count)+offset+rank].x=id;
        if(phase==1u)predictOne(id,a,true);
    }
}
[numthreads(128,1,1)]
void LocalPredict(uint i:SV_DispatchThreadID){
    if(i>=cache[1].w)return;
    uint id=subId(i);
    predictOne(id,pos[id],true);
}

// One permanent 21-bit neighbour ID, an FP16 recurrent state and the old normal.
uint4 packContact(uint key,float3 n,float2 state){
    return uint4(key,half2bits(state),packNormal(n),0u);
}
uint lookup(uint owner,uint bank,uint key,uint2 previous){
    uint result=0, base=EX5_SLOT(count,bank,owner,0u);
    [unroll]for(uint k=0;k<4;k++){
        uint address=base+k*count;
        if(k<previous.y && (cache[address].x&0x1fffffu)==key)result=address;
    }
    uint page=previous.x;
    [loop]while(page!=0 && !result){
        uint4 info=cache[page];
        [unroll]for(uint l=0;l<4;l++){
            uint addr=page+l+1u;
            if(l<info.y && (cache[addr].x&0x1fffffu)==key)result=addr;
        }
        page=info.x;
    }
    return result;
}
uint saveSlot(uint id,uint bank,uint used,inout uint page){
    if(used<4u)return EX5_SLOT(count,bank,id,used);
    uint lane=used&3u;
    if(!lane){
        uint bucket=id&(EX5_POOL-1u),block;
        InterlockedAdd(cache[2u+bucket].x,1u,block);
        if(block>=EX5_BLOCKS(count))return 0;
        uint at=EX5_SPILL(count,bank)+5u*(block*EX5_POOL+bucket);
        cache[at]=uint4(page,1u,0u,0u);
        page=at;
    }else cache[page].y=lane+1u;
    return page+1u+lane;
}
float age(float value){return value<0.?-1.-value:value;}
float3 spinOf(uint id,uint bank){return asfloat(cache[EX5_SPIN(count,bank)+id].xyz);}
// Edge features are symmetric under exchange of the two grain IDs.
// The same time interval is used for both directions of a crossing pair.
struct ContactFeatures {float3 normal,tangent; float startDepth,closing,slip,arm,score;};
ContactFeatures features(float3 delta,float3 rel,float3 rotation,float rr,float dt,uint id,uint j){
    ContactFeatures result;
    float d=length(delta);
    result.normal=d>1.e-8?delta/d:float3(0,id>j?1:-1,0);
    result.startDepth=rr-length(delta-rel*dt);
    result.arm=min(1.,d/rr);
    result.closing=-dot(rel,result.normal);
    result.tangent=rel+result.closing*result.normal-cross(rotation*result.arm,result.normal);
    result.slip=length(result.tangent);
    result.score=uniformGate?1.:messageWeight(result.startDepth/rr,result.closing,result.slip,abs(result.normal.y));
    return result;
}
// A separate dispatch is the synchronization point between edge-to-node
// pooling and node-to-edge redistribution. No old graph is reused here.
[numthreads(128,1,1)]
void Gather(uint i:SV_DispatchThreadID){
    if(i>=cache[1].w)return;
    uint id=subId(i);
    float4 a=pred[id],s=speed[id];
    bool inner=s.w<0;
    float3 omega=spinOf(id,readBank(inner));
    float total=0,degree=0;
    float extent=a.w+.001533;
    int3 lo=cell(a.xyz-extent),hi=cell(a.xyz+extent);
    [loop]for(int y=lo.y;y<=hi.y;y++)
    [loop]for(int z=lo.z;z<=hi.z;z++){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;x++){
            uint next=grid[start+x-lo.x];
            [loop]while(next){
                uint j=next-1u;next=link[j];
                if(j==id)continue;
                float4 b=pred[j];
                float rr=a.w+b.w;
                float3 delta=a.xyz-b.xyz;
                if(dot(delta,delta)>=rr*rr)continue;
                float4 other=speed[j];
                float3 spin=age(other.w)>=Rest?float3(0,0,0):spinOf(j,readBank(other.w<0));
                float span=inner && other.w<0?DT:nominal;
                ContactFeatures edge=features(delta,s.xyz-other.xyz,omega*a.w+spin*b.w,rr,span,id,j);
                total+=edge.score;
                degree+=1;
            }
        }
    }
    float pooled=uniformGate?min(1.,2.45/max(degree,1.)):poolGain(total,degree);
    cache[EX5_HEADER(id)].w=asuint(min(pooled,1.8/max(1.,total)));
}

[numthreads(128,1,1)]
void Solve(uint i:SV_DispatchThreadID){
    if(i>=count)return;
    uint id=i;
    if(micro || compact){
        if(i>=cache[1].w)return;
        id=subId(i);
    }
    float4 s=speed[id];
    bool inner=s.w<0;
    s.w=age(s.w);
    uint dst=writeBank(),src=readBank(inner);
    uint header=EX5_HEADER(id);
    // A sleeping owner cannot be a history or spin source. Reset on
    // wake rather than writing every dormant record on every substep.
    if(s.w>=Rest)return;
    bool fresh=vel[id].w>=Rest;
    float dt=inner?DT:nominal;
    float4 a=pred[id];
    float3 p=a.xyz,v=s.xyz,omega=fresh?float3(0,0,0):spinOf(id,src);
    float r=a.w,m=materialShape(r);
    float pool=(compact || micro)?asfloat(cache[header].w):1.;
    float2 stub=0;
    // The material readout is independent of the contact dynamics.
    float staticMu=pairImpulse(dt,r,r,(.5*massScale())*m,0.,0.,0.,220.,121.,.15,.065,friction,false,stub).z;
    float down=max(0.,-bodyAcceleration().y);
    float3 dv=0,dp=0,domega=0;
    uint2 previous=fresh?uint2(0,0):cache[header].xy;
    uint page=0,used=0;
    uint4 stats=0;
    float support=0,contacts=0,stopY=-1.,bearing=0.;
    bool grounded=false;
    // A touching co-falling column has no foundation. An oblique
    // contact undergoing compression can also transmit a transient load.
    // Unsplit control uses the same local contact response.
    bool atTool=inner || (phase==0u && last.w>0 && scoopRegion(a.xyz));
    bool quiet=(!atTool || last.w==0) && abs(s.y)<.16 && dot(s.xz,s.xz)<.0016;
    // The previous completed solve supplies local context. Store one
    // pressure proxy per owner, not a future contact label.
    uint neighbours=0;
    float pressure=0.;
    float extent=(r+.001533)*(atTool?1.15:1.);
    int3 lo=cell(p-extent),hi=cell(p+extent);
    [loop]for(int y=lo.y;y<=hi.y;y++)
    [loop]for(int z=lo.z;z<=hi.z;z++){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;x++){
            uint next=grid[start+x-lo.x];
            [loop]while(next){
                uint j=next-1u; next=link[j];
                if(j==id)continue;
                float4 b=pred[j];
                float rr=r+b.w;
                float3 delta=p-b.xyz;
                float d2=dot(delta,delta);
                // Unilateral vertical bound inside the static friction cone.
                // The 2 um tolerance includes exactly touching, equal-velocity
                // neighbours. Predict the support height only from drift that
                // a grounded lower contact can cancel.
                if(quiet && delta.y>0 && d2<(rr+.000002)*(rr+.000002) &&
                   dot(delta.xz,delta.xz)<=staticMu*staticMu*delta.y*delta.y){
                    float4 lower=speed[j];
                    float lowerDt=lower.w<0?DT:nominal;
                    bool floorContact=b.y<=b.w+.000002;
                    bool anchored=floorContact || age(lower.w)>=Rest ||
                        cache[EX5_SPIN(count,readBank(lower.w<0))+j].w!=0u;
                    if(anchored && dot(lower.xyz,lower.xyz)<.0016){
                        float sy=floorContact?b.w:b.y+min(down*lowerDt*lowerDt,max(0.,-lower.y*lowerDt));
                        stopY=max(stopY,sy+sqrt(max(0.,rr*rr-dot(delta.xz,delta.xz))));
                    }
                }
                if(atTool && d2<1.3225*rr*rr)neighbours++;
                if(d2>=rr*rr){
                    if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 && dot(v,delta)>.000045 && age(speed[j].w)>=Rest)
                        InterlockedOr(wake[j],1);
                    continue;
                }
                float d=sqrt(max(d2,1e-16));
                float3 n=d2>1e-16?delta/d:float3(0,id>j?1:-1,0);
                float depth=rr-d;
                pressure+=depth/rr;
                float4 other=speed[j];
                bool peerInner=other.w<0, fixedPeer=age(other.w)>=Rest;
                if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018){
                    support+=n.y;
                    if(fixedPeer || b.y<=b.w+.000002 ||
                       cache[EX5_SPIN(count,readBank(peerInner))+j].w!=0u ||
                       dot(v-other.xyz,n)<-.002)bearing+=n.y;
                }
                if(fixedPeer && (depth>(atTool?.00010:.000155) || (n.y<-.35 && dot(v,n)>.04) ||
                   (dot(v,v)>.0225 && depth>.00006)))InterlockedOr(wake[j],1);
                // Cross-region pairs are visited once at the synchronized
                // endpoint. Both directions use the same nominal interval.
                float span=inner && peerInner?dt:nominal;
                float mb=materialShape(b.w);
                float w=fixedPeer?1.:mb/(m+mb);
                float mred=massScale()*m*mb/(m+mb);
                float3 otherSpin=fixedPeer?float3(0,0,0):spinOf(j,readBank(peerInner));
                ContactFeatures f=features(delta,v-other.xyz,r*omega+b.w*otherSpin,rr,span,id,j);
                uint adr=0;
                // A link that crosses the guard boundary can be absent on
                // the inner owner's previous half step. Reset both directions.
                [branch]if(previous.y && inner==peerInner)adr=lookup(id,src,j+1u,previous);

                bool reuse=adr!=0;
                float2 memory=0;
                [branch]if(reuse){
                    uint4 record=cache[adr];
                    reuse=dot(unpackNormal(record.z),n)>-.9999;
                    if(reuse)memory=unpack2(record.y);
                }
                // Direct relative velocity impulses. Grain mass division and
                // the torque arm convert them to each owner's velocity change.
                float3 response=pairImpulse(span,r,b.w,mred,f.startDepth,f.closing,f.slip,
                    220.,121.,.15,.065,friction,reuse,memory);
                float peer=(fixedPeer || !(compact || micro))?1.:asfloat(cache[EX5_HEADER(j)].w);
                float gain=min(1.,f.score*min(pool,peer));
                // The split position projection already spends overlap energy.
                // Avoid converting that same compression to a launch velocity.
                float excess=min(.40,max(0.,f.startDepth-.055*rr)/span);
                float workBound=max(0.,f.closing+sqrt(f.closing*f.closing+excess*excess));
                float push=gain*min(response.x,workBound);
                float cap=response.z*push;
                float drag=min(cap,gain*response.y);
                float3 shear=-f.tangent*(drag/max(f.slip,1.e-10));
                bool slide=cap>0 && drag>=.999*cap;
                domega-=spinScale()*f.arm*w*cross(n,shear)/r;
                uint at=saveSlot(id,dst,used,page);
                if(at){
                    cache[at]=packContact(j+1u,n,memory);
                    used++;
                }
                stats+=uint4(1,reuse?1:0,slide?1:0,at?0:1);
                dp+=w*n*depth;
                dv+=w*(n*push+shear);
                contacts++;
            }
        }
    }
    cache[EX6_SURFACE(count,id)].zw=uint2(neighbours,asuint(pressure));
    cache[header].xy=uint2(page,used);
    if(stats.x){
        InterlockedAdd(cache[0].x,stats.x);
        if(stats.y)InterlockedAdd(cache[0].y,stats.y);
        if(stats.z)InterlockedAdd(cache[0].z,stats.z);
        if(stats.w)InterlockedAdd(cache[0].w,stats.w);
    }
    float relax=min(1.,2.45/max(1.,contacts));
    float3 correction=limitLength(dp*(atTool?min(1.,4./max(1.,contacts)):relax),.00065);
    p+=correction;
    // Position projection is not added to the learned velocities.
    v+=dv;
    omega+=domega;
    if(stopY>0 && p.y<=stopY+.000002){
        // One positional constraint absorbs both free drift and pressure.
        // Never add a second gravity compensation or a positive launch speed.
        p.y=max(p.y,min(stopY,pos[id].y+.00036));
        v.y=max(0.,v.y);
        grounded=true;
        support=max(support,1.);
    }else if(support>.785 && s.y<0 && bearing>.15){
        // Several inclined contacts can support a load even when no
        // single normal is in the static friction cone. Compensate only
        // uncorrected gravity drift if anchored or meeting resistance.
        p.y+=clamp(min(pos[id].y-p.y,-s.y*dt),0.,down*dt*dt);
        v.y=max(0.,v.y);
        grounded=true;
    }
    if((inner || phase==0u) && contacts>0){
        float3 ignored=0;applyScoop(p,ignored,r,pos[id].xyz,false);
    }
    float2 lateral=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float radius=.032-r;
    uint row=EX7_WALL(count,id);
    uint4 prev=fresh?uint4(0,0,0,0):cache[row],hist=0;
    if(dot(lateral,lateral)>radius*radius){
        float2 side=normalize(lateral);
        float depth=length(lateral)-radius;
        p.xz-=side*depth;
        hist.xy=fixedWall(float3(-side.x,0,-side.y),depth,dt,r,.38,contacts,pressure,prev.xy,v,omega);
    }
    if(p.y<r){
        hist.zw=fixedWall(float3(0,1,0),r-p.y,dt,r,.53,contacts,pressure,prev.zw,v,omega);
        p.y=r;support=1;grounded=true;
    }
    cache[row]=hist;
    if(!grounded && contacts==0 && hist.x==0u && hist.z==0u &&
       cache[EX6_SURFACE(count,id)].x==0u){
        p=pos[id].xyz+flightDisplacement(vel[id].xyz,bodyAcceleration()*dt,dt);
    }
    // Retain the scene speed guard only in the dense/contact regime.
    if(contacts>0){
        // Dissipative rolling regularization and rest transition. Limit only
        // contact motion. Ballistic trajectories retain the fitted gravity.
        float decay=1.-staticMu*min(.07,dt*33.6);
        omega*=decay;
        v=limitLength(v*decay,.71);
    }
    if(grounded && !atTool && dot(v,v)<.0025){
        float settle=saturate(staticMu*.5);
        v.xz*=1.-settle;
        omega*=1.-settle;
    }
    float movement=dot(v,v)+.4*r*r*dot(omega,omega);
    float still=(p.y<.068 && movement<.0011 && support>.45)?s.w+(micro?0:1):0;
    if(still>=Rest){v=0;omega=0;}
    cache[EX5_SPIN(count,dst)+id]=uint4(asuint(omega),grounded?1u:0u);
    pos[id]=float4(p,r);vel[id]=float4(v,still);
}
