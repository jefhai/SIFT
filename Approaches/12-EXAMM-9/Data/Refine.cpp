// Replay one observation interval from the same state at each resolution.
#define EX9_GENERATION_LIBRARY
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
    if(argc!=2)return 1;
    ofstream report(argv[1]);
    report<<"case,step,rms_224_448_um,rms_448_896_um,rms_224_896_um\n"<<setprecision(9);
    for(int i=0;i<10;i++){
        Scene base(i,224);
        base.prepare(224);
        for(int t=0;t<96;t++){
            if(t==0||t==10||t==24||t==48||t==72||t==95){
                Scene fine=base,finer=base;
                advance(base,t,224);advance(fine,t,448);advance(finer,t,896);
                report<<base.name<<','<<t<<','<<rms(base,fine)<<','<<rms(fine,finer)<<','<<rms(base,finer)<<'\n';
            }else advance(base,t,224);
        }
    }
    return !report;
}
