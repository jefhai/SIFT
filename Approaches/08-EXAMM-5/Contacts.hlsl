// Same b0 and u0..u6 as Grain. The phase selector occupies settling.
// phase 0 is a normal step. Local phases 1,2,3 precede a final global phase 4.
// The immutable first-phase membership covers the scoop and a guard region.
#define Predict PriorPredict
#define Solve PriorSolve
#include "../03-EXAMM/Contacts.hlsl"
#undef Predict
#undef Solve
#include "Storage.h"
#include "Evolution/Winners/Small/Genome.hlsl"
#include "../04-EXAMM-2/Dense3D/Rotation.hlsl"
RWStructuredBuffer<uint4> cache : register(u7);
#define nominal (1./480.)
#define phase (settling&7u)
#define analytic ((settling&8u)!=0u)
#define micro (phase>=1u && phase<=3u)
uint writeBank(){return phase==1u || phase==3u ? 2u:uint(front.w);}
uint readBank(bool inner){
    if(phase==2u || (phase==4u && inner))return 2u;
    return phase==3u ? uint(front.w):1u-uint(front.w);
}
uint subId(uint i){return cache[EX5_LIST(count)+i].x;}
#define compact ((settling&16u)!=0u)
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
        v.y-=gravity*dt;
        float3 was=a.xyz;
        a.xyz+=v.xyz*dt;
        // Apply the moving solid *before* looking up grain neighbours.
        // Re-project only geometry after the Jacobi displacement.
        if(inner || phase==0u)applyScoop(a.xyz,v.xyz,a.w,was,true);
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

// 21-bit permanent neighbour ID. Octahedral normal has 12 bits per
// component. Store the spring in millimetres to preserve small stretches.
uint half2bits(float2 a){return f32tof16(a.x)|(f32tof16(a.y)<<16u);}
float2 unpack2(uint a){return float2(f16tof32(a&65535u),f16tof32(a>>16u));}
uint4 packContact(uint key,float3 n,float3 xi,float2 state){
    uint oct=packNormal(n);
    uint norm=((oct>>4)&4095u)|((oct>>8)&0xfff000u);
    return uint4(key|((norm&255u)<<21u),half2bits(state),half2bits(xi.xy*1000.),
                 f32tof16(xi.z*1000.)|((norm>>8u)<<16u));
}
float3 readNormal(uint4 a){
    uint q=(a.x>>21u)|((a.w>>16u)<<8u);
    return unpackNormal(((q&4095u)<<4u)|((q&0xfff000u)<<8u)|0x00080008u);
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
    float r=a.w,m=r*r*r;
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
    float extent=r+.001533;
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
                   dot(delta.xz,delta.xz)<=friction*friction*delta.y*delta.y){
                    float4 lower=speed[j];
                    float lowerDt=lower.w<0?DT:nominal;
                    bool floorContact=b.y<=b.w+.000002;
                    bool anchored=floorContact || age(lower.w)>=Rest ||
                        cache[EX5_SPIN(count,readBank(lower.w<0))+j].w!=0u;
                    if(anchored && dot(lower.xyz,lower.xyz)<.0016){
                        float sy=floorContact?b.w:b.y+min(gravity*lowerDt*lowerDt,max(0.,-lower.y*lowerDt));
                        stopY=max(stopY,sy+sqrt(max(0.,rr*rr-dot(delta.xz,delta.xz))));
                    }
                }
                if(d2>=rr*rr){
                    if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 && dot(v,delta)>.000045 && age(speed[j].w)>=Rest)
                        InterlockedOr(wake[j],1);
                    continue;
                }
                float d=sqrt(max(d2,1e-16));
                float3 n=d2>1e-16?delta/d:float3(0,id>j?1:-1,0);
                float depth=rr-d;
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
                float mb=b.w*b.w*b.w;
                float w=fixedPeer?1.:mb/(m+mb);
                float mred=6702.0643*m*mb/(m+mb);
                float3 otherSpin=fixedPeer?float3(0,0,0):spinOf(j,readBank(peerInner));
                float3 rel=v-other.xyz;
                float closing=-dot(rel,n);
                float armScale=min(1.,d/rr);
                float3 vt=rel+closing*n-cross(armScale*(r*omega+b.w*otherSpin),n);
                float slip=length(vt);
                uint adr=0;
                // A link that crosses the guard boundary can be absent on
                // the inner owner's previous half step. Reset both directions.
                [branch]if(previous.y && inner==peerInner)adr=lookup(id,src,j+1u,previous);
                float2 hidden=0;
                float3 xi=0;
                bool reuse=adr!=0;
                [branch]if(reuse){
                    uint4 record=cache[adr];
                    float3 old=readNormal(record);
                    reuse=dot(old,n)>-.9999;
                    if(reuse){
                        hidden=unpack2(record.y);
                        xi=float3(unpack2(record.z),f16tof32(record.w&65535u))*.001;
                        xi=transport(xi,old,n,.5*span*dot(omega+otherSpin,n));
                    }
                }
                const float kn=220.,kt=121.,zn=.15,zt=.065;
                // Reconstruct start-of-interval closure from the drift.
                // Near a moving solid this is an approximation after projection.
                float startDepth=max(0.,rr-length(delta-rel*span));
                float2 factor=1.;
                [branch]if(!analytic)
                    factor=evolvedImpulse(span,id<j?r:b.w,id<j?b.w:r,mred,startDepth,
                                          closing,slip,kn,kt,zn,zt,friction,reuse,hidden);
                // In a pack, repeatedly multiplying the entire closing speed by a
                // learned rebound can excite the whole contact network. Keep
                // cancellation analytical and scale the smaller rebound only.
                float push=max(0.,closing+factor.x*(.085*max(0.,closing)+min(.060,.14*startDepth/span)));
                float available=max(0.,closing+sqrt(closing*closing+kn*startDepth*startDepth/mred));
                push=min(push,available);
                float gain=1.+2.5*armScale*armScale;
                float mt=mred/gain;
                float ct=2.*zt*sqrt(kt*mred);
                float drag=ct+kt*span;
                float3 trial=-span*(kt*xi+drag*vt)/(mt+span*drag)*factor.y;
                float cap=friction*push*gain;
                float3 shear=limitLength(trial,cap);
                bool slide=dot(trial,trial)>cap*cap;
                // A tangential impulse may spend stored elastic energy only.
                float budget=dot(vt,vt)+kt*dot(xi,xi)/mt;
                float3 after=limitLength(vt+shear,sqrt(max(budget,0.)));
                shear=after-vt;
                xi=slide?-(mt*shear/span+ct*after)/kt:xi+span*after;
                xi=limitLength(xi,friction*push*mred/(span*kt));
                shear/=gain;
                domega-=2.5*armScale*w*cross(n,shear)/r;
                float3 roll=omega-otherSpin;
                roll-=n*dot(roll,n);
                float ia=1./(m*r*r),ib=fixedPeer?0.:1./(mb*b.w*b.w);
                float reducedRadius=r*b.w/rr;
                domega-=limitLength(roll*(ia/(ia+ib)),.016*2.5*w*push*reducedRadius/(r*r));
                uint at=saveSlot(id,dst,used,page);
                if(at){
                    cache[at]=packContact(j+1u,n,xi,hidden);
                    used++;
                }
                stats+=uint4(1,reuse?1:0,slide?1:0,at?0:1);
                dp+=w*n*depth;
                // A steep unilateral penalty outside the training envelope
                // limits compaction. Never add it to an adequate rebound.
                float hard=min(.65,max(0.,startDepth-.09*rr)*(2.2/span));
                dv+=w*(n*min(available,max(push,hard))+shear);
                contacts++;
            }
        }
    }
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
    v+=dv*relax;
    omega+=domega*relax;
    // In the moving guard band the tool can close several contacts
    // simultaneously. Only supply the missing separating speed.
    if(atTool && contacts>2 && dot(correction,correction)>1.e-12){
        float3 n=normalize(correction);
        float rebound=min(.45,.80*length(correction)/dt);
        v+=n*max(0.,rebound-max(0.,dot(n,dv*relax)));
    }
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
        p.y+=remainingSupport(pos[id].y,p.y,s.y,dt);
        v.y=max(0.,v.y);
        v.xz*=atTool?.985:.77;
        grounded=true;
    }
    if((inner || phase==0u) && contacts>0){
        float3 ignored=0;applyScoop(p,ignored,r,pos[id].xyz,false);
    }
    float2 lateral=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float radius=.032-r;
    if(dot(lateral,lateral)>radius*radius){
        float2 wall=normalize(lateral);
        p.xz-=wall*(length(lateral)-radius);
        v.xz-=wall*max(0,dot(v.xz,wall))*1.04;
        v*=.95;
    }
    if(p.y<r){
        p.y=r;
        float3 floorN=float3(0,1,0);
        float3 drift=float3(v.x,0,v.z)-r*cross(omega,floorN);
        float3 impulse=-limitLength(drift/3.5,.53*abs(v.y));
        v+=impulse;omega-=2.5*cross(floorN,impulse)/r;
        v.y=max(0,-v.y*.025);support=1;grounded=true;
    }
    float fade=contacts>0?.968:.9997;
    if(dt<.0015)fade=sqrt(fade);
    if(dt<.0008)fade=sqrt(fade);
    v=limitLength(v*fade,contacts>0?.71:1.24);
    omega*=fade;
    float movement=dot(v,v)+.4*r*r*dot(omega,omega);
    float still=(p.y<.068 && movement<.0011 && support>.45)?s.w+(micro?0:1):0;
    if(still>=Rest){v=0;omega=0;}
    cache[EX5_SPIN(count,dst)+id]=uint4(asuint(omega),grounded?1u:0u);
    pos[id]=float4(p,r);vel[id]=float4(v,still);
}
