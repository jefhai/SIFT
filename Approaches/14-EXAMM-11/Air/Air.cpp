// Full-bed capture and per-grain motion envelopes without solver internals.
#include "Protocol.h"

namespace {
void saveRaw(const Path& file,const void* data,size_t size){
    ofstream output(file,ios::binary);
    output.exceptions(ios::badbit|ios::failbit);
    output.write(reinterpret_cast<const char*>(data),size);
    output.close();
}
void capture(const Path& root,const Path& out,const Arm& m,GPU& gpu,Observations& obs,bool stress){
    Path dir=out/m.name;
    require(filesystem::create_directory(dir),"New run directory required");
    Session scene(root,gpu,m,{.085f,.092f,.012f,.22f,-.15f,stress?21:12});
    checkClock(scene,m);
    validateBed(gpu,obs,0);
    cout<<"Start "<<m.name<<" with verified bed"<<endl;
    vector<float> peak2(N);
    ofstream log(dir/"capture.csv");
    log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(13)<<"model,frame,seconds,scoop_x,scoop_y,scoop_z,pitch,yaw,slats,above75,max_y_mm,still_50um_above75\n";
    int anchor=0;
    for(int f=1;f<=stopFrame;f++){
        commandAt(scene.pose,f,stress);
        scene.drive(8);
        scene.verifySamples(f*8);
        bool store=binary_search(begin(timesAt),end(timesAt),f);
        bool measuring=false;
        for(unsigned k=0;k<size(frozenStarts);k++)
            if(f>=frozenStarts[k]&&f<=frozenEnds[k]){measuring=true;anchor=frozenStarts[k];}
        if(!measuring&&!store)continue;
        gpu.read(obs.p);
        if(f==anchor){
            obs.previous=obs.p;
            fill(peak2.begin(),peak2.end(),0.f);
        }
        size_t above=0,still=0;
        double top=0;
        for(unsigned i=0;i<N;i++){
            auto a=obs.p[i];
            if(!isfinite(a.x+a.y+a.z)||a.r!=obs.bed[i].r)throw runtime_error("Nonfinite output or radius mismatch");
            if(measuring)peak2[i]=max(peak2[i],float(dist(a,obs.previous[i])));
            if(a.y>.075f){above++;still+=measuring&&peak2[i]<=2.5e-9f;}
            top=max(top,double(a.y));
        }
        auto p=scene.pose;
        log<<m.name<<','<<f<<','<<f/60.<<','<<p.x<<','<<p.y<<','<<p.z<<','<<p.pitch<<','<<p.yaw<<','
           <<p.slats<<','<<above<<','<<1000*top<<','<<(measuring?int(still):-1)<<'\n';
        if(store){
            saveRaw(samplePath(dir,f),obs.p.data(),bytes);
            cout<<m.name<<" F"<<f<<" elevated "<<above;
            if(measuring)cout<<" quiet "<<still<<" since F"<<anchor;
            cout<<endl;
        }
        if(binary_search(begin(frozenEnds),end(frozenEnds),f))
            saveRaw(travelPath(dir,f),peak2.data(),sizeof(float)*N);
    }
    log.close();
    check(gpu.dev->GetDeviceRemovedReason(),"GPU failed");
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==4||argc==5,"Air.exe APPROACHES FRESH_DIR prior|new|9|10 [shake]");
    bool stress=argc==5;
    require(!stress||wstring(argv[4])==L"shake","Unknown stress test");
    Path root=filesystem::absolute(argv[1]),out=filesystem::absolute(argv[2]);
    wstring mode=argv[3];
    vector<int> selected;
    if(mode==L"9"||mode==L"prior")selected.push_back(0);
    if(mode==L"10"||mode==L"prior")selected.push_back(1);
    if(mode==L"new")selected.push_back(2);
    require(!selected.empty(),"Unknown mode");
    require(filesystem::create_directories(out),"Choose a fresh output directory");
    Observations obs(root/"02-Grain"/"Bed.bin");
    GPU gpu;
    if(stress){ofstream tag(out/"shake.txt");tag<<"21 slats\n";tag.close();}
    for(int i:selected)capture(root,out,airModels[i],gpu,obs,stress);
    cout<<"PASS "<<selected.size()<<" captures"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
