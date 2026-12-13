// One independent axial test per thread. The pair's recurrent state lives
// in the same layout as the measured one-step shader. No inter-thread reads.
StructuredBuffer<float> inputs:register(t0);
RWStructuredBuffer<float> history:register(u0);
RWStructuredBuffer<float4> result:register(u1);
float sig(float a){return 1/(1+exp(-a));}
[numthreads(32,1,1)]
void Evaluate(uint slot:SV_DispatchThreadID){
    const uint count=104;
    if(slot>=count)return;
    float x[11];
    [unroll]for(int k=0;k<11;k++)x[k]=inputs[12*slot+k];
    float load=inputs[12*slot+11];
    float reduced=x[2]*0.000013;
    float eq=load/(300.0*x[6]),speed=eq*sqrt(300.0*x[6]/reduced);
    float cutoff=min(x[0],x[1])*0.0016;
    float displacement=0,velocity=0,err=0,vrms=0;
    uint gaps=0,steps=0,frameNo=0;
    [loop]for(uint i=0;i<8000;i++){
        float normal=0;
        if(displacement>0){
            x[3]=displacement/0.000020;
            x[4]=velocity;
            /*RESOLVER*/
            if(!isfinite(force.x))break;
            normal=max(0,force.x*0.032);
            ++frameNo;
        }else frameNo=0;
        velocity+=(load-normal)*0.000002/reduced;
        displacement+=0.000002*velocity;
        if(!isfinite(displacement)||!isfinite(velocity)||abs(displacement)>=cutoff||abs(velocity)>100*speed)break;
        ++steps;
        if(i>=6000){
            float delta=(displacement-eq)/eq;
            err+=delta*delta;
            vrms+=(velocity/speed)*(velocity/speed);
            if(displacement<=0)++gaps;
        }
    }
    result[slot]=float4(steps,gaps,sqrt(err/2000.0),sqrt(vrms/2000.0));
}
