// EXAMM - 7 Sand readout. Seed-only transfer to Sand's discrete material point identities.
// One CPU process per rollout. Read exactly two seed states from evaluate.py.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
#include "../Evolution/Pair.h"
#include "../External/Model.hlsl"
#include "../Context.h"

namespace {
struct Transfer { float reach,response,feedback,wall; };
#ifdef FIT_READOUT
Transfer fitted(int){
    Transfer f;
    if(!(cin>>f.reach>>f.response>>f.feedback>>f.wall))
        throw runtime_error("Training weights unavailable");
    return f;
}
#else
#include "Fitted.h"
#endif
struct V {
    float x=0,y=0,z=0;
    float& operator[](int i){ return i==0 ? x : i==1 ? y : z; }
    V operator+(V b) const { return {x+b.x,y+b.y,z+b.z}; }
    V operator-(V b) const { return {x-b.x,y-b.y,z-b.z}; }
    V operator*(float f) const { return {x*f,y*f,z*f}; }
    float dot(V b) const { return x*b.x+y*b.y+z*b.z; }
    float sq() const {return dot(*this);}
};
struct Wall { float2 memory{}; bool live=false; };
struct Edge { int j; float2 memory; V impulse; float weight; };
struct Node { float sum=0,pressure=0,gain=1; int degree=0; };

// Relative speed change in the fitted SI system. Limit the decoder against
// the Coulomb cone and the isolated-contact elastic rebound bound.
V response(float3 out,V normal,V tangent,float approach,float slip) {
    const float jn=clamp(out.x,0.f,2.f*max(approach,0.f));
    const float jt=clamp(out.y,0.f,min(slip,max(0.f,out.z)*jn));
    return normal*jn-tangent*(jt/max(slip,1.e-12f));
}

template<int D> void rollout(int n,int horizon,istream& input,ostream& output) {
    constexpr float box=D==2?.8f:.6f,r=D==2?.0036f:.0068f,dt=.0025f;
    constexpr float diameter=2*r,ref=.001f,lengthScale=ref/r;
    constexpr float reduced=.5f*6.7020643e-6f; // sphere, 1600 kg/m^3
    const float speedScale=sqrtf(lengthScale),step=dt*speedScale;
    float3 gravity=bodyAcceleration();
    V body{gravity.x,gravity.y,D==3?gravity.z:0.f};
    Transfer f=fitted(D);
    const float cutoff=diameter*f.reach;
    vector<V> p(n),v(n),pred(n),change(n),initial(n);
    vector<Node> node(n);
    vector<array<Wall,2*D>> walls(n);
    vector<float> flat(n*D);
    auto read=[&](vector<V>& a){
        input.read(reinterpret_cast<char*>(flat.data()),flat.size()*sizeof(float));
        if(!input)throw runtime_error("Incomplete seed");
        for(int i=0;i<n;i++)for(int k=0;k<D;k++){
            float f=flat[D*i+k];
            if(!(f>=-.03f&&f<=box+.03f))throw runtime_error("Invalid initial coordinate");
            a[i][k]=f;
        }
    };
    auto write=[&](){
        for(int i=0;i<n;i++)for(int k=0;k<D;k++){
            float f=p[i][k];
            if(!isfinite(f))throw runtime_error("Nonfinite output");
            flat[D*i+k]=f;
        }
        output.write(reinterpret_cast<const char*>(flat.data()),flat.size()*sizeof(float));
    };
    read(pred); read(p);
    if(input.peek()!=EOF)throw runtime_error("Expected only two seed states");
    write();
    for(int i=0;i<n;i++)v[i]=(p[i]-pred[i])*(1.f/dt);

    const int side=int(box/cutoff)+4,plane=side*side;
    const int cells=D==2?plane:plane*side;
    array<vector<int>,2> head,link;
    for(int pass=0;pass<2;pass++){head[pass].resize(cells);link[pass].resize(n);}
    // Canonical edge ID is (i,j), i>j. Each owner stores a compact contiguous
    // range. Missing edges expire immediately, even if an old ID later returns.
    vector<int> begin(n+1),previous(n+1);
    vector<Edge> edges,prior;
    edges.reserve(n*5); prior.reserve(n*5);
    for(int frame=0;frame<horizon;frame++){
        initial=p;
        fill(node.begin(),node.end(),Node{});
        for(auto& h:head)fill(h.begin(),h.end(),-1);
        edges.clear();
        for(int i=0;i<n;i++){
            v[i]=v[i]+body*dt;
            pred[i]=p[i]+v[i]*dt;
            if(!isfinite(pred[i].sq()))throw runtime_error("Unstable prediction");
            begin[i]=int(edges.size());
            // Union of current and ballistically predicted contact graphs.
            for(int pass=0;pass<2;pass++){
                const auto& pos=pass?pred:p;
                auto cell=[&](float a){return int(clamp(a/cutoff+1,1.f,float(side-2)));};
                int key=cell(pos[i].x)+side*cell(pos[i].y)+(D==3?plane*cell(pos[i].z):0);
                for(int z=D==3?-plane:0;z<=(D==3?plane:0);z+=plane)
                for(int y=-side;y<=side;y+=side)
                for(int dx=-1;dx<=1;dx++)
                for(int j=head[pass][key+dx+y+z];j>=0;j=link[pass][j]){
                    if((pos[i]-pos[j]).sq()>cutoff*cutoff)continue;
                    V delta=p[i]-p[j];
                    if(pass && delta.sq()<=cutoff*cutoff)continue;
                    float dist=sqrtf(delta.sq()),depth=diameter-dist;
                    V normal=dist>1.e-10f?delta*(1.f/dist):V{1,0,0};
                    V rel=(v[i]-v[j])*speedScale;
                    float closing=-rel.dot(normal);
                    V tangent=rel+normal*closing;
                    float slip=sqrtf(tangent.sq());
                    float2 memory{}; bool reuse=false;
                    for(int a=previous[i];a<previous[i+1];a++){
                        if(prior[a].j==j){memory=prior[a].memory;reuse=true;break;}
                    }
                    auto out=pairImpulse(step,ref,ref,reduced,depth*lengthScale,closing,slip,
                                          220.f,121.f,.15f,.065f,.55f,reuse,memory);
                    float ratio=depth/diameter;
#ifdef UNIFORM_MESSAGES
                    float w=1.f;
#else
                    float w=messageWeight(ratio,closing,slip,fabsf(normal.y));
#endif
                    const float gate=clamp(1.f+min(0.f,ratio)/max(.001f,f.reach-1.f),0.f,1.f);
                    V impulse=response(out,normal,tangent,closing,slip)*(.5f*gate*f.response/speedScale);
                    edges.push_back({j,memory,impulse,w});
                    for(int id:{i,j}){
                        node[id].sum+=w;
                        node[id].degree++;
                        node[id].pressure+=max(0.f,ratio);
                    }
                }
                link[pass][i]=head[pass][key];
                head[pass][key]=i;
            }
        }
        begin[n]=int(edges.size());
        for(auto& a:node){
#ifdef UNIFORM_MESSAGES
            a.gain=min(1.f,2.45f/float(max(1,a.degree)));
#else
            a.gain=poolGain(a.sum,float(a.degree));
#endif
        }
        fill(change.begin(),change.end(),V{});
        for(int i=0;i<n;i++)for(int a=begin[i];a<begin[i+1];a++){
            int j=edges[a].j;
            float blend=min(1.f,edges[a].weight*min(node[i].gain,node[j].gain));
            V dv=edges[a].impulse*blend;
            change[i]=change[i]+dv;
            change[j]=change[j]-dv;
        }
        // Simultaneous impulses may overcorrect a crowded node. A single
        // common limiter preserves antisymmetry and bounds kinetic work.
        double work=0,cost=0;
        for(int i=0;i<n;i++){work+=v[i].dot(change[i]);cost+=change[i].sq();}
        float limit=cost>0?float(clamp(-2*work/cost,0.,1.)):1.f;
        for(int i=0;i<n;i++){
            v[i]=v[i]+change[i]*limit;
            for(int face=0;face<2*D;face++){
                int k=face/2;
                float sign=(face&1)?-1.f:1.f;
                float gap=sign*(p[i][k]-((face&1)?box-r:r));
                auto& wall=walls[i][face];
                float closing=-sign*v[i][k]*speedScale;
                if(gap>0 && gap*lengthScale>closing*step){wall={};continue;}
                V normal{},tangent=v[i]*speedScale;
                normal[k]=sign;tangent[k]=0;
                float slip=sqrtf(tangent.sq());
                auto out=wallResponse(step,ref,gap*lengthScale,normal.y,closing,slip,0.f,.020f,
                                      float(node[i].degree),node[i].pressure,.55f,wall.live,wall.memory);
                wall.live=true;
                v[i]=v[i]+response(out,normal,tangent,closing,slip)*(f.wall/speedScale);
            }
            p[i]=p[i]+v[i]*dt;
        }
        // Project on the expanded graph, keeping the original exclusion radius.
        for(int sweep=0;sweep<4;sweep++){
            for(int i=0;i<n;i++)for(int a=begin[i];a<begin[i+1];a++){
                int j=edges[a].j;
                V d=p[i]-p[j]; float q=d.sq();
                if(q>=diameter*diameter)continue;
                V shift=q>1.e-20f?d*(.5f*(diameter/sqrtf(q)-1.f)):V{r,0,0};
                p[i]=p[i]+shift; p[j]=p[j]-shift;
            }
            for(int i=0;i<n;i++)for(int k=0;k<D;k++){
                p[i][k]=clamp(p[i][k],r,box-r);
                if(sweep==3){
                    // A fitted skip connection mixes the constrained motion and
                    // recurrent impulse prediction. No reference enters this update.
                    float observed=(p[i][k]-initial[i][k])/dt;
                    v[i][k]+=f.feedback*(observed-v[i][k]);
                    if(p[i][k]<=r)v[i][k]=max(0.f,v[i][k]);
                    if(p[i][k]>=box-r)v[i][k]=min(0.f,v[i][k]);
                }
            }
        }
        write();
        swap(begin,previous); swap(edges,prior);
    }
}
}

int main(int argc,char**argv)try{
    if(argc<3||argc>4)throw runtime_error("Graph.exe SEED.bin PRED.bin [STEPS]");
    int frames=argc==4?stoi(argv[3]):300;
    ifstream in(argv[1],ios::binary);
    uint32_t n=0,d=0;
    in.read(reinterpret_cast<char*>(&n),4);in.read(reinterpret_cast<char*>(&d),4);
    if(!in||!n||n>100000||frames<1||frames>350||(d!=2&&d!=3))throw runtime_error("Invalid request");
    ofstream out(argv[2],ios::binary);out.exceptions(ios::failbit|ios::badbit);
    if(d==2)rollout<2>(n,frames,in,out);else rollout<3>(n,frames,in,out);
    out.close();
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
