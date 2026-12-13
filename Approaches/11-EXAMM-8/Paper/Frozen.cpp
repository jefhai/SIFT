// Seed-only CPU execution of the exported EXAMM - 8 network on Sand.
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include "../Train/Window.cpp"
#include "../Gate/Gate.hlsl"

// Type shims allow direct compilation of the frozen shader as C++.
using State = array<float,4>;
float3 operator*(float s,float3 a){return a*s;}
float3 tanh(float3 v){return {tanh(v.x),tanh(v.y),tanh(v.z)};}
#define inout
#define float4 State&
#include "../Motion.hlsl"
#undef float4
#undef inout

namespace {
// Same two wrapped addresses as Contacts.hlsl. Only touched cells need
// clearing each step. Coarse corner maxima include the grain itself.
constexpr int wrap=(1<<21)-1;
constexpr int offsets[]={0,1,128,129,16384,16385,16512,16513};
int address(int x,int y,int z){return (x+149*z+19667*y)&wrap;}
int corner(float3 p){
    auto at=[](float q){return int(floor(q/.004f));};
    return (at(p.x)+128*at(p.z)+16384*at(p.y))&wrap;
}
template<int D> void rollout(int n,int steps,istream& input,ostream& output){
    constexpr float nominal=D==2?.0036f:.0068f;
    constexpr float scale=.001f/nominal, width=(D==2?.8f:.6f)*scale;
    vector<float3> p(n),u(n),move(n);
    vector<float> first(n*D),flat(n*D);
    vector<State> memory(n);
    auto bytes=flat.size()*sizeof(float);
    input.read(reinterpret_cast<char*>(first.data()),bytes);
    input.read(reinterpret_cast<char*>(flat.data()),bytes);
    if(!input || input.peek()!=EOF)throw runtime_error("Expected exactly two seed frames");
    for(int i=0;i<n;i++){
        auto read=[&](const vector<float>& v){
            return float3(v[D*i],v[D*i+1],D==3?v[D*i+2]:0.f);
        };
        float3 a=read(first),b=read(flat);
        if(!isfinite(dot(a,a)) || !isfinite(dot(b,b)))throw runtime_error("Bad seed");
        p[i]=b*scale;
        u[i]=(b-a)*(scale*1000.f);
    }
    output.write(reinterpret_cast<const char*>(flat.data()),bytes);
    vector<int> head(wrap+1,-1),next(n),cellID(n),base(n);
    vector<float> activity(wrap+1);
    for(int t=0;t<steps;t++){
        for(int i=0;i<n;i++){
            float3 a=p[i];
            int k=address(bucket(a.x),bucket(a.y),bucket(a.z));
            cellID[i]=k;next[i]=head[k];head[k]=i;
            base[i]=corner(a);
            float speed=length(u[i]);
            if(speed>0)for(int o:offsets){
                auto& f=activity[(base[i]+o)&wrap];
                f=max(f,speed);
            }
        }
        for(int i=0;i<n;i++){
            float3 a=p[i];
            // Observe the nearest static face. There is no analytic response.
            Surface s{a.y,{0,1,0},{}};
            nearest(s,width-a.y,{0,-1,0},{});
            nearest(s,a.x,{1,0,0},{});
            nearest(s,width-a.x,{-1,0,0},{});
            if constexpr(D==3){
                nearest(s,a.z,{0,0,1},{});
                nearest(s,width-a.z,{0,0,-1},{});
            }
            s.distance*=1000.f;
            float nearby=0;
            for(int o:offsets)nearby=max(nearby,activity[(base[i]+o)&wrap]);
            if(!activeNode(length(u[i]),nearby,clamp(s.distance-1.f,-4.f,4.f),0.f)){
                memory[i]={};
                move[i]={};
                continue;
            }
            Graph g{};
            constexpr float span=.001f+.00206f;
            constexpr float cutoff=.001f+.001f+.00052f;
            int loX=bucket(a.x-span),hiX=bucket(a.x+span);
            int loY=bucket(a.y-span),hiY=bucket(a.y+span);
            int loZ=D==2?0:bucket(a.z-span),hiZ=D==2?0:bucket(a.z+span);
            for(int y=loY;y<=hiY;y++)for(int z=loZ;z<=hiZ;z++)for(int x=loX;x<=hiX;x++){
                for(int j=head[address(x,y,z)];j!=-1;j=next[j]){
                    if(i==j)continue;
                    float3 d=a-p[j];
                    if(dot(d,d)<cutoff*cutoff)observe(g,d*1000.f,2.f,u[j]);
                }
            }
            move[i]=network(encode(g,s,1.f,u[i]),memory[i]);
            if constexpr(D==2)move[i].z=0;
        }
        for(int i=0;i<n;i++){
            head[cellID[i]]=-1;
            for(int o:offsets)activity[(base[i]+o)&wrap]=0;
            p[i]+=move[i]*.001f;
            if(!isfinite(dot(p[i],p[i])))throw runtime_error("Nonfinite prediction");
            flat[D*i]=p[i].x/scale;
            flat[D*i+1]=p[i].y/scale;
            if constexpr(D==3)flat[D*i+2]=p[i].z/scale;
        }
        output.write(reinterpret_cast<const char*>(flat.data()),bytes);
        u.swap(move);
    }
}
}

int main(int argc,char** argv)try{
    if(argc!=4)throw runtime_error("Frozen.exe SEED PRED STEPS");
    int steps=stoi(argv[3]);
    ifstream in(argv[1],ios::binary);
    uint32_t n=0,d=0;
    in.read(reinterpret_cast<char*>(&n),4);
    in.read(reinterpret_cast<char*>(&d),4);
    if(!in||n==0||n>100000||steps<1||steps>300||(d!=2&&d!=3))throw runtime_error("Invalid request");
    ofstream out(argv[2],ios::binary);
    out.exceptions(ios::badbit|ios::failbit);
    if(d==2)rollout<2>(n,steps,in,out);
    else rollout<3>(n,steps,in,out);
    out.close();
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
