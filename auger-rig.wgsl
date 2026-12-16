// Visual-only contact map. Read the same positions the renderer receives,
// with no writes to the particle state or CPU readback.
@group(0) @binding(0) var<storage, read> grains:array<vec4f>;
@group(0) @binding(1) var<storage, read_write> deposits:array<atomic<u32>>;
@group(0) @binding(2) var<uniform> count:u32;

@compute @workgroup_size(128)
fn markBore(@builtin(global_invocation_id) id:vec3u){
 if(id.x>=count){return;}
 let g=grains[id.x];
 let h=g.y-.0308;
 let local=vec3f(.984807753*g.x-.173648178*h,.173648178*g.x+.984807753*h,g.z);
 let p=local-vec3f(-.055,.0255,0.);
 let t=dot(p.xy,vec2f(.8,.6));
 if(g.w<=0. || t<.010 || t>=.53){return;}
 let radial=vec2f(dot(p.xy,vec2f(-.6,.8)),p.z);
 let d=length(radial);
 if(d<.03302-1.3*g.w || d>.03302){return;}
 let u=fract(atan2(radial.y,radial.x)/6.28318530718);
 let v=(t-.010)/.520;
 let cell=(u32(u*64.)&63u)+64u*min(143u,u32(v*144.));
 atomicAdd(&deposits[cell],1u);
}
