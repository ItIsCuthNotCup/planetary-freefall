"""Native editable Blender scene. Preserve the Juno and volumetric render as a linear, camera-matched sequence."""
import math
from pathlib import Path
import bpy
def setup(sc,cam):
    p=Path.cwd()
    img=bpy.data.images.load(str(p/'build/bg/0001.exr'))
    img.source='SEQUENCE'
    img.name='Jupiter    /    atmosphere · linear'
    cam.data.show_background_images=True
    layer=cam.data.background_images.new()
    layer.image=img
    layer.alpha=1
    layer.image_user.frame_duration=711
    layer.image_user.frame_start=1
    layer.image_user.use_auto_refresh=True
    layer.display_depth='BACK'
    sc.use_nodes=True
    tree=sc.node_tree
    tree.nodes.clear()
    def add(name,label,x,y):
        node=tree.nodes.new('CompositorNode'+name)
        node.location=(x,y)
        node.label=label
        node.width=215
        return node
    fg=add('RLayers','Cycles  /  suit',-650,-120)
    bg=add('Image','Atmosphere  /  EXR',-650,190)
    bg.image=img
    bg.frame_duration=711
    bg.frame_start=1
    bg.use_auto_refresh=True
    mix=add('AlphaOver','Linear composite',-355,100)
    tree.links.new(bg.outputs[0],mix.inputs[1])
    tree.links.new(fg.outputs[0],mix.inputs[2])
    out=add('Composite','Shot  /  before visor finish',300,95)
    fade=add('MixRGB','Exposure cut',-65,100)
    fade.blend_type='MIX'
    fade.inputs[2].default_value=(0,0,0,1)
    for f,x in [(1,0.),(711,0.),(712,1.),(720,1.)]:
        fade.inputs[0].default_value=x
        fade.inputs[0].keyframe_insert(data_path='default_value',frame=f)
    tree.links.new(mix.outputs[0],fade.inputs[1])
    tree.links.new(fade.outputs[0],out.inputs[0])
    sc.render.filepath='//build/composite/'
    sc.render.use_compositing=True
    sc.render.use_sequencer=False
    editor=sc.sequence_editor_create()
    snd=editor.strips.new_sound('Helmet  /  48 kHz',str(p/'assets/cabin.wav'),1,1)
    sc.render.use_sequencer=False
    # Full 3D blocking model for orbit and dive path inspection. The
    # atmosphere plate computes intersections with this same sphere.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=192,ring_count=96,radius=710,location=(0,0,-710))
    planet=bpy.context.active_object
    planet.name='Jupiter    /    1 bar reference    •    layout only'
    planet.hide_render=True
    planet.hide_set(True)
    planet.display_type='WIRE'
    planet.select_set(False)
    cam.select_set(True)
    bpy.context.view_layer.objects.active=cam
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.clip_start=.01;space.clip_end=4800
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=14
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
            space.shading.show_cavity=True
            space.shading.cavity_type='WORLD'
            space.shading.show_specular_highlight=True
    cam.data.passepartout_alpha=1.
    for file in ['shot.py','suit.py','flight.py','storm.metal','depth.metal','arc.py','visor.metal','optics.py','finish.py']:
        text=bpy.data.texts.new(file);text.write((p/'src'/file).read_text())
    guide=bpy.data.texts.new('00   •   JOVIAN')
    guide.write('JOVIAN   /   DEEP  /  One take, 24 fps, 30 seconds.\n\nThe helmet camera carries the two gloved arms. Scrub in camera view to preview the plate and gesture. Render with Cycles for a linear composite. The atmosphere plate in //build/bg was ray marched in Metal with this camera path. It ends at frame 711. The final nine frames are black. Keep the build and assets directories beside this file.\n\nThe external lens and colour pass is in src/finish.py. See pipeline.md for sources, credits and rebuild instructions.\n')
    img.filepath='//build/bg/0001.exr';snd.sound.filepath='//assets/cabin.wav'
    sc.frame_set(47)
