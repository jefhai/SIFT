// Compile after Finish.ps1 to check the six shipped standalone models.
// All paths are relative to ContactLab/fitness.
#include <cmath>
#include <algorithm>
#include <array>
#include <string>
#include <sstream>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include "Impacts.h"
namespace P3 {
#include "results/physics-3037/Model.h"
}
namespace P5 {
#include "results/physics-5167/Model.h"
}
namespace P7 {
#include "results/physics-7919/Model.h"
}
namespace F3 {
#include "results/force-3037/Model.h"
}
namespace F5 {
#include "results/force-5167/Model.h"
}
namespace F7 {
#include "results/force-7919/Model.h"
}
using namespace std;
template<class M>void verify(const string& name){
    M network;
    double normal=0,shear=0;
    for(int i=1;i<=8;i++){
        network.reset();
        ifstream file("../reference/data/test0"+to_string(i)+".csv");string line;getline(file,line);
        for(int t=0;t<64;t++){
            getline(file,line);replace(line.begin(),line.end(),',',' ');
            istringstream data(line);double v[13];
            for(double& x:v)if(!(data>>x))throw runtime_error("Read failed");
            auto out=network.step(v);
            normal+=32*abs(out.fn-v[11])/512;shear+=32*abs(out.ft-v[12])/512;
        }
    }
    ifstream report("results/heldout.csv");string line;int suites=0;
    while(getline(report,line)){
        if(line.rfind(name+",",0)!=0)continue;
        replace(line.begin(),line.end(),',',' ');istringstream row(line);
        string key;int split,cases,fails,gains;double e,p,s,r,peak,dv,dw,fn,ft;
        if(!(row>>key>>split>>cases>>fails>>gains>>e>>p>>s>>r>>peak>>dv>>dw>>fn>>ft))throw runtime_error("Table schema");
        auto m=fit::evaluate(network,split);
        auto same=[](double x,double y){return abs(x-y)<1.e-8;};
        if(m.n!=cases||m.failures!=fails||m.gains!=gains||!same(m.energy,e)||!same(m.penetration,p)||
           !same(m.stability,s)||!same(m.peakUm,peak)||!same(m.velocityError,dv)||!same(m.spinError,dw)||
           !same(normal,fn)||!same(shear,ft)||!same(m.worstRatio,r))throw runtime_error(name+" failed");
        ++suites;
    }
    if(suites!=2)throw runtime_error(name+" missing suite");
    cout<<name<<" OK"<<endl;
}
int main()try{
    verify<P3::ContactModel>("physics-3037");verify<P5::ContactModel>("physics-5167");verify<P7::ContactModel>("physics-7919");
    verify<F3::ContactModel>("force-3037");verify<F5::ContactModel>("force-5167");verify<F7::ContactModel>("force-7919");
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
