// Share broad phase, units, tray and scoop geometry with the frozen scene.
#define Predict OriginalPredict
#define Solve OriginalSolve
#include "../03-EXAMM/Contacts.hlsl"
#undef Solve
#undef Predict
#include "Genome.hlsl"
#include "Slots.h"
// cache[0] holds cumulative statistics, then partition counters, one header
// per directed owner, and two disjoint banks of four-contact blocks.
RWStructuredBuffer<uint4> cache : register(u7);
static const uint Pools=SIFT_PARTITIONS,Blocks=SIFT_BLOCKS_PER_PARTITION;
#ifdef SIFT_DENSE3D
#include "Dense3D/Spin.hlsl"
#endif
[numthreads(256,1,1)]
void Predict(uint id:SV_DispatchThreadID){
    if(id<Pools)cache[1+id]=0;
#ifdef SIFT_TRACE
    if(!id)cache[TRACE_BASE(count)].x+=1;
#endif
    if(id>=count)return;
    float4 p=pos[id];
    float4 v=vel[id];
    bool moving=last.w>0;
    if(wake[id]!=0 || settling) v.w=0;
    if(moving && all(abs(p.xyz-center.xyz)<.112)){
        float3 t=localSpace(p.xyz-center.xyz);
        if(abs(t.x)<.061 && abs(t.z)<.070 && t.y>-.008 && t.y<.047 &&
            (t.y<.005 || t.z<-.059 || abs(t.x)>.049)) v.w=0;
    }
    wake[id]=0;
    if(v.w<Rest){
        v.y-=gravity*DT;
        p.xyz+=v.xyz*DT;
    }
    pred[id]=p;
    speed[id]=v;
    uint earlier;
    InterlockedExchange(grid[indexOf(cell(p.xyz))],id+1,earlier);
    link[id]=earlier;
}

// Only this grain reads or writes its own list. A new bank is filled each
// tick, so holes, separation and changes to cell traversal order are safe.
// Allocate on demand, striped across counters to avoid a single hot atomic.
uint allocateBlock(uint id){
    uint pool=id&(Pools-1),block;
    InterlockedAdd(cache[1+pool].x,1,block);
    if(block>=Blocks)return 0;
    return 1+Pools+count+8*((uint(front.w)*Blocks+block)*Pools+pool);
}
uint findState(uint2 previous,uint key){
    uint page=previous.x;
    uint used=previous.y;
    uint result=0;
    // FXC drops early returns from the unrolled loop in some optimized
    // builds. Carry the address out explicitly and test reuse in Smoke.cpp.
    [loop]while(used!=0 && page!=0 && result==0){
        uint n=((used-1)&3)+1;
        [unroll]for(uint k=0;k<4;k++){
            if(k<n && cache[page+k].x==key)result=page+k;
        }
        used-=n;
        page=cache[page+4].w;
    }
    return result;
}

[numthreads(128,1,1)]
void Solve(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 s=speed[id];
#ifdef SIFT_TRACE
    uint sampleId=cache[1+Pools+id].z;
    uint traceRow=sampleId?traceIndex(sampleId):0;
    if(sampleId)cache[traceRow]=0;
#endif
#ifdef SIFT_DENSE3D
    // Frozen neighbour data must not retain a stale spin across bank flips.
    if(s.w>=Rest){writeOmega(id,0);return;}
    float3 omega=angularVelocity(id),domega=0;
    uint4 normalWords=0;
#else
    if(s.w>=Rest)return;
#endif
    float4 a=pred[id];
    float3 p=a.xyz; float r=a.w;
    float3 dp=0,dv=0;
    float3 v=s.xyz;
    // Each active grain is the only writer to its directed history slots.
    // IDs, never cell-list order, determine whether a state belongs to a pair.
    uint header=1+Pools+id;
    uint2 previous=vel[id].w>=Rest ? uint2(0,0):cache[header].xy;
    uint head=0,used=0;
    uint4 stats=0;
    float extent=r+.001533;
    int3 lo=cell(p-extent), hi=cell(p+extent);
    float m=r*r*r;
    float contacts=0;float support=0;float stability=0;
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;++x){
            uint next=grid[start+(x-lo.x)];
            [loop]while(next){
                uint j=next-1;
                next=link[j];
                float4 b=pred[j];
                float3 delta=p-b.xyz;
                float rr=r+b.w;
                float d2=dot(delta,delta);
                if(j==id)continue;
                // A receding support must wake its former load, too.
                if(d2>=rr*rr){
                    if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 && dot(v,delta)>.000045 && speed[j].w>=Rest)
                        InterlockedOr(wake[j],1);
                    continue;
                }
                float d=sqrt(max(d2,1.e-16));
                float3 n=d2>1e-16 ? delta/d : float3(0,id>j?1:-1,0);
                float depth=rr-d;
                float4 other=speed[j];
                if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018) {support+=n.y;stability=max(stability,n.y);} float mb=b.w*b.w*b.w;
                float w=mb/(m+mb);
                if(other.w>=Rest){
                    if(depth>.000155 || (n.y<-.35 && dot(v,n)>.039) || (dot(v,v)>.0225 && depth>.000060)) {InterlockedOr(wake[j],1);}
                    w=1;
                }
                float3 rel=v-other.xyz;
                float vn=dot(rel,n);
                float3 tangent=rel-vn*n;
#ifdef SIFT_DENSE3D
                // The two lever arms meet at a common point even at finite
                // overlap. For solid spheres I = 0.4 m r^2. A single shear
                // impulse changes both translation and rotation at the point.
                float3 omegaB=angularVelocity(j);
                float armScale=min(1.,d/rr);
                float arm=armScale*r;
                float gain=1.+2.5*armScale*armScale;
                tangent-=cross(armScale*(r*omega+b.w*omegaB),n);
#endif
                uint address=findState(previous,j+1);
                bool retained=address!=0;
                float3 hidden=0;
                float3 xi=0;
#ifdef SIFT_RESET_MEMORY
                // Match the same list search and writes, erase only the inputs.
                bool reuse=false;
#else
                bool reuse=retained;
#endif
#if defined(SIFT_DENSE3D) && !defined(SIFT_PROJECT_ONLY) && !defined(SIFT_RESET_MEMORY)
                // A near-reversal in one coarse step is ambiguous. Drop the
                // entire state instead of arbitrarily rotating stored strain.
                if(reuse && dot(unpackNormal(readNormal(address)),n)<=-.9999)reuse=false;
#endif
                if(reuse){
                    hidden=asfloat(cache[address].yzw);
                    xi=asfloat(cache[address+4].xyz);
#if defined(SIFT_DENSE3D) && !defined(SIFT_PROJECT_ONLY)
                    float3 oldN=unpackNormal(readNormal(address));
                    xi=transport(xi,oldN,n,.5*DT*dot(omega+omegaB,n));
#else
                    xi-=n*dot(n,xi);
#endif
                }
#ifdef SIFT_TRACE
                uint record=traceRow+1+4*stats.x;
                if(sampleId && stats.x<TRACE_NEIGHBOURS){
                    cache[record]=uint4((j+1)|(retained?0x80000000u:0)|(reuse?0x40000000u:0),asuint(hidden));
                    cache[record+1]=reuse?uint4(readNormal(address),cache[address+4].xyz):0;
                }
#endif
                // Evaluate in a canonical order on either side of the contact.
                float mred=6702.0643*(m*mb)/(m+mb);
                float slip=length(tangent);
                float features[11];
                features[0]=(id<j?r:b.w)/.0016;
                features[1]=(id<j?b.w:r)/.0016;
                features[2]=mred/.000013;
                features[3]=min(depth/.000020,2.2);
                features[4]=clamp(-vn,-1.,1.);
                features[5]=min(slip,1.);
                features[6]=220./300.;features[7]=121./300.;
                features[8]=.15/.25;features[9]=.065/.25;features[10]=friction;
                float2 raw=evaluate947(features,reuse,hidden);
                float k=205.+180.*raw.x;
                float cn=.30*sqrt(k*mred);
                // Backward Euler at the simulation step. The free predicted overlap
                // already includes this step's drift. Direct F*dt/m is unstable.
                float stiffness=DT*DT*k;
                float compliance=stiffness/(mred+stiffness);
                float response=max(0.,DT*(k*depth-cn*vn)/(mred+DT*cn+stiffness));
                float approach=max(0.,-vn);
                // Most geometric correction is positional. Limiting its
                // velocity component avoids re-launching buried grains on
                // every step as multiple contacts recover the same overlap.
                float recovery=min(.085,.18*(k/220.)*response);
                float push=1.035*approach+recovery;
                float hard=min(.65,max(0.,depth-.09*rr)*(2.2/DT));

                // Lift the scalar damping band into the plane of the contact.
                // Only the velocity-aligned damping uses the network output.
                // Spring displacement is stored as a world-space vector.
                const float kt=121.;
                float ct=.13*sqrt(kt*mred);
                float projected=dot(xi,tangent)/max(slip,1e-8);
                float requested=raw.y*.032+kt*(projected+.000002*slip);
                float damping=slip>1e-7?clamp(-requested/slip,.5*ct,1.5*ct):ct;
                float drag=damping+kt*DT;
#ifdef SIFT_DENSE3D
                // shear is a change in *surface* relative speed here.
                float mt=mred/gain;
                float3 trial=-DT*(kt*xi+drag*tangent)/(mt+DT*drag);
                float limit=friction*push*gain;
#else
                float3 trial=-DT*(kt*xi+drag*tangent)/(mred+DT*drag);
                float limit=friction*push;
#endif
                bool sliding=dot(trial,trial)>limit*limit;
                float3 shear=limitLength(trial,limit);
                float3 after=tangent+shear;
#ifdef SIFT_DENSE3D
                xi=sliding?-(mt*shear/DT+damping*after)/kt:xi+DT*after;
                shear/=gain;
                domega-=2.5*arm*w*cross(n,shear)/(r*r);
#else
                xi=sliding?-(mred*shear/DT+damping*after)/kt:xi+DT*after;
#endif
                if(push<=0)xi=0;
#ifdef SIFT_TRACE
                if(sampleId && stats.x<TRACE_NEIGHBOURS){
                    cache[record+2]=uint4(asuint(depth),asuint(hidden));
                    cache[record+3]=uint4(packNormal(n),asuint(xi));
                }
#endif
                // First spring row of each page links to the preceding page.
                uint lane=used&3,prior=head;
                uint dest=head;
                [branch]if(lane==0)dest=allocateBlock(id);
                if(dest){
                    head=dest;
                    cache[head+lane]=uint4(j+1,asuint(hidden));
                    cache[head+4+lane]=uint4(asuint(xi),lane==0?prior:0);
#ifdef SIFT_DENSE3D
                    uint encoded=packNormal(n);
                    if(lane==0)normalWords.x=encoded;
                    if(lane==1)normalWords.y=encoded;
                    if(lane==2)normalWords.z=encoded;
                    if(lane==3)normalWords.w=encoded;
                    if(lane==3)cache[normalAddress(head)]=normalWords;
#endif
                    used++;
                }
                stats+=uint4(1,retained?1:0,sliding?1:0,dest?0:1);
                dp+=w*n*depth*compliance;
                dv+=w*(n*(push+hard)+shear);
                contacts++;
            }
        }
    }
#ifdef SIFT_DENSE3D
    if((used&3)!=0)cache[normalAddress(head)]=normalWords;
    omega+=domega*min(.80,2.45/max(1.,contacts));
#endif
#ifdef SIFT_TRACE
    cache[header]=uint4(head,used,sampleId,0);
    if(sampleId)cache[traceRow]=uint4(stats.xy,vel[id].w>=Rest?1:0,stats.w);
#else
    cache[header]=uint4(head,used,0,0);
#endif
    if(stats.x){
        InterlockedAdd(cache[0].x,stats.x);
        InterlockedAdd(cache[0].y,stats.y);
        InterlockedAdd(cache[0].z,stats.z);
        InterlockedAdd(cache[0].w,stats.w);
    }
    float relax=min(.80,2.45/max(1.,contacts));
    p+=limitLength(dp*relax,.00065);
    v+=dv*relax;
    if(!settling && (support>.86 || stability>.785) && s.y<0){
        v.y=max(0.,v.y);
        p.y+=remainingSupport(pos[id].y,p.y,s.y,DT);
        v.xz*=.77;
    }
    if(!settling) applyScoop(p,v,r,pos[id].xyz,true);
    float2 offset=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float radius=.032-r;
    if(dot(offset,offset)>radius*radius){
        float2 n=normalize(offset);
        p.xz-=n*(length(offset)-radius);
        v.xz-=n*max(0,dot(v.xz,n))*1.04;
        v*=.95;
    }
    if(p.y<r){
        p.y=r;
#ifdef SIFT_DENSE3D
        float3 floorN=float3(0,1,0);
        float3 drift=float3(v.x,0,v.z)-r*cross(omega,floorN);
        float3 impulse=-limitLength(drift/3.5,.53*abs(v.y));
        v+=impulse;
        omega-=2.5*cross(floorN,impulse)/r;
#else
        v.xz*=max(0,1-.53*abs(v.y)/max(.0001,length(v.xz)));
#endif
        v.y=max(0,-v.y*.025);
    }
    if(settling==1) v=0;
    else if(settling==2) v*=.88;
    else {
        // Linear air loss and unresolved grain rolling resistance.
        v*=contacts>0?.968:.9997;
        v=limitLength(v,contacts>0 ? .71 : 1.24);
    }
#ifdef SIFT_DENSE3D
    omega*=contacts>0?.968:.9997;
    float movement=dot(v,v)+.4*r*r*dot(omega,omega);
    float still=(p.y<.068 && movement<.0011 && (support>.45 || p.y<=r)) ? s.w+1 : 0;
    writeOmega(id,still>=Rest?float3(0,0,0):omega);
#else
    float still=(p.y<.068 && dot(v,v)<.0011 && (support>.45 || p.y<=r)) ? s.w+1 : 0;
#endif
    if(still>=Rest) v=0;
    pos[id]=float4(p,r);
    vel[id]=float4(v,still);
}
