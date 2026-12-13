// Standalone telemetry harness. Reuse Grain's actual runtime State and shaders.
// The archived packer is renamed and never called, so Bed.bin stays unchanged.
#define SIFT_BAKE
#define main archivedGrainPacker
#include "../../Approaches/02-Grain/Grain.cpp"
#undef main
#include <iomanip>
#include <numbers>

namespace {
constexpr int hz=60, frames=210, steps=8, horizon=6, pipeline=3;
static_assert(N==1850398 && hz*steps==480);
struct Stroke {
    const char* name;
    int slats,start,down,sweep,lift,pour,tip;
    float depth,reach,tilt;
};
constexpr Stroke strokes[]={
    {"train05", 5, 6,19,29,23,145,36,.066f,.135f,.14f},
    {"train08", 8,10,16,23,21,151,39,.070f,.143f,.15f},
    {"train11",11, 9,22,32,27,146,35,.067f,.128f,.11f},
    {"train13",13, 4,18,26,24,139,40,.063f,.130f,.10f},
    {"train16",16, 7,20,30,26,149,36,.068f,.141f,.13f},
    {"train18",18,11,17,28,19,153,33,.071f,.146f,.17f},
    {"train21",21, 5,21,25,22,135,36,.066f,.133f,.12f},
    {"train23",23, 8,18,27,25,142,38,.069f,.138f,.16f},
    {"valid09", 9, 8,19,28,22,147,37,.065f,.131f,.13f},
    {"valid15",15,10,20,26,24,141,35,.068f,.136f,.15f},
    {"test12", 12, 7,17,29,21,144,36,.069f,.140f,.11f},
    {"test19", 19, 9,21,27,23,148,38,.067f,.137f,.14f}
};

Pose poseAt(const Stroke& s,int f){
    auto ramp=[f](int start,int n){return clamp(float(f-start)/n,0.f,1.f);};
    float lower=ramp(s.start,s.down), sweep=ramp(s.start+s.down,s.sweep);
    float rise=ramp(s.start+s.down+s.sweep,s.lift), tip=ramp(s.pour,s.tip);
    return {.030f,.092f-s.depth*lower+(.031f+s.depth)*rise,s.reach*(sweep-.5f),
            .22f-(.22f+s.tilt)*rise+(.90f+s.tilt)*tip,-.15f,s.slats};
}

// The GPU never changes a particle radius. Verify this per index on every
// frame so a precomputed sphere mass remains valid for the entire recording.
struct Recorder {
    vector<Grain> bed;
    vector<double> grams;
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> copies[pipeline];
    Path assets;
    explicit Recorder(const Path& data):bed(N),grams(N),assets(data){
        auto raw=readFile(data/"Bed.bin",sizeof(Grain)*N);
        memcpy(bed.data(),raw.data(),raw.size());
        double total=0;
        for(unsigned j=0;j<N;j++){
            double r=bed[j].r;
            if(!(r>0 && r<.002))throw runtime_error("invalid radius");
            grams[j]=1600000.*(4.*numbers::pi/3.)*r*r*r;
            total+=grams[j];
        }
        if(abs(total-8357.80756)>.01)throw runtime_error("unexpected total mass");
        printf("%u grains, initial mass %.8f g\n",N,total);
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"hardware D3D11");
        D3D11_BUFFER_DESC desc={};
        desc.ByteWidth=N*sizeof(Grain);
        desc.Usage=D3D11_USAGE_STAGING;
        desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        for(auto& slot:copies)check(dev->CreateBuffer(&desc,nullptr,&slot),"staging allocation");
    }
    double sample(const Pose& pose,int slot){
        Frame basis=frame(pose);
        D3D11_MAPPED_SUBRESOURCE map={};
        check(ctx->Map(copies[slot].Get(),0,D3D11_MAP_READ,0,&map),"readback");
        auto p=static_cast<const Grain*>(map.pData);
        double held=0;
        for(unsigned j=0;j<N;j++){
            Grain g=p[j];
            if(!(abs(g.x)<=.25001f && abs(g.z)<=.17501f && g.y>=0 && g.y<=.35f && g.r==bed[j].r)){
                ctx->Unmap(copies[slot].Get(),0);
                throw runtime_error("nonfinite or out-of-bounds grain, or changed radius");
            }
            float x=g.x-pose.x,y=g.y-pose.y,z=g.z-pose.z;
            if(abs(x)>.1f || abs(y)>.1f || abs(z)>.1f)continue;
            auto project=[&](Axis a){return x*a.x+y*a.y+z*a.z;};
            if(abs(project(basis.x))>.053f || abs(project(basis.z))>.064f)continue;
            float localY=project(basis.y);
            if(localY>=0 && localY<=.042f)held+=grams[j];
        }
        ctx->Unmap(copies[slot].Get(),0);
        return held;
    }
    void run(const Stroke& s,const Path& dest){
        auto start=chrono::steady_clock::now();
        State sim(dev.Get(),nullptr,bed.data(),assets);
        ctx->UpdateSubresource(sim.buffers[1].Get(),0,nullptr,vector<Grain>(N,{0,0,0,36}).data(),0,0);
        double held[frames]={},peak=0,mae=0,mse=0;
        for(int f=0;f<frames+pipeline-1;f++){
            if(f<frames){
                sim.advance(ctx.Get(),poseAt(s,f),steps);
                ctx->CopyResource(copies[f%pipeline].Get(),sim.buffers[0].Get());
            }
            int k=f-pipeline+1;
            if(k>=0)held[k]=sample(poseAt(s,k),k%pipeline);
        }
        ofstream out(dest/(string(s.name)+".csv"),ios::binary);
        out.exceptions(ios::badbit|ios::failbit);
        out<<"slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held\n"
           <<fixed<<setprecision(8);
        Pose last=poseAt(s,0);
        for(int f=0;f<frames;f++){
            auto p=poseAt(s,f);
            out<<p.slats<<','<<p.y<<','<<p.z<<','<<p.pitch<<','
               <<(p.y-last.y)*hz<<','<<(p.z-last.z)*hz<<','<<(p.pitch-last.pitch)*hz<<','
               <<held[f]<<'\n';
            last=p;
            peak=max(peak,held[f]);
            if(f>=horizon){
                double err=held[f]-held[f-horizon];
                mae+=abs(err);
                mse+=err*err;
            }
        }
        out.close();
        double seconds=chrono::duration<double>(chrono::steady_clock::now()-start).count();
        printf("%s %.3f s, peak %.5f g, persistence MAE %.5f g, RMSE %.5f g\n",
               s.name,seconds,peak,mae/(frames-horizon),sqrt(mse/(frames-horizon)));
        fflush(stdout);
    }
};
}

int main(int argc,char** argv) try{
    if(argc!=3)throw runtime_error("Usage: ExportGrain.exe <02-Grain assets> <output folder>");
    auto start=chrono::steady_clock::now();
    filesystem::create_directories(argv[2]);
    Recorder recorder(argv[1]);
    for(auto& s:strokes)recorder.run(s,argv[2]);
    printf("Total %.3f seconds\n",chrono::duration<double>(chrono::steady_clock::now()-start).count());
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
