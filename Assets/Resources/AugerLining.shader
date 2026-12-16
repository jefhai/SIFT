Shader "Sift/AugerLining" {
SubShader {
    Tags { "RenderType"="Transparent" "Queue"="Transparent-5" }
    Pass {
        Blend SrcAlpha OneMinusSrcAlpha
        Cull Off ZWrite Off
        CGPROGRAM
        #pragma target 5.0
        #pragma vertex vs
        #pragma fragment ps
        #include "UnityCG.cginc"
        struct V { float4 pos:SV_POSITION; float3 normal:TEXCOORD0; float3 local:TEXCOORD1; };
        V vs(appdata_base v) {
            V o;
            o.pos = UnityObjectToClipPos(v.vertex);
            o.normal = UnityObjectToWorldNormal(v.normal);
            o.local = v.vertex.xyz;
            return o;
        }
        // DiscRoom PlasticDust. Wrap angular neighbors, clamp the axial ends.
        StructuredBuffer<uint> _Deposits;
        float powder(float3 p){
            float2 uv=float2(frac(atan2(p.z,p.y)/6.283185307),(p.x-.010)/.520)*float2(64,144)-.5;
            int2 a=(int2)floor(uv);
            uint x=(uint)(a.x+64)&63u, b=(x+1u)&63u;
            uint lo=64*clamp(a.y,0,143), hi=64*clamp(a.y+1,0,143);
            float2 f=frac(uv);
            return lerp(lerp((float)_Deposits[lo+x],(float)_Deposits[lo+b],f.x),
                        lerp((float)_Deposits[hi+x],(float)_Deposits[hi+b],f.x),f.y);
        }
        float hash2(float2 p) {
            float3 q = frac(p.xyx*float3(.1031,.1030,.0973));
            q += dot(q,q.yzx+33.33);
            return frac((q.x+q.y)*q.z);
        }
        float flecks(float2 p) {
            float fade = saturate(1.25-max(fwidth(p.x),fwidth(p.y)));
            float2 i = floor(p), t = smoothstep(0.,1.,frac(p));
            float a = lerp(hash2(i),hash2(i+float2(1,0)),t.x);
            float b = lerp(hash2(i+float2(0,1)),hash2(i+1),t.x);
            return (lerp(a,b,t.y)-.5)*fade;
        }
        half4 ps(V i, float facing:VFACE):SV_Target {
            float3 p = i.local*360;
            float grit = flecks(p.xy*4)+.65*flecks(p.xz*1.5)+.35*flecks(p.xy*.55);
            float amount=powder(i.local);
            float coverage = amount/(amount+240.)*clamp(.31+.42*grit,.075,.56);
            float3 n = normalize(i.normal)*(facing>0 ? 1 : -1);
            float light = .55+.52*saturate(dot(n,normalize(float3(-.42,1,-.33))));
            return half4(half3(.88,.87,.81)*light,coverage);
        }
        ENDCG
    }
}
}
