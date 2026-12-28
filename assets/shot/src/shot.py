"""Build the Blender shot. Render a premultiplied, linear-light OpenEXR foreground."""
from pathlib import Path
import sys, os, math, time
import bpy
from mathutils import Matrix,Vector
from flight import lamp,matrix,flash,sun,ramp,knots,fps,fov,n
import suit
import numpy as np
P=Path.cwd()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name="JOVIAN     /     02    •    DEEP"
def obj(name,data):
    o=bpy.data.objects.new(name,data)
    sc.collection.objects.link(o)
    return o
cam=obj('01    /    Helmet',bpy.data.cameras.new('20 mm     •     visor'))
cam.rotation_mode='QUATERNION'
cam.data.angle=math.radians(fov)
cam.data.clip_start=.012
cam.data.clip_end=3600
sc.camera=cam
sc.frame_start=1;sc.frame_end=n
sc.world=bpy.data.worlds.new('Bounced light')
sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background')
def sunlamp(name,vector,color,size):
    l=obj(name,bpy.data.lights.new(name,'SUN'))
    l.data.color=color
    l.data.angle=math.radians(size)
    l.rotation_euler=(-Vector(vector)).to_track_quat('-Z','Y').to_euler()
    return l.data
key=sunlamp('Sol    /    5.2 AU',sun,(1,.904,.79),.55)
bounce=sunlamp('Deck    /    reflected light',(.38,.4,-.94),(1,.6,.29),85)
strike1=sunlamp('Discharge    /    west',(-.82,.61,-.5),(.43,.64,1),16)
strike2=sunlamp('Discharge    /    east',(.78,.46,-.75),(.4,.60,1),21)
service=obj('Port lamp    /    visor',bpy.data.lights.new('Helmet • LED','AREA'))
service.parent=cam
service.location=(-.135,.102,-.062)
service.data.shape='DISK'
service.data.size=.065
service.data.color=(.69,.876,1)
service.rotation_euler=Vector((-.06,-.29,-1)).to_track_quat('-Z','Y').to_euler()
# Remove common translation from the suit and optical center in the
# render pass to keep BVH bounds tight and precision at millimetre scale.
for f in range(0,n+2):
    t=(f-1)/fps
    m=Matrix(matrix(t))
    if 'save' in sys.argv:cam.location=m.to_translation()
    cam.rotation_quaternion=m.to_quaternion()
    if 'save' in sys.argv:cam.keyframe_insert(data_path='location',frame=f)
    cam.keyframe_insert(data_path='rotation_quaternion',frame=f)
    a,b=flash(t)
    day=float(knots([(0,.76),(2,.88),(5,.98),(7,.76),(9,.66),(9.95,.40),(10.55,.16),(11.8,.12),(12.7,.06),(13.6,.027),(15.7,.009)],t))
    direct=1-.97*float(ramp(t,7.8,10.7))
    sky=float(ramp(t,4.5,10.4))
    back=1-float(ramp(t,8.,12.2))
    v1=day*np.array([.154,.145,.15])*(1-sky)+day*np.array([.537,.301,.148])*sky+(.35*a+.31*b)*np.array([.40,.64,1.0])
    if t>15.6:
        deep=ramp(t,15.61,17.0)
        direct*=1.-.98*deep
        day*=1.-.95*deep
        deck=np.array([.0048,.0032,.0026])*(1-.934*ramp(t,16.5,21.87))
        v1=v1*(1-deep)+deep*(deck+np.array([.26,.31,.46])*a+np.array([.41,.28,.32])*b+.003*lamp(t))
    bg.inputs[0].default_value=(*v1,1)
    bg.inputs[0].keyframe_insert(data_path="default_value",frame=f)
    for l,v in [(service.data,.49*lamp(t)),(key,4.7*direct),(bounce,1.2*day),(strike1,a*6.4),(strike2,b*7.2)]:
        l.energy=v;l.keyframe_insert(data_path='energy',frame=f)
for t,name in [(0,'Limb'),(2.24,'Reach'),(5.3,'Shear'),(8,'First veil'),(10,'Anvils'),(12.25,'West'),(14.4,'East'),(15.6,'Below the first storm'),(17.79,'Wall'),(21.9,'Hull'),(22.46,'Port lamp'),(24.55,'Fingers'),(26.58,'Abyss'),(29.625,'Out')]:
    sc.timeline_markers.new(name,frame=round(t*fps)+1)
group=suit.build(cam)
r=sc.render;r.engine="CYCLES"
r.resolution_x=1920;r.resolution_y=1080;r.resolution_percentage=int(os.getenv("RES","100"))
r.fps=fps;r.film_transparent=True;r.use_motion_blur=True;r.motion_blur_shutter=.43
r.use_persistent_data=True
r.image_settings.file_format='OPEN_EXR';r.image_settings.color_mode='RGBA';r.image_settings.color_depth='16';r.image_settings.exr_codec='ZIP'
r.filepath='//build/suit/'
sc.cycles.samples=int(os.getenv('SAMPLES','12'))
sc.cycles.use_denoising=True
sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=1;sc.cycles.glossy_bounces=2
sc.cycles.use_adaptive_sampling=False
sc.cycles.sample_clamp_indirect=4
sc.cycles.use_animated_seed=False
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
if os.getenv("DEVICE",'METAL')=='METAL':
    pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='METAL';pref.refresh_devices()
    pref.metalrt="ON"
    pref.kernel_optimization_level="OFF"
    sc.cycles.denoising_use_gpu=True
    for dev in pref.devices:dev.use=(dev.type=='METAL')
    sc.cycles.device='GPU'
    print('Cycles',[(dev.name,dev.use) for dev in pref.devices],flush=True)
else:
    r.threads_mode='FIXED';r.threads=int(os.getenv("THREADS",7))
sc.frame_set(55)
if 'save' in sys.argv:
    from project import setup
    setup(sc,cam)
    bpy.ops.wm.save_as_mainfile(filepath=str(P/'JOVIAN - DEEP.blend'),compress=True)
    sys.exit()
if 'run' in sys.argv:
    a,b=map(int,sys.argv[2:4])
    frames=range(a,b+(1 if b>=a else -1),1 if b>=a else -1)
else:frames=map(int,sys.argv[1:])
for f in frames:
    file=P/'build/suit'/f'{f:04}.exr'
    if 'run' in sys.argv and a>b and all((P/'build/suit'/f'{i:04}.exr').exists() for i in range(1,f-1)):break
    if file.exists() and 'run' in sys.argv:continue
    st=time.time()
    import bounds
    bounds.render(sc,group,f,file)
    print('FINISHED',f,round(time.time()-st,3),flush=True)
