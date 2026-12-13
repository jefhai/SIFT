// Offline transfer. One recurrent EXAMM path, radial residual decoder, no sleep.
#include "../../13-EXAMM-10/Evolution/Window.cpp"
#include <fstream>
#include <iostream>
#include <array>
#include <stdexcept>
namespace {
using V=float3;
struct Params {
    float persistence,drift,bias,lag;
    float w[20];
    float near,pressure,reach,diffuse,align,band;
    float wall,radial,drag,gate,amount,history;
    float inputBias[20];
};
static_assert(sizeof(Params)==56*sizeof(float));
struct Link {int i,j;};
struct Sum {V x;float a=0;};
template<int D> void run(int n,int steps,const float* seed,const Params& m,float* out){
    constexpr float unit=D==2?.0036f:.0068f;
    constexpr float side=(D==2?.8f:.6f)/unit;
    constexpr float range=3.60f;
    vector<V> p(n),u(n),dx(n),latent(n);
    vector<float> state(n),gain(n);
    vector<Sum> agg(n);
    vector<Graph> graph(n);
    vector<int> head(mask+1,-1),next(n),cell(n);
    vector<Link> links;
    links.reserve(n*10);
    for(int i=0;i<n;i++){
        auto v=[&](int k){return V{seed[k],seed[k+1],D==3?seed[k+2]:0.f};};
        V a=v(D*i),b=v(D*(i+n));
        p[i]=b/unit;u[i]=(b-a)/unit;
    }
    for(int t=0;t<steps;t++){
        links.clear();
        fill(graph.begin(),graph.end(),Graph{});
        for(int i=0;i<n;i++){
            V a=p[i];
            int x=int(floorf(a.x/range)),y=int(floorf(a.y/range)),z=int(floorf(a.z/range));
            constexpr int dz=D==2?0:1;
            for(int iy=y-1;iy<=y+1;iy++)for(int iz=z-dz;iz<=z+dz;iz++)for(int ix=x-1;ix<=x+1;ix++)
                for(int j=head[hashCell(ix,iy,iz)];j>=0;j=next[j]){
                    V d=a-p[j];
                    if(dot(d,d)>=range*range)continue;
                    links.push_back({i,j});
                    observe(graph[i],d,2.f,u[j]);
                    observe(graph[j],d*(-1.f),2.f,u[i]);
                }
            int h=cell[i]=hashCell(x,y,z);next[i]=head[h];head[h]=i;
        }
        for(int k:cell)head[k]=-1;
        for(int i=0;i<n;i++){
            V a=p[i];
            Surface s{a.y,{0,1,0},{}};
            nearest(s,side-a.y,{0,-1,0},{});
            nearest(s,a.x,{1,0,0},{});
            nearest(s,side-a.x,{-1,0,0},{});
            if constexpr(D==3){
                nearest(s,a.z,{0,0,1},{});
                nearest(s,side-a.z,{0,0,-1},{});
            }
            auto f=encode(graph[i],s,1.f,u[i]);
            float h=m.bias+m.lag*state[i];
            for(int k=0;k<20;k++)h+=m.w[k]*tanhf(f.x[k]+m.inputBias[k]);
            state[i]=tanhf(h);
            gain[i]=1+m.history*state[i];
            dx[i]=u[i]*m.persistence;
            dx[i].y+=m.drift/(unit*1000);
        }
        for(int layer=0;layer<2;layer++){
            for(int i=0;i<n;i++)latent[i]=p[i]+dx[i];
            fill(agg.begin(),agg.end(),Sum{});
            for(auto l:links){
                int i=l.i,j=l.j;
                V d=latent[i]-latent[j];
                float d2=dot(d,d);
                if(d2>=m.reach*m.reach)continue;
                float len=sqrtf(max(1e-12f,d2));
                V axis=d/len,dv=dx[j]-dx[i];
                float wide=m.reach-len,small=max(0.f,m.near-len);
                V msg=axis*(m.pressure*small+m.align*wide*dot(dv,axis))+dv*(m.diffuse*wide);
                agg[i].x+=msg;agg[j].x+=msg*(-1.f);
                agg[i].a+=wide;agg[j].a+=wide;
            }
            for(int i=0;i<n;i++){
                V d=dx[i]+agg[i].x*(gain[i]/(1+m.band*agg[i].a));
                V q=p[i]+d;
                auto face=[&](float x,V axis){
                    float z=max(0.f,m.wall-x);
                    if(z>0){
                        float r=m.gate*z;
                        V tangent=d-axis*dot(d,axis);
                        d+=axis*(m.radial*z)+tangent*(-m.drag*r/(1+r));
                    }
                };
                face(q.x,{1,0,0});face(side-q.x,{-1,0,0});
                face(q.y,{0,1,0});face(side-q.y,{0,-1,0});
                if constexpr(D==3){face(q.z,{0,0,1});face(side-q.z,{0,0,-1});}
                dx[i]=d;
            }
        }
        for(int i=0;i<n;i++){
            p[i]+=dx[i];
            u[i]=dx[i]*m.amount;
            auto a=p[i];
            if(!(dot(a,a)<1.e7f))throw runtime_error("unstable candidate");
            *out++=a.x*unit;*out++=a.y*unit;
            if constexpr(D==3)*out++=a.z*unit;
        }
    }
}
}
extern "C" __declspec(dllexport) int predict(int dim,int n,int steps,const float* seed,const Params* w,float* out){
    try{
        if(dim==2)run<2>(n,steps,seed,*w,out);else run<3>(n,steps,seed,*w,out);
        return 0;
    }catch(...){return 1;}
}
