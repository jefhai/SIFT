#pragma once
// Reconstruct the temporal join independently, using just the current
// neighbour IDs and the prior tick's outgoing per-contact payloads.
struct Trace {
    using Row=array<uint32_t,4>;
    struct Contact {Row hidden,spring;unsigned age,order;};
    struct Owner {
        unordered_map<unsigned,Contact> last;
        unordered_set<unsigned> seen;
        unsigned id=0;
    };
    array<Owner,TRACE_OWNERS> owners;
    vector<Row> data;
    string path;
    uint64_t visits=0,matches=0,moved=0,returns=0,folds=0,errors=0,nonzero=0;
    static void header(ostream& o){
        o<<"path,frame,step,visits,matches,first,reentered,wake_resets,fold_resets,departed,changed_order,nonzero_springs,max_age,above44um,peak_um,mismatches\n";
    }
    void begin(ID3D11DeviceContext* ctx,State& w,const vector<Grain>& bed,Pose p,const string& label){
        data.resize(TRACE_ROWS);path=label;
        vector<unsigned> picks;
        for(unsigned i=0;i<N;++i){
            const auto& q=bed[i];
            if(abs(q.x-p.x)<.045 && abs(q.z-p.z)<.055 && q.y>.009 && q.y<.047)picks.push_back(i);
        }
        if(picks.size()<owners.size())throw runtime_error("Too few owners");
        mt19937 rng(1947);shuffle(picks.begin(),picks.end(),rng);
        vector<Row> headers(N);
        for(unsigned s=0;s<owners.size();++s){
            owners[s].id=picks[s];headers[picks[s]][2]=s+1;
        }
        unsigned base=(1+SIFT_PARTITIONS)*16;
        D3D11_BOX box{base,0,0,base+N*16,1,1};
        ctx->UpdateSubresource(w.histories.Get(),0,&box,headers.data(),0,0);
    }
    static bool same(const Row& a,const Row& b){
        return a[1]==b[1]&&a[2]==b[2]&&a[3]==b[3];
    }
    static double angleDot(uint32_t one,uint32_t two){
        auto unpack=[](uint32_t word){
            double x=(word&65535)*(2./65535)-1,y=(word>>16)*(2./65535)-1,z=1-abs(x)-abs(y);
            if(z<0){
                double prev=x;
                x=copysign(1-abs(y),prev);y=copysign(1-abs(prev),y);
            }
            double m=sqrt(x*x+y*y+z*z);
            return array<double,3>{x/m,y/m,z/m};
        };
        auto a=unpack(one),b=unpack(two);
        return inner_product(a.begin(),a.end(),b.begin(),0.);
    }
    static float value(unsigned word){float f;memcpy(&f,&word,4);return f;}
    void inspect(int frame,ostream& csv){
        for(unsigned k=0;k<8;++k){
            unsigned total=0,hits=0,births=0,rejoined=0,wake=0,fold=0,left=0,change=0,loaded=0,maxAge=0,deep=0,wrong=0;
            double peak=0;
            for(unsigned s=0;s<owners.size();++s){
                auto& o=owners[s];
                auto* base=data.data()+(k*TRACE_OWNERS+s)*TRACE_STRIDE;
                const auto& info=base[0];
                if(info[0]>TRACE_NEIGHBOURS||info[3])throw runtime_error("Trace owner "+to_string(o.id)+
                    " neighbours "+to_string(info[0])+" overflow "+to_string(info[3])+" frame "+to_string(frame));
                bool waking=info[2]!=0;
                unordered_map<unsigned,Contact> current;
                unsigned retained=0;
                for(unsigned j=0;j<info[0];++j){
                    auto* r=base+1+4*j;
                    unsigned key=(r[0][0]&0x3fffffffu)-1;
                    bool found=r[0][0]&0x80000000u,reused=r[0][0]&0x40000000u;
                    if(key>=N||key==o.id||current.count(key))throw runtime_error("Invalid or repeated peer");
                    retained+=found;
                    auto old=o.last.find(key);
                    bool continuous=old!=o.last.end()&&!waking;
                    if(found!=continuous||(!found&&reused))wrong++;
                    unsigned age=1;
                    if(continuous){
                        auto& c=old->second;
                        ++hits;
                        if(reused){
                            age=c.age+1;
                            if(!same(r[0],c.hidden)||r[1]!=c.spring)wrong++;
                            if(!same(r[1],Row{}))++loaded;
                            if(angleDot(c.spring[0],r[3][0])<-.99991)wrong++;
                        }else{
                            ++fold;if(angleDot(c.spring[0],r[3][0])>-.99989)wrong++;
                        }
                        if(c.order!=j)++change;
                    }else if(old!=o.last.end())++wake;
                    else if(o.seen.count(key))++rejoined;
                    else ++births;
                    if(!reused&&(!same(r[0],Row{})||r[1]!=Row{}))wrong++;
                    double um=1e6*value(r[2][0]);
                    if(!(um>0&&um<3200))throw runtime_error("Bad overlap");
                    deep+=um>44;peak=max(peak,um);
                    for(unsigned a=1;a<4;a++)if(!isfinite(value(r[2][a]))||!isfinite(value(r[3][a])))wrong++;
                    current.emplace(key,Contact{r[2],r[3],age,j});
                    maxAge=max(maxAge,age);o.seen.insert(key);++total;
                }
                if(retained!=info[1])++wrong;
                for(auto& c:o.last)if(!current.count(c.first))++left;
                o.last.swap(current);
            }
            csv<<path<<','<<frame<<','<<(8*(frame-1)+k+1)<<','<<total<<','<<hits<<','<<births<<','<<rejoined
               <<','<<wake<<','<<fold<<','<<left<<','<<change<<','<<loaded<<','<<maxAge<<','<<deep<<','<<peak<<','<<wrong<<'\n';
            visits+=total;matches+=hits;moved+=change;returns+=rejoined;folds+=fold;errors+=wrong;nonzero+=loaded;
        }
    }
    void finish(){
        cout<<path<<" visits="<<visits<<" hits="<<matches<<" reordered="<<moved<<" recontacts="<<returns
            <<" folds="<<folds<<" loaded="<<nonzero<<" errors="<<errors<<endl;
        if(!visits||!matches||!moved||!returns||!nonzero||errors)throw runtime_error("Contact identity audit failed");
    }
};
