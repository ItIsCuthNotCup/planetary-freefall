"""A two-surface pressure window. Generate the same fixed coating at each run."""
import math, ctypes as C
import numpy as np, cv2
from pathlib import Path
from functools import lru_cache
from flight import matrix,eye,flash,lamp,sun,knots,ramp,ph
def ptr(v):return C.c_void_p(v.ctypes.data)
def texture(h,w):
    rng=np.random.default_rng(2636)
    def cloud(n):
        a=rng.standard_normal((int(n*9/16),n),dtype='f4')
        return cv2.resize(a,(w,h),interpolation=cv2.INTER_CUBIC)
    dust=np.zeros((h,w),'f4')
    for _ in range(3700):
        x,y=rng.uniform(0,w),rng.uniform(0,h)
        r=round(min(12,rng.exponential(1.1)+.32))
        strength=min(2.,rng.exponential(.46))/(1+.055*r*r)
        cv2.circle(dust,(int(x),int(y)),r,strength,-1 if r<5 else 1)
    for _ in range(96):
        x,y=rng.uniform(0,w),rng.uniform(0,h)
        dist=rng.exponential(17)
        phi=rng.normal(-1.1,.63)
        cv2.line(dust,(round(x),round(y)),(round(x+math.cos(phi)*dist),round(y+math.sin(phi)*dist)),rng.uniform(.05,.34),1)
    dust=cv2.GaussianBlur(dust,(0,0),1.15)+.45*cv2.GaussianBlur(dust,(0,0),3.9)
    grime=(cloud(19)+.79*cloud(38)+.52*cloud(83)+.44*cloud(183)+.25*cloud(412)+.11*cloud(960))*.096+.47
    # A small fracture at the right-hand retainer. Branches interrupt the
    # transmitted image and pick up glints from reflections and the lamp.
    crack=np.zeros_like(dust)
    def branch(row,energy,depth):
        for a,b in zip(row,row[1:]):
            x,y=a;dx,dy=b[0]-x,b[1]-y
            times=max(3,int(np.hypot(dx,dy)*.26))
            last=a
            for j in range(1,times+1):
                at=j/times
                val=rng.uniform(.44,.99)*energy
                cur=b if j==times else (round(x+at*dx+rng.normal(0,.86)),round(y+at*dy+rng.normal(0,.84)))
                cv2.line(crack,last,cur,val,1)
                if depth>0 and rng.random()<.079:
                    q=math.atan2(dy,dx)+rng.choice([-1,1])*rng.uniform(.43,1.27)
                    l=rng.exponential(20)
                    branch([cur,(round(cur[0]+math.cos(q)*l),round(cur[1]+math.sin(q)*l))],energy*.55,depth-1)
                last=cur
    branch([(1914,411),(1853,442),(1824,420),(1768,427),(1705,403),(1667,426),(1616,417),(1597,401),(1542,399)],.91,2)
    branch([(1824,420),(1821,362),(1800,337),(1812,315),(1797,263),(1779,250),(1774,196)],.8,1)
    branch([(1800,337),(1771,330),(1709,282),(1681,281)],.48,1)
    branch([(1768,427),(1778,449),(1767,493),(1728,550),(1733,576)],.6,1)
    branch([(1705,403),(1687,377),(1638,347),(1627,317)],.61,1)
    branch([(1853,442),(1824,501),(1836,602),(1795,668),(1782,732),(1752,753)],.83,2)
    thin=cv2.GaussianBlur(crack,(0,0),.93)*2.3
    blur=cv2.GaussianBlur(crack,(0,0),4.94)*4.2
    return np.uint8(np.clip(np.dstack([dust,grime,thin,blur]),0.,1.)*255+.5)
@lru_cache(maxsize=1)
def start(h,w):
    gpu=C.CDLL(str(Path('build/visor.dylib').absolute()))
    data=texture(h,w)
    assert gpu.load_lens(Path('src/visor.metal').read_bytes(),ptr(data),w,h)==0
    return gpu
def develop(rgb,t):
    h,w=rgb.shape[:2]
    gpu=start(h,w)
    a,b=flash(t);led=lamp(t)
    d=sun@matrix(t)[:3,:3]
    g=eye(t)[1:]
    shock=float(ramp(t,21.8,21.9)*np.exp(-max(t-21.9,0)*5.2))
    offset=[.00070*g[0]+.0032*ph(t,21)-.022*shock,.00047*(g[1]-56)+.0022*ph(t,19)+shock*.025]
    direct=float(knots([(0,.30),(.8,.68),(1.95,1.),(2.93,.52),(4,.14),(4.71,.043),(5.77,.36),(6.55,.42),(7.42,.081),(8.55,.15),(9.34,.026),(10.24,0)],t))
    day=float(knots([(0,.84),(3,.89),(5.8,1),(8.6,.68),(10.44,.25),(12.2,.109),(14.66,.03),(17,.014),(21.93,.004)],t))
    fog=sum((float(ramp(t,v-.17,v+.3))*math.exp(-max(0,t-v-.37)*1.73)) for v in [1.62,5.23,7.94,10.1,12.75,14.87,16.93,19.14,20.61,22.87,25.25,27.68,29.18])
    params=np.array([t,direct,day,led,*d,0,*offset,g[2],fog,a,b,ramp(t,21.85,21.96),shock],'f4')
    src=cv2.cvtColor(rgb,cv2.COLOR_RGB2RGBA)
    dst=np.empty_like(rgb)
    assert gpu.develop(ptr(src),ptr(params),ptr(dst))==0
    return dst
