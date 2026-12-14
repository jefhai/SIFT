// Common paired wall-clock and device timer. Reuse the Sand D3D11 host
// with the plain unit-response MPM shader, and the EXAMM-13 Sand adapter.
#define main separate_mpm_program
#include "../../09-EXAMM-6/SandGPU.cpp"
#undef main
#include <chrono>
#include <cstring>
#ifdef NETWORK
#include "Network.h"
using Engine=GraphSand;
#else
using Engine=Sand;
#endif
constexpr unsigned horizon=300;
struct Input{
    UINT d,id,n,frames;
    vector<Vec> observed;
    Input(const Path& folder,int dim,int scene){
        auto file=folder/("D"+to_string(dim)+"-"+to_string(scene)+".bin");
        ifstream f(file,ios::binary);
        UINT a[4]={};
        f.read((char*)a,sizeof(a));
        d=a[0];id=a[1];n=a[2];frames=a[3];
        require(f&&d==UINT(dim)&&id==UINT(scene)&&n>0&&n<20000&&frames==302,"Invalid input header");
        observed.resize(n*frames);
        f.read((char*)observed.data(),observed.size()*sizeof(Vec));
        require(f&&f.peek()==EOF,"Invalid input length");
    }
    float low()const{return d==2?.1f:.2f;}
    Seeds seed(const Path& scratch)const{
        ofstream f(scratch,ios::binary);f.exceptions(ios::badbit|ios::failbit);
        f.write((const char*)&n,4);f.write((const char*)&d,4);
        for(UINT i=0;i<n*2;i++)for(UINT k=0;k<d;k++){
            float x=observed[i].xyz[k]-low();
            f.write((const char*)&x,4);
        }
        f.close();
        Seeds a(scratch);
        // Both solvers start from the same finite difference without a
        // method-specific half-step offset or access to reference futures.
        for(UINT i=0;i<n;i++)for(UINT k=0;k<d;k++)
            a.points[i].vel.xyz[k]=(observed[i+n].xyz[k]-observed[i].xyz[k])*400.f;
        return a;
    }
};
using Clock=chrono::steady_clock;
template<class Device=Engine>
void measure(const Input& input,const Path& scratch,int pass,string label,ostream& report,bool preflight=false){
    auto seed=input.seed(scratch);
    Device sim(seed,horizon);
    if(input.id==1 && pass==0)cout<<sim.adapter<<endl;
    vector<Vec> output(input.n*horizon);
    auto& ctx=sim.ctx;
    // Each scene owns its D3D11 device. Exercise driver initialization on
    // that exact device for the hot-start audit. reset() replaces all live
    // state, including the recurrent bank and forecast tape.
    if(preflight){
        sim.reset();
        sim.simulate(3);
        sim.unbind();
    }
    auto barrier=sim.query(D3D11_QUERY_EVENT);
    ctx->End(barrier.Get());ctx->Flush();
    require(sim.template get<BOOL>(barrier.Get())!=FALSE,"Initial GPU synchronization");
    auto start=Clock::now();
    sim.reset();
    ctx->Begin(sim.disjoint.Get());ctx->End(sim.start.Get());
    sim.simulate(horizon);
    ctx->End(sim.finish.Get());ctx->End(sim.disjoint.Get());
    sim.unbind();
    ctx->CopyResource(sim.staging.Get(),sim.buffers[5].data.Get());
    D3D11_MAPPED_SUBRESOURCE mapped{};
    check(ctx->Map(sim.staging.Get(),0,D3D11_MAP_READ,0,&mapped),"Blocking forecast readback");
    memcpy(output.data(),mapped.pData,output.size()*sizeof(Vec));
    ctx->Unmap(sim.staging.Get(),0);
    auto stop=Clock::now();
    double wall=chrono::duration<double,milli>(stop-start).count();
    auto range=sim.template get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(sim.disjoint.Get());
    auto a=sim.template get<UINT64>(sim.start.Get()),b=sim.template get<UINT64>(sim.finish.Get());
    require(!range.Disjoint&&range.Frequency>0&&b>a,"Disjoint timestamps");
    double gpu=1000.*double(b-a)/double(range.Frequency);
    double errors=0,last=0,first=0;
    UINT outside=0;
    for(UINT j=0;j<horizon;j++){
        double squares=0;
        for(UINT i=0;i<input.n;i++){
            auto p=output[j*input.n+i];
            require(p.w==0 && (input.d==3 || p.xyz[2]==0),"Unstable or missing result");
            auto& gt=input.observed[(j+2)*input.n+i];
            bool out=false;
            for(UINT k=0;k<input.d;k++){
                float x=p.xyz[k];
                require(isfinite(x)&&abs(x)<50,"Non-finite or divergent trajectory");
                out|=x<-.00001f||x>seed.box+.00001f;
                double delta=double(x)+input.low()-gt.xyz[k];
                squares+=delta*delta;
            }
            outside+=out;
        }
        last=sqrt(squares/input.n);
        if(!j)first=last;
        errors+=last;
    }
    report<<label<<','<<input.d<<','<<input.id<<','<<input.n<<','<<pass<<','<<horizon<<','
          <<wall/horizon<<','<<gpu/horizon<<','<<wall/1000.<<','<<gpu/1000.<<','
          <<errors/(horizon+1)<<','<<errors/horizon<<','<<first<<','<<last<<','<<outside<<endl;
}
#ifndef PAIR_AUDIT
int main(int argc,char** argv)try{
    require(argc==7,"Measure DATA OUT.csv LABEL DIM FIRST_PASS LAST_PASS (pass 0 warms up only)");
    const Path data=argv[1],out=argv[2];
    string label=argv[3];
    int d=stoi(argv[4]),first=stoi(argv[5]),last=stoi(argv[6]);
    require((d==2||d==3)&&first>=0&&last>=first&&!filesystem::exists(out),"Invalid args or output exists");
    ofstream report(out);report.exceptions(ios::failbit|ios::badbit);
    report<<setprecision(13)<<"model,dim,scene,particles,pass,steps,wall_ms,gpu_ms,wall_s,gpu_s,rmse_with_seed,rmse_future,first_rmse,final_rmse,outside"<<endl;
    auto seed=out;seed+=".seed";
    // The first two scenes also run in every measured pass, after the primary
    // cohort. Report both the authors' 2D timing subset and all test scenes.
    for(int rep=first;rep<=last;rep++){
        int count=d==2?30:100;
        for(int k=0;k<(rep?count:2);k++){
            int id=rep?(k+2)%count+1:k+1;
            if(k%10==0)cout<<label<<" D"<<d<<" pass "<<rep<<" scene "<<id<<endl;
            measure(Input(data,d,id),seed,rep,label,report);
        }
    }
    cout<<"Completed "<<out<<endl;
    return 0;
}catch(const exception& e){cerr<<"FAILED "<<e.what()<<endl;return 1;}
#endif
