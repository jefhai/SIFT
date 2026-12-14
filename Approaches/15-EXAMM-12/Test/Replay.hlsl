// Test the actual compiled helper functions with one thread per 32-step recording.
#include "../Contacts.hlsl"
StructuredBuffer<float> streamSamples : register(t0);
[numthreads(64,1,1)]
void Replay(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    uint k=(id*32+tick)*49;
    uint peer=(uint)streamSamples[k+18];
    float strength=streamSamples[k+19];
    float4 result=0;
    float3 own=float3(streamSamples[k+10],streamSamples[k+3]*.1f,streamSamples[k+11]);
    if(strength>sendCut && length(own)<2.474243380e-02f && streamSamples[k+45]==0){
        float4 h=recall(id,peer);
        float3 v=float3(streamSamples[k+12],streamSamples[k+46],streamSamples[k+13]);
        float3 w=float3(streamSamples[k+14],streamSamples[k+8]*.25f,streamSamples[k+15]);
        float3 n=float3(streamSamples[k+47],streamSamples[k+1],streamSamples[k+48]);
        float3 y=transmit(own,v,w,n,streamSamples[k]*.333333333f,strength,streamSamples[k+7]/.15f,h);
        remember(id,peer,h);
        result=float4(y.xy,accepts(y,strength)?1.f:0.f,1.f);
    }
    motion[id*32+tick]=result;
}
