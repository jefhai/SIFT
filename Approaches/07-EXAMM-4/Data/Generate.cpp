// CPU-only EXAMM-4 training data. SI, 3D, double, explicit soft-sphere DEM.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
namespace fs=std::filesystem;
constexpr double pi=3.14159265358979323846,g=9.80665,dt=2e-6,rho=1600;
constexpr int window=64,quota=24;
void require(bool ok,const string& msg){if(!ok)throw runtime_error(msg);}
struct V{
    double x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double a)const{return {a*x,a*y,a*z};}
    double sq()const{return x*x+y*y+z*z;}
};
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
ostream& operator<<(ostream& o,V v){return o<<v.x<<','<<v.y<<','<<v.z;}
// Shortest arc, then mean contact-frame twist. As in Dense3D/Reference.cpp.
V transport(V xi,V old,V n,V spin){
    V k=cross(old,n);
    double d=1+dot(old,n);
    if(d<1.e-8)throw runtime_error("abrupt contact frame reversal");
    V u=xi+cross(k,xi)+cross(k,cross(k,xi))*(1/d);
    u=u-n*dot(u,n);
    double twist=dot(spin,old+n)*(.5*dt/sqrt(2*d));
    return u*cos(twist)+cross(n,u)*sin(twist);
}
struct Grain{
    double r,m,I;
    V p,v,w,f,tau;
    Grain(double r,V p):r(r),m(rho*4*pi*r*r*r/3),I(.4*m*r*r),p(p){}
};
struct Memory{
    V n,xi;
    bool live=false,seen=false;
    int birth=0,saved=0;
};
using Sample=array<double,13>;
struct Clip{int i=0,j=0,birth=0,t=0;array<Sample,window> rows;};
struct Stream{Clip current,choice;};
double radius(int i){
    constexpr double edges[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    return .0005*sqrt(edges[i]*edges[i+1]);
}
ofstream file(fs::path p){
    ofstream s(p,ios::binary);
    s.exceptions(ios::badbit|ios::failbit);
    s<<setprecision(17);
    return s;
}
enum Kind {Dense,Hold,Pulse,Release,Roll,Tumble,Slats,Tool,Swap,Spin,Normal,Soft,Stiff,Drop,Free,Mixed,Resistance,Count};
const char* family[]={"DenseLoad","LongRest","LoadCycle","Unload","RollingSlope","Tumbling","MovingSlats","ToolSweep","NeighbourChange","SpinningImpact","NormalImpact","SoftMix","StiffMix","DropOnBed","FreeFall","MixedDensity","RollingResistance"};
struct Run{
    int kind,variant,seed,n,ticks=39000;
    mt19937 rng,selection;
    double U(double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;}
    double kn,kt,zn,zt,mu,load,width=.0068,depth=.0065,angle=0,height=0,drive=0;
    double peak=0,peakSpin=0,peakSpeed=0,maxDt=0,freeError=0;
    double roll=0,rollingWork=0,peakTorque=0;
    long long rollingPairs=0,rollingWalls=0,mixedTicks=0;
    double density(int i)const{return kind==Mixed?array<double,3>{1240,1600,1980}[(i+variant)%3]:rho;}
    long long births=0,recontacts=0,pairTicks=0,toolTicks=0,slideTicks=0;
    vector<Grain> a;
    vector<Memory> mem;
    vector<Stream> channels;
    vector<Clip> clips;
    Run(int k,int v):kind(k),variant(v),seed(410771+k*1879+v*23741),rng(seed),selection(seed^0x9e3779b9u){
        kn=U(165,255);kt=kn*U(.45,.70);zn=U(.09,.18);zt=U(.025,.072);mu=U(.38,.68);
        if(k==Soft||k==Stiff){
            kn=k==Soft?U(115,149):U(266,295);kt=kn*U(.42,.78);
            mu=k==Soft?U(.31,.4):U(.64,.72);
        }
        load=1;
        if(k==Free){
            height=array<double,4>{.005,.160,.025,.080}[v];ticks=int(.95*sqrt(2*height/g)/dt);
            for(int i=0;i<7;i++){
                double r=radius(i);
                a.emplace_back(r,V{.004*i,height+r,0});
                a.back().w={U(-90,90),0,U(-60,60)};
            }
        }else if(k==Spin||k==Normal){
            ticks=1500;
            for(int i=0;i<quota;i++){
                double ra=radius(i%7),rb=radius((i*3+i/7+v)%7);
                double speed=U(.032,.48);
                V p{0,.015,i*.006};
                a.emplace_back(ra,p);
                auto& l=a.back();
                l.v={speed/2,0,0};
                if(k==Spin){l.w={U(-110,110),U(-210,210),U(-260,260)};l.v.z=U(-.16,.16);}
                a.emplace_back(rb,p+V{ra+rb+U(2,7)*1e-6,0,0});
                auto& r=a.back();r.v={-speed/2,0,0};
                if(k==Spin){r.w={U(-95,95),U(-180,180),U(-170,170)};r.v.y=U(-.10,.10);}
            }
        }else if(k==Hold||k==Pulse||k==Release){
            // Perfectly axial, no artificial x/z restraints or gravity cancellation.
            ticks=k==Hold?500000:92300;
            load=U(3,9);
            double y=0;
            for(int i=0;i<12;i++){
                double r=radius((i*3+v)%7);
                a.emplace_back(r,V{width/2,y+r,depth/2}); y+=2*r;
            }
        }else{
            if(k==Dense)load=U(1.7,4.);
            if(k==Mixed){kn=U(160,210);kt=kn*U(.45,.70);}
            if(k==Resistance)roll=array<double,4>{.012,.065,.026,.041}[v];
            if(k==Roll||k==Resistance)angle=U(.16,.49);
            if(k==Slats||k==Tool||k==Swap||k==Tumble)drive=U(.7,1.);
            if(k==Drop){height=array<double,4>{.001,.032,.005,.017}[v];ticks=63500;}
            if(k==Tool)width=.009;
            if(k==Roll||k==Resistance)width=.012;
            for(int i=0;i<24;i++){
                double r=radius(i<7?(6-i):(rng()%5));
                double x=U(r,width-r-(k==Tool?.0018:0.)), z=U(r,depth-r);
                double y=r+(k==Slats?.0019:0.);
                for(auto& b:a){
                    double d=r+b.r, dy2=d*d-(x-b.p.x)*(x-b.p.x)-(z-b.p.z)*(z-b.p.z);
                    if(dy2>0)y=max(y,b.p.y+sqrt(dy2));
                }
                y+=U(.00003,.00017)+(i==23?height:0.);
                a.emplace_back(r,V{x,y,z});
                auto& b=a.back();
                if(k==Mixed){b.m=density(i)*4*pi*r*r*r/3;b.I=.4*b.m*r*r;}
                if(k==Roll||k==Tumble||k==Swap||k==Resistance){
                    b.w={U(-90,90),U(-50,50),U(-145,145)};
                    b.v={U(-.04,.04),U(-.03,.01),U(-.075,.075)};
                }
            }
        }
        n=int(a.size());
        mem.resize(n*(n+10));channels.resize(n*n);
    }
    Memory& memory(int i,int j){return mem[i*(n+10)+j];}
    void end(int i,int j){
        auto& h=memory(i,j);
        if(!h.live)return;
        if(j<n&&h.saved)clips.push_back(channels[i*n+j].choice);
        h={};h.seen=true;
    }
    void resolve(int i,int j,V normal,double overlap,V surface,int tick){
        auto& h=memory(i,j);auto& p=a[i];Grain* q=j<n?&a[j]:nullptr;
        if(!h.live){
            if(q){++births;recontacts+=h.seen;}
            h.live=true;h.birth=tick;
        }else h.xi=transport(h.xi,h.n,normal,p.w+(q?q->w:V{}));
        h.n=normal;
        V ra=normal*((q?.5:1.)*overlap-p.r),rb=q?normal*(q->r-.5*overlap):V{};
        V rel=p.v+cross(p.w,ra)-(q?q->v+cross(q->w,rb):surface);
        double vn=dot(rel,normal);
        V vt=rel-normal*vn;
        double m=q?p.m*q->m/(p.m+q->m):p.m;
        double cn=2*zn*sqrt(kn*m),ct=2*zt*sqrt(kt*m);
        double fn=max(0.,kn*overlap-cn*vn);
        V xi=h.xi+vt*dt,ft=xi*(-kt)-vt*ct;
        bool slide=ft.sq()>mu*mu*fn*fn;
        if(fn==0)ft=xi={};
        else if(slide){
            ft=ft*(mu*fn/sqrt(ft.sq()));
            xi=(ft+vt*ct)*(-1/kt);
        }
        if(!(fn>=0&&sqrt(ft.sq())<=mu*fn+1e-14&&overlap<p.r&&(!q||overlap<q->r)))
            throw runtime_error("force limit or excessive penetration");
        h.xi=xi;
        V force=normal*fn+ft;
        p.f=p.f+force;p.tau=p.tau+cross(ra,force);
        // Equal and opposite rolling couples. Axial spin has no rolling component.
        if(roll>0&&fn>0){
            V dw=p.w-(q?q->w:V{});
            V wr=dw-normal*dot(dw,normal);
            double speed=sqrt(wr.sq());
            if(speed>1e-10){
                double radiusEff=q?p.r*q->r/(p.r+q->r):p.r;
                double inverse=1/p.I+(q?1/q->I:0);
                double magnitude=min(roll*fn*radiusEff,speed/(inverse*dt));
                V tau=wr*(-magnitude/speed);
                if(dot(tau,wr)>0||magnitude*inverse*dt>speed*(1+1e-12))
                    throw runtime_error("invalid rolling couple");
                p.tau=p.tau+tau;
                if(q){q->tau=q->tau-tau;++rollingPairs;}else ++rollingWalls;
                rollingWork+=dot(tau,wr)*dt;
                peakTorque=max(peakTorque,magnitude);
            }
        }
        if(!q){toolTicks+=j>=n+5;return;}
        if(kind==Mixed&&density(i)!=density(j))++mixedTicks;
        q->f=q->f-force;q->tau=q->tau-cross(rb,force);
        ++pairTicks;slideTicks+=slide&&fn>0;
        peak=max(peak,overlap);maxDt=max(maxDt,dt*sqrt(kn/m));
        const int lane=(tick-h.birth)%window;
        auto& s=channels[i*n+j];
        double slip=sqrt(vt.sq());
        s.current.rows[lane]={p.r/.0016,q->r/.0016,m/13e-6,min(overlap/20e-6,2.2),
            clamp(-vn,-1.,1.),min(slip,1.),kn/300.,kt/300.,zn/.25,zt/.25,mu,
            fn/.032,(slip>1e-14?dot(ft,vt)/slip:0.)/.032};
        if(lane==window-1){
            ++h.saved;
            // A single contiguous block per physical episode. Mix births and late contacts.
            bool eligible=(i+j+variant)%3!=0;
            if(h.saved==1||(eligible&&selection()%h.saved==0)){
                s.current.i=i;s.current.j=j;s.current.birth=h.birth;s.current.t=tick+1-window;
                s.choice=s.current;
            }
        }
    }
    double extra(double t)const{
        if(kind==Hold)return load;
        if(kind==Pulse)return load*pow(sin(2*pi*t/.092),2);
        if(kind==Release)return t<.082?load:0.;
        return 0;
    }
    V motion(double t)const{
        double u=clamp((t-.020)/.052,0.,1.);
        if(kind==Slats)return V{sin(2*pi*u)*.00047, (1-cos(4*pi*u))*.00021,0}*drive;
        if(kind==Tool)return V{-(1-cos(2*pi*u))*.00185,0,0}*drive;
        return {};
    }
    void walls(int i,int tick){
        auto& b=a[i];double t=tick*dt;
        V belt{};
        if(kind==Tumble)belt=V{.16*sin(t*410),0,.14*cos(t*315)}*drive;
        if(kind==Swap)belt=V{.21*sin(t*250),0,.045*cos(t*160)}*drive;
        const V axes[]={{0,1,0},{1,0,0},{-1,0,0},{0,0,1},{0,0,-1}};
        double gap[]={b.p.y,b.p.x,width-b.p.x,b.p.z,depth-b.p.z};
        for(int k=0;k<5;k++){
            if(gap[k]<b.r)resolve(i,n+k,axes[k],b.r-gap[k],k?V{}:belt,tick);
            else end(i,n+k);
        }
        if(kind!=Slats&&kind!=Tool)return;
        V shift=motion(t),speed=(motion(t+dt)-shift)*(1/dt);
        if(kind==Slats){
            // Rounded rails parallel to z, atop a stationary catch plate.
            for(int k=0;k<3;k++){
                V d=V{b.p.x-(.001+.0024*k),b.p.y-.0013,0}-shift;
                double len=sqrt(d.sq()),delta=b.r+.0006-len;
                if(delta>0)resolve(i,n+5+k,d*(1/len),delta,speed,tick);
                else end(i,n+5+k);
            }
        }else{
            // Face of a thin vertical blade, descending to the tray base.
            double delta=b.r-(width-.0003+shift.x-b.p.x);
            if(delta>0)resolve(i,n+5,{-1,0,0},delta,speed,tick);
            else end(i,n+5);
        }
    }
    void step(int tick){
        double t=tick*dt;
        for(auto& p:a){p.f=V{sin(angle),-cos(angle),0}*(g*p.m*(kind==Dense?load:1));p.tau={};}
        a.back().f.y-=extra(t)*g*a.back().m;
        for(int i=0;i<n;i++){
            for(int j=i+1;j<n;j++){
                V d=a[i].p-a[j].p;
                double r=a[i].r+a[j].r;
                if(d.sq()>=r*r){end(i,j);continue;}
                double l=sqrt(d.sq());
                resolve(i,j,d*(1/l),r-l,{},tick);
            }
            if(kind!=Free&&kind!=Spin&&kind!=Normal)walls(i,tick);
        }
        for(auto& p:a){
            p.v=p.v+p.f*(dt/p.m);p.w=p.w+p.tau*(dt/p.I);p.p=p.p+p.v*dt;
            if(!isfinite(p.p.sq()+p.v.sq()+p.w.sq()))throw runtime_error("nonfinite state");
            peakSpeed=max(peakSpeed,p.v.sq());peakSpin=max(peakSpin,p.w.sq());
            if(kind==Free){
                double time=(tick+1)*dt;
                freeError=max(freeError,abs(p.p.y-p.r-height+.5*g*time*(time+dt)));
                if(abs(p.v.y+g*time)>1.e-10)throw runtime_error("freefall velocity");
            }
        }
    }
    void snapshot(fs::path path){
        auto o=file(path);o<<"id,r_m,m_kg,I_kg_m2,x,y,z,vx,vy,vz,wx,wy,wz\n";
        for(int i=0;i<n;i++){
            auto& b=a[i];o<<i<<','<<b.r<<','<<b.m<<','<<b.I<<','<<b.p<<','<<b.v<<','<<b.w<<'\n';
        }
    }
    int run(fs::path root,int id,ostream& manifest){
        const string split=variant==2?"valid":variant==3?"test":"train";
        char name[128];snprintf(name,sizeof(name),"%03d-%s-%s-%d",id,family[kind],split.c_str(),variant+1);
        auto path=root/name;fs::create_directories(path);
        snapshot(path/"input.csv");
        auto trace=file(path/"trajectory.csv");
        trace<<"tick,time_s,center_y_m,kinetic_J,spin_J,top_extra_weights,tool_x_m,tool_y_m,tool_z_m,pair_ticks,births,recontacts,tool_ticks\n";
        for(int s=0;s<ticks;s++){
            step(s);
            if((s+1)%(ticks/48)==0||s==ticks-1){
                double ke=0,rot=0,y=0,m=0,t=(s+1)*dt;
                for(auto& b:a){ke+=.5*b.m*b.v.sq();rot+=.5*b.I*b.w.sq();y+=b.m*b.p.y;m+=b.m;}
                trace<<s+1<<','<<t<<','<<y/m<<','<<ke+rot<<','<<rot<<','<<extra(t)<<','<<motion(t)
                     <<','<<pairTicks<<','<<births<<','<<recontacts<<','<<toolTicks<<'\n';
            }
        }
        for(int i=0;i<n;i++)for(int j=i+1;j<n;j++)end(i,j);
        snapshot(path/"final.csv");
        if(kind==Mixed||kind==Resistance){
            require(kind==Mixed?mixedTicks>0:rollingPairs>0&&rollingWalls>0&&rollingWork<0,"inactive physics");
            auto o=file(path/"materials.csv");
            o<<"id,density_kg_m3,mu_roll\n";
            for(int i=0;i<n;i++)o<<i<<','<<density(i)<<','<<roll<<'\n';
            auto stats=file(path/"physics.csv");
            stats<<"mixed_pair_ticks,rolling_pair_ticks,rolling_wall_ticks,rolling_work_J,peak_torque_Nm\n"
                 <<mixedTicks<<','<<rollingPairs<<','<<rollingWalls<<','<<rollingWork<<','<<peakTorque<<'\n';
        }
        require(kind==Free?(pairTicks==0&&freeError<1.e-10):!clips.empty(),string(name)+" empty or invalid trajectory");
        require((kind!=Slats&&kind!=Tool)||toolTicks>0,"missing tool contact");
        require(maxDt<.05,"coarse integration");
        const int available=int(clips.size());
        // Space the exported contact windows over physical time.
        sort(clips.begin(),clips.end(),[](auto& a,auto& b){return tie(a.t,a.i,a.j)<tie(b.t,b.i,b.j);});
        auto rows=file(path/"contacts.csv"),ep=file(path/"episodes.csv");
        rows<<setprecision(10)<<"pair,step,x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,x10,fn,ft\n";
        ep<<"pair,i,j,birth_tick,start_tick,end_tick_inclusive\n";
        int count=min(available,quota);
        for(int k=0;k<count;k++){
            auto& c=clips[count==1?0:k*(available-1)/(count-1)];
            ep<<k+1<<','<<c.i<<','<<c.j<<','<<c.birth<<','<<c.t<<','<<c.t+window-1<<'\n';
            for(int j=0;j<window;j++){
                rows<<k+1<<','<<j;
                for(double x:c.rows[j]){
                    if(!isfinite(x))throw runtime_error("nonfinite target");
                    rows<<','<<x;
                }
                rows<<'\n';
            }
        }
        manifest<<name<<','<<split<<','<<family[kind]<<','<<seed<<','<<variant<<','<<n<<','<<ticks<<','<<dt
                <<','<<kn<<','<<kt<<','<<zn<<','<<zt<<','<<mu<<','<<load<<','<<angle<<','<<height<<','<<drive
                <<','<<width<<','<<depth<<','<<births<<','<<recontacts<<','<<pairTicks<<','<<slideTicks<<','<<toolTicks
                <<','<<peak<<','<<sqrt(peakSpin)<<','<<sqrt(peakSpeed)<<','<<maxDt<<','<<freeError
                <<','<<available<<','<<count<<','<<count*window<<",input.csv,contacts.csv,episodes.csv,trajectory.csv,final.csv\n";
        cout<<name<<" "<<count<<" clips "<<births<<" births"<<endl;
        return count*window;
    }
};
int main(int argc,char** argv)try{
    require(argc==2,"usage: Generate.exe OUTPUT_DIRECTORY");
    fs::path dir(argv[1]);fs::create_directories(dir);
    require(!fs::exists(dir/"manifest.csv"),"choose a fresh directory");
    auto out=file(dir/"manifest.csv.partial");
    out<<"folder,split,family,seed,variant,grains,ticks,dt_s,kn,kt,zn,zt,mu,load_factor,slope_rad,gap_m,drive,width_m,depth_m,births,recontacts,pair_ticks,slide_ticks,tool_ticks,max_overlap_m,peak_spin_rad_s,peak_speed_m_s,max_dt_sqrt_kn_mred,freefall_discrete_error_m,eligible,episodes,rows,input,contacts,episode_map,trajectory,final\n";
    int sum=0,id=0;
    for(int k=0;k<Count;k++)for(int v=0;v<4;v++)sum+=Run(k,v).run(dir,++id,out);
    out.close();
    fs::rename(dir/"manifest.csv.partial",dir/"manifest.csv");
    cout<<id<<" trajectories, "<<sum<<" rows\n";
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
