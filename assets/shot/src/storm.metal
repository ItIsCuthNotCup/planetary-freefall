#include <metal_stdlib>
using namespace metal;
struct Frame {float4 position, right, up, forward, sun;};
constant float R=710.f;
constexpr sampler atlas(coord::normalized,address::repeat,filter::linear,mip_filter::linear);
constexpr sampler linear3(coord::normalized,address::repeat,filter::linear,mip_filter::none);
float3 sky(float3 rd,float3 sun) {
    float cosTheta=max(0.f,dot(sun,rd));
    return float3(.0003,.00055,.0011)+float3(1,.89,.70)*.007*pow(cosTheta,10.f);
}
uint mixi(uint n){n^=n>>16;n*=0x7feb352du;n^=n>>15;n*=0x846ca68bu;n^=n>>16;return n;}
float rand1(uint n){return float(mixi(n)&0xffffff)/16777216.f;}
float3 orbit(float3 ro,float3 rd,float3 sun,texture2d<float> belt,texture2d<float> spot,texture3d<float> vol,float pixel,float time){
    float3 co=ro+float3(0,0,R);
    float b=dot(rd,co);
    float det=b*b-dot(ro,ro)-2*R*ro.z;
    float3 bg=sky(rd,sun);
    if (det<0 || b>0){
        float3 limb=normalize(co-b*rd);
        float illum=smoothstep(-.15f,.75f,dot(limb,sun));
        return bg+float3(.23,.448,.79)*exp(min(0.f,det/(2.f*R*.96f)))*illum;
    }
    float range=-b-sqrt(det);
    float3 n=normalize(co+rd*range);
    float face=saturate(-dot(rd,n)),sunlight=dot(n,sun);
    // Tangent frame centered on the eddies on the western edge of the Great Red Spot.
    float lat0=-.352f;
    float lon=atan2(n.x,n.z*cos(lat0)-n.y*sin(lat0));
    float lat=asin(clamp(n.z*sin(lat0)+n.y*cos(lat0),-.99999f,.99999f));
    float2 uv=float2(.342f+lon/(2*M_PI_F),.5-lat/M_PI_F);
    float footprint=pixel*range/max(.25f,face);
    float2 xy=float2((uv.x-.3647f)*4190.f,(uv.y-.6135f)*4461.f);
    float2 local=xy*float2(1.f/621,1.f/268)+float2(.799,.579);
    float2 we=smoothstep(0.f,float2(.12,.19),min(local,1.f-local));
    float wt=we.x*we.y;
    float3 coord=float3(xy,.0012f*time);
    // Filaments smaller than the source imagery. Vorticity follows the storm edge.
    float r=length(xy*float2(.0108,.0168));
    float3 wcoord=float3(r*1.6,xy.x*.0047,xy.y*.0047);
    float3 warp=vol.sample(linear3,coord*.015).rgb-.5;
    float3 small=vol.sample(linear3,coord*.048+warp*.081).rgb-.5;
    float3 turb=vol.sample(linear3,wcoord+warp*.03+small*.02).rgb-.5;
    float2 perturb=warp.xy*1.2+small.xy*.42+turb.xy*.12;
    float3 c=belt.sample(atlas,uv+perturb/4360,level(max(0.f,log2(footprint)))).rgb;
    float3 d=spot.sample(atlas,local+perturb/float2(621,268),level(max(0.f,log2(footprint*4.4f)))).rgb;
    float lum=dot(d,float3(.22,.69,.09));
    d=mix(float3(lum),d,.88f)*float3(1.,1.02,1.10);
    // Shadow relief in the small billows, localized to the sunlit hemisphere.
    float3 hi=vol.sample(linear3,coord*.17+small*.17+turb*.07).rgb-.5;
    float3 micro=vol.sample(linear3,coord*.65+hi*.06).rgb-.5;
    float3 u=coord*float3(.008,.019,.002);
    float3 drift=vol.sample(linear3,u*.51).rgb-.5;
    u+=.159*drift;
    float3 curl=vol.sample(linear3,u).rgb-.5;
    u+=.064*curl;
    float3 shear=vol.sample(linear3,u*2.73).rgb-.5;
    u+=.019*shear;
    float3 jets=vol.sample(linear3,u*float3(3.7,12.4,3.3)).rgb-.5;
    float3 twirl=vol.sample(linear3,u*float3(8.3,31.4,5.)+jets*.040).rgb-.5;
    float3 jetmini=vol.sample(linear3,u*float3(19.,70.,8.)+twirl*.031).rgb-.5;
    c=mix(c,d,wt);
    float l=dot(c,float3(.22,.69,.09));
    c=mix(float3(l),c,1.16);
    float v=(turb.x*.087+small.x*.051+warp.g*.065)*(1-smoothstep(.6f,2.f,footprint))+
            (.1*hi.g+.067*hi.r)*(1-smoothstep(.12f,1.1f,footprint))+
            (micro.g*.059+.048*micro.b)*(1-smoothstep(.05f,.26f,footprint));
    v+=.112*jets.x+.065*jets.g+(.095*twirl.b+.055*twirl.g)*(1-smoothstep(.32f,1.55f,footprint))+jetmini.x*.093*(1-smoothstep(.18f,.71f,footprint));
    float3 rho=pow(max(.011f,c+v),float3(2.45))*float3(1.12,.975,.865);
    float f=max(.0f,sunlight);
    float3 color=rho*(f*1.68+.165*sqrt(f)+.05*smoothstep(-.14f,.08f,sunlight));
    color*=pow(face,.24f);
    float rim=exp(-face*14.f);
    float3 fog=float3(.31,.47,.69)*(.062+rim*.8+.22*pow(1.f-face,4.f));
    color+=fog*smoothstep(-.11f,.63f,sunlight);
    return color+bg*.5;
}
// Four channels of independent periodic, fractalized value and cellular noise.
float4 noise3(texture3d<float> vol,float3 p){return vol.sample(linear3,p)-.5;}
float field(float3 p,texture3d<float> vol,bool detail,float ds){
    float3 q=p*float3(.048,.055,.065)+float3(.31,.2,.27);
    float4 a=noise3(vol,q);
    float4 b=noise3(vol,q*2.38+a.zxy*.067);
    float4 c=noise3(vol,q*5.11+b.wzx*.058+a.xzy*.042);
    float x=p.x-(.56+.138*p.y+.65*sin(1.08*p.y+.54*p.z));
    float top=.59+3.5*a.r+1.65*b.b;
    float trench=exp(-x*x*.26)*smoothstep(-11.f,-7.f,p.z);
    float dens=.069 + a.b*1.15 + a.r*.42 + b.g*.54 + c.g*.295
              -max(0.f,p.z-top)*.44 - trench*.195
              +.15*(1-smoothstep(-5.f,-1.f,p.z)) +.31*(1-smoothstep(-12.f,-9.f,p.z));
    float k=max(0.f,-p.z);
    float2 off=p.xy-float2(.76+.19*k+.43*sin(.78*k+.6),.49+.96*k);
    float clearance=length(off*float2(.97,.74));
    // A thinner layer hangs above the deep storm at entry.
    float pocket=1.-smoothstep(.46f,1.69f,clearance+.114*a.g+.29*c.z);
    dens-=pocket*.59*(1-smoothstep(.1f,2.0f,p.z));
    dens-=.19*exp(-powr(abs(p.z+4.1f),2.f)*.64);
    if(dens<-.13 || !detail) return dens;
    float4 d=noise3(vol,q*12.97+b.wxz*.11+c.xzw*.05);
    float4 e=noise3(vol,q*32.9+d.zwx*.076);
    dens+=.236*d.g+.118*e.g+.12*c.b+.087*d.r;
    if(ds<.23 && dens<.48) {
        float4 f=noise3(vol,q*81.4+e.xzw*.055);
        dens+=(.061*f.g+.061*e.b)*(1-smoothstep(.10f,.23f,ds));
        if(ds<.085) dens+=.039*noise3(vol,q*183.8+f.zxy*.06).g;
    }
    return dens;
}
float density(float v){return smoothstep(-.04f,.41f,v);}
float shadow(float3 p,float3 sun,texture3d<float> vol,float base){
    float tau=0;
    float d=.032;
    for(int i=0;i<8;i++){
        float distance=d*1.51-.025;
        float3 x=p+sun*distance;
        if (x.z>3.3f)break;
        float f=field(x,vol,i<2,base+d*.52);
        tau+=density(f)*d;
        d*=1.986;
    }
    return tau;
}
#include "depth.metal"
constant float3 sz=float3(28.,28.,18.);
constant float3 origin=float3(-13.,-9.,-14.);
kernel void precompute(texture3d<float> vol [[texture(0)]], texture3d<half,access::write> cache [[texture(1)]], uint3 gid [[thread_position_in_grid]]) {
    float3 uv=(float3(gid)+.5)/float3(512,512,384);
    float3 p=origin+uv*sz;
    float coarse=field(p,vol,false,.05);
    float e=0;
    if(coarse>-.54) e=shadow(p,normalize(float3(-.845,.42,.335)),vol,.02);
    cache.write(half4(float4(coarse,e,cell(uv,vol))),gid);
}
float3 cloudy(texture3d<float> cache, float3 ro,float3 rd,float3 sun,float t,texture3d<float> vol,float random,float3 farColor,float2 flashes){
    // One length unit in the lower deck spans a group of storm cells.
    float d=max(.003f,(ro.z-3.75f)/max(.05f,-rd.z));
    float end=min(d+33.f, (ro.z+14.f)/max(.05f,-rd.z));
    float trans=1.f;
    float3 c=0;
    float ds=(.022f+.008f*d);
    d+=ds*random;
    float ct=dot(rd,sun);
    float phase=.55+1.1*pow(.665/(1.4225-1.3*ct),1.5f);
    float3 colorTop=float3(1.42,.81,.354);
    float3 fogCloud=mix(float3(.038,.071,.118),float3(.57,.264,.067),saturate(ct*.69+.38));
    float3 lightning1=float3(-.46,5.4,-4.95);
    float3 lightning2=float3(4.09,9.4,-9.87);
    for(int i=0;i<265;i++){
        if (d>end || trans<.006) break;
        float3 p=ro+rd*d;
        float3 wp=p+float3(.128f,-.058f,.04f)*(t-11.f);
        float3 uv=(wp-origin)/sz;
        float3 bd=min(uv,1.f-uv); float k=min3(bd.x,bd.y,bd.z)*52.f;
        float2 qs=cache.sample(linear3,uv).xy;
        float v=k>1 && qs.x<-.24 ? qs.x : field(wp,vol,true,ds);

        float dens=density(v);
        ds=(.017f+.0108f*d)*mix(1.f,2.45f,smoothstep(.06f,.24f,-v));
        float sigma=7.9*dens;
        // Amber haze is most apparent looking into light over a distant chasm.
        float haze=.022f+.017*(1-smoothstep(-3.5f,1.f,p.z));
        float3 li=0;
        float day=exp(min(0.f,(p.z+.8f)*.237));
        if(dens>.001){
            float tau=qs.y;
            if(k<1.f) tau=mix(shadow(wp,sun,vol,ds),tau,saturate(k));
            tau=max(0.f,tau+.039*(dens-density(qs.x)));
            float scatter=1.04*exp(-tau*5.7)+.32*exp(-tau*1.45)+.15*exp(-tau*.39);
            float powder=.62+.49*(1-exp(-dens*4.1));
            float orange=smoothstep(-.8f,2.7f,p.z);
            float3 key=mix(float3(1.14,.462,.162),colorTop,orange);
            float3 fill=mix(float3(.054,.064,.082),float3(.15,.176,.224),smoothstep(-1.9f,3.7f,p.z));
            li=day*(powder*key*phase*scatter+fill*(.28+1.18*exp(-tau*.97)));
        }
        float3 lit=(li*sigma+fogCloud*day*haze)/(sigma+haze);
        if(flashes.x+flashes.y>.00001){
            float3 a=p-lightning1,b=p-lightning2;
            float glow=flashes.x/(.15+dot(a,a)) + flashes.y/(.285+dot(b,b));
            lit+=float3(.38,.62,1.16)*glow*(.1+3.5*dens)*1.35;
        }
        float stepT=exp(-(sigma+haze)*ds);
        c+=trans*(1.f-stepT)*lit;
        trans*=stepT;d+=ds;
    }
    return c+trans*farColor*.29;
}
kernel void atmosphere(device float4 *out [[buffer(0)]],constant Frame &fr [[buffer(1)]],constant int4 &info [[buffer(2)]],texture2d<float> planet [[texture(0)]],texture2d<float> grs [[texture(1)]],texture3d<float> vol [[texture(2)]],texture3d<float> cache [[texture(3)]],uint2 gid [[thread_position_in_grid]]){
    uint index=gid.y*info.x+gid.x;
    float2 jitter=float2(rand1(index),rand1(index+3718211));
    jitter=fract(jitter+float2(.75487766,.56984029)*info.z);
    float2 screen=(float2(gid)+jitter-float2(info.xy)*.5f)/info.x*2.f*fr.right.w;
    float3 ray=normalize(fr.forward.xyz+fr.right.xyz*screen.x-fr.up.xyz*screen.y);
    float3 sun=fr.sun.xyz,eye=fr.position.xyz;
    float t=fr.position.w;
    float cloudWeight=smoothstep(5.28f,7.93f,t);
    float3 rgb=0;
    if(cloudWeight<1) rgb=orbit(eye,ray,sun,planet,grs,vol,1.8/info.x,t);
    float layer=smoothstep(15.61f,16.64f,t);
    float optical=0.;
    if(cloudWeight>0 && layer<1.){
        float rv=fract(rand1(index+459472)+float(info.z)*.61803399);
        float3 air=cloudy(cache,eye,ray,sun,t,vol,rv,float3(.022,.026,.039),float2(fr.up.w,fr.forward.w));
        rgb=mix(rgb,air,cloudWeight);
    }
    if(layer>0.){
        float rand=fract(rand1(index+125456)+float(info.z)*.61803399);
        float4 plate=deep(cache,eye,ray,fr.forward.xyz,t,vol,rand,float2(fr.up.w,fr.forward.w),fr.sun.w);
        rgb=mix(rgb,plate.xyz,layer);optical=plate.w;
    }
    if(info.z==0)out[index]=0;
    out[index]+=float4(rgb,optical)/float(info.w);
}
