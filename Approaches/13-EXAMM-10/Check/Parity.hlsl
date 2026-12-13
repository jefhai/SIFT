// One complete ordered validation window per software compute lane.
#include "../Features.h"
#if defined(DEM)
#include "../Train/DEM/Motion.hlsl"
#include "../Train/DEM/Edge.hlsl"
#include "../Train/DEM/Gate.hlsl"
#include "../Train/DEM/Bed.hlsl"
#elif defined(MPM)
#include "../Train/MPM/Motion.hlsl"
#include "../Train/MPM/Edge.hlsl"
#include "../Train/MPM/Gate.hlsl"
#include "../Train/MPM/Bed.hlsl"
#elif defined(Hybrid)
#include "../Train/Hybrid/Motion.hlsl"
#include "../Train/Hybrid/Edge.hlsl"
#include "../Train/Hybrid/Gate.hlsl"
#include "../Train/Hybrid/Bed.hlsl"
#endif
#define pairMessage sandPair
#define surfaceMessage sandSurface
#define attenuation sandBand
#if defined(DEM)
#include "../Train/DEM/SandEdge.hlsl"
#elif defined(MPM)
#include "../Train/MPM/SandEdge.hlsl"
#elif defined(Hybrid)
#include "../Train/Hybrid/SandEdge.hlsl"
#endif
#undef attenuation
#undef surfaceMessage
#undef pairMessage
StructuredBuffer<float> rows : register(t0);
RWStructuredBuffer<float4> outputs : register(u0);
[numthreads(64,1,1)]
void Replay(uint id : SV_DispatchThreadID){
    uint elements, stride;
    rows.GetDimensions(elements,stride);
    if(id>=elements/(56*32))return;
    float4 h=0,bedMemory=0;
    [loop] for(uint t=0;t<32;t++){
        uint k=id*32+t,offset=k*56;
        Features f;
        [unroll] for(uint j=0;j<20;j++)f.x[j]=rows[offset+j];
        [unroll] for(uint q=0;q<8;q++){
            uint a=offset+20+3*q;
            f.b[q]=float3(rows[a],rows[a+1],rows[a+2]);
        }
        float3 delta=network(f,h,rcp(rows[offset+48]));
        bool active=activeNode(length(f.b[0]),length(f.b[1]),2.f*f.x[13],length(f.b[6]));
        outputs[8*k]=float4(delta,active?2.f:1.f);
        outputs[8*k+1]=h;
        // Independent dimensionless distance probes, including the ReLU knees.
        float pair=rows[offset+44],wall=rows[offset+45];
        outputs[8*k+2]=float4(pairMessage(pair),surfaceMessage(wall),attenuation,
                               rcp(1.f+attenuation*(8.f*pair)));
        pair=rows[offset+46]; wall=rows[offset+47];
        outputs[8*k+3]=float4(sandPair(pair),sandSurface(wall),sandBand,
                               rcp(1.f+sandBand*(8.f*pair)));
        // Unit tests use independent gate inputs around each cutoff, then
        // signed vectors with known size for the limiting function.
        float u=rows[offset+50],n=rows[offset+51],w=rows[offset+52];
        float3 probe=float3(rows[offset+53],rows[offset+54],rows[offset+55]);
        outputs[8*k+5]=float4(bedHead(probe),
            (activeBed(u,n,w)?1.f:0.f)+(activeReceiver(u,n,w)?2.f:0.f));
        float3 move=0;
        outputs[8*k+4]=0;
        if(rows[offset+48]==1.f){
            // DEM windows only. Run each unit and the complete gated proposal.
            bool broad=activeBed(length(f.b[0]),rows[offset+49],length(f.b[6]));
            bool local=activeReceiver(length(f.b[0]),length(f.b[1]),length(f.b[6]));
            outputs[8*k+4]=float4(bedHead(delta),(broad?1.f:0.f)+(local?2.f:0.f));
            if(broad && local)move=bedHead(network(f,bedMemory,1.f));
            else bedMemory=0;
        }
        outputs[8*k+6]=float4(move,1.f);
        outputs[8*k+7]=bedMemory;
    }
}
