// Small deterministic mechanics tests. They do not consume replay data.
#define DEM_TEST
#include "dem.cpp"
#include <cassert>

double rebound(Material c,bool wall,double dt){
    const double r=.0012;
    Grain a({0,r,0},{0,-1,0},{},r), b({0,-r,0},{},{},r);
    Contact h;
    for(int j=0;j<=int(.02/dt);j++){
        double gap=wall?a.p.y-r:a.p.y-b.p.y-2*r;
        if(gap>0 && j>1)return a.v.y-(wall?0:b.v.y);
        a.f={};b.f={};
        if(wall)contact<true>(a,nullptr,h,{0,1,0},-gap,c,dt);
        else contact<false>(a,&b,h,{0,1,0},-gap,c,dt);
        a.v+=a.f*(a.im*dt);
        b.v+=b.f*(b.im*dt);
        a.p+=a.v*dt;
        b.p+=b.v*dt;
    }
    throw std::runtime_error("No rebound");
}

int main(){
    for(auto [c,e]:std::array<std::pair<Material,double>,3>{{{grains,.2},{bare,.45},{mat,.05}}}){
        double coarse=rebound(c,e!=.2,1./12000),fine=rebound(c,e!=.2,1./24000);
        double finer=rebound(c,e!=.2,1./48000),micro=rebound(c,e!=.2,1./1000000);
        std::cout<<"restitution target, 12k, 24k, 48k, 1MHz: "<<e<<" "<<coarse<<" "<<fine<<" "<<finer<<" "<<micro<<"\n";
        assert(std::abs(micro-e)<.002);
        assert(std::abs(fine-e)<std::abs(coarse-e));
        assert(std::abs(finer-e)<std::abs(fine-e));
    }

    Grain a({0,.0011,0},{1,0,0},{.3,0,0},.0012);
    Grain b({0,-.001,0},{},{},.001);
    Contact h;
    contact<false>(a,&b,h,{0,1,0},.0001,grains,1./12000);
    assert(sq(a.f+b.f)<1.e-26);
    assert(sq(a.torque+b.torque+cross(a.p,a.f)+cross(b.p,b.f))<1.e-26);
    assert(std::abs(std::hypot(a.f.x,a.f.z)/a.f.y-grains.slide)<1.e-9);
    assert(dot(a.torque-b.torque,a.w-b.w)<0);

    // A preloaded spring maintains a static friction force at zero speed.
    a.v={};a.w={};a.f={};a.torque={};
    h=Contact{{.00001,0,0},{0,1,0}};
    contact<true>(a,nullptr,h,{0,1,0},.0001,bare,1./12000);
    assert(std::abs(a.f.x+.00001*.45*bare.k)<1.e-14);
    assert(a.f.y>0);
    contact<true>(a,nullptr,h,{1,0,0},.0001,bare,1./12000);
    assert(std::abs(h.xi.y+.00001)<1.e-14 && h.xi.x==0);

    // A third grain crossing cells must not erase an existing pair's spring.
    Heap heap(bare,1./24000);
    heap.a={a,b,Grain({.2,.08,.01},{},{},.001)};
    heap.update();
    assert(heap.near[1].size()==1);
    heap.near[1][0].history=h;
    heap.a.back().p.z-=.1;
    heap.update();
    assert(sq(heap.near[1][0].history.xi-h.xi)==0);
    heap.a[1].p.x+=.02;
    heap.update();
    assert(heap.near[1].empty());

    // Unconstrained gravitational drop settles to mg/k without a sleep flag.
    Heap drop(bare,1./24000);
    drop.a.emplace_back(V{0,.02,0},V{},V{},.0012);
    for(int i=0;i<24000;i++)drop.tick();
    const auto& g=drop.a[0];
    assert(std::abs(g.p.y-(floorY+g.r-gravity*g.m/bare.k))<1.e-10);
    assert(sq(g.v)<1.e-16);
    std::cout<<"PASS: collision, pair momentum, slip, rolling, static spring, neighbor rebuild, gravity\n";
}

