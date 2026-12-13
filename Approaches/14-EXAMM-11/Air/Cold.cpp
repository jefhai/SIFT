// Cold start. Inject no velocity, no tool contact, no hand-written force.
#include "Protocol.h"

namespace {
constexpr int heights[]={80,120,210,380};
constexpr const char* shapes[]={"single","raft","stack"};
constexpr int reps=8;
constexpr double g=9.80665;
struct SeedItem { unsigned id; int height,shape,rep,index; };
struct Cold {
    vector<SeedItem> members;
    double top=0;
    explicit Cold(vector<Grain>& bed){
        vector<unsigned> donors;
        for(unsigned i=0;i<N;i++){
            auto a=bed[i];
            top=max(top,double(a.y)+a.r);
            if(a.x>.205f&&abs(a.z)<.12f&&a.y-a.r>.044f&&a.r>.0009f&&a.r<.0011f)donors.push_back(i);
        }
        require(donors.size()>=352,"Donor shortage");
        for(int s=0;s<3;s++)for(int k=0;k<4;k++)for(int row=0;row<reps;row++){
            float x=(3*k+s-5.5f)*.031f,z=(row-3.5f)*.029f;
            float y=heights[k]*.001f;
            auto center=donors[members.size()];
            for(int j=0;j<(s==0?1:5);j++){
                unsigned id=donors[members.size()];
                auto& a=bed[id];
                a.x=x;a.y=y;a.z=z;
                if(s==1&&j){
                    float span=a.r+bed[center].r;
                    if(j<3)a.x+=(j==1?span:-span);
                    else a.z+=(j==3?span:-span);
                }else if(s==2&&j){
                    auto below=bed[members.back().id];
                    a.y=below.y+a.r+below.r;
                }
                require(a.y-a.r>top+.02,"Release too low");
                members.push_back({id,heights[k],s,row,j});
            }
        }
        int pairs=0;
        for(size_t i=0;i<members.size();i++)for(size_t j=0;j<i;j++){
            auto a=bed[members[i].id],b=bed[members[j].id];
            double gap=sqrt(dist(a,b))-a.r-b.r;
            require(gap>=-1e-7,"Overlap at release");
            pairs+=gap<1e-7;
        }
        require(pairs==256 && members.size()==352,"Unexpected contact graph");
        cout<<"Injected "<<members.size()<<" grains, "<<pairs<<" contacts, bed top "<<top*1000<<" mm"<<endl;
    }
};
void sandbox(const Path& src,const Path& dest,const Arm& m,const vector<Grain>& p){
    Path from=src/m.folder,to=dest/m.folder;
    require(filesystem::create_directory(to),"Use new copy");
    for(const auto& e:filesystem::recursive_directory_iterator(from)){
        if(!e.is_regular_file()||e.path().extension()==".meta"||e.path().filename()=="Bed.bin")continue;
        auto file=to/e.path().lexically_relative(from);
        filesystem::create_directories(file.parent_path());
        filesystem::copy_file(e.path(),file);
    }
    ofstream seed(to/"Bed.bin",ios::binary);
    seed.exceptions(ios::badbit|ios::failbit);
    seed.write(reinterpret_cast<const char*>(p.data()),bytes);seed.close();
}
void evaluate(const Path& dir,const Arm& m,GPU& gpu,Observations& obs,const Cold& seed,ostream& trace,ostream& report,ostream& tail){
    Session world(dir,gpu,m,{.45f,.40f,.40f,0,0,12});
    checkClock(world,m);
    validateBed(gpu,obs,0);
    vector<double> peak(N);
    vector<bool> clear(N,true);
    vector<double> recent(seed.members.size());
    vector<Grain> at900(seed.members.size());
    vector<bool> lateClear(seed.members.size(),true);
    for(int f=1;f<=60;f++){
        world.drive(8);world.verifySamples(f*8);
        gpu.read(obs.p);
        bool record=f==3||f==6||f==18||f==60;
        double time=f/60.,fall=.5*g*time*time;
        vector<int> cold(3);
        int free=0,still=0,exact=0,measured=0;
        double dropped=0,err=0;
        for(size_t k=0;k<seed.members.size();k++){
            auto e=seed.members[k];
            auto a=obs.bed[e.id],b=obs.p[e.id];
            require(isfinite(b.x+b.y+b.z)&&a.r==b.r,"Invalid injected grain");
            double dy=double(a.y)-b.y;
            peak[e.id]=max(peak[e.id],sqrt(dist(a,b)));
            if(b.y-b.r<=seed.top+.005)clear[e.id]=false;
            if(f>=54){
                if(f==54)at900[k]=b;
                recent[k]=max(recent[k],sqrt(dist(b,at900[k])));
                if(b.y-b.r<=seed.top+.005)lateClear[k]=false;
                if(f==60)tail<<m.name<<','<<e.id<<','<<shapes[e.shape]<<','<<e.height<<','<<1000.*at900[k].y<<','
                    <<1000.*b.y<<','<<1e6*recent[k]<<','<<int(lateClear[k])<<','
                    <<(lateClear[k]&&recent[k]<=.00005)<<'\n';
            }
            if(!record)continue;
            bool pre=a.y-a.r-fall>seed.top;
            if(pre){err+=sq(fall-dy);measured++;}
            bool frozen=clear[e.id]&&peak[e.id]<=.00005;
            exact+=clear[e.id]&&peak[e.id]==0;still+=frozen;cold[e.shape]+=frozen;
            free+=clear[e.id];dropped+=dy;
            trace<<m.name<<','<<e.id<<','<<shapes[e.shape]<<','<<e.height<<','<<e.rep<<','<<e.index<<','
                 <<f<<','<<time<<','<<1000.*a.x<<','<<1000.*a.y<<','<<1000.*a.z<<','<<1000.*a.r<<','
                 <<1000.*b.x<<','<<1000.*b.y<<','<<1000.*b.z<<','<<1000.*dy<<','<<1e6*peak[e.id]<<','
                 <<1000.*(a.y-a.r-seed.top)<<','<<1000.*fall<<','<<pre<<','<<clear[e.id]<<','<<frozen<<'\n';
        }
        if(!record)continue;
        report<<m.name<<','<<f<<','<<time<<','<<seed.members.size()<<','<<free<<','<<still<<','<<exact<<','
            <<cold[0]<<','<<cold[1]<<','<<cold[2]<<','<<1000.*dropped/seed.members.size()<<','<<fall*1000<<','
            <<measured<<',';
        if(measured)report<<1000.*sqrt(err/measured);
        report<<endl;
        cout<<m.name<<" F"<<f<<" clear "<<free<<", suspended "<<still<<", exact "<<exact
            <<", mean drop mm "<<1000.*dropped/seed.members.size()<<endl;
    }
    check(gpu.dev->GetDeviceRemovedReason(),"GPU failed");
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Cold.exe APPROACHES FRESH_DIR prior|new");
    Path root=filesystem::absolute(argv[1]),out=filesystem::absolute(argv[2]);
    wstring mode=argv[3];require(mode==L"prior"||mode==L"new","Unknown mode");
    vector<int> selection=mode==L"prior"?vector<int>{0,1}:vector<int>{2};
    require(filesystem::create_directories(out),"Choose a new directory");
    Observations obs(root/"02-Grain"/"Bed.bin");
    Cold seed(obs.bed);
    for(int k:selection)sandbox(root,out,airModels[k],obs.bed);
    ofstream trace(out/"drops.csv"),report(out/"cold.csv"),tail(out/"tail.csv");
    for(auto f:{&trace,&report,&tail}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(12);}
    trace<<"model,id,shape,height_mm,replica,index,frame,seconds,x0_mm,y0_mm,z0_mm,r_mm,x_mm,y_mm,z_mm,drop_mm,max_motion_um,clearance0_mm,reference_drop_mm,pre_impact,above_bed_all,suspended\n";
    report<<"model,frame,seconds,injected,above_bed_all,suspended,exact,singles,raft_members,stack_members,mean_drop_mm,reference_drop_mm,pre_impact_ids,pre_impact_rmse_mm\n";
    tail<<"model,id,shape,height_mm,y900_mm,y1000_mm,max_drift_um,clear_last100,still_last100\n";
    GPU gpu;
    for(int k:selection)evaluate(out,airModels[k],gpu,obs,seed,trace,report,tail);
    trace.close();report.close();tail.close();
    cout<<"PASS cold-start measurements"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
