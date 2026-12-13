// Generated from the frozen recurrent decoder and 08 DEM cases by Data/Pool.py.
#ifndef SIFT_CONTEXT_7
#define SIFT_CONTEXT_7
#ifdef __cplusplus
#include <cmath>
#define CTX_TANH std::tanh
#else
#define CTX_TANH tanh
#endif
float ctxLow(float a,float b){return a<b?a:b;}
float ctxClamp(float x){return x< -1.f?-1.f:ctxLow(1.f,x);}
float messageWeight(float overlapRatio,float approach,float slip,float vertical){
    return .9f+.45f*CTX_TANH((7.0000000000e-01f)+(7.5000000000e-01f)*ctxClamp(8.f*overlapRatio)
         +(1.0000000000e-01f)*ctxClamp(4.f*approach)+(0.0000000000e+00f)*ctxLow(1.f,4.f*slip)+(6.0000000000e-01f)*vertical);
}
float poolGain(float total,float degree){
    if(degree<1.f)return 1.f;
    float gate=1.f+.45f*CTX_TANH((1.5000000000e-01f)+(-8.0000000000e-01f)*ctxLow(2.f,degree/5.f)+(-4.0000000000e-01f)*(total/degree-1.f));
    return ctxLow(2.45f/degree,gate);
}
#undef CTX_TANH
#endif
