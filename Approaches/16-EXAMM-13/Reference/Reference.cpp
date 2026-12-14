#include "Fixture.h"
#include "../../13-EXAMM-10/Data/Surface.h"
using namespace std;
using ex10::V;using ex10::dot;using ex10::norm2;using ex10::cross;
namespace fs=std::filesystem;
constexpr int K=fixture::count;
constexpr double pi=3.141592653589793;
using fixture::Load;

// 144 fixed IDs spanning all seven radii. Take the highest original centres
// per class. Use exactly the same IDs for both arrangements and all speeds.
Load selectLoad(const vector<Grain>& bed){
    vector<unsigned> order(bed.size());
    vector<float> radii;
    for(unsigned i=0;i<bed.size();++i){
        order[i]=i;
        if(find(radii.begin(),radii.end(),bed[i].r)==radii.end())radii.push_back(bed[i].r);
    }
    sort(radii.begin(),radii.end());
    if(radii.size()!=7)throw runtime_error("Wrong grain classes");
    auto key=[&](unsigned i,unsigned j){return bed[i].y==bed[j].y?i<j:bed[i].y>bed[j].y;};
    partial_sort(order.begin(),order.begin()+50000,order.end(),key);
    int left[]={32,30,29,24,17,9,3};
    Load out{};int k=0;
    for(int j=0;j<50000&&k<K;j++){
        unsigned i=order[j];auto a=bed[i];
        int r=int(find(radii.begin(),radii.end(),a.r)-radii.begin());
        if(left[r]>0){--left[r];out[k++]={i,a};}
    }
    if(k!=K)throw runtime_error("Missing upper bed IDs");
    mt19937 rng(13056177);
    for(int j=K-1;j>0;j--)swap(out[j],out[rng()%(j+1)]);
    return out;
}

struct Body{V p,v,w,f,t;double r,m,I;};
struct DEM{
    array<Body,K> a{};
    vector<V> memory=vector<V>(K*(K+9));
    double kn=36;
    explicit DEM(const Load& seed){
        for(int i=0;i<K;i++){
            auto g=seed[i].g;double r=g.r,m=1600*(4*pi/3)*r*r*r;
            a[i]={{g.x,g.y,g.z},{},{},{},{},r,m,.4*m*r*r};
        }
    }
    void step(double height,double vy,double h,bool prep=false,double halfX=0){
        for(auto& b:a){b.f={0,-9.80665*b.m,0};b.t={};}
        auto apply=[&](int i,int j,V n,double depth,V wall){
            auto& x=a[i];auto& shear=memory[i*(K+9)+j];
            if(depth<=0){shear={};return;}
            double mass=x.m;
            V rel=x.v-wall-cross(x.w*x.r,n);
            if(j<K){
                auto& y=a[j];
                rel-=y.v+cross(y.w*y.r,n);
                mass=mass*y.m/(mass+y.m);
            }
            double vn=dot(n,rel),damp=sqrt(kn*mass);
            V tangent=rel-n*vn;
            shear+=tangent*h-n*dot(n,shear);
            double fn=max(0.,kn*depth-.42*damp*vn),mu=(j<K?.56:.38),kt=.45*kn;
            V friction=shear*(-kt)-tangent*(.14*damp);
            if(norm2(friction)>fn*fn*mu*mu){
                friction=friction*(fn*mu/sqrt(norm2(friction)));
                shear=(friction+tangent*(.14*damp))*(-1./kt);
            }
            if(fn==0)shear={};
            V f=n*fn+friction,m=cross(friction,n);
            x.f+=f;x.t+=m*x.r;
            if(j<K){auto& y=a[j];y.f-=f;y.t+=m*y.r;}
        };
        for(int i=0;i<K;++i){
            auto& b=a[i];auto p=b.p;
            for(int j=i+1;j<K;j++){
                V d=p-a[j].p;double l2=norm2(d),r=b.r+a[j].r;
                if(l2>=r*r){memory[i*(K+9)+j]={};continue;}
                double len=sqrt(l2);
                apply(i,j,d*(1/len),r-len,{});
            }
            V q=p-V{0,height,0};
            auto box=[&](int k,V centre,V half){
                V d=q-centre;
                V a{d.x-clamp(d.x,-half.x,half.x),d.y-clamp(d.y,-half.y,half.y),d.z-clamp(d.z,-half.z,half.z)};
                double len=sqrt(norm2(a));
                if(len<=0)throw runtime_error("Grain centre crossed solid");
                apply(i,K+k,a*(1/len),b.r-len,{0,vy,0});
            };
            if(p.z+b.r>-.052)throw runtime_error("Near slot zone");
            box(0,{0,-.0015,-.058},{.053,.0015,.006});
            box(1,{0,.0195,-.0655},{.056,.0225,.0015});
            if(prep){
                apply(i,K+4,{0,0,-1},p.z+b.r+.053,{});
                apply(i,K+5,{-1,0,0},p.x+b.r-halfX,{});
                apply(i,K+6,{1,0,0},b.r-p.x-halfX,{});
            }
        }
        for(auto& b:a){
            b.v+=b.f*(h/b.m);b.w+=b.t*(h/b.I);
            if(prep){b.v=b.v*exp(-35*h);b.w=b.w*exp(-50*h);}
            b.p+=b.v*h;
            if(!isfinite(norm2(b.p)) || abs(b.p.x)+b.r>.053 || b.p.z+b.r>-.0025 || b.p.y-b.r<.055)
                throw runtime_error("Reference left isolated rear region");
        }
    }
    void advance(int frame,int speed,int sub){
        double y0=fixture::height(frame,speed),y1=fixture::height(frame+1,speed);
        double vy=(y1-y0)/fixture::dt,h=fixture::dt/(5*sub);
        for(int k=0;k<5*sub;k++)step(y0+k*h*vy,vy,h);
    }
};
Load prepare(Load input,int width){
    for(int i=0;i<K;i++){
        auto& b=input[i].g;
        b.x=(i%width-(width-1)*.5)*.0032;
        b.y=.1017+(i/(width*3))*.0032;
        b.z=-.0585+((i/width)%3-1)*.0032;
    }
    DEM p(input);
    for(int tick=0;tick<8000;tick++)p.step(fixture::height(0,0),0,.00003125,true,width*.0016+.0002);
    for(int i=0;i<K;++i){
        V q=p.a[i].p;
        input[i].g.x=float(q.x);input[i].g.y=float(q.y);input[i].g.z=float(q.z);
    }
    return input;
}
double rms(const DEM& x,const DEM& y){
    double total=0;
    for(int i=0;i<K;i++)total+=norm2(x.a[i].p-y.a[i].p);
    return 1000*sqrt(total/K);
}
int main(int argc,char** argv)try{
    if(argc!=3)throw runtime_error("Reference.exe Bed.bin folder");
    auto seed=selectLoad(fixture::readBed(argv[1]));
    fs::path out=argv[2];fs::create_directories(out);
    ofstream summary(out/"refinement.csv");summary.exceptions(ios::badbit|ios::failbit);
    summary<<"width,speed,frame,ms_vs_stop,rms80_160_mm,rms160_320_mm,rms80_320_mm,rms36_72_mm,min_z,max_z,min_y\n";
    for(int row:{8,16}){
        auto initial=prepare(seed,row);
        ofstream ids(out/("seed"+to_string(row)+".bin"),ios::binary);
        ids.exceptions(ios::badbit|ios::failbit);ids.write((char*)initial.data(),sizeof(initial));ids.close();
        for(int speed:fixture::speeds){
            DEM a(initial),b(initial),c(initial),d(initial);d.kn=72;
            string name=fixture::label(row,speed);
            cout<<name<<endl;
            ofstream log(out/(name+"-DEM.bin"),ios::binary);
            log.exceptions(ios::badbit|ios::failbit);
            for(int f=0;f<=fixture::last;f++){
                if(f){a.advance(f-1,speed,80);b.advance(f-1,speed,160);c.advance(f-1,speed,320);d.advance(f-1,speed,320);}
                double lo=1,hi=-1,ylow=1;
                for(auto& x:c.a){
                    Grain g{float(x.p.x),float(x.p.y),float(x.p.z),float(x.r)};
                    lo=min(lo,x.p.z);hi=max(hi,x.p.z);ylow=min(ylow,x.p.y);
                    log.write((char*)&g,sizeof(g));
                }
                summary<<row<<','<<speed<<','<<f<<','<<(f-fixture::stop)*12.5<<','<<rms(a,b)<<','<<rms(b,c)<<','<<rms(a,c)<<','<<rms(c,d)<<','<<lo<<','<<hi<<','<<ylow<<'\n';
            }
        }
    }
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
