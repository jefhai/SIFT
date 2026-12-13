// Training-only future contact labels. No future field enters inference.
#include "Window.cpp"
extern "C" __declspec(dllexport) void labels(int T,int N,int K,const Point* grains,const Sample* samples,Point* out){
    vector<int> head(mask+1,-1),next(N);
    for(int t=1;t<T;t++){
        const Point *now=grains+N*t;
        fill(head.begin(),head.end(),-1);
        for(int i=0;i<N;i++){
            auto p=now[i].p;
            int &h=head[hashCell(bucket(p.x),bucket(p.y),bucket(p.z))];
            next[i]=h;h=i;
        }
        for(int k=0;k<K;k++){
            int id=samples[k].id,s=t-1-samples[k].start;
            if(s<0||s>=8)continue;
            auto p=now[id].p;
            int x=bucket(p.x),y=bucket(p.y),z=bucket(p.z);
            Point *q=out+(k*8+s)*12;
            int count=0;
            for(int b=y-1;b<=y+1;b++)for(int c=z-1;c<=z+1;c++)for(int a=x-1;a<=x+1;a++)
                for(int j=head[hashCell(a,b,c)];j!=-1;j=next[j]){
                    if(id==j||count==12)continue;
                    auto d=(p-now[j].p)*1000.f;
                    float span=(now[id].r+now[j].r)*1000.f;
                    if(length(d)<span+.45f)q[count++]={d,min(span,length(d))};
                }
        }
    }
}
