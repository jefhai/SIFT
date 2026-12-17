// Contact observations and rotational coordinates. The four response
// coefficients come solely from the trained recurrent branch.
#include "Train/Native/FrictionNet.hlsl"
void applyFriction(inout float3 proposal,inout float3 omegaR,float3 peer,float3 peerSpin,
                   float3 n,float radius,float otherRadius,float gap,inout float4 state){
    // EXAMM-13 uses millimetres per sample. The contact model uses m/s.
    bool wall=otherRadius==0.f;
    float3 v=(proposal-peer)*.4f;
    float vn=dot(v,n);
    float3 q=cross(omegaR+peerSpin,n);
    float3 slip=v-vn*n-q;
    float a=length(slip),b=length(q);
    float inv=rcp(radius*radius*radius);
    float sum=inv;
    if(!wall)sum+=rcp(otherRadius*otherRadius*otherRadius);
    float share=inv/sum;
    float4 x0=float4(2.f*material.xy-1.f,wall?(material.z-.8f)*2.f:0.f,material.w*12.f);
    // Clip contact observations to the range of the teacher fixtures.
    float4 x1=float4(wall?1.f:0.f,clamp(-gap*sum*100.f,0.f,.90f),clamp(-vn*5.f,0.f,1.1f),a/(.025f+a));
    float2 x2=float2(b/(.025f+b),dot(slip,q)/((.025f+a)*(.025f+b)));
    float4 k=frictionNet(x0,x1,x2,state);
    proposal-=2.5f*share*(k.x*slip+k.y*q);
    omegaR+=share*cross(n,k.z*slip-k.w*q);
}
