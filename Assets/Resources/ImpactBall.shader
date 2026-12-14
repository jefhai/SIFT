Shader "Sift/ImpactBall" {
SubShader {
    Tags {"RenderType"="Opaque" "DisableBatching"="True"}
    CGINCLUDE
    #include "UnityCG.cginc"
    StructuredBuffer<float4> _ImpactBall;
    struct Vertex {float4 vertex:POSITION;float3 normal:NORMAL;};

    // Both passes use the same position, including the zero-radius inactive state.
    float place(inout Vertex v){
        float4 ball=_ImpactBall[0];
        v.vertex.xyz=ball.xyz+ball.w*v.vertex.xyz;
        return ball.w;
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
        struct Varyings {
            float4 pos:SV_POSITION;
            float3 world:TEXCOORD0;
            float3 normal:TEXCOORD1;
            SHADOW_COORDS(2)
        };
        Varyings vs(Vertex v){
            float radius=place(v);
            Varyings o;
            o.pos=radius>0 ? UnityObjectToClipPos(v.vertex) : float4(2,2,2,1);
            o.world=v.vertex.xyz;
            o.normal=v.normal;
            TRANSFER_SHADOW(o)
            return o;
        }
        float hash3(float3 p){
            p=frac(p*.1031);
            p+=dot(p,p.yzx+33.33);
            return frac((p.x+p.y)*p.z);
        }
        float patina(float3 p){
            float3 a=floor(p), f=frac(p);
            f=f*f*(3-2*f);
            float3 x=float3(1,0,0), y=x.zxy, z=x.yzx;
            float b=lerp(lerp(hash3(a),hash3(a+x),f.x),
                         lerp(hash3(a+y),hash3(a+y+x),f.x),f.y);
            float t=lerp(lerp(hash3(a+z),hash3(a+z+x),f.x),
                         lerp(hash3(a+z+y),hash3(a+z+y+x),f.x),f.y);
            return lerp(b,t,f.z)-.5;
        }
        half4 ps(Varyings i):SV_Target{
            float3 N=normalize(i.normal), V=normalize(_WorldSpaceCameraPos-i.world);
            float3 L=normalize(float3(-.42,1,-.33));
            float3 fill=normalize(float3(.7,.56,.8));
            float visibility=SHADOW_ATTENUATION(i);
            float footprint=length(fwidth(N));
            float iron=patina(N*9)*saturate(1-4*footprint);
            float grain=patina(N*42)*saturate(1-19*footprint);
            float3 R=reflect(-V,N);
            float fresnel=pow(1-saturate(dot(N,V)),4);
            float direct=saturate(dot(N,L))*visibility;
            float3 body=float3(.039,.045,.054)*(.27+.53*direct+.28*saturate(dot(N,fill)));
            body*=1+.33*iron+.47*grain;
            // Soft window overhead, cooler edge reflection and warm floor bounce.
            float window=smoothstep(.56,.98,R.y)*(.27+.73*smoothstep(.04,.32,abs(R.x)));
            float edge=smoothstep(.79,1,abs(R.x))*smoothstep(-.6,.35,R.y);
            float3 env=float3(.76,.86,1)*(.083*window+.095*edge+.16*fresnel);
            env+=float3(.024,.019,.014)*smoothstep(.25,1,-R.y);
            float spec=pow(saturate(dot(R,L)),26+9*iron+12*grain);
            float3 gloss=float3(1,.96,.89)*spec*visibility*(.53+.24*grain);
            gloss+=float3(.14,.17,.21)*pow(saturate(dot(R,fill)),19);
            return half4(body+env+gloss,1);
        }
        ENDCG
    }
    Pass {
        Tags {"LightMode"="ShadowCaster"}
        CGPROGRAM
        #pragma target 5.0
        #pragma vertex vs
        #pragma fragment ps
        #pragma multi_compile_shadowcaster
        struct Varyings {V2F_SHADOW_CASTER;};
        Varyings vs(Vertex v){
            float radius=place(v);
            Varyings o;
            TRANSFER_SHADOW_CASTER_NORMALOFFSET(o)
            if(radius<=0)o.pos=float4(2,2,2,1);
            return o;
        }
        float4 ps(Varyings i):SV_Target{SHADOW_CASTER_FRAGMENT(i)}
        ENDCG
    }
}
}
