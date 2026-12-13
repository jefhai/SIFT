// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev10=frameNo?hidden.x:0;
float prev11=frameNo?hidden.y:0;
float n0=tanh(x[0]+(-1.79644580979e+00));
float n1=tanh(x[2]+(-1.89907937654e+00));
float n2=tanh(x[3]+(1.70029668730e+00));
float n3=tanh(x[4]+(2.57496727439e-01));
float n4=tanh(x[5]+(9.40470631926e-01));
float n5=tanh(x[6]+(-1.05194746902e+00));
float n6=tanh(x[7]+(9.22060411392e-01));
float n7=tanh(x[8]+(1.20483131567e+00));
float n8=tanh(x[9]+(-1.04871891538e+00));
float n9=tanh(x[10]+(-2.18186035714e+00));
float n10; {float v=0.0+n3*(-1.46148964763e-01)+n5*(-8.40644896030e-01)+n7*(1.14658319950e+00);
const float w0=(-2.06739887595e-01);const float w1=(-6.55515193939e-01);const float w2=(-7.32075870037e-01);const float w3=(1.00007879734e+00);const float w4=(-1.61174058914e+00);const float w5=(-6.99591517448e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev10;float z=impulseSig(v*w3+h*w4+w5);n10=z*h+(1-z)*tanh(v*w0+h*w1+w2);}
float n11; {float v=0.0+n1*(-1.05321776867e+00)+n5*(-7.16183483601e-02)+n7*(-9.70466852188e-01);
const float w0=(7.80742228031e-01);const float w1=(2.15084099770e+00);const float w2=(7.20624089241e-01);const float w3=(3.16585361958e-01);const float w4=(-1.33122169971e+00);const float w5=(1.16209697723e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=impulseSig(v*w3+h*w4+w5);n11=z*h+(1-z)*tanh(v*w0+h*w1+w2);}
float n12; {float v=0.0+(frameNo?n7:0)*(-1.31171092391e-01)+n0*(1.38496119656e-01)+n1*(8.28956247052e-01)+n2*(-4.68538160900e-01)+n3*(5.62421320650e-01)+n4*(-7.01152231315e-01)+n5*(-1.27602684796e+00)+n6*(7.25270028742e-01)+n7*(1.09654483048e+00)+n8*(-1.03672181386e+00)+n9*(-5.46845439737e-01)+n10*(-9.99654650688e-01)+n11*(-1.72888904810e-01);
const float w0=(5.14425527846e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n12=tanh(v+w0);}
float n13; {float v=0.0+n0*(3.58570297316e-01)+n1*(6.53039491020e-01)+n2*(-3.94951567538e-01)+n3*(1.56384908848e+00)+n4*(9.37842100482e-01)+n5*(-4.51136428792e-01)+n6*(2.60837410021e-02)+n7*(-5.86742402772e-01)+n8*(5.97258774437e-01)+n9*(1.29393046932e-01)+n11*(-1.11907887459e+00);
const float w0=(2.40299842425e+00);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
hidden.x=n10;
hidden.y=n11;
float2 force=float2(n12,n13);
return 1.+float2(.35,.5)*force;
}
