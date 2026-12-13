// Frozen stick-7919 replay kernel, 6 floats per contact.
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
    float prev3=frameNo?history[0*count+slot]:0;
float prev4=frameNo?history[1*count+slot]:0;
float prev5=frameNo?history[2*count+slot]:0;
float prev11=frameNo?history[3*count+slot]:0;
float prev12=frameNo?history[4*count+slot]:0;
float n0=tanh(x[0]+(5.66322635272e-01));
float n1=tanh(x[1]+(2.09456920419e+00));
float n2=tanh(x[2]+(-2.09336458278e+00));
float n3=tanh(x[3]+(2.52705649474e+00));
float n4=tanh(x[4]+(-2.07164382196e+00));
float n5=tanh(x[5]+(2.10781892916e+00));
float n6=tanh(x[6]+(-8.60146387219e-01));
float n7=tanh(x[7]+(6.12324497168e-02));
float n8=tanh(x[8]+(-9.68325083401e-01));
float n9=tanh(x[9]+(1.17143369140e+00));
float n10=tanh(x[10]+(-2.73363769984e+00));
float n11; {float v=0.0+(frameNo?n8:0)*(8.28315531120e-01)+(frameNo?n7:0)*(-1.67107066661e+00)+(frameNo?n10:0)*(-6.57601837609e-02)+prev3*(-1.85385559442e+00)+n3*(-1.13411635561e+00)+n8*(-7.32122992446e-03)+n9*(4.57759408379e-01)+n10*(-4.69593486442e-01);
const float w0=(4.75476128815e-02);const float w1=(-4.79229905439e-01);const float w2=(-1.28811913707e-01);const float w3=(9.00689463959e-01);const float w4=(2.89679118671e-02);const float w5=(-2.69812044151e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=sig(v+w4),q=h*w3;n11=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n12; {float v=0.0+(frameNo?n10:0)*(-2.19611697444e-01)+n0*(-7.24421491687e-01)+n6*(9.43287125089e-01)+n7*(-1.28555526169e+00)+n8*(-1.08223054767e+00)+n9*(1.82241638203e+00);
const float w0=(4.91971457400e-01);const float w1=(3.04845896544e+00);const float w2=(-2.13948226009e+00);const float w3=(-8.60571403735e-01);const float w4=(1.05623471274e+00);const float w5=(1.26894800224e+00);const float w6=(4.10094247953e-01);const float w7=(-8.20648573610e-01);const float w8=(-2.30309456928e+00);float h=prev12;float z=sig(w2+h*w1+v*w0),r=sig(w5+v*w3+h*w4);n12=h*z+(1-z)*tanh(w8+v*w6+w7*r*h);}
float n13; {float v=0.0+prev5*(-4.39523586618e-01)+prev3*(-2.07934980901e-01)+prev4*(-5.47005959516e-01)+n0*(4.05893143522e-02)+n1*(1.56278200697e-01)+n2*(-2.15881025511e-01)+n3*(-5.12849519163e-03)+n4*(4.02702864290e-01)+n5*(2.20438674454e-01)+n6*(1.79445468753e+00)+n7*(9.74244324280e-02)+n8*(8.16038547753e-02)+n9*(1.53572834412e-01)+n10*(-2.80916633309e-01)+n11*(-7.57883779087e-01)+n12*(6.60643851906e-01);
const float w0=(-1.46132346750e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
float n14; {float v=0.0+(frameNo?n8:0)*(3.95412592993e-02)+prev5*(-6.10434951036e-01)+prev11*(-3.12397521281e-01)+n0*(-8.97588267465e-02)+n1*(-6.00711454668e-01)+n2*(9.26435776302e-02)+n3*(-2.56279618757e-01)+n4*(4.72958808950e-02)+n5*(-7.30426325529e-01)+n6*(6.52139088649e-02)+n7*(-3.96302292472e-02)+n8*(-1.13612069844e-01)+n9*(5.86486757116e-03)+n10*(-6.10261516224e-01)+n11*(-1.34683408440e+00)+n12*(-7.79131779532e-01);
const float w0=(-1.68512948969e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
history[0*count+slot]=n3;
history[1*count+slot]=n4;
history[2*count+slot]=n5;
history[3*count+slot]=n11;
history[4*count+slot]=n12;
float2 force=float2(n13,n14);
    float stiffness=205.0+180.0*force.x;
    float damping=0.5*x[8]*sqrt(stiffness*x[2]*0.000013);
    force.x=max(0.0,(stiffness*x[3]*0.000020+damping*x[4])/0.032);
    uint address=5*count+slot;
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
