// Inserted before main() in the V10 EXACT host by Build.py.
// Rank with the V12 frozen motion readout and the runtime hard activity gate.
struct MotionScore {
    template<int D, int H> struct Layer {
        double weight[H][D],bias[H];
        void load(istream& in) {
            in.read((char*)weight,sizeof(weight));
            in.read((char*)bias,sizeof(bias));
        }
        void forward(const double* x,double* y,bool silu=true) const {
            for(int i=0;i<H;i++){
                double h=bias[i];
                for(int j=0;j<D;j++) h+=x[j]*weight[i][j];
                y[i]=silu?h/(1+exp(-h)):h;
            }
        }
    };
    Layer<29,28> a;
    Layer<28,16> b;
    Layer<16,10> c;
    double drift[2];
    vector<array<float,47>> rows;
    MotionScore(size_t n):rows(n){
        ifstream in("decoder.bin",ios::binary), data("valid.full",ios::binary);
        a.load(in);b.load(in);c.load(in);
        in.read((char*)drift,sizeof(drift));
        data.read((char*)rows.data(),n*47*sizeof(float));
        require(bool(in)&&bool(data),"Missing decoder or replay features");
    }
    struct Stats {double error=0,carry=0,drift=0;};
    Stats measure(Network& net)const {
        Stats s;
        double delta=0,carrySteps=0;
        for(size_t i=0;i<rows.size();i++){
            if(i%L==0){net.reset();delta=0;}
            auto& r=rows[i];
            double input[20],u[29]{},v[28],w[16],z[10];
            copy_n(r.begin(),20,input);
            auto latent=net.step(input,true);
            for(auto& node:net.nodes)if(node.input>=0)
                u[node.input]=tanh(input[node.input]+node.w[0]);
            copy_n(latent.begin(),8,u+20);
            u[28]=1.;
            a.forward(u,v);b.forward(v,w);c.forward(w,z,false);
            // Raw proposal before any bounding transform or spatial exchange.
            double mix=1/(1+exp(-z[9])),err2=0;
            for(int d=0;d<3;d++) {
                double free=drift[0]*r[20+d]+(d==1?drift[1]:0.),proposal=0;
                for(int j=0;j<8;j++)proposal+=2*tanh(z[j])*r[20+3*j+d];
                double y=z[8]>0?free+(proposal-free)*mix:0;
                double err=y-r[44+d];
                err2+=err*err;
                if(d==1)delta+=err;
            }
            s.error+=sqrt(err2);
            if(r[39]>.05f&&r[36]>.25f&&r[13]<.5f){s.carry+=sqrt(err2);carrySteps++;}
            if(i%L==L-1)s.drift+=abs(delta);
        }
        require(carrySteps>0,"No upward contact samples");
        s.error/=rows.size();s.carry/=carrySteps;s.drift/=rows.size()/L;
        return s;
    }
};
