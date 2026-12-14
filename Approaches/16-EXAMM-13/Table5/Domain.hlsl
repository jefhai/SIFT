// Sand box translated to zero. Preserve Y as the vertical in both dimensions.
// Keep the EXAMM-13 feature cutoffs within the wider Sand candidate graph.
#if DIM==2
static const float widthSand=.8f, reachSand=.015f;
#else
static const float widthSand=.6f, reachSand=.025f;
#endif
int3 cell(float3 p){
    int3 c=int3(floor(p/reachSand));
#if DIM==2
    c.z=0;
#endif
    return c;
}
uint address(int3 c){
#if DIM==2
    return (c.x+64*c.y)&4095;
#else
    return (c.x+32*c.z+1024*c.y)&32767;
#endif
}
Surface boundary(float3 p){
    Surface s=(Surface)0;
    s.distance=1;
    nearest(s,p.y,float3(0,1,0),0);
    nearest(s,widthSand-p.y,float3(0,-1,0),0);
    nearest(s,p.x,float3(1,0,0),0);
    nearest(s,widthSand-p.x,float3(-1,0,0),0);
#if DIM==3
    nearest(s,p.z,float3(0,0,1),0);
    nearest(s,widthSand-p.z,float3(0,0,-1),0);
#endif
    s.distance*=1000;
    return s;
}
float3 sandExchange(float3 p,float r){
    float3 result=0;
    [unroll]for(uint k=0;k<DIM;k++){
        result[k]=(surfaceMessage(p[k]/r)-surfaceMessage((widthSand-p[k])/r))*r*1000;
    }
    return result;
}
