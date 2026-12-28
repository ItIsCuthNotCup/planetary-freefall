"""Render the graded frames once to 16-bit RGB, then encode both outputs from the same original."""
from pathlib import Path
import os,sys,subprocess,time
import numpy as np
import cv2, imageio_ffmpeg
from finish import W,H,image
from flight import n,fps
from concurrent.futures import ThreadPoolExecutor
base=Path('build/final')
base.mkdir(parents=True,exist_ok=True)
check=Path('review/thumbs')
check.mkdir(exist_ok=True)
ff=imageio_ffmpeg.get_ffmpeg_exe()
def fname(f):return base/f'{f:04}.rgb'
def ready(f):return f>711 or all(Path(f'build/{d}/{f:04}.exr').exists() for d in ['suit','bg'])
def paint(f):
    src=image(f)
    assert np.isfinite(src).all()
    dst=fname(f)
    data=(src*65535.+.5).astype('<u2')
    tmp=dst.with_suffix('.part')
    data.tofile(tmp)
    tmp.replace(dst)
    small=cv2.resize(src,(480,270),interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(check/f'{f:04}.png'),np.uint8(small[:,:,::-1]*255+.5))
    if f in (1,55,88,104,170,231,276,295,347,428,447,557,595,639,650):
        cv2.imwrite(f'review/frame-{f:04}.jpg',np.uint8(src[:,:,::-1]*255+.5),[cv2.IMWRITE_JPEG_QUALITY,98])
def run(wait):
    done={i for i in range(1,n+1) if fname(i).is_file() and fname(i).stat().st_size==W*H*6}
    while len(done)<n:
        batch=[i for i in range(1,n+1) if i not in done and ready(i)]
        if not batch:
            if not wait:break
            time.sleep(3)
            continue
        for f in batch:
            start=time.monotonic()
            paint(f);done.add(f)
            print('FINISH',len(done),f,round(time.monotonic()-start,3),flush=True)
    return len(done)==n
def encode():
    meta=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-metadata','title=JOVIAN  /  DEEP  |  A fall into Jupiter','-metadata','comment=Jupiter imagery adapted from NASA/JPL-Caltech/SwRI/MSSS, image processing by Kevin M. Gill (CC BY), and Solar System Scope (CC BY 4.0).','-movflags','+faststart+write_colr']
    rgb=['-f','rawvideo','-pixel_format','rgb48le','-framerate',str(fps),'-video_size',f'{W}x{H}','-i','pipe:0','-i','assets/cabin.wav']
    scale='scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int'
    cut1=['-map','0:v:0','-map','1:a:0','-vf',scale+',format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','libx264','-crf','13','-preset','slow','-profile:v','high','-threads:v','5','-c:a','aac','-b:a','320k','-ar','48000',*meta,'build/JOVIAN - DEEP.mp4']
    cut2=['-map','0:v:0','-map','1:a:0','-vf',scale+',format=yuv422p10le,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','prores_ks','-profile:v','3','-vendor','apl0','-threads:v','5','-c:a','pcm_s24le',*meta,'build/JOVIAN - DEEP.mov']
    args=[ff,'-hide_banner','-y','-filter_threads','3',*rgb,*cut1,*cut2]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for i in range(1,n+1):
            content=fname(i).read_bytes()
            assert len(content)==W*H*6
            proc.stdin.write(content)
        proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError('Encoding failed')
    for f in (cut1[-1],cut2[-1]):Path(f).replace(Path(f).name)
if __name__=='__main__':
    if 'encode' in sys.argv:encode()
    elif run('wait' in sys.argv) and 'export' in sys.argv:encode()
