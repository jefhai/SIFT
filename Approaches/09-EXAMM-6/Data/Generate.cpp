// Independent local DEM reference for EXAMM - 6. SI units throughout.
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

struct Pose{
    V c,v,x,y,z,w;
    V local(V p)const{V d=p-c;return {dot(d,x),dot(d,y),dot(d,z)};}
    V world(V q)const{return x*q.x+y*q.y+z*q.z;}
    V speed(V p)const{return v+cross(w,p-c);}
};
struct Hole{
    V center,axis;
    double half,r;
    V offset(V p)const{
        V d=p-center;d.y=0;
        return d-axis*clamp(dot(d,axis),-half,half);
    }
};
struct Boundary{
    V n,v;
    double gap,width;
    int index;
};
struct Plate{
    double X,Z,thickness;
    vector<Hole> holes;
    Boundary query(const Pose& pose,const Grain& b)const{
        V p=pose.local(b.p);
        // The material is a rectangular planar region with non-intersecting
        // capsules removed, extruded along local y over [-thickness,0].
        double a=abs(p.x)-X,d=abs(p.z)-Z;
        V ex{copysign(1.,p.x),0,0},ez{0,0,copysign(1.,p.z)};
        double planar=max(a,d),clearance=.020;
        V u=a>d?ex:ez;
        if(a>0&&d>0){V corner=ex*a+ez*d;planar=corner.len();u=corner.unit();}
        int which=-1;
        for(int k=0;k<int(holes.size());k++){
            const auto& aperture=holes[k];
            V delta=aperture.offset(p);
            double length=delta.len(),cut=aperture.r-length;
            if(cut>planar){
                planar=cut;which=k;
                u=length>1e-14?delta*(-1/length):cross(aperture.axis,V{0,1,0});
            }
        }
        if(which>=0&&planar>=-2*b.r)clearance=2*holes[which].r;
        V face{0,p.y>=-.5*thickness?1.:-1.,0};
        double axial=max(p.y,-thickness-p.y);
        V n=axial>=planar?face:u;
        double dist=max(planar,axial);
        if(axial>0&&planar>0){
            V line=u*planar+face*axial;
            dist=line.len();n=line*(1/dist);
        }
        n=pose.world(n);
        return {n,pose.speed(b.p-n*dist),dist-b.r,clearance,which};
    }
};
struct Sum{
    V Jn,Jt,L,P,T;
    double jn=0,work=0,peak=0;
    int ticks=0,births=0,ends=0;
};
struct Row{
    int id,f,episode=0,step=0,packing=0;
    double pressure=0,angular,slip,approach;
    Boundary face;
    bool candidate,initiallyActive;
    Sum sum;
};
struct Audit{
    double internal=0,body=0,external=0,work=0,numerical=0,roll=0;
    int births=0,returns=0,separations=0,pairs=0;
};
enum Layout{Solid,Slot,Dual,Disc,Array,Channels,Mixed,Diagonal,Layouts};
const char* names[]={"Solid","Slot","TwinSlots","RoundHole","FourHoles","Channels","MixedApertures","DiagonalSlots"};
const char* paths[]={"Lift","Push","Ramp","Spin","Pulse","Cross","Tilt","Sweep","Chirp","Support","Pitch","Brake"};
struct Case{
    int shape,motion,seed,n,steps,frames,div;
    bool dense;
    double duration,dt,h,mu,kn=220,kt=121,zn=.15,zt=.065,roll=.016;
    double incline,yaw,omega,speed,side,accel,frequency,drive,phase;
    double peak=0,scale=0;
    mt19937 rng;
    Pose base;
    Plate plate;
    V axis;
    vector<Grain> b;
    vector<History> cache;
    vector<Sum> totals;
    Audit audit;
    double U(double lo,double hi){return lo+(hi-lo)*(rng()>>8)/16777216.;}
    int id(int i,int j)const{return i*(n+1)+j;}
    Case(int k,int m):shape(k),motion(m),seed(83673+17563*k+33199*m),
            dense(m==0||m==2||m==4||m==6||m==8||m==5),
            rng(seed){
        div=1<<((m+k)%3);
        dt=1./(480*div);steps=(1042+div-1)/div;h=dt/steps;
        frames=dense?18:15;duration=frames*dt;
        mu=U(.25,.71);incline=m==0?U(.0,.14):m==1?U(1.29,1.60):m==2?U(.22,.78):
              m==4?U(.0,.18):m==8?U(.32,1.16):U(.08,1.4);
        yaw=U(-pi,pi);omega=m<3?0:U(-25,25);
        speed=m==0?U(.04,.16):m==1?U(.14,.37):U(.055,.18);
        side=m==0?0:U(-.15,.18);
        accel=m==2?U(2.,9.):m==5?U(-5.,5.):0;
        frequency=2*pi/duration;drive=m==4?U(.25,.43):m==8?U(.13,.26):0.;
        phase=U(-pi,pi);
        base.y={sin(incline)*cos(yaw),cos(incline),sin(incline)*sin(yaw)};
        base.x={cos(incline)*cos(yaw),-sin(incline),cos(incline)*sin(yaw)};
        base.z=cross(base.x,base.y);
        axis=(base.x*U(-1,1)+base.y*U(-1,1)+base.z*U(-1,1)).unit();
        plate.X=U(.0115,.016);plate.Z=U(.0105,.014);plate.thickness=U(.0006,.00165);
        auto hole=[&](double x,double z,double r,double len=0.,double turn=0.){
            plate.holes.push_back({{x,0,z},{sin(turn),0,cos(turn)},len,r});
        };
        double w=(m==7||m==3)?U(.00125,.00192):m==0?U(.00036,.00067):U(.00050,.00187);
        if(k==Slot)hole(0,0,w,.0054);
        if(k==Dual){hole(-.0031,0,w,.0048);hole(.0031,0,.8*w,.0048);}
        if(k==Disc)hole(0,0,w);
        if(k==Array)for(double x:{-.003,.003})for(double z:{-.003,.003})hole(x,z,w);
        if(k==Channels)for(double x:{-.0048,0.,.0048})hole(x,0,w,.0044);
        if(k==Mixed){hole(-.0035,0,w,.0053);hole(.0021,.0031,.91*w);hole(.004,-.0029,w);}
        if(k==Diagonal)for(double x:{-.0048,.0048})hole(x,0,w,.0031,.73);
        if(m>=9){
            dense=true;frames=22;duration=frames*dt;frequency=2*pi/duration;
            incline=m==9?0.:U(.012,.043);
            omega=m==10?U(-1.9,1.9):0.;
            accel=m==11?-U(1.5,4.):m==10?U(.5,2.3):0.;
            base.y={sin(incline)*cos(yaw),cos(incline),sin(incline)*sin(yaw)};
            base.x={cos(incline)*cos(yaw),-sin(incline),cos(incline)*sin(yaw)};
            base.z=cross(base.x,base.y);
            auto p=at(0);
            n=12;
            for(int j=0;j<4;j++){
                double y=0;
                for(int i=0;i<3;i++)b.emplace_back(radius(rng()%6),1600,V{});
                for(int i=3*j;i<3*j+3;i++){
                    auto& a=b[i];double weight=0;
                    for(int z=i;z<3*j+3;z++)weight+=b[z].m*g;
                    y+=a.r-weight/kn;
                    a.p=p.world({j<2?-.009:.009,y,j%2?-.0045:.0045});
                    y+=a.r;a.v=p.speed(a.p);a.w=p.w;
                }
            }
            cache.resize(n*(n+1));totals.resize(n);
            return;
        }
        const Pose pose=at(0);
        V center{};
        if(!plate.holes.empty()){
            const Hole& first=plate.holes.front();
            center=first.center+cross(V{0,1,0},first.axis)*(first.r*(dense?.85:.40));
            if(m==3||m==7)center=first.center;
        }
        n=dense?10:3;
        vector<V> local;
        for(int i=0;i<n;i++){
            double r=radius(!dense&&(m==7||m==3)?0:rng()%6);
            V p=center;
            if(i&&dense){p.x+=U(-.0026,.0026);p.z+=U(-.0025,.0025);}
            if(i&&!dense)p={.0082,0.,i==1?.0057:-.0057};
            p.y=r+U(.000003,.000032);
            for(int j=0;j<i;j++){
                double a=r+b[j].r,d=a*a-pow(p.x-local[j].x,2)-pow(p.z-local[j].z,2);
                if(d>0)p.y=max(p.y,local[j].y+sqrt(d)+U(.000001,.000011));
            }
            local.push_back(p);
            b.emplace_back(r,1600.,pose.world(p));
            auto& a=b.back();
            a.w={U(-130,130),U(-120,120),U(-90,90)};
            a.v=base.world({U(-.04,.04),U(-.12,-.025),U(-.04,.04)});
            if(!dense&&(m==7||m==3)&&!i)a.v=pose.speed(a.p)-pose.y*.47;
            if(m==0){a.w=a.w*.08;a.v=a.v*.04;}
        }
        cache.resize(n*(n+1));totals.resize(n);
    }
    Pose at(double t)const{
        Pose r;
        double u=t*frequency,ang=omega*t,w=omega;
        double f=speed*t+.5*accel*t*t,v=speed+accel*t;
        double z=0,vz=0;
        if(motion==4){
            f=.5*drive/ frequency*(1-cos(2*u));v=drive*sin(2*u);
        }
        if(motion==6||motion==7){
            ang=omega*sin(u)/frequency;w=omega*cos(u);
            z=.12*(1-cos(u))/frequency;vz=.12*sin(u);
        }
        if(motion==8){
            // Unseen chirped translation and angular acceleration with independent phase.
            double q=.5*u+.75*u*u/(2*pi);
            f+=drive*sin(q)/frequency;
            v+=drive*cos(q)*(.5+1.5*u/(2*pi));
            ang=omega*(sin(q+phase)-sin(phase))/frequency;
            w=omega*cos(q+phase)*(.5+1.5*u/(2*pi));
            z=.11*sin(2*u)/(2*frequency);vz=.11*cos(2*u);
        }
        auto turn=[&](V b){return b*cos(ang)+cross(axis,b)*sin(ang)+axis*(dot(axis,b)*(1-cos(ang)));};
        r.x=turn(base.x);r.y=turn(base.y);r.z=turn(base.z);r.w=axis*w;
        r.c=base.world({side*t,f,z});r.v=base.world({side,v,vz});
        return r;
    }
    void end(int i,int j){
        auto& s=cache[id(i,j)];
        if(s.active&&j==n){audit.separations++;totals[i].ends++;}
        s.active=false;s.xi={};
    }
    void contact(int i,int j,V N,double overlap,V surf,V w){
        auto& a=b[i];auto& s=cache[id(i,j)];
        Grain* q=j==n?nullptr:&b[j];auto& total=totals[i];
        if(!s.active){
            if(!q){audit.births++;audit.returns+=s.seen;total.births++;}
            s.active=s.seen=true;
        }else if(dot(s.n,N)>-.9999)s.xi=carry(s.xi,s.n,N,a.w+w,h);
        else s.xi={};
        s.n=N;
        V ai=N*((q?.5:1.)*overlap-a.r),aj=q?N*(q->r-.5*overlap):V{};
        V rel=a.v+cross(a.w,ai)-(q?q->v+cross(w,aj):surf);
        double vn=dot(rel,N),m=q?a.m*q->m/(a.m+q->m):a.m;
        double friction=q?.56:mu;
        V vt=tangent(rel,N);
        double fn=max(0.,kn*overlap-2*zn*sqrt(kn*m)*vn),ct=2*zt*sqrt(kt*m);
        V xi=s.xi+vt*h,ft=xi*(-kt)-vt*ct;
        if(fn==0)ft=xi={};
        else if(ft.sq()>friction*friction*fn*fn){
            ft=ft*(friction*fn/ft.len());xi=(ft+vt*ct)*(-1/kt);
        }
        s.xi=xi;
        V F=N*fn+ft,wr=tangent(a.w-w,N),torque{};
        if(wr.sq()>1e-20){
            double R=q?a.r*q->r/(a.r+q->r):a.r,invI=1/a.I+(q?1/q->I:0.);
            torque=wr*(-min(roll*fn*R/wr.len(),1/(invI*h)));
        }
        V A=cross(ai,F)+torque,B=V{}-cross(aj,F)-torque;
        a.f=a.f+F;a.tau=a.tau+A;
        if(q){
            q->f=q->f-F;q->tau=q->tau+B;
            total.P=total.P+F*h;totals[j].P=totals[j].P-F*h;
            total.T=total.T+A*h;totals[j].T=totals[j].T+B*h;
            audit.pairs++;
        }else{
            const double work=(dot(F,surf)+dot(torque,w))*h;
            audit.work+=work;total.work+=work;total.Jn=total.Jn+N*(fn*h);
            total.Jt=total.Jt+ft*h;total.jn+=fn*h;total.L=total.L+A*h;
            total.ticks++;total.peak=max(total.peak,overlap);
        }
        audit.roll+=dot(wr,torque)*h;
        audit.internal+=(dot(F,rel)+dot(wr,torque))*h;
        scale=max(scale,h*sqrt(kn/m));peak=max(peak,overlap);
        require(overlap<a.r&&(!q||overlap<q->r),"Invalid penetration");
    }
    void tick(const Pose& pose){
        for(auto& a:b){a.f={0,-g*a.m,0};a.tau={};audit.body+=dot(a.f,a.v)*h;}
        for(int i=0;i<n;i++){
            auto& a=b[i];
            auto f=plate.query(pose,a);
            if(f.gap<0)contact(i,n,f.n,-f.gap,f.v,pose.w);else end(i,n);
            for(int j=i+1;j<n;j++){
                auto& c=b[j];V d=a.p-c.p;double R=a.r+c.r;
                if(d.sq()<R*R)contact(i,j,d.unit(),R-d.len(),{},c.w);
                else end(i,j);
            }
        }
        for(auto& a:b){
            V dv=a.f*(h/a.m),dw=a.tau*(h/a.I);
            audit.numerical+=.5*(a.m*dv.sq()+a.I*dw.sq());
            a.v=a.v+dv;a.w=a.w+dw;a.p=a.p+a.v*h;
            audit.external-=a.m*g*a.v.y*h;
            require(isfinite(a.p.sq()+a.v.sq()+a.w.sq()),"nonfinite state");
        }
    }

    double energy()const{
        double k=0;for(auto& a:b)k+=.5*(a.m*a.v.sq()+a.I*a.w.sq());return k;
    }
    void snapshot(ostream& o,int f)const{
        for(int i=0;i<n;i++){auto& a=b[i];o<<f<<','<<i<<','<<a.r<<','<<a.m<<','<<a.I<<','<<a.p<<','<<a.v<<','<<a.w<<'\n';}
    }
    Row prepare(int i,int f,const Pose& p)const{
        Row r{};r.id=i;r.f=f;auto& a=b[i];
        r.face=plate.query(p,a);
        const auto& edge=r.face;
        V rel=a.v-edge.v;
        r.approach=-dot(rel,edge.n);
        r.slip=tangent(rel-cross(a.w,edge.n)*a.r,edge.n).len();
        r.angular=p.w.len();
        r.initiallyActive=cache[id(i,n)].active;
        for(int j=0;j<n;j++)if(i!=j){
            double d=(a.p-b[j].p).len(),R=a.r+b[j].r;
            r.packing+=d<1.15*R;r.pressure+=max(0.,1.-d/R);
        }
        // Record candidates using the current geometry and speed alone.
        r.candidate=edge.gap<=max(1.25*a.r,max(0.,r.approach)*dt+.35*a.r);
        return r;
    }
    void advance(int frame){
        audit={};fill(totals.begin(),totals.end(),Sum{});
        for(int k=0;k<steps;k++)tick(at(frame*dt+k*h));
    }
    void run(fs::path root,int index,ostream& manifest,ostream& compare){
        const char* split=shape>=Mixed||motion==8?"test":(motion==6||motion==7||motion==11)?"validation":"train";
        char folder[120];snprintf(folder,sizeof(folder),"%03d-%s-%s-%s",index,names[shape],paths[motion],split);
        auto path=root/folder;fs::create_directories(path);
        auto input=csv(path/"input.csv","frame,i,r,mass,inertia,x,y,z,vx,vy,vz,wx,wy,wz",17);
        auto state=csv(path/"states.csv","frame,i,r,mass,inertia,x,y,z,vx,vy,vz,wx,wy,wz");
        auto aperture=csv(path/"openings.csv","id,cx,cy,cz,ax,ay,az,half_length,radius",17);
        auto motionPath=csv(path/"trajectory.csv","frame,t,x,y,z,vx,vy,vz,wx,wy,wz,ux,uy,uz,nx,ny,nz,bx,by,bz");
        auto auditPath=csv(path/"audit.csv","frame,kinetic_before,kinetic_after,gravity_work,gravity_power_dt,tool_work,internal_work,rolling_work,quadratic,energy_error,births,separations,recontacts,pair_ticks");
        auto reactions=csv(path/"impulses.csv","frame,i,jnx,jny,jnz,jtx,jty,jtz,lx,ly,lz,px,py,pz,tx,ty,tz,jn,work,ticks,births,ends,peak");
        auto contacts=csv(path/"contacts.csv","episode,step,dt,r,mass,gap,ny,approach,slip,angular,clearance,packing,pressure,mu,jn,jt,i,frame,nx,nz,vsx,vsy,vsz,jnx,jny,jnz,jtx,jty,jtz,lx,ly,lz,work,ticks,births,ends,peak,history");
        snapshot(input,0);
        for(int i=0;i<int(plate.holes.size());i++){
            auto& h=plate.holes[i];
            aperture<<i<<','<<h.center<<','<<h.axis<<','<<h.half<<','<<h.r<<'\n';
        }
        vector<vector<Row>> groups(n);
        vector<bool> crossed(n);
        int active=0,births=0,recontacts=0,passes=0,missed=0,pairs=0;
        double residual=0,work=0,rollWork=0;
        for(int f=0;f<=frames;f++){
            const auto pose=at(f*dt);
            motionPath<<f<<','<<f*dt<<','<<pose.c<<','<<pose.v<<','<<pose.w<<','<<pose.x<<','<<pose.y<<','<<pose.z<<'\n';
            for(int i=0;i<n;i++)if(!crossed[i]){
                V p=pose.local(b[i].p);
                if(p.y < -plate.thickness-b[i].r)
                    for(const auto& cut:plate.holes)if(cut.offset(p).len()+b[i].r<=cut.r){
                        passes++;crossed[i]=true;break;
                    }
            }
            if(f==frames)break;
            vector<Row> pending;
            for(int i=0;i<n;i++)pending.push_back(prepare(i,f,pose));
            double k0=energy();Case high=*this;
            advance(f);
            if(f==0||f==frames/2||f==frames-1){
                high.steps*=2;high.h*=.5;
                high.advance(f);
                double dx=0,dv=0,dw=0,error=0,norm=0,torque=0;
                for(int i=0;i<n;i++){
                    dx=max(dx,(b[i].p-high.b[i].p).len());
                    dv=max(dv,(b[i].v-high.b[i].v).len());
                    dw=max(dw,(b[i].w-high.b[i].w).len());
                    auto& a=totals[i];auto& c=high.totals[i];
                    norm+=c.Jn.sq()+c.Jt.sq();error+=(a.Jn-c.Jn).sq()+(a.Jt-c.Jt).sq();
                    torque+=(a.L-c.L).sq();
                }
                compare<<folder<<','<<f<<','<<steps<<','<<2*steps<<','<<dx<<','<<dv<<','<<dw<<','<<sqrt(error)
                        <<','<<sqrt(norm)<<','<<sqrt(torque)<<','<<abs(audit.work-high.audit.work)<<'\n';
            }
            double k1=energy(),err=k1-k0-audit.body-audit.internal-audit.work-audit.numerical;
            residual=max(residual,abs(err));
            require(abs(err)<1e-15,"work accounting");
            auditPath<<f<<','<<k0<<','<<k1<<','<<audit.external<<','<<audit.body<<','<<audit.work<<','<<audit.internal
                <<','<<audit.roll<<','<<audit.numerical<<','<<err<<','<<audit.births<<','<<audit.separations
                <<','<<audit.returns<<','<<audit.pairs<<'\n';
            work+=audit.work;rollWork+=audit.roll;births+=audit.births;recontacts+=audit.returns;pairs+=audit.pairs;
            snapshot(state,f+1);
            for(int i=0;i<n;i++){
                auto& a=totals[i];auto& row=pending[i];
                reactions<<f<<','<<i<<','<<a.Jn<<','<<a.Jt<<','<<a.L<<','<<a.P<<','<<a.T<<','<<a.jn<<','<<a.work
                         <<','<<a.ticks<<','<<a.births<<','<<a.ends<<','<<a.peak<<'\n';
                if(row.candidate){row.sum=a;groups[i].push_back(row);active+=a.jn>0;}
                else missed+=a.jn>0;
            }
        }
        int episode=0,count=0;
        for(auto& group:groups){
            int last=-2,step=0;
            for(auto& r:group){
                if(r.f!=last+1){step=0;episode++;}
                auto& a=r.sum;auto& p=b[r.id];auto& q=r.face;
                contacts<<episode-1<<','<<step++<<','<<dt<<','<<p.r<<','<<p.m<<','<<q.gap<<','<<q.n.y<<','<<r.approach
                    <<','<<r.slip<<','<<r.angular<<','<<q.width<<','<<r.packing<<','<<r.pressure<<','<<mu<<','<<a.jn<<','<<a.Jt.len()
                    <<','<<r.id<<','<<r.f<<','<<q.n.x<<','<<q.n.z<<','<<q.v<<','<<a.Jn<<','<<a.Jt<<','<<a.L
                    <<','<<a.work<<','<<a.ticks<<','<<a.births<<','<<a.ends<<','<<a.peak<<','<<int(r.initiallyActive)<<'\n';
                last=r.f;count++;
            }
        }
        require(count>0&&scale<.06&&rollWork<=0,"Invalid patch");
        manifest<<folder<<','<<split<<','<<names[shape]<<','<<paths[motion]<<','<<seed<<','<<int(dense)<<','<<n<<','<<frames
            <<','<<dt<<','<<steps<<','<<h<<','<<plate.X<<','<<plate.Z<<','<<plate.thickness<<','<<mu<<','<<kn<<','<<kt
            <<','<<zn<<','<<zt<<','<<roll<<','<<incline<<','<<yaw<<','<<axis<<','<<omega<<','<<speed<<','<<side<<','<<accel
            <<','<<frequency<<','<<drive<<','<<phase<<','<<episode<<','<<count<<','<<active<<','<<missed<<','<<births
            <<','<<recontacts<<','<<passes<<','<<pairs<<','<<work<<','<<rollWork<<','<<peak<<','<<scale<<','<<residual<<'\n';
        cout<<folder<<' '<<active<<'/'<<count<<" active, "<<passes<<" passages"<<endl;
    }
};
int main(int argc,char** argv)try{
    require(argc==2,"Generate.exe NEW_DEST");
    fs::path root=argv[1];require(fs::create_directories(root),"Select a fresh destination");
    auto manifest=csv(root/"manifest.csv.partial","folder,split,family,motion,seed,dense,grains,frames,dt,microsteps,h,half_width,half_length,thickness,mu,kn,kt,zn,zt,roll,incline,yaw,axis_x,axis_y,axis_z,omega,speed,side,accel,frequency,drive,phase,episodes,rows,active,missed,births,recontacts,passages,pair_ticks,work,rolling_work,peak,scale,energy_error",17);
    auto conv=csv(root/"convergence.csv","folder,frame,steps,refined,max_dx,max_dv,max_dw,impulse_error,impulse_reference,angular_error,work_error");
    int i=0;
    for(int shape=0;shape<Layouts;shape++)for(int motion=0;motion<12;motion++)
        Case(shape,motion).run(root,++i,manifest,conv);
    conv.close();manifest.close();fs::rename(root/"manifest.csv.partial",root/"manifest.csv");
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
