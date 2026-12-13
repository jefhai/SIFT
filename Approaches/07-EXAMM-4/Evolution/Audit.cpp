// Post-selection audit of both frozen winners. Only this program reads test cases.
#include "Fitness.h"
#undef ERROR
#include "common/log.hxx"
#include <map>
using Row=array<double,13>;
struct Window {string folder; array<Row,L> rows;};
vector<Window> readExamples(const Path& data){
    ifstream manifest(data/"manifest.csv");
    vector<Window> all;
    string line;
    while(getline(manifest,line)){
        istringstream fields(line);string name,split;
        getline(fields,name,',');getline(fields,split,',');
        if(split!="test")continue;
        ifstream f(data/name/"contacts.csv");
        require(f.good(),"Missing test file");
        getline(f,line);int previous=-1,expected=L;
        while(getline(f,line)){
            replace(line.begin(),line.end(),',',' ');istringstream s(line);
            int id,t;require(bool(s>>id>>t),"Invalid test ID");
            if(t==0){
                require(expected==int(L)&&id!=previous,"Truncated test contact");
                all.emplace_back();all.back().folder=name;previous=id;expected=0;
            }
            require(t==expected++&&id==previous&&t<int(L),"Broken test sequence");
            for(double& v:all.back().rows[t])require(bool(s>>v)&&isfinite(v),"Invalid force data");
        }
        require(expected==int(L),"Incomplete test case");
    }
    require(all.size()>=T,"Insufficient test histories");return all;
}
// Compile the actual deployment entry point as a separate GPU replay.
// The fitness kernel stores scalars directly. This check also covers the
// float3 wrapper, lane order and reset flag used in the simulator.
double verifyExport(fit::Meter& meter,const Path& dest,const string& stage,
                    const string& kernel,int words,const Batch& reference){
    require(words>0&&words<=3,"Unexpected deployment layout");
    string shader=meter.shared;
    student::replaceAll(shader,"float sig(float a){return 1/(1+exp(-a));}",kernel);
    stringstream call;
    call<<"float3 state=0;\n";
    for(int i=0;i<words;i++)call<<"if(frameNo)state["<<i<<"]=history["<<i<<"*count+slot];\n";
    call<<"float2 force=evolvedContact(x,frameNo!=0,state);\n";
    for(int i=0;i<words;i++)call<<"history["<<i<<"*count+slot]=state["<<i<<"];\n";
    student::replaceAll(shader,"/*NETWORK*/",call.str());
    const string name=stage+"-replay";
    ofstream f(dest/(name+".hlsl"),ios::binary);
    f<<"// Deployment parity check\n#define WORDS "<<words<<"\n"<<shader;
    f.close();require(f.good(),"Cannot save export replay");
    auto actual=meter.run(dest,name);
    double worst=0;
    for(size_t i=0;i<actual.size();i++)for(int j=0;j<2;j++)
        worst=max(worst,abs(double(reference[i][j])-actual[i][j]));
    require(worst<.001,"Deployment wrapper parity failed");
    return worst;
}
int main(int argc,char** argv)try{
    require(argc==4,"Audit.exe APPROACH_DIR WINNERS OUTPUT_DIRECTORY");
    const Path root=argv[1],archive=argv[2],dest=argv[3];
    filesystem::create_directories(dest);
    Log::initialize({"audit","--std_message_level","ERROR","--file_message_level","NONE","--output_directory",dest.string()});
    Log::set_id("audit");
    auto examples=readExamples(root/"Data");
    vector<float> x(T*L*11);
    for(unsigned u=0;u<T;u++)for(unsigned t=0;t<L;t++)for(int k=0;k<11;k++)
        x[(t*T+u)*11+k]=float(examples[u*examples.size()/T].rows[t][k]);
    fit::Meter meter(x.data(),root/"Evolution/Structured.hlsl");
    ofstream log(dest/"heldout.csv"),byCase(dest/"families.csv");
    log<<setprecision(10)<<"stage,parameters,state_bytes,rows,normal_mae_mN,shear_mae_mN,normal_rmse_mN,shear_rmse_mN,trajectory,impact_energy,impact_penetration,impact_stability,gains_128,failures_128,settled_56,gpu_us,gpu_error\n";
    byCase<<"stage,folder,rows,normal_mae_mN,shear_mae_mN\n";
    ofstream parity(dest/"deployment.csv");
    parity<<setprecision(10)<<"stage,steps,scalar_comparisons,max_abs_normalized_error\n";
    for(string stage:{"01-Medium","02-Small"}){
        RNN_Genome genome{(archive/stage/"winner.bin").string()};
        student::Contact model{fit::Network(genome)};
        auto& net=model.net;
        student::exportKernel(net,dest/(stage+".hlsl"));
        auto contents=[](Path file){ifstream f(file,ios::binary);return string(istreambuf_iterator<char>(f),{});};
        require(contents(dest/(stage+".hlsl"))==contents(archive/stage/"Genome.hlsl"),"Stale HLSL export");
        Batch check;
        double n=0,t=0,nn=0,tt=0;
        size_t index=0;
        map<string,array<double,3>> sums;
        for(auto& ep:examples){
            auto& accum=sums[ep.folder];
            model.reset();
            unsigned tick=0;
            for(auto& row:ep.rows){
                auto v=student::decodeForce(row.data(),net.step(row.data()));
                const double en=32.*abs(row[11]-v.fn),et=32.*abs(row[12]-v.ft);
                n+=en;t+=et;nn+=en*en;tt+=et*et;
                accum[0]++;accum[1]+=en;accum[2]+=et;
                for(unsigned i=0;i<T;++i)if(index==i*examples.size()/T)check[tick*T+i]={float(v.fn),float(v.ft)};
                ++tick;
            }
            ++index;
        }
        for(auto& [key,v]:sums)byCase<<stage<<','<<key<<','<<v[0]<<','<<v[1]/v[0]<<','<<v[2]/v[0]<<'\n';
        auto imp=fit::evaluate(model,1);
        int settled=0;
        for(int i=0;i<56;i++)settled+=rest::axial::simulate(rest::axial::Pair(i,2),model).settled;
        const auto gpu=meter.measure(net,check,7);
        require(gpu.drift<.001,"Held-out GPU parity failed");
        auto diff=verifyExport(meter,dest,stage,contents(archive/stage/"Genome.hlsl"),net.stateWords,check);
        parity<<stage<<','<<T*L<<','<<T*L*2<<','<<diff<<'\n';
        require(parity.good(),"Parity write failed");
        const double size=examples.size()*L;
        log<<stage<<','<<net.parameters<<','<<4*net.stateWords<<','<<size<<','<<n/size<<','<<t/size<<','<<sqrt(nn/size)
           <<','<<sqrt(tt/size)<<','<<student::trajectory(model,1)<<','<<imp.energy<<','<<imp.penetration<<','<<imp.stability
           <<','<<imp.gains<<','<<imp.failures<<','<<settled<<','<<gpu.us<<','<<gpu.drift<<'\n';
        cout<<stage<<" verified "<<size<<" samples and "<<net.parameters<<" parameters, GPU "<<gpu.us<<" us"<<endl;
    }
    require(log.good()&&byCase.good(),"Audit write failed");
    Log::release_id("audit");return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
