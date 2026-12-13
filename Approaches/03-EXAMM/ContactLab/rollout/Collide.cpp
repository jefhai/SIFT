// Closed-loop planar impacts. Reuse the exact reference law and frozen models.
#define main archivedReferenceMain
#include "../reference/Reference.cpp"
#undef main
#include "../evolution/Model.h"
#define ContactModel ShortContactModel
#include "../short/Model.h"
#undef ContactModel
#include "../gru/Inference.h"
#include <iostream>
#include <vector>

namespace {
constexpr int cases=128;
constexpr int limit=2000; // 4 ms at the reference time step
enum Method { Teacher, Examm, Gru, NormalExamm, NormalGru, Short, NormalShort, GuardShort, Methods };
const char* methodName[]={"analytic","examm","gru","analytic_n_examm_t","analytic_n_gru_t","short","analytic_n_short_t","analytic_n_short_t_slide"};
struct V {
    double x,y;
    V operator+(V q)const{return {x+q.x,y+q.y};}
    V operator-(V q)const{return {x-q.x,y-q.y};}
    V operator*(double k)const{return {x*k,y*k};}
    double norm()const{return hypot(x,y);}
};
double dot(V a,V b){return a.x*b.x+a.y*b.y;}
double cross(V a,V b){return a.x*b.y-a.y*b.x;}
struct Body {
    V p,v;
    double w,m,I;
    double energy()const{return .5*(m*dot(v,v)+I*w*w);}
    double angular()const{return m*cross(p,v)+I*w;}
};
struct Setup {
    Settings s;
    Body a,b;
    double approach,lateral,proxy;
    Setup(int id):s(127317u+id/2,id/2){
        // Only the contact parameters of Settings are used. Independent seeds
        // give new continuous coefficient combinations. No prescribed paths.
        mt19937 rng(372891u+id/2);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
        int sign=id%2?-1:1;
        proxy=id<cases/2?U(6,18):U(24,44); // micrometres for an undamped radial impact
        approach=proxy*1e-6*sqrt(s.kn/s.m);
        lateral=sign*U(.025,.34);
        double ma=mass(s.a),mb=mass(s.b);
        double shareA=mb/(ma+mb),shareB=ma/(ma+mb);
        V separation{s.a+s.b,0},relative{approach,lateral};
        // Centre of mass at rest. Spins are independent of centre slip.
        a={separation*(-shareA),relative*shareA,sign*U(-.105,.105)/s.a,ma,.4*ma*s.a*s.a};
        b={separation*shareB,relative*(-shareB),sign*U(-.105,.105)/s.b,mb,.4*mb*s.b*s.b};
    }
};
struct Outcome {
    V va{},vb{};
    double wa=0,wb=0,ratio=0,peak=0,maxP=0,maxL=0;
    int ticks=0,closed=0,overScale=0,rawNegative=0,clippedT=0,guarded=0;
    bool separated=false;
};
Outcome integrate(const Setup& initial,Method mode,const ContactGRU::Params& params){
    auto a=initial.a,b=initial.b;
    auto& s=initial.s;
    Memory memory{};
    ContactModel examm;
    ShortContactModel shortNet;
    ContactGRU::Hidden hidden{};
    Outcome result;
    const double E0=a.energy()+b.energy(),L0=a.angular()+b.angular();
    const V P0=a.v*a.m+b.v*b.m;
    for(int k=0;k<limit;k++){
        // At step zero the surfaces touch but there is no overlap.
        V d=b.p-a.p;
        double len=d.norm(),delta=s.a+s.b-len;
        require(len>max(s.a,s.b),"severe centre penetration");
        if(k>0 && delta>0){
            V normal=d*(1/len),tangent{-normal.y,normal.x};
            double armA=s.a-.5*delta,armB=s.b-.5*delta;
            double vn=dot(a.v-b.v,normal);
            double vt=dot(a.v-b.v,tangent)+armA*a.w+armB*b.w;
            ++result.closed;
            result.overScale+=delta>20e-6;
            double fn=0,ft=0;
            if(mode==Teacher){
                // Scalar xi follows the rotating tangent without a change of magnitude.
                Force f=step(s,memory,delta,vn,vt);
                fn=f.n;ft=f.t;
            }else{
                ContactGRU::Vec<11> x={s.a/.0016,s.b/.0016,s.m/.000013,delta/.000020,
                    vn,vt,s.kn/300.,s.kt/300.,s.zn/.25,s.zt/.25,s.mu};
                if(mode==Examm || mode==NormalExamm){
                    auto f=examm.step(x.data());
                    fn=f.fn*forceScale; ft=f.ft*forceScale;
                }else if(mode==Short || mode==NormalShort || mode==GuardShort){
                    auto f=shortNet.step(x.data());
                    fn=f.fn*forceScale; ft=f.ft*forceScale;
                }else{
                    auto f=ContactGRU::update(params,x,hidden);
                    fn=f[0]*forceScale;ft=f[1]*forceScale;
                }
                require(isfinite(fn) && isfinite(ft),"nonfinite neural force");
                if(mode==NormalExamm || mode==NormalGru || mode==NormalShort || mode==GuardShort)fn=s.kn*delta+s.cn*vn;
                result.rawNegative+=fn<0;
                fn=max(0.,fn);
                result.clippedT+=abs(ft)>s.mu*fn;
                ft=clamp(ft,-s.mu*fn,s.mu*fn);
                if(mode==GuardShort){
                    // Sliding-only control: an instantaneous tangential impulse
                    // can stop surface slip but cannot reverse it or add energy.
                    // This deliberately removes stored shear recoil.
                    double inv=1/s.m+armA*armA/a.I+armB*armB/b.I;
                    double stop=-vt/(inv*dt),prior=ft;
                    ft=clamp(ft,min(0.,stop),max(0.,stop));
                    result.guarded+=ft!=prior;
                    double j=ft*dt;
                    require(j*vt+.5*inv*j*j<=1e-24 && vt*(vt+inv*j)>=-1e-14,
                            "tangential impulse guard");
                }
            }
            require(fn>=0 && abs(ft)<=s.mu*fn+1e-15,"invalid applied force");
            // The action and reaction act at the same overlap midpoint.
            V impulse=(tangent*ft-normal*fn)*dt;
            a.v=a.v+impulse*(1/a.m);
            b.v=b.v-impulse*(1/b.m);
            a.w+=armA*ft*dt/a.I;
            b.w+=armB*ft*dt/b.I;
        }
        a.p=a.p+a.v*dt;
        b.p=b.p+b.v*dt;
        result.ticks=k+1;
        result.maxP=max(result.maxP,(a.v*a.m+b.v*b.m-P0).norm());
        result.maxL=max(result.maxL,abs(a.angular()+b.angular()-L0));
        double finalOverlap=s.a+s.b-(b.p-a.p).norm();
        result.peak=max(result.peak,finalOverlap);
        if(finalOverlap<=0){
            result.separated=true;
            break;
        }
    }
    require(result.closed>0,"no first contact");
    result.va=a.v;result.vb=b.v;result.wa=a.w;result.wb=b.w;
    result.ratio=(a.energy()+b.energy())/E0;
    require(isfinite(result.ratio) && result.maxP<1e-17 && result.maxL<1e-19,"conservation check");
    return result;
}
struct Aggregate {
    int n=0,ended=0,gains=0,closed=0,over=0,negative=0,clipped=0,guarded=0;
    double ratio=0,maxRatio=0,peak=0,maxP=0,maxL=0,dv=0,dw=0,dtErr=0,overlapErr=0;
    void add(const Outcome& r,const Outcome& ref){
        ++n;
        peak=max(peak,r.peak);maxP=max(maxP,r.maxP);maxL=max(maxL,r.maxL);
        closed+=r.closed;over+=r.overScale;negative+=r.rawNegative;clipped+=r.clippedT;guarded+=r.guarded;
        if(!r.separated)return;
        require(ref.separated,"analytical timeout cannot supply endpoint errors");
        ++ended;
        gains+=r.ratio>1.000001;
        ratio+=r.ratio;
        maxRatio=max(maxRatio,r.ratio);
        dv+=.5*((r.va-ref.va).norm()+(r.vb-ref.vb).norm());
        dw+=.5*(abs(r.wa-ref.wa)+abs(r.wb-ref.wb));
        dtErr+=abs(r.ticks-ref.ticks)*dt;
        overlapErr+=abs(r.peak-ref.peak);
    }
    void write(ostream& out,const char* group,const char* mode)const{
        require(ended>0,"no separated trials");
        out<<group<<','<<mode<<','<<n<<','<<ended<<','<<n-ended<<','<<gains<<','
           <<ratio/ended<<','<<maxRatio<<','<<peak*1e6<<','<<maxP<<','<<maxL<<','
           <<dv/ended<<','<<dw/ended<<','<<dtErr/ended*1e6<<','<<overlapErr/ended*1e6
           <<','<<closed<<','<<over<<','<<negative<<','<<clipped<<','<<guarded<<'\n';
    }
};
}

int main(int argc,char** argv) try {
    if(argc!=3)throw std::runtime_error("Usage: Collide.exe ../gru/weights.txt <output-directory>");
    std::ifstream weights(argv[1]);
    ContactGRU::Params params{};
    for(double& x:params)require(bool(weights>>x) && std::isfinite(x),"invalid GRU weights");
    std::string extra;
    require(!(weights>>extra),"unexpected trailing weights");
    std::filesystem::path dir(argv[2]);
    std::filesystem::create_directories(dir);
    std::ofstream details(dir/"impacts.csv",std::ios::binary),summary(dir/"summary.csv",std::ios::binary);
    for(auto stream:{&details,&summary}){
        stream->exceptions(std::ios::badbit|std::ios::failbit);
        *stream<<std::setprecision(12);
    }
    details<<"id,band,method,ra_m,rb_m,kn_N_m,kt_N_m,zn,zt,mu,proxy_um,normal_in_m_s,lateral_in_m_s,spin_a_in_rad_s,spin_b_in_rad_s,separated,elapsed_us,energy_ratio,peak_overlap_um,max_dP_kg_m_s,max_dL_kg_m2_s,vax_m_s,vay_m_s,vbx_m_s,vby_m_s,spin_a_rad_s,spin_b_rad_s,contact_steps,over20um_steps,negative_before_clamp,ft_clamps,sliding_guard_changes\n";
    summary<<"band,method,n,separated,timeouts,energy_gains,mean_energy_ratio,max_energy_ratio,peak_overlap_um,max_dP_kg_m_s,max_dL_kg_m2_s,mean_velocity_error_m_s,spin_mae_rad_s,duration_mae_us,peak_overlap_mae_um,contact_steps,over20um_steps,negative_before_clamp,ft_clamps,sliding_guard_changes\n";
    Aggregate stats[3][Methods]{};
    for(int i=0;i<cases;i++){
        Setup a(i);
        auto& s=a.s;
        int band=i<cases/2?1:2;
        Outcome reference{};
        for(int m=0;m<Methods;m++){
            auto r=integrate(a,Method(m),params);
            if(m==Teacher)reference=r;
            stats[0][m].add(r,reference);stats[band][m].add(r,reference);
            details<<i<<','<<(band==1?"lower":"higher")<<','<<methodName[m]<<','
                <<s.a<<','<<s.b<<','<<s.kn<<','<<s.kt<<','<<s.zn<<','<<s.zt<<','<<s.mu
                <<','<<a.proxy<<','<<a.approach<<','<<a.lateral<<','<<a.a.w<<','<<a.b.w
                <<','<<r.separated<<','<<r.ticks*dt*1e6<<','<<r.ratio<<','<<r.peak*1e6
                <<','<<r.maxP<<','<<r.maxL<<','<<r.va.x<<','<<r.va.y<<','<<r.vb.x<<','<<r.vb.y
                <<','<<r.wa<<','<<r.wb<<','<<r.closed<<','<<r.overScale<<','<<r.rawNegative<<','<<r.clippedT<<','<<r.guarded<<'\n';
        }
    }
    const char* labels[]={"all","lower","higher"};
    for(int b=0;b<3;b++)for(int m=0;m<Methods;m++)stats[b][m].write(summary,labels[b],methodName[m]);
    details.close();summary.close();
    return 0;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
