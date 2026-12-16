// Exercise the production DLLs. Reuse the D3D11 device, loader, timestamp
// queries, 400 Hz phase check, exact bed check and scoop path from EXAMM-13.
#define SIFT_TRIAL_LIBRARY
#include "../../16-EXAMM-13/Bench/Trial.cpp"

namespace friction16 {
constexpr double pi=3.141592653589793;
constexpr Arm model{"EXAMM16","19-EXAMM-16","EXAMM16.dll",-1};
struct Case {
    const char* name;
    float stat,slide,surface,rolling;
    bool legacy=false;
};
constexpr Case cases[]={
    {"default",.56f,.448f,.68f,.02f},
    {"EXAMM13",0,0,0,0,true},
    {"low",.30f,.15f,.40f,.002f},
    {"high",.90f,.81f,1.25f,.10f},
    {"replay",.56f,.448f,.68f,.02f},
    {"static_only",.86f,.448f,.68f,.02f},
    {"sliding_only",.56f,.24f,.68f,.02f},
    {"surface_only",.56f,.448f,1.25f,.02f},
    {"rolling_only",.56f,.448f,.68f,.10f},
};

void command(Pose& p,int frame,bool smoke){
    if(smoke){
        // A short press and lateral stroke across the top of the real bed.
        p.y=.066f-.027f*min(1.f,frame/6.f);
        p.z=.012f+.0035f*max(0,frame-6);
    }else if(frame<=100){
        moveTool(p,frame-1);
    }else if(frame>112 && frame<=148){
        // Two smooth lateral cycles, returning to the centre of the lift.
        double u=(frame-112)/36.;
        p.x=.066f+.016f*float(sin(4*pi*u)*sq(sin(pi*u)));
    }else if(frame>207){
        p.y=.125f+.125f*min(1.f,(frame-207)/24.f);
    }else if(frame>166){
        moveTool(p,123+(frame-166));
    }
}

void ensureFinite(const Observations& obs,int frame){
    for(unsigned i=0;i<N;++i){
        const auto& p=obs.p[i];
        if(!isfinite(p.x)||!isfinite(p.y)||!isfinite(p.z)||p.r!=obs.bed[i].r)
            throw runtime_error("Nonfinite position or changed radius at frame "+
                                to_string(frame)+" ID "+to_string(i));
    }
}

struct Delta {
    unsigned moved=0;
    double sum=0,peak=0;
    void add(const Grain& a,const Grain& b){
        double d2=dist(a,b);
        moved+=d2>1e-10;
        sum+=d2;
        peak=max(peak,d2);
    }
    double rms()const{return sqrt(sum/N)*1000;}
};

// Estimate a slope only for a resolved mound in the deposit region. A
// disturbed, confined litter bed cannot establish a material angle of repose.
constexpr int nx=100,nz=70;
constexpr double cellWidth=.005;
using SurfaceMap=array<double,nx*nz>;
double quantile(vector<double>& a,double q){
    auto k=a.begin()+size_t(q*(a.size()-1));
    nth_element(a.begin(),k,a.end());
    return *k;
}
SurfaceMap surface(const vector<Grain>& positions){
    vector<vector<double>> cells(nx*nz);
    for(auto g:positions){
        // Exclude airborne grains and any remaining material on the raised tool.
        if(g.y>=.16f||abs(g.x)>=.25f||abs(g.z)>=.175f)continue;
        int x=int(floor(g.x/cellWidth))+nx/2,z=int(floor(g.z/cellWidth))+nz/2;
        if(x>=0&&x<nx&&z>=0&&z<nz)cells[x+nx*z].push_back(g.y+g.r);
    }
    SurfaceMap result{};
    for(size_t i=0;i<cells.size();++i)if(cells[i].size()>=20)
        result[i]=quantile(cells[i],.99);
    return result;
}

void slope(const char* label,const SurfaceMap& initial,const Observations& obs,ostream& out,ostream& radial){
    const auto now=surface(obs.p),before=surface(obs.previous);
    double peak=0;
    int cx=0,cz=0;
    // 3x3 median excess near the projected end of the scoop stroke.
    for(int z=36;z<=63;z++)for(int x=50;x<=76;x++){
        vector<double> h;
        for(int v=-1;v<=1;v++)for(int u=-1;u<=1;u++){
            int k=x+u+(z+v)*nx;
            if(now[k]&&initial[k])h.push_back(now[k]-initial[k]);
        }
        if(h.size()<7)continue;
        double excess=quantile(h,.5);
        if(excess>peak){peak=excess;cx=x;cz=z;}
    }
    out<<label<<','<<1000*peak<<',';
    if(peak<.004){out<<",,,,,,unresolved\n";return;}
    out<<1000*cellWidth*(cx-nx/2+.5)<<','<<1000*cellWidth*(cz-nz/2+.5)<<',';
    vector<double> radii,heights,drift;
    for(int ring=1;ring<=20;++ring){
        vector<double> h,above;
        for(int z=0;z<nz;++z)for(int x=0;x<nx;++x){
            int k=x+z*nx;
            if(!now[k]||!initial[k]||int(round(hypot(x-cx,z-cz)))!=ring)continue;
            h.push_back(now[k]);above.push_back(now[k]-initial[k]);
            if(before[k]&&above.back()>.2*peak)drift.push_back(abs(now[k]-before[k]));
        }
        if(h.size()<.65*2*pi*ring)break;
        double y=quantile(h,.5),excess=quantile(above,.5),radius=cellWidth*ring;
        radial<<label<<','<<radius*1000<<','<<y*1000<<','<<excess*1000<<','<<h.size()<<'\n';
        if(excess<.2*peak)break;
        if(excess<=.9*peak){radii.push_back(radius);heights.push_back(y);}
    }
    out<<radii.size()<<',';
    if(radii.size()<4||drift.empty()){out<<",,,insufficient_support\n";return;}
    auto mean=[](const vector<double>& a){return accumulate(a.begin(),a.end(),0.)/a.size();};
    double mx=mean(radii),my=mean(heights),xx=0,yy=0,xy=0;
    for(size_t i=0;i<radii.size();i++){
        double x=radii[i]-mx,y=heights[i]-my;
        xx+=x*x;yy+=y*y;xy+=x*y;
    }
    double r2=yy>0?xy*xy/(xx*yy):0;
    double p90=1000*quantile(drift,.90);
    out<<atan(-xy/xx)*180/pi<<','<<r2<<','<<p90<<','
       <<(xy>=0||r2<.8?"poor_fit":p90>1.?"moving":"resolved")<<'\n';
}

void run(const Path& root,const Path& dest,string mode){
    bool smoke=mode=="smoke";
    require(smoke||mode=="full"||mode=="sweep","Expected smoke, full or sweep");
    require(!filesystem::exists(dest)||filesystem::is_empty(dest),"Select a fresh output directory");
    filesystem::create_directories(dest);
    ofstream timings(dest/"frames.csv"),out(dest/"checkpoints.csv"),summary(dest/"summary.csv");
    for(auto file:{&out,&timings,&summary}){
        file->exceptions(ios::badbit|ios::failbit);
        *file<<setprecision(10);
    }
    timings<<"arm,frame,samples_400hz,gpu_ms,x_m,y_m,z_m,pitch_rad,yaw_rad,slats\n";
    out<<"arm,frame,above75_g,bed_rms_mm,vs_default_rms_mm,vs_default_max_mm,"
          "vs_default_moved_over_10um,floor_leaks,side_leaks,max_leak_um,deep_pairs_over_10pct\n";
    summary<<"arm,static,sliding,surface_ratio,rolling,grains,frames,mean_gpu_ms,p95_gpu_ms,"
              "max_checkpoint_rms_vs_default_mm,max_checkpoint_moved_vs_default_over_10um\n";
    const vector<int> checkpoints=smoke ? vector<int>{6,12} : vector<int>{31,74,100,112,148,166,207,255,267};
    const int armsToRun=mode=="sweep"?int(size(cases)):5;
    vector<vector<Grain>> reference(checkpoints.size());
    GPU gpu;
    Observations obs(root/"16-EXAMM-13"/"Bed.bin");
    ofstream slopes,radial;
    SurfaceMap initialSurface{};
    if(!smoke){
        slopes.exceptions(ios::badbit|ios::failbit);radial.exceptions(ios::badbit|ios::failbit);
        slopes.open(dest/"slopes.csv");radial.open(dest/"radial.csv");
        slopes<<"arm,peak_excess_mm,x_mm,z_mm,fit_rings,apparent_deg,r_squared,p90_change_mm,status\n";
        radial<<"arm,radius_mm,median_top_mm,median_excess_mm,cells\n";
        initialSurface=surface(obs.bed);
    }
    for(int index=0;index<armsToRun;++index){
        const auto& arm=cases[index];
        cout<<"Running "<<arm.name<<" ..."<<endl;
        Pose initial{.085f,smoke?.066f:.092f,.012f,.22f,-.15f,12};
        Session scene(root,gpu,arm.legacy?models[14]:model,initial);
        using Setter=void(*)(float,float,float,float);
        Setter set=nullptr;
        if(!arm.legacy){
            set=reinterpret_cast<Setter>(GetProcAddress(scene.lib.get(),"SiftSetFriction"));
            scene.samples=reinterpret_cast<decltype(scene.samples)>(GetProcAddress(scene.lib.get(),"Samples"));
            require(set&&scene.samples,"Missing EXAMM16 export");
        }
        scene.verifySamples(0);
        validateBed(gpu,obs,0);
        vector<double> ms;
        double largestRms=0;
        unsigned mostMoved=0;
        size_t point=0;
        for(int f=1;f<=checkpoints.back();++f){
            command(scene.pose,f,smoke);
            if(set)set(arm.stat,arm.slide,arm.surface,arm.rolling);
            gpu.ctx->Begin(gpu.q[0].Get());gpu.ctx->End(gpu.q[1].Get());
            scene.drive(8);
            gpu.ctx->End(gpu.q[2].Get());gpu.ctx->End(gpu.q[0].Get());
            const auto span=gpu.wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
            const auto a=gpu.wait<UINT64>(1),b=gpu.wait<UINT64>(2);
            require(!span.Disjoint && span.Frequency && b>a,"Invalid GPU timestamp");
            ms.push_back(1000.*double(b-a)/span.Frequency);
            const auto& p=scene.pose;
            timings<<arm.name<<','<<f<<','<<scene.verifySamples(f*8)<<','<<ms.back()<<','
                   <<p.x<<','<<p.y<<','<<p.z<<','<<p.pitch<<','<<p.yaw<<','<<p.slats<<'\n';
            if(f!=checkpoints[point])continue;
            gpu.read(obs.p);
            ensureFinite(obs,f);
            if(f==255)obs.previous=obs.p;
            if(f==267)slope(arm.name,initialSurface,obs,slopes,radial);
            if(index==0)reference[point]=obs.p;
            Delta bed,delta;
            double lifted=0,leak=0;
            unsigned below=0,side=0;
            for(unsigned i=0;i<N;++i){
                const auto& g=obs.p[i];
                bed.add(g,obs.bed[i]);
                delta.add(g,reference[point][i]);
                if(g.y>.075f)lifted+=1600000.*4*pi/3*g.r*g.r*g.r;
                double dx=max(0.,abs(double(g.x))-.218),dz=max(0.,abs(double(g.z))-.143);
                double bottom=g.r-g.y,wall=sqrt(dx*dx+dz*dz)+g.r-.032;
                below+=bottom>1e-6;side+=wall>1e-6;
                leak=max(leak,max(bottom,wall));
            }
            largestRms=max(largestRms,delta.rms());
            mostMoved=max(mostMoved,delta.moved);
            out<<arm.name<<','<<f<<','<<lifted<<','<<bed.rms()<<','<<delta.rms()<<','
               <<1000*sqrt(delta.peak)<<','<<delta.moved<<','<<below<<','<<side<<','<<leak*1e6<<',';
            if(!smoke && (f==100||f==148)){
                Grid grid(metricBed(obs.p));
                uint64_t deep=0;
                grid.overlaps([&](Id,Id,double depth,double span){deep+=depth>.10*span;});
                out<<deep;
            }
            out<<endl;
            ++point;
        }
        scene.world.reset();
        check(gpu.dev->GetDeviceRemovedReason(),"GPU lost");
        double mean=accumulate(ms.begin(),ms.end(),0.)/ms.size();
        sort(ms.begin(),ms.end());
        summary<<arm.name<<',';
        if(arm.legacy)summary<<",,,";
        else summary<<arm.stat<<','<<arm.slide<<','<<arm.surface<<','<<arm.rolling;
        summary<<','<<N<<','<<ms.size()<<','<<mean<<','<<ms[(95*ms.size()+99)/100-1]<<','
               <<largestRms<<','<<mostMoved<<endl;
        cout<<arm.name<<" mean GPU ms "<<mean<<", max checkpoint RMS vs default "
            <<largestRms<<" mm, max IDs >10 um "<<mostMoved<<endl;
    }
    timings.close();out.close();summary.close();
    if(!smoke){slopes.close();radial.close();}
}
}

int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Usage: Friction.exe APPROACHES OUTPUT smoke|full|sweep");
    friction16::run(filesystem::absolute(argv[1]),filesystem::absolute(argv[2]),Path(argv[3]).string());
    cout<<"PASS: matching initial states, sample counts, finite checkpoints and unchanged radii."<<endl;
    return 0;
}catch(const exception& e){cerr<<"Friction benchmark failed: "<<e.what()<<endl;return 1;}
