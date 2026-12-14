#include "../../14-EXAMM-11/Train/Learned.hlsl"
#include "../../14-EXAMM-11/Train/Packing.hlsl"
#include "Release.hlsl"

RWStructuredBuffer<float4> points : register(u0);
[numthreads(32,1,1)]
void ReleaseCheck(uint id:SV_DispatchThreadID){
    float4 p=points[3*id], peer=points[3*id+1], h=points[3*id+2];
    float4 signal=airSignal(p.xyz-peer.xyz,p.w+peer.w,0.f,peer.xyz);
    float3 outputAir=airMotion(0.f,signal,h);
    points[3*id]=float4(outputAir,signal.w);
    points[3*id+2]=h;
}
