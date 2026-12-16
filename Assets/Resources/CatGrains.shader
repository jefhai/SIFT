Shader "Sift/CatGrains" {
SubShader {
    Tags {"Queue"="Geometry+20" "RenderType"="Opaque"}
    Cull Off ZWrite On
    CGINCLUDE
    #include "UnityCG.cginc"
    StructuredBuffer<float4> _Grains;
    StructuredBuffer<uint> _Pigments;
    float _Lift;
    float chip(uint v){
        v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;v^=v>>16;
        return v/4294967296.;
    }
    float2 corner(uint index){
        const float2 corners[6]={float2(-1,-1),float2(-1,1),float2(1,1),float2(1,1),float2(1,-1),float2(-1,-1)};
        return corners[index];
    }
    ENDCG
    Pass {
        Tags {"LightMode"="ForwardBase"}
        CGPROGRAM
        #pragma target 5.0
        #pragma vertex vs
        #pragma fragment ps
        #pragma multi_compile_fwdbase
        #include "AutoLight.cginc"
        struct V { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; nointerpolation float4 color:TEXCOORD1; SHADOW_COORDS(2) };
        V vs(uint vertex:SV_VertexID){
            uint id=vertex/6;
            float4 g=_Grains[id];g.y+=_Lift;
            float a=chip(id+15),b=chip(id+1399),c=chip(id+863);
            float2 p=corner(vertex-id*6);
            float2 shape=float2(p.x*(.96+.10*b)+p.y*(c-.5)*.21,p.y*(.91+.15*c));
            float3 cam=mul(UNITY_MATRIX_V,float4(g.xyz,1)).xyz;
            cam.xy+=shape*g.w*1.08;
            cam.z+=g.w*.33;
            V o;o.pos=mul(UNITY_MATRIX_P,float4(cam,1));o.uv=p;
            uint rgba=_Pigments[id];
            float3 albedo=GammaToLinearSpace(float3(rgba&255,(rgba>>8)&255,(rgba>>16)&255)/255.);
            float2 d=float2(.25,.175)-abs(g.xz);
            float wall=saturate(min(d.x,d.y)/.025);
            float ao=(.58+.42*sqrt(wall))*(.76+.24*saturate(g.y/.018));
            o.color=float4(albedo*ao*(.86+.35*b)*(a<.05?.63:1),a);
            TRANSFER_SHADOW_WPOS(o,g.xyz)
            return o;
        }
        half4 ps(V i):SV_Target {
            float2 p=i.uv;
            float r2=dot(p,p);
            float n=i.color.w;
            float edge=max(abs(p.x*.76+p.y*.65),abs(p.y*.81-p.x*.57));
            clip(min(1-r2,.88+.12*n-edge));
            float3 N=float3(p,sqrt(saturate(1-r2)));
            float3 L=mul((float3x3)UNITY_MATRIX_V,normalize(float3(-.42,1,-.33)));
            float l=saturate(dot(N,L));
            float facet=frac(n*9+floor(p.x*3)*.331+floor(p.y*3)*.141);
            float brightness=(.62+.65*l*SHADOW_ATTENUATION(i))*(.71+.29*N.z)*(.93+.14*facet);
            return half4(i.color.rgb*brightness,1);
        }
        ENDCG
    }
    Pass {
        Tags {"LightMode"="ShadowCaster"}
        CGPROGRAM
        #pragma target 5.0
        #pragma vertex shadowVS
        #pragma fragment shadowPS
        #pragma multi_compile_shadowcaster
        struct S {float4 pos:SV_POSITION; float2 uv:TEXCOORD0;};
        S shadowVS(uint vertex:SV_VertexID){
            uint id=vertex/6;
            float4 g=_Grains[id];g.y+=_Lift;
            S s;s.uv=corner(vertex-id*6);
            float4 p=mul(UNITY_MATRIX_V,float4(g.xyz,1));
            p.xy+=g.w*s.uv;
            s.pos=UnityApplyLinearShadowBias(mul(UNITY_MATRIX_P,p));
            return s;
        }
        half4 shadowPS(S s):SV_Target {clip(1-dot(s.uv,s.uv));return 0;}
        ENDCG
    }
}
}
