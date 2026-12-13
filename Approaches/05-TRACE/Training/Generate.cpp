// Sample the analytical 2 us DEM reference, preserving grain identities.
#define main dense3d_uninvoked_main
#include "../../04-EXAMM-2/Dense3D/Reference.cpp"
#undef main
#include <iostream>

int main(int argc,char** argv)try{
    using namespace dense;
    using namespace std;
    check(argc==2,"Usage: Generate.exe OUTPUT_DIRECTORY");
    controls();
    filesystem::path dir(argv[1]);
    check(filesystem::create_directories(dir),"Choose a new data directory");
    constexpr int scenes=24, frames=32;
    ofstream out(dir/"packs.bin",ios::binary);
    out.exceptions(ios::failbit|ios::badbit);
    for(int id=0;id<scenes;++id){
        unsigned seed=88001+271*id;
        Experiment world(pour(seed),false);
        // Different horizontal origin and orientation in the tray for each pour.
        mt19937 rng(seed+437);
        auto u=[&](){return (rng()>>8)/16777216.;};
        double angle=2*pi*u(),s=sin(angle),c=cos(angle);
        double x0=.43*(u()-.5),z0=.28*(u()-.5);
        // Alternate 480 and 960 Hz. Interpolate between the two surrounding
        // 2 us updates so targets have the exact requested time interval.
        const int hz=id%2?960:480;
        const double start=(id%4<2?.031:.044)+u()*.004;
        int tick=0;
        auto prev=world.a;
        for(int f=0;f<=frames;++f){
            double time=start+double(f)/hz;
            while(tick*dt<time){
                prev=world.a;
                world.tick(tick++);
            }
            double frac=std::clamp((time-(tick-1)*dt)/dt,0.,1.);
            for(int i=0;i<N;++i){
                auto& b=world.a[i];
                V p=prev[i].p*(1-frac)+b.p*frac-V{width*.5,0,depth*.5};
                V v=prev[i].v*(1-frac)+b.v*frac;
                double state[]={x0+c*p.x-s*p.z,p.y,z0+s*p.x+c*p.z,
                                c*v.x-s*v.z,v.y,s*v.x+c*v.z,b.r};
                out.write(reinterpret_cast<const char*>(state),sizeof(state));
            }
        }
    }
    cout<<"Generated "<<scenes<<" packs x "<<frames+1<<" frames x "<<N<<" grains"<<endl;
    return 0;
}catch(const std::exception& e){fprintf(stderr,"Generation failed: %s\n",e.what());return 1;}
