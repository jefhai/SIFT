// Independent double precision DEM trajectories. All launches start at rest.
#define EX10_GENERATION_LIBRARY
#include "../../13-EXAMM-10/Data/Generate.cpp"

int main(int argc,char** argv)try{
    if(argc!=2)throw runtime_error("Towers.exe OUTPUT");
    fs::path out(argv[1]);
    fs::create_directories(out);
    if(!fs::is_empty(out))throw runtime_error("Choose a fresh output directory");
    for(int k=0;k<120;k++){
        bool foil=k%6==5;
        int depth=foil?2:2+(5*(k/6)+k%6)%11;
        const char* split=k<48?"train":k<60?"valid":k<72?"pilot":k<96?"train":k<108?"valid":"test";
        if(k>=60 && k<72 && !foil)depth=2+(k-60)%6*3;
        if(k>=72 && k<96 && !foil)depth=13+(5*((k-72)/6)+k%6)%6;
        if(k>=96 && !foil){
            int choices[]={2,4,5,7,9,11,13,15,17,18};
            depth=choices[5*((k/6)%2)+k%6];
        }
        unsigned seed=5139881u+71993u*k;
        mt19937 gen(seed);
        auto U=[&](double a,double b){return a+(b-a)*double(gen())/4294967296.;};
        Scene sim(0,80);
        sim.hx=sim.hz=.22;
        ostringstream os;
        os<<setfill('0')<<setw(4)<<k+1<<'-'<<(foil?"Decoys":"Column")<<depth<<'-'<<split;
        auto dir=out/os.str();
        fs::create_directories(dir);
        for(int j=0;j<N;j++){
            auto& a=sim.a[j];
            a.r=U(.00056,.00152);
            a.m=4./3.*pi*1600*a.r*a.r*a.r;
            a.inertia=.4*a.r*a.r*a.m;
            a.v={};a.w={};
            int id=j/depth;
            a.p={.018*(id%9-4),U(.105,.340),.018*(id/9-4)};
            if(j%depth){
                auto& base=sim.a[j-1];
                double gap=foil&&id%2?U(.000075,.00045):0.;
                double ny=foil&&id%2==0?U(-.5,.84):1.;
                if(foil&&gap>0)ny=U(.86,1.);
                V n{sqrt(1-ny*ny),ny,0};
                a.p=base.p+n*(a.r+base.r+gap);
            }
        }
        ofstream cfg(dir/"input.json");
        cfg<<"{\"name\":\""<<os.str()<<"\",\"split\":\""<<split<<"\",\"seed\":"<<seed<<",\"depth\":"<<depth
           <<",\"decoy\":"<<(foil?"true":"false")<<",\"grains\":144,\"frames\":49,\"substeps\":80}\n";
        ofstream raw(dir/"trajectory.bin",ios::binary);
        raw.exceptions(ios::badbit|ios::failbit);
        for(int f=0;f<=48;f++){
            if(f)for(int s=0;s<80;s++)sim.step((80*(f-1)+s+1)*sim.h);
            for(auto& b:sim.a){
                float p[]={float(b.p.x*1000),float(b.p.y*1000),float(b.p.z*1000),float(b.r*1000)};
                raw.write((const char*)p,sizeof(p));
            }
        }
    }
    cout<<"120 cases complete"<<endl;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
