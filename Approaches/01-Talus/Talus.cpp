// Talus | Conservative, two-scale dry granular simulation. All distances in metres.
#include "../Shared.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace {
using std::clamp;
using std::max;
using std::min;
using Byte = uint8_t;
constexpr float G = 9.80665f, mu = .675f;
constexpr double pi = 3.141592653589793, bulk = 960., packing = .60;
constexpr double area = .5 * .35 - (4 - pi) * .032 * .032;
constexpr int NX = 160, NZ = 112, NB = NX * NZ;
constexpr float d = .5f / NX;
constexpr int W = 26, L = 32;
constexpr float dx = .106f / W, dz = .128f / L;
constexpr double da = double(dx) * dz;
constexpr int maxLoose = 360000;

struct Vec {
    float x, y, z;
    Vec operator+(Vec b) const { return {x+b.x, y+b.y, z+b.z}; }
    Vec operator-(Vec b) const { return {x-b.x, y-b.y, z-b.z}; }
    Vec operator*(float k) const { return {x*k,y*k,z*k}; }
};
struct Frame {
    Vec p, x, y, z;
    float c,s;
    explicit Frame(const Pose& a) {
        c = std::cos(a.pitch); s = std::sin(a.pitch);
        float u = std::cos(a.yaw), v = std::sin(a.yaw);
        p = {a.x,a.y,a.z};
        x = {u,0,-v}; y = {v*s,c,u*s}; z = {v*c,-s,u*c};
    }
    Vec world(float a, float b, float h) const { return p + x*a + y*b + z*h; }
};

// A grain displaces its pore volume on entering either densely packed region.
struct Size { float r; double volume; };
struct Column {
    std::vector<Byte> beads;
    double volume = 0;
    float clock = 0;
    float height() const { return float(volume / da); }
    void push(Byte k, double v) { beads.push_back(k); volume += v; }
    void remove(size_t j, double v) {
        beads[j] = beads.back();
        beads.pop_back();
        volume = beads.empty() ? 0 : volume - v;
    }
};
struct Drop { Vec p,v; Byte size; bool bounced; };
struct Sample { int cell; float ax, az, offset; };
struct Slot {
    // The interval is already eroded by the grain radius at each solid edge.
    float start, span, speed;
};
struct Site { int cell; float x,z; };

struct World {
    uint32_t seed;
    int step = 0, slots = 0, loose = 0;
    bool started = false, changed = true;
    Pose last{};
    Vec vSmoothed{};
    float slideX = 0, slideZ = 0;
    double cellArea;
    Size sizes[7];
    Slot slit[W][7]{};
    double h[NB]{};
    float ceiling[NB]{};
    Column load[W*L];
    std::vector<Site> cells;
    std::vector<Drop> air;
    std::vector<Grain> surface;
    std::vector<Sample> samples;
    int perimeter[NB]{};

    uint32_t random() {
        seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
        return seed;
    }
    float unit() { return float(random() >> 8) * (1.f/16777216.f); }
    Byte draw() {
        const float f = unit();
        return f < .22428f ? 0 : f < .43017f ? 1 : f < .62981f ? 2 :
               f < .79788f ? 3 : f < .91723f ? 4 : f < .97785f ? 5 : 6;
    }
    static float xMid(int i) { return -.053f + (i+.5f)*dx; }
    static float zMid(int j) { return -.064f + (j+.5f)*dz; }
    static bool inside(float x, float z) {
        float a = max(std::abs(x)-.218f,0.f), b = max(std::abs(z)-.143f,0.f);
        return a*a+b*b <= .032f*.032f;
    }
    int grid(float x,float z) const {
        int i = clamp(int((x+.25f)/d),0,NX-1), j = clamp(int((z+.175f)/d),0,NZ-1);
        return perimeter[i + NX*j];
    }
    explicit World(unsigned int key) : seed(key ? key : 1u) {
        constexpr double sieve[] = {1,1.19,1.41,1.68,2,2.36,2.8,3.35};
        for (int n=0; n<7; ++n) {
            double r = .0005 * std::sqrt(sieve[n]*sieve[n+1]);
            sizes[n] = {float(r), (4./3.) * pi * r*r*r / packing};
        }
        air.reserve(80000);
        for (auto& c : load) { c.beads.reserve(180); c.clock = .002f*unit(); }
        double mean = 0;
        for (int j=0; j<NZ; ++j) for (int i=0; i<NX; ++i) {
            int n = j*NX+i;
            float x = (i+.5f)*d-.25f, z = (j+.5f)*d-.175f;
            if (!inside(x,z)) {
                // Map all out-of-domain corner samples to a valid border cell.
                int a=i,b=j;
                do { a += x<0 ? 1:-1; b += z<0 ? 1:-1; }
                while (!inside((a+.5f)*d-.25f,(b+.5f)*d-.175f));
                perimeter[n] = b*NX+a;
                continue;
            }
            perimeter[n] = n;
            cells.push_back({n,x,z});
            h[n] = .05 + .0009*std::sin(72*x+18*z)*std::sin(53*z-9*x)
                        + .00045*std::sin(119*z+49*x) + .00035*(unit()-.5f);
            mean += h[n];
        }
        cellArea = area / cells.size();
        for (auto& c:cells) h[c.cell] += .05 - mean/cells.size();

        // Two staggered skins sample the continuum. These points carry no extra mass.
        surface.reserve(18*NB); samples.reserve(18*NB);
        for (int layer=0; layer<2; ++layer) {
            for (int j=0; j<3*NZ; ++j) for (int i=0; i<3*NX; ++i) {
                float u = (i+.5f+.82f*(unit()-.5f))/3, v = (j+.5f+.82f*(unit()-.5f))/3;
                float x = u*d-.25f, z = v*d-.175f;
                if (!inside(x,z)) continue;
                float r = sizes[draw()].r;
                float fx = clamp(u-.5f,0.f,NX-1.001f), fz = clamp(v-.5f,0.f,NZ-1.001f);
                float y = -.0009f-r*.22f + (unit()-.5f)*.00095f - .00128f*layer;
                surface.push_back({x,0,z,r});
                samples.push_back({int(fx)+int(fz)*NX, fx-int(fx), fz-int(fz), y});
            }
        }
    }

    // Cache aperture erosion and long-slot discharge speed for each size and column.
    void aperture(int count) {
        slots = count;
        float pitch = .109f / (count+1), gap = pitch-.003f;
        for (int i=0; i<W; ++i) for (int k=0; k<7; ++k) {
            float r = sizes[k].r, x = xMid(i);
            float axis = -.0545f + (std::floor((x+.0545f)/pitch)+.5f)*pitch;
            float clear = max(0.f,gap-2*r), xs = max(x-dx*.5f,axis-clear*.5f);
            float span = max(0.f,min(x+dx*.5f,axis+clear*.5f)-xs);
            // A buried layer can feed adjacent apertures laterally.
            if (span<=0 && clear>0) { xs = axis-.5f*clear; span = clear; }
            float speed = .58f*std::sqrt(G*clear)*(clear/pitch);
            slit[i][k] = {xs,span,speed};
        }
    }

    // A moving floor clips occupied columns. The submerged part blocks incoming avalanches.
    void cut(const Frame& b, const Frame& old) {
        float inv = 1.f/max(.20f,b.c);
        float advance = (b.p.x-old.p.x)*b.x.x + (b.p.z-old.p.z)*b.x.z;
        float ahead = (b.p.z-old.p.z)*b.x.x - (b.p.x-old.p.x)*b.x.z;
        for (const Site& t : cells) {
            int n = t.cell;
            ceiling[n] = .5f;
            float px = t.x-b.p.x, pz = t.z-b.p.z;
            if (std::abs(px)>.087f || std::abs(pz)>.087f) continue;
            float x = px*b.x.x + pz*b.x.z;
            float z = (pz*b.x.x - px*b.x.z)*inv;
            if (std::abs(x)>.056f || std::abs(z)>.064f) continue;
            float floor = b.p.y - z*b.s;
            float cap = max(0.f,floor - .003f*inv);
            ceiling[n] = cap;
            if (h[n] <= cap+.00011f) continue;

            int i = clamp(int((x+.053f)/dx),0,W-1), j = clamp(int((z+.064f)/dz),0,L-1);
            Column& c = load[j*W+i];
            bool side = std::abs(x)>.053f || z<-.061f;
            bool plow = side || (x*advance>0 && std::abs(x)>.050f) || (ahead<0 && z<-.058f);
            // Only newly exposed bulk material is converted. Never invent a partial grain.
            double left = (h[n]-cap)*cellArea;
            double limit = da*(.042f-.015f*(z+.064f)/.128f);
            if (!plow && loose<maxLoose) {
                while (c.volume < limit && loose<maxLoose) {
                    Byte k=draw(); double v=sizes[k].volume;
                    if (v>left) break;
                    c.push(k,v); left -= v; ++loose;
                }
            }
            h[n] = cap + left/cellArea;
            // Material past the side walls or over a full basket moves out of the footprint.
            if ((plow || c.volume>=limit || loose>=maxLoose) && left>0) {
                Vec spill;
                if (std::abs(x)>.040f || std::abs(z)<.037f)
                    spill=b.world(std::copysign(.062f,x),0,z);
                else spill=b.world(x,0,std::copysign(.064f+.007f*inv,z));
                int dst=grid(spill.x,spill.z);
                if (dst!=n) {
                    h[n]=cap;
                    h[dst]+=left/cellArea;
                }
            }
            changed=true;
        }
    }
    // A row of material pushed off a rigid wall cannot stack into a thin spire. Fan
    // excess pressure out to available neighbouring columns, then let the surface settle.
    void distribute(int a) {
        constexpr double crest=.089;
        double surplus = h[a]-crest;
        int x=a%NX, z=a/NX;
        for(int width=2; surplus>1e-7 && width<=64; width*=2) {
            double capacity=0;
            int i0=max(0,x-width),i1=min(NX-1,x+width);
            int j0=max(0,z-width),j1=min(NZ-1,z+width);
            for(int j=j0;j<=j1;++j) for(int n=j*NX+i0;n<=j*NX+i1;++n) {
                if (perimeter[n]==n) capacity+=max(0.,min(double(ceiling[n]),crest)-h[n]);
            }
            if (capacity<=0) continue;
            double fraction=min(1.,surplus/capacity);
            for(int j=j0;j<=j1;++j) for(int n=j*NX+i0;n<=j*NX+i1;++n) {
                if (perimeter[n]==n) h[n]+=max(0.,min(double(ceiling[n]),crest)-h[n])*fraction;
            }
            surplus-=capacity*fraction;
            h[a]=crest+surplus;
            changed=true;
        }
    }
    void relax(int a, int b, double threshold, double rate) {
        double q = h[a] - h[b];
        if (std::abs(q)<=threshold) return;
        if (q<0) { std::swap(a,b); q=-q; }
        double v=min((q-threshold)*rate, double(ceiling[b])-h[b]);
        if (v>1.e-8) { h[a]-=v; h[b]+=v; changed=true; }
    }
    void avalanche(float dt) {
        double rate = min(.33, 64.*dt);
        constexpr double slope = mu*d;
        for (size_t i=0, n=cells.size(); i<n; ++i) {
            int a=cells[step&1 ? n-1-i:i].cell;
            if (h[a]>.0890001) distribute(a);
            int col = a%NX;
            if (col<NX-1 && perimeter[a+1]==a+1) relax(a,a+1,slope,rate);
            if (a<NB-NX) {
                if (perimeter[a+NX]==a+NX) relax(a,a+NX,slope,rate);
                if (col<NX-1 && perimeter[a+NX+1]==a+NX+1) relax(a,a+NX+1,1.41421356*slope,rate*.7);
                if (col>0 && perimeter[a+NX-1]==a+NX-1) relax(a,a+NX-1,1.41421356*slope,rate*.7);
            }
        }
    }
    // Stochastic rounding keeps sub-grain fluxes unbiased without fractional particles.
    bool enough(double remaining, double grain) {
        return remaining>=grain || (remaining>0 && remaining>unit()*grain);
    }
    void exchange(int a,int b,float bias,float tol,float fraction) {
        float dh = load[a].height()-load[b].height()+bias;
        if (std::abs(dh)<=tol+.0004f) return;
        if (dh<0) { std::swap(a,b); dh=-dh; }
        Column& src=load[a]; Column& dst=load[b];
        double budget=da*(dh-tol)*fraction;
        while(!src.beads.empty() && budget>0) {
            Byte k=src.beads.back(); double v=sizes[k].volume;
            if (!enough(budget,v)) break;
            src.remove(src.beads.size()-1,v); dst.push(k,v); budget-=v;
        }
    }
    void spill(Column& c,double budget, const Frame& b,const Frame& old,
               float dt, int i,int j,int sx,int sz,float slide) {
        while(!c.beads.empty() && budget>0) {
            Byte k=c.beads.back(); double v=sizes[k].volume;
            if (!enough(budget,v)) break;
            float r=sizes[k].r, x=sx ? sx*(.057f+r) : xMid(i)+dx*(unit()-.5f);
            float z=sz ? sz*(.065f+r) : zMid(j)+dz*(unit()-.5f);
            float y=max(r,c.height()*(.55f+.45f*unit()));
            Vec p=b.world(x,y,z);
            Vec velocity=(p-old.world(x,y,z))*(1/dt) + (b.x*float(sx)+b.z*float(sz))*(.08f+slide+.07f*unit());
            air.push_back({p,velocity,k,false});
            c.remove(c.beads.size()-1,v); budget-=v;
        }
    }
    void sift(Column& c, int i,int j,const Frame& b,const Frame& old,float dt,float shake) {
        float z=zMid(j), x=xMid(i);
        if (z<=-.052f || z>=.053f || std::abs(z)<.0025f || c.beads.empty()) return;
        Vec bottom=b.world(x,-.003f,z);
        float empty=bottom.y-float(h[grid(bottom.x,bottom.z)]);
        if(empty<=.00065f) return;
        float drive=std::sqrt(max(0.f,b.c)) * (1.f+.6f*shake)*min(1.f,empty/.004f);
        // One clock per patch. A coarse bridge can be loosened by agitation.
        c.clock=min(c.clock+dt,.35f);
        while(!c.beads.empty()) {
            int count=min(int(c.beads.size()),int(3+shake*12));
            int n=0;
            while(n<count && slit[i][c.beads[n]].span<=0) ++n;
            if(n==count) { c.clock=0; break; }
            Byte k=c.beads[n];
            const auto& slot=slit[i][k];
            float r=sizes[k].r;
            float time=float(sizes[k].volume/da)/(drive*slot.speed);
            if(c.clock<time) break;
            float a=slot.start+slot.span*unit();
            float u=clamp(z+dz*(unit()-.5f),-.052f+r,.053f-r);
            u=std::copysign(max(std::abs(u),.0025f+r),u);
            Vec p=b.world(a,-.003f-r,u);
            Vec vel=(p-old.world(a,-.003f-r,u))*(1/dt) - b.y*(slot.speed+.04f)
                   + b.x*((unit()-.5f)*.036f) + b.z*((unit()-.5f)*.036f);
            air.push_back({p,vel,k,false});
            c.remove(n,sizes[k].volume); c.clock-=time;
        }
    }
    void slide(int a,int b,float frac) {
        Column& src=load[a]; Column& dst=load[b];
        double budget=src.volume*frac;
        while (!src.beads.empty() && budget>0) {
            Byte k=src.beads.back(); double v=sizes[k].volume;
            if (!enough(budget,v)) break;
            src.remove(src.beads.size()-1,v); dst.push(k,v); budget-=v;
        }
    }
    void basket(const Frame& b,const Frame& old,float dt) {
        Vec vel=(b.p-old.p)*(1/dt);
        Vec acc=(vel-vSmoothed)*(1.f/.035f);
        vSmoothed=vSmoothed+acc*dt;
        float ax=clamp(-(acc.x*b.x.x+acc.z*b.x.z),-14.f,14.f);
        float az=G*b.s-clamp(acc.x*b.z.x+acc.y*b.z.y+acc.z*b.z.z,-14.f,14.f);
        float an=clamp(G*b.c+acc.x*b.y.x+acc.y*b.y.y+acc.z*b.y.z,1.f,20.f);
        slideX+=ax*dt; slideZ+=az*dt;
        float speed=std::sqrt(slideX*slideX+slideZ*slideZ);
        float brake=min(.6f,max(0.f,speed-mu*an*dt))/max(.0001f,speed);
        slideX*=brake; slideZ*=brake;
        if (loose==int(air.size())) return;
        float tiltX=clamp(ax/an,-mu,mu), tiltZ=clamp(az/an,-mu,mu);
        float rate=min(.35f,70.f*dt);
        float shake=min(1.f,(std::abs(ax)+std::abs(az-G*b.s))/12.f);
        for (int q=0;q<L*W;++q) {
            int a=(step&1)?q:L*W-1-q;
            if (a%W+1<W) exchange(a,a+1,tiltX*dx,mu*dx,rate);
            if (a+W<L*W) exchange(a,a+W,tiltZ*dz,mu*dz,rate);
        }
        // Advect downhill first so a grain crosses at most one cell per axis per substep.
        for(int z=0;z<L;++z) for(int x=0;x<W;++x) {
            int i=slideX>0?W-1-x:x, j=slideZ>0?L-1-z:z, n=i+j*W;
            Column& c=load[n];
            if (c.beads.empty()) continue;
            int sx=slideX>0 ? 1:-1, sz=slideZ>0 ? 1:-1;
            if (i+sx>=0 && i+sx<W) slide(n,n+sx,min(.85f,std::abs(slideX)*dt/dx));
            if (j+sz>=0 && j+sz<L) slide(n,n+sz*W,min(.85f,std::abs(slideZ)*dt/dz));
            float side=.042f-.036f*(j+.5f)/L;
            if (j==L-1) {
                double budget=max(c.volume*min(.85f,max(slideZ,0.f)*dt/dz),
                    (c.volume-da*dz*.5f*(mu-tiltZ))*rate);
                spill(c,budget,b,old,dt,i,j,0,1,max(slideZ,0.f));
            } else if (!j && c.height()>.042f) {
                spill(c,(c.volume-.042*da)*rate,b,old,dt,i,j,0,-1,max(-slideZ,0.f));
            } else if ((!i || i==W-1) && c.height()>side) {
                spill(c,(c.volume-side*da)*rate,b,old,dt,i,j,i?1:-1,0,std::abs(slideX));
            }
            sift(c,i,j,b,old,dt,shake);
        }
    }
    void flight(float dt) {
        size_t kept=0;
        for (auto& a:air) {
            a.p=a.p+a.v*dt; a.p.y-=.5f*G*dt*dt; a.v.y-=G*dt;
            float r=sizes[a.size].r;
            float x=a.p.x-clamp(a.p.x,-.218f,.218f), z=a.p.z-clamp(a.p.z,-.143f,.143f);
            float radius=.032f-r, sq=x*x+z*z;
            if (sq>radius*radius) {
                float len=std::sqrt(sq);
                x/=len; z/=len;
                a.p.x-=x*(len-radius); a.p.z-=z*(len-radius);
                float outward=max(0.f,a.v.x*x+a.v.z*z);
                a.v.x-=1.18f*outward*x; a.v.z-=1.18f*outward*z;
            }
            int n=grid(a.p.x,a.p.z);
            if (a.p.y<=h[n]+r) {
                if (!a.bounced && a.v.y<-.60f && ceiling[n]>h[n]+.008) {
                    a.bounced=true;
                    a.p.y=float(h[n])+r;
                    a.v.y*=-.17f; a.v.x=a.v.x*.46f+(unit()-.5f)*.075f;
                    a.v.z=a.v.z*.46f+(unit()-.5f)*.075f;
                } else {
                    h[n]+=sizes[a.size].volume/cellArea;
                    changed=true;
                    --loose;
                    continue;
                }
            }
            if (&a!=&air[kept]) air[kept]=a;
            ++kept;
        }
        air.resize(kept);
    }
    void tick(float seconds, Pose p) {
        if (!std::isfinite(seconds+p.x+p.y+p.z+p.pitch+p.yaw)) return;
        p.pitch=clamp(p.pitch,-1.35f,1.35f);
        p.slats=clamp(p.slats,5,23);
        if (!started) { last=p; started=true; }
        if (p.slats!=slots) aperture(p.slats);
        if (seconds<=0) return;
        seconds=min(seconds,.125f);
        int count=clamp(int(std::ceil(seconds*240.f-.0001f)),1,30);
        float dt=seconds/count;
        Frame old(last);
        float turn=std::remainder(p.yaw-last.yaw,float(2*pi));
        for (int j=1;j<=count;++j) {
            float t=float(j)/count;
            Frame b(Pose{last.x+(p.x-last.x)*t,last.y+(p.y-last.y)*t,last.z+(p.z-last.z)*t,
                         last.pitch+(p.pitch-last.pitch)*t,last.yaw+turn*t,slots});
            cut(b,old);
            basket(b,old,dt);
            flight(dt);
            avalanche(dt);
            old=b;
            ++step;
        }
        last=p;
    }
    int read(Grain* out, int limit) {
        if (!out || limit<1) return 0;
        if (changed) {
            float hh[NB];
            for(int n=0;n<NB;++n) hh[n]=float(h[perimeter[n]]);
            for (size_t n=0;n<samples.size();++n) {
                const Sample& a=samples[n];
                const float* q=&hh[a.cell];
                float l=q[0]+a.ax*(q[1]-q[0]), u=q[NX]+a.ax*(q[NX+1]-q[NX]);
                surface[n].y=l+a.az*(u-l)+a.offset;
            }
            changed=false;
        }
        int n=min(limit,int(surface.size()));
        std::memcpy(out,surface.data(),n*sizeof(Grain));
        for (const auto& a:air) {
            if (n>=limit) return n;
            out[n++]={a.p.x,a.p.y,a.p.z,sizes[a.size].r};
        }
        if (loose==int(air.size())) return n;
        Frame b(last);
        for(int j=0;j<L;++j) for(int i=0;i<W;++i) {
            auto& c=load[j*W+i];
            unsigned int rank=0, code=uint32_t(j*W+i+107)*2654435761u;
            float y=0;
            for (Byte k:c.beads) {
                if (n>=limit) return n;
                float r=sizes[k].r, dh=float(sizes[k].volume/da);
                code=code*1664525u+1013904223u;
                float a=(code>>16)/65536.f-.5f, e=(code&65535)/65536.f-.5f;
                float x=xMid(i)+dx*((rank&1?.24f:-.24f)+.28f*a);
                float z=zMid(j)+dz*((rank&2?.24f:-.24f)+.28f*e);
                Vec p=b.world(clamp(x,-.053f+r,.053f-r),max(y+.5f*dh,r),clamp(z,-.064f+r,.064f-r));
                out[n++]={p.x,p.y,p.z,r};
                ++rank; y+=dh;
            }
        }
        return n;
    }
    double mass() const {
        double volume=0;
        for(const auto& c:cells) volume+=h[c.cell]*cellArea;
        for(const auto& c:load) volume+=c.volume;
        for(const auto& a:air) volume+=sizes[a.size].volume;
        return volume*bulk;
    }
};
}

#define API extern "C" __declspec(dllexport)
#ifndef SIFT_TALUS_EMBED
API void* Create(int seed) { return new World(unsigned(seed)); }
API void Destroy(void* w) { delete static_cast<World*>(w); }
API void Step(void* w,float seconds,const Pose* p) { if (w && p) static_cast<World*>(w)->tick(seconds,*p); }
API int Read(void* w,Grain* dest,int capacity) { return w ? static_cast<World*>(w)->read(dest,capacity) : 0; }
API double Mass(void* w) { return w ? static_cast<World*>(w)->mass() : 0; }
#endif
