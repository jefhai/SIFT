// EXAMM - 6. Exported wall response. Geometry inputs enabled.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
float prev11=frameNo?hidden.x:0;
float prev13=frameNo?hidden.y:0;
float n0=tanh(x[0]+(7.33389055836e+00));
float n1=tanh(x[1]+(8.66944406992e-01));
float n2=tanh(x[2]+(-2.01593665786e+00));
float n3=tanh(x[3]+(-1.15187591989e-01));
float n4=tanh(x[4]+(9.78897759280e-02));
float n5=tanh(x[5]+(6.14922664176e+00));
float n6=tanh(x[6]+(3.18912587943e+00));
float n7=tanh(x[7]+(-6.39171167423e+00));
float n8=tanh(x[8]+(-3.00532992255e+00));
float n9=tanh(x[9]+(-1.83810808781e-01));
float n10=tanh(x[10]+(-1.41670756074e+00));
float n11; {float v=0.0+n2*(-1.07937290104e-01)+n4*(1.27554551180e+00)+n6*(2.48528064680e-01)+n9*(6.57257856767e-01)+n3*(-2.53009407476e-01);
const float w0=(5.06823192995e-01);const float w1=(-7.11092076270e-01);const float w2=(1.41107347793e+00);const float w3=(-7.86998854922e-01);const float w4=(-1.44720537555e+00);const float w5=(-3.38901813394e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=wallSig(v+w4),q=h*w3;n11=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n12; {float v=0.0+n5*(-9.19022560120e-01);
const float w0=(8.49539746002e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
float n13; {float v=0.0+n4*(1.03303347285e+00)+n6*(-1.49264168751e-02)+n8*(6.83514023247e-01)+n10*(8.51417736125e-01);
const float w0=(-2.62340004087e+00);const float w1=(-2.58698007158e+00);const float w2=(1.34752086780e+00);const float w3=(2.41260304646e+00);const float w4=(1.36773953944e+00);const float w5=(1.69859110068e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev13;float z=wallSig(v+w4),q=h*w3;n13=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n14; {float v=0.0+n0*(3.09085105253e+00)+n1*(-1.17481763068e-01)+n2*(6.82597847643e-02)+n3*(-5.85154156094e+00)+n4*(8.85941464551e-01)+n5*(-1.70128427581e+00)+n6*(-2.50999427926e+00)+n7*(-1.24363321470e+00)+n8*(3.95837692377e-01)+n9*(5.10930104423e-01)+n10*(-5.74561291196e-01)+n11*(-4.72438265751e-01)+n12*(1.06026256084e+00)+n13*(8.20111824180e-01);
const float w0=(7.01099412124e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
float n15; {float v=0.0+n0*(1.17645217278e+00)+n1*(3.85067302933e-01)+n2*(-1.84358281553e+00)+n3*(-2.35421898890e+00)+n4*(1.60357615119e+00)+n5*(-2.75120667513e+00)+n6*(4.57685738121e-01)+n7*(-8.46635986002e-02)+n8*(7.78979031563e-01)+n9*(6.29063097302e-01)+n10*(6.73836581158e-01)+n11*(1.59807252410e+00)+n13*(-7.84195058339e-01);
const float w0=(-9.39290270545e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n15=tanh(v+w0);}
hidden.x=n11;
hidden.y=n13;
float2 force=float2(n14,n15);
return 1.+float2(.35,.5)*force;
}
