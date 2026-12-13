// Standalone CPU audit of post-projection float4 snapshots. C++17, no GPU API.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Id=std::uint32_t;
using Count=std::uint64_t;
struct Grain {float x,y,z,r;};
static_assert(sizeof(Grain)==16 && std::numeric_limits<float>::is_iec559,"Need IEEE float4 data");
using Bed=std::vector<Grain>;

Bed readBed(const std::filesystem::path& file){
    const auto bytes=std::filesystem::file_size(file);
    if(!bytes || bytes%sizeof(Grain) || bytes/sizeof(Grain)>=std::numeric_limits<Id>::max())
        throw std::runtime_error("Expected a nonempty array of float4 records");
    Bed bed(bytes/sizeof(Grain));
    std::ifstream in(file,std::ios::binary);
    if(!in.read(reinterpret_cast<char*>(bed.data()),std::streamsize(bytes)))
        throw std::runtime_error("Could not read entire snapshot");
    return bed;
}

// The grid is rebuilt from the raw centres and radii in each file. A one-cell
// empty halo on every face permits contiguous x-runs without edge conditions.
struct Grid {
    Bed sorted;
    std::vector<Id> first,original;
    std::size_t strideY=0,strideZ=0;
    explicit Grid(const Bed& bed){
        double x=bed.at(0).x,y=bed[0].y,z=bed[0].z,X=x,Y=y,Z=z,r=0;
        for(const auto& g:bed){
            if(!(std::isfinite(g.x)&&std::isfinite(g.y)&&std::isfinite(g.z)&&std::isfinite(g.r)&&g.r>0))
                throw std::runtime_error("Invalid centre or radius");
            x=std::min(x,double(g.x));y=std::min(y,double(g.y));z=std::min(z,double(g.z));
            X=std::max(X,double(g.x));Y=std::max(Y,double(g.y));Z=std::max(Z,double(g.z));
            r=std::max(r,double(g.r));
        }
        // Every strictly overlapping pair differs by at most one cell per axis.
        // Increasing the width for unusually sparse inputs preserves this bound.
        double h=2*r*(1+1e-12);
        auto extent=[&](double span){return 3+std::floor(span/h);};
        while(extent(X-x)*extent(Y-y)*extent(Z-z)>32000000.)h*=2;
        strideY=std::size_t(extent(X-x));
        strideZ=strideY*std::size_t(extent(Y-y));
        first.resize(1+strideZ*std::size_t(extent(Z-z)));
        auto cell=[&](const Grain& g){
            return 1+std::size_t((g.x-x)/h)+strideY*(1+std::size_t((g.y-y)/h))
                  +strideZ*(1+std::size_t((g.z-z)/h));
        };
        for(const auto& g:bed)++first[cell(g)+1];
        std::partial_sum(first.begin(),first.end(),first.begin());
        std::vector<Id> cursor=first;
        sorted.resize(bed.size());
        original.resize(bed.size());
        for(Id i=0;i<bed.size();++i){
            Id j=cursor[cell(bed[i])]++;
            sorted[j]=bed[i];
            original[j]=i;
        }
    }

    template<class Visit> void overlaps(Visit visit)const{
        for(std::size_t c=0;c+1<first.size();++c){
            const Id begin=first[c],end=first[c+1];
            if(begin==end)continue;
            // Visit the remainder of this cell and its +x neighbor, then the
            // three cells at +y, then the nine cells on the next z plane.
            const std::size_t up=c+strideY, back=c+strideZ;
            const std::array<std::size_t,4> centres={up,back-strideY,back,back+strideY};
            for(Id i=begin;i<end;++i){
                const Grain& a=sorted[i];
                const double x=a.x,y=a.y,z=a.z,r=a.r;
                const auto scan=[&](Id j,Id stop){
                    for(;j<stop;++j){
                        const Grain& b=sorted[j];
                        const double dx=x-b.x,dy=y-b.y,dz=z-b.z,rr=r+b.r;
                        const double square=dx*dx+dy*dy+dz*dz;
                        if(square<rr*rr){
                            const double d=rr-std::sqrt(square);
                            if(d>0)visit(i,j,d,rr);
                        }
                    }
                };
                scan(i+1,first[c+2]);
                for(auto k:centres)scan(first[k-1],first[k+2]);
            }
        }
    }
};

// Compare the exact unordered pair IDs, including multiplicity, rather than
// allowing a missed pair to cancel an accidental duplicate in a count.
void selfTest(){
    constexpr float r=1.f/1024;
    Bed b={{0,0,0,r},{2*r,0,0,r},{0,0,0,r},{-r,0,0,r},{0,r,0,r/2},
           {0,0,-r,r/2},{r,r,r,r},{-r,-r,-r,r},{2*r-1e-8f,0,0,r}};
    std::mt19937 rng(364023);
    auto uniform=[&](){return double(rng())/4294967296.;};
    auto point=[&](){return float((uniform()-.5)*14*r);};
    for(int i=0;i<512;++i)b.push_back({point(),point(),point(),float((.3+.7*uniform())*r)});
    for(int test=0;test<3;++test){
        if(test==1)for(auto& g:b)g.z=0;
        if(test==2)b.resize(1);
        Grid grid(b);
        std::set<std::pair<Id,Id>> expected;
        for(Id i=0;i<b.size();++i)for(Id j=i+1;j<b.size();++j){
            const auto& a=b[i];const auto& c=b[j];
            const auto distance=std::hypot(double(a.x)-c.x,double(a.y)-c.y,double(a.z)-c.z);
            if(distance<double(a.r)+c.r)expected.emplace(i,j);
        }
        grid.overlaps([&](Id i,Id j,double depth,double span){
            Id a=grid.original[i],c=grid.original[j];
            if(!(depth>0 && depth<=span) || expected.erase(std::minmax(a,c))!=1)
                throw std::logic_error("Grid self-test found an invalid or duplicate pair");
        });
        if(!expected.empty())throw std::logic_error("Grid self-test missed a pair");
    }
}

std::string csvName(const std::filesystem::path& p){
    const auto s=p.stem().string();
    if(s.find_first_of(",\"\r\n")==std::string::npos)return s;
    std::string out="\"";
    for(char c:s){if(c=='"')out+='"';out+=c;}
    return out+'"';
}
// Location audit only for motion(0,73), the last step of frame 74.
// Distance from the pair midpoint to the solid rear plate, in mm.
double rearDistance(const Grain& a,const Grain& b){
    const double x=500.*(double(a.x)+b.x)-66., y=500.*(double(a.y)+b.y)-18., z=500.*(double(a.z)+b.z)-50.;
    const double cy=std::cos(-.15),sy=std::sin(-.15),cx=std::cos(.10),sx=std::sin(.10);
    const double X=cy*x-sy*z,Y=sx*(sy*x+cy*z)+cx*y,Z=cx*(sy*x+cy*z)-sx*y;
    return std::hypot(std::max(0.,std::abs(X)-56.),std::max(0.,std::abs(Y-19.5)-22.5),
                      std::max(0.,std::abs(Z+65.5)-1.5));
}
void dig(const std::filesystem::path& file){
    const std::string name=file.stem().string();
    if(name.size()<4||name.substr(name.size()-3)!="-74")throw std::invalid_argument("Expected straight frame 74");
    const Grid grid(readBed(file));
    std::vector<bool> affected(grid.sorted.size());
    Count pairs=0,near=0,deep=0,deepNear=0,deepOuter=0,coincident=0;
    grid.overlaps([&](Id i,Id j,double d,double rr){
        const double dist=rearDistance(grid.sorted[i],grid.sorted[j]);
        ++pairs;near+=dist<=3;
        if(d<=.5*rr)return;
        affected[i]=affected[j]=true;
        ++deep;deepNear+=dist<=3;deepOuter+=dist>3&&dist<=10;coincident+=d==rr;
    });
    std::cout<<csvName(file)<<','<<pairs<<','<<near<<','<<deep<<','<<deepNear<<','<<deepOuter<<','
             <<std::count(affected.begin(),affected.end(),true)<<','<<coincident<<'\n';
}
void report(const std::filesystem::path& file){
    const Grid grid(readBed(file));
    const auto n=grid.sorted.size();
    std::vector<Id> degree(n);
    std::vector<double> depths;
    depths.reserve(3*n);
    Count above44=0,above9=0,above50=0;
    double sum=0,peak=0,ratio=0;
    grid.overlaps([&](Id i,Id j,double d,double rr){
        ++degree[i];++degree[j];
        depths.push_back(d);
        sum+=d;peak=std::max(peak,d);ratio=std::max(ratio,d/rr);
        above44+=d>44.e-6;above9+=d>.09*rr;above50+=d>.50*rr;
    });
    const auto pairs=depths.size();
    const auto degreeSum=std::accumulate(degree.begin(),degree.end(),Count(0));
    if(degreeSum!=2*pairs || above50>above9)throw std::logic_error("Inconsistent overlap totals");
    const auto maxDegree=*std::max_element(degree.begin(),degree.end());
    const auto touched=std::count_if(degree.begin(),degree.end(),[](Id k){return k>0;});
    // Nearest-rank empirical quantiles. Successive ranks use the remaining tail.
    std::size_t start=0;
    auto quantile=[&](std::size_t percent){
        if(pairs==0)return 0.;
        const auto k=(pairs*percent+99)/100-1;
        std::nth_element(depths.begin()+start,depths.begin()+k,depths.end());
        start=k;
        return depths[k]*1e6;
    };
    const auto p50=quantile(50),p95=quantile(95),p99=quantile(99);
    std::cout<<csvName(file)<<','<<n<<','<<pairs<<','<<(pairs?sum*1e6/pairs:0.)
             <<','<<p50<<','<<p95<<','<<p99<<','<<peak*1e6<<','<<ratio
             <<','<<above44<<','<<above9<<','<<above50<<','<<double(degreeSum)/n<<','
             <<maxDegree<<','<<touched<<'\n';
}
} // namespace

int main(int argc,char** argv)try{
    if(argc<2)throw std::invalid_argument("Usage: Geometry.exe <snapshot.bin> [snapshot.bin ...]");
    selfTest();
    if(std::string(argv[1])=="--dig"){
        if(argc<3)throw std::invalid_argument("Need straight frame 74 snapshot(s)");
        std::cout<<"snapshot,pairs,near_rear_3mm,over_50pct,severe_rear_3mm,severe_rear_3to10mm,severe_grains,coincident_pairs\n";
        for(int i=2;i<argc;++i)dig(argv[i]);
        std::cout.flush();
        return std::cout?0:1;
    }
    std::cout<<std::setprecision(12)
             <<"snapshot,grains,overlapping_pairs,mean_overlap_um,p50_overlap_um,p95_overlap_um,p99_overlap_um,"
               "max_overlap_um,max_overlap_fraction,over_44um,over_9pct,over_50pct,mean_degree,max_degree,grains_with_overlap\n";
    for(int i=1;i<argc;++i)report(argv[i]);
    std::cout.flush();
    return std::cout?0:1;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
