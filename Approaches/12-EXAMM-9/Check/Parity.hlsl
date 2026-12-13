// One complete ordered validation window per software compute lane.
#include "../Features.h"
#include "../Motion.hlsl"
#include "../Edge.hlsl"
StructuredBuffer<float> rows : register(t0);
RWStructuredBuffer<float4> outputs : register(u0);
[numthreads(64,1,1)]
void Replay(uint id : SV_DispatchThreadID){
    uint elements, stride;
    rows.GetDimensions(elements,stride);
    if(id>=elements/(46*32))return;
    float4 h=0;
    [loop] for(uint t=0;t<32;t++){
        uint k=id*32+t,offset=k*46;
        Features f;
        [unroll] for(uint j=0;j<20;j++)f.x[j]=rows[offset+j];
        [unroll] for(uint q=0;q<8;q++){
            uint a=offset+20+3*q;
            f.b[q]=float3(rows[a],rows[a+1],rows[a+2]);
        }
        float3 delta=network(f,h);
        outputs[3*k]=float4(delta,1);
        outputs[3*k+1]=h;
        // Independent dimensionless distance probes, including the ReLU knees.
        float pair=rows[offset+44],wall=rows[offset+45];
        outputs[3*k+2]=float4(pairMessage(pair),surfaceMessage(wall),attenuation,
                               rcp(1.f+attenuation*(8.f*pair)));
    }
}
