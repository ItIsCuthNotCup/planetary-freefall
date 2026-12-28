"""Lens, grade, dailies, 16 bit RGB intermediate, and both deliverables."""
import os
os.environ['OPENCV_IO_ENABLE_OPENEXR']='1'
from pathlib import Path
import cv2,sys,time,subprocess
from functools import lru_cache
import numpy as np
from flight import ramp,knots,flash
from frost import trails
import glass,response,optics
cv2.setNumThreads(2)
W,H=1920,1080
@lru_cache(maxsize=2)
def agx(look):
    return response.agx(look)
def read(name):
    a=cv2.imread(str(name),cv2.IMREAD_UNCHANGED)
    assert a is not None and a.shape[:2]==(H,W), name
    return a
def image(f,daily=False,look='AgX - Medium High Contrast'):
    if f>=712:return np.zeros((H,W,3),'f4')
    t=(f-1)/24
    bg=Path('build/bg/%04i.exr'%f)
    suit=Path('build/suit/%04i.exr'%f)
    if daily and not suit.exists():suit=Path('review/workprint/%04i.exr'%f)
    if daily and not bg.exists():
        from storm import shoot
        b=cv2.resize(shoot(t,960,3),(W,H))
    else:b=cv2.cvtColor(read(bg),cv2.COLOR_BGR2RGB)
    # Resolve sub-pixel volume sampling on the fastest, high-altitude storm pass.
    cone=.69*float(ramp(t,5.55,6.32)*(1.-ramp(t,7.83,8.94)))
    if cone>.17:b=cv2.GaussianBlur(b,(5,5),cone)
    if daily and not suit.exists():body=np.zeros((H,W,4),'f4')
    else:body=cv2.cvtColor(read(suit),cv2.COLOR_BGRA2RGBA)

    # One photographic response for both layers. In the helmet, focus falls
    # just behind the hands. A fraction of light diffuses into the silhouette.
    entry=float(ramp(t,5.2,10.0))
    a,bflash=flash(t)
    body=cv2.GaussianBlur(body,(5,5),.60+.125*entry)
    if t>=22.4:
        # The port light is the only surviving key. Adjust for near-black
        # material in the palm without lifting the atmosphere behind it.
        strength=ramp(t,22.4,23.47)*(1-ramp(t,25.95,26.52))
        body[:,:,:3]*=np.float32(1.+.65*strength)
    opacity=body[:,:,3]
    local=cv2.GaussianBlur(opacity,(17,17),2.54)
    scatter=np.maximum(opacity-local,0.)*(.17+.19*entry)
    atm=cv2.resize(cv2.GaussianBlur(cv2.resize(b,(240,135),interpolation=cv2.INTER_AREA),(9,9),2.1),(W,H))
    lightwrap=scatter+opacity*(.006+.032*entry+.032*(a+bflash))
    c=body[:,:,:3]*(1-.052*entry)+b*(1.-opacity[:,:,None])+atm*lightwrap[:,:,None]
    if t>7.65:
        snow=trails(t,W,H)
        c+=(snow*(1.-opacity))[:,:,None]*np.array([1,.88,.73] if a+bflash<.1 else [.55,.78,1.2],dtype='f4')
    c=optics.develop(c,t)
    c=glass.veil(c,.039+.024*entry)
    # Paler highlights in the stratosphere. Retain separation in the umbra.
    ev=knots([(0,.30),(2.9,.17),(5.4,.045),(7.9,-.265),(9.5,-.31),(10.9,.015),(12.6,.21),(13.9,.305),(14.6,.18),(15.4,.01),(16.25,.31),(17.64,.065),(18.82,.06),(21.57,.57),(22.4,.38),(23.46,.28),(25.4,.24),(26.57,.12),(27.92,.65),(29.56,1.03)],t)
    c=glass.grade(c,sat=1.176,con=1.129,piv=.18,cool=.93,warm=.25)
    c*=np.float32(2.**ev)
    if look=='curve':
        from storm import tone
        c=np.clip(tone(c*.78),0,1)**(1/2.2)
    else:
        agx(look).applyRGB(c)
    # A low level of luminance grain holds gradients together through encoding.
    rng=np.random.default_rng(f*173)
    grain=rng.standard_normal((H,W),dtype=np.float32)
    grain=cv2.GaussianBlur(grain,(3,3),.42)
    c+=grain[...,None]*.0032
    return np.clip(c,0,1)
def still(f,look='AgX - Medium High Contrast',small=False):
    t=time.time();im=image(f,True,look)
    if small:im=cv2.resize(im,(960,540),interpolation=cv2.INTER_AREA)
    tag={'curve':'c','AgX - Medium High Contrast':'m','AgX - High Contrast':'h'}[look]
    print('frame',f,'sec',round(time.time()-t,3),'luma',round(float(im.mean()),3),flush=True)
    cv2.imwrite('review/'+tag+'%04d.jpg'%f,np.uint8(im[:,:,::-1]*255+.5),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':
    for f in map(int,sys.argv[1:]):
        still(f,'AgX - Medium High Contrast',True)
        if 'ALL' in os.environ:
            still(f,'curve',True)
            still(f,'AgX - High Contrast',True)
