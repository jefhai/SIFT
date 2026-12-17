// Replace only the task loss in an isolated copy of EXACT's rnn.cxx.
// EXAMM still performs all mutation, selection, fitting and inheritance.
double RNN::calculate_error_mse(const vector<vector<double>>& target) {
    const int length=target.at(0).size();
    for(auto* p:output_nodes)p->error_values.resize(length);
    double sum=0.;
    if(rollout()){
        double p=0;
        for(int t=0;t<length;t++){
            auto& r=path16[t];r.ev=r.vn-target[2][t];r.eq=r.qn-target[3][t];
            p+=r.ev;r.position=p;
            sum+=1000.*(r.ev*r.ev+.5*r.eq*r.eq+.003*p*p);
        }
        return sum/length;
    }
    for(int t=0;t<length;t++){
        double raw[4],d[4];
        for(int j=0;j<4;j++)raw[j]=output_nodes[j]->output_values[t];
        if(target.size()==5){ // 16. Last channel is drive, used only in rollout scoring.
            const double v=target[0][t],q=target[1][t],s=v-q;
            const double w=1./(.04+.6*std::abs(s)+.45*std::abs(q));
            const double ev=v-.18*(1+raw[0])*s-.125*(1+raw[1])*q-target[2][t];
            const double eq=q+.43*(1+raw[2])*s-.36*(1+raw[3])*q-target[3][t];
            sum+=w*w*(ev*ev+.4*eq*eq);
            d[0]=-w*w*.18*ev*s;d[1]=-w*w*.125*ev*q;
            d[2]=w*w*.4*.43*eq*s;d[3]=-w*w*.4*.36*eq*q;
        }else{ // 17. Preserve the relative weights of the four response errors.
            constexpr double weight[4]={1.,1.2,16.,6.};
            for(int j=0;j<4;j++){
                double e=raw[j]-target[j][t];
                d[j]=weight[j]*e;sum+=d[j]*e;
            }
        }
        for(int j=0;j<4;j++)output_nodes[j]->error_values[t]=d[j];
    }
    return sum/length;
}

