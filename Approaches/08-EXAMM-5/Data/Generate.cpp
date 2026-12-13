// Independent local DEM reference for EXAMM - 5. SI units throughout.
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
constexpr double pi=3.14159265358979323846,g=9.80665;
void require(bool yes,const string& message){if(!yes)throw runtime_error(message);}
ofstream csv(const fs::path& p,const char* heading,int digits=11){
    ofstream s(p,ios::binary);s.exceptions(ios::badbit|ios::failbit);
    s<<setprecision(digits)<<heading<<'\n';return s;
}
struct V{
    double x=0,y=0,z=0;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double a)const{return {a*x,a*y,a*z};}
    double sq()const{return x*x+y*y+z*z;}
    double len()const{return sqrt(sq());}
    V unit()const{return *this*(1./len());}
};
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
V tangent(V v,V n){return v-n*dot(v,n);}
ostream& operator<<(ostream& o,V v){return o<<v.x<<','<<v.y<<','<<v.z;}
V carry(V v,V old,V n,V spin,double h){
    // Shortest arc and then mean twist about the contact normal.
    V k=cross(old,n);
    double d=1+dot(old,n);
    require(d>1e-7,"Frame flip");
    V u=tangent(v+cross(k,v)+cross(k,cross(k,v))*(1/d),n);
    double a=.5*h*dot(spin,old+n)/sqrt(2*d);
    return u*cos(a)+cross(n,u)*sin(a);
}
double radius(int k){
    constexpr double edges[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    return .0005*sqrt(edges[k]*edges[k+1]);
}
struct Grain{
    double r,m,I,density;
    V p,v,w,f,tau;
    Grain(double radius,double rho,V x):r(radius),m(rho*4*pi*r*r*r/3),I(.4*m*r*r),density(rho),p(x){}
};
struct History{
    bool active=false,seen=false;
    V n,xi;
    double birth=0;
};
struct Edge{
    int i,j;
    V n,surface;
    double depth;
};
struct Accum{
    double jn=0,jt=0,js=0,peak=0,work=0;
    V J,L1,L2,n,t;
    bool started=false;
    int births=0,ends=0,active=0;
};
struct Record{
    int i,j,frame,tag=0,step=0;
    double ra,rb,red,depth,approach,slip;
    V n,t,xi,wi,wj;
    bool connected;
    Accum a;
};
struct Balance{
    double work=0,internal=0,body=0,numerical=0,roll=0,walls=0,external=0;
    int births=0,returns=0,tool=0,ends=0;
};
enum Kind{Impact,Spin,Fast,Rest,Pulse,Dense,Change,Slat,Rail,Corner,Surface,Count};
const char* family[]={"NormalImpact","SpinningImpact","FastSpin","LoadedRest","LoadRelease","DensePocket","NeighbourChange","SlatEdge","SlopingRail","ScoopCorner","FreeSurface"};
constexpr int walls=8;
struct Patch{
    int kind,seed,n,steps,frames,division,variant;
    double kn,kt,zn,zt,mu,roll,load,drive,phase,dt,h,time=0,width=.0056,depth=.0048;
    double peak=0,maxScale=0;
    vector<Grain> b;
    vector<History> springs;
    vector<Accum> sums;
    Balance bal;
    mt19937 rng;
    double U(double a,double z){return a+(z-a)*(rng()>>8)/16777216.;}
    void add(double r,V x){b.emplace_back(r,variant==0?1600.:U(1200.,1980.),x);}
    int key(int i,int j)const{return i*(n+walls)+j;}
    bool isolated()const{return kind<=Fast;}
    bool column()const{return kind==Rest||kind==Pulse;}
    Patch(int k,int v,int div):kind(k),seed(92131+14387*k+6353*v+281*div),
             steps((1042+div-1)/div),frames(isolated()?6:16),division(div),variant(v),
             dt(1./(480*div)),h(dt/steps),rng(seed){
        kn=v?U(145,280):220;kt=v?kn*U(.42,.72):121;
        zn=v?U(.075,.19):.15;zt=v?U(.028,.083):.065;
        mu=v?U(.31,.7):.56;roll=v?U(.006,.048):.016;
        drive=U(.65,1.15);load=U(2,8);phase=U(-.45,.45);
        if(isolated()){
            for(int z=0;z<12;z++){
                double a=radius(rng()%7),r=radius(rng()%7);
                double speed=kind==Fast?U(.55,1.22):U(.026,.49);
                double gap=U(.02,.90)*speed*dt;
                V p{0,.012,.014*z};
                add(a,p);add(r,p+V{a+r+gap,0,0});
                auto& l=b[2*z];auto& q=b[2*z+1];
                l.v={speed*.5,0,0};q.v={-speed*.5,0,0};
                if(k!=Impact){
                    double spin=kind==Fast?490.:225.;
                    l.w={U(-spin,spin),U(-spin,spin),U(-spin,spin)};
                    q.w={U(-spin,spin),U(-spin,spin),U(-spin,spin)};
                    l.v.y=U(-.32,.32)*speed;q.v.z=U(-.24,.24)*speed;
                }
            }
        }else if(column()){
            for(int i=0;i<6;i++)add(radius(rng()%7),{width*.5,0,depth*.5});
            // Initialize a column in static equilibrium by summing all loads above each contact.
            double weight=load*g*b.back().m;array<double,6> d{};
            for(int i=5;i>=0;i--){weight+=b[i].m*g;d[i]=weight/kn;}
            for(int i=0;i<6;i++)
                b[i].p.y=(i?b[i-1].p.y+b[i-1].r:0.)+b[i].r-d[i];
        }else{
            for(int i=0;i<11;i++){
                double r=radius(1+(rng()%5));
                double x=U(r,width-r-(k==Rail||k==Corner?.001:0.)),z=U(r,depth-r);
                double y=r+(k==Slat?.0016:0.);
                for(auto& a:b){
                    double R=a.r+r,dy=R*R-pow(a.p.x-x,2)-pow(a.p.z-z,2);
                    if(dy>0)y=max(y,a.p.y+sqrt(dy));
                }
                add(r,{x,y+U(.00001,.00007),z});
            }
        }
        n=int(b.size());springs.resize(n*(n+walls));sums.resize(springs.size());
    }
    V tool(double t)const{
        if(t<=0||(kind!=Slat&&kind!=Rail&&kind!=Corner))return {};
        double u=clamp(t/(frames*dt),0.,1.);
        double wave=sin(pi*u);
        return V{-.00092*wave*wave,.00034*sin(2*pi*u)*wave,.00033*sin(2*pi*u+phase)*wave}*drive;
    }
    V body(int i)const{
        double f=kind==Dense?load:1.;
        if(column()&&i==n-1&&(kind==Rest||time<.25*frames*dt))f+=load;
        return {0,-g*b[i].m*f,0};
    }
    template<class F> void geometry(F&& visit)const{
        V shift=tool(time),speed=(tool(time+h)-shift)*(1/h);
        for(int i=0;i<n;i++){
            const auto& a=b[i];
            for(int j=i+1;j<n;j++){
                V d=a.p-b[j].p;
                double r=a.r+b[j].r;
                if(d.sq()<r*r){double l=d.len();visit(Edge{i,j,d*(1/l),{},r-l});}
                else if(springs[key(i,j)].active)visit(Edge{i,j,{},{},0});
            }
            if(isolated())continue;
            auto wall=[&](int k,V axis,double distance,V vel=V{}){
                if(distance<a.r||springs[key(i,n+k)].active)visit(Edge{i,n+k,axis,vel,a.r-distance});
            };
            wall(0,{0,1,0},a.p.y,kind==Change?V{.23*cos(400*time),0,.12*sin(333*time)}:V{});
            wall(1,{1,0,0},a.p.x);
            if(kind==Rail||kind==Corner){
                V normal=V{-1,.16,0}.unit();
                wall(2,normal,dot(a.p-V{width-.0009,0,0}-shift,normal),speed);
            }else wall(2,{-1,0,0},width-a.p.x);
            wall(3,{0,0,1},a.p.z);
            if(kind==Corner)wall(4,{0,0,-1},depth+shift.z-a.p.z,speed);
            else wall(4,{0,0,-1},depth-a.p.z);
            if(kind==Slat)for(int k=0;k<3;k++){
                V d=V{a.p.x-(.0007+.002*k),a.p.y-.00072,0}-V{shift.x,shift.y,0};
                wall(5+k,d.unit(),d.len()-.00064,speed);
            }
        }
    }
    void resolve(Edge e,int frame,ostream* events){
        int id=key(e.i,e.j);
        auto& s=springs[id];auto& z=sums[id];auto& a=b[e.i];
        Grain* q=e.j<n?&b[e.j]:nullptr;
        auto mark=[&](int birth){
            if(events)*events<<frame<<','<<time<<','<<e.i<<','<<e.j<<','<<birth<<','<<s.birth<<'\n';
        };
        if(e.depth<=0){
            if(s.active){mark(0);s.active=false;s.xi={};z.ends++;if(q)bal.ends++;}
            return;
        }
        V N=e.n,spin=a.w+(q?q->w:V{});
        if(!s.active){
            if(q){bal.births++;bal.returns+=s.seen;}
            ++z.births;s.active=s.seen=true;s.birth=time;mark(1);
        }else s.xi=carry(s.xi,s.n,N,spin,h);
        s.n=N;
        V ai=N*((q?.5:1.)*e.depth-a.r),aj=q?N*(q->r-.5*e.depth):V{};
        V rel=a.v+cross(a.w,ai)-(q?q->v+cross(q->w,aj):e.surface);
        double vn=dot(rel,N),m=q?a.m*q->m/(a.m+q->m):a.m;
        V vt=tangent(rel,N);
        double fn=max(0.,kn*e.depth-2*zn*sqrt(kn*m)*vn),ct=2*zt*sqrt(kt*m);
        V xi=s.xi+vt*h,ft=xi*(-kt)-vt*ct;
        if(fn==0)ft=xi={};
        else if(ft.sq()>mu*mu*fn*fn){
            ft=ft*(mu*fn/ft.len());xi=(ft+vt*ct)*(-1/kt);
        }
        s.xi=xi;
        V F=N*fn+ft,wr=tangent(a.w-(q?q->w:V{}),N),torque{};
        if(wr.sq()>1e-20){
            double R=q?a.r*q->r/(a.r+q->r):a.r,invI=1/a.I+(q?1/q->I:0.);
            torque=wr*(-min(roll*fn*R/wr.len(),1/(invI*h)));
        }
        V A=cross(ai,F)+torque,B=V{}-cross(aj,F)-torque;
        a.f=a.f+F;a.tau=a.tau+A;
        if(q){q->f=q->f-F;q->tau=q->tau+B;}
        else{
            bal.work+=dot(F,e.surface)*h;bal.walls+=fn*h;
            z.work+=dot(F,e.surface)*h;z.J=z.J+F*h;z.L1=z.L1+A*h;
            z.jn+=fn*h;z.active++;
            if((kind==Slat&&e.j>=n+5)||((kind==Rail||kind==Corner)&&e.j==n+2)
                    ||(kind==Corner&&e.j==n+4))++bal.tool;
        }
        bal.roll+=dot(wr,torque)*h;
        bal.internal+=(dot(F,rel)+dot(wr,torque))*h;
        maxScale=max(maxScale,h*sqrt(kn/m));peak=max(peak,e.depth);
        if(e.depth>=a.r||(q&&e.depth>=q->r))throw runtime_error("Deep overlap");
        if(!q||frame<0)return;
        z.t=carry(z.t,z.n,N,spin,z.started?h:0).unit();z.n=N;z.started=true;
        z.jn+=fn*h;z.jt+=dot(ft,z.t)*h;z.js+=dot(ft,cross(N,z.t))*h;
        z.J=z.J+F*h;z.L1=z.L1+A*h;z.L2=z.L2+B*h;
        z.peak=max(z.peak,e.depth);z.active++;
    }
    void tick(int frame,ostream* events){
        for(int i=0;i<n;i++){
            auto& a=b[i];a.f=body(i);a.tau={};
            bal.body+=dot(a.f,a.v)*h;
        }
        geometry([&](Edge e){resolve(e,frame,events);});
        for(int i=0;i<n;i++){
            auto& a=b[i];
            V dv=a.f*(h/a.m),dw=a.tau*(h/a.I);
            bal.numerical+=.5*(a.m*dv.sq()+a.I*dw.sq());
            a.v=a.v+dv;a.w=a.w+dw;a.p=a.p+a.v*h;
            bal.external+=dot(body(i),a.v)*h;
            if(!isfinite(a.p.sq()+a.v.sq()+a.w.sq()))throw runtime_error("nonfinite state");
        }
        time+=h;
    }
    double kinetic()const{
        double k=0;
        for(auto& a:b)k+=.5*(a.m*a.v.sq()+a.I*a.w.sq());
        return k;
    }
    double springEnergy()const{
        double u=0;
        geometry([&](Edge e){
            if(e.depth>0)u+=.5*(kn*e.depth*e.depth+kt*springs[key(e.i,e.j)].xi.sq());
        });
        return u;
    }
    void prepare(){
        if(!isolated()&&!column()){
            int warm=int(round(.048/h));time=-h*warm;
            for(int s=0;s<warm;s++)tick(-1,nullptr);
            if(kind==Surface){
                auto p=max_element(b.begin(),b.end(),[](auto& a,auto& d){return a.p.y<d.p.y;});
                p->p.y+=.00022;p->v={.04,-.25,-.02};p->w={150,75,90};
                int i=int(p-b.begin());
                for(int j=0;j<n;j++)springs[key(min(i,j),max(i,j))]={};
                for(int j=n;j<n+walls;j++)springs[key(i,j)]={};
            }
        }
        time=0;peak=maxScale=0;bal={};
    }
    vector<Record> start(int frame){
        time=frame*dt;bal={};
        fill(sums.begin(),sums.end(),Accum{});
        vector<Record> pending;
        for(int i=0;i<n;i++)for(int j=i+1;j<n;j++){
            const auto& l=b[i];const auto& r=b[j];V d=l.p-r.p,N=d.unit();
            double y=l.r+r.r-d.len(),arm=.5*max(y,0.);
            V rel=l.v-r.v-cross(l.w*(l.r-arm)+r.w*(r.r-arm),N);
            V tang=tangent(rel,N);
            double slip=tang.len();
            V axis=abs(N.y)<.8?V{0,1,0}:V{1,0,0};
            V T=slip>1.e-12?tang.unit():tangent(axis,N).unit();
            auto& a=sums[key(i,j)];a.n=N;a.t=T;
            auto& s=springs[key(i,j)];
            bool connected=s.active&&y>0;
            V xi=connected?carry(s.xi,s.n,N,l.w+r.w,h):V{};
            Record p{};p.i=i;p.j=j;p.frame=frame;p.ra=l.r;p.rb=r.r;
            p.red=l.m*r.m/(l.m+r.m);p.depth=y;p.approach=-dot(rel,N);p.slip=slip;
            p.n=N;p.t=T;p.xi=xi;p.wi=l.w;p.wj=r.w;p.connected=connected;
            pending.push_back(p);
        }
        return pending;
    }
    void advance(int frame,ostream* events){
        for(int k=0;k<steps;k++)tick(frame,events);
    }
    void snapshot(ostream& out,ostream& memory,int f){
        for(int i=0;i<n;i++){
            auto& a=b[i];out<<f<<','<<i<<','<<a.r<<','<<a.density<<','<<a.m<<','<<a.I<<','<<a.p<<','<<a.v<<','<<a.w<<'\n';
            for(int j=i+1;j<n+walls;j++){
                const auto& s=springs[key(i,j)];
                if(s.active)memory<<f<<','<<i<<','<<j<<','<<s.birth<<','<<s.n<<','<<s.xi<<'\n';
            }
        }
    }
    void run(fs::path dir,int id,ostream& manifest,ostream& convergence){
        const char* split=variant==2?"valid":variant==3?"test":"train";
        char tag[128];snprintf(tag,sizeof(tag),"%03d-%s-%s-%d-d%d",id,family[kind],split,variant+1,division);
        auto path=dir/tag;fs::create_directories(path);
        auto input=csv(path/"input.csv","frame,i,r,density,mass,inertia,x,y,z,vx,vy,vz,wx,wy,wz",17);
        auto states=csv(path/"states.csv","frame,i,r,density,mass,inertia,x,y,z,vx,vy,vz,wx,wy,wz");
        auto memory=csv(path/"springs.csv","frame,i,j,birth_s,nx,ny,nz,xi_x,xi_y,xi_z",17);
        auto events=csv(path/"events.csv","frame,time_s,i,j,begin,birth_s");
        auto reactions=csv(path/"walls.csv","frame,i,j,jx,jy,jz,lix,liy,liz,jn,wall_work,active_ticks");
        auto trajectory=csv(path/"trajectory.csv","frame,time_s,tool_x,tool_y,tool_z,kinetic_before,kinetic_after,elastic_before,elastic_after,body_power_dt,wall_work,internal_work,rolling_work,integrator_increment,energy_error,dissipated,wall_normal_Ns,tool_ticks,births,separations,recontacts,body_work");
        auto impulses=csv(path/"impulses.csv","pair,step,dt,ra,rb,mred,depth,approach,slip,kn,kt,zn,zt,mu,jn,jt,js,xi1,xi2,i,j,frame,nx,ny,nz,tx,ty,tz,jx,jy,jz,lix,liy,liz,ljx,ljy,ljz,peak,births,ends,active_ticks,connected,wix,wiy,wiz,wjx,wjy,wjz");
        prepare();
        snapshot(input,memory,0);
        vector<Record> rows;
        int transitions=0,births=0,toolTicks=0;
        double err=0,movingWork=0,rollWork=0;
        for(int f=0;f<frames;f++){
            auto pending=start(f);
            bool check=(f==0||f==frames/2||f==frames-1);
            Patch high=*this;
            const double k0=kinetic(),u0=springEnergy();
            advance(f,&events);
            if(check){
                high.h*=.5;high.steps*=2;high.advance(f,nullptr);
                double dx=0,dv=0,dspin=0,dj=0,mag=0,dL=0;
                for(int i=0;i<n;i++){
                    dx=max(dx,(b[i].p-high.b[i].p).len());
                    dv=max(dv,(b[i].v-high.b[i].v).len());
                    dspin=max(dspin,(b[i].w-high.b[i].w).len());
                    for(int j=i+1;j<n;j++){
                        const auto& a=sums[key(i,j)];const auto& c=high.sums[key(i,j)];
                        dj+=(a.J-c.J).sq();mag+=c.J.sq();
                        dL+=(a.L1-c.L1).sq()+(a.L2-c.L2).sq();
                    }
                }
                convergence<<tag<<','<<f<<','<<steps<<','<<2*steps<<','<<dx<<','<<dv<<','<<dspin<<','
                           <<sqrt(dj)<<','<<sqrt(mag)<<','<<sqrt(dL)<<','<<abs(kinetic()-high.kinetic())<<'\n';
            }
            for(auto& row:pending){
                row.a=sums[key(row.i,row.j)];
                if(row.a.active||row.depth+max(0.,row.approach)*dt>=0)rows.push_back(row);
            }
            time=(f+1)*dt;
            snapshot(states,memory,f+1);
            double k1=kinetic(),u1=springEnergy();
            double residual=k1-k0-bal.body-bal.work-bal.internal-bal.numerical;
            double dissipated=k0-k1+u0-u1+bal.external+bal.work;
            for(int i=0;i<n;i++)for(int j=n;j<n+walls;j++){
                auto& w=sums[key(i,j)];
                if(w.active)reactions<<f<<','<<i<<','<<j<<','<<w.J<<','<<w.L1<<','<<w.jn
                                     <<','<<w.work<<','<<w.active<<'\n';
            }
            require(abs(residual)<1e-15,"Work audit failed");
            err=max(err,abs(residual));movingWork+=bal.work;rollWork+=bal.roll;
            births+=bal.births;transitions+=bal.returns;toolTicks+=bal.tool;
            trajectory<<f<<','<<time<<','<<tool(time)<<','<<k0<<','<<k1<<','<<u0<<','<<u1<<','<<bal.body<<','<<bal.work
                <<','<<bal.internal<<','<<bal.roll<<','<<bal.numerical<<','<<residual<<','<<dissipated<<','<<bal.walls
                <<','<<bal.tool<<','<<bal.births<<','<<bal.ends<<','<<bal.returns<<','<<bal.external<<'\n';
        }
        require(maxScale<.06&&rollWork<=1e-20,"Coarse or active rolling");
        require(!rows.empty(),string(tag)+" no examples");
        if(kind==Slat||kind==Rail||kind==Corner)require(toolTicks>0,string(tag)+" tool never contacted bed");
        sort(rows.begin(),rows.end(),[](const Record& a,const Record& b){
            return tie(a.i,a.j,a.frame)<tie(b.i,b.j,b.frame);
        });
        int pair=0,step=0,prev=-1,frame=-2,resets=0;
        for(auto& r:rows){
            int slot=key(r.i,r.j);
            if(slot!=prev||r.frame!=frame+1||!r.connected||resets){++pair;step=0;}
            prev=slot;frame=r.frame;resets=r.a.ends;
            auto& a=r.a;
            impulses<<pair<<','<<step++<<','<<dt<<','<<r.ra<<','<<r.rb<<','<<r.red<<','<<r.depth<<','<<r.approach<<','<<r.slip
                <<','<<kn<<','<<kt<<','<<zn<<','<<zt<<','<<mu<<','<<a.jn<<','<<a.jt<<','<<a.js<<','<<dot(r.xi,r.t)
                <<','<<dot(r.xi,cross(r.n,r.t))<<','<<r.i<<','<<r.j<<','<<r.frame<<','<<r.n<<','<<r.t<<','<<a.J
                <<','<<a.L1<<','<<a.L2<<','<<a.peak<<','<<a.births<<','<<a.ends<<','<<a.active<<','<<r.connected<<','<<r.wi<<','<<r.wj<<'\n';
        }
        manifest<<tag<<','<<split<<','<<family[kind]<<','<<seed<<','<<division<<','<<n<<','<<frames<<','<<dt<<','<<steps<<','<<h
            <<','<<kn<<','<<kt<<','<<zn<<','<<zt<<','<<mu<<','<<roll<<','<<load<<','<<drive<<','<<phase<<','<<width<<','<<depth
            <<','<<pair<<','<<rows.size()<<','<<births<<','<<transitions<<','<<toolTicks<<','<<movingWork<<','<<rollWork
            <<','<<peak<<','<<maxScale<<','<<err<<'\n';
        cout<<tag<<" "<<rows.size()<<" rows"<<endl;
    }
};
int main(int argc,char** argv)try{
    require(argc==2,"Generate.exe NEW_DIRECTORY");
    fs::path dest=argv[1];require(fs::create_directories(dest),"Please use a fresh output directory");
    auto out=csv(dest/"manifest.csv.partial","folder,split,family,seed,division,grains,frames,dt,microsteps,h,kn,kt,zn,zt,mu,roll,load,drive,phase,width,depth,episodes,rows,births,recontacts,tool_ticks,wall_work,rolling_work,peak,max_h_sqrt_kn_m,energy_error",17);
    auto conv=csv(dest/"convergence.csv","folder,frame,steps,refined_steps,max_dx_m,max_dv_m_s,max_dw_rad_s,pair_impulse_l2_error_Ns,pair_impulse_l2_reference_Ns,angular_impulse_l2_error_Nms,kinetic_error_J");
    int id=0;
    for(int kind=0;kind<Count;kind++)for(int v=0;v<4;v++)for(int d:{1,2,4})
        Patch(kind,v,d).run(dest,++id,out,conv);
    conv.close();out.close();fs::rename(dest/"manifest.csv.partial",dest/"manifest.csv");
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
