// Offline replay only. The six challenge strokes are distinct from all pilot splits.
#define main unusedProbeCLI
#include "../Probe.cpp"
#undef main
#include "../runtime/Model.h"

namespace {
constexpr int frames=240, n=frames-horizon;
const char* strokes[]={"drain07","shake14","shake20","manual10","quick17","double22"};
const char* labels[]={"persistence","raw","hybrid"};
using Stats=std::array<Metric,3>;

Series readChallenge(const fs::path& file) {
    std::ifstream in(file);
    std::string line;
    if (!std::getline(in,line) || line!=header) throw std::runtime_error("Unexpected header: "+file.string());
    Series series;
    while(std::getline(in,line)) {
        if(std::count(line.begin(),line.end(),',')!=7)throw std::runtime_error("Expected 8 fields");
        std::replace(line.begin(),line.end(),',',' ');
        std::istringstream record(line);
        Row row{};
        for(double& val:row)if(!(record>>val)||!std::isfinite(val))throw std::runtime_error("Non-numeric field");
        if(!(record>>std::ws).eof() || row[0]<5 || row[0]>23 || row[7]<0 || row[7]>8358)
            throw std::runtime_error("Invalid challenge row");
        series.push_back(row);
    }
    if(series.size()!=frames)throw std::runtime_error("Expected 240 frames per challenge");
    return series;
}
double blend(const Row& x, double raw) {
    const double motion=std::clamp((std::abs(x[4])+std::abs(x[5])+.07*std::abs(x[6]))/.075,0.,1.);
    if(x[7]<.05 && x[1]>.078 && x[4]>=0)return 0;
    return x[7]+motion*(std::clamp(raw,0.,800.)-x[7]);
}
void report(std::ostream& out,const char* name,const Stats& stats){
    for(int i=0;i<3;i++){
        const Metric& m=stats[i];
        out<<name<<','<<labels[i]<<','<<m.count<<','<<m.absSum/m.count<<','
           <<std::sqrt(m.square/m.count)<<','<<m.negative<<'\n';
    }
}
}
int main() try {
    Log::initialize({"challenge","--std_message_level","ERROR","--file_message_level","NONE","--output_directory","."});
    Log::set_id("challenge");
    RNN_Genome net{std::string("../results/winner.bin")};
    if(net.get_input_parameter_names()!=fields || net.get_output_parameter_names()!=std::vector<std::string>{"held"}
       ||net.get_normalize_type()!="none")throw std::runtime_error("Unexpected model schema");
    auto weights=net.get_best_parameters();
    Stats pooled{};
    std::ostringstream metrics,rows;
    metrics<<"trajectory,method,pairs,mae_g,rmse_g,negative_predictions\n"<<std::setprecision(12);
    rows<<"trajectory,frame,future_frame,persistence_g,raw_g,hybrid_g,target_g\n"<<std::setprecision(15);
    double maxPrefix=0,maxRuntime=0;
    for(auto stroke:strokes){
        const Series series=readChallenge(fs::path("../challenge")/(std::string(stroke)+".csv"));
        Batch empty(1,{{std::vector<double>(n)}});
        Batch prefix(1,std::vector<std::vector<double>>(fields.size(),std::vector<double>(n)));
        auto whole=net.get_predictions(weights,batch(series,n-1,n),empty).at(0);
        if(whole.size()!=n)throw std::runtime_error("Unexpected forecast count");
        ExammModel streaming;
        Stats stats{};
        for(int f=0;f<n;f++){
            // Reveal only the next observed row. All later input slots remain zero.
            const Row& x=series[f];
            for(size_t j=0;j<x.size();j++)prefix[0][j][f]=x[j]/scale[j];
            double raw=net.get_predictions(weights,prefix,empty).at(0).at(f)*scale.back();
            double original=whole.at(f)*scale.back(), live=streaming.step(x.data());
            if(!std::isfinite(original)||!std::isfinite(live)||!std::isfinite(raw))throw std::runtime_error("Non-finite forecast");
            maxPrefix=std::max(maxPrefix,std::abs(raw-original));
            maxRuntime=std::max(maxRuntime,std::abs(raw-live));
            const std::array<double,3> predictions{x[7],raw,blend(x,raw)};
            double target=series[f+horizon][7];
            rows<<stroke<<','<<f<<','<<f+horizon;
            for(size_t i=0;i<predictions.size();i++){
                stats[i].add(predictions[i],target);
                pooled[i].add(predictions[i],target);
                rows<<','<<predictions[i];
            }
            rows<<','<<target<<'\n';
        }
        report(metrics,stroke,stats);
    }
    report(metrics,"pooled",pooled);
    std::cout<<metrics.str()<<"max_prefix_difference_g="<<maxPrefix<<" max_runtime_difference_g="<<maxRuntime<<'\n';
    if(maxPrefix>1.e-7 || maxRuntime>1.e-7 || pooled[0].count!=6*n)throw std::runtime_error("Replay check failed");
    if(!(std::ofstream("metrics.csv")<<metrics.str()).flush() || !(std::ofstream("predictions.csv")<<rows.str()).flush())
        throw std::runtime_error("Could not save report");
    Log::release_id("challenge");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
