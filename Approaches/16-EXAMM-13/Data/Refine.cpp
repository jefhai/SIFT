#define EX13_GENERATION_LIBRARY
#include "Generate.cpp"

// Resolve a common state across independent timestep branches. Keep angular velocity,
// neighbour identity, rebuild flags, skin reference positions and shear displacements.
double rms(const Scene& s,const Scene& q){
    double e=0;
    for(int i=0;i<N;i++)e+=norm2(s.a[i].p-q.a[i].p);
    return sqrt(e/N)*1000;
}

int main(int argc,char** argv){
    if(argc!=2)return 1;
    fs::path root=argv[1];fs::create_directories(root);
    ofstream one(root/"refinement.csv"),trajectory(root/"rebound.csv");
    one.exceptions(ios::failbit|ios::badbit);trajectory.exceptions(ios::failbit|ios::badbit);
    one<<setprecision(10)<<"folder,frame,rms80_160_um,rms160_320_um,rms80_320_um\n";
    trajectory<<setprecision(10)<<"folder,frame,ms_vs_stop,rms80_160_mm,rms160_320_mm,rms80_320_mm,rms36_72_mm\n";
    for(int family=0;family<8;family++){
        // One sustained, shipped-distribution 0.26 m/s scene per training family.
        int group=((4-family%4)%4)*8+family;
        Scene base(group*variants,80);
        if(base.speed!=.26||base.split!="train"||base.type!=family)throw logic_error("Audit split");
        base.prepare();
        cout<<base.name<<endl;
        for(int t=0;t<base.stop+40;t++){
            if(t==base.stop-1){
                Scene a=base,b=base,c=base,d=base;d.kn=72;
                for(int k=t;k<base.stop+40;k++){
                    a.advance(k,80);b.advance(k,160);c.advance(k,320);d.advance(k,320);
                    trajectory<<base.name<<','<<k+1<<','<<(k+1-base.stop)*dt*1000<<','<<rms(a,b)<<','<<rms(b,c)<<','<<rms(a,c)<<','<<rms(c,d)<<'\n';
                }
            }
            if(t==0||t==16||t==24||t==96||t==175||t==176||t==187||t==215){
                Scene b=base,c=base;
                base.advance(t,80);b.advance(t,160);c.advance(t,320);
                one<<base.name<<','<<t<<','<<1000*rms(base,b)<<','<<1000*rms(b,c)<<','<<1000*rms(base,c)<<'\n';
            }else base.advance(t,80);
        }
    }
}
