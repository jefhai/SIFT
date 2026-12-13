// EXAMM - 6. Exported wall response. Geometry inputs enabled.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
float prev12=frameNo?hidden.x:0;
float n0=tanh(x[0]+(-1.35529210431e-02));
float n1=tanh(x[1]+(1.17480674969e+00));
float n2=tanh(x[2]+(2.00772848520e-01));
float n3=tanh(x[3]+(8.43531982846e-02));
float n4=tanh(x[4]+(8.45513642110e+00));
float n5=tanh(x[5]+(6.02409493017e-01));
float n6=tanh(x[6]+(-1.02450280707e+00));
float n7=tanh(x[7]+(1.18331383710e+00));
float n8=tanh(x[8]+(5.17351607117e-01));
float n9=tanh(x[9]+(-1.85973821997e+00));
float n10=tanh(x[10]+(-8.91299076955e-01));
float n11; {float v=0.0+n2*(1.77132666111e+00)+n9*(-1.96117627621e+00)+n10*(-2.46838831902e+00)+n6*(1.79192543030e+00);
const float w0=(1.84560409495e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n0*(-5.38554042578e-03)+n2*(-2.81649306417e-02)+n9*(6.44810140133e-01)+n10*(1.70155680180e+00)+n6*(2.92498290539e-01);
const float w0=(-4.66584295406e-01);const float w1=(9.28431941800e-01);const float w2=(-1.55699242445e-01);const float w3=(1.56572511562e+00);const float w4=(-5.97310668022e-01);const float w5=(1.52146210858e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev12;float z=wallSig(v+w4),q=h*w3;n12=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n13; {float v=0.0+n0*(-6.83118134432e-01)+n1*(5.37911205193e-01)+n2*(2.73431691695e+00)+n3*(-2.93802545663e+00)+n4*(1.69680836642e+00)+n5*(-2.54660704266e+00)+n6*(-9.19563833262e-01)+n7*(2.43358406981e-01)+n8*(-4.40287998485e-01)+n9*(2.09046298376e-01)+n10*(-3.46875366435e-01)+n12*(4.13442403078e-01);
const float w0=(-5.65039646534e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
float n14; {float v=0.0+n0*(7.13070659707e-01)+n1*(5.75002739466e-02)+n2*(-8.52588054079e-01)+n3*(-2.11386643107e+00)+n4*(-7.12286605625e-01)+n5*(2.39745879423e-01)+n6*(-1.03491711781e-01)+n7*(3.83319044819e-01)+n8*(5.16550031821e-01)+n9*(3.11216724225e-02)+n10*(-3.88103670518e-01)+n11*(6.08941614628e-02)+n12*(6.78031444550e-01);
const float w0=(-7.23528773849e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
hidden.x=n12;
float2 force=float2(n13,n14);
return 1.+float2(.35,.5)*force;
}
