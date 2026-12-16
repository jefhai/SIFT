// A thread follows one contact for its entire history. Both endpoints see
// the same pre-update state, as in the two directed production invocations.
static float4 material;
#include "Friction.hlsl"

struct InputRow { float4 mu, geometry, drive; };
struct OutputRow { float4 result, memory; };
StructuredBuffer<InputRow> fixtures : register(t0);
RWStructuredBuffer<OutputRow> outputs : register(u0);

[numthreads(64,1,1)]
void TestContact(uint id:SV_DispatchThreadID){
    if(id>=330)return;
    // Two passes. Force the measured v and q each step, then run freely.
    [loop]for(uint passIndex=0;passIndex<2;passIndex++){
        float4 h=0,otherH=0;
        float v=0,q=0;
        [loop]for(uint t=0;t<48;t++){
            uint index=t*330+id;
            InputRow f=fixtures[index];
            material=f.mu;
            float r=f.geometry.x,other=f.geometry.y,gap=f.geometry.z;
            if(passIndex==0 || t==0){v=f.drive.y;q=f.drive.z;}
            else v+=f.drive.x;
            // Tangent points along x. q is the signed sum of both contact
            // surface speeds. Units are mm/sample for proposals, m/s for spin.
            float3 a=float3(v,-f.geometry.w,0)*2.5f;
            float3 wa=float3(0,0,-q);
            float3 b=0,wb=0;
            float3 before=a,spin=wa;
            float3 n=float3(0,1,0);
            applyFriction(a,wa,b,wb,n,r,other,gap,h);
            if(other>0)applyFriction(b,wb,before,spin,-n,other,r,gap,otherH);
            v=.4f*(a.x-b.x);
            q=-(wa.z+wb.z);
            OutputRow o;
            o.result=float4(v,q,other>0 ? length(h-otherH):0,abs(a.z-b.z)+abs(wa.x+wb.x));
            o.memory=h;
            outputs[passIndex*330*48+index]=o;
        }
    }
}
