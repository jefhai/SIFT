// Dispatch 10's packaged Predict and Solve for one awake grain. These probes
// exercise learned gravity and surface response without grain neighbours.
#define main archived_single_grain
#include "../../../Research/ScoopWalls/Single.cpp"
#undef main
#include "../Storage.h"
#include <algorithm>
#include <sstream>

// The grain can hit the far tray wall after leaving the scoop. Check the
// direction on the rail itself before considering any later rebounds.
void release(Test& gpu){
    const float angle=.21f,c=cos(angle),s=sin(angle),r=float(sqrt(1.68*2.)*.0005);
    Clock k;
    k.gravity=0;k.friction=.55f;
    k.center={0,.126f,0,1.f/480};k.last={0,.126f,0,0};
    k.right=k.lastRight={1,0,0,.109f/13};k.up=k.lastUp={0,c,s,12};k.front=k.lastFront={0,-s,c,0};
    // A vertical offset of just r leaves the sphere inside the tilted face.
    const float height=.024f+r*sqrtf(1.f+.28125f*.28125f);
    Row start={.0545f,.126f+c*height,s*height,r},v={};
    gpu.ctx->UpdateSubresource(gpu.b[0].Get(),0,nullptr,&start,0,0);
    gpu.ctx->UpdateSubresource(gpu.b[1].Get(),0,nullptr,&v,0,0);
    for(int b:{6,7})gpu.ctx->ClearUnorderedAccessViewUint(gpu.views[b].Get(),gpu.zero);
    double previousZ=0,previousAlong=0,peakZ=0;
    bool offRail=false,hitFloor=false;
    cout<<"step,world_dy_mm,local_dz_mm,world_z_mm,world_vz_m_s,downhill_mm\n";
    for(int tick=1;tick<=1216;++tick){
        k.front.w=float((tick-1)&1);gpu.tick(k);
        if(tick>96 && tick%16!=0)continue;
        Row q=gpu.fetch(),u=gpu.fetch(1);
        double dy=1000.*(q.y-start.y),dz=1000.*((q.z-start.z)*c-(q.y-start.y)*s);
        if(!isfinite(dy+dz+u.z)||q.y<r-1.e-6||abs(q.z)>.175f)throw runtime_error("Invalid release path");
        // Normal rebound can increase height briefly while travelling
        // downhill. Resolve travel on the rail tangent and bound total rise.
        const double localY=1000.*((q.y-start.y)*c+(q.z-start.z)*s);
        const double along=(dz-.28125*localY)/sqrt(1.+.28125*.28125);
        if(!offRail && (dz<previousZ-.001 || along<previousAlong-.001 || dy>.001))
            throw runtime_error("Uphill travel during release at step "+to_string(tick));
        if(tick==48 && !(dz>1 && dy<-.5))throw runtime_error("No downhill travel after 100 ms");
        if(dz>60)offRail=true;
        if(q.y<r+.0001f)hitFloor=true;
        peakZ=max(peakZ,1000.*q.z);
        previousZ=dz;previousAlong=along;
        if(tick<=96||tick%16==0)cout<<tick<<','<<dy<<','<<dz<<','<<1000.*q.z<<','<<u.z<<','<<along<<'\n';
    }
    if(!offRail || !hitFloor || peakZ<65)throw runtime_error("Grain failed to clear the rail and land");
}
int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Probes.exe PATH_TO_10_ASSETS");
    Test device(Path(argv[1]),false,1,EX7_ROWS(1));
    ostringstream fall,rail;
    fall<<setprecision(12);rail<<setprecision(12);
    device.run(-.11f,"fall",fall,true);
    for(float pitch:{-.11f,0.f,-atanf(.28125f),-.38f,.21f})
        device.run(pitch,pitch>.2f?"slide":"hold",rail);
    cout<<"case,ax_m_s2,ay_m_s2,az_m_s2\n"<<fall.str()
        <<"case,pitch_rad,seconds,world_dy_mm,local_dz_mm,x_mm\n"<<rail.str();
    string data=fall.str()+rail.str();
    replace(data.begin(),data.end(),',',' ');
    istringstream rows(data);
    string kind;
    double ax,ay,az;
    if(!(rows>>kind>>ax>>ay>>az)||kind!="fall"||ax!=0||az!=0||!(abs(ay+9.80665)<1e-4))
        throw runtime_error("Unexpected free-fall acceleration");
    for(int i=0;i<25;i++){
        double pitch,seconds,dy,dz,x;
        if(!(rows>>kind>>pitch>>seconds>>dy>>dz>>x)||seconds!=.5*(i%5+1)||
           !isfinite(dy)||!isfinite(dz)||!isfinite(x))throw runtime_error("Invalid rail result");
        if(i<20){
            if(kind!="hold"||abs(dy)>=.01||abs(dz)>=.01||abs(x-54.5)>=.01)
                throw runtime_error("Stationary rail drift");
        }else if(kind!="slide"||dy>=-50||(i==20&&dz<=60)||(i==24&&dy>=-130))
            throw runtime_error("Grain did not fall down the sloping rail");
    }
    release(device);
    check(device.dev->GetDeviceRemovedReason());
    cout<<"PASS free fall, four stationary holds and downhill release\n";
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
