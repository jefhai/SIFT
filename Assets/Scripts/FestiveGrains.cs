using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

// Generate the six solid grain sets on one worker per process. These methods
// only use value types and CPU arithmetic. Unity objects stay on the main thread.
internal sealed class FestiveGrains
{
    public static readonly string[] Names={"Christmas tree","Santa","Snowman","Reindeer","Candy cane","Cat poop"};
    public readonly Vector4[] points;
    public readonly uint[] colors;
    public readonly float height;
    static readonly Task<FestiveGrains>[] cache=new Task<FestiveGrains>[6];
    public static Task<FestiveGrains> Get(int kind)=>cache[kind];
    public static void Prepare(int count){
        if(cache[0]!=null)return;
        for(int i=0;i<cache.Length;i++){
            int kind=i;
            cache[i]=i==0?Task.Run(()=>new FestiveGrains(kind,count)):
                cache[i-1].ContinueWith(_=>new FestiveGrains(kind,count),TaskScheduler.Default);
        }
    }
    static float S(float x)=>x*x;
    static bool Egg(float x,float y,float z,float a,float b,float c)=>S(x/a)+S(y/b)+S(z/c)<=1;
    const float Pi=(float)Math.PI;
    static readonly uint[] lights={0xf74641u,0xffbf26u,0x50ccf2u,0xff6296u,0xfff5bfu,0xc73132u};
    static uint Tree(float x,float y,float z){
        if(y>146 && Math.Abs(z)<8){
            // Alternating tips of a five-point star, extruded with a gold ridge.
            float v=y-167;
            float theta=Math.Abs((float)Math.Atan2(x,v));
            theta=Math.Abs((theta+Pi/5)%(2*Pi/5)-Pi/5);
            float a=(float)Math.Sqrt(x*x+v*v);
            if(a*((float)Math.Cos(theta)+2.05f*(float)Math.Sin(theta))<21)
                return x<0 || z<3 ? 0xffb21bu : 0xffe450u;
        }
        float r2=x*x+z*z;
        if(y<26 && r2<24*24)return 0x865237u;
        if(y<15 || y>159 || r2>92*92)return 0;
        float r=(float)Math.Sqrt(r2);
        float t=(float)Math.Atan2(z,x);
        for(int level=2;level>=0;level--){
            float h=y-19-level*39;
            float radius=82-19*level;
            if(h<-4 || h>72)continue;
            float wave=(float)Math.Cos(t*9+level);
            float edge=radius*(1-h/72)+wave*2;
            if(h>6 && h<33 && r>radius-34){
                int bulbs=12-level*3;
                float segment=(t+Pi)*bulbs/(2*Pi)+.5f*level;
                int k=(int)Math.Floor(segment+.5f);
                float q=radius*.76f;
                float d2=S((segment-k)*(2*Pi*q/bulbs))+S(h-17)+S(r-q);
                if(d2<53)return d2>34 && h>20?0xffe9bfu:lights[(k+level*2)%lights.Length];
            }
            if(h<2-2*wave || r>edge)continue;
            if(h<7-1.6f*wave && r>edge-6)return 0xe9fff8u;
            if(Math.Abs(h-32-5*(float)Math.Cos(t*4+level))<1.9f && r>edge-6)return 0xffce46u;
            return level==2?0x29a26cu:level==1?0x13875eu:0x076a51u;
        }
        return 0;
    }
    static uint Candy(float x,float y,float z){
        // One continuous striped hook. The stripe phase follows arc length.
        x-=.17f*(y-90);
        z*=.75f;
        float u=x-5, v=y-106;
        float d, along;
        if(v>=0){
            d=(float)Math.Sqrt(u*u+v*v)-47;
            along=75+47*(float)Math.Atan2(v,-u);
        }else if(u<0){
            d=u+47;along=y-31;
        }else{
            d=u-47;along=75+Pi*47-v;
        }
        float cap=y>106?0:Math.Min(0,y-(u<0?31:93));
        if(d*d+z*z+cap*cap>31*31)return 0;
        if(v<0 && u<0)d=-d;
        float p=(along+10.5f*(float)Math.Atan2(d,z)+180)%66;
        return p<25?0xe01f36u:p<30?0xfffbecu:p<34?0xeb3547u:p<56?0xfff9e9u:p<60?0x1f9763u:0xfff9e9u;
    }
    static uint Surprise(float x,float y,float z){
        // A lopsided, curling pile with a tapered tip and tiny litter flecks.
        if(y>153)return 0;
        float r, dx, dz, shade;
        if(y<43){
            r=71*(float)Math.Sqrt(Math.Max(0,1-S((y-26)/31)));dx=-3;dz=3;shade=0;
        }else if(y<81){
            r=58*(float)Math.Sqrt(Math.Max(0,1-S((y-59)/29)));dx=5;dz=1;shade=1;
        }else if(y<112){
            r=42*(float)Math.Sqrt(Math.Max(0,1-S((y-93)/25)));dx=-2;dz=2;shade=2;
        }else{
            float f=(y-112)/41;
            r=26*(1-f*f);dx=5+10*f-35*f*f;dz=-3+7*f;shade=3;
        }
        float rho=S(x-dx)+S((z-dz)*1.12f);
        if(rho>r*r)return 0;
        if(rho>S(r-5))return 0x633722u;
        return shade<1?0x77422au:shade<2?0x8e4f2eu:0xa86539u;
    }
    static uint Sample(int kind,float x,float y,float z){
        if(kind==0)return Tree(x,y,z);
        if(kind==4)return Candy(x,y,z);
        if(kind==5)return Surprise(x,y,z);
        return WinterFriends.Sample(kind-1,x,y,z);
    }
    struct Site {public Vector3 p;public uint rgb;}
    FestiveGrains(int kind,int count){
        // Estimate occupied volume on a coarse lattice, then refine the spacing
        // until there are enough FCC sites for one full simulation slot.
        int volume=0;
        for(int y=2;y<=190;y+=4)
        for(int z=-90;z<=90;z+=4)
        for(int x=-110;x<=110;x+=4)
            if(Sample(kind,x,y,z)!=0)volume+=64;
        if(volume<200000)throw new InvalidOperationException("Empty figure "+Names[kind]);
        float pitch=(float)Math.Pow(volume/(2.06*count),1.0/3.0);
        var sites=new List<Site>(count+22000);
        for(int attempt=0;attempt<4;++attempt){
            sites.Clear();
            int w=(int)(111/pitch),d=(int)(91/pitch);
            for(int iy=0;iy*pitch<=190;++iy)
            for(int iz=-d;iz<=d;++iz)
            for(int ix=-w+((iy+iz+w)&1);ix<=w;ix+=2){
                float x=ix*pitch,y=iy*pitch,z=iz*pitch;
                uint rgb=Sample(kind,x,y,z);
                if(rgb!=0)sites.Add(new Site{p=new Vector3(x,y,z),rgb=rgb});
            }
            if(sites.Count>=count)break;
            pitch*=.975f;
        }
        if(sites.Count<count)throw new InvalidOperationException("Insufficient grain sites");
        var rng=new System.Random(2077+kind);
        points=new Vector4[count];colors=new uint[count];
        float physical=Math.Min(1.46f,1.058f*pitch);
        float scale=physical/pitch;
        // Each nearest-neighbour separation before jitter is sqrt(2)*physical.
        float upper=physical*.70710678f-.041f;
        float bottom=float.MaxValue,top=float.MinValue;
        float Noise()=>(float)(rng.NextDouble()-.5)*.04f;
        for(int i=0,j=0;j<count;i++){
            if(rng.Next(sites.Count-i)>=count-j)continue;
            var site=sites[i];
            float x=site.p.x*scale+Noise(),y=site.p.y*scale+Noise(),z=site.p.z*scale+Noise();
            float r=upper-(float)rng.NextDouble()*Math.Min(.13f,Math.Max(0,upper-.80f));
            uint c=site.rgb;
            if(kind==5 && rng.Next(45)==0)c=0xc7ba9fu;
            colors[j]=0xff000000u | (c&255)<<16 | (c&0xff00u) | c>>16;
            points[j++]=.001f*new Vector4(.9363292f*x-.3511234f*z,y,-.3511234f*x-.9363292f*z,r);
            bottom=Math.Min(bottom,y-r);top=Math.Max(top,y+r);
        }
        for(int i=0;i<count;i++)points[i].y-=.001f*bottom;
        height=.001f*(top-bottom);
    }
}
