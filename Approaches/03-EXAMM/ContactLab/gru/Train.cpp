// Fixed, explicitly designed GRU force regressor. No external ML dependencies.
#include "Inference.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <vector>
using namespace std;
using Clock=chrono::steady_clock;
using Path=filesystem::path;
using namespace ContactGRU;
struct Sample{ Vec<D> x;Output y; };
struct Trace{string name;array<Sample,L> rows;};
using Set=vector<Trace>;
const string schema="ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft";
Set load(const Path& data,const string& split,int count){
    Set set(count);
    for(int i=0;i<count;i++){
        auto& t=set[i];
        t.name=split+(i<9?"0":"")+to_string(i+1);
        ifstream file(data/(t.name+".csv"));
        string line;
        if(!getline(file,line)||line!=schema)throw runtime_error("Missing or wrong schema: "+t.name);
        for(auto& row:t.rows){
            if(!getline(file,line)||std::count(line.begin(),line.end(),',')!=12)throw runtime_error("Bad row");
            replace(line.begin(),line.end(),',',' ');
            istringstream in(line);
            for(double& x:row.x)if(!(in>>x)||!isfinite(x))throw runtime_error("Bad input");
            for(double& y:row.y)if(!(in>>y)||!isfinite(y))throw runtime_error("Bad target");
            if(!(in>>ws).eof())throw runtime_error("Extra data");
        }
        if(getline(file,line))throw runtime_error("Wrong trace length");
    }
    return set;
}

// Differentiate half the sum of the component squared errors across 64 frames.
double traceLoss(const Params& w,const Trace& t,Params* dw=nullptr){
    array<Step,L> tape;
    double loss=0;
    for(int j=0;j<L;j++){
        forward(w,t.rows[j].x,j?tape[j-1].h:Hidden{},tape[j]);
        for(int k=0;k<2;k++){double err=tape[j].y[k]-t.rows[j].y[k];loss+=.5*err*err;}
    }
    if(!dw)return loss;
    Hidden dh{};
    for(int j=L-1;j>=0;j--){
        auto& s=tape[j];
        for(int k=0;k<2;k++){
            int p=O+k*(H+1);double err=s.y[k]-t.rows[j].y[k];
            for(int i=0;i<H;i++){dh[i]+=err*w[p+i];(*dw)[p+i]+=err*s.h[i];}
            (*dw)[p+H]+=err;
        }
        auto back=[&](int p,double d,const Vec<C>& a,Hidden& prev){
            for(int i=0;i<C;i++)(*dw)[p+i]+=d*a[i];
            for(int i=0;i<H;i++)prev[i]+=d*w[p+D+i];
        };
        Hidden du{},prev{};
        for(int i=0;i<H;i++){
            back(G+i*C,dh[i]*s.z[i]*(1-s.g[i]*s.g[i]),s.b,du);
            double dz=dh[i]*(s.g[i]-s.a[D+i]);
            back(Z+i*C,dz*s.z[i]*(1-s.z[i]),s.a,prev);
        }
        for(int i=0;i<H;i++){
            prev[i]+=dh[i]*(1-s.z[i])+du[i]*s.r[i];
            back(R+i*C,du[i]*s.a[D+i]*s.r[i]*(1-s.r[i]),s.a,prev);
        }
        dh=prev;
    }
    return loss;
}
void gradcheck(Params w,const Trace& t){
    Params analytic{};
    traceLoss(w,t,&analytic);
    double worst=0;
    for(int i=0;i<K;i+=17){
        double old=w[i];w[i]=old+1e-6;double a=traceLoss(w,t);
        w[i]=old-1e-6;double b=traceLoss(w,t);w[i]=old;
        double err=abs(analytic[i]-(a-b)/2e-6);
        if(!isfinite(err)||err>1.e-6)throw runtime_error("BPTT gradient check");
        worst=max(worst,err);
    }
    cout<<"gradient_max_abs_error="<<worst<<" parameters="<<K<<" hidden="<<H<<'\n';
}
Params fit(const Set& train,const Set& valid){
    mt19937 rng(38641);
    Params w{},m{},v{},best{};
    for(auto& a:w)a=uniform_real_distribution<double>(-.35,.35)(rng);
    for(int i=0;i<3*H;i++)w[i*C+C-1]=i<H?-1.:0.;
    gradcheck(w,train.front());
    vector<int> order(train.size());iota(order.begin(),order.end(),0);
    constexpr int batch=6;
    int bestAt=0,epoch=0,step=0;
    double bestLoss=1e100;
    auto start=Clock::now();
    for(;epoch<1200 && epoch-bestAt<200;){
        ++epoch;
        shuffle(order.begin(),order.end(),rng);
        double lr=epoch<=600?.003:epoch<=950?.001:.0003;
        for(int j=0;j<int(train.size());j+=batch){
            Params grad{};
            for(int b=0;b<batch;b++)traceLoss(w,train[order[j+b]],&grad);
            ++step;
            const double bc1=1-pow(.9,step),bc2=1-pow(.999,step);
            for(int i=0;i<K;i++){
                double d=grad[i]/(batch*L);
                m[i]=.9*m[i]+.1*d;v[i]=.999*v[i]+.001*d*d;
                w[i]-=lr*(m[i]/bc1)/(sqrt(v[i]/bc2)+1e-8);
            }
        }
        double mse=0;
        for(auto& t:valid)mse+=traceLoss(w,t);
        mse/=valid.size()*L;
        if(!isfinite(mse))throw runtime_error("Diverged");
        if(mse<bestLoss){bestLoss=mse;bestAt=epoch;best=w;}
    }
    cout<<"fit_seconds="<<chrono::duration<double>(Clock::now()-start).count()
        <<" epochs="<<epoch<<" best_epoch="<<bestAt<<" validation_mse="<<bestLoss<<'\n';
    return best;
}
void score(const Params& w,const Set& test){
    ofstream out("test.csv"),metrics("metrics.csv");
    out.exceptions(ios::failbit|ios::badbit);metrics.exceptions(ios::failbit|ios::badbit);
    out<<setprecision(15)<<"file,frame,fn,ft,pred_fn,pred_ft,reset_fn,reset_ft\n";
    metrics<<setprecision(12)<<"mode,component,n,mae,rmse\n";
    double mae[2][2]{},mse[2][2]{};
    int negative=0,excess=0;
    int signs=0;
    double gap=0,prev=0;
    bool second=false;
    for(auto& t:test){
        Hidden h{};
        for(int j=0;j<L;j++){
            auto& x=t.rows[j];
            Step pred[2];
            forward(w,x.x,h,pred[0]);forward(w,x.x,Hidden{},pred[1]);h=pred[0].h;
            negative+=pred[0].y[0]<0;
            excess+=abs(pred[0].y[1])>x.x[10]*max(0.,pred[0].y[0]);
            if(j==32){
                signs+=pred[0].y[1]*x.y[1]>0;
                if(second)gap+=abs(pred[0].y[1]-prev);
                prev=pred[0].y[1];second=!second;
            }
            out<<t.name<<','<<j<<','<<x.y[0]<<','<<x.y[1];
            for(int b=0;b<2;b++)for(int k=0;k<2;k++){
                double err=pred[b].y[k]-x.y[k];
                if(!isfinite(err))throw runtime_error("Invalid forecast");
                mae[b][k]+=abs(err);mse[b][k]+=err*err;
                out<<','<<pred[b].y[k];
            }
            out<<'\n';
        }
    }
    auto n=L*test.size();
    for(int b=0;b<2;b++)for(int k=0;k<2;k++)
        for(ostream* stream:{static_cast<ostream*>(&metrics),&cout})
            *stream<<(b?"reset":"history")<<','<<(k?"ft":"fn")<<','<<n<<','
                   <<mae[b][k]/n<<','<<sqrt(mse[b][k]/n)<<'\n';
    out.close();metrics.close();
    cout<<"negative_normal="<<negative<<" friction_excess="<<excess<<" frame32_correct_signs="<<signs
        <<" frame32_mean_abs_pair_gap_mN="<<32*gap/(test.size()/2)<<'\n';
    vector<double> ns;
    double sum=0;
    constexpr int repeat=256;
    for(int rep=-1;rep<7;rep++){
        auto start=Clock::now();
        for(int k=0;k<repeat;k++)for(auto& t:test){
            Hidden h{};
            for(auto& x:t.rows){
                Output y=update(w,x.x,h);sum+=y[0]+y[1];
            }
        }
        auto elapsed=chrono::duration<double,nano>(Clock::now()-start).count();
        if(rep>=0)ns.push_back(elapsed/(n*repeat));
    }
    sort(ns.begin(),ns.end());
    cout<<"ns_per_step median="<<ns[3]<<" min="<<ns.front()<<" max="<<ns.back()<<" checksum="<<sum<<'\n';
}
int main(int argc,char** argv)try{
    if(argc>2 || (argc==2 && string(argv[1])!="--replay"))throw runtime_error("Expected no args or --replay");
    cout<<setprecision(12);
    Path data="../reference/data";
    if(argc==1){
        auto w=fit(load(data,"train",36),load(data,"valid",8));
        ofstream out("weights.txt");
        out.exceptions(ios::failbit|ios::badbit);
        out<<setprecision(17);
        for(auto a:w)out<<a<<'\n';
        out.close();
    }
    ifstream file("weights.txt");
    Params frozen;
    for(auto& d:frozen)if(!(file>>d)||!isfinite(d))throw runtime_error("Invalid parameters");
    if(!(file>>ws).eof())throw runtime_error("Wrong model length");
    score(frozen,load(data,"test",8));
    return 0;
}catch(exception& e){cerr<<e.what()<<'\n';return 1;}

