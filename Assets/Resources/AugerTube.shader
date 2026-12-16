Shader "Sift/AugerTube" {
Properties {
    _BaseColor ("Clear tube tint", Color) = (.68,.86,.99,.13)
}
SubShader {
    Tags { "RenderType"="Transparent" "Queue"="Transparent" }
    Pass {
        Blend SrcAlpha OneMinusSrcAlpha
        Cull Back ZWrite Off
        CGPROGRAM
        #pragma vertex vs
        #pragma fragment ps
        #include "UnityCG.cginc"
        half4 _BaseColor;
        struct V { float4 pos:SV_POSITION; float3 world:TEXCOORD0; float3 normal:TEXCOORD1; };
        V vs(appdata_base v) {
            V o;
            o.pos = UnityObjectToClipPos(v.vertex);
            o.world = mul(unity_ObjectToWorld,v.vertex).xyz;
            o.normal = UnityObjectToWorldNormal(v.normal);
            return o;
        }
        // DiscRoom CoffeeCarafeGlass, tube finish. SIFT has no reflection probes,
        // so reflect the same window and soft overhead panels as the polymer.
        half4 ps(V i):SV_Target {
            float3 n = normalize(i.normal);
            float3 v = normalize(_WorldSpaceCameraPos-i.world);
            float3 r = reflect(-v,n);
            float grazing = 1-saturate(abs(dot(n,v)));
            float rim = grazing*grazing;
            float3 light = normalize(float3(-.42,1,-.33));
            float sheen = pow(saturate(dot(n,normalize(v+light))),96);
            float window = smoothstep(.91,.98,r.y)+.6*smoothstep(.935,.998,abs(r.x));
            float alpha = _BaseColor.a+pow(grazing,5)*.08+sheen*.025+rim*.65;
            float3 reflection = _BaseColor.rgb*(.48+.25*n.y+rim*.4)+window*.56+sheen;
            return half4(reflection,saturate(alpha+.12*window));
        }
        ENDCG
    }
}
}
