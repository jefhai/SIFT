Shader "Sift/CleanupShadows" {
    SubShader {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" }
        Pass {
            Cull Off ZWrite Off Blend DstColor Zero
            CGPROGRAM
            #pragma target 4.5
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            float4 _Contact[32];
            float4 _Axes[32];
            struct V { float4 position:SV_POSITION; float2 uv:TEXCOORD0; nointerpolation float2 info:TEXCOORD1; };
            V vert(uint id:SV_VertexID) {
                uint n=id/6;
                const float2 p[6]={float2(-1,1),float2(-1,-1),float2(1,-1),float2(-1,1),float2(1,-1),float2(1,1)};
                float2 uv=p[id-n*6];
                float4 c=_Contact[n], a=_Axes[n];
                float2 local=uv*a.xy;
                float2 delta=float2(dot(local,float2(cos(a.z),sin(a.z))),dot(local,float2(-sin(a.z),cos(a.z))));
                V o;
                o.position=UnityWorldToClipPos(c.xyz+float3(delta.x,0,delta.y));
                o.uv=uv;
                o.info=float2(c.w,a.w);
                return o;
            }
            half4 frag(V i):SV_Target {
                float2 u=abs(i.uv);
                float d=lerp(length(u),length(max(u-.60,0))+.60,i.info.y);
                float s=i.info.x*(1-smoothstep(.42+.22*i.info.y,1,d));
                return half4(1-s*float3(1,.96,.91),1);
            }
            ENDCG
        }
    }
}
