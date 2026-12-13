#pragma once
#include <algorithm>
#include <cmath>
#include <vector>

namespace ex10 {
struct V {
    double x=0,y=0,z=0;
    V operator+(V q)const{return{x+q.x,y+q.y,z+q.z};}
    V operator-(V q)const{return{x-q.x,y-q.y,z-q.z};}
    V operator*(double s)const{return{x*s,y*s,z*s};}
    void operator+=(V q){*this=*this+q;}
    void operator-=(V q){*this=*this-q;}
};
inline double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline double norm2(V a){return dot(a,a);}
inline V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
struct Box{V c,h;};
struct Pose {V c;double pitch,yaw;};
struct Frame {
    V c,x,y,z;
    Frame(Pose p):c(p.c){
        double a=cos(p.yaw),b=sin(p.yaw),k=cos(p.pitch),l=sin(p.pitch);
        x={a,0,-b};y={b*l,k,a*l};z={b*k,-l,a*k};
    }
    V local(V a)const{a-=c;return{dot(a,x),dot(a,y),dot(a,z)};}
    V dir(V a)const{return x*a.x+y*a.y+z*a.z;}
    V world(V a)const{return c+dir(a);}
};
struct Surface{double distance=1;V normal{},travel{};};
inline Surface plate(V q,const std::vector<Box>& boxes){
    Surface s;
    for(auto b:boxes){
        V a=q-b.c;
        V d{a.x-std::clamp(a.x,-b.h.x,b.h.x),a.y-std::clamp(a.y,-b.h.y,b.h.y),a.z-std::clamp(a.z,-b.h.z,b.h.z)};
        double dd=norm2(d);
        if(dd>1e-20){
            if(s.distance>0&&dd<s.distance*s.distance){double len=sqrt(dd);s={len,d*(1/len),{}};}
        }else{
            double x=abs(a.x)-b.h.x,y=abs(a.y)-b.h.y,z=abs(a.z)-b.h.z;
            double e=std::max({x,y,z});
            if(e<s.distance)s={e,e==y?V{0,copysign(1.,a.y),0}:e==x?V{copysign(1.,a.x),0,0}:V{0,0,copysign(1.,a.z)},{}};
        }
    }
    return s;
}
// SI units. Query the next pose at the current particle centre.
inline Surface query(V p,const Frame& old,const Frame& now,const std::vector<Box>& boxes,double hx,double hz){
    V q=now.local(p);
    Surface s=plate(q,boxes);
    s.normal=now.dir(s.normal);s.travel=p-old.world(q);
    if(p.y<s.distance)s={p.y,{0,1,0},{}};
    if(hx-abs(p.x)<s.distance)s={hx-abs(p.x),{-copysign(1.,p.x),0,0},{}};
    if(hz-abs(p.z)<s.distance)s={hz-abs(p.z),{0,0,-copysign(1.,p.z)},{}};
    return s;
}
}

namespace ex9=ex10; // Keep existing feature extractors source-compatible.
