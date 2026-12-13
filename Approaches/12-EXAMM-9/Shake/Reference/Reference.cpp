// Small, independent plate assay. No scene, GPU, DLL, network or trained state.
#define EX9_GENERATION_LIBRARY
#include "../../Data/Generate.cpp"
#include <numeric>
using namespace std;
namespace {
constexpr double width=.003,H=.003;
constexpr double frameTime=1./60;
const Pose initial{{},-.09,-.15};
constexpr unsigned seeds[]={104729,130363,155921,181081,205019,229469};

// Same diameter classes and mixture weights as the large bed. Round the
// cumulative number distribution to a stratified sample of N grains.
array<double,N> sample(unsigned seed){
    double sizes[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    double fraction[]={.054,.083,.135,.192,.227,.191,.118};
    double radii[7],count[7],total=0;
    for(int k=0;k<7;k++){
        radii[k]=sqrt(sizes[k]*sizes[k+1])*.0005;
        total+=fraction[k]/pow(radii[k],3);
        count[k]=total;
    }
    array<double,N> result{};
    int n=0;
    for(int k=0;k<7;k++)while(n<lround(N*count[k]/total))result[n++]=radii[k];
    mt19937 gen(seed);
    shuffle(result.begin(),result.end(),gen);
    return result;
}

struct Rig:Scene {
    int bars;
    double pitch,totalMass=0;
    vector<int> live;
    // Keep independent contact history for simultaneous left and right rims
    // and four lateral boundaries, while sharing the DEM force implementation.
    vector<V> shear=vector<V>(N*27);
    double peakBar=0;
    size_t barCrossings=0;
    Rig(unsigned seed,int bars_,double friction):Scene(0,224),bars(bars_),pitch(.109/(bars+1)){
        mu=friction;
        auto r=sample(seed);
        mt19937 gen(seed^0xca47u);
        auto jitter=[&](){return (double(gen())/4294967296.-.5)*.00024;};
        Frame start(initial);
        for(int i=0;i<N;i++){
            Body& b=a[i];b={};
            b.r=r[i];b.m=4./3*pi*1600*pow(r[i],3);b.inertia=.4*b.m*r[i]*r[i];
            totalMass+=b.m;
            V q{(i%6-2.5)*.0034+jitter(),.00175+(i/36)*.0034+jitter(),((i/6)%6-2.5)*.0034+jitter()};
            b.p=start.world(q);live.push_back(i);
        }
    }
    double remaining()const{
        double m=0;for(int i:live)m+=a[i].m;
        return m;
    }
    int oversized()const{
        return int(count_if(live.begin(),live.end(),[&](int i){return 2*a[i].r>pitch-width;}));
    }
    void tick(const Frame& basis,V c,V vel){
        // First passage is absorbing. The assay does not model recapture.
        auto it=remove_if(live.begin(),live.end(),[&](int i){
            return dot(a[i].p-c,basis.y)<-H-a[i].r;
        });
        if(it!=live.end()){live.erase(it,live.end());rebuild=true;}
        if(live.empty())return;
        if(rebuild){
            near.clear();
            for(int i:live){
                Body& b=a[i];b.base=b.p;
                for(int j:live){
                    if(j<=i)continue;
                    double range=b.r+a[j].r+skin;
                    if(norm2(b.p-a[j].p)<range*range)near.emplace_back(i,j);
                    else xi[i*(N+7)+j]={};
                }
            }
            rebuild=false;
        }
        for(int i:live){
            Body& b=a[i];b.f={0,-9.80665*b.m,0};b.t={};
            V p=b.p-c;
            V q={dot(p,basis.x),dot(p,basis.y),dot(p,basis.z)};
            auto contact=[&](int id,V n,double distance){
                V& history=shear[27*i+id];
                if(distance>=b.r){history={};return;}
                V& temp=xi[i*(N+7)+N+5];
                temp=history;
                pairForce(i,N+5,basis.dir(n),b.r-distance,vel);
                history=temp;
            };
            // Ideal retaining walls along the four sides of the plate.
            contact(22,{1,0,0},.053+q.x);contact(23,{-1,0,0},.053-q.x);
            contact(24,{0,0,1},.052+q.z);contact(25,{0,0,-1},.052-q.z);
            // Exact rounded grain-to-rectangle distance in the cross section.
            // Check the two adjacent bars separately for simultaneous support.
            if(q.y>b.r){
                if(q.y<2*b.r)fill_n(shear.begin()+27*i,bars+1,V{});
                continue;
            }
            double u=(q.x+.0545)/pitch;
            int left=clamp(int(u),0,bars);
            for(int j=max(1,left);j<=min(bars,left+1);j++){
                double x=q.x-(j*pitch-.0545);
                double dx=x-clamp(x,-width*.5,width*.5),dy=q.y-clamp(q.y,-H,0.);
                double d=sqrt(dx*dx+dy*dy);
                if(d>1e-14){
                    if(d<b.r)peakBar=max(peakBar,1-d/b.r);
                    contact(j,{dx/d,dy/d,0},d);
                }else{
                    ++barCrossings;
                    double sx=abs(x)-width*.5,sy=abs(q.y+.5*H)-.5*H;
                    contact(j,sx>sy?V{copysign(1.,x),0,0}:V{0,copysign(1.,q.y+.5*H),0},max(sx,sy));
                }
            }
        }
        for(auto [i,j]:near){
            V delta=a[i].p-a[j].p;
            double r=a[i].r+a[j].r,d2=norm2(delta);
            if(d2<r*r){double d=sqrt(d2);pairForce(i,j,delta*(1/d),r-d);}
            else xi[i*(N+7)+j]={};
        }
        for(int i:live){
            auto& b=a[i];
            b.v+=b.f*(h/b.m);b.w+=b.t*(h/b.inertia);b.p+=b.v*h;
            if(!isfinite(norm2(b.p))||norm2(b.v)>100)throw runtime_error("unstable");
            if(norm2(b.p-b.base)>.25*skin*skin)rebuild=true;
        }
    }
    V frame(int frameIndex,V c,int substeps,bool shake){
        V target{};
        if(shake&&frameIndex>0&&frameIndex<=120){
            double t=frameIndex*frameTime;
            target={.009*sin(t*33),0,.004*sin(t*24)};
        }
        V diff=target-c;
        V vel=diff*min(1/frameTime,.29/max(1e-15,sqrt(norm2(diff))));
        Frame axes(initial);
        h=dt/substeps;
        for(int i=0;i<substeps*2&&!live.empty();i++)tick(axes,c+vel*(h*i),vel);
        return c+vel*frameTime;
    }
};
string run(unsigned seed,int bars,double mu){
    Rig start(seed,bars,mu);
    for(int f=0;f<6;f++)start.frame(0,{},224,false);
    ostringstream report;report<<setprecision(10);
    for(int sub:{224,448}){
        if(sub==448&&mu!=.38)continue;
        for(bool shake:{false,true}){
            Rig s=start;V c{};
            for(int f=0;f<=150;f++){
                if(f)c=s.frame(f,c,sub,shake);
                if(f%15==0)report<<seed<<','<<bars<<','<<mu<<','<<sub<<','<<int(shake)<<','<<f<<','
                    <<s.totalMass*1000<<','<<start.remaining()*1000<<','<<s.remaining()*1000<<','<<s.live.size()
                    <<','<<s.peakBar<<','<<s.barCrossings<<','<<s.oversized()<<'\n';
            }
        }
    }
    return report.str();
}
}
int main(int argc,char** argv){
    if(argc!=2)return 1;
    array<string,36> answers;
    atomic<int> index=0;
    auto worker=[&]{
        for(;;){
            int i=index++;
            if(i>=int(answers.size()))break;
            double mu[]={.38,.22,.56};
            answers[i]=run(seeds[i/6],i%2?21:12,mu[(i/2)%3]);
            cout<<"Run "<<i<<" complete"<<endl;
        }
    };
    thread helper(worker);
    worker();helper.join();
    ofstream out(argv[1]);
    out<<"seed,bars,mu,substeps,shake,frame,loaded_g,after_settle_g,retained_g,held_count,worst_bar_fraction,inside_bar_ticks,oversize_count\n";
    for(auto& s:answers)out<<s;
    return !out;
}
