// Standalone telemetry harness. Reuse Grain's actual runtime State and shaders.
// The archived packer is renamed and never called, so Bed.bin stays unchanged.
#define SIFT_BAKE
#define main archivedGrainPacker
#include "../../../Approaches/02-Grain/Grain.cpp"
#undef main
#include <iomanip>
#include <numbers>

namespace {
constexpr int hz=60, frames=240, steps=8, horizon=6, pipeline=3;
static_assert(N==1850398 && hz*steps==480);
// Held-out movement challenges. Interpolate keyframes, then add controlled
// transverse and longitudinal oscillations during the two shaking trials.
struct Key { int f; float x,y,z,pitch; };
struct Stroke {
    const char* name;
    int slats;
    float yaw;
    int shakeBegin, shakeEnd;
    vector<Key> keys;
};
const Stroke strokes[]={
    {"drain07",7,-.15f,0,0,{
        {0,.030f,.092f,-.064f,.22f},{11,.030f,.092f,-.064f,.22f},
        {29,.030f,.022f,-.064f,.21f},{59,.030f,.022f,.062f,.21f},
        {85,.030f,.126f,.062f,-.11f},{239,.030f,.126f,.062f,-.11f}}},
    {"shake14",14,-.15f,92,183,{
        {0,.030f,.092f,-.061f,.22f},{12,.030f,.092f,-.061f,.22f},
        {31,.030f,.022f,-.061f,.21f},{61,.030f,.022f,.058f,.21f},
        {87,.030f,.126f,.058f,-.11f},{186,.030f,.126f,.058f,-.11f},
        {226,.030f,.126f,.058f,1.03f},{239,.030f,.126f,.058f,1.03f}}},
    {"shake20",20,.18f,101,168,{
        {0,-.051f,.092f,-.063f,.22f},{9,-.051f,.092f,-.063f,.22f},
        {33,-.051f,.026f,-.063f,.17f},{69,-.029f,.023f,.057f,.17f},
        {96,-.029f,.128f,.057f,-.075f},{173,-.029f,.128f,.057f,-.075f},
        {199,-.029f,.128f,.057f,.615f},{226,-.029f,.128f,.057f,-.075f}}},
    {"manual10",10,-.15f,0,0,{
        {0,-.08f,.092f,-.064f,.22f},{9,-.08f,.092f,-.064f,.22f},
        {37,-.08f,.025f,-.064f,.15f},{62,-.063f,.027f,.019f,.085f},
        {74,-.063f,.027f,.019f,.085f},{95,-.011f,.032f,-.027f,.16f},
        {121,.025f,.023f,.057f,.12f},{151,.037f,.130f,.052f,-.18f},
        {174,.096f,.125f,.019f,-.12f},{218,.096f,.125f,.019f,.91f}}},
    {"quick17",17,-.15f,0,0,{
        {0,.087f,.092f,-.013f,.22f},{11,.087f,.092f,-.013f,.22f},
        {28,.087f,.022f,-.013f,.21f},{33,.087f,.022f,.008f,.21f},
        {58,.087f,.126f,.008f,-.11f},{64,.087f,.126f,.008f,-.11f},
        {103,.087f,.126f,.008f,1.03f},{117,.087f,.126f,.008f,1.03f},
        {156,.087f,.126f,.008f,-.11f},{194,.003f,.114f,-.048f,-.11f}}},
    {"double22",22,.08f,0,0,{
        {0,-.056f,.092f,-.047f,.22f},{8,-.056f,.092f,-.047f,.22f},
        {25,-.056f,.022f,-.047f,.21f},{38,-.056f,.022f,.012f,.21f},
        {63,-.056f,.126f,.012f,-.11f},{91,-.041f,.126f,.012f,.69f},
        {108,-.018f,.126f,-.04f,.21f},{133,-.018f,.022f,-.04f,.21f},
        {150,.008f,.022f,.032f,.21f},{175,.008f,.126f,.032f,-.11f},
        {215,.008f,.126f,.032f,1.03f}}}
};
Pose poseAt(const Stroke& s,int f) {
    auto pose=[&](Key k){return Pose{k.x,k.y,k.z,k.pitch,s.yaw,s.slats};};
    Pose p=pose(s.keys.back());
    for(size_t i=1;i<s.keys.size();++i){
        Key a=s.keys[i-1],b=s.keys[i];
        if(f<=b.f){p=mix(pose(a),pose(b),float(f-a.f)/(b.f-a.f));break;}
    }
    if(s.shakeEnd && f>=s.shakeBegin && f<=s.shakeEnd){
        // Apply the player's 33 and 24 rad/s oscillations with softly ramped
        // 7.5 and 3.5 mm amplitudes, staying under its planar velocity limit.
        float t=(f-s.shakeBegin)/float(hz);
        float gain=min(1.f,min(f-s.shakeBegin,s.shakeEnd-f)/10.f);
        p.x+=gain*.0075f*sin(33*t);
        p.z+=gain*.0035f*sin(24*t);
    }
    return p;
}
void validateMotion(const Stroke& s){
    float horizontal=0,vertical=0,angular=0;
    Pose prev=poseAt(s,0);
    for(int i=0;i<frames;++i){
        auto p=poseAt(s,i);
        horizontal=max(horizontal,hz*hypot(p.x-prev.x,p.z-prev.z));
        vertical=max(vertical,hz*abs(p.y-prev.y));
        angular=max(angular,hz*abs(p.pitch-prev.pitch));
        float c=abs(cos(p.yaw)),d=abs(sin(p.yaw));
        if(abs(p.x)>.245f-.057f*c-.076f*d || abs(p.z)>.171f-.057f*d-.076f*c ||
           p.y<.004f+.064f*abs(sin(p.pitch)) || p.y>.188f ||
           p.pitch<-.38f || p.pitch>1.22f)throw runtime_error("pose bounds");
        prev=p;
    }
    if(horizontal>.29f || vertical>.26f || angular>1.78f)throw runtime_error("speed bounds");
    printf("%s peak speeds %.7f %.7f %.7f\n",s.name,horizontal,vertical,angular);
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
    if(argc!=3)throw runtime_error("Usage: Challenge.exe <02-Grain assets> <output folder>");
    auto start=chrono::steady_clock::now();
    filesystem::create_directories(argv[2]);
    for(auto& s:strokes)validateMotion(s);
    Recorder recorder(argv[1]);
    for(auto& s:strokes)recorder.run(s,argv[2]);
    printf("Total %.3f seconds\n",chrono::duration<double>(chrono::steady_clock::now()-start).count());
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
