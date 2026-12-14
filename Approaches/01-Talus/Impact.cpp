// Interactive Talus extension. Keep the original world and transfer rules.
#define SIFT_TALUS_EMBED
#include "Talus.cpp"

namespace {
float dot(Vec a, Vec b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
struct Interactive : World {
    using World::World;
    bool ballMode=false;
    Vec center{},velocity{};
    float radius=0;

    void removeScoop() {
        // Existing airborne grains keep their state. Release supported beads
        // in the previous basket frame, retaining every original size class.
        if (started && loose>int(air.size())) {
            Frame basketPose(last);
            for (int j=0;j<L;++j) for(int i=0;i<W;++i) {
                auto& column=load[j*W+i];
                float height=0;
                unsigned rank=0;
                uint32_t code=uint32_t(j*W+i+107)*2654435761u;
                for (Byte k:column.beads) {
                    float dh=float(sizes[k].volume/da);
                    // Match the stable placement used by World::read.
                    code=code*1664525u+1013904223u;
                    float a=(code>>16)/65536.f-.5f, e=(code&65535)/65536.f-.5f;
                    float x=xMid(i)+dx*((rank&1?.24f:-.24f)+.28f*a);
                    float z=zMid(j)+dz*((rank&2?.24f:-.24f)+.28f*e);
                    float r=sizes[k].r;
                    Vec p=basketPose.world(clamp(x,-.053f+r,.053f-r),max(height+.5f*dh,r),
                                           clamp(z,-.064f+r,.064f-r));
                    air.push_back({p,vSmoothed,k,false});
                    ++rank;
                    height+=dh;
                }
                column.beads.clear();
                column.volume=0;
            }
        }
        for(const Site& site:cells)ceiling[site.cell]=.5f;
        vSmoothed={};
        slideX=slideZ=0;
        started=false;
        ballMode=true;
    }

    // Same rounded inner wall and rolled rim profile as the GPU sphere.
    void band(float x0,float y0,float x1,float y1) {
        float x=center.x-clamp(center.x,-.218f,.218f);
        float z=center.z-clamp(center.z,-.143f,.143f);
        float len=std::sqrt(x*x+z*z);
        if(len<1.e-7f)return;
        float q=len-.032f, a=q-clamp(q,x0,x1), b=center.y-clamp(center.y,y0,y1);
        float gap=std::sqrt(a*a+b*b);
        if(gap>=radius || gap<1.e-7f)return;
        Vec n={a*x/(len*gap),b/gap,a*z/(len*gap)};
        center=center+n*(radius-gap);
        velocity=velocity-n*(1.24f*min(0.f,dot(n,velocity)));
    }
    void freeStep(float dt) {
        center=center+velocity*dt;
        center.y-=.5f*G*dt*dt;
        velocity.y-=G*dt;
        band(0,0,.004f,.111f);
        band(.001f,.106f,.015f,.116f);
        float base=inside(center.x,center.z)?0.f:-.011f;
        if(center.y<base+radius) {
            center.y=base+radius;
            velocity.y=max(velocity.y,-.18f*velocity.y);
            velocity.x*=.987f; velocity.z*=.987f;
        }
        if(center.x*center.x+center.z*center.z>1.96f || center.y>1.5f)radius=0;
    }

    void airContact() {
        for(auto& grain:air) {
            Vec delta=grain.p-center;
            float r=radius+sizes[grain.size].r;
            float sq=dot(delta,delta);
            if(sq>=r*r)continue;
            Vec n=sq>1.e-14f?delta*(1.f/std::sqrt(sq)):Vec{0,1,0};
            grain.p=center+n*r;
            grain.v=grain.v-n*(1.15f*min(0.f,dot(grain.v-velocity,n)));
        }
    }

    void displace(float dt) {
        double displaced=0,contactArea=0;
        float r2=radius*radius;
        for(const Site& t:cells) {
            float x=t.x-center.x,z=t.z-center.z,sq=x*x+z*z;
            if(sq>=r2)continue;
            float cap=max(0.f,center.y-std::sqrt(r2-sq));
            ceiling[t.cell]=cap;
            double& height=h[t.cell];
            if(height+.00005>=cap && height>0)contactArea+=cellArea;
            if(height>cap){
                displaced+=(height-cap)*cellArea;
                height=cap;
                changed=true;
            }
        }
        if(!contactArea && !displaced)return;
        float speed=std::sqrt(dot(velocity,velocity));
        // Partition displaced bulk volume between real airborne particles
        // and a footprint annulus. Never debit an incomplete particle.
        double remaining=displaced;
        double lift=displaced*min(.09f,max(0.f,speed-.25f)*.04f);
        while(lift>0 && loose<maxLoose) {
            Byte k=draw();
            if(sizes[k].volume>lift)break;
            float a=unit()*float(2*pi),cx=std::cos(a),cz=std::sin(a);
            float x=center.x+(radius+.002f)*cx,z=center.z+(radius+.002f)*cz;
            if(!inside(x,z))break;
            float scatter=min(.54f,speed*(.12f+.16f*unit()));
            Vec p={x,float(h[grid(x,z)])+sizes[k].r,z};
            Vec v={scatter*cx,.12f+scatter,scatter*cz};
            air.push_back({p,v,k,false});
            lift-=sizes[k].volume;
            remaining-=sizes[k].volume;
            ++loose;
        }
        if(remaining>0) {
            // Normalize only over valid sites, including at the rounded corners.
            auto weight=[&](const Site& t)->double {
                float x=t.x-center.x,z=t.z-center.z,q=(x*x+z*z)/r2;
                return q>=1.f?max(0.f,2.56f-q):0.f;
            };
            double sum=0;
            for(const auto& t:cells)sum+=weight(t);
            if(sum>0)for(const auto& t:cells)h[t.cell]+=remaining*weight(t)/(sum*cellArea);
            else h[grid(center.x,center.z)]+=remaining/cellArea;
        }
        // Approximate bearing resistance and drag. Only the ball sees these
        // empirical terms. The same volume transfer drives the bed reaction.
        double mass=850.*(4./3.)*pi*radius*r2;
        velocity=velocity*float(mass/(mass+2.3*bulk*displaced));
        float impulse=float(680.*contactArea*dt/mass);
        if(velocity.y<0)velocity.y=min(0.f,velocity.y+impulse);
        float slip=std::sqrt(velocity.x*velocity.x+velocity.z*velocity.z);
        float keep=max(0.f,1.f-mu*impulse/max(1.e-7f,slip));
        velocity.x*=keep;
        velocity.z*=keep;
    }
    void updateBall(float time, const float* launch, float* out) {
        if(!ballMode)removeScoop();
        if(launch && launch[3]>0) {
            center={launch[0],launch[1],launch[2]};
            velocity={launch[4],launch[5],launch[6]};
            radius=launch[3];
        }
        if(time>0 && std::isfinite(time)) {
            time=min(.125f,time);
            int count=clamp(int(std::ceil(time*400-.0001f)),1,50);
            float dt=time/count;
            for(int i=0;i<count;++i) {
                for(const Site& t:cells)ceiling[t.cell]=.5f;
                if(radius>0)freeStep(dt);
                if(radius>0)airContact();
                flight(dt);
                if(radius>0)displace(dt);
                avalanche(dt);
                ++step;
            }
        }
        if(out){
            out[0]=center.x;out[1]=center.y;out[2]=center.z;out[3]=radius;
        }
    }
};
}

API void* Create(int seed) { return new Interactive(unsigned(seed)); }
API void Destroy(void* w) { delete static_cast<Interactive*>(w); }
API void Step(void* w,float time,const Pose* p) {
    if(!w || !p)return;
    auto& state=*static_cast<Interactive*>(w);
    if(state.ballMode) {
        state.ballMode=false;
        state.center=state.velocity={};
        state.radius=0;
        state.started=false;
    }
    state.tick(time,*p);
}
API void StepBall(void* w,float time,const float* launch,float* output) {
    if(w)static_cast<Interactive*>(w)->updateBall(time,launch,output);
}
API int Read(void* w,Grain* dest,int n) { return w?static_cast<Interactive*>(w)->read(dest,n):0; }
API double Mass(void* w) { return w?static_cast<Interactive*>(w)->mass():0; }
