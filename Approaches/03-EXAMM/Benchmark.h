#pragma once
// Include after EXAMM.cpp in the standalone test only.
#include <array>
#include <cstring>
#include <numeric>

namespace scoop_test {
constexpr int frames=160, warmup=8, steps=8;
constexpr int snapshots[]={26,54,69,82,102,126,159};
static_assert(N==1850398 && steps*60==480);

// At 60 Hz the peak speeds are 0.24 m/s down, 0.257 m/s up,
// 0.24 m/s forward and 1.68 rad/s pitching down at the end.
Pose target(int f){
    auto ramp=[f](int start,int length){return clamp((f-start)/float(length),0.f,1.f);};
    float lower=ramp(8,18),sweep=ramp(26,30),lift=ramp(56,24),tip=ramp(104,40);
    return {.03f,.092f-.072f*lower+.102f*lift,-.06f+.12f*sweep,
            .22f-.32f*lift+1.12f*tip,-.15f,16};
}

// Independent CPU grid in the moving tool frame. Include overlaps with
// either centre in the solve region. A 5 mm halo exceeds the largest diameter.
// The 3.2 mm cell pitch means 27 cells suffice. Insert after comparison so
// each unordered pair contributes once, including core-to-halo pairs.
struct Overlaps {
    static constexpr int bins=10000;
    array<uint64_t,bins+1> histogram{};
    uint64_t centers=0,pairs=0,deep=0;
    double sum=0,worst=0;
    void add(double residual){
        ++pairs;
        ++histogram[clamp(int(ceil(bins*residual)),0,bins)];
        sum+=residual;
        worst=max(worst,residual);
        deep+=residual>.1;
    }
    double percentile(double fraction)const{
        if(!pairs)return 0;
        uint64_t rank=uint64_t(ceil(pairs*fraction));
        for(int i=0;i<=bins;i++){
            if(histogram[i]>=rank)return double(i)/bins;
            rank-=histogram[i];
        }
        throw runtime_error("Bad overlap histogram");
    }
    void print()const{
        printf(" core=%llu overlap_pairs=%llu mean_pct=%.5f p95_pct=%.2f p99_pct=%.2f max_pct=%.4f deep_pairs_per_1000=%.3f",
               (unsigned long long)centers,(unsigned long long)pairs,pairs?100*sum/pairs:0,
               100*percentile(.95),100*percentile(.99),100*worst,centers?1000.*deep/centers:0.);
    }
};
struct Audit {
    vector<Grain> bed;
    vector<double> masses;
    ComPtr<ID3D11Buffer> copy;
    struct Entry{Grain local; int next; bool core;};
    vector<Entry> nearby;
    explicit Audit(ID3D11Device* dev,const Path& folder):bed(N),masses(N){
        auto bytes=readFile(folder/"Bed.bin",N*sizeof(Grain));
        memcpy(bed.data(),bytes.data(),bytes.size());
        double total=0;
        for(unsigned j=0;j<N;j++){
            double r=bed[j].r;
            if(!(r>0 && r<.0016))throw runtime_error("Invalid reference radius");
            masses[j]=1600000.*4.1887902047863905*r*r*r;
            total+=masses[j];
        }
        if(abs(total-8357.80756)>.01)throw runtime_error("Unexpected reference mass");
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=N*sizeof(Grain);
        d.Usage=D3D11_USAGE_STAGING;
        d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&copy),"Benchmark staging allocation");
        printf("Scoop benchmark N=%u mass_g=%.7f slats=16 frames=%d warmup=%d snapshots=%zu steps=%d\n",
               N,total,frames,warmup,size(snapshots),steps);
    }
    double sample(State& sim, ID3D11DeviceContext* ctx,Overlaps& pooled){
        Frame basis=frame(sim.previous);
        ctx->CopyResource(copy.Get(),sim.buffers[0].Get());
        D3D11_MAPPED_SUBRESOURCE map={};
        check(ctx->Map(copy.Get(),0,D3D11_MAP_READ,0,&map),"Benchmark position readback");
        auto all=static_cast<const Grain*>(map.pData);
        double held=0;
        nearby.clear();
        bool valid=true;
        for(unsigned i=0;i<N;i++){
            Grain g=all[i];
            // Equality at each persistent ID guarantees the same summed mass.
            if(!(abs(g.x)<=.25001f && abs(g.z)<=.17501f && g.y>=0 && g.y<=.35f && g.r==bed[i].r)){
                valid=false;break;
            }
            float x=g.x-basis.c.x,y=g.y-basis.c.y,z=g.z-basis.c.z;
            if(abs(x)>.13f || abs(y)>.13f || abs(z)>.13f)continue;
            auto dot=[&](Axis a){return x*a.x+y*a.y+z*a.z;};
            float u=dot(basis.x),v=dot(basis.y),w=dot(basis.z);
            if(abs(u)<=.053f && abs(w)<=.064f && v>=0 && v<=.042f)held+=masses[i];
            if(abs(u)>.070f || abs(v-.017f)>.046f || abs(w)>.081f)continue;
            bool core=abs(u)<=.065f && abs(v-.017f)<=.041f && abs(w)<=.076f;
            // Store local coordinates relative to the centre of the solve region.
            nearby.push_back({{u,v-.017f,w,g.r},-1,core});
        }
        ctx->Unmap(copy.Get(),0);
        if(!valid)throw runtime_error("Invalid particle coordinates or changed indexed radius");
        double gap=abs(held-sim.grams.load());
        // Allow a few centres falling on a measurement plane to classify
        // differently due to fused arithmetic or rounded single-precision axes.
        if(!(gap<=.05))throw runtime_error("CPU/GPU occupancy mismatch above 0.05 g");
        Overlaps snap;
        constexpr int nx=48,ny=34,nz=56;
        vector<int> head(nx*ny*nz,-1);
        for(int i=0;i<int(nearby.size());i++){
            auto& item=nearby[i];
            Grain a=item.local;
            if(item.core){++snap.centers;++pooled.centers;}
            int ix=int((a.x+.075f)/.0032f),iy=int((a.y+.052f)/.0032f),iz=int((a.z+.088f)/.0032f);
            if(ix<1||ix>=nx-1||iy<1||iy>=ny-1||iz<1||iz>=nz-1)throw runtime_error("Local grid overflow");
            int center=ix+nx*(iy+ny*iz);
            for(int z=-1;z<=1;++z)for(int y=-1;y<=1;++y)for(int x=-1;x<=1;++x){
                for(int j=head[center+x+nx*(y+ny*z)];j!=-1;j=nearby[j].next){
                    if(!item.core && !nearby[j].core)continue;
                    Grain b=nearby[j].local;
                    double dx=a.x-b.x,dy=a.y-b.y,dz=a.z-b.z,r=double(a.r)+b.r;
                    double dist2=dx*dx+dy*dy+dz*dz;
                    if(dist2>=r*r)continue;
                    double ratio=1-sqrt(dist2)/r;
                    snap.add(ratio);pooled.add(ratio);
                }
            }
            item.next=head[center];head[center]=i;
        }
        printf(" frame=%llu occupancy_g=%.5f cpu_gap_g=%.7f forecast_g=%.5f passes=%u",
               (unsigned long long)(sim.tick/steps-1),held,gap,sim.forecast.load(),sim.passes.load());
        snap.print();printf("\n");fflush(stdout);
        return gap;
    }
};
}

void benchmark(const Path& folder){
    using namespace scoop_test;
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,
          D3D11_SDK_VERSION,&dev,nullptr,&ctx),"Benchmark requires hardware D3D11");
    Audit audit(dev.Get(),folder);
    for(int policy=0;policy<4;policy++){
        const char* name=policy==0?"off":policy==1?"adaptive":policy==2?"fixed4":"fixed2";
        State sim(dev.Get(),nullptr,audit.bed.data(),folder);
        sim.policy=policy;
        sim.synchronize=true;
        printf("policy=%s\n",name);
        vector<double> times;
        Overlaps pooled;
        double maxGap=0,peak=0;
        double observed[frames]{}, predicted[frames]{};
        unsigned active=0;
        for(int f=0;f<frames;f++){
            auto before=sim.passes.load();
            auto pose=target(f);
            auto t0=chrono::steady_clock::now();
            sim.advance(ctx.Get(),pose,steps);
            auto t1=chrono::steady_clock::now();
            // Blocking read of the seven GPU counters within advance fences
            // the final physics work. Exclude all subsequent CPU diagnostics.
            if(f>=warmup)times.push_back(chrono::duration<double,milli>(t1-t0).count());
            auto held=sim.grams.load();
            if(!(held>=0 && held<8358 && isfinite(sim.forecast.load())) ||
               sim.lastSeen!=sim.tick || sim.skipped.load() || sim.observations.load()!=unsigned(f+1))
                throw runtime_error("Invalid synchronized model observation");
            peak=max(peak,double(held));
            observed[f]=held;
            predicted[f]=sim.forecast.load();
            active+=sim.passes.load()!=before;
            if(find(begin(snapshots),end(snapshots),f)!=end(snapshots))
                maxGap=max(maxGap,audit.sample(sim,ctx.Get(),pooled));
        }
        unsigned total=sim.passes.load();
        if((policy==0 && total!=0) || (policy==1 && (total==0 || total>=frames*4)) ||
           (policy==2 && total!=frames*4) || (policy==3 && total!=frames*2) || peak<1 || !pooled.pairs)
            throw runtime_error("Invalid benchmark coverage or policy counter");
        double mae=0,mse=0,baseline=0,baseMse=0;
        for(int i=6;i<frames;i++){
            double error=observed[i]-predicted[i-6],change=observed[i]-observed[i-6];
            mae+=abs(error);mse+=error*error;baseline+=abs(change);baseMse+=change*change;
        }
        constexpr double pairs=frames-6;
        printf(" forecast_mae_g=%.4f forecast_rmse_g=%.4f persistence_mae_g=%.4f persistence_rmse_g=%.4f\n",
               mae/pairs,sqrt(mse/pairs),baseline/pairs,sqrt(baseMse/pairs));
        sort(times.begin(),times.end());
        printf("SUMMARY policy=%s mean_ms=%.4f p95_ms=%.4f observations=%u skipped=%u active_frames=%u passes=%u peak_g=%.4f max_cpu_gap_g=%.7f",
               name,accumulate(times.begin(),times.end(),0.)/times.size(),times[size_t(ceil(.95*times.size()))-1],
               sim.observations.load(),sim.skipped.load(),active,total,peak,maxGap);
        pooled.print();printf("\n");fflush(stdout);
    }
}
