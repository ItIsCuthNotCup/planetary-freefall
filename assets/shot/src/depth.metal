// The hydrogen storm below the first opaque deck. A camera-length here spans
// many cloud cells, compressing the flight as well as the length of a discharge.
constant float3 low=float3(-9,5,-48);
constant float3 box=float3(30,40,43);
constant float3 west=float3(2.1,21.1,-15.35);
constant float3 east=float3(8.4,34.7,-38.85);
float water(float3 p,texture3d<float> vol,bool coarse,float step){
    float3 u=p*float3(.041,.043,.038)+.39;
    float4 a=noise3(vol,u);
    float4 b=noise3(vol,u*2.31+.104*a.zwx);
    float4 c=noise3(vol,u*5.35+.085*b.gbr+.029*a.yzx);
    // High plumes in an east-west wind with another cell below the water ice.
    float x=p.x-4.55-.113*(p.y-16)-1.42*sin(.57*p.y+.34*p.z);
    float y=p.y-16.4;
    float r=max(max(abs(x)*.95-4.65,abs(y)*.78-5.17),abs(p.z+15.32+.23*x)-4.47);
    float2 off=p.xy-float2(7.32+sin(.61*p.z+1.),30.22-1.83*sin(.37*p.z));
    float hole=max(length(off*float2(.96,.74))-4.74,abs(p.z+32)-9.02);
    float k=min(r,hole);
    float scud=exp(-powr(abs(p.z+24.1),2.f)*.46);
    // Front passing under the eye at the impact.
    float2 slot=float2(p.x-3.36-.22*(p.y-15.),p.z+14.33);
    float opening=max(length(slot*float2(.78,.97))-2.13,abs(p.y-16.74)-5.48);
    float2 well=float2(p.x-8.46,p.y-34.64-.52*(p.z+38.85));
    float aperture=max(length(well*float2(.7,.81))-2.76,abs(p.z+34.88)-5.6);
    k=min(k,min(opening,aperture)*1.62);
    float front=exp(-powr(abs(p.z+20.24+.19*(p.y-20)),2.f)*.94);
    float under=.19*front-.106*exp(-powr(abs(p.z+22.83),2.f)*.96);
    float h=clamp(k*.162,-.64,.17)+.095*scud+a.b*.86+a.g*.27+.49*b.r+.265*b.g+c.g*.258+.158*c.b+under;
    if (coarse || h<-.21) return h;
    float4 d=noise3(vol,u*13.42+.08*c.yxz+.063*b.wxy);
    float4 e=noise3(vol,u*33.28+.073*d.zwx);
    h+=.191*d.g+.11*d.b+.118*e.g+.06*e.r;
    if(step<.15 && h<.48){
        float4 f=noise3(vol,u*86.3+.079*e.zyw);
        h+=(.066*f.g+.033*f.r)*(1-smoothstep(.073f,.15f,step));
        if(step<.071)h+=.031*noise3(vol,u*211+.043*f.zwx).g;
    }
    return h;
}
float extinction(float3 p,float3 src,texture3d<float> vol){
    float3 to=src-p;
    float3 dir=normalize(to);
    float tau=0, ds=.041;
    float dst=length(to);
    for(int j=0;j<8;++j){
        float l=ds*1.62-.041;
        if(l>=dst || tau>4.2)break;
        tau+=ds*density(water(p+dir*l,vol,j>0,ds));
        ds*=1.91;
    }
    return tau;
}
float2 cell(float3 uv,texture3d<float> vol){
    float3 p=low+box*uv;
    float v=water(p,vol,true,.03);
    float3 src=p.z>-22.?west:east;
    float tau=v<-.45?0:extinction(p,src,vol);
    return float2(v,tau);
}
float4 deep(texture3d<float> cache, float3 ro,float3 rd,float3 fw,float t,texture3d<float> vol,float random,float2 flashes,float lamp){
    float d=.016*random, ds=.015, T=1.,through=0;
    float3 rgb=0;
    // House the discharge in 3D, with attenuation for all intervening clouds.
    float L=t<22.f?(west.y-ro.y)/max(.06f,rd.y):(east.z-ro.z)/min(-.08f,rd.z);
    float3 offset=float3(.104,-.059,.031)*(t-18.);
    float ca=dot(fw,rd);
    float cone=powr(max(0.f,ca),18.f);
    float sunset=1-smoothstep(17.85f,22.12f,t);
    float3 light0=float3(.57,.73,1.17);
    float3 light1=float3(1.14,.79,.86);
    float3 flare1=light0*flashes.x;
    float3 flare2=mix(light0,light1,smoothstep(18.f,24.f,t))*flashes.y;
    float3 back1=float3(.084,.044,.019)*sunset;
    float3 back2=mix(float3(.004,.0035,.0052),float3(.00011,.00015,.00020),smoothstep(20.75f,22.f,t));
    float3 led=float3(.62,.855,1.)*(.008+cone*.131)*lamp;
    for(int i=0;i<221;++i) {
        if(T<.003 || d>23.) break;
        float3 p=ro+rd*d;
        float3 w=p+offset;
        float3 uv=(w-low)/box;
        float3 bd=min(uv,1.f-uv);
        float k=saturate(min3(bd.x,bd.y,bd.z)*37.);
        float2 cs=cache.sample(linear3,uv).zw;
        float v=cs.x;
        if(k<1. || (v>-.265 && v<.64))v=water(w,vol,false,ds);
        float dens=density(v);
        ds=(.015+.0131*d)*mix(1.f,3.2f,smoothstep(.10f,.38f,-v));
        float fog=.018+.023*(1-smoothstep(-22.f,-18.8f,p.z))*smoothstep(-18.f,-14.f,p.z);
        float sigma=6.7*dens;
        float tau=max(0.f,mix(1.65f,cs.y,k)+.065*(dens-density(cs.x)));
        float key=exp(-4.8*tau)+.297*exp(-1.18*tau)+.094*exp(-.224*tau);
        float3 A=p-west,B=p-east;
        float3 flash=flare1*6.7f/(.92+dot(A,A))+flare2*10.f/(1.65+dot(B,B));
        float3 ember=back1*exp(min(0.f,.38f*(p.z+12.)))*(1+.4*max(0.f,-rd.x));
        float3 bounce=back2+flash*.004;
        float3 lit=bounce+(ember+flash*1.55)*(.018+key)*(.67+.48*dens);
        float3 haze=bounce+.3*ember+flash*.18;
        float3 col=(sigma*lit+fog*haze)/(sigma+fog);
        if(t<22.1){
            float layer=exp(-abs(p.z+20.56)*1.41);
            col+=layer*float3(.025,.013,.0064)*(.06+key)*(.49+.59*dens)*(1.-smoothstep(21.8f,22.1f,t));
        }
        if (lamp>.001 && d<3.2){
            float v=noise3(vol,w*.395+noise3(vol,w*.137).xyz*.094).r;
            float puffs=clamp(v*5.33+.85,.018,2.75);
            puffs*=puffs;
            col+=led*(.234*puffs+1.07*dens)/(.63+d*d)*(1-smoothstep(1.9f,3.19f,d));
        }
        float wt=exp(-(sigma+fog)*ds);
        rgb+=T*(1-wt)*col;
        if(d<=L && L<d+ds)through=T;
        d+=ds;
        T*=wt;
    }
    return float4(rgb+T*back2,through);
}
