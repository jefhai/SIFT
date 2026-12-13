#pragma once
// One double-precision GRU shared across all contacts. Retain a separate
// 12-element Hidden for each uninterrupted contact between two grains.
#include <algorithm>
#include <array>
#include <cmath>
#include <numeric>
namespace ContactGRU {
using std::array;
using std::copy;
using std::inner_product;
using std::exp;
using std::tanh;
constexpr int D=11,H=12,L=64,C=D+H+1,K=3*H*C+2*(H+1);
template<int n>using Vec=array<double,n>;
using Hidden=Vec<H>;
using Output=Vec<2>;
using Params=Vec<K>;
struct Step{
    Vec<C> a,b; // [x, h_prev, 1] and [x, r*h_prev, 1]
    Hidden z,r,g,h;
    Output y;
};
constexpr int Z=0,R=H*C,G=2*H*C,O=3*H*C;
inline double sigmoid(double x){return 1./(1.+exp(-x));}
inline double dot(const double* row,const Vec<C>& a){
    return inner_product(a.begin(),a.end(),row,0.);
}
inline void forward(const Params& w,const Vec<D>& x,const Hidden& prev,Step& s){
    copy(x.begin(),x.end(),s.a.begin());
    copy(prev.begin(),prev.end(),s.a.begin()+D);
    s.a.back()=1;s.b=s.a;
    for(int i=0;i<H;i++){
        s.z[i]=sigmoid(dot(w.data()+Z+i*C,s.a));
        s.r[i]=sigmoid(dot(w.data()+R+i*C,s.a));
        s.b[D+i]=s.r[i]*prev[i];
    }
    for(int i=0;i<H;i++){
        s.g[i]=tanh(dot(w.data()+G+i*C,s.b));
        s.h[i]=prev[i]+s.z[i]*(s.g[i]-prev[i]);
    }
    for(int k=0;k<2;k++){
        auto p=w.data()+O+k*(H+1);
        s.y[k]=inner_product(s.h.begin(),s.h.end(),p,p[H]);
    }
}
inline Output update(const Params& w,const Vec<D>& x,Hidden& h) {
    Step scratch;
    forward(w,x,h,scratch);
    h=scratch.h;
    return scratch.y;
}
}
