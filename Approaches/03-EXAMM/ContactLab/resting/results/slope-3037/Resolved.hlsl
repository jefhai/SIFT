// Frozen stick-3037 replay kernel, 4 floats per contact.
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
    float prev12=frameNo?history[0*count+slot]:0;
float prev13=frameNo?history[1*count+slot]:0;
float prev15=frameNo?history[2*count+slot]:0;
float n0=tanh(x[0]+(1.52249422099e+00));
float n1=tanh(x[1]+(1.92223361083e+00));
float n2=tanh(x[2]+(-1.24307790331e-01));
float n3=tanh(x[3]+(-3.44715520304e+00));
float n4=tanh(x[4]+(-3.57345231222e-01));
float n5=tanh(x[5]+(2.12215439289e+00));
float n6=tanh(x[6]+(-6.74101550283e-01));
float n7=tanh(x[7]+(1.21554006781e+00));
float n8=tanh(x[8]+(9.89355638054e-01));
float n9=tanh(x[9]+(1.78624818415e+00));
float n10=tanh(x[10]+(2.21688100447e+00));
float n11; {float v=0.0+n6*(1.12834479456e+00)+n8*(-3.63384278792e-01);
const float w0=(-3.47686349803e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n0*(6.53345841813e-02)+n4*(-1.72577076515e+00)+n6*(4.62807673080e-01)+n7*(1.04609721906e-01)+n9*(-1.16244478433e+00);
const float w0=(-9.15508259125e-01);const float w1=(-1.38227086598e-01);const float w2=(1.06297876953e+00);const float w3=(4.61869838273e-01);const float w4=(1.61090708007e+00);const float w5=(2.44440578261e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev12;float z=sig(w2+h*w1+v*w0);n12=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);}
float n13; {float v=0.0+(frameNo?n0:0)*(6.94218643966e-01)+prev12*(-1.10244488716e+00)+n0*(1.28521243203e+00)+n1*(3.20453070046e-01)+n4*(9.25421771913e-02)+n7*(-1.64910166239e-01)+n6*(5.54256304399e-02);
const float w0=(-4.19819674249e+00);const float w1=(-4.04876907016e+00);const float w2=(1.10485419038e+00);const float w3=(-7.08104547997e-01);const float w4=(-1.42195418311e+00);const float w5=(6.99131716932e-01);const float w6=(5.90201275542e-01);const float w7=(1.04303230199e+00);const float w8=(1.26156928760e+00);float h=prev13;float z=sig(w2+h*w1+v*w0),r=sig(w5+v*w3+h*w4);n13=h*z+(1-z)*tanh(w8+v*w6+w7*r*h);}
float n14; {float v=0.0+n2*(6.63116198935e-01)+n3*(1.49452098812e+00)+n5*(1.98699005581e-01)+n10*(4.70634078432e-01)+n0*(9.90020885232e-01)+n1*(-6.11856528852e-01)+n12*(4.80704055534e-01);
const float w0=(1.67843830770e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
float n15; {float v=0.0+(frameNo?n2:0)*(2.22992104654e-01)+n2*(-3.08853155477e-02)+n3*(-6.83274601569e-01)+n5*(-5.13571342775e-01)+n10*(4.15008366333e-01)+n9*(2.73002788827e-01)+n11*(3.77679103477e-01)+n12*(-7.37065543270e-01);
const float w0=(4.45712707563e-02);const float w1=(1.28790379316e+00);const float w2=(-2.08286722006e-01);const float w3=(-7.34944182760e-01);const float w4=(3.34236471838e-01);const float w5=(4.32971169307e-02);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev15;float z=sig(v+w4),q=h*w3;n15=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n16; {float v=0.0+n5*(-1.95592732420e+00)+n9*(1.89779037282e-01)+n11*(-3.14701305960e-02);
const float w0=(9.91177709058e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n16=tanh(v+w0);}
float n17; {float v=0.0+(frameNo?n6:0)*(6.55428572611e-01)+n0*(-2.83609559663e-01)+n1*(3.25057531767e-01)+n2*(1.17069591161e-01)+n3*(2.86486325759e-01)+n4*(3.78317950233e-03)+n5*(7.30810244144e-01)+n6*(1.18861399844e+00)+n7*(-1.91255561535e-01)+n8*(1.35242030500e-01)+n9*(-2.01183342006e-03)+n10*(1.16719565346e-01)+n13*(-2.37796316002e-01)+n14*(-1.77749160925e-01)+n15*(-1.72070570207e-01)+n16*(3.56416052935e-01);
const float w0=(-6.08281179047e-02);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n17=tanh(v+w0);}
float n18; {float v=0.0+(frameNo?n2:0)*(2.33973934350e-03)+(frameNo?n1:0)*(-1.05016447366e-02)+n0*(-1.13524210241e-01)+n1*(6.99819619220e-01)+n2*(-8.90465146091e-02)+n3*(-5.77298556116e-01)+n4*(6.04585544707e-03)+n5*(2.25416118863e-02)+n6*(-8.20610789894e-02)+n7*(-1.92761074469e-01)+n9*(-4.92140434481e-01)+n10*(-5.85775387128e-01)+n12*(3.54709859335e-01)+n13*(5.48727223822e-01)+n15*(1.39218766510e+00)+n16*(8.80382350260e-01);
const float w0=(-2.59973384310e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n18=tanh(v+w0);}
history[0*count+slot]=n12;
history[1*count+slot]=n13;
history[2*count+slot]=n15;
float2 force=float2(n17,n18);
    float stiffness=205.0+180.0*force.x;
    float damping=0.5*x[8]*sqrt(stiffness*x[2]*0.000013);
    force.x=max(0.0,(stiffness*x[3]*0.000020+damping*x[4])/0.032);
    uint address=3*count+slot;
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
