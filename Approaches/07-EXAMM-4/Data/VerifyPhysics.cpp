// Matched initial positions, velocities and material settings. Disable one effect.
#define main generate_corpus
#include "Generate.cpp"
#undef main

int main()try{
    cout<<setprecision(10)<<"family,variant,rms_position_delta_m,rms_spin_delta_rad_s\n";
    for(int k:{Mixed,Resistance})for(int v=0;v<4;v++){
        Run active(k,v),control(k,v);
        if(k==Mixed)for(auto& b:control.a){
            b.m=rho*4*pi*b.r*b.r*b.r/3;
            b.I=.4*b.m*b.r*b.r;
        }
        else control.roll=0;
        for(int t=0;t<active.ticks;t++){active.step(t);control.step(t);}
        if(k==Resistance)
            require(active.rollingPairs>0&&active.rollingWalls>0&&active.rollingWork<0
                    &&control.rollingPairs==0&&control.rollingWalls==0&&control.rollingWork==0,"torque control");
        double dx2=0,dw2=0;
        for(int i=0;i<active.n;i++){
            dx2+=(active.a[i].p-control.a[i].p).sq();
            dw2+=(active.a[i].w-control.a[i].w).sq();
        }
        double dist=sqrt(dx2/active.n),spin=sqrt(dw2/active.n);
        require(dist>1e-10&&spin>1e-8,"missing response");
        cout<<family[k]<<','<<v<<','<<dist<<','<<spin<<'\n';
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
