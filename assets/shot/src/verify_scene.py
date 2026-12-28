"""Verify project-relative media and a Cycles render through the native Blender composite."""
from pathlib import Path
import bpy
P=Path.cwd()
bpy.ops.wm.open_mainfile(filepath=str(P/'JOVIAN - DEEP.blend'))
sc=bpy.context.scene
print('Project',sc.name, sc.render.fps,sc.frame_end,sc.camera)
for img in bpy.data.images:
    if img.source=='SEQUENCE':
        print('Attachment',img.filepath)
        assert Path(bpy.path.abspath(img.filepath)).is_file()
for snd in bpy.data.sounds:
    print('Sound',snd.filepath);assert Path(bpy.path.abspath(snd.filepath)).is_file()
assert sc.frame_end==720 and sc.render.fps==24
assert sc.camera and sc.render.engine=='CYCLES'
for f in (1,375,376,428,595,639,711):
    assert (P/f'build/bg/{f:04}.exr').is_file()
sc.frame_set(639)
sc.render.resolution_percentage=100
sc.cycles.device='CPU'
sc.cycles.samples=1
sc.render.threads_mode='FIXED'
sc.render.threads=3
sc.render.use_motion_blur=False
sc.render.image_settings.file_format='JPEG'
sc.render.image_settings.quality=96
sc.render.filepath=str(P/'review/native.jpg')
sc.render.use_sequencer=False
bpy.ops.render.render(write_still=True)
