import os
os.environ['OPENCV_IO_ENABLE_OPENEXR']='1'
import cv2, bpy, math, numpy as np
def boxes(sc,group,f):
    sides={'L': [], 'R': []}
    for dt in [-.24,0,.24]:
        sc.frame_set(math.floor(f+dt),subframe=(f+dt)%1)
        deps=bpy.context.evaluated_depsgraph_get()
        cam=sc.camera
        cc=cam.matrix_world.inverted()
        for obj in group.objects:
            if obj.type!='MESH':continue
            ob=obj.evaluated_get(deps)
            vs=ob.data.vertices
            v=np.empty(len(vs)*3,dtype=np.float32)
            vs.foreach_get('co',v)
            m=np.asarray(cc @ ob.matrix_world,dtype=np.float32)
            p=v.reshape(-1,3) @ m[:3,:3].T +m[:3,3]
            p=p[p[:,2]<-.012]
            if not len(p):continue
            d=p[:,:2]/(-p[:,2:3])
            d=d*np.array([1,16/9])/(2*math.tan(cam.data.angle/2))+.5
            sides[obj.name[0]].extend([d.min(0),d.max(0)])
    sc.frame_set(f)
    boxes=[]
    for a in sides.values():
        if not a:continue
        mn,mx=np.min(a,axis=0),np.max(a,axis=0)
        if np.any(mn>1.003) or np.any(mx<-.003):continue
        mn=np.clip(mn-[.013,.023],0,1);mx=np.clip(mx+[.013,.023],0,1)
        boxes.append([*mn,*mx])
    if len(boxes)==2 and (boxes[0][2]>.475 or boxes[1][0]<.525 or (sc.cycles.device=='GPU' and os.getenv('TOGETHER')=='1')):
        boxes=[[0,0,1,max(b[3] for b in boxes)]]
    return boxes
def render(sc,group,f,file):
    r=sc.render; r.use_border=True;r.use_crop_to_border=False
    p=file.with_suffix('.part.exr')
    rects=boxes(sc,group,f)
    parts=[]
    r.filepath=str(p)
    for mi,mj,ma,mb in rects:
        r.border_min_x=0;r.border_max_x=1
        r.border_min_y=0;r.border_max_y=1
        r.border_min_x=mi;r.border_max_x=ma
        r.border_min_y=mj;r.border_max_y=mb
        bpy.ops.render.render(write_still=True)
        if len(rects)==1:p.replace(file);return
        parts.append(cv2.imread(str(p),cv2.IMREAD_UNCHANGED))
    if parts: out=parts[0]+parts[1]
    else: out=np.zeros((1080,1920,4),dtype='f4')
    assert cv2.imwrite(str(p),out,[cv2.IMWRITE_EXR_TYPE,cv2.IMWRITE_EXR_TYPE_HALF])
    p.replace(file)
