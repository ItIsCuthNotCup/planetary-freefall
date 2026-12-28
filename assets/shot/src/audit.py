"""Decode the DEEP deliverables, check presentation timing, and record motion QA.

Frame numbers in the JSON and text reports start at one. A motion measurement
belongs to the second frame of each adjacent pair. Run from Deep via src/qa.sh.
"""
import json
import sys
from pathlib import Path

import av
import numpy as np

FPS, RATE = 24, 48000
FRAMES, LIVE = 720, 711
FILES = ('JOVIAN - DEEP.mp4', 'JOVIAN - DEEP.mov')
FORMATS = {
    '.mp4': ('h264', 'yuv420p', 'aac'),
    '.mov': ('prores', 'yuv422p10le', 'pcm_s24le'),
}
CUES = (12.25, 14.40, 17.79, 26.58)
REVIEW = Path('review')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sound(path, report):
    expected = FRAMES * RATE // FPS
    chunks = []
    decoded = 0
    with av.open(str(path)) as c:
        stream = c.streams.audio[0]
        require(stream.rate == RATE and stream.channels == 2 and
                stream.layout.name == 'stereo', 'Expected 48 kHz stereo')
        require(stream.duration is not None and
                abs(stream.duration * stream.time_base * RATE - expected) <= 1,
                'Audio presentation length does not match picture')
        conv = av.AudioResampler(format='fltp', layout='stereo', rate=RATE)
        for frame in c.decode(stream):
            require(frame.pts is not None and
                    abs(frame.pts * frame.time_base * RATE - decoded) <= 1,
                    f'Audio timestamp gap at sample {decoded}')
            decoded += frame.samples
            chunks.extend(f.to_ndarray() for f in conv.resample(frame))
        chunks.extend(f.to_ndarray() for f in conv.resample(None))
    samples = np.concatenate(chunks, axis=1)
    # AAC-LC packets contain 1,024 samples. A decoder can expose the silent
    # remainder of the last packet even when the MP4 edit ends at 30.000 s.
    extra = samples.shape[1] - expected
    allowance = (-expected) % 1024 if report['audio'] == 'aac' else 0
    require(0 <= extra <= allowance and samples.shape == (2, decoded),
            f'Decoded {decoded} samples. Expected {expected} plus up to {allowance} padding')
    require(np.isfinite(samples).all(), 'Non-finite audio sample')
    samples = samples[:, :expected]
    peak = float(np.max(np.abs(samples)))
    require(.15 < peak <= 1., f'Unexpected peak level {peak}')
    require(np.min(np.mean(samples ** 2, axis=1)) > 1e-6, 'Silent audio channel')
    cut = LIVE * RATE // FPS
    tail = np.abs(samples[:, cut:])
    require(np.max(tail[:, -RATE // 50:]) < .001, 'Audio has not settled at the end')
    audible = np.flatnonzero(tail.max(axis=0) > .001)
    report.update(samples=expected, decoded_samples=decoded, padding_samples=extra,
                  tail_ms=round((int(audible[-1]) + 1) * 1000 / RATE, 2) if audible.size else 0,
                  peak_db=round(float(20 * np.log10(peak)), 3),
                  rms_db=round(float(10 * np.log10(np.mean(samples ** 2))), 3))
    return samples


def picture(path, report):
    with av.open(str(path)) as c:
        require(len(c.streams.video) == len(c.streams.audio) == 1, 'Expected one picture and one audio stream')
        v, a = c.streams.video[0], c.streams.audio[0]
        ctx = v.codec_context
        fmt = (ctx.name, ctx.pix_fmt, a.codec_context.name)
        require(fmt == FORMATS[path.suffix.lower()], f'Unexpected format {fmt}')
        if ctx.name == 'prores':
            require(ctx.profile == 'HQ', f'Unexpected ProRes profile {ctx.profile}')
        tags = [ctx.color_primaries, ctx.color_trc, ctx.colorspace]
        require(tags == [1, 1, 1] and ctx.color_range == 1, 'Expected limited-range BT.709')
        require((v.width, v.height) == (1920, 1080) and v.average_rate == FPS,
                'Expected 1920 by 1080 at 24 fps')
        require(v.duration is not None and v.duration * v.time_base * FPS == FRAMES,
                'Incorrect picture duration')
        report.update(video=ctx.name, profile=ctx.profile, pix_fmt=ctx.pix_fmt,
                      fps=str(v.average_rate), size=[v.width, v.height], tags=tags,
                      audio=fmt[2], rate=a.rate, channels=a.channels)
        v.thread_count = 2
        previous, stats = None, []
        for n, f in enumerate(c.decode(v), 1):
            require(f.pts is not None and f.pts * f.time_base * FPS == n - 1,
                    f'Picture timestamp error at frame {n}')
            im = f.reformat(width=320, height=180, format='gray').to_ndarray().astype('f4')
            delta = np.abs(im - previous) if previous is not None else np.zeros_like(im)
            avg = im.mean()
            if n <= LIVE:
                require(im.max() > 2, f'Black picture before cutoff at frame {n}')
                require(n == 1 or delta.mean() > 0, f'Repeated picture at frame {n}')
            else:
                require(avg < 1 and im.max() <= 2, f'Unexpected picture after cutoff at frame {n}')
            stats.append((n, avg, im.std(), delta.mean(), delta[:90].mean(),
                          delta[90:, :110].mean(), delta[90:, -110:].mean()))
            previous = im
    require(len(stats) == FRAMES, f'Expected {FRAMES} frames. Got {len(stats)}')
    data = np.asarray(stats)
    level, diff = data[:LIVE, 1], data[:LIVE, 3]
    flashes = []
    for t in CUES:
        center = round(t * FPS)
        p = center - 2 + int(np.argmax(level[center - 2:center + 3]))
        rise = level[p] - np.median(level[center - 6:center - 2])
        require(abs(p - center) <= 1 and rise > 3, f'Check lightning near {t} seconds')
        flashes.append({'at_s': t, 'peak_frame': p + 1, 'rise': round(float(rise), 2)})
    # A large move is a review cue, not a failed render. Keep local motion
    # changes separate from the largest absolute changes, mostly lightning.
    relative = [(max(float(diff[i]), .001) /
                 max(float(np.median(diff[i-4:i+5])), .001), i + 1)
                for i in range(5, LIVE - 4)
                if all(abs(i / FPS - t) > .45 for t in CUES)]
    unusual = sorted(relative, key=lambda q: abs(np.log(q[0])), reverse=True)[:8]
    report.update(count=len(data), black=FRAMES - LIVE, blackout_s=LIVE / FPS,
                  min_light=float(level.min()), max_light=float(level.max()),
                  flashes=flashes, smallest_live_change=float(diff[1:].min()),
                  largest_changes=[(int(k + 1), round(float(diff[k]), 3))
                                   for k in np.argsort(diff)[-10:][::-1]],
                  motion_review=[(n, round(r, 3)) for r, n in unusual])
    filename = 'encoded_motion.txt' if path.suffix.lower() == '.mp4' else 'master_motion.txt'
    np.savetxt(REVIEW / filename, data, fmt='%.5f',
               header='frame mean_luma stdev mean_absolute_change upper_half lower_left lower_right')
    return level


def main(paths):
    REVIEW.mkdir(parents=True, exist_ok=True)
    results = {}
    reference = None
    for name in paths:
        path, info = Path(name), {}
        print(f'Checking {path}', flush=True)
        levels = picture(path, info)
        samples = sound(path, info)
        if reference is None:
            reference = (levels, samples)
        else:
            # Compare on the same decoded timeline to catch stale or slipped exports.
            error = float(np.max(np.abs(levels - reference[0])))
            corr = float(np.corrcoef(samples.ravel(), reference[1].ravel())[0, 1])
            require(error < 2 and corr > .97, f'Edit mismatch. Luma delta {error}, audio correlation {corr}')
            info.update(max_luma_delta=round(error, 3), audio_correlation=round(corr, 6))
        results[str(path)] = info
        print(f'Passed {path} ({FRAMES} frames, {info["samples"]} samples per channel, '
              f'{info["padding_samples"]} padding)', flush=True)
    (REVIEW / 'encoded.json').write_text(json.dumps(results, indent=2) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:] or FILES)
