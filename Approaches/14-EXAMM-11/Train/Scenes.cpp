// New seeds and initial conditions, same double precision contact teacher as EXAMM - 10.
#define EX10_GENERATION_LIBRARY
#include "../../13-EXAMM-10/Data/Generate.cpp"

int main(int argc,char**argv)try{
    if(argc!=2)throw runtime_error("Usage Scenes OUTPUT");
    fs::path root(argv[1]);
    fs::create_directories(root);
    if(!fs::is_empty(root))throw runtime_error("Use a fresh output folder");
    const char* kinds[]={"Drop","Arc","Raft","Column","Clearance","Remove"};
    for(int i=0;i<120;++i){
        int kind=i%6;
        Scene sim(0,80);
        sim.hx=sim.hz=.22;
        sim.seed=19565641u+60733u*i;
        sim.split=i<84?"train":i<102?"valid":"test";
        mt19937 gen(sim.seed);
        auto U=[&](double x,double y){return x+(y-x)*double(gen())/4294967296.;};
        ostringstream os;
        os<<setfill('0')<<setw(4)<<i+1<<'-'<<kinds[kind]<<'-'<<sim.split;
        sim.name=os.str();
        fs::create_directories(root/sim.name);
        double height=U(.015,.140);
        for(int j=0;j<N;j++){
            auto& b=sim.a[j];
            b.r=U(.00055,.00153);
            b.m=(4./3.)*pi*1600*b.r*b.r*b.r;
            b.inertia=.4*b.m*b.r*b.r;
            b.v={};b.w={};
            b.p={.027*(j%12-5.5),U(.015,.155),.027*(j/12-5.5)};
            if(kind==1)b.v={U(-.033,.033),U(-.14,.74),U(-.033,.033)};
            if(kind==2){
                b.r=.001;b.m=4./3*pi*1600e-9;b.inertia=.4*b.m*1.e-6;
                b.p={.002*(j%12-5.5),height,.002*(j/12-5.5)};
            }
            if(kind==3){
                b.p.x=.01*(j%6-2.5);b.p.z=.01*(j/6%6-2.5);
                b.p.y=j<36?height:sim.a[j-36].p.y+sim.a[j-36].r+b.r;
            }
            if(kind==4)b.p.y=b.r+U(0.,.00062);
            if(kind==5){
                if(j%2==0)b.p.y=b.r;
                else{
                    auto& below=sim.a[j-1];
                    double ny=U(-.4,1.),dist=b.r+below.r+U(0.,.00019);
                    b.p=below.p+V{sqrt(1-ny*ny)*dist,ny*dist,0};
                    if(b.p.y<b.r+.00004){b.p.y+=height;below.p.y+=height;}
                }
            }
        }
        auto dir=root/sim.name;
        ofstream cfg(dir/"input.json");
        cfg<<setprecision(17)<<"{\"name\":\""<<sim.name<<"\",\"seed\":"<<sim.seed<<",\"type\":\""<<kinds[kind]<<"\",\"height_m\":"<<height<<",\"substeps\":80,\"grains\":144,\"frames\":97,\"split\":\""<<sim.split<<"\"}\n";
        ofstream out(dir/"trajectory.bin",ios::binary);
        out.exceptions(ios::badbit|ios::failbit);
        for(int k=0;k<=96;k++){
            if(k)for(int a=0;a<80;++a)sim.step((80*(k-1)+a+1)*sim.h);
            for(auto&b:sim.a){
                float row[]={float(b.p.x*1000),float(b.p.y*1000),float(b.p.z*1000),float(b.r*1000)};
                out.write((const char*)row,sizeof(row));
            }
        }
        if(i%12==11)cout<<i+1<<" cases"<<endl;
    }
    return 0;
}catch(exception&e){cerr<<e.what()<<endl;return 1;}
