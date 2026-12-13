// EXAMM - 5. Generated from the frozen winner. See Evolution/Search.cpp.
float impulseSig(float a){return 1/(1+exp(-a));}
float2 evolvedImpulse(float dt,float ra,float rb,float mred,float depth,float approach,float slip,float kn,float kt,float zn,float zt,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={ra/.0016,rb/.0016,mred/.000013,min(2.,8.*max(0.,depth)/dt),
             clamp(4.*approach,-3.,3.),min(3.,4.*slip),kn/300.,kt/300.,zn/.25,480.*dt,mu};
float prev5=frameNo?hidden.x:0;
float prev12=frameNo?hidden.y:0;
float n0=tanh(x[0]+(7.63696228345e-01));
float n1=tanh(x[1]+(1.12679552125e+00));
float n2=tanh(x[2]+(-7.25499510634e-01));
float n3=tanh(x[3]+(1.35715420181e+00));
float n4=tanh(x[4]+(4.35625057585e-01));
float n5=tanh(x[5]+(6.27684905426e-01));
float n6=tanh(x[6]+(-1.26223285713e+00));
float n7=tanh(x[7]+(5.94109215850e-01));
float n8=tanh(x[8]+(-1.37846240958e+00));
float n9=tanh(x[9]+(-2.81435274426e+00));
float n10=tanh(x[10]+(9.54747273540e-02));
float n11; {float v=0.0+prev12*(7.54084110260e-01)+n9*(6.18682205677e-01);
const float w0=(-7.77018546877e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n11=tanh(v+w0);}
float n12; {float v=0.0+n1*(3.11217829585e-02)+n8*(1.36157739162e+00)+n10*(-4.62771266699e-01)+n4*(8.20077538490e-01)+n6*(-9.53323483467e-01)+n7*(3.05935770273e-01)+n9*(-6.26358151436e-01)+n11*(3.57866048813e-01);
const float w0=(9.65489541898e-01);const float w1=(-1.17108105704e+00);const float w2=(-1.60049791519e+00);const float w3=(-1.52174557292e+00);const float w4=(6.48858321162e-01);const float w5=(-1.02352824147e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev12;float z=impulseSig(v*w3+h*w4+w5);n12=z*h+(1-z)*tanh(v*w0+h*w1+w2);}
float n13; {float v=0.0+n0*(-1.01869210467e-01)+n1*(8.35269084820e-01)+n2*(5.33040293153e-01)+n3*(6.86664224068e-01)+n4*(6.78185126349e-01)+n5*(-8.89813154592e-02)+n6*(1.24232113591e-01)+n7*(1.00981980909e-01)+n8*(-1.74355076856e-02)+n9*(-5.60124190775e-01)+n10*(-1.04743223963e-01)+n11*(2.02132612467e-02)+n12*(-8.43700170517e-01);
const float w0=(5.51832054601e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
float n14; {float v=0.0+prev5*(4.78436090052e-02)+n0*(3.98802661498e-01)+n1*(3.85522172461e-01)+n2*(1.39401912333e+00)+n3*(-1.69970479772e-01)+n4*(1.56036400577e+00)+n5*(-7.39449220197e-02)+n6*(-5.72844276821e-01)+n7*(-9.83002628670e-01)+n8*(-1.25064982173e-01)+n9*(-2.77856665095e-01)+n10*(-2.76713968607e-01)+n12*(6.25638008118e-01);
const float w0=(1.37892340828e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
hidden.x=n5;
hidden.y=n12;
float2 force=float2(n13,n14);
return 1.+float2(.35,.5)*force;
}
