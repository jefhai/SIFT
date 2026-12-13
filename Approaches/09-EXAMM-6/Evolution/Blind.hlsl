// EXAMM - 6. Exported wall response. Geometry inputs masked.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
x[3]=0.;x[6]=0.;x[8]=0.;
float prev10=frameNo?hidden.x:0;
float n0=tanh(x[0]+(8.69349423632e-02));
float n1=tanh(x[1]+(5.59624444341e-01));
float n2=tanh(x[2]+(4.72355845916e-01));
float n3=tanh(x[4]+(3.07055084463e+00));
float n4=tanh(x[5]+(-5.93977015858e-01));
float n5=tanh(x[6]+(-5.37401307883e-01));
float n6=tanh(x[7]+(5.05770679791e-02));
float n7=tanh(x[8]+(-1.15603964922e+00));
float n8=tanh(x[9]+(-7.90002282339e-01));
float n9=tanh(x[10]+(-1.22701865840e+00));
float n10; {float v=0.0+n2*(3.53140364788e-01)+n4*(3.90052146343e-01)+n7*(5.38449616439e-01)+n9*(-2.08079975853e+00);
const float w0=(-6.98061517557e-01);const float w1=(-1.10010747161e+00);const float w2=(-5.31776310189e-01);const float w3=(-4.11228443298e-02);const float w4=(-5.58481050479e-01);const float w5=(-8.84756567196e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev10;float z=wallSig(v+w4),q=h*w3;n10=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n11; {float v=0.0+n0*(-9.41763829027e-01)+n1*(-4.22340230391e-02)+n2*(-2.34216333382e-01)+n3*(5.40364482224e-01)+n4*(-2.17171495575e+00)+n5*(3.95096945561e-01)+n6*(6.37879140523e-01)+n7*(6.66864808213e-01)+n8*(-5.83404739519e-01)+n9*(-2.76590166212e-01)+n10*(3.03197592497e-01);
const float w0=(-5.88745634938e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+(frameNo?n0:0)*(-3.54329533875e-02)+n0*(7.22106018055e-01)+n1*(4.88953288168e-01)+n2*(-1.03227191742e+00)+n3*(-4.42704534774e-01)+n4*(-3.38959477599e-01)+n5*(-5.98101707047e-01)+n6*(-6.31353368233e-02)+n7*(-2.18252106369e-05)+n8*(1.52119701670e+00)+n9*(2.00525630465e-01)+n10*(-3.31676632166e-01);
const float w0=(3.33018470070e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
hidden.x=n10;
float2 force=float2(n11,n12);
return 1.+float2(.35,.5)*force;
}
