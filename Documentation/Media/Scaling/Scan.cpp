// Offline geometric measurements on saved particle coordinates.
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>
using namespace std;
struct Counts {
    long long pairs=0;
    double depth=0;
};
template<int D> Counts scan(const vector<float>& p, double limit, bool brute=false) {
    int n=int(p.size())/D;
    const int side=int(1./limit)+6,plane=side*side;
    vector<int> grid(D==3?plane*side:plane,-1),list(n);
    auto cell=[&](float x){return clamp(int(x/limit)+2,1,side-2);};
    Counts stats;
    auto pair=[&](const float* a,const float* b) {
        double sum=0;
        for(int k=0;k<D;++k) {
            double delta=double(a[k])-b[k];
            sum+=delta*delta;
        }
        if(sum<limit*limit) {
            ++stats.pairs;
            stats.depth+=100.*(1.-sqrt(sum)/limit);
        }
    };
    for(int i=0;i<n;++i) {
        auto a=&p[i*D];
        for(int k=0;k<D;++k)if(!isfinite(a[k]))throw runtime_error("Nonfinite position");
        if(brute){for(int j=0;j<i;++j)pair(a,&p[j*D]);continue;}
        int at=cell(a[0])+side*cell(a[1])+(D==3?plane*cell(a[2]):0);
        for(int z=D==3?-plane:0;z<=(D==3?plane:0);z+=plane)
            for(int y=-side;y<=side;y+=side)
                for(int x=-1;x<=1;++x)
                    for(int j=grid[at+x+y+z];j!=-1;j=list[j])pair(a,&p[j*D]);
        list[i]=grid[at];grid[at]=i;
    }
    return stats;
}
template<int D> void test() {
    mt19937 seed(13216);
    vector<float> p(300*D);
    for(float& x:p)x=uniform_real_distribution<float>(-.02f,.06f)(seed);
    for(double limit:{.0072,.0136,.025}){
        auto actual=scan<D>(p,limit),expected=scan<D>(p,limit,true);
        if(actual.pairs!=expected.pairs||abs(actual.depth-expected.depth)>1e-7)
            throw runtime_error("Neighbour mismatch");
    }
}
template<int D> void read(istream& f,int n,bool ref) {
    vector<float> p(n*D);
    cout<<setprecision(14);
    for(int t=0;t<=300;++t) {
        f.read(reinterpret_cast<char*>(p.data()),p.size()*sizeof(float));
        if(!f)throw runtime_error("Missing position data");
        bool sampled=(D==3 && (t%75==0 || t==1 || t==60 || t==299));
        if(!sampled && ref)continue;
        Counts overlap=scan<D>(p,D==3?.0136:.0072);
        cout<<t<<','<<overlap.pairs<<','<<overlap.depth/max(1LL,overlap.pairs)<<',';
        if(sampled)cout<<scan<D>(p,.025).pairs;
        cout<<'\n';
    }
    if(f.peek()!=EOF)throw runtime_error("Extra frames");
}
int main(int argc,char** argv)try{
    if(argc==1){test<2>();test<3>();cout<<"PASS spatial index and all-pairs comparison\n";return 0;}
    if(argc!=5)throw runtime_error("Scan.exe DIM PARTICLES REFERENCE INPUT");
    int d=stoi(argv[1]),n=stoi(argv[2]);
    if(n<2||n>30000||(d!=3&&d!=2))throw runtime_error("Unexpected size");
    ifstream input(argv[4],ios::binary);
    bool reference=stoi(argv[3])!=0;
    if(d==2)read<2>(input,n,reference);else read<3>(input,n,reference);
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
