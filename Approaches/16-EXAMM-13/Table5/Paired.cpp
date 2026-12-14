// Additional timing audit. Interleave methods within each scene instead of
// running all five passes of one method before the other.
#define NETWORK 1
#define PAIR_AUDIT 1
#include "Measure.cpp"
int main(int argc,char** argv)try{
    bool preflight=argc==4 && string(argv[3])=="--warm";
    require(argc==3 || preflight,"Paired DATA NEW.csv [--warm]");
    const Path data=argv[1],out=argv[2];
    require(!filesystem::exists(out),"Output already exists");
    ofstream report(out);report.exceptions(ios::failbit|ios::badbit);
    report<<setprecision(13)<<"model,dim,scene,particles,pass,steps,wall_ms,gpu_ms,wall_s,gpu_s,rmse_with_seed,rmse_future,first_rmse,final_rmse,outside"<<endl;
    auto seed=out;seed+=".seed";
    for(int d:{2,3}){
        const int count=d==2?30:100;
        for(int i=1;i<=count+2;i++){
            int id=i<=count?i:i-count;
            int measured=i>2;
            if(i%10==1)cout<<"Paired D"<<d<<" scene "<<id<<endl;
            const Input sample(data,d,id);
            for(int slot=0;slot<2;slot++){
                if((slot+i)%2==0)measure<GraphSand>(sample,seed,measured,"EXAMM13",report,preflight);
                else measure<Sand>(sample,seed,measured,"MPM",report,preflight);
            }
        }
    }
    cout<<"Paired audit finished"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
