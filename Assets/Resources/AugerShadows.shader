Shader "Sift/AugerShadows" {
SubShader {
    Tags {"Queue"="Transparent-10" "RenderType"="Transparent"}
    Pass {
        Cull Off ZWrite Off
        Blend SrcAlpha OneMinusSrcAlpha
        CGPROGRAM
        #pragma target 5.0
        #pragma vertex vs
        #pragma fragment ps
        #include "UnityCG.cginc"
        StructuredBuffer<float4> _Grains;
        float _SiftAugerMat;
        float matDistance(float2 p){
            float2 q=max(abs(p-float2(.47,0))-float2(.187,.167),0);
            return dot(q,q)-.023*.023;
        }
        struct V{float4 pos:SV_POSITION;float2 uv:TEXCOORD0;float opacity:TEXCOORD1;float3 mat:TEXCOORD2;};
        V vs(uint index:SV_VertexID){
            V o;
            uint id=index/6;
            float4 g=_Grains[id];
            float2 corners[6]={float2(-1,-1),float2(-1,1),float2(1,1),float2(1,1),float2(1,-1),float2(-1,-1)};
            o.uv=corners[index%6];
            float lift=(_SiftAugerMat>.5 && matDistance(g.xz)<=0)?.004:0;
            float h=max(0,g.y+.006-lift-g.w);
            o.opacity=.39*saturate(1-h/.012);
            o.mat=0;
            if(h>.012 || (abs(g.x)<.18 && abs(g.z)<.125)){o.pos=float4(0,0,0,1);return o;}
            float2 p=g.xz+float2(.42,.33)*(h+g.w)+o.uv*(1.85*g.w+.5*h);
            o.mat=float3(p,lift);
            o.pos=mul(UNITY_MATRIX_VP,float4(p.x,-.00593+lift,p.y,1));
            return o;
        }
        half4 ps(V i):SV_Target {
            if(i.mat.z>0)clip(-matDistance(i.mat.xy));
            return half4(.09,.06,.04,i.opacity*saturate(1-dot(i.uv,i.uv)));
        }
        ENDCG
    }
}
}
