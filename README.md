# Planetary Freefall

A Codex skill and Blender starter for first-person atmospheric descent films. Follow an astronaut from orbit into the weather in one unbroken shot. Hands, breathing, the narrowing cone of a helmet lamp and the absence of a horizon tell the story.

The reference setup is **JOVIAN / DEEP**, a 30-second fall into Jupiter at 1920 × 1080, 24 fps. The included source covers the shot from camera splines through the final audio and picture checks.

## Use the skill

Clone into a fresh skill folder. The creative guidance is portable. The bundled render code targets Apple silicon with Metal.

```sh
git clone https://github.com/ItIsCuthNotCup/planetary-freefall.git "${CODEX_HOME:-$HOME/.codex}/skills/planetary-freefall"
```

Open a new Codex session and try a brief like this one.

> Use $planetary-freefall to make a 30-second fall into Neptune. Research its cloud layers and winds, then let a sudden crosswind drive a hand across the visor. Keep the camera inside the helmet and give the last moments room to breathe.

[SKILL.md](SKILL.md) describes the style. [Production notes](references/pipeline.md) cover the render pipeline, asset sources and how to adapt the starter.

## Run the Jupiter example

The staging script only copies source code into a new directory. It refuses to overwrite existing work. From the repository root, create a shot and a Python 3.11 virtual environment.

```sh
python3 scripts/new_shot.py ../jupiter-film
cd ../jupiter-film
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Supply these two files under the **new shot directory**. The renderer reads them locally. Review their attribution terms before distributing a render.

| File | Source |
| --- | --- |
| `assets/scope.jpg` | [Solar System Scope Jupiter colour map](https://www.solarsystemscope.com/textures/) · CC BY 4.0 |
| `assets/juno/PIA23606.tif` | [The Great Red Spot, original TIFF](https://science.nasa.gov/photojournal/the-great-red-spot/) · NASA/JPL-Caltech/SwRI/MSSS, image processing by Kevin M. Gill · CC BY |

Install Xcode Command Line Tools for the native code. Check the inputs and start the render from the shot directory.

```sh
python src/storm.py --check-inputs
sh src/build.sh
```

The build compiles native code, uses the Blender Python module and can run for a long time. Allow at least 20 GB of working space. Run in a workspace you control. Existing cached frames are reused and existing output movies are replaced. Keep the plate sequence and sound beside the Blender project when moving it.

## What the code does

- **Blender Cycles** animates independent wrists, palms and fingers and renders the pressure suit in scene-linear OpenEXR.
- **Metal** traces rays through a lit, spherical planet and volumetric cloud layers. The visor pass adds reflections, contamination and stress damage.
- **Sound** synthesizes stereo breathing, fabric, wind, pressure and equipment effects at 48 kHz.
- **Finishing** uses the AgX display transform, encodes a viewing MP4 and a 10-bit ProRes 422 HQ master, then decodes both to check timing and image continuity.

The orbital travel time is compressed. Storm interiors and suit failure are artistic interpretations. The reference includes bright lightning and a sudden change in sound level.

## License and attribution

The skill and original code are available under the [MIT License](LICENSE). The starter adapts camera, colour, sound and review code from [Zach Miller’s agent-demos](https://github.com/millZach/agent-demos/tree/bde38da0702024ce5754df6b952f93ef31b79ea7), including *Slow Light* and *Down the Rabbit Hole*. Retain [the upstream MIT notice](assets/shot/refs/LICENSE). Third-party software and separately downloaded imagery keep their own licenses. Rendered films, private project files and planet maps are excluded from this repository.
