// Read-only, post-search comparison. Does not invoke a population or train
// models. Supply the lab directory, results directory, then the trial names.
#include "Device.h"
#undef ERROR
#include "common/log.hxx"
#include "Impacts.h"
#include "../gru/Inference.h"

namespace {
struct ReferenceGRU {
    ContactGRU::Hidden hidden{};
    ContactGRU::Params weights;
    explicit ReferenceGRU(Path file){
        ifstream f(file);
        for(double& w:weights)require(bool(f>>w),"Missing GRU weights");
    }
    void reset(){hidden.fill(0);}
    fit::Network::Force step(const double* x){
        ContactGRU::Vec<11> features;
        copy_n(x,11,features.begin());
        auto v=ContactGRU::update(weights,features,hidden);
        return {v[0],v[1]};
    }
};
struct Audit {
    array<array<double,13>,T*L> contacts{};
    array<float,11*L*T> packed{};
    unique_ptr<fit::Meter> meter;
    ofstream table,details,timings;
    Audit(Path lab,Path output){
        for(unsigned t=0;t<T;t++){
            ifstream in(lab/"reference/data"/("test0"+to_string(t+1)+".csv"));
            string row;
            getline(in,row);require(row=="ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft","Contact schema");
            for(unsigned f=0;f<L;f++){
                require(bool(getline(in,row)),"Missing test data");
                replace(row.begin(),row.end(),',',' ');istringstream r(row);auto& x=contacts[f*T+t];
                for(double& a:x)require(bool(r>>a),"Invalid test row");
                for(int k=0;k<11;k++){
                    if(k<3||k>=6)require(x[k]==contacts[t][k],"Changed contact properties");
                    packed[(f*T+t)*11+k]=float(x[k]);
                }
            }
        }
        meter=make_unique<fit::Meter>(packed.data(),lab/"gpu/Shared.hlsl");
        for(auto* f:{&table,&details,&timings}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(12);}
        table.open(output/"heldout.csv");details.open(output/"impacts.csv");timings.open(output/"timing.csv");
        table<<"run,split,cases,failures,gains,energy,penetration,stability,worst_ratio,peak_um,velocity_error,spin_error,force_mae_mN,shear_mae_mN,gpu_us,state_bytes,parameters\n";
        details<<"run,split,case,draw,speed_band,separated,ref_ratio,ratio,ref_steps,steps,ref_peak_um,peak_um\n";
        timings<<"run,gpu_us,max_scaled_error,force_limit_violations,test_rows,matched_shear_mae_mN\n";
    }
    template<class Model>void check(string name,Model& model,int stateBytes,int params,bool neuralGpu){
        Batch predictions;
        double en=0,et=0,matched=0;int violations=0;
        for(int t=0;t<T;t++){
            model.reset();
            for(int f=0;f<L;f++){
                auto& x=contacts[f*T+t];auto y=model.step(x.data());
                predictions[f*T+t]={float(y.fn),float(y.ft)};
                require(isfinite(y.fn+y.ft),"Nonfinite output");
                en+=32*abs(y.fn-x[11]);et+=32*abs(y.ft-x[12]);
                if(f>=29&&f<=35)matched+=32*abs(y.ft-x[12]);
                violations+=y.fn<0||abs(y.ft)>x[10]*y.fn+1e-7;
            }
        }
        fit::Measurement timing{};
        if constexpr(is_same_v<Model,fit::Network>){
            if(neuralGpu){
                timing=meter->measure(model,predictions,7);
                require(timing.drift<.001,"Test GPU parity");
            }
        }
        timings<<name<<',';
        if(neuralGpu)timings<<timing.us<<','<<timing.drift;
        else timings<<',';
        timings<<','<<violations<<','<<T*L<<','<<matched/(7*T)<<'\n';
        for(int split:{1,2}){
            auto m=fit::evaluate(model,split);
            table<<name<<','<<split<<','<<m.n<<','<<m.failures<<','<<m.gains<<','<<m.energy<<','<<m.penetration<<','
                 <<m.stability<<','<<m.worstRatio<<','<<m.peakUm<<','<<m.velocityError<<','<<m.spinError<<','
                 <<en/(T*L)<<','<<et/(T*L)<<',';
            if(neuralGpu)table<<timing.us;
            table<<','<<stateBytes<<','<<params<<'\n';
            int i=0,gains=0,failures=0;
            for(const auto& test:fit::impact_detail::suite(split)){
                auto actual=fit::impact_detail::run(test.c,model);
                details<<name<<','<<split<<','<<i<<','<<i/2<<','<<(i<64?"lower":"higher")<<','<<bool(actual.steps)
                       <<','<<test.ref.ratio<<',';
                if(actual.steps)details<<actual.ratio;
                details<<','<<test.ref.steps<<','<<actual.steps<<','<<test.ref.peak*1e6<<','<<actual.peak*1e6<<'\n';
                i++;failures+=!actual.steps;gains+=actual.steps&&actual.ratio>1.000001;
            }
            require(failures==m.failures&&gains==m.gains&&i==128,"Inconsistent collision replay");
        }
    }
    void load(string name,Path winner,bool gpu){
        RNN_Genome g{winner.string()};fit::Network net(g);
        check(name,net,net.stateWords*4,net.storedParameters,gpu);
    }
};
}
int main(int argc,char** argv)try{
    require(argc>=4,"Use Audit.exe ContactLab results trial [trial ...]");
    Path lab=argv[1],dest=argv[2];
    Log::initialize({"audit","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dest.string()});
    Log::set_id("audit");
    Audit audit(lab,dest);
    for(int i=3;i<argc;i++)audit.load(argv[i],dest/argv[i]/"winner.bin",true);
    audit.load("EXAMM955",lab/"evolution/winner.bin",false);
    audit.load("EXAMM965",lab/"short/winner.bin",false);
    ReferenceGRU gru(lab/"gru/weights.txt");audit.check("GRU",gru,48,890,false);
    Log::release_id("audit");
    return 0;
}catch(const exception& e){cerr<<"Audit failed: "<<e.what()<<endl;return 1;}
