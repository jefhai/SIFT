// EXAMM - 6. Exported wall response. Geometry inputs enabled.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
float prev11=frameNo?hidden.x:0;
float prev13=frameNo?hidden.y:0;
float n0=tanh(x[0]+(5.25556990892e+00));
float n1=tanh(x[1]+(9.56532468691e-01));
float n2=tanh(x[2]+(2.12584741271e+00));
float n3=tanh(x[3]+(-2.49474421967e-01));
float n4=tanh(x[4]+(-1.00473114800e+00));
float n5=tanh(x[5]+(3.37902681290e+00));
float n6=tanh(x[6]+(2.04241767049e+00));
float n7=tanh(x[7]+(-9.08689775855e+00));
float n8=tanh(x[8]+(2.21690815817e+00));
float n9=tanh(x[9]+(2.24867754789e+00));
float n10=tanh(x[10]+(7.96423545121e+00));
float n11; {float v=0.0+n8*(-4.06044481012e-01)+n9*(7.32656096051e-01);
const float w0=(1.17681870748e+00);const float w1=(5.08916361123e-01);const float w2=(3.75947573492e-01);const float w3=(-1.46444746461e+00);const float w4=(1.81894755430e+00);const float w5=(2.43762781190e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=wallSig(w2+h*w1+v*w0);n11=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);}
float n12; {float v=0.0+n11*(1.28008724432e+00);
const float w0=(-1.64353375369e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
float n13; {float v=0.0+n1*(5.94981063928e-01)+n4*(-9.24369536060e-01)+n8*(6.48404930163e-01)+n9*(-4.30714078013e-01);
const float w0=(7.17005336440e-01);const float w1=(6.90814883031e-01);const float w2=(1.03801311418e+00);const float w3=(7.62753979210e-01);const float w4=(2.96069647979e-02);const float w5=(-5.18656040532e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev13;float z=wallSig(w2+h*w1+v*w0);n13=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);}
float n14; {float v=0.0+n0*(2.74978306380e-01)+n1*(-5.43566556559e+00)+n2*(7.65947976684e-01)+n3*(-3.37753870318e+00)+n4*(-2.04904641548e-01)+n5*(2.47350750189e+00)+n6*(-8.78037102957e-01)+n7*(2.52998220328e-01)+n8*(-5.83464994713e-01)+n9*(-1.45797509182e+00)+n10*(2.50610042895e+00)+n12*(1.36519239112e-01)+n13*(-4.68011087158e-01);
const float w0=(2.34998170116e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
float n15; {float v=0.0+n0*(-1.55532625238e+00)+n1*(1.52274267424e+00)+n2*(7.32222803137e-01)+n3*(-3.99809323439e+00)+n4*(3.28035708110e-01)+n5*(5.28555350839e-01)+n6*(1.94274484583e+00)+n7*(-2.98529772701e-01)+n8*(3.05733715366e+00)+n9*(-4.87622111925e-01)+n10*(-1.69563904910e+00)+n11*(-1.60794687271e+00)+n13*(-1.82464960050e+00);
const float w0=(-2.43806988563e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n15=tanh(v+w0);}
hidden.x=n11;
hidden.y=n13;
float2 force=float2(n14,n15);
return 1.+float2(.35,.5)*force;
}
