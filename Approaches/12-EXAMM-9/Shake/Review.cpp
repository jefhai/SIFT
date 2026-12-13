// Matched lateral shaking. Reuse the DLL host and dig path, never edit the solvers.
#define SIFT_TRIAL_LIBRARY
#include "../Check/Trial.cpp"
namespace {
void runShake(Path root,GPU& gpu,Observations& obs,const Arm& model,int slots,bool shake,ostream& log){
    Session scene(root,gpu,model);
    validateBed(gpu,obs,0);
    auto& p=scene.pose;
    p.slats=slots;
    for(int i=0;i<101;i++){ moveTool(p,i);scene.drive(8); }
    const auto goal=p;
    vector<uint8_t> cohort(N);
    float clock=0;
    double times=0;
    for(int f=0;f<=150;f++){
        double ms=0;
        if(f){
            float tx=goal.x,tz=goal.z;
            // Same two world-axis targets and horizontal speed limit as Studio.Control.
            if(shake&&f<=120){
                clock+=8/480.f;
                tx+=.009f*sinf(clock*33);tz+=.004f*sinf(clock*24);
            }
            float dx=tx-p.x,dz=tz-p.z;
            float scale=min(1.f,(.29f*(8/480.f))/max(1.e-10f,sqrtf(dx*dx+dz*dz)));
            p.x+=dx*scale;p.z+=dz*scale;
            gpu.ctx->Begin(gpu.q[0].Get());gpu.ctx->End(gpu.q[1].Get());
            scene.drive(8);
            gpu.ctx->End(gpu.q[2].Get());gpu.ctx->End(gpu.q[0].Get());
            auto span=gpu.wait<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(0);
            auto a=gpu.wait<UINT64>(1),b=gpu.wait<UINT64>(2);
            require(!span.Disjoint&&span.Frequency&&b>a,"Invalid shake timestamp");
            ms=1000.*double(b-a)/span.Frequency;
            if(f<=120)times+=ms;
        }
        gpu.read(obs.p);
        float cy=cosf(p.yaw),sy=sinf(p.yaw),cx=cosf(p.pitch),sx=sinf(p.pitch);
        double insideMass=0,held=0,travel=0;
        unsigned high=0,basket=0,solid=0,same=0,stalled=0;
        for(unsigned j=0;j<N;j++){
            auto& a=obs.p[j];
            if(!(isfinite(a.x+a.y+a.z)&&a.r==obs.bed[j].r))throw runtime_error("bad grain");
            if(a.y<=.075f)continue;
            high++;
            float dx=a.x-p.x,dy=a.y-p.y,dz=a.z-p.z;
            float x=dx*cy-dz*sy,y=dy*cx+(dx*sy+dz*cy)*sx,z=(dx*sy+dz*cy)*cx-dy*sx;
            // Test centres against the physical slat bars only, away from the ribs.
            float w=.109f/(slots+1);
            float rail=clamp(roundf((x+.0545f)/w),1.f,float(slots))*w-.0545f;
            if(y>-.003f&&y<0&&abs(x-rail)<.0015f&&abs(z)>.0025f&&abs(z)<.052f)solid++;
            if(abs(x)>.053f||abs(z)>.064f||y<0||y>.05f)continue;
            ++basket;
            double mass=1600.*4.*3.141592653589793/3.*a.r*a.r*a.r*1000;
            insideMass+=mass;
            if(!f)cohort[j]=1;
            if(cohort[j])held+=mass;
            if(f&&obs.previous[j].y>.075f){
                ++same;
                double dd=dist(a,obs.previous[j]);
                travel+=dd;
                stalled+=dd<1.e-12;
            }
        }
        log<<model.name<<','<<slots<<','<<shake<<','<<f<<','<<p.x*1000<<','<<p.z*1000<<','<<ms<<','
           <<high<<','<<basket<<','<<insideMass<<','<<held<<','<<solid<<','<<same<<','<<stalled<<','
           <<1000*sqrt(travel/max(1u,same))<<'\n';
        if(f==0||f==120||f==150)cout<<model.name<<" "<<slots<<" shake "<<shake<<" "<<f<<" mass "<<insideMass<<" g, high "<<high<<" slat "<<solid<<" mean GPU "<<times/120<<endl;
        obs.previous.swap(obs.p);
    }
    log.flush();
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Review.exe ASSETS OUTPUT.csv prior|new");
    Path root=filesystem::absolute(argv[1]);
    require(!filesystem::exists(argv[2]),"New file required");
    GPU gpu;
    Observations obs(root/models[0].folder/"Bed.bin");
    ofstream log(argv[2]);log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(12)<<"model,slats,shake,frame,x_mm,z_mm,gpu_ms,above75,in_basket,mass_g,held_g,slat_centres,prior_above75,still_1um,rms_motion_mm\n";
    for(int slats:{12,21})for(bool shake:{false,true}){
        if(wstring(argv[3])==L"prior")for(int i:{0,1,9})runShake(root,gpu,obs,models[i],slats,shake,log);
        else if(wstring(argv[3])==L"new")runShake(root,gpu,obs,models[10],slats,shake,log);
        else throw runtime_error("choose prior|new");
    }
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
