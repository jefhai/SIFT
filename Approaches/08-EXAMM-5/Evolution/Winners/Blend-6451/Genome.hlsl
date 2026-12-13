// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev10=frameNo?hidden.x:0;
float n0=tanh(x[0]+(-2.41049252530e-01));
float n1=tanh(x[1]+(-4.12156857497e-01));
float n2=tanh(x[2]+(-6.77214087836e-01));
float n3=tanh(x[3]+(2.89547581618e-01));
float n4=tanh(x[4]+(-1.59332363185e-01));
float n5=tanh(x[6]+(-6.12350147484e-01));
float n6=tanh(x[7]+(1.72091940099e+00));
float n7=tanh(x[8]+(-2.06083721559e+00));
float n8=tanh(x[9]+(-5.88396754973e-01));
float n9=tanh(x[10]+(2.77362163091e+00));
float n10; {float v=0.0+n0*(-2.33188432101e+00)+n5*(2.83544950715e+00)+n7*(2.20421660261e-01)+n8*(2.27155353654e-01);
const float w0=(1.51406260193e+00);const float w1=(6.65856232292e-01);const float w2=(-1.14555393816e+00);const float w3=(-1.92055690596e+00);const float w4=(2.09237261168e+00);const float w5=(-2.60571853291e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev10;float z=impulseSig(w2+h*w1+v*w0);n10=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);}
float n11; {float v=0.0+n0*(-1.17135247778e+00)+n1*(1.81573182929e+00)+n2*(-3.36534519488e+00)+n3*(3.48039566355e-01)+n4*(-8.13872671752e-01)+n5*(2.32461433329e+00)+n6*(-6.91993229579e-01)+n7*(-3.15114734935e+00)+n8*(3.73491402010e-01)+n9*(2.14676643257e+00)+n10*(7.55187354688e-01);
const float w0=(-2.99725552695e-02);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n0*(-9.07097973079e-01)+n1*(-7.98973180809e-01)+n2*(4.00521123089e-01)+n3*(6.49338413713e-01)+n4*(9.20456213435e-01)+n5*(1.54351636737e+00)+n6*(5.59196973320e-01)+n7*(-1.63926791402e+00)+n8*(-5.92627132067e-01)+n9*(6.96612307958e-01)+n10*(5.90397083603e-01);
const float w0=(-2.22122261493e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
hidden.x=n10;
float2 force=float2(n11,n12);
return 1.+float2(.35,.5)*force;
}
