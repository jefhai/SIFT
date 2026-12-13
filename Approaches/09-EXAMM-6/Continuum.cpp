// CPU material-point comparison for Sand and Sand-3D. Uses the same frozen
// wall network as the DLL, applied to occupied wall nodes in the grid.
// Domain boundaries are static. No test frames enter the simulator after
// the prescribed two seed frames.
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
struct Material{
    float elastic,friction,wall;
    int resolution,sub;
};
struct Cell{
    float v[3]{},mass=0;
};
struct State{float2 hidden{};bool active=false;};
template<int D> struct Body {
    float x[D]{},v[D]{},grad[D][D]{},stress[D][D]{};
    // Elastic left Cauchy-Green tensor minus identity, plus plastic dilation.
    // U log(S) U^T = log(F F^T)/2. Avoid per-particle eigenvectors for the
    // small-strain regime via the series for log and exp near identity.
    using M=array<array<float,D>,D>;
    M B{};
    float dilation=0;
    static M multiply(const M& a,const M& b){
        M c{};
        for(int i=0;i<D;i++)for(int j=0;j<D;j++)
            for(int k=0;k<D;k++)c[i][j]+=a[i][k]*b[k][j];
        return c;
    }
    void update(float h,const Material& m){
        M H{},T{};
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            H[i][j]=h*grad[i][j];
            T[j][i]=H[i][j];
        }
        M HB=multiply(H,B),next{};
        for(int i=0;i<D;i++)for(int j=0;j<D;j++)next[i][j]=HB[i][j]+H[i][j];
        M G=multiply(next,T);
        for(int i=0;i<D;i++)for(int j=0;j<D;j++)G[i][j]+=B[i][j]+next[i][j]+next[j][i];
        M G2=multiply(G,G), G3=multiply(G2,G), G4=multiply(G2,G2),E{};
        float trace=0;
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            E[i][j]=.5f*G[i][j]-.25f*G2[i][j]+G3[i][j]/6-.125f*G4[i][j];
            if(i==j)trace+=E[i][j];
        }
        float z=trace+dilation;
        if(!isfinite(z))throw runtime_error("Unstable integration");
        if(z>=0){
            dilation=z;
            B={};
            for(auto& row:stress)for(auto& a:row)a=0;
            return;
        }
        dilation=0;
        float norm=0;
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            float dev=E[i][j]-(i==j?z/D:0);
            norm+=dev*dev;
        }
        float cut=max(0.f,1+(1+.75f*D)*m.friction*z/sqrtf(max(norm,1e-20f)));
        trace=0;
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            E[i][j]-=cut*(E[i][j]-(i==j?z/D:0));
            if(i==j)trace+=E[i][j];
        }
        M E2=multiply(E,E), E3=multiply(E2,E), E4=multiply(E2,E2);
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            stress[i][j]=m.elastic*(2*E[i][j]+(i==j?1.5f*trace:0));
            B[i][j]=2*(E[i][j]+E2[i][j])+4.f/3*E3[i][j]+2.f/3*E4[i][j];
        }
    }
};
template<int D> struct Stencil{
    int base;
    float weight[D][3],distance[D][3];
    void make(const Body<D>& a,float inv,int size){
        base=0;
        for(int k=D-1;k>=0;k--){
            float u=a.x[k]*inv;
            int b=int(floorf(u-.5f));
            base=base*size+b+3;
            float f=u-b;
            weight[k][0]=.5f*(1.5f-f)*(1.5f-f);
            weight[k][1]=.75f-(f-1.f)*(f-1.f);
            weight[k][2]=.5f*(f-.5f)*(f-.5f);
            for(int j=0;j<3;j++)distance[k][j]=j-f;
        }
    }
    template<class F> inline void visit(int side,F op)const{
        float delta[D];
        for(int z=0;z<(D==3?3:1);z++){
            float wz=1;
            if constexpr(D==3){delta[2]=distance[2][z];wz=weight[2][z];}
            for(int j=0;j<3;j++){
                float wy=wz*weight[1][j];
                delta[1]=distance[1][j];
                for(int i=0;i<3;i++){
                    delta[0]=distance[0][i];
                    op(base+i+(j+z*side)*side,wy*weight[0][i],delta);
                }
            }
        }
    }
};
struct Boundary{int node,k,sign; State state;};
template<int D> void run(int N,int frames,istream& input,ostream& out,const Material& mat){
    constexpr float box=D==2?.8f:.6f;
    constexpr float r=D==2?.0036f:.0068f;
    const float h=.0025f/mat.sub,dx=box/mat.resolution,inv=1.f/dx;
    const int side=mat.resolution+7,count=side*side*(D==3?side:1);
    vector<Cell> grid(count);
    vector<Body<D>> p(N);
    vector<Stencil<D>> stencil(N);
    vector<Boundary> walls;
    for(int i=0;i<count;i++)for(int k=0,j=i;k<D;k++,j/=side){
        int z=j%side-3;
        if(z<=0||z>=mat.resolution)walls.push_back({i,k,z<=0?1:-1,{}});
    }
    vector<float> flat(N*D);
    for(int f=0;f<2;f++){
        input.read(reinterpret_cast<char*>(flat.data()),flat.size()*4);
        if(!input)throw runtime_error("Missing seed");
        for(int i=0;i<N;i++)for(int k=0;k<D;k++){
            float x=flat[i*D+k];
            if(!(x>=-.03f&&x<=box+.03f))throw runtime_error("Invalid seed");
            if(f)p[i].v[k]=(x-p[i].x[k])*400-(k==1?.5f*9.81f*(.0025f-h):0);
            p[i].x[k]=x;
        }
    }
    out.write(reinterpret_cast<const char*>(flat.data()),flat.size()*4);
    for(int f=0;f<frames;f++){
        for(int t=0;t<mat.sub;t++){
            fill(grid.begin(),grid.end(),Cell{});
            for(int i=0;i<N;i++){
                auto& a=p[i];auto& b=stencil[i];
                for(int k=0;k<D;k++)a.x[k]=clamp(a.x[k],-dx,box+dx);
                a.update(h,mat);b.make(a,inv,side);
                float affine[D][D];
                for(int k=0;k<D;k++)for(int j=0;j<D;j++)
                    affine[k][j]=dx*a.grad[k][j]-4*h*inv*a.stress[k][j];
                b.visit(side,[&](int q,float weight,const float* d){
                    auto& c=grid[q];
                    c.mass+=weight;
                    for(int k=0;k<D;k++){
                        float v=a.v[k];
                        for(int j=0;j<D;j++)v+=affine[k][j]*d[j];
                        c.v[k]+=weight*v;
                    }
                });
            }
            for(auto& c:grid)if(c.mass>1.e-10f){
                float scale=1.f/c.mass;
                for(int k=0;k<D;k++)c.v[k]*=scale;
                c.v[1]-=9.81f*h;
            }
            for(auto& w:walls){
                auto& c=grid[w.node];
                float closing=-c.v[w.k]*w.sign;
                if(c.mass<1.e-10f||closing<=0){w.state={};continue;}
                float q=0;
                for(int k=0;k<D;k++)if(k!=w.k)q+=c.v[k]*c.v[k];
                float slip=sqrtf(q),scale=sqrtf(.001f/r);
                float2 gain{1,1};
#ifndef UNIT_RESPONSE
                // A boundary node is already at contact. Its mass in units of
                // one particle is a local density surrogate, not a measured stress.
                gain=surfaceGains(.0025f*scale,.001f,0.f,w.k==1?float(w.sign):0.f,closing*scale,
                      slip*scale,0.f,.020f,c.mass,0.f,mat.wall,w.state.active,w.state.hidden);
                w.state.hidden={float((_Float16)w.state.hidden.x),float((_Float16)w.state.hidden.y)};
#endif
                w.state.active=true;
                // A grid node cannot close through the boundary. Correct the
                // residual restitution after canceling the incoming normal speed.
                float push=closing*(1.f+.035f*gain.x);
                float drag=min(mat.wall*push,slip*min(gain.y,1.f));
                float factor=1-drag/max(slip,1e-12f);
                for(int k=0;k<D;k++)c.v[k]*=factor;
                c.v[w.k]=w.sign*max(0.f,push-closing);
            }
            for(int i=0;i<N;i++){
                auto& a=p[i];
                for(int k=0;k<D;k++){
                    a.v[k]=0;
                    for(int j=0;j<D;j++)a.grad[k][j]=0;
                }
                stencil[i].visit(side,[&](int q,float weight,const float* d){
                    for(int k=0;k<D;k++){
                        float v=weight*grid[q].v[k];
                        a.v[k]+=v;
                        for(int j=0;j<D;j++)a.grad[k][j]+=v*d[j];
                    }
                });
                for(int k=0;k<D;k++){
                    for(int j=0;j<D;j++)a.grad[k][j]*=4.f*inv;
                    a.x[k]=clamp(a.x[k]+h*a.v[k],0.f,box);
                    if(!(abs(a.v[k])<100))throw runtime_error("Unstable integration");
                }
            }
        }
        for(int i=0;i<N;i++)for(int k=0;k<D;k++)flat[i*D+k]=p[i].x[k];
        out.write(reinterpret_cast<const char*>(flat.data()),flat.size()*4);
    }
}
int main(int argc,char** argv)try{
    if(argc!=4&&argc!=9)throw runtime_error("Continuum.exe SEED.bin OUT.bin STEPS [shear_over_rho friction wall cells substeps]");
    int frames=stoi(argv[3]);
    ifstream in(argv[1],ios::binary);ofstream out(argv[2],ios::binary);
    out.exceptions(ios::failbit|ios::badbit);
    uint32_t n=0,d=0;
    in.read(reinterpret_cast<char*>(&n),4);in.read(reinterpret_cast<char*>(&d),4);
    if(!in||!n||n>100000||frames<1||frames>350||(d!=2&&d!=3))throw runtime_error("Invalid seed");
    Material m=d==2?Material{136.038f,.5036f,.2f,80,25}:Material{136.038f,.5036f,.5f,36,25};
    if(argc==9)m={stof(argv[4]),stof(argv[5]),stof(argv[6]),stoi(argv[7]),stoi(argv[8])};
    if(!(m.elastic>0&&m.friction>=0&&m.wall>=0&&m.resolution>=8&&m.resolution<=128&&m.sub>=1&&m.sub<=64))
        throw runtime_error("Invalid material");
    if(d==2)run<2>(n,frames,in,out,m);else run<3>(n,frames,in,out,m);
    if(in.peek()!=EOF)throw runtime_error("Unexpected future states");
    out.close();
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
