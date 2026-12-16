Shader "Sift/AugerSteel" {
SubShader {
    Tags { "RenderType"="Opaque" }
    Pass {
        Tags { "LightMode"="ForwardBase" }
        CGPROGRAM
        #pragma vertex vs
        #pragma fragment ps
        #pragma multi_compile_fwdbase
        #include "UnityCG.cginc"
        #include "AutoLight.cginc"
        struct V {
            float4 pos:SV_POSITION;
            float3 world:TEXCOORD0;
            float3 normal:TEXCOORD1;
            float2 radial:TEXCOORD2;
            SHADOW_COORDS(3)
        };
        V vs(appdata_base v) {
            V o;
            o.pos = UnityObjectToClipPos(v.vertex);
            o.world = mul(unity_ObjectToWorld,v.vertex).xyz;
            o.normal = UnityObjectToWorldNormal(v.normal);
            o.radial = v.vertex.yz;
            TRANSFER_SHADOW(o)
            return o;
        }
        half4 ps(V i):SV_Target {
            float3 n = normalize(i.normal), v = normalize(_WorldSpaceCameraPos-i.world);
            float3 r = reflect(-v,n);
            float3 l = normalize(float3(-.42,1,-.33));
            float visibility = SHADOW_ATTENUATION(i);
            float shine = pow(saturate(dot(n,normalize(l+v))),88);
            float3 env = lerp(float3(.30,.25,.20),float3(.12,.17,.22),smoothstep(-.32,.1,r.y));
            env += .36*smoothstep(.12,.85,r.y)+.23*smoothstep(.91,.99,abs(r.x));
            float panel = smoothstep(.92,.985,dot(r,normalize(float3(.35,.62,.83))));
            float3 steel = float3(.88,.94,.95)*(env+.25*saturate(dot(n,l))*visibility);
            float radius = length(i.radial);
            float finish = .70+.30*smoothstep(.006,.013,radius);
            finish += .18*smoothstep(.029,.0305,radius);
            return half4((steel+.58*panel+shine*visibility)*finish,1);
        }
        ENDCG
    }
    UsePass "Legacy Shaders/VertexLit/SHADOWCASTER"
}
}
