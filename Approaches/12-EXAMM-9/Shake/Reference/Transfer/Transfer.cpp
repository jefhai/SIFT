// Independent contact relay test. Use the offline CPU force law and no scene data.
#define EX9_GENERATION_LIBRARY
#include "../../../Data/Generate.cpp"
namespace {
constexpr unsigned seeds[]={301019,345967,414977,482659,511823,593783};
constexpr double halfPlate=.0015,halfLane=.00298,velocity=.009/(4*dt);
constexpr double minForce=1e-12;
constexpr int divider=N;
struct ForceLog {
    vector<V> f=vector<V>(N*(N+1));
    vector<int> active;
    bool touched[N]{};
    void clear(){
        for(int k:active)f[k]={};
        active.clear();
    }
    void record(int i,int j,V force){
        if(norm2(force)==0)return;
        int k=i*(N+1)+j;
        f[k]=force;active.push_back(k);
        if(j==divider)touched[i]=true;
    }
};
struct Witness {
    int tick=-1,src=-2,hops=-1;
    double force=0;
};
struct Track {
    array<Witness,N> w{};
    // A changed grain force can influence another grain only after integration.
    // Repeated edges at the same tick never form a multi-hop path.
    void observe(int t,const ForceLog& hold,const ForceLog& moving){
        auto compare=[&](int k){
            int i=k/(N+1),j=k%(N+1);
            V df=moving.f[k]-hold.f[k];
            if(norm2(df)<=minForce*minForce)return;
            auto reached=[&](int id){return w[id].tick>=0&&w[id].tick<t;};
            auto pass=[&](int from,int to){
                if(w[to].tick<0&&reached(from))
                    w[to]={t,from,w[from].hops+1,sqrt(norm2(df))};
            };
            if(j==divider){
                if(w[i].tick<0||w[i].tick==t)w[i]={t,-1,0,sqrt(norm2(df))};
            }else{pass(i,j);pass(j,i);}
        };
        for(int k:moving.active)compare(k);
        for(int k:hold.active)if(norm2(moving.f[k])==0)compare(k);
    }
};

struct Chain:Scene {
    explicit Chain(unsigned seed):Scene(0,224){
        mt19937 rng(seed);
        auto uniform=[&](double a,double b){return a+(b-a)*double(rng())/4294967296.;};
        for(int i=0;i<N;i++){
            auto& b=a[i];b={};
            int j=i%(N/2),column=j/6;
            double side=i<N/2?-1:1;
            b.r=uniform(.00088,.00096);
            b.m=4./3*pi*1600*pow(b.r,3);
            b.inertia=.4*b.m*b.r*b.r;
            // Each side has eleven close columns of six and six remote controls.
            double x=column==11?.090:halfPlate+.00101+column*.00197;
            b.p={side*(x+uniform(-.00002,.00002)),b.r+.00002+((j/3)%2)*.002,
                 (j%3-1)*.00196+uniform(-.000015,.000015)};
        }
    }
    void integrate(double wallX,double vx,bool pairs,ForceLog& log){
        log.clear();
        for(int i=0;i<N;i++){
            auto& b=a[i];b.f={0,-9.80665*b.m,0};b.t={};
            mu=.53;
            pairForce(i,N,{0,1,0},b.r-b.p.y);
            pairForce(i,N+1,{0,0,1},b.r-halfLane-b.p.z);
            pairForce(i,N+2,{0,0,-1},b.r-halfLane+b.p.z);
            double s=i<N/2?-1:1;
            mu=.38;
            V before=b.f;
            pairForce(i,N+5,{s,0,0},b.r+halfPlate-s*(b.p.x-wallX),{vx,0,0});
            log.record(i,divider,b.f-before);
        }
        if(pairs)for(int i=0;i<N;i++)for(int j=i+1;j<N;j++){
            V d=a[i].p-a[j].p;
            double r=a[i].r+a[j].r;
            if(norm2(d)>=r*r){xi[i*(N+7)+j]={};continue;}
            double len=sqrt(norm2(d));
            V before=a[i].f;
            pairForce(i,j,d*(1/len),r-len);
            log.record(i,j,a[i].f-before);
        }
        for(int i=0;i<N;i++){
            auto& b=a[i];b.v+=b.f*(h/b.m);b.w+=b.t*(h/b.inertia);b.p+=b.v*h;
            if(!isfinite(norm2(b.p))||norm2(b.v)>100)throw runtime_error("Unstable test");
        }
    }
};

struct Trial {
    Chain hold,plus,minus;
    ForceLog f0,fp,fm;
    Track pos,neg;
    array<array<double,4>,N> odd{};
    Trial(const Chain& start,int sub,bool pairs):hold(start),plus(start),minus(start){
        hold.h=plus.h=minus.h=dt/sub;
        for(int t=0;t<4*sub;t++){
            double dx=t*hold.h*velocity;
            hold.integrate(0,0,pairs,f0);
            plus.integrate(dx,velocity,pairs,fp);
            minus.integrate(-dx,-velocity,pairs,fm);
            pos.observe(t,f0,fp);
            neg.observe(t,f0,fm);
            if((t+1)%sub==0)for(int i=0;i<N;i++)
                odd[i][t/sub]=.5*(plus.a[i].p.x-minus.a[i].p.x);
        }
    }
    bool direct(int i)const{return f0.touched[i]||fp.touched[i]||fm.touched[i];}
};

void run(unsigned seed,ostream& csv){
    Chain start(seed);
    ForceLog log;
    for(int t=0;t<12*224;t++)start.integrate(0,0,true,log);
    for(int sub:{224,448}){
        Trial solid(start,sub,true),removed(start,sub,false);
        for(int i=0;i<N;i++){
            const Witness& plus=solid.pos.w[i];const Witness& minus=solid.neg.w[i];
            bool direct=solid.direct(i);
            const char* group=direct?"direct":(plus.tick>=0||minus.tick>=0)?"relayed":"unreached";
            auto& b=start.a[i];
            csv<<seed<<','<<sub<<','<<i<<','<<group<<','<<1000*b.p.x<<','<<1000*b.p.y<<','<<1000*b.p.z<<','<<1000*b.r;
            for(auto& arm:{plus,minus})
                csv<<','<<arm.tick<<','<<arm.src<<','<<arm.hops<<','<<arm.force;
            for(auto d:solid.odd[i])csv<<','<<d*1000;
            csv<<','<<removed.direct(i)<<','<<removed.odd[i][3]*1000;
            csv<<','<<1000*(solid.plus.a[i].p.x-solid.hold.a[i].p.x)
               <<','<<1000*(solid.hold.a[i].p.x-solid.minus.a[i].p.x)
               <<','<<solid.fp.touched[i]<<','<<solid.fm.touched[i]<<','<<solid.f0.touched[i]<<'\n';
        }
    }
}
}
int main(int argc,char** argv){
    if(argc!=2)return 1;
    ofstream out(argv[1]);out.exceptions(ios::failbit|ios::badbit);
    out<<setprecision(11)<<"seed,substeps,id,group,x_mm,y_mm,z_mm,r_mm,"
        "plus_tick,plus_from,plus_hops,plus_delta_N,minus_tick,minus_from,minus_hops,minus_delta_N,"
        "odd1_mm,odd2_mm,odd3_mm,odd4_mm,off_direct,off_odd4_mm,plus_vs_hold_mm,hold_vs_minus_mm,"
        "touched_plus,touched_minus,touched_hold\n";
    for(auto seed:seeds)run(seed,out);
}
