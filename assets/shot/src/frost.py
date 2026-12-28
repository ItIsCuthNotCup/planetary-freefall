"""Near-field ice crystals. Project fixed, drifting 3D points through both shutter endpoints.
Uses the clipped shutter segments approach of millZach, Down the Rabbit Hole,
film/comp.py (see ../refs/LICENSE). The storm has far greater optical depth than
the shaft in that example. Only crystals close enough to pass the window are seen.
"""
from flight import lamp,matrix,light,ramp,fov,flash
import cv2, math
import numpy as np
from functools import lru_cache
@lru_cache(maxsize=1)
def ice():
    r=np.random.default_rng(93614)
    n=9800
    p=r.uniform((-.5,-.5,-.5),(.5,.5,.5),(n,3))
    drift=r.normal((.07,-.16,.06),(.035,.034,.041),(n,3))
    area=np.clip(r.gamma(1.45,1,n)*.71,.1,6.5)
    return p,drift,area
def trails(t,w,h):
    p,drift,area=ice()
    cam=matrix(t)
    q=cam[:3,3]
    x=((p+(drift*(t-10)-q)/5.1+.5)%1-.5)*5.1
    L=w*.5/math.tan(math.radians(fov/2))
    def projection(dt):
        M=matrix(t+dt)
        a=(x+q-M[:3,3]+drift*dt) @ M[:3,:3]
        d=-a[:,2]
        pt=a[:,:2]/np.maximum(d[:,None],.03)*np.array([L,-L])+[w/2,h/2]
        return pt,d
    start,ds=projection(-.009)
    end,de=projection(.009)
    d=.5*(ds+de)
    xy=(start+end)*.5
    dx=end-start
    speed=np.linalg.norm(dx,axis=1)
    ix=np.nonzero((d>.26)&(d<2.33)&(speed<187)&(speed>.7)&(abs(xy[:,0]-w/2)<w*.54)&(abs(xy[:,1]-h/2)<h*.57))[0]
    res=np.zeros((h,w),'f4')
    # Optical falloff over distance and over streak length.
    energy=(.46*area/(d*d+.035))*np.maximum(0,1-(d/2.35)**2)
    a,b=flash(t)
    light=.75-.61*ramp(t,9.2,13.32)+1.56*(a+b)
    beam=lamp(t)
    if t>=15.61:
        light=(.14+.88*(a+b))*(1.-.53*ramp(t,24,28))+beam*1.03
        energy*=(1.+.85*ramp(t,15.8,19.4))*(1.-.86*ramp(t,24.5,29.34))
        k=(xy[:,0]/w-.5)**2+((xy[:,1]-h*.47)/w)**2
        energy*=1.+beam*(np.exp(-k*8)*1.52-.60)
    for i in ix:
        alpha=energy[i]/max(3.9,speed[i])
        if alpha<.004:continue
        cv2.line(res,tuple(np.rint(start[i]*16).astype('i4')),tuple(np.rint(end[i]*16).astype('i4')),min(.16,alpha)*1.7,1,cv2.LINE_8,4)
    return cv2.GaussianBlur(res,(5,5),.71)*float(light*ramp(t,7.65,9.72)) if t>7.65 else res*0.
