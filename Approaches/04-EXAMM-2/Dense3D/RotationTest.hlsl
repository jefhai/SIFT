// Test-only entry points. Compile each branch with the same optimized FXC
// settings as the scene. Neither branch is shipped as a simulation kernel.
cbuffer TestClock : register(b1) {uint tick,owners,lanes,pages;};
#ifdef TEST_ROTATION
#include "Dense3D/Rotation.hlsl"
StructuredBuffer<float4> commands : register(t0);
RWStructuredBuffer<float4> records : register(u0);
[numthreads(64,1,1)]
void Turn(uint id:SV_DispatchThreadID){
    if(id>=owners)return;
    uint start=uint(commands[id].x),end=start+uint(commands[id].y);
    float3 s=commands[start].xyz,stored=s;
    float3 a=commands[start+1].xyz;
    [loop]for(uint t=start+2;t<end;t++){
        float4 b=commands[t];
        s=transport(s,a,b.xyz,b.w);
        stored=transport(stored,unpackNormal(packNormal(a)),b.xyz,b.w);
        a=b.xyz;
    }
    // Expose the quantized dot product, but deliberately exercise transport
    // even for folds which the production solver discards.
    records[4*id]=float4(s,dot(unpackNormal(packNormal(commands[start+1].xyz)),a));
    records[4*id+1]=float4(unpackNormal(packNormal(a)),0);
    records[4*id+2]=float4(stored,0);
    [loop]for(uint j=end-1;j>start+1;j--){
        float3 b=commands[j-1].xyz;
        s=transport(s,a,b,-commands[j].w);
        a=b;
    }
    records[4*id+3]=float4(s,0);
}
#else
// Includes the actual cache UAV, findState and evaluate947. The only other
// bound UAV is the original position buffer, used here as a trace recorder.
#include "Contacts.hlsl"
struct Visit {uint key;float features[11];};
StructuredBuffer<Visit> visits : register(t0);
[numthreads(32,1,1)]
void Replay(uint owner:SV_DispatchThreadID){
    if(owner>=owners)return;
    uint2 previous=cache[1+owner].xy;
    uint head=0,used=0;
    [loop]for(uint slot=0;slot<lanes;slot++){
        uint index=(tick*owners+owner)*lanes+slot;
        Visit visit=visits[index];
        if(!visit.key)break;
        uint address=findState(previous,visit.key);
        float3 h=0;
        uint age=1;
        [branch]if(address){
            h=asfloat(cache[address].yzw);
            age=cache[address+4].x+1;
        }
        float2 response=evaluate947(visit.features,address!=0,h);
        pos[index]=float4(response,float(address),float(age));
        // Assign disjoint, non-contiguous pages deterministically. Only the
        // lookup and network are production code; allocation is synthetic.
        uint lane=slot&3,prior=head;
        if(lane==0)head=1+owners+8*((((tick&1)*pages+slot/4)*owners)+owner);
        cache[head+lane]=uint4(visit.key,asuint(h));
        cache[head+4+lane]=uint4(age,0,0,lane==0?prior:0);
        used++;
    }
    // Leave unused lanes dirty. No surviving neighbours implies an empty list.
    cache[1+owner]=uint4(head,used,0,0);
}
#endif
