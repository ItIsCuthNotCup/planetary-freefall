# Production notes for the bundled shot

The starter contains the JOVIAN / DEEP source code. It excludes finished frames, audio, world maps, binaries and Python environments. A fresh shot needs a planet-specific renderer or source maps. For the default loader, place the Jupiter global map at `assets/scope.jpg` and the Great Red Spot mosaic at `assets/juno/PIA23606.tif` before running the build. For a Jupiter rebuild the sources are the [Solar System Scope CC BY 4.0 texture](https://www.solarsystemscope.com/textures/) and [NASA/JPL-Caltech/SwRI/MSSS, Kevin M. Gill CC BY](https://science.nasa.gov/photojournal/the-great-red-spot/). Retain the MIT license for [Zach Miller’s examples](https://github.com/millZach/agent-demos/tree/bde38da0702024ce5754df6b952f93ef31b79ea7) in refs. The camera curves, grade, audio metering and review utilities use these examples.

## Environment and dependencies

Use the shot folder as working directory. The bundled renderer uses an Apple silicon Mac, Metal, Xcode Command Line Tools and Python 3.11 with requirements.txt. Blender 4.5 runs through bpy. Keep bpy and PyOpenColorIO in separate processes as in build.sh to avoid loading incompatible library versions. The ffmpeg executable comes from imageio_ffmpeg. On a different GPU port the native integrator and lens pass or recreate those layers in Blender. Preserve the linear foreground and camera interface. Check disk capacity. At 1080p the 16-bit scratch pass alone takes about 9 GB.

From your new shot directory, create an isolated Python environment and install the pinned dependencies.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

You can check the Blender rig without maps or a render by running `DEVICE=CPU python src/shot.py` with no frame arguments. For a full build, supply both maps or replace the loader and shader, then run `sh src/build.sh`. The build regenerates the mix, scene and exports. Use a fresh shot directory for each version.

## Change together

- src/flight.py controls eye, orientation, roll, flashes, lamp, fps and length. Frame f samples (f−1)/fps seconds. The 20-float camera block in uniforms must agree with gpu.mm and storm.metal. Keep the horizontal field of view, direction conventions and exposure times consistent. The rig uses camera-local coordinates. src/shot.py removes common translation for tight Cycles bounds and restores the world path when saving the project.
- Adapt src/storm.py, storm.metal and depth.metal for a world-specific orbital projection, layered density, light attenuation and wind. Update both the ray-march bounds and the precomputed shadow volume. Use the same radius in project.py. The starter uses the fourth channel as throughput to a branching discharge in arc.py. Use only phenomena appropriate to the destination, and label conjecture.
- Edit src/suit.py, shot.py, optics.py, visor.metal, frost.py, finish.py and sound.py against one timing plan. Align source directions on hands and clouds. The visor sees scene-linear inputs. Keep film grain and AgX at the end. Avoid prolonged clipping of highlights or early crushed black. Watch for glare sliding across a planet as though a star passed in front of it.
- Update marker times, embedded code, relative media and title in project.py and shot.py. Match paths and timing in build.sh, master.py, verify_scene.py, audit.py, qa.sh and stills.py. Check metadata and end cards for leftover credits or names. Inspect all fixed frame numbers when changing duration. For the example, frames 1–711 carry picture. Frames 712–720 and the corresponding 18,000 stereo sample frames are silent black.

## Iterate

Read src/build.sh as the reference command sequence. Compile with `sh src/compile.sh` and build periodic noise with `python src/noise.py`. Test plates with `python src/storm.py 768 2 0 3 7 11 18 25`. Render selected full-size suit frames with `TOGETHER=1 SAMPLES=12 python src/shot.py 1 73 169`. Review combined frames with `python src/finish.py 1 73 169`. Empty hand frames in previews can mean a missing suit EXR. Avoid caching reduced-size tests in the production directories.

Render separate half-float OpenEXR sequences into build/bg and build/suit. Run one sustained GPU-heavy pass at a time on shared memory. The range commands skip existing files. Invalidate any changed layers and corresponding build/final intermediates after revising the shot. Keep the old cut intact. Use the current run's process and logs to track progress.

Generate the 48 kHz stereo mix. Save the scene, reopen it and test a composite with verify_scene.py. Use refs/curves.py to check interpolation. Export from the same RGB frames to H.264 MP4 and ProRes 422 HQ MOV using master.py. Run qa.sh on both, check the actual decoded frame and sample durations, colour flags, late fades and continuity. AAC packet padding can extend beyond the presentation interval. Review thumbnail and motion outliers. Fix the image or sound if the checks reveal a real issue. Keep assets/cabin.wav and the camera-matched build/bg plates alongside the blend file. The final visor and colour pass is external to Blender.
