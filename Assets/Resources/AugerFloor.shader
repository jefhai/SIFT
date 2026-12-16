Shader "Sift/AugerFloor" {
SubShader {
    Pass {
    Cull Off
    CGPROGRAM
    #pragma vertex vs
    #pragma fragment ps
    #include "UnityCG.cginc"
    float _SiftAugerMat;
    struct V{float4 pos:SV_POSITION; float2 xz:TEXCOORD0;};
    V vs(float4 p:POSITION){
        V o;o.pos=UnityObjectToClipPos(p);o.xz=mul(unity_ObjectToWorld,p).xz;return o;
    }
    float sd(float2 p,float2 size,float r){
        float2 q=abs(p)-size+r;
        return min(max(q.x,q.y),0)+length(max(q,0))-r;
    }
    half4 ps(V i):SV_Target {
        float2 p=i.xz;
        float r=sd(p,float2(.182,.127),.034);
        float pen=sd(p-float2(.042,.034),float2(.198,.143),.042);
        float2 uv=i.pos.xy/_ScreenParams.xy;
        float3 color=lerp(float3(.873,.850,.783),float3(.68,.70,.66),saturate(.32*uv.x+.48*uv.y+.23*length(uv-.5)));
        color*=1-.34*exp(-max(r,0)*47)-.14*exp(-max(r,0)*10);
        color*=1-.21*(1-smoothstep(-.042,.054,pen));
        if(_SiftAugerMat>.5){
            float mat=sd(p-float2(.471,.001),float2(.21,.19),.023);
            color*=1-.32*exp(-max(mat,0)*330)-.08*exp(-max(mat,0)*74);
        }
        color+=.012*(frac(52.982*frac(dot(i.pos.xy,float2(.06711056,.00583715))))-.5);
        return half4(color,1);
    }
    ENDCG
    }
}
}
