// Independent SI, binary64 soft-sphere DEM for the EXAMM-17 heap fixtures.
// The Python driver handles input, measurement and parallel independent runs.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

struct V {
    double x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double a)const{return {x*a,y*a,z*a};}
    V& operator+=(V b){return *this=*this+b;}
    V& operator-=(V b){return *this=*this-b;}
};
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline double sq(V a){return dot(a,a);}
inline V tangent(V a,V n){return a-n*dot(a,n);}

// First non-tensile release of a damped linear collision. The usual
// full half-period formula assumes an attractive tail during separation.
double restitution(double z){
    if(std::abs(z-1)<1.e-9)return std::exp(-2.);
    return std::exp(-2*z*(z<1?std::acos(z):std::acosh(z))/std::sqrt(std::abs(1-z*z)));
}
double ratio(double e){
    double lo=0,hi=16;
    for(int i=0;i<64;i++){
        double mid=(lo+hi)/2;
        if(restitution(mid)>e)lo=mid;else hi=mid;
    }
    return (lo+hi)/2;
}
struct Material{
    double stat,slide,roll,k,z;
};
const Material grains{.56,.448,.04,36,ratio(.2)}, bare{.42,.32,.025,52,ratio(.45)},
               mat{.85,.70,.08,14,ratio(.05)};
constexpr double gravity=9.81, floorY=-.006, skin=.001, width=.003201+skin;
constexpr double rhoVolume=1600*4*3.14159265358979323846/3;
struct Contact{
    V xi{},normal{};
};
struct Grain{
    V p{},v{},w{},f{},torque{};
    double r,m,im,inertia,ii;
    Contact bottom{};
    Grain(V p_,V v_,V q,double rad):p(p_),v(v_),w(q*(1/rad)),r(rad),
        m(rhoVolume*r*r*r),im(1/m),inertia(.4*m*r*r),ii(1/inertia){}
};
struct Edge{
    int j;
    Contact history{};
};

// Use each edge once per step. The common contact point keeps the force
// couple conservative even under finite compression. Both endpoints receive
// the same friction impulse with opposite signs and their own moment arms.
template<bool wall>
inline void contact(Grain& a,Grain* b,Contact& h,V n,double depth,const Material& c,double dt){
    double invMass=a.im+(wall?0:b->im);
    // A compliant floor is depressed under the sphere. The arm remains
    // its nominal radius, including the soft mat's deepest transients.
    double armA=wall?a.r:a.r*(1-depth/(a.r+b->r));
    double armB=wall?0:b->r*(1-depth/(a.r+b->r));
    V dv=a.v-(wall?V{}:b->v);
    double vn=dot(dv,n);
    double base=std::sqrt(c.k/invMass);
    double load=c.k*depth-2*c.z*base*vn;
    if(load<=0){h={};return;}
    V slip=dv-n*vn-cross(a.w*armA+(wall?V{}:b->w*armB),n);
    // Rotate the previous spring by the shortest rotation of its normal.
    double den=1+dot(n,h.normal);
    if(den>1.e-12)h.xi-=(n+h.normal)*(dot(h.xi,n)/den);
    else h.xi={};
    h.normal=n;
    h.xi+=slip*dt;
    double kt=.45*c.k;
    V drag=slip*(.14*base);
    V shear=h.xi*(-kt)-drag;
    if(sq(shear)>c.stat*c.stat*load*load){
        shear=shear*(c.slide*load/std::sqrt(sq(shear)));
        h.xi=(shear+drag)*(-1/kt);
    }
    V force=n*load+shear, twist=cross(shear,n);
    // Bounded rolling moment, no twisting torque. Limit a single impulse
    // to the angular momentum needed to stop relative rolling.
    V rel=tangent((wall?V{}:b->w)-a.w,n);
    double invI=a.ii+(wall?0:b->ii);
    double radius=wall?a.r:a.r*b->r/(a.r+b->r);
    double cap=c.roll*load*radius;
    double trial=1/(invI*dt);
    V roll=rel*(sq(rel)*trial*trial>cap*cap ? cap/std::sqrt(sq(rel)) : trial);
    a.f+=force;
    a.torque+=twist*armA+roll;
    if constexpr(!wall){
        b->f-=force;
        b->torque+=twist*armB-roll;
    }
}

struct Heap{
    std::vector<Grain> a;
    std::vector<V> anchor;
    std::vector<std::vector<Edge>> near;
    std::vector<Edge> scratch;
    std::vector<int> heads=std::vector<int>(1<<17,-1),link;
    Material surface,pair=grains;
    double dt, peakWall=0,peakPair=0;
    bool rebuild=true;
    explicit Heap(const Material& floorMaterial,double step):surface(floorMaterial),dt(step){}
    static unsigned cell(int x,int y,int z){
        return ((unsigned(x)&63)<<11)|((unsigned(y)&31)<<6)|(unsigned(z)&63);
    }
    // A Verlet skin bounds neighbor-list lifetime by maximum displacement.
    // Wrapped hash buckets only broaden candidate lists. Distances are open.
    void update(){
        std::fill(heads.begin(),heads.end(),-1);
        near.resize(a.size());link.resize(a.size());anchor.resize(a.size());
        for(int i=0;i<int(a.size());i++){
            V p=anchor[i]=a[i].p;
            int x=int(std::floor(p.x/width)),y=int(std::floor(p.y/width)),z=int(std::floor(p.z/width));
            auto& list=near[i];
            scratch.clear();
            for(int k=y-1;k<=y+1;k++)for(int l=x-1;l<=x+1;l++)for(int h=z-1;h<=z+1;h++)
            for(int j=heads[cell(l,k,h)];j>=0;j=link[j]){
                double cutoff=a[i].r+a[j].r+skin;
                if(sq(p-a[j].p)>cutoff*cutoff)continue;
                Edge e{j};
                for(const auto& old:list)if(old.j==j){e.history=old.history;break;}
                scratch.push_back(e);
            }
            scratch.swap(list);
            auto& top=heads[cell(x,y,z)];link[i]=top;top=i;
        }
        rebuild=false;
    }
    void tick(){
        if(rebuild)update();
        for(int i=0;i<int(a.size());i++){
            auto& g=a[i];
            g.f={0,-gravity*g.m,0};g.torque={};
            double depth=floorY+g.r-g.p.y;
            if(depth>0){
                peakWall=std::max(peakWall,depth/g.r);
                contact<true>(g,nullptr,g.bottom,{0,1,0},depth,surface,dt);
            }else g.bottom={};
            for(auto& edge:near[i]){
                Grain& b=a[edge.j];
                V d=g.p-b.p;
                double sum=g.r+b.r,d2=sq(d);
                if(d2>=sum*sum){
                    if(sq(edge.history.normal)>0)edge.history={};
                    continue;
                }
                if(d2<1.e-30)throw std::runtime_error("Coincident centres");
                double len=std::sqrt(d2);
                peakPair=std::max(peakPair,1-len/sum);
                contact<false>(g,&b,edge.history,d*(1/len),sum-len,pair,dt);
            }
        }
        for(int i=0;i<int(a.size());i++){
            auto& g=a[i];
            g.v+=g.f*(dt*g.im);
            g.w+=g.torque*(dt*g.ii);
            g.p+=g.v*dt;
            if(sq(g.p-anchor[i])>.25*skin*skin)rebuild=true;
        }
    }
    void snapshot(std::ostream& out){
        for(auto& g:a){
            V q=g.w*g.r;
            double row[]={g.p.x,g.p.y,g.p.z,g.r,g.v.x,g.v.y,g.v.z,q.x,q.y,q.z};
            for(double x:row)if(!std::isfinite(x))throw std::runtime_error("Nonfinite grain");
            out.write(reinterpret_cast<char*>(row),sizeof(row));
        }
    }
};
#ifndef DEM_TEST
int main(int argc,char** argv){
    try{
        if(argc!=8)throw std::runtime_error("dem seed.bin output.bin bare|mat Hz post_frames batches stiffness_scale");
        int hz=std::stoi(argv[4]),post=std::stoi(argv[5]),batch=std::stoi(argv[6]);
        if(hz<8000||hz%40||post<=0||batch<0)throw std::runtime_error("Bad duration or timestep");
        std::ifstream src(argv[1],std::ios::binary);
        std::ofstream out(argv[2],std::ios::binary);
        src.exceptions(std::ios::failbit|std::ios::badbit);
        out.exceptions(std::ios::failbit|std::ios::badbit);
        if(std::string(argv[3])!="mat" && std::string(argv[3])!="bare")throw std::runtime_error("Invalid floor");
        Heap h(std::string(argv[3])=="mat"?mat:bare,1./hz);
        double k=std::stod(argv[7]);
        if(!(k>0))throw std::runtime_error("Invalid stiffness multiplier");
        h.surface.k*=k;
        h.pair.k*=k;
        for(int frame=0;frame<=batch+post;frame++){
            if(frame<batch||frame==0){
                int32_t n;
                src.read(reinterpret_cast<char*>(&n),4);
                if(n<0||n>50000)throw std::runtime_error("Invalid batch size");
                for(int i=0;i<n;i++){
                    double r[10];
                    src.read(reinterpret_cast<char*>(r),sizeof(r));
                    if(r[3]<.0007||r[3]>.0016001)throw std::runtime_error("Invalid radius");
                    h.a.emplace_back(V{r[0],r[1],r[2]},V{r[4],r[5],r[6]},V{r[7],r[8],r[9]},r[3]);
                }
                h.rebuild=true;
            }
            if(frame>=batch&&(frame-batch)%20==0){
                h.snapshot(out);
                out.flush();
            }
            if(frame==batch+post)break;
            for(int i=0;i<hz/40;i++)h.tick();
        }
        std::cout.precision(15);
        std::cout<<h.peakWall<<' '<<h.peakPair<<"\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
#endif

