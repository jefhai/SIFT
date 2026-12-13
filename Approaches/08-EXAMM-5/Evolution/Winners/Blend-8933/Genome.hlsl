// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev3=frameNo?hidden.x:0;
float n0=tanh(x[0]+(-4.19723521130e-03));
float n1=tanh(x[1]+(9.43912973415e-01));
float n2=tanh(x[2]+(2.81364725791e+00));
float n3=tanh(x[3]+(-3.31244231309e+00));
float n4=tanh(x[4]+(-9.31831119705e-01));
float n5=tanh(x[5]+(3.20424743971e+00));
float n6=tanh(x[6]+(1.29414544527e+00));
float n7=tanh(x[7]+(-2.10755022824e+00));
float n8=tanh(x[8]+(2.89285382805e+00));
float n9=tanh(x[9]+(3.43811752862e+00));
float n10=tanh(x[10]+(-3.36201270939e+00));
float n11; {float v=0.0+n1*(-1.77197885513e+00)+n4*(-1.37633383274e+00)+n7*(1.89146244526e+00)+n10*(3.14962840080e+00)+n0*(1.15716993809e+00);
const float w0=(-5.91940917075e-02);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n0*(4.06912522324e-01)+n1*(-1.99424580855e+00)+n2*(1.64694766815e-01)+n3*(-1.44715390921e+00)+n4*(1.25832361072e+00)+n5*(-1.31892004709e+00)+n6*(-2.27274569191e+00)+n7*(-1.74687938617e+00)+n8*(1.04439479162e+00)+n9*(2.12376866444e+00)+n10*(-1.45099056969e+00)+n11*(-6.54774725437e-01);
const float w0=(4.58052458967e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
float n13; {float v=0.0+prev3*(-3.27279484902e-01)+n0*(-1.99453166502e+00)+n1*(1.80608591352e+00)+n2*(-1.23194240293e+00)+n3*(-6.62790046920e-01)+n4*(2.87009184573e+00)+n6*(-1.69539465419e+00)+n7*(-1.45735906679e+00)+n8*(-7.37654652310e-02)+n9*(1.49171588096e+00)+n10*(-2.17062970066e+00)+n11*(7.61888027191e-01);
const float w0=(-5.21209173533e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
hidden.x=n3;
float2 force=float2(n12,n13);
return 1.+float2(.35,.5)*force;
}
