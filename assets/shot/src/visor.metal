#include <metal_stdlib>
using namespace metal;
struct Exposure {float4 key,sun,shift,cue;};
constexpr sampler s(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear);
float ga(float x,float w){return exp(-(x*x)/(w*w));}
float puck(float2 p,float r,float a){return 1.f-smoothstep(r-a,r+a,length(p));}
float3 flare(float2 q,float2 sol,float haze,float dust){
    float2 dp=q-sol;
    float d=length(dp);
    float axis=dot(dp,normalize(-sol));
    float side=dot(dp,normalize(float2(sol.y,-sol.x)));
    float2 dir=dp/(d+.00001);
    float3 warm=float3(1.0,.795,.505);
    float3 aqua=float3(.24,.53,.69);
    float angle=atan2(dp.y,dp.x);
    float rays=pow(abs(cos(angle*6.+.13)),29.f)*ga(d,.142);
    float diffraction=(.50+.14*cos(94*angle+.5)+.2*cos(81*angle+2.4)+.12*cos(117*angle))*ga(d,.155);
    // A secondary image of the off-axis Sun reflected from the inner gold film.
    float3 c=warm*(.0043/(.00034+d*d)+.086*ga(d,.43)+.76*rays+diffraction*.36);
    c+=float3(1.,.94,.83)*puck(dp,.010,.006)*29.;
    c+=float3(.61,.84,1.)*(ga(dp.y,.0022)*.48+ga(dp.y,.009)*.08)*ga(dp.x,.337);
    c+=float3(.89,.48,.17)*ga(dp.y+dp.x*.019-.036,.009)*ga(dp.x,.32)*.078;
    c+=warm*(.033+.99*ga(d,.35)+.078*ga(side,.157))*dust;
    c+=aqua*.055*ga(side,.041)*ga(axis-.371,.262);
    // Two weak caustics from the curved visor.
    float sector=smoothstep(.25f,.92f,dot(dir,normalize(-sol)));
    c+=sector*(warm*.046*ga(d-.387,.021)+aqua*.052*ga(d-.42,.013)+aqua*.038*ga(d-.398,.068));
    float2 z=q+sol*.68;
    c+=float3(.95,.46,.14)*(.022*puck(z,.18,.028)+.033*ga(length(z)-.172,.024));
    c+=float3(.12,.67,.44)*(.056*puck(q+sol*.32,.052,.011)+.041*puck(q+sol*.24,.032,.01));
    c+=float3(.21,.44,.61)*(.027*puck(q+sol*.39,.095,.034)+.27*puck(q+sol*.17,.016,.006));
    c+=float3(.89,.44,.17)*ga(length(q-sol*.54),.024)*.072;
    c+=float3(.51,.4,.34)*.064*ga(d-.16,.066)*haze;
    return c;
}
kernel void optics(device packed_float3* pixels [[buffer(0)]], constant Exposure& ex [[buffer(1)]],texture2d<float> pic [[texture(0)]],texture2d<float> glass [[texture(1)]], uint2 gid [[thread_position_in_grid]]){
    float2 size=float2(pic.get_width(),pic.get_height());
    float2 ratio=float2(1.,size.y/size.x);
    float2 uv=(float2(gid)+.5)/size;
    float2 p=(uv*2.-1.)*ratio;
    float2 q=p+ex.shift.xy;
    q+=float2(q.y,-q.x)*ex.shift.z*.00071;
    float t=ex.key.x, direct=ex.key.y, day=ex.key.z, led=ex.key.w;
    float2 solar=normalize(ex.sun.xy*float2(1.,-.90))*float2(1.006,.842);
    solar+=float2(.092,.053)+.75*ex.shift.xy;
    solar+=float2(-.208,-.068)*smoothstep(1.28f,3.37f,t);
    solar.x+=.106*smoothstep(5.04f,6.42f,t);
    float2 uvGlass=q*.47/ratio+.5;
    float4 tex=glass.sample(s,uvGlass,level(0.));
    float dust=tex.r,haze=tex.g;
    float fracture=ex.cue.z*smoothstep(1.32f,1.61f,ex.cue.z+q.x)*tex.b;
    float fringe=tex.a*ex.cue.z;
    float2 dome=float2(q.x/1.026,(q.y-.008)/.614);
    float r=powr(abs(dome.x),2.55f)+powr(abs(dome.y),2.36f);
    r=sqrt(r);
    float edge=smoothstep(.61f,1.045f,r);
    float rm=dot(p,p);
    float3 blue=float3(.59,.78,1.);
    float3 amber=float3(1.,.68,.39);
    float3 electricity=ex.cue.x*blue+ex.cue.y*mix(blue,float3(1.,.72,.79),smoothstep(19.f,24.f,t));
    float3 illumination=amber*day+electricity*1.26+led*.14*blue;
    float2 cuv=uv+p*(.5/ratio)*(.025*(rm-1.32)+.009*edge-.004*fringe-.012*fracture);
    float2 offset=p*.5/ratio*(.00074*rm+.00102*edge+.0012*fringe);
    float3 c=pic.sample(s,cuv,level(0.)).xyz;
    c.r=pic.sample(s,cuv-offset,level(0.)).r;
    c.b=pic.sample(s,cuv+offset,level(0.)).b;
    float3 defocus=pic.sample(s,cuv,level(5.68)).xyz;
    float3 reflected=pic.sample(s,.5+(uv-.5)*float2(-.89,.85),level(5.1)).rgb;
    float3 bevel=pic.sample(s,cuv-p/ratio*(.014+.022*edge),level(2.8)).rgb;
    float3 body=pic.sample(s,cuv,level(1.22)).rgb;
    float3 sharp=max(0.f,c-body);
    c=max(0.f,c+(c-body)*.16);
    c=mix(c,defocus,.025+.037*edge);
    c*=1.-.17*rm-.18*edge;
    float3 inner=illumination*.026+defocus*.42+blue*reflected*.32;
    c+=reflected*blue*(.004+.045*edge*edge)+bevel*float3(.91,.71,.52)*(.011+.068*edge*edge);
    float breath=smoothstep(.25f,.62f,q.y+haze*.102)*(.28+.72*edge)*(.09+ex.shift.w*.43);
    c=mix(c,inner*.9+defocus*.74+led*blue*.057,breath);
    c+=(edge*edge*.25+breath*.17)*inner*haze;
    c+=(.037*inner+.0057*illumination)*dust;
    c+=blue*led*(.008*ga(length(q-float2(-.81,-.33)),.34)+.0042*dust);
    c+=.19*inner*edge*ga(r-.913,.02)*smoothstep(.05f,.65f,abs(q.x));
    // Mechanical seal. Its gasket, retaining band and weave sit closer than
    // minimum focus, each receiving light from a different region of the sky.
    float theta=atan2(dome.y,dome.x);
    float contact=ga(length(q-solar),.31);
    float metal=(.13+.8*contact+.17*max(0.f,sin(theta*6.1+.63)));
    float slots=pow(abs(cos(theta*17.+.42)),14.f);
    float3 sky=illumination*.22+reflected*.33+defocus*.39+day*float3(.056,.071,.091);
    float3 flange=sky*(.007+.004*(1.+cos(148*r))+.012*haze);
    flange+=metal*sky*(.31*ga(r-1.023,.009)+.079*ga(r-1.043,.022)+.143*ga(r-1.112,.014)+.027*ga(r-1.09,.032));
    flange+=metal*float3(.33,.48,.71)*sky*ga(r-1.158,.025)*(.17+.24*slots);
    flange+=.087*sky*slots*ga(r-1.066,.019);
    flange+=day*float3(.016,.006,.002)*ga(r-1.045,.023);
    // Visor clamps sit on the outboard side of the O-ring.
    float along=atan2(abs(dome.y),abs(dome.x));
    float2 bolt=float2((along-.72)*.91,r-1.103);
    float rad=length(bolt);
    float recess=smoothstep(1.035f,1.057f,r)*(1.-smoothstep(.075f,.108f,abs(along-.72)));
    float notch=ga(abs(along-.72)-.077,.009);
    flange*=1.-.64*recess;
    flange+=sky*(.031+.052*metal)*recess*(.63+.48*haze);
    flange+=sky*notch*ga(r-1.099,.042)*.049;
    float3 ring=sky*(.064+.135*metal)*(.79+.46*ga(bolt.y+.019,.013));
    flange=mix(flange,ring,ga(rad-.037,.009));
    flange=mix(flange,sky*(.004+.046*ga(rad-.016,.006)),1.-smoothstep(.016f,.034f,rad));
    float rib=pow(abs(cos(along*78)),4.f);
    flange+=blue*sky*.055*ga(r-1.132,.017)*rib*ga(along-.46,.14);
    c+=inner*(.41*ga(r-.984,.013)+.17*ga(r-.949,.008))*edge;
    c=mix(c,flange,smoothstep(.984f,1.017f,r));
    if(direct>.00001){
        c+=direct*flare(q,solar,haze,dust)*(1.-.85*smoothstep(1.035f,1.152f,r));
        c+=direct*contact*amber*(.56*ga(r-1.012,.012)+.074*ga(r-.962,.019));
    }
    // A fault lamp on the inner chest pack scatters from the lower retaining
    // ring after the pressure shock. There is no instrument overlay in the shot.
    float leak=smoothstep(21.87f,21.99f,t)*(.16+.84*ga(t-21.99,.156)+.21*ga(t-22.478,.21)+.41*smoothstep(27.72f,29.47f,t));
    float3 red=float3(1.,.22,.053)*leak;
    float corner=ga(length((q-float2(.58,.562))*float2(.77,1.)),.21);
    c+=red*corner*(.022*ga(r-1.111,.042)+.0041*ga(r-.963,.061)+.018*ga(r-1.012,.009)+.0065*haze+.0022*dust);
    c+=red*.012*ga(q.x-.57,.084)*ga(q.y-.531,.018);
    c+=red*.0024*ga(length(q+float2(.26,.28)),.09);
    // As the head turns at impact the fault light sweeps the newly fractured
    // seal, then disappears when the port lamp catches. Keep the chasm dark.
    float probe=smoothstep(21.80f,21.96f,t)*(1.-smoothstep(22.44f,22.76f,t));
    if (probe>0.){
        float sweep=.57+.15*smoothstep(21.85f,22.5f,t);
        float hit=ga(length((q-float2(sweep,.49))*float2(1.,.88)),.405);
        float light=hit*(.022*(.83+.65*haze)+.031*dust)+.009*ga(length(q-float2(.87,.07)),.43);
        light+=hit*(.20*ga(r-1.032,.015)+.055*ga(r-.994,.021)+.021*ga(r-.943,.033));
        light+=(fracture+.27*fringe)*(.065+.12*ga(q.x-.828,.088));
        light+=.031*ga(length(q-float2(sweep+.073,.36)),.093);
        c+=probe*light*float3(1.,.195,.07);
    }
    if(fracture+fringe>0){
        float spec=.056+.71*ga(q.x-.812,.071)+.14*ga(q.y+.147,.061);
        float3 glint=blue*led*.174+electricity*.20+day*.07+red*.029;
        c+=(fracture+.26*fringe)*spec*(glint+defocus*.42);
    }
    pixels[gid.y*pic.get_width()+gid.x]=packed_float3(c);
}
