#include "Surface.h"
#include <array>
#include <atomic>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <fstream>
#include <random>
#include <thread>
#include <sstream>
using namespace std;
using namespace ex9;
namespace fs=std::filesystem;
constexpr int N=144,T=97;
constexpr double dt=1./120,pi=3.141592653589793,skin=.00055;
const char* families[]={"Flight","Settled","Compressed","Release","Lift","Incline","Slats","Bores","Push","Turn"};
struct Body {
    V p,v,w,f,t,base;
    double r,m,inertia;
};
struct Scene{
    int id,type;
    string name,split;
    unsigned seed;
    double hx,hz,yaw,angle,speed,shift,gap,mu,compression,kn=36,h;
    vector<Box> boxes;
    array<Body,N> a{};
    vector<V> xi=vector<V>(N*(N+7));
    vector<pair<int,int>> near;
    double peak=0,maxSpeed=0;
    bool rebuild=true;
    long long contacts=0,panel=0;
    Scene(int i,int sub):id(i),type(i%10),split(i<800?"train":i<900?"valid":"test"),seed(7439581u+100003u*i),h(dt/sub){
        ostringstream os;os<<setfill('0')<<setw(4)<<id+1<<'-'<<families[type]<<'-'<<split;name=os.str();
        mt19937 gen(seed);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*double(gen())/4294967296.;};
        hx=U(.0084,.0115);hz=U(.0084,.0115);
        yaw=U(-pi,pi);angle=U(.14,.76)*(gen()%2?1:-1);speed=U(.6,1.6);
        shift=U(-.001,.001);gap=U(.0014,.0038);mu=U(.28,.62);
        compression=type==2?U(.12,.42):type==3?U(.22,.46):0;
        if(type==6||type==7){
            double size=.0068,w=(2*size-gap*2)/3;
            for(int j=0;j<3;j++)boxes.push_back({{(j-1)*(gap+w),0,0},{w*.5,.00055,size}});
            if(type==7)for(int j:{-1,1})for(int k=-1;k<=1;k++)
                boxes.push_back({{j*.5*(gap+w),0,k*(gap+w)},{gap*.5,.00055,w*.5}});
        }else boxes.push_back({{0,0,0},{.0068,.00055,.0068}});
        double bottom=type==0?U(.009,.038):type>=4?.0044:.0013;
        double dx=U(.00208,.00237),dz=U(.00208,.00237);
        for(int j=0;j<N;j++){
            Body& b=a[j];
            b.r=U(.00072,.00117);b.m=4./3*pi*1600*b.r*b.r*b.r;b.inertia=.4*b.m*b.r*b.r;
            b.p={(j%6-2.5)*dx+U(-.00014,.00014),bottom+(j/36)*.00228+U(-.00008,.00008),
                ((j/6)%6-2.5)*dz+U(-.00014,.00014)};
            if(!type){b.v={U(-.14,.14),U(-.28,.12),U(-.14,.14)};b.w={U(-55,55),U(-55,55),U(-55,55)};}
        }
    }
    Pose pose(double t)const{
        if(type<4)return{{0,.25,0},0,0};
        double phase=clamp(t*speed,0.,1.);
        auto ramp=[&](double s,double d){double u=clamp((phase-s)/d,0.,1.);return u*u*(3-2*u);};
        double rise=ramp(.03,.20)-ramp(.42,.25),move=ramp(.02,.34)-ramp(.48,.24);
        double tilt=type==4?0:angle*rise;
        double offset=(type==8?.008:.002)*move+shift;
        double y=.0024+(type==8?.005:.014)*rise;
        return{{sin(yaw)*offset,y,cos(yaw)*offset},tilt,yaw+(type==9?1.8*move:0.)};
    }
    void pairForce(int i,int j,V n,double d,V velocity={}) {
        V& spring=xi[i*(N+7)+j];
        if(d<=0){spring={};return;}
        ++contacts;if(j==N+5)++panel;
        auto& b=a[i];auto& c=a[j<N?j:i];
        double m=b.m;
        V spin=b.w*b.r;
        if(j<N){m=m*c.m/(m+c.m);spin+=c.w*c.r;velocity=c.v;}
        peak=max(peak,d/(b.r+(j<N?c.r:0.)));
        V rel=b.v-velocity-cross(spin,n);
        double vn=dot(rel,n),damp=sqrt(kn*m);
        double f=max(0.,kn*d-.42*damp*vn);
        V vt=rel-n*vn;
        spring+=vt*h-n*dot(spring,n);
        double kt=.45*kn;
        V t=spring*(-kt)-vt*(.14*damp);
        double lim=f*(j<N?.56:mu);
        if(norm2(t)>lim*lim){
            t=t*(lim/sqrt(norm2(t)));spring=(t+vt*(.14*damp))*(-1/kt);
        }
        if(!f)spring={};
        V force=n*f+t,torque=cross(t,n);
        b.f+=force;b.t+=torque*b.r;
        if(j<N){c.f-=force;c.t+=torque*c.r;}
    }
    void step(double time){
        if(rebuild){
            near.clear();
            for(int i=0;i<N;i++){
                auto& b=a[i];b.base=b.p;
                for(int j=i+1;j<N;j++){
                    double range=b.r+a[j].r+skin;
                    if(norm2(b.p-a[j].p)<range*range)near.emplace_back(i,j);
                    else xi[i*(N+7)+j]={};
                }
            }
            rebuild=false;
        }
        Frame now(pose(time)),old(pose(time-h));
        for(int i=0;i<N;i++){
            auto& b=a[i];b.f={0,-9.80665*b.m,0};b.t={};
            auto p=b.p;
            pairForce(i,N,{0,1,0},b.r-p.y);
            pairForce(i,N+1,{1,0,0},b.r-hx-p.x);pairForce(i,N+2,{-1,0,0},b.r-hx+p.x);
            pairForce(i,N+3,{0,0,1},b.r-hz-p.z);pairForce(i,N+4,{0,0,-1},b.r-hz+p.z);
            if(type>=4){
                V q=now.local(p);
                if(abs(q.y)<.00055+b.r){
                    Surface s=plate(q,boxes);
                    pairForce(i,N+5,now.dir(s.normal),b.r-s.distance,(p-old.world(q))*(1/h));
                }else xi[i*(N+7)+N+5]={};
            }
        }
        for(auto [i,j]:near){
            V delta=a[i].p-a[j].p;
            double r=a[i].r+a[j].r,d2=norm2(delta);
            if(d2<r*r){double d=sqrt(d2);pairForce(i,j,delta*(1/d),r-d);}
            else xi[i*(N+7)+j]={};
        }
        for(auto& b:a){
            b.v+=b.f*(h/b.m);b.w+=b.t*(h/b.inertia);b.p+=b.v*h;
            if(norm2(b.p-b.base)>.25*skin*skin)rebuild=true;
            maxSpeed=max(maxSpeed,norm2(b.v));
        }
    }
    void prepare(int sub){
        if(type==1||type==3)for(int t=0;t<sub*12;t++)step(0);
        if(compression>0)for(auto& b:a){b.p.y=max(b.r,b.p.y*(1-compression));b.v={};b.w={};}
        if(compression){fill(xi.begin(),xi.end(),V{});rebuild=true;}
    }
    void run(fs::path root,int sub){
        auto folder=root/name;
        fs::create_directories(folder);
        prepare(sub);
        ofstream states(folder/"particles.bin",ios::binary),posefile(folder/"pose.bin",ios::binary);
        states.exceptions(ios::failbit|ios::badbit);posefile.exceptions(ios::failbit|ios::badbit);
        for(int t=0;t<T;t++){
            if(t)for(int k=0;k<sub;k++)step((t-1)*dt+k*h);
            for(auto& b:a){
                float p[]={float(b.p.x),float(b.p.y),float(b.p.z),float(b.r)};
                if(!(norm2(b.p)<4&&norm2(b.v)<400))throw runtime_error("unstable");
                states.write((char*)p,16);
            }
            Pose a=pose(t*dt);float p[]={float(a.c.x),float(a.c.y),float(a.c.z),float(a.pitch),float(a.yaw)};
            posefile.write((char*)p,20);
        }
        states.close();posefile.close();
        ofstream f(folder/"input.tmp");
        f<<setprecision(16)<<"{\"name\":\""<<name<<"\",\"split\":\""<<split<<"\",\"family\":\""<<families[type]<<"\",\"seed\":"<<seed<<",\"frames\":"<<T<<",\"grains\":"<<N
          <<",\"dt\":"<<dt<<",\"substeps\":"<<sub<<",\"half_x\":"<<hx<<",\"half_z\":"<<hz<<",\"friction\":"<<mu<<",\"compression\":"<<compression
          <<",\"peak_overlap\":"<<peak<<",\"max_speed\":"<<sqrt(maxSpeed)<<",\"contact_ticks\":"<<contacts<<",\"plate_ticks\":"<<panel<<",\"boxes\":[";
        int k=0;
        for(auto b:boxes)f<<(k++?",":"")<<"["<<b.c.x<<","<<b.c.y<<","<<b.c.z<<","<<b.h.x<<","<<b.h.y<<","<<b.h.z<<"]";
        f<<"]}\n";f.close();
        fs::rename(folder/"input.tmp",folder/"input.json");
    }
};
#ifndef EX9_GENERATION_LIBRARY
int main(int argc,char** argv){
    if(argc<2)return 1;
    fs::path root=argv[1];fs::create_directories(root);
    int sub=argc>2?stoi(argv[2]):224;
    int limit=argc>3?stoi(argv[3]):1000;
    int workers=argc>4?stoi(argv[4]):5;
    ofstream out(root/"manifest.csv");out<<setprecision(16)<<"folder,split,family,seed,frames,grains,dt,half_x,half_z\n";
    vector<int> order;
    for(int i=0;i<1000;i++){
        Scene s(i,sub);
        out<<s.name<<','<<s.split<<','<<families[s.type]<<','<<s.seed<<','<<T<<','<<N<<','<<dt<<','<<s.hx<<','<<s.hz<<'\n';
        if(!fs::exists(root/s.name/"input.json"))order.push_back(i);
    }
    out.close();
    auto priority=[](int i){return i<10?i:i>=800&&i<810?i-790:i+10;};
    stable_sort(order.begin(),order.end(),[&](int a,int b){return priority(a)<priority(b);});
    atomic<int> task{0},done{0};
    vector<thread> pool;
    for(int i=0;i<workers;i++)pool.emplace_back([&]{
        for(;;){
            int k=task++;
            if(k>=limit||k>=int(order.size()))break;
            Scene s(order[k],sub);s.run(root,sub);
            int n=++done;if(n%10==0)cout<<"Complete "<<n<<endl;
        }
    });
    for(auto& t:pool)t.join();
}
#endif
