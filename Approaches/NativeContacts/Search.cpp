// Native host for both contact studies. Graph.h and the topology exporter
// are shared with SIFT's EXAMM-10 host. See build.py for the pinned inputs.
#include "Common.hpp"
#include <chrono>
struct Batch {
    using Tensor=vector<vector<vector<double>>>;
    Tensor x,y;
    explicit Batch(Path file,int count,int start=0) {
        size_t bytes=15*L*sizeof(float);
        const int available=filesystem::file_size(file)/bytes;
        if(count==0)count=available;
        require(available>=count+start&&count>0,"Invalid number of contact sequences");
        ifstream in(file,ios::binary);in.exceptions(ios::badbit|ios::failbit);
        in.seekg(start*bytes);
        for(int i=0;i<count;i++){
            auto &a=x.emplace_back(I,vector<double>(L)),&b=y.emplace_back(15-I,vector<double>(L));
            array<float,L*15> row;
            in.read((char*)row.data(),bytes);
            for(int t=0;t<L;t++)for(int j=0;j<15;j++){
                double v=row[t*15+j];require(isfinite(v),"Invalid data");
                (j<I?a[j]:b[j-I])[t]=v;
            }
        }
    }
    // Closed-loop V16 scoring, recomputing slip and spin from predicted motion.
    // V17 learns material responses on 16-step observed contact histories.
    double score(Network& net,bool recurrent=true,ostream* ref=nullptr) const {
        double loss=0;
        for(size_t k=0;k<x.size();k++){
            net.reset();
            auto& target=y[k];double v=target[0][0],q=target[1][0],pos=0;
            for(int t=0;t<L;t++){
                array<double,I> a;
                for(int j=0;j<I;j++)a[j]=x[k][j][t];
                if constexpr(I==10){
                    if(t)v+=target[4][t];
                    auto field=[](double z){return z/(.025+abs(z));};
                    a[7]=field(abs(v-q));a[8]=field(abs(q));a[9]=field(v-q)*field(q);
                }
                auto o=net.step(a.data(),recurrent);
                if(ref&&k<16){
                    ref->write((const char*)a.data(),sizeof(a));
                    ref->write((const char*)o.data(),sizeof(o));
                }
                if constexpr(I==10){
                    double s=v-q;
                    v-=.18*(1+o[0])*s+.125*(1+o[1])*q;
                    q+=.43*(1+o[2])*s-.36*(1+o[3])*q;
                    double ev=v-target[2][t],eq=q-target[3][t];
                    pos+=ev;
                    loss+=ev*ev+.5*eq*eq+.003*pos*pos;
                }else{
                    constexpr double w[4]={1.,1.2,16.,6.};
                    for(int j=0;j<4;j++){
                        double e=.5*(o[j]-target[j][t]);
                        loss+=w[j]*e*e;
                    }
                }
            }
        }
        return loss/(x.size()*L);
    }
};
RNN_Genome* startGraph(TimeSeriesSets* sets,WeightRules* rules,int width){
    vector<RNN_Node_Interface*> nodes;
    vector<RNN_Edge*> links;
    vector<RNN_Recurrent_Edge*> delayed;
    auto inputs=sets->get_input_parameter_names(),outputs=sets->get_output_parameter_names();
    int id=0,edge=0;
    for(const auto& name:inputs)nodes.push_back(new RNN_Node(++id,INPUT_LAYER,0.,SIMPLE_NODE,name));
    for(int h=0;h<width;h++){
        auto* unit=new RNN_Node(++id,HIDDEN_LAYER,.5,SIMPLE_NODE);
        for(int j=0;j<I;j++)links.push_back(new RNN_Edge(++edge,nodes[j],unit));
        nodes.push_back(unit);
    }
    for(int j=0;j<width;j++){
        delayed.push_back(new RNN_Recurrent_Edge(++edge,1,nodes[I+(I==10?j%3:0)],nodes[I+j]));
    }
    for(auto& name:outputs){
        auto* node=new RNN_Node(++id,OUTPUT_LAYER,1.,SIMPLE_NODE,name);
        for(int j=0;j<I+width;j++)links.push_back(new RNN_Edge(++edge,nodes[j],node));
        nodes.push_back(node);
    }
    auto* g=new RNN_Genome(nodes,links,delayed,rules);
    g->set_parameter_names(inputs,outputs);
    g->initialize_randomly();
    return g;
}
double check(Network& net,const Batch& b) {
    if(getenv("SIFT_ROLLOUT16"))return 1000*b.score(net);
    double sum=0;
    for(int k=0;k<b.x.size();k++){
        net.reset();
        for(int t=0;t<L;t++){
            array<double,I> a;
            for(int j=0;j<I;j++)a[j]=b.x[k][j][t];
            auto r=net.step(a.data());auto &y=b.y[k];
            if constexpr(I==10){
                double v=y[0][t],q=y[1][t],s=v-q;
                double u=v-.18*(1+r[0])*s-.125*(1+r[1])*q-y[2][t];
                double z=q+.43*(1+r[2])*s-.36*(1+r[3])*q-y[3][t];
                double w=1/(.04+.6*abs(s)+.45*abs(q));
                sum+=w*w*(u*u+.4*z*z);
            }else{
                constexpr double w[4]={1,1.2,16,6};
                for(int j=0;j<4;j++)sum+=w[j]*(r[j]-y[j][t])*(r[j]-y[j][t]);
            }
        }
    }
    return sum/(b.x.size()*L);
}
void publish(RNN_Genome& g,const Path& out,const Batch& valid) {
    g.write_to_file((out/"winner.bin").string());
    RNN_Genome saved((out/"winner.bin").string());
    Network n(saved);
    double delta=abs(check(n,valid)-g.get_best_validation_mse());
    cerr<<"diff "<<delta<<" valid "<<g.get_best_validation_mse()<<" actual "<<check(n,valid)<<" native reread "<<saved.get_mse(saved.get_best_parameters(),valid.x,valid.y)<<endl;require(delta<1e-7,"Export differs from native validation");
    ofstream ref(out/"reference.bin",ios::binary);
    double warm=valid.score(n,true,&ref),cold=valid.score(n,false);
    exportGraph(out,n,g.get_generation_id(),warm,cold);
    cout<<setprecision(10)<<"score "<<warm<<" reset "<<cold<<" native_diff "<<delta<<" hidden "<<n.hidden<<" params "<<n.parameters<<endl;
}
void verifyGradient(RNN_Genome& g, const Batch& batch) {
    unique_ptr<RNN> rnn(g.get_rnn());
    auto params=g.get_best_parameters();
    auto& x=batch.x[1];auto& y=batch.y[1];
    double loss;
    vector<double> grad;
    rnn->get_analytic_gradient(params,x,y,loss,grad,false,true,0.);
    auto objective=[&](){
        rnn->set_weights(params);
        double e=rnn->prediction_mse(x,y,false,true,0.);
        // EXACT propagates the gradient of half the square of its mean loss.
        return .5*e*e;
    };
    double peak=0,err=0;
    const double step=1.e-6;
    for(int i=0;i<params.size();i++) {
        double p=params[i];
        params[i]=p+step;double pos=objective();
        params[i]=p-step;double neg=objective();params[i]=p;
        double numeric=(pos-neg)/(2*step);
        peak=max(peak,abs(numeric));err=max(err,abs(numeric-grad[i]));
    }
    cout<<"Gradient peak "<<peak<<" max abs error "<<err<<endl;
    require(err<1.e-4*peak+1.e-8,"Gradient check failed");
}
int main(int argc,char** argv)try{
    SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
    vector<string> args(argv,argv+argc);
    Log::initialize(args);Log::set_id("main");
    int budget,width,nt,nv,iters;
    string folder,base;
    get_argument(args,"--budget",true,budget);get_argument(args,"--width",true,width);
    get_argument(args,"--train_count",true,nt);get_argument(args,"--valid_count",true,nv);
    get_argument(args,"--bp_iterations",true,iters);get_argument(args,"--output_directory",true,folder);
    get_argument(args,"--data",true,base);
    require(getenv("SIFT_SEARCH_SEED")&&width>=4&&iters>=1,"invalid settings");
    Path out=folder;
    Batch train(Path(base)/"train.bin",nt),valid(Path(base)/"valid.bin",nv);
    if(getenv("SIFT_ROLLOUT16")){
        require(I==10&&budget==0,"Rollout needs a frozen V16 topology");
        for(auto b:{&train,&valid})for(int i=0;i<b->x.size();i++) {
            b->x[i][7]=b->y[i][0];b->x[i][8]=b->y[i][1];b->x[i][9]=b->y[i][4];
        }
    }
    WeightUpdate optimizer;
    optimizer.generate_from_arguments(args);
    optimizer.disable_low_threshold();
    if(budget==0){
        string src;get_argument(args,"--resume",true,src);
        RNN_Genome g(src);
        verifyGradient(g,valid);
        g.set_initial_parameters(g.get_best_parameters());
        g.set_bp_iterations(iters);
        g.backpropagate_stochastic(train.x,train.y,valid.x,valid.y,&optimizer);
        publish(g,out,valid);
        return 0;
    }
    auto* sets=TimeSeriesSets::generate_from_arguments(args);
    auto* rules=new WeightRules();rules->initialize_from_args(args);
    auto* search=generate_examm_from_arguments(args,sets,rules,startGraph(sets,rules,width));
    ofstream log(out/"candidates.csv");log.exceptions(ios::badbit|ios::failbit);
    log<<setprecision(14)<<"order,id,bptt_loss,validation,reset,hidden,depth,delayed,state,params,topology,fitness,accepted,best\n";
    double best=numeric_limits<double>::infinity();
    for(int i=0;i<budget;i++){
        unique_ptr<RNN_Genome> g(search->generate_genome());require(bool(g),"budget incomplete");
        g->selection_score=-1;
        g->backpropagate_stochastic(train.x,train.y,valid.x,valid.y,&optimizer);
        Network net(*g);
        const bool eligible=net.feedback&&net.stateWords>=1&&net.stateWords<=(I==10?4:1)
               &&net.maxLag==1&&net.activeNodes==I+O+net.hidden&&net.hidden<=22&&net.levels<=6;
        double val=valid.score(net),cold=valid.score(net,false);
        require(abs(check(net,valid)-g->get_best_validation_mse())<1e-7,"Genome parity failure");
        double score=val*(1+.00008*net.parameters+.002*net.stateWords);
        if(!isfinite(score)||score>=100.)score=100.;
        if(!eligible)score+=1000.+net.stateWords;
        if(score<best && score<100.){
            auto checkPath=out/"candidate.bin";
            g->write_to_file(checkPath.string());
            RNN_Genome saved(checkPath.string());
            Network replay(saved);
            const double diff=abs(check(replay,valid)-g->get_best_validation_mse());
            if(diff>1e-7){
                cerr<<"genome "<<g->get_generation_id()<<" failed binary parity "<<diff<<endl;score+=500;
            }else filesystem::copy_file(checkPath,out/"chosen.bin",filesystem::copy_options::overwrite_existing);
        }
        g->selection_score=score;
        bool inserted=search->insert_genome(g.get());
        best=min(best,score);
        require(abs(best-search->get_best_fitness())<1.e-8,"EXAMM selection mismatch");
        log<<i+1<<','<<g->get_generation_id()<<','<<g->get_best_validation_mse()<<','<<val<<','<<cold<<','<<net.hidden<<','<<net.levels<<','<<net.delayedEdges<<','<<net.stateWords<<','<<net.parameters<<','<<fingerprint(net)<<','<<score<<','<<inserted<<','<<search->get_best_genome()->get_generation_id()<<endl;
    }
    require(best<100,"No eligible candidate");
    RNN_Genome chosen((out/"chosen.bin").string());
    require(abs(search->get_best_fitness()-best)<1e-8,"Final fitness mismatch");
    publish(chosen,out,valid);
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 2;}
