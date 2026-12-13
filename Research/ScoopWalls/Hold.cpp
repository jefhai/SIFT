// Replay a loaded scoop, then track the same grains while the tool is still.
#define wmain archived_benchmark_main
#include "../../Approaches/05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#include <unordered_map>
using namespace std;
struct Module {
    using Release=void(*)(void*);
    using Draw=void(__stdcall*)(int,void*);
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> dll;
    void* (*queue)(void*,const Pose*,int);
    Draw draw;
    unique_ptr<void,Release> scene;
    template<class T> T get(const char *name){
        auto p=GetProcAddress(dll.get(),name);require(p!=nullptr,name);return reinterpret_cast<T>(p);
    }
    Module(const Path& dir,string name,GPU& gpu):
        dll(LoadLibraryW((dir/(name+".dll")).c_str()),FreeLibrary),scene(nullptr,nullptr){
        require(dll!=nullptr,"DLL");
        using Open=void*(*)(ID3D11Buffer*,const wchar_t*);
        queue=get<decltype(queue)>("Queue");
        draw=reinterpret_cast<Draw>(get<void*(*)()>("Callback")());
        scene={get<Open>("Open")(gpu.output.Get(),dir.c_str()),get<Release>("Destroy")};
        require(scene&&draw,"Open");
    }
    void step(Pose p,int n){draw(1,queue(scene.get(),&p,n));}
};
struct Track {
    int first=0,last=0,samples=0;
    double y=0,z=0,finalY=0,finalZ=0,r=0,x=0;
};
void track(GPU& gpu,const Path& base,string name,int index,ostream& out,int slats){
    Module api(base,name,gpu);
    vector<Grain> grains(N);
    vector<Track> rail(N),side(N);
    auto scoop=[&](int step){
        Pose p=motion(0,min(99,step));
        float u=clamp((step-73)/26.f,0.f,1.f);
        p.y+=.001f*u;p.pitch-=.02f*u;p.slats=slats;
        return p;
    };
    api.step(scoop(0),0);
    // Standard lift, ending at the interactive release pose. Never tip.
    for(int step=0;step<=99;step++)api.step(scoop(step),8);
    const auto p=scoop(99);
    const double c=cos(p.pitch),s=sin(p.pitch),cy=cos(p.yaw),sy=sin(p.yaw);
    cout<<name<<" held y="<<p.y<<" pitch="<<p.pitch<<endl;
    int samples=0;
    for(int f=0;f<=180;f++){
        if(f)api.step(p,8);
        if(f<30||f%3)continue;
        ++samples;
        gpu.read(grains);
        for(unsigned i=0;i<N;i++){
            const Grain& a=grains[i];
            if(a.y<.109f)continue;
            double dx=1000.*(a.x-p.x),dy=1000.*(a.y-p.y),dz=1000.*(a.z-p.z);
            double x=cy*dx-sy*dz,y=dy*c+s*(sy*dx+cy*dz),z=-s*dy+c*(sy*dx+cy*dz);
            double r=1000.*a.r,h=24.-.28125*z;
            if(abs(z)>57.||abs(x)<50.||abs(x)>58.)continue;
            bool on=abs(abs(x)-54.5)<1.45 && abs(y-h-r)<.14;
            bool along=abs(abs(x)+r-53.)<.12 && y>=r && y<h-.1;
            if(!on && !along)continue;
            auto& t=(on?rail:side)[i];
            if(t.samples==0){t.y=a.y*1000.;t.z=z;t.first=f;t.r=r;t.x=x;}
            t.finalY=a.y*1000.;t.finalZ=z;t.last=f;t.samples++;
        }
    }
    for(int type=0;type<2;type++){
        int stayed=0,rise=0,fall=0;
        double minimum=1e9,maximum=-1e9;
        for(unsigned i=0;i<N;i++){
            auto& t=(type?side:rail)[i];
            if(t.samples!=samples)continue;
            ++stayed;
            double dy=t.finalY-t.y,dz=t.finalZ-t.z;
            maximum=max(maximum,dy);minimum=min(minimum,dy);
            rise+=dy>.25;fall+=dy<-.25;
            out<<name<<','<<index<<','<<slats<<','<<(type?"inside":"rim")<<','<<i<<','<<t.r<<','<<t.x<<','<<t.y<<','<<t.z<<','<<dy<<','<<dz<<'\n';
        }
        cout<<name<<" "<<(type?"inside":"rim")<<" tracked "<<stayed<<" rise "<<rise<<" fall "<<fall;
        if(stayed)cout<<" range "<<minimum<<" to "<<maximum<<" mm";
        cout<<endl;
        out.flush();
    }
}
int main(int argc,char** argv)try{
    if(argc<3)throw runtime_error("Hold.exe APPROACHES NEW.csv [SLATS] [FIRST] [LAST]");
    auto root=filesystem::absolute(argv[1]);
    require(!filesystem::exists(argv[2]),"Use a fresh path");
    ofstream out(argv[2]);out.exceptions(ios::badbit|ios::failbit);
    out<<setprecision(10)<<"model,index,slats,zone,id,r_mm,x_mm,y_start_mm,z_start_mm,world_dy_mm,local_dz_mm\n";
    GPU gpu;
    string folders[]={"02-Grain","03-EXAMM","04-EXAMM-2","05-TRACE","06-EXAMM-3"};
    string names[]={"Grain","EXAMM","EXAMM2","TRACE","EXAMM3"};
    int slats=argc>3?stoi(argv[3]):12,start=argc>4?stoi(argv[4]):2,end=argc>5?stoi(argv[5]):6;
    require(start>=2&&start<=end&&end<=6&&slats>=5&&slats<=23,"Bad case");
    for(int i=start;i<=end;i++)track(gpu,root/folders[i-2],names[i-2],i,out,slats);
    return 0;
}catch(const exception&e){cerr<<e.what()<<endl;return 1;}
