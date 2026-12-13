// EXAMM - 6. Exported wall response. Geometry inputs masked.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
x[3]=0.;x[6]=0.;x[8]=0.;
float prev10=frameNo?hidden.x:0;
float prev11=frameNo?hidden.y:0;
float n0=tanh(x[0]+(-1.84582861475e+00));
float n1=tanh(x[1]+(1.82592966017e-01));
float n2=tanh(x[2]+(-1.64251040897e+00));
float n3=tanh(x[3]+(-1.76283808740e+00));
float n4=tanh(x[4]+(4.18901116374e-01));
float n5=tanh(x[5]+(-5.80483505113e-01));
float n6=tanh(x[7]+(4.38677671584e+00));
float n7=tanh(x[8]+(-5.20876687208e-01));
float n8=tanh(x[9]+(1.70105417778e+00));
float n9=tanh(x[10]+(-2.40387233281e-01));
float n10; {float v=0.0+n0*(-9.95366253689e-01)+n3*(5.46597237436e-01)+n6*(7.64546919151e-01)+n9*(6.20943730746e-01);
const float w0=(1.33197574756e+00);const float w1=(-6.90849994241e-01);const float w2=(5.14937236547e-01);const float w3=(7.73146433776e-01);const float w4=(-2.35272853446e-01);const float w5=(-8.84958990243e-01);const float w6=(1.04448267888e-01);const float w7=(-2.15542047252e+00);const float w8=(-2.23141023032e-02);float h=prev10;float z=wallSig(w2+h*w1+v*w0),r=wallSig(w5+v*w3+h*w4);n10=h*z+(1-z)*tanh(w8+v*w6+w7*r*h);}
float n11; {float v=0.0+n8*(2.67781209537e-01)+n9*(-1.44362926483e-01);
const float w0=(2.16372134578e-01);const float w1=(-3.24825222222e-01);const float w2=(-9.81395502656e-01);const float w3=(8.68532671035e-01);const float w4=(3.83434991398e-02);const float w5=(-7.69429274529e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=wallSig(w2+h*w1+v*w0);n11=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);}
float n12; {float v=0.0+n0*(-3.73321374699e+00)+n1*(1.63145947833e+00)+n2*(1.70314666261e+00)+n3*(-6.63760099772e-01)+n4*(9.74874604379e-01)+n5*(-1.52627638185e+00)+n6*(-2.13661232807e+00)+n7*(-6.67673819551e-01)+n8*(-2.23129505833e+00)+n9*(5.67791272386e+00)+n10*(1.08645129204e+00)+n11*(9.66085612774e-01);
const float w0=(1.62617015676e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
float n13; {float v=0.0+n0*(-6.57363090863e-01)+n1*(-2.11572034441e+00)+n2*(2.67270099280e+00)+n3*(-1.83584273533e+00)+n4*(2.43437015419e+00)+n5*(-1.53392395934e+00)+n6*(-1.35422619541e+00)+n7*(-4.10362097043e-01)+n8*(1.55703420720e-02)+n9*(2.13911575426e+00)+n10*(1.57787114382e-01);
const float w0=(6.21277428681e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
hidden.x=n10;
hidden.y=n11;
float2 force=float2(n12,n13);
return 1.+float2(.35,.5)*force;
}
