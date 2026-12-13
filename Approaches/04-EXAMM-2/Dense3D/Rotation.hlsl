// Octahedral unit vectors use two unsigned 16-bit coordinates. One normal per
// directed contact is enough to reconstruct the old tangent plane.
float2 signNZ(float2 a){ return float2(a.x<0?-1:1,a.y<0?-1:1); }
uint packNormal(float3 n){
    float2 p=n.xy/(abs(n.x)+abs(n.y)+abs(n.z));
    if(n.z<0)p=(1.-abs(p.yx))*signNZ(p);
    uint2 q=uint2(round(saturate(.5*p+.5)*65535.));
    return q.x|(q.y<<16);
}
float3 unpackNormal(uint word){
    float2 p=float2(word&65535u,word>>16)*(2./65535.)-1.;
    float3 n=float3(p,1.-abs(p.x)-abs(p.y));
    if(n.z<0)n.xy=(1.-abs(p.yx))*signNZ(p);
    return normalize(n);
}
// Rotate the elastic memory through the shortest change of contact normal,
// then by the mean twist of the two grains about their new normal.
float3 transport(float3 spring,float3 oldN,float3 n,float twist){
    float s2=dot(spring,spring);
    if(s2<1e-32)return 0;
    float3 axis=cross(oldN,n);
    float a2=dot(axis,axis);
    float3 t=spring;
    if(a2>1e-12){
        float sn=sqrt(a2),cs=clamp(dot(oldN,n),-1.,1.);
        axis/=sn;
        t=cs*spring+sn*cross(axis,spring)+(1.-cs)*dot(axis,spring)*axis;
    }
    // For an exact reversal choose the old spring as the rotation axis.
    t-=dot(t,n)*n;
    float t2=dot(t,t);
    if(t2<1e-32)return 0;
    t*=sqrt(s2/t2);
    float st,ct;
    sincos(twist,st,ct);
    return ct*t+st*cross(n,t);
}
