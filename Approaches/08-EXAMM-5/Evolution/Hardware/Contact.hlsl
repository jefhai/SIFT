// The caller prepends the selected archived HLSL function and preprocessor flags.
cbuffer Step : register(b0){uint count,frameNo,pad0,pad1;};
struct Observation {
    float dt,ra,rb,m,depth,u,slip,kn,kt,zn,zt,mu,xi1,xi2,reuse,pad;
};
StructuredBuffer<Observation> samples : register(t0);
#if PACK
RWStructuredBuffer<uint> history : register(u0);
#else
RWStructuredBuffer<float2> history : register(u0);
#endif
RWStructuredBuffer<float4> result : register(u1);
RWStructuredBuffer<float4> replay : register(u2);
[numthreads(128,1,1)]
void Evaluate(uint id:SV_DispatchThreadID){
    uint slot=(id+257u*frameNo)%count;
    uint at=frameNo*64u+(slot%64u);
    Observation x=samples[at];
    float2 factor=1.;
#if LEARN
    float2 state=0;
    bool reuse=x.reuse>0;
#if PACK
    uint bits=history[slot];
    if(reuse)state=float2(f16tof32(bits&65535u),f16tof32(bits>>16u));
#else
    if(reuse)state=history[slot];
#endif
    factor=evolvedImpulse(x.dt,x.ra,x.rb,x.m,x.depth,x.u,x.slip,x.kn,x.kt,x.zn,x.zt,x.mu,reuse,state);
#if PACK
    history[slot]=f32tof16(state.x)|(f32tof16(state.y)<<16u);
#else
    history[slot]=state;
#endif
#endif
    float2 impulses=0.;
#if BOUNDED
    float mt=x.m/3.5;
    float drag=x.kt*x.dt+2.*x.zt*sqrt(x.kt*x.m);
    float2 trial=(x.kt*float2(x.xi1,x.xi2)+float2(drag*x.slip,0.))*(-mt*x.dt/(mt+x.dt*drag));
    float normal=x.m*max(0.,1.25*x.u+min(.08,.20*x.depth/x.dt))*factor.x;
    float cap=x.m*max(0.,x.u+sqrt(x.u*x.u+x.kn/x.m*x.depth*x.depth));
    impulses.x=min(cap,normal);
    impulses.y=min(x.mu*impulses.x,length(trial)*factor.y);
#endif
    float4 v=float4(factor,impulses);
    result[slot]=v;
    if(slot<64)replay[at]=v;
}
