// CPU check of the actual scalar export. Compile without fast math.
#include "Gate.hlsl"
#include <cmath>
#include <fstream>
#include <iostream>
#include <iomanip>
using namespace std;
int main(int argc,char** argv){
    if(argc!=3)return 2;
    for(int i=0;i<=8192;i++){
        float gap=-4.f+i/1024.f;
        if(activeNode(0,0,gap,0))return 3;
        if(gap<4.f&&!activeNode(0,0,gap,.01f))return 4;
    }
    cout<<"case,rows,run,positive,missed,recall,precision,run_fraction,missed_max_mm,missed_distance_fraction,"
          "landing_rows,landing_skipped,quiet_positive\n"<<setprecision(12);
    for(int k=1;k<argc;k++){
        ifstream f(argv[k],ios::binary);
        // NPY v1/v2 headers are terminated by a newline, followed by contiguous float32 rows.
        string header;
        if(!getline(f,header)||header.find("'<f4'")==string::npos||
           header.find("'fortran_order': False")==string::npos)return 5;
        float a[5],peak=0;
        int n=0,run=0,positive=0,missed=0,land=0,skip=0,quiet=0;
        double length=0,lost=0;
        while(f.read(reinterpret_cast<char*>(a),sizeof(a))){
            bool active=activeNode(a[0],a[1],a[2],a[3]),yes=a[4]>.04f;
            run+=active;n++;
            if(yes){
                positive++;length+=a[4];
                quiet+=(a[1]==0&&a[3]==0);
                if(!active){missed++;lost+=a[4];peak=max(peak,a[4]);}
            }else if(a[0]>.04f){
                land++;skip+=!active;
            }
        }
        if(!f.eof()||f.gcount()||!n||!positive||!run)return 6;
        cout<<k+6<<","<<n<<","<<run<<","<<positive<<","<<missed<<","
            <<1.-double(missed)/positive<<","<<double(positive-missed)/run<<","<<double(run)/n
            <<","<<peak<<","<<lost/length<<","<<land<<","<<skip<<","<<quiet<<"\n";
        if(skip||double(missed)/positive>.000201||double(run)/n>=.50)return 7;
    }
}
