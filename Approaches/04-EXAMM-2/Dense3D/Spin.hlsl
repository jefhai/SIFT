#include "Layout.h"
#include "Rotation.hlsl"

uint normalAddress(uint page){
    return NORMAL_BASE(count)+(page-(1+Pools+count))/8;
}
uint readNormal(uint address){
    uint base=1+Pools+count;
    uint lane=(address-base)&7;
    uint4 words=cache[normalAddress(address)];
    return lane==0?words.x:lane==1?words.y:lane==2?words.z:words.w;
}
float3 angularVelocity(uint id){
    return asfloat(cache[OMEGA_BASE(count,1u-uint(front.w))+id].xyz);
}
void writeOmega(uint id,float3 omega){
    cache[OMEGA_BASE(count,uint(front.w))+id]=uint4(asuint(omega),0);
}
#ifdef SIFT_TRACE
// Trace only selected owners. Eight steps fit in the diagnostic ring.
// Sample indices are assigned by the native harness before the first solve.
uint traceIndex(uint sampleId){
    uint tick=cache[TRACE_BASE(count)].x;
    return TRACE_BASE(count)+1+(((tick-1)&7)*TRACE_OWNERS+sampleId-1)*TRACE_STRIDE;
}
#endif
