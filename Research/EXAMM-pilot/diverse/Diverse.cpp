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
// Split, slat count and motion type are fixed before simulation. Each
// trajectory gets its own deterministic RNG stream, independent of GPU output.
enum Move { Drain, Shake, Reverse, Flick, Redig, Skim };
const char* names[]={"drain","shake","reverse","flick","redig","skim"};
struct Stroke {
    string name;
    unsigned seed;
    int slats;
    Move move;
    Pose poses[frames]{};
    Stroke(string tag,unsigned key,int bars,Move m):name(tag),seed(key),slats(bars),move(m){
        mt19937 rng(seed);
        auto U=[&](float lo,float hi){ return lo+(hi-lo)*(rng()>>8)*(1.f/16777216.f); };
        auto duration=[&](int lo,int hi){ return lo+int(rng()%unsigned(hi-lo+1)); };
        const float yaw=U(-.36f,.36f), x=U(-.078f,.078f), z=U(-.071f,-.012f);
        const float deep=U(.013f,.033f), pitch=U(.065f,.275f);
        const float high=U(.095f,.157f), level=U(-.23f,.015f);
        const float side=U(-.038f,.038f), end=U(.026f,.068f);
        Pose p{x,U(.085f,.118f),z,U(.07f,.31f),yaw,bars};
        int f=0;
        auto run=[&](int n,float tx,float ty,float tz,float angle,float speed,bool shake=false){
            for(int k=0;k<n && f<frames;k++){
                float t=k/float(hz);
                float dx=tx-p.x+(shake?.009f*sin(33*t):0);
                float dz=tz-p.z+(shake?.004f*sin(24*t):0);
                float scale=min(1.f,speed/(hz*max(1e-9f,hypot(dx,dz))));
                p.x=clamp(p.x+scale*dx,-.13f,.13f);
                p.z=clamp(p.z+scale*dz,-.072f,.072f);
                p.pitch+=clamp(angle-p.pitch,-1.77f/hz,1.77f/hz);
                float floor=.0045f+.064f*abs(sin(p.pitch));
                p.y=max(floor,p.y+clamp(ty-p.y,-.258f/hz,.258f/hz));
                poses[f++]=p;
            }
        };
        auto wait=[&](int n){run(n,p.x,p.y,p.z,p.pitch,0);};
        wait(duration(5,17));
        // Enter at variable angles and cut with a mid-sweep speed change.
        run(duration(18,27),x,deep,z,pitch,.20f);
        int first=move==Flick?duration(3,8):duration(11,21);
        run(first,x+side,deep,end,pitch,U(.13f,.284f));
        if(move==Reverse || move==Skim){
            wait(duration(3,13));
            float target=move==Reverse?z-.012f:end;
            run(duration(9,22),x-side,move==Skim?U(.040f,.066f):deep+.002f,
                target,U(-.04f,.21f),U(.18f,.287f));
        }
        if(move!=Flick)run(duration(12,26),x+side,deep,end,U(.055f,.185f),U(.145f,.286f));
        float liftX=p.x,liftZ=p.z;
        run(duration(26,36),liftX,high,liftZ,level,.235f);
        if(move==Redig){
            float px=U(-.058f,.058f),pz=U(-.061f,-.015f);
            run(duration(18,25),px,high,pz,U(.32f,.76f),.265f);
            run(28,px,deep+.003f,pz,pitch,.27f);
            run(duration(12,20),px+side,deep,end,.11f,.28f);
            liftX=p.x;liftZ=p.z;
            run(30,liftX,high,liftZ,level,.24f);
        } else if(move==Shake){
            run(duration(24,62),liftX,high,liftZ,level,.288f,true);
        } else if(move==Flick){
            wait(duration(1,6));
            run(duration(16,29),liftX,high,liftZ,.87f,.25f);
            run(duration(22,35),liftX-side,high,liftZ-.035f,level,.23f);
            liftX=p.x;liftZ=p.z;
            run(duration(20,36),liftX,high,liftZ,level,.28f,true);
        } else if(move==Drain){
            wait(duration(66,107));
        } else {
            wait(duration(6,16));
            run(duration(12,28),x,high+.014f,z,level-.045f,U(.13f,.274f));
            liftX=p.x;liftZ=p.z;
        }
        run(duration(28,45),liftX,high,liftZ,U(.69f,1.07f),.19f);
        wait(frames);
    }
};
const vector<Stroke> strokes={
    {"train01",45019,5,Drain},     {"train02",45083,17,Shake},
    {"train03",45113,8,Reverse},   {"train04",45179,19,Flick},
    {"train05",45233,13,Redig},    {"train06",45289,21,Skim},
    {"train07",45317,14,Drain},    {"train08",45377,7,Shake},
    {"train09",45413,23,Reverse},  {"train10",45481,10,Flick},
    {"train11",45533,18,Redig},    {"train12",45589,11,Skim},
    {"train13",45631,22,Drain},    {"train14",45691,15,Shake},
    {"train15",45751,12,Reverse},  {"train16",45779,6,Flick},
    {"train17",45821,20,Redig},    {"train18",45887,16,Skim},
    {"train19",45943,9,Drain},     {"train20",45989,22,Shake},
    {"train21",46049,16,Reverse},  {"train22",46133,8,Redig},
    {"valid01",61211,7,Skim},      {"valid02",61283,20,Flick},
    {"valid03",61357,15,Redig},    {"valid04",61417,11,Shake},
    {"blind01",79139,12,Shake},    {"blind02",79231,18,Reverse},
    {"blind03",79319,14,Flick},    {"blind04",79423,21,Redig}
};
Pose poseAt(const Stroke& s,int f){return s.poses[f];}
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
    printf("%s seed %u slats %d motion %s yaw %.8f X %.8f speeds %.7f %.7f %.7f\n",s.name.c_str(),s.seed,s.slats,names[s.move],prev.yaw,s.poses[0].x,horizontal,vertical,angular);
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
        if(s.name.starts_with("blind"))printf("%s %.3f s, sealed evaluation\n",s.name.c_str(),seconds);
        else printf("%s %.3f s, peak %.5f g, persistence MAE %.5f g, RMSE %.5f g\n",
               s.name.c_str(),seconds,peak,mae/(frames-horizon),sqrt(mse/(frames-horizon)));
        fflush(stdout);
    }
};
}

int main(int argc,char** argv) try{
    if(argc!=3)throw runtime_error("Usage: Diverse.exe <02-Grain assets> <output folder>");
    auto start=chrono::steady_clock::now();
    filesystem::create_directories(argv[2]);
    for(auto& s:strokes)validateMotion(s);
    Recorder recorder(argv[1]);
    for(auto& s:strokes)recorder.run(s,argv[2]);
    printf("Total %.3f seconds\n",chrono::duration<double>(chrono::steady_clock::now()-start).count());
    return 0;
}catch(exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
