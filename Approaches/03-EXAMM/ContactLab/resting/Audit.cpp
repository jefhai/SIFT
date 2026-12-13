// Frozen models only. No search, optimization or model selection.
#include "../fitness/Device.h"
#undef ERROR
#include "common/log.hxx"
#include "AxialGPU.h"
#include "Stick.h"
#include "Columns.h"
#include "Pocket.h"
#include "Incline.h"
#include "Bed.h"

namespace {
struct Flat {
    double xi=0;
    void reset(){xi=0;}
    fit::Network::Force step(const double* x){
        // Same normal construction, but always 205 N/m. Give this control
        // exact tangential history so no shear-fit error can handicap it.
        auto y=rest::decode(x,fit::Network::Force{0,0},true);
        double kt=x[7]*300,vt=x[5],ct=.5*x[9]*sqrt(kt*x[2]*.000013);
        double limit=.032*x[10]*y.fn;
        xi+=vt*fit::impact_detail::dt;
        double trial=-kt*xi-ct*vt,shear=clamp(trial,-limit,limit);
        if(!limit)xi=0;
        else if(trial!=shear)xi=-(shear+ct*vt)/kt;
        y.ft=shear/.032;
        return y;
    }
};

struct Audit {
    array<array<double,13>,T*L> contacts{};
    array<float,11*L*T> packed{};
    unique_ptr<fit::Meter> meter;
    rest::AxialGPU gpu;
    Path lab, archive;
    ofstream table,axial,columns,pockets,inclines,bed;
    Audit(Path root,Path output):gpu(root,output),lab(root),archive(output){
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
        for(auto* f:{&table,&axial,&columns,&pockets,&inclines,&bed}){
            f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(12);
        }
        table.open(output/"heldout.csv");axial.open(output/"loads.csv");
        columns.open(output/"columns.csv");pockets.open(output/"pockets.csv");
        inclines.open(output/"inclines.csv");bed.open(output/"bed.csv");
        rest::columnHeader(columns);rest::pocketHeader(pockets);
        rest::inclineHeader(inclines);rest::bedHeader(bed);
        table<<"run,cases,failures,gains,energy,penetration,stability,worst_ratio,peak_um,velocity_error,spin_error,force_mae_mN,shear_mae_mN,gpu_us,gpu_error,state_bytes,parameters\n";
        axial<<"run,bank,case,depth_mm,diameter_mm,eq_um,kn_n_m,mred_kg,load_mN,steps,failed,openings,tail_open_fraction,peak_um,tail_mean_um,tail_rmse_rel,tail_vrms_m_s,tail_vrms_rel,max_excess,settled\n";
    }

    template<class Model>void check(string name,Model& model,Path shader={}){
        cout<<"Checking "<<name<<endl;
        const auto m=fit::evaluate(model,1);
        table<<name<<','<<m.n<<','<<m.failures<<','<<m.gains<<','<<m.energy<<','<<m.penetration<<','
             <<m.stability<<','<<m.worstRatio<<','<<m.peakUm<<','<<m.velocityError<<','<<m.spinError;
        if constexpr(requires{model.net;}){
            Batch predictions;
            double en=0,et=0;
            for(int t=0;t<T;t++){
                model.reset();
                for(int f=0;f<L;f++){
                    auto& x=contacts[f*T+t];auto y=model.step(x.data());
                    predictions[f*T+t]={float(y.fn),float(y.ft)};
                    require(isfinite(y.fn+y.ft),"Nonfinite output");
                    en+=32*abs(y.fn-x[11]);et+=32*abs(y.ft-x[12]);
                }
            }
            auto& net=model.net;
            auto& program=meter->shared;
            program=rest::source(lab/shader);
            int words=net.stateWords;
            string marker="/*SLOT*/";
            if(auto p=program.find(marker);p!=string::npos)program.replace(p,marker.size(),to_string(words++));
            require(words<=64,"State overflow");
            const auto timing=meter->measure(net,predictions,7);
            require(timing.drift<.001,"Test GPU parity");
            table<<','<<en/(T*L)<<','<<et/(T*L)<<','<<timing.us<<','<<timing.drift<<','<<4*words<<','<<net.parameters;
            gpu.check(name,net,program);
            if(name.starts_with("stick-")){
                auto path=archive/("slope-"+name.substr(6))/"Resolved.hlsl";
                ofstream file;
                file.exceptions(ios::failbit|ios::badbit);
                file.open(path);
                file<<"// Frozen "<<name<<" replay kernel, "<<words<<" floats per contact.\n"
                    <<fit::emit(net,program);
            }
        }else table<<",,,,,,";
        table<<endl;
        for(int i=0;i<104;i++){
            auto p=rest::challenge(i);
            auto r=rest::axial::simulate(p,model);
            bool bad=r.steps!=rest::axial::horizon;
            axial<<name<<','<<(i<48?"legacy":"depth")<<','<<(i<48?i:i-48)<<',';
            if(i>=48)axial<<p.depth*1e3;
            axial<<','<<2e3*p.ra<<','<<p.eq*1e6<<','<<p.kn<<','<<p.m<<','<<p.load*1000
                <<','<<r.steps<<','<<bad<<','<<r.openings<<',';
            if(!bad)axial<<double(r.openTail)/rest::axial::tail;
            axial<<','<<r.peak*1e6<<',';
            if(!bad)axial<<r.mean*1e6<<','<<r.rmse<<','<<r.vrms<<','<<r.vrel;
            else axial<<",,,";
            axial<<','<<r.excess<<','<<r.settled<<'\n';
        }
        model.reset();
        rest::columns(name,model,columns);
        rest::pockets(name,model,pockets);
        rest::inclines(name,model,inclines);
        rest::bed(name,model,bed);
    }
    void load(string name,Path winner){
        RNN_Genome g{winner.string()};
        bool slope=name.starts_with("slope-");
        rest::Contact<fit::Network> model{fit::Network(g),slope};
        check(name,model,slope?"resting/Stiffness.hlsl":"gpu/Shared.hlsl");
        if(slope){
            rest::Stick<fit::Network> constrained{model.net};
            check("stick-"+name.substr(6),constrained,"resting/Stick.hlsl");
        }
    }
};
}
int main(int argc,char** argv)try{
    require(argc>=4,"Use RestAudit.exe ContactLab results trial [trial ...]");
    Path lab=argv[1],dest=argv[2];
    Log::initialize({"audit","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dest.string()});
    Log::set_id("audit");
    Audit audit(lab,dest);
    fit::impact_detail::Teacher teacher{};
    Flat flat;
    audit.check("analytic",teacher);
    audit.check("flat205",flat);
    for(string name:{"physics-3037","physics-5167","physics-7919"})
        audit.load(name,lab/"fitness/results"/name/"winner.bin");
    for(int i=3;i<argc;i++)audit.load(argv[i],dest/argv[i]/"winner.bin");
    Log::release_id("audit");
    return 0;
}catch(const exception& e){cerr<<"Audit failed: "<<e.what()<<endl;return 1;}
