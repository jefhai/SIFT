// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev12=frameNo?hidden.x:0;
float prev13=frameNo?hidden.y:0;
float n0=tanh(x[0]+(5.40437972230e+00));
float n1=tanh(x[1]+(1.31280046138e+00));
float n2=tanh(x[2]+(1.17440222011e+00));
float n3=tanh(x[3]+(1.29961562733e+00));
float n4=tanh(x[4]+(3.41940433048e-01));
float n5=tanh(x[5]+(-4.44093038583e+00));
float n6=tanh(x[6]+(5.17591015692e+00));
float n7=tanh(x[7]+(1.50571927069e-01));
float n8=tanh(x[8]+(-1.03022570190e+00));
float n9=tanh(x[9]+(-9.86405046591e-01));
float n10=tanh(x[10]+(-1.38104349948e+00));
float n11; {float v=0.0+n3*(3.65465725173e-01)+n6*(1.25323700905e+00)+n7*(-1.46844136715e+00)+n9*(-3.70839357376e-01)+n10*(3.57950061560e-01);
const float w0=(-1.58265043975e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n9*(-3.05934816599e-01);
const float w0=(-9.84760682496e-01);const float w1=(4.46074859613e+00);const float w2=(-8.39533893503e-01);const float w3=(-2.90921791621e+00);const float w4=(4.54197389853e+00);const float w5=(-4.72349911601e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev12;float z=impulseSig(v+w4),q=h*w3;n12=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n13; {float v=0.0+n0*(3.43042939901e-01)+n2*(7.82305955887e-01)+n4*(9.73946690559e-01);
const float w0=(-5.08474508777e+00);const float w1=(-4.06477465583e+00);const float w2=(2.49691558219e-01);const float w3=(-2.44738210184e+00);const float w4=(1.64477419303e+00);const float w5=(-5.59602573398e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev13;float z=impulseSig(v+w4),q=h*w3;n13=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n14; {float v=0.0+n0*(3.45975276368e+00)+n1*(3.36724878168e+00)+n2*(6.11311184093e-01)+n3*(-3.07761883143e-01)+n4*(5.49694445179e+00)+n5*(1.53809660535e+00)+n6*(4.50526344254e+00)+n7*(-4.24733315928e+00)+n8*(4.52212072152e+00)+n9*(1.91125480432e+00)+n10*(1.38272568345e+00)+n11*(-1.02906620502e+00)+n12*(4.82010096312e-03);
const float w0=(-2.91156328416e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
float n15; {float v=0.0+n0*(-1.28703340211e+00)+n1*(-3.26030133497e+00)+n2*(1.86937419050e+00)+n3*(8.02012488122e+00)+n4*(1.99777324570e+00)+n5*(4.17056142031e+00)+n6*(9.31399399966e-01)+n7*(2.21905531134e+00)+n8*(-1.56873477192e-01)+n9*(1.01844438809e+00)+n10*(3.71002893238e+00)+n11*(-6.84427678585e-01)+n13*(-3.72479438782e-01);
const float w0=(-2.99730019978e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n15=tanh(v+w0);}
hidden.x=n12;
hidden.y=n13;
float2 force=float2(n14,n15);
return 1.+float2(.35,.5)*force;
}
