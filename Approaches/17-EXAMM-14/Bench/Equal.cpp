// The measured binaries, shaders and input bed are copied to new private paths.
// Compile against the local solver list but never load a development-only solver.
#define SIFT_TRIAL_LIBRARY
#include "../Bench/Trial.cpp"
#include "../../16-EXAMM-13/Reference/Fixture.h"

void sandboxBed(const Path& out,const Arm& m,const vector<Grain>& p){
    ofstream seed(out/m.folder/"Bed.bin",ios::binary);
    seed.exceptions(ios::badbit|ios::failbit);
    seed.write((const char*)p.data(),bytes);seed.close();
}

int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Run.exe AssetsPath ReferenceDataPath NewOutputFolder");
    Path assets=argv[1],demo=argv[2],out=argv[3];
    require(filesystem::create_directories(out),"Require a fresh destination");
    Path privateAssets=out/"PRIVATE";
    require(filesystem::create_directory(privateAssets),"Cannot create private root");
    GPU gpu;
    vector<Grain> p(N);
    auto unchanged=fixture::readBed(assets/models[1].folder/"Bed.bin");
    ofstream rows(out/"capture.csv");
    rows.exceptions(ios::badbit|ios::failbit);
    rows<<setprecision(12)<<"solver,width,speed,frame,ms_vs_stop,deck_y_mm,lowest_bottom_mm,highest_other_top_mm\n";
    for(int model:{1,14,15}){
        auto m=models[model];
        Path dest=privateAssets/m.folder;
        require(filesystem::create_directory(dest),"Need private folder");
        auto original=fixture::readBed(assets/m.folder/"Bed.bin");
        require(memcmp(original.data(),unchanged.data(),bytes)==0,"Different full bed");
        for(auto& e:filesystem::directory_iterator(assets/m.folder)){
            auto p=e.path();
            if(e.is_regular_file()&&(p.extension()==".dll"||p.extension()==".cso"))
                filesystem::copy_file(p,dest/p.filename());
        }
        for(int width:{8,16}){
            fixture::Load data;
            ifstream seed(demo/("seed"+to_string(width)+".bin"),ios::binary);
            seed.exceptions(ios::badbit|ios::failbit);
            seed.read((char*)data.data(),sizeof(data));
            vector<unsigned char> moved(N,0);
            auto initial=unchanged;
            for(auto& a:data){
                require(a.id<N&&!moved[a.id]&&initial[a.id].r==a.g.r,"Invalid ID or radius in seed");
                initial[a.id]=a.g;
                moved[a.id]=1;
            }
            sandboxBed(privateAssets,m,initial);
            for(int speed:fixture::speeds){
                auto name=fixture::label(width,speed)+"-"+m.name;
                cout<<name<<endl;
                ofstream payload(out/(name+".bin"),ios::binary);
                payload.exceptions(ios::badbit|ios::failbit);
                Pose begin{0,fixture::height(0,speed),0,0,0,12};
                Session sim(privateAssets,gpu,m,begin);
                for(int f=0;f<=fixture::last;f++){
                    sim.pose.y=fixture::height(f,speed);
                    if(f)sim.drive(6);
                    sim.verifySamples(6*f);
                    gpu.read(p);
                    if(!f)require(memcmp(initial.data(),p.data(),bytes)==0,"Bad starting state");
                    double lowest=1000,highest=-1000;
                    for(unsigned id=0;id<N;id++){
                        auto g=p[id];
                        if(g.r!=initial[id].r || !isfinite(g.x+g.y+g.z))throw runtime_error("Invalid point");
                        if(!moved[id])highest=max(highest,1000.*(g.y+g.r));
                    }
                    for(auto& a:data){
                        auto g=p[a.id];
                        lowest=min(lowest,1000.*(g.y-g.r));
                        payload.write((char*)&g,sizeof(g));
                    }
                    rows<<m.name<<','<<width<<','<<speed<<','<<f<<','<<(f-fixture::stop)*12.5<<','<<1000.*sim.pose.y<<','<<lowest<<','<<highest<<'\n';
                }
                payload.close();
            }
        }
    }
    rows.close();
    check(gpu.dev->GetDeviceRemovedReason(),"Native run failed");
    cout<<"PASS equal-load capture"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
