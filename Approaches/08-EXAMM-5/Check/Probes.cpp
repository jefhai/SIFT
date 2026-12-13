// Dispatch 08's packaged Predict and Solve for one awake grain. These probes
// exercise the static tool and gravity without a neighbour or a learned force.
#define main archived_single_grain
#include "../../../Research/ScoopWalls/Single.cpp"
#undef main
#include "../Storage.h"
#include <algorithm>
#include <sstream>

int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Probes.exe PATH_TO_08_ASSETS");
    Test device(Path(argv[1]),false,1,EX5_ROWS(1));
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
    if(!(rows>>kind>>ax>>ay>>az)||kind!="fall"||ax!=0||az!=0||!(abs(ay+9.80665*.9997)<1e-5))
        throw runtime_error("Unexpected free-fall acceleration");
    for(int i=0;i<25;i++){
        double pitch,seconds,dy,dz,x;
        if(!(rows>>kind>>pitch>>seconds>>dy>>dz>>x)||seconds!=.5*(i%5+1)||
           !isfinite(dy)||!isfinite(dz)||!isfinite(x))throw runtime_error("Invalid rail result");
        if(i<20){
            if(kind!="hold"||abs(dy)>=.01||abs(dz)>=.01||abs(x-54.5)>=.01)
                throw runtime_error("Stationary rail drift");
        }else if(kind!="slide"||(i==24&&!(dy< -50&&dz>0)))
            throw runtime_error("Grain did not fall down the sloping rail");
    }
    check(device.dev->GetDeviceRemovedReason());
    cout<<"PASS free fall, four stationary holds and downhill release\n";
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
