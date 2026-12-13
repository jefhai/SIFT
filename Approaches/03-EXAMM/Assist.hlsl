// End-of-step operations share the main solver's particle layout.
#include "Contacts.hlsl"
RWStructuredBuffer<uint> bins : register(u7);
groupshared uint counts[7];

// Transfer seven integer counts, not 29.6 MB of particle state, to the model.
[numthreads(256,1,1)]
void Observe(uint id:SV_DispatchThreadID, uint lane:SV_GroupIndex){
    if(lane<7) counts[lane]=0;
    GroupMemoryBarrierWithGroupSync();
    if(id<count){
        float4 a=pos[id];
        float3 t=localSpace(a.xyz-center.xyz);
        if(abs(t.x)<=.053 && abs(t.z)<=.064 && t.y>=0 && t.y<=.042){
            float mm=a.w*2000;
            uint k=uint(mm>1.19)+uint(mm>1.41)+uint(mm>1.68)+uint(mm>2.0)+uint(mm>2.36)+uint(mm>2.8);
            InterlockedAdd(counts[k],1);
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane<7){
        if(counts[lane]!=0)InterlockedAdd(bins[lane],counts[lane]);
    }
}

// Rebuild the neighbourhood at the actual, already projected positions.
// Preserve a halo wider than the maximum contact distance around the solve.
[numthreads(256,1,1)]
void Nearby(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 a=pos[id];
    pred[id]=a;
    if(any(abs(localSpace(a.xyz-center.xyz)-float3(0,.017,0))>float3(.070,.046,.081)))return;
    uint prior;
    InterlockedExchange(grid[indexOf(cell(a.xyz))],id+1,prior);
    link[id]=prior;
}

// A second position projection, without reapplying gravity or friction.
// Frozen volumes, velocities and particle identities are preserved.
[numthreads(128,1,1)]
void Refine(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 a=pred[id];
    if(vel[id].w>=Rest)return;
    float3 p=a.xyz;
    float3 local=localSpace(p-center.xyz);
    if(any(abs(local-float3(0,.017,0))>float3(.065,.041,.076)))return;
    float extent=a.w+.001533;
    int3 lo=cell(p-extent),hi=cell(p+extent);
    float mass=a.w*a.w*a.w;
    float3 delta=0;
    float contacts=0;
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;++x){
            uint ptr=grid[start+x-lo.x];
            [loop]while(ptr){
                uint j=ptr-1; ptr=link[j];
                float4 b=pred[j];
                float3 d=p-b.xyz;
                float l2=dot(d,d);
                float radii=a.w+b.w;
                if(j==id || l2>=radii*radii)continue;
                float other=b.w*b.w*b.w;
                float weight=vel[j].w>=Rest ? 1 : other/(mass+other);
                // Coincident centres need a deterministic, antisymmetric
                // separation parallel to the basket floor.
                float3 correction=l2<1e-16 ? (id<j?-radii:radii)*right.xyz :
                    d*(radii*rsqrt(max(1e-16,l2))-1);
                delta+=weight*correction;
                contacts++;
            }
        }
    }
    if(contacts==0)return;
    p+=limitLength(delta*min(.72,1.90/contacts),.00030);
    float3 ignored=0;
    applyScoop(p,ignored,a.w,0,false);
    float2 offset=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float limit=.032-a.w;
    if(dot(offset,offset)>limit*limit)p.xz-=normalize(offset)*(length(offset)-limit);
    p.y=max(p.y,a.w);
    pos[id]=float4(p,a.w);
}
