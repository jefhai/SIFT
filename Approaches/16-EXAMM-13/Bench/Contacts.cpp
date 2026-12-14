#include <algorithm>
#include <vector>
#include <cmath>
using namespace std;
// Return per-ID deepest overlap as a fraction of the two radii and peer count.
// Positions in mm, centered on the scoop. Cell width > largest possible diameter.
extern "C" __declspec(dllexport) void audit(int n, const double* p, double* peak,int* peers) {
    vector<int> cells(80*80*80,-1),next(n,-1);
    for(int i=0;i<n;++i){
        const double *a=p+4*i;
        int cell=0;
        for(int j=0;j<3;++j)cell=80*cell+clamp(int(floor(a[j]/4))+40,1,78);
        for(int x=-1;x<=1;++x)for(int y=-1;y<=1;++y)for(int z=-1;z<=1;++z)
        for(int j=cells[cell+6400*x+80*y+z];j>=0;j=next[j]){
            const double *b=p+4*j;
            double u=a[0]-b[0],v=a[1]-b[1],w=a[2]-b[2],d2=u*u+v*v+w*w,s=a[3]+b[3];
            if(d2<s*s){
                double f=1-sqrt(d2)/s;
                peak[i]=max(peak[i],f);peak[j]=max(peak[j],f);
                ++peers[i];++peers[j];
            }
        }
        next[i]=cells[cell];cells[cell]=i;
    }
}
