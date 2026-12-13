// Prediction parity and independent held-out scoring. Build with the offline EXAMM libraries.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include "common/log.hxx"
#include "rnn/rnn_genome.hxx"
#define ExammModel OriginalModel
#include "../runtime/Model.h"
#undef ExammModel
#include <Model.h>

using Row=std::array<double,8>;
using Series=std::vector<Row>;
using Batch=std::vector<std::vector<std::vector<double>>>;
using Clock=std::chrono::steady_clock;
constexpr Row scale={23,.15,.10,1,.35,.35,3,800};
constexpr int horizon=6;
const std::string columns="slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held";
const std::vector<std::string> fields={"slats","height","forward","pitch","vertical_speed","forward_speed","tilt_speed","held"};
const std::vector<std::pair<std::string,std::vector<std::string>>> sets={
    {"validation",{"data/valid09","data/valid15","diverse/valid01","diverse/valid02","diverse/valid03","diverse/valid04"}},
    {"blind",{"diverse/blind01","diverse/blind02","diverse/blind03","diverse/blind04"}},
    {"challenge",{"challenge/drain07","challenge/shake14","challenge/shake20","challenge/manual10","challenge/quick17","challenge/double22"}},
    {"original_test",{"data/test12","data/test19"}}};
Series read(const std::string& file) {
    std::ifstream in("../"+file+".csv");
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
    if(r.size()!=(file.starts_with("data/")?210:240))throw std::runtime_error("Bad length "+file);
    return r;
}
struct Scores {
    int count=0, negatives=0, above=0;
    double sum=0,square=0;
    void add(double forecast,double actual) {
        if(!std::isfinite(forecast))throw std::runtime_error("NaN forecast");
        const double err=forecast-actual;
        ++count;
        negatives+=(forecast<0);
        above+=(forecast>800.);
        sum+=std::abs(err);
        square+=err*err;
    }
    double mae()const {return sum/count;}
    double rmse()const {return std::sqrt(square/count);}
};
struct Results {
    Scores carry,old,delta,display;
    void add(double current,double v1,double v2,double y) {
        carry.add(current,y);old.add(v1,y);delta.add(v2,y);
        display.add(std::clamp(v2,0.,800.),y);
    }
    void show(std::ostream& out,const std::string& set,const std::string& file)const {
        out<<set<<','<<file<<','<<carry.count<<','<<carry.mae()<<','<<old.mae()<<','<<delta.mae()<<','
           <<carry.rmse()<<','<<old.rmse()<<','<<delta.rmse()<<','<<old.negatives<<','<<delta.negatives<<','
           <<delta.above<<','<<display.mae()<<','<<display.rmse()<<'\n';
    }
};
int main(int argc,char** argv)try{
    if(argc!=2)throw std::runtime_error("Expected output directory");
    const std::string dest=std::string(argv[1])+"/";
    std::ofstream metrics(dest+"metrics.csv"), rows(dest+"predictions.csv");
    metrics.exceptions(std::ios::failbit|std::ios::badbit);
    rows.exceptions(std::ios::failbit|std::ios::badbit);
    const std::string summaryHeader="split,file,pairs,persist_mae,v1_mae,v2_mae,persist_rmse,v1_rmse,v2_rmse,v1_negative,v2_negative,v2_above800,v2_display_mae,v2_display_rmse\n";
    metrics<<std::setprecision(12)<<summaryHeader;
    rows<<std::setprecision(12)<<"split,file,frame,current_g,future_g,v1_g,v2_g,upstream_v2_g,v2_display_g\n";
    std::cout<<std::setprecision(12);
    Log::initialize({"score","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dest});
    Log::set_id("score");
    RNN_Genome upstream{dest+"winner.bin"};
    if(upstream.get_input_parameter_names()!=fields || upstream.get_output_parameter_names()!=std::vector<std::string>{"change"}
            || upstream.get_normalize_type()!="none")throw std::runtime_error("Unexpected model schema");
    const auto parameters=upstream.get_best_parameters();
    std::cout<<"nodes="<<upstream.get_enabled_node_count()<<", immediate="<<upstream.get_enabled_edge_count()
             <<", delayed="<<upstream.get_enabled_recurrent_edge_count()<<", parameters="<<parameters.size()
             <<", state_bytes="<<sizeof(ExammModel)<<'\n';
    std::vector<Series> timing;
    std::cout<<summaryHeader;
    double largest=0;
    OriginalModel prior;
    ExammModel model;
    for (const auto& [label,files]:sets){
        Results pooled;
        double perFile=0;
        for(const auto& file:files){
            auto seq=read(file);
            const int n=int(seq.size())-horizon;
            Batch inputs(1,std::vector<std::vector<double>>(8,std::vector<double>(n)));
            for(int i=0;i<n;++i)for(int j=0;j<8;++j)inputs[0][j][i]=seq[i][j]/scale[j];
            // No target values are passed to either inference engine.
            auto prediction=upstream.get_predictions(parameters,inputs,Batch(1,{{std::vector<double>(n,0)}})).at(0);
            if(int(prediction.size())!=n)throw std::runtime_error("Bad output size");
            Results values;
            prior.reset();model.reset();
            for(int i=0;i<n;++i){
                const double prev=prior.step(seq[i].data()),value=model.step(seq[i].data());
                const double reference=seq[i][7]+800.0*prediction[i],future=seq[i+horizon][7];
                const auto diff=std::abs(reference-value);
                if(!(diff<1.e-7))throw std::runtime_error("Upstream parity failure "+file+" frame "+std::to_string(i));
                largest=std::max(largest,diff);
                values.add(seq[i][7],prev,value,future);
                pooled.add(seq[i][7],prev,value,future);
                rows<<label<<','<<file<<','<<i<<','<<seq[i][7]<<','<<future<<','<<prev<<','<<value<<','<<reference<<','<<std::clamp(value,0.,800.)<<'\n';
            }
            values.show(metrics,label,file);
            perFile+=values.delta.square/(n*800.*800.);
            if(label=="blind")timing.push_back(seq);
        }
        if(label=="validation"){
            double mse=perFile/files.size();
            std::cout<<"reproduced_validation_mse="<<mse<<", saved_validation_mse="<<upstream.get_best_validation_mse()<<'\n';
            if(std::abs(mse-upstream.get_best_validation_mse())>1.e-8)throw std::runtime_error("Validation loss mismatch");
        }
        pooled.show(metrics,label,"pooled");pooled.show(std::cout,label,"pooled");
    }
    std::cout<<"max_abs_parity_diff_g="<<largest<<'\n';
    std::vector<double> times;
    double checksum=0;
    for(int i=0;i<2100;++i){
        const auto& seq=timing.at(i%4);
        const auto start=Clock::now();
        model.reset();
        for(const auto& x:seq)checksum+=model.step(x.data());
        const double dt=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
        if(i>=100)times.push_back(dt/seq.size());
    }
    std::sort(times.begin(),times.end());
    std::cout<<"timed_batches=2000, length=240, mean_us_per_step_p50="<<times[999]<<", p95="<<times[1899]
             <<", p99="<<times[1979]<<", checksum="<<checksum<<'\n';
    Log::release_id("score");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
