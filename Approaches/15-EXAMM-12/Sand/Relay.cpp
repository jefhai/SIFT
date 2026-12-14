// Recurrent particle -> carrier -> particle message passing for Sand.
// Position units inside the network are cells. Velocity units are m/s.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
using namespace std;
namespace {
struct Network {
    float persistence, drift, affine, gradient, feedback, lag, threshold;
    float shear, bulk, wallNormal, wallSlide, wallStick, memory;
    float spin, curve, traceIn, extra, pressureCoupling, active;
    float bias,loop,shearInput,compressionInput,voidInput,gateOut,affineOut,normalOut,pressureOut;
};
static_assert(sizeof(Network)==28*sizeof(float));
template<int D> using V=array<float,D>;
template<int D> using M=array<V<D>,D>;
// Smooth competitive gate between two nonnegative activations.
inline float compete(float x,float y){
    float a=x*x,b=y*y;
    return x/sqrtf(sqrtf(a*a+b*b+1e-30f));
}
template<int D> struct Particle{
    V<D> x,u;
    M<D> moment,state;
    float slack,memory;
    // Local recurrent unit. Symmetric tensor features have scalar shared
    // coefficients under rotations. A separate scalar remembers dilation.
    inline void encode(float dt_grid,const Network& m,M<D>& message){
        M<D> z{};
        float trace=0;
        for(int i=0;i<D;i++)for(int j=i;j<D;j++){
            float h=m.lag*state[i][j]+m.gradient*(moment[i][j]+moment[j][i]);
            float turn=0,square=0;
            for(int k=0;k<D;k++){
                turn+=(moment[i][k]-moment[k][i])*state[k][j]+(moment[j][k]-moment[k][j])*state[k][i];
                square+=moment[k][i]*moment[k][j];
            }
            h+=m.spin*turn+m.curve*square;
            z[i][j]=z[j][i]=h;
            if(i==j)trace+=h;
        }
        float balance=m.traceIn*trace+m.memory*slack;
        float depth=max(-balance,0.f);
        slack=max(balance,0.f);
        float norm2=1.e-20f;
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            float a=z[i][j]-(i==j?trace/D:0.f);
            z[i][j]=a;
            norm2+=a*a;
        }
        float norm=sqrtf(norm2);
        // The scalar recurrent path modulates directional, isotropic and
        // affine channels. Structural alleles admit extra input connections.
        float stateIn=m.bias+m.loop*memory+m.shearInput*(norm/(norm+.01f))
                      +m.compressionInput*(depth/(depth+.01f));
        if(int(m.active)&1)stateIn+=m.voidInput*(slack/(slack+.02f));
        memory=tanhf(stateIn);
        float keep=compete(m.threshold*(1+m.gateOut*memory)*depth,norm);
        if(int(m.active)&2)keep*=1+m.extra*(norm/(norm+depth+.01f))*(1-keep);
        float load=-depth+m.pressureCoupling*(trace+depth)*(depth/(depth+.01f));
        float affine=m.affine-m.affineOut*memory*memory;
        float shear=m.shear*(1+m.normalOut*memory);
        float bulk=m.bulk*(1+m.pressureOut*memory);
        for(int i=0;i<D;i++)for(int j=0;j<D;j++){
            float h=z[i][j]*keep+(i==j?load/D:0.f);
            state[i][j]=h;
            message[i][j]=affine*moment[i][j]/dt_grid
                -dt_grid*(shear*h+(i==j?bulk*load:0.f));
        }
    }
};
struct Node{float u[3],w;};
template<int D> struct Stencil{
    int id;
    float w[D][3],d[D][3];
    bool make(const V<D>& pos,int side){
        id=0;
        for(int k=D-1;k>=0;k--){
            float x=pos[k];
            if(!(x>=-2.f&&x<=side-5.f))return false;
            int a=int(floorf(x-.5f));
            float f=x-a;
            id=id*side+(a+3);
            w[k][0]=.5f*(1.5f-f)*(1.5f-f);
            w[k][1]=.75f-(f-1)*(f-1);
            w[k][2]=.5f*(f-.5f)*(f-.5f);
            for(int j=0;j<3;j++)d[k][j]=j-f;
        }
        return true;
    }
    template<class F> inline void visit(int side,F f) const{
        V<D> delta;
        for(int k=0;k<(D==2?1:3);k++){
            float wz=1;
            if constexpr(D==3){wz=w[2][k];delta[2]=d[2][k];}
            for(int j=0;j<3;j++){
                float wy=wz*w[1][j];delta[1]=d[1][j];
                for(int i=0;i<3;i++){
                    delta[0]=d[0][i];
                    f(id+i+side*(j+k*side),wy*w[0][i],delta);
                }
            }
        }
    }
};
struct Face{int node,k;float sign;};
template<int D> int run(int n,int steps,int layers,const float* seed,const Network& m,float* out){
    constexpr int cells=D==2?80:36,side=cells+7;
    constexpr int size=side*side*(D==2?1:side);
    constexpr float width=D==2?.8f:.6f,scale=cells/width;
    float h=.0025f*scale/layers;
    float gravity=m.drift*.4f/layers;
    vector<Node> nodes(size);
    vector<Particle<D>> p(n);
    vector<Stencil<D>> graph(n);
    vector<Face> faces;
    for(int q=0;q<size;q++)for(int k=0,j=q;k<D;k++,j/=side){
        int z=j%side-3;
        if(z<=0||z>=cells)faces.push_back({q,k,z<=0?1.f:-1.f});
    }
    for(int i=0;i<n;i++)for(int k=0;k<D;k++){
        int j=i*D+k;
        p[i].x[k]=scale*seed[n*D+j];
        p[i].u[k]=(seed[n*D+j]-seed[j])*400+(k==1?.5f*gravity*(layers-1):0);
    }
    for(int t=0;t<steps;t++){
        for(int pass=0;pass<layers;pass++){
            fill(nodes.begin(),nodes.end(),Node{});
            for(int i=0;i<n;i++){
                auto& a=p[i];auto& g=graph[i];
                if(!g.make(a.x,side))return 1;
                M<D> message;
                a.encode(h,m,message);
                g.visit(side,[&](int q,float w,const V<D>& d){
                    auto& b=nodes[q];b.w+=w;
                    for(int k=0;k<D;k++){
                        float u=a.u[k];
                        for(int j=0;j<D;j++)u+=message[k][j]*d[j];
                        b.u[k]+=w*u;
                    }
                });
            }
            for(auto& b:nodes)if(b.w>1.e-11f){
                float inv=m.persistence/b.w;
                for(int k=0;k<D;k++)b.u[k]*=inv;
                b.u[1]+=gravity;
            }
            // Face channels form part of the learned carrier messages.
            // Neither velocities nor positions get a post-step projection.
            for(auto face:faces){
                auto& b=nodes[face.node];
                float incoming=-b.u[face.k]*face.sign;
                if(incoming<=0||b.w<=1.e-11f)continue;
                float sq=1.e-20f;
                for(int k=0;k<D;k++)if(k!=face.k)sq+=b.u[k]*b.u[k];
                float ratio=1-m.wallStick*compete(m.wallSlide*incoming,sqrtf(sq));
                for(int k=0;k<D;k++)if(k!=face.k)b.u[k]*=ratio;
                b.u[face.k]+=m.wallNormal*incoming*face.sign;
            }
            for(int i=0;i<n;i++){
                auto& a=p[i];V<D> v{};M<D> fresh{};
                graph[i].visit(side,[&](int q,float w,const V<D>& d){
                    for(int k=0;k<D;k++){
                        float u=w*nodes[q].u[k];
                        v[k]+=u;
                        for(int j=0;j<D;j++)fresh[k][j]+=u*d[j];
                    }
                });
                for(int k=0;k<D;k++){
                    for(int j=0;j<D;j++)a.moment[k][j]=fresh[k][j]*(h*m.feedback);
                    a.u[k]=v[k];a.x[k]+=h*v[k];
                    if(!(fabsf(v[k])<100.f))return 1;
                }
            }
        }
        for(auto& a:p)for(float x:a.x)*out++=x/scale;
    }
    return 0;
}
}
extern "C" __declspec(dllexport) int predict(int dim,int n,int steps,int layers,
        const float* seed,const Network* w,float* out){
    return dim==2?run<2>(n,steps,layers,seed,*w,out):run<3>(n,steps,layers,seed,*w,out);
}
