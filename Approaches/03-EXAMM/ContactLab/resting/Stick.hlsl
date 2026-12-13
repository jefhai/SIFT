// The same bank of eight held-out histories provides all feature values.
// A cyclic offset changes dispatch order while preserving pair identity.
cbuffer Step : register(b0) { uint count,frameNo,pad1,pad2; };
StructuredBuffer<float> features:register(t0);
RWStructuredBuffer<float> history:register(u0);
RWStructuredBuffer<float2> outputForce:register(u1);
RWStructuredBuffer<float2> replay:register(u2);
float sig(float a){return 1/(1+exp(-a));}
[numthreads(128,1,1)]
void Evaluate(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    uint slot=(id+frameNo*257)%count;
    uint sampleId=frameNo*8+(slot%8);
    float x[11];
    [unroll]for(int k=0;k<11;k++)x[k]=features[sampleId*11+k];
    /*NETWORK*/
    float stiffness=205.0+180.0*force.x;
    float damping=0.5*x[8]*sqrt(stiffness*x[2]*0.000013);
    force.x=max(0.0,(stiffness*x[3]*0.000020+damping*x[4])/0.032);
    uint address=/*SLOT*/*count+slot;
    float xi=frameNo?history[address]:0;
    float kt=x[7]*300.0,vt=x[5],mass=x[2]*0.000013;
    float ct=0.5*x[9]*sqrt(kt*mass);
    float limit=0.032*force.x*x[10];
    xi+=0.000002*vt;
    float elastic=-kt*xi,d=-ct*vt;
    float band=0.5*abs(d);
    float drag=clamp(0.032*force.y-elastic,d-band,d+band);
    float trial=elastic+drag;
    float shear=clamp(trial,-limit,limit);
    history[address]=limit<=0?0:(trial!=shear?(drag-shear)/kt:xi);
    force.y=shear/0.032;
    outputForce[slot]=force;
    if(slot<8)replay[sampleId]=force;
}
