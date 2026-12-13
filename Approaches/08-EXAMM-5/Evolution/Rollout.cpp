// Paired coarse-step CPU experiment using the actual patch geometry and gravity.
// No frame in the reference states or impulses is fed back to the solver.
#define main dataGenerator
#include "../Data/Generate.cpp"
#undef main
#include <sstream>
struct float2{float x,y;};
float2 operator+(float a,float2 b){return {a+b.x,a+b.y};}
float2 operator*(float2 a,float2 b){return {a.x*b.x,a.y*b.y};}
#include "Replay.inc"

namespace loop {
V bounded(V u,double maxLen){
    if(u.sq()<=maxLen*maxLen)return u;
    return u*(maxLen/u.len());
}
vector<vector<double>> records(const fs::path& file){
    ifstream in(file);string line;
    require(bool(getline(in,line)),"Missing data "+file.string());
    vector<vector<double>> rows;
    while(getline(in,line)){
        replace(line.begin(),line.end(),',',' ');istringstream f(line);
        auto& r=rows.emplace_back();
        for(double x;f>>x;)r.push_back(x);
        require(f.eof()&&!r.empty(),"Invalid row");
    }
    return rows;
}
V entry(const vector<double>& row,unsigned k){return {row.at(k),row.at(k+1),row.at(k+2)};}
struct Sensor {V J,axis;};
struct Memory {bool live=false;float2 hidden{};};
struct Frame {
    int count=0;
    double work=0,body=0,peak=0;
    vector<V> J;
    explicit Frame(size_t n):J(n){}
};
struct Sim {
    Patch p;
    vector<Memory> memory;
    explicit Sim(int k,int d,const fs::path& dir):p(k,3,d),memory(p.springs.size()){
        auto input=records(dir/"input.csv");
        require(int(input.size())==p.n,"Population mismatch");
        for(int i=0;i<p.n;i++){
            auto& a=p.b[i];auto& row=input.at(i);
            require(row[1]==i&&row[2]==a.r&&row[4]==a.m,"Wrong material");
            a.p=entry(row,6);a.v=entry(row,9);a.w=entry(row,12);
        }
        for(auto& row:records(dir/"springs.csv")){
            if(row[0]!=0)continue;
            auto& s=p.springs.at(p.key(int(row[1]),int(row[2])));
            s.active=true;s.n=entry(row,4);s.xi=entry(row,7);
        }
        p.h=p.dt;
    }
    Frame advance(int frame,bool learned,bool stabilized){
        auto old=p.b;
        Frame obs(memory.size());
        double dt=p.dt;
        // Semi-implicit free drift, then a symmetric Jacobi contact pass.
        vector<V> corr(p.n),dv(p.n),dw(p.n),F(p.n);
        vector<int> cnt(p.n);
        p.time=frame*dt;
        for(int i=0;i<p.n;i++){
            auto& a=p.b[i];F[i]=p.body(i);
            a.v=a.v+F[i]*(dt/a.m);a.p=a.p+a.v*dt;
        }
        p.time=(frame+1)*dt;
        vector<V> incident(p.n);
        struct Contact {Edge e;V impulse;int slot;};
        vector<Contact> all;
        p.geometry([&](Edge e){
            int i=e.i,j=e.j,slot=p.key(i,j);
            auto& s=p.springs[slot];auto& h=memory[slot];
            if(e.depth<=0){s={};h={};return;}
            auto& a=p.b[i];
            Grain* b=j<p.n?&p.b[j]:nullptr;
            if(b&&e.n.sq()<.5)throw runtime_error("Contact normal undefined");
            V n=e.n;
            // Use the same finite difference for plate motion throughout
            // the step. The geometry callback itself is sampled at the end.
            if(!b&&((p.kind==Slat&&j>=p.n+5)||((p.kind==Rail||p.kind==Corner)&&j==p.n+2)
                    ||(p.kind==Corner&&j==p.n+4)))e.surface=(p.tool(p.time)-p.tool(p.time-dt))*(1/dt);
            V rel=a.v-(b?b->v:e.surface);
            double rr=a.r+(b?b->r:0);
            double arm=b?clamp(1-e.depth/rr,0.,1.):1.;
            V spin=a.w+(b?b->w:V{});
            if(s.active&&dot(s.n,n)>-.9999)s.xi=carry(s.xi,s.n,n,spin,dt);
            else {s.xi={};h={};}
            s.n=n;s.active=true;
            V rot=a.w*a.r+(b?b->w*b->r:V{});
            V tangentSpeed=tangent(rel,n)-cross(rot*arm,n);
            double slip=tangentSpeed.len(),u=-dot(rel,n);
            double mass=b?a.m*b->m/(a.m+b->m):a.m;
            double depth=b?max(0.,rr-(old[i].p-old[j].p).len()):e.depth;
            float2 scales{1,1};
            if(learned&&b){
                scales=evolvedImpulse(dt,a.r,b->r,mass,depth,u,slip,p.kn,p.kt,p.zn,p.zt,p.mu,h.live,h.hidden);
                h.hidden={float((_Float16)h.hidden.x),float((_Float16)h.hidden.y)};
                h.live=true;
            }
            double push=b?max(0.,1.25*u+min(.08,.20*depth/dt))*scales.x:1.025*max(0.,u);
            // Isolate the new normal decoder in the same offline integrator.
            // Keep the original branch for reproducible selection-time scores.
            if(b&&stabilized)
                push=max(0.,u+scales.x*(.085*max(0.,u)+min(.060,.14*depth/dt)));
            double available=max(0.,u+sqrt(u*u+p.kn/mass*depth*depth));
            push=min(push,available);
            double gain=1.+2.5*arm*arm,mt=mass/gain,ct=2*p.zt*sqrt(p.kt*mass);
            V trial=(s.xi*p.kt+tangentSpeed*(ct+p.kt*dt))*(-dt*scales.y/(mt+dt*(ct+p.kt*dt)));
            double limit=p.mu*push*gain;
            V after=bounded(tangentSpeed+bounded(trial,limit),sqrt(slip*slip+p.kt*s.xi.sq()/mt));
            V shear=after-tangentSpeed;
            s.xi=trial.sq()>limit*limit?(shear*(mt/dt)+after*ct)*(-1/p.kt):s.xi+after*dt;
            s.xi=bounded(s.xi,p.mu*push*mass/(dt*p.kt));
            // The emergency pressure term changes normal separation only.
            // Friction and rolling still use the ordinary impulse budget.
            double separation=push;
            if(b&&stabilized){
                double hard=min(.65,max(0.,depth-.09*rr)*(2.2/dt));
                separation=min(available,max(push,hard));
            }
            V J=n*(mass*separation)+shear*mt;
            V wr=tangent(a.w-(b?b->w:V{}),n);
            double radius=b?a.r*b->r/rr:a.r;
            V L=bounded(wr*(-1./(1./a.I+(b?1./b->I:0))),p.roll*mass*push*radius);
            dv[i]=dv[i]+J*(1/a.m);
            dw[i]=dw[i]+(cross(n*(-a.r*arm),J)+L)*(1/a.I);
            corr[i]=corr[i]+n*(e.depth*mass/a.m);
            cnt[i]++;
            if(b){
                dv[j]=dv[j]-J*(1/b->m);
                dw[j]=dw[j]+(cross(n*(-b->r*arm),J)-L)*(1/b->I);
                corr[j]=corr[j]-n*(e.depth*mass/b->m);
                cnt[j]++;
            }
            all.push_back({e,J,slot});
        });
        // A common Jacobi relaxation preserves the pairwise impulse balance.
        double relax=min(1.,3./max(1,*max_element(cnt.begin(),cnt.end())));
        for(auto& c:all){
            if(c.e.j>=p.n)obs.work+=dot(c.impulse,c.e.surface)*relax;
            else obs.J[c.slot]=c.impulse*relax;
        }
        for(int i=0;i<p.n;i++){
            auto& a=p.b[i];
            a.v=a.v+dv[i]*relax;a.w=a.w+dw[i]*relax;
            a.p=a.p+bounded(corr[i]*min(1.,4./max(1,cnt[i])),.00072);
            obs.body+=dot(F[i],a.p-old[i].p);
            require(isfinite(a.v.sq()+a.p.sq()+a.w.sq()),"Nonfinite state");
        }
        p.geometry([&](Edge e){if(e.j<p.n)obs.peak=max(obs.peak,e.depth);});
        return obs;
    }
};
void run(const fs::path& root,const string& folder,int k,int d,bool learned,bool stabilized,ostream& out){
    auto dir=root/folder;
    Sim s(k,d,dir);
    auto& p=s.p;
    const auto states=records(dir/"states.csv"),reference=records(dir/"trajectory.csv");
    vector<vector<Sensor>> labels(p.frames,vector<Sensor>(p.springs.size()));
    for(auto& r:records(dir/"impulses.csv")){
        auto& y=labels.at(int(r.at(21))).at(p.key(int(r.at(19)),int(r.at(20))));
        y.J=entry(r,28);y.axis=entry(r,22);
    }
    double pos=0,vel=0,spin=0,work=0,refWork=0,diff=0,shear=0,dep=0;
    double initial=p.kinetic()+p.springEnergy(),diss=0,expected=0,body=0;
    int pairs=0;
    for(int f=0;f<p.frames;f++){
        auto frame=s.advance(f,learned,stabilized);
        dep=max(dep,frame.peak);
        work+=frame.work;body+=frame.body;
        refWork+=reference.at(f).at(10);
        expected+=reference.at(f).at(15);
        diss=initial-p.kinetic()-p.springEnergy()+work+body;
        for(int i=0;i<p.n;i++){
            auto& y=states.at(f*p.n+i);
            require(y[0]==f+1&&y[1]==i,"Bad reference frame");
            auto& a=p.b[i];
            pos+=(a.p-entry(y,6)).sq();vel+=(a.v-entry(y,9)).sq();spin+=(a.w-entry(y,12)).sq();
            for(int j=i+1;j<p.n;j++){
                int id=p.key(i,j);
                auto& ref=labels[f][id];
                if(ref.axis.sq()<.5)continue;
                V residual=frame.J[id]-ref.J;
                diff+=residual.len();shear+=tangent(residual,ref.axis).len();
                pairs++;
            }
        }
    }
    require(pairs>0,"Missing reference pairs");
    double n=p.frames*p.n;
    out<<folder<<','<<(learned?"EXAMM":"Analytical")<<','<<p.n<<','<<p.frames<<','<<pairs<<','
       <<1e3*sqrt(pos/n)<<','<<sqrt(vel/n)<<','<<sqrt(spin/n)<<','<<1e9*diff/pairs<<','
       <<1e9*shear/pairs<<','<<1e6*dep<<','<<1e9*work<<','<<1e9*refWork<<','<<1e9*diss<<','
       <<1e9*expected<<','<<1e9*abs(diss-expected)<<'\n';
}
}
int main(int argc,char** argv)try{
    bool stabilized=argc==4&&string(argv[3])=="--stabilized";
    require(argc==3||stabilized,"Rollout.exe DATA OUTPUT.csv [--stabilized]");
    auto out=csv(argv[2],"folder,model,grains,steps,pairs,position_rmse_mm,velocity_rmse_m_s,spin_rmse_rad_s,impulse_mae_nNs,shear_mae_nNs,peak_overlap_um,wall_work_nJ,ref_wall_work_nJ,dissipated_nJ,ref_dissipated_nJ,dissipation_error_nJ");
    for(int k=0;k<Count;k++)for(int div:{1,2,4}){
        char name[100];
        snprintf(name,sizeof(name),"%03d-%s-test-4-d%d",12*k+10+(div==2?1:div==4?2:0),family[k],div);
        for(bool learned:{false,true})loop::run(argv[1],name,k,div,learned,stabilized,out);
    }
    return 0;
}catch(exception& e){cerr<<e.what()<<endl;return 1;}
