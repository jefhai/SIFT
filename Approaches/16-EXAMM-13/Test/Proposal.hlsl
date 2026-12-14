// The runner places exact copies of the candidate includes next to this file.
// One thread replays a full 64-step recorded history. The supported route is forced.
#include "Features.h"
#include "Bed.hlsl"
#include "Motion.hlsl"
StructuredBuffer<float> observed : register(t0);
RWStructuredBuffer<float4> result : register(u0);
[numthreads(64,1,1)]
void CheckProposal(uint id:SV_DispatchThreadID){
    uint lengthInFloats,stride;
    observed.GetDimensions(lengthInFloats,stride);
    uint count=lengthInFloats/(64*44);
    if(id>=count)return;
    float4 h=0;
    [loop]for(uint stepIndex=0;stepIndex<64;stepIndex++){
        uint row=stepIndex*count+id;
        uint offset=row*44;
        Features f;
        [unroll]for(uint k=0;k<20;k++)f.x[k]=observed[offset+k];
        [unroll]for(uint i=0;i<8;i++){
            uint j=offset+20+3*i;
            f.b[i]=float3(observed[j],observed[j+1],observed[j+2]);
        }
        bool decode=activeReceiver(length(f.b[0]),length(f.b[1]),length(f.b[6]));
        float3 raw=0;
        float3 v=0;
        if(decode){
            raw=network(f,h,1.f);
            v=transportHead(raw,f);
        }else h=0;
        result[3*row]=float4(raw,decode?1.f:0.f);
        result[3*row+1]=float4(v,any(raw!=0.f)?1.f:0.f);
        result[3*row+2]=h;
    }
}
