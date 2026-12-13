// Controlled, driven two-sphere contacts. No bed simulation or trained model.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <random>
#include <stdexcept>
#include <string>

namespace {
using namespace std;
constexpr double dt=2e-6, rho=1600., pi=3.14159265358979323846;
constexpr double forceScale=.032;
constexpr int steps=64;
constexpr double sieve[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
using Row=array<double,13>;
using Trace=array<Row,steps>;
void require(bool ok,const char* reason){if(!ok)throw runtime_error(reason);}
double radius(int j){return sqrt(sieve[j]*sieve[j+1])*.0005;}
double mass(double r){return rho*4*pi/3*r*r*r;}
struct Settings {
    double a,b,m,kn,kt,zn,zt,mu,cn,ct;
    double initial,peak,relief,speed,spinA,spinB,phase,rate;
    int load,reverse,turn,shape;
    Settings(unsigned seed,int id){
        mt19937 rng(seed);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;};
        // Balanced coverage of sieve classes in a small benchmark.
        a=radius(id%7);
        b=radius(id<7?id:(id*3+id/7)%7);
        m=mass(a)*mass(b)/(mass(a)+mass(b));
        kn=U(115,295);kt=kn*U(.42,.78);
        zn=U(.065,.19);zt=U(.018,.075);mu=U(.31,.72);
        cn=2*zn*sqrt(kn*m);ct=2*zt*sqrt(kt*m);
        initial=U(5,8)*1e-6;peak=U(12,19)*1e-6;relief=U(.12,.35);
        speed=U(.13,.49);spinA=U(.12,.33);spinB=U(-.14,.13);
        phase=U(-.6,.6);rate=U(.22,.53);
        load=21+rng()%8;reverse=5+rng()%7;turn=46+rng()%13;shape=id%4;
    }
};
struct Counts {
    int sliding=0,sticking=0,flips=0;
    double maxRatio=0,peakNormal=0,peakTangent=0;
};
struct Memory {double xi=0;};
struct Force {double n,t;bool slide;};
Force step(const Settings& s,Memory& mem,double compression,double vn,double vt){
    if(compression<=0){mem.xi=0;return {0,0,false};}
    double normal=max(0.,s.kn*compression+s.cn*vn);
    if(normal==0){mem.xi=0;return {0,0,false};}
    double xiTrial=mem.xi+vt*dt;
    double trial=-s.kt*xiTrial-s.ct*vt;
    double cap=s.mu*normal;
    double tangential=clamp(trial,-cap,cap);
    bool slide=abs(trial)>cap;
    mem.xi=slide ? -(tangential+s.ct*vt)/s.kt : xiTrial;
    return {normal,tangential,slide};
}
Trace simulate(const Settings& s,int sign,Counts& stats){
    Trace rows{};
    Memory history;
    double lastDelta=s.initial;
    int direction=0,reversals=0;
    for(int k=0;k<steps;k++){
        double u=min(1.,(k+1.)/s.load);
        double v=max(0.,(k-39.)/24.);
        double delta=s.initial+(s.peak-s.initial)*.5*(1-cos(pi*u))
                     -s.peak*s.relief*.5*(1-cos(pi*v));
        double vn=(delta-lastDelta)/dt;
        lastDelta=delta;
        double command=0;
        if(k<29){
            command=(.78+.22*sin(s.rate*k+s.phase))*min(1.,(k+1.)/4.);
            if((s.shape==1 || s.shape==3) && k<s.reverse)command*=-.55;
            if(s.shape==2 && k>21)command*=.36;
        }else if(k>35){
            command=(k<s.turn?-1.:.83)*(.9+.3*cos(s.rate*k+s.phase));
            if(s.shape==3 && k>59)command*=-1.;
        }
        // Fixed +X normal from A to B, +Y tangent and +Z spin.
        // Both surface rotations enter A minus B with the same sign.
        double drive=sign*command*s.speed;
        double centreSlip=drive*(.80+.17*cos(k*.22+s.phase));
        double omegaA=drive*s.spinA/s.a;
        double omegaB=drive*s.spinB/s.b*cos(k*.16);
        double vt=centreSlip+omegaA*(s.a-.5*delta)+omegaB*(s.b-.5*delta);
        if(command==0)vt=0; // canonical positive zero in both matched files
        int dir=(vt>0)-(vt<0);
        if(dir){
            if(direction && dir!=direction)++reversals;
            direction=dir;
        }
        Force f=step(s,history,delta,vn,vt);
        require(delta>0 && f.n>0 && abs(f.t)<=s.mu*f.n+1e-15,"active contact or friction limit");
        require(abs(f.t+s.kt*history.xi+s.ct*vt)<1e-14,"spring return mapping");
        stats.sliding+=f.slide;stats.sticking+=!f.slide;
        stats.peakNormal=max(stats.peakNormal,f.n);
        stats.peakTangent=max(stats.peakTangent,abs(f.t));
        rows[k]={s.a/.0016,s.b/.0016,s.m/.000013,delta/.000020,vn,vt,s.kn/300.,
                 s.kt/300.,s.zn/.25,s.zt/.25,s.mu,f.n/forceScale,f.t/forceScale};
        for(double d:rows[k])require(isfinite(d) && abs(d)<=1,"invalid normalized column");
    }
    require(reversals>=2,"missing reversals");stats.flips+=reversals;
    // A force-free separation must erase memory before the next encounter.
    auto detached=step(s,history,0,0,0);
    require(detached.n==0 && detached.t==0 && history.xi==0,"reset on separation");
    stats.maxRatio=max(stats.maxRatio,dt*sqrt(s.kn/s.m));
    return rows;
}
void save(const filesystem::path& path,const Trace& trace){
    ofstream out(path,ios::binary);
    out.exceptions(ios::badbit|ios::failbit);
    out<<"ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft\n"<<fixed<<setprecision(14);
    for(auto& row:trace){
        for(size_t j=0;j<row.size();j++)out<<(j?",":"")<<row[j];
        out<<'\n';
    }
    out.close();
}
void split(const filesystem::path& dir,const char* name,unsigned seed,int start,int pairs){
    Counts stats;
    double minGap=1,gapSum=0;
    for(int j=0;j<pairs;j++){
        Settings s(seed+j,start+j);
        auto left=simulate(s,1,stats),right=simulate(s,-1,stats);
        for(int k=0;k<steps;k++){
            require(left[k][11]==right[k][11] && left[k][12]==-right[k][12],"mirror symmetry");
            if(k>=29 && k<=35){
                for(int i=0;i<11;i++)require(left[k][i]==right[k][i],"mismatched stationary inputs");
            }
        }
        double gap=forceScale*abs(left[32][12]-right[32][12]);
        require(gap>1e-7,"missing stationary hysteresis");
        minGap=min(minGap,gap);gapSum+=gap;
        for(int k=0;k<2;k++){
            char file[48];snprintf(file,sizeof(file),"%s%02d.csv",name,2*j+1+k);
            save(dir/file,k?right:left);
        }
    }
    require(stats.sticking>0 && stats.sliding>0 && stats.maxRatio<.05,"contact regime or resolution");
    printf("%s histories=%d rows=%d stick=%d slide=%d reversals=%d max_dt_omega=%.6f "
           "peak_fn_mN=%.6f peak_abs_ft_mN=%.6f min_gap_mN=%.6f mean_gap_mN=%.6f\n",
           name,pairs*2,pairs*2*steps,stats.sticking,stats.sliding,stats.flips,stats.maxRatio,
           stats.peakNormal*1000,stats.peakTangent*1000,minGap*1000,gapSum*1000/pairs);
}
}
int main(int argc,char** argv) try{
    if(argc!=2)throw std::runtime_error("Usage: Reference.exe <output-directory>");
    std::filesystem::create_directories(argv[1]);
    split(argv[1],"train",91001,0,18);
    split(argv[1],"valid",92001,18,4);
    split(argv[1],"test",93001,22,4);
    return 0;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
