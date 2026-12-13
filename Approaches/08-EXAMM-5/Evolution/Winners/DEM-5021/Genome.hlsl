// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev4=frameNo?hidden.x:0;
float prev11=frameNo?hidden.y:0;
float n0=tanh(x[0]+(-7.30384378663e-01));
float n1=tanh(x[1]+(-2.98990153062e-01));
float n2=tanh(x[2]+(1.09253852740e+00));
float n3=tanh(x[3]+(2.06439117083e+00));
float n4=tanh(x[4]+(-1.97754319284e+00));
float n5=tanh(x[5]+(1.27249650370e+00));
float n6=tanh(x[7]+(-5.53098104032e+00));
float n7=tanh(x[9]+(-8.29540863626e+00));
float n8=tanh(x[10]+(-1.00000000000e+01));
float n9; {float v=0.0+n4*(1.78028042323e-01)+n7*(5.05096985971e-01);
const float w0=(-1.50283797970e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n9=tanh(v+w0);}
float n10; {float v=0.0+n1*(-2.03130334616e-01);
const float w0=(-1.39999674086e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n10=tanh(v+w0);}
float n11; {float v=0.0+prev4*(2.20519467403e-01)+n0*(3.34620761602e+00)+n1*(-1.64222581966e+00)+n2*(6.51653166250e-01)+n3*(-1.37657981450e+00)+n4*(2.08619798505e-01)+n5*(-1.08739985185e+00)+n6*(2.29405036878e+00)+n7*(2.26365812937e+00)+n8*(-1.00000000000e+01)+n9*(-5.60324453578e-01)+n10*(6.04335546494e-01);
const float w0=(-7.24136050113e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+(frameNo?n0:0)*(-6.95725734786e-02)+prev11*(-4.39789580207e-02)+n0*(-4.48928666462e+00)+n1*(-5.11372138023e+00)+n2*(1.00022572936e-01)+n3*(-1.27189329777e+00)+n4*(1.18998727994e+00)+n5*(9.38241710889e-02)+n6*(2.60986074734e-01)+n7*(-1.08746318810e-01)+n8*(-2.26542169466e-01);
const float w0=(3.40387415567e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
hidden.x=n4;
hidden.y=n11;
float2 force=float2(n11,n12);
return 1.+float2(.35,.5)*force;
}
