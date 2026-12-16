using System;

// A solid palette field for the winter drop. Millimetres, viewer along +Z.
// The packer samples this once per site. Zero leaves a site empty.
internal static class WinterFriends
{
    const uint Snow=0xfffcf3, Cream=0xffedcf, Coal=0x292631, Ink=0x241b27;
    const uint Red=0xd52238, Cherry=0xf0353f, Pine=0x147352;
    const uint Gold=0xffbb2e, Wood=0x794333, Hoof=0x402830;

    static float Sq(float x) { return x*x; }
    static bool Disc(float x, float y, float a, float b)
    {
        return Sq(x/a)+Sq(y/b)<=1f;
    }
    static bool Egg(float x, float y, float z, float a, float b, float c)
    {
        return Sq(x/a)+Sq(y/b)+Sq(z/c)<=1f;
    }
    static bool Ball(float x, float y, float z, float r)
    {
        return x*x+y*y+z*z<=r*r;
    }

    // A round-ended stroke in 3D for sleeves, twigs, ears and antlers.
    static bool Stroke(float x,float y,float z,
                       float ax,float ay,float az,float bx,float by,float bz,float r)
    {
        float dx=bx-ax, dy=by-ay, dz=bz-az;
        x-=ax; y-=ay; z-=az;
        float t=(x*dx+y*dy+z*dz)/(dx*dx+dy*dy+dz*dz);
        t=Math.Min(1f,Math.Max(0f,t));
        return Sq(x-t*dx)+Sq(y-t*dy)+Sq(z-t*dz)<=r*r;
    }

    static uint Eye(float x,float y,float center,uint iris)
    {
        float dx=Math.Abs(x)-center;
        if (!Disc(dx,y,6.5f,8f)) return 0;
        if (Disc(dx+(x<0?-2f:2f),y-3f,2.2f,2.3f)) return Snow;
        return y< -3f && Math.Abs(dx)<4f ? iris : Ink;
    }

    static uint Santa(float x,float y,float z)
    {
        float u=Math.Abs(x);
        if (y>58f)
        {
            // The face and cap tilt back together. The end of the cap curls down.
            float v=.94f*(y-109f)-.342f*(z-7f), w=.342f*(y-109f)+.94f*(z-7f);
            if (Ball(x-54f,v-26f,w-3f,14f)) return Snow;
            if (v>18f && v<38f && Egg(u,v-26f,w,49f,11.5f,44f)) return Snow;
            if (v>22f && (Egg(x-3f,v-32f,w+2f,43f,32f,38f) ||
                Stroke(x,v,w,14,48,-1,36,51,-2,14) || Stroke(x,v,w,36,52,-2,52,35,0,10)))
                return Red;
            if (Egg(u,v+3f,w-43f,10f,7.5f,9f)) return 0xff9072;
            if (Egg(u-13f,v+10f-.17f*u,w-40f,15.5f,7.5f,10f)) return Snow;
            if (w>0f && Egg(u-16f,v-16f+.16f*(u-16f),w-33f,10f,3.5f,6f))
                return Snow;
            bool face=Egg(u,v,w,43f,36f,39f);
            if (face && v> -9f && (u<32f || v>10f) && w>5f)
            {
                uint eye=Eye(x,v-5f,16f,0x775247);
                if (eye!=0) return eye;
                if (Disc(u-27f,v+3f,7f,5f)) return 0xff8a78;
                return 0xffc499;
            }
            // Scalloped beard, sideburns and a smiling mouth below the moustache.
            if (face || Egg(u,v+24f,w-21f,38f,27f,24f) ||
                Ball(u-32f,v+13f,w-18f,12f) || Ball(u-25f,v+28f,w-26f,12f) ||
                Ball(u-13f,v+39f,w-26f,12f) || Ball(u,v+44f,w-25f,11f))
            {
                if (w>32f && Disc(u,v+14f,8f,6f)) return v< -16f?0xf0676a:0x712c35u;
                return Cream;
            }
        }
        if (u>22f && y>19f)
        {
            // A mitten raised in greeting, the other hand resting on the hip.
            if (x<0f)
            {
                if (Egg(u-80f,y-100f,z-7f,15f,19f,14f) ||
                    Ball(u-67f,y-96f,z-11f,8f)) return Pine;
                if (Egg(u-76f,y-84f,z-6f,18f,9f,18f)) return Snow;
                if (Stroke(u,y,z,34,74,-4,62,60,2,17) ||
                    Stroke(u,y,z,61,61,2,75,83,6,15)) return Red;
            }
            else
            {
                if (Egg(u-58f,y-41f,z-19f,15f,16f,14f) || Ball(u-48f,y-47f,z-28f,8f))
                    return Pine;
                if (Egg(u-57f,y-55f,z-13f,18f,10f,18f)) return Snow;
                if (Stroke(u,y,z,36,77,-3,56,53,12,17)) return Red;
            }
        }
        if (Egg(u-24f,y-14f,z-13f,21f,17f,34f) ||
            Egg(u-24f,y-25f,z+1f,19f,16f,21f)) return Coal;
        if (Egg(u,y-31f,z,49f,11f,42f)) return Snow;
        if (Egg(u,y-58f,z,52f,49f,47f))
        {
            if (y<24f) return Coal;
            if (Math.Abs(y-51f)<8f)
            {
                if (z>20f && u<13f && (u>8f || Math.Abs(y-51f)>4f)) return Gold;
                return Coal;
            }
            if (z>25f && u<4f) return Snow;
            return Cherry;
        }
        return 0;
    }

    static uint Snowman(float x,float y,float z)
    {
        float u=Math.Abs(x);
        // Tilt the brim with the face so the eyes remain visible from above.
        float v=.94f*(y-111f)-.342f*(z-6f), w=.342f*(y-111f)+.94f*(z-6f);
        if (v>22f && v<=59f)
        {
            if (Ball(x+26f,v-38f,w-29f,5.8f) || Ball(x+17f,v-36f,w-33f,4.4f)) return Cherry;
            if (Stroke(x,v,w,-24,39,27,-36,48,24,5.5f) ||
                Stroke(x,v,w,-24,39,28,-18,53,29,5f)) return Pine;
            if (v<30f && Disc(u,w,53f,49f)) return Coal;
            if (v>=30f && Disc(x+.055f*(v-30f),w,33f+.08f*(v-30f),33f))
                return v<41f ? Red : Coal;
        }
        if (y>70f)
        {
            // A projecting, slightly crooked carrot and individual coal pieces.
            if (w>=32f && w<73f && Disc(x-.47f*(w-36f),v+2f-.035f*(w-36f),
                1f+.25f*(73f-w),1f+.22f*(73f-w))) return 0xff791c;
            if (Egg(u,v,w,44f,40f,41f))
            {
                if (w>5f)
                {
                    uint eye=Eye(x,v-8f,17f,0x525261);
                    if (eye!=0) return eye;
                    if (Disc(u-30f,v+3f,7f,4.5f)) return 0xff9b96;
                    if (Disc(u,v+19f,3f,3f) || Disc(u-10f,v+17f,3f,3f) ||
                        Disc(u-19f,v+12f,3f,3f)) return Coal;
                }
                if (y>96f || w>30f) return Snow;
            }
        }
        if (u>36f && y>44f)
        {
            if (Stroke(u,y,z,40,60,0,85,90,3,5.3f) ||
                Stroke(u,y,z,73,82,2,73,100,3,4f) ||
                Stroke(u,y,z,77,85,2,97,83,4,4f)) return Wood;
        }
        // The scarf wraps all the way around, with two striped ends.
        if (Egg(u,y-88f+.035f*x,z-5f,49f,13f,46f)) return y>91f ? Red : Cherry;
        if ((y>32f && y<91f && Disc(x+20f+.21f*(82f-y),z-48f,10f,9f)) ||
            (y>50f && y<87f && Disc(x+34f+.30f*(82f-y),z-32f,9f,8f)))
            return (y+2f)%22f<6f ? Cream : Red;
        if (Egg(u,y-53f,z,60f,53f,56f))
        {
            if (z>30f && (Disc(u,y-67f,6f,6f) || Disc(u,y-46f,6f,6f) ||
                Disc(u,y-25f,6f,6f))) return Coal;
            return 0xf4f9ff;
        }
        return 0;
    }

    static uint Reindeer(float x,float y,float z)
    {
        float u=Math.Abs(x);
        if (y>51f)
        {
            float v=.94f*(y-102f)-.342f*(z-16f), w=.342f*(y-102f)+.94f*(z-16f);
            if (Ball(u,v+9f,w-53f,12f))
                return w>58f && Disc(x+4f,v+4f,3f,2.5f) ? 0xffb9a7u : Red;
            if (Egg(u,v+15f,w-33f,30f,20f,21f))
            {
                if (w>35f && u<14f && Math.Abs(v+25f-.034f*u*u)<1.5f) return Hoof;
                return Cream;
            }
            if (Egg(u,v,w,46f,39f,40f))
            {
                if (w>0f)
                {
                    uint eye=Eye(x,v-6f,19f,0x965427);
                    if (eye!=0) return eye;
                    if (Disc(u-31f,v+3f,7f,4f)) return 0xed7963;
                    if (Disc(u-13f,v-24f,3.2f,4.4f) || Disc(u-4f,v-29f,2.8f,4f)) return Cream;
                }
                return 0xbd6937;
            }
            // Broad leaf-shaped ears, with the inside facing forward.
            if (Egg(u-51f,v-11f-.42f*(u-51f),w,24f,13f,11f))
                return w>1f && Disc(u-53f,v-11f-.42f*(u-51f),15f,7.5f) ? 0xfbaf8bu : 0x99502bu;
        }
        if (u>11f && y>111f)
        {
            // Keep daylight between the three rounded tines on each side.
            if (Stroke(u,y,z,24,123,3,35,151,0,7.3f) ||
                Stroke(u,y,z,35,151,0,60,154,0,6.8f) ||
                Stroke(u,y,z,60,154,0,77,165,2,6.4f) ||
                Stroke(u,y,z,35,151,0,28,171,3,6f) ||
                Stroke(u,y,z,54,154,0,53,174,2,6f)) return Wood;
        }
        if (Ball(u,y-54f,z-55f,12f))
            return z>61f && (Ball(u,y-54f,z-66f,3.5f) || (u<1.2f && y<54f)) ? Hoof : Gold;
        if (Egg(u,y-66f,z-9f,46f,11f,46f)) return Red;
        if (y<63f && (Egg(u-17f,y-30f,z-39f,14f,31f,16f) ||
            Egg(u-17f,y-11f,z-46f,16f,13f,21f) ||
            Egg(u-43f,y-13f,z-16f,17f,15f,25f)))
            return y<19f ? Hoof : 0x9b512e;
        if (Egg(u,y-46f,z+7f,49f,46f,51f) || Egg(u-36f,y-32f,z+13f,25f,31f,40f))
        {
            if (z>14f && u<24f) return Cream;
            if (u>43f && (Disc(y-42f,z+12f,5f,5f) || Disc(y-29f,z+3f,4f,4f) ||
                Disc(y-46f,z-6f,4f,4f))) return Cream;
            return 0xba683a;
        }
        return 0;
    }

    public static uint Sample(int kind,float x,float y,float z)
    {
        if (y<0f || y>180f || Math.Abs(x)>110f || Math.Abs(z)>90f) return 0;
        switch (kind)
        {
            case 0: return Santa(x,y,z);
            case 1: return Snowman(x,y,z);
            case 2: return Reindeer(x,y,z);
            default: return 0;
        }
    }
}
