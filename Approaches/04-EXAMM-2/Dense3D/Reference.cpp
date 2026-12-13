// CPU-only, double precision, 3D soft-sphere test. See Reference.md.
#include "../../03-EXAMM/ContactLab/resting/results/slope-5167/Model.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <random>
#include <stdexcept>
#include <vector>

namespace dense {
using namespace std;
constexpr int N=80, wallCount=5, perMs=500, tail=10*perMs;
constexpr double pi=3.14159265358979323846, dt=2e-6, g=9.80665;
constexpr double kn=220,kt=121,mu=.56,skin=.00025,width=.0082,depth=.00855,height=.0132;
struct V {
    double x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double a)const{return {x*a,y*a,z*a};}
    double sq()const{return x*x+y*y+z*z;}
};
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
double square(double x){return x*x;}
void check(bool ok,const char* reason){if(!ok)throw runtime_error(reason);}

// Shortest arc between normals followed by mean spin around the contact normal.
// This transports the vector spring. The network's own state is scalar.
V transport(V xi,V old,V n,V meanRotation){
    const V k=cross(old,n);
    double denom=1+dot(old,n);
    check(denom>1e-8,"Discontinuous contact normal");
    V v=xi+cross(k,xi)+cross(k,cross(k,xi))*(1/denom);
    v=v-n*dot(n,v);
    double twist=dot(meanRotation,old+n)/sqrt(2*denom);
    return v*cos(twist)+cross(n,v)*sin(twist);
}

struct Grain {
    V p,v,w,f,tau;
    double r=0,m=0,I=0;
};
using Pack=array<Grain,N>;
Pack pour(unsigned seed){
    mt19937 rng(seed);
    auto u=[&](){return (rng()>>8)/16777216.;};
    constexpr int numbers[]={18,16,16,14,9,5,2};
    constexpr double sieve[]={1.,1.19,1.41,1.68,2.,2.36,2.8,3.35};
    Pack a{};
    int i=0;
    // Large grains first for rejection sampling, then randomize persistent IDs.
    for(int bin=6;bin>=0;--bin)for(int j=0;j<numbers[bin];j++,i++){
        auto& b=a.at(i);
        b.r=.0005*sqrt(sieve[bin]*sieve[bin+1]);
        b.m=1600.*4*pi*b.r*b.r*b.r/3;
        b.I=.4*b.m*b.r*b.r;
        for(int k=0;;k++){
            check(k<100000,"Loose pack generation failed");
            b.p={b.r+u()*(width-2*b.r),b.r+u()*(height-2*b.r),b.r+u()*(depth-2*b.r)};
            bool valid=true;
            for(int l=0;l<i;l++)if((a[l].p-b.p).sq()<=square(b.r+a[l].r)){valid=false;break;}
            if(valid)break;
        }
    }
    check(i==N,"Size counts");
    for(int j=N-1;j>0;j--)swap(a[j],a[int((j+1)*u())]);
    return a;
}
V floorVelocity(int step){
    const double t=(step+.5-52*perMs)/(16*perMs);
    if(t<=0||t>=1)return {};
    // Smooth conveyor motion with integrated displacement 1.2 mm in X, 0.7 mm in Z.
    return V{.0012,0,.0007}*((1-cos(2*pi*t))/.016);
}

struct Memory {
    ContactModel net;
    V normal,xi;
    bool live=false,seen=false;
    void end(){if(live){net.reset();xi={};normal={};live=false;}}
};
struct Frame {
    int contacts=0,walls=0,slides=0,births=0,returns=0,losses=0;
    double overlap=0,ratio=0,sumOverlap=0,kinetic=0,spin=0,meanY=0,top=0,speed2=0,spin2=0;
};
struct Experiment {
    Pack a;
    bool learned;
    vector<Memory> memories=vector<Memory>(N*(N+wallCount));
    vector<pair<int,int>> nearby;
    array<V,N> anchor{};
    double work=0;
    Experiment(const Pack& initial,bool neural):a(initial),learned(neural){}
    Memory& memory(int i,int j){return memories[i*(N+wallCount)+j];}
    void neighbours(int step){
        bool rebuild=step==0;
        for(int i=0;i<N;i++)if((a[i].p-anchor[i]).sq()>=square(.5*skin))rebuild=true;
        if(!rebuild)return;
        nearby.clear();
        for(int i=0;i<N;i++){
            anchor[i]=a[i].p;
            for(int j=i+1;j<N;j++){
                if((a[i].p-a[j].p).sq()<square(a[i].r+a[j].r+skin)||memory(i,j).live)
                    nearby.emplace_back(i,j);
            }
        }
    }
    // n points from B to A. Both reactions are applied at the same world point.
    void resolve(int i,int j,V n,double delta,V belt,Frame& out){
        auto& h=memory(i,j);
        auto& p=a[i];
        Grain* q=j<N?&a[j]:nullptr;
        if(!h.live){
            if(q){out.births++;out.returns+=h.seen;}
            h.seen=h.live=true;
            h.net.reset();h.xi={};
        }else h.xi=transport(h.xi,h.normal,n,(p.w+(q?q->w:V{}))*(.5*dt));
        h.normal=n;
        const V armA=n*((q ? .5*delta : delta)-p.r);
        const V armB=q?n*(q->r-.5*delta):V{};
        V rel=p.v+cross(p.w,armA)-(q?q->v+cross(q->w,armB):belt);
        const double vn=dot(rel,n);
        V vt=rel-n*vn;
        const double m=q?p.m*q->m/(p.m+q->m):p.m;
        double k=kn,damp=.13*sqrt(kt*m);
        V xi=h.xi+vt*dt;
        if(learned&&q){
            const double slip=sqrt(vt.sq());
            const double x[]={p.r/.0016,q->r/.0016,m/13e-6,min(delta/20e-6,2.2),
                              clamp(-vn,-1.,1.),min(slip,1.),kn/300.,kt/300.,.15/.25,.065/.25,mu};
            const auto y=h.net.step(x);
            check(isfinite(y.fn)&&isfinite(y.ft),"Invalid genome output");
            k=205+180*y.fn;
            if(slip>1e-7){
                double desired=.032*y.ft+kt*dot(xi,vt)/slip;
                damp=clamp(-desired/slip,.5*damp,1.5*damp);
            }
        }
        const double fn=max(0.,k*delta-.30*sqrt(k*m)*vn);
        V ft=xi*(-kt)-vt*damp;
        const double limit=mu*fn;
        bool slide=ft.sq()>square(limit);
        if(fn==0){ft={};xi={};}
        else if(slide){
            ft=ft*(limit/sqrt(ft.sq()));
            xi=(ft+vt*damp)*(-1./kt);
        }
        h.xi=xi;
        const V force=n*fn+ft;
        p.f=p.f+force;
        p.tau=p.tau+cross(armA,force);
        if(q){
            q->f=q->f-force;
            q->tau=q->tau-cross(armB,force);
            out.contacts++;
            out.slides+=int(slide&&fn>0);
            out.overlap=max(out.overlap,delta);
            out.ratio=max(out.ratio,delta/(p.r+q->r));
            out.sumOverlap+=delta;
        }else{
            ++out.walls;
            work+=dot(force,belt)*dt;
        }
    }
    Frame tick(int step){
        neighbours(step);
        Frame out;
        for(auto& p:a){p.f={0,-g*p.m,0};p.tau={};}
        for(auto [i,j]:nearby){
            const V d=a[i].p-a[j].p;
            const double rr=a[i].r+a[j].r;
            if(d.sq()>=rr*rr){
                auto& h=memory(i,j);
                if(h.live){h.end();++out.losses;}
                continue;
            }
            const double l=sqrt(d.sq());
            check(l>max(a[i].r,a[j].r),"Excessive penetration between grains");
            resolve(i,j,d*(1/l),rr-l,{},out);
        }
        if((step+1)%perMs==0){
            // Check the accelerated neighbour search and lifecycle independently.
            for(int i=0;i<N;i++)for(int j=i+1;j<N;j++){
                bool touching=(a[i].p-a[j].p).sq()<square(a[i].r+a[j].r);
                check(memory(i,j).live==touching,"Incorrect contact identity");
            }
        }
        const V belt=floorVelocity(step);
        constexpr V normals[]={{0,1,0},{1,0,0},{-1,0,0},{0,0,1},{0,0,-1}};
        for(int i=0;i<N;i++){
            const auto& p=a[i];
            const double gap[]={p.p.y,p.p.x,width-p.p.x,p.p.z,depth-p.p.z};
            for(int j=0;j<wallCount;j++){
                if(gap[j]>=p.r)memory(i,N+j).end();
                else{
                    check(gap[j]>0,"Grain escaped box");
                    resolve(i,N+j,normals[j],p.r-gap[j],j==0?belt:V{},out);
                }
            }
        }
        for(auto& p:a){
            p.v=p.v+p.f*(dt/p.m);
            p.w=p.w+p.tau*(dt/p.I);
            p.p=p.p+p.v*dt;
            check(isfinite(p.p.sq()+p.v.sq()+p.w.sq()),"Nonfinite state");
            out.kinetic+=.5*p.m*p.v.sq()+.5*p.I*p.w.sq();
            out.spin+=.5*p.I*p.w.sq();
            out.meanY+=p.p.y/N;
            out.top=max(out.top,p.p.y+p.r);
            out.speed2+=p.v.sq()/N;
            out.spin2+=p.w.sq()/N;
        }
        return out;
    }
};

void run(unsigned seed,const Pack& initial,bool learned,int steps,ostream& csv,ostream& trace){
    const auto start=chrono::steady_clock::now();
    Experiment sim(initial,learned);
    const char* name=learned?"genome947":"analytical";
    Frame last;
    int first=0,recontacts=0,lost=0,peak=0,tailChanges=0;
    long long evals=0,slides=0;
    double maxOverlap=0,maxRatio=0,maxKE=0,release=0,tailKE=0,tailV2=0,tailW2=0,tailPairs=0,tailOverlap=0;
    double energy0=0;
    for(auto& p:initial)energy0+=p.m*g*p.p.y;
    for(int step=0;step<steps;step++){
        last=sim.tick(step);
        auto& f=last;
        first+=f.births-f.returns;recontacts+=f.returns;lost+=f.losses;
        check(first+recontacts-lost==f.contacts,"Unbalanced pair lifecycle");
        evals+=f.contacts;slides+=f.slides;
        maxOverlap=max(maxOverlap,f.overlap);maxRatio=max(maxRatio,f.ratio);
        peak=max(peak,f.contacts);maxKE=max(maxKE,f.kinetic);
        if(step+1==68*perMs)release=f.kinetic;
        if(step>=steps-tail){
            tailV2+=f.speed2/tail;tailW2+=f.spin2/tail;
            tailKE+=f.kinetic/tail;
            tailPairs+=f.contacts;tailOverlap+=f.sumOverlap;
            tailChanges+=f.births+f.losses;
        }
        if((step+1)%perMs==0)
            trace<<seed<<','<<name<<','<<(step+1)/perMs<<','<<f.kinetic*1e6<<','<<f.spin*1e6<<','
                 <<f.contacts<<','<<f.walls<<','<<f.slides<<','<<first<<','<<recontacts<<','<<lost<<','
                 <<f.overlap*1e6<<','<<f.ratio*100<<','<<f.meanY*1e3<<','<<f.top*1e3<<','<<sim.work*1e6<<'\n';
    }
    check(first>N && recontacts && lost && tailPairs>0,"Insufficient packing activity");
    double elapsed=chrono::duration<double>(chrono::steady_clock::now()-start).count();
    const bool quiet=sqrt(tailV2)<.001 && sqrt(tailW2)<1.;
    csv<<seed<<','<<name<<','<<N<<','<<steps<<','<<dt*1e6<<','<<energy0*1e6<<','<<sim.work*1e6<<','
       <<maxKE*1e6<<','<<release*1e6<<','<<last.kinetic*1e6<<','<<last.spin*1e6<<','<<tailKE*1e6<<','
       <<sqrt(tailV2)*1e3<<','<<sqrt(tailW2)<<','<<last.meanY*1e3<<','<<last.top*1e3<<','
       <<peak<<','<<last.contacts<<','<<last.walls<<','<<evals<<','<<first<<','<<recontacts<<','<<lost<<','
       <<slides<<','<<maxOverlap*1e6<<','<<maxRatio*100<<','<<tailPairs/tail<<','<<tailOverlap*1e6/tailPairs
       <<','<<tailChanges<<','<<int(quiet)<<','<<elapsed<<'\n';
    csv.flush();trace.flush();
    printf("%u %-10s final_KE_uJ=%.6g spin_uJ=%.6g pairs=%d recontacts=%d tail_mm_s=%.4g quiet=%d time=%.3fs\n",
           seed,name,last.kinetic*1e6,last.spin*1e6,last.contacts,recontacts,1e3*sqrt(tailV2),int(quiet),elapsed);
    fflush(stdout);
}

void controls(){
    V a{1,0,0},b{0,1,0},c{0,0,1};
    check((transport(b,a,c,{})-b).sq()<1e-24,"Shortest arc");
    check((transport(c,a,a,a*(pi/2))+b).sq()<1e-24,"Twist");
    check((transport(c,a,c,cross(a,c)*.1)+a).sq()<1e-24,"Tangency");
    // Oblique pair test, with no gravity or walls, about an arbitrary origin.
    auto pack=pour(71);
    auto& p=pack[0];auto& q=pack[1];
    V n=V{1,2,3}*(1/sqrt(14.));
    p.p=q.p+n*(p.r+q.r-4e-6);
    p.v={.1,-.04,.02};q.w={15,-3,2};
    for(bool neural:{false,true}){
        Experiment e(pack,neural);Frame f;
        e.resolve(0,1,n,4e-6,{},f);
        auto& A=e.a[0];auto& B=e.a[1];
        V torque=cross(A.p,A.f)+cross(B.p,B.f)+A.tau+B.tau;
        check((A.f+B.f).sq()==0 && torque.sq()<1e-30 && A.tau.sq()>0,"Pair balance");
        auto& h=e.memory(0,1);
        const V force=A.f;
        for(int i=0;i<6;i++)e.resolve(0,1,n,4e-6,{},f);
        h.end();A.f={};B.f={};
        e.resolve(0,1,n,4e-6,{},f);
        check((A.f-force).sq()==0&&f.returns==1,"Contact failed to reset");
    }
}
} // namespace dense

int main(int argc,char** argv)try{
    using namespace dense;
    using namespace std;
    check(argc==2||argc==3,"Usage: Reference.exe FRESH_OUTPUT_DIRECTORY [duration_ms]");
    int ms=argc==3?stoi(argv[2]):100;
    check(ms>=100 && ms<=1000,"Duration must be 100 to 1000 ms");
    controls();
    filesystem::path output(argv[1]);
    check(filesystem::create_directories(output),"Use a new output folder");
    ofstream csv(output/"summary.csv"),trace(output/"history.csv");
    for(auto* f:{&csv,&trace}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(12);}
    csv<<"seed,model,grains,steps,dt_us,initial_potential_uJ,floor_work_uJ,peak_ke_uJ,release_ke_uJ,"
          "final_ke_uJ,final_spin_uJ,tail_ke_uJ,tail_rms_mm_s,tail_spin_rad_s,mean_height_mm,top_mm,"
          "peak_pairs,final_pairs,final_walls,pair_evals,first_pairs,recontacts,losses,sliding_evals,"
          "peak_overlap_um,peak_overlap_pct,tail_pairs,tail_overlap_um,tail_changes,quiet,seconds\n";
    trace<<"seed,model,time_ms,ke_uJ,spin_uJ,pairs,walls,sliding,first_pairs,recontacts,losses,"
            "max_overlap_um,max_overlap_pct,mean_height_mm,top_mm,floor_work_uJ\n";
    for(unsigned seed:{1597U,4187U,9281U}){
        auto pack=pour(seed);
        run(seed,pack,false,ms*perMs,csv,trace);
        run(seed,pack,true,ms*perMs,csv,trace);
    }
    return 0;
}catch(const std::exception& e){fprintf(stderr,"Reference FAILED: %s\n",e.what());return 1;}
