"""Add closed-loop observation/adjoint hooks to a private EXACT build.
No replacement RNN or optimizer. The Windows app uses the same contact
observation function and the two-velocity update in Friction.hlsl.
"""
def once(s,old,new):
    if s.count(old)!=1:raise ValueError('Unrecognized source: '+old)
    return s.replace(old,new)
def adapt(s):
    # Preserve slots for unreachable genes. RNN::set_weights and get_number_weights
    # count all genes, while the upstream gradient extractor skips disabled ones.
    i=s.index('void RNN::get_analytic_gradient(')
    j=s.index('void RNN::get_empirical_gradient(',i)
    g=s[i:j]
    for name in ['nodes','edges','recurrent_edges']:
        g=once(g,'if ('+name+'[i]->is_reachable()) {','if (!'+name+'[i]->is_reachable()) { current++; } else {')
    s=s[:i]+g+s[j:]
    # SIFT enables this mode only for final, 48-step EXAMM-16 refinements.
    s=once(s,'void RNN::forward_pass(','''
#include <cstdlib>
namespace {
bool rollout(){static const bool active=std::getenv("SIFT_ROLLOUT16")!=nullptr;return active;}
struct Frame16 {double s,q,vn,qn,ev,eq,position;};
thread_local vector<Frame16> path16;
double field16(double x){return x/(.025+std::abs(x));}
double df16(double x){double u=.025+std::abs(x);return .025/(u*u);}
double sgn16(double x){return (x>0)-(x<0);}
}
void RNN::forward_pass(''')
    start=s.index('void RNN::forward_pass(')
    end=s.index('void RNN::backward_pass(',start)
    f=s[start:end]
    f=once(f,'    series_length = series_data[0].size();','''    series_length = series_data[0].size();
    if(rollout())path16.resize(series_length);''')
    f=once(f,'        // feed forward','        // feed forward')
    f=once(f,'        for (int32_t i = 0; i < (int32_t) input_nodes.size(); i++) {','''        double obs[3]={};
        if(rollout()){
            auto& row=path16[time];
            const double v=time?path16[time-1].vn+series_data[9][time]:series_data[7][0];
            row.q=time?path16[time-1].qn:series_data[8][0];
            row.s=v-row.q;
            obs[0]=field16(std::abs(row.s));obs[1]=field16(std::abs(row.q));
            obs[2]=field16(row.s)*field16(row.q);
        }
        for (int32_t i = 0; i < (int32_t) input_nodes.size(); i++) {''')
    f=once(f,'input_fired(time, series_data[i][time])','input_fired(time, (rollout()&&i>=7)?obs[i-7]:series_data[i][time])')
    f=once(f,'                recurrent_edges[i]->propagate_forward(time);','                recurrent_edges[i]->propagate_forward(time);')
    p=f.rindex('    }\n}')
    f=f[:p]+'''        if(rollout()){
            auto& r=path16[time];auto gate=[&](int j){return 1+output_nodes[j]->output_values[time];};
            r.vn=r.q+r.s-.18*gate(0)*r.s-.125*gate(1)*r.q;
            r.qn=r.q+.43*gate(2)*r.s-.36*gate(3)*r.q;
        }
'''+f[p:]
    s=s[:start]+f+s[end:]
    start=s.index('void RNN::backward_pass(')
    end=s.index('double RNN::calculate_error_softmax(',start)
    b=s[start:end]
    p=b.index('    for (int32_t time = series_length - 1;')
    b=b[:p]+'''    double gv=0,gq=0,gp=0;
'''+b[p:]
    p=b.index('        for (int32_t i = 0; i < (int32_t) output_nodes.size(); i++)')
    b=b[:p]+'''        if(rollout()){
            auto& r=path16[time];
            gp+=3.*r.position;
            gv+=1000.*r.ev+gp;gq+=500.*r.eq;
            output_nodes[0]->error_values[time]=-.18*gv*r.s;
            output_nodes[1]->error_values[time]=-.125*gv*r.q;
            output_nodes[2]->error_values[time]=.43*gq*r.s;
            output_nodes[3]->error_values[time]=-.36*gq*r.q;
            auto gate=[&](int i){return 1+output_nodes[i]->output_values[time];};
            const double slip=-.18*gate(0)*gv+.43*gate(2)*gq;
            gq=gq*(1-.36*gate(3))-.125*gate(1)*gv-slip;
            gv+=slip;
        }
'''+b[p:]
    p=b.rindex('    }\n}')
    b=b[:p]+'''        if(rollout()&&error!=0){
            auto& r=path16[time];
            auto adj=[&](int i){return input_nodes[i]->d_input[time]/error;};
            double ds=df16(r.s)*(sgn16(r.s)*adj(7)+field16(r.q)*adj(9));
            double dq=df16(r.q)*(sgn16(r.q)*adj(8)+field16(r.s)*adj(9));
            gv+=ds;gq+=dq-ds;
        }
'''+b[p:]
    return s[:start]+b+s[end:]

