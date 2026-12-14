static const float sendCut=.014f;
bool accepts(float3 signal,float rank){return signal.z>0.f && length(signal.xy)>.006f && rank>sendCut;}
