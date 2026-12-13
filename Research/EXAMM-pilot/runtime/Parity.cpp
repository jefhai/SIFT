// Standalone C++17 stream check. Run from the EXAMM-pilot folder.
#include "Model.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Features = std::array<double,8>;
using Sequence = std::vector<Features>;
using Clock = std::chrono::steady_clock;

std::istringstream readRow(std::istream& file) {
    std::string line;
    if (!std::getline(file,line)) throw std::runtime_error("Missing CSV row");
    std::replace(line.begin(),line.end(),',',' ');
    return std::istringstream(line);
}

Sequence load(const std::string& name) {
    std::ifstream in("data/" + name + ".csv");
    std::string header;
    if (!std::getline(in,header) || header.find("slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held") != 0)
        throw std::runtime_error("Unexpected feature order");
    Sequence seq(210);
    for (auto& row : seq) {
        auto s=readRow(in);
        for (auto& f : row) if (!(s>>f) || !std::isfinite(f)) throw std::runtime_error("Bad feature");
    }
    return seq;
}

int main() try {
    ExammModel net;
    std::ifstream ref("results/test.csv");
    std::string line;
    if (!std::getline(ref,line) || line.find("full_history_g,rolling32_g")==std::string::npos)
        throw std::runtime_error("Unexpected reference columns");
    std::vector<Sequence> trials;
    std::cout<<std::setprecision(10);
    for (const std::string name : {"test12","test19"}) {
        trials.emplace_back(load(name));
        const auto& seq=trials.back();
        net.reset();
        double peak=0, windowPeak=0, absSum=0;
        for (int frame=0;frame<204;++frame) {
            std::string expectedName;
            int f;
            double current, future, whole, rolling;
            auto s=readRow(ref);
            if (!(s>>expectedName>>f>>current>>future>>whole>>rolling) || name!=expectedName || frame!=f ||
                std::abs(current-seq[f][7])>1.e-6 || std::abs(future-seq[f+6][7])>1.e-6)
                throw std::runtime_error("CSV trajectory or frame mismatch");
            const auto pred=net.step(seq[frame].data());
            ExammModel window;
            double tail=0;
            for (int i=frame-31;i<=frame;i++) tail=window.step(seq[std::max(0,i)].data());
            if (!std::isfinite(pred) || !std::isfinite(tail)) throw std::runtime_error("Nonfinite prediction");
            peak=std::max(peak,std::abs(pred-whole));
            windowPeak=std::max(windowPeak,std::abs(tail-rolling));
            absSum+=std::abs(pred-future);
        }
        std::cout<<name<<" pairs=204 max_full_diff_g="<<peak<<" max_rolling32_diff_g="<<windowPeak
                 <<" full_mae_g="<<absSum/204<<'\n';
        if (peak>1.e-6 || windowPeak>1.e-6) throw std::runtime_error("Prediction parity failed");
    }
    std::cout<<"state_bytes="<<sizeof(net)<<'\n';
    std::vector<double> samples;
    double checksum=0;
    // Batch each timer to avoid quantizing a sub-microsecond measurement.
    for (int i=-100;i<2000;i++) {
        const auto& seq=trials[i&1];
        const auto start=Clock::now();
        net.reset();
        for (const auto& row:seq) checksum+=net.step(row.data());
        auto us=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
        if(i>=0)samples.push_back(us/seq.size());
    }
    std::sort(samples.begin(),samples.end());
    std::cout<<"sequence_batches="<<samples.size()<<" batch_length=210 mean_us_per_step_p50="<<samples[999]
             <<" p95="<<samples[1899]<<" p99="<<samples[1979]<<" checksum="<<checksum<<'\n';
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
