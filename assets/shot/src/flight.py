"""Single shot, Z up. Length and time are compressed at orbital scale."""
import math, numpy as np
import movement as mv
from movement import spline, ramp, knots
fps=24
n=720
fov=84
sun=np.array([-.845,.42,.335])
sun=sun/np.linalg.norm(sun)
def ph(t,seed):
    r=np.random.default_rng(seed)
    f = np.array([.38,.71,1.2,2.1,4.2,6.9])
    return np.dot(np.sin(t*2*np.pi*f+r.uniform(0,6.28,len(f))),[1,.6,.32,.22,.12,.058])
def light(t,at):
    dt=t-at
    return float(ramp(dt,-.035,0)*np.exp(-max(dt,0)*15)+.45*ramp(dt,.12,.16)*np.exp(-max(dt-.16,0)*13))
def discharge(t,start,fall):
    return float(ramp(t,start-.058,start)*np.exp(-max(0.,t-start)*fall))
def flash(t):
    if t<15.6:return light(t,12.25),light(t,14.4)
    # Return strokes propagate over the cloud banks. The inner liner receives this
    # light on exactly the same clock as the volume and the visor reflections.
    p=discharge
    a=.093*p(t,16.58,3.1)+.28*p(t,17.61,4)+1.18*p(t,17.79,6)+.58*p(t,18.08,2.7)+.23*p(t,18.58,2.1)+.13*p(t,20.30,2.2)
    b=.032*p(t,17.,2)+.14*p(t,18.15,1.65)+.42*p(t,18.58,3.3)+.024*p(t,19.27,1.6)+.074*p(t,20.30,2.0)
    b+=.048*p(t,26.22,3.1)+.91*p(t,26.58,5.1)+.45*p(t,26.85,2.5)+.121*p(t,27.39,2.5)
    return a,b
def lamp(t):
    if t<22.4:return 0.
    return float(knots([(22.40,0),(22.46,.49),(22.51,.11),(22.63,.14),(22.72,1),(23.02,.75),(24.65,.72),(25.63,.64),(26.75,.44),(28.26,.56),(28.32,.016),(28.41,.012),(28.46,.67),(28.88,.51),(28.94,.02),(29.08,.012),(29.12,.116),(29.145,.034),(29.19,.48),(29.55,.27),(29.60,.21),(29.625,0)],t))

def eye(t):
    # Logarithmic altitude changes to a near-linear plunge as the first anvils pass the eye.
    z=np.exp(spline([(0,np.log(622),-.16),(2,np.log(403)),(4,np.log(182)),(5.25,np.log(85)),(6.5,np.log(31)),(8,np.log(10)),(9.6,np.log(4.0)),(11.5,np.log(1.33)),(16,np.log(.25),-.4)],t))-2.*float(ramp(t,8.,11.5))-1.78*max(t-11.5,0.)*float(ramp(t,11.5,12.35))
    h=z+2
    y=-.445*h+1.02*(t-10)-.20*np.sin(1.85*t)*ramp(t,8,12)
    x=-.098*h+.35*(t-10)+.65*np.sin(t*1.28)*ramp(t,5,9)
    k=ramp(t,7,12)
    yaw=spline([(0,7,1),(2.65,12),(5.25,4),(7.7,-6),(9.6,7),(11.1,-4),(13.2,14),(14.5,7),(16,-10,-4)],t)
    pitch=spline([(0,70,2),(2.3,65),(4,62),(6,66),(8,60),(9.8,47),(11.2,57),(12.5,44),(14.5,62),(16,49,-9)],t)
    roll=spline([(0,-12,3),(2.4,-6),(4.8,11),(6.25,8),(8.35,-12),(10.3,2),(11.65,8),(12.7,-7),(13.9,-3),(15.1,14),(16,8,-9)],t)
    j=(.12+.45*k+.42*ramp(t,12,15))
    if t>=15.55:
        # Still falling while looking up along the shear, then the frame pitches
        # down into a second air mass. There is no vertical point of reference.
        k=float(ramp(t,15.55,16.27))
        yaw+=(spline([(15.55,-6,-9),(16.52,-12),(17.82,5),(19.64,23),(21.8,4),(22.43,-16),(24.33,-9),(25.85,-21),(27.19,4),(30,42,16)],t)-yaw)*k
        pitch+=(spline([(15.55,54,-10),(16.52,36),(17.82,12),(18.72,17),(20.64,56),(21.8,74),(22.3,54),(23.71,57),(25.85,43),(27.45,79),(30,92,8)],t)-pitch)*k
        roll+=(spline([(15.55,12,-11),(17.24,-12),(18.33,-7),(20.6,19),(21.81,29),(22.54,-13),(24.03,-20),(25.73,-11),(27.37,20),(30,63,14)],t)-roll)*k
        shock=np.exp(-max(0,t-21.89)*6.)*ramp(t,21.8,21.91)
        pitch-=shock*8.2
        roll-=shock*7
        j+=.4*ramp(t,19.3,21.8)-1.02*ramp(t,21.98,22.92)+.42*ramp(t,27,29.6)+shock*1.75
    return np.array([x,y,z]),yaw+ph(t,6)*j,pitch+ph(t,5)*j,roll+ph(t,7)*j
mv.eye=eye
def matrix(t):return mv.matrix(t)
def uniforms(t):
    m=matrix(t)
    return np.r_[m[:3,3],t,m[:3,0],np.tan(np.deg2rad(fov/2)),m[:3,1],flash(t)[0],-m[:3,2],flash(t)[1],sun,lamp(t)].astype('f4')
if __name__=='__main__':
    for i in range(31):print(i,uniforms(i)[:3],eye(i)[1:])
