// Identical one-tick free-fall controls, varying height alone within each column.
#define main original_single
#include "Single.cpp"
#undef main
int main(int argc,char** argv)try{
    if(argc!=3||filesystem::exists(argv[2]))throw runtime_error("Height.exe APPROACHES NEW.csv");
    ofstream out(argv[2]);out.exceptions(ios::badbit|ios::failbit);
    out<<setprecision(9)<<"model,diameter_mm,x_mm,z_mm,y_mm,ax_m_s2,ay_m_s2,az_m_s2\n";
    string dirs[]={"02-Grain","05-TRACE","06-EXAMM-3"};
    double sieve[]={1,1.19,1.41,1.68,2,2.36,2.8,3.35};
    Clock k;
    k.center={0,.36f,0,1.f/480};k.last={0,.36f,0,0};
    k.right=k.lastRight={1,0,0,.109f/13};k.up=k.lastUp={0,1,0,12};k.front=k.lastFront={0,0,1,0};
    for(int i=0;i<3;i++){
        Test gpu(Path(argv[1])/dirs[i],i>0);
        for(int j=0;j<7;j++)for(int x:{-120,0,120})for(int z:{-80,0,80}){
            auto d=sqrt(sieve[j]*sieve[j+1]);
            for(int y:{4,8,20,50,100,150}){
                Row p={x*.001f,y*.001f,z*.001f,float(d*.0005)},v={};
                gpu.ctx->UpdateSubresource(gpu.b[0].Get(),0,nullptr,&p,0,0);
                gpu.ctx->UpdateSubresource(gpu.b[1].Get(),0,nullptr,&v,0,0);
                for(int b:{4,5,6,7})gpu.ctx->ClearUnorderedAccessViewUint(gpu.views[b].Get(),gpu.zero);
                gpu.tick(k);
                auto u=gpu.fetch(1);
                if(!isfinite(u.x+u.y+u.z))throw runtime_error("Nonfinite output");
                out<<dirs[i]<<','<<d<<','<<x<<','<<z<<','<<y<<','<<u.x*480<<','<<u.y*480<<','<<u.z*480<<'\n';
            }
        }
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
