"""Two articulated thermal gauntlets, built as camera-local geometry.
All pattern and hardware dimensions in millimeters. Frame numbers are 1-based.
"""
import math
from math import cos, sin, pi, radians as rad, exp, sqrt
import bpy
from mathutils import Vector, Euler


def _surface(name, color, rough=.75, metal=0, cloth=False):
    mat = bpy.data.materials.new("EVA  /  " + name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    p = nodes.get("Principled BSDF")
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if cloth:
        p.inputs['Sheen Weight'].default_value = .07
        tex = nodes.new('ShaderNodeTexCoord')
        tex.location = (-980, 0)
        noise = nodes.new('ShaderNodeTexNoise')
        noise.location = (-755, 130)
        noise.inputs['Scale'].default_value = .30
        noise.inputs['Detail'].default_value = 3
        link(tex.outputs['Object'], noise.inputs['Vector'])
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.location = (-445, 280)
        for el, mul, pos in zip(ramp.color_ramp.elements, (.67,1.09), (.23, .76)):
            el.color = (*(x*mul for x in color),1)
            el.position = pos
        link(noise.outputs['Fac'], ramp.inputs['Fac'])
        link(ramp.outputs['Color'], p.inputs['Base Color'])
        weave = nodes.new('ShaderNodeTexNoise')
        weave.location = (-740, -240)
        weave.inputs['Scale'].default_value = 1.1
        weave.inputs['Detail'].default_value = 1.5
        link(tex.outputs["Object"], weave.inputs["Vector"])
        bump=nodes.new('ShaderNodeBump')
        bump.location=(-360, -145)
        bump.inputs['Strength'].default_value=.36
        bump.inputs['Distance'].default_value=.00044
        link(weave.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],p.inputs['Normal'])
    return mat

def _materials():
    return [
        _surface('woven beta cloth', (.77,.745,.675), .84, cloth=True), # 0
        _surface('Kevlar binding', (.384,.361,.289), .86, cloth=True),
        _surface('silicone contact', (.081,.091,.101), .65),
        _surface('vulcanized ridges', (.045,.049,.055), .59),
        _surface('crimson webbing', (.37,.018,.004), .76, cloth=True),
        _surface('machined nickel', (.49,.48,.46), .29,.83), # 5
        _surface('ceramic bezel', (.032,.036,.041), .39,.43),
        _surface('anodized vermilion', (.46,.037,.004), .32,.67),
        _surface('seal gasket', (.012,.014,.015),.61),
        _surface('Dyneema thread', (.92,.90,.83),.76),
        _surface('gray elephant hide', (.234,.239,.246), .89, cloth=True), # 10
        _surface('rescue gold', (.8,.32,.038), .52, .35)
    ]


def _empty(name, parent, group, loc=(0,0,0)):
    obj = bpy.data.objects.new(name, None)
    obj.parent = parent
    group.objects.link(obj)
    obj.location = loc
    obj.empty_display_type='PLAIN_AXES'
    obj.empty_display_size=.012 if parent.type=="CAMERA" else 10
    return obj

def _power(x, a):
    return math.copysign(abs(x)**a, x)

class _Piece:
    def __init__(self):
        self.v, self.f, self.ids = [],[],[]
    def face(self, inds, m):
        self.f.append(tuple(inds))
        self.ids.append(m)
    def strip(self, rows, m, closed=True, caps=False, flip=False):
        offset = len(self.v)
        nt=len(rows[0])
        ni=len(rows)
        for row in rows:
            self.v.extend(row)
        for i in range(ni-1):
            for j in range(nt if closed else nt-1):
                k=offset+i*nt+j
                l=offset+i*nt+(j+1)%nt
                face=(k,k+nt,l+nt,l)
                self.face(face[::-1] if flip else face,m(i,j) if callable(m) else m)
        if caps:
            self.face(range(offset,offset+nt),m(0,0) if callable(m) else m)
            self.face(reversed(range(offset+(ni-1)*nt,offset+ni*nt)),m(ni-2,0) if callable(m) else m)
    def tube(self, path, radius, m, steps=6):
        path = list(map(Vector,path))
        axis = Vector((0,0,1))
        rows=[]
        for i,q in enumerate(path):
            t=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            if abs(axis.dot(t))>.998:
                axis=Vector((1,0,0)) if abs(t.x)<.8 else Vector((0,1,0))
            a=t.cross(axis).normalized()
            axis=a.cross(t).normalized()
            rows.append([q+radius*(a*cos(j*2*pi/steps)+axis*sin(j*2*pi/steps)) for j in range(steps)])
        self.strip(rows,m)
    def hull(self,profile,n=40,m=0, power=1, shape=None, caps=True):
        rows=[]
        for i, (y,x,z,*extra) in enumerate(profile):
            dx=extra[0] if extra else 0
            dz=extra[1] if len(extra)>1 else 0
            row=[]
            for j in range(n):
                a=j*2*pi/n
                r=shape(y,a) if shape else 0
                row.append((dx+_power(cos(a),power)*(x+r), y, dz+_power(sin(a),power)*(z+r)))
            rows.append(row)
        self.strip(rows,m, caps=caps)
    def box(self,center,size,mat,bevel=1.,angle=0):
        x,y,z=center
        X,Y,Z=[s/2 for s in size]
        b=min(bevel,X*.90,Y*.90,Z*.90)
        rows=[]
        for ty,d in [(-Y,b),(-Y+.33*b,.29*b),(-Y+b,0),(Y-b,0),(Y-.33*b,.29*b),(Y,b)]:
            row=[]
            for j in range(4):
                sx=1 if j in (0,3) else -1
                sz=1 if j in (0,1) else -1
                for u in (0,.12,.5,.88,1.):
                    a=(j+u)*pi/2
                    xx=sx*(X-b)+(b-d)*cos(a)
                    zz=sz*(Z-b)+(b-d)*sin(a)
                    row.append((x+xx*cos(angle)+ty*sin(angle), y+ty*cos(angle)-xx*sin(angle), z+zz))
            rows.append(row)
        self.strip(rows,mat,caps=True)
    def create(self,name,parent,group,mats,loc=(0,0,0),smooth=True):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for mat in mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',self.ids)
        if smooth:
            mesh.polygons.foreach_set('use_smooth',[True]*len(self.f))
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        group.objects.link(obj)
        obj.parent=parent
        obj.location=loc
        return obj

def _sleeve():
    s=_Piece()
    def wrinkle(y,a):
        t=y+.09*y+4*sin(2*a+.5)+7*cos(3*a+.044*y)
        return (3.1*sin(.23*t+sin(.053*y))+.96*sin(.58*t+.2*cos(2*a))+
                4.7*cos(3*a+.058*y)+1.8*cos(8*a-.019*y)+.54*cos(15*a+.15*y))*min(1,abs(y+42)/30)
    sleeve=[]
    for i in range(124):
        y=-350+i*2.5
        r=min(86,58-(y+46)*.25)+3.3*sin(.081*y)+2*cos(.202*y)
        sleeve.append((y,r,r*.958))
    s.hull(sleeve,n=48,m=lambda i,j:4 if (59<=i<68 or 70<=i<72) else 0,shape=wrinkle)
    for a in (.54,1.89,3.65,5.00):
        def seam(a):
            return [((r+wrinkle(y,a)+.55)*cos(a),y,(z+wrinkle(y,a)+.55)*sin(a)) for y,r,z in sleeve]
        s.tube(seam(a),1.38,1)
        s.tube(seam(a+.047),.81,0)
    # Bellows, three separate unlatching collars, and elastomer O-rings
    section = [
        (-68,59,1),(-65,62,0),(-60,63,0),(-58,60,1),(-57,59,8),
        (-54,59,5),(-53.4,61,5),(-52.6,62,5),(-49,62,5),(-48.2,61,6),
        (-48,59,8),(-45,59,8),(-44.5,62,7),(-43.2,63,7),(-32,63,7),
        (-31,62,7),(-30.4,59,8),(-28,58,8),(-27.3,60,5),(-26.6,61,5),
        (-23.2,61,5),(-22.5,59,8),(-20,59,6),(-19.5,62,6),(-18,63,6),
        (-10,63,6),(-8,61,6),(-7.8,58,5),(-7,58,8),(-4,57,8),(-2,57,1),
        (0,55,1),(1,48,8)]
    s.hull([(y,r,r) for y,r,m in section],n=80,m=lambda i,j: section[i][2])
    for j in range(28):
        a=2*pi*j/28
        # index marks and grips on the outer ring
        for y,span,diam,m,r in [(-37,6 if j%7==0 else 3,.44,9,63.2),(-14,5,1.05,6,63.25)]:
            s.tube([(r*cos(a),y+d,r*sin(a)) for d in (-.5*span,.5*span)],diam,m)
    s.box((0,-30,62),(24,42,7),6,2.5)
    s.box((0,-28,66),(19,28,5),5,1.5)
    s.box((0,-27,69),(13,18,3),7,1.)
    for y in (-32,-29,-26,-23):
        s.box((0,y,70.6),(12,.92,.85),6,.31)
    for x in (-7,7):
        s.box((x,-47,66),(3.6,3.6,1.4),5,.65)
    return s

def _hand(left):
    s=_Piece()
    def wrinkle(y,a):
        return (.66*sin(7*a-.12*y)+.46*sin(12*a+.05*y)+
                (.58+.8*exp(-((y-17)/19)**2))*sin(.46*y+2.3*sin(a*3+.04*y))+
                .42*cos(.79*y+2*sin(a*4-.047*y))+.22*sin(.93*y+a*6))
    profile = [(-27,48,43,0,0),(-9,53,50,0,0),(-2,54,49,0,0),
            (2,52,46,0,0),(7,54,46,0,0),(10,53,43,0,0),(13,50,40,0,0),
            (18,50,38,1,0),(21,49,36,2,0),(25,50,34,2,0),(35,52,33,3,-1),
            (51,55,32,3,-2),(64,57,29,2,-1),(78,57,27,1,1),
            (85,56,26,1,1),(92,54,24,2,2),(98,52,21,3,2),
            (103,48,16,5,3),(108,42,12,8,4),(111,27,6,13,4),(113,14,1,15,4)]
    interp=[]
    for first,end in zip(profile,profile[1:]):
        k=max(1,round((end[0]-first[0])/2))
        for i in range(k):
            interp.append(tuple(a+(b-a)*i/k for a,b in zip(first,end)))
    interp.append(profile[-1])
    s.hull(interp,48,m=lambda i,j: 10 if i>15 and 25<=j<=46 else 0,power=.82,shape=wrinkle)
    # Stitched handback protector, gently floating over the knuckles.
    def top(u,v):
        x=(u-.5)*(83+14*sin(v*2.16))+1
        y=22+70*v-6*u*u+7*u-11*(.9-u)**3*v
        z=39.1-7.*v-1.8*sin(pi*v)-10.5*(x/51)**2+.76*sin(.13*x+.2*y)+.54*cos(.37*y+u*2)
        z+=1.25*sin(v*pi)*sin(pi*u)+.36*sin(15*u+9*v)
        return Vector((x,y,z))
    s.strip([[top(j/24,i/27) for j in range(25)] for i in range(28)],0,closed=False,flip=True)
    def border(pad):
        return ([top(u/26,pad) for u in range(27)] +
                [top(1-pad,v/24) for v in range(25)] +
                [top(u/26,1-pad) for u in range(26,-1,-1)] +
                [top(pad,v/24) for v in range(24,-1,-1)])
    edge=border(0)
    s.strip([edge, [p-Vector((0,0,10.5)) for p in edge]],1,flip=True)
    s.tube(edge+[edge[0]],1.5,1)
    s.tube([v+Vector((0,0,.3)) for v in border(.035)],.48,9)
    for i in (0,1,2,3):
        u=.148+.235*i
        for du in (-.015,.015):
            path=[top(u+du+(.5-u)*(.96-v/24)*.22,v/24)+Vector((0,0,.16)) for v in range(14,24)]
            s.tube(path,.75,1 if du<0 else 9)
        s.tube([top(u+.035*j,.57)+Vector((0,0,.28)) for j in (-1,0,1)],.51,9)
    # Wrist restraint webbing conforms to the curved handback
    def strap(u,v):
        p=top(u,.18+.26*v+.11*u)
        p.z+=2.8+.46*sin(v*pi)
        return p
    s.strip([[strap(j/28,i/8) for j in range(29)] for i in range(9)],1,closed=False,flip=True)
    for v in (.01,.99):
        path=[strap(j/28,v) for j in range(29)]
        s.tube(path,1.15,1)
    for v in (.13,.87):
        for i in range(28):
            s.tube([strap((i+t)/28,v)+Vector((0,0,.2)) for t in (0.,.67)],.45,9,4)
    s.box((-11.,43.5,38.5),(20,26,7),6,2.1,-.08)
    s.box((-11.,43.5,41.5),(12,21,3),5,1.2,-.08)
    s.box((-11.,43.5,43.5),(8,15,3),1,1,-.08)
    for y in (39,42,45,48):
        s.box((-11,y,44.95),(7,.58,.53),3,.18,-.08)
    # Folded pull and lock-stitches. Warming loom on the left glove only.
    s.box((13,46,39.7),(13,19,4.2),4 if left else 1,1.4,-.05)
    for x in (9.1,16.9):
        for j in range(5):
            s.tube([(x,39+j*3+dy,41.9) for dy in (0,1.9)],.32,9,4)
    if left:
        wire=[(-27+5*sin(i*.18)-.015*i*i,31-1.3*i,38.-.017*(i-14)**2+9*sin(.097*i)) for i in range(31)]
        s.tube(wire,2.57,1,10)
        s.tube([Vector(p)+Vector((.2,0,2.05)) for p in wire],1.01,0,6)
        s.box((-26.,31.5,37.7),(11,10,7),6,1.0,-.14)
        s.box((-26.,30.5,41.6),(9,6,1.4),5,.46,-.14)
        s.box((-26.,31,42.5),(4,4,1.0),11,.32,-.14)
    return s

def _digit(length,radius,flex,i):
    """A continuous glove skin bending about two flexures, including its seams."""
    p=_Piece()
    def tilt(t):
        bend=lambda s,w: .5+.5*math.tanh((t-s)/w)
        if i==4:
            return rad(6+flex*11+(6+flex*28)*bend(.46,.095)+(2+flex*9)*bend(.74,.08))
        return rad((2+5*flex)+(6+44*flex)*bend(.441,.059)+(6+22*flex)*bend(.728,.054))
    centers=[Vector((0,0,0))]
    for k in range(100):
        a=tilt((k+.5)/100)
        centers.append(centers[-1]+Vector((0,cos(a),-sin(a)))*length/100)
    def point(t,a,dr=0):
        alpha=tilt(t)
        def crease(mu,w): return exp(-((t-mu)/w)**2)
        r=radius*(1.045-.19*t+.038*sin(5*pi*t))
        if i==4:
            r+=radius*.24*max(0,1-t*2)
        r+=.33*sin(31*t+3*cos(a)+i)+.28*cos(42*t+2.34*sin(a*3))+ .24*sin(5*a+14*t)
        r+=.76*crease(.4,.065)+.7*crease(.684,.047)
        r+=(1.22*crease(.4,.019)+1.12*crease(.48,.019)-.7*crease(.441,.015)+
            .68*crease(.68,.021)-.51*crease(.71,.018))*(.66+.28*sin(a))
        if t>.855:
            r*=sqrt(max(.001,1-((t-.855)/.145)**2))
        r+=dr
        n=min(99,int(100*t))
        cen=centers[n].lerp(centers[n+1],100*t-n)
        d=_power(sin(a),.92)*r
        return cen+Vector((_power(cos(a),.92)*r,d*sin(alpha),d*cos(alpha)))
    steps=24
    ts=[0,.04,.09,.14,.18,.22,.25,.28,.31,.34,.37,.39,.40,.42,.44,.46,.48,.50,
        .53,.56,.59,.62,.65,.67,.68,.70,.72,.74,.78,.82,.86,.88,.91,.93,.95,.97,.985,.995,1.]
    def section(k,j):
        t=ts[k]
        if t>=.74: return 2
        if j>=12: return 10 if t<.25 else 2
        return 0
    p.strip([[point(t,j*2*pi/steps) for j in range(steps)] for t in ts],section,caps=True)
    for a in (.33,pi-.33):
        p.tube([point(t,a,.05) for t in ts[:28]],.89,1,5)
    # Finger gussets and narrow sewn flexure channels
    for a in (pi*.233,pi*.77):
        p.tube([point(t,a,.22) for t in ts[4:27]],.53,1,5)
        p.tube([point(t,a+.084,.23) for t in ts[4:27]],.42,9,4)
    for t,diam,m in ((.74,.86,3),(.714,.64,1),(.44,.36,1)):
        p.tube([point(t,j*2*pi/steps,.15) for j in range(steps+1)],diam,m,5)
    for t in (.29,.35,.49,.55,.61,.67,.8,.85,.90):
        p.tube([point(t,pi+.34+j*(pi-.68)/12,.1) for j in range(13)],.8,3,5)
    return p

# Seconds, projected wrist (from outside/bottom), range in mm, pitch, twist,
# inward lean, tendon contraction, knuckle splay, radial deviation.
_LEFT=[
 (0,.055,-.034,433,21,-18,17,.36,.74,1),
 (1.4,.110,.048,401,16,-8,20,.27,.95,1),
 (2.24,.164,.162,399,24,8,19,.12,1.04,5),
 (2.98,.142,.138,429,33,16,14,.25,.84,6),
 (4.3,.06,-.015,487,34,24,9,.64,.47,-3),
 (5.35,-.19,-.134,498,35,22,10,.51,.65,-6),
 (6.28,-.142,-.091,460,26,4,14,.24,.88,-3),
 (6.88,.069,.071,420,13,-4,19,.1,1.13,3),
 (7.68,.118,.18,447,24,13,25,.02,1.34,4),
 (8.2,.096,.116,418,29,24,18,.14,1.24,-2),
 (9.0,.037,-.032,448,22,11,17,.51,.89,-7),
 (9.53,.072,.026,476,28,4,12,.21,1.12,-4),
 (10.42,-.21,-.152,542,31,-21,17,.6,.52,8),
 (11.75,-.142,-.156,501,27,-25,14,.43,.71,7),
 (12.06,.055,.078,421,16,-7,19,.35,.92,5),
 (12.36,.157,.224,355,15,11,22,.095,1.28,9),
 (12.83,.099,.082,406,28,27,17,.54,.87,3),
 (13.42,-.07,-.086,447,29,19,7,.53,.86,-4),
 (14.28,.007,.021,427,25,-2,17,.15,1.27,3),
 (14.63,.045,.076,376,19,12,19,.45,.72,7),
 (15.26,-.067,-.083,499,17,-12,14,.6,.64,2),
 (16,-.143,-.132,482,26,-14,13,.61,.65,0),
 (16.83,-.179,-.149,512,21,-14,14,.66,.46,-4),
 (17.75,-.092,-.068,478,17,-7,8,.50,.48,-1),
 (18.08,.009,.024,431,11,11,11,.16,1.14,6),
 (18.56,-.052,-.056,470,22,4,11,.73,.47,7),
 (19.65,-.087,-.062,540,28,-8,10,.62,.61,3),
 (20.32,.012,.045,510,35,-12,11,.43,.74,-6),
 (21.25,.158,.111,498,18,-16,14,.74,.51,-1),
 (21.78,.173,.146,479,9,-9,14,.71,.49,-3),
 (21.93,.202,.192,425,18,4,15,.31,.93,2),
 (22.12,.019,-.077,354,41,12,29,.09,1.14,10),
 (22.51,-.164,-.234,409,31,-21,19,.57,.76,5),
 (22.94,-.122,-.209,425,27,-29,18,.72,.40,4),
 # A single slow supination. The lamp picks out the glove's palm pads.
 (23.39,.021,-.11,357,9,-47,12,.67,.51,5),
 (23.93,.169,-.025,309,2,-77,21,.49,.66,3),
 (24.52,.262,.005,278,7,-103,19,.26,.74,2),
 (24.97,.284,.048,269,9,-110,15,.16,.80,-1),
 (25.22,.286,.047,269,9,-110.5,15,.17,.78,-1),
 (25.60,.283,.032,273,8,-108,16,.24,.74,0),
 (26.11,.263,-.015,288,6,-99,17,.46,.64,1),
 (26.57,.244,-.025,296,4,-95,16,.59,.56,0),
 (26.74,.215,.002,272,6,-82,15,.79,.45,-1),
 (27.13,.065,-.049,338,0,-52,15,.91,.36,6),
 (27.82,.015,-.095,427,20,-24,12,.84,.45,6),
 (28.69,-.032,-.124,464,32,-18,11,.74,.47,6),
 (29.66,-.057,-.149,508,35,-14,8,.64,.55,3),
 (30.04,-.083,-.172,528,36,-12,7,.60,.58,2)]
_RIGHT=[
 (0,-.23,-.25,430,18,-12,11,.6,.64,0),
 (1.83,-.163,-.14,480,19,2,14,.39,.94,-1),
 (2.83,-.014,-.066,455,23,15,21,.31,.89,5),
 (3.65,.086,.062,418,24,22,24,.16,1.12,4),
 (4.4,.119,.066,429,14,8,16,.08,1.21,-2),
 (5.1,.088,.051,405,14,-14,22,.24,.88,3),
 (6.07,.023,.011,471,27,-12,14,.61,.69,1),
 (7.14,-.19,-.17,511,22,13,9,.51,.71,-9),
 (7.76,-.078,-.077,528,20,8,17,.30,.85,-5),
 (8.39,.037,.054,455,24,-4,17,.12,1.1,1),
 (8.89,.102,.132,412,12,9,23,.04,1.17,7),
 (9.51,.146,.226,388,20,20,18,.28,.92,2),
 (10.07,.113,.109,421,28,12,12,.63,.71,-7),
 (10.63,.061,-.031,461,18,19,19,.57,.74,-5),
 (11.17,.113,.102,430,29,7,23,.16,1.22,1),
 (11.82,.036,.006,463,19,-11,17,.22,1.1,-1),
 (12.43,-.123,-.064,472,13,-4,9,.47,.81,5),
 (13.07,.023,.006,452,25,13,18,.37,.92,3),
 (13.77,.126,.141,425,27,14,21,.04,1.32,4),
 (14.43,.111,.17,365,17,-7,17,.12,1.13,-1),
 (14.96,.045,.045,395,20,-18,22,.67,.71,2),
 (15.68,-.114,-.125,488,14,12,22,.56,.71,-2),
 (16,-.154,-.145,499,22,17,21,.52,.72,1),
 (16.71,-.111,-.073,468,30,11,16,.54,.61,0),
 (17.4,.008,.094,422,15,-14,14,.37,.78,-4),
 (17.78,.085,.191,402,10,-26,10,.27,.91,1),
 (18.01,.149,.255,338,13,-19,4,.056,1.25,5),
 (18.34,.161,.258,334,18,0,-1,.42,.71,8),
 (19.02,.094,.162,376,19,21,0,.78,.43,6),
 (19.85,.019,.123,427,30,21,5,.77,.41,2),
 (20.61,-.106,-.069,473,25,7,14,.64,.54,-3),
 (21.47,-.103,-.041,467,34,-9,9,.65,.56,-5),
 (21.81,-.022,.021,429,35,0,11,.49,.70,1),
 (22.01,.183,.159,356,12,21,28,.12,1.31,8),
 (22.27,.111,.082,409,15,-12,14,.09,1.22,2),
 (22.81,.051,-.004,439,24,-19,11,.29,.99,-3),
 (23.94,-.057,-.124,464,37,-8,12,.53,.75,-3),
 (25.25,-.151,-.153,488,36,-11,10,.60,.66,-1),
 (26.56,-.114,-.132,466,33,-5,12,.59,.61,0),
 (26.93,.017,.014,464,22,2,14,.34,.8,2),
 (27.61,.127,.126,454,14,18,13,.26,.97,5),
 (28.80,.136,.098,472,19,27,11,.37,.78,4),
 (29.64,.125,.072,480,26,30,9,.47,.7,3),
 (30.04,.119,.064,482,29,30,8,.47,.66,3)]
_DIGITS=[
    ('index',38.,94.,5.,97.,13.6,13.,.65),
    ('middle',12.,96.,7.,106.,13.7,1.4,.85),
    ('ring',-14.,92.,6.,94.,13.2,-10.8,1.09),
    ('little',-37.,83.,3.,77.,11.84,-23.,1.25),
    ('thumb',35.,35.,-7.,98.,16.55,49.,.63)]

def _lock_start(objects):
    # Retain all existing tangents through frame 385, so adjoining keys
    # added for the descent cannot affect the already photographed reach.
    for obj in objects:
        for curve in obj.animation_data.action.fcurves:
            ks=curve.keyframe_points
            tangents=[(k.handle_left[:],k.handle_right[:]) for k in ks]
            for k,(a,b) in zip(ks,tangents):
                k.handle_left_type='FREE'
                k.handle_right_type='FREE'
                k.handle_left=a
                k.handle_right=b

def build(camera):
    group=bpy.data.collections.new("EVA  /  pressure garment")
    bpy.context.scene.collection.children.link(group)
    mats=_materials()
    sleeve=_sleeve()
    fingers=[(_digit(length,r,0.,i),_digit(length,r,1.,i)) for i,(_,x,y,z,length,r,_,_) in enumerate(_DIGITS)]
    for sign,track,prefix in [(1,_LEFT,'L  /  '),(-1,_RIGHT,'R  /  ')]:
        rig=_empty(prefix+'wrist track',camera,group)
        rig.scale=(.001*sign,.001,.001)
        # Mirroring belongs above the wrist rotations.
        swivel=_empty(prefix+'forearm',rig,group)
        sleeve.create(prefix+'bearing and thermal cover',swivel,group,mats)
        palm=_hand(sign==1).create(prefix+'dorsal cover',swivel,group,mats)
        digits=[]
        for i,(name,x,y,z,length,r,splay,fac) in enumerate(_DIGITS):
            relaxed,bent=fingers[i]
            digit=relaxed.create(prefix+name,palm,group,mats,(x,y,z))
            digit.shape_key_add(name="Extended")
            key=digit.shape_key_add(name="Flexion")
            key.data.foreach_set("co",[component for v in bent.v for component in v])
            digits.append((digit,key,splay,fac))
        for k,(t,u,v,depth,pitch,twist,lean,flex,spread,deviate) in enumerate(track):
            if t >16 and track[k-1][0] == 16:
                _lock_start([rig,swivel,palm]+[d for d,_,_,_ in digits]+[d.data.shape_keys for d,_,_,_ in digits])
            f=round(t*24)+1
            depth*=1.095 if sign>0 else 1.16
            # Face the thumb partly toward the eye, especially entering the cloud deck.
            twist=twist*1.25-8 if sign>0 else twist*1.4-17
            if sign<0:
                lean+=4.5*math.sin(2.5*t)
                pitch+=6.0*math.cos(1.6*t+1)
            width=depth*.002*math.tan(rad(42))
            rig.location=(sign*(u-.5)*width,(v-.5)*width*9/16,-depth*.001)
            rig.keyframe_insert(data_path="location",frame=f)
            # At the visor the forearm takes most of the rotation.
            near=sign>0 and 23<t<27.6
            roll=.60+(.33*min(1.,max(0.,(-twist-44)/64)) if near else 0.)
            swivel.rotation_euler=Euler((rad(-pitch), rad(twist*roll), rad(-lean)),'XYZ')
            swivel.keyframe_insert(data_path="rotation_euler",frame=f)
            palm.rotation_euler=Euler((rad(4-10*flex+6*sin(2.27*t)),rad(twist*(1-roll)),rad(-deviate)),'XYZ')
            palm.keyframe_insert(data_path='rotation_euler',frame=f)
            for i,(digit,key,splay,fac) in enumerate(digits):
                phase=i*1.83+1.9*t
                adduct=splay*spread+1.6*sin(phase)
                if i==4:
                    adduct=33+spread*29+4*sin(phase)
                hold=min(1,max(0,(t-23.25)*1.25),max(0,(26.9-t)*2.5)) if near else 0.
                # Index and middle touch first. The two lower fingers fold
                # into the palm, then the thumb tries to close on empty space.
                tendon=fac*flex+hold*(-.11,-.02,.125,.26,.14)[i]
                tendon=max(.015,min(1.,tendon)) if near else tendon
                adduct-=hold*(4,0,-1,-2,1)[i]
                digit.rotation_euler=Euler((rad(-tendon*19+3*sin(phase)-(8-16*hold if i==4 else 0)),
                                      rad(24-7*hold if i==4 else -.28*splay),
                                      rad(-adduct)),'XYZ')
                lag=(i-1)*.55
                digit.keyframe_insert(data_path='rotation_euler',frame=f+lag)
                key.value=min(.96,max(.0,tendon+.056*sin(phase)+.035*(i-1)))
                key.keyframe_insert(data_path='value',frame=f+lag)
        # The forearms respond independently to the head and to the onset
        # of turbulence. Keep the main gestures on editable sparse curves.
        for frame in range(1,722):
            t=(frame-1)/24
            q=t+.075*sign
            gust=.06+.94/(1+exp(6.9-1.0*t))+.46/(1+exp(11.8-t))
            if t>16:
                # A brief jolt at peak load gives way to very little motion.
                gust*=1-.90/(1+exp(-10*(t-22.16)))
                gust+=3.3*exp(-((t-21.98)/.149)**2)+.39*exp(-((t-26.84)/.38)**2)
            x=sin(7.7*q+.31*sin(16*q))+.48*sin(18.8*q+1.4)+.15*sin(32.4*q)
            y=sin(11.6*q-1.4)+.36*sin(21.31*q-1)+.18*sin(29.7*q+2.6)
            rig.delta_location=(gust*.00192*x,gust*.0025*y,gust*.0011*sin(15*q))
            rig.delta_rotation_euler=(rad(gust*.55*y),rad(gust*.62*x),rad(gust*.43*(y-x)))
            rig.keyframe_insert(data_path='delta_location',frame=frame)
            rig.keyframe_insert(data_path='delta_rotation_euler',frame=frame)
    return group
