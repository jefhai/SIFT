Shader "Sift/AugerMat" {
SubShader {
    Tags {"RenderType"="Opaque"}
    Pass {
        CGPROGRAM
        #pragma target 3.0
        #pragma vertex vs
        #pragma fragment ps
        #include "UnityCG.cginc"
        struct V {
            float4 pos:SV_POSITION;
            float3 world:TEXCOORD0;
            float3 normal:TEXCOORD1;
            float2 local:TEXCOORD2;
        };
        V vs(appdata_base v) {
            V o;
            o.pos=UnityObjectToClipPos(v.vertex);
            o.world=mul(unity_ObjectToWorld,v.vertex).xyz;
            o.normal=UnityObjectToWorldNormal(v.normal);
            o.local=v.vertex.xz;
            return o;
        }
        half4 ps(V i):SV_Target {
            float2 q=abs(i.local)-float2(.187,.167);
            float edge=.023-min(max(q.x,q.y),0)-length(max(q,0));
            float3 n=normalize(i.normal);
            // Fade subpixel ribs before the high-frequency relief can alias during orbit.
            float u=i.local.x/.007;
            float band=smoothstep(.008,.010,edge)*(1-smoothstep(.20,.50,fwidth(u)));
            float wave=6.2831853*u;
            n=normalize(n+float3(.27*band*sin(wave),0,0));
            float width=max(.0005,fwidth(edge));
            float welt=1-smoothstep(.0006,.0006+width,abs(edge-.0055));
            float3 v=normalize(_WorldSpaceCameraPos-i.world);
            float3 l=normalize(float3(-.42,1,-.33));
            float light=.51+.49*saturate(dot(n,l));
            float3 rubber=float3(.021,.034,.042)*light*(1+.12*band*cos(wave));
            rubber*=.8+.2*smoothstep(0,.003,i.world.y+.006);
            float sheen=.016*pow(saturate(dot(n,normalize(l+v))),18);
            float rim=.034*pow(1-saturate(dot(n,v)),4);
            return half4(rubber+sheen+rim+float3(.012,.018,.020)*welt,1);
        }
        ENDCG
    }
}
}
