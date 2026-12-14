#include "../../13-EXAMM-10/Data/Surface.h"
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
using namespace ex10;
namespace fs=std::filesystem;
constexpr int N=144,T=353,groups=96,variants=4,total=groups*variants;
constexpr double dt=1./400,pi=3.141592653589793,skin=.00055;
const char* families[]={"FlatLift","CornerLift","Slats","Incline","Brake","Pulse","Withdrawal","TiltSlots","Bores","ReverseCorner"};
// Population histogram of the released 1,850,398-grain Bed.bin. SI units.
constexpr double radius[]={.0005454355850815773,.0006476689013652503,.0007695453241467476,.0009165151277557015,.0010862780036404729,.0012853015214204788,.0015313392505049706};
constexpr int histogram[]={414999,380981,369415,311004,220844,112177,40978};
struct Body {V p,v,w,f,t,base;double r,m,inertia;};
struct Scene {
    int id,group,type,sub,start=16,stop,brake;
    bool shipped,longLift;
    string name,split;
    unsigned seed;
    double hx=.034,hz=.034,yaw,angle,speed,shift,gap,mu,kn=36,h,size,mass=0;
    vector<Box> boxes;
    array<Body,N> a{};
    vector<V> xi=vector<V>(N*(N+14));
    vector<pair<int,int>> near;
    double peak=0,maxSpeed=0;
    bool rebuild=true;
    long long contacts=0,panel=0;
    Scene(int i,int substeps):id(i),group(i/variants),type(group%8),sub(substeps),
        shipped(i%2==0),longLift(i%4<2),split(group<64?"train":group<80?"valid":"test"),
        seed(1300000313u+104729u*group),h(dt/substeps){
        if(group>=80&&type>=6)type+=2; // unseen perforation and reversal families
        ostringstream os;os<<setfill('0')<<setw(4)<<id+1<<'-'<<families[type]<<'-'<<split;name=os.str();
        mt19937 gen(seed);
        auto U=[&](double lo,double hi){return lo+(hi-lo)*double(gen())/4294967296.;};
        yaw=U(-pi,pi);angle=U(.06,.24)*(gen()%2?1:-1);
        speed=array<double,4>{.26,.13,.18,.20}[(group/8+type)%4];
        shift=U(.001,.004)*(gen()%2?1:-1);gap=U(.00135,.00345);mu=U(.28,.62);
        brake=type==4?50:0;
        stop=start+(longLift?160:48);if(!longLift)brake=min(brake,24);
        size=U(.0104,.0118);
        if(type==2||type==7||type==8){
            double w=(2*size-gap*2)/3;
            for(int j=-1;j<=1;j++)boxes.push_back({{j*(gap+w),0,0},{w*.5,.0007,size}});
            if(type==8)for(int j:{-1,1})for(int k=-1;k<=1;k++)
                boxes.push_back({{j*.5*(gap+w),0,k*(gap+w)},{gap*.5,.0007,w*.5}});
        }else boxes.push_back({{0,0,0},{size,.0007,size}});
        if(type==1||type==4||type==5||type==7||type==9){
            boxes.push_back({{0,.0067,-size-.0007},{size,.006,.0007}});
            if(type==1||type==9)boxes.push_back({{size+.0007,.0067,0},{.0007,.006,size}});
        }
        // Shared centres, jitter, command and wall properties across the paired quartet.
        // Separate random quantiles are mapped to the two size distributions.
        double spacing=U(.00314,.00326);
        for(int j=0;j<N;j++){
            Body& b=a[j];
            double u=U(0,1);
            b.r=.00072+u*.00045;
            if(shipped){
                int k=0,c=histogram[0];while(u*1850398>=c)c+=histogram[++k];
                b.r=radius[k];
            }
            b.m=4./3*pi*1600*b.r*b.r*b.r;b.inertia=.4*b.m*b.r*b.r;mass+=b.m;
            V q{(j%6-2.5)*spacing+U(-.00003,.00003),.00235+(j/36)*spacing+U(-.000025,.000025),
                 ((j/6)%6-2.5)*spacing+U(-.00003,.00003)};
            b.p=Frame(pose(0)).world(q);
        }
    }
    Pose pose(double t)const{
        double elapsed=t-start*dt, duration=(stop-start)*dt;
        double u=clamp(elapsed,0.,duration);
        // Smooth the onset over 20 ms. Stop at full speed except in the brake family.
        double travel=u<.02?u*u/.04:u-.01;
        if(brake&&u>duration-brake*dt){
            double a=u-duration+brake*dt;
            travel-=.5*a*a/(brake*dt);
        }
        double lift=travel*speed;
        auto ramp=[](double a){a=clamp(a,0.,1.);return a*a*(3-2*a);};
        double pitch=0,lateral=0;
        if(type==1||type==4||type==7||type==9)pitch=-abs(angle)*ramp(u/.09);
        if(type==3)pitch=angle*ramp(u/.1);
        double tail=elapsed-duration;
        if(type==5)lateral=shift*(ramp((tail-.03)/.045)-2*ramp((tail-.09)/.07)+ramp((tail-.19)/.05));
        if(type==6)lateral=.021*ramp((tail-.03)/.11);
        if(type==9)lift-=.018*ramp((tail-.025)/.11);
        return{{sin(yaw)*lateral,.0045+lift,cos(yaw)*lateral},pitch,yaw};
    }
    // The EXAMM-10 independent DEM law. A separate spring follows each contact.
    void pairForce(int i,int j,V n,double d,V velocity={}){
        auto& spring=xi[i*(N+14)+j];
        if(d<=0){spring={};return;}
        ++contacts;if(j>=N+5)++panel;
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
        V tang=spring*(-kt)-vt*(.14*damp);
        double lim=f*(j<N?.56:mu);
        if(norm2(tang)>lim*lim){
            tang=tang*(lim/sqrt(norm2(tang)));spring=(tang+vt*(.14*damp))*(-1/kt);
        }
        if(!f)spring={};
        V force=n*f+tang,torque=cross(tang,n);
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
                    else xi[i*(N+14)+j]={};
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
            V q=now.local(p);
            for(int k=0;k<int(boxes.size());k++){
                V v=q-boxes[k].c,half=boxes[k].h;
                V d{v.x-clamp(v.x,-half.x,half.x),v.y-clamp(v.y,-half.y,half.y),v.z-clamp(v.z,-half.z,half.z)};
                double d2=norm2(d);
                if(d2>=b.r*b.r){xi[i*(N+14)+N+5+k]={};continue;}
                if(d2<1.e-20)throw runtime_error("Centre entered an obstacle");
                double len=sqrt(d2);
                pairForce(i,N+5+k,now.dir(d*(1/len)),b.r-len,(p-old.world(q))*(1/h));
            }
        }
        for(auto [i,j]:near){
            V delta=a[i].p-a[j].p;
            double r=a[i].r+a[j].r,d2=norm2(delta);
            if(d2<r*r){double d=sqrt(d2);pairForce(i,j,delta*(1/d),r-d);}
            else xi[i*(N+14)+j]={};
        }
        for(auto& b:a){
            b.v+=b.f*(h/b.m);b.w+=b.t*(h/b.inertia);b.p+=b.v*h;
            if(norm2(b.p-b.base)>.25*skin*skin)rebuild=true;
            maxSpeed=max(maxSpeed,norm2(b.v));
        }
    }
    void prepare(){for(int t=0;t<sub*40;t++)step(0);}
    void advance(int t,int steps){
        h=dt/steps;
        for(int k=0;k<steps;k++)step(t*dt+k*h);
    }
    void run(fs::path root){
        auto folder=root/name;
        fs::create_directories(folder);
        prepare();
        ofstream states(folder/"particles.bin",ios::binary),posefile(folder/"pose.bin",ios::binary);
        states.exceptions(ios::failbit|ios::badbit);posefile.exceptions(ios::failbit|ios::badbit);
        for(int t=0;t<T;t++){
            if(t)advance(t-1,sub);
            for(auto& b:a){
                float p[]={float(b.p.x),float(b.p.y),float(b.p.z),float(b.r)};
                if(!(norm2(b.p)<4&&norm2(b.v)<400))throw runtime_error("unstable");
                states.write((char*)p,16);
            }
            Pose a=pose(t*dt);float p[]={float(a.c.x),float(a.c.y),float(a.c.z),float(a.pitch),float(a.yaw)};
            posefile.write((char*)p,20);
        }
        states.close();posefile.close();
        ofstream f(folder/"input.tmp");f.exceptions(ios::badbit|ios::failbit);
        f<<setprecision(16)<<"{\"name\":\""<<name<<"\",\"split\":\""<<split<<"\",\"family\":\""<<families[type]<<"\",\"seed\":"<<seed<<",\"frames\":"<<T<<",\"grains\":"<<N
          <<",\"dt\":"<<dt<<",\"substeps\":"<<sub<<",\"half_x\":"<<hx<<",\"half_z\":"<<hz<<",\"friction\":"<<mu<<",\"compression\":0"
          <<",\"group\":"<<group+1<<",\"size_mix\":\""<<(shipped?"shipped":"legacy")<<"\",\"mass_kg\":"<<mass<<",\"start_frame\":"<<start<<",\"stop_frame\":"<<stop<<",\"speed\":"<<speed<<",\"brake_frames\":"<<brake<<",\"stiffness\":"<<kn
          <<",\"peak_overlap\":"<<peak<<",\"max_speed\":"<<sqrt(maxSpeed)<<",\"contact_ticks\":"<<contacts<<",\"plate_ticks\":"<<panel<<",\"boxes\":[";
        int k=0;
        for(auto b:boxes)f<<(k++?",":"")<<"["<<b.c.x<<","<<b.c.y<<","<<b.c.z<<","<<b.h.x<<","<<b.h.y<<","<<b.h.z<<"]";
        f<<"]}\n";f.close();
        fs::rename(folder/"input.tmp",folder/"input.json");
    }
};
#ifndef EX13_GENERATION_LIBRARY
int main(int argc,char** argv){
    if(argc<2)return 1;
    fs::path root=argv[1];fs::create_directories(root);
    int sub=argc>2?stoi(argv[2]):80;
    int workers=argc>3?clamp(stoi(argv[3]),1,3):3;
    ofstream out(root/"manifest.csv");out<<setprecision(16)<<"folder,split,family,seed,frames,grains,dt,half_x,half_z\n";
    vector<int> order;
    for(int i=0;i<total;i++){
        Scene s(i,sub);
        out<<s.name<<','<<s.split<<','<<families[s.type]<<','<<s.seed<<','<<T<<','<<N<<','<<dt<<','<<s.hx<<','<<s.hz<<'\n';
        if(!fs::exists(root/s.name/"input.json"))order.push_back(i);
    }
    out.close();
    // Emit at least one sustained, full-mix sample of every family per split first.
    auto priority=[](int i){int g=i/4;return (i%4)*1000+(g%8)*100+(g<64?2*g:g<80?g-63:g-40);};
    stable_sort(order.begin(),order.end(),[&](int a,int b){return priority(a)<priority(b);});
    atomic<int> task{0},done{0};
    vector<thread> pool;
    for(int i=0;i<workers;i++)pool.emplace_back([&]{
        for(;;){
            int k=task++;
            if(k>=int(order.size()))break;
            Scene s(order[k],sub);
            try{s.run(root);}catch(const exception& e){cerr<<s.name<<": "<<e.what()<<endl;continue;}
            int n=++done;if(n%8==0)cout<<"Complete "<<n<<endl;
        }
    });
    for(auto& t:pool)t.join();
    return done==int(order.size())?0:2;
}
#endif
