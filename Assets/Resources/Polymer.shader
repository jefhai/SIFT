Shader "Sift/Polymer" {
 Properties {
    _Color("Pigment",Color)=(1,1,1,1)
    _Glossiness("Polish",Range(0,1))=.45
    _Tray("Tray",Float)=0
 }
 SubShader {
    Tags {"RenderType"="Opaque"}
    Pass {
        Tags {"LightMode"="ForwardBase"}
        CGPROGRAM
        #pragma vertex vs
        #pragma fragment ps
        #pragma multi_compile_fwdbase
        #include "UnityCG.cginc"
        #include "AutoLight.cginc"
        struct inputData {float4 vertex:POSITION;float3 normal:NORMAL;};
        struct varyings {float4 pos:SV_POSITION;float3 world:TEXCOORD0;float3 normal:TEXCOORD1;float3 local:TEXCOORD2; SHADOW_COORDS(3)};
        float4 _Color;
        float _Glossiness,_Tray;
        varyings vs(inputData v){
            varyings o;
            o.pos=UnityObjectToClipPos(v.vertex);
            o.world=mul(unity_ObjectToWorld,v.vertex).xyz;
            o.local=v.vertex.xyz;
            o.normal=UnityObjectToWorldNormal(v.normal);
            TRANSFER_SHADOW(o)
            return o;
        }
        half4 ps(varyings i):SV_Target{
            float3 N=normalize(i.normal);
            float3 V=normalize(_WorldSpaceCameraPos-i.world);
            float3 L=normalize(float3(-.42,1,-.33));
            float3 rim=normalize(float3(.35,.62,.83));
            float3 p=i.local;
            float fres=pow(1-saturate(dot(V,N)),4);
            float ao=1;
            if(_Tray>.5){
                float inside=step(dot(N.xz,p.xz),-.04);
                float outer=(.72+.28*smoothstep(-.012,.058,p.y))*(1-.28*exp(-abs(.104-p.y)*126));
                float inner=.4+.62*smoothstep(.034,.122,p.y);
                float corner=length(max(abs(p.xz)-float2(.218,.143),0));
                inner*=1-.11*smoothstep(.028,.034,corner);
                ao=lerp(outer,inner,inside);
            }else{
                float edge=min(.053-abs(p.x),.064+p.z);
                ao*=1-.34*exp(-abs(edge)*128)*exp(-abs(p.y)*66);
                ao*=.72+.28*smoothstep(.034,.083,i.world.y);
            }
            float visibility=SHADOW_ATTENUATION(i);
            float3 lighting=lerp(float3(.24,.23,.21),float3(.55,.58,.6),N.y*.5+.5)
                           +float3(.67,.625,.57)*saturate(dot(N,L))*visibility
                           +float3(.23,.25,.29)*saturate(dot(N,rim));
            float3 H=normalize(L+V), R=reflect(-V,N);
            float spec=pow(saturate(dot(N,H)),94)*.25*visibility
                      +pow(saturate(dot(N,normalize(rim+V))),120)*.32;
            // Long strip lights reflected in curved moulded edges.
            float panels=smoothstep(.61,.98,R.y)*(.24+.76*smoothstep(.41,.95,abs(R.x)*4));
            panels+=smoothstep(.75,.99,abs(R.x))*smoothstep(-.4,.3,R.y);
            float3 color=_Color.rgb*lighting*ao;
            color+=ao*(_Glossiness*(spec+.18*panels)+(.046+.16*panels)*fres);
            return half4(color,1);
        }
        ENDCG
    }
    UsePass "Legacy Shaders/VertexLit/SHADOWCASTER"
 }
}
