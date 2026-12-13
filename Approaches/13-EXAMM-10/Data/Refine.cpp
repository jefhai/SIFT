// Replay one observation interval from the same state at each resolution.
#define EX10_GENERATION_LIBRARY
#include "Generate.cpp"

void advance(Scene& s,int t,int sub){
    s.h=dt/sub;
    for(int k=0;k<sub;k++)s.step(t*dt+k*s.h);
}
double rms(const Scene& a,const Scene& b){
    double err=0;
    for(int i=0;i<N;i++)err+=norm2(a.a[i].p-b.a[i].p);
    return sqrt(err/N)*1e6;
}

int main(int argc,char** argv){
    if(argc!=3)return 1;
    fs::path folder=argv[2];
    ofstream report(folder/"refinement.csv");
    report<<"case,step,rms_80_160_um,rms_160_320_um,rms_80_320_um\n"<<setprecision(9);
    for(int i=0;i<10;i++){
        Scene base(i,80);
        base.prepare(80);
        for(int t=0;t<96;t++){
            if(t==0||t==10||t==24||t==48||t==72||t==95){
                Scene fine=base,finer=base;
                advance(base,t,80);advance(fine,t,160);advance(finer,t,320);
                report<<base.name<<','<<t<<','<<rms(base,fine)<<','<<rms(fine,finer)<<','<<rms(base,finer)<<'\n';
            }else advance(base,t,80);
        }
    }
    // Reconstruct held motion from saved float32 increments, then compare to an
    // independent stationary replay with no recording or pulse-side influences.
    ofstream replay(folder/"hold-check.csv");
    replay<<"case,worst_error_um\n"<<setprecision(9);
    for(int i=0;i<800;i++)if(i%10>=7){
        Scene held(i,80);
        held.prepare(80);held.frozen=true;
        auto src=fs::path(argv[1])/held.name;
        ifstream particle(src/"particles.bin",ios::binary),transfer(src/"transfer.bin",ios::binary);
        particle.exceptions(ios::badbit|ios::failbit);transfer.exceptions(ios::badbit|ios::failbit);
        V diff[N]{};
        double maxError=0;
        for(int t=0;t<T;t++){
            if(t)advance(held,t-1,80);
            for(int k=0;k<N;k++){
                float p[4],d[4];
                particle.read((char*)p,sizeof(p));
                if(t){
                    transfer.read((char*)d,sizeof(d));
                    diff[k]+=V{d[1],d[2],d[3]}*.001;
                }
                V residual=V{p[0],p[1],p[2]}-diff[k]-held.a[k].p;
                if(!(norm2(residual)<1e-16))throw runtime_error("Stationary replay failed");
                maxError=max(maxError,sqrt(norm2(residual)));
            }
        }
        replay<<held.name<<','<<maxError*1e6<<'\n';
    }
    return !report||!replay;
}
