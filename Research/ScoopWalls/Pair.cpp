// Isolate the first tick of vertical support on the middle crossbar.
#define main isolated_grain_main
#include "Single.cpp"
#undef main
int main(int argc,char** argv)try{
    if(argc!=3||filesystem::exists(argv[2]))throw runtime_error("Pair.exe APPROACHES NEW.csv");
    ofstream out(argv[2]);out.exceptions(ios::badbit|ios::failbit);
    out<<setprecision(9)<<"model,where,initial_gap_um,upper_dy_um,upper_vy_mm_per_s\n";
    string dirs[]={"02-Grain","03-EXAMM","04-EXAMM-2","05-TRACE","06-EXAMM-3"};
    for(int i=0;i<5;i++){
        Test gpu(Path(argv[1])/dirs[i],i>=3,2);
        for(bool wall:{false,true}){
            const float r=float(sqrt(2.8*3.35)*.0005),x=wall?.053f-r:0,y=.06447f;
            Clock k;
            k.count=2;k.center={0,y,0,1.f/480};k.last={0,y,0,0};
            k.right=k.lastRight={1,0,0,.109f/13};k.up=k.lastUp={0,1,0,12};k.front=k.lastFront={0,0,1,0};
            Row p[2]={{x,y+3*r,0,r},{x,y+r,0,r}},v[2]={{},{0,0,0,20}};
            gpu.ctx->UpdateSubresource(gpu.b[0].Get(),0,nullptr,p,0,0);
            gpu.ctx->UpdateSubresource(gpu.b[1].Get(),0,nullptr,v,0,0);
            for(int j:{4,5,6,7})gpu.ctx->ClearUnorderedAccessViewUint(gpu.views[j].Get(),gpu.zero);
            gpu.tick(k);
            auto q=gpu.fetch(),u=gpu.fetch(1);
            out<<dirs[i]<<','<<(wall?"wall":"middle")<<','<<(p[0].y-p[1].y-2*r)*1e6
                <<','<<(q.y-p[0].y)*1e6<<','<<u.y*1000<<'\n';
        }
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
