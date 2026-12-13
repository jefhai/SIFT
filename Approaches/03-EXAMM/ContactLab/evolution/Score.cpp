// Compare the streaming network against EXACT's full-sequence predictions.
// The contact labels are read only for scoring after inference.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
#include "common/log.hxx"
#include "rnn/rnn_genome.hxx"
#include <Model.h>

using Row=std::array<double,13>;
using Series=std::vector<Row>;
using Batch=std::vector<std::vector<std::vector<double>>>;
using Clock=std::chrono::steady_clock;
using Force=ContactModel::Force;
const std::string columns="ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft";
const std::vector<std::string> fields={"ra","rb","mred","compression","vn","vt","kn","kt","zn","zt","mu"};
Series read(const std::string& file) {
    std::ifstream in("../reference/data/"+file+".csv");
    std::string line;
    if (!std::getline(in,line) || line!=columns) throw std::runtime_error("Bad header "+file);
    Series r;
    while (std::getline(in,line)) {
        if (line.empty()) continue;
        std::replace(line.begin(),line.end(),',',' ');
        std::istringstream s(line);
        Row x;
        for(double& v:x)if(!(s>>v) || !std::isfinite(v))throw std::runtime_error("Bad value "+file);
        r.push_back(x);
    }
    if(r.size()!=64)throw std::runtime_error("Bad length "+file);
    return r;
}
struct Error {
    double sum=0,square=0;
    void add(double e) {
        if(!std::isfinite(e))throw std::runtime_error("Nonfinite force");
        sum+=std::abs(e); square+=e*e;
    }
};
struct Scores {
    int n=0, tensile=0, over=0;
    Error normal,tangent;
    void add(Force f,const Row& r){
        normal.add(f.fn-r[11]);tangent.add(f.ft-r[12]); ++n;
        tensile+=(f.fn<0);
        over+=(std::abs(f.ft)>r[10]*std::max(0.,f.fn));
    }
    void print(std::string name)const{
        std::cout<<name<<','<<n<<','<<normal.sum/n<<','<<sqrt(normal.square/n)<<','
                 <<tangent.sum/n<<','<<sqrt(tangent.square/n)<<','<<tensile<<','<<over<<'\n';
    }
};
int main(int argc,char** argv)try{
    if(argc!=2)throw std::runtime_error("Expected output directory");
    const std::string dest=std::string(argv[1])+"/";
    std::ofstream rows(dest+"test.csv"), gaps(dest+"history.csv");
    rows.exceptions(std::ios::failbit|std::ios::badbit);
    gaps.exceptions(std::ios::failbit|std::ios::badbit);
    rows<<std::setprecision(17)<<"file,frame,fn,ft,pred_fn,pred_ft,reset_fn,reset_ft\n";
    gaps<<std::setprecision(17)<<"odd,even,frame,ft_gap,pred_gap,reset_gap\n";
    std::cout<<std::setprecision(12);
    Log::initialize({"score","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dest});
    Log::set_id("score");
    RNN_Genome upstream{dest+"winner.bin"};
    if(upstream.get_input_parameter_names()!=fields || upstream.get_output_parameter_names()!=std::vector<std::string>{"fn","ft"}
            || upstream.get_normalize_type()!="none")throw std::runtime_error("Unexpected model schema");
    const auto parameters=upstream.get_best_parameters();
    std::cout<<"nodes="<<upstream.get_enabled_node_count()<<", immediate="<<upstream.get_enabled_edge_count()
             <<", delayed="<<upstream.get_enabled_recurrent_edge_count()<<", parameters="<<parameters.size()
             <<", state_bytes="<<sizeof(ContactModel)<<'\n';
    std::vector<Series> timing;
    double largest=0;
    ContactModel model;
    for(const std::string split:{"valid","test"}){
        Scores zero,reset,memory;
        double targetGap=0,netGap=0,absGapError=0;
        int right=0,count=0;
        Series previous;
        std::array<Force,64> odd,without;
        for(int i=1;i<=8;++i){
            std::string file=split+"0"+std::to_string(i);
            const auto seq=read(file);
            Batch inputs(1,std::vector<std::vector<double>>(11,std::vector<double>(64)));
            for(int t=0;t<64;++t)for(int j=0;j<11;++j)inputs[0][j][t]=seq[t][j];
            const auto prediction=upstream.get_predictions(parameters,inputs,
                Batch(1,std::vector<std::vector<double>>(2,std::vector<double>(64)))).at(0);
            if(prediction.size()!=128)throw std::runtime_error("Unexpected output shape");
            model.reset();
            for(int t=0;t<64;++t){
                const auto& r=seq[t];
                const auto f=model.step(r.data()),cold=ContactModel{}.step(r.data());
                const auto err=std::max(std::abs(prediction[2*t]-f.fn),std::abs(prediction[2*t+1]-f.ft));
                if(!(err<1e-10))throw std::runtime_error("Parity mismatch at "+file+"/"+std::to_string(t));
                largest=std::max(largest,err);
                zero.add({},r);reset.add(cold,r);memory.add(f,r);
                if(split!="test")continue;
                rows<<file<<','<<t<<','<<r[11]<<','<<r[12]<<','<<f.fn<<','<<f.ft<<','<<cold.fn<<','<<cold.ft<<'\n';
                if(i%2){odd[t]=f;without[t]=cold;}
                else if(t>=29 && t<=35){
                    if(!std::equal(r.begin(),r.begin()+11,previous[t].begin()) || cold.ft!=without[t].ft)
                        throw std::runtime_error("Input-matching control failed");
                    const double y=previous[t][12]-r[12],p=odd[t].ft-f.ft;
                    gaps<<split<<"0"<<i-1<<','<<file<<','<<t<<','<<y<<','<<p<<','<<without[t].ft-cold.ft<<'\n';
                    targetGap+=std::abs(y); netGap+=std::abs(p); absGapError+=std::abs(y-p);
                    right+=(p*y>0);++count;
                }
            }
            if(split=="test"){timing.push_back(seq);previous=seq;}
        }
        std::cout<<"split="<<split<<"\nmethod,rows,fn_mae,fn_rmse,ft_mae,ft_rmse,tensile,beyond_cone\n";
        zero.print("zero");reset.print("reset");memory.print("memory");
        if(split=="valid"){
            const auto mse=(memory.normal.square+memory.tangent.square)/memory.n;
            std::cout<<"validation_sum_mse="<<mse<<", saved="<<upstream.get_best_validation_mse()<<'\n';
            if(std::abs(mse-upstream.get_best_validation_mse())>1e-10)throw std::runtime_error("Validation loss mismatch");
        } else {
            std::cout<<"stationary_pairs="<<count<<", target_mean_abs_gap="<<targetGap/count
                     <<", model_mean_abs_gap="<<netGap/count<<", gap_mae="<<absGapError/count
                     <<", correct_gap_sign="<<right<<'\n';
        }
    }
    std::cout<<"max_absolute_parity_error="<<largest<<'\n';
    std::array<double,7> ns;
    double sum=0;
    for(double& value:ns){
        const auto start=Clock::now();
        for(int rep=0;rep<256;++rep)for(const auto& seq:timing){
            model.reset();
            for(const auto& r:seq){const auto f=model.step(r.data());sum+=f.fn+f.ft;}
        }
        value=std::chrono::duration<double,std::nano>(Clock::now()-start).count()/(256*8*64);
    }
    std::sort(ns.begin(),ns.end());
    std::cout<<"median_ns_per_step="<<ns[3]<<", min="<<ns[0]<<", max="<<ns[6]<<", checksum="<<sum<<'\n';
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
