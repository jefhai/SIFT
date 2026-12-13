// Replay the deployed neural function on precomputed observations. Each
// thread owns one independent eight-step sequence, with full float history.
#include "../Features.h"
#include "../Motion.hlsl"
StructuredBuffer<float> rows : register(t0);
RWStructuredBuffer<float4> outputs : register(u0);
[numthreads(64,1,1)]
void Replay(uint id : SV_DispatchThreadID){
    uint elements, stride;
    rows.GetDimensions(elements,stride);
    if(id>=elements/(44*8))return;
    float4 h=0;
    [loop] for(uint t=0;t<8;t++){
        uint k=id*8+t,offset=k*44;
        Features f;
        [unroll] for(uint j=0;j<20;j++)f.x[j]=rows[offset+j];
        [unroll] for(uint q=0;q<8;q++){
            uint a=offset+20+3*q;
            f.b[q]=float3(rows[a],rows[a+1],rows[a+2]);
        }
        float3 delta=network(f,h);
        outputs[2*k]=float4(delta,1);
        outputs[2*k+1]=h;
    }
}
