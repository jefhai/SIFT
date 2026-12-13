// Standalone check, deliberately compiled separately from the plugin.
#include "../Talus.cpp"
#include <cassert>
#include <chrono>
#include <cstdio>

static float ramp(float t,float start,float end) {
    return clamp((t-start)/(end-start),0.f,1.f);
}

static void apertures() {
    auto* w=static_cast<World*>(Create(0));
    Pose p{0,.13f,0,0,0,23};
    for(int a=5;a<=23;++a) {
        p.slats=a;
        Step(w,0,&p);
        float pitch=.109f/(a+1), gap=pitch-.003f;
        for(int i=0;i<W;++i) for(int k=0;k<7;++k) {
            const auto& s=w->slit[i][k];
            float r=w->sizes[k].r;
            if(gap<=2*r) { assert(s.span==0); continue; }
            assert(s.span>0 && s.speed>0);
            float axis=-.0545f+(std::floor((s.start+.0545f)/pitch)+.5f)*pitch;
            assert(s.start-r>=axis-gap*.5f-1e-7f);
            assert(s.start+s.span+r<=axis+gap*.5f+1e-7f);
        }
    }
    // A solitary grain in the coarsest class remains supported on narrow slits.
    auto& col=w->load[8*W+9];
    col.push(6,w->sizes[6].volume); ++w->loose;
    double original=Mass(w);
    for(int f=0;f<12;++f) Step(w,1.f/60,&p);
    assert(col.beads.size()==1 && w->air.empty());
    p.slats=5;
    for(int f=0;f<12;++f) Step(w,1.f/60,&p);
    assert(col.beads.empty() && std::abs(Mass(w)-original)<1e-9);
    Destroy(w);
}

static double scene(int slots) {
    using Clock=std::chrono::steady_clock;
    auto* w=static_cast<World*>(Create(29));
    auto m=Mass(w);
    assert(std::abs(m-8.357807562)<1e-8);
    std::vector<Grain> g(700000);
    auto skin=Read(w,g.data(),int(g.size()));
    assert(skin>300000 && skin<335000);
    assert(Read(w,nullptr,100)==0 && Read(w,g.data(),7)==7);
    int peak=0,rain=0,above=0;
    double held=0,err=0,ms=0,mx=0;
    for(int f=0;f<210;++f) {
        float t=f/60.f;
        float lower=ramp(t,.1f,.4f), lift=ramp(t,.8f,1.1f), tip=ramp(t,2.35f,2.7f);
        Pose pose{.03f,.092f-.068f*lower+.099f*lift,-.070f+.14f*ramp(t,.4f,.8f),
                  .22f-.36f*lift+1.04f*tip,-.15f,slots};
        auto start=Clock::now();
        Step(w,1.f/60,&pose);
        int n=Read(w,g.data(),int(g.size()));
        double elapsed=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
        ms+=elapsed; mx=max(mx,elapsed);
        err=max(err,std::abs(Mass(w)-m));
        assert(n==skin+w->loose && n<int(g.size()));
        auto heldN=w->loose-int(w->air.size());
        peak=max(peak,heldN);
        rain=max(rain,int(w->air.size()));
        if (f==110) {
            for (auto& c:w->load) held+=c.volume*bulk;
        }
        if ((f%30)==0) {
            double total=0;
            float hi=0,lo=.5f;
            for(auto& c:w->load) {
                total+=c.volume*bulk;
                double vol=0;
                for(auto k:c.beads) vol+=w->sizes[k].volume;
                assert(std::abs(c.volume-vol)<1e-12);
            }
            for (auto& c:w->cells) {
                hi=max(hi,float(w->h[c.cell]));
                lo=min(lo,float(w->h[c.cell]));
            }
            printf("%2d slats | %5.2f s | %.1f g held | %6d in flight | %.1f..%.1f mm bed | %.2f ms\n",
                    slots,t,total*1000,int(w->air.size()),1000*lo,1000*hi,elapsed);
            assert(hi<.116f && lo>=0);
            for(int i=0;i<n;++i) {
                auto p=g[i];
                assert(std::isfinite(p.x+p.y+p.z+p.r));
                assert(p.r>=.0005f && p.r<=.00168f);
                if(p.y>.20f) ++above;
            }
        }
    }
    printf("%2d slats | avg %.2f ms, max %.2f ms | peak %d up, %d falling, %d above 200mm | max mass drift %.4g kg\n",
            slots,ms/210,mx,peak,rain,above,err);
    assert(err<1e-9 && rain>500 && peak>5000);
    assert(w->loose<peak/10);
    Destroy(w);
    return held;
}

int main() {
    apertures();
    double open=scene(5), mid=scene(13), fine=scene(23);
    printf("Mass after 0.73 seconds at height = %.1f, %.1f, %.1f g\n",1000*open,1000*mid,1000*fine);
    assert(open<fine && mid<fine);
    return 0;
}
