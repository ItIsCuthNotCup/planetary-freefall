"""Sample a local film at named times, including its last frame, at feed size."""
import argparse
import math
from pathlib import Path
import av
from PIL import Image, ImageDraw, ImageOps

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--at', default='0,.5,1,2,3,5,8,12,16,20')
    p.add_argument('--out', type=Path, default=Path('review.jpg'))
    args = p.parse_args()
    try:
        times = sorted(set(float(x) for x in args.at.split(',')))
    except ValueError:
        p.error('Supply comma-separated times in seconds')
    if not args.file.is_file() or args.out.exists():
        p.error('Choose a local input file and a new output path')
    if any(not math.isfinite(t) or t < 0 for t in times):
        p.error('Times must be finite, nonnegative seconds')
    frames = []
    with av.open(str(args.file)) as clip:
        stream = clip.streams.video[0]
        stream.thread_type = 'AUTO'
        print(stream.width, stream.height, stream.average_rate, 'fps, audio streams', len(clip.streams.audio))
        last, start, count = None, None, 0
        for frame in clip.decode(stream):
            if frame.time is None:
                continue
            if start is None:
                start = frame.time
            t = frame.time - start
            count += 1
            if times and t + 1e-6 >= times[0]:
                frames.append((t,frame.to_image()))
                while times and t + 1e-6 >= times[0]:
                    times.pop(0)
            last = frame
        if last is None:
            p.error('No timestamped frames')
        if not frames or t > frames[-1][0]:
            frames.append((t,last.to_image()))
        print(count, 'decoded frames. Last at', round(t,3), 'seconds. Unreached times', times)
    cols = min(len(frames),3)
    height = min(520,round(360*frames[0][1].height/frames[0][1].width))
    board = Image.new('RGB',(cols*368,math.ceil(len(frames)/cols)*(height+30)),'#222222')
    draw = ImageDraw.Draw(board)
    for i,(t,img) in enumerate(frames):
        tile = ImageOps.contain(img,(360,height))
        x,y = (i%cols)*368+4,(i//cols)*(height+30)+4
        board.paste(tile,(x+(360-tile.width)//2,y))
        draw.text((x,y+height+3),f'{t:.3f} s',fill='white')
    board.save(args.out,quality=95)
if __name__ == '__main__':
    main()
