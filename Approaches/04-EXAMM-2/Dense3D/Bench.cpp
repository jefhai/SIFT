// Native full-bed experiment. Uses the actual EXAMM - 2 dispatch loop,
// occupancy model, bed and five CSOs. Only the spin arms replace Solve.
#include "../EXAMM2.cpp"
#include "Layout.h"
#include <array>
#include <iomanip>
#include <iostream>
#include <thread>
#include <cstring>
#include <numeric>
#include <unordered_map>
#include <unordered_set>
#include "Trace.h"

namespace {
using Clock=std::chrono::steady_clock;
constexpr UINT bytes=N*16;
constexpr UINT traceBytes=TRACE_ROWS*16;
static_assert(DENSE_ROWS(N)==cacheRows);
constexpr const char* modes[]={"baseline","spin","project","reset"};
constexpr const char* paths[]={"straight","tilt","reverse"};
Path captureDir;
void require(bool ok,const char* why){if(!ok)throw runtime_error(why);}
struct GPU {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> reads[3],scratch;
    ComPtr<ID3D11Query> q[3];
    ComPtr<ID3D11ComputeShader> variants[5][2];
    GPU(const Path& shipped){
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"D3D11 device");
        for(int i=0;i<3;i++){
            D3D11_QUERY_DESC d{i?D3D11_QUERY_TIMESTAMP:D3D11_QUERY_TIMESTAMP_DISJOINT,0};
            check(dev->CreateQuery(&d,&q[i]),"GPU query");
        }
        D3D11_BUFFER_DESC d{};d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        d.ByteWidth=bytes;
        for(auto& b:reads)check(dev->CreateBuffer(&d,nullptr,&b),"Readback");
        d.ByteWidth=traceBytes;check(dev->CreateBuffer(&d,nullptr,&scratch),"Trace readback");
        // Verify that the extra experiments do not change shipped kernels.
        compile(0,0,shipped);
        compile(0,1,shipped);
    }
    void compile(int mode,int entry,const Path& folder){
        if(variants[mode][entry])return;
        D3D_SHADER_MACRO defs[]={{"SIFT_DENSE3D","1"},{mode==4?"SIFT_TRACE":mode==3?"SIFT_RESET_MEMORY":mode==2?"SIFT_PROJECT_ONLY":nullptr,"1"},{nullptr,nullptr}};
        ComPtr<ID3DBlob> shader,err;
        const char* name=entry?"Solve":"Predict";
        auto hr=D3DCompileFromFile(L"../Contacts.hlsl",mode?defs:nullptr,D3D_COMPILE_STANDARD_FILE_INCLUDE,
                        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&shader,&err);
        if(err)cerr<<static_cast<const char*>(err->GetBufferPointer())<<endl;
        check(hr,"CSO compilation");
        if(!mode){
            auto old=readFile(folder/(string(name)+".cso"));
            require(old.size()==shader->GetBufferSize() && !memcmp(old.data(),shader->GetBufferPointer(),old.size()),"Shipped CSO changed");
        }
        check(dev->CreateComputeShader(shader->GetBufferPointer(),shader->GetBufferSize(),nullptr,&variants[mode][entry]),"Create kernel");
    }
    void setup(State& w,int mode,const Path& folder){
        if(!mode)return;
        for(int e=0;e<2;e++)compile(mode,e,folder);
        w.predict=variants[mode][0];w.solve=variants[mode][1];
        D3D11_BUFFER_DESC d{};w.histories->GetDesc(&d);
        w.historyView.Reset();w.histories.Reset();
        d.ByteWidth=(TRACE_BASE(N)+(mode==4?TRACE_ROWS+1:0))*16;
        check(dev->CreateBuffer(&d,nullptr,&w.histories),"Spin buffer");
        check(dev->CreateUnorderedAccessView(w.histories.Get(),nullptr,&w.historyView),"Spin UAV");
    }
    template<class T>T wait(int i){
        auto until=Clock::now()+chrono::seconds(15);
        T out{};
        while(true){
            auto hr=ctx->GetData(q[i].Get(),&out,sizeof out,0);
            if(hr==S_OK)return out;
            check(hr,"Timer read");require(Clock::now()<until,"GPU timeout");this_thread::yield();
        }
    }
    double advance(State& w,Pose p){
        ctx->Begin(q[0].Get());ctx->End(q[1].Get());
        w.advance(ctx.Get(),p,8);
        ctx->End(q[2].Get());ctx->End(q[0].Get());
        const auto span=wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
        auto a=wait<UINT64>(1),b=wait<UINT64>(2);
        require(!span.Disjoint&&b>a&&span.Frequency>0,"Invalid GPU timestamps");
        // Use the same one-frame controller latency in every arm.
        w.consume(ctx.Get());
        return 1e3*(b-a)/span.Frequency;
    }
    void copyRegion(ID3D11Buffer* dest,State& w,UINT row,UINT size){
        D3D11_BOX box{16u*row,0,0,16u*row+size,1,1};
        ctx->CopySubresourceRegion(dest,0,0,0,0,w.histories.Get(),0,&box);
    }
    void read(ID3D11Buffer* buffer,void* out,size_t n){
        D3D11_MAPPED_SUBRESOURCE m{};
        check(ctx->Map(buffer,0,D3D11_MAP_READ,0,&m),"Read GPU state");
        memcpy(out,m.pData,n);ctx->Unmap(buffer,0);
    }
};
Pose motion(int path,int f){
    auto ramp=[=](int a,int b){return clamp(float(f-a)/(b-a),0.f,1.f);};
    float down=ramp(17,41),sweep=ramp(41,73),lift=ramp(73,99),tip=ramp(123,164);
    float side=path==1?-.078f:path==2?-.015f:.085f;
    float u=path==2?-1.f:1.f;
    float y=.092f-.067f*down-.007f*sweep+.107f*lift;
    float pitch=.22f-.12f*sweep-.19f*lift+1.14f*tip;
    float yaw=path==1?.36f-.73f*sweep+.25f*lift:-.15f;
    if(path==2)yaw+=3.14159265f;
    return {side+(path==1?.044f:-.019f)*sweep,y,u*(.012f-.062f*down+.10f*sweep),pitch,yaw,12};
}
double sq(double a){return a*a;}
double norm(const Grain& a){return sq(a.x)+sq(a.y)+sq(a.z);}
double dist(const Grain& a,const Grain& b){return sq(a.x-b.x)+sq(a.y-b.y)+sq(a.z-b.z);}
struct Samples {
    vector<Grain> p,v,omega,previous,release;
    Samples():p(N),v(N),omega(N),previous(N),release(N){}
    void snapshot(GPU& gpu,State& w,const vector<Grain>& bed,int mode,int frame,ostream& csv){
        for(int i=0;i<2;i++)gpu.ctx->CopyResource(gpu.reads[i].Get(),w.buffers[i].Get());
        if(mode)gpu.copyRegion(gpu.reads[2].Get(),w,OMEGA_BASE(N,unsigned((w.tick-1)&1)),bytes);
        gpu.read(gpu.reads[0].Get(),p.data(),bytes);gpu.read(gpu.reads[1].Get(),v.data(),bytes);
        if(mode)gpu.read(gpu.reads[2].Get(),omega.data(),bytes);
        int high=0,awake=0,spin=0,bad=0,moved=0;
        double mass=0,mean=0,com=0,top=0,tr=0,rot=0,rim=0,peak=0,step=0,hold=0;
        for(unsigned i=0;i<N;i++){
            auto a=p[i],b=v[i];double r=a.r;
            double m=1600.*4.*3.141592653589793/3*r*r*r;
            double vv=norm(b),ww=norm(omega[i]);
            require(isfinite(vv+ww+b.r)&&abs(a.x)<.252&&abs(a.z)<.177&&a.y>=0&&a.y<.5&&a.r==bed[i].r,"Invalid particle");
            mass+=m;mean+=a.y;com+=a.y*m;top=max(top,double(a.y));
            high+=a.y>.075f;awake+=b.r<20;spin+=ww>1e-6;bad+=b.r>=20&&ww!=0;
            tr+=.5*m*vv;rot+=.2*m*r*r*ww;rim+=ww*r*r;peak=max(peak,ww);
            double ds=dist(a,previous[i]);step+=ds;moved+=ds>1e-8;
            if(frame>184)hold+=dist(a,release[i]);
        }
        if(frame==184)release=p;
        p.swap(previous);
        csv<<N<<','<<mass<<','<<mean*1e3/N<<','<<com*1e3/mass<<','<<top*1e3<<','<<high<<','<<awake<<','<<spin<<','<<bad
           <<','<<tr*1e3<<','<<rot*1e3<<','<<1e3*sqrt(rim/N)<<','<<sqrt(peak)<<','<<1e3*sqrt(step/N)<<','<<moved<<','<<1e3*sqrt(hold/N);
    }
};

void run(GPU& gpu,const vector<Grain>& bed,const Path& folder,int mode,int path,int repeat,ostream& csv){
    const string label=string(mode==4?"trace":modes[mode])+"-"+paths[path]+"-"+to_string(repeat);
    State w(gpu.dev.Get(),nullptr,bed.data(),folder);
    gpu.setup(w,mode,folder);
    Samples samples;samples.previous=bed;
    w.advance(gpu.ctx.Get(),motion(path,0),0);
    Trace trace;
    if(mode==4)trace.begin(gpu.ctx.Get(),w,bed,motion(path,55),paths[path]);
    uint64_t eval=0,kept=0,slid=0,overflow=0;
    double span=0,total=0;
    for(int f=1;f<=244;f++){
        double ms=gpu.advance(w,motion(path,f-1));
        span+=ms;total+=ms;
        require(w.observations==unsigned(f)&&w.skipped==0,"Missing controller sample");
        auto stats=w.latest;
        eval+=stats.evaluations;kept+=stats.retained;slid+=stats.sliding;overflow+=stats.overflow;
        if(mode==4){
            gpu.copyRegion(gpu.scratch.Get(),w,TRACE_BASE(N)+1,traceBytes);
            gpu.read(gpu.scratch.Get(),trace.data.data(),traceBytes);
            trace.inspect(f,csv);
        }else if(f==12||f==42||f==74||f==101||f==164||f==184||f==243||f==244){
            csv<<label<<','<<modes[mode]<<','<<paths[path]<<','<<repeat<<','<<f<<',';
            samples.snapshot(gpu,w,bed,mode,f,csv);
            // Diagnostic snapshots are taken after all position projections.
            // They do not feed the solver and file I/O is outside GPU queries.
            if(!captureDir.empty() && !path && repeat==1 && (f==74||f==101||f==184||f==244)){
                auto name=captureDir/(string(modes[mode])+"-"+to_string(f)+".bin");
                require(!filesystem::exists(name),"Snapshot exists");
                ofstream image(name,ios::binary);
                image.exceptions(ios::badbit|ios::failbit);
                image.write(reinterpret_cast<const char*>(samples.previous.data()),bytes);
            }
            csv<<','<<eval<<','<<kept<<','<<slid<<','<<overflow<<','<<span<<endl;
            span=0;eval=kept=slid=overflow=0;
        }
    }
    cout<<label<<" GPU ms "<<total<<endl;
    if(mode==4)trace.finish();
}
}
int main(int argc,char** argv)try{
    require(argc==5||argc==6,"Bench.exe APPROACHES DEST REPEATS PATH_COUNT [SNAPSHOT_DIR], 0 repeats selects tracing");
    if(argc==6){captureDir=argv[5];filesystem::create_directories(captureDir);}
    Path folder=Path(argv[1])/"04-EXAMM-2",dest=argv[2];
    const int reps=stoi(argv[3]),pathsN=stoi(argv[4]);
    require(reps>=0&&reps<=20&&pathsN>=1&&pathsN<=3,"Bad dimensions");
    auto raw=readFile(folder/"Bed.bin",bytes);
    vector<Grain> bed(N);memcpy(bed.data(),raw.data(),bytes);
    GPU gpu(folder);
    for(int mode=1;mode<=4;++mode)for(int e=0;e<2;e++)gpu.compile(mode,e,folder);
    filesystem::create_directories(dest);
    auto file=dest/(reps?"frames.csv":"trace.csv");
    require(!filesystem::exists(file),"Choose a fresh output directory");
    ofstream csv(file);csv.exceptions(ios::badbit|ios::failbit);csv<<setprecision(13);
    if(!reps){
        Trace::header(csv);
        for(int p=0;p<pathsN;p++)run(gpu,bed,folder,4,p,1,csv);
    }else{
        csv<<"run,mode,path,repeat,frame,grains,mass_kg,mean_mm,com_mm,top_mm,above75,awake,spinning,sleep_spin,trans_mJ,rot_mJ,rim_rms_mm_s,max_omega,step_rms_mm,step_over_01,hold_rms_mm,evaluations,retained,sliding,overflow,gpu_ms\n";
        for(int r=1;r<=reps;r++)for(int p=0;p<pathsN;p++)for(int j=0;j<4;j++)
            run(gpu,bed,folder,(j+p+r-1)%4,p,r,csv);
    }
    return 0;
}catch(const exception& e){cerr<<"Bench: "<<e.what()<<endl;return 1;}
