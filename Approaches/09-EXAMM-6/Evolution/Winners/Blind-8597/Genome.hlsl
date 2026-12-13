// EXAMM - 6. Exported wall response. Geometry inputs masked.
float wallSig(float a){return 1/(1+exp(-a));}
float2 surfaceGains(float dt,float r,float gap,float ny,float approach,float slip,float angular,float clearance,float packing,float pressure,float mu,bool reuse,inout float2 hidden){
bool frameNo=reuse;
float x[11]={r/.0016,dt*480.,mu,clamp(gap/r,-2.,2.),clamp(approach*3.,-3.,3.),
    min(slip*3.,3.),ny,min(angular*.15,3.),min(clearance/.010,2.),min(packing/8.,2.),min(pressure*4.,2.)};
x[3]=0.;x[6]=0.;x[8]=0.;
float prev11=frameNo?hidden.x:0;
float prev12=frameNo?hidden.y:0;
float n0=tanh(x[0]+(1.48385415396e+00));
float n1=tanh(x[1]+(1.21455263203e+00));
float n2=tanh(x[2]+(-1.07847432985e+00));
float n3=tanh(x[3]+(1.49088058245e+00));
float n4=tanh(x[4]+(5.77706303395e-02));
float n5=tanh(x[5]+(-5.31990718084e-01));
float n6=tanh(x[6]+(1.37704987208e+00));
float n7=tanh(x[7]+(-2.08648957157e+00));
float n8=tanh(x[8]+(-2.61569872878e+00));
float n9=tanh(x[9]+(-1.72072520996e+00));
float n10=tanh(x[10]+(-1.66628439157e+00));
float n11; {float v=0.0+n9*(-1.51914894581e+00);
const float w0=(-7.08941256985e-01);const float w1=(-1.34348110697e-01);const float w2=(5.88781669554e-01);const float w3=(2.21199766207e+00);const float w4=(-5.54531019776e-02);const float w5=(3.50405792099e-02);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev11;float z=wallSig(v+w4),q=h*w3;n11=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n12; {float v=0.0+n2*(-4.03684556484e-01)+n9*(-1.70442879200e+00);
const float w0=(2.31753186769e+00);const float w1=(9.87159580681e-02);const float w2=(9.77111553035e-01);const float w3=(2.09828217326e+00);const float w4=(-8.18457710093e-03);const float w5=(2.11078033311e-01);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);float h=prev12;float z=wallSig(v+w4),q=h*w3;n12=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);}
float n13; {float v=0.0+n0*(5.02480264472e-01)+n1*(-5.39668937559e-01)+n2*(-2.00328861838e-01)+n3*(-5.03446187670e-01)+n4*(6.09125017045e-01)+n5*(-6.92532719384e-01)+n6*(-1.00161369040e-01)+n7*(6.35594737112e-02)+n8*(-1.64998195889e-01)+n9*(-4.10289460513e-01)+n10*(1.10544631664e-01)+n11*(-7.69050061703e-01)+n12*(1.78460329771e-01);
const float w0=(5.21777983393e-02);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n13=tanh(v+w0);}
float n14; {float v=0.0+n0*(6.09434694152e-01)+n1*(-2.00280006124e-01)+n2*(-8.37454297931e-01)+n3*(-5.99292973904e-01)+n4*(7.07466125358e-01)+n5*(-3.75875793049e-01)+n6*(-1.50929823369e-01)+n7*(-7.15535550044e-02)+n8*(4.30079066624e-03)+n9*(1.86134157011e-01)+n10*(6.36183762142e-01);
const float w0=(-1.93016599935e-01);const float w1=(0.00000000000e+00);const float w2=(0.00000000000e+00);const float w3=(0.00000000000e+00);const float w4=(0.00000000000e+00);const float w5=(0.00000000000e+00);const float w6=(0.00000000000e+00);const float w7=(0.00000000000e+00);const float w8=(0.00000000000e+00);n14=tanh(v+w0);}
hidden.x=n11;
hidden.y=n12;
float2 force=float2(n13,n14);
return 1.+float2(.35,.5)*force;
}
