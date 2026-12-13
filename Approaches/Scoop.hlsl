// Shared by Grain, EXAMM, EXAMM - 2 and EXAMM - 3. Distances are in metres.
// The scene supplies the scoop transform, solid box response and step constants.
void rail(inout float3 q,inout float3 v,float r,float3 prior,bool primary){
    const float k=.28125;
    const float scale=rsqrt(1+k*k);
    float xc=q.x>=0?.0545:-.0545;
    if(abs(q.x-xc)>.0015+r || abs(q.z)>.064+r || q.y<-.003-r)return;
    // The top is a finite segment in yz with outward normal (0,1,k)/sqrt(1+k²).
    // Height changes 36 mm over 128 mm. Front, rear and bottom remain flat.
    float cap=.024-k*q.z;
    float clearTop=(cap-q.y)*scale;
    if(clearTop < -r)return;
    // First project onto the yz polygon. Extrusion makes x separable.
    float z=clamp(q.z,-.064,.064);
    float2 u=float2(clamp(q.y,-.003,.024-k*z),z);
    if(q.y>u.x){
        float zt=clamp((q.z-k*(q.y-.024))/(1+k*k),-.064,.064);
        u=float2(.024-k*zt,zt);
    }
    float3 d=float3((q.x-xc)-clamp(q.x-xc,-.0015,.0015),q.yz-u);
    float d2=dot(d,d);
    if(d2>=r*r)return;
    float3 n; float depth;
    if(d2<1.e-14){
        float clearance=clearTop;
        n=float3(0,scale,k*scale);
        if(.0015-abs(q.x-xc)<clearance){clearance=.0015-abs(q.x-xc);n=float3(q.x>=xc?1:-1,0,0);}
        if(.064-abs(q.z)<clearance){clearance=.064-abs(q.z);n=float3(0,0,q.z>=0?1:-1);}
        if(q.y+.003<clearance){clearance=q.y+.003;n=float3(0,-1,0);}
        depth=r+clearance;
    }else{
        float len=sqrt(d2);n=d/len;depth=r-len;
    }
    float vn=dot(v,n);
    q+=n*depth;
    // Static friction can hold only established contacts on the top of a stationary rail.
    // Both slip and tangential velocity must fit within friction budgets.
    // Never undo peer movement in secondary projections or capture a free fall.
    if(primary && last.w==0 && vn<0 && n.y>.95 && n.z>.26 && abs(n.x)<.00001){
        float3 old=localSpace(prior-center.xyz);
        float gap=(old.y+k*old.z-.024)*scale-r;
        float3 slip=q-old-n*dot(n,q-old);
        float3 vt=v-vn*n;
        if(abs(old.x-xc)<.0015 && abs(old.z-r*k*scale)<.064 &&
           abs(gap)<.000001 && dot(slip,slip)<=.38*.38*depth*depth &&
           dot(vt,vt)<=.38*.38*vn*vn)
            q-=slip;
    }
    v-=min(0,vn)*1.035*n;
    v-=limitLength(v-dot(v,n)*n, .38*(max(0,-vn)+.25*depth/DT));
}

void applyScoop(inout float3 p,inout float3 v,float r,float3 prior,bool primary){
    if(any(abs(p-center.xyz)>float3(.105,.110,.105)))return;
    float3 q=localSpace(p-center.xyz);
    if(any(abs(q-float3(0,.019,0))>float3(.059,.026,.070)))return;
    float3 surface=(center.xyz-last.xyz + q.x*(right.xyz-lastRight.xyz)+q.y*(up.xyz-lastUp.xyz)+q.z*(front.xyz-lastFront.xyz))/DT;
    float3 rel=localSpace(v-surface);
    solid(q,rel,r,float3(0,.0195,-.0655),float3(.056,.0225,.0015));
    rail(q,rel,r,prior,primary);
    if(abs(q.y+.0015)<.00151+r){
        solid(q,rel,r,float3(0,-.0015,.0585),float3(.053,.0015,.0055));
        solid(q,rel,r,float3(0,-.0015,-.058),float3(.053,.0015,.006));
        solid(q,rel,r,float3(0,-.0015,0),float3(.053,.0015,.0025));
        float x=clamp(round((q.x+.0545)/right.w),1.,up.w)*right.w-.0545;
        solid(q,rel,r,float3(x,-.0015,0),float3(.0015,.0015,.064));
    }
    p=center.xyz+worldSpace(q);
    v=surface+worldSpace(rel);
}

// Constrain only the gravity compensation. A real contact or a moving tool
// can still push a grain up. Never pay for the same displacement twice.
float remainingSupport(float oldY,float resolvedY,float predictedVy,float dt){
    float down=min(oldY-resolvedY,-predictedVy*dt);
    return clamp(down,0.,gravity*dt*dt);
}
