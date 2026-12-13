// Reuse the original D3D11 single-sphere fixture and its release poses.
#define main archived_single_grain
#include "../../../Research/ScoopWalls/Single.cpp"
#undef main
#include "../../04-EXAMM-2/Slots.h"
#include "../Storage.h"
#include <algorithm>
#include <sstream>

int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Probes.exe PATH_TO_07_ASSETS");
    Test gpu(Path(argv[1]),false,1,EX4_ROWS(1));
    ostringstream fall,rail;
    fall<<setprecision(12);rail<<setprecision(12);
    gpu.run(-.11f,"fall",fall,true);
    for(float angle:{-.11f,0.f,-atanf(.28125f),-.38f,.21f})
        gpu.run(angle,angle>.2f?"slide":"hold",rail);
    string data=fall.str()+rail.str();
    replace(data.begin(),data.end(),',',' ');
    istringstream rows(data);
    string kind;
    double ax,ay,az;
    if(!(rows>>kind>>ax>>ay>>az)||kind!="fall"||ax!=0||az!=0||!(abs(ay+9.80665*.9997)<1e-5))
        throw runtime_error("Unexpected free-fall acceleration");
    for(int i=0;i<25;i++){
        double pitch,seconds,dy,dz,x;
        if(!(rows>>kind>>pitch>>seconds>>dy>>dz>>x)||seconds!=.5*(i%5+1)||
           !isfinite(dy)||!isfinite(dz)||!isfinite(x))
            throw runtime_error("Invalid rail measurement");
        if(i<20){
            if(kind!="hold"||abs(dy)>=.01||abs(dz)>=.01||abs(x-54.5)>=.01)
                throw runtime_error("Stationary rail drift");
        }else if(kind!="slide"||(i==24&&!(dy< -50&&dz>0)))
            throw runtime_error("Grain did not leave the rail downslope");
    }
    check(gpu.dev->GetDeviceRemovedReason());
    cout<<"EXAMM - 4 single-sphere D3D11 checks\ncase,ax_m_s2,ay_m_s2,az_m_s2\n"<<fall.str()
        <<"case,pitch_rad,seconds,world_dy_mm,local_dz_mm,x_mm\n"<<rail.str()
        <<"PASS free fall, four stationary holds and downslope release\n";
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
