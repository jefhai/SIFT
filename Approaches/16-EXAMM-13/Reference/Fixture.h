#pragma once
#include "../../Shared.h"
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <vector>
#include <array>
#include <random>
namespace fixture{
constexpr int count=144,whole=1850398,hold=3,move=20,post=8,stop=hold+move,last=stop+post;
constexpr double dt=.0125;
constexpr int speeds[]={0,130,260};
inline float height(int frame,int mmps){
    return float(.1+std::clamp(frame-hold,0,move)*mmps*(dt*.001));
}
inline std::string label(int row,int speed){return "width"+std::to_string(row)+"-"+std::to_string(speed);}
struct Seed {unsigned id;Grain g;};
static_assert(sizeof(Seed)==20);
using Load=std::array<Seed,count>;
inline std::vector<Grain> readBed(const std::filesystem::path& file){
    std::vector<Grain> bed(whole);
    std::ifstream in(file,std::ios::binary|std::ios::ate);
    auto size=whole*sizeof(Grain);
    if(!in||in.tellg()!=std::streamoff(size)||!in.seekg(0).read((char*)bed.data(),size))throw std::runtime_error("Bad input bed");
    return bed;
}
}
