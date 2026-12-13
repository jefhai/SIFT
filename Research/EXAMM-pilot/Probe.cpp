// Offline only. An EXAMM genome predicts one aggregate value per frame.
// The GPU owns all particle states and never receives predictions.
#include <array>
#include <chrono>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include "common/log.hxx"
#include "rnn/rnn_genome.hxx"

namespace fs=std::filesystem;
using Row=std::array<double,8>;
using Series=std::vector<Row>;
using Batch=std::vector<std::vector<std::vector<double>>>;
using Clock=std::chrono::steady_clock;
constexpr int horizon=6, history=32;
constexpr Row scale={23,.15,.10,1,.35,.35,3,800};
const std::string header="slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held";
const std::vector<std::string> fields={"slats","height","forward","pitch","vertical_speed","forward_speed","tilt_speed","held"};
const std::vector<std::string> train={"train05","train08","train11","train13","train16","train18","train21","train23"};
const std::vector<std::string> valid={"valid09","valid15"};
const std::vector<std::string> test={"test12","test19"};

Series load(const fs::path& file){
    std::ifstream in(file);
    std::string line;
    if(!std::getline(in,line) || line!=header)throw std::runtime_error("Bad header in "+file.string());
    Series seq;
    while(std::getline(in,line)){
        if(line.empty())continue;
        std::replace(line.begin(),line.end(),',',' ');
        std::istringstream s(line);
        Row row;
        for(auto& a:row)if(!(s>>a) || !std::isfinite(a))throw std::runtime_error("Invalid number");
        if(row.back()<0 || row.back()>8358 || row[0]<5 || row[0]>23)throw std::runtime_error("Out of range");
        seq.push_back(row);
    }
    if(seq.size()!=210)throw std::runtime_error("Expected 210 frames");
    return seq;
}

void prepare(const fs::path& raw,const fs::path& dest){
    fs::create_directories(dest);
    // Fixed feature scales, never fitted to validation or test observations.
    for(const auto& subset:{train,valid})for(auto& name:subset){
        auto data=load(raw/(name+".csv"));
        std::ofstream out(dest/(name+".csv"),std::ios::binary);
        out.exceptions(std::ios::failbit|std::ios::badbit);
        out<<header<<'\n'<<std::setprecision(14);
        for(auto& row:data)for(size_t i=0;i<row.size();i++)
            out<<row[i]/scale[i]<<(i+1==row.size()?'\n':',');
    }
}
struct Metric{
    double absSum=0,square=0;
    int count=0,negative=0;
    void add(double pred,double y){
        if(!std::isfinite(pred))throw std::runtime_error("Non-finite prediction");
        ++count; negative+=pred<0;
        absSum+=std::abs(pred-y);square+=(pred-y)*(pred-y);
    }
    void show(std::string key)const{
        std::cout<<key<<", pairs="<<count<<", MAE_g="<<absSum/count<<", RMSE_g="<<std::sqrt(square/count)
                 <<", negative="<<negative<<'\n';
    }
};

Batch batch(const Series& seq,int last,int length){
    Batch input(1,std::vector<std::vector<double>>(fields.size(),std::vector<double>(length)));
    for(size_t i=0;i<fields.size();++i)
        for(int j=0;j<length;++j)input[0][i][j]=seq[std::max(0,last+1-length+j)][i]/scale[i];
    return input;
}

int main(int argc,char** argv)try{
    if(argc==4 && std::string(argv[1])=="prepare"){
        prepare(argv[2],argv[3]);return 0;
    }
    if(argc!=5 || (std::string(argv[1])!="valid" && std::string(argv[1])!="test"))
        throw std::runtime_error("Use prepare RAW SCALED or valid|test RAW MODEL OUTPUT_CSV");
    const bool testing=std::string(argv[1])=="test";
    Log::initialize({"probe","--std_message_level","ERROR","--file_message_level","NONE","--output_directory","."});
    Log::set_id("probe");
    RNN_Genome net{std::string(argv[3])};
    if(net.get_input_parameter_names()!=fields || net.get_output_parameter_names()!=std::vector<std::string>{"held"}
        ||net.get_normalize_type()!="none")throw std::runtime_error("Unexpected model schema");
    auto weights=net.get_best_parameters();
    std::cout<<std::setprecision(9)<<"nodes="<<net.get_enabled_node_count()<<", edges="<<net.get_enabled_edge_count()
             <<", delayed="<<net.get_enabled_recurrent_edge_count()<<", saved_validation_MSE="<<net.get_best_validation_mse()<<'\n';
    std::ofstream log(argv[4]);
    log.exceptions(std::ios::failbit|std::ios::badbit);
    log<<"trajectory,frame,current_g,future_g,full_history_g,rolling32_g\n"<<std::setprecision(12);
    Metric baseline,whole,rolling;
    std::vector<Batch> windows, prefixes;
    std::vector<int> reading;
    double largestDifference=0;
    // get_predictions expects a target parameter but uses only inputs. Supply zeros.
    Batch zeros(1,{{std::vector<double>(history,0.0)}});
    for(auto name:testing?test:valid){
        Series seq=load(fs::path(argv[2])/(name+".csv"));
        int n=int(seq.size())-horizon;
        auto all=net.get_predictions(weights,batch(seq,n-1,n),Batch(1,{{std::vector<double>(n,0.0)}})).at(0);
        if(int(all.size())!=n)throw std::runtime_error("Bad number of outputs");
        // At frame f the live signal ends at f. Future slots remain zero,
        // including during warm-up where an edge may span more than f samples.
        Batch prefix(1,std::vector<std::vector<double>>(fields.size(),std::vector<double>(n,0.0)));
        Batch blank(1,{{std::vector<double>(n,0.0)}});
        Metric base,seqScore,windowScore;
        for(int f=0;f<n;++f){
            windows.push_back(batch(seq,f,history));
            double current=seq[f].back(), y=seq[f+horizon].back();
            double a=all[f]*scale.back();
            double w=net.get_predictions(weights,windows.back(),zeros).at(0).back()*scale.back();
            for(size_t j=0;j<fields.size();j++)prefix[0][j][f]=seq[f][j]/scale[j];
            double causal=net.get_predictions(weights,prefix,blank).at(0).at(f)*scale.back();
            if(!std::isfinite(causal)||std::abs(causal-a)>1.e-7)
                throw std::runtime_error("Causal replay did not match continuous inference");
            largestDifference=std::max(largestDifference,std::abs(causal-a));
            if(testing){prefixes.push_back(prefix);reading.push_back(f);}
            log<<name<<','<<f<<','<<current<<','<<y<<','<<a<<','<<w<<'\n';
            baseline.add(current,y);whole.add(a,y);rolling.add(w,y);
            base.add(current,y);seqScore.add(a,y);windowScore.add(w,y);
        }
        base.show(name+" persistence");seqScore.show(name+" complete");windowScore.show(name+" rolling32");
    }
    baseline.show("pooled persistence");whole.show("pooled complete");rolling.show("pooled rolling32");
    std::cout<<"max_causal_difference_g="<<largestDifference<<'\n';
    const double mse=whole.square/(whole.count*scale.back()*scale.back());
    std::cout<<"score_MSE="<<mse<<'\n';
    if(!testing && std::abs(mse-net.get_best_validation_mse())>1.e-6)
        throw std::runtime_error("Independent validation did not reproduce the saved model fitness");
    if(testing){
        for(bool longReplay:{false,true}){
            auto& records=longReplay?prefixes:windows;
            const int length=int(records.front()[0][0].size());
            Batch empty(1,{{std::vector<double>(length,0.0)}});
            std::vector<double> micros;
            double checksum=0;
            // Time a complete native API call with the weights and scaled inputs in memory.
            for(int i=-256;i<5000;++i){
                int k=(i+int(records.size()))%int(records.size());
                int at=longReplay?reading[k]:length-1;
                auto t0=Clock::now();
                double v=net.get_predictions(weights,records[k],empty).at(0).at(at);
                auto t1=Clock::now();
                checksum+=v;
                if(i>=0)micros.push_back(std::chrono::duration<double,std::micro>(t1-t0).count());
            }
            std::sort(micros.begin(),micros.end());
            std::cout<<(longReplay?"causal204":"rolling32")<<"_calls="<<micros.size()<<", p50_us="<<micros[2500]
                     <<", p95_us="<<micros[4749]<<", p99_us="<<micros[4949]<<", checksum="<<checksum<<'\n';
        }
    }
    Log::release_id("probe");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
