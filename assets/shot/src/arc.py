"""Project a branching stepped leader and its return strokes inside the water cells.
The fourth channel of the Metal pass supplies integrated line-of-sight transmittance.
"""
from functools import lru_cache
import numpy as np
import cv2
from flight import matrix,flash,ramp,fov
@lru_cache(maxsize=3)
def leader(idx):
    rng=np.random.default_rng(126+17*idx)
    result=[]
    def fork(begin,end,energy,count,order):
        v=end-begin
        vlen=np.linalg.norm(v)
        xyz=np.array([begin,end])
        for i in range(count):
            width=vlen*.132*(.551**i)
            offsets=rng.normal(0,width,(2**i,3))
            midpoint=.5*(xyz[:-1]+xyz[1:])+offsets
            tmp=np.empty((2*len(xyz)-1,3))
            tmp[::2]=xyz;tmp[1::2]=midpoint
            xyz=tmp
        result.append((xyz,energy,order))
        if order<3:
            for _ in range([14,5,2][order]):
                j=rng.integers(2,len(xyz)-2)
                ray=.42*v/vlen+.34*(xyz[j]-xyz[j-2])*len(xyz)/vlen+rng.normal(0,.88,3)
                end=xyz[j]+ray/np.linalg.norm(ray)*vlen*rng.uniform(.06,.42)*(.93-.4*j/len(xyz))
                fork(xyz[j],end,energy*rng.uniform(.063,.29),max(count-2,3),order+1)
    if idx==0:fork(np.array([.21,19.35,-9.75]),np.array([4.9,20.,-19.44]),1.,9,0)
    if idx==1:fork(np.array([8.77,18.63,-11.1]),np.array([5.2,20.5,-19.73]),.46,9,0)
    if idx==2:fork(np.array([.55,38.8,-37.85]),np.array([16.,31.,-37.98]),.81,10,0)
    return result
def light(t,out):
    h,w=out.shape[:2]
    first=t<22
    if first:k=(0 if t<18.46 else 1)
    else:k=2
    a,b=flash(t)
    energy=(a if k==0 else b)
    if energy<.002 or t<17.51 or (k==1 and t>19.07) or (k==2 and t>27.87):return
    energy*=max(.0,float(ramp(t,17.53,17.68)))
    if k==0: energy*=1.-float(ramp(t,18.17,18.37))
    if k==1: energy*=float(ramp(t,18.50,18.59)*(1.-ramp(t,18.69,18.99)))
    if k==2: energy*=float(ramp(t,26.43,26.59)*(1.-ramp(t,27.,27.32)))
    if energy<.002:return
    m=matrix(t)
    s=w*.5/np.tan(np.deg2rad(fov*.5))
    plate=np.zeros((h,w),'f4')
    for arr,e,order in leader(k):
        if e<.0025:continue
        p=(arr-m[:3,3])@m[:3,:3]
        xy=p[:,:2]*np.array([s,-s])/np.maximum(.1,-p[:,2:3])+[w*.5,h*.5]
        pts=np.clip(np.rint(xy*16),-1000000,1000000).astype(np.int32)
        cv2.polylines(plate,[pts],False,e,max(1,round((w/1600)*e)),cv2.LINE_8,4)
    plate*=out[:,:,3]
    plate=cv2.GaussianBlur(plate,(0,0),max(.56,w/1820))
    glow=cv2.GaussianBlur(plate,(0,0),.003*w)
    small=cv2.GaussianBlur(cv2.resize(plate,(w//6,h//6),interpolation=cv2.INTER_AREA),(0,0),.016*w/6)
    corona=cv2.resize(small,(w,h))
    core=plate*37.+glow*21.+corona*46.
    color=np.array([.61,.79,1.48] if first else [1.75,.91,.97],dtype='f4')
    out[:,:,:3]+=core[...,None]*float(energy)*color
