// C++17 offline audit of all lexically ordered snapshots in one run directory.
// Input is raw little-endian float4 (x,y,z,r in metres), in permanent ID order.
// 1 = usage or I/O, 2 = length, 3 = nonfinite, 4 = radius or identity failure.
// Rounded side and floor leaks are counted above 1 micrometre to allow float
// rounding. The open volume has no ceiling. Lift is a height proxy only.
#define main archived_geometry_program
#include "../../04-EXAMM-2/Dense3D/Geometry.cpp"
#undef main

namespace {
using namespace std;
using Path=filesystem::path;
constexpr size_t fullCount=1850398;
struct BadInput{int code;};
Bed checkedBed(const Path& file,const Bed* reference){
    if(filesystem::file_size(file)!=fullCount*sizeof(Grain))throw BadInput{2};
    auto p=readBed(file);
    for(size_t i=0;i<p.size();++i){
        const auto& g=p[i];
        if(!isfinite(g.x)||!isfinite(g.y)||!isfinite(g.z)||!isfinite(g.r))throw BadInput{3};
        if(!(g.r>0&&g.r<.003f)||(reference&&g.r!=(*reference)[i].r))throw BadInput{4};
    }
    return p;
}
double square(double v){return v*v;}
double offset2(const Grain& a,const Grain& b){
    return square(double(a.x)-b.x)+square(double(a.y)-b.y)+square(double(a.z)-b.z);
}
struct History{
    vector<bool> peakIDs;
    size_t peak=0;
    Bed previous;
    explicit History(const Bed& initial):peakIDs(initial.size()),previous(initial){}
};
void inspect(const Path& file,const Bed& bed,History& history){
    auto p=checkedBed(file,&bed);
    size_t above=0,held=0,retained=0,below=0,outside=0,leaks=0,moved=0;
    double mass=0,highMass=0,heldMass=0,sumY=0,top=-numeric_limits<double>::infinity();
    double peakLeak=0,drift=0,displacement=0,change=0;
    for(size_t i=0;i<p.size();++i){
        const auto& a=p[i];
        double r=a.r,y=a.y,m=1600.*4.*3.141592653589793/3.*r*r*r;
        mass+=m;sumY+=y;top=max(top,y);
        const double dx=max(0.,abs(double(a.x))-.218),dz=max(0.,abs(double(a.z))-.143);
        const double side=sqrt(dx*dx+dz*dz)+r-.032,floor=r-y;
        outside+=side>1.e-6;below+=floor>1.e-6;
        leaks+=max(side,floor)>1.e-6;peakLeak=max(peakLeak,max(side,floor));
        const double d2=offset2(a,bed[i]);
        displacement+=d2;moved+=d2>1.e-6;
        drift+=offset2(a,history.previous[i]);
        if(a.y>.075f){
            ++above;highMass+=m;
            if(history.previous[i].y>.075f){
                ++retained;change+=y-history.previous[i].y;
            }
        }
    }
    // Peak is the largest observed lift so far. Held counts only its IDs
    // still elevated now. A new peak defines a fresh set for subsequent rows.
    if(above>history.peak){
        history.peak=above;
        for(size_t i=0;i<p.size();++i)history.peakIDs[i]=p[i].y>.075f;
    }
    for(size_t i=0;i<p.size();++i)if(history.peakIDs[i]&&p[i].y>.075f){
        double r=p[i].r;
        ++held;heldMass+=1600.*4.*3.141592653589793/3.*r*r*r;
    }
    Grid grid(p);
    vector<float> depths;
    depths.reserve(3*p.size());
    Count severe=0;
    double sum=0,peak=0,sumFraction=0,peakFraction=0;
    grid.overlaps([&](Id,Id,double depth,double span){
        depths.push_back(float(depth*1.e6));
        severe+=depth>.5*span;
        sum+=depth;peak=max(peak,depth);
        sumFraction+=depth/span;peakFraction=max(peakFraction,depth/span);
    });
    auto pairs=depths.size();
    double p99=0;
    if(pairs){
        auto cut=depths.begin()+(pairs*99+99)/100-1;
        nth_element(depths.begin(),cut,depths.end());p99=*cut;
    }
    cout<<csvName(file)<<','<<p.size()<<','<<mass<<','<<sumY*1000/p.size()<<','<<top*1000<<','
        <<above<<','<<1000*highMass<<','<<history.peak<<','<<held<<','<<1000*heldMass<<','<<retained<<','
        <<(retained?1000*change/retained:0.)<<','<<moved<<','<<1000*sqrt(displacement/p.size())<<','
        <<1000*sqrt(drift/p.size())<<','<<below<<','<<outside<<','<<leaks<<','<<peakLeak*1.e6<<','
        <<pairs<<','<<(pairs?sum*1.e6/pairs:0.)<<','<<p99<<','<<peak*1.e6<<','
        <<(pairs?sumFraction/pairs:0.)<<','<<peakFraction<<','<<severe<<endl;
    history.previous.swap(p);
}
}
int main(int argc,char** argv)try{
    if(argc!=3)return 1;
    const Bed bed=checkedBed(argv[1],nullptr);
    vector<Path> snapshots;
    for(auto& item:filesystem::directory_iterator(argv[2]))
        if(item.is_regular_file()&&item.path().extension()==".bin")snapshots.push_back(item.path());
    if(snapshots.empty())return 1;
    sort(snapshots.begin(),snapshots.end());
    History history(bed);
    cout<<setprecision(13)
        <<"snapshot,grains,mass_kg,mean_y_mm,top_y_mm,above75,lift_g,peak_above75,held_above75,held_g,"
          "retained_previous,retained_dy_mm,moved_1mm,rms_from_bed_mm,rms_from_previous_mm,"
          "floor_leaks,side_leaks,leaks,max_leak_um,overlapping_pairs,mean_overlap_um,p99_overlap_um,"
          "max_overlap_um,mean_overlap_fraction,max_overlap_fraction,over_50pct\n";
    for(const auto& f:snapshots)inspect(f,bed,history);
    return cout?0:1;
}catch(const BadInput& bad){return bad.code;}catch(...){return 1;}
