Shader "Sift/Bentonite" {
SubShader {
    Tags {"Queue"="Geometry+20" "RenderType"="Opaque"}
    Pass {
    Cull Off ZWrite On
    CGPROGRAM
    #pragma target 5.0
    #pragma vertex vs
    #pragma fragment ps
    #pragma multi_compile __ SIFT_BALL_ON
    #include "UnityCG.cginc"
    StructuredBuffer<float4> _Grains;
    #if defined(SIFT_BALL_ON)
    StructuredBuffer<float4> _ImpactBall;
    #endif
    float4x4 _Scoop;
    float _Pitch;
    struct V {float4 pos:SV_POSITION;float2 uv:TEXCOORD0;nointerpolation float4 color:TEXCOORD1;};
    float hash(uint v){
        v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;v^=v>>16;
        return v/4294967296.;
    }
    V vs(uint vertex:SV_VertexID){
        uint id=vertex/6;
        float4 g=_Grains[id];
        float a=hash(id+15),b=hash(id+1399),c=hash(id+863);
        float2 corners[6]={float2(-1,-1),float2(-1,1),float2(1,1),float2(1,1),float2(1,-1),float2(-1,-1)};
        float2 p=corners[vertex-id*6];
        float2 shape=float2(p.x*(.96+.10*b)+p.y*(c-.5)*.21,p.y*(.91+.15*c));
        float3 cam=mul(UNITY_MATRIX_V,float4(g.xyz,1)).xyz;
        cam.xy+=shape*g.w*1.08;
        cam.z+=g.w*.33;
        V o;o.pos=mul(UNITY_MATRIX_P,float4(cam,1));o.uv=p;
        // Cool grey, warmer mineral chips and occasional dark flecks.
        float3 albedo=lerp(float3(.29,.26,.21),float3(.73,.68,.58),.15+b*.8);
        albedo=lerp(albedo,float3(.34,.32,.315),.38*c);
        albedo*=a<.065?.43:a>.93?1.27:1;
        float2 d=float2(.25,.175)-abs(g.xz);
        float wall=saturate(min(d.x,d.y)/.025);
        float ao=(.55+.45*sqrt(wall))*(.71+.29*saturate((g.y-.044)/.008));
        #if defined(SIFT_BALL_ON)
        // Grain billboards use their own per-centre shading. Project the ball
        // along the window light, softening its footprint as it leaves the bed.
        float4 ball=_ImpactBall[0];
        if(ball.w>0){
            float3 offset=ball.xyz-g.xyz;
            float3 L=normalize(float3(-.42,1,-.33));
            float along=dot(offset,L);
            float gap=max(0,length(offset)-ball.w);
            float penumbra=.0015+.22*gap;
            float size=ball.w/(ball.w+penumbra);
            float mask=1-smoothstep(ball.w-penumbra,ball.w+penumbra,length(offset-along*L));
            float shadow=mask*size*size*smoothstep(0,ball.w*.3,along);
            float contact=saturate(1-gap/(ball.w*.54));
            ao*=(1-.55*shadow)*(1-.35*contact*contact);
        }
        #else
        float3 t=mul(_Scoop,float4(g.xyz,1)).xyz;
        float3 light=mul((float3x3)_Scoop,float3(-.42,1,-.33));
        float travel=-t.y/max(.1,light.y);
        float2 projected=t.xz+travel*light.xz;
        float2 dist=abs(projected)-float2(.055,.064);
        float softness=.002+abs(travel)*.25;
        float shade=(1-smoothstep(-softness,softness,max(dist.x,dist.y)))*smoothstep(-.001,.007,travel);
        float bands=smoothstep(.0013,.0018,abs(frac(projected.x/_Pitch+.0545/_Pitch+.5)-.5)*_Pitch);
        shade*=1-.45*bands*(1-saturate(travel*20))*step(abs(projected.y),.052);
        ao*=1-.40*shade;
        ao*=1-.19*exp(-55*length(max(abs(t)-float3(.053,.002,.064),0)));
        #endif
        o.color=float4(albedo*ao,a);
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
        float brightness=(.50+.57*l)*(.68+.32*N.z)*(.94+.12*facet);
        return half4(i.color.rgb*brightness,1);
    }
    ENDCG
    }
}
}
