// EXAMM seed 5167, genome 947. Weights exported from the sustained-load study.
// SHA-256 fd5f4712e6b33e4765f180ff484895840244a254731cb884001e5e70ea62c7a9
// Three delayed values in the contact cache. Constant delayed inputs are
// recomputed on every call and are zero on the first step of a new contact.
float sig(float a){return 1/(1+exp(-a));}
float2 evaluate947(float x[11],bool frameNo,inout float3 hidden){
    float prev12=frameNo?hidden.x:0;
    float prev13=frameNo?hidden.y:0;
    float prev16=frameNo?hidden.z:0;
    float n0=tanh(x[0]+(3.86887661584e+00));
    float n1=tanh(x[1]+(-4.12628269617e+00));
    float n2=tanh(x[2]+(2.73486352173e+00));
    float n3=tanh(x[3]+(-6.63630905383e-01));
    float n4=tanh(x[4]+(-2.58883551331e-02));
    float n5=tanh(x[5]+(8.44375266290e-02));
    float n6=tanh(x[6]+(-7.49579558426e-01));
    float n7=tanh(x[7]+(-1.30338706833e+00));
    float n8=tanh(x[8]+(-4.98488851494e-01));
    float n9=tanh(x[9]+(1.02429415127e+00));
    float n10=tanh(x[10]+(4.68733274430e+00));
    float n11;
    {
        float v=0.0+(frameNo?n7:0)*(2.07511172126e+00)+n0*(1.91746404890e+00)+n3*(-2.02337955218e+00)+n5*(9.79407696971e-01)+n6*(6.30072366238e-01)+n10*(1.13066709542e+00);
        const float w0=(8.21563717160e-01);
        n11=tanh(v+w0);
    }
    float n12;
    {
        float v=0.0+prev12*(4.12790758050e-01)+prev13*(1.75980315318e+00)+prev16*(-1.45551291449e+00)+n0*(4.16010247971e-01)+n5*(-5.83441301589e-01)+n6*(-1.13889139185e-01)+n10*(-8.80994286911e-02)+n8*(3.15684718745e-03)+n9*(1.20892611028e-01);
        const float w0=(-1.79784109741e-01);
        const float w1=(-4.99411520441e-01);
        const float w2=(6.24836659629e-01);
        const float w3=(-1.61334574147e-01);
        const float w4=(4.78764386650e+00);
        const float w5=(-7.21377774549e-01);
        float h=prev12;
        float z=sig(v*w3+h*w4+w5);
        n12=z*h+(1-z)*tanh(v*w0+h*w1+w2);
    }
    float n13;
    {
        float v=0.0+(frameNo?n6:0)*(-9.04237868221e-02)+n0*(4.54387270615e-01)+n2*(-1.22232639737e+00)+n3*(4.00882759979e-02)+n9*(5.44718292314e-01)+n5*(9.17321851663e-01)+n7*(5.13652262164e-01)+n11*(2.02599214482e-01);
        const float w0=(-1.10156224998e+00);
        const float w1=(2.44493246795e+00);
        const float w2=(2.30231206553e+00);
        const float w3=(-1.16689524229e+00);
        const float w4=(1.18434606728e+00);
        const float w5=(1.07430882994e-01);
        const float w6=(-1.91573578180e-01);
        const float w7=(9.39765100857e-01);
        const float w8=(-7.70108166043e-02);
        float h=prev13;
        float z=sig(w2+h*w1+v*w0),r=sig(w5+v*w3+h*w4);
        n13=h*z+(1-z)*tanh(w8+v*w6+w7*r*h);
    }
    float n14;
    {
        float v=0.0+prev16*(-4.25519952683e-01)+n0*(1.00694598425e+00)+n3*(2.44779848214e-01)+n7*(-3.04126072450e-01)+n8*(-1.59624382080e+00)+n6*(3.26347962182e-01)+n11*(2.01142217568e+00);
        const float w0=(-3.66241992250e-01);
        n14=tanh(v+w0);
    }
    float n15;
    {
        float v=0.0+(frameNo?n1:0)*(2.14617199482e-01)+(frameNo?n0:0)*(2.15271824915e-01)+prev16*(-5.45177766836e-01)+n0*(4.06382535065e-01)+n1*(2.27771769367e-01)+n2*(1.76317318955e-01)+n3*(5.40970575831e-03)+n4*(-1.71819509379e-03)+n5*(-2.55050933251e-02)+n6*(1.76129648338e+00)+n7*(1.25510641673e-01)+n8*(3.87600742634e-02)+n9*(2.19385675057e-01)+n10*(-9.41770407938e-01)+n12*(1.41111493459e-01)+n13*(3.41562298462e-01)+n14*(6.65802176737e-02);
        const float w0=(5.02600181734e-01);
        n15=tanh(v+w0);
    }
    float n16;
    {
        float v=0.0+(frameNo?n2:0)*(-9.28684744458e-04)+prev16*(-2.57015630659e-01)+n0*(5.46435312680e-01)+n1*(2.32124254581e-02)+n2*(-7.05739099098e-01)+n3*(2.96033856515e-02)+n4*(-8.97102646423e-03)+n5*(7.91105427148e-03)+n6*(1.63663438072e-02)+n7*(4.57932902888e-02)+n8*(-1.18418993520e-02)+n9*(1.25215904709e-01)+n10*(-2.62327062748e-01)+n11*(3.14828640145e-01)+n12*(-1.75917035471e+00)+n13*(4.34562873283e-01)+n14*(-4.44737962075e-01);
        const float w0=(1.11871772463e+00);
        n16=tanh(v+w0);
    }

    hidden=float3(n12,n13,n16);
    return float2(n15,n16);
}
