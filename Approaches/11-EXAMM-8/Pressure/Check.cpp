// Fixed cohort of margin-valid centres. Every overlapping pair touching
// that cohort is counted once, including contacts with in-crop margin points.
#include <array>
#include <vector>
#include <fstream>
#include <iostream>
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <filesystem>
using namespace std;
struct P{float x,y,z,r;};
constexpr int bins=1<<19;
int cell(float x){return int(floor(x/.004f));}
int id(int x,int y,int z){return (x+113*z+8191*y)&(bins-1);}
int main(int argc,char** argv)try{
    if(argc!=4)return 2;
    cout<<"folder,frame,valid_centres,contacts,over_055,over_10,over_25,over_50,mean_um,p99_um,max_fraction\n";
    for(int j=1;j<4;j++){
        filesystem::path root(argv[j]);
        int N=int(filesystem::file_size(root/"ids.bin")/4);
        if(N<20000||N>60000)throw runtime_error("Bad crop");
        vector<P> p(N);
        vector<unsigned char> ok(N*33);
        ifstream mask(root/"valid.bin",ios::binary),data(root/"particles.bin",ios::binary);
        if(!mask.read(reinterpret_cast<char*>(ok.data()),ok.size()))throw runtime_error("Mask missing");
        for(int t=1;t<33;t++)for(int i=0;i<N;i++)ok[i]&=ok[t*N+i];
        int valid=count(ok.begin(),ok.begin()+N,1);
        if(valid<N/2)throw runtime_error("Insufficient cohort");
        vector<int> head(bins),next(N);
        for(int frame:{0,1,2,4,8,16,32}){
            data.seekg(sizeof(P)*N*frame);
            if(!data.read(reinterpret_cast<char*>(p.data()),sizeof(P)*N))throw runtime_error("Missing frame");
            fill(head.begin(),head.end(),-1);
            for(int i=0;i<N;i++){
                auto a=p[i];
                if(!(a.r>0&&a.r<.002f))throw runtime_error("Outside grid support");
                int& first=head[id(cell(a.x),cell(a.y),cell(a.z))];
                next[i]=first;first=i;
            }
            vector<float> overlap;
            int c1=0,c2=0,c3=0,c4=0;
            double sum=0;
            float peak=0;
            for(int i=0;i<N;i++)if(ok[i]){
                auto a=p[i];int x=cell(a.x),y=cell(a.y),z=cell(a.z);
                for(int u=-1;u<=1;u++)for(int v=-1;v<=1;v++)for(int w=-1;w<=1;w++)
                for(int k=head[id(x+u,y+v,z+w)];k>=0;k=next[k]){
                    if(k<=i&&ok[k])continue;
                    auto b=p[k];
                    float dx=a.x-b.x,dy=a.y-b.y,dz=a.z-b.z;
                    float r=a.r+b.r,d=r-sqrt(dx*dx+dy*dy+dz*dz);
                    if(d<=0)continue;
                    overlap.push_back(d);sum+=d;
                    peak=max(peak,d/r);
                    c1+=d>.055f*r;c2+=d>.10f*r;c3+=d>.25f*r;c4+=d>.50f*r;
                }
            }
            if(overlap.empty())throw runtime_error("No contacts");
            size_t p99=size_t(.99*(overlap.size()-1));
            nth_element(overlap.begin(),overlap.begin()+p99,overlap.end());
            cout<<root.filename().string()<<','<<frame<<','<<valid<<','<<overlap.size()<<','
                <<c1<<','<<c2<<','<<c3<<','<<c4<<','<<sum*1.e6/overlap.size()<<','
                <<overlap[p99]*1.e6<<','<<peak<<'\n';
        }
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<'\n';return 1;}
