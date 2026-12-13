// Transfer the frozen surface decoder to the column-collapse datasets.
// Seed-only CPU research backend. One identity per MPM sample. The native
// D3D player uses a different grain integrator and is benchmarked separately.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>
#include <string>
#include <stdexcept>
using namespace std;
struct float2{float x,y;};
float2 operator+(float a,float2 b){return {a+b.x,a+b.y};}
float2 operator*(float2 a,float2 b){return {a.x*b.x,a.y*b.y};}
#include "Frozen.inc"
struct V{
    float x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(float k)const{return {x*k,y*k,z*k};}
    V& operator+=(V b){return *this=*this+b;}
    V& operator-=(V b){return *this=*this-b;}
    float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    float sq()const{return dot(*this);}
    float& operator[](int i){return i==0?x:i==1?y:z;}
};
V cap(V a,float k){float q=a.sq();return q>k*k?a*(k/sqrtf(q)):a;}
struct Wall {float2 memory{};bool live=false;};
struct Pair {int i,j;};
template<int D> void simulate(int N,int frames,istream& input,ostream& out){
    constexpr float box=D==2?.8f:.6f,r=D==2?.0036f:.0068f;
    constexpr float dt=.0025f,g=9.81f,mu=.38f,diameter=2*r;
    // Froude similarity scales the reference length to a 1 mm grain.
    // The network only operates on this normalized local contact.
    constexpr float scale=.001f/r;
    float uScale=sqrtf(scale),step=dt*uScale;
    constexpr float cell=diameter*1.25f;
    constexpr int side=int(box/cell)+4,layer=side*side;
    vector<int> grid(D==2?layer:layer*side,-1),link(N),degree(N);
    vector<V> p(N),v(N),pred(N),d(N),old(N);
    vector<float> pressure(N);
    vector<array<Wall,2*D>> history(N);
    vector<Pair> pairs;pairs.reserve(9*N);
    vector<float> flat(D*N);
    auto read=[&](vector<V>& a){
        input.read(reinterpret_cast<char*>(flat.data()),flat.size()*sizeof(float));
        if(!input)throw runtime_error("Incomplete seed");
        for(int i=0;i<N;i++)for(int k=0;k<D;k++){
            float f=flat[D*i+k];
            if(!(f>=-.03f&&f<=box+.03f))throw runtime_error("Seed outside box");
            a[i][k]=f;
        }
    };
    auto write=[&](){
        for(int i=0;i<N;i++)for(int k=0;k<D;k++){
            if(!isfinite(p[i][k]))throw runtime_error("Nonfinite prediction");
            flat[D*i+k]=p[i][k];
        }
        out.write(reinterpret_cast<const char*>(flat.data()),flat.size()*sizeof(float));
    };
    read(old);read(p);write();
    for(int i=0;i<N;i++)v[i]=(p[i]-old[i])*(1/dt);
    for(int frame=0;frame<frames;frame++){
        fill(grid.begin(),grid.end(),-1);
        pairs.clear();
        for(int i=0;i<N;i++){
            v[i].y-=g*dt;
            V a=pred[i]=p[i]+v[i]*dt;
            auto index=[](float h){return clamp(int(h/cell)+1,1,side-2);};
            int key=index(a.x)+side*index(a.y)+(D==3?layer*index(a.z):0);
            for(int z=(D==3?-layer:0);z<=(D==3?layer:0);z+=layer)
            for(int y=-side;y<=side;y+=side)
            for(int x=-1;x<=1;x++){
                for(int j=grid[key+x+y+z];j!=-1;j=link[j]){
                    if((a-pred[j]).sq()<cell*cell)pairs.push_back({i,j});
                }
            }
            link[i]=grid[key];grid[key]=i;
        }
        fill(degree.begin(),degree.end(),0);
        fill(pressure.begin(),pressure.end(),0.f);
        for(auto [i,j]:pairs){
            float q=(p[i]-p[j]).sq();
            if(q<diameter*diameter*1.3225f){degree[i]++;degree[j]++;}
            if(q<diameter*diameter){
                float b=1-sqrtf(q)/diameter;
                pressure[i]+=b;pressure[j]+=b;
            }
        }
        // Per-face recurrent memory lives only while the particle is in
        // contact. Projection remains active for the unit-gain control.
        for(int i=0;i<N;i++)for(int face=0;face<2*D;face++){
            int k=face/2;
            float sign=(face&1)?-1.f:1.f;
            float boundary=(face&1)?box-r:r;
            auto& w=history[i][face];
            if((pred[i][k]-boundary)*sign>0){w={};continue;}
            float gap=(p[i][k]-boundary)*sign*scale;
            float closing=-v[i][k]*sign*uScale;
            V tangent=v[i];tangent[k]=0;
            float slip=sqrtf(tangent.sq())*uScale;
            float2 gain{1,1};
#ifndef UNIT_RESPONSE
            gain=surfaceGains(step,.001f,gap,k==1?sign:0.f,closing,slip,0.f,.020f,
                              float(degree[i]),pressure[i],mu,w.live,w.memory);
            w.memory={float((_Float16)w.memory.x),float((_Float16)w.memory.y)};
#endif
            w.live=true;
            float depth=max(0.f,-gap);
            float push=max(0.f,1.035f*closing+.10f*depth/step)*gain.x;
            push=min(push,max(0.f,closing+sqrtf(closing*closing+220.f*depth*depth/6.7020643e-6f)));
            v[i][k]+=sign*push/uScale;
            v[i]-=tangent*(min(mu*push,slip/3.5f*gain.y)/max(slip,1.e-8f));
            pred[i][k]=boundary;
        }
        // Jacobi sweeps on compact neighbours. Only the per-step contact
        // decoder is recurrent. There are no observations beyond the seed.
        old=pred;
        for(int it=0;it<4;it++){
            fill(d.begin(),d.end(),V{});
            fill(degree.begin(),degree.end(),0);
            for(auto [i,j]:pairs){
                V delta=pred[i]-pred[j];
                float q=delta.sq();
                if(q>=diameter*diameter)continue;
                float dist=sqrtf(max(q,1.e-18f));
                V norm=delta*(1.f/dist);
                float overlap=diameter-dist;
                V relative=(pred[i]-p[i])-(pred[j]-p[j]);
                V shift=(norm*overlap-cap(relative-norm*norm.dot(relative),.48f*overlap))*.5f;
                d[i]+=shift;d[j]-=shift;degree[i]++;degree[j]++;
            }
            for(int i=0;i<N;i++){
                pred[i]+=d[i]*min(.92f,3.f/max(1,degree[i]));
                for(int k=0;k<D;k++)pred[i][k]=clamp(pred[i][k],r,box-r);
            }
        }
        for(int i=0;i<N;i++){
            v[i]+= (pred[i]-old[i])*(.85f/dt);
            for(int k=0;k<D;k++){
                if(pred[i][k]<=r)v[i][k]=max(v[i][k],0.f);
                if(pred[i][k]>=box-r)v[i][k]=min(v[i][k],0.f);
            }
            if(degree[i])v[i]=v[i]*.991f;
            p[i]=pred[i];
        }
        write();
    }
}
int main(int argc,char**argv)try{
    if(argc<3||argc>4)throw runtime_error("Paper.exe SEED.bin OUT.bin [STEPS]");
    int frames=argc==4?stoi(argv[3]):300;
    ifstream in(argv[1],ios::binary);
    ofstream out(argv[2],ios::binary);out.exceptions(ios::failbit|ios::badbit);
    uint32_t n=0,d=0;
    in.read(reinterpret_cast<char*>(&n),4);in.read(reinterpret_cast<char*>(&d),4);
    if(!in||!n||n>100000||frames<1||frames>350||(d!=2&&d!=3))throw runtime_error("Invalid request");
    if(d==2)simulate<2>(n,frames,in,out);else simulate<3>(n,frames,in,out);
    if(in.peek()!=EOF)throw runtime_error("Expected exactly two initial states");
    out.close();
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
