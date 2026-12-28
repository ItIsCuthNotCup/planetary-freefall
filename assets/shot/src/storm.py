"""Bind the native volume renderer to the same 240 Hz camera evaluator used in Blender."""
import numpy as np, ctypes as C, os, sys, time
os.environ["OPENCV_IO_ENABLE_OPENEXR"]="1"
import cv2
from PIL import Image
from pathlib import Path
from flight import uniforms,fps
import glass
from functools import lru_cache
MAPS = (Path("assets/scope.jpg"), Path("assets/juno/PIA23606.tif"))


def check_inputs():
    missing = [str(path) for path in MAPS if not path.is_file()]
    if missing:
        raise SystemExit("Supply the two Jupiter maps or adapt the planet loader. Missing " + ", ".join(missing))
    for path in MAPS:
        with Image.open(path) as image:
            image.verify()


def ptr(v):return C.c_void_p(v.ctypes.data)
@lru_cache(maxsize=1)
def create():
    check_inputs()
    gpu=C.CDLL(str(Path("build/gpu.dylib").absolute()))
    if Path('build/noise.vol').stat().st_size != 160**3*4:
        raise ValueError('Rebuild the 160-cubed RGBA noise volume with python src/noise.py')
    vol=np.fromfile('build/noise.vol',dtype='u1')
    planet=np.array(Image.open(MAPS[0]).convert('RGBA'))
    spot=np.array(Image.open(MAPS[1]).convert('RGBA'))
    code=Path("src/storm.metal").read_bytes().replace(b'#include "depth.metal"',Path('src/depth.metal').read_bytes())
    assert gpu.start(code,ptr(planet),*planet.shape[1::-1],ptr(spot),*spot.shape[1::-1],ptr(vol),160)==1
    return gpu
def shoot(t,w=960,s=2,blur=.45):
    if w < 16 or w > 8192 or w % 16 or not 1 <= s <= 128:
        raise ValueError('Use a width of 16–8192 in multiples of 16 and 1–128 samples')
    gpu=create()
    times=t+((np.arange(s)+.5)/s-.5)*blur/fps
    u=np.array([uniforms(st) for st in times],'f4')
    out=np.zeros((w*9//16,w,4),'f4')
    assert gpu.shoot(ptr(u),s,w,len(out),ptr(out))==0
    from arc import light
    light(t,out)
    return np.ascontiguousarray(out[:,:,:3])
def tone(c):
    x=c*.94
    return (x*(2.51*x+.03))/(x*(2.43*x+.59)+.14)
def test(c):
    c=glass.veil(c,.05)*glass.edge(*c.shape[:2],.23)
    c=glass.grade(c,sat=1.045,con=1.065,cool=.66,warm=.17)
    return np.uint8(255*np.clip(tone(c),0,1)**(1/2.2))
def exr(path,c):
    dest=Path(path)
    tmp=dest.with_suffix('.tmp.exr')
    assert cv2.imwrite(str(tmp),c[:,:,::-1],[cv2.IMWRITE_EXR_TYPE,cv2.IMWRITE_EXR_TYPE_HALF,cv2.IMWRITE_EXR_COMPRESSION,cv2.IMWRITE_EXR_COMPRESSION_PIZ])
    tmp.replace(dest)
if __name__=="__main__":
    if sys.argv[1:] == ["--check-inputs"]:
        check_inputs()
        raise SystemExit(0)
    w,s=map(int,sys.argv[1:3])
    times=sys.argv[3:]
    if times[0]=='run':
        for f in range(int(times[1]),int(times[2])+1):
            p=f'build/bg/{f:04}.exr'
            if os.path.exists(p):continue
            t0=time.time(); t=(f-1)/fps
            c=shoot(t,w,s)
            exr(p,c)
            print(f,'%.3f'%(time.time()-t0),flush=True)
    else:
        for val in times:
            t=float(val);t0=time.time();c=shoot(t,w,s)
            im=test(c)
            print(val,round(time.time()-t0,3),im.mean((0,1)),flush=True)
            Image.fromarray(im).save('review/air'+val+'.jpg',quality=96)
