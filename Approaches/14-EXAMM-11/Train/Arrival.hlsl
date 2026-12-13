// Trained recurrent arrival head. The input is pooled message / pooled confidence.
float3 groupMotion(float3 own,float4 message){
    float quiet=any(own!=0.f)?0.f:1.f;
    float3 incoming=message.xyz/max(message.w,1.e-7f);
    return flight(own,quiet)+(1.407455751e+00f)*quiet*incoming;
}
bool relayDomain(float own,float adjacent){
    return own<2.474243380e-02f && adjacent>1.107318886e-02f;
}
