# -*- coding: utf-8 -*-
"""
江苏省姜堰中学 · 古田东路本部     |     Jiangyan High School
Blender 5.2  •  Python  •  本部校园与教学楼、体育馆室内
只检查    blender -b --factory-startup --python 姜堰中学.py -- --nosave
可选      --render 1,2,3 或 --render all   --width 2560   --samples 32   --metal
交互使用  在 Blender 文本编辑器中运行时新建一个场景，不覆盖原场景，不自动存盘。
比例      米。局部 +Y 沿操场长轴从南门向教学区，+X 从田径场指向体育馆。
资料      文末及随附《模型说明》。全场景由算法构造，无导入模型、照片贴图或人物。
"""
import argparse, math, os, random, sys, time
from math import sin, cos, pi, tan, atan2, sqrt, radians, degrees, hypot, floor, ceil
from contextlib import contextmanager
from pathlib import Path
import bpy
from mathutils import Vector

T0 = time.monotonic()
def log(s):
    print('  [姜中  %6.1fs] '%(time.monotonic()-T0)+s, flush=True)

PARSER=argparse.ArgumentParser(description='从头构建江苏省姜堰中学')
PARSER.add_argument('--out',default='',help='输出目录。省略时只执行建模和所选渲染')
PARSER.add_argument('--render',default='',help='逗号分隔的机位编号或 all，默认不渲染')
PARSER.add_argument('--width',type=int,default=2560,help='渲染横向像素')
PARSER.add_argument('--samples',type=int,default=32,help='Cycles 最大采样数')
PARSER.add_argument('--metal',action='store_true',help='用 Apple Metal 尝试加速本次出图')
PARSER.add_argument('--quick',action='store_true',help='以 960 像素、6 次采样快速检查')
PARSER.add_argument('--nosave',action='store_true',help='本次只渲染，不保存 blend')
CFG=PARSER.parse_args(sys.argv[sys.argv.index('--')+1:] if bpy.app.background and '--' in sys.argv else [])
if CFG.quick:CFG.width,CFG.samples=960,6
if CFG.width<64 or CFG.samples<1:PARSER.error('宽度至少 64 像素，采样数至少为 1')
ROOT=Path(CFG.out or os.getcwd()).expanduser().resolve()
if bpy.app.background:
    # Never discard an existing project passed on the command line.
    if bpy.data.filepath:
        raise RuntimeError('请用 --factory-startup 独立运行，避免改动已打开的工程。')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S=bpy.context.scene
else:
    S=bpy.data.scenes.new('姜堰中学')
    bpy.context.window.scene=S
S.name='姜堰中学 · 本部'
S.unit_settings.system='METRIC'
S.unit_settings.scale_length=1
S['场景范围']='江苏省姜堰中学本部 · 以南门、五四堂、田径场及教学楼群为核心的建筑外观复原'
S['比例参考']='五四堂 31.2 × 16 m。其余为影像估测，非测绘成果。'
S['方向']='沿 +Y 指向教学区，地理北向约为 (+0.71,+0.70)'
S['表现范围']='校园、教学楼室内、教学区地下停车场及体育馆。行政楼维持外观。'
S['参考年代']='多时期公开资料综合复原。2026-12-25 整理。'
rng=random.Random(19390504)
ORIGINAL_LABELS={}
MATS={}
GROUPS={}
LEVEL=S.collection
PARENT=None
FRAME=(0.,0.,0.,0.)  # x, y, orientation, height
B=None
tau=2*pi
def srgb(h):
    def f(k):
        v=int(k,16)/255
        return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    return tuple(f(h[i:i+2]) for i in (0,2,4))+(1.,)
def mult(col,k):
    return tuple(x*k for x in col[:3])+(1.,)
def enamel(key,h,rough=.58,metal=0.,noise=0.,grain=.10,glow=0.,masonry=None,shine=None):
    m=bpy.data.materials.new(key)
    if m.node_tree is None:m.use_nodes=True
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    bs.location=(380,0)
    next(n for n in nodes if n.type=='OUTPUT_MATERIAL').location=(700,0)
    col=srgb(h)
    m.diffuse_color=col
    bs.inputs['Base Color'].default_value=col
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    if shine is not None:bs.inputs['Specular IOR Level'].default_value=shine
    if glow:
        bs.inputs['Emission Color'].default_value=col
        bs.inputs['Emission Strength'].default_value=glow
    if noise or masonry:
        tc=nodes.new('ShaderNodeTexCoord');tc.location=(-960,0)
        out=tc.outputs['Object']
        if masonry:
            # Project x + y against z. On a rectangular building this wraps
            # the bond across both long and short vertical walls without UVs.
            xyz=nodes.new('ShaderNodeSeparateXYZ');xyz.location=(-810,0);link(out,xyz.inputs[0])
            add=nodes.new('ShaderNodeMath');add.operation='ADD';add.location=(-655,0)
            link(xyz.outputs[0],add.inputs[0]);link(xyz.outputs[1],add.inputs[1])
            mix=nodes.new('ShaderNodeCombineXYZ');mix.location=(-480,0)
            link(add.outputs[0],mix.inputs[0]);link(xyz.outputs[2],mix.inputs[1])
            br=nodes.new('ShaderNodeTexBrick');br.location=(-275,0)
            link(mix.outputs[0],br.inputs[0])
            bw,bh,grout,mc,offset=masonry[:5]
            if len(masonry)>5 and masonry[5]=='floor':
                link(out,br.inputs[0])
            br.offset=offset
            for name,value in [('Scale',1.),('Brick Width',bw),('Row Height',bh),('Mortar Size',grout),
                               ('Mortar Smooth',.075),('Color1',mult(col,1+grain)),
                               ('Color2',mult(col,1-grain)),('Mortar',srgb(mc))]:
                br.inputs[name].default_value=value
            link(br.outputs['Color'],bs.inputs['Base Color'])
            d=br.outputs['Fac']
        else:
            nt=nodes.new('ShaderNodeTexNoise');nt.location=(-675,0)
            link(out,nt.inputs[0])
            nt.inputs['Scale'].default_value=noise
            nt.inputs['Detail'].default_value=3.4
            nt.inputs['Roughness'].default_value=.65
            ramp=nodes.new('ShaderNodeValToRGB');ramp.location=(-320,0)
            for j,k in enumerate((1-grain,1+grain)):
                ramp.color_ramp.elements[j].color=mult(col,k)
                ramp.color_ramp.elements[j].position=(.23,.76)[j]
            link(nt.outputs['Fac'],ramp.inputs['Fac'])
            link(ramp.outputs[0],bs.inputs['Base Color'])
            d=nt.outputs['Fac']
        bump=nodes.new('ShaderNodeBump');bump.location=(75,-240)
        bump.inputs['Distance'].default_value=.004 if masonry else min(.024,.044/noise)
        bump.inputs['Strength'].default_value=.34 if masonry else .22
        bump.invert=bool(masonry)
        link(d,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    MATS[key]=m
    return key

def group(label,parent=None):
    global LEVEL
    if label not in GROUPS:
        coll=bpy.data.collections.new(label)
        (GROUPS[parent] if parent else S.collection).children.link(coll)
        GROUPS[label]=coll
    LEVEL=GROUPS[label]
    return LEVEL
def link_obj(name,data,pt=None,deg=0,entity=None):
    ob=bpy.data.objects.new(name,data)
    ORIGINAL_LABELS[name]=ob
    LEVEL.objects.link(ob)
    ob.parent=PARENT
    if pt is not None:
        ob.location=pt
        ob.rotation_euler.z=radians(deg)
    if entity:ob['构件']=entity
    return ob
@contextmanager
def assembly(name,x=0,y=0,ang=0,z=0):
    """An editable local origin for a whole building or piece of equipment."""
    global PARENT,FRAME
    par,f=PARENT,FRAME
    obj=link_obj(name,None,xyz(x,y,z),ang+FRAME[2])
    obj.empty_display_type='PLAIN_AXES'
    obj.empty_display_size=.65
    PARENT=obj
    FRAME=(0,0,0,0)
    try:yield obj
    finally:PARENT,FRAME=par,f

def rot(x,y,a):
    r=radians(a)
    return (x*cos(r)-y*sin(r),x*sin(r)+y*cos(r))
def xyz(x,y,z=0):
    u,v,a,h=FRAME
    if a:x,y=rot(x,y,a)
    return x+u,y+v,z+h
@contextmanager
def at(x=0,y=0,ang=0,z=0):
    global FRAME
    prev=FRAME
    X,Y,Z=xyz(x,y,z)
    FRAME=(X,Y,ang+prev[2],Z)
    try:yield
    finally:FRAME=prev
def between(p,q):
    return ((p[0]+q[0])*.5,(p[1]+q[1])*.5,degrees(atan2(q[1]-p[1],q[0]-p[0])),math.dist(p[:2],q[:2]))
def lerp(p,q,t):
    return tuple(a+(b-a)*t for a,b in zip(p,q))
def arc(x,y,r,a,b,n=32):
    return [(x+r*cos(radians(a+(b-a)*i/n)),y+r*sin(radians(a+(b-a)*i/n))) for i in range(n+1)]
def ellipse(x,y,w,d,n=40):
    return [(x+w*.5*cos(i*tau/n),y+d*.5*sin(i*tau/n)) for i in range(n)]
def smooth(ps,detail=5,loop=False):
    result=[]
    pts=([ps[-1]]+ps+ps[:2]) if loop else [ps[0]]+ps+[ps[-1]]
    for i in range(len(pts)-3):
        for j in range(detail):
            t=j/detail
            result.append(tuple(.5*(2*b+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)
                                for a,b,c,d in zip(*pts[i:i+4])))
    if not loop:result.append(ps[-1])
    return result

class MeshBatch:
    """Replace many separate primitives with one editable mesh per trade."""
    def __init__(self,name,bevel=0):
        self.name=name;self.bevel=bevel
        self.v=[];self.f=[];self.m=[];self.slots={};self.smooth=[]
        self.ob=None
    def put(self,verts,faces,mat,sm=False):
        base=len(self.v)
        u,v,a,h=FRAME
        if a:
            c=cos(radians(a));s=sin(radians(a))
            self.v.extend((u+c*x-s*y,v+s*x+c*y,z+h) for x,y,z in verts)
        else:self.v.extend((x+u,y+v,z+h) for x,y,z in verts)
        idx=self.slots.setdefault(mat,len(self.slots))
        for j,f in enumerate(faces):
            if sm and (sm is True or j in sm):self.smooth.append(len(self.f))
            self.f.append(tuple(i+base for i in f))
            self.m.append(idx)
    def finish(self):
        if not self.v:return
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for mat in self.slots:mesh.materials.append(MATS[mat])
        if len(self.slots)>1:mesh.polygons.foreach_set('material_index',self.m)
        for j in self.smooth:mesh.polygons[j].use_smooth=True
        mesh.update()
        self.ob=ob=link_obj(self.name,mesh)
        if self.bevel:
            mod=ob.modifiers.new('细部倒角','BEVEL')
            mod.width=self.bevel;mod.segments=2;mod.limit_method='ANGLE'
            mod.angle_limit=radians(27)
            mod.harden_normals=True
            mod.use_clamp_overlap=True
        self.v.clear();self.f.clear();self.m.clear();self.smooth.clear()
@contextmanager
def batch(name,bevel=0):
    global B
    prev=B;B=MeshBatch(name,bevel)
    try:yield B
    finally:
        B.finish()
        B=prev

CUBE=((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
def box(x,y,z,w,d,h,mat):
    """z is always the lower face."""
    x0=x-w*.5;x1=x+w*.5;y0=y-d*.5;y1=y+d*.5;t=z+h
    B.put([(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z),
           (x0,y0,t),(x1,y0,t),(x1,y1,t),(x0,y1,t)],CUBE,mat)
def area(p):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(p,p[1:]+p[:1]))*.5
def ccw(p):
    p=list(p)
    if p[0]==p[-1]:p=p[:-1]
    return p if area(p)>0 else p[::-1]
def sides(n):
    return [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
def extrude(a,b,mat,sm=False):
    n=len(a)
    B.put(a+b,[tuple(reversed(range(n))),tuple(range(n,n*2))]+sides(n),mat,range(2,n+2) if sm else False)
def pad(p,z,h,mat):
    p=ccw(p)
    if h<=0:
        B.put([(x,y,z) for x,y in p],[tuple(range(len(p)))],mat)
    else:extrude([(x,y,z) for x,y in p],[(x,y,z+h) for x,y in p],mat)
def front(p,y,d,mat):
    """A gable, sign or other outline in the x,z plane."""
    p=ccw(p)
    extrude([(x,y+d*.5,z) for x,z in p],[(x,y-d*.5,z) for x,z in p],mat)
def quad(p,mat):
    B.put(p,[(0,1,2,3)],mat)
def stick(a,b,r,mat,n=8,r2=None,soft=True):
    a=Vector(a);b=Vector(b);t=b-a
    if t.length<.00001:return
    t.normalize()
    i=t.cross(Vector((0,0,1)) if abs(t.z)<.98 else Vector((0,1,0))).normalized()
    j=t.cross(i)
    ring=[cos(k*tau/n)*i+sin(k*tau/n)*j for k in range(n)]
    r2=r if r2 is None else r2
    extrude([a+v*r for v in ring],[b+v*r2 for v in ring],mat,soft)
def post(x,y,z,r,h,mat,n=14,r2=None):
    stick((x,y,z),(x,y,z+h),r,mat,n,r2)
def rod(ps,r,mat,n=8,loop=False):
    for a,b in zip(ps,ps[1:]+(ps[:1] if loop else [])):stick(a,b,r,mat,n)
def beam(p,q,w,h,mat):
    # beam with horizontal width and local perpendicular height
    a=Vector(p);b=Vector(q);v=b-a
    if v.length<.00001:return
    v.normalize()
    u=v.cross(Vector((0,0,1)) if abs(v.z)<.9999 else Vector((1,0,0))).normalized()
    t=v.cross(u)*h*.5;u*=w*.5
    B.put([p+off for p in (a,b) for off in (-u-t,u-t,u+t,-u+t)],CUBE,mat)
def segment(p,q,z,w,h,mat):
    x,y,a,L=between(p,q)
    with at(x,y,a):box(0,0,z,L,w,h,mat)
def ribbon(ps,z,w,mat,h=0.,loop=False):
    # A mitered stroke made of connected strips
    if ps[-1]==ps[0]:ps=ps[:-1];loop=True
    pair=[]
    for i,p in enumerate(ps):
        v=Vector(p)-Vector(ps[i-1]) if i or loop else Vector(ps[1])-Vector(p)
        t=Vector(ps[(i+1)%len(ps)])-Vector(p) if i+1<len(ps) or loop else v.copy()
        v.normalize();t.normalize()
        c=(v+t).normalized()
        n=Vector((-c.y,c.x))*(w*.5/max(.23,c.dot(t)))
        pair.append((Vector(p)-n,Vector(p)+n))
    if loop:pair.append(pair[0])
    for (p,q),(s,t) in zip(pair,pair[1:]):
        if h:pad([p,s,t,q],z,h,mat)
        else:quad([(*p,z),(*s,z),(*t,z),(*q,z)],mat)
def ball(x,y,z,rx,ry,rz,mat,n=12,bands=7,soft=True):
    vs=[(x,y,z-rz)]
    fs=[]
    for j in range(1,bands):
        a=-pi/2+pi*j/bands
        vs.extend((x+rx*cos(i*tau/n)*cos(a),y+ry*sin(i*tau/n)*cos(a),z+rz*sin(a)) for i in range(n))
    vs.append((x,y,z+rz))
    for i in range(n):
        k=(i+1)%n
        fs.append((0,k+1,i+1))
        for j in range(bands-2):
            f=1+n*j;fs.append((f+i,f+k,f+k+n,f+i+n))
        f=1+(bands-2)*n
        fs.append((f+i,f+k,len(vs)-1))
    B.put(vs,fs,mat,soft)
def strip_mesh(rows,mat,sm=False,loop=False,flip=False):
    n=len(rows[0])
    fs=[]
    for t in range(len(rows)-1):
        for k in range(n if loop else n-1):
            a=t*n+k;b=t*n+(k+1)%n
            f=(a,b,b+n,a+n)
            fs.append(f[::-1] if flip else f)
    B.put([p for row in rows for p in row],fs,mat,sm)
def repeat_mesh(ob,name,x,y,z=0,angle=0,scale=(1.,1.,1.)):
    o=link_obj(name,ob.data,xyz(x,y,z),FRAME[2]+angle)
    o.scale=scale
    return o


# ── 饰面与色板 ────────────────────────────────────────────────────────────
def palette():
    for name,h,r in [
       ('ivory','F4EFE0',.53),('chalk','FAF9F0',.62),('rouge','BF101F',.57),('bud','F13527',.68),('stone','D4C9B4',.74),
       ('joint','968E82',.75),('flint','78777A',.61),('ledge','ECE2D1',.6),
       ('redwall','A45750',.62),('rose','CB8476',.57),('peach','E3B49F',.65),
       ('salmon','D6948D',.56),('clay','BD7763',.62),('milk','F6E2CF',.57),
       ('night','222C35',.63),('shadow','34434A',.7),('steel','526575',.38),
       ('aqua','6DA5A7',.24),('spruce','33585B',.5),('maroon','884629',.5),
       ('sign','752628',.61),('dusk','364958',.61),('grout','CEC2AC',.55),
       ('petal','DB2431',.55),('blossom','FB5E4B',.63),('lemon','FFE6A4',.61),
       ('flag','E21923',.54),('stars','FFCE34',.58),('lacquer','75301F',.42),
       ('blue','347EAF',.432),('blueRib','82BCD9',.44),('fine','F4F2DB',.47),
       ('pitchWhite','EFF0D4',.57),('orange','F48643',.48),('sun','FFCD58',.43),
       ('rib','AD533D',.69),('ink','44392F',.6),('greenFrame','315A51',.44),
       ('bamboo','8A904A',.74),('bark','69503B',.86),('twigs','80634A',.83),
       ('stoneRed','B98272',.78),('lawntrim','A2AB68',.74),
       ('tiles','DEB3A0',.68),('net','DBE4D7',.52),('charcoal','29353A',.56),
       ('seal','942E6E',.53),('goldstone','BA9564',.7),('obsidian','253236',.63),
       ('caster','AAAB9D',.62),('bronze','886C47',.43),('tileside','AD6355',.73),
       ('whiteLine','F4F0DE',.58),('copper','BD7350',.52),('pearl','DFE5E3',.48)]:
        enamel(name,h,r)
    for name,h,g in [('concrete','C3BEB1',.15),('slab','BFB9A9',.18),
        ('gravel','AFAEA3',.22),('ash','868782',.19),('asphalt','646E6F',.18),
        ('mall','A49F96',.19),('base','D1C7B8',.09),('backdrop','D7DEDF',.02),
        ('warmroof','D5CDBA',.21),('roof','8B9594',.29),('darkroof','566368',.22),
        ('tile','A84430',.32),('scarlet','CA5F39',.219),('slate','575859',.27),
        ('soil','69533D',.32),('rubber','A64233',.235),('rubber2','B84B3C',.175),
        ('court','43867C',.2),('courtD','357871',.22),('coral','DB6950',.18),
        ('wood','A56742',.23),('plaster','FAF0D8',.06),('gate','EEE4CB',.06),
        ('brickPier','A76552',.18),('steps','BAB6AB',.17)]:
        enamel(name,h,.72,noise=4 if name!='backdrop' else .01,grain=g)
    for name,h in [('field','376F42'),('field2','427D48'),('vine','596E38'),('lawn','91A65C'),
                   ('moss','728943'),('olive','617643'),('shade','324D32'),('turf','899D54'),
                   ('grass','A0AE63'),('berries','683242'),('hedge','405B2E'),('hedgeL','577631')]:
        enamel(name,h,.82,noise=21.45 if name.startswith('hedge') else 1.32,grain=.655 if name.startswith('hedge') else .26,shine=.13)
    for j,h in enumerate(['214834','30573A','486A3E','64863E','52814A','7F9940','92AA4A',
                           '335E3B','3C7550','688C46','557A38','A7B859','B6B34C','D19940',
                           'A95632','754334','8B3F35','B86140','325A45','28503D','486C4A',
                           '738F50','9EAF68','AA8C3D','6A893D','8BA14D','336047','3A7549']):
        enamel('leaf%02d'%j,h,.79,shine=.13,glow=.058)
    enamel('bronzeGold','F1B846',.23,.76,glow=.045)
    enamel('gold','FFD155',.159,.765,glow=.108)
    enamel('edgeGold','B98431',.215,.743)
    enamel('litGold','FFE59D',.142,.841,glow=.084)
    enamel('aluminium','C8D0CD',.29,.56)
    enamel('iron','395058',.30,.46)
    enamel('light','FFF2CE',.38,glow=.8)
    enamel('display','A92424',.47,glow=.06)
    for i,h in enumerate(('395360','456675','567684','698B94','2C4551','36515C','7A969E','355765','96ADB0','3D6069','58747B')):
        enamel('g%d'%i,h,.133,.389,glow=.055)
    enamel('skyglass','65969C',.141,.483)
    enamel('gardenGlass','86A69F',.285,.237,glow=.033)
    enamel('paving','DBD3C4',.691,grain=.042,masonry=(.894,.894,.0046,'BDB4A5',0.,'floor'))
    enamel('oldBrick','636B78',.78,grain=.37,masonry=(.265,.089,.0045,'A5A7A9',.5))
    enamel('oldEdge','505A67',.74,grain=.31,masonry=(.22,.078,.004,'8A9095',.5))
    enamel('newBrick','CE9285',.65,grain=.12,masonry=(.205,.075,.0025,'E3BFB0',.5))
    enamel('mosaic','DFABA2',.55,grain=.085,masonry=(.132,.132,.0028,'C99587',0.))
    enamel('gymBrick','C98B86',.57,grain=.1,masonry=(.136,.136,.003,'A8746F',0.))
    enamel('gymWhite','F4E7D5',.56,grain=.08,masonry=(.136,.136,.003,'D1C7B8',0.))
    enamel('stripe','E6DDC9',.6,grain=.045,masonry=(.442,.083,.0032,'B9AEA0',.5))
    enamel('panel','D8D6CA',.48,.1,grain=.05,masonry=(1.25,.68,.009,'9D9D94',0.))
    enamel('endBrick','B66D68',.61,grain=.1,masonry=(.205,.075,.0025,'B47764',.5))
    enamel('roofbrick','B85336',.68,grain=.16,masonry=(.20,.25,.01,'913C26',.5))
    enamel('tileGrey','AFAFA5',.62,grain=.09,masonry=(.36,.18,.006,'BDBCB7',.5))
    enamel('timber','A2653C',.56,noise=6.5,grain=.26)

def glass():
    return rng.choice(['g1','g4','g5','g2','g7','g0','g9','g10','g1','g3','g5'])


# ── 匾额。逐笔模拟提按，坐标为百分格中的横、纵、笔宽，落笔朝下。 ──
INK={
'江':[
 '10 14 3,21 17 11,26 23 8,22 27 1','4 36 3,14 40 11,19 46 7,17 48 1',
 '31 42 1,20 65 5,10 84 13,10 89 7,30 65 1',
 '38 34 2,46 35 8,71 28 10,82 28 6,75 32 1',
 '57 34 3,63 39 10,60 56 9,56 78 5',
 '25 84 3,35 83 10,60 78 9,84 75 11,97 80 3,84 81 1'],
'苏':[
 '5 26 3,14 26 8,39 21 7,80 16 10,93 19 3',
 '26 11 3,33 16 10,35 33 6,38 40 1','63 4 3,70 9 10,64 23 8,55 33 1',
 '20 50 3,27 51 8,54 43 7,71 41 11,67 58 8,57 81 10,49 90 12,38 76 1',
 '44 29 2,50 36 9,40 59 9,25 80 6,5 93 1',
 '20 57 2,16 68 10,10 71 4','74 52 1,85 58 8,94 68 9,93 72 2'],
'省':[
 '41 5 3,51 8 9,50 28 8,45 32 6,37 26 1',
 '28 15 2,30 20 9,14 34 2','66 11 2,78 17 9,84 25 4',
 '62 21 1,66 25 10,51 37 6,28 48 7,3 55 1',
 '29 48 4,32 55 8,32 85 8,34 94 3',
 '32 50 2,59 43 7,75 43 10,73 63 9,71 85 11,66 93 4,62 85 1',
 '34 61 2,52 56 7,63 57 2','34 73 2,54 68 7,64 69 2',
 '32 86 2,53 82 7,70 82 6'],
'姜':[
 '27 6 2,37 11 9,40 16 2','59 4 3,66 7 9,52 21 1',
 '15 24 2,23 25 7,67 18 7,79 20 1','47 21 4,51 26 8,47 44 5',
 '24 36 1,38 34 7,71 30 3','9 49 2,19 49 8,64 43 7,83 42 8,91 45 2',
 '44 44 2,44 49 8,30 68 6,48 72 5,69 81 8,82 92 9,86 94 2',
 '65 54 2,65 60 8,50 77 7,22 89 5,8 91 1',
 '3 65 3,14 65 7,52 59 6,81 55 8,97 57 2'],
'堰':[
 '5 41 2,13 41 9,30 34 4','13 16 2,20 20 9,17 66 7','4 77 3,11 77 11,29 61 2',
 '28 16 2,35 17 7,71 10 7,90 11 3',
 '32 17 3,34 27 7,30 84 10,40 88 6,78 84 10,96 88 2',
 '44 26 5,45 45 6','44 26 2,70 21 7,78 23 8,75 41 5',
 '46 34 1,66 31 5','45 44 2,73 39 5',
 '55 44 5,49 64 5,64 67 5,80 76 6','70 48 2,72 53 6,59 68 6,40 78 1',
 '37 57 2,45 57 7,81 50 6,88 52 1'],
'中':[
 '11 28 2,18 33 9,22 65 10,23 69 1',
 '20 33 2,62 25 7,85 24 11,81 37 10,75 58 8',
 '22 61 3,50 56 9,80 54 6','42 5 2,52 10 12,50 35 10,48 78 8,46 97 1'],
'学':[
 '19 14 2,27 22 10,28 27 2','39 7 2,48 14 11,48 22 3','70 5 2,76 9 10,58 29 1',
 '13 29 2,11 41 10,6 47 4','15 36 2,46 31 8,85 28 10,90 33 10,78 43 1',
 '28 47 1,34 48 7,63 43 8,52 56 4,45 56 2',
 '42 55 1,52 61 8,52 80 8,45 93 10,31 81 1',
 '10 69 2,19 70 9,53 64 7,82 61 10,95 65 2'],
'五':[
 '16 16 3,24 17 9,65 12 9,83 15 4','45 16 3,49 22 10,37 54 8,26 84 9',
 '20 49 3,29 50 8,66 42 9,75 46 11,67 80 9',
 '5 87 3,15 88 9,53 82 10,82 82 11,95 86 4'],
'四':[
 '8 17 4,15 21 9,18 76 11,19 87 5','16 21 3,60 17 8,87 18 11,85 46 9,82 79 11,80 87 3',
 '36 21 5,39 28 9,36 50 8,22 66 2','56 20 5,59 24 9,57 51 7,61 57 9,78 58 6',
 '19 81 5,49 77 9,82 77 9'],
'堂':[
 '14 12 2,26 18 9,29 24 2','43 4 3,51 8 10,50 27 7','73 8 4,78 12 8,63 24 1',
 '14 25 2,12 36 9,7 41 7','17 30 3,52 26 7,85 24 10,89 28 9,78 38 2',
 '29 38 5,33 55 7','32 39 3,69 35 8,66 51 8','33 54 3,68 50 7',
 '46 53 4,50 59 9,49 85 8','20 71 2,30 71 8,73 65 8,81 66 3','6 88 3,20 90 10,73 84 9,92 87 5'],
'体':[
 '28 6 2,32 12 9,18 34 8,3 49 1','22 33 5,24 45 9,20 88 7,20 94 2',
 '34 35 2,40 36 8,80 29 9,94 30 2','53 7 3,61 12 10,58 80 8,56 95 2',
 '57 34 4,46 54 7,29 72 2','61 35 3,75 51 8,90 66 10,97 67 2','42 72 2,50 72 7,76 68 5'],
'育':[
 '40 5 2,51 9 11,56 16 3','5 25 3,17 26 9,80 17 9,94 19 3','41 24 6,26 40 8,73 35 5',
 '62 26 1,74 31 8,82 40 7','29 49 5,30 59 9,27 89 7,25 95 2',
 '31 50 3,56 46 7,73 46 9,70 84 9,66 93 9,55 82 1',
 '32 61 2,57 56 7,65 57 1','31 74 2,55 69 6,65 70 2'],
'馆':[
 '21 6 2,25 11 9,14 33 8,3 44 1','19 28 2,36 23 8,33 30 5,26 39 1',
 '18 41 3,23 46 9,18 82 9,38 67 2','56 5 2,66 10 11,68 17 2',
 '44 20 2,42 30 9,38 36 2','46 23 2,86 19 10,90 23 7,81 31 2',
 '46 35 4,49 41 8,46 87 8,47 94 2','50 37 2,77 32 9,74 47 7','49 51 3,76 47 6',
 '49 65 2,82 59 8,80 82 9,78 90 3','47 86 2,80 81 7']
}
def relief_char(ch,x,y,z,size,th=.066,col='gold',style=1):
    """Each stroke is a tapered solid ribbon with a shadow return."""
    for j,path in enumerate(INK[ch]):
        knots=[tuple(map(float,k.split())) for k in path.split(',')]
        coords=smooth(knots,5)
        def outline(extra):
            left=[];right=[]
            for i,(px,py,pw) in enumerate(coords):
                prev=coords[max(0,i-1)];nex=coords[min(i+1,len(coords)-1)]
                ang=atan2(nex[1]-prev[1],nex[0]-prev[0])
                w=(max(1,pw)*style*.45+extra)
                cx=px-50+(50-py)*.024
                cz=50-py
                left.append((x+(cx+sin(ang)*w)*size/100,z+(cz+cos(ang)*w)*size/100))
                right.append((x+(cx-sin(ang)*w)*size/100,z+(cz-cos(ang)*w)*size/100))
            return left+right[::-1]
        depth=min(.00069,th*.0125)*j
        bright=col in ('gold','bronzeGold')
        def edge(delta,h):
            return [(u,y-th*h-depth,v) for u,v in ccw(outline(delta))]
        # Fold the visible face onto shallow chamfers, catching a thin glint
        # even when the camera sees the inscription head-on.
        extrude(edge(.379,.001),edge(.379,.759),'edgeGold' if bright else 'ink')
        extrude(edge(.375,.758),edge(-.196,.983),col)
        strip_mesh([edge(.348,.77),edge(.208,.87)],'litGold' if bright else col,True,True)
        stroke=ccw(outline(-.196))
        left,right=stroke[:len(coords)],stroke[len(coords):][::-1]
        face=[[(*a[:1],y-th*.986-depth,a[1]),
               ((a[0]+b[0])*.5,y-th*1.037-depth,(a[1]+b[1])*.5),
               (*b[:1],y-th*.986-depth,b[1])] for a,b in zip(left,right)]
        strip_mesh(face,col,True,False,True)
def letters(s,x,y,z,size,step=1.07,vertical=False,th=.064,col='gold',style=1):
    for i,ch in enumerate(s):
        d=(i-(len(s)-1)*.5)*size*step
        relief_char(ch,x+(0 if vertical else d),y,z-(d if vertical else 0),size,th,col,style)

def flag(x,y,z,h,w,ang=0):
    """Five stars are projected onto the same gently waving mesh as the silk."""
    with at(x,y,ang,z):
        post(0,0,0,.09,h,'aluminium',16,.046)
        ball(0,0,h+.035,.105,.105,.115,'bronzeGold')
        hh=w*2/3
        def pos(u,v):
            return (.055+w*u, w*u*(.072*sin(u*9.8-v*2)+.028*sin(20*u+v*3)),
                    h-.12-hh*v-w*(.12*u+.037*u*sin(u*7.+v*2.)))
        rows=[[pos(i/42,j/16) for i in range(43)] for j in range(17)]
        strip_mesh(rows,'flag',True)
        for i,(gx,gy,r) in enumerate([(5,5,3),(10,2,1),(12,4,1),(12,7,1),(10,9,1)]):
            A=atan2(5-gy,5-gx) if i else -pi/2
            for delta in [-.008,.008]:
                def fv(X,Y):
                    xx,yy,zz=pos(X/30,Y/20)
                    return xx,yy+delta,zz
                pts=[fv(gx,gy)]+[fv(gx+r*(.382 if j%2 else 1)*cos(A+j*pi/5),
                                    gy+r*(.382 if j%2 else 1)*sin(A+j*pi/5)) for j in range(10)]
                B.put(pts,[(0,j+1,(j+1)%10+1) for j in range(10)],'stars')


# ── 门窗、栏杆和华盖 ────────────────────────────────────────────────────────
def fen(x,y,z,w,h,n=3,trim='ivory',pane=None,head=.28,sill=True,depth=.11,casing=.083):
    """Glazing faces local -Y. y is the outer plaster surface."""
    d=depth
    t=casing
    box(x,y-.02,z-.025,w+.09,.052,h+.05,'shadow')
    box(x,y-.053,z,w,.052,h,pane or glass())
    for X in (x-w*.5,x+w*.5):box(X,y-d*.51-.014,z,t,d,h,trim)
    for Z in (z,z+h):box(x,y-d*.51-.014,Z-t*.5,w+.03,d,t,trim)
    for j in range(1,n):
        X=x-w*.5+w*j/n
        box(X,y-d*.48-.04,z,t*.62,d*.76,h,trim)
    if head:box(x,y-d*.47-.039,z+h*(1-head),w,d*.78,t*.7,trim)
    if sill:box(x,y-d*.64,z-.12,w+.32,d+.21,.115,'ledge')
def entry(x,y,z,w,h,n=4,trim='iron'):
    fen(x,y,z,w,h,n,trim,'g4',.21,False,.16,.115)
    box(x,y-.158,z+.22,w,.07,.12,trim)
    box(x,y-.161,z+h*.44,w,.07,.058,'aluminium')
    for i in range(1,n,2):
        x0=x-w*.5+w*i/n
        for k in (-.11,.11):stick((x0+k,y-.248,z+.87),(x0+k,y-.248,z+1.53),.025,'bronzeGold',8)
def rail(x,y,z,w,h=.97,space=1.45,mat='aluminium',bars=2,square=False):
    n=max(1,round(w/space))
    for j in range(n+1):
        X=x-w*.5+j*w/n
        if square:box(X,y,z,.055,.055,h,mat)
        else:post(X,y,z,.033,h,mat,7)
    for j in range(bars+1):
        a=z+h*(1-.68*j/max(bars,1))
        stick((x-w*.5,y,a),(x+w*.5,y,a),.04 if j==0 else .018,mat,8)
def steps(x,y,z,w,d,h,n,mat='steps',trim='ivory',wall=False):
    # rises in the direction of local +Y
    for i in range(n):
        t=i*d/n
        box(x,y+t+d/n*.5,z-.183,w,d/n+.005,h*(i+1)/n+.183,mat)
        if trim:box(x,y+t+.018,z+h*(i+1)/n-.032,w+.02,.087,.034,trim)
    if wall:
        for k in [-1,1]:
            with at(x+k*(w*.5+.13),y,90):
                front([(-.16,z-.183),(d,z-.183),(d,z+h+.74),(-.16,z+.74)],0,.26,'milk')
                beam((-.16,0,z+.74),(d,0,z+h+.74),.34,.095,'chalk')
def finned_unit(x,y,z,w=1):
    # Sun shades and outdoor compressor rack
    box(x,y-.28,z,w,.54,.65,'pearl')
    box(x,y-.56,z+.06,w*.82,.035,.51,'flint')
    for i in range(4):box(x,y-.6,z+.135+.108*i,w*.86,.039,.031,'aluminium')
    for i in [-.31,.31]:box(x+w*i,y-.305,z-.07,.065,.67,.071,'iron')
def roof_unit(x,y,z,w,d,h):
    box(x,y,z,w,d,h,'caster')
    for X in (-w*.38,w*.38):
        box(x+X,y,z,.24,d+.24,.36,'concrete')
    box(x,y,z+h,w+.08,d+.08,.1,'chalk')
    for k in [-1,1]:
        post(x+k*w*.245,y,z+h+.1,min(d*.34,w*.212),.125,'steel',16)
        post(x+k*w*.245,y,z+h+.225,min(d*.29,w*.187),.055,'night',16)
        for a in range(3):
            with at(x+k*w*.245,y,a*60):box(0,0,z+h+.29,min(d*.62,w*.39),.053,.035,'caster')
def parapet(w,d,z,height=.84,mat='ivory',railings=False):
    box(0,0,z-.14,w+.56,d+.56,.24,mat)
    box(0,0,z+.10,w-.08,d-.08,.055,'roof')
    for sign in [-1,1]:
        box(0,sign*(d/2+.03),z,w+.3,.24,height,mat)
        box(sign*(w/2+.03),0,z,.24,d,height,mat)
        box(0,sign*(d/2+.03),z+height,w+.44,.37,.086,'ledge')
        box(sign*(w/2+.03),0,z+height,.37,d,.086,'ledge')
        if railings:rail(0,sign*(d/2+.03),z+height,w,.56,2.1,'aluminium',1)
def railing_ring(x,y,z,r,h=1,n=24):
    p=arc(x,y,r,0,360,n)
    for X,Y in p[:-1]:post(X,Y,z,.035,h,'aluminium',6)
    for H in [h,h*.63]:rod([(X,Y,z+H) for X,Y in p],.035,'aluminium',7)
def slab_wall(x,y,z,w,d,h,mat):
    box(x,y,z,w,d,h,mat)
    box(x,y,z,w+.13,d+.13,.28,'flint')
    box(x,y,z+h-.25,w+.22,d+.22,.25,'ivory')
def pyramid(x,y,z,w,d,h,mat,frame):
    v=[(x+k*w/2,y+l*d/2,z) for k,l in ((-1,-1),(1,-1),(1,1),(-1,1))]
    top=(x,y,z+h)
    B.put(v+[top],[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)],mat)
    for p in v:stick(p,top,.055,frame,7)
    rod(v,.065,frame,7,True)
    for k in range(4):
        stick(lerp(v[k],v[(k+1)%4],.5),top,.033,frame,6)
def round_hole(wallWidth,y,z,height,r,face='endBrick',edge='milk'):
    """Ring from a square exterior boundary to a circular window opening."""
    rings=[]
    for t in [0.,.33]:
        outer=[];inner=[]
        for i in range(32):
            a=tau*i/32
            u,v=cos(a),sin(a)
            p=.5/max(abs(u),abs(v))
            outer.append((wallWidth*u*p,y+t,z+height*v*p))
            inner.append((r*u,y+t,z+r*v))
        strip_mesh([inner,outer],face,False,True,not t)
        rings.append(inner)
    strip_mesh(rings,edge,True,True,True)
    a=arc(0,z,r+.034,0,360,32)
    rod([(x,y-.02,h) for x,h in a],.056,edge,7)
def arch(x,y,z,w,h,rise,depth,mat='peach',mould='ivory'):
    # Segmental arch whose soffit is open underneath
    a=[(x-w/2+w*j/18,z+rise*(1-(j/9-1)**2)) for j in range(19)]
    front(a+[(x+w/2,z+h),(x-w/2,z+h)],y,depth,mat)
    for p,q in zip(a,a[1:]):
        beam((p[0],y-depth/2-.012,p[1]),(q[0],y-depth/2-.012,q[1]),.115,.115,mould)


# ── 树木。枝条分级、树冠簇与独立叶片。同一株系共享网格。 ──────────────
NURSERY={}
VEG=[]
SEED=random.Random(541952)
def leaf(k):return 'leaf%02d'%k
def crown(x,y,z,rx,ry,rz,colors,n=8,ring=5,detail=10,grove=False):
    """A central mass, radial twigs and alternating leaf rosettes.
    Shared prototypes keep this relatively high detail affordable."""
    if CAPTURE is not None:CAPTURE['crowns'].append((x,y,z,rx,ry,rz,colors))
    R=SEED
    center=Vector((x,y,z))
    def radiate(a,b):
        return Vector((rx*cos(a)*cos(b),ry*sin(a)*cos(b),rz*sin(b)))
    foliage=[[],[],[]]
    # vary each tuft without making all trees a single ball
    sc=R.uniform(.424,.532)
    ball(x,y,z,rx*sc,ry*sc,rz*sc,leaf(colors[0]),6,4,True)
    N=min(30,max(6,round(detail*.61)))
    small=ry<.76
    phase=R.random()*tau
    for i in range(N):
        a=phase+i*2.39996+R.uniform(-.21,.21)
        b=math.asin((i+.54)/N*1.93-.953)
        radial=radiate(a,b)
        reach=R.uniform(.72,1.141)
        pt=center+radial*reach
        s=min(rx,ry,.991)*R.uniform(.124,.211)
        slot=1 if R.random()<.65 else (0 if b<0.24 else 2)
        mid=lerp(center,pt,.873)
        if detail>20:
            stick(center+.485*radial,pt,min(.012,s*.062),'twigs',4,.006,False)
        # core hidden under sprays, stops isolated leaves floating in space
        if i%4==1 or detail<15:
            ball(*mid,s*1.246,s*1.212,min(rz*.331,s*1.315),leaf(colors[slot]),5,3,True)
        spin=R.random()*tau
        for k in range(14 if not small else 10):
            r=spin+2.39998*k
            t=R.uniform(-.294,.639)
            length=s*R.uniform(1.189,1.902)
            stem=pt-radial*(.374*(k/12))
            axis=Vector((cos(r),sin(r),t))
            normal=Vector((-sin(r),cos(r),R.uniform(-.672,.672)))
            half=normal*(length*R.uniform(.236,.444))
            p=stem+axis*(length*.478)
            p.z+=R.uniform(.06,.26)*length
            q=stem+axis*length
            q.z-=R.uniform(.05,.31)*length
            tone=R.choice((slot,1,1,2,2) if b>0 else (0,1,1,slot,2))
            foliage[tone].extend((stem,p-half,q,p+half))
    for i,v in enumerate(foliage):
        if v:B.put(v,[tuple(range(j,j+4)) for j in range(0,len(v),4)],leaf(colors[i]))
def branch(ps,rs):
    if CAPTURE is not None:CAPTURE['branches'].append((ps,rs))
    for i,(a,b) in enumerate(zip(ps,ps[1:])):
        stick(a,b,rs[i],'bark' if rs[i]>.085 else 'twigs',7,rs[i+1])
def broad(colors,slim=False):
    R=SEED
    D=.74 if slim else 1.
    branch([(0,0,-.24),(-.04,.06,1.37),(.02,-.04,2.65),(.18,.04,4.4),(.21,.1,6.95)],[.249,.158,.144,.105,.036])
    for i in range(5):
        a=i*2.4
        stick((.02,0,.57),(.412*cos(a),.412*sin(a),-.01),.102,'bark',7,.026)
    for i in range(13):
        a=i*2.39996+R.random()*.42
        L=(2.22-.063*i)*D*R.uniform(.86,1.18)
        h=4.18+i*.265+R.uniform(-.28,.24)
        root=(.03,0,2.+i*.18)
        elbow=(L*.52*cos(a+.18),L*.52*sin(a+.18),h-1.15)
        p=(L*cos(a),L*sin(a),h)
        branch([root,elbow,p],[.113 if i<6 else .08,.071,.02])
        for j in range(3):
            angle=a+(j-1)*1.45
            w=R.uniform(.72,1.13)*D
            pos=(p[0]+cos(angle)*w*.52,p[1]+sin(angle)*w*.55,h+.35*R.uniform(-1.,1.))
            stick(elbow,pos,.036,'twigs',5,.014)
            crown(*pos,w,w*R.uniform(.8,1.2),R.uniform(.9,1.23),colors,7,5,36,True)
    crown(0,0,7.55,1.45*D,1.39*D,1.19,colors,9,6,45,True)
    crown(.25,.12,5.6,2.17*D,2.15*D,2.03,colors,9,6,49,True)
def cedar(colors):
    # Tiered, down-swept sprays. Each secondary branch has a slightly
    # different bend, pitch, droop and alternating ranks of lateral leaves.
    R=SEED
    post(0,0,-.32,.185,10.424,'bark',9,.022)
    for j in range(17):
        z=1.231+j*.531
        length=2.384*(1-j/18)**.819
        n=11-j//5
        for i in range(n):
            a=tau*i/n+j*.833+R.uniform(-.113,.113)
            d=length*R.uniform(.739,1.138)
            def tip(t):
                b=a+.104*sin(t*4.37+j)
                return Vector((cos(b)*t*d,sin(b)*t*d,
                       z+.061*math.sin(i*2.59)+(.39*t*t-.596*t+.18*sin(t*3.67))*d+.36*t*j/17))
            normal=Vector((-sin(a),cos(a),0))
            tangent=Vector((cos(a),sin(a),0))
            if j<12:
                for t in (0,.44):
                    stick(tip(t),tip(t+.44),.039-.041*t,'twigs' if j>7 else 'bark',5,.018-.022*t)
            for side in (-1,1):
                rows=[]
                for k in range(9):
                    t=k/8
                    C=tip(t)
                    w=side*(.115+.332*d)*(1-t**1.542)*R.uniform(.652,1.14)
                    Q=C+normal*w+tangent*abs(w)*.528
                    Q.z-=abs(w)*R.uniform(.12,.54)
                    Q.z+=.072*sin(2.4*k+j)
                    rows.append([C+Vector((0,0,.099)),Q])
                    slope=tangent*(.079+.157*d)+Vector((0,0,.073))
                    T=C+normal*(w*.376)+slope
                    for l in range(4):
                        u=.032+l*.217
                        origin=C.lerp(Q,u)
                        q=T.lerp(Q+slope*.651,u)+normal*side*R.uniform(.009,.171)
                        q.z+=R.uniform(-.18,.136)
                        p=origin.lerp(q,.61)+Vector((0,0,.046))
                        v=normal*(.039+.027*d)
                        quad([origin,p-v,q,p+v],leaf(R.choice((colors[0],colors[1],colors[1],colors[2]))))
                strip_mesh(rows,leaf(colors[(j+i+side)%2]),True,False,side>0)
    for t in range(7):
        a=t*2.4
        p=(.037*cos(a),.037*sin(a),9.26+t*.159)
        crown(*p,.37-.038*t,.37-.036*t,.39,colors,6,4,14)

def bonsai(sign):
    # Layered Japanese white pines at 五四堂
    R=SEED
    a=(-.45*sign,0,0);b=(0,0,.96);c=(sign*.65,.1,1.49);d=(sign*.59,.16,2.16)
    e=(sign*.18,.19,2.82);f=(sign*.30,.23,3.35)
    branch([a,b,c,d,e,f],[.235,.189,.16,.128,.086,.045])
    for j in range(11):
        r=2.4*j+sign*.33
        root=[b,b,c,c,c,d,d,d,e,e,f][j]
        radius=(1.66-.079*j)*R.uniform(.88,1.28)
        p=(cos(r)*radius*1.32,sin(r)*radius*.8,1.2+j*.208)
        elbow=lerp(root,p,.53)
        branch([root,(elbow[0],elbow[1],elbow[2]-.12),p],[.11,.082,.036])
        for k in range(6):
            A=r+k*2.38
            q=(p[0]+cos(A)*.54,p[1]+sin(A)*.44,p[2]+R.uniform(.15,.46))
            stick(p,q,.036,'bark',6,.008)
            crown(*q,R.uniform(.36,.62),.404,R.uniform(.112,.225),(19,18,20) if j%3 else (0,1,20),9,5,48,True)
def nursery():
    global LEVEL,CAPTURE
    prev=LEVEL
    # Mesh prototypes are constructed once and reused on ordinary mesh objects.
    specs={'香樟':[(0,7,2),(1,2,9),(7,4,9),(0,26,8),(1,10,3),(2,24,5)],
           '榉树':[(2,3,5),(3,5,6),(4,9,11),(5,6,11),(1,4,6)],
           '银杏':[(5,12,11),(23,13,12),(9,5,12)],
           '红枫':[(15,16,17),(16,14,13)],'雪松':[(19,18,20),(0,7,18)],
           '灌丛':[(1,2,3),(2,9,6),(15,16,17),(9,5,11),(0,7,8)]}
    for kind,schemes in specs.items():
        NURSERY[kind]=[]
        for j,colors in enumerate(schemes):
            CAPTURE={'branches':[],'crowns':[]}
            with batch('%s %02d · 共享枝叶'%(kind,j+1)) as bb:
                if kind=='雪松':cedar(colors)
                elif kind=='灌丛':
                    crown(0,0,.62,.98,1,.76,colors,11,6,78,True)
                    for k in range(6):
                        crown(.66*cos(k),.66*sin(k),.72,.48,.48,.47,colors,7,4,32,True)
                else:broad(colors,kind=='银杏')
            mesh=bb.ob.data
            LIGHT_TREES[mesh]=(kind,colors,CAPTURE,j)
            CAPTURE=None
            NURSERY[kind].append(mesh)
            bpy.data.objects.remove(bb.ob,do_unlink=True)
    LEVEL=prev
    SEED.seed(311016)
def clear_walks(x,y,s,kind):
    # Keep clear of the track, terrace, pavilion and paths, on the inside
    # of the tapered west boundary. Restrict the search to nearby edges.
    gap=.32+min(s,1.3)*(.75 if kind=='灌丛' else .433)
    nearby=[(u,v,w) for u,v,w in PARK_ROUTES if abs(x-u)<16 and abs(y-v)<16]
    def allowed(X,Y):
        for a,b in zip(SIDE[3:],SIDE[4:]+[STREET[0]]):
            if (b[1]-.1)<=Y<=a[1]+.1:
                wall=a[0]+(b[0]-a[0])*(Y-a[1])/(b[1]-a[1])
                if X<wall+1.492:return False
        if X>-7.71 or Y>84.072 or Y<-.13:return False
        if hypot(X+54.41,Y+29.125)<48.856:return False
        if hypot(X+68.917,Y-52.19)<5.641:return False
        d=hypot((X+34.986)*.855,Y-56.631)
        if d<8.46:return False
        return all((X-u)**2+(Y-v)**2>(w+gap)**2 for u,v,w in nearby)
    if allowed(x,y):return x,y
    for j in range(1,29):
        r=.426*j
        for k in range(15):
            a=k*2.4+j*.39
            X=x+r*cos(a);Y=y+r*sin(a)
            if allowed(X,Y):return X,Y
    return x,y
def tree(x,y,s=1.,kind=None,z=.13,slim=1.,variant=None):
    if PARENT is None and not FRAME[2]:
        X,Y,Z=xyz(x,y,z)
        # Keep all stems, including low bushes, clear of the running surface.
        dx=X+54.41
        cy=max(-113.515,min(Y,-29.125))
        dist=hypot(dx,Y-cy)
        if dist<48.64 and -170<Y<24:
            a0=49.49/max(dist,.1)-1.
            x+=dx*a0
            y+=(Y-cy)*a0
        if PARK_ROUTES and -116<x<-8.2 and 1.2<y<86 and z<.24:
            x,y=clear_walks(x,y,s,kind)
    a=rng.random()*360
    kind=kind or rng.choice(['香樟','榉树','香樟'])
    ar=NURSERY[kind];data=rng.choice(ar) if variant is None else ar[variant%len(ar)]
    p=xyz(x,y,z)
    ob=link_obj(kind,data,p,a)
    ob.scale=(s*slim*rng.uniform(.89,1.06),s*slim*rng.uniform(.9,1.07),s*rng.uniform(.92,1.08))
    VEG.append(ob)
    return ob
def shrub(x,y,r=1,z=.14,i=None):
    return tree(x,y,r,'灌丛',z,variant=i)
def hedge(x,y,w,d,h=.72,z=.14,col='hedge'):
    # A dark clipped mass with individually tilted leaves on its outside.
    R=SEED
    box(x,y,z,w-.04,d-.04,h-.042,col)
    is_red=col=='berries'
    tones=(15,15,16) if is_red else ((2,3,24,10) if col=='hedge' else (9,5,10,24))
    sidesum=w+d
    for i in range(max(22,int(9*w*d+12*sidesum))):
        t=R.random()
        X=R.uniform(-.496,.496)*w
        Y=R.uniform(-.496,.496)*d
        Z=z+h-.058
        s=R.choice((-1,1))
        normal=Vector((0,0,1))
        if t<.515:
            Z=z+(h-.049)*R.uniform(.16,1.)
            if R.random()<w/sidesum:Y=s*d*.49;normal=Vector((0,s,0))
            else:X=s*w*.49;normal=Vector((s,0,0))
        p=Vector((x+X,y+Y,Z))
        for j in range(5):
            a=2.4*j+R.uniform(-.47,.47)
            v=Vector((cos(a),sin(a),R.uniform(-.32,.89)))
            length=R.uniform(.057,.172)
            q=p+(v+normal*.61)*length
            side=Vector((-sin(a),cos(a),R.uniform(-.47,.47)))*length*.38
            ctr=p.lerp(q,.497)+normal*.021
            quad([p,ctr-side,q,ctr+side],leaf(R.choice(tones)))

def flowerbed(x,y,z,w,d,density=19):
    R=SEED
    box(x,y,z,w,d,.101,'soil')
    box(x,y,z+.099,w-.084,d-.064,.103,'hedge')
    for i in range(int(w*d*density*1.441)):
        X=x+R.uniform(-.492,.492)*w;Y=y+R.uniform(-.474,.478)*d
        h=R.uniform(.138,.352)+.085*((Y-y)/d)
        base=Vector((X,Y,z+.148))
        tip=base+Vector((R.uniform(-.079,.079),R.uniform(-.056,.056),h))
        stick(base,tip,.0084,'vine',4,.0052)
        for k in range(7):
            a=k*2.4+X+Y
            p=base.lerp(tip,.063*k)
            axis=Vector((cos(a),sin(a),.67))*R.uniform(.07,.176)
            v=Vector((-sin(a),cos(a),R.uniform(-.75,.75)))*.046
            q=p+axis*.62+Vector((0,0,.028))
            quad([p,q-v,p+axis,q+v],leaf(R.choice((0,2,3,4,7))))
        red=R.choice(['rouge','petal','petal','bud'])
        for k in range(4):
            a=k*2.39+i*2.4
            r=.055-.0063*k
            delta=Vector((r*cos(a),r*sin(a),.047*k))
            c=tip+delta*.671
            ball(*c,r*1.16,r,r*.989,red if k<3 else 'bud',5,3,True)
            if k<2:
                for j in range(3):
                    b=a+j*2.0944
                    v=Vector((cos(b)*.034,sin(b)*.034,.035))
                    side=Vector((-sin(b)*.033,cos(b)*.033,.009))
                    quad([c,c+v-side,c+1.9*v,c+v+side],R.choice(('blossom','bud','petal')))


# ── 仅用于视口的轻量树冠。编辑模式与最终渲染使用全细节原网格。 ────────
LIGHT_TREES={}
CAPTURE=None
def viewport_crown(kind,colors,parts,number):
    R=random.Random(4730+number)
    # Same boughs as the corresponding detailed tree. Replace only the
    # sprays with irregular low-resolution crown envelopes.
    label='视口 · %s %02d'%(kind,number+1)
    with batch(label) as b:
        if kind=='雪松':
            post(0,0,-.11,.18,10.12,'bark',7,.021)
            for j in range(17):
                d=2.203*(1-j/18)**.835
                z=1.126+j*.548
                a0=j*2.31
                base=[];middle=[];top=[]
                for m in range(20):
                    a=a0+m*tau/20
                    r=d*R.uniform(.866,1.107)*(1. if m%2 else .643)
                    dd=R.uniform(.11,.263)*r
                    base.append((r*cos(a),r*sin(a),z-dd))
                    middle.append((r*.582*cos(a),r*.582*sin(a),z+.312-dd*.21))
                    top.append((.161*cos(a),.161*sin(a),z+.713))
                strip_mesh([base,middle,top],leaf(colors[j%3 if j%2 else 1]),True,True)
                pad([(p[0],p[1]) for p in top],z+.712,0,leaf(colors[1]))
        else:
            for ps,rs in parts['branches']:
                branch(ps,rs)
            for (x,y,z,w,d,h,pal) in parts['crowns']:
                tone=pal[R.choice([0,1,1,1,2])]
                ball(x,y,z,.919*w,.922*d,.968*h,leaf(tone),7,4)
                for j in range(3):
                    t=2.39*j+x
                    ball(x+.596*w*cos(t),y+.586*d*sin(t),z+R.uniform(-.49,.49)*h,
                         .546*w,.554*d,.571*h,leaf(pal[j]),5,3)
    b.ob.hide_select=True
    b.ob.hide_render=True
    return b.ob

def fast_foliage():
    global LEVEL
    library=group('09d  树冠简模库','09  园林与设施')
    library.hide_render=True
    library.hide_viewport=True
    modifiers={}
    for mesh,(kind,pal,parts,i) in LIGHT_TREES.items():
        proto=viewport_crown(kind,pal,parts,i)
        nt=bpy.data.node_groups.new(proto.name,'GeometryNodeTree')
        nt.interface.new_socket(name='原始树木',in_out='INPUT',socket_type='NodeSocketGeometry')
        nt.interface.new_socket(name='几何体',in_out='OUTPUT',socket_type='NodeSocketGeometry')
        inp=nt.nodes.new('NodeGroupInput');inp.location=(-485,195)
        info=nt.nodes.new('GeometryNodeObjectInfo')
        info.inputs['Object'].default_value=proto
        info.inputs['As Instance'].default_value=True
        info.transform_space='ORIGINAL'
        info.location=(-465,-61)
        info.label='简化树冠'
        switch=nt.nodes.new('GeometryNodeSwitch');switch.input_type='GEOMETRY'
        switch.location=(-48,138);switch.label='只在视口显示'
        iv=nt.nodes.new('GeometryNodeIsViewport');iv.location=(-457,323)
        out=nt.nodes.new('NodeGroupOutput');out.location=(221,139)
        nt.links.new(iv.outputs[0],switch.inputs['Switch'])
        nt.links.new(inp.outputs[0],switch.inputs['False'])
        nt.links.new(info.outputs['Geometry'],switch.inputs['True'])
        nt.links.new(switch.outputs[0],out.inputs[0])
        modifiers[mesh]=nt
    for ob in VEG:
        mod=ob.modifiers.new('树冠简模 · 仅视口','NODES')
        mod.node_group=modifiers[ob.data]
        mod.show_render=False
        mod.show_in_editmode=False
        mod.show_expanded=False


# ── 五四堂 / 校史馆，校史原文记载为南北 31.2 米、东西 16 米 ──────────────
def key_pattern(x,y,z,w,h,mat='ivory',reverse=False):
    ps=[(0,0),(0,1),(1,1),(1,.04),(.28,.04),(.28,.7),(.70,.7),(.70,.36),(.52,.36)]
    pt=[(x+(1-u if reverse else u)*w,y,z+v*h) for u,v in ps]
    for p,q in zip(pt,pt[1:]):
        beam(p,q,.078,min(h*.13,.105),mat)
def hall():
    group('03  五四堂  ·  1952')
    log('五四堂 / 山墙、砖墀、回纹门廊与瓦垄')
    with assembly('五四堂  ·  校史馆',73.45,-6.14,-.8,.09) as A:
        A['原文尺寸']='长 31.2 米，宽 16 米，面积约 500 平方米'
        A['文献']='https://www.sohu.com/a/286367953_733267'
        with batch('五四堂 | 台明、青砖与山花',.024):
            box(0,0,-.115,16.31,31.5,.645,'oldEdge')
            box(0,0,.53,16.09,31.34,.12,'stone')
            box(0,0,.65,15.63,30.98,5.54,'oldBrick')
            for a in [0,180]:
                with at(0,0,a):
                    front([(-7.94,5.8),(7.94,5.8),(0,10.08)],-15.32,.46,'oldBrick')
                    # shallow curved wings either side of the raised tablet
                    for sign in [-1,1]:
                        curve=[(sign*(3.02+4.18*t/30),7.14+1.96*(1-t/30)**1.84) for t in range(31)]
                        front(curve+[(sign*7.2,6.14),(sign*3.02,6.14)],-15.48,.59,'oldBrick')
                        front(curve+[(x,z+.094) for x,z in curve[::-1]],-15.47,.72,'ledge')
                        box(sign*5.54,-15.6,.64,5.02,.26,5.53,'oldBrick')
                        for X in (3.065,7.80):
                            box(sign*X,-15.73,.48,.45,.43,5.51,'oldEdge')
                        for z,w,d,h in [(5.65,5.02,.41,.12),(5.77,5.11,.54,.21),(5.98,5.27,.65,.32),
                                           (6.30,5.18,.51,.13)]:
                            box(sign*5.49,-15.67,z,w,d,h,'oldEdge')
                        box(sign*3.03,-15.64,6.18,.55,.52,3.39,'oldEdge')
                    box(0,-15.48,.62,6.08,.47,9.08,'oldBrick')
                    box(0,-15.54,9.21,6.36,.69,.26,'oldEdge')
                    box(0,-15.53,9.47,6.62,.76,.34,'oldBrick')
                    top=[(u/10,10.205-.224*(u/27)**2) for u in range(-27,28)]
                    front([(-2.7,9.72),(2.7,9.72)]+top[::-1],-15.51,.55,'oldBrick')
                    front(top+[(x,z+.078) for x,z in top[::-1]],-15.51,.63,'ledge')
                    for sign in [-1,1]:
                        for X in (3.42,7.37):
                            box(sign*X,-15.786,.66,.069,.11,5.02,'oldEdge')
            for k in (-1,1):
                for i in range(9):box(k*7.88,-15.3+i*3.825,.53,.28,.55,5.6,'oldBrick')
                box(k*7.86,0,5.78,.31,30.82,.29,'oldEdge')
                box(k*7.9,0,6.06,.37,31.16,.18,'timber')
        with batch('五四堂 | 木格长窗、扇门与檐檩'):
            for k in [-1,1]:
                with at(k*7.82,0,k*90):
                    for i in range(8):
                        X=(i-3.5)*3.825
                        if i in (2,5):
                            entry(X,0,.68,1.81,2.87,4,'lacquer')
                            steps(X,-1.45,.03,2.66,1.44,.64,4)
                        else:fen(X,0,1.27,1.82,2.22,5,'maroon','g4',.48,True,.13,.079)
                        fen(X,0,3.79,1.82,1.54,5,'maroon','g4',.50,False,.13,.079)
                        box(X,-.113,3.56,2.02,.31,.216,'milk')
                    for i in range(79):
                        box(i*.39-15.2,-.29,5.92,.121,.88,.157,'timber')
                for a in [0,180]:
                    with at(0,0,a):
                        fen(k*5.46,-15.75,1.6,1.30,2.05,4,'lacquer','g4',.29,True,.15)
                        box(k*5.46,-15.83,1.42,1.68,.36,.16,'stone')
            box(0,-15.733,.635,2.22,.24,3.21,'ink')
            for k in (-1,1):
                x=.526*k
                box(x,-15.89,.68,1.035,.18,3.1,'lacquer')
                for z,h in [(.86,.92),(1.94,.58)]:
                    box(x,-15.995,z,.82,.069,h,'maroon')
                    box(x,-16.044,z+.075,.70,.047,h-.15,'lacquer')
                fen(x,-15.99,2.71,.84,.81,3,'maroon','night',.0,False,.076,.060)
                post(k*.145,-16.09,1.73,.027,.37,'bronzeGold',8)
                box(k*1.126,-15.94,.65,.14,.25,3.29,'timber')
            box(0,-15.93,3.74,2.41,.33,.155,'maroon')
        with batch('五四堂 | 清水红瓦 · 双坡屋面'):
            for k in (-1,1):
                slope=9.99-6.14
                roof=[(0,9.94),(k*8.36,6.09),(k*8.36,6.245),(0,10.095)]
                front(roof,0,30.99,'tile')
                # Continuous half-round pan tiles and individual lapped rows
                for i in range(156):
                    y=-15.26+i*.197
                    stick((0,y,10.089),(k*8.36,y,6.239),.072,'scarlet' if i%4 else 'rib',8)
                for i in range(34):
                    t=(i+.98)/34;X=k*8.36*t;z=10.112-slope*t
                    beam((X,-15.38,z),(X,15.38,z),.08,.047,'scarlet' if i%2 else 'rib')
                stick((8.28*k,-15.32,6.02),(8.28*k,15.32,6.02),.085,'bronze',10)
                for j in [-1,1]:post(k*8.055,j*14.43,.48,.066,5.62,'bronze',10)
            stick((0,-15.65,10.113),(0,15.65,10.113),.14,'tile',12)
            for i in range(76):stick((0,-15.2+i*.405,10.123),(0,-15.155+i*.405,10.123),.149,'scarlet',9)
        with batch('五四堂 | 白石柱廊、回纹与台阶',.013):
            steps(0,-18.91,.03,6.86,1.61,.62,4,'steps','stone')
            box(0,-16.52,-.109,7.75,1.89,.764,'steps')
            for sign in [-1,1]:
                x=sign*1.736;y=-17.19
                box(x,y,.65,.58,.58,.16,'ledge')
                post(x,y,.81,.268,.15,'ivory',24,.19)
                post(x,y,.96,.183,2.91,'ivory',24,.147)
                for h,r in [(1.01,.197),(3.78,.18),(3.854,.198),(3.94,.247)]:
                    post(x,y,h,r,.076,'chalk',24)
                box(x,y,4,.487,.487,.14,'ledge')
                box(x,y,4.13,.633,.633,.116,'ivory')
            box(0,-16.65,4.21,4.43,2.23,.22,'ivory')
            box(0,-16.65,4.43,4.68,2.41,.093,'chalk')
            box(0,-16.68,4.52,4.42,2.02,.71,'ivory')
            box(0,-16.68,5.19,2.23,2.02,.404,'ivory')
            for sg in [-1,1]:
                key_pattern(-.944 if sg<0 else .06,-17.737,4.675,.875,.742,'chalk',sg<0)
                key_pattern(-2.09 if sg<0 else 1.16,-17.737,4.648,.93,.429,'chalk',sg>0)
            for x in [-1.11,1.11]:box(x,-17.716,4.82,.108,.121,.719,'chalk')
            box(0,-17.73,5.497,2.31,.127,.125,'chalk')
            for sg in [-1,1]:
                x=5.236*sg
                u=[(x+2.18*cos((k+.5)*tau/8),-16.762+1.73*sin((k+.5)*tau/8)) for k in range(8)]
                pad(u,-.112,.842,'tileGrey')
                ribbon(u,.65,.145,'stone',.124,True)
                pad([(x+(a-x)*.95,-16.762+(b+16.762)*.95) for a,b in u],.728,.04,'soil')
                for i in range(3):key_pattern(x-.89+.602*i,-18.379,.238,.505,.31,'ledge',sg<0)
        with batch('五四堂 | 金字直匾与五星红旗'):
            letters('五四堂',0,-15.727,7.36,.72,1.365,True,.081,'gold',1.15)
            flag(0,-15.29,10.26,2.87,1.63,-10)
        for sign in [-1,1]:
            with at(5.25*sign,-16.71,0,.771):
                with batch('门前五针松 · '+('西' if sign<0 else '东')):
                    bonsai(sign)
                    for i in range(17):
                        t=tau*i/17
                        crown(1.47*cos(t),1.15*sin(t),.081,.51,.37,.29,(0,1,7),6,4,7,True)


# ── 体育馆。西向大阶梯、折线桁架、弧形侧廊和金属屋面 ─────────────────────
def gym_flank():
    # In a local frame facing down. Flared curved eaves beyond the court.
    def path(t):
        return [(i*.56,-20.8-t-2.57*(1-(i/32)**2)) for i in range(-32,33)]
    def band(z,h,d,material,off=0):
        pad(path(off+d)+path(off)[::-1],z,h,material)
    band(-.13,.56,.96,'flint')
    band(.43,13.89,.52,'gymWhite')
    for z in [3.88,6.06,11.41,13.02]:
        band(z,.26,.61,'gymBrick')
    band(13.33,.89,.74,'gymBrick')
    band(14.22,3.44,.29,'g4',.07)
    band(17.66,.42,.85,'ivory')
    band(18.08,2.14,.91,'gymBrick')
    band(19.72,.25,.98,'gymWhite')
    band(20.22,.34,1.05,'gymBrick')
    band(20.56,.105,1.135,'ivory')
    for j in range(8):
        p=path(.54)[j*8];q=path(.54)[j*8+8]
        x,y,a,L=between(p,q)
        with at(x,y,a):
            if j in [1,2,3,4,5,6]:
                fen(0,0,6.63,L-1.28,4.17,4,'ivory','g1',.24,True,.192)
                if j%3:fen(0,0,1.04,L-1.3,2.87,4,'steel','g4',.28,False,.15)
                else:entry(0,-.015,.21,L-1.2,3.51,4,'aluminium')
            box(-L*.5,-.029,0,.72,.49,13.3,'gymBrick')
            box(-L*.5,-.033,13.33,.72,.53,.91,'rose')
            for i in range(4):
                box(-L*.5+i*L/4,.085,14.25,.074,.25,3.5,'aluminium')
            box(0,.044,16.54,L,.24,.085,'steel')
    for z in [.3,4.41]:
        band(z,.21,1.26,'ledge')
    for k in (-1,1):
        post(k*17.28,-22.18,.27,.275,17.9,'gymBrick',12)
def gym():
    group('02  体育馆  ·  南广场')
    log('体育馆 / 弧形檐口、外露桁架、双曲阶墙')
    with assembly('体育馆  ·  正立面朝广场',78.9,-143.32,-90,.1):
        with batch('体育馆 | 结构、底层柱廊与四角塔',.045):
            box(0,0,-.136,42.12,42.82,.391,'steps')
            box(0,0,.25,41.74,39.49,18.98,'gymWhite')
            box(0,0,19.23,41.8,39.51,1.38,'rose')
            for sign in [-1,1]:
                with at(0,0,0 if sign==1 else 180):
                    box(0,-20.04,.24,41.8,.7,4.28,'gymBrick')
                    for j in range(11):
                        X=(j-5)*4.13
                        box(X,-21.89,.25,.67,.825,4.49,'gymBrick')
                        box(X,-21.89,-.121,.91,1.07,.751,'stone')
                        box(X,-21.89,4.13,.93,1.08,.59,'peach')
                    box(0,-21.62,4.45,43.93,5.06,.94,'gymWhite')
                    box(0,-21.62,4.97,44.04,5.14,.21,'gymBrick')
                    box(0,-21.62,5.38,44.2,5.27,.21,'ledge')
                    for k in [-1,1]:
                        box(k*18.412,-20.859,5.589,5.132,3.64,18.37,'gymBrick')
                        box(k*18.412,-20.859,23.28,5.175,3.68,.25,'gymWhite')
                        box(k*18.412,-20.859,23.98,5.24,3.77,.17,'milk')
                    box(0,-20.04,5.54,32.,1.04,7.44,'gymWhite')
                    box(0,-21.078,12.76,32.,2.3,2.56,'gymWhite')
                    box(0,-21.11,12.65,32.1,2.41,.224,'gymBrick')
                    box(0,-21.11,15.27,32.15,2.4,.24,'gymBrick')
                    box(0,-21.35,20.352,34.8,5.2,2.44,'gymWhite')
                    for z in [20.29,22.61]:box(0,-21.35,z,34.87,5.32,.247,'gymBrick')
        with batch('体育馆 | 两面弧窗与环带'):
            for sg in (-1,1):
                with at(0,0,sg*90):gym_flank()
        with batch('体育馆 | 横窗、竖窗与入口玻璃'):
            for a in (0,180):
                with at(0,0,a):
                    for j in range(-5,5):
                        X=(j+.5)*4.13
                        entry(X,-20.41,.37,3.1,3.42,4,'iron')
                    for side in [-1,1]:
                        X=side*18.41
                        fen(X,-22.696,6.52,2.32,9.13,2,'steel','g1',.43,False,.158,.114)
                        for z in [8.46,10.31,13.5]:
                            box(X,-22.85,z,2.39,.152,.098,'aluminium')
                        box(X,-22.696,17.42,2.38,.114,2.38,'g0')
                        for rot1 in (0,45,90,135):
                            t=radians(rot1);s=1.16 if rot1%90==0 else 1.6
                            beam((X-s*cos(t),-22.79,18.61-s*sin(t)),(X+s*cos(t),-22.79,18.61+s*sin(t)),.075,.058,'aluminium')
                        for j in range(3):
                            fen(side*(6.58+j*3.72),-20.58,10.67,3.58,1.87,3,'iron',glass(),.0,False)
                    entry(0,-20.567,5.615,10.26,4.03,8,'aluminium')
                    for j in [-1,1]:
                        fen(j*11.12,-20.593,6.33,4.14,3.18,4,'steel','g2',.22)
                        box(j*6.12,-20.85,5.58,.94,.71,5.09,'gymWhite')
                    box(0,-21.765,10.125,10.72,3.6,.73,'gymBrick')
                    box(0,-21.798,10.86,10.82,3.72,.141,'ivory')
                    for j in range(9):
                        beam(((j-4)*1.23,-20.733,10.98),((j-4)*1.23,-23.61,11.09),.073,.085,'aluminium')
                    for j in range(-3,3):
                        x=(j+.5)*5.28
                        fen(x,-19.796,15.48,5.24,4.96,4,'iron',glass(),.47,False,.137)
                        a1=15.49 if j%2 else 20.14
                        beam((x-2.625,-21.06,a1),(x+2.625,-21.06,35.63-a1),.78,.65,'clay')
                        box(x-2.64,-21.058,15.43,.47,.84,4.98,'gymBrick')
                    for j in range(-8,9):box(j*1.94,-21.9,19.998,.172,4.04,.32,'milk')
                    # The front parapet moved out to the edge of the new terrace.
                    for j in ([-1,1] if a==180 else []):
                        rail(j*10.915,-24.126,5.59,7.21,1.06,1.43,'aluminium',3)
                        rail(j*20.261,-24.126,5.59,3.551,1.06,1.42,'aluminium',3)
            letters('体育馆',0,-22.26,14.077,1.586,1.83,False,.089,'gold',.93)
        with batch('体育馆 | 蓝色金属屋面、压条与排水'):
            outline=[(-17,-21),(17,-21),(17,-18.6),(20.61,-18.6),(21.6,-16.7),
                    (23.82,-9.27),(24.28,0),(23.82,9.27),(21.6,16.7),(20.61,18.6),(17,18.6),(17,21),
                    (-17,21),(-17,18.6),(-20.61,18.6),(-21.6,16.7),(-23.82,9.27),(-24.28,0),
                    (-23.82,-9.27),(-21.6,-16.7),(-20.61,-18.6),(-17,-18.6)]
            pad(outline,20.585,.49,'steel')
            def hill(x):return 21.055+1.22*(1-(x/24.32)**2)
            def edge(y):return 24.24-3.67*(abs(y)/18.6)**2.4 if abs(y)<=18.6 else 16.82
            for t in [-1,1]:
                for i in range(48):
                    y=i*.432
                    wid0=edge(y);wid1=edge(y+.433)
                    a=[(k*wid0/18,y*t,hill(k*wid0/18)) for k in range(-18,19)]
                    b=[(k*wid1/18,(y+.433)*t,hill(k*wid1/18)) for k in range(-18,19)]
                    strip_mesh([a,b],'blue',True,False,t<0)
                    if i%3==0:
                        for p,q in zip(a[::3],a[3::3]):beam(p,q,.084,.071,'blueRib')
                for j in [-1,1]:
                    post(j*21.1,t*17.47,.31,.121,20.2,'ivory',10)
            box(0,0,22.26,.62,41.12,.185,'blueRib')


# ── 古田东路的校门 ──────────────────────────────────────────────────────
def crest(x,y,z,r):
    # Geometric relief of the school seal: five-four hall seen head on
    stick((x,y+.01,z),(x,y-.09,z),r,'ivory',48)
    for rr in [r*.97,r*.75]:
        rod([(xx,y-.105,zz) for xx,zz in arc(x,z,rr,0,360,40)],.016,'seal')
    for k in [-1,1]:
        front([(x+k*r*a,z+r*b) for a,b in ((.25,-.245),(.61,-.245),(.61,-.1),(.29,.14),(.24,.14))],y-.125,.041,'seal')
    box(x,y-.126,z-.24*r,.46*r,.048,.59*r,'seal')
    box(x,y-.151,z-.245*r,.17*r,.035,.19*r,'ivory')
    for t in [-.014,.066,.146]:box(x,y-.156,z+t*r,.27*r,.032,.042*r,'ivory')
    for i in range(5):
        a=radians(29+30*i)
        stick((x+.855*r*cos(a),y-.11,z+.855*r*sin(a)),(x+.855*r*cos(a),y-.15,z+.855*r*sin(a)),.032,'seal',7)
    for k in [-1,1]:box(x,y-.129,z+(.34 if k<0 else -.37)*r,r*(.6 if k<0 else 1.04),.06,.055*r,'seal')
def retract(lo,hi,y,z,links):
    for i in range(links+1):
        x=lo+(hi-lo)*i/links
        for j in [-.24,.24]:
            box(x,y+j,z+.14,.056,.057,1.36,'aluminium')
            if i%2==0:stick((x,y+j-.043,z+.121),(x,y+j+.043,z+.121),.117,'night',10)
            if i>0:
                for k in [0.,1.]:
                    beam((x-(hi-lo)/links,y+j,z+.29+k),(x,y+j,z+1.29-k),.038,.046,'steel')
        box(x,y,z+1.48,.067,.57,.074,'aluminium')
    box(hi+.153,y,z+.118,.376,.726,1.49,'steel')
    box(hi+.153,y-.377,z+.49,.27,.04,.821,'display')
    box(hi+.153,y,z+1.608,.39,.762,.077,'aluminium')
def sign_wall():
    with batch('南门 | 错层米色墩墙 · 三道水平饰带',.029):
        for x,y,w,d,h in [(-6.82,.95,1.05,1.7,5.56),(-5.65,1.37,1.37,1.5,5.34),
                          (-4.34,1.45,1.38,1.19,5.16),(-3.18,1.8,1.01,1.42,4.98),
                          (-2.39,1.93,.73,1.12,4.84),(4.67,1.5,3.39,1.88,4.92),
                          (6.79,1.63,1.27,1.74,4.94)]:
            box(x,y,0,w,d,h,'stripe')
            for t in range(3):box(x,y,h-1.665+.307*t,w+.027,d+.038,.133,'salmon')
            box(x,y,h,w+.074,d+.085,.11,'stone')
        box(-.23,1.88,0,13.95,.87,3.11,'stripe')
        for k in range(3):box(-.21,1.87,2.32+.3*k,13.952,.898,.127,'salmon')
        front([(-5.71,.18),(5.71,.18),(4.59,3.14),(-4.59,3.14)],.26,.53,'gate')
        for j in [-3.24,-1.14,.97,3.10]:
            box(j,-.009,.345,.012,.012,2.792,'grout')
        for z in [1.14,2.14]:box(0,-.01,z,10.17-(z-1.14)*.77,.016,.014,'grout')
        box(0,-.61,-.185,15.38,1.605,.445,'gymBrick')
        box(0,-.61,.26,15.52,1.706,.075,'stone')
    with batch('南门 | 江苏省姜堰中学 · 金属立体字'):
        letters('江苏省姜堰中学',-.081,-.025,1.947,1.277,1.013,False,.098,'gold',1.08)
        box(4.495,-.044,1.292,.156,.047,.266,'sign')
    with batch('南门 | 花槽、灯具与绿篱'):
        for s in [-1,1]:
            hedge(s*6.606,-.559,2.031,1.31,.762,.335)
        flowerbed(0,-.53,.335,11.05,.97,38)
        for j in range(-2,3):
            with at(j*2.25,-1.099):
                for k in [-1,1]:box(k*.136,0,.368,.026,.104,.203,'steel')
                box(0,0,.354,.338,.205,.058,'iron')
                beam((0,.094,.676),(0,-.063,.506),.31,.173,'iron')
                beam((0,.035,.744),(0,-.122,.574),.296,.029,'light')
def gate():
    group('02  体育馆  ·  南广场')
    log('南门 / 校名墙、花槽、门楼与广场')
    with assembly('古田东路 · 南门',3.74,-169.41,-12,.14):
        with assembly('校名墙',12.84,-.48,-5.5):sign_wall()
        with batch('南门 | 门卫房、校徽塔与挑檐',.022):
            slab_wall(-10.54,2.95,-.171,9.97,5.91,3.891,'stripe')
            for i in range(3):
                box(-10.51,2.91,2.84+.267*i,10.05,5.99,.101,'salmon')
            box(-10.57,2.68,3.74,10.75,6.73,.221,'stone')
            box(-10.57,2.68,3.96,10.17,6.26,.189,'milk')
            box(-10.57,2.68,4.15,9.78,5.91,.051,'roof')
            for j in [-1,1]:
                box(-5.98+1.068*j,2.03,.031,.24,4.796,6.24,'tileGrey')
            box(-5.98,-.164,.031,2.19,.39,6.24,'tileGrey')
            box(-5.98,4.355,.031,2.191,.31,6.24,'tileGrey')
            box(-5.98,2.031,6.27,2.395,4.857,.125,'chalk')
            box(-5.98,2.031,6.395,1.937,4.409,.01,'shadow')
            box(-5.98,-.398,.281,.104,.075,3.64,'aluminium')
            box(-10.09,-.051,2.34,5.22,.613,.19,'ivory')
        with batch('南门 | 门窗、伸缩门与金属导轨'):
            crest(-5.98,-.379,5.054,.641)
            fen(-10.12,-.042,.981,4.685,1.31,5,'aluminium','g7',.21,True)
            with at(-4.771,2.75,90):
                fen(0,0,.924,2.982,1.615,4,'aluminium','g1',.27,True)
            for u in [-.32,.32]:box(.53,1.49+u,.009,10.62,.061,.03,'aluminium')
            retract(-4.69,-1.92,1.49,.051,11)
            for i in [4.969,5.388,-4.57,-4.126]:
                post(i,-.551,.017,.074,.77,'aluminium',10)
                post(i,-.551,.655,.081,.119,'orange',10)
    with batch('体育馆广场 | 铺装分缝、花岗岩边带'):
        pave=[(8.27,-164.53),(8.27,-120.38),(52.99,-120.38),(59.51,-130.2),
              (58.71,-168.45),(42.82,-174.6),(22.21,-170.76),(12.0,-167.8)]
        pad(pave,.014,.10,'paving')
        for i in range(11):
            x=9.5+i*4.23
            L=43.4+.243*(x-9.5)
            box(x,-120.71-L/2,.115,.305,L,.016,'stoneRed')
            for j in range(1,5):
                box(x+j*.846,-120.71-L/2,.115,.019,L,.008,'grout')
        for j in range(11):
            y=-121.53-j*4.23
            box(30.74,y,.1155,43.75,.305,.016,'stoneRed')
            for i in range(1,5):
                box(30.74,y-i*.846,.115,43.75,.019,.008,'grout')
            for k in range(11):
                with at(9.5+k*4.23,y,45):box(0,0,.132,.642,.642,.008,'ivory')
        for i in range(3):
            box(37.44+9.18*i,-168.02-i*2.07,.118,10.19,.312,.012,'stoneRed')
        for x in [14.61,23.32,32.03,40.74]:
            box(x,-122.58,.119,2.59,2.55,.141,'stone')
            box(x,-122.58,.261,2.29,2.26,.046,'soil')
            tree(x,-122.58,.852,'香樟',.289)
        for X in (12.,41.5):
            with at(X,-129.5):
                box(0,0,.124,2.18,.55,.351,'stone')
                for j in range(5):box(0,.107*j-.214,.48,2.204,.086,.062,'timber')
    # The freestanding display at the west edge of the forecourt.
    with assembly('体育馆广场 · 信息屏',13.83,-133.94,-12.13,.132):
        with batch('广场 | 显示屏、背框和散热格栅',.012):
            for k in [-1,1]:
                box(k*1.543,0,-.059,.651,.657,.447,'stone')
                box(k*1.543,0,.371,.498,.498,.118,'steel')
                box(k*1.543,0,.484,.26,.293,1.63,'aluminium')
                box(k*1.543,0,1.824,.433,.437,.103,'steel')
            box(0,0,1.926,5.547,.404,3.201,'aluminium')
            box(0,-.196,2.021,5.376,.09,3.002,'obsidian')
            box(0,-.242,2.092,5.166,.036,2.866,'night')
            box(0,-.076,5.121,5.709,.658,.073,'steel')
            for j in range(4):
                x=(j-1.5)*1.316
                box(x,.223,2.158,1.263,.084,2.715,'steel')
                box(x,.27,2.209,1.186,.053,2.615,'caster')
                for i in range(9):
                    box(x,.317,2.387+.048*i,1.025,.053,.021,'iron')
            for j in [-1,1]:
                box(0,j*.583,-.061,6.12,.164,.383,'stone')
                box(3.018*j,0,-.061,.14,1.007,.383,'stone')
            box(0,0,.057,6.016,1.01,.235,'soil')
        # Keep the independent planting sequence repeatable.
        state=SEED.getstate()
        with batch('广场 | 屏下红叶小景'):
            for x in [-2.315,0.,2.315]:
                hedge(x,0,2.725 if x==0 else 1.167,.966,.565,.286,'berries')
        SEED.setstate(state)


# ── 田径场。长轴、跑道、足球场、起跑线、球网 ───────────────────────────
RIN=36.5
HALF=42.195
LANE=1.22
def stadium(r):
    return arc(0,HALF,r,0,180,96)+arc(0,-HALF,r,180,360,96)
def line(x,y,w,d,z=.152,mat='pitchWhite'):
    quad([(x-w/2,y-d/2,z),(x+w/2,y-d/2,z),(x+w/2,y+d/2,z),(x-w/2,y+d/2,z)],mat)
def digit(k,x,y):
    strokes=[((-.236,.49),(.236,.49)),((.236,.49),(.236,0)),((.236,0),(.236,-.49)),
             ((.236,-.49),(-.236,-.49)),((-.236,-.49),(-.236,0)),((-.236,0),(-.236,.49)),((-.236,0),(.236,0))]
    for i in [(1,2),(0,1,6,4,3),(0,1,2,3,6),(5,6,1,2),(0,2,3,5,6),(0,2,3,4,5,6),(0,1,2),range(7)][k-1]:
        a,b=strokes[i]
        line(x+(a[0]+b[0])/2,y+(a[1]+b[1])/2,.084+abs(b[0]-a[0]),.084+abs(b[1]-a[1]),.1484)
def goal():
    z=.19
    for k in [-1,1]:
        X=3.66*k
        post(X,0,z,.065,2.44,'chalk',10)
        post(X,.89,z,.028,2.44,'aluminium',7)
        stick((X,0,z+2.44),(X,.91,z+2.44),.045,'chalk',7)
        stick((X,.92,z+2.44),(X,2.22,z),.031,'aluminium',7)
        stick((X,0,z),(X,2.24,z),.055,'chalk',7)
        for i in range(12):
            y=.18*(i+1);top=z+2.44*(1.-max(0,y-.92)/1.32)
            post(X,y,z,.009,top-z,'net',4)
        for i in range(13):
            t=(i+1)/14
            stick((X,0,z+2.44*t),(X,2.22-1.3*t,z+2.44*t),.01,'net',4)
    stick((-3.72,0,z+2.44),(3.72,0,z+2.44),.064,'chalk',10)
    for i in range(41):
        x=(i-20)*.183
        rod([(x,0,z+2.44),(x,.9,z+2.44),(x,2.21,z)],.011,'net',4)
    for i in range(20):
        t=i/19;y=.89*t/.23 if t<.23 else .89+1.32*(t-.23)/.77
        Z=z+2.44*(1.-max(t-.23,0)/.77)
        stick((-3.66,y,Z),(3.66,y,Z),.012,'net' if i%19 else 'chalk',4)
def field():
    group('05  运动区  ·  田径场')
    log('八道田径场 / 草坪、标线与球门')
    with assembly('田径与足球',-54.41,-71.32):
        with batch('跑道 | 主体、路缘与排水'):
            pad(stadium(47.99),-.008,.119,'ash')
            pad(stadium(47.36),.107,.024,'rubber')
            for j in range(8):
                r=RIN+j*LANE
                p,q=stadium(r),stadium(r+LANE)
                strip_mesh([[(x,y,.139) for x,y in p],[(x,y,.139) for x,y in q]],
                            'rubber2' if j%2 else 'rubber',False,True,True)
            for j in range(9):
                p=stadium(RIN+j*LANE)
                ribbon(p,.147,.077 if j not in (0,8) else .116,'pitchWhite',loop=True)
            for r in [RIN-.145,47.52]:
                ribbon(stadium(r),.146,.135,'aluminium',.035,True)
            for sign in [-1,1]:
                for i in range(17):
                    x=sign*(47.66);y=-39+5*i
                    box(x,y,.114,.251,1.24,.036,'iron')
                    for t in range(8):box(x,y-.56+t*.16,.152,.256,.036,.014,'aluminium')
        with batch('跑道 | 分道号码、交接区、前伸数'):
            for side in (0,180):
                with at(0,0,side):
                    for j in range(8):
                        r=RIN+(j+.5)*LANE
                        for i in range(16):
                            line(r,-37.5+i*5,.271 if i%2 else .49,.073,.148,'whiteLine' if i%2 else 'sun')
                        line(r,HALF-5.,LANE,.112,.1482)
                        digit(j+1,r,HALF-6.19)
                        line(r,-HALF+2.1,LANE,.11,.1482)
                        a=2*pi*(r-RIN-.61)/r
                        with at(r*cos(a),HALF+r*sin(a),degrees(a)):
                            line(0,0,LANE,.14,.1481)
                            for t in range(4):line(0,.513+t*.501,.129,.078,.1481,'sun')
                        for s in range(1,9):
                            angle=pi*s/9
                            with at(r*cos(angle),HALF+r*sin(angle),degrees(angle)):
                                line(.365,0,.41,.081,.1481,'whiteLine')
        with batch('足球场 | 深浅草纹、边界、中圈和禁区'):
            box(0,0,.126,70.01,104.97,.028,'field')
            for i in range(20):
                line(0,(i-9.5)*5.242,69.99,5.243,.157,'field' if i%2 else 'field2')
            p=[(-34,-50.5),(34,-50.5),(34,50.5),(-34,50.5)]
            ribbon(p,.165,.115,'pitchWhite',loop=True)
            line(0,0,68,.115,.165)
            ribbon(arc(0,0,9.15,0,360,68),.165,.119,'pitchWhite')
            pad(ellipse(0,0,.42,.42,14),.165,0,'pitchWhite')
            for k in [0,180]:
                with at(0,0,k):
                    for d,w in [(16.5,40.32),(5.5,18.32)]:
                        ribbon([(-w/2,50.51),(-w/2,50.5-d),(w/2,50.5-d),(w/2,50.51)],.165,.115,'pitchWhite')
                    ribbon(arc(0,39.5,9.15,216.9,323.1,26),.165,.115,'pitchWhite')
                    pad(ellipse(0,39.5,.30,.30,14),.165,0,'pitchWhite')
                    for s in (-1,1):
                        ribbon(arc(34*s,50.5,1.,180 if s>0 else 270,270 if s>0 else 360,12),.165,.109,'pitchWhite')
                        post(34.13*s,50.61,.19,.026,1.54,'chalk',7)
                        front([(34.13*s,1.7),(34.49*s,1.58),(34.13*s,1.46)],50.616,.013,'orange')
                    with at(0,50.58):goal()
            for a in [0,180]:
                with at(0,0,a):
                    # Half circle athletics sector, runway and sand pits
                    for k in [-1,1]:
                        ribbon([(.27*k,56.47),(19.11*k,71.81)],.152,.072,'whiteLine')
                        box(k*21.08,61.64,.131,4.002,9.49,.012,'chalk')
                        box(k*21.08,61.64,.143,3.624,9.11,.015,'gate')
                    ribbon(arc(0,56.38,2.135,0,360,36),.149,.116,'whiteLine')
                    for r in [8.55,13.55,18.55]:
                        ribbon(arc(0,56.48,r,39,141,42),.15,.061,'pitchWhite')
                    for k in [-1,1]:
                        box(k*8.4,58.,.138,3.8,1.53,.12,'coral')
def tribune():
    group('05  运动区  ·  田径场')
    with assembly('主席台与西看台',-103.42,-70.91,90,.096):
        with batch('看台 | 席位、踏步与护栏'):
            box(0,4.02,-.129,93.,8.8,.369,'concrete')
            for j in range(7):
                h=.27+.39*j
                box(0,1.57+j*.927,.21,92.04,.96,h,'slab')
                box(0,1.11+j*.927,.21+h-.077,92.15,.135,.08,'ivory')
            box(0,7.91,0,92.76,.41,3.07,'tileGrey')
            for c in [-39,-26,-13,0,13,26,39]:
                steps(c,.73,.19,1.82,6.72,2.68,14,'concrete','stone')
                for t in [-1,1]:
                    for i in range(5):
                        post(c+t*.919,1.11+i*1.45,.48+.57*i,.031,.78,'iron',7)
                    stick((c+t*.919,1.11,1.24),(c+t*.919,6.91,3.57),.052,'aluminium',8)
            # Wall and balustrade separating the platform from the track
            box(0,.46,.01,38.33,.7,1.126,'panel')
            box(0,.46,1.136,38.47,.78,.11,'chalk')
            rail(0,.46,1.241,38.4,.91,1.3,'aluminium',3)
            box(0,5.22,.31,22.66,6.41,2.88,'panel')
            box(0,5.22,3.19,22.83,6.54,.155,'stone')
            box(0,6.87,3.34,14.23,.36,3.76,'stripe')
            box(0,6.592,3.72,8.29,.22,3.22,'stone')
            for k in [-1,1]:
                box(k*5.91,6.597,3.41,2.12,.38,3.34,'night')
                for j in range(15):box(k*5.91,6.33,3.51+j*.21,2.13,.22,.132,'aluminium')
                steps(k*12.62,.154,.09,2.31,7.52,3.24,18,'steps','ledge')
            rail(0,1.93,3.34,22.54,.96,1.26,'aluminium',3)
            for x in [-10.8,-3.64,3.64,10.8]:
                box(x,5.55,2.8,.665,.78,6.76,'ivory')
                box(x,5.55,3.21,.924,1.01,.41,'stone')
                box(x,5.55,8.62,.922,1.11,.61,'ivory')
                beam((x,5.45,8.67),(x,-1.94,8.96),.61,.546,'aluminium')
        with batch('看台 | 三联波浪挑檐'):
            def wave(x):return 9.64+.526*cos((x/8.92)*tau)
            a=[(x/6,wave(x/6)) for x in range(-82,83)]
            front(a+[(x,z-.53) for x,z in a[::-1]],3.47,12.49,'ivory')
            for y in [-2.8,9.77]:
                front(a+[(x,z-.67) for x,z in a[::-1]],y,.21,'chalk')
                rod([(x,y-.09,z-.69) for x,z in a],.044,'aluminium',6)
            for i in range(-38,39):
                x=.356*i
                beam((x,-2.65,wave(x)),(x,9.72,wave(x)),.07,.072,'pearl')
            for k in [-1,1]:post(12.62*k,9.45,.039,.101,8.97,'aluminium',10)


# ── 篮球场和排球场 ────────────────────────────────────────────────────────
def backboard():
    # Basket on the +Y end of a full court
    box(0,15.18,.17,1.34,1.72,.34,'greenFrame')
    box(0,15.21,.51,1.27,1.61,.06,'aqua')
    for sig in [-1,1]:
        beam((.36*sig,15.79,.39),(.36*sig,14.52,3.44),.136,.161,'spruce')
        beam((.36*sig,14.81,.39),(.36*sig,15.14,1.9),.115,.116,'spruce')
        beam((.36*sig,14.52,3.44),(.36*sig,12.83,3.47),.132,.143,'greenFrame')
        beam((.36*sig,14.8,2.61),(.36*sig,12.89,3.47),.08,.084,'greenFrame')
    box(0,12.81,3.064,1.83,.078,1.08,'pearl')
    for w,lo,hi,c in [(1.88,3.035,4.181,'spruce'),(.61,3.234,3.72,'orange')]:
        for x in [-w*.5,w*.5]:box(x,12.749,lo,.044,.093,hi-lo,c)
        for z in [lo,hi]:box(0,12.744,z,w,.092,.042,c)
    for k in [-.08,.08]:box(k,12.64,3.161,.042,.283,.075,'orange')
    rod([(x,y,3.219) for x,y in arc(0,12.42,.231,0,360,24)],.024,'orange',8)
    def netpt(i,t):
        R=.235-.098*t
        return (R*cos(i*tau/12),12.42+R*sin(i*tau/12),3.21-t*.431)
    for i in range(12):
        for k in [-1,1]:
            stick(netpt(i,0),netpt(i+k*2,1),.008,'net',4)
    rod([netpt(i,1) for i in range(13)],.01,'net',4)
def hoop_court(k):
    L=28.
    a=[(-7.5,-14),(7.5,-14),(7.5,14),(-7.5,14)]
    pad(a,.157,0,'courtD' if k%3==1 else 'court')
    ribbon(a,.169,.084,'chalk',loop=True)
    line(0,0,15,.075,.165,'chalk')
    pad(ellipse(0,0,3.58,3.58,32),.16,0,'coral')
    ribbon(arc(0,0,1.8,0,360,40),.169,.081,'chalk')
    for a in [0,180]:
        with at(0,0,a):
            pad([(-2.45,8.2),(2.45,8.2),(2.45,14),(-2.45,14)],.161,0,'coral')
            ribbon([(-2.45,14),(-2.45,8.2),(2.45,8.2),(2.45,14)],.165,.074,'chalk')
            ribbon(arc(0,8.2,1.8,180,360,24),.166,.074,'chalk')
            for i in range(10):ribbon(arc(0,8.2,1.8,18*i,18*i+10.,3),.166,.068,'chalk')
            ribbon([(6.6,14)]+arc(0,12.42,6.75,-12.103,-167.897,46)+[(-6.6,14)],.166,.08,'chalk')
            ribbon(arc(0,12.42,1.25,180,360,24),.166,.071,'chalk')
            for s in [-1,1]:
                for t in range(5):line(s*2.552,8.72+t*.921,.23,.056,.168,'chalk')
            backboard()
def fence_run(a,b,H=3.75,gap=3.,dense=1,col='greenFrame'):
    x,y,ang,L=between(a,b)
    with at(x,y,ang):
        n=ceil(L/gap)
        for j in range(n+1):
            X=-L*.5+j*L/n
            post(X,0,.145,.051,H,col,7)
            post(X,0,.136,.101,.24,'caster',7)
        for h in [.213,.18+H,.155+H*.53]:box(0,0,h,L,.062,.053,col)
        if dense:
            for j in range(1,int(H/.24)):box(0,0,.152+.24*j,L,.016,.016,col)
            step=.236 if dense==2 else .33
            for j in range(1,int(L/step)):
                box(j*step-L/2,0,.162,.014,.018,H,col)
def flood(x,y,ang,h=13):
    with at(x,y,ang):
        post(0,0,.14,.151,h,'steel',10,.085)
        post(0,0,.136,.27,.536,'tileGrey',10)
        for H in (h-.86,h-.08):
            box(0,0,H,2.735,.133,.111,'steel')
            for k in range(4):
                x=(k-1.5)*.637
                beam((x,-.33,H+.071),(x,-.138,H-.267),.531,.196,'iron')
                beam((x,-.401,H+.031),(x,-.216,H-.301),.468,.059,'light')
def courts():
    group('06  运动区  ·  篮排球')
    log('六片球场 / 篮架、三分线、排球场与围网')
    with assembly('篮球与排球',35.95,-85.64):
        with batch('红绿色面层与球场边缝'):
            box(0,0,.007,53.9,65.88,.126,'coral')
            box(3.26,41.84,.007,43.12,17.84,.126,'coral')
            for j in range(2):
                box(0,(j-.5)*31.4,.135,51.6,30.78,.016,'coral')
            for j in [-1,1]:
                box(j*8.66,0,.1519,.16,65.48,.0049,'paving')
        for i in range(6):
            with batch('篮球场 %02d  |  标线与双篮架'%(i+1)):
                with at((i%3-1)*17.24,(-1 if i<3 else 1)*16.16):
                    hoop_court(i)
        with batch('排球场 | 双网柱、界内与中线'):
            with at(3.32,41.86):
                box(0,0,.134,18.03,9.03,.016,'court')
                ribbon([(-9,-4.5),(9,-4.5),(9,4.5),(-9,4.5)],.162,.088,'ivory',loop=True)
                for k in (-3,0,3):line(k,0,.073,9,.163)
                for k in [-1,1]:post(0,k*5.14,.155,.059,2.66,'spruce',9)
                for j in range(11):box(0,0,1.63+j*.093,.018,10.28,.011,'iron')
                for j in range(-48,49):box(0,j*.105,1.63,.012,.011,.95,'iron')
                box(0,0,2.56,.063,10.31,.066,'chalk')
        with batch('球场 | 铁丝围网、球门和灯杆'):
            for p,q in [((-27,-33),(27,-33)),((27,-33),(27,50.96)),((27,50.96),(-18.34,50.96)),
                        ((-18.34,50.96),(-18.34,33.02)),((-18.34,33.02),(-27.,33.02)),
                        ((-27,33.02),(-27,6.4)),((-27,3.65),(-27,-24.)),((-27,-26.8),(-27,-33))]:
                fence_run(p,q,3.71,3.26,1)
            for x in (-27.36,27.71):
                for y in [-30.88,0,30.88]:flood(x,y,90 if x<0 else -90,10.9)


# ── 教学组团。五层外廊、退进式窗、弧形梯与采光庭院 ───────────────────────
FLOOR=3.86
def badge(x,y,z,n=3):
    for j in range(n):
        X=x+(j-(n-1)/2)*.755
        box(X,y,z,.744,.091,.642,'ivory')
        box(X,y-.054,z+.093,.534,.025,.466,'shadow')
        for k in [-1,1]:
            beam((X-.212,y-.073,z+.328-k*.195),(X+.212,y-.073,z+.328+k*.195),.034,.049,'ivory')
            beam((X,y-.08,z+.328-k*.161),(X+.169,y-.08,z+.328),.029,.027,'ivory')
            beam((X,y-.08,z+.328-k*.161),(X-.169,y-.08,z+.328),.029,.027,'ivory')
def classroom(name,u,v,w,n,levels=5,corr=1,terrace=False,dome=False):
    # Each strip is laid out in a classroom's local coordinates. The teaching
    # face is sunlit. An open gallery spans the opposite facade.
    with assembly(name,u,v,0 if corr<0 else 180,.12) as A:
        A['层数']=levels
        F=FLOOR;H=F*levels+.32;L=w/n
        with batch(name+' | 教室主体、挑板与楼层',.025):
            box(0,0,-.155,w+.31,12.42,.491,'steps')
            box(0,1.261,.3,w,9.564,H-.3,'newBrick')
            box(0,1.261,.305,w+.104,9.612,.555,'tileGrey')
            for i in range(levels):
                z=.32+i*F
                box(0,-4.86,z-.188,w+.14,2.937,.204,'stone')
                box(0,-4.86,z-.004,w+.17,2.94,.033,'paving')
                box(0,6.094,z-.192,w+.19,.361,.226,'milk')
                box(0,6.134,z+.13,w+.15,.21,.082,'ledge')
                for k in [-1,1]:
                    box(k*w*.5,1.24,z-.122,.246,9.71,.257,'ledge')
            for x in [-w*.5,w*.5]:
                box(x,-4.853,.30,.347,2.926,H-.30,'peach')
            box(0,0,H-.266,w+.26,12.616,.493,'milk')
            box(0,-6.256,H-.495,w+.56,.418,1.329,'mosaic')
            box(0,-6.254,H+.835,w+.72,.49,.298,'chalk')
            box(0,6.063,H-.156,w+.26,.328,1.13,'mosaic')
            box(0,6.063,H+.974,w+.49,.453,.162,'ivory')
            for k in [-1,1]:
                box(k*w*.5,0,H,.35,12.37,1.044,'peach')
                box(k*w*.5,0,H+1.044,.42,12.463,.106,'ivory')
        with batch(name+' | 架空走廊、拱券和方格栏板'):
            for j in range(n*2+1):
                x=(j-n)*L/2
                box(x,-6.092,.268,.532,.66,F*2+.401,'panel')
                box(x,-6.092,.242,.592,.72,.481,'tileGrey')
                box(x,-6.101,F*2-.343,.692,.764,.781,'ledge')
                box(x,-6.502,F*2-.237,.337,.076,.366,'grout')
                # 一、二层为拱廊，三层保留中柱，往上的开间加倍。
                # 上两层的三联透花饰板位于完整开间中央。
                pier=F+.035 if j%2 else H-2*F-.401
                box(x,-6.109,2*F+.337,.577 if j%2 else .644,.659,pier,'endBrick')
                if j%2==0:box(x,-6.102,2*F+.357,.441,.72,H-2*F-.431,'redwall')
                if j<n*2:
                    x0=x+L/4
                    arch(x0,-6.088,2.955,L/2-.373,1.798,.434,.362,'mosaic','ledge')
                    badge(x0,-6.288,F+.459,1)
            for i in range(1,levels):
                z=.32+i*F
                box(0,-6.098,z-.12,w,.31,.941,'mosaic' if i!=2 else 'panel')
                box(0,-6.098,z+.821,w,.386,.082,'ivory')
                box(0,-6.098,z-.316,w+.09,.401,.201,'ledge' if i<=2 else 'peach')
                rail(0,-6.158,z+.898,w,.266,1.782,'aluminium',1,True)
                if i>=3:
                    for j in range(n):
                        badge((j+.5-n/2)*L,-6.291,z+.214)
            for k in (-1,1):
                box(k*(w*.5-.317),-6.031,2*F+.383,.43,.878,H-2*F-.486,'redwall')
                post(k*(w*.5-.164),6.241,.154,.083,H+.2,'ivory',8)
        with batch(name+' | 门窗、窗台、雨蓬与设备'):
            for i in range(levels):
                z=.32+F*i
                for j in range(n):
                    x=(j+.5-n/2)*L
                    sign=1 if j%2 else -1
                    fen(x+sign*L*.107,-3.527,z+1.002,L*.604,1.998,5,'ivory',glass(),.235,True)
                    entry(x-sign*L*.34,-3.525,z+.033,1.362,2.976,2,'maroon')
                    box(x-sign*L*.346,-3.678,z+3.139,.774,.064,.212,'spruce')
                    for k in [-1,1]:
                        with at(x+k*L*.245,6.056,180):
                            fen(0,0,z+.918,L*.393,2.134,4,'ivory',glass(),.235,True,.156)
                            box(0,-.098,z+3.155,L*.429,.315,.102,'ivory')
                            if (j*3+i+(1 if k<0 else 0))%4==0:
                                finned_unit(-L*.107,0,z+.182,.966)
                    if i==levels-1:
                        box(x,6.413,z+3.225,L+.026,.841,.157,'stone')
                        for m in [-1,1]:
                            beam((x+m*L*.429,6.057,z+2.634),(x+m*L*.429,6.751,z+3.206),.061,.081,'aluminium')
                for k in [-1,1]:
                    with at(k*w/2,1.286,k*90):
                        fen(1.41,0,z+1.31,1.73,1.63,2,'chalk',glass(),.244,True)
            for k in (-1,1):
                steps(k*(w/2-L*.5),-7.41,.012,L-.31,1.013,.315,2)
        with batch(name+' | 屋顶设备、天沟及检修构件'):
            box(0,-.04,H+.237,w-.35,11.8,.075,'darkroof' if not terrace else 'warmroof')
            for i in range(n*2-1):
                box((i+1-n)*L*.5,-.05,H+.31,.033,11.72,.024,'roof')
            for k in [-1,1]:
                box(0,k*5.341,H+.319,w-.59,.147,.052,'steel')
                box(0,k*5.712,H+.311,w-.59,.211,.033,'flint')
                for j in range(n):
                    x=(j+.5-n/2)*L
                    if k<0 and j%2==1:
                        roof_unit(x,-4.2,H+.313,2.2,1.217,.77)
                    if k>0 and j%3==1:
                        post(x,4.547,H+.314,.298,.813,'aluminium')
                        post(x,4.547,H+1.11,.374,.112,'steel')
            for j in [-1,1]:
                X=j*(w/2-3.108)
                if not dome or j>0:
                    box(X,1.447,H+.329,3.52,4.16,1.93,'peach')
                    box(X,1.447,H+2.258,3.81,4.43,.225,'ivory')
                    fen(X,-.644,H+.705,1.865,.958,3,'ivory','g4',0,False)
            if terrace:
                for i in range(2):rail(0,(-1 if i else 1)*6.1,H+1.12,w,.58,2.18,'iron',2)
            if dome:observatory(-w*.5+9.61,0,H+.31)
def observatory(x,y,z):
    with at(x,y,0,z):
        post(0,0,0,5.61,.39,'stone',40)
        post(0,0,.39,4.58,1.461,'panel',40)
        for i in range(20):
            with at(0,0,18*i):box(0,-4.539,.67,1.1,.138,.69,'g4')
        post(0,0,1.81,4.808,.315,'chalk',40)
        post(0,0,2.126,4.55,.235,'steel',40)
        m=48
        def pt(i,j,r=4.436):
            a=tau*i/m;b=(pi/2)*j/14
            return r*cos(a)*cos(b),r*sin(a)*cos(b),2.285+r*sin(b)
        strip_mesh([[pt(i,j) for i in range(m)] for j in range(14)],'pearl',True,True)
        post(0,0,6.687,.526,.041,'ivory',24)
        for j in range(0,48,4):
            rod([pt(j,i) for i in range(15)],.051,'aluminium',6)
        for x in [-.46,.46]:
            rod([(x,4.43*cos(pi*i/27.),2.31+4.43*sin(pi*i/27.)) for i in range(28)],.141,'ivory',8)
        railing_ring(0,0,.38,5.29,.994,32)

def stair_end(label,x,y,ang=0):
    with assembly(label,x,y,ang,.13):
        F=FLOOR
        with batch(label+' | 竖向梯井'):
            box(0,-.31,-.149,5.39,8.396,.364,'stone')
            box(0,1.823,.07,5.28,4.11,20.63,'peach')
            box(0,-.421,.164,5.19,.442,20.53,'mosaic')
            for s in (-1,1):
                box(2.373*s,-.96,.149,.41,6.96,20.48,'stripe')
                post(2.622*s,1.74,.13,.072,20.6,'ivory',8)
            for j in range(6):
                z=.32+F*j
                box(0,-1.156,z-.243,5.36,6.582,.252,'stone')
                if j<5:fen(0,-.644,z+.953,3.66,2.313,4,'aluminium','g4',.32,False)
            for k in [-1,1]:
                with at(k*2.651,.454,k*90):
                    for j in range(5):
                        fen(.74,0,1.42+j*F,1.37,2.235,2,'ivory',glass(),.23,True)
            with at(0,3.882,180):
                for i in range(5):
                    fen(0,0,1.03+i*F,2.704,2.384,3,'ivory','g7',.205,True)
                for u in [-2.33,2.33]:box(u,-.03,.134,.23,.20,20.448,'milk')
            for j in range(1,4):
                height=.32+F*(j+.5)
                round_hole(4.57,-4.437,height,F,1.236,'endBrick','ivory')
                # Circular reveal, sill and dark drain vent as in courtyard photographs.
                box(0,-4.319,height-1.128,1.161,.218,.113,'ivory')
                stick((0,-4.377,height-1.475),(0,-4.501,height-1.475),.135,'iron',16)
                for dz in [-.06,.013,.076]:box(0,-4.512,height-1.49+dz,.209,.017,.019,'aluminium')
            for j in [0,4]:
                for s in [-1,1]:box(2.11*s,-4.391,.32+j*F,.521,.41,F,'panel')
                if j:rail(0,-4.361,.32+j*F,4.11,.941,1.02)
            box(0,-.353,19.8,5.75,8.539,.681,'mosaic')
            box(0,-.353,20.48,5.88,8.752,.25,'ivory')
            box(0,-.353,20.732,5.46,8.29,.066,'roof')
            box(0,-1.76,20.785,3.642,3.9,.242,'aluminium')
            pyramid(0,-1.76,21.03,3.56,3.83,.892,'skyglass','iron')
def helical(label,x,y,ang=0):
    with assembly(label,x,y,ang,.12):
        with batch(label+' | 扇形踏步'):
            box(0,2.932,-.164,11.,5.83,FLOOR*5+.884,'panel')
            for s in [-1,1]:
                box(s*5.15,.21,-.159,.428,1.455,FLOOR*5+2.613,'ivory')
            def curve(r,t,z):return (-r*cos(t*pi),-r*sin(t*pi),z+t*FLOOR)
            for j in range(5):
                z=.32+j*FLOOR
                entry(0,0,z+.025,4.21,3.02,4,'steel')
                box(0,-.244,z-.264,10.3,1.655,.279,'ledge')
                if j==4:continue
                strip_mesh([[curve(r,i/58,z-.301) for i in range(59)] for r in (2.051,4.652)],'ivory',True)
                for i in range(26):
                    a=i/26;b=(i+1)/26
                    ps=[curve(r,t,z)[:2] for r,t in [(2.057,a),(4.625,a),(4.625,b),(2.057,b)]]
                    pad(ps,z+FLOOR*b-.37,.329,'steps')
                    pad(ps,z+FLOOR*b-.045,.047,'ivory')
                    segment(ps[0],ps[1],z+FLOOR*b+.002,.041,.006,'ash')
                for r in (2.051,4.652):
                    rows=[[curve(r,i/72,z+d) for i in range(73)] for d in [-.498,.06]]
                    strip_mesh(rows,'ivory',True)
                    for i in range(53):
                        X,Y,H=curve(r,i/52,z)
                        post(X,Y,H+.039,.029,1.11,'aluminium',6)
                        if i%4==0:post(X,Y,H+.018,.054,.158,'steel',8)
                    for d in [.218,.832,.987,1.143]:
                        rod([curve(r,i/58,z+d) for i in range(59)],.047 if d>1 else .021,'aluminium' if d>1 else 'iron',7)
            # Piers carry the top landing above the entrance to the gallery.
            for k in [-1,1]:
                box(k*4.834,.012,-.146,.371,.891,21.446,'panel')
                box(k*4.834,.012,21.296,.512,.972,.137,'ivory')
            box(0,2.412,FLOOR*5+.75,10.957,6.098,.264,'chalk')
            box(0,2.412,FLOOR*5+1.015,10.957,6.098,.093,'roof')
def bridge(label,a,b,w=3.28,n=5,glazed=False,base=1):
    X,Y,angle,L=between(a,b)
    with assembly(label,X,Y,angle,.12+(abs(angle)%181)*.00043+(X%4)*.005):
        with batch(label+' | 架空通廊'):
            for j in range(base,n):
                z=.32+j*FLOOR
                box(0,0,z-.37,L,w,.37,'panel')
                box(0,0,z-.036,L,w,.086,'paving')
                for s in [-1,1]:
                    box(0,s*(w/2-.085),z,L,.167,.841,'mosaic')
                    if not glazed:
                        box(0,s*(w/2-.085),z+.84,L,.241,.097,'ledge')
                        rail(0,s*(w/2-.085),z+.936,L,.214,2.13,'aluminium',1)
                    else:
                        with at(0,s*w*.5,180 if s>0 else 0):
                            fen(0,0,z+.837,L-.09,2.57,max(2,round(L/1.42)),'aluminium','g3',.23,False)
            for j in range(max(1,ceil(L/6.1))+1):
                xx=L*(j/ceil(L/6.1)-.5)
                for sign in [-1,1]:
                    box(xx,sign*(w*.5-.142),-.241,.38,.398,.599+FLOOR*n,'panel')
            box(0,0,n*FLOOR+.12,L+.47,w+.53,.489,'ivory')
            box(0,0,n*FLOOR+.616,L+.18,w+.13,.073,'roof')
            if glazed:
                arcpts=arc(0,n*FLOOR+.296,w*.548,27,153,20)
                arcpts=[(x,(y-n*FLOOR-.296)*.59+n*FLOOR+.296) for x,y in arcpts]
                with at(0,0,90):
                    front(arcpts+[(arcpts[-1][0],n*FLOOR+.63),(arcpts[0][0],n*FLOOR+.63)],0,L,'skyglass')
                    for i in range(ceil(L/2)+1):
                        rod([(x,-L*.5+L*i/ceil(L/2),z+.033) for x,z in arcpts],.046,'aluminium',7)


def court_garden(x,y,L,W,label,color='moss',windows=False):
    # The raised garden has two skylights, an offset band of red-leaf
    # shrubs and an openwork balustrade. No shrubs in the circulation aisles.
    with assembly(label,x,y,0,.077):
        with batch(label+' | 地坪、带状花岗石与树池'):
            box(0,0,-.106,L,W,.177,'paving')
            for k in [-1,1]:
                box(0,k*(W*.5-1.3),.071,L,.192,.011,'stoneRed')
                box(0,k*(W*.5-.88),.071,L,.047,.007,'grout')
            for k in range(3):
                X=(k-1)*(L/2-1.32)
                box(X,0,.071,.17,W,.011,'stoneRed')
            n=round(L/.94)
            for i in range(1,n):line((i/n-.5)*L,0,.015,W,.076,'grout')
            for i in range(1,23):line(0,(i/23-.5)*W,L,.015,.077,'grout')
            for j in [-1,1]:
                X=j*L*.249
                a=L*.404/2;b=W*.527/2
                notch=2.145
                p=[(-a,-b),(-a+notch,-b),(-a+notch,-b-.88),(a-notch,-b-.88),
                   (a-notch,-b),(a,-b),(a,b),(a-notch,b),(a-notch,b+.88),
                   (-a+notch,b+.88),(-a+notch,b),(-a,b)]
                with at(X,0):
                    pad(p,.075,.409,'tileGrey')
                    ribbon(p,.484,.219,'ledge',.083,True)
                    pad(offset(p,-.096,True),.481,.056,color)
                    if windows:
                        pitch=j*1.126
                        box(pitch,0,.529,6.12,6.12,.277,'tileGrey')
                        box(pitch,0,.804,6.24,6.24,.131,'ledge')
                        pyramid(pitch,0,.933,5.859,5.859,2.078,'gardenGlass','steel')
                        # 四坡玻璃天窗，分格压条随坡折向屋脊。
                        with at(pitch,0):
                            for ang in [0,90,180,270]:
                                with at(0,0,ang):
                                    for k in [-2,-1,1,2]:
                                        t=abs(k)/3
                                        stick((.9765*k,-2.9295,.945),(.9765*k,-2.9295*t,.945+2.078*(1-t)),.017,'aluminium',6)
                                    for f in [.333,.668]:
                                        u=2.9295*(1-f)
                                        stick((-u,-u,.945+2.078*f),(u,-u,.945+2.078*f),.015,'aluminium',6)
                            post(0,0,2.974,.112,.101,'steel',8)
                            post(0,0,3.064,.174,.141,'aluminium',4,.041)
                        state=SEED.getstate()
                        for k in (-1,1):
                            hedge(0,k*5.622,11.93,.572,.38,.537,'hedgeL')
                            hedge(-j*5.53,k*2.321,2.41,.83,.413,.537,'berries')
                        SEED.setstate(state)
                        hedge(pitch,3.456,6.98,.917,.538,.537,'berries')
                        hedge(pitch,-3.456,6.98,.917,.538,.537,'berries')
                        for k in (-1,1):
                            hedge(pitch+3.425*k,0,.935,6.04,.567,.537,'berries')
                            hedge(k*(a-.792),0,.931,2*b-.735,.479,.537,'hedgeL')
                        for k in [-1,1]:
                            for u in range(5):
                                sx=(u-2)*(a-.603)/2
                                shrub(sx,k*(b-.981),.67,.539,0 if u%2==0 else 1)
                        tree(-j*5.327,.379,.347,'榉树',.539,variant=rng.randrange(2))
                        tree(j*5.836,-.524,.409,'榉树',.54)
                        shrub(j*5.634,2.264,.717,.539,4)
                        shrub(j*5.719,-2.601,.811,.539,2)
                    else:
                        tree(0,0,.953 if j>0 else 1.111,'雪松' if j>0 else '银杏',.54)
                        for k in [-1,1]:
                            hedge(0,k*(b-.809),L*.379,.921,.36,.533,'hedgeL' if j>0 else 'hedge')
                            shrub(3.02*k,.32,1.071,.539,2 if j>0 else 3)
                            for t in [-1,1]:shrub(k*L*.133,(b-2.432)*t,.809,.539,(2+j+k+t)%4)
            # Individual raised beds for the trees on the edge of the courtyard.
            for side in [-1,1]:
                Y=side*(W*.5-1.157)
                for d in (-1,1):
                    X=d*L*.255
                    m=L*.362
                    box(X,Y,.088,m,1.516,.312,'tileGrey')
                    box(X,Y,.399,m+.132,1.624,.111,'ledge')
                    box(X,Y,.51,m-.108,1.372,.069,'moss')
                    for i in range(7):
                        dx=m*(i-3)/7.62
                        shrub(X+dx,Y,.578 if i%3 else .68,.576,(i+side+d)%4)
                    if windows:
                        tree(X,Y,.448,'榉树',.56)
        if windows:
            with batch(label+' | 石质栏板、镂空回纹与压顶'):
                # A low service wall along the north edge of the light court.
                Y=W*.5-.052
                box(0,Y,.019,L,.403,.843,'tileGrey')
                box(0,Y,.861,L+.06,.444,.117,'ledge')
                n=int(L/1.41)
                for j in range(n+1):
                    xx=(j/n-.5)*L
                    box(xx,Y,.978,.129,.162,.69,'ivory')
                    if j<n:
                        for k in [-1,1]:
                            beam((xx+.054,Y,1.318-.292*k),(xx+L/n-.054,Y,1.318+.292*k),.079,.069,'ivory')
                box(0,Y,1.661,L+.12,.233,.102,'ledge')
                stick((-L/2,Y,1.774),(L/2,Y,1.774),.058,'aluminium',10)

def school():
    log('教学区 / 折线楼群、连廊、采光小院与旋梯')
    group('04  教学区')
    with assembly('教学区 · 东西排布',20,86,-39):
        group('04a  教学楼群','04  教学区')
        classroom('教学楼 | 南排',19.93,0,42.,6)
        stair_end('圆窗梯厅 / 南排',-3.57,1.71,180)
        classroom('教学楼 | 中排西翼',26.3,38.,42.91,6)
        stair_end('圆窗梯厅 / 中排西翼',2.387,39.73,180)
        stair_end('圆窗梯厅 / 中排连廊',44.749,50.126,-90)
        classroom('教学楼 | 中排东翼',66.93,53.13,43.67,6)
        stair_end('圆窗梯厅 / 中排东翼',91.24,54.812,180)
        classroom('教学楼 | 北排',24.72,76.34,60.87,8,5,1,True)
        stair_end('圆窗梯厅 / 北排',-8.242,77.931,180)
        stair_end('楼梯厅 / 北排东',57.587,77.931,180)
        group('04b  连廊与旋梯','04  教学区')
        helical('层叠式弧形楼梯',39.985,18.37,-90)
        bridge('南排至旋梯',(42.33,-.4),(42.33,13.63),4.12,5,True)
        bridge('旋梯至中排',(42.33,23.21),(42.33,32.1),4.125,5,True)
        bridge('中排错层廊道',(46.341,44.159),(46.341,47.826),3.812)
        bridge('中排至北排',(49.74,58.922),(49.74,70.441),3.92)
        bridge('北廊',(50.55,82.446),(50.55,96.02),3.34,4,True)
        group('04c  庭院与花园','04  教学区')
        court_garden(17.08,18.71,33.6,20.4,'教学南庭',windows=False)
        court_garden(20.17,57.05,42.46,20.4,'采光庭院',windows=True)
        with batch('内庭 | 树池、步道与坐凳'):
            for u,v,sz in [(34.052,24.06,.909),(36.5,12,1.149),(48.612,15.815,.787),(37.226,27.71,.709),
                           (-.47,56.89,.94),(5.9,26.15,.741),(38.,66.988,.825)]:
                box(u,v,-.027,2.03,2.03,.459,'stone')
                box(u,v,.43,1.777,1.777,.047,'soil')
                tree(u,v,sz,'雪松',.468)
    group('04a  教学楼群','04  教学区')
    classroom('教学楼 | 横翼',79.6,55.87,34.62,5,5,-1,True)
    stair_end('圆窗梯厅 / 横翼',99.341,54.11)
    group('04b  连廊与旋梯','04  教学区')
    bridge('连廊 / 横翼西端',(51.741,59.321),(62.44,56.991),3.664,5)
    bridge('连廊 / 横翼东端',(101.34,55.702),(115.887,55.702),3.444,5)
    bridge('连廊 / 东端转角',(115.877,54.368),(115.877,71.71),3.501,5)
    bridge('连廊 / 行政楼北端',(56.65,57.61),(56.65,32.749),3.821,4,True)
    bridge('连廊 / 行政楼转折',(56.65,32.761),(40.64,32.761),3.821,4,True)
    group('04a  教学楼群','04  教学区')
    with assembly('东北角 · 教学综合体'):
        with at(107.15,146.12,-39):
            classroom('综合楼 | 北翼',0,0,36.82,5,6,-1,True,True)
            stair_end('楼梯厅 / 东北',-20.66,1.591,180)
        with at(125.54,115.84,-91.94):
            classroom('综合楼 | 东翼',0,0,37.93,5,6,-1,True)
    group('04b  连廊与旋梯','04  教学区')
    bridge('北楼转接',(115.33,112.49),(122.32,112.49),3.84,5)


# ── 行政楼与五四堂前院 ─────────────────────────────────────────────────────
def office_section(x,y,a,w,d,floors,n,corner=False,endcaps=True,roof_step=0.):
    # 交接的两段采用轻微高差，避免楼层和转角处的压顶共面。
    F=3.84
    H=floors*F+.366+roof_step
    with at(x,y,a,.016 if roof_step else 0.):
        with batch('行政楼 | 象牙白外墙和层间横梁',.024):
            box(0,0,-.158,w+.51,d+.51,.534,'stone')
            box(0,0,.376,w,d,H-.376,'panel')
            box(0,0,.376,w+.15,d+.15,.512,'stone')
            for i in range(1,floors):
                box(0,0,.222+i*F,w+.248,d+.247,.241,'ivory')
            for k in [-1,1]:
                for t in [-1,1]:
                    box(k*(w/2-.318),t*d/2,.382,.636,.331,H-.39,'chalk')
            parapet(w,d,H,.918,'chalk')
            for k in range(1,n):
                box((k-n*.5)*w/n,0,H+.163,.047,d-.31,.033,'concrete')
        with batch('行政楼 | 深窗套、百叶与挑檐'):
            for side in [0,180]:
                with at(0,0,side):
                    for i in range(floors):
                        z=i*F+.385
                        for j in range(n):
                            X=(j+.5-n*.5)*w/n
                            if i==0 and (j==n//2 or j==n//2-1) and side==0:
                                entry(X,-d/2-.009,z+.025,w/n*.833,3.122,4,'iron')
                            else:
                                fen(X,-d/2-.017,z+.88,w/n*.646,2.311,3,'steel',glass(),.236,True,.153,.102)
                                box(X,-d/2-.191,z+3.235,w/n*.739,.415,.115,'ivory')
                                if i>0 and j%2==1 and side==180:
                                    finned_unit(X+.27,-d/2,z+.16)
                            if i==floors-1:
                                for K in [-1,1]:
                                    box(X+K*w/n*.393,-d/2-.365,z+.123,.206,.644,4.942,'ivory')
                        if not side and i==0:
                            box(0,-d/2-1.08,z+3.276,w/n*2.195,2.367,.314,'milk')
                            steps(0,-d/2-1.792,.007,w/n*2.34,1.786,.386,3)
                    box(0,-d/2-.513,H+.696,w+.45,1.156,.244,'ivory')
                    for j in range(n):
                        box((j+.5-n/2)*w/n,-d/2-.347,H+.91,w/n*.872,.634,.117,'ledge')
            if endcaps:
                for k in [-1,1]:
                    with at(k*w/2,0,90*k):
                        for i in range(floors):
                            for j in [-1,1]:
                                fen(j*d*.222,0,.383+i*F+1.02,d*.271,2.161,3,'iron',glass(),.243,True,.161)
            if corner:
                for k in range(3):
                    roof_unit((k-1)*3.06,2.564,H+.159,2.39,1.3,.886)
def office():
    group('07  行政楼与东侧组团')
    log('五四堂周边 / 折线行政楼、门廊与通透楼梯间')
    with assembly('行政楼 · 折线院落',0,0,0,.115):
        office_section(36.02,18.95,-28.71,27.83,11.56,5,6,True,False)
        office_section(54.51,13.27,0,13.54,12.81,5,3,False,False,roof_step=.183)
        office_section(50.37,-14.241,-1.8,19.15,10.22,4,4,False,True)
        office_section(51.14,-1.517,-90.0,18.26,9.64,4,4,False,False,roof_step=.109)
        with batch('行政楼 | 西山墙、挑廊与檐口',.023):
            box(48.968,14.478,.012,6.66,8.169,19.556,'panel')
            w=[(14.34,18.94),(19.27,14.33),(26.764,15.47),(30.058,24.95),
               (30.058,32.744),(18.313,32.744),(14.34,29.011)]
            pad(w,-.135,.799,'stone')
            pad(w,.657,19.28,'peach')
            pad(w,19.946,.411,'chalk')
            pad(w,20.362,.076,'roof')
            ribbon(w,20.421,.344,'ivory',.732,True)
            ribbon(w,21.153,.46,'ledge',.103,True)
            for i in range(5):
                ribbon(w,.391+i*3.89,.24,'ivory',.191,True)
            box(22.442,25.92,20.46,6.51,7.72,2.585,'mosaic')
            box(22.442,25.92,23.045,6.919,8.056,.312,'chalk')
            box(22.442,25.92,23.35,6.507,7.77,.045,'warmroof')
            box(33.66,30.466,-.134,13.64,8.3,15.964,'panel')
            parapet_z=15.82
            box(33.66,30.466,parapet_z,13.94,8.59,.422,'ivory')
            box(33.66,30.466,16.246,13.54,8.227,.083,'roof')
            for sign in [-1,1]:
                box(33.66+sign*6.726,30.466,16.32,.197,8.31,.64,'ivory')
            for j in range(4):
                for k in range(3):
                    with at(30.+k*4.064,34.676,180):
                        fen(0,0,1.49+j*3.839,2.68,2.3,3,'aluminium')
        with batch('行政楼 | 通高玻璃转角及白色格栅'):
            for i in [0,1,5,6]:
                a=w[i];b=w[(i+1)%len(w)]
                X,Y,ang,L=between(a,b)
                with at(X,Y,ang):
                    if i!=6:
                        for j in range(5):
                            fen(0,-.047,.429+3.873*j,L-.833,3.501,round(L/1.382),'ivory',glass(),.286,False,.264)
                    else:
                        for x in [-L*.43,L*.43]:box(x,-.039,.223,.51,.598,19.997,'ivory')
                        for j in [0,1,2,3,4]:
                            fen(-L*.203,-.041,1.455+j*3.816,1.891,2.211,2,'ivory','g4',.294)
                        box(L*.161,-.017,.659,3.33,.432,18.997,'mosaic')
                        crest(L*.161,-.257,16.96,1.044)
            for k in [-1,1]:
                post(18.534,19.11+k*3.713,.218,.266,19.788,'ivory',16)
            for j in range(5):
                X=45+j*2.69
                box(X,-19.703,15.718,.28,.56,2.48,'ivory')
            box(50.36,-19.643,18.176,11.32,.676,.284,'ivory')
            for j in [-1,1]:
                with at(50.4+j*4.829,-13.88):
                    box(0,0,16.047,4.208,1.39,.474,'stone')
                    hedge(0,0,3.97,1.18,.68,16.521)
            for i in range(5):
                X=43.38+i*3.52
                arch(X,-19.622,14.389,3.217,1.441,.646,.53,'panel','ivory')
                for k in [-1,1]:box(X+k*1.601,-19.617,11.734,.36,.557,3.115,'ivory')
        with batch('行政楼 | 门廊、门前平台与旗台'):
            box(32.62,-5.273,-.13,24.076,17.987,.339,'paving')
            for i in range(10):
                box(22.086+2.36*i,-5.273,.211,.046,17.972,.021,'grout')
            for i in range(7):box(32.62,-12.231+i*2.392,.211,24.062,.051,.021,'grout')
            box(34.36,5.63,-.137,11.425,6.393,.661,'steps')
            pad([(28.598,2.41),(40.126,2.41),(40.126,10.71),(28.598,16.87)],4.59,.379,'ivory')
            for x in [29.221,32.61,36.01,39.41]:
                post(x,3.133,.49,.233,4.126,'ivory',18)
                post(x,3.133,.48,.354,.31,'stone',18)
            steps(34.36,.876,.199,11.43,1.562,.333,2)
            # Glazed vestibule under the projecting portico
            box(34.344,10.968,-.13,10.813,10.124,.656,'paving')
            box(34.344,11.533,.532,10.457,10.638,4.063,'g5')
            entry(34.344,6.194,.526,6.36,3.847,6,'aluminium')
            for k in [-1,1]:
                fen(34.344+k*4.201,6.183,.595,1.975,3.902,2,'aluminium','g1',.23,False)
                with at(34.344+k*5.244,11.337,k*90):
                    fen(0,0,.573,10.151,3.936,7,'ivory','g2',.214,False)
            box(34.36,2.417,4.779,11.53,.14,.361,'ledge')
            for j in range(8):
                x=29.394+1.431*j
                box(x,4.369,4.418,.123,3.88,.192,'ivory')
                post(x,3.635,4.396,.116,.057,'light',10)

            box(31.39,-7.717,.212,5.81,2.8,.26,'tileGrey')
            box(31.39,-7.717,.47,5.98,2.88,.126,'chalk')
            box(31.39,-7.717,.587,4.338,1.861,.277,'stone')
            flag(31.39,-7.717,.855,13.14,2.6,-13)
            for k in [-1,1]:post(31.39+k*1.62,-7.717,.855,.066,11.52,'aluminium',12,.037)

def modern_block(label,x,y,ang,w,d,floors,n,main='panel',trim='ivory',style=0):
    with assembly(label,x,y,ang,.123+(abs(x)%13)*.0023) as ob:
        ob['外观依据']='影像比例与轮廓估算'
        F=3.719 if not style else 3.92
        H=floors*F+.38
        with batch(label+' | 基座与屋面',.02):
            box(0,0,-.172,w+.416,d+.41,.534,'steps')
            box(0,0,.362,w,d,H-.362,main)
            box(0,0,.362,w+.117,d+.117,.455,'flint')
            parapet(w,d,H,1.019,trim)
            for i in range(1,floors):
                box(0,0,i*F+.321,w+.121,d+.121,.12,trim)
            for j in range(n+1):
                box((j-n*.5)*(w-.46)/n,0,H+.175,.061,d-.34,.021,'flint')
            box(w*.5-4.457,d*.5-4.133,H+.166,5.301,5.473,2.377,main)
            box(w*.5-4.457,d*.5-4.133,H+2.543,5.709,5.82,.243,trim)
            fen(w*.5-4.457,d*.5-6.903,H+.712,2.59,1.332,3,'steel','g0',.217)
            for j in range(int(w/10)):
                roof_unit(-w/2+3.628+j*4.461,-d/2+2.918,H+.163,2.93,1.653,.8)
            for j in range(2):
                box(-w/2+3.629+j*4.831,d/2-2.08,H+.153,3.988,1.65,.463,'roof')
                box(-w/2+3.629+j*4.831,d/2-2.08,H+.616,4.066,1.683,.131,'aluminium')
        with batch(label+' | 窗带、窗间墙与金属竖梃'):
            for a in [0,180]:
                with at(0,0,a):
                    L=(w-1.081)/n
                    for i in range(floors):
                        z=.361+i*F
                        box(0,-d/2-.041,z+.21,w-1.21,.159,.21,'pearl' if style else 'stone')
                        for j in range(n):
                            x=(j+.5-n*.5)*L
                            if i==0 and abs(x)<L*.886 and not a:
                                entry(x,-d/2-.075,z+.02,L*.921,3.046,4,'iron')
                            elif style:
                                fen(x,-d/2-.078,z+.805,L*.922,2.629,4,'iron',glass(),.276,False,.142)
                                box(x,-d/2-.126,z+.415,L,.236,.368,'steel')
                            else:
                                fen(x,-d/2-.078,z+.843,L*.749,2.18,3,'steel',glass(),.282,True,.137)
                            if not style and i%2==1 and j%2==1:
                                finned_unit(x-.081,-d*.5,z+.132,1.24)
                    for j in range(n+1):
                        x=(j-n/2)*L
                        if j in [0,n] or (j%3==1 and style):
                            box(x,-d/2-.191,.358,.617,.61,H,trim if j%2 else main)
                        else:box(x,-d/2-.163,.358,.148,.303,H-.212,'aluminium' if style else trim)
                    if style:
                        box(0,-d/2-.337,H-.062,w+.396,.813,.751,trim)
                        for i in range(1,floors):
                            box(0,-d/2-.19,.113+i*F,w+.037,.42,.307,trim)
                    else:
                        box(0,-d/2-.073,H-.44,w-.05,.243,.33,'pearl')
                    if not a:
                        box(0,-d/2-1.451,3.638,L*2+.829,3.028,.36,trim)
                        for x in [-L,L]:
                            post(x,-d/2-2.461,.277,.141,3.388,'aluminium',12)
                        steps(0,-d/2-2.612,.026,L*2+1.534,2.611,.354,3)
                    with at(w*.5,0,90):
                        for k in [-1,1]:
                            box(k*(d*.5-.349),-.027,.338,.68,.422,H+.14,trim)
                        if style==2:
                            for k in [-1,1]:
                                box(k*d*.202,-.096,.353,d*.295,.207,H-.062,'panel')
                            for i in range(floors):
                                fen(0,-.101,.679+i*F,1.992,3.33,2,'steel','g0',.37,False)
                        else:
                            for i in range(floors):
                                for k in [-1,1]:
                                    fen(k*d*.19,-.028,1.37+i*F,d*.258,2.147,3,'steel',glass(),.21)
                            if style:
                                for x in [-1.1,-.56,0,.56,1.1]:box(x,-.202,.746,.104,.46,H-.659,'aluminium')
def east():
    group('07  行政楼与东侧组团')
    log('东侧组团 / 实验楼、灰白窗带、平台和风雨廊')
    modern_block('实验楼 | 西面长窗',97.214,3.189,-90.32,44.855,15.645,5,9,style=1)
    modern_block('实验楼 | 北端',112.62,17.114,0,15.583,16.216,5,3,style=2)
    modern_block('实验楼 | 南端',112.65,-12.439,0,15.576,13.986,5,3,style=2)
    with batch('实验楼 | 平屋顶内院与穿廊'):
        box(112.61,1.693,.114,15.328,14.644,4.112,'panel')
        box(112.61,1.693,4.229,15.554,14.771,.241,'ivory')
        box(112.61,1.693,4.474,15.471,14.662,.098,'roof')
        with at(120.425,1.697,90):
            fen(0,0,1.,12.66,2.662,12,'aluminium','g1',.33,False)
        for j in range(4):
            box(109.+j*2.523,1.663,4.574,1.852,11.15,.344,'skyglass')
            for k in range(9):box(109.+j*2.523,-3.46+1.25*k,4.917,1.918,.072,.071,'aluminium')
    modern_block('东区 | 长窗楼',92.425,-57.98,-90.42,29.7,17.75,6,6,'panel','pearl',1)
    modern_block('东区 | 北翼',110.95,-42.382,-1.78,26.442,18.812,6,6,'pearl','ivory',2)
    modern_block('东区 | 南翼',105.375,-100.818,-2.33,35.629,17.632,6,8,'panel','chalk',2)
    with batch('东区 | 风雨走廊'):
        for y in [-82.246,-69.691,-57.136]:
            box(109.164,y,.079,3.85,12.558,.172,'steps')
            box(109.164,y,3.992,4.15,12.571,.352,'ivory')
            box(109.164,y,4.345,3.93,12.58,.152,'roof')
            for j in range(3):
                for k in [-1,1]:
                    box(109.164+k*1.755,y+(j-1.273)*4.186,.211,.31,.31,3.782,'aluminium')
        for y in [-78.21,-84.882]:
            box(93.84,y,.09,12.39,.269,.479,'concrete')
            box(93.84,y,.566,12.48,.318,.114,'ledge')
            box(93.84,y,2.376,12.527,.121,.191,'steel')
            for k in range(6):
                xx=87.76+2.434*k
                box(xx,y,.676,.122,.126,1.786,'iron')
                beam((xx,y,1.826),(xx,y+(-.784 if y>-79 else .784),2.547),.067,.088,'aluminium')
        box(93.84,-81.54,2.568,12.73,7.34,.12,'skyglass')
        for x in range(10):
            box(88.+x*1.31,-81.54,2.68,.102,7.422,.101,'aluminium')
def north():
    group('08  北侧楼群')
    modern_block('北楼 | 主楼',4.266,143.33,-1.21,44.727,17.369,5,10,'stone','milk',0)
    modern_block('北楼 | 沿园附楼',-37.51,109.16,-7.41,15.685,24.915,3,3,'tileGrey','ivory',0)
    modern_block('北楼 | 园侧短翼',-44.83,101.227,-6.73,12.549,10.086,3,3,'stone','ivory',0)
    with batch('北楼 | 玻璃门厅、金属挑檐与北门步道'):
        box(4.39,132.847,-.034,16.24,4.291,7.943,'g2')
        for j in range(6):
            q=(j-2.5)*2.919
            box(4.39+q,130.693,.17,.157,.215,7.658,'aluminium')
        for z in [1.073,3.194,4.318,6.824]:
            box(4.39,130.691,z,16.21,.247,.129,'aluminium')
        box(4.39,132.795,7.91,16.894,4.721,.326,'milk')
        entry(4.39,130.679,.367,8.791,3.341,6,'ivory')
        steps(4.39,127.6,.149,16.241,3.1,.287,3)
        box(35.771,154.84,-.031,5.456,6.121,3.272,'tileGrey')
        box(35.771,154.84,3.24,6.061,6.52,.299,'ivory')
        fen(35.771,151.754,.83,4.25,1.841,4,'aluminium','g2')
        with at(29.215,158.712,180):
            retract(-3.44,-1.071,0,.15,8)


# ── 用地、道路和围合。不是正方形通用底板，沿古田路、南宁路转角收边。 ──────
STREET=[(-116.41,-153.52),(56.53,-190.86),(65.49,-191.89),(73.48,-191.81),
        (81.717,-190.62),(90.251,-187.31),(98.254,-182.34),(106.75,-175.36),
        (114.52,-165.81),(120.32,-154.7),(123.54,-144.61),(124.89,-133.74),
        (126.17,-110.78),(128.91,-65.064),(132.72,-1.15),(136.89,72.511),
        (140.37,128.16),(138.62,135.466),(132.884,142.023),(111.954,163.637)]
SIDE=[(107.23,167.734),(88.56,168.436),(38.731,162.226),(-37.95,163.754),
      (-63.85,111.13),(-100.72,41.112),(-118.961,6.41)]
SITE=STREET+SIDE
def offset(p,w,closed=False):
    a=[]
    for i,q in enumerate(p):
        u=Vector(q)-Vector(p[i-1]) if i or closed else Vector(p[1])-Vector(q)
        v=Vector(p[(i+1)%len(p)])-Vector(q) if i+1<len(p) or closed else u.copy()
        u.normalize();v.normalize()
        t=(u+v).normalized()
        d=(w[i] if type(w)==list else w)/max(t.dot(v),.4)
        a.append((q[0]+t.y*d,q[1]-t.x*d))
    return a
def verge(pts,d1,d2,z,h,mat):
    a=offset(pts,d1);b=offset(pts,d2)
    pad(a+b[::-1],z,h,mat)
def ground():
    group('01  沙盘与道路')
    log('地块 / 弧形街角、古田东路与分层底座 · %.0f 平方米'%area(SITE))
    S['建模地块面积 m²']=round(area(SITE),1)
    reg=offset(SITE,[22.66]*8+[21.44,19.018,16.9,15.2]+[14.02]*8+[3.281]*len(SIDE),True)
    reg[0]=(-124.41,-174.968)
    reg[-1]=(-122.248,6.621)
    reg[len(STREET)-1]=(121.053,174.161)
    with batch('沙盘 | 分层基座与金属细边',.109):
        pad(offset(reg,-.94,True),-5.9,.83,'charcoal')
        pad(offset(reg,-.42,True),-5.07,.201,'bronzeGold')
        pad(reg,-4.869,3.86,'base')
        pad(offset(reg,.015,True),-1.008,.144,'goldstone')
        pad(reg,-.86,.792,'base')
    with batch('校地 | 街区边界'):
        pad(offset(reg,-.33,True),-.072,.047,'paving')
        pad(SITE,-.03,.042,'turf')
        ribbon(SITE,.011,.441,'stone',.06,True)
    with batch('古田东路与街角 | 车道、隔离带与路缘'):
        roadWidth=[20.493]*8+[19.284,17.43,15.12,13.718]+[12.075]*8
        verge(STREET,2.91,roadWidth,-.026,.032,'asphalt')
        verge(STREET,.027,2.924,.008,.085,'paving')
        verge(STREET,2.794,3.065,.009,.111,'stone')
        verge(STREET,roadWidth,[r+.241 for r in roadWidth],-.019,.122,'stone')
        road=STREET[:8]
        verge(road,10.477,12.923,.01,.168,'stone')
        verge(road,10.626,12.783,.179,.059,'moss')
        for s in [3.642,19.951]:ribbon(offset(road,s),.013,.134,'whiteLine')
        ribbon(offset(STREET[11:],3.545),.011,.117,'whiteLine')
        ribbon(offset(STREET[11:],11.445),.012,.117,'whiteLine')
        ribbon(offset(STREET[11:],7.53),.013,.116,'sun')
        X,Y,a,L=between(STREET[0],STREET[1])
        with at(STREET[0][0],STREET[0][1],a):
            for i in range(28):
                x=3.12+i*6.255
                if not 106<x<139:
                    for y in [-6.947,-16.722]:
                        line(x,y,3.17,.148,.014,'whiteLine')
            for x in [110.621,135.73]:
                for k in range(10):
                    line(x,-3.551-.703*k,3.962,.347,.018,'whiteLine')
                    line(x,-13.417-.703*k,3.962,.347,.018,'whiteLine')
                box(x,-11.72,.243,4.19,2.55,.046,'paving')
                line(x-2.652,-16.736,.231,7.052,.018,'whiteLine')
                line(x+2.652,-6.836,.231,6.871,.018,'whiteLine')
            # Keep-clear hatched area between pedestrian crossings
            for j in range(-2,3):
                segment((122+j*3.216-3.0,-3.797),(122+j*3.216+3.0,-10.216),.019,.121,.008,'sun')
                segment((122+j*3.216+3.0,-3.797),(122+j*3.216-3.0,-10.216),.019,.121,.008,'sun')
            for i in range(23):
                x=i*7.711+2.723
                if abs(x-110.621)>3.59 and abs(x-135.73)>3.59:
                    tree(x,-11.708,.486,'榉树',.241)
                    if i%2:hedge(x-2.06,-11.708,2.772,1.276,.42,.24)
            for x in [20.,59.,96.,153.]:
                for y,a1 in [(-5.04,180),(-18.118,0)]:
                    with at(x,y,a1):
                        pad([(-1.956,-.125),(.614,-.125),(.614,-.519),(2.161,0),(.614,.519),(.614,.125),(-1.956,.125)],.018,0,'whiteLine')
        for i in range(1,len(STREET)-1):
            p=STREET[i];q=STREET[i+1]
            n=int(math.dist(p,q)/6.6)
            for k in range(n):
                t=(k+.25)/n
                m=lerp(p,q,t)
                x,y,ang,L=between(p,q)
                with at(*m,ang):
                    if i<8:
                        for d in [-6.947,-16.722]:line(1.5,d,2.782,.136,.013,'whiteLine')
                    if i>11 and i<17 and k%2==0:
                        tree(.6,-1.265,.676,'榉树',.096)
    group('11  摄影台')
    with batch('摄影台 | 哑光背景') as q:
        box(0,0,-6.43,3000,3000,.513,'backdrop')
    q.ob.hide_select=True
    q.ob.display_type='WIRE'
    q.ob.hide_viewport=True

def boundary(a,b,frontage=False,solid=False):
    X,Y,ang,L=between(a,b)
    with at(X,Y,ang):
        N=round(L/(4.25 if frontage else 5.12)) or 1
        w=L/N
        for j in range(N+1):
            x=(j-N*.5)*w
            box(x,0,.07,.554,.621,2.326,'gymWhite' if frontage else 'panel')
            box(x,0,-.028,.701,.723,.452,'tileGrey')
            box(x,0,2.364,.688,.788,.193,'slate')
            box(x,0,2.556,.546,.651,.087,'stone')
        box(0,0,-.009,L,.375,.502,'endBrick' if frontage else 'tileGrey')
        box(0,0,.491,L,.461,.118,'stone')
        if solid:
            box(0,0,.598,L,.257,1.539,'stripe')
            box(0,0,2.114,L,.324,.14,'tileGrey')
        else:
            for z in [.724,1.932,2.099]:box(0,0,z,L,.076,.063,'iron')
            for j in range(N):
                n=round((w-.391)/(.183 if frontage else .248))
                for k in range(n):
                    x=(j-N*.5)*w+.287+(k+.5)*(w-.574)/n
                    box(x,0,.585,.037,.047,1.642,'iron')
                    if frontage and k%3==0:
                        post(x,0,2.227,.053,.111,'bronze',5,.006)
def fence():
    group('01  沙盘与道路')
    log('围墙 / 铁艺围栏和道路两侧树列')
    with batch('古田路 | 粉墙铁艺与门前花池'):
        boundary(STREET[0],(-13.124,-175.823),True)
        boundary((-13.124,-175.823),(-11.669,-166.176),True)
        boundary((24.045,-175.169),(28.811,-184.875),True)
        boundary((28.811,-184.875),STREET[1],True)
        for i in range(1,12):boundary(STREET[i],STREET[i+1],i<8)
        for k in [-1,1]:
            with at(-9.406 if k<0 else 25.117,-169.588 if k<0 else -181.217,-12.17):
                hedge(0,0,4.152,2.452,.85,.085)
        for i in range(14):
            x=-110.+i*6.926
            tree(x,-175.69-.216*x,.692,'香樟',.119)
        for i in range(7):tree(34+i*7.289,-175.226-i*1.545,.83,'香樟',.108)
    with batch('东北侧 | 沿街围墙'):
        for i in range(12,len(STREET)-1):boundary(STREET[i],STREET[i+1])
        for a,b in zip([STREET[-1]]+SIDE[:2],SIDE[:3]):boundary(a,b,solid=True)
        boundary(SIDE[2],(32.694,162.424),solid=True)
        boundary((25.202,162.601),SIDE[3],solid=True)
    with batch('西侧 | 实墙、压顶和壁柱'):
        for a,b in zip(SIDE[3:],SIDE[4:]+[STREET[0]]):boundary(a,b,solid=True)
def avenue():
    group('01  沙盘与道路')
    main=[(3.87,-171.9),(3.45,-155.4),(1.39,-126.743),(.326,-98.75),(.13,-51.74),
          (.67,-27.91),(.8,7.436),(.2,39.14),(.613,88.841),(1.318,126.753)]
    cross=[(-59.83,86.467),(-32.56,86.84),(-12.02,86.67),(.501,86.961),(13.31,87.41)]
    built=[]
    def path(ps,w,layer=.041,mat='mall',pave='paving',stripe=False):
        dh=.00051*len(built)
        built.append(ps)
        ribbon(ps,-.005,w+3.25,pave,.054+dh*.385)
        for s in [-1,1]:
            ribbon(offset(ps,s*(w*.5+.115)),.052,.248,'stone',.041+dh)
        ribbon(ps,.04,w,mat,.039+dh)
        if stripe:
            for s in [-1,1]:
                ribbon(offset(ps,s*(w*.5-.249)),layer+.027,.087,'fine')
    with batch('校内道路 | 主轴、转角和侧巷'):
        path(main,8.886,.044,'mall','paving')
        path([(-4.79,-28.811),(6.4,-28.424),(23.182,-28.31),(62.974,-28.31),(87.443,-27.623),(122.14,-26.452)],7.946,.045,'asphalt')
        path([(68.412,-115.719),(70.686,-106.61),(71.945,-81.447),(72.337,-56.21),(72.14,-28.04)],5.99,.041,'mall')
        path([(1.041,-122.74),(8.764,-122.711),(16.14,-120.98),(54.285,-120.77),(68.412,-115.719),(121.404,-116.31)],4.021,.048,'mall')
        path([(8.874,-26.741),(10.412,7.283),(10.663,32.625),(10.2,80.475),(6.889,91.258),(14.644,107.012),(17.224,118.617),(32.246,128.443)],4.1,.039,'mall')
        path([(32.23,160.675),(31.11,143.56),(32.246,128.443),(45.02,117.546)],5.384,.040,'mall')
        path([(128.92,73.481),(126.112,31.033),(124.22,-24.23),(123.461,-27.651)],4.044,.037,'mall')
        path(cross,5.26,.047,'mall')
        path([(2.26,125.78),(31.64,126.22)],5.12,.04,'mall')
        path([(-1.49,113.6),(-25.916,113.6)],4.145,.042,'mall')
        path([(-13.942,87.311),(-13.742,142.52)],4.025,.043,'mall')
        path([(1.101,43.015),(26.934,43.01),(81.584,42.847),(103.431,42.34),(128.14,39.95)],4.408,.034,'mall')
        path([(64.18,-28.051),(64.22,.76),(65.44,36.244),(64.202,42.258)],3.786,.034,'mall')
        path([(85.51,-26.76),(85.036,-18.633),(85.016,11.212),(85.062,23.932),(81.689,42.223)],3.378,.032,'mall')
        path([(83.98,29.79),(124.489,29.818)],4.106,.039,'mall')
        path([(8.962,9.73),(21.18,9.791),(27.15,3.67)],3.19,.043,'paving')
        path([(67.453,-83.3),(82.162,-83.118)],4.83,.035,'mall')
        # flush intersections
        for i,(X,Y,d,w) in enumerate([(3.84,-163.48,14.21,10.3),(1.381,-123.11,8.931,10.31),
                 (.636,-28.419,12.88,9.407),(.168,42.96,6.13,9.11),(.37,86.815,7.42,10.78),(.692,113.657,5.63,9.25),
                 (10.87,43.,5.02,5.16),(10.211,-28.41,8.21,7.011),(65.711,-28.211,7.989,9.998),
                 (85.76,-27.73,8.19,7.43),(71.97,-28.19,8.859,7.79)]):
            box(X,Y,.06,w,d,.052+.00015*i,'mall' if abs(Y+28.)>3 else 'asphalt')
        with at(3.74,-169.41,-12):
            box(0,-4.011,.034,12.681,11.978,.073,'paving')
            box(0,-3.911,.108,9.86,11.665,.012,'mall')
            box(-9.84,-4.819,.024,9.631,10.119,.117,'paving')
            box(13.358,-4.12,.025,16.149,11.74,.116,'paving')
        for i in range(14):
            line(-3.83+i*.714,-35.126,.328,2.903,.12,'whiteLine')
        # Paved aprons
        for j,(x,y,w,d) in enumerate([(72.616,-5.24,21.41,43.76),(40.186,-4.581,47.57,40.447),
                                (38.34,24.14,51.201,30.12),(103.67,2.997,36.974,50.33),
                                (102.08,-56.78,46.947,53.113),(99.613,-98.723,50.161,32.331),
                                (94.36,-143.415,43.533,53.889),(36.9,-148.21,59.661,52.331),
                                (-1.365,139.54,53.81,27.534),(-37.1,107.23,26.353,31.614)]):
            box(x,y,-.007,w,d,.071+j*.00043,'paving')
        pad([(11.981,82.653),(29.001,65.84),(47.612,48.22),(118.037,47.63),
             (128.01,81.712),(132.382,132.263),(109.654,164.769),(64.9,158.941),(39.584,139.93),
             (18.281,115.979)],.015,.053,'paving')
        for i in range(20):
            X=64.5+i*1.077
            box(X,-6.316,.069,.018,34.218,.007,'grout')
        for i in range(33):
            box(74.55,-23.426+1.07*i,.069,21.39,.018,.007,'grout')


# ── 西园。曲径、亭子、树群和竹影 ─────────────────────────────────────────
def bench(x,y,a=0,z=.145):
    with at(x,y,a,z):
        for s in [-1,1]:
            box(s*.782,-.012,-.18,.135,.514,.571,'tileGrey')
            box(s*.782,0,.391,.147,.604,.071,'iron')
            beam((s*.782,.152,.392),(s*.782,.355,1.014),.07,.058,'iron')
        for j in range(5):box(0,-.233+j*.107,.454,2.047,.092,.058,'wood')
        for j in range(3):box(0,.229+.028*j,.636+j*.124,2.047,.058,.103,'wood')
def stone_lantern(x,y,z):
    with at(x,y,0,z):
        box(0,0,-.139,.66,.66,.277,'tileGrey')
        post(0,0,.138,.376,.19,'steps',8,.19)
        post(0,0,.328,.142,.611,'concrete',8)
        post(0,0,.939,.162,.166,'steps',8,.348)
        box(0,0,1.105,.618,.618,.094,'tileGrey')
        box(0,0,1.2,.431,.431,.432,'light')
        for i in [-1,1]:
            for j in [-1,1]:box(.221*i,.221*j,1.161,.058,.058,.502,'concrete')
        post(0,0,1.633,.574,.086,'tileGrey',4)
        post(0,0,1.719,.562,.198,'steps',4,.09)
        ball(0,0,1.96,.111,.111,.156,'concrete',8,5)
def bower(x,y):
    with assembly('西园 · 六角亭',x,y,19,.104):
        with batch('六角亭 | 石基、朱柱、长靠椅'):
            for i in range(3):
                post(0,0,i*.165-.126,5.047-.375*i,.291,'steps',6)
            post(0,0,.496,4.199,.099,'stone',6)
            for i in range(6):
                with at(0,0,i*60):
                    post(3.34,0,.588,.294,.316,'tileGrey',10)
                    post(3.34,0,.888,.19,3.686,'sign',14)
                    for j in range(3):
                        box(3.34,0,3.94+j*.213,.49+j*.315,.52+j*.288,.185,'timber')
                    x1,y1,an,L=between((3.34,0),(1.67,2.8925))
                    with at(x1,y1,an):
                        box(0,0,4.008,L+.064,.238,.439,'maroon')
                        box(0,0,4.427,L+.437,.493,.193,'sign')
                        box(0,0,3.895,L+.085,.288,.114,'spruce')
                        for k in [-1,1]:
                            beam((k*1.417,0,3.184),(k*.764,0,3.904),.173,.198,'timber')
                        if i not in [1,4]:
                            for k in [-1,1]:
                                box(k*.913,0,.52,.143,.481,.537,'sign')
                                beam((k*.92,-.115,1.037),(k*.92,-.242,1.829),.085,.088,'timber')
                            box(0,0,1.016,L,.551,.122,'wood')
                            box(0,-.239,1.803,L,.118,.113,'sign')
                            for k in range(14):
                                beam((-1.357+.209*k,-.124,1.112),(-1.357+.209*k,-.235,1.802),.056,.056,'maroon')
        with batch('六角亭 | 筒瓦、起翘檐角与宝顶'):
            for i in range(6):
                with at(0,0,i*60-30):
                    def roofpt(t,j):
                        v=(j/30)*2-1
                        d=.061+4.193*t
                        z=4.85+2.932*(1-t)**2.08+.784*(v**4)*(t**3.95)
                        return (d,d*tan(pi/6)*v,z)
                    rows=[[roofpt(i/16,j) for j in range(31)] for i in range(17)]
                    strip_mesh(rows,'darkroof',True,False,True)
                    for j in range(0,31,2):
                        rod([roofpt(k/16,j) for k in range(17)],.047 if j else .105,'steel' if j else 'flint',6)
                        p=roofpt(1,j)
                        ball(*p,.087,.076,.086,'flint',7,4)
                    strip_mesh([rows[-1],[(x,y,z-.162) for x,y,z in rows[-1]]],'slate')
                    for j in range(1,31,3):
                        for m in range(1,9):
                            a=Vector(roofpt((m-1)/8,j));b=Vector(roofpt(m/8,j))
                            a.z-=.162;b.z-=.162
                            beam(a,b,.069,.113,'maroon')
                    c=roofpt(1,0);rod([c,(c[0]+.194,c[1]-.109,c[2]+.221),(c[0]+.26,c[1]-.136,c[2]+.513)],.079,'flint')
            post(0,0,7.566,.359,.357,'slate',12,.203)
            ball(0,0,8.029,.213,.213,.267,'bronzeGold')
            post(0,0,8.196,.079,.351,'bronze',8,.016)
def lawn_patch(pts,col='lawn',z=.046,edge=True):
    p=smooth(pts,5,True)
    pad(p,-.007,z+.032,col)
    if edge:ribbon(p,z+.023,.118,'lawntrim',.052,True)
PARK_ROUTES=[]
def winding(pts,w=2.319,z=.111,mat='paving',border=True):
    p=smooth(pts,9)
    if pts[0][0]<0:
        # Sampling each segment more finely than the narrowest walking edge
        # lets the planting algorithm keep the full width of these paths clear.
        for a,b in zip(p,p[1:]):
            count=1+int(math.dist(a,b)/.48)
            PARK_ROUTES.extend([(*lerp(a,b,i/count),w/2) for i in range(count)])
    ribbon(p,-.008,w,mat,z+.008)
    if border:
        for s in [-1,1]:
            ribbon(offset(p,s*w/2),-.004,.107,'stone',z+.049)
    D=0.
    for i in range(len(p)-1):
        x,y,a,L=between(p[i],p[i+1])
        D+=L
        if D>1.77:
            with at(x,y,a):line(0,0,.032,w-.172,z+.005,'grout')
            D=0.
def bamboo(x,y,r,N=22):
    for i in range(N):
        t=SEED.random()*tau
        a=x+r*cos(t)*SEED.random();b=y+r*sin(t)*SEED.random()
        h=SEED.uniform(2.62,5.732)
        end=(a+cos(t)*.45,b+sin(t)*.45,h)
        stick((a,b,.098),end,.038,'bamboo',6,.019)
        for j in range(3):
            p=Vector(lerp((a,b,.21),end,.52+j*.178))
            k=SEED.random()*tau
            d=Vector((.518*cos(k),.518*sin(k),.531))
            q=p+d
            stick(p,q,.018,'vine',5,.01)
            for f in range(9):
                u=k+2.41*f
                v=Vector((.328*cos(u),.328*sin(u),SEED.uniform(-.16,.277)))
                a1=Vector((-.052*sin(u),.052*cos(u),.035))
                o=q+(f/9-.55)*d
                quad([o,o+v*.41-a1,o+v,o+v*.41+a1],leaf([3,5,10,11][f%4]))
def rock(x,y,z,s):
    with at(x,y,SEED.uniform(0,360),z):
        n=8
        ring=[(cos(t*tau/n)*SEED.uniform(.77,1.096),sin(t*tau/n)*SEED.uniform(.56,.873)) for t in range(n)]
        extrude([(s*X,s*Y,-.032) for X,Y in ring],[(s*X*.83+s*.096,s*Y*.84,s*SEED.uniform(.38,.624)) for X,Y in ring],'flint')
def park():
    group('09  园林与设施')
    group('09a  西园与曲径','09  园林与设施')
    log('西园 / 曲径、六角亭、花木与竹丛')
    bower(-68.917,52.19)
    with batch('西园 | 柔性驳岸与弧形石径'):
        lawn_patch([(-8,76),(-9,36),(-29,27),(-52,30),(-48,63),(-29,78)],'lawn',.039)
        lawn_patch([(-77,76),(-55,81),(-54,57),(-66,35),(-87,41)],'grass',.032)
        lawn_patch([(-57,17),(-27,10),(-6,19),(-8,25),(-35,34)],'moss',.047)
        lawn_patch([(-96,34),(-72,20),(-89,5),(-108,-12),(-113,7)],'moss',.043)
        main=[(-4.436,25.93),(-18.53,24.24),(-34.07,27.94),(-54.38,30.61),
              (-66.097,29.134),(-78.344,25.733),(-90.206,20.01),(-101.81,9.328),(-112.01,-7.928)]
        winding(main,3.271,.133)
        winding([(-4.164,68.027),(-19.671,64.121),(-31.34,56.833),(-45.618,56.71),
                 (-53.36,51.632),(-59.78,43.867),(-61.44,35.42),(-65.423,29.157)],2.157,.13,'stone')
        winding([(-49.831,86.974),(-52.611,78.142),(-62.197,65.609),(-68.917,52.19),
                 (-68.41,42.32),(-78.491,25.817)],2.416,.132)
        winding([(-67.15,51.022),(-55.539,51.366),(-44.51,45.151),(-32.554,39.131),
                 (-20.221,40.296),(-6.344,50.3)],1.952,.127)
        winding([(-18.286,85.047),(-27.11,67.063),(-34.424,54.256),
                 (-34.565,38.69),(-23.354,25.406)],2.08,.128)
        winding([(-60.886,86.31),(-74.173,78.334),(-85.063,55.71),(-101.665,28.07),(-109.934,1.235)],2.857,.125)
        pad(ellipse(-34.986,56.631,18.67,15.142,48),-.006,.15,'paving')
        for R in (4.61,6.84):
            ribbon(ellipse(-34.986,56.631,R*2,R*2,60),.145,.23,'stoneRed',loop=True)
        # Low stone and planters in place of any figurative sculpture.
        post(-34.986,56.631,.145,3.59,.305,'tileGrey',36)
        post(-34.986,56.631,.45,3.441,.071,'moss',36)
        for t in range(11):shrub(-34.986+2.82*cos(t*tau/11),56.631+2.82*sin(t*tau/11),.746,.499,2 if t%2 else 1)
        tree(-34.986,56.631,1.196,'银杏',.515)
        for i in range(14):
            t=(i+.72)/14*pi*.794+.31
            k=52.78
            X=-54.409+k*cos(t);Y=-29.109+k*sin(t)
            if X<-10 and Y>1.41:shrub(X,Y,1.034,.093,i%4)
        for X,Y,A in [(-89.35,23.,28),(-53.579,32.972,0),(-13.271,26.207,-13),
                      (-46.771,59.003,11),(-15.164,63.348,146),(-35.,48.096,180),
                      (-65.78,64.339,-62),(-29.508,64.626,18)]:
            bench(X,Y,A,.077)
        for X,Y in [(-73.,46.),(-64.471,57.714),(-48.65,53.181),(-79.122,30.228)]:stone_lantern(X,Y,.11)
        for X,Y in [(-81.,55.),(-66.,72.5),(-46.3,66.),(-33.626,32.871),(-91.191,12.674),(-19.,50.9)]:
            for i in range(4):rock(X+SEED.uniform(-1.3,1.3),Y+SEED.uniform(-1.1,1.1),.115,SEED.uniform(.445,1.443))
    with batch('竹园 | 竹节与细叶'):
        for X,Y in [(-74.964,61.3),(-78.306,57.73),(-78.817,50.08),(-78.334,44.5),(-69.378,67.522),
                    (-47.4,76.2),(-44.866,78.31)]:
            bamboo(X,Y,2.66,26)
    # Multi-stem groves follow the perimeter. Keep the middle a generous lawn.
    for X,Y,SZ,kind in [
            (-71.706,18.03,1.28,'雪松'),(-62.,19.,1.438,'雪松'),(-46.,20.,1.556,'雪松'),
            (-41.43,24.,1.3,'雪松'),(-83.,19.,1.339,'雪松'),(-89.5,28.81,1.1,'榉树'),
            (-91.39,41.6,.81,'香樟'),(-67.55,33.165,.86,'红枫'),(-56.33,41.55,.655,'红枫'),
            (-22.71,53.,.748,'银杏'),(-12.8,43.8,.644,'香樟'),(-25.9,76.3,1.116,'榉树'),
            (-45.19,38.743,.644,'红枫'),(-39.1,33.,.59,'榉树'),(-15.,32.9,.726,'红枫'),
            (-62.611,60.626,1.263,'香樟'),(-53.63,60.42,1.1,'雪松'),(-53.3,70.176,1.337,'银杏'),
            (-35.253,73.463,.722,'香樟'),(-47.71,80.111,.7,'银杏'),(-11.,75.437,1.13,'香樟'),
            (-29.794,16.691,.98,'香樟'),(-21.092,9.58,1.125,'榉树'),(-12.843,-.291,1.,'银杏'),
            (-100.31,16.072,1.221,'香樟'),(-86.267,9.334,1.3,'雪松'),(-78.787,15.341,1.1,'香樟')]:
        tree(X,Y,SZ,kind,.085)
    for X,Y in [(-84.,13.),(-88.,33.),(-72.,35.),(-14.9,17.),(-22.4,34.),(-56.,23.39),(-13.,52.),(-38.,40.),(-50.,38.),
                (-43.,64.),(-19.,75.),(-39.,77.),(-51.,56.),(-73.,72.),(-66.,23.),(-23.,44.),(-29.,71.)]:
        for i in range(6):
            shrub(X+SEED.uniform(-3,3),Y+SEED.uniform(-2,2),SEED.uniform(.51,1.361),.067,SEED.choice([0,1,1,2,3]))


# ── 树列、道路设施、车棚与校园小品 ─────────────────────────────────────────
def lamp(x,y,a,h=6.2,twin=False,z=.114):
    with at(x,y,a,z):
        post(0,0,-.138,.164,.539,'steel',10,.124)
        post(0,0,.385,.092,h-.388,'ivory',10,.055)
        post(0,0,.229,.116,1.272,'aqua',10)
        for k in [-1,1] if twin else [1]:
            pts=[(0,0,h-.714),(0,.374*k,h-.241),(0,.913*k,h+.129),(0,1.377*k,h+.141)]
            rod(smooth(pts,3),.048,'aluminium',6)
            ball(0,k*1.388,h+.119,.206,.413,.112,'iron',9,4)
            ball(0,k*1.408,h+.064,.192,.372,.081,'light',9,4)
def trash_bin(x,y,a=0,z=.14):
    with at(x,y,a,z):
        for k in [-1,1]:
            box(.235*k,0,0,.389,.399,.681,'iron' if k<0 else 'spruce')
            box(.235*k,0,.712,.4,.411,.032,'night')
            box(.447*k,0,.028,.036,.389,.855,'aluminium')
            box(.235*k,-.214,.443,.139,.009,.096,'chalk')
        box(0,0,.878,1.014,.557,.053,'steel')
def row(p,q,spacing=6.78,kind=None,scale=1.,z=.129,drift=.26,tubs=False,skip=()):
    d=math.dist(p,q)
    count=max(1,int(d/spacing+.5))
    for i in range(count+1):
        if i in skip:continue
        X,Y=lerp(p,q,i/count)
        X+=rng.uniform(-drift,drift);Y+=rng.uniform(-drift,drift)
        if tubs:
            box(X,Y,-.016,1.88,1.88,.173,'stone')
            box(X,Y,.157,1.629,1.629,.063,'soil')
            for j in [-1,1]:
                box(X+.803*j,Y,.216,.086,1.76,.082,'tileGrey')
                box(X,Y+.803*j,.216,1.76,.086,.082,'tileGrey')
        tree(X,Y,scale*rng.uniform(.809,1.083),kind,.226 if tubs else z)
def roadside():
    group('09b  主轴与运动区绿化','09  园林与设施')
    log('主干道 / 树列、树池、照明和静坐区')
    with batch('主干道 | 树池与树下坐凳'):
        row((-2.596,-158.612),(-5.112,-110),6.46,'香樟',1.082,.08,.21,True)
        row((-5.281,-103.25),(-5.022,-37.585),6.509,'香樟',1.13,.07,.171,True)
        row((9.401,-158.94),(7.322,-130.02),6.433,'榉树',1.014,.09,.17,True)
        row((6.846,-117.45),(6.512,-37.164),6.634,'香樟',1.083,.12,.21,True)
        row((-5.031,-22.72),(-5.422,81.25),6.27,None,1.112,.08,.34,True,skip=[7,11,12])
        row((6.586,-22.541),(6.086,81.62),6.41,'榉树',.998,.084,.341,True,skip=[5,10])
        row((-5.043,92.483),(-5.242,122.23),6.26,'香樟',.927,.11,.21,True,skip=[3])
        row((6.376,91.862),(7.611,123.034),6.76,'榉树',.896,.11,.275,True)
        for y in [-146.27,-90.56,-54.9,-10.,36.,68.,101.]:
            bench(-6.849,y,-90,.069)
            trash_bin(-6.924,y+1.776,-90,.073)
        for y in [-141.,-114.,-83.,-65.431]:
            with at(6.74,y,90):trash_bin(0,0,0,.095)
    with batch('主干道 | 双挑弯臂路灯、庭院灯与草坪灯'):
        for j in range(14):
            y=-157.89+20.82*j
            x=-3.18+max(0,(y+124)*-.035) if y<-122 else -4.16
            lamp(x,y,-90,6.756,True)
        for j in range(5):
            lamp(74.436,-110.291+15.514*j,90,6.37)
        for x in [11.2,24.441,42.291,50.681,88.792,100.917,120.44]:
            lamp(x,-32.679,0,5.814)
        for x in [18.17,37.55,52.54,74.09,90.226,112.344]:
            lamp(x,45.269,180,6.02)
        for x in [6.84,25.07,46.356,65.825]:
            lamp(x,-175.083-.216*x,0,7.026,True)
        for x in [-107.,-85.,-61.4,-38.,-18.]:
            lamp(x,-177.396-.216*x,0,6.936,True)
        for k in range(10):
            lamp(117.607+k*.981,-111.751+24.162*k,90,7.215,True)
        for x,y in [(-23.,27.5),(-42.2,29.66),(-60.2,32.557),(-83.7,25.48),
                    (-48.,69.66),(-19.02,66.582),(-41.89,50.701),(-89.,43.226),
                    (-68.83,76.13),(-35.1,83.87),(-6.92,55.679)]:
            post(x,y,.096,.097,.875,'steel',8)
            post(x,y,.967,.118,.262,'light',8)
            post(x,y,1.234,.155,.054,'iron',8)
    with batch('田径场 | 乔木、长凳和场边硬地'):
        pad(stadium_patch(),.034,.019,'warmroof')
        row((-112.156,-143.996),(-110.745,-121.514),5.4,'香樟',1.11,drift=1.16)
        row((-113.041,-21.49),(-111.26,11.21),6.11,'香樟',1.171,drift=.721)
        row((-114.912,-111.5),(-115.501,-24.69),6.293,'雪松',.811,drift=.174)
        row((-103.31,-141.74),(-96.861,-151.54),4.12,'榉树',.828)
        row((-34.177,-157.82),(-16.436,-158.254),6.37,'香樟',1.075)
        row((-92.731,1.3),(-105.63,-17.),6.4,'榉树',.792)
        row((-18.664,6.22),(-9.41,-7.46),6.077,'香樟',.819)
        for X,Y in [(-100.,-148.46),(-111.,-118.8),(-108.22,-124.36),(-93.16,-140.),
                    (-22.17,-154.8),(-15.6,-144.2),(-10.02,-136.8),(-16.,3.2),
                    (-99.04,-10.056),(-85.71,9.15)]:
            for j in range(4):shrub(X+rng.uniform(-1.83,1.83),Y+rng.uniform(-1.94,1.94),rng.uniform(.591,1.427),.091,j%3)
        for y in [-105.,-96.,-45.,-36.]:bench(-102.654,y,90,.072)
        for y in [-137.43,-6.17]:
            for x in [-15.45,-95.26]:
                with at(x,y):
                    post(0,0,.08,.138,10.46,'aluminium',12,.065)
                    box(0,0,10.43,1.762,.127,.146,'aluminium')
                    for k in [-1,1]:
                        ball(k*.622,0,10.515,.366,.316,.16,'aluminium',9,4)
                        ball(k*.622,0,10.395,.323,.256,.109,'light',9,4)
        for j in range(7):
            hedge(-7.784,-97.15+j*9.556,.937,7.176,.621,.09,'hedge' if j%2 else 'hedgeL')
        for j in range(11):
            Y=-113.78+j*7.118
            hedge(66.723,Y,1.358,5.88,.671,.085)
            if j%2:tree(66.64,Y,.73,'榉树',.166)
        for j in range(4):bench(68.65,-104.431+16.72*j,-90,.089)
def stadium_patch():
    return [(-113.841,-119.17),(-99.644,-119.17),(-99.411,-21.63),(-114.111,-21.71)]
def court_planting():
    group('09c  院落与花木','09  园林与设施')
    with batch('行政楼与五四堂 | 前庭花坛、灌木与坐凳'):
        for x,y,w,d in [(15.855,-11.11,5.26,18.25),(27.31,-18.793,15.088,4.523),
                        (36.81,-1.735,5.344,2.124),(43.31,1.17,2.066,13.721),
                        (17.45,3.035,7.711,4.172),(27.71,-1.65,4.122,2.151)]:
            box(x,y,-.018,w,d,.426,'tileGrey')
            box(x,y,.41,w+.097,d+.091,.123,'ledge')
            box(x,y,.533,w-.244,d-.244,.062,'lawn')
            if w>d:
                hedge(x,y-.23*d,w-.448,.752,.512,.599,'hedge')
            else:hedge(x-.24*w,y,.772,d-.523,.552,.596,'hedge')
        for X,Y in [(16.63,-18.021),(16.42,-10.02),(16.66,-5.23),(22.47,-18.282),
                    (31.73,-18.72),(42.357,2.18),(42.601,5.543),(17.32,3.02)]:
            tree(X,Y,.763,'雪松' if X<19 else '香樟',.596,slim=.537 if X>41 else 1.)
        for i in range(9):
            shrub(43.457,-4.641+1.238*i,.591,.602,0)
            shrub(16.855,-18.216+1.776*i,.996,.6,1 if i%2 else 2)
        for j in range(3):bench(20.49,-13.935+j*4.56,-90,.071)
        with at(33.028,-11.236,0):
            box(0,0,.319,6.45,2.04,.235,'tileGrey')
            box(0,0,.554,6.551,2.143,.116,'ledge')
            flowerbed(0,0,.67,6.22,1.837,24)
        for X,Y in [(14.113,42.286),(24.05,-22.01),(40.327,-21.65),(59.54,-21.562),(71.71,14.933)]:
            lamp(X,Y,180,4.42)
        # Smooth rocks, boxed garden edging and the historic hall's forecourt.
        for k in [-1,1]:
            X=73.226+8.251*k
            box(X,-23.158,-.014,1.951,2.327,.357,'oldBrick')
            hedge(X,-23.158,1.771,2.194,.792,.344,'hedge')
            shrub(X+.23*k,-23.207,.588,.679,1)
        for y in [-15.74,-3.052,2.752,6.001]:
            box(82.906,y,.069,.956,1.624,.156,'tileGrey')
            box(82.906,y,.218,.796,1.464,.061,'soil')
            shrub(82.906,y,.676,.286,1 if y>0 else 0)
        # Keep the forecourt open in front of both pines.
        for k in [-1,1]:
            X=73.23+8.835*k
            for j in range(2):
                y=-18.17+j*2.158
                box(X,y,.082,.78,2.179,.085,'soil')
                shrub(X,y,.611,.165,j%2)
        for X,Y in [(61.562,-16.61),(61.762,3.54),(87.47,-16.801),(87.644,11.738)]:
            tree(X,Y,.824,'雪松',.098,.588)
        # Soft, narrow planting strip at each side of the office forecourt
        for j in range(6):
            X=70.41+(j%3)*4.926
            Y=21.15+(j//3)*8.048
            tree(X,Y,.962,'香樟' if j%2 else '榉树',.094)
            shrub(X+(.92 if j!=5 else -1.381),Y,.827,.091,j%4)
        winding([(75.76,11.08),(75.121,19.46),(77.11,27.453),(73.483,36.843),(71.658,41.4)],1.786,.095)
        hedge(67.82,21.73,1.317,19.384,.58,.075)
        for x in [24.16,51.3,71.72,89.61,108.96]:
            bench(x,39.74,0,.087)
    with batch('教学组团 | 梯田花园、桂花树与绿篱'):
        for X,Y,W,D in [(29.81,56.27,26.07,7.31),(43.44,49.11,12.87,2.66),
                        (85.211,79.826,18.717,6.372),(107.843,49.741,5.81,4.938),
                        (22.71,108.641,6.11,14.44),(40.01,134.41,13.04,5.6)]:
            box(X,Y,.079,W,D,.246,'stone')
            box(X,Y,.325,W-.243,D-.24,.107,'grass')
            for k in [-1,1]:
                hedge(X,Y+k*(D*.5-.444),W-.57,.611,.498,.432,'hedgeL' if k==1 else 'hedge')
            m=ceil(W/5.9)
            for j in range(m):
                shrub(X+W*.872*((j+.5)/m-.5),Y,.821,.435,j%3)
        for x,y,s,k in [(20.118,56.,1.261,'香樟'),(29.459,56.1,.909,'银杏'),(37.153,55.441,1.076,'香樟'),
                        (16.14,68.146,.77,'红枫'),(23.78,69.24,1.008,'榉树'),(16.01,75.117,.754,'雪松'),
                        (89.24,78.626,1.,'雪松'),(81.311,81.005,.829,'榉树'),(94.09,69.148,.74,'榉树'),
                        (25.29,115.93,1.099,'香樟'),(37.994,130.979,.944,'红枫'),(40.66,134.44,.89,'香樟'),
                        (46.156,144.96,1.02,'榉树'),(84.134,147.069,1.151,'雪松'),(97.822,134.735,.849,'榉树')]:
            tree(x,y,s,k,.43 if y<60 or 78<y<82 or abs(y-134.44)<.01 else .086)
        box(86.603,67.645,.069,34.833,4.745,.159,'tileGrey')
        box(86.603,67.645,.227,34.889,4.849,.083,'ivory')
        box(86.603,67.645,.31,34.528,4.461,.075,'moss')
        for j in range(7):
            shrub(71.23+j*4.816,66.32,.757,.384,1)
        for x,y in [(75.16,67.786),(82.61,68.48),(91.23,67.78),(102.139,68.66),(74.362,74.26)]:
            tree(x,y,.736,'香樟',.383 if y<70 else .087)
        row((108.146,37.132),(69.606,37.132),6.46,None,.821,tubs=True,skip=[4])
        row((17.83,47.22),(48.98,47.77),6.266,'榉树',.731,tubs=True)
        row((14.92,112.29),(12.589,94.108),5.548,'榉树',.775,tubs=True)
        row((18.176,156.778),(-18.401,158.161),5.713,'香樟',.864)
        row((41.232,158.36),(55.64,160.07),5.409,'雪松',1.19)
        row((42.043,149.382),(36.59,137.775),5.7,'榉树',1.14)
        for j in range(8):
            X=(-23.925,-19.255,-10.524,-7.864)[j%4];Y=95.6+(j//4)*8.3
            shrub(X,Y,.976,.083,j%3)
            tree(X,Y,.692,'榉树',.09)
        row((-57.821,110.04),(-36.374,156.481),5.03,'香樟',1.152,drift=1.26)
        row((-32.954,156.721),(-25.678,128.711),6.178,'榉树',1.035,drift=1.32)
        row((-62.923,99.544),(-102.088,25.15),5.886,'香樟',1.141,drift=1.525)
        row((-109.028,14.4),(-85.316,48.65),6.635,'雪松',1.067,drift=.919)
        row((-75.716,73.26),(-63.072,88.04),5.36,'榉树',.884,drift=.417)
        for j in range(14):
            shrub(-51.623+1.205*j,122.992+j*2.75,.967,.108,0)
    with batch('东侧 | 道路树阵、草坪与南门常绿带'):
        row((135.775,75.482),(136.91,130.123),6.121,'香樟',.776,drift=.259)
        row((131.258,139.273),(112.157,161.115),6.02,'榉树',.686)
        row((127.18,-14.981),(131.316,56.214),5.912,'香樟',.678,drift=.521,tubs=True)
        row((76.633,-107.945),(77.712,-39.043),6.431,'香樟',.811,tubs=True,skip=[3,4])
        row((117.397,-57.218),(117.33,-86.041),5.774,'榉树',.821,tubs=True)
        row((82.211,-113.395),(120.226,-113.488),7.52,'香樟',.742,skip=[3])
        row((113.548,-125.63),(107.961,-166.88),6.168,'香樟',1.057)
        row((98.523,-173.926),(44.431,-178.572),6.01,'香樟',1.234,skip=[4,7])
        row((102.608,-170.011),(92.921,-179.11),5.78,'雪松',.949)
        row((80.621,-183.33),(62.182,-184.91),5.61,'榉树',.881)
        for j in range(9):
            x=30.311+j*6.773
            hedge(x,-179.001-(.107*x if j<7 else .051*x),5.867,1.69,.815,.131,'hedgeL')
        for k in [-1,1]:
            with at(37.612+k*5.688,-171.71,-11.412):
                box(.961,0,.113,5.616,3.212,.263,'tileGrey')
                box(.961,0,.375,5.756,3.311,.073,'ledge')
                box(.961,0,.448,5.346,2.961,.067,'turf')
                shrub(0,0,1.233,.515,0)
                shrub(2.518,0,.971,.515,2)
        box(12.625,-127.517,.117,12.087,1.961,.148,'tileGrey')
        box(12.625,-127.517,.265,12.186,2.043,.065,'ivory')
        box(12.625,-127.517,.327,11.836,1.773,.086,'moss')
        for j in range(8):shrub(7.65+1.43*j,-127.517,.784,.414,1)
        for x,y in [(29.75,-169.23),(33.19,-167.419),(25.99,-162.94),(45.23,-122.771)]:
            tree(x,y,.841,'香樟',.134)

def tree_grates():
    """Fit tree pits on paving. Query only the low, horizontal surfaces.
    Saplings in their own courtyards and continuous green belts are skipped."""
    from mathutils.bvhtree import BVHTree
    group('09b  主轴与运动区绿化','09  园林与设施')
    bpy.context.view_layer.update()
    vs=[];fs=[];names=[]
    material_key={mat:label for label,mat in MATS.items()}
    for ob in S.objects:
        if ob.type!='MESH' or ob.parent or '共享枝叶' in ob.data.name:continue
        m=ob.data
        if not (ob.name.startswith(('古田东路与街角','校地','校内道路','体育馆广场','西园 |','行政楼与五四堂','主干道 | 树池','教学组团','东侧 | 道路','田径场 | 乔木'))):continue
        offset0=len(vs)
        vs.extend([tuple(v.co) for v in m.vertices])
        for f in m.polygons:
            if f.normal.z>.999:
                fs.append([offset0+j for j in f.vertices])
                names.append(material_key[m.materials[f.material_index]])
    index=BVHTree.FromPolygons(vs,fs)
    with batch('行道树 | 石材树池与铸铁格栅'):
        for i,ob in enumerate(VEG):
            if ob.parent:continue
            x,y,z=ob.location
            if z>.186:continue
            pt,normal,k,depth=index.ray_cast((x,y,1.02),(0,0,-1),1.132)
            if not pt or names[k] not in ('paving','stoneRed','grout','stone','steps','mall','warmroof'):continue
            r=min(.862,max(ob.scale.x*.891,.58))
            if x>124:r=min(.623,r)
            if y<-109 and 80<x<120:r=min(r,.577)
            start=max(pt[2],.069)
            A=-3.42 if x>124 else 0.
            with at(x,y,A,start):
                box(0,0,-.022,r*2,r*2,.103,'stone')
                box(0,0,.08,r*1.813,r*1.813,.023,'soil')
                if ob.name.startswith('灌丛'):
                    box(0,0,.102,r*1.746,r*1.746,.025,'moss')
                else:
                    for s in [-1,1]:
                        box(0,s*r*.92,.083,r*1.963,r*.105,.04,'tileGrey')
                        box(s*r*.92,0,.083,r*.105,r*1.799,.04,'tileGrey')
                    if i%3:
                        for j in range(-6,7):
                            y0=j*.127*r
                            for s in [-1,1]:
                                end=.328 if abs(j)<4 else 0.
                                box((r*.863+end)*.5*s,y0,.103,r*.863-end,.045,.025,'iron')
                ob.location.z=start+.134


# ── 东侧小院与棚下单车。细部示意，不据此判定楼栋用途。 ──────────────────
def bicycle(mat):
    # X is along the length of the bicycle, Y along the wheel axle.
    def ring(X,Y,Z,r0,diam,material,n=24):
        a=[(X+r0*cos(k*tau/n),Y,Z+r0*sin(k*tau/n)) for k in range(n)]
        rows=[]
        for k,(x,y,z) in enumerate(a):
            rows.append([(x+diam*cos(f*tau/7)*cos(k*tau/n),y+diam*sin(f*tau/7),z+diam*cos(f*tau/7)*sin(k*tau/n)) for f in range(7)])
        strip_mesh(rows+[rows[0]],material,True,True,False)
    for k in [-1,1]:
        x=.513*k
        ring(x,0,.347,.325,.021,'night',30)
        ring(x,0,.347,.299,.009,'aluminium',30)
        stick((x,-.071,.347),(x,.071,.347),.028,'iron',8)
        for i in range(16):
            a=i*tau/16
            stick((x,.031*(-1 if i%2 else 1),.347),(x+.301*cos(a),0,.347+.301*sin(a)),.0028,'aluminium',4)
        p=arc(x,.347,.371,53 if k==1 else 16,161,18)
        rod([(u,0,v) for u,v in p],.023,'steel',6)
    rear=(-.513,0,.347);hub=(-.081,0,.297);head=(.362,0,.857)
    seat=(-.226,0,.837)
    rod([rear,hub,head,(.392,0,.776)],.028,mat,8)
    rod([seat,hub,rear],.024,mat,7)
    stick(seat,(.351,0,.788),.022,mat)
    for k in [-1,1]:
        stick((-.513,.042*k,.347),seat,.014,mat,6)
        stick((.513,.054*k,.347),(.391,.036*k,.743),.016,mat,7)
    rod([(.391,0,.743),head,(.338,0,.958),(.442,0,1.032)],.018,'aluminium')
    rod([(.355,-.264,1.078),(.455,-.143,1.028),(.442,0,1.032),(.455,.143,1.028),(.355,.264,1.078)],.014,'iron',7)
    for k in [-1,1]:
        stick((.349,.259*k,1.078),(.342,.332*k,1.078),.022,'night',7)
        stick((-.081,.08*k,.297),(-.081+.111*k,.08*k,.297-.113*k),.013,'steel',7)
        box(-.081+.111*k,.132*k,.278-.113*k,.082,.117,.023,'night')
    stick((-.25,0,.919),seat,.021,'steel',7)
    ball(-.243,0,.948,.146,.088,.043,'night',11,5)
    ring(-.081,.064,.297,.09,.012,'iron',20)
    for h in [-.091,.091]:stick((-.081,.064,.297+h),(-.51,.055,.347+h*.386),.008,'iron',5)
    stick((-.222,-.049,.316),(-.407,-.225,.012),.011,'iron',6)
    for k in [-1,1]:
        stick((-.518,k*.066,.351),(-.471,k*.076,.746),.009,'aluminium',5)
        box(-.516,.073*k,.738,.358,.016,.019,'iron')
        box(-.516+.153*k,0,.738,.024,.157,.019,'iron')
    box(-.699,0,.711,.02,.093,.055,'petal')

def cycle_shed():
    group('07b  东侧小院','07  行政楼与东侧组团')
    with assembly('东侧小院 · 棚下非机动车',93.84,-81.543,0,.081) as ob:
        ob['依据']='棚下构件、单车位置与数量为场景表现补充'
        colors=['aqua','steel','redwall','ivory','blue']
        bikes=[]
        for i,col in enumerate(colors):
            with batch('单车 · '+col) as proto:bicycle(col)
            bikes.append(proto.ob)
        R=random.Random(1939)
        m=0
        for k in [-1,1]:
            for j in range(14):
                if (j+2*k)%9 in (0,6):continue
                x=-5.416+.837*j+R.uniform(-.036,.036)
                y=k*(2.015+R.uniform(-.057,.117))
                ang=90*k+R.uniform(-5,5)
                if m<len(bikes):
                    obj=bikes[m];obj.location=(x,y,0);obj.rotation_euler.z=radians(ang)
                else:
                    obj=repeat_mesh(R.choice(bikes),'棚下单车',x,y,0,ang)
                size=R.uniform(.92,1.056)
                obj.scale=(size,)*3
                m+=1
        with batch('单车棚 | 镀锌停车架与排水沟'):
            for k in [-1,1]:
                box(0,k*2.314,-.025,11.831,.053,.071,'aluminium')
                box(0,k*2.931,-.025,11.831,.053,.071,'aluminium')
                for j in range(14):
                    x=-5.416+.837*j
                    for h in [-1,1]:
                        ps=[(x+h*.105,k*2.314,.026),(x+h*.105,k*2.472,.326),
                            (x+h*.105,k*2.824,.326),(x+h*.105,k*2.931,.026)]
                        rod(ps,.016,'steel',7)
                post(5.951,k*3.597,0,.052,2.698,'aluminium')
                box(0,k*3.613,2.476,12.729,.221,.162,'steel')
                box(0,k*3.803,-.019,12.547,.239,.042,'iron')
                for j in range(73):box(j*.1716-6.186,k*3.803,.019,.082,.239,.023,'aluminium')
            for j in range(4):
                box(0,-2.957+1.997*j,2.371,12.632,.093,.144,'aluminium')

def yard_hardware():
    group('01  沙盘与道路')
    with batch('主路细部 | 树侧排水口、铸铁井盖与点状铺装'):
        for j in range(26):
            y=-154.738+j*10.638
            x=.462+max(0.,(-y-88)*.0392)
            if min(abs(y-a) for a in (-123.,-30.,-26.,43.,86.,113.))<4:continue
            for k in [-1,1]:
                dx=x+k*4.121
                box(dx,y,.067,.321,.724,.035,'charcoal')
                for t in range(10):box(dx,y-.331+t*.073,.102,.344,.026,.011,'iron')
            if j%3==1:
                post(x+1.24,y,.079,.356,.022,'iron',24)
                post(x+1.24,y,.1,.324,.005,'steel',24)
                for t in [-1,1]:
                    for m in range(4):box(x+1.24+(m-1.5)*.134,y+t*.086,.104,.087,.046,.011,'iron')
        for j in range(22):
            Y=-143+j*11.4
            X=.16 if Y>-84 else .94+(abs(Y)-92)*.029
            for k in [-1,1]:
                if min(abs(Y-a) for a in (-122.,-29.,42.,86.,114.))>5:
                    box(X+k*3.907,Y,.084,.122,.892,.008,'grout')
    group('05  运动区  ·  田径场')
    with assembly('主席台 · 檐下桁架',-103.42,-70.91,90,.096):
        with batch('看台 | 铝板包边、格栅与钢桁架'):
            for j in range(61):
                x=(j-30)*.449
                top=9.64+.526*cos((x/8.92)*tau)
                box(x,-2.908,top-.701,.021,.042,.73,'aluminium')
            for x in (-10.8,-3.64,3.64,10.8):
                for j in range(7):
                    y=-1.84+j*.973
                    p=(x,y,8.947-.039*(y+1.874))
                    q=(x,y+.973,8.901-.039*(y+1.874))
                    low=(x,y+.484,8.26-(y+1.84)*.121)
                    stick(p,low,.043,'aluminium',6);stick(q,low,.043,'aluminium',6)
                beam((x,-1.35,8.262),(x,5.383,7.431),.114,.099,'steel')
            for j in [-1,1]:
                x=10.794*j
                box(x,3.192,3.31,.461,.592,.974,'steel')
                box(x,3.192,4.284,.541,.665,.059,'timber')
                for t in range(7):box(x,2.887,3.381+t*.11,.326,.032,.033,'aluminium')
            crest(0,6.458,5.309,1.238)


# ── 阳光、天光与建筑摄影 ────────────────────────────────────────────────
VIEWS=[]
def surroundings():
    group('10  日光与机位')
    S.world=bpy.data.worlds.new('天空  |  江淮午后')
    w=S.world
    if w.node_tree is None:w.use_nodes=True
    ns=w.node_tree.nodes
    ns.clear()
    link=w.node_tree.links.new
    def node(k,x,y):
        b=ns.new(k);b.location=(x,y);return b
    tc=node('ShaderNodeTexCoord',-900,320)
    sep=node('ShaderNodeSeparateXYZ',-700,310)
    link(tc.outputs['Normal'],sep.inputs[0])
    remap=node('ShaderNodeMapRange',-540,320)
    remap.inputs['From Min'].default_value=.035
    remap.inputs['From Max'].default_value=-.28
    link(sep.outputs[2],remap.inputs[0])
    sky=node('ShaderNodeValToRGB',-290,260)
    sky.color_ramp.elements[0].color=srgb('F0F2EC')
    sky.color_ramp.elements[1].color=srgb('75B2D6')
    link(remap.outputs[0],sky.inputs[0])
    air=node('ShaderNodeBackground',0,200)
    link(sky.outputs[0],air.inputs[0]);air.inputs[1].default_value=1.23
    env=node('ShaderNodeBackground',0,0);env.inputs[0].default_value=srgb('D5E8FF');env.inputs[1].default_value=.641
    view=node('ShaderNodeLightPath',-270,-160)
    mix=node('ShaderNodeMixShader',235,30)
    link(view.outputs['Is Camera Ray'],mix.inputs[0]);link(env.outputs[0],mix.inputs[1]);link(air.outputs[0],mix.inputs[2])
    # Cool bands of reflected skylight on window glass and brass.
    reflected=node('ShaderNodeBackground',20,-420)
    reflected.inputs[1].default_value=1.067
    grad=node('ShaderNodeMapRange',-553,-488)
    grad.inputs['From Min'].default_value=.201
    grad.inputs['From Max'].default_value=-.517
    link(sep.outputs[2],grad.inputs[0])
    glass_sky=node('ShaderNodeValToRGB',-299,-436)
    glass_sky.color_ramp.elements[0].color=srgb('666255')
    glass_sky.color_ramp.elements[1].color=srgb('6DA5CD')
    glass_sky.color_ramp.elements.new(.298).color=srgb('FBF5DB')
    glass_sky.color_ramp.elements.new(.57).color=srgb('B6D6E4')
    link(grad.outputs[0],glass_sky.inputs[0])
    link(glass_sky.outputs[0],reflected.inputs[0])
    gloss=node('ShaderNodeMixShader',454,62)
    link(view.outputs['Is Glossy Ray'],gloss.inputs[0])
    link(mix.outputs[0],gloss.inputs[1]);link(reflected.outputs[0],gloss.inputs[2])
    link(gloss.outputs[0],node('ShaderNodeOutputWorld',671,61).inputs[0])
    light=bpy.data.lights.new('日光 · 西南','SUN')
    light.energy=4.45;light.angle=radians(3.46)
    light.color=(1.,.843,.674)
    sun=link_obj('日光 · 西南',light,(-112,-150,216))
    sun.rotation_euler=Vector((1.07,.578,-.952)).to_track_quat('-Z','Y').to_euler()
    # 两块漫射柔光补足深院的天光。与院落长轴平行，均在屋顶上方。
    for label,x,y,length in [('南庭',17.2,18.7,33.3),('采光庭院',20.2,57.1,41.8)]:
        u,v=rot(x,y,-39)
        fill=bpy.data.lights.new('天光补光 · '+label,'AREA')
        fill.shape='RECTANGLE'
        fill.size=length
        fill.size_y=20.
        fill.energy=1995*length/33.
        fill.color=(.87,.941,1.)
        fill.specular_factor=.018
        link_obj(fill.name,fill,(20+u,86+v,23.613),-39)
    S.render.engine='CYCLES'
    S.cycles.samples=CFG.samples
    S.cycles.use_denoising=True
    S.cycles.max_bounces=5
    S.cycles.diffuse_bounces=3
    S.cycles.glossy_bounces=2
    S.cycles.transparent_max_bounces=4
    S.cycles.sample_clamp_indirect=3.
    S.cycles.adaptive_threshold=.027
    S.cycles.use_adaptive_sampling=True
    S.cycles.preview_samples=12
    S.cycles.use_preview_denoising=True
    S.render.film_transparent=False
    S.render.resolution_percentage=100
    S.render.image_settings.file_format='PNG'
    S.render.image_settings.color_mode='RGB'
    S.render.image_settings.color_depth='8'
    S.render.image_settings.compression=36
    S.render.use_file_extension=True
    S.view_settings.view_transform='AgX'
    try:S.view_settings.look='AgX - Medium High Contrast'
    except TypeError:pass
    S.view_settings.exposure=-.016
    S.render.filepath='//渲染/校园_'
    S.render.resolution_x=CFG.width;S.render.resolution_y=round(CFG.width*3/4)
    S.camera=None
def camera(name,eye,target,lens=48,ortho=0,shift=0,clip=.16):
    label='%02d  %s'%(len(VIEWS)+1,name)
    cam=bpy.data.cameras.new(label)
    cam.lens=lens
    cam.sensor_width=36.
    cam.sensor_fit='HORIZONTAL'
    cam.clip_start=clip;cam.clip_end=4200.
    cam.display_size=1.138
    cam.passepartout_alpha=.917
    cam.shift_y=shift
    if ortho:cam.type='ORTHO';cam.ortho_scale=ortho
    ob=link_obj(label,cam,eye)
    ob.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    VIEWS.append(ob)
    mark=S.timeline_markers.new(label,frame=len(VIEWS))
    mark.camera=ob
    return ob

def gpu():
    if not CFG.metal:return
    try:
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='METAL'
        prefs.get_devices()
        devices=prefs.get_devices_for_type('METAL')
        for dev in devices:dev.use=(dev.type=='METAL')
        if any(dev.type=='METAL' for dev in devices):
            S.cycles.device='GPU'
            log('Metal / '+', '.join(d.name for d in devices if d.use))
    except Exception as e:log('Metal 不可用，使用本机 CPU '+str(e))

def requested_views():
    if not CFG.render:return []
    if CFG.render.strip().lower()=='all':return list(range(1,len(VIEWS)+1))
    numbers=list(dict.fromkeys(int(t.strip()) for t in CFG.render.split(',') if t.strip()))
    if not numbers or min(numbers)<1 or max(numbers)>len(VIEWS):
        raise ValueError('机位编号应在 1 到 %d 之间。'%len(VIEWS))
    return numbers

def print_views():
    if not CFG.render:return
    gpu()
    path=ROOT/'预览'
    path.mkdir(parents=True,exist_ok=True)
    for k in requested_views():
        S.frame_set(k)
        ob=VIEWS[k-1]
        S.camera=ob
        S.render.filepath=str(path/(ob.name.replace('  ','_')+'.png'))
        log('渲染 '+S.render.filepath)
        # The plan alone is exported in portrait orientation. Retain its height in metres.
        portrait=(ob.name.endswith('校园总平面') and ob.data.type=='ORTHO')
        if portrait:
            W,H=S.render.resolution_x,S.render.resolution_y
            angle_width=ob.data.ortho_scale
            ob.data.ortho_scale=angle_width*(H/W)**2
            S.render.resolution_x,S.render.resolution_y=H,W
        try:
            bpy.ops.render.render(write_still=True,scene=S.name)
        finally:
            if portrait:
                ob.data.ortho_scale=angle_width
                S.render.resolution_x,S.render.resolution_y=W,H
    S.frame_set(1);S.camera=VIEWS[0]


# ── 图层、镜头与初始视图 ─────────────────────────────────────────────────
def collections():
    sections=[('01  沙盘与道路','04'),('02  体育馆  ·  南广场','02'),('03  五四堂  ·  1952','03'),
              ('04  教学区','01'),('05  运动区  ·  田径场','05'),('06  运动区  ·  篮排球','05'),
              ('07  行政楼与东侧组团','06'),('08  北侧楼群','06'),('09  园林与设施','04'),
              ('10  日光与机位','03'),('11  摄影台','08')]
    for label,col in sections:
        group(label).color_tag='COLOR_'+col
    for label in ['04a  教学楼群','04b  连廊与旋梯','04c  庭院与花园']:
        group(label,'04  教学区')
    for label in ['09a  西园与曲径','09b  主轴与运动区绿化','09c  院落与花木']:
        group(label,'09  园林与设施')
    GROUPS['02  体育馆  ·  南广场'].name='02  南门与体育馆'
    GROUPS['03  五四堂  ·  1952'].name='03  五四堂 · 1952'
    GROUPS['05  运动区  ·  田径场'].name='05  田径场与看台'
    GROUPS['06  运动区  ·  篮排球'].name='06  篮球场与排球场'
    GROUPS['04  教学区'].name='04  教学区与连廊'

def sort_plants():
    # Keep the architectural pieces visible at the top of each collection.
    # The shared trees are in a child collection, ready for solo / hide.
    children={}
    for ob in VEG:
        parent=ob.users_collection[0]
        if parent not in children:
            child=bpy.data.collections.new(parent.name.split()[0]+'  ·  树木与灌丛')
            child.color_tag='COLOR_04'
            parent.children.link(child)
            children[parent]=child
        children[parent].objects.link(ob)
        parent.objects.unlink(ob)

def viewpoints():
    group('10  日光与机位')
    def into(x,y,z):
        xx,yy=rot(x,y,-39)
        return (20+xx,86+yy,z)
    camera('校园鸟瞰',(-575.,-462.,568),(22.,-27.,1.),44,442)
    camera('古田东路南门',(7.918,-187.234,2.191),(16.899,-172.831,3.416),29.18)
    camera('体育馆广场',(16.,-145.8,4.3),(56.,-143.1,10.34),26.4)
    camera('林荫大道',(-.2,-155,2.3),(.38,-65.,8.),31)
    camera('五四堂',(70.238,-39.55,3.54),(73.226,-21.633,5.846),28.36)
    camera('青砖红瓦',(59.28,-36.379,6.641),(72.142,-18.312,5.658),29)
    camera('行政楼前庭',(-12.06,-79.552,35.677),(46.21,7.719,6.017),44.636)
    camera('教学楼群',(-76,-51,139),(69,93.,3.),48)
    camera('旋梯与外廊',(42.54,100.73,10.18),(51.48,69.41,9.53),24)
    camera('采光庭院',into(-2.85,67.657,9.881),into(24.271,50.12,4.995),27.72)
    camera('西园',(-94,3,29),(-55,56,4),35)
    camera('六角亭',(-59.2,38.213,4.7),(-68.951,51.84,3.879),32)
    camera('田径场与看台',(-177,-252,149.),(-38.,-82.1,5.),44.45)
    camera('篮排球场',(111.62,-139.144,75.113),(35.4,-75.34,2.83),47.37)
    camera('东侧车棚',(85.255,-81.279,1.812),(95.1,-81.731,1.09),27.)
    camera('东侧鸟瞰',(380.,-660.,539.),(19.,-4.,1.),43,445)
    camera('校园总平面',(12.82,-21.68,688),(12.82,-21.68,0.),50,559)
    camera('南门上空',(5.,-239.,51.2),(5.,-105.,51.2),22.4,shift=-.337)
    S.frame_start=1
    S.frame_end=len(VIEWS)
    S.frame_set(1)
    S.camera=VIEWS[0]
    S['镜头']='时间轴 1–%d 帧切换静态视角。第 1 帧为鸟瞰。'%len(VIEWS)
    S['镜头索引']=' · '.join(c.name for c in VIEWS)

def display():
    bpy.context.view_layer.update()
    screens=bpy.data.screens if bpy.app.background else [bpy.context.screen]
    for screen in screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            space=area.spaces.active
            space.clip_start=.102
            space.clip_end=5000
            space.use_local_camera=False
            space.camera=VIEWS[0]
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            sh=space.shading
            sh.color_type='MATERIAL'
            sh.light='STUDIO'
            sh.show_specular_highlight=False
            sh.studio_light='paint.sl'
            sh.show_shadows=False
            sh.show_cavity=True
            sh.cavity_type='WORLD'
            sh.cavity_ridge_factor=.451
            sh.cavity_valley_factor=1.109
            sh.background_type='VIEWPORT'
            sh.background_color=(.359,.39,.418)
            if hasattr(sh,'shadow_intensity'):sh.shadow_intensity=.297
            r=space.region_3d
            if not r:continue
            r.view_distance=357.
            r.view_location=(22.,-27.,1.)
            r.view_rotation=VIEWS[0].rotation_euler.to_quaternion()
            r.view_camera_zoom=4.65
            r.view_camera_offset=(0.,0.)
            r.view_perspective='CAMERA'
    if bpy.app.background:
        for ob in S.objects:ob.select_set(False)
        bpy.context.view_layer.objects.active=None

def embed():
    if not bpy.app.background:return
    # Embed the exact standalone generator. No auto-execution, no paths
    # referencing a developer machine, no unpacked font or texture.
    path=Path(__file__).resolve()
    if path.is_file():
        src=bpy.data.texts.new('姜堰中学.py')
        src.from_string(path.read_text(encoding='utf-8'))
        src.use_module=False
        src.use_fake_user=True
        src.cursor_set(0,character=0)
    q=bpy.data.texts.new('建筑复查.py')
    q.use_fake_user=True;q.use_module=False
    q.from_string(VALIDATOR);q.cursor_set(0,character=0)
    t=bpy.data.texts.new('阅读说明')
    t.use_fake_user=True
    t.use_module=False
    t.from_string(INSIDE_GUIDE+'\n'
        '时间轴切换静态机位。在相机视图按小键盘 0 退出或返回。\n'
        '使用 F12 渲染当前帧。大纲右侧可独立隐藏建筑和树木。\n'
        '主要建筑按父级空物体编组。选中整栋的父级即可移动。\n'
        '第 17 帧为总平面，脚本导出时会自动裁为竖幅。第 18 帧从南门上空看入校园。\n'
        '树木的简化修改器只在视口中启用。渲染和编辑模式使用完整网格。\n'
        '文本数据块「姜堰中学.py」提供纯 Python 源码，打开文件不会自动执行。\n\n'
        +'\n'.join(c.name for c in VIEWS)+'\n\n'+S['比例参考']+'\n'+S['方向']+'\n\n'+SOURCES)
    t.cursor_set(0,character=0)
    for area_screen in bpy.data.screens:
        for area in area_screen.areas:
            if area.type=='TEXT_EDITOR':area.spaces.active.text=t

# ── 公开资料  /  影像只作为观察参照，不写入场景或材质 ────────────────
SOURCES="""外景资料整理于 2026-12-24。各出处年代不同，部分色彩、楼高、背立面及景观按比例推估。
学校频道    https://www.jycfd.cn/jyzx/
五四堂史料  https://www.sohu.com/a/286367953_733267
校庆照片    https://www.sohu.com/a/345335731_720413
校庆资料    https://www.sohu.com/a/345009530_733267
校史与布局  https://www.sohu.com/a/344960836_750237
用地介绍    https://www.sohu.com/a/430458944_120073731
南门及院落  https://www.zhihu.com/question/28120142/answer/966640864
运动场照片  https://www.jycfd.cn/html/album/1383/2024/01-23/110822383-124040.html
运动场旧照  https://www.jycfd.cn/html/album/1383/2020/12-15/084242427-21316.html
校界参考    © OpenStreetMap contributors, ODbL    https://www.openstreetmap.org/way/448900858
卫星影像    Esri World Imagery    https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9
"""



# ── 本部实景修订 · 2026-12-25 ───────────────────────────────────────────────
# 保留原场景的坐标、父级、树木、摄影棚和外景机位，在原有构件层次上改建。
from contextlib import contextmanager
from mathutils import Matrix
import json, zlib, base64, hashlib
import numpy as np
import bmesh
INSET={}
DGLYPH={}
FIRSTCAM=19
RN=random.Random(19520504)
def find(label):
    if label in INSET:return INSET[label]
    ob=NEXT.get(label)
    if ob is None:raise KeyError(label)
    return ob

def section(label,parent=None,color='02'):
    global LEVEL
    if label in GROUPS:LEVEL=GROUPS[label];return LEVEL
    if parent is None:
        par=S.collection
    else:
        par=GROUPS[parent]
    c=bpy.data.collections.new(label)
    c.color_tag='COLOR_'+color
    par.children.link(c)
    GROUPS[label]=c;LEVEL=c
    return c

@contextmanager
def using(parent,coll=None):
    global PARENT,FRAME,LEVEL
    save=PARENT,FRAME,LEVEL
    PARENT=find(parent) if isinstance(parent,str) else parent
    FRAME=(0,0,0,0)
    if coll is not None:LEVEL=GROUPS[coll] if isinstance(coll,str) else coll
    try:yield PARENT
    finally:PARENT,FRAME,LEVEL=save

def discard(ob):
    if isinstance(ob,str):ob=find(ob)
    me=ob.data
    bpy.data.objects.remove(ob,do_unlink=True)
    if me and me.users==0 and isinstance(me,bpy.types.Mesh):bpy.data.meshes.remove(me)

def prune(ob,predicate):
    """Remove only whole linked solids. Keep normals, parenting and modifiers."""
    if isinstance(ob,str):ob=find(ob)
    bm=bmesh.new();bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:v.tag=False
    dead=[];n=0
    material_key={m:k for k,m in MATS.items()}
    for v in bm.verts:
        if v.tag:continue
        island=[v];v.tag=True
        for u in island:
            for e in u.link_edges:
                w=e.other_vert(u)
                if not w.tag:w.tag=True;island.append(w)
        co=[p.co for p in island]
        lo=[min(c) for c in zip(*co)];hi=[max(c) for c in zip(*co)]
        p=[(a+b)/2 for a,b in zip(lo,hi)];d=[a-b for a,b in zip(hi,lo)]
        mat=material_key[ob.data.materials[v.link_faces[0].material_index]] if v.link_faces else ''
        if predicate(p,d,lo,hi,mat):
            dead.extend(island);n+=1
    if dead:
        bmesh.ops.delete(bm,geom=dead,context='VERTS')
        bm.to_mesh(ob.data);ob.data.update()
    bm.free()
    return n

def reparent(ob,loc,angle=0.):
    ob.location=loc;ob.rotation_euler=(0,0,radians(angle))
    return ob

def bit(ob,label,x=0,y=0,z=0,ang=0,scale=(1.,1.,1.)):
    obj=ob.copy()
    obj.data=ob.data
    obj.name=label
    LEVEL.objects.link(obj)
    obj.parent=PARENT;obj.matrix_parent_inverse.identity()
    obj.location=xyz(x,y,z);obj.rotation_euler=(0,0,radians(ang+FRAME[2]))
    obj.scale=scale
    return obj

def stamp(key,make,label,x=0,y=0,z=0,ang=0,bev=0.,scale=(1,1,1)):
    """Share detailed furniture without instantiating full rooms as uneditable collections."""
    global FRAME
    if key in KIT:return bit(KIT[key],label,x,y,z,ang,scale)
    bak=FRAME;FRAME=(0.,0.,0.,0.)
    try:
        with batch(label,bev) as b:make()
    finally:FRAME=bak
    obj=KIT[key]=b.ob
    obj.location=xyz(x,y,z);obj.rotation_euler.z=radians(FRAME[2]+ang)
    obj.scale=scale
    return obj

def uvmat(key,h,r=.5,metal=0.,noise=0.,g=.08,glow=0.,**kw):
    return enamel(key,h,r,metal,noise,g,glow,**kw)

def timbermat(key,h,gr=.23,axis=0,gloss=.38):
    uvmat(key,h,gloss,0.,4.8,gr)
    nt=MATS[key].node_tree
    tex=next(n for n in nt.nodes if n.type=='TEX_NOISE')
    coord=next(n for n in nt.nodes if n.type=='TEX_COORD')
    scale=nt.nodes.new('ShaderNodeVectorMath');scale.operation='MULTIPLY'
    scale.inputs[1].default_value=[1.0 if j==axis else 22. for j in range(3)]
    scale.location=(-926,0);coord.location=(-1150,0)
    nt.links.new(coord.outputs['Object'],scale.inputs[0])
    nt.links.new(scale.outputs[0],tex.inputs['Vector'])
    tex.inputs['Distortion'].default_value=.58
    next(n for n in nt.nodes if n.type=='BUMP').inputs['Distance'].default_value=.00032

def clearpane(name,tone,amount=.068):
    uvmat(name,'99B9BE',.12)
    m=MATS[name];nt=m.node_tree;n=nt.nodes;w=nt.links.new
    bs=next(b for b in n if b.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=srgb('D6E7EA')
    bs.inputs['Metallic'].default_value=1.
    bs.inputs['Roughness'].default_value=.048
    bs.location=(-370,-140)
    tr=n.new('ShaderNodeBsdfTransparent');tr.inputs[0].default_value=srgb(tone);tr.location=(-370,55)
    fr=n.new('ShaderNodeFresnel');fr.inputs['IOR'].default_value=1.49;fr.location=(-900,360)
    op=n.new('ShaderNodeMapRange');op.inputs['To Min'].default_value=amount;op.inputs['To Max'].default_value=.81
    op.location=(-680,355);w(fr.outputs[0],op.inputs[0])
    lt=n.new('ShaderNodeLightPath');lt.location=(-700,-80)
    sub=n.new('ShaderNodeMath');sub.operation='SUBTRACT';sub.use_clamp=True
    w(op.outputs[0],sub.inputs[0]);w(lt.outputs['Is Shadow Ray'],sub.inputs[1]);sub.location=(-340,385)
    mix=n.new('ShaderNodeMixShader');mix.location=(58,100)
    w(sub.outputs[0],mix.inputs[0]);w(tr.outputs[0],mix.inputs[1]);w(bs.outputs[0],mix.inputs[2])
    out=next(b for b in n if b.type=='OUTPUT_MATERIAL');out.location=(293,100)
    w(mix.outputs[0],out.inputs[0])
    m.diffuse_color=(*srgb('94B1B4')[:3],.17)

def finish_palette():
    if 'joint' not in MATS:enamel('joint','968E82',.75)
    clearpane('窗玻璃','F4FBFA',.044)
    clearpane('净玻','FCFEFF',.017)
    clearpane('蓝绿玻璃','D7F1F2',.087)
    for k,h,r,m,f in [
        ('教室白','F5F3EB',.75,0,18),('石膏','FCFBF6',.86,0,7),('浅灰浆','D5DBCF',.68,0,8),
        ('铝青','244E4C',.32,.46,0),('墨绿','28534A',.47,.26,0),('搪瓷绿板','22584D',.7,0,9),
        ('青板','326D60',.72,0,9),('黑檀','212726',.41,.04,0),('石墨','353837',.47,.05,0),
        ('哑银','BBC2BE',.33,.72,0),('亮钢','C7CDCD',.19,.85,0),('灰钢管','8C999A',.32,.57,0),
        ('布帘','CEBC9C',.86,0,51),('围裙','927768',.78,0,44),('绢纱','EEE4C9',.74,0,45),
        ('纸张','FAF7E9',.85,0,0),('板书','E3EADE',.87,0,34),('金粉','F9DB8E',.7,0,15),
        ('墨蓝','273B58',.76,0,0),('墨水','335D8C',.64,0,0),('豆绿','80B7AC',.74,0,0),
        ('浅蓝纸','A3BEDA',.71,0,0),('花青','336088',.69,0,0),('胭脂','AD352D',.53,0,0),
        ('鹅黄','E5BD70',.72,0,0),('藤黄','E19037',.47,0,0),('浅桃','E9B5AB',.76,0,0),
        ('黄铜','BB9456',.29,.69,0),('青铜','63483B',.49,.72,5),('细砂岩','D7BF95',.71,0,24),
        ('柱头','DFCFB1',.63,0,18),('深线脚','B79D7D',.72,0,34),('墙砖粉','E5BDA5',.68,0,12),
        ('鹅绒灰','B9B7AD',.55,0,25),('铜绿','2A594E',.51,.54,0),('木窗棕','67412C',.42,0,9),
        ('球面','DBD3BB',.31,.38,18),('球面亮','E3DED1',.33,.36,12),('球面暗','CEC6AE',.37,.35,17),
        ('褐铝','645A4D',.42,.5,0),('赤花岗石','6F3839',.24,.1,63),
        ('象牙瓷','F5F4EB',.19,.02,0),('仿石地面','B5B4AF',.42,.04,31),('陶红','AC5C41',.61,0,17),
        ('演讲台','642C23',.3,0,8),('湖蓝','537FAE',.37,.04,0),('刹车灰','647074',.48,0,0)]:
        uvmat(k,h,r,m,f,.22 if k=='赤花岗石' else .065)
    for k,h,r,bw,bh,joint,jc in [
        ('缸砖','CBB6A8',.4,.60,.60,.0016,'998A81'),('防滑地砖','D6C7B8',.46,.80,.80,.002,'A99E95'),
        ('浅米瓷','E2DBC8',.31,.60,.60,.0014,'B0A28D'),('展厅地坪','AAA9A3',.38,.8,.8,.0016,'858480'),
        ('灰釉','939697',.37,.6,.6,.0014,'696F72')]:
        enamel(k,h,r,grain=.024,masonry=(bw,bh,joint,jc,0,'floor'))
    for k,h,bw,bh,joint,jc in [('瓷裙','DED8C6',.30,.30,.0013,'C7BEA5'),('青瓷裙','B7CFC8',.3,.3,.0013,'89A9A1'),
        ('实训白砖','F2F3EE',.6,.3,.0015,'C8CAC6'),('花灰砖','555454',.24,.073,.0034,'D0C9BC'),
        ('面砖粉','D3A099',.091,.046,.0017,'C4928B'),('面砖红','AA5751',.117,.059,.0021,'BC7D71'),
        ('米色条砖','E2DBC8',.39,.19,.0021,'B8B3AA'),('梯厅砖','E2DBCC',.51,.28,.002,'AFA495')]:
        enamel(k,h,.36 if '裙' in k else .62,grain=.042,masonry=(bw,bh,joint,jc,.5 if k=='花灰砖' else 0.))
    for k,h in [('课桌','C58B4F'),('蜂蜜','D2A361'),('深榉','AE7137'),('榉木','D8AF73'),('栗木','945D3A'),('胡桃','62372A'),('枫木','E4BE89'),('深橡','663A27')]:
        timbermat(k,h,.29)
    timbermat('直纹','AC7445',.31,2)
    for k,h,l in [('白灯','FFF9ED',4.),('天光膜','FFF5E1',2.0),('橙灯','FFD494',3.),('青灯','E5F5FF',2.7),
                  ('荧屏','E2F4F4',.32),('暗屏','1F373E',.09),('红灯','FB4632',1.8),('出口','3B9561',.45)]:
        uvmat(k,h,.29,glow=l)
        if hasattr(MATS[k],'cycles'):
            try:MATS[k].cycles.emission_sampling='NONE'
            except:pass

def floodlight(label,point,target,watts,sx,sy=0,color=(1.,.95,.87),spec=.21):
    data=bpy.data.lights.new(label,'AREA')
    data.shape='RECTANGLE' if sy>0 else 'DISK';data.size=sx
    if sy>0:data.size_y=sy
    data.energy=watts;data.color=color;data.specular_factor=spec
    ob=link_obj(label,data,xyz(*point))
    ob.rotation_euler=(Vector(xyz(*target))-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob

def portal(label,point,target,lens=24,shift=0,replace=0):
    """A bound still at an existing building origin. No hidden drivers or frame callbacks."""
    global PARENT
    p,q=Vector(xyz(*point)),Vector(xyz(*target))
    if PARENT:
        # Compute local-to-world directly. Avoid scene-wide dependency evaluation per view.
        o=PARENT
        while o:
            p=o.matrix_parent_inverse@o.matrix_basis@p;q=o.matrix_parent_inverse@o.matrix_basis@q;o=o.parent
    if replace:
        c=VIEWS[replace-1];c.location=p;c.rotation_euler=(q-p).to_track_quat('-Z','Y').to_euler()
        c.data.lens=lens;c.data.shift_y=shift;c.data.clip_start=.037
        return c
    with using(None,'10  日光与机位'):
        c=camera(label,p,q,lens,shift=shift,clip=.028)
        c.data.display_size=.24
        return c

def plate(x,y,z,w,d,h,r,mat,n=4):
    r=min(w*.497,d*.497,r)
    pad([pt for k,(a,b) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for pt in arc(x+a*(.5*w-r),y+b*(.5*d-r),r,k*90,(k+1)*90,n)],z,h,mat)

def softfront(x,y,z,w,d,h,r,mat,n=4):
    r=min(w*.496,h*.496,r)
    front([pt for k,(a,b) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for pt in arc(x+a*(.5*w-r),z+b*(.5*h-r),r,k*90,(k+1)*90,n)],y,d,mat)

def channel(u,v,w,z,h,d,mat,t=.026):
    for x in (u-.5*w+t/2,u+.5*w-t/2):box(x,v,z,t,d,h,mat)
    for level in [z,z+h-t]:box(u,v,level,w-2*t,d,t,mat)

def spin(x,y,z,points,mat,n=32,sm=True):
    rows=[[(x+r*cos(tau*i/n),y+r*sin(tau*i/n),z+h) for i in range(n)] for r,h in points]
    strip_mesh(rows,mat,sm,True)
    B.put(rows[0],[tuple(reversed(range(n)))],mat)
    B.put(rows[-1],[tuple(range(n))],mat)

def window(x,y,z,w,h,n,mat='铝青',head=.48,sill=True,th=.06,depth=.105,mid=0,tint='窗玻璃',latches=False):
    channel(x,y,w,z,h,depth,mat,th)
    if sill:
        box(x,y,z-.057,w+.133,depth+.24,.056,'ledge')
        box(x,y-depth/2-.091,z-.07,w+.063,.019,.013,'joint')
    for j in range(1,n):
        X=x+(j/n-.5)*(w-th)
        box(X,y,z+th,th*(.68 if j%2 else .94),depth*.84,h-2*th,mat)
        if latches and j%2:
            box(X+.019,y+depth*.46,z+.41,.035,.043,.098,'哑银')
            stick((X+.021,y+depth*.65,z+.445),(X+.086,y+depth*.65,z+.475),.011,'黑檀')
    for dz in [h-head if head else 0,mid]:
        if dz:box(x,y,z+dz-.022,w-2*th,depth*.96,.05,mat)
    if tint:glaze(x,y,z+th*.83,w-1.7*th,h-1.72*th,tint)

def glaze(x,y,z,w,h,mat='窗玻璃'):
    key=(PARENT,LEVEL)
    if key not in WINDOWS:WINDOWS[key]=MeshBatch((PARENT.name if PARENT else LEVEL.name)+' · 可透视玻璃')
    WINDOWS[key].put([(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h)],[(0,1,2,3)],mat)

def mount_windows():
    for (p,c),b in WINDOWS.items():
        with using(p,c):
            b.finish()
            b.ob.display_type='WIRE';b.ob['材质']='单面薄玻璃，Cycles 带轻微反射。实体视口显示边界。'
    WINDOWS.clear()

def courses(lo,hi,y,z,h,d,openings,mat):
    """Partition a wall into piers, spandrels and lintels. The openings are real voids."""
    a=lo
    for x,w,sill,head in sorted(openings):
        b=x-w/2
        if b-a<-.005:raise ValueError(('洞口重叠',lo,hi,a,b,x,w,mat))
        if b-a>.001:box((a+b)/2,y,z,b-a,d,h,mat)
        if sill>.001:box(x,y,z,w,d,sill,mat)
        if h-head>.001:box(x,y,z+head,w,d,h-head,mat)
        a=x+w/2
    if hi-a>.001:box((hi+a)/2,y,z,hi-a,d,h,mat)
    assert hi-a>-.01,(hi,a,openings)

def cove(x,y,z,w,d,h,th,material):
    for sg in (-1,1):
        box(x,y+sg*(d-th)*.5,z,w,th,h,material)
        box(x+sg*(w-th)*.5,y,z,th,d-2*th,h,material)



# 字样来自排版后的几何轮廓。内嵌文稿仅含本模型用到的标牌字样，不打包字体。
TYPESET={
 "0|01": "c-n1NS#o4447?ECp$#o(arpk%=#&7D?U?#OBm!+Iz54k0puZxfnhV0#ko~zDvxt(x-11_<fCo#q1C{GOSJO)dQ)BY~gZ{KBa@LEH*#Y;~V*zfc%V4=J>w;z)4JsRNAJAAS>NiNmd!Or88W#+TpJt5QcKq_^g7lY@gPvl*k&Z=nMLr|p6LL^xJa3Bnu5z*5_=@CWzVBW2vdx2S6~1}cTs4?g>P@SX`7g|!bpO07W+DF5##c4JeEBmmN%5php!rbzOimIVsXHib2|tC&D3goQjyk#3@_p(`vW+K^9AS1iLAFJ-K`NL!nZ%>K#}pA6Kh50L?vsbeeNvOG)4|H2*9v)c<Os<1kb)@pwypxFhCLsXXh>_C@*J0}7)=MI^Mb)V^j0F33o?ALQ=O{hmpN3TuYXS*nu1kMEhui@v_0wTk_h}>SKnD<9j&vkONzqq#0bi%9}ry2>bg<7)YZJi`kuBy!Gx)1Coc89TJUv>p}6+Y6q~YrC9lCCmQzg5lIwwP5a*!Xao3otM2@lV2}Dv;PE&r%AgIBor+=n!$kz{m{`Qg`#X2CBUrkCw=QgN2-lMdU>r;OFA~b9=^_w7Y$_<MUj7<u|oZp*_%(fvy%wKF~Pd^+5t@Vp4m=NPWv)W4wX@SLqI;KEe)Cz?fH0unYsfX}s2)O6*{EGC`XQH(2>Ovv&3?`vh84NSNsBh5z2MPcDOra>AtAnyV#z|~Ea*UxTA2}%_E)T-=)wVnQ1c8Lb<E(+-r&lA$ACU}WPkvJovpJ`cXy=YcBn8uk-wYz<vnA7;?4I=1GVox)gj0{4gv1P8+WdZevpaPqL?5`(k;9??QYFIbr`>TwKY@N=8qu10AiQ{u0IRFx#g@;RE}?am1acqNvc(+$7F`oGL)>em?9=uICCBE7d$BKWmc+`{Ue#h+4fulIybIgBI$L`|dHjH9vgQS8TP?vK9ZN7%*CPOPh7U2QJ_8Bt#(=Z7fab%&v@ReNe8^_Ku9;JS0y^^o?)0uvoZ`JP1p~O*k0mYC!P+~6C~GFohBaC<%CKVKjR?j;H(P`v)aM!|ek-(yHROmJ*L&C3YGHRoWV4QlfI2og?!dG8w4sA~*J9ulr5W8?@N>jo`G}Yo9?M%7D|XY&_*CM<<{cZ_9RDeH=K&u}{Arkf3zAD}dB5PO4_MIk1EjQOMtQH;^)(a+IxTM8>0P5ZMVNgJ|BG-ivjq@%y2l-dFH43FyWKgWE$l|bRD~PfwZMeJ!OX#iWKA#P-F~cfv8r9s7KYRj5se>l_qyg2)8YCNJ3EMUOyJ!*A_^;TqfTM58?jS^K<p$+>xc;lV6ZMVw8hWQe;+zGUH",
 "0|02": "c-mc;3vwna2!%J~+!8_5wWPBDZQKvgf0C)B(lo8e>m1D2*H`~f&(bOF50cni-wmCqt-VS&Wk@M~jX6u{Yu%OS$Qq?QQ~e+1n0M<Q-Akcr;~p}X?^4borPQ-!ovU1@wu_p)?SGXvd-**^U%Pyid3G+8(~q3eZ5byQ@|6=)Ir`Z>gORb^E0|%<ict3BBDGR`x2xoAtChOc%A?-*oK^t|DYAxc3?DZ?CS%Od+1@6fY^aBB&oys`Ho4y|+?n0)y3@PII&s(Y_L|FSkqNPDPmfLuo%Yq|jc;2d7v1o)Z+Nn%O3PAh(@KsDeucfWr&b(9u4{$Pby)e=&$JbB3^uQ-RbQky_VU+9or}X2FW&WQF6ul&^|2;4bZSOM0{oUv=z_GSe$y-nnx~5QyNnXdSca`#F$^WQv;5uTpZFvETXXz4V`T1De@)$|j__oRS8zj2b3fBA^lz32@8-EZ5RDUMT(okjqSLAatoPScN;<Pu$emsH=x5bbnxC7e?PDe$x>LtnAK<xCDKwJZ9CVZUI(n>|`L*2&bp4pFTaJB3o-=d}xwZ5mmL3h?daKl@xq1P4uYR6Q8~Z|@V!YGA;3bT6qXdoqQ6`I|d8fLmd|jB(bnBN~mX33^x_ddgw<ahOh7b1^P`FAkZj};J^Umt5sPF^3cCB_*k;*eb&E80@y9Z#fx%*QZ2}-mnKkqCjnC!`b@zpI~k{t+BB~<fJLQKrSozJ91pH~wu-FB7p+8hU(yh<1hHY;dO|D<oOaWO3OMg$eo61mdAS}Bc)l2HbvrgytdVOO@csa}^rg(cppCLvwrAz&>++Uu?SkoeEk8SaVSCiU}<+K^VVHmTeFCJ#1TQXG3mHFUZ)wFn+4-SB~k&#E(n=N*M5^V_C1A0mDdb!y;%Fnd}yN)55m^~_)Wmn6_%rtxr9O=$VolJsseXwcHDiKx$gijWErS<<D&$u>;xIUoYF#RT$l($CQ>{?GIYyi<UJsMY)#4M-Nq|MtnK)IAbPkL-?W+2=JrP=@s?p+XzJi1ZZ5h60F(Jb+($p3vuA%CJJNJWt#DtNH%?V9-MBWW=QwzPj<N_d5+?nf>Y1!vv`6LnEJ}va&*8*zRk<AhA&#xt6WhRggpR)UOWIE{Pv9C?5a-UC*}0{&-#0iQpHJr&pV@hZ2^1kXD?wY!tS9R;~_xBz~g*9{i|lw$JQb9Ii5^Ubc^e{_~CYYxYK|X80H4Xqj&EyxZ(Zv>W<}2`=L$Bsy3|%dUv$EK#iue#2GvYRlUOn|6yt6N{B}n)H?(%@b24^7In%P<zt|gu=#Kh+GJCv`j7);Dd(Cs0cmpFvEHB7FuoL%yVj%XxeE0L=CeK4$i9ubj0Avxd;jvyGcuYWliD+W-y$K(_*350wyJEN9L-rDOAl`Z15&6SGU>nT%uephqmm-rN|<$8qbzjKU9N&Lj+wKZ-~^sMc~rBrAs7zwj_Lr4U2iJif1n|HnKf4ghvFEcY?NVC1w;&!c(&-T8d<ZyjU!tcx0<GF(WD2pOn(_e8^};=`w!+MwkQ1!Cb-k#%q4SE)Yv-ta!$2e!ypdo~_6QZRKlzh$YyL?Lc;gfod`W#^b!it&k~RR&U4Q(vkr}fUN3;F%UbXB4a(<a{Ja=G;#+k7~%P{F_W($)8=wzBIUK@2sR_v@-V!W<k`guc4hu@FxjrNqqF6`gcl{l@}Tl049KjvWJhR%QF$V2{+r?cwj)anD*i`EMq@mBZ^@a=l%u@Gg5IF06LFk)wjA=PxWy(p9QMRpX!)w`#5QIHA3Thqf{k{%L!0m$ryUP>N}P?i6uI)@Mvg2l(|kz&3>9{*?1r&e%ab`-A|UW963r@c$Ft=HBEnrIMs}c^JR%a_OQzm4x}x8DXZ<r043eZ-$y&WcngoH@*EbgO_xJzyff6w",
 "0|03": "c-m!G32t2>47?Dn@WyhMDEGfcXKeG8s8ZDr^T6xaCSPA)^Y8Q!S>w<AEBmVI_aGSOs1Q_fJGa0scYA_%HN3#H%?gYgbz98++{Es>XBBvttrTexV+HEgy&^%~J|#g2x0TmzhFa<Ib=T6A>AFv0cgwUi-IvVU;5@Pk&bz!M`c|EVg=<^sF3VEQRQcS7?K7>M(_9L)BL<MzK5dWLJ#vT%oZW?O6*FQ`r+pW0M-Ven-K}IVQ)2FV+7~~^o!E{uSNnVxuZrxsI}AHwUt%l7+vX6YXfOj}tIa#M1_QV|1iG)CJ$?mR1=07!X7ojg9UgfVE|k53@CNPGwHiWf?@h?V^icts<yB>_n@Bj8E*zJp5sY0?F5Krm6x_>b%Jrj-MM!vxgDrhGy(Xpzk~Oh(Z%g-eox)VFOIf_-L`NXhsYAhI>x_|Bc`i<@mobe<c{-)#`8*I#`{G(N-%&YERtVzM8M8}r6Pr4ZHY;$fGJ6r`*6T--6|r}-*}#UiM^&VkeW<dsW%|6kF+)`)^IW1?hD@$qj536}<AQ@x@~;2FNN+^C9Z`t!st!RtJ}rAzTbL5(l`BiUF_Q|bg{qZEz1NzO^P*G|gv2gFJ$AjSRhmXPSGB5wSa%$d_qq%3{c0zVIZJR)J<VT}?bQ=L!~_Fx_lelE?QYs+^O*i9XHlV01mJNAWumE@Jxb&!{Ru7*g4a_e>;6~k%4=?ACv4kpjY3uRJ`jE<&ls9>?k}VMJU&!6J{38lw(r*NX=Q7of^=7}5_H9fI*B?LnwvM2gd!^qd3ooSW?`~jJ~i7{GFk<k-3?xmEKO**PojvTdVh2TV&T<ca4b4TXt&je<bp9Ta8~ti$dLC*v{QsJPrANfAgYlSfnpc!>&^yWEdZ6;_W1UyF|_nO-}Q^Gp2c&**E{){89#&Otm<O>LO41eXhpX&BvzA=AQDhV(Rfg>jfPpV4#bJ43yv0%J@myLMT<%<(w?QO{ojV6Q8P~@9tt0e;ONk2-e1i7EdV1-W~OOP453cR+Md$_V(z1&XDhEx@Un?MlHJX9ewaKt`m=4>K96#sVfCJg?(@iiP5FtR9ZwOW9?5yskG_y#2Hu+3Yn}P@!_QL%hKhK)1TmG4sl<FN%Mz?dh}eE&FGh0}bLe?VQ3WIGZGuERo;Lq}wvsH@h*=UA=5#w@XnnRy8_KaQv&$x*Y7b7oyvn`Oj}ds$C^#O~TT$2d5zFvw+W(OdG|#-U34CgR4Xqvlcs{+l2+iq%zE)Eqjat65$j@4j!FUFs-;e;{_2=Z;H^;t$NiVL3Cxj+d951%E2qP(?${h6>-$1|Skg=FJAIk<KqQge^B<vxVcV+0vio^RwY6amohtV*Tfnv$gg=WhSyaNc2ryTzL-L=HTM(2)+B?ci1FJEuyW?-?C`~1a@a?xUAtXa2W76=aFdxjI4M9(uCk8{B54#tI-^>B&Op&J(DLk~lrJ1+6c#hlA}<8LpK2Rz%djVTV`EH%NPGx{^$Fj*-$hMgq321+YuGG3r+b&2;84o30}_{_`%9NvSGx<lYmdJLHhI|@QJ;54=47u8Zr!!LGRLi`;026X;nM@@6!b?-AZL4ImFW4BJ+g#=oMo=Wp+5)6jf!UGuDc>3mWLwDi_nhyxtytP7AE<IJ{vjD$nakYfYu#5-RWYVbiB6qo3j9&JU$e88iV4!<R7Ffj`0cY5Fi>XDnXg21<Wn?NYa0iy>>+>A^a+@FE4qVA+$Kfxx`2qgHn|#$D+{|r$;E_A>FPanh<(41d7Y5YG)^)gs-Ae73%5~)2<N{S(n`3!H(q5j&wY-ieQXWd5u|W5%4W8RKw_MA(`qpz`TWdO-o_kqHYb8^TKFEEp@jq5FPU$9b^lfNGtuc8qKOv%shV1OI7zPXgj+*+D2~Pt|nCz_whJZ^%_Z%ByXUfF5#cJeZ1}Gjffbv7G0Pus3&2veg$-4yj0S6G097~uqT#an|K+*C6<p-1-{$(=ePWyVpO4+r+i)B+lW`FYT0#N4CLdk(dB@lemj~Hm5wZz%oOL%!|dHFl?1<x>?S~7Gf%~dpGKBP9F!y;*<>5%l`27zPvR)z6MEx{oyM$V|DRdD_N{SSjSVKx",
 "0|04": "c-nPVTe4j%2%L~fArFDEq%!|$+y?Yy=cMk}!d{5bJoMMEU-Xl<$+q=_er`MA`}ZnP`J@i0Njad48xJUPPJ??(@YNI>OdxpvAI7XO^FTVMK?~BjAZP3b<A`67ldLsm>%KOXRKouONsrv^J9V~az|uX)<ALtSzPt1V{_$NoB)`R|mZ@?X+B%yxoZK&$v<I{gf>TVtfs}OgyzTH~KzKZn>mhL-(84ar$$Y`1-^2L_!_jUO^0?R{tD;UjcCkF9g*hC{OC-DSYI5`K)pGV5#w=QT9G*J$Bg83f?`*Zf*u!co3)u~rPHt`zNj8!>plzY96f%~Z782Rq2_%PO!vcMfsIY#^=NS2b&gW`IWPZcgv#JN&D8zVvb2eT4GKKIm%I}>>iC-GF`cP=*dCv`LYIdMc{P_~z^dl0IPyecOIJ5M+RMBtkpztx5i*82uO?`tY8?@@pZ-Ikwz9>0UR|HEQyC}Jh+3l`f6HV*cp|_%3u36GVFpZ*v_LnZl-m6mOsJIIrG;UM~vY)RM<eQtOeY%3$K8H0=8~vxx(^M*w8QuF#BIOdh3&tlI?KGGBl@=1dAgb+XbO|CM`|$_XYx^gCVvbsFO)!4L)Qy(t(*x1p?Rs3OPk)1;z~sZ7(4!`2KtpFzWt8He2QT=i4nL@~ji#HD1$QCOz~<f44dh8)R6}BPKk3tI#>wdpcym!x&p}ncSXI<y%zXV|P^!N=)t?lii_Hf8i^HzLGLUNe*v_5-d@xk5;zl25vjv8qO;q?y3yfTx`Lc=uAJbyNH>%Af))cy){cNJDOOZg&S4r>SX=L=6JP_f{c*o77j}wf49MR~pbbmgfsAq0R&i&9D7%DofA~VmcAey`2ji-_+crF+=czspjpyk|JXyucCmEe!R`4bV}W8qE0LNSzet|KH+ze<x3@f3k0pD(e5qZ<WX{wh|{<ulRT(T@*Jnj-itL{*e(C6;i1_^Tq^hj$FY)=i?;ByaGXpf9)dM9yH-uhN85Q3>NZ|7zk<uzTDw*ZlnILS(1FKU`s^x=*(&viTe6uevT)MJH$Rs({3o(2~LcocXD1uWm+MVOWfa-*Ux+4XcX<KW*#)TkTGngVBmsVqrE2mEvBgovvA2MktNG#FX&Gs!&~QOG}sGqpe*>?Oe$0E@So0K}!LyR-nAshP!nz_TUG1D7?0;&JF%Tr$-=I#}Qr5zGBsO7^GE|j1MM8NoV1pGJ-XRZE4%WX%nuEu={|rkN9zZ#RUN8HV0Z<+(V@T?`yZ1$s1zPa>ZDDQP5EiR<!l?5w-0$bwxXfZZ~}$#87C;LI<8k55B7(WPlQmm;a}}SQTmuZPhQ5gFUq>6n|l_wxRFwBZm`^f|1=b>6DD9`-a8UnBcAA!xwX^#j{%-YP}iU(d@<3s&q=k7jv~mhlN_z&RkfH7z?Ww5m$xC;}sn2iF;sIMoj$8by~MFNh7zgM^;-HF8$2I7popSctha1(GLwj%Y60Ch06h*WrbpJ;874|0XHTFhE}xzGFm;$qrO<xHd+Rq5^?E8tqR3o1X|nhD8`Sz@&Mtk?)NqvfE!w;g_S!a>cXl;g}<@-9UX%2>bHAAy!xht-7;3X_~Nn|5k+cOL^NkaukY&dT;ZM(iycJTN5F25i0mrd$jL5NEfzHhM29HL5m65iuzV#VCI9~YAJ#F-v;",
 "0|05": "c-m!G36f<g2)vLrA&V$ysp$J(W0FLFSItCp$HV-h2+304-{12e*<$OA`H!xB!v73l7VD({#(av+XiS$hW@^)jEs1C>bbFsC>iQcqm6-8#&sv4aj&t`-TjIpl%Kh6G6VGGBB$vg1u@xb$id!18nX-um9@5y{Aweufuj)MeP<NW{t2<K*(lnd<18ptr*wTlcOnN0C_`@XH1C}!{7W)u0JF88Z=d4}2(_?SF*s@h7PdMs9vQCUINE27|dG(5w1nqd<ci2&11l{%A2m9WQspq`~s^Ra*b+H|$<<mKropyrG)A5CFWXDb25!k{k^jz%t=8Gp-axJtFQ@&0iTn>q>z1!-UFX)<KG)81DvAc6(K`>!WUt=qz-=dC)^*zNbbAoX~uR)4XT~Kq~xSWhu4tVD}VuOVQCHGm^W3lZJoPl^f->#!=kl2efsF7{umQM(Aqxjt!cH?zsMBiSvxBAT3q4zytW1lH&-kp*DOkZjAo6Q-sF$H~v6u<{gyxu@MHHbX*evqXc>wEI-c|9E9W<MQCe1q#5;4y8VTQ31U=Q<s=HRT0pBbB8oBzRGSE~;z%BBg<|K}H8+as%n<q}4fkosNJZ1cjx)Kqw+Vz4y7D7sS&^6KVOOIO+zk-EqqhyqJ@eL=yVLzy_WN!p-Md%S~IhqgVi==Y0aC7g0H^Q7|#JQHhjwQCrLD9X&f)@V-8|U8rTOhvKYgYV7Uq7qz_>`G$btB@ZnkwS%Y2XRpiY=Wo?_tiu8I20`$zu~44e_#xpJ->6!#P!M9jBXjP<Vh<m`BSnyDi*;>py7}veufRgn3o1yV+66UPH|RjCO7z=*sC-DBF41$}XQE)>SQb^h{;Ip5*t}hRKj--_BPATQ{~`%5kTXd9eA_-0{^>WcQ91?6apzj(M^~pmJZJe(#LM(o0vEazj_OizQlAMZb2nSvKQ48&udvSHzwWcGG4p2e$A4&6spqEg4+oNgKZ*b^2I(0ooD+Aa#GXN4SrxNKN)*tJzIT^nOda`FAj+TKXQ9q+&E|iIJW9k_-3x9HCy1uuT?TgABMRD6mnKvOe{QKVAdLnZ`F>V`yL>7<h<<%hL_53OR+oHs1+44}ZgctDixPe-=F<5>g94TvnLzE#UljcM?ZTp7N~7YBZ}1$-PhW<-ywpV5L>QX~+wBwE*Tc{!WIx8D*E=IVH{$V_WN7XFKQ5vSlFKNoYd<1^Yn(w4rLJ{M4nLD1I6XgRVT59~qmMin7<yoEHmUpH&bT>@vE`MO8b5^KUsqY#*2#`OZhwG&yAHg^>v^c?Xyh>=VrW3H=^%X3Bq@RwP^Zy=EC(xFsr#UT1x=h+sPNo64D%J7PIjWKBG??;bdLI=PACX>&$c0Ei|7*ALvsM32T5IlFW%px4)}+n9DE1EQ7#)&HiDSIc~p#=4@+93row6oL-4PjRbRQHkJ?f8p@P+lA}+KRG2LQ@@gh3LGSpaRBJvuAeU&9366QL+A~MeEG7K)ZhSPIU$02nabfC$-*a$Taj55wB2&W8sa=<602zO!^kHat4;+g|3ky(oG(iW|t!HNn9b=S&xe39)GeFP6jaQkpCt2ol(5**Gnz%ix3dtk=8B2;l}y#Q_>b%~BWPLsv2d(bPbSk&PIu{cS?WAGb;DkD2269KD>F?(Qi?!iOoa335v(BJTzFt3C`S%VYlsc$X$Lj?{yX%{rP<PWt4XP5dhd~3<DBJkiKYw;-=aVAZ(E{9P{^`eLL0-0MH!uDDFp+@!8-bA_-o4^?^631{^+BtGQ`3x*uuE+A_+7_0zLJFgdb4^|p$-(l|Do}>~y(mFiMvK5mhyPT81c0Lwx>vOd;U75|kWt&RT(!ZrHCVb)vjfL+97Mk;X|Q$x-IXtV-J}Gdl;_yBujDM%S{IJr;egUb$;U68nE|2KWm|?ygMW;}Tr}-25FP+rV4j3c!VymJ2TJ`Ir!6hxgflK~sAEe3UsT){ePFa`5$}r@v%Z7HxEv5I(rI{n-&1F2FF=GSd-4*Yh`~j<3=i{mAchl)U=M`B-bO-M$$$R*3*1~)1^",
 "0|06": "c-m!`3vQh|2!uD}RK^c5Yl*V|ZQKvAPg7l~)xq=o0mFcu@9*#aXPu>IxBf@m`|+O^n2t3RY^<(*7Ph*H2d1vw3X?4>F_+VKV$*z|1vaJI9)(To;{-Ow9-7!VK8GZx+v<!l#4P8DuCWpmookLb<0z{OlchVc$yZ6NpROnN6T{~^qi-MSb3a?oxtQ2I?F&n$?h3f8tev0?4!Nt3+qM9Q^mp>ybLGTgb9=chroLx@v&(s*92qMyfsk=y#*LBS*tRZV?tA6x;m$$DtS#?5!NHmeare>F9}%YB6quUiIlT|PhcAN6oI;7td$zA}g4^!XcP$=EhFS7+w$~wei*JG1=r^Z=gD0^ymtG>yu}CwCU9+~6p|j7xWXMf(xmy1Dm4k?%nx|W@<Ye|`fywB&TG%qvl%}3{>_J~GSwW%|#6&c)a%_l}8*KLsY?w%|6XqcBl>*kaE~cdR<l6BFn8#NJJBFk9ODG{_LCF4ae0<!xv3W7U&y=8TEr-`swNXh6(Oz)%nb`$%En!k|Dw?3#W$zYP$e>e;&p|Yr*gQ`fR2U_epyKIG@6j%W`P#+l=-Z?wF7$l`jIv7A0!RJaZ2B%$3(5ZIe+@~n8x?w&uS0K05LNh1vUOiqm`5)-I*U>u3RhQylXemqjllhPo#cM&7THwWy#&{nKYBQ=&K2qs>=SGi+3hSDn4_?&M|Ig3UEN2O^D$3BeZ2}PhP`qYs18c@=4Y*Y8UZmoePGSJ`}TR6@4YX1Q`uEDWp8Bgg1bX+Xa*V2cakl&los93FKD#glxoz#+tQItYI=n#Zct)$wiLRVp9|8gcDCgX(HBJgD+`ex<*B6Pk4CHQU;5@E&g$x$wq78Y1FUCjCiuG??)%Qu$Fj%WGN09)b?vDaB%q{&^ZZWyw7B2IEk_R}I+#1xC5qIw>SfCGhtmCP?r-vF?j*QcIg)t}P+qIhwLYA#@r3)EzZs@ikN->H<QC|DyZkQ(Q-QzgE)PcLJHg1>&5Chyk~O!zO$nwNkU0JM>6ZqesT11xxM6X_ie#%^DsRg^*epO=)>E_~vys}R{C$3eGO4p$;p?%&m2j$K3)iFBa|%~8QV5j&=CZB%y&~0~TdL<?UbFA@<~sFTooA2!GDDNaiDG+q^?x+@^)H2!%D30#))O30fVg$?H0ttdlfv~`QMj$w8y2;H?|B%rC)vqeSFMUJs!vIicg*^q7H5PM^zO6m32CgY(XZ(76yiIpR}(8bUdb>cmJ7G%<AA2g9U3Z#^Irf4Gg(G9UR&WMbUfwqm#P`pYE?ULf%yaaO#$#G$l~LfL=%^YiMG#&9p>y!Mwti*a|RVt8ZWIBk}x4gf%26dI;Qi}@~-1ViaehYbV{U^>Je+3g<%fN-BKq^WcrA?r_nDm8YF5hnBvNdHG%Pq6w<_fVYyTU5sZ}E1e0<Y-eMFc>ENiW33@pnc5ViQXD8hzfRq5IpB58&6;k=@T=TTNjSx8XkSKaUDEU0(wTRQ<K3EyFSHu;^U}zenH=eV3Es#rcJi=ox4C;IIngE*mWCC+FQE6P}WlnxucJakdNGC42hM7CD9CE_pHrk4BM1b?3&6SYCBlei(c?7|PS<A^|f^C*TT-;pwv4tI56Dk~7C4+S4JBjp?<Q=rY37h6)z({1vUJe7=tQ1C4QcL^^zzbATHj-+Rc7mKU`Hf+IAR-oJOF!`&!~76BWM&MwI8F}pLrh`sJfrg)!~6glxNqU5g-skujdM76O1?A0hzDN|_)8;JNWSr6KFf0X@tTzCz~BX01G@6bVc6P^J$pBXWk;|Pd41^Vt)!-DlsQg)OOOL=wS>j^e+S`3+4K}{X#VFCEP!lJ8U-2uBXrsXFY&xVxnOt@<xR%JncFcRRF3Ao<%1N6mqlJ`9=|Q0ia^SoFljFyqd@uUEuUJ>zN}22;Hft+k5DZClK(!^r8^)k06E}&qQOVCl}HBC-{qkP)4dLeU1L7KJSNMOM!zqUux6Pazb#)T5%(-JxgzE|CJxjZkbez#^yWYHkU_B}E=ciaS|*~wXxZ9BM+~ule*OdLO+ys",
 "0|07": "c-mc7S&}6o2)vLpA&V?$>FE1kV-nC8)BPo82|}`1UteGQucjaJwf_nwv3#$>e4iZ5j>ljMSsOdTG}tE1hBRYT@sZSiVHA{C^_VrbBYcjz%7sq2pTc<iz4e3f*-H9U#keu?WA_So)5ebR#SRNaW5zqjV<tJjFaSYikIX}TFk&tOc5>cp*;x)1Mn=kmaVpIHDW`;EbSdL77f5l`uQSfr6$oPJdX1oh<2Ps`+X`d|N%wL?PTHpLea?W1M9oFpd5=p1he39^M4)MC6d%U6gPgertaCF#p3I}GhIBMLl)`g~1{^OcSOujr*sB>>uq@s3)-*SDFpR2^LE#I|PKcItE-Hr9b&TPu*TRm}trL0LdFVm)OqA}bdQl09W@#rbI}as2-sryd(&zyf6~6g|TA-p*Dtv@|ece{cE-c9;FX#t+Hzy(fEaCvskP^=#5$LFE*xWNNcr<pMl)Z&7$cX7o%Vp4qzU{JpvL~QiX*y^74H8`kt-2==`&C!Xv-@%e;nyQ|t@^6U*3(^9V3w_7BM|R9IT`&$oF?+nAc%|WlZGhR>@1SxL(QgW|K|>ux=cbTlAi-&ITgyPA4;{<x={Y7uk@wu{?DJFInSU!8O)}d4PAN7GEp^SfjjM<tVYi!OO8LIBnWr1uQLccr^m}A8b0_&MH@q=33Npjyozv(Zm~`L3Yx&Bcj@lq=%|MVs=K+uosSh<DcY=H&Zhfw3c(DokuxDmMv?Q32tsO}U&efR+GihqXLD<0qlfp)OjSw7uzj}Wj~e{*lS0%UM#`YL`38)sc{>;>)LWX8EHOc#aOIO));qjFn7@kUlA9d&ZLf|nd8Z716e7pz)K=s8t0TsddVYvdNAa2igS|ns*dMnH>=hXB>IMr(`(QmbpM!=T@4?p7{?mjg!g+%pQ?k)9)9aY<@(uLMSFHMs!EhFBNQPyV6)e`@eB~<l!6)xU<uuw3uN2pLsL`sBSr+T+=xdb`@ksGmT`;upJay$(e=oXU4RB$rHZ8&Us=A}L*fSkA@R{W5EEy-@Pe1DfuYE*@E>6~kSm9KQ1btj2<0l4YPjxNduT7w(j$%Br`X$G!;<<V*;WfaAE?PhVg8FQ&*g*t@@pekY-^Hn2q4>&6OHBhSc7>jWSD<TMAtD8J8{Re4<|zWO;y<HB{FdNsKhije<E@5Ht^*}vMe<w3#6PtwQ5SY2%EGQi1XQv4xC766JSyzQh<FLm3H>{P6@HFbw~i=#VK(%n$BLa)m_iFp;T4;q7I<0nAXrzA6_JH0Wo5w(>*_88Bxm*0Znds1UO*V0Rw90mtagRst1l}xgI#F0JFpb1+Yk=GjUHFN%bgZ27j`WQ{Do%a!l0Abjc0JjV(gZ&J{wE&in(-;h!yXe-7xWQq7{6FOCuILDA}$O@T?;uvFO=;GAh9_Vo`(4<Pe1++F~F>xKM9tM2X+u{{R}zTYd",
 "0|08": "c-mc83zA(c2;7i)C0}7JQ?vhVyaseKH<eT_auBd-(0qM;?f=C5M6CVaCe2OX3p(ZP#-&rn*U>reqoqrwIHNlrOwf@_?yECObLiN}&08k{QJ|B3Qpb)Di`8D?6J)I`H<@E+CtJ5u4xje7lSk!oc7BH4A%3&lTgDq3tIa8d=42Fcls`{PPDr(M8{TdvNVzlK@ODEG!B4C|wOQbK;vU(~t<=oBduup*E7Q(RTDQ5Bj%>TXlbo>9u^#c8HpFO;2+T(=TILhx7hC|#?HcaLTav>;<I*$7(6*A~Ke06rD@~F~EU%)b?Q@&`lpcJrPJM$I*Qb)1%)z(FO;aNH43x25KMOs=*r^*$QA2MTBsICJ%9N}(GBGz1$s+ZdnGtoR&GrRCPk4tlji4J==;V69544H&&Ziv^VUbUNB!%)vSeRKS3<kw>cKn`!>4Vfw5x2*F2eBIcEzA$-;_g_&%jJlQ!&%n}06k0OvKwf^DOqoaGVt#*Z<pJ(pxvI*bASgE{A{PDB7lU~QL@<?rMpwy+zBCD+0yM7q{Oq`?e-t>Ng7M^NnFbvs`^jv#DUJ6Qy#iVhWeHZhjwrM`5j%@GoBWmcG@Y5DV(E4AEMPdKBAkAcBk)YI(P-kuhtdqGU%b#uHUVOnhf_Hli+G4FrS9fJ2;*#O4a0YkNuPYGm14N`12Dhtt}~ww^xbT*IWWe5bNa{EH$oJMW0Us?|02B%v=e*N~FhaiOEP;$%J`PZ6P&le-NzrJy0>w?vc=FGZzI_>Bj$4M2V_E!H2%S+tr-7=QeVZn-Z{7n*m>~c$FE{4HFjU8vdOyzo7%j7E@|Jo-a~jVsxPZ9md4f9`+e~4TD@Q616EcrQG8y`h-TQ==_%}%f76vTj?f?l5WcxlDNN~mT{}Zux(4)2M5bR?jNWDLF4Zj8utWrbZ!iEyS$=MO~k1_n(k2*{od21sz^5u?WDeOkJ1B$wn`WOH-3b<o_89Ds6U<<fN!MeFHgV^AEno1xmrm;+}g-T{yL=QV2V`a5v{Jq)(V>9D)SKC_Q#EPO>vv*C~;YYe9*7886FR4wz*_L%J2(-;5BfjR4Bs_R};jTBjgEvWu@GF-duUdt)ZBD2g}U5)?zT}zbsUY<ZdB=NIyM*$tTTh(#_B7&vo+)Lj?n=w&T^aUsvPZfgUdg;EsNla=Lq)ey{zkuIPTe;9|T=6fm1Tj_%KIXunV-%GChlrZrtXltFTQu*wc9%=^A(z&w2Du~#bmEyuZNFDWQxFJD?2ph`%xuOV~>$k|<SmhStVV0k7c!t;j6djW#Z1g;Tawrd4yvE0DCl9IFVAnK<Tf@9G4+>l8nIw>r)+{U^BVxQGF&JtTv9&y2Fte(QQ7ao*7X-W%7cAKiKp8j}oU{mLgGoID=40;yz?e@Ui1s}SeP%%~o6B-yFx^_@u%4r+G@LUn$VO~)1k|pI8DItXy0I`~pWd`HcW~bFh);dh%u;4()kBn5mOX^5)GXl<l)0Kb-b>tGMfNv2H0Em7oAp%a%gO`tlnxe7|9V$Rq^o7DVG~l(Z{tD_%R<Jo!sMrhdL+Y`Me<7h91u||ve51aQONk48^&9-uZ!P-+>W!PT=RTfNr<eT!CMbKiBHk9K!j)SpvVcCPj(bW5P|et=;IhJcJHBk41;$YApq`gyk8QmjZ{;@9-T@0t%wFJ<iC&h>E9A+vupGG#+b6flkeadu3EH;TjTBg1BkxRXY)1ZfQCW;^b?gFbsE=BqO`E^Dvao8(115moNFfiPSXxKV@#-rF0}K<hClXZn&q2R6vwl~<SfRq@-4i;or&guKS6lrS!wV80daOc)CvcA<WPm)pqGeP*Bc6p-i;f9_omDCfB7Ep~NvYu1$8R}nTVJ?WMucHp5uS3ys9&t=m^f~Z*a(4#!={3rXMw6)k&AEDn+3HffB@4OxbVDb5mbS&`hnc+@shv4{|8+GDsl",
 "0|08:59": "c-nPY3632p482fw#Ev;jl>1*}-eM~KdlZc_A6$TU`$7Ny{k#0yrLWPRukx#&SbP3?NNl}CC9(BcPc?DWGPa1TtZmw=GmdCcRy!g_DSLMkdzoVm6UVNmHF6Z~l(JScarSODXPq;>vaYj8tiMWIyHD{sbwoFDw-_NJNMndtYne?F)hJQCz4pGgL@%e#Y1+VOJs{PIgL2&|wUHLB?3J`yJ8AgXTGHyClcd-X=L!Q`Jv0smDPZXxhM*?Uv|GKpTRo(;bt0{ZK@ILbXP=fXD51TrjaKcJby~nJ;9E}HEoo;i@`c(%YG5zqnmn(Ry5>snk+V$D4{Vu?u|j?>>*RqkO6y(-X4SjnMBT>*9DS#!<{Y!$l{-@B5q30=tYw=xB8FEo+R|dH4u?sB#iFGdYr3zLm@VxX^~@oC&gr=uQPwPG11-a3@7cY3)pM?A#w_L&uwbrSGnyizwz*G=Is2N5vI-|&iF%ykl`{YJEV3mNB+5*CfVMJ0pm4_cTviDFE}09fr$lXyHN87pn0K4tp0t9{8)n0yofhX*pNNIEClLWyE#)~SSJIf`Q#Je{kTpx@I~kRR|1vr@e8o^Lz4eh{M6)rpkQAe4VOY#6(#D)GExOVHnKIt<4isWYGcmj_m{rU|L_pcrCFX(oGL_0rn~Jz0Z6mJI-Un%*l$#l46aFX9GvLYeGtLkV`+MAV2qft>XJ*2IXNwJh<VpL<V>%xpB+7v2_WC3pB!{G((Anlh2%oTIW2fEcDnt1^QC#AK)LX5Y_7f$uZ<UPQRxU%1o+a9>(LV+0FuIu{4a)dIns8t<>AD($J&y`dT{R1FW6ccFp!`W1VpGx;?AVtUIuEDD>6hl@Y{5!-X=~eqG2^mGi}aEHYh{cr*Q0n_kQxYmRW2$RN$bcq7iu&f(@-W?*j*?oJ&FCTGH+xfKaUfg+^%EC99iQaPpmW+a=>TaGQ)5i=w>QC<7Cr=i|pOPifi5-MfwcKRAePZO&ePFx8M$hc9DLqWLupK;><@R!^!~KaD_5gwLVww9VVX9G7cdAbW<MZCQIL_A^WrDu-(ioPUwc|6o?wlyH|{Mg9e(4*b1siT5K34(6!^5cA<V*9yZ$>Uc;@HjV`QqT`<|o8j1i<ccE#!eYc6qYT^N-k^1y3gRR01k^01yeQrdpQAS15T1zzAQVkwXjB5@QeiIw;iWM4hW;G*})0!4W*zQyvz{fN-Jjo77ko|B*c8@Y4#NAAej-Pr;?soT3NS2+f&qg|uwgT~P8sJePj~&@xvGu54e(Sj?syl>QB1#+Ai_=Mi>`aR{_Pj2>2!<Q=$b2D%KKu1`=@xInU`ZloAW3~wG~m9fhzA&2iadquK$ZU&k?FF|=kEX0zP?whzqCe2t&bD`Nxl1D45~^o>;N~(ZGbcYBEv*<rLNKo)7HrC8KoR_mk*&xKv*@cnOI6K8pU_0HtsWWC9nf>L*;yj5F3a<I7845E2sPqB8tyCZUrj)BrO)+AH30>7><&%l(g`yjX+NN^qNYJ0qnkhXpYvC@l$Z*73iF{jHT%MJQF7+yd&V4SEkVoN#MA14?ySx^co7zeZ@a0^ezQ7!mAWYP8O%_DlG}Xc{y=++x=QknELC}d<_Qh30Pa=ypF0q0cGo)Tnms-X!1jbI!e9J|I{0%I3W@Z;}Y;j1uh=zqM&upZ75?7OXK;Z0#6UQ0Z3GB^m_;Zox6Uhz7#tf$oi6iWsDh64@X=+h%kj8u2kbLL?w}50k+E(2&HSvuX7lXiZ$_#!U6#Anz}>C9}5TX8so>2vy7@9`;9k3D%_u;f7}COxr;}upK-6?0hqlhvTp|idTiJ3uqCc?qQb8?deCO7TVMqoe%G=d7>%RkwQCXJ*mXNmzxGsRaNTD6N$Ogtk%rW*juZ?zlPCe-SB+N*C@!i%bE=C3bl(EFn{Teda>aG3_K2I8aLXP)mB89sQsG^%WwF+p!8YS2AwaJscyERnN59#I4DBrw0BC>s0QAj1(}`O+%4xxyby9h|YIzBWTPhc@Njd^|?2+f<{*UJ5P*0R9D((y_mNe)khD&8<^}n1F2?7qZc7;L!AB7Am%&J#Xm{Ub{^l?wzlUQA#kw7kqM>j`x>2vKD#N0xwtS_(ifIgpZJ)T4Wa$T6wB(fq9{;wi7L8zUy)91+BcGorGi?@8VXEnGrpimNFZe<0or?Kx!za@OwjY}Q>sLUt%5Xks(17-_>SurBw{D4Q23B}*;tcIgsx(cK9*~eo?aw@t=D5Q~>SI@f9BV9Yu%QJY<f%lpBA?DUN$KGGONFz_EWOtx^+;GHAM6d$otzUN_td5>4@XfaedGq)#hEjK{`9@-#ZD>)?zC^S$7t+5Wx5q%AbA66}Qx{FUIPu`>H$oIGzO<uv-U!?G!Kk8IURIDZFX)8TnW6#>`Pfy?x_LM99Rjsu%)1nTttYUa<7R$_-gkKVrPqKn6SU%5Gt()hxzVDtg~PPwqlo>#V_c`A|BiVJO56ZIKIfASqGR9q-F!d$8GvZ7bGT7NeZzl^GJJy{Mv%%0BD3ea4M~KJs-L+^y9(gOqX59+@4^Znt5Ycc-rU0l$S9}nH0vQc(RN@9R2@)%Bby+P;O$c%Y2W$-d#HgTG%(W;6$5}@iP$QBAK_Y%kWu2=3Vt6s3nY}HRyf2-(?cZ5d??C#(7Sa#0E`C~*Sj8SCzf&tK0UgTPMkRX71a_8Cy%N4U5}y)TgKCK^VFz4*vw-v$9-I{NDsJ)#ioinZazGGSTAZ@tN~<I4+RJCu?FXXd37B|OGQwr^}@6JAuXO!9=(9!zK$ELx&(r^mq$PV;euRJ1%c~OJyan;f+ze^3B%V%wGglh0WMgH^ubI+eubKPX6X+gg`Z_{()17l#6z|K5g2m>nak5f3;becPB>l#7P3M>b#Rm!&cqa)Fr$F@g}5Ge%BmrMtB3d{f1NuY^#7H{TF^(&KQP+y5bj<N6@<It0dA+;_oG~a(I9}jAgvqrE!_-T$n5Chxc=cEZGh%;z{2mCG#*fPRpIlfy|dtm6wOG7CdDW6G=8@SNFPr=n4-w}J2?P*;>IUH5O8=ry5gba@q_#i(s@)M@C&hW-0^#*Y#d>|m|;*6&N+c*u!APZSL~{~(2@u+tXEL<P<#@~4S2eGh(d;$hFFMJrTYzkXAT3uk1h^?;GAg)M{Eyy<wfs9kSU&!=qSX3SqC2)|5-*_8(;3^U?JHa1RXSXJnNkH=)r<}afCLUuFdY?K(E040`a)iqZtT4pv$BBZHCWb^kavb8z7G6b~H?gI8%q<pd#WlIV3)QDkrfb?vB;t=I{hOb}>70-pMW`v>(pM82nE7P;E79t~xoP{uD(PhF6dRDrqn)Dnh$aSYNX;|BIqDBLTsy(tT)^o*_cZ^mOc?=VheIa)C<V$7lW_q$(LL32cuXuF72eA16Ujm7h9U9I#J!w#v9<%1rG;an|?aVhTDXQQZdie)L@en$CaXj)IC-i0UWfLSf#(s(K)<2$<pD@k;V*q-cio_Ig)t?^F4gWRz1ix3cI)T&c;K68OwnEQ@D4oqMIjCI@IFoFo}p>9@4qSL$(fAjN-O8r<{FC?jR{pR!nd;n8ZBsxD!*k{@^ioWa38LEmWW_3mTYvz2HUoT9+1$l}TjpVp77pq2m9fwb0l7gW_yQsjr=DxRVl>5C_MCHM4qMj5%+(F5+R{mW6nn27J(DT|7g_Y6v|Q)cR53l>{K9jdZF@m%GPM(f-eN8%^Da5T!D$qKZFR?^E;R@7|U@1CjZGZGvxJd-w!*ShV_7;%g|`-o96-Wg+zF>1@NZ9fdJtUl8kX;07SX{aE$D*+M+=-?DwNk9>3K-tlELl@E!LH_d~Zn%%WD|$p9T&-E<38Ls5SCNZOLHW^l!xDBy0+VVu!WrO+@~;Vtfnu=55v-fDTD;GojeEG)rx2}arDhzBdS}EqO%%<5UP#FqtU!uqw1n(Zuhi5bZHDti(QI%PPx3yVaNe1u${C;R8~o7Z2aZUoF5alX{EKeWUy}Goqy`YsR4V~~IU+?X;ae2))@_%<5h?n{ngpKRmeA<&tGeigb`fABa%-Z91L%cT5<VeN;rC*gOY0H|Tk1)P@lSI0@tEQn{K^XMro}D=S^ei}J__)=FJh+S+}<ufanLCo0ifI&Mt~}JMk~xaYZ^WN3!?2cb7ou9Qsz#6ac6AxhqA_vEXA62CkN`^ujNbJneGFWC*Ejnn*I6n9{`gH+5",
 "0|09": "c-mc83zA(a2;GpK0uh9@boKtXF^7+@C#j_CB8vPEzVGjE`a?!X)))QZaJ%}ml6OHzGPfuPH#4q_7SqUX@t9riEuNF@Xr^8@PNt9^JH^~2!Cp*|kE!=)^HikO$hLc0nk{UY(7ema9eiAhd3KmsF~K^0<*_SV7O|64i=UulrHF!6hnF%7EZDn!c<RaVP1l;^H#S%-vG=g<5y@kWJwDGAf_)j9y`{|)BSsj~4<c*czK7_p@-lp4sH$Ws8v$jLfNLeY_t`v2Iblc&1Ss~Mb84cgmlOwmWED|Q9`tM5%%o9~LKd#{eT+~=C7CSdK8{PfSnkX=NrK|r!8>v%Aq+p`oxDCCvyHd~Q@eLy<L;A4`<{5Q?=BI-J-#Q1KB*&eq`R5o_w4c}LPlE5M;NS0u^ibgY#i|pGU}zRwAgbJiR3B<M*YQD$#kX-kijuXLM{4aY`FQ-dheOuaMB5fnV#tl_o;5%r~N^)X?UB)qHQS2$%JcGR5BInhpEUwm%I?m{^X4MN*v@45zAGIHZxF%&CFnyBEFY(|6>t}$0UgTFn88q+&IJ{o3l_!wwx&<MxAD1!7hjl?_SCR<fHm{@S>W5ub$6+rk=&SiC(8OT;c3MQ~=#+5V(D98i|HyzBx-^U)0qE{J^VfxanrvXob`nM`aqd0$28eoDL^O%F8cRd3PO;4ggxZ;#c`eSZHvXUabf#YNpZYN&((iWdO!D3<9aNxs;f&8=rsxHe8MF5k$^)u0>mJKHX!+Cmt82*sz6;sP-<dB4g=-86a+$$HWVi1pl5YlkOcr_}<T|tFSR6he#B>mezfw(t|#FcXpa97gwsLzY49goeQlR{n9^}a=oAqEpuN00lVB-$2u-a!a>x@V>Y2i^5Dp-A)+$kN3&2G0!7B8gUO;*f_C82FawaQh1)2ece3IApV*x^*S%5VT0B(_T<TsCOpS>i>~p`<{jlqqbr68=z{aCw%Jn^&P6fl|i!<HpS-}$lq{L27M*=<E1QU7VG4!t*`~{FwyUSSsjh<JP=1^6gr1Fx&qSre6a_LnnMnVs-ba~V;BJCAGOx_n13fHQ#|AmjK5s6^yvB$&IYUJeKDoLE_DmRnhXVIJD?D0yU69yYP8F$I^Na)TB1TFEJk7qz^jJuZ+R5mcP!>s)__^rMMU$=1pt#MC38I0Y=e^FS|_=`k-N;PCRE+Qs=K1oHY+6Nf!a|2QuGfOcX?yD<Y&;{^U4Pt0j2O*05X@N~Hjjia0S5{<4@A^B47~q$qpC9y^8tKDRtl;(T&q>R=tq#ii`!rzT`c~R^;)-XQQ#U%=KYqadK6f2o1=NdId5_fXvov`qcC3m-ktkN_2TBkdHEY1ayQGwE!gp1+z(T4wC5fA~Nz7ecX^JhN)yadH<R?}=xX{EnniAMr^~zJ+sJ*)_4{Bb6pa2@GtRQlhjIb897liW~tWg1JBdlFj#qgDz!nJw%X}{82Y7by*J*A)ldfJ0nh@@s@5PCcuxm5GID|x;St$LhbE}@BQRv_;}s~&?uR#aCZ2<l1BDu4hBEmki`M&NlB9HKG=Hs)pMeXNSiUAUP}K?dWa&>Ua9Zi<8fzEUlq9duH#nU)mK@x`h&;rhZ@*a`z{Km$8+RZ5`=t27W_nA@bJtwrXSo5VNu*S)&fnnbV+{$vO<Xwf9nZ7Ur_x{-kt&$QoFy@H^@fEtDwUGLmxnh}c%F(Qo(?r_2y_+EqB4c}bW1_A<0JQaF=b6FcO5B60LJ0xpa8+inGr#L{_^MX>1LSWQ#y#zgJWUJn(k;)O_ibW-kd*NIXJ*)CO#7Z0wjylwd#0g}+7J+MOnbNU>9_<UurqkK-e7A*ZEq6$uL55C5Nc`~@fiUdvMH1XJeiz}Xj=vHC1xCG9@YG|<zjPhH9`HM_<`R$+kK)2OLx!@3>P{dCC@^v()`j8q^9#Rzk^&=zY27@RbfjpmlaGA_ph^_?Lp<*U>&l9@43&icl?T!?Z5Bum7`4Ff6xhTyD>2oQT7~_^Mab((2@QE|6`m|S=9@h0>X7iynvDFeLdpz)HCaJ}^Q|ZEj$WV;EbWOYge;6&WXRyy=>TH16`AkkfZlioB}xDM{0G#XSx^",
 "0|10": "c-n1M3yxbc2)vL}nLj?uYVUuI4&ayWMwKENPq4wm!2A08+JBf;B-d;I5q1mtUIiZ2j0VXMS%YGnt_5<&Q6BJ|lmX?q4X8p}y+Ddk)d6j%ae@0Fj$JS!slmOK9#3Vq1<Zr_Ua8`dz)0vOsqDg9&>@#I7%8OyV=SRJ#c+<oRPtUY;ci}-N1Pl?5TyKMZ{fi>LCz_R@K73zjl9nOAdK|r>9b@z=50HJty1R1i|6b{GEz?i?Qz-Kq)PP+R}%-+Y%qJp-RXSz0h1$tk=3?>rA9$lPCk2Eg2GqxCFg<+?oNaM7~5jDr+}1)eLzEg0~RO4<HqgU;eU`uWVt)~57t1Bq6)7M+FEFJ`k=ytMFdS5_VMu(CefxyEbfJ3D%-l$N-Vd8CCI{*ljkv#?pa*!P^Wtz^xLK0oA^;}CIrx&SsZ!5&CyvCGPq2LTb^cu+)l(z$B|HjiQBKIiV+WysKiYOkDW$hJV5<+SB7>S*m&PMuxrVn*|qKGr_^4*NQ3@m;yCHm70K3|+Mrx|1$aDdazCN+RMDa720>9=S-K$Q<|6`|D*|+ReDvn_9o-}ln8j6#AFiGw2wC!KUr^B&wda1)VbMBDc>aAg=ETt!MFk!|Vu+r)M}qI1K!4?Fp}e`FM2%V}uF)yK-t(mV1l@N*lx7BiL6;9m)t?RK(@IiLx|ly*C-C(DV#PLZCwYTD`e8G%2b8cW3~G_*K~aV28VoGEO^+H+C;kG1&og!PNIWQ-_I$(w=+2*MU9<?Jp}0Y<vE2$gk?&BDaDlNQ(I=^7;+cTcdIg@^G>8#+j|;K;%t}KOUr<0AHHZ>EOyz-!K0vUyQ$LP_Jxs5UK<^^olz@IgfcO?@@e5vTuTB+n5r5c*2?%fN@z1rc?i@h)CUrE%nc5YKe{o+Oqk|Q@LVZ~*Dqb+NP*kgEd=@@+J*Tij-)&NquayZ$xc4!Pt8yq4D|Fu`<9O}Lw1wT6y0B{#530B2q=U?Q5D@M?W1`8;7IidR$aBn!IwmcQtNspS#p~<-rTEpmFic366bGbOS1Sisu5M;@JH~eD#+I)ZpwzlbpuX^L8ThCHtv_SsYDGd{K<kQJXZ83&NM3zARrt2{!lv_Bcw})dpcH5)fzUlFa2f6>x3g%Eg_Y=<$ePELTCpn>&*E$1`KvC+QeT&;9HQ71uFBX+<03@eLk8KHhS&&ZxAbRBeBykstm`31j4W@H3+;~?ApFq|E-UwSC`asytFzGCt?OE4^`|yqg6lT39V%J`9It6BKz6Z>sqOG7iqLz35RE!k?8<kqK)@~*F2%9R3=oE&_hnpx+pG*_0$0>?lPstlzQ6whnawi?",
 "0|11": "c-nQ7Taw#A2t_x9rg%53#WnliMu6_PBs=*sIv}`k<=5+lKeQGZ1OBiPEB`_<Ms!@m6p=P#Mc;Miwl>qGwV5;KW+}1spX}-`g6V%DI}NlIq6ZQ!9~djwkrRtcVnHEy**(QAQokVOI&Ys{#4^G@#uVhmAA%0-lO*$b+YvKi>NM>zwvc8XhH{uM?sxBERPZpxJcFyT+b|9}SIj_?&FtLOqE2%s)Jr^Gt4&Sm+5T<jTgG+M_ICIhaqJI^=aL!p@VGCOy6|E0-0~aTuQ>$0*18{lV)l%O!9(3y9%f#%%`SbwphUZSJWw+7a~6d<%BQYFZ#M4+YuVlBJ*vLPyV2KwPF#POu!q$%lpOPJ+VySi_3eKzT*qVkcvaLz<YUO^hgbAfmqeJ&n1En{DuH&n9%<(U7~vFg#hpx0ps1*R1gK|Fg$5HvXImkysyd+oIZ#Vn5YYEXAcO`ERX2TWHbLLtpo&LFDPx!p+_O3=Ju;JOOddrACZ`KnLA!?<)NOb|Z#q{iREa6z1*)f@3+t)FTDUftjRRzX^rBK>&6=IL3&zs=U)9rul~n|7%|akW`$H%nL_vm@>Pqy8Mh4QtIiVA+tWoKlX5ND*Y=vtNZdtNLb~d`;_xBI%S~b7",
 "0|12": "c-n1M3yv%|2)qz4GJiPB>fQeuDX?diU1c<q>1u340o7k$U*{k7!x8ic7MHaDr2#AB@B_<oL6dWGF*$zZV$NL;REgi9xTg5q%||YlC-PlWUJtC+2m0yO3%1`APelv=!aC~)E@FOSL1u~c0l6*AE~v(5Jvr1`FBk}SF=hQ=-Nt(jLa4VJIp_m}Bk$#t>+U`*l6|pAtD?cGA3xf5Y#?yL@lAyDU?u0?YnliF5DTk5H<PMyn?U1XoTlR^midlT3yrx#kK%Vj*7O>`{}hGuz;!SV=6Y;d^h7Leb#4|XnOo=w(^gVFkd(Y;IB0@1829Oy#(_PNupMQ8g)7h4%<9t#r=6oVGcDyC$w6X1Sar*bn9~Om7S&ftOOIFrhQ*7aS9_yF%Rbt_2>^9$uM~Vza}!hPN1hj749xoL{q&!#gWjrPgxTXUtU9Dj5z)*qF9}cC`pc1ed3A)}Mv<uew4R#nd|;07{xxYMz6JAS)}snlSP*x2-ZPI!$ETgohkIr7J9B90SM!6kv=+3}_KIYE8($J}zM>zbf2UaNag7tf^3{N@dXA{(M;AgrgILZ#1mw@R2F%Uv6%UjG_gex{`*?zcymhg2_=1|<@j!QdpgK7IfAGpcZpU7<vYuer2ES-_TxltgP!Ba|T>ef#kly3u2a37tcf!f|ps17mz71$a{f_LRGmz8E-{4M;2$z0u5BIn|Tvi`YAObtZ*7Ycm!bD#X)%)an&~K{?jB)>_Wdw4;bM<Y&Qpx%SLNV{m|987#th;_)^j+x}63{O{gqGNp#}wLXxl)lISk_o+a<U>kj0KHlAsa?!^=qn;;6L<Zuaeu{R5aIPitJiVd}y@^D~`G**0`oL>7i8{%;-FgsZ8j{Z3IcIv@Hz?Dl5A!u+k1apb6#^lwZ@782^cijW92^zSsu$i5l~VFU5Y_@D@I+jEwXU+}t*faUCE<@Rj9?uxTJNnhilr>rGC3FS1Np9p@r$vf)){#nYfof`rG!ms95nChA0!I8)Gu1k#=MQ^GMP+P=*>X3g1%?aL4%LNY5tl&=y#MdOLoY>Kuf7y&QaN+=%Kx=i?xB6dq@dq4UP8lP(hq1}DW9MmT&KzOkZUIc0Ok8k2>Oz_jR%8C_}6_YY%G|_ltLR80Lvllo%6Dct5*BojHQHY5PA5v(^swZS_UM%;3f?^VnL-S%H8z?E}uvzPx6Jgzp=T^Hx#z5on_wT>H<_a4",
 "0|13": "c-n1NTaqLp2)vN9!5ckG$K3xKn;_LY)3IM#sX+3yUa!{|{UH*{g$?Hsk?-{a#vJMe3Y+e8L9yJsK|SJjK_j-)pdTOUol4f&iL;|Y+~RDN$|v=LBJSDJDhW*usyT0MkX-cIF@g1_DJHouW(PW(x&_l2P(!6aI$=D*PQr~j_Lrp|GjEnSd!#i&I2t519uPbBRaoxfBS*?ih01K_y(e~T7bZe7vT!?2Vag(NFUc$mGm|~O5Qq1@^i46e;aAyZPRb_^8^j9>M@UE3gmhI3Si^=hoG)30<c)%8(OSP^4K1F#G4c^bFf>{cPF%(mX;F+N;(_dJYRDXpUrd9zAU+7r6piHdVH-b%blCFxa325ZoXzC}BZP7>raZA*AGn+$2drd85GI|{a^HQ=CH7z&wR{;TZ=Y%_k;0OX=H&5YM$2xGCugqLTOl5O8jLC^etvXnUp>{^H^gajriKvoJ+#%HN)wRjy2yhlkKJr4<e5{>;)#o07D(;TBeY738iDAzhLp7|GCXC5Jlc-N6p@~=R8w4isP&&%)i(k?esCZzw`DlxZROl1B=-HZD+_vIK;;`%G%5LQqjU6WBZyyVD4e$5EY~!nvGTch_RJZCdXK_9R~SRaj!f<>y*Wyf?5W<3%-^B#u1iKY&Y<w5AwE^p(}V1(ICMxu!akKmC~0fcHKUk+7Jq?oOH2CeJ$$<8cH1sc!a^GK@CPJR?=4U0lnW}dey(`#ZoC2&v(f(#UZVC7+%#i1IQN74gk5$h=YyiP_MN<FTD_<QzvuB!)Nf2sW8n{09rS4nXrBE+Yrx739)WzoxSnD>y;auG>`p`_od?9o?OBB8J<rWu32V@EFgz}stTAL^n5$H8U68xUzTP$W8#MH#d`KG%%7>YEhKCQ(7cE{L7h7oG5|*W_s|VjGu}Uv5S)Dx$KE69SOKE8pl=8yE(R~Yxbx<;ZR96qaTJvt<IUZLhY+aYd>bDDT2U@|(om%l#dV`m*peyBcL1Yu>UGbRd;!BG>?g76tC|A4e;ZkXbZ7}F(PNJCf7Hy9o0x6rd&K56>*|O3pxPZH53552VW4y3j^0<aCZZsBptV>4E61_qtk8o5Z_kzz=Jjf^7yCQWK!=v^XIs;#&2-$$sWgRQaY!&P3K4Yk-)z6>Rim$Rn3qJ!!Z3+6@(q1_>Aqx$~j;-kzB@hPf?kJQ5y2%=q@`Q^%AXu}p3RAtcHq}EBE2{2p;WC)jg`i4WnLWr|@1mmDJ>eZQ*9r7&s|xhS909Mel~kn`*(%x_s$%spMUP=}MQ?YZQ62!oL0`bH37(C3?(WrpYv}f*)z1i4{Gja)79hq!ZLKd<VDU)c>u!1B{pwMYy70nxCt=9ofz3u`)j^pk2%)bSB$VQym=%Ofl(JgS-4?@h4VP8FB<qyw!uR)I>P1uw",
 "0|14": "c-nQ93vM1e2!%I9EAup7OO*X@;~p^6B-2|d($9Rx=J2rd@$vC%{a(tsnP9OWb^D~I%k0RdTaSPON_gxGL;bRd&@*hAHk3>|`cEjbWwuN1%x1A%Wti{d4Kp)%;3HGHA~satvg9wQvU9e_-UFE@c(B9+7b3kBeZg<qHCfgh8q4+^7!nui$us3dz5@gM@Alx-e8F`T)`hkn7PfifREsW5H6BH>GzK2Am-fFQVsG*D)My>s)QPW@VPaf<5@-2S40j8v`pPuy=nHH|`qXVRzp07)wm!=9#4u&u)**9+&Oo6lH#0@}TP%zoi#2r1?n>Eg>lS<MaF(HehIgGUPoz951JCxEUE^H-f}&FMgVGpI@<%(vv08O<I?#OvIU9ac2E%l9HoB(Eav1F`zqCB|Xo>9N+etp(^?@M}>&;}Qq2eR^NzcsU*34}!9w;o*%)|F(dV<&89T?Psj<ojw!(ZQ&H=TPVzA<7CG+uKLH_H3aT>9h6mBT)INAw3x#hA<iPfi#UJ^LL?G8Vs8U08#AM839j$}PMde;{V|j&AzWM^pNp)GtN4L@u*+o-`4WXQWe~f?AE!*PM5a(eod~BuwSC(`<LkzK8hJ+|dI1p>U#VDQ>Y)X~s>^MOq9X?xGRHE=vg?*Tk}p8Q4JmaAMK#IbhWHrjEm*buBar&$O;`WI`fRuA+pi)=!Ep{8GOeK;mTOE70h~6$)<yZ{j+ve$S=l0I5}9%rrx81;!pMNT(viiiM&$7a>Zl><ZC0ep6Cy$AOEgi1=Y{D+qz=5PV~h%G(LiZn}OA?f`W@@<;s23jlGu23ED0pjwId>s^&OlVX)+%p@6#a+JWzwtn|Dt<UY!RoPMKmbuA{qT~f6;IGXnYOMjP{W{>)4I77Y#8;V6mK2>=l5gsV6pxNWPMIO);8iC)G5Bf|tFfs6Lpqa#mNHjzRHx~pTBs0(oV;^8R12l75OnroQGwemh5H6BS$aj*YL>(2=YJ4q#pn",
 "0|15": "c-m!F3vOgF2)j_a;uj!ise1owtbx2yXDU^C)FI%2L+1PYoBpvFhb;Oh`y92O1xz`E&Ih)Qg$GmN!E!TaV<GB|8Sm}dm@4x-rtpgW?DZ&!PwX2GPLhp<yT4NbMq3+WOO8*Bj>#TOPeYU%Dh;Ju4CZ7*g!#yYcponev5YS!)Y0T@jd)>Mev%s-p1s*M2`1Mk!^x@VK5?1ApSmWxkKAy^dTK9O=95-&u*Ntk?_M=qU-(jF4kCGCFm;n@4;?UQ%tZLyn$Y%f6ghMYg@*eLXwwRo11{?ga%Qgfka*lypiwGS0MOJuexk8c*IQa;W9zM|XOe=a9vLQiSgr!Zc416uc2(vwetbCWN&uzEQy`efO(GI*1G+<9!!XgJ3lge&)dGd@*>0%+tpd>*PmbVyYk2nV?1Jw2tFU^aDJ6t&kF?O{2K@wGAu(=2UeA5ItZEI3NYYJXSdDw0v`2+#FAw$5hdORtb_3<)z88^wvo=^#_gjs+sEz%)VP=s1>~_Dq4P6@M=ogwhAQ+KOD-c{Rs7BK>OR{IX;kvd|2#udS$Ef>lklTeej@v>GaJ_UOLTf)raZfl102OM?^J2x1&-iW1r-y!SJk;z_H~YvD!o0F24XMiqCd3c6ZPe|UIM1}Ga(6sGS*`kdRiSTgoP9wk$z~Md+S>&&98Mhti#-af@DbKG0a&<PP$gzS`~_QkIJ7<}Zp+AYV+uY|QK`{SVm6%z?25MnY9<XjDgL6Umrn#qj|X+A{xjJq?~~X?OVv2zeg(j#tAjz-makkCU4p<YeF*du@_XdYX?(zEG#71}K0On>)r@8NJ?RTfLVG?yWKQz;-G;fw`y<P%%a;$(Z=}Gh&_ftgA2ZGgCdQ=3YW3o)IVL2Gsik#fKp@;Vqqf`X#0Amn>KS+33Wlc>!jwWqm)L6E2(4PE2n8WG4F{(&aS`CtbO1T8)&Rcf^q8{nvbKqr818)o>#<#295KY}g)YliP4u$%!arrf34e90`tmhxl}GVogtluUp^gbfs;@5S2ESNRnK1e`{)!2dv4LJw&eBSThU;D}mfDUWl?{8avwh)+ZM$i&Tm>P@>Pjxuq&A|Q@ak|_(J?oz&8z1Yz8K+cYC-s~P<(Z1k;ix2n6|uwqq!5@ij`GfBth_=nFv!GIuB^<Yho+1)(KGdRY_#U$`Om*@?iXGsc6~<VfEvWilJ`ZR9<IVLTFee&RBS|`}QV|jK4O$P_Jx&u+R?p{e+9@kFT$OHZX)dR~93D@z6w(3Yf@QCVrjNLT5vrWlXFltsVuK4EROZqY~E{KQ*FJTD4Fq3fe1Lm1osLF)Ii>JD6AEHj80Q;-aNPvR1Pket!M~LIg!D",
 "0|16": "c-n1N3vMMj2)vMI#Mi)CqPhPywgA8EPP9^#rpuUbLBFrBFZyj7e&{z>-ta%C5q2>KCPth!n3lR)W4E|;u^V*<E7s!0RJ0P9GO6ZZl9eWni7?AzCaia`%f3E1%xm=c60bexD;Dh|Js(Cl><*^TkHu82+8zge;v*KCm?<s779(@l^Q%vd;-hF1(jbf6XVAoh8xy8`pJFEB88D1!HCZZdHmD?G>xYv{Ye255yGd(Q#en~2t&TM2x>Px@CgRzEMBMAO#Vyk&N>+QdFe#V0O{7%uOu|of;x~m~6D-h?#?VRIbhwPB;GI{j9$Qj$^YPzbQ<*|&^i0V%LMp!5jV4KwSDq;5!I<MUnr`=P1FX{5g+TtJcwHXrC{?n%%An$lg$S86bo1jEthv;LMX6JsUYgHULBy|r0$$gUIOx6#N{Ubpi7)A5%2pzCS2$k%OqAxXl#+kiRKs<4dri^{#?I&zn!FIw-f;?)Z!4f#ma%<vQ0aj;eJ~5nrx;~JO<cZ@uW!bh2`DtbSkw{zfSMnANRjinL2YmHV_c@J=EZ=&a(TMk0j)G2i$R~e-Vueo=B4OTn=vA9oGF7I<uHf-xegAEO~R_6*DDa-A32LZpa;1RNiL@G5%JnIf#5m)zr)fP82QSJfnMGS{C%p%vBkg{Dh=@0_po$ZRcBTjM6;y^yrB03VSHMKc?T^QL`!m4o2SIHiG9}7|G(gjD${JEMI*NE?s4s*Mq4A~Sfn4&VyS@W{M`pZ5$aDc2&?biSLY83O3F`HK;!z)upZhIgRS*#01I=b2L`_H-$Ds@d_436y0XuL1_$baS@b~g?vp82(QJ_(FZwQuVN;yHa>5*N_}`du+y8OdP^bFo=DW);AfR8YhwaSlp)A<-+|je(i8qK!hh;@9CWzXFP(BKs78wft)+kP4fglzhc!7l3ar|{)9tYz!tikL#F19ET9XhRWaeAiydGIlstpmEoY5wq?JB{J#yduI!L8rgSpp)SZ8_9TQ4i5KQi|7$tN%sOXi31;FfDl<u*hpa3F1+VyMXrNS>P$+DdFB&gNH7-_7|k=^Ck1r0!w0qkKHH#6yMb^=5IVwVK7H6=W_WASk0Ezj1)%1u0Npz%A58s<iszZNgP$J#YoUkxKpacBj^cE{M~?LwGC=U(#xGLph+soE@=gK@y4TUi0gtYLyzqIR!_#t`MyjYmY%|bKn;Yl^vhA{<CNL_UM4*vKeyed$EW^;0;Swl$`D7bS<cGfzwb9!t0>Z&4V9O*wg;qSXxswj&bhchU?aW6KgA#BzVvRya5DCR6B9u6@ny|Jn(5_F=!7R@5$NIp*tUf^ai7{Wx3!}K!kpT+CImWadkJu5~I)+ySH$nEPx5A%4{{ZrlI4b",
 "0|17": "c-n2032tK{5JWFTM!f@PiE{sIOjUy;`_D+0Xg_)_;D3LA%b!Sb*CBsgbE*CeGV@St=2q3rcSP-GCbAF9aLHy`)0(N|u1_RWMb-(m%)>%+o=}v!OwqzAF{9=uvp^Pq#p+}YONqF#Q*yRn8YX$Qg8mO%`{eT(I-d-!8uMvI`We?MWwAe5yKY@HuSGvmTYjX{WrloTbgbM*7e!s4gu2#T>p)AAx7kd*!k$n|O$iOVVz=^6-JNi{-xGl%si#U$df?*ebU#`<&U{wkJ<CL%qm8dE(>e3Z{W^BV0IiLd=!r$3h_?Pxb=m96;4pnL_Ui-UeBwf@bx#T-`i0_Q=LlliKF}u=edct`D*OMC0-0}%7e&t2(sEV(`j$&eWUG&X45Ip{>fEosXaCSljT>*VUKE<`XDy6sYR|qdrOwOuFPy%Da~Yo3Z>`uz>6$3;f-=kAUuXA%r}*(a*|wzVdVimUwqw3OMzV$5ZVwo^y&jL~u)X71=lQ(={hnhD#^3;RsK6>LgEL^M-kW0&roc5e8A>T}dC{@aA7MJEj`^?{eSf(6F`*z{k9GX8IgH_kX@}n30wx>$(-x8sPN$u*KQYLG?S3hA8-AKVKh}BB^*knCAT&}I#EPccRK%l@pFVLh`a=`!{pJK^cp_$xY*U8g*QSy>=LNz>JK!$Hz7BN6KPFwneFP`r3LjPon1KzNvmK~T6dbP^BXR_r^&0pFIhArGLy4w2xWN)Yfr1<XM~{tQXF!2*I+?QYF%fR3FsrWHBoQ5ce*OXkpjsj",
 "0|18": "c-mc732tjK2)vN{#g2WJs`tOfAHXkdB2@|*vkpu8{rye<lunQ?`bTVs_-7TCYLSJRMDE6nZSP&!G2S_toX`Nqp@%L;mdU`xIXuRnnnl?v<+0I|dM{g*-0Y1p$7UNn&(j!LxJmn?BLfM$=zCbwFt<sMNC(SJF;yr}Wo+yo@6|G!HUR`@lL(~K2@`xh5hBTTeU+_>T}APo*`S^CSi`w-gU7RSE|DUn&Dl%5<`BI=vDBEf8TKa%L}*F9bZwhJfA~@t8*^yV9>PpfNQ}=oXEe>@fS&j0=0xt3=V8&Or`pzddU~(NHt6`8gs)4Dtv02T>P=IP=`?Sk-rgH6De6PHoTEBT-S!L}>a*&D@DaO#qq40|`#yHnwn}&KxYJDq<nEd|attXyVG*RePyR6L$nHar(O}!}{%8la?QdA9>GsYJYw&pUeTxu&o9Z5t@Mrv44mbIvB9~{4BQ)e^WKKtPV+3bN(AY<FJDfI{JLJ-kcH(rGDfBYv8KXGUGN7onM{$AE$uhT|9#Dx0-ZyouK{r{FpV*AGnsE>hfA(+JTsFwM_g%JN@bHm3ZDtuda1<_+NS*VtVZB^muK}$%I?Gxh4#znS2IT`{KWsEXTMVe%j@s=-Pi=ul@=Vz$*d#H%?2Wd~B05;K2gNcpxc&4|X)yMzlCt?tUjic_pJ0NYxb`#pjT$0<h60Lp`b_JhAZ^zSy+ES6&KNfTwZAt}aHUe8tP;f3J;lYQbHT%OK}^e2Df2dN(9Y8n)w>3NYC^wp``$6!ROzGo*BE1iiTMcg>hetp=r`}hXL+TJ^NQD=M@$GFyzBtsO7((ay7Az(r3K-yh&qdDX_cq6Vp;KopA7V)7m(o<b~U@XjP5%_Gbbj(3qcfGE|UpdBfywj1!}R}K)sUETv(PKR0L<nw?ZeC-AUn#mD|0pfY`Zu*_Qg!@+h)!e5`VJS{MtFi-HnrRcx<xZAfkPrW<O^)hmXUi>+R3bOjH69smix6;0R_JV=Rvu#46TP|PbLJk*N{S-P~mA|<5o1VF4l$E614Mo*{JC0iBKJS;e{@uMTv=h7+(Zbm>2sICM=sFF+MBECgX03v!<>c?Q23|}!4dWz0Ab?5+JF%}x%)F{kXzhd+zE9m4jYQu4^{=XtITlj176zWwAAUw1}pjUYnN^$i$%~-*!f9C5GI^`Gt?xf(ML~n(jHG|?6W#Ou4RUNjl713G4S*~7<&{Yo=qM*I{2P@zd50zO#XZ7zkJ`uP@WQaUFa7B%qWI?6y^Yb6*Z6Ou",
 "0|19": "c-n1N32r1Y2>g(<;xgd3MEU<WwgC4elU->v?Jk?EINYC~pY(@V#rFE3KYY$6{aOX8cxr*7PJ9O3<b6<_?ZjZge5Ao-+XFI_MxRu2IXvL@&{nBZG7Sooj7}KjJ$59{-rgWb<bbNKnr-Na^61pOu8SRxQE7sRxZ_EN^#M(xwLpS&<ba!Dauo%3i0{EfaD^p{-E&5v8yIWqxtIiRDJ+B1uQ!|;Yxto(7|V&0)iOMofLr197Bf?7V{-Di-6W8O7bXb(@=fqcR|}Zkb9C6tE^Qu9NK#9Xh*I(<FJp2-@Xc?U&#7n&4B9tbkdZoI=D9Y6kO>|FHwtAy-;kP<hh7nzac7VGoEx(4^0q+@*^?;^rkInWLgyh71=%1$`sVp?Rm6l!58KCO0#agsq=RkTbV<2((jYW$M%*Y-pe9`rEDl8jy2_3Q{Z(U@d&=o(JWetK%G(~0xojNsbNeIsDex^54z|-T!=X&Klfe4q0>#C9T5hAN_35M|F^1^)le8_Pl7oydh?Z@Fg;1@7flBGP(MGp!zx^RSakInf*9xH_^^tbcs!05AzD4AbSr`=W>vvTSXJKZZw<2M$JAnf;;Z`nciK?@Hj2T8tNXeon#U?!V^fOI_9NmVgF|pn_RMeYvvwgR|?v37F@2QHNZ31OwPfE8rPiPi2?x9VwY!3J|`yW3hM5QDjP;k;31p0tvaHK)c=DNmL9M%EB!^IS{DE^CmbfmfMLH8|^?Yrk?gMr$cdFyeF>r>yzl=fim(h}qN7j?BeuTiDvLDO!T{jdeL$$on^V9h-;e_@zs(u2xE{Q-AOZvDI>t$~-t2qrr!>4J$O7;x(&j++Ap8pQZLPxOTO*r0|zl=LO=jv1jB<(IT6>hhPFSB9@cKtC;(<?2#dyn0@UE_7E<BeWjgdWpG!JD{fwW;Zr^umM6JOP?h?S634tj7p(eLerk50bS*aFJz^Q33)&vNr9M{I9d|eT0Mz3H163&N8sQtHH@dPzI`ELORw<ml`IIC8oYzj@)6#y?l;8Bvx3@EZWC8UOA`Tn-E{yKU}qvY3#GM-8MOWeS#6qEtio~`tsYDcB69U5jA5&^`r<+Fp<J{~;fnxwO%F>zjJG}j;(2K)#XW}B=*C6e<E@vqi!duF$lwa|MxklX5)R}lv*<spYXzTaX=8~e-o_HtYmTpQP}^-;_0~pV32)^fo^W@TTE6zOo;*uD%YN(K3zwi@vK;Xgg+<z#CDQGy0z|rzffBE@$LjkUq`?6zXN%pO+*X>wMN=HhZS{vo!X$pZ^g_L80fdb{fNz7ed!P=kp3?Y=@Lbt`=R#xjR}sc1zLR>!rqqFM9?X2a^%A=YZi|{gzJXT4LRZ*|MrqYXnJ8$lC=xKzYok0X2!6IQFT=eo4`U3MTRKkGZq|XXufO7zO&S",
 "0|1F": "c-n203vTQ%2t_x<RD6wD%c%R`MlZJ0m&vOX$>bQr1%KY}H-8BaOQ#oqvCN_4n*fcOr#+$Nkj+YYZZ^_I7gXV_4a+@tNOf1aLog4K6LEy{W|HYAOE_CIt75;)S<Ftnqx)~Bp|f(Yb<Y_OHenuS5{sdX5?PF)bTdd;dDT<cKAB1S$g`FqdohHGlY@h|pK8RX7DES8w`L6&|72Vo^RV*WX&%a4J6`7QADdhF$r~4&n(e34G<IJY9UYIpfK_HQDTul=Y@8|&vHRkNF+XxNn&p?@7W4Y(jG(KPPl)<b&vHJ!#@^M;lcvVJZ|Ggn>%J}6D)9pahiTOvNOe4MH253{pIQfwtkaFKDF>?Q(7)kIZ>9cAXU5f#@#`Bkc1?3$sOJ3a$XX=o`acaB*LwAN(S-Xm73e%Wa+7r^nwArn?H6MAx-8Z4FPEdph9gJD1^GIMG3CmH+kGH9F%HC$OxY(9NAlDvC2IF$+%R!g;|UA5Z#<T}R8%|?-LBe_1p3xV*kxnb#$-a;t-@%!O-+pWYpP^M+Eweoh`*+YNb5<{z(^g6sc7BXBH?YRW5i#Z2;$r9S$rL*M>!^P!>5~;G-;2R>nR%40`Rm5X1ZK4LQmJT(<YL%7$c_(4U%3f2%>uy@@a{up#E=;+0N8q5j>ZAUdaU_>LjgG19xRBf1nY_)nOtC@0KldG_{rhgo))~Nx0K?`40TGX=IaP^>~set@G+Iu{CXmwu7&10>^D)Hkj6%<U+Uu-X%FIck)G<dZJS_3i7qjMLp5V8bRj@HahV#TVd|REz7pZo}KOR{rv-Q)qJP",
 "0|20": "c-mc83vOLI2;7ig1?Feg5_SLE=m2(dUsP2G&&8PU*!lYUqCeZ+%-4VPN4DpQzYCy<2Mx#}I|odovkTnkh*^WGn@k#1BKHBY$E`q)I5svlg@OyDbk?!iN<^@Gu9B<D0_J|`V#iK8Fc$o~C-||}<K(@sE9OcY*yg|qgGnB>!c_Fx<8wj_^N^zxTObW}#?DN>*fytFm4h^&AZE+zWU);Qa3R=RPu=%mJ2l$gL3(B{9oXq};f#zgWZ01vhbsaZOft)5LfmoHL{fjHiX=3nK@ZP+h91(^M5+!=vdB$Fle4NdU_|UG9H&ggl&XG<sd45UW<xO=^t1WKXNPtdQ;0$b+;oBl+z7&M#=5^sNV<vTOzEOHncj|bLHP<3lUIOr+f!r-%3C}Ot)j4Q$b;=uDTE(<(}4U&bPhjSODNCun;p^HN2o=1Pcy$>K%ZdIn7brjUru<(#wTw_3tC%vQpl8Y1F0N0hy&*ov|jpY%(mVF2(oH9c{M%q*<TIj@$r1Knap<Q;}bN;4vIMkGj>~1l44xXIQj~hWD}#hox2^->8hd;G~$B9Q|gbrG41REB5nNIn_2Z#6&NF@x8)66*8j4`f}!luMQ7YGWyQ2q1vkZhdJb;L9*yd;J66bQcZAW7NhE&OGoy=nu9zz-i#>%!<8*1doEZEZ(6~)jSSKct;E{-{N@nUhXqxzMwEgbQICKD!ZuvgvoL5?#>1dZ6o?JBY8u+2gPmt1X#gUM69mTju_!N?oZ=@19c&6Jjx;qL*DW(k>dGZ^T(7_Boy5+08P5Gj5L0_^C4;7&52>XJdAul>5WPN|9Rg`%((H#BGDhi&%SYa<)L1>uOeL?;-J1rkA((a+_x*rTpbwPGUt%_4&$DZ>&66@opsyHQ>bXfYRy!7p`z6vn%asyKF-5zZhOyLDBaaQvVM&_1J!*H)P@u=^6dI!wSJW9{xyGr=OB6$4tW=AsoRawBJLuLNbE+>=vY<9YeVtLM7Sax1C@XUA|Kl^twzKNon#e=1DiFtdu#LYY4{_cbJ_g5jnsOB@&pyxMSxLO(nyUL9a#2b4$19$!lhB3iC2!vGXPj3=UYpLhWn)m@d-<xahqt07h^h3p9<(D`kJ+I|=obLkR3hAN2oh9)qWHH1IO5FVFksGDE_m{lNUA{PTue3?W{dKtkxA8?4O~sd6^2Lf9BK3!G0DfV9wyvfm(2mjC6&A9DAB-RZLJj+h-}S|+P+sWMuGGe!S`~_4VXwAv;=4LWAYlv-mk)SuAXQx>ydKn7cLlz<8e7CbLAM77ics%upyyI35nm8^iyPZ(RiZ7dM%0B>iwLM<JL3*KYl>jl%@OgcF<aeR_`=T->(mi>fjPBQ@kR7ye__IUUS%&-O)3ZAdoURn3X`iJNfP+3DyA)8U2CcDst)mmUrWGy0%-jh>#XinfiYWU;;dZF0yuK7w$62YOSG_PKNf<loP!_>Z6|QF<QRjEQp?3O622gW5#jY7QR=(;CaAFX6%qa_<M`C%P33TkP2sAH?KBMGRGMUfGFrqtL2#Je(&rW10c@BPdWGY79Fm2(1=x;eNvmlB#JURT1s>#qEzLeH*j=E%F?Rh}XfueYUuCr$fM?4nFWrUb3OLXs0s)4vT!P;P-f2mz2?rxts}hqJ-eCRQ1n1+2tat!n#GB^vP{9xVzyegRJr`|62FKvt6XhZJ7*7`bZ*}a%jtT?h1X}I~V*L)aC^#zO^0Ce=T^}7hn4#Vjj6Y>?5qgWrs;+*5;a!7^qaQ@|D|E&a#2%}OD$a`PmMTHEfOX-y4zf_<LFlzABj{+9s1j0kVSQXhg>3cv2M>a%jF(CabQfg;hB|==5rMW9Sc~tnSrs~_ZM6&C3uLX5$IXkVIFdTqvPxXPh`at;?)?4x4}?_?v;",
 "0|2F": "c-n1N3yxeV47?Co*~Z_qM7jSpwrpT_da_bW@Cq>H@`wKY`#1f=npS)LqJM}>P5&%_TV)gf1fx=FKq1;bpi=ocEnIZ5?H+PK6V2}+FjdKmQQ)G%sMPN*;lhpWqVVr@8cVG`*ya8I7_Ox_M>D|n15z>O1L45M%ox4_({jF8ijWNE684F0cHec+ikS|!rQRJ9a`v&x4=S4}^=Qf-zU2qDCGS3FIS|2M9;mLM5Xa(d+c<HsB&}%5DbVa<VksXAP;M@3h_mbiL(oL{GPy?^v(nEy8Y~j!?__>88zjjQi_L`XFAzdcYDrec3tS2Ly(r4RNAnw_Uo8&&j}M!TA|s72ni>ZsuS<VpndG87-2I?i{4Z2&huE`_9iBmhJl<_gM*z#(58UZi*9E&)l_cKzFK`z}o~uM{YNpZfifj}S_UG<4q}J?Z-zUw7c+ehY7{Pz&3CEOORXz){aqysyY`YxV+95`aRIQ6bXzxrW<i(d>WzMHaQ8)gdFsC9@=-y8z;;XG7A>Tgrn5t(N=zBqw2A^V!corFavcV14_H(IIc6~+)X}ZZz2{PwXPityWkREj1QBL*s84zXY(O6f=4V_xJHi!;Z&l^R&$8A>HY%iXO{P8irk^~v4spI2D5nV8Cb5n<sC69UtpJv3e_Y1KK<<zWV_1Q$<wb==oUnHIyP!dh$$`)BXrEF+EPfHL!AO||z1zFvGhJrf;jj{O?ovnsBL4oI^$S#@8K>JI633ofcpE{n*bd=hl$ZUV!7+IW`BPim<tm4!>F0Z&Ykp-SF;pr<FmajR%x0eaXtvdZh`u%uuQ$J-Gp!zc5wCy1%`jm%Ny-lMs>x%&C>trbYubPGA-`Wn~-{{DAGd5wqX>DH9Au*z|W-5VkjSWDk*m((1Bv=@=0nw6<h1lxi>BhHejqJ6U&J4<9oqH9}CBA0btN68@9{EmjH}<rgv2vXeYrV95H38<uSZRlm;S6(jr?{la?4|2LzUB==MzEY!&|gD-+3N4cvD!DaSs0IDPjfkgMBPj4`atd3+>g3RTj_V|Yu;m&1H{e_Q*MlFvK_4)Uo%x(sO)TG7?D~t^<0Ku+wJ3UKhH6IX){icxl@E#abYvW2zzIWk<Jud0<CZ|*dg4$Q@HGF63}_|!YBeLmd`O-z0h7Xl*=EpI#ZOJ;@8YH7n(`*-k@dJ-qg`94d?{Uv2p1*R4Z)F{~>I|_OpR|@4Vm}ndoa?qmArB+RZWKrLF14y;@6$1Hy}w?FBjl`b@Oc(IdVZMQn9VQ5$aUuQrCvR@iG}2mq~l{6P!ktnC`L-TAB3qn>FWhmpArj^V<w0M+?K2=PM{ryJu1?600eC1^Fx0#R)x+ac68{I|R@&gSsv&%ayNQON",
 "0|3F": "c-n1N3vMMT47?Co`HStdjOPB=*s_7QNwiU<rmHb7|BCnL&ma1S-85r;(LcnSP5v%`YDu+!gXvrBf+0Sj!Cw4;>2*O9+viN-()bPnv+$~Gt-=SxDRJGX@g7XT>^q;vIO#aK#Qz@?cTGOFB~kekGo_+~89p9tQz5*@q~u~5Rdb$|=l+Q)*NfM|xdz&suBoK+*=C{nlL|2Qa~y}7#4ik~e)~*M_L+%92Xpb0K1$J@*RMWogML#^$I%x{jbCX2R!v#(xAPl>stG4ceK&2;H*<XV(O~Y<?_9oybmaljJjA~-4@$qr=%@=iot<!F`J<ZO34ML?|JA80kiTfyqr|X!dqG)GNXWh0Ma?7fI4i#gXdx&auy#$Y8`T{yCxQySsBA(<4k}^92W6wMnGYowz0PQ>ooG?!yqNA2EQ26ju4s3uGfB0LpEVlw3}VmO<w}K~vO8a&0~ic>jwR6JhkEC($AlsuDGX)%>Y+888EX)}qFaJQ=w+Kb0o`JxEb?}uGI^&qUrcE-y-3(k`_VVs?Hrwh<Xq6hwL6)&qb;5}$DKa7d^9n2!(Cx~Ga|0gp7k^JDs%@>$e*=_`v{I=a_UltR#*#(?EQgsj}tLh`LsyYOfU3n>+7+NIh$w_$JFZ^w3AIV^+|>%8gIa|lm|wX&&V+tJ@Xx?_RJx&rWZ6)ts_M{A4nSLnx-B+6EfL|JmztQw$ldhK06(fU7zms30xr5_ee&_*&uuAn+|T_m?)97S4d1zjVLn-CjGTm?9mX4B7ZwGW#kcMj@R%AZrk*mq2!k)#=(!KqwnGc*&TUA-Cqx)sAfE%BK2=FEBQ2`qXa*|xsA$RM9N6gy`w^&D~vhSz4)NtZ?r>^i;F^PUr>~BFSIJHPx{bygW}ky0=V9|&T#W<F^2ruRVSqXW`)rZ#~#vTB~M&1EJrbdBwvRU>yg6$8do*=Y=oq~0B%E#;E;X#vHCKaO5l>Y<wr;GQR3D%=I;|SdVogBzd-*;E~%x2wbD{v)6;mWoF#5B?3qCUgy|lskc}ta8pXgbX^t3P;C&RWTJtla7SmZl0`Q&tE5sOYv+S?<?{oUecM0Fv)3jsdI!}D-PiwCx069cEj1;miOym@_mvGW#blG~)Ufj0G6XamNg8mxv%U8cQj<4;hkHz6J>}i}cNYr&&HwNm+#y<+JzUFt2Vjt4dwz~0LQ&2#-^QVm1h!69-1oPEqz1+G`*xhu|&3mt@BLt~G3|&C6=0@!&pJmEQT{AYgOq15!Z3(s;Z@t75Z&L_3u2pu;?4an8-q42yElAjCN^ivWJZAWHc9sYX;SC)gIzyd?&MXt=Yqw)O{VpNixRImJ#cdP3qP=10ai`nekh!Lxu@P_HsMEq&j>-gz6vwPjkTpLiF?6P@x;%w;W4twrvfHW&9#PO5{Qv}w8ePW|GjNv3S>dhEg$rBJDT#ir5g0)3Yc4l<YZv1Uj`=ula~#qnacg!I%?!N3-g^VI8ox0{mtuE7bI${U!?=#&ZI*Gobrg6)KhF}8gIsSY>k>}RpksJD>7&l%{8Y<H-(32g^}Fo8h*JP$zcV=b#Rias2>ksQ_NJgO",
 "0|4F": "c-nQ93yxzc3`I9YwQT%fOR4t1jkz|wOj6SmMS^z#{|(>Y-}Hx_Q*wRLAL8`wKMPRIO#L@3q0j?sQx4R<Gi=~yiaJoMI1W_Z{0_m?nEjq6_Z-F%deu<6H<K#TcYB7(m3IyQJKMIi;^-h4@taACT_$XYc?#TXMyi*UskY5qgGoM_aHwB-Zc#N%dEc{Q<!9gCW}mhQA`tu7oRks2m^wZCN>8L2>OzjZh!a1`O3tg-E-SdP+vb#Qe3|8r&lpg-j=Nlu_J)wQjl8hDA8ly)p`lThKKqU-UmtN{&r?PpOilcrrW<JXjjFg>%JV&&@AiDX;{Vm_sLp+<C;9AU*!w^UqB<~8V24UM95~c7_)rd`l>euwb8>l6uj2yDvU+Gl@^#Gfp~*q^5rd|Xb$aQ8GVQ7>!N?xE<=WsI>3Gqq_>W~T`tAkgmM1uG6t3|T9pvQF-fD-UuTK9F@?<ACxDDKYK@>z;yw2}DS4RbmdFhg@LyP^P$)*>E?cXl^g?5w?=YOH^Zo7@q^nnb28afK$74IZ@@3F}j;p;cdyv?IeOgF{TJjquHoZK|~c5JyRQDv9oq@ernR<%-_ZXq*&geqECj_(m7^}DvI65aS1s<=QV`a~Ab-ra%tO>v!_TZ{!4M?4-R?yrW9j(bW4w@$SCT)4fSs`A=77bAYthNFMucIlm|<S(Nna}uJ7lzv#+CZPlD2lRXALXLzm7h1w=w^)p_&lIu69_a)CiL6Q5c8vIHip;HfgtlQ^Es9pHxoB%Ko!M55`06Qy=$ZB^{w=3RzEkMNo;EvHt}|k-mzJ+KfO+9Q<BluKVu-Ulg_1T#maYf+;y#P_jrUoF`D=_{w)(p{R$Ehxh42{bX_PaJsH?QD57eHGe)KMCWy&lNLSNEnkx|#>O@VsB?q0)JPh;WhOnu>Nrr78(X*|f~b%o(LwvRSl5Iqfn`ofdrUCDUlQ7zNu=q@~-Q!*$uELf)z$ZE|aj;7XH*4l7E;9j3D?olp9<Y>*6gL1)3r>(fpV4>xjFZ98@d|1VvdEA^^g|`Idg+85HRwM!nJB&Trozm((EvymbO$FBKh3kBO^;Acjw6=~1%xO1)V8(<bIyA=yIFC5YThf7&<FR*??i2-dDWcQ%j`JA#Ok?CuB)v0*X#f2D`~w%Q4)*",
 "0|5F": "c-n1N32tK{480Joj5qAFRK5Q-=Gnk+5{(oI{|DZ;{QUgT_f+$=@kQS>h1GrsK#^3^PjGn(A22u?RPrUVK?pja$XZ8clD=Yqj5OC_R^!HWO}koju{LHLZ{`%Hi@334_x~}r;I(a$&`JJ|DKpQF!6)CCF~hsU@NnzZl|ow{Ysfn$%%Mk~rrRoPrqPi%Guk(q%f;Vq0Y<jvP1hy%fpO-2C!8BY&}B9j({}u5i7z{Pj}BU^J&SOe2T6~Qs8A4R6vj5)Uom8jry&-v%mte8%s(9kh0^n`P5CNYm|{yTF*80vL^5Twi@P4sh4QGeSg+}PHK;@_NSf_VrsxJM#%!OUQqG-H6z)7AWzPL_amVbdz0}nhVm#k5;qvTZ7S|o{WmlraqMK>=4}+exmg$OE>L(cH6eroaF`ZNBBpdZ{K(LdvMRO)!P*j>50(CwhwMa%;tcRVClVO(ryhPa-xKNq$C?eYtwp`aFG3|$9$yX$bPPuz9;!$oM-rx+1%k7Z9#{{j23j%Gd#GIs|qH^uggEpOq9|J(W>w}n+p3otQSE`;IiCbh3ix&(Nq#K^t*G&=UT2uic39<7M0(DQ7KjrO*G&khP%{sZxZBd}i4m#0fZPBDqy@gmA+i1?Ew?x7*ySlv9*Hs1sF(w*yH#=|9KdHMFP%Lreim~thVnu##tU}QOyKNTc>W!djw7pC^{V&=WPHh=nd~z@+^3ka09<E={<lArUmVje$?{3CCq@zsLPzJ}f&?^8%W;`AzpCrQIMl<a8E{ZiW_vl!+P1$pArMI3m<ZtUr_sfrYG`9=LBeH%_J;qKH_#G%9F)DY(1?eMz$fC;#=S@0cdUPeALvFhuR?E8J*OXgvXwVf|Aga~$7FPo`1df+T#oQp)Vmw(DJ@OE}rvbv-9JGf#Ih`0+y;Gf@L?b!7{@oDf3kL7H#=^sR1^UA=IEN5up@9hWO2>&c*d#BUqr(IU?c06NjuT&nA{3)z3(tU;C>l9>edd_7DdYk7vu-hK@YQ79;#YF&oQH&Nys25TMvQ&puC9iUG5{W<=(}IgR1@OtkWf;_$k1^iAKjW0LU`Z8{L#h_8}(f{Zc9^%h49tZQ!Ae^B9GEMK2Ukq`mqMr8eNH&!{K`+HfXFldT`dshYXzfDiV;4Ud6?Zi!!Jn9X+nGN$aA7nGJMOw;TRqpdx!xVT;s7Nhl~sR}@ZUev@!dw>f~YMSI=gOh2TLT$@Dk;(7lk1BB6GWh6ELF1nwL2ELj^r{b$gJjD3Y@~uugWZ)d#2G}<B)ufO5Dl*_aji}(Fm9WXZv|(c;er*}T2=tJSH>C~5j|C7NKCq)0N*j2<*>CX>Y`qupe+mtxg<?cwzDfCpH7T&HQs}5H89jmAM}2kPbl|T}uLqo%DNTAoqyM}BiZ#5w08eZZa+S7<(zcF@C?k7tKowMUCqr1VwKhD+O_rO`-Qh#XZS=r{-H_MA6J-=9W|-lt>T4$!CFeyVj0k3@yPTJkEUj!J4!^(u00nK4Lj",
 "0|6F": "c-n1N3yvK*2)vLd;%6{tiE{sIYytMmOthMjny$ut3;cfn{!PEw&Q4ul^ow|hoIeYonkezVVC0b;(3QDCqx5_F;BPQ>4{1<%i+%@z*&)6d1spYI9(=uo3pXZE{2oqY!r9o3`~NZ7J95w26GZ=DCY$+U!ZO(2jO+?i_#5nqkTmx5U4_)`o`Vr9jDzH!6A5WO-YCG&IFxP2gzModKOsfZSL@h#<;w7kHIJzrh40Yobzkg|WmL4sar$DikNnJ@j&kn8MEuBi3@sCm;QjsZ*PNywUcTDRX8#_}*N;@Hw)<ZUHRgNx#mJUIK5m>Y4gS*d6HxI9s=GqxJRT3kXRZ#2frNR%RB0NCC#Md`d?Fi6*5nIr(;Zz(Qau+;9P9eRN;9M)0ZTa>bl%sIvS1qexD#KSil)%%R_yaY<CN2&?v%LTR@r3}ef-2}VKFmsEW$20<m*wx;CxiYPS=Ui&1ck%k4^E&{i<qyN*YFVb#;55?x%vjcAY69ZlC65roRH5*r(BN6<{^JjK~~DRFFGKhf!!*zFsL>&;-B$+N%s<$4Fbih)~|hSm4d83ScSU#)zixUL&b!+yzs-dqC%KTut=SPlMn`ej1Z|&(=^fe}&oP#Q?(a$tx^4tqn5AV}J>z*#w%YuQO~sstE0|(n!s#+YGM0kU;uq`uh3nePhS=G@`>#5sR}AgB$$1Dkka8^B{i(6|!wT^zNwltz7WY*>5#H7X&MMQHdnl`+BEmykiVr>sW3`Xub05G88(Unnrm;7T6%uO_cC;9)zLpJX`3wx(v$7pxE$_)OR8~5jk(nG0$^<h@KC1Fp_v})KMIMMTyI4(AZ!3<kZIO&xytRs;{1HmeW*TOTmQUKQpeGXCaZ=Ffz>d$HG27H=v@1uYnHUU-l+{P|0DB6WOCF7EF^5-p~FqQw1K1S8R71MhVfUf~fJ#KbnHw3G_Fz#HFPKS!pS+W)PmZS6W08(9tph2;O_~h~tU3LJ`oC3L4!3UZ!Z}>MJi7(@0`?;;lp&u@UPl{>x51`HJujo$64mv*w9!^=bL40GJo!OQnl7i|yU5FA+{E7+tm=<g4e8VMOLD!e1Ty+N<6R$Jg>yW??)!dTQs4Ao4oRn*&v5?H|(vVxKZ|e1Qs9XU*|kO&!df`G~el^a{-389F6mBUrr^im$Lx4L77<tB2Q7Q2bXcAUoE*R}33*A;}UQVnU}B2w#_%uAy3Ic?Aj98L$3XvZ;<)p?ID>B2utiO)6wj3GE3T3HAEHeyq0=aS6d&UkeTwy86;Ah?mQRjx2hb5CFpHMT@<85T{&GR<8l9SnT6LQD#|viD7&(t9_T_sX1a0o_H%45NSj#CEV$~wj=PwTZzbq*0xaq+Oq)#=w_pP;dU4?@Wfjwz>=@t%xVi4Q19b_g}r(`0#b0W6p#%Pc`o3smr7ZR$)Xa1LX3qv)}({|7!hgWXOG6DSxJ{z^}sQn4pp1m7#hqdP`N<ukY?8bB}a8=s)MQ+5Btz8@a)f@{{RYlfyD",
 "0|P": "c-m!>Te2h}2t+r;OhBRtYw76yZ{w0`-<ayDpTZ-L1bn?-fAp_SD;?67+f1{!96A$8id>l=xXOIPwh$kh6R~N3k>6BjSyt0F5xTyic_7w?9>WiW&VVo?>-qt;tb_r`7}qTvvl(1l(ao2$lB{66A7)k<{oK5xuSCz7^$izhTo^hIgtF#_V>mAS==pbU;A94irw{*x!<W(%(-HF*Y6T%W>4W`RkMJ}0RDV=D8?rSYqW;_F?=lp+9*|iB`dH9|ncDC@&tYq?x7k?B*``(R@yyu5M>!d4PXG9MFrT(qy?&}o_ilTrW#12D3vBr6mu5r2(ZB={y0#&p0ToiB5+2B;Lnzv19HZkevJ^T}RwML1JF(UOQ^P{~bjl4@Hjcj^4KKDsmz%O*y_-yNrEA}t*sh+kgh^2n!XbCMPG0A(EwYq4hPCD;Tdj6Brj2&KX<L_`S}fZN^fcddI~@$+##@EmrdkMYC#OHW-|rvm+157",
 "0|↑  出 口": "c-nPWS(e-&47?D@(*j7GWnS)ojZ_KjcK6JD84A#@0)Ksd$=_vTY5OC8z55#RuRSq~2sdE*w`=zK8+M-smNLGB5hlGr?S1(HhkJpRuDK2fc<b&NBcC8JSvmANExCwwPdoO+bm*pyx?~<KbJf`uV;v<!dv0vV7#lMmTJo01+Gcw$7_qTFcW6eJG2bB*^L(C^zqxG2cxnJPN6)7rgi@@wg-pG$WohM@EwKxm+qf$LH};HFf#UHNQ-Yy$r$l}A>o~&Je@uL-R-ca?{{T^k%`TrM^TGs@N5@%#EsH_Gx=tj?eghFmSapMLrFxq6b%7I}5lqv_3+!&R+eILDgWHgAAo5)CjvW2MEOsT0x%36vtZX@IN<TmeRNZSQ%8B5}uyuj1M&;6n*uB%2)lL`F<GRT-@d8!UjzgJqjtx$m2Mok`Z7@SWLi`P@R?RUlH9Eq71yxZEw?zu4i3)b=72~y5RJqA?Y`@UxyN9LQ^kcqF*pT1Q5h;EotUIP-9=?!_mkk3^S=+MdlAoxB#eD4@ItpDqG;VEU<e?mkTf!Pvpm%ib0ezvuHi~pyhM~%L7@V28>JNsSZ&X5ed%Djd@jDnOjLiYiq}zix(7o*U5m8l1Oy}C|>0`#aK=@LitgE|U;2o+0PXaRL>39@hY;F)hx9(x7Z>g#<_{?u$Uuq|P)BEKl?A(eb==Z~ORa=J<U*J`MJhM{sN9?Vl(M#h4F?gNN1|g53XU4OWfNhq0v|M3wdeg(t*=hYWF|raDM&BOY{=m$^sq4aq6i<!p{W|Mlv?3bRv>%M=c@h$b9sKc$q3L>2oT?nXu;FkaDExwOf3{t|!``u*T%Q5`0kd`ISC&wzgCb`?2$->GwU0a(j4V(BH8_g$+Gkl;;uC@@*++A8H!;UEpj7mp`OaUrA%AecOo1eT+Sx4!>^hWMK=!y&4`^<|<C<#yfQ~D$a%n2Na|p(QFoL+oHm3oclKUM1K3dn#YT*j?>idqk!9NctfuacU+W7^27r;AgNBp6RPnY2zMj3SZhxH)e{Wy90$#Hx}gxyd#$1`>$z?HQV500}FD(iYgdg9s$D$TLWvCn#E(0B04&f7&<6}s8i=gzLO)A5vf9)!1YpkKBcs@du#H=9PQ76t?!*BbW5mS>GLZFPZyb%F8-8U~X(+$f1<!>^v9mT(?M%uHUwqZN%K4_K&+0y#xB8;76-4D0^yZ8Y|xHE;BHG|0nuwy3XVv&J*gFv@)xAV=BOmIn>8M^HlHWf0uarpIF4(s;BU4&2qZxd;R;rZrO<DtDFv*2Zd+l0f<0TQ75a>)JXuaMjwR@qILe-5I716nki%E74-99?fNM;Og4PC;@V54z5qkYKYY#tvFyr;{t6!*K<}wtZFL`2M2S3atXoYiXnoEg)$Nl0$ZlT9Oxd~UK&^S3LPrT90nXCv5Gfhu^*n>SSY?A<ju=BID`dyL8v#Uo4CWdKy8GerQ!?5MoUyDE~W~JsXvB=oLVa?#+Nhd##RtTU1d2N{t2=&lMR<ay+iN~*~1`&8Hdt9pw-2Z__n&f2%&!R2<t6NLNv;oNA5Vo!DA^$0*+PP;p=CJq72M91k_ty!ua>#0*$2n*bdPf$BZb3c^raoYY*2fk7+L<X{$mq8W(5-A;f|9;&sA>iVh&eirSVpF4(Rwyg|zJ6o#*=4kg!5P#IC=OLlyj5toyiosar6tC8Nb&JmHC5l0KxEvcZ*y<XarHDB5hLl{u>tn4~rGuEG_P%V(^zCFroMrt4-oEAPicNbS1vyV#(N8Ej89K}832=*4MDO;L^S1hWeGZN9JDx*A}^?T;`TIc9mt1~=%YapZ9_K&*anw2i<+%n^MRJJH3jB8EjUc(#d-@pGIes-7",
 "0|习": "c-mc*S#D%82t_yKZZR6OmMHt*Mqh@CqW-DpI>vx6;IFSQ`YSH>^k8xG-S>Tp*?a0>>~vF?T?+%Fmz1$gHKLe`JRhc_cK(2+8}C_uZd#C2G>4I1lVb3E-#|{j&l_Ihkb$901A};7vKiShQRiWF)pHG<2hx>D9+xIQi4%F`xa{i>WQh$Ps`-K8_cct_X9ESYw577^ib0{mx1k8VO^L(&4fH2_ArF~ATB5I(>~ol3&`RXQZ!Y-)i4F{QX)Q(MzJ)kLeVlPT?!ZjFQq{q=w>nC}oK@M>PZ*_lz3fDlb2^|D_wI_Q*vmAm?2tA4rudw~o9SiSv<-oqp)^0YLt_l1a##67Z+rhSXJkFh;{%`N8)zai@OL(&;ctjqC-LXFs=tPD?@t_7o32;>Kt{Uv_b9Z=&bJ^3wihByYPn>#OM4vBT9&qGxheIZ-<?L&CF-8#jtl~?jigJD8+J1n=2eoOL1g6{_o0_N?bdF`qw?wqluUOU{7%q7O16g`Q`i$%jV}C=jAf4V)ui~*ET{7%Amv9ijMa=R$Cb?<bwyfDDdlsgU*k=LzS>I}qboa@<IV6L9E{-fF6G-xJs9@X(nV1H2K{nA2=65%`b+g_IY1flR%yjWhiM!w7pRW%(W-(|A1ed2wA*@sA<Rpz@^r`6{1_iA#p;WHWos8-{KFFJGoOBhSnxgl%vc_WZ3Q-K5A942UcGi!yRflM2R5Z?IYr=F=HWP84ww#}5w1c2fma4`-r=&t@V>Fb&O0434xWx4G`UCONKui4XQBe)_jIvv-Cf`dR_+eWdTbBRqBhWrwekahv~J(5(BI=9+2)aA_rxp&TYO4UKR8js;6D=a$;WyDqdZEhrJtU@($sc|%hSsGN>=Y0p_p%u5k6C7TpO2%?BC!2090pn=K",
 "0|二 层": "c-n1O334Pk2>g&d0SF277Ki`;jZF@<tJ^yfo}#jKBq%}D_xCsb^X=1Y&_6k@Vn3rW-3QnND6_G{JOk6cND4FZ&4F#6%7v-Bd0^{IJB0}!Da_~GiJ8x%1ySvQg-P~1M02vePZSekecwQI{UIW1qKPe9uW?R0iRff`VN-Lx>E{o$o#!VujqL+NoLnz<Bq_6>eb+l&RLFR)7iN-ihvN+)?g252d4*W!fluR${*j1S?;-1)86ccks|hmm(ge@myBP8z+JVWMd)I7U9w+$~6s5?pDI?ASiO$_1WRN=}3NkyWB+e_rrN-^va)VrAmsqihd$^y(jmYkKB2eL=+1ghJPIlfg7oo+4Nke)dfrPen_+Rn^eOc?uR6Vgn=6vP6SIiX_@^i74Jv4OejUB>!1#_WEhwn@_%GLf4drVE$WvJ-Lq@tp()+ZOrZV*Q(87ej>FET2zV#E~xwilZNK3>Pkv>G%f&3$AqZ3R#D#f2SRdh_d;T~Kb)=@M-a(P@y8#0C296F?fZ=s=d%zMJFF3f%i<?O~|0)#NXK&YnFI8Y@cB&?GM@&c&siZLU;uI`E<+Or)nMISKb+^Wj<3ao8;ir00~9Edt-*V$`4nAC>CZtROucLIUDsI>enYhRRnFW(d90&BV6Wq4Ay_xQNzDLdf@470T7FLt{Hit$IaZau>4BexwjYSy|*Rwe{Ypg?-{evz4_;cb_g4UDI_svY<e-Q+yOrxhmScE53{M5P!&R8O^O9YIQ~U&nJlL#~1XDhC^jtreIO=JiOMP1=`i{1B9IA9>sL2T!HTWwNalBDb93%Qc^{YDZ#<@Dql|!v1yNfr=!N>G(R?)mA&tj9^fzeInNUNa1$HtQrsgT4@%E?qH1OlBdDV9P}Iz&iK%KwlTg<SldEg9xNHiOzC)1NY9A2l^Q<l8<|9N$dHrGwveo>QX}?o>VMw)GPnD3PiLJPH-}gX(`kuK=FdF6Ro$wPobvI(7cU5v^z^=uhdwGx3i^x}iMebD(17nnVsk#dn3p89BQX@C2e1j9sO^vjQRpdSLQ9m(UG^++8o2^0Qj@Ob45-1R7z0N12Ul0w!nRmKM`WW)aJ1#de;{wrm=m#U8OYD>S6SQTkMj|ffhJ!X2xQ?BVxOr<kt4<tOwhGJaQpW|+Anwo$B7(ba7eb4mFNc;jxU9WIYbBLiZ|IV)lR|VZC*QML5bTv@|La*9o~(XRgmACd0=VV71kz-?t{&}f$Kl|mwY2JhEc5-xg9j++RO*^|F7S%WbE{Vbn-$P+hz{z`%8g<cZ(%A8A3=Mb0Xy$Ac0BPGrVYH6sRO-L{yqm@!ioibWUGp6I^NQpBi_=K5pQYoz}t+aCJ$^URNHc!*ee+9Vs*+ov1wY^6)$lb2rWx7!FWy!hq!2Dc?)xnOkikGK|cndRwHq8K>Uiap*AQ2nR8-$v=j%y$gQAqG*+Ay3iTYu$UAH8VVE2#hWMh3NF4#f!RCSF$e55kagV_or>KG}fP4WdP|J0&2$s@V{m5`cICupqP>TUU%0{+w@$@z$R<R>05t{t0o9F_pO<RF#n(!K2lfDn*VN%mD#==|l!A2w7YSadFZuqMxfCTu2y>d)0f)!#Ns+q{XEH3ffZ5p0q*Ag**oC*zu1`ScXq=EMc9~x(Tl4Wsq_zHsQpahyG8gQUF0Jr#-u`}wJgPF0K!)t^l(76WsxNP9!X=OrsBZWU^K4Y0VcKU#)mI)^}0uckk*;6Jwvqn#brd`1Q;ZN3Ev^Kb7XA+p$a%hmn69mcx5ib*;S}{B#1&BuVdxOisqYTKS3@8f`FPTAqD-S(&nDx%$m`8SLAs+ZSZ{U%;l(a+2TBi^Rc`6Hq26FNyB;IBxWTa;^-Knum%p?OZgM22GK}nqe2)>q>LRY(l8&540UF~2j%NZiZDse?~ezu{Ff`tIoN#&>*oh1QuInurJ9&ZxKpKmBEoCP3P$)XUy*A6%(_*tK`wfY+MP0bS8J25xs(a4pu8lqnv@%72sOK_Atj-pc|V@@EsW|XBUlvOcNPB}_hSISs3_RAbVS&Z)ho>e<zy<nFblECx#{LM#>&R(Hbk6m&V#+<0eTqAQ7=G6}2>Av$M;}w47yznjf@XycBe_F!2i~",
 "0|人": "c-mD{iEUjm3|q(zbjzM4$o^}TlI-6Ucz|U-ouvHz{r!i&NKM@qeQAW!{#gU^=EBTP&cn!E3KZGLKA^Azlw-1Av>m4MWU`PPkSPS=_1k0bn^Z`QxKKV~aec*5pnXMCw+^brMA~Tj4!LMDu7xV+Cxf~M52|SJWze&EH)<*Ld?h?P?{5kKYDS~t_Ca~8S@*Cvy1BEZiFY*tVfH4LFpoPM#Up2DWY5MLavtiwGn<|CH2)_<Hai48^r5Uri*wQwUI}0liw)&_KTMFalqK3^7YoejQzw;9gA>y&x#`XU;~4X3z{dv^Jw6JYlNpVvY%Iio^cBDSKno5V5ZthgC}euWf9YrJ7es54L-X0G1J;at^e3Y6MC=3YU@LB$bVfTNERxJX8!2bXaFX$4m()=MR3E;41XOO446ox7cV^K^u|mTJnI9{HnTwCXFi(~r_#4Igk(kySQQLa1Hd%FxNC}mvm$>!=D>*NAphLez==Rd}R($vd_zk7@VuE>atP&v>`sErk7aK0HfW)ds;SVLaW<wm0#afOPizC}W21H*Ap4B~{Wvj9w=~+@mg_iKLsfw>l<U+OjsY`RU3OIFN)0V{2s#_;+l@fa`j$4_$umV!Gu}N~4mO6FPHIWQHF}`4POzpf?qB0?$O<s*L(T>>a?W?x*ni#5v=&@>+8ViWcSc;LYf6CIaaLDTIXs8URjD4um=nH1awRjBtFziJI?uBYyN~HPVpP!$<LnJYN",
 "0|位": "c-mc7S$1nV2;7kJ4l~kPa{Sr*-$EBiy0QIbZbb|#3Y6d9-yix%xyWO{k{KrU8ig{u%?<iYIiMNmK}|Rg8q<zHo97p(#&i!Ft7n6n$@6C7*g;i&+VQ7MBR;5v14V*`wD|?9B5Hj2!wg!fAE{u@oXYP-y<<=H<*ge2anA~5HuZy&_lh3!>h4SC`~ro1?wCB6=yBKJeUjF^wM)n;i6}yJgP93FfLU;!kkf^=uw-OB1@R;=Y)SH=4b`mj1=Z;XqmX4M2`@c`J9C%APV?ORO$mSUAV;1xI?nP7F4xEg)1Rh`noEO=gRc@|X`f_N{tZ?_x}do1+C5gzn<%EP2B-1*Dhc2^1Z7ah2c$Gr-#x3b;V17&Q3^oY*Ly8**i&@*PNMaGJ77%w!NOZ14_%knPsn+Z6{f^TA}rPL!X{1I=b&xx#;c%VTQ!sznTm%peeQk|RHMZ`u6QdZcW7X=bk`vTwOO|)G)@X8-I{rCu%!ChBan0DgJLVRvX!Aozi80i04vwL=)%M`T61@rEMWee{Xpm1!=dQG4J(A{+sPv4gJLy(ub>V7HNVufeC~EJ(p-h6t8^zobm{>evsE-HyRN&`3`5bpqoR1WnmRQI{pLNX81_m8!sJ<>piHZxk6V(}%$2)gF+7A&%T&qpxz3qlEWVV7&#JyInW+A-QL5OxVy3SP?nMWXi;x4Rh2`D?y5_kN6tuJ(N?_aWSvRbiM)hwIs9-=#*$AMQJXv9_W3m$EEtSxnuF6dBrBcN9$)m<CGwhl!HCXand&E<C4+nwI{q%^$JQ$qz>IVsY*&`ML_dn~O{P%OkL<W9(%1PqhlNP2+zUrh<5WKTvA>E^Rc(^w;5<%oQ6~1;=icLRXfPXO{z`B~WQD1H9sIN9<)K{B1Fv+c&<dJIx!E_s#TdyABxx+i!Q;Fu+AIhzuIlOvMzw4MX>P*!JXyQvwHl!#N@heNA*lr;s$}Q%ouQqjrji@&AKwAnLJc>g^8>M4e1A9j6G-QimlFm0|RE;`pRCuKU1@>OU>GGkI3E?Xo9*_EJ(?`UJ+#CdrUam=1Yn#DUYjy;wTHC|}uxRx9!&^OVw9<i=SvRO(KW5-}^a?SMMZ=0)j03*5>BCTaU4e1q98zfg`ZnR?j5Bo>2hp9X0g9|(%})-9&UvS((9Pl;7^I#cu{O(1K%5<uhVbZ@zkX$#2JT|CBJo@qQdC^L1CU_PL;d2bBCw5hENZZl!3B<5CFmS@K&=mej!`VZ0o61e=%piB9So!yR^g%l9CMQayD7x^(R&n>fEYg4tBdsi8PH4BTRg*~Oo#&#(bfe{fz0wLZd+O46R`TGw7$wjHK?hHhFmA@i6}9j;lN_S*EZ4rQq1f1`X4z7SK|",
 "0|做": "c-nPWYnI+B4BHUB2QXk*OV8|o8&{G|CiAuZlYqj*PucnX`*;1%`l)l3`d{<r-oFa5v1=WH^%>Aw0@m5}1hQ?NF3gwppIGl!&&r)+oFlB7d0x;~cVca?-2%f^fwUesv^{I{5A5IuBQ_3B5!P#;lhSn@R^x`=>T=#{efpS*nGLFHw%4@8=2(>2hTDaB8=<+(M_jx5TH3n2+4{uB>H8D2?)Hgw*e|eo_LvfH)!7s4eKe_2p?YAWwIPFAdt_;+o?YUQ7Fa!S6=jCiXF8)!pGH$va|jTa!wI~%_T56fx<`{$VC&^GkAu?)VQU6JgF$QT^wZJ;y`D-3)#2-eGnx@4=G8r|GA2w^e({dF`ZXy{DR9qG?Yg(0NwCe@$KAfCHG;6;%&@9wE*}DYq_rTLTPJ4LZN=_7+S$6?hMk?@><Ax$bNWexLC7tMp!G?C5K}7_wlUJO&9|pO^Ln7S<2xijr|xibp9^ba;aoF=zt$FtTf;EHxocis$4Cqo>;WP)Y~B<@@`R4Qcjnk}U%LDi?g(~7fG%Ii@yvleJrwV)KM{`<@U(iX9%tg~sNuAI*2?Y2U{`?#bB$C8Y2OrRZTrn;Sf)i7wA^gH!l?}0y4SG8DDO}DL4euz4-6`7MX9&lGw;DGb3|Cp{v`DELnT#Zpq>tz5!h*g^x~KzEAU@Wo3&*_^zsfrC@(&MN<9N$ZKVvB=NhkPjJL?L8-&#bZ6S*TY}ixxCulTrfMCl6A=ZwSK9pU*?)d`GnB#)gj^Z8(Yf|r*xOztDf*;|m2j!_mXNBWF(LTm%=RtR-7z6#0V4MiRTIaY2_&|t91hSwc+8NCMM&bOLY>G_iqkn?9c0J&^2@MjS3C`}ByG*4_$#oNY?mZ(<N5AO@aP&A6T(};PAxz=+w!S|==-K;o=E@9!Rg<>rJRS>cJ(;L=p)mgN6h&XXzdg!R;CXwyo~O_PA2AZi^)C=u%>%(xkv-qg0MP`*lT*Ao#pkFZYvsC)f)bSle13jnQBiZRo2yt?RFSJ13f>a7wx?Aacstgu8>^4Rf5kTVzdfL-q~YUGD*k#|3tT??1A-ie3haCq?wR%fjr9{J4vSzC*t%L9YaTv+XKvqFI)8xQl0*CX39ZIVAm(-5q=5=2Ee2)@5OkOaUemt8#|PS8L&(Qj;s+G-{r2ihpzHj%+%N1q1<?r1Ot#iq<kjD>-av`|M*_dlete#jbm8KBp}R#6qA@t@g5c)h1*Aq#Ee#p9f>}V#`>q{^hT~5Zxj*s*Uk?g9#tAgU1-(UW?dXxrf1qTp`OskR=t<N`q7|Eun-H98Lt$mVb{0*jmu!#cK`gsPe4U4dks;>lCfk|UpT6xV=*UnRi5+d})RAvJvCagJ8Du5d(RHYM1ZS=rIIE&>mzXPRcv7^7mgr^E`DlWp4kNd3UC9nY)Z{leY$H)-^ntc72xCOAQJaC#5>;>e4jy$VZ0t(3eb-9pqdW>A3eCR4pNYaKk=84q7AuWb?pwbQW$5iBlizgxjyyECXb-*s|3*ttz&|D2!x#)CX0-&O8G6$|;@iMzmL@Vr!WI4vMAIKD@omOzmq0YbUle+DAT(6#I32u+RN<`gluAVVcsgeKe*s;WKw^e{sDo{UWE|O@q33MqZ=2dSJTbyv(>|*uzQ;=9IMZ~y<mdOPZ!0yLR|iUMA(`aAGvf#=)sONgLElYw5l$V#5;b+u4E~`voBRU;;fM%ki-wp*y*Y9P?R8PCf@GXK!ggDW^fQ7UAK&6PR69@cFe#VgBK=O_i3?_4f@mw~V=>b=gfRY>#HEOmhEf5D_j9+GO({XnhX;oIs~|hi%%hGMWdsi4S%6YVD4@-|>!2(BilexFg(hdEjF@YDbZW{@x$*7L%0wxByO%?UJL5=N$^9H5k8;*%U?ZY$loYDAZ~#NG6VW%~3`K?weojy&Hx0Tg_0b=jJKjYNAE8xL&*2Gq#nKaAW6XEUVaL0OXTs&wQ8T3i<xnV9N(vcNj_|~Y^6>~X`RF<ILx)Bj#IIfs*TL5^7tTd2iw;l{!9<EOyiqzdMARZU2X#VNA`2AE@DDsD|MD=b6$<DSxr*oG18oEdS9FTQcaI@jK~RRO0*GWm21<_%1*(k1d*yJK<we9k!Tp6wV_o3}xU}#-E2HSF(hHSA`XIxU=zMz)p~)ypKtj6&D;3Zp?Txdk5tm@0#RgDW3~{hw7NSv54k0+i*WVJ@5oEWt;7}tGARthjN)_KLha2xArX%#NU5;R9SX&$h^5IO@(Y@j%zAc7$(@;H(iUwapBZL`Iys@^0kLhj;&%?(mf(RwfIE10$M8#@3F#ywIf$|+uRf2-?jS;7SD@+L)k`$CfL@3Egv0Io+!GVQory+uwgwG+I=sAQ}R}2|=h&BoZjs>ZTVHwSc=^NV~LlKW*N*F_?hsMaelVdW8)=@m5rzSyRaM~R+E5Rnzo7sY#3DN_hQ2S7rnltBy%miP07@Stt3YGvCFtsfzdZu!w8H5uOGp<z8`1<<#9||Z~QU",
 "0|勤": "c-nPY36kSD4EvCGOQi0%Ozr=_u>eRpj(d8l(ve{uBzP+G=g*(=Z!LYzb(MduRX6|d5?1!~>!0#(@zzQg=(~>D31VhhJHX{*Z-QQX*$GbXTI~za46M)I7r|P*jKHeZ*#etpxwzD27GR%En9Vll2+U%wHJ@Ai`EIj#f^#=XgPqq7xvfK3iBqe2TM7EC0aEN5;9AAw=#D*W%Cl<?Y}6FdM=LY2xnf6e6B7dLds~2`-!toUPtL5goC$T3i@oX&74hBTplSv&1iH-``c(H;+e`CW2Tl-ZuxIR9+Z<b`mu)lYfONeL*t=ls(Gr_`gb%c|VeQ!52u)Z$rwyx3*!Hz7&wxCE;gDPl11}z7YadyB?Hco7mv9N&8<u%PRG3=KR*pjygQ@63rBplEZ2clbpfVv)DX7B#jw`{z2z9IX%07*|)mhfCbelSSys-&RiM3sm6KlJ;*1B0e^LCS7@F#G5FwjS=!767S2q5Imyq+VbB!1`*4=pcB3M5Ww*T4$a%_`FE&{TSJ31_?YI$l`aW!7Aa^TXCQEPS`@w&oP(E8XlP$|o;a8}<XMs~EK?aD=0oj}pON;DYG^Rz^m<xsA*pFr!B-IMPA}C(O2Yc=#-3@f@Y1Q8EeC*2DzS0#8&{s!+R!Oz@M{Rt9KUsW>7iGRDKqINw%g8<-~3jX~zfEftJB?fj2YM@`;r*0w@V7-S@I3-LRGkUEcFBTxF1xPP7ukB-!l`ph1l{RQ@g?E{RnMQw-10+9w<f{4f71k&UO9PrJEWxw~VGn^DYRLpL03?2l*J`~?zUp~+2=BwHh6vMW<Fy!GRxMKS$Y>d^?EoZL^hTg31Zwy(#Wm*D(Lum=NIk}}6#0d=X?k`~~Q$>4;{dW){y!}N*ZOAe9A`Qv0l=`B#5<4KWoUI?=TwMoc*$_6CNylcbuN&+l2u>ey`vpE^cW||T!#tCDU}MEG6?z>IMN1U*RpvNg8OkkB$-z0C{s-7XMHI$*&Kaz-%DCIR9q^dqq0R?<ioR=mn}?Oddw}am2{lTInW%ATv%3~mtl0JfZ^w$f01th7pbly+!E{wg)DikGN55tNI|xga{o(@=HCF#74xxt<`(pSRq>kb;GVsexExiu7TxNrEK>Ukp{YViu(Lc0bK{N&X@IGy;Dt>`1)H!qal)W0P9pI=(p~_xO!rQzjIvO6yUfQ1f1`)T+gJ>N0xWS^ZC}{Hh2S`uo@8t;jlQQ!lg}k}@mq^jBmP07AD>JE3U+s_wE0mneQhYdZmf}F`@#UoNca+WF@tp~WdV_G-wnn18-M-hi??B;4A1_DA4-|FM->AW5>N-2r867rQC?^Ykx^_cc`z=`asD(hIL;q6Z7qstryDMAQ{sTn-_(~Mb?~$QT&mHC}w}DT~YH&{9ZxlLwoB>s&M)5`MXeYKNnxCD00vh@wS+7yO(fz@L-&*{F4u;4bo-?|3pVLm7M;w=PgF!oWSZ@tE{Yu^K%x&9$V90#-b7qI{{bfCFCvgcvw{V|@vSD#?K+64?9sN{*$hjv_iYjN^Z*Ce5ULNE^89&ZY7W^p)+hgPn2aT5}i#We#?X|o*IJ>P=JzE>$3FvIy@3IDpVm&&N+n1ud5yvPv{sVp32Ie2(xnC%#iG~jXekwTg&hd|)w-A7Krlu=B!Kc?DoA^p}*}VG#>~*}kReQ_z^!$$wzo3tZD#-q&|3Goi@`JY1)T8C<xdF&OEfDIUeZ~J1yi<jimu>H?f|E`s{>VTdsh-*DqroreBME}TK7N2;G27vjTh*J*`IUvK0PflSD`9iESt`TC+Yh)XDfh<aH<s0+-ItmJ%{9&$;6N8M-rs$lBTAGhlvsO;@+oK97s2%^dj)C7_p3l+zq;O~^wZWq>udIDUoG@$^8OC8q4U@32X@zX<;!zS{2cQeIFXh1d-)SQqCb~^z{ku;55His7~mfec;R|-#jhOrn@{AAH%YiZKBjjQxZg9mj<fxqX_qPQv+5X35n&!{xK{5_@Y!0KJRNrA=!!dBtizsiE$kJ0%1!b2;x#2tK<-D%z$YZbtby}J(L2j`Ivwd4UWiXT8An9$<Zxzm;`r!1#Jd}%mSpH>Q33GLlXkbGgEU%1bRN&5Jer9MA4WuU9?#;L;!}E4f2~7FKr@Vw-c`I45>GuP(=Hf=tnp+V5lI~+b&Wj>M?|C%@sdxWTc>68ZlsOE((@9-s(I3z`j_AZdph?V+NEBbuVPu_=u+<pbkjb;0(PEQryByI><UCr$oRPE0||fFm)`3hE_{(Q$%w8<?^o=C{rbJG=er)39Fo!0aAE_*yaF5dU2F|0^_z)N^2H;x1u`M7K=_1W{eqPzw}a%93U}d+qf4?wbV%s(iA{HDm*fVBLsjqj-C~Gu%298nNr>H2^+U)?LX=_f_u?Hrl_mvCQp>zhScsme2{qC^iWeKbmo~y_jv7v)5fQzE3Nk34-02`f^aR}DT&_^^dg;Ar6;3D7Z%Cl}(tCv`amGkYlr;#1ThM2MGZMDbUl6SkwW3_)^iK@a&gI0gB6_5)Bbpi2>kuSbN|F%D&O5$mDvG#Pq=afNudXNBxrVbNZYaNyc%oj+f+M3r`o$9*gR@U;gsvvXLFV9yNX89ACG&~0OM8ToLWdJE*el0qgg64g7wbZeuoC%}xz;bWD?%ZkeiyNYa~7UfJYn9#Ci;cVHt>!23Jv%eTun8^79)g#CK9!r+q8QT-s|^3bPaf-Cq+u3x6rtv6hfg7#3!COs`nG9L6UJ@#bdPc3D$)<Wm^~%F|8r24^%dW63{`iK`cn89~}8zFWqI4k5P^y8>7QQZ-S3hk+xJoehHQ+QVK6sHW9s}sPGW^gGR7cJ}C@@=pAsX<6+kl6zC=uYVITitb$=l2y!VpcSET_4Ny74H=a88LD@hZj55JIc10$}noHFeMFiEOMtUa518De*4B=*sTC89}HA1MUMgv0KRV##wgcoDRNqEu_Z&Ai{J`TqVl{Y{rA*#>#My1iPNkCPgN<l9Ds?TqaA$x&KXK@fA$5bl}2;)})dok0J69laWU~pemZUXw?8p>I4AJEDb7l(xKjMW^$80h~vLf><#hOvBO`Oa-t44Fu;h+~>s!a&t4k^p1*lA;%rgX{@&UNr^KfJr{g!E|z|#f7**78oL5B}@c5bUQ<e;*)j;X)re@AWh+g3OpbbbtP_o&m3YWFd-`~xwISxHe4}8YX(#6{~d<xtRX!LL%9j&S~!>CUW7jHiW`(l3QLRJF@l{z9c7U$tqgJejeu7TV?j_MQ4V70D-yC;F!b$|2lFT$@>d*;va4UoQ0yRzq#%T}V_9$crbk)TW7bd9LX|?Mr+%ppB92k*RJIY^d{Sb-gncQt5%zc?1qhW(zc?BlhSY;ga!3qC29-xm1isPKML(e?fn}MyjV*zg*8ltOe<Tr4Ed",
 "0|化 学": "c-nQC3v%VQ4n#MkqzL}GmZ{nQHr_!4l<n)6R820}qCgOz2IN0~{*-@vwKn!s{;j?2)BiqT?TodTW4p~W0-I;f0oJN5Yk>h)hi2<$g6dv%2<vO^8r$rgrdP``ORTrEd|zE-ua!rPGG~~A5Lj7e=O<P<wf4Yz2~!Z439>oU6sxPp&3Y{(v5r2+Dn{q4Hr8m46&@!viyLBV^s|0K)@$4M#nJqLa(e9->*cuX${MyVW^z**v!1jKUyk`7n4QsP7_vvfcmIKXd-q8G#9CJ<FlF?aSS`9gCZF9CvwnWw?1jGW543c#FE62NxAW7Pr}SOyr_+h=F*&#sx7fG)u^llqObV==S=!H3Tz!=GiOs#H-X#%soUu-~NU=UMO?LHn9UHc59I;kq<=E=BY96s`Rm#?Z6d1P0ZFilCacbG~rzr!A>nFDMG^O??o?+e?RKU_1(@sFGnY{ANl)lNCt%@oHIrfqEN>9qD#?1ywww$sH;SLPn-a>gTX`DNse+Xo2HM8*xtcQ}m#!xH6L5w=H<uPTDECP9&CZ5*T3J{0H>wOk3ojWrkl*BwIuwnUj+ipjIB~zh!YK2A*=(rTrE#B^}+_Rkms=zPC>F(0N22_&vbetOCB1=ClpHxJ~1@9-;>P`<4g_dXItCip$E3PO?`T)N<cteZje1a2|cjwL;II|ZEZ1kNK8hk9!Gx!568wQ>C^%V{-yY2M)o;xpD$iAM1)p~CUVp{vK{r`jW#s@x~B@U<dv!)lx)<s};tlZ*S<b-3hmb}h_nOcxg>q*S(?9#iiGq2sA$RegMV-}U!x|r#_=Z-T<VC!-To;^LVdAWoZ<ri^m+;ZrUzxvQOtnERJ<6RgeFw!U>ayi>jco3|X(%MhVld`_AjxvPpUT)40>){qCx1}j$k@$L*%j+vU%r}VSr2{+G#>qxJ@w~iJsLnWHOjyGrLKNT+e)$A@KdPY8&fYI0w7@8!SwC2!z=glCuOQVusq{~fW@Y;$3-M78I{B8ba;JS{_80iA26%nnvU;lpl_l!;tE_Sa`CfnjIE}hLBC|(RQ6sCq!$}PVxfe4_RTN9vHNl2fQ@C4G@&pCqdS&gXX9ig5G22t#8birQuoY7snAhh8tu)a+<+9{DH~LUeLtWMXOK|Vi)l)p{@^tdwYh8V?Tx=SRLmPKX%L&o39<3Xyy{7v_;Ra3m{=JWTThjqu<fJotosrUQ!N0$}iHAOX>@Jx7T#O0tsD06wE{21<hD0u&Dw#)`su&*M*TI@*euFfGm@zRvJ>;poqfHu_azW;T^<hw8ZaP({SqXVU2`v&~S)cj-q_R#XH}#j6PR(LUFh;DE4xNx%>@|Znu3p+tZIO(2(u66O3-peEQToQpT*ij0pp5Jh3jMD;9N6U(teSEXr4wd<tjQ}80qzzp&T}ine@-dU4ROJ^DaEvTTDIb2c9X9%G6<#0uC+OHE5EV_D5bei3(L;9r!oJ<Ruo}bf~)Q5+@^%M3h-XI#!W~C6}pL`1xBDnC0ch+H`W}iRDWZIxn5uG79eb>!x-P~mhW&n4`W@tMa|btICrmI-ulPmBW9^ag<dy8PjR!ufRX7vnG{cM9XG)`Jv_!7tgd~1Ru{u(zt>$1r#lW??ai9C8IK~q#b?Zm4kr=C>?J0egf|^=*?4&^CgNY<gj6y=&Mloq_-be^bh3Bvb@+FOC5pcpr>xz|StGu_Ag6IFWEAzi>Qli5y`!qczopTn>NRXbz;?NWNpETH<rekk!0d{E`teJbt3Vcd{rg3+O?*iv^~=k2Jd4+@zaGVr`N8^9iASWi_)ePnE`FKfHat|WJ>TZHLaL=VPNCeQ@fw_R6)+XfY|(97YS3JkO}g~kzQ~!Zi$Z(3TMJ=!1Nv7=F3nf6$`xJEoZVcdcY}{RVdxvnH}i^W>M!sg;}B^4G4+IyK-4y%dY2sWReStt)i!=vNpxYL!?^>3p%RbpIZrK*-(@`Q>C!giB<(cU;qS${9LZTalwB)D9?ul}!>X3Fqo;_r79xk8un1r5^BfoHSkR-|2%l|)PTcQL`y)@C@zA-Igs6J_nv9VUt$a4yGkS=Q)<<0G5Dz^1jLuNCvYn%5dDJib$P*%(cvGkPk=W?3xr<s@$W0$P;HmoMn8(lK0R7JSOe~k$!Y?b`yFV-?^Oy<QO1Ri#)E}h==<-PF#QiYfDBl=5nV!2J&MzNG68TDIgV>1K&{r<*^{`Um@>(yC8iZ?NuPdYGIODj3=?ooZZZtzIlau}~;lC}!Y7e86rtY>MhL+|UU~?F1$rt5eh*PfnFDso!SSk-(!+yyA=BWRc5MgerTwlPhiQ9WTNPc>=1~2~|De^m0<aa&#gM$C=6tT=g#8@}k!X+^7b|d*dc9%#bd9FyRbLo+n?;+w`cd^{Zby4j`j^_EJ77jO#6q!UOnWC6;p_$_Jm`fZ*p^d-1Ma9)`VOOaAk;mht%qN{o&xvYw4HgRz6#=_}>nW1V`w`R9k$u&(3{O@W4r!12`S$u=QF*{3Q)XKf%X@VHUel3iPoMgqqe2t!rpl_2SY#~OtfoptiL3IM0`)Ro5eH96_bp#fScN}wg)fA}ifapr755erE5D7iiU{O5)xbQOed$JzkXVs+%rX3v6G$xj!xN*3k(KdWI)yuLiP<ErcU7L)y<S`V^mR|ynX(0c`Fv&lYsGGroRMHgW|`c;=ZZ^?XeTRTWi5!(HDIe)DKxZqg`L`6?t7$YuB6jX(EZ5mKw^b0l(8wRL+bD9xWAs5WEeu@MzNx3!t(vzVciww;2*Z8KYZ~WjV+umPO$3FJlAysMPO8csW*oNGQW0uEkySMr<hG+LF{BTbU&BKs$7wX<`t!6!-lX$e-YKmt~V^3-g&sc2%rD+j{nn6mmC>UCce{KmUhxE;(1sNKHO^gbGl`&Q&u}Z+&V?mB|6nzxy9#Qxm50|`n~=Bva`C?<E|)J<|zKjGD-HX-0QwOv^b6}HLM=tYf+Bw?e`DQyJy|Q7M@RE$I4r_+fpMAJ8X%S``SG(ijg$WyGqaZ(1PT75i8}U=XK=E$_$ZCN%dU~mmJZ`an~fPVV`*3t`?7WD>nzV(s}(_7PaZ~$a%RytN>#LYd9U2_gPWB`?J4){|C=#d>{",
 "0|区": "c-mc6S$5<w2)vMz$1XTazrO!9ra*E}k}u;jOHm;C^?K2_Y%bmFi@rG`$=|C%!ix_`WD*0iMlm-C$ayf@DUu5Yg-{(oVKHkgIQ_<Yx^H02sBy94&}wXNk9Z2}<m2*?hs@4wKNw;cV@qy7;bggWz0|udoXqy+tXs76fu|gd&_xUvDzgJ=TD99TfOVH(;<6^7$}d<_J33e`N0?ErB!_iIY&oEiWi}nQ;E|?1C3SQlWYHTAopy|1PRXYkA`qVm5GKI(c<z!J7DXZKCbg|}rlmc&Ti*l|8#Jr(HU$wtYz;rPee*(2v^6NC$)^GKtph6S<H{6vi$yB!OH2yX&%!ubJ3W}%5Fk~5mWYi*1}qmo@<YG9Yn@gy^Nd(EJr5_XtDj`hlo5=7^G|Rvl)S;aYX8Bu?25sl<JlwV#XcB>rQ?UOpPiN+bX)mg*e6xHu}Ttyf!|ZZX-27vQy`a1rW}m@5!^Rv{J}CI)WLFJVHIj^K1Eosr<&Gm5p=~yJYa8WgH%7jmig!q9v?7lnzr)%4SpS+!hgj#S~wW;tJKi5EdIr+Eu0O1P{F#?LDAvEizLr(b+h)Y?8bd@K|dlxs0{mqVfAmFkI0Hk<VpCM#!p87$MylyX3+%&G|#SMN8%2%%ukz8Pw&ALC|2@g1%bZ68k6%D4L6_pnpz4|*IY5s(BUv9uYMcT5VJ-pJUhdfgeTrQSuU%S%=W_DC$F!$;V`lO(1o#zB5UqUY#Z*5Q3jV^zqN_`l4Eg)2`$z&r%!m{Mv*>qSa5t0z7DpgWp+HTFY=?xWIznxy!Z;A&d~W$WjKI0k~Q50yA5=^xD7n`SWIiLj?9HD)ZX}l$j;CSnhczM^@;?Xxe+|*SlA5=(>sMB04la4j+XJVt`M|>S3D+^@1_D;*FlXI{(ssT6av?>F5X}D<n0o<W+#voskH?_3?hvWWyKk5rVBP5{aVe@Pe;|dnn3u`#EyZ7T&or)KV$C!*EKO{S#yJ7m+(PbT(sP*rd6;EyuIJ=f1I_h6#",
 "0|卓": "c-noIS(4-+3`8%ao<L~jEFFFSYfMVmF1x0Bz6=ipsRi)&_xJcScnzhm@rQY=89xNZE5>|db7q)q$WwGfQ)Sz5&hQN*R~$>~lssSz=7Lz!gb!%TS3_Uy>xAyT`;Zl4cZem2%CNgNnCKdE-v-Rq)VS*b%b|V>ca^q{v~j4x!mIa)P+PZ1G-8{L##l@A7Y5gakL5H)-&w4gjY@nY8R2^tg1yCwh>sGtmv}OWJe?3kO|02O_)lkjc(Z{e4<(DEyqIhG5#^WS8-svs+nGyGHd!m6V#ed}mJ#n}0pkjCB};?T{(-8qS2P`Soe){-U62F2*yMJ3naLZw0{ztqNzFGn1!>HC<_a3x_Y8k^{Iiu`rO+^P*Mg<-HPd577niJ*3+lQT;l=LN`m*lA&Z+CMQJ(>hWe-jF<I?JFsyt3sQG_S?aR^^Axu4h8gQ}DN(2SAix}jslI~AU&p-tV+-K2cqw*z*K!#8n{dC<xH51on<JklkSxmSR@r^7OGPTA1y%0iuh4ef&uztDVT0@PRgAdujGQZwHaCy`H>YX{*fVZeDRctD&0+2-PM9E#=JRl%)jdcu9VUXt$Y6kmR#!*5UqmeG4eDs<)|_t1R|^2dCXHO{;|QrCe`@kf?R5RTM(6vX|hc(K{S`<USBd7xpjG|s|RWc@ez$(VJ7+)$sT80Y11*nXy$Ip{Yk&5SyJ^+m5-#8YNUeSu){8Yq9%DTTBWg-cH-^~tv&8+$^{b@XZiCh9TQ+N|c*ckZSHL5q|bDkuj@Q9PIIyD1Z2^oly+q)EvU#uq&_fpB~FV<|9a^o}i@I*1yCgWn>d7Xw+o>7eRWGnJ4=Exq_cLpP-mdewx&bu_*7?k2SOZkBGPu3gBbEQve`CoM_=V}n4ihZDR~M!e_MmKd+h;vz>may0{{OwkkYMX%*4;W6LM(X{lJ4J?b!K@$;ZGb2yxSF3EWMako=EoKLU;6RBl$u$OpEy*c%BTFNd3jma*JL*d<F{nB<jn;N_5s$;=*)EqRApC7`tv8i8wu2=^XqJ8#!t3t6GviDB=oEsY+S3QsKxr)G<h8CXs)4S!r0P|(Mp25j1)dxX^mPOjD2ECLY5@cNSO6i}ttKF4*At2e_0-qPTvWYoVgeMeU2v#GE?O0TY-YV|7k#t@FNzEx4|_8>4)=QtsVeJcj*gQZC5vO(wUNiELZ~ao`t$Si7x$+{g8",
 "0|南": "c-nQB3$h%k4n#M^n*b#7S&PH_-^M!<qNc0w9Y@$L5(@N5CHT*uKmV)$G%?Xtuxe{<j=v?)VQbkz>ynk|+CA6SZL1x$*S)MAbXFNZ&{1of&koH-pf+{(d)nwG2OYgxqB5799n99u9XJ4g{u^zoYMMLfXm$TU=j<cF)*g3TwSLgPY$wW}k=s_ej(woyW6ZllZ6ksp$lY&f)5fraF099~Ei+N+>qij3qJ8{ZpemEC1Kq3c3oexiLi*TQo~m`vIEzZJK)tGS?)3w-EQ55WcY?C_$b)QMY}h_7RoL?dKHk47@BvOeJ3cA#Ok%#0$L4L%L&7J|FYuPc=UE`H>iIE4p6Z`MzcPO*@pAn)@FALWQV&Z$F^;Kk_IemY#9l;qimbNn)e|r9wvT@f_vfqAqABZIucrL9e=#ZU(l4-8oSFp;s%AD@r##Iu!%xW+kz$9|6v<rdrc;XV(YsilA;Y0MSe{(5u2bU#9V1<ViS^qRm`3S}bINXI=pKp(MmC8qu{8+}Oo;Pth_pClD%L*F0Gn#-=@4rx_M2;VyP(SQgM}~T5f4EUV#_sJe?UVf0M$m5@0Cpc*s`}?=l9`Ndw;eZwS5Nd4YUaH8<a->jRTIIIv}!H8z7pJ9WMj&t&_Cf+85Zhx2wmZ?bN2Lu5I@qS!dxeYu_H}Z1o9z6W%wdw$-<!a?c&n*|FO<I9Bq92GP{vPM^#9TsZQ2q<%pJ*_-YsA8p6yDv<4ht(m(-)}`wO>k60ZmTmI|#*wat&-Zd<2(=@*Pe$?{5ThlYg3yC;6@8KkvBds~j-GP6`h37?i6YHYA9Rg$Omw_J;%b)C+HG6^1&I&Gyz0Wi5`sm*b>>1PWk=J==mk4Xo8apED%R?9@_|6t)C^?Ka!=JQS2X&$d(c<(I>9ySy*w;6v<a8S30svae<_xXzV{VTxO7g3ikd4oWH@_{aWACq3_93sDVMYh@^wI5J|L~PvcTGUUJ6htJ<ong$QhG;9>}UQsMQbKPpjxI=Q7DWCM`b5>IKpDBDH(hT1eKzey>YAJ^HkXOa17%?q3XcSNUwb=+LTP7%q#>&sGk_*xAY1^1o@rZz2-)s&BQq4EmI%PhURti+9A79#@F2t1FFc&A3-g$9)|Eu68br`pBd|XwDlk5|U_KxaDRf!P#`hB?M9WT}jnPRCJR0Jcu1bq{){*cR>HlTF6c`51Kx9nHAH2dx@(M&*m=6QIwMxU!cA~7&*GiX02Db^}>Y~$@5=EUT2!DX^AVvN-qvc(c)utcd@yDy9U1{`Uq&(5?2`RGO_)1ATH_U6@*(%#Dk6dh1hpLo-zv4J#NQz-*DRZb>|5oJe{T05~XTo6o*J_3D0?M)3W@n5z=<ck(hIwcp}X-NICNoa~|Znqp%!_<NQ3B6iUbwZ+ezIdF}*LVUkCj%GIohX9At&sSI<3&+cO{RvZF}Jo2I;ve=yuIUs^WO3+7>G^NB{&w~u#A^?2H#dyl_reSv?t5Gr@65G9rpt-MoI;00tEe^y$t?($1TLaBSkkq$AKT-L3=5i3nMTg-5Z@Fk_zTwM|di-NT-7l^&ABE$yppDTpR{1R<_&{ind4^~<ttA9fndLJNa(hu>OC-w;AG=39@-a%NEY+i&p~4iJdS<yuWh3H#itdFYA^ps`<w($@JF}Z3Q64NO`eAxla!0Yso;`<Kj<`o7Ty61G;^Dim&A(Vs;S|Lk-)FEXiTN-Naw1R#d3?}2z)={J1CrqGoXtR27C4H_Cs7W15hA#go*DAvE2yT|G_p;qN%)D-a|D@u(4~-;P%J_vOOX<Xpjgnf7N3aIckz*%K1;a!aNZ}pU_Dq9oxl+g)UyEsn?e(4j^L35kHYWioL=dbX|~iD(Q4u0h-L_rd1Dj}hzJ-XNBN~&Vl8^cnrJJOP>#tgcWOxWKq+V^_iNO`C`@K;mEn2fjljhD?_oJUE_c!A5GhnEBx@hZauY3geHsUiQUxL07&!<v7)Q*U3|{-KNdi`4|NZ-aJwusQ",
 "0|品": "c-nnd*_Grl2uz6C$030f%e=`yjV+Mmc6*MWHYx++C~$v%etz&j)jp>Y|C4Sr+7~U*3(|-_4;0okL2kzVfD<x69y0qe=H9v#Xj6QF5<cfFu+2U;*razau&bxf#5i<3uyCl}jq?^8>i1hJMsM>TPUYt#DsJ^{s?A%g{M_0+nAxZ@w88R@>1@IJZfnXj;{6H~$ggX6D26L!`{O2Nh4FCTskJDmPv;eiz<_;W8oEnm-p71`(VDiqb(P;-^nS~|QCB$kmg1K~-db-mUB`hoMc`x{ib&X~o|q`^*~y6Y@e3xVtv_sUn1M4ONM09VGA^{6Cu*pG%!7I$pptm9A9QBBJ|0O{%zvOFdhwBEsQiJp@Ud&pNfY~y&KbQ>u+40vJ$)3)sEl5yY3Zsv=HQ8PbTfH*XjL7~(#1hpS7a<*q+gM(>N0B^Cj^Wiw*m#OHaKBc^8(d4lPVxuY3@>m+8XCwW;j^h*?0$nh&7h;HBeQSvCJ4*$kjNER|TwM@#-<Jj4=x~pL}4fjuFqkadZ3Lp`TI3DDt<?UuYJUT^IR=>gWeFT^+_!=xaDxr>;&mY{#~-B<vf-Y6W4v{0<(1RYVB;ckpHY1H<2k0SWsCUvq;j<ABc*d#`g0>6iIwi6f|U(P<vGtDoB+T~0Ef>~?2ElBQdGW6cR-6D!GBfn3KIVK+C6*=t)~B+lXwX?|yWHEFDpu(<4sa>fvAgu+hiuEsM~_+G%TE?so`k$Jz7=`!CS&`)b*oh<X{je4h^p(g57gMbf1o=Q~8Q;9(?WZ8focv6)e5LRkW1$;j7qQXh1zD27mN>s{IiLilXIU^Iw65!D(qf#Z1y;eR5j=9m)Yex9mdA6iaJaI~N5>9O_g+z5JK)3ceXp*NAJE1*G7th!tY>-#h8-zCKW?q2sJ+e~J^jl(j!iBsNM@0&S85F7<eU)P_-Ok7|vmmPsTc(=v;g@QkGRYG11qhhR*j_t%CmgOipd?kDPWd8xh7WF@QXERds6KR#Dxr`m4lgv59}Q0`Rt}nEc@-8e7+2GW%$c%_2>|Bp$jKAMhd56qq8zrxpef{;5&m@G#mrOyjX||0^ZvkT2k2YGTj-=2MhK*xc^m#xOoY&u2sAQme8B={S<sl2FEXzf6i0N5ph&*~bA*$+j+Q_n!vPcsxfGOe;Sw!xD>0qIHLuW-Q=#wxg-U4T+a3DKt%`@<3FT#Y;9pJ=2o_X33IG;QRavvzI3;Q%=vf&xlD@@JZOC*1iLZ|2GnN?Xz!yvWa;l(7v8$*9PhVgE0X+R};s",
 "0|境": "c-nPX36k764EvC?C5k%VGL`>-V*!wIyPagKW?P0OiU)W&KR-Xe%73NQGA}G_mhQi=z?RoWu$Hw}PqbPsCbX3@MxxDD=|ac!)e>FSCAIE3%M8$b_NuLJyN^VxjW%_e`zSkAsHN^&h4wP%P6@lVy@Zb8M=@JCDaCOA_Ef<NY?!gvw(p~EZEeSGR&4>557tg~OCKI!?Yp|bK86hA@!~~l;q2^ryscKhd`MgC8tq@0!xgP2*jBj8y_$zaYX%PrY`s_yu-h(iynCB7z*((?J)`ux1=a#R(@j{!@!EPj{^$`t+Kc#%0HIRc4$rI>U|-=+F0BPo96nAx5rthtPXxM!OrIb^_-MCT!c1Ss_6im(&*Qy%aK~%4nHQBF5vp~VrA%)ngJEN>+zE#TM{1vle1LUXP^7NeN>8vh57(78JY^cdaGlkaF#_wX1@CZCnh65bbh6F0ES<de_S`voc*)j6?gWTnT7rk4a5p^m0zU+)jhuR66Sg06Ek9vvD-^N`9;W3`!xKazSb}ZLINqm?42B`vK~5igtpmb$0>P*{pCCAn<8?hxllQ*8Kd%8cy5IhlJ}L$~{R72YGh%b^osJxEBayW;hSk@qEwG_HiSo03zQOJY{qyuM$)3+ER1C!4hc4W=p-q?4zU!%Hdm+cex=6<W%N}yWqs9d&hapee*Lk9?nDwu#6o%FMmr~DwNqZE@_7&SO6#sqEfT$bPd{^&Yw#mod`%c1)25$WolWW22{dM}^=xBYu&;JE8a(%u}KhZiznRKe5rk|?q^6(oZ-?bCPaAxRH1T8^iZ0d>H(yR$|6r>l3DEJ8}>e=pOC!(;HpNm#6Iu6g?8oBSpqUwI>{wJs)BR?~q)N*8um_+CLHnL|d?-|Zdkwm43{)vvcvvjuE?Vw2Kmfg6zC#BFXJgXlv`)vIbPt~u~wxd3U278TTt!=CGE=za%zzNZh$k@6L+PX?**^r-xAwDaaUiPi6Ar)H`mkM?tht=L^R4hlw8(-+lx7L=e7iepvb!WH^hB_3q;Jk7)MUPdHu~O_zE+4S7eBH<4*kF|%S|AOVN)P#W@)XT_?-x-&s{akFvy9zuu&A&)TJd3TMIa~bK|E)_ca~vP6Yb&yE+zg8oZwH3<9>&ELVjF?sli_KeX3N@xQ9UMdk=jLj3I~yUrvPqAB=?)^I$(0<q#Dk$vrdnzUChw=r(qM7y#18R$#M0pEtokV#Rk3ul)_)2=Y3SvB&8Q=;$-RRmw-5(gQ<(j*7Lqt@@2IOGfOQQAL<pO+^)V%rmJ(ViIdnmY&#ASxJck^)QWv20m<07f_Q??CGip#~x6fRZ+4%Rym^`l2Y-&kk@O@ELi$8nyk*W@r9vn?%dbTC;-mMPY}}1RM$}21z}3@F9;K{<*him)wx;cOHNN4RZsj!PP`RC54AHL!{_^ju}F#L7(;TR!CV#TgyFR3sB!n_`vZWnZnY|zKI1ML6|^VTRz3URPgNH8Gb)3iUDLv?iqeC!-yn-*d)TIG2!f2K4^;LFr|*Zep5X1&IKHPpov(Wus@XG2`j$bB8n1BTt4Hbnz);ht@&g0)s%Iu;Cyf-INqf{ja8`8V7@Js+Q4D2fm5d5L*dkN$aWN9|aL$9Ng(G2oVH_RjvvTM|%QTzZB}Nq{$q;4${DFM9dee8iUkJCl6LNR;OOrNi<c6LbEcWs(_AuC>66)g;S}xov4N%^|r&V~&B$rFHJD#L@XeZpO+wfar2_9Z3!uaEb`2S^ykck=SJr~-rmDp%l4g5{Ln%GqEr*{|?Q8YL8&;dx03nYs&)fIJ|VocT-X-R2oUwq;cVkm8~m(U(cYdYJg)umAmpS(0SwWI|Yj7*#W8Mz{&cRYprYthrb^j`C<aHB>NiR96HeX0dc6KN8@cySI-9yctmi129uN2!c{44!dC1W)J=nCgc_42T%KzDoS%7kBVAHc>fzF@Y+RH=uLlTe`<N7&jKr>Io7gDGa|DH=f0h<l$=QqZ^?KpR`=kgGNJByioZD1pZ6W*>LeCp^%O%Z#DL%PJ~Z9yy(<nlxtWl(ZgU6tku*M9-^nh6Z8pv6K2o^PrpD}5Swwo_C>8gNBxd#UO_`6@izCMb70&#B!mdaWpZ7JfP~>0Y0MQ`G;;omj*7&@3mn!=k5LvY21jCG1Xe`!4tQtKB!y@AUgIqP{U@aG3A}3M3NCH@;t5N99il?3{b4@E*sp)3K|O+k)K^+gNE8w}LmP~jrpQyIT_OhLKw1lH_#Rs6BN0XF5|U4lOC+D*bRzMD?|$7o<H_URc%tkpI1Rg2+ytm`ha7|7ODzfzCDCk@I<y;o?{$P8M4%C<r#>#{F*qI;X#=dnUX8XqvttQ6xQBiL)XOy~7dqobrw%XyPg>$FZjrvct>qG|&5JSU!a{mRDmO+5n(D(5xrrw2av(g3`innpbF!0}OC>;BuvM)Nzc{2NMj7vyrfo1APg?SAxt!AZYq><Eut#j7PjS%H#^Xv{9Z~FzIj)uM_&@X{w|EX4;X{!XV-Hl)dH(iT((iC5mv969uC!;cpqxo(T}%ZOG&zC}(Z7M|Vk)3c4dX%2dO`>Dxd(A$WGEQn23sOtxT{~00lbP=CcDNJ{_ls?<Z&p*93!G97UfHY9-fK?n*lV)Jl29ms6_Uvkod{o+B26Ud$3}`kEhCAyesky_+rtQ4wVJSiJYoSL{CT`<V;k#rrPIeDo9AHk?S*=H??7Uau;stQFO9+B2nP3ndGN>Q7!Nr8`h3KmaUoV)5zH2*leU>+0jQ!G#a{$BrT`W)P0_qjjRXWPOYPlL`M0IaZ*}o7vIObm9<WVTruL)4F6d84o|;-{|^!>{w@",
 "0|多": "c-mc74bCMg2)vLx;aA}-U*`VT*aEa?c9WMhT@MwC0{iFZhkkLUlP>zDyhZ%?D(r;#Zp_GHFvrVavgr(l1$+jh*uegwU!-<+{2vrcZ%>gt7vr7LJE~~t1u5k8YLmkg4v}HY!aT?>#_ZC5d;89dg|HNMjE~$6jWxNzNILHnw=|j6WG|kh+q{qFqjtee)yW3C-aYvs^zsx7I1DH*$Y&L!;^!_`Gd*=W8=~|JDyLh4DrtN{;bRSQ2FC@P!UD;Z?s5^+%mQ6pUq}|*r4VxUd>J{;DsU&+l+2Ro{1*b}9V5ug91NRqtAh95U%_5&nD>##FW8OtL{P-v!Mji4ZAWk1h|j(G;SpM44$8-oJoj^SqV`lLc?t?bUVS+Em!OknEeA`K`lzt&6%k3CR~*o1Yec6{8ZA^=-#)K8F4uP-dTA;e0;=vnB>15mhjM*7xrZqo==JX4FD%!%r`2Zsr6sKzROLw<iAE>2RnM&l8j@NFf|%^T9m%<&xxsdzce|D<w@D+lH6(f>rc*@DwjxuaIG7_+-I_KQG{BWc!X7HETeKo@?b?!Uk|(Or(r&fTxmhIsZMUoz7z_$OI+;=4W6eeZq%{yO1Afq7Eji2m<Oe0{R4Z8dv5GO#T%$!;`1N9S{TeZlJq-wCyGC^w0Iyh3MxVt80m$nyxzgZ>KYfpse74>42?mXV(l)Ay_6-gf#5RF_$|fi)cvR$mNufkLjao1rFNndyldRH~TeU;`(()IG0QpLgRri&_vGHU>dtbdw19na*oxYN68UEb;&UN%Ols6gCeiMp7k3XuvX#^7lz3jiS38F5mo>w@8X=ayGHNEAB)K5DKZI%fiM1aT!83W)73Wu8xD4fr;8f-xI^Ibvch&~Bb<oKk5-sr3#zNA<G?tn&h=O>_pw&_ACSa||MSkhF(Gd=-%Nwm?wZWv5)xu~=ABMZ8XCJS8fZ8E~-o)XBm*`UR^V-iE3#ZUmv(bO7T<7R0Pm**Y^;fTpGplaHP3i^&|Q#InjaBUl3?3;n?NA7BT07SPvD(=IyB(BOC59sG7NS+G;BO`A?#R!f1XN&;+*}Ar^?yb#uu5J?D3$vwrD`G{i&Jq=>w>I~xw=&VpMyq4S8m!cc09}VaTJw-=y_E@ugjQElcwsnj`EuZiw=&PFw_c_T741t@3D4DC<*|@L&mCV_Uw=als9aLzuvd9hT$l#iSCftbhz}C2qSThyxKIYFtI|a~<E1QHzF2#6sI;x{BA|Cqs)IV~+B%1<;tlI6Iy8a$@KzMc>I)XJR|b_eQbyu^bFmizZHiPRtwiZi+B~@+o>QUX%0e-Fd<SCS)prlNSn%6}qSL$fwI;^_!yEn6lN-~a-pbs$oK|b6o<3%6hH#2ljB*U)Ry%}hvHDiSlgGki3=jzpYX#0m1eGB^e=yco4*?7cd;;`WSUqD*c*4KGxG)Ieb7*{PUE5_a@q3ZlocjX?aUr_?5~?%d(o|NE-Sl;HF1|Uyu@zj;NeAr|dQFJtqF}Bl?Xr7wQ#&{>ToT?=vZkpvD@d1D0N@^^S(AripVePZ^|Ucdlsqw1^^oYf3a+|TC8CP*Bnt6Z6OH9)nLYxlwJ8eZhz-i%l4e<Gz{M3Rh#jN29}6+)RkY}>me&!pFUpDoTgbE^;8rg(hc=q@CLF1DWtz0G-@kwV3mpWs{Q",
 "0|学": "c-nPWTXtk22;7jF11JyIl9T;!V+znt=Vs<hZng3((Ej}V{GdNP_X;2MN2Y7cuTh{WX@NmA)&V!OZ-A3yku)eWx2yz>Xzv61)IAeiYdRlr(WW|18gxOna7jZhYIY5&dz4G&s%NK8Y<Ys4O}L$>eO#JCJXe7+*KujCplzevh`laoXQ$8<zM#@hoxCIDb$ofGb#~#<C&)1Fuj7-_P)0jnp!v#tl5^M#j7}Y??6?6fiTDr3TS&7)i4m{;AMBoe^Y9%Kqq5+r-8vYvm3zpi&x4UIdk^j%yICk~tGuVH^zE(hc};BYrqnG!63NNB(6Og<6cML*9?|Lq1l4$_D6GZe*gr8L-&~mK_BJ7Nb~z?Uq3yER#D=10XnQBjO6eVV6voGdPcKa5Y-8xvS#;f#4<;r{etJSvIi481TlW<79R?Cg7RN^TDL9Gyly_$m^i5iUs39{4RAic~C3Rn_6WC_e6i~x=CwM3JXmb)pZbwZ4)7VdR(u;&7!3D93AO6!KWOsDSxm~58I^rx;?wDXAbbW*1+KCBPd1<SSbrm2_7zK?^UsnUDVyyvg-NwS8TGASD-tMF_%Je5{2AUrfiJ!gKK&>0?Hl_~3X|7)}yqAD5Wa6mR-Q*+zosS2BmOo%sutK0UAJ{9|HTK-}0fMlqXQ%Tz{R8%@H5k56LmDZU^Vo);A0S1}-+O$kHt4+1P6C_H&ImmX*u%TPy=Xn0|2Jr-P*rJAp+IDt+Yl<wl#C`;KasO7pEa7o{WPX*>*?p%c>1@lhtzpHdg<y}8sc%=ckY^otar9x99fUAc}ELwFFM=g&X%Ne^%}76>ksz=?I(y_MT1$?Gn-NVy$Xa|_f`^HHB54<iabCv+*;qq=d6)!dFi|iSzT2iyv|GB<w=yH<{kK`xbPE0gu5~}#qQ)e(O}rbB`7jHt*d0O!SP+schF{&5k!{PgusX>OgH<lX;QS}U+85{y%5$Cexft)B>%z3>UUjp{h;p0KUx0q&xU9XH1$XClr@9=qs>0v>3=#B@F$~kVDMl{jV%GGWHN5k%rB7qnj?Re+J+ThC8nUzkyfA{L%W_UdkBpju{!2hrOnz>?c~&v=h`kz!d4l@E<YlEwj-{AFQMbdIwG{q7GZ3+M<6Z8yi>$gh{2-eg<~C+w)}OCos`CSLsxdg3?3OKMhUJM%Mj4)x>`(BM%`@*;fJIKUJU5hY7Uq(8Z}ST<Zcm~aI&nXN%)w@GDWjJM5Ln<Fr-$P8EFp&YDJ@CTGt(|gmu&t3r#xkSu%chB#Ao3S)&CYRon2aWLb=XXJ^p^d;?)t8pnzjEfH+Nh8kdK(ELgf_cy-6`q-jTR7y?Qo60bAV54r*g(^c?I*t1jcT_#DbDb@sDbRv5-I+1aqQz`SHld_)K?7s6W?`=QDr+c<jOs**A$wH&<w`9&au!gMxqv1_pY;&%0xU^)a@8YZwIgEnQBSyB<B0H#TZFUeGIvVw_aM^Auu4gZAkP&+bp)*^_|+nkn<=jJAzY|VC-KSxf9gWV^wA?4@&Kk(%@L3t(X!?xDphH@8?ZV~-pXF3&Y!X#`^Ze$WHNSlb86uJ$WozTw{Yu-Aamd=MJ;Nt(}w$W84@x_y(J?1+q?4s*HFb{5sE8&3y_>dLi@>SKH^&w&K{LgCE;c)*lg(uDvG)mkI|snrrvc(O6u3w*I!=5{E7",
 "0|安 全 出 口": "c-nng36k764*ZZjLGb2V9RB||HZuXJRBC%C!qa3*1VG$S{r>&i{_Cx^Y1gmvUmLZy@#p#i>z>7gojQ*F6MGy!d!4g>fPIc3u-3KW_^xYrkv!JtO0bqHaIDhi69iUltd`hlhgch<_rTgZlh|yt?!ad2Mr@x}gY&@JvAI_8Xa!;u8pDpDedcL_*{-geX`{Tcy5>ILXL~7D=QoSC>S^DSv^Dw~lDI<5z~*YYZR@l4z?O6UD8Qj_Md4`Q>!s4RAoL35*O0F*t84t-@Z{X~*iR$>4g2LH?jK&0VEJ!!+lBWls~=m!T07hJKd{=$=+m(d6-qZSbiCHhru4AdJ}0ndRoXw~C9G~My}dD9Uz$E+&4Bv!`*wIqVzeu<y31_eSef0%eb$|$jM9fC)@mo#=IZ$#6s-54`WDx~#kw?rXlUIr+iOcxP;^hNbZ~ZToc7Y_56pvew;fCdDE<>PxI$?G&T2Yd4%8ajhjo?$u`FxHLP)r^TnV>^3-}HD0;M0|ncd%9;dC@)IVBj)<X#7qQC*}y_I!bE%KLb8pDp#Ak&F;d;oT#R(^p^}4iys3wc#fM3;ZptbBbRbNKG%Z*6MaJy$qIx+x!#TtHgCqX=DDtij$kOwCZOM0@N9cN`QNW+_pS?pWs73J1<=hLh&RQ+o|$?v#v}g-^SS<Z7&e2nk@`|tmPG_pFYS_{dH}tOd>Dv;cerrI``kfF9+TRbH1Q9N4}Qvu;J+8`*+-IPh?;51<m)Rvu*U@Z1+SZ(0hHKbrPF)zT^7F5dS;e9@rU5=A+m=H(%?XPfjXfA)oK>w6mG9>KlWmb#~QVgD>;-@@!{T6GKT;Ry1VsZ|sphKPvqT#-tRM1Lpap88XHU3@-|!?1JE=$b5vxxf6Lq)qg{X#;TK`VVQ}lvTU<i?K@%Jg1{ffRAw)B`WHl}0`C>rQn~wqqIxb1w8-W}#~c<EVEq8`pS!=6D0AQF*h2<z0<AgOF^+1xm_d9O0j0W*AA*gJNPk`7FBnqRn8^tabIu#x(4z+%&|-1fJv)dw3U@w%BF$LzPNell+t^9~B4DdHGgQ{SlUYHgkNS^fkb)r#d^d02U_go=Xhoc~Hw8mJO7z1GAuwIx55Yd*^A4cd`;YsAZ9n6!n~HRJ>RXSa{D1Um9SFHR6Mmt!x6<D>hdkE%+dt65dcJ?U(g%Ea9ZJ@jFaK;6K{Vg4{E+J5_KzF<M89JRPobJO*t>Vk0FjhZ0POrt$eh}CHz0^)G~VE{S@L)$?s>|z<P!~9LB%b%MBe+B8HEklJT}{Tfk;MGx%PQ_^<KRZdhl83-Fkfq^Z_5DFBB)Q5syov$azY8ssnwzjkn_Z>0T003qAc)?@ZUqh*{?e?mol_y-2f=bHW>Zw3xHbk&Lp{E~xK$qrqw6qAwu>XHX;CDW$@fRyr7@JgOFG-GU+-88o6QaPW@y$p{XjqsSQD2*K?)N2rC~cPXy7f$3;{a-V7@DDM>xKPS58>pNhOV$cQqd{Qzppo!y+c}G2tD~`q@aDB&S-^?$3vG)@sduJO$J}^X0*V@(JMDK*0lRgM9QrFGOo!-jPN#H>G%QS>oJ{|$}wi)7fsX!zA?tF!LpvqlGJ@<=^hW2g&B{=wST#+FTf@^2^V@{EnjJcCxVSVv9>dDUd?=aT%3Xl0SF4WQZn9q(VQ#<3lx))(4IGPH7Stbfz2<_4d5WeRZGW6@q!Fr$v4{7sph2SzP(ub1B8@!{E$6=1Rd#IC)U?O)y%oX)5Qh25z&Jlq91))P<Ur|obmZ!4SOARLIHntlQu9&x(^i0Ks(N6+IPbFPiL+B?6T`Ek`HuW0!o@6fHLTlENJ6heX;9JPVEkRXO8jbOqa-w<Hn`cJiF{BfWDdLXWU_o=$wUkbbJy5<mMugw3j_A_Apf*n^m(6p4vst9ko^szGIG*<UfDg+eJVtx_0LtyMm$Q7tdAQX=jn6l4aI2BjfPnd_CW@ljd=kNtxDdMO_%?wAy-wT+#`m7bW}hR#MbA>p0^)n$_QiDV9~jI&u5geEeDFXbuoM=-AN^6^wXHAB|I+7{-9iJ%DJ6TUviHX%X5Ka#DW_iVuUn{xJ52y1cmEKEOSD_v!&QT3-*&1SZR3oYvHE8lqNwOTY&S&IOpPt1P$$b8Qd7D2)X6H*(mMPe;qz&$BQM<K2D${4bNg@YGrkhx<|oyQfkz;`Hbt0iU>NqVOl{rKOErbgTL}pU1{m)%k^agEwDS$`9ih)YGjp60Q!>9|MUK&DvA1qfW43qYh^4-R0EW@+9~9AEt@OshIZbZ!2+Yx|e{--oG64*Pv-ekx#tE9|{*G}zDYj!+vlxq!l)^)yzvDhbzfYmyYV#c-qhz!{!3rDshmaN@w}>{n%$wDKwxjJt**<v#@V6MkPfhnk>S-1u40Mp@(x)Dw{Ir;f6{#r{gUKng2|VTu=hoItx*P5p?;=Idd>1eH7=zky%E%zAJ<v9LI$}k6n{O>h%^HJabf;MG(`XRTZ`O1}%#}W*BG%riUA<-SDX4zit7JJdOGtM<c-B*RT&Qm`KS*5tCK=xi9};bJC*!=pQws)vAK~lDJb=>NrhlFs=~n2|;G+U(S@X^q#lI9_lqi`npnRo#4m;-qy5_2Jrhb9&Y0!TiM{+-Vy%<?#yZsUg&02;poXGpxzhUSoK0U|%z4dS4<22IpoG&hwY1O3}eJ5t#LP74wi>R3Wb;BEc>f%1mZ%0<Y`LM@Khri`{8iLKEe{6r4j1#DhmvIpewbzdu0R4?C*LnH3{CPq7N(F#$TFQpo@k0kcgj{w>Tj(o+@(8+mY;^b{CCbjf7E2Rx9!4Rm<wJa3{uO`Y@1;)1>V+g#xx|cyr8<y)jf?uMSGyRU;{rYWo!8P|L`uDQW?fiqKMatoeI2I<4#ihsLgEq#*Rjh&VsmOdsuqB6br%<kpv07BmJ8WYW<$wGL`_nHN)d7T0S8$Q#j5iKKCPFE8^#yR8!}A?igzd;N&--&m%gr6`~^NeevA}Am*T+xvC|SyN4eBzpn&lKWk4z7PD?zsORX9bG#`*IA&4v;LaBHlApt?L5*^}z_i%YBoa8OMkR-#L+e1h^g~#awG>Q-&s9_+~F8L~2CqCdU2=z-z2Z@Cb$c+%VNWW!X2eu-$LsP*ps(k2D&>?F~!C&sk8?T}mso<bDLEoe@JNJcLrgDM5tN3ye!j8*wArI)Q>Du^v>2n_;_|Fbv{Zj9QSR}m}bVn=)kL?l^a7=!Ozb%$<%5`aOCDboPD28c1ppc}${6f4<yOiPx?YI!`c6^E4$ag3&p>nAdpf}(H%0LKupu89z`9RtM1YMCEdMQ4r?q7Yo=(|vT@;bO&52aG0uvc;Y(ju*dY1|(AflMpAcbzLD+7U+xYZ79u_UGch>GR?a9YO#VF#a%x85aM1$5`w{wBw41ekeqiF{T;MQm`4O;LAT_U^2dh_zvNK;RXK`?1*4vjO&*GV}fB?Q4h&qHrX7T8bX(25D`th2@9Hx2FlJac32IjMp0qPM8{~F5KJkB8gW_h3<)FNMBdOj#U<xhgA>{G9akfFToG9=3#dbTHeKiBMalhsOlAA#M+&rno-HO>JojHvwVJupy-7vCg;HWkuKP(})SK*poFaWH&*?V2m1}oVPSV`TZ?4?I2Qe>P@$)iQLc9<(u84>Ocy%UQo$It6H7tuEAEAZAKRrW2vCgv4?>AeX6P10RgJj4xrlcbZq@>g)UV3}pa^jz2hhN<c$;`UsM6$zZh<}o^(f`0f)q#zIHNGu=TnW)RgcWK#pX=_B0}*c9%N<ucca2`YNLMuXB`(U3ws8lY?KhQ^JA^(~Nk!F?n)3UR0x3BM-lkG-(h^tHo7<Mwq*qGLW3CBhC;a~s7uSn8Fj}QE)@*u@^P>+E@m&keyMNL*`P|byaau;-Uf`wfyJ3|<i=^+$J6c8nS4d>Bn_3akGe$;Zgk%JeuG^OMXld0v_~qr1Jnoq8xuY(nQ*|0_Q`opD7gY8-xL@^thRqOrB;_T?`CLs4s8m?3Dp6Nh3@ak)p+FP9RAm)k&D_CSSP{_<)P-oru1U?5bFVIoO9s7E+`p;>V1l|F@g3W-dhdqIB5R_ry!^S#2@XQElf?Wd4x262A)*}{tDQSox_0(~Y6uZu==d-Hp#Uu>BxdjBEh5elS*~4B7oy!_$A@#?7iu+f*GQdQybGni*lp?@Y70l=s=TXJnYp7Jl&8Dq$0bUNDoEs#DN@CYJmm$LK%Kkq7HQJ9;?5O$#*V9zJ6e(!Ri0pfExow?v>LgSPN<uGYiZ?9UZwk|WR%A}tC2dME7x&m!+46OTr`o7`6Fpn{i~>db+DuNKAWBEB$99HobJvuM3l?xTu#Mz$oir*SJEVv`H^LllI}-d)Tb<sTCC?T3o1fg^ch)fv$v+Ty}_p+)!ZQq)xj~tt;u|hNOq4D&gY(`Xce5B-nO%CX4@iu>_C9jqWiH|Ih-=Q9&ye%@r++{8hoY|?}E6Rv2%Xl;FU!5EM<{ooM$|a(DoKajv8L9TCsbF2AOhdM>(t7D|N}h8~y1xceKa!r`S=lb?-QgtXnc_VWj<JyOKJirDb=wEhm?8?>KhRDvAJPOMk9A2&X<}BgPlwOx>Y8j@DEi(@OR&8ApvXm39{K=W<#^hwpeB-b3AmR^{Z5^B&(0`w<6C^W4gn-8-&o?&LZ2AWL6bCwHhFSP{|vYWPbF`zexRM{gXtlb#u$Gjq9eVau#|Zckp*JsCFo^XGpgQ?CR",
 "0|安全出口": "c-nnhTejS)4xErr7UIoVvNHc^+^Uk~c6%rHqqCuGkkDH=zkmO>U&YRz`}(i^YNOUR{#;*R-LsgmVYS=(7xq{@Rv)GP0L`WetaYteK2JRY@u$xf;9lhj9ILeX1c4PBtL5s_C$Tn0??I+C&;~Z!tUIu}`zE$et3kPs-W;221r1w$X}>*&9btX9-n(PAs|%;^V(o=lxAV2O{DKH)t4|uh#_4T6c>y*dZM`>Z>xs46bl%oy?THQNFJ*9JPhk<P=kzbJii*`13aH8ASZmwgl~3AjkNs5i-?0Cj$^FA}5-h)ZX=hQ2W%XmuPvx8IA6RW=^ch&KN75eHB%s!s1hLvaC$LeEm_D|PleG>J*Ecq>M#9G7XJB)SLf^9`wAwIYb(h(`u`;`j`#mdUrHs;t<#t^hLm#W>d$86)45Dv-44chmiW9EpItHI-NKz1VkN3_h)uD0POQ1h6_s`vS(Ae~me}M)|C@sOZwY(fiDA=9{XBD`tojBjBwuit`js;jwUG)u`ZJWOQwmGv_R&zr0rf!ghIZJ))`2y><((gAhmdO^Fd1%#YnKg`iq;9N~qd?L+3@TW{n&aUP0&Bt20Hf|34G}5CzD7SD+iojcWm=v8#1Nz6JZm!Q`~d5j&d{8t)c|oIr`;P&GQhIpJP1nj4L)Rq<#9+D&Iu9YwKh`j{ifbev6qIHd)ym@lhn}qu~=Tl+Civ8G_SK8JZ+5^_^`R|f$y*2ml@Ap&CUx0kNIAD#j;t$1#a(IEu!_q%T}wiYi&c&--$u@#QHufWCls^{q5a1hA6PZ`WIu$P&_JdkEGiof}fL80QYr$2cL;})$NUq?HLOOQ)ggvduAIArXAR_AsR53)xWVv4E@OTFBlSG3)S^m6jd5BSJ+aYrqI~h3PJTbs!|vZlfk^5ZR>nv9T};bmO=oQ@dyz^6lS&WuyykRd+4>#DTUkVFOY_X@Vf#X9M&Hw4%Y)L(mKXC%G`nWwF3lq?gCaK-F>5D52?U67><pjBri(f-|3IO>iEGGi;DH*1b;;ly~a#h<E*H`p6Fp{2owc|qpKozcvwPQ87I(z<kdXouW^2$jYgImfSV}zkoZzGr<FOP64;jLEKu@SeIQ>ibe|Vm_HGfg9y^qQ3{c<H5V?1;7h@mrd4_^;Za>ajHpJB4vH@dz+FOoo{eSeSpNcf-@$iYlmb#~`r`~a{h}=&bv0ftbKdtG3J}i%pQP0arLCnf{+w+65hv`2K@e}>_sET4_j5k;&-gOZ5c`|@^6-5#KQsCy6KoBu$yg@|c@>w1M9QFCMBoyTt2%`8%mIiZ|Ku>b?Ce&wTzd@AY3cAnbpxEn+4r+cx%oj%=@WDHtT7RDs#=6!^9H{48?JvP0y?SPV$$J){bC-Si;+^t|;S3^!!lYSni9}qc;`^L+W*F%>x~luLM;^z}N%2K6UXsi_y(+N6lvWxT>v*LM)IqV~LJwhLyu&uy9TJ9v$ZhGQ2w!0uy{FBCv!QGN6^{fFYD?=PjTbX2g0*_CSD;%5+0L7llD>h*#f$Wg8Y9lw4wKCF^3GAV_j^d_C-%e(TSBKIYFZYXO)f`?jj$6o2$fDHcs5sQtp&+fAUeI0kqGs~bPuTI6Nymc$Y9#KLzb0wWNxtJD5*-p(V}KJI~OB+OJ^v^kSl{WyHRn83MH)#MTlE4ih-T(50lv5HMUkx$_R;htLQ)>RO8Jyhg(rY6;s17!FP2}0m&qE5Sy2$SQO78&5gjk-L9>t!EN+JCgu@BPJM$9m)s~|;^?<956gT>c%p%;Z;rw;4X0>wlqZ6&pno|yz_qK#ht-RpnqZACY~%bZK$ar13|R0D_H$HNScBW&AgY@sbAcOKfKbYon@#MV)Egb1APVo+0<5f0r82ajxg6<15yH-lpaT%Jg&{RqY>8T{$}ElLU%ZGOXL}=jON07s`wN1LI1NCkYyxD1A{8Xl_g%+FRZs9%D%V2J-|8n7)bZ=fP@de}CIzlxr4cGWU`JRx-rAv$s)<74-8;*@ERV<x@5!^*b>cuM7|})uov1w%MJcwu%h=3<sdG7>a-)4LfyJqJ!Kgbexn+CmrA0?}TVIlw(=kN^XAC4!hQM!bm2Bw3J2LK^lD)6GkluDG0Xd<2$$~?)6!>5Y_U;cSN{KUMdON$TU*M1$is<EKA_g;gm~bSo+$Mb^#f$jvJ1`Q5p`wKMHnr7}$E`909RZ@T+sX3U099~5x9_wN&8jy8=;56b`jVBFiTK(AMZ^m72CMSUA5B^rfubMZ7MFmqx`_1$<x|vhYu(WaEl4!bw`B3^f-$+y*Xlc@1(%4*6QN<HF`|j<!)@u|mc|P@x1~AK|C!CAxN1~RY>RrfM8}%}))b)3(Zzfe=;+;zhL)dveR9jkM-bD)-5(&#Gg^C;xPHwgUJ-W3n^aswDWNs*N{LQbo%cHxrk<yT!Y#^KNFmjTFyIG+ZLOApb)t)lHU?IkA&b{|POUKuq@U_$jVSDN=DV=U68yGPf*QKO5-98>Z4rrCUGJ9^HoQUY@rw3c%pxPIjYRscH4Twr(EH6b-k}|~c`{zZxZCg?Sx$!LWljek(UW=99?CVyI5l-$qb_>#gTQ58yFEZ8;^kMfNPsKD06L!Tojns!#s)Qu1bLm4AVsczf1Hx>VnQ9=uYk`TwMWRU8r$j@Xlx|cYdON%+3Q6JrgiQhmMoz_O8;eSUHcyxa{Q;>K%Vov*uR1IYC3ecRo~cLN;hB!`6$8Vmjqz^@n)3ppCdlNk1!s~d3|K{MTiw<+b@njs$dDj;^a$d0MX~w`lVjovM>Lv;D!M7H_G5TFaO3cFHlq{0A%BmxS<i&LaZJyyCg3ZOhCB=Brwt9i#w5d{<RpIHs@jlpjtkguggDIZ2Y}c>A*Qr>Q)YsPcc*p(ywt*p!I4Oy>ndH4}a&i^cOBwFRob^M%xzy<Y-^V_XCCEBM{-{VhG2v%YtL`-MCam0N?7)E(Af2$;~Vm99w!r>>KBr+zFNlr_tve6b-1tJ73__dMUZ}aiP(XYC2H7L-yd$Kowq)dRy@q`1JTP?tp#C4ss}F8sh0FmkJH!3O*nYND!Q9h^Ka`RzoP@1MW)*EK7zEDjtYQKoG202RooWoL@30ehUvI&R}Cbn8Z^Q{JM%pZo>mr420SxTWvTH9`F=|`lYY~2jc@$BLpgvZ<!ZbEZv?QstSrx?n9-x>!l_Ie>o#<yt?gD!a;?FyrfKvq=mv+=>mUO@!=wb8HeRscIoC65djZ$=SK+kvtzS<sdz%o!~JILJ7PGvY?s&p%Vc->+hPc#T$kEbLj975qN?EoGRggyABd-Emx3Ij9S6eMjt|e&iODaaaw!#@aq$6pAOty(UsR8LAn5>ttVj*DDj!t0FZjJ!--Y6n)xqR?2$d3rzKYA28fhg|<NDC2GL7t>b&iN=MjS4zP6%oK^5>$yY4f5E8G->NFkVTcfyK{f^u<m@GmePpyD6d!KLnabDd>zr(C;wN7GFYq26sUBf}fln9&Ge+eGf1O7={&<k-YBbosX#|bUp?V?TI&`L6g$3v(t+iMuVYIyD(&;E;028rjSC3I4^jHfDvyZZfKqSl2<lp`0>nV9F3fDL}WQH*d5Zd=`trRa_;A2DBCwZ?m!Lb*<z5zbN@uG(af37&0X|WlpKq5olo+j+@uG@6v<O@PN(6iT)K;Va?hRg=E@mt5dFdx-<mlR;)$SfL_`!ot25YYU8n9SVQCEU2qheTdWL|4A_%{Jzu9t~cG>qjaE4f83Od?>J1Mk@mfoH>pZLjl(AHrM_U+;m!Ojr-Owk-wHe?10$_~5&MSjIk^f(ftb#N<Qf?M;mgAaJPZBKU`?VL4Q`QpCXb6=vO_{gh#U)%3pPR`)^809X?mXwsAk2`QDr@+%x%1u(@h;nn?Qk%3&@p;T8q3Fa<i=yIk5e0gyWX7CL>v4LtK_WhDA$hk?+9scSm?uun=;{Sl>b4tN8PrJHuB@Y_2XKTy7PF}l5j~@4G<ryS0QYs>azAQXIS+PuxhId?r+dyQOUYD~2Fnx{E{X-b9I7~9^?HWI5NjmGCCB+(MGJO8r-t%DH4Zd}5fRl;*b}x?r4=8|oIzXsj}ui=LZ^Q@q8Y0u6;n>VIxo%{<Wh0|suX|@>T<+qEXV3S8_tWgiJtlL=guc62+>R&^Ct?MCDkFK84IhOGiVy!3w|mH;a{lvFaJ!yuj-Xm;PMg?>xe9uE_N59*<!_qbzT>0G;-FsJE?dTN_nx`)H>vririBbcQq<AXXJzYbeH_Nw3ECF964w5RM8?$Sphmwr|z@GJ*it!=ZG|8#?i<bHA#&sPT*gci|bFLku%AJve~zkR?cKqI)8FTe%!JecgJ(ZI<!F;;ipW3e^H%6E6RVoYpH`3z1P{STqluyQ|okgt|6jWUgz>%e1@p6o#x6txy$_UvbmGaM_QDpG>u%W=gtc<LS3{OX>7B$rnbGnrybRtAqv&OHp8{acnnW=ixkf19;K)iteal8vutMBB6_SqfYhS%u~s?kGCUu#&p7dn*R~Bd(~4I?9L<<HJy7sWqWvs+5ohdY+>cQ97J7~fUW{6?dxip;d}>BMtI8`?$-wy^zWhIJa72D`M$XnfV>7aD&M1YE`jhTT%8Z(p-d(rsT*f_P+eNL&0}w6!xy~S*@|2F~U-UCohq5?oQ+Z4y>9?dGHTG1RS@@sxY2h6{<7s#fRTmnSlQZ^vd^_|<9DAC_R*vkRaa40A%b^8X+R{2XL+-$ch|X8TURvl+o*Xk;<H(uhO#hr2%M}Y-M#Xbm@|teR(9xei{{vnKuXX",
 "0|崇": "c-nPWZIUD_2)vN<LO?;!va$ES#!C{d>F$~R(NR{G9|<I2|M~OhtN+(cR!Hmr>5Ojvw<V~v4;lXi_t3Q-P<j9~89wgJvAfR%bMv@hNVfz>sGsH5XP-YXJ)rev^Mayd)j8elf_)3Q@43hL1Sgj0vs|VpXv_S2&+wff2wyAnbmvU0=$HHIQ<b24oITaebrCe_a;;o3FX%ZlF^er9n8R;p$1PD<Y@1P-^+7B-+Ipo^77p&GQ^PK1MaCkgTnr9uH*z1?bs4dt<=WBjQt^n2V3&Qcp>)C%tTfFv<|np5qT;8^4z^+4Yxs!G<?mF!u`4_%RI!cx1A{}|_QjS_V7B0)gMkgtoepOmY#u3vLXj0WY`p9zIC>DAbF6tmsH%?fbw&4Nk;z;l=bUXT{U8>-+reV#Ahr?hgAMP*Mue3g;Qq~}9&U$rU(?bQoTMa^m^pJwcG%Trha;#W<lv<@Vs5V8Qtl$>(4E#vbic_5(po!C$l?Jtn9q+Tl)v_x`3i1DJPNdv5+=KEC5Cjq2{}eAZV5feO-R%gx>i*8er5_|ApJWAz(%CY`T{1OpoP1?ukJ|yWpBrntB{*-j1rYSuICiokqEz|0C%2Q(%rIHwtix-tMj1gVn0BXr9)}2lW+r7;*b}Uiy=2(jeNzfH(u6CheG1zjP$O}@y6vP42;)%xY7<AtY9~+4F59u2tSHdKvG|cP8;hJtrBuYh4i8u3<BJbC?UK-R8e*B-04w%MDq1@=Pt)7g_>Tyh`6jX7bW&ELwDL1=d|H*QPlNK)V_rT?%Rdvlt(p!`s&5Z@%eJt$miN2jksu_2G!h<rE#rbYx#O9G9|%Y#2iU_%iBKY&TjkUI#Rtz$=Ii?KG@^#>>>lz{2jCI2RX_zRO2Wp<~(tqfvVcR-o@~MC_f%|`9SY0a1Fa>1bP6$oek=p46yI(L4xv${<8k-*Q36EW%c!|0o(z#)ZT2Zi^mx2#VK#RUeycno~WVKAe+xz%QR0^QSq)uP?wSML<6&LVVZ7HY7lsSy;dg5G;lY%WV^45^61|vGV;hFcY5wqx=J``QvKL~THAwj6^&?I>56uWRJNA*spnpv#Z&c&2c5#CmSc48B_2}s5)Iu}l>}3tQ6R2H_NkV<y7{RT8-XQJl%%K6Bkzv;^7>JXAm*h%JdHBoRW8}M4~mwucRS6gUqjIvbrg!r%+2z-a8Ej@oST76T(-t1xMEqnt<R&@c6~eQS5^<mHXo;LgXrX~8S}9HIR<x)P0Y?E;Lss7x4jYn0I`@iy}P))f$H^o$k$IcK>xtfhK_(=PO7(PWxk+aV06CW5<6#`96FwjnFESwA=9{6F?BZKbthk}QE<3?=UWZ2ITAvcjHt}55WXdiBv9*fRqoca9KhXR?zsgDalUcbTfT8f9^RAEZuwyz&if3(a@8;ikD@PVErO;ayn-UaIZA}za+HYj+ssiSWCvWqRm)azO>4_W&dS+x*9|{!=mER8okKkF#tY0^4bk8IptJGM6mmH~aDumd<IozKF>@}TR-5I%(pH7R8VRwlma}(~<=ZUx*IOEphLrokvDF9==AFom8s$`uQV#_+Z7CCN#^-9gB>@oS)7ogM7Py*EZ_rH6lZNukdJfOS!Ms!82~Tkd;ZDU{qEMRDP(~^$-Rg8Q=#HdU!2u=Q)`eGDj)+jxmSIYtFgTilgAGOx<PN#hnHjZi$e{_Zk}-lJHALCn2u3c(-xqvfgN7Z+IH_dtaeVSXlR%k^j3wfMe@aAi!fp%>AP}Rx@B}jsQEoA(*y28oixO`UI~|`H#vo%vfL8R(+Dw;Rjv9>K5=kqcvxfMa3cF#S(wCYVn2B&b><k=~r)0{*S*&V~ghBc+c)LZfA)feWQ>f#Kw?w6(S@QylCrH!~Wc&=Hr9-^DkuE3=rZ&gJD>)@M#&M-1_+L0vF&_7%r*bi#SWrV~uQzT22*z>;Y=sZXGXX_oS3^rd>abKoh=}Yus!O%?Qr(C%jD}l54L6>Rl|BD#H<k<#LkXc^pd8@*zXk|O9k~ks(C~rn5D>IRi9(_HKqV&x(-t!dNl32%fW=-1^cto2R*4LkTtCT@RnJcfX{wOU-dV#(i8BXTNqH-RXt$s6R^b~rhcdUAW2L;T6q<|v{{0_7*WRW",
 "0|平": "c-nQ9TXG{Y2t_wUQoNDYlFI(KF&EVBX}e~=ES&~%1qlEA{O~ucGZ*o<2`~3w0@L`|FJqO%bn7q^;qqp@(&{kFee5_^eX<N+w`=Siq@{9)FdZ2woN<_MDILZk2KLo3bL~&KAZ$Iozgooh^^DTY+^rsJ-q@{roL6jlUT?y1SUvMFf-2-Kfq-nPEB*(Wt@Ki<wHM0=G|9zlphLg~JtiB>DRr}gn+@EdZ>$4`M&`?V)uFys{T0Y+9a<KCYg!w%9hz18CjY-wEA-AO=*pr=WZno7CX`t$d$}*JJ@nNd$Ze<OgQdr@L*XSah)W%a(*1?q&`&{6_|pDL{W~<NaDU54Coj|Aa`(?P|Dzt`d-~&5w+WJ&&-zXeqrlHbcs$Oxj=2qSxr%jnp+>ispxf>Tpy<7cEXq>X3y|7r6WTTJDu|Y^k)2!gdQ_5}tD8`u@qTHtZSA&HP9)<BWUkYiT9^v^Tt}Bz9k#FeAUl@!%#e+XpDSV%tQ?KD%MKFMVBSeo*u_$OT+vy%uMmu5Mj#&lRcLgCobxax;+id|o#&};`vv<^B{iB#Dih|@S%Nyvtk5LcG%1%LVUjiw!7p}~n;!#=%eHOWUt!alMe&OrmZ5}6G-~=6yUs@#erdV{)Hg++5HhyC+$2!Zrfmo7?y;7Fc(Y8}M@%H4Bc>O63IEOza@f0BZc3(TwM9y;&nT(SRw^20OfF<??XcL`_0kBBc4#9=Z(lqR%t7mT_zIgDaY<P8R|?7#A3<|602XH{h&PT1g2Njb<Cmt=x~X>~5MPnu4vpE~ANp`03(`IT{}=dReJLO`wf21kw$RoBfE>A6Czoi(ZU<V_N1|`$+OTbp$tQ}K$K2<<X<J+r*PU*KVV^h6+~)!Q{{8`e`;cb",
 "0|思": "c-nPVTb3j%2;7kO9*~E!mOj1zZA<`KmDN3yKWRoP1Q4QMUtje9Tx-c37`O@B_b6<W?8IWvr3VYz3{0kYaATWEB{4N;Y0S2+RhW?P#$<-?!g%vpOETxdw0!&rkR{?Lrn2O@HZhMW@pO`4@Fsh*NpQ#3S+o)9UA}im=dt|-X~;7TPmo+>?vKSJ@>qPF5C!=M8;pp>EiUnels3w`=M8ZhX`@7XSz-e3LMd!Mv-XJzh1$Wkty2bf*~bxFJ?r)4^e8OhrJwbOH;+5*=;WCTLjFxFl@_W$Ku*Iq7+DePU*KzbGE?0j6Cc=P9?Chz{((K6yy>Vj#Sf6g=_i}NVXwsxHh12W^n2Qy%wMpF3ncTD6s1);Nfa_GMNEXU-+DBwN>3M#tEt5yt5B@ct3QJT66C$+%YeAA@&&>YSALVQUrH8`@5{hq&@L2(_d9p1YTKQ<ZaUE?_AUyH?L%j-@J4Zp7}?^BBK5&d*J$5(jqRXLa~{6344q)Swqm24xoHk6KK+IAi4D)*7nMcD3~3a8%>|*3&6oN*C~Ud^LM`m<r0u${1>2ZZ-YD4hq6_=w7qb`Ir8=m(bTLuNqsrKEASI37-e?GB(%`GhV#jL-n?j!5X4z1&;v}fEH@2rqubxV~WeDkrv>)_?yXmtxbgtd^I-Q%rsI^5{e_MAqHjXv<ScEKkF}B|7Q-poF%$6W8x}aLGp3sIL&|s-%PK(fE(&p;r6X~NS$&#{cK>)Lp3~+0bffV?2OBU#B9r2-gt?7*_5_9vuVo6(7xtrxJv+2z1<TGVfQ+X{rNv4I=ck~EA4l5j3M|hxh96>_S?H|e1TXtO*ztl+B2D^<i&c%I=Qd@<nz@R~Y?K6gjPTzCuWMvz~)4E4Fx8GA7hjWWo(5mjCvZ0(0PFdTHM$nA{z2+>}@I%Sj{45U~JNxvc*{dIoj_U{k`h^|^eO3Qf9XQ4;Q)>AhRbGyP-NzX|-Z=D2t|$S5ljylvR$U9#f(|T~p?T(y^bAP%uv~_Hgddv5*aujbT@XzdX@L#zA;%kB)K!3KKy>NMZJ<N!G`oG^PE%sZH@*_}e2=;qKz%vadl|kg%^Il0DB-)}J?a=vh(@&$mytgxhk$r^)(&aUADMFTF_Dy<u!iuc-H*r+WGTw#$gdn~45Lx^1mlrE=tLG{=5W%$(b4fDZt9dGyK+1v#G|?n&yhcp0<wXx8b+q3MtejLumCB@e>6fzH619~W2_=gW6P+<kH0x5t>ad-c<eI7Ijk+afXYF!3~0_>K5)e>q33&_A(qc}0sHA?9v8@d(t*g6PNi$0TO|Xuorz?nRUoKtl^c<gjL47hfeQfFnU+85qXJ(e_8mtK@SPTQVB^fRh`Sby*I|~Bw;#Oc>LD(TIVXh!h=!&YbmqKFHlw^P<n9?ratVLT9%x38)A3!AAU{Y|-I}q*^Gi>v;tX{x8>=G(+2l-}f+Ue~DB*pw0hF5%*no!2W(1j3y)5PLwJG3Edne!sM}Mn=;^LgOJ&J|Ol-dK#N|HzsBPHb*5DJmT&>`~2YzjEKO5O{v_6r0d<p3D9(d0}i=<n}8VbH>4",
 "0|慕": "c-n1PTasld2;7j<Au6D2>FE7$W0FM9eN=r^T+O3`kUXrvfB*j1|A?-+z4bp+%;x#m0vy}Ad|^}e=#!w!kqa(8o7mpVFXnwMo;bw1eSyQ=&#v7A+X8g)F-neVSAuhQe-zqt6I|;qd^G>Wc8bw`rWdGNPk>98?*eUm+;PmgwZJZ``wwt<%30QDVberY4pu(kKJune|I@e6xxOINl%d|uFQ(?H;T-*3Y;C;?QY-|lK2z!og7j&r987#MH>a`m*p&*b(|a#PhFf?0fM#EsmMYr=gTM8|Nx*RM)^~5dVUOEm?=oul@FQfHt@X~MtHB51-ZcIdgYlLYHo0{zv%2h_IvRD-IX-PSv2k0OxR3dbfze#2+fQNM2Wh^r^2@Vts=TnbxOrIdJ6O9DRE7ht^5SV9y6#=XR)Jl~mq+n;Mt_1Tc}1AQ<`X3=x34wTzQSn^Q@<-aSRkXtsLQA*>t}!rL<M11vDcTcLv*U>%@88TBvBQxs^Zzr>>CC5`<135yYdPAs!DXhot1f@mtPbl96!)=Tnk-35OPHAobf{%j-CEPvjZoTYizF{;Fzlm%^=fG83!@657!E0^-_0Z35ChQEuN&9`w{ah*SB!gO5=`!1(khQT!-j_fU5u!+e!rv;;YEv%iwalw7Y*0?)?Ta6u9gQl+lOfc7*4+fwvT%&a1j-Aj5BKc*?Q9G9Q5$E8Q&!q?;NBVt=Ia0!GQr7q})@!j5)@Pm3VsLOU~$giq)3G*cv*1Yh>to_hz3o%|ErUsLe`ePyNM;N-ocBEOBVdyfqQ&o6Ka?)X8Ga77e^4>pD3s5~FMd&i2Qxq0~qnJGmsYm4`xPamS+A<}Kmv45c2;ei`^UPY?UGm|qNq}!JsP`)l-Ast5Cb?gfqg47`wg#Qza(vw*DEiu)(@51Th+7oqYM&^N6%x|98adspg<l<wquze!$;1WmV6N4uajh}nbhuF6agz~vmy~>38=kYC4qO)Gf?$?bmWbZOy$8)PGVnpp?6}ocH5&r@QIv0E2%*fmj^e!bpGhzOI)FHTn8q~X2h>vjX;062J%CTAA9!tD~kICM*chsQyEeH-={ZplPcTxM*yFH#QbPVhI!GV`azRCh(?a)EK=gC%N^wnw5UoqU{$KGGCzV|twTYrOQw1{6j-!XVBGvL&yp7$nOM^6+%qECUu4QUIo?y;K;q_513kiKiJX{8-BNL7e%U$;zo$SS?i1A=6Jo3L`(7(CR>_~dTs>&Rk6-5-6?=G_7}4*IA<kx3{05ncMZ*?q97dRI5Hj$2w`z#lVXx*Jk;9=gw#YH&aq9=Q-Gb{ngH1AUIDI0>TUrW|yXH_ag$XTL?v&y9YF*|%Q0R;bI8OU4Yo8;8h#SsP%y+nJ?PdGk51=HLoi+;nObxSKimIy1GrtqdFWCFxQJW2#!A5lS#ls$3|Zl$WT_R%sJ0;HUD5-k?FFrS*gXlO!tys*jeNyF{<t9wJ@Tqg(!oR&Rn{)=uUAjl6IRu2wGybeyZMYo&-6isFLQ{v0dG>j@%`x`gB4bG<6nT=bv<)kVg4DF%ZAS@f}1pC*;pycX}(cD*74*}i%nQKZ52*fbdb>0MW{02OQ4XG<DrXju7pXwSkJ$?M6|9np|$(Shu`M07awqEAzd(u=k_&qV=$Jd9V96qkOu9Tr1w`Um(go=Dc4g=CYayRq3=O<TCn+i0;{y&(gz%Aub^j?%~@yGe`R(Y*11(;R2T2HOp@9AfXzA&!R-zHD$D4&}QP2U3VZSV#~=AP9uNpaodl1PNN$@SukQuJ|*q41D5`D+A~E^_;Q-;jA|zIg3>@zIRGEjo;bA5TBUI;Vkxf%|N1D?T>Vv#8Q$v?$QNbO(f-EhKHiC6rm-DnV3k>9Gj+Xs4H(x8-T>9olQu~9BIwmV-yHyun!T=7FMpf0X0M-MbH7^J?ClsKJygVZ9^W@T#f>v4bVwr6bQe?C=i|!dQhLZ84{Mm{p1S#h`Z!{TiAsMhm~7eA&h#5_=;oVJm>_Rx&yJsQrLjfDAv%&#xnfGOFKw}ZlUpk0AOk3>r6X-8_kO_#Vm)~@YG>tLFa%EZ1Mu~#@s-sgmWgPt(k7Rv(S6i3~zs$lNCKja%Zpr>|h}gp@9Ighhzhx!VPWnW~k&074(tVj6;~cLlQzQc7X-x0(mUX#|OR~0O7R7of>9>XpQA)+~9w{V(=TY&;rhaml*fKDjZEeu3!QztMsFW+2aZ{M2vLQEHsPNsk_drD`%%6R+w)QPeE8l1{UK(EC4iuNHLrtoI_kDZV;033zO#%F6oUO9w3;Q|5N~D@quO!$XgN?MmWJ1YCj^<pmUN888F%zVFu07dS+OO0xZ(+AvodrCb^PE&OKT)JS=iGxfys53Q*oSjo-VKE`j7MR^f#%BeO#AKQv%G2HvT8X~v+4*#<#o<Adoe{5H1Y5Q416WCtoCHBmm25^@g(9K;I9MQ#oJHkOuHup3_y2vx){doI)}q!mUuAVfU7p7@=2i0zp1TtLu>(%@#~W@dW$0{%)K20wyLycvj(Q6LQ4;FjH4$b{rL6(t{ui?aBg>u6sxI+)!rtG)5vfZK-+Rt7;t2OWTrW6Ii@EF(cZvmNXU+EdLKZLOI{;*vo4Ed)mFks2{V(W=?WZ?>Or^O<>!0^uxhNZ~&~#o}7=otGpYQds_QdvKU}VnwpdA@b(RA-Wv2G)xJIMSNhd3JBc*gAc!GyEu%@6q%p5ibTQxS{Tn|>j|;ADYN^bU?%J^zh=S+j;+iR9>0x`npnGX$kNIpH=d9iRs3eZCG=FVFev0^KIqT?m_)=z;8q03H%$Kh`yW2p5<3",
 "0|教   室": "c-nPZ2XY*_lD$yP4|sEyiMjtZ_L<D;CZ&y#NZ>V0dV}V_|NdM4H|H$#`KSD^%r@8h?;*C%p2J|htr<MM)EZ#hSKunUm1eM%(*^Fn&g}w6$3)<1wHxbq-fe8*r~vnh%WtbCDC&K0Uw+p-OIW+>4q%lZ&lX_4eH$EWjqBZGpIEsXCP8{H*Wejvnx8%Qm;!4XdC{n+%-lYEeSp<@+c5?rhp<&zuO@QbaxSo1R^P)|xgDa!x>I%yX8O6_JF#U3gLOAyqwd^$_Pty8-Z2B)v#%-a)RY+L8&?<<cjAtFPZu`E*+I){&F7VSTc}_{4#Ys<@ZJMOF40oPoYv_YeTA?~JE6aIR-IbdTkE!n-C!p=a6{<6WbZyNiKz{i6Aa&?dtZnOt-VTq4N?m^uL7=!)w@pp)*P{2WnSOdhLx_|Tgh%+P;kvFhC~n9VHjeDbv0oy%;0RDv3@~qoil%Ko%cXS-&X+JBdj1P`NooB?QQ3qF<x<|sY?L>+vSe&Q+9x0bU!grytEG1jLY)8W@Dj8-f-jHyVjN2Pm&Bw1_VnB1Db30X7?ymufZ`%jIE%A6VFpfOS_|;Frd+@B;VmUAwE#j3Tf#R3<Xv|jn?h6TkwWuIuCBMYuMDr4${}*ywiL4tq3l}D!nt#tGl0{w7mR&V=(3#G|zCrS!=uAJ6HD|14bZ~H@IEMZyW>|twVHq*X>2}+Ts}r*>@Xc5gLE7dMS;>?DvQ^z2!Q^Pgx&qD6lz2G90e#TsPa5RgKf@OR^D!<Moq?I%*Avoc(s+`WLK0*4@#tg5v)NdUpcbaP<8ft3#$&VO%SqGMfBsBj()1s@?nU(Z^4$^>f<%xfgQV<@~&&L3I86B<0l@Fa*HUzcouX5Te(&1u$In-p+4JKIJOxRoG~n*#|`6jZgrPc0mxKxu<WGUYy_<RA+!4R|#ZrOLHy=G=G3hpWcp;5W)09Q_UB(xnD3G^NXY}@IyQ#P)yPnh*)%It{gXl+h%kzhy=RBb<RkzuiJiukaRn_9m&n$+))~UH#mgBF~i=!NIJ;6_c!r>1A8gA2J!3G)_#Ks3b`;T8n+eihL<AG8-&*CF*q|`f50wf#dZ+f4MMFUq;?TA1<C+|^}5Om5T+6t3JJUY0$Gi?EPA&C#9;rt2;dEAz7&07FX`M2tGPdz<TaDk%C|T`5F%(?^O4)fw*Lygy1@3Pr2Y$peqL2tzvLX1&ksYO1J-VeUX%F&rg44mPAgPqpJo5B*B=C>Wn+vYFud(eGDO#^E;2jnw{-%YI3e^l&rGzFK%u?$TssTQ&c=iqpu}x+!4Ygt2>U9MF<u|O=4^H5+SQy(*L3Ag5QXYg-G=;kV*jiQaa92pp((GbsI*-1Oe>1CBF($1fLQJ;0>lKB5U9iIO<pJEsxk#W^$Tnbqg;sq?hM~hPbBwPVGM>hlJ;4TcNgT>;2nWaIsON@Cvvbt{JzOLDxIy6jQXX=JxleMvTc<31m`N+-7Ctzksu1YBM^mb3Lft10;Bbo7O@}$6>Z43b0<a6o6<jw?B2ZSMnMlFLt9`F*=eXs?Ss4}h-jzk2Ci0v_zig%rO%C;Ic|quP{Sy>)35?W_*FV8d)vAHq1TnAA`~wB8t!SMM%RLXG7_yU1pZN{Fn17o3L84NLT%j;32LcQUF$)3dH*V|9Z|aHx`9qhhN!d{V1p(2qQWNe71NI1?$lXQ_9~(O`KnlSz+Ai9KhRC(^@xGXUISYTg(CMCC%<pEJ20I!!$pz01Em8w3L};EL<d^UZP(u?l?q;~TUIn1AB)6Fw}^=GHE&xgXvD;YJ0-vUB0y^`E8`3Zw-1LD#FLVeMKY$N@HV7F1^9oy0(Uvd8bI^|#lnTD+b~tp+<l$yM^Uj)6h`be_w6W%BEduvfn>4+g=r$jy8A@|)B=@FxO*NERMa2QwS>04!n}|-S&{ul2aG1#d>D1u_g%1I8|Xp^3s*oZTdg1%9RhXSR(8qy<{O>pFf9i-)l3vg+2sVcwHKWhFUxnUm?&iCVrclK!XQj1l1tt7gEk*4t^R?I;ntg|+Hj*tA9=3pW}!QTqpXGI#^#R@8EY#Vq7&$hq*0^EG`hlasQ8JJG11!6NIJ@;IAPz{o_dQ~>rF5<^0Mvp)SIXqN}+I;JOOmsD^Mf#G!k?F)6!Wuoa@Y06(G~h&e(zO^-3Ly)|C{T&DA&2sTT&J=nwK-M3-$1;r#WdE^t}>LvL@LV$&IZqv|l&okoJO?E#*BQ#vwxgQul%%B(vA2?jHdg+E8NP?_Y?+gi=FnTLRuJ*qE5em*Hk*lBS+I^3NL%tio72S=qGkxG03!cR{UkS})>ETD0`?t1KOK*vd6gC(0TSZN=xU!J%Od}okF)sHL^Jd_M@AM`Elh=Sp1MeH-j&VY>kU<Jd)Yli6(uZn;&GJG)hZ7sLg<Er>=TzD0n{YF26yq!U0yjHG`A<^@x1ycl*ZK|>JIrYO<KPz*`7mAFUMIT=wSGHbYH>ka=v>i%8`1pvRIKZ|uGy6^+X7H2!LF(L*soTo}y5T+jii#5WP3j}v3<;~2_M%aXBY(R_CaMDE`>9YFbf0*)WLc4-o#O^rR!X)jQs@OS^W@DJhaXrcQ+j<|El-3qtMWpN{x0lDReE{abtXf&8nKDsCBF&wsRsb0mOkHfKF1#*%&hx$wcbp+s5h>wDV9TT;Zw|^;?z$JruWv72LZeI-GU0pYmku*GO+(9NY9|D_V+2|8)Q263(QCBYs3p9Z1twnRcJmx>!Z_^Ht2Y8tGBviv857v)!dG#DY>=%n%qXH-6}#0YU$7BquLHh?=_4Le)T4{KZGM}9aY-UPF62S{PFns#m#N+bI*rwoVSC;zkm=aEG)M(KK%yy-l?~o4!^0dx7l7Ao8v6%Xv%tQ>;3iC4|wWZdL2d)ztk~t<VA2FHx#Gz^IB{4C>wQG`%V1cK-zcjFDM8Seruy_x%zCMA_#sYCc7*r(-2Sp1B8N_A4|im)!%l%s^%-GKo(>_2>Jp)q%(;v^sK+YioCCvRf=Q1RSLuzg7cfC3Iwz(+af+$J$*pX)Zg7<NU*Z|-m_4PS?Q6IR3pXH>}v_%wEqqKSXYfS@*6~YZMImX;Y_qB$d^|lRwbQh&mS)NLZ7(7YH6?dPUlmD@q3SMY_Hs#O)0|DC_AaCYYl^|<@Uy0?dVoMdPwLEcz5P2|2Mec+xK@2MLPDEN1Jb*S@rNKL1FpylJ(8tv*?ciUgN8~??}%Y4{7)Q#43CK=F~A?ZcwP5;mq?Ta7bKt=Qnd7P#JOEk^)A-8a+#!b-rqxe$s<7XMHV;k3zp&mWpH^X;KeBSzA$Nf1><i?hg_=Lx~$1<h(>#jK=#6G?rnvHrp&JvzDzcvdEh=-r%?Sbf=YblzeqT%hk4@_ECc5gM_-lpAR{6wLhU_XG1$N(jF!jSWg>uT|Oec-|@U$^63?|c0LmLwNOt}N@C)&j*O?D4%anmcJ%kg!*wtIUf0x5xgqWBuK$4k%We_XBL3^OPqU8ydT6hMqxcMBgOK$E1P4dOrOK2o11cf>*Lxqr7U;l#?MEHWx4Wu<Qy<=q0bipYIfO4>xfvnTNAWW#A3mXM3pH@2VS6~!us)n=SRT$q+If&(^i38CJ~0I0+e26|BqQ2qdD=tLP%xlgQSmbhem{DbKspBLpr@F%#?j*<8C(0)h$FwEgr8&#8@ZiFkBZ-zakw9-y^HhnK(Eus@nBxyt1d<*4#$!G(J2>qJgT4&b2#I$9UiD2g1@(iWMDn2^#Sz~JV>5YQPDM|pM2=KSBj#-C~qjIJ{m|-95t}@sD~mi;7GD+`28r{LynZDwDrKTc_@5gJqpSAH6Mz!t!F;|b_iVJK2Z+Y*GHrFfFYiTU$~f;Aa<d3R!4=71(mTP6ZV|v`W%dHqd4z+2<NDf4T2$Yh=%3eje|idPk<Tu2Fe6mr3&1}zj$y5hgi%J5zSz}5N3WxoS*YPoQ_>ek-)IfUvM{)fi>n>Gn~;Rf8j)A{ooccimOQ@n1c<IcKklg!+jpad$lhJ-3Wb(+XrTi4|o9}bQ8)X{JlLy;)2TWdu<6KL?G{f?C$h$50N=<@##Do|7<=y17|f0iX+NZr%EgoPo7F|rylU@QEbM&*CRxc79bT1^-9eU-?DCf69a(g=LuAi@1=JT@r<k5$8+d4+-tsJAapFzVV{x(07O30%j(4vFiQ;(>W`jgP-*f5QblMyN~Lo==#3QpSHbT`Z(M*-&@XxP#qUSCaBexbh7V*mA~-yfI&Jtk3iK=Y<gE-<C1TiC;96DybfFdiwGcn3UVslY1X-ZP%DS`_y-veWus~*mwv!C;1hO(8eTmiNbab{W;Y0e2OsX)2^K*G3eqz<;YOMshWI!uBwWobz27CCZ)^%osPc=HRy_ivwu~m=!{JS2Ei0Bmf3$)ecKiZ?cx}7(R0$CRHfiwyS^9;5N#514Ab4919>TxFXs%~h$9rq!$^=Texg!nJpMIZUFFZSO~G}tl9C;Yd}NEIa^Iy*xNqK_gwem*Q+T6Y|qkN4{KNgCl1vLo-~O3xNYk4r_Y_ddrn=*{~?8B7f$B6;Q*$%8m*L}Xv2pBmK+XR-t7j<vdBhE^=+{@%yC=6m0Ij9AvZdA_pdtUP{IlPpPrwJA-`lqa2<(v?s04~1kQk}iH)*0vYus3Eg7HC~=E1;}~^^$tJ3)*m_TF~f>jseRCUtF$_Ci~6N8N2-kAlRo-7taf(72pr{%sfu|@;hg?S-ReExIQ~~#Bt54R(LU%7X|$=XX{bV2DR$cgNAz&bP<%c7Ta~Va3u;ZZ5@~}+8S#DO2-GRjXf$TdI_->7lD&*+s^x#;ou8Ydu}o*PH&Q0|n+I~FxY<y9VDxfCZpoE%vqnT-Zb4mf4(16vc`uCX>z#pWAw4t(Z9z7Y#Gt*jnBgZzL|pHH;@#dEM<r&xF;3tH`_T<~D!HPG=jicY@>tHadB@xN=yOpmywK{rkKQqf=ritv#+;ohW5Ia*w}-|-i*h9Th{vCcBjJpEvNKw->{tBJ*A*Qc-Dr)p%KgR{MwA{tO`osgf%Z--@6!^buhX(z6ER-VtIQuqBPG#-+v<`OH*Cs9y1g1b{_`__&50fp|3&9zE-H_^&JLUAAHnz!85#<XhVr5vTL>+cWu9a`XdUzi@m^?I(6mw_equxm@r-sRBxxaK=W_#fE4$|C?03e|h?yy)R%8>Rzb2h1L)&7Sb+HLLh4>U!>EzvVVKI%*{g(~!)Cx&eefdyfgBU%2uy2PJ3CfjC@e_N%ga4{gE4fcq5JyPdp6PVnqTH+#c#^(b;5TIrdA+H~@TkSCLJ}1#t0}`N7!i@=>G?QGS+ubWVB?}FEICWwo-Ip0X4ofbtXD2GXD2K~^@b!wNm(nDI;DTyY>)?1?hM52#L`)wgAqFRm{ssy!Ex8)6n>(xLv1F>b6?#o^(3?9eO>l~pAWxciZeN4*7KR*hO4V0v~Xr9*^)*)H)a@#GR>A&5z%KnfpjXXX;gByco$cjGUBAgy#+@tXOIM+-mAQ^UY4`eld4c=CVi$HM~aC!GlLEzo<RzvOtU&j8CQzxu|1nEnc3p7tkw<e&jvdkHzL^Ad7oz-m7Hl6SDSa9&Rb;Vh#%T}-%}8`Vn&WwJjW@F-gzde2E~uR@!+2|8}ST&Nh!vRHGQtcPmIX1A{b=J&#Q73adO<%K$`cFGk6=HCab#{_@9xJdZ2W7N?y|SY-{xNu%#OodBS>VU2%i-PTfkIq*%zu8!=PlvtN#Pwt_NANu!c8-N(ov-r--gd4FAKU#HL4tV)=xhr81KD85c-(dJw{or|k$4bSFrr1d+2MkQy8viRKo$BJ_^`i;y8tma&)vc}}+uKAe1FK7472s0`cYK&S5|Dy-X<8JyiCBJTXzy00OMtMJT0P%ZsrfAYLqKJ++tF`4E2Ri@z@BaYK26|@",
 "0|数 学": "c-nPZ3AWre47-rir-j<il9&5mqX0;1<~wcs(ve_Wq_}{T(%-*-mw&94WA>DPnzb|S&jYNV(N`z7$C|^jdD^JJdh2U<$NC&)5u3xdptk4kn~<F~n!i@hX!^9)x&yO52H$II9h)J-=4h@;?SYlK%J_-3xp#HQmTS_iKzm_5q1t-)jm@@3VAv!TZf&g60vo*_Vg(`+f+~ROT4T-^R%b6evDzr2oY`w)9Tp(A7Ss!@x}D0{eTIxVq0Ika^(^b|i#^I%=YO!TZ%=`Z#~bTK&VVknj=<`W3Ce+CEwQp*d;4G?8vyIt+s9O=zzgH2MNhH5*H6puwd}~sX1%(HwgGjYH8<2Qr|$DJ7?;_sZww}u&{Yve4jnk2`Z8i7P&UFs%k|OsafR2ac$3(gSTRJbT@<u!-S=9lzSnICePMIYx!O-v#u>Br7q)gi3hupTcl{9U$GT+fHjZPxO&R4&7u&TjQ%<!y<GnJQLbM~g+;#)zmhCo|aLDS;RJoe;fsA{8!HvBl(_bKxVVtW=@0DOL2dajYf-n(?EQ!>$!{r^Ev-{^ZOJ6PC#P%J8CVM)FxC+wP!2I)aBNgs}r35zHV<rt1Y>1#iC;!|EB5n(W-7N&cFvkT=ZZ1?}TsdebO#Y?(<*We$=slKf@%4ZoS_to>CAjPKT^8iv3;Qzh?j*f8IOn;}Sh4dB&GvE-+lfSTQWiMz>I*Cj*&ZPd=GhWdcHQy$o+~y93)>1oFk<Tta`aOEzrhcefST&@H6bU0dXYRuVxYK{2{u6h#HQ8I68eJqMMN-mKy<j&UO_{MUMGYi1!6UGMg*M)l^|q66Jo2ARI*sI1nr;_FatM1Xk|87WuW}TV7+3FfsdlrVcXsL@SGOG=;os)t(N{1D|5GVzjf`(Dz>87ZPY251mqJMTLs%sVJ&%mWsUj5Q2wmR#C@008O)$MS-76NY%ZIMB6_0ypqDpjWhsA<u)ALHl<6MtVA2;&6f85|*e70)&!xUG2rustYz;MFy@C}cK6Smq`U8F?07^{vEdNRsVAGTLE2*Lj`A$EMXSg3^vE*ukXmPyh0GW;DAU^5G-^6}rfJPD%2$J3oLX9BZZxDezRI)%|H3W6!zE{dM*Qf!4X;mtFh4C!Gs>+MD<SyA4D%0{(*854&#-3g)VAv22C6^aCR0K<KS9N*biv@@xvZWC+-a<`8YEdV3`;A{LK+Shq@w?-5!~%+sM|w{^2g-a^4#RFOEH}onqC6=_Js~lJi=2)M+lpKhT<d`d$B&cZK^DUowVK)^lT;LuW+T79+LztXhvhzD3YWCb2%W5<C<Gm%kfcR7dRxVEowcMS1Ci-fI1oG(O2ME*s?s*9P8iS9TKBTi4y+pQ?gLLpF<F)?K$a&HEP3rBDiN4X0ae)MpCh8|M&1yHB%dXmPxf(5(IKX$s8whU{8jWGJHr|N_wvYXg;^@J8!jHp)=%cx@~UZPCOFua2<+gdL=C|hH9tu4m-1+NLN@&73djV1wc(%i7HYPYbiq!?wuM}9mH;DO6o-tW80crkZd*rWDOM*cOoF8ku`R%>6!fbe>T}*DFG-*kwi8};hI=h}5KSrws2`bp@Okgvg#*kaS8gl(&C8#*$)pV)?iuMY<ZRBbV5Md+uT~^VOFlt4h*Vh!>|7Q+(4r6^(&me$a7sdmX9f(@iLOjAMy5Z!rj{8+?4+R(|5K?}?bu}x)Df9^@IaAYA9I_KdNOu<yti+ZAx5SbU1ZtH1<}f@8>X;*iOc*%@NN1}jx=@ifr4Zr%+YLHtcnxWI0~o6G!8pYy38Z*tc-F50g8a^ywKg<EVbp$6e>w8m%dKq2^ztY*$+Qe7gj(Iv*o%4QST_^C3t2uZlK{AhFMs2oxf1H!n3EC_W%Mr=+r%JwnG-qV5U$7sb2O#D0%S!26_t+bu}WT+R8{r^Jc^Ac1LAO1@KRAZ?)nW`bN>8&6&H+?V`@53Cc~?1B#7q0tDCA8?A)`ash<4D|V0#;|eS0!p=mA{7W&kd10?z=%+V`D&^-6w3n-f5!m#0eUCU!kE5c8!_YG9uT{f}4TW)zv|<@<FXZsLzG*5>zrHRrWLvfa9?U3IHB~?&$8oHE?1iX`I>0g;XtAJo)Wex7Y!(H77kjws?j2R5qp!4B0nPA<vknx<Jv17}HRwI9fGkWR*JVYZ$N|q0d}OIE=n3KI=S;kuB_8gdu5M-1nrS-xRQKf^<U3FP-tXO5oCE)QJ}xMj@5(3XhjaH(csS>~2YHbeM+nZy^D~kXct&yKdI?DHlrRkrn;^GbVZ#H?$hML@7t`py2gIWKp$3Z15_iGx5;-@Fp+i1eh079Xp4I)Md|AJ5-VP7c8f#+pE=v6gqMKKPII^`x9*-VkN)~N^V78Y+7yMRzt0#Sfh>9KHD&vOQ@k^S5Sj-5<Nojdw%`34NSZAr3Ec`r*Gva@xAT$B{RU$z3rrXLNew(A$@diQ9!&Jxm?IU^PqsuuS7|#s`^3nIXQ+sdT#cp`zvK>xS=GSg3y>{|WwKSfEbC;`ZZ(<Qhxgp*jsoWOcT;|r%nK?0k=o%Y0=kU(TeA)V_xI(3!pCfU%pN|KxO46ASE+c`1PL>e3`wYML8?C?GUe(IJz%qD7|AdlvU%b=1p@djd0YU?8R}ir7_XM|I)0fede1m8WR(!rbsiF8N?6}{Fg(KsQxeLOh?L%2880L){>R^J%TZI=wVrH+v9DKaOoTQsRmp4TCDcR-Y@U8<M=w*zo{krm@=JU3#13mKa3s}qJ1e%=UH_51amn+%!`b9_YpX|@=7^+WygI|%&Yx=)(V4%O>o>z8{p*XcQ^EcZq!~@3K*^kv1)+$==Jc)G_4W~1tY&Kp4pG{AH*fljm<22qxv5`T3w2d1c71rI0-`s-iZmyjndmw`>LlXyR^DF(Yt}S{K7S&G|gW@MSXx#hl3XuD816!=V=&X-Vzzp3(2xQ5>Wy|9LEU`xhA<hqeq(?PQ|1hxp8n*gny1KpTx4KOgDI=!(eFCE7p0s(nB?BYNllBI$AT3J6`2+AbDXZ4<R24NJ0TH2dRg8#m)*n7?dJVsrX~@CA8ngt;78paf+~;ZKq1NN+k7>2(lJsWf8vM@XLL_8KDBfBz#N!!5doXJy^spFWweCX*JFXF$JJ|Pdh}44pRm8@^@1sLIpW379ggisNQ7&VthucImKI@~HLPG~@X-Kp^au*>ypzV=;wjSMhK-4Uc2!JAw53v%ylvIj@j{J-!>aHPn`p5uJ(=Wt4lm`L&MSB4j(=E>^_<hvpAmJZOHO6D`Pc3d@`p6!&I6xOYDT(_*xzp(iagS<h6pmk1a19YEctP2TV#yhYdp(%x-U^>tc@*wk3GZ?-9J3(f(7?zDbUkY1knQNZRaW`ieTc&_(o28sfW{A5C8|a+Pb?x^ln2zKyyq`wk_NZ5M@iB4gOjcb8GnlpQMb?r>MDRMVfXY$LtG$As1AQe4DmZ-h~M>y;`qB`2+gVwp)6IdZW44<n@XaSrAahI@Z=Doj!lo)y!jBurHN%eY!^#YNmNh7kIE0K^N1ljQ6#(0iui@wN4Ot8*KicMwt508<Jy<o<!U~nKTeFn!5lruvzaSYpU_osSUS#Ph+y82iY+LYGmA7lk!3JQf5b7H`Mo^z0IQ<~(PCj)4=tp%FeFwFo8oElmGEsW+2oSy5sPRR$HSxWtKt|5$~0Z>2Zp5l3pQaF)r!x^2qXx_32cSt6n_+VNZ3ZThVumFLZ*1fSKvw>5)2QhDvvaH2_qt!QO}+;c%{L6ZMZzjqD+4i62LY7mvfE#tK6V$MY@7Lnm7;zks~6CSm214CKl7EoSbn~XgZgG5kjMh09+oPPvtZ$(P4=$OW?T05fRN0g+j*F4BvX-(~YfOJ+Yn~>oaD@`Q8JyRwTM+n5ja!b$9A1JFlxXElUf_^3uPgJ>?(fsWby;^6%!Fg32|f=JoDj-C5y?h&01@N?W%l^`uSRw_J~wl60gfS~&cX|3C{oqWV1<uz05Lz#e)gBJfd(Sp%WB%|A{ZmEVA(<S~x8iqEJSDaj>}kwi1jRMdE+1ST)4Lsf6hzx{Q@XVB#^8@FaGlYFjKK$+<L@JE&a3!rDiAMFnW>d)mP;m}M?TLZuPb44q0?r1qLYD7d9<ToW}e2e=R@yfdM?w0tWw<V8O=kwz>W4y~3dN$oF>T`vIG@A}Z%@_r=w<HM1x~jI#nA3bNdBU--=!#vbKljKYj{TV|!AxY_H}`vY%j>UzJXVPG%tmEv&nRa`ip=p}j2PF_OnJ%Y+EHKfA5i(I%YQyoOf$9>gS_BFYX)7k_r?~86-&=H<7E=jGep4VbAJ=72vHPlMnH*GxF(-h`Jq>qNMw)i2+_m;X{9N8d`7Qy^;FOkJFdzV9AG&j!Wm@=(M)e426eX32-e6MM>}RNi&Eq<#4Z2Nnx-bC!gm$EtzKX>s&~c)&xmM$v<devJ+V{mSS?$lm6(w#4mhnoj%Y@!)4Ip^-eb4t+6AmAp1?WwaYQpj0T2AWIQQ(wpAU7Z&~ec&vNag7Hg?2%rcu2!<A{i6#PMBodvershOEKy72U1uGTHLN8sp?MG_F-0ERGA0BR&I8#AkyeJoENYqnR_c(a@l}JdTKX_s+N2lS^yVx61ZfEieD7inknoFs<ys`K>=gHPoBFCaNL-BDt!<`l#O-M<ZuO{Y$Pn==YN|?p>Pe%}IGzPw7Zq?XJRacdkM!`3yXPQQDI@t=m05_oL@(H|0$tKGPATT?sYf)1$RSeEMv;1oIumnm*Hdj1axa(du`G9WCXHW*D(?_ZhQ>*|U7MJdb?Fx7gk_Uxho`cgDBQosktv&N$lj&Z_S(X7t}(lT1UIb)_YE8gnM%NRd8o%#WBkLy@UQ)<#uQuWChgvu>BS#92UZ-ZERg-m>Pf9&hDei)^eJ1@yaXMivqqx&L5U+Vo>xTF_@;eCLrGj7g@g&ULDwJXfw@XmPo-@Q8Y(SW?v@qFBOzy|4RpU3%{ImZu5UT<u787<*hZs~UM($71KCql)+E&%gYZ)I<",
 "0|校  园  值  班  室": "c-nPb39{s<5xtPw!M>cu;rn01Z%HUsO;3b9EuI7<xsy=;zyJMj`A^$@jr{yc|4D7FmjCwv>}mHg0?d0FEOnJ?aQ0pewv}>#qxL0m%sEptm{RtbbCldX5x$#6AUhX-S?g}bMqb&I*MzAA?li_M0!!ax8=S4yB`~j&J>*`qMem$MQ2kHBb6<z_)eIJ_(L>IXim}n_p6<QU+^2VK<>4%Q#JYD+t5;&9f>$Pd?VU2PoKxB+arKnJNqo0jt6s~Rd-meKrQ}#&=~Y<kE&A@VR$9bL%`>n(^3-@GuYLN~YAB6VgA@?opD)I&HnAvSZRQ{aZ0%cEp3{A2+j)wVw92$ZyQmiiFr-|@9{R3AB9`44J7<kIM;e}E=GLGMU`y$yx8}0*8<-_mwc8jqc+Po*)t1IvV8jxX<OiG8+N-{MY5a+a#+jl>UU@>C!OIGr6=7q~WG0QYix&UF`j}{Z_w9A9+`s4OxrO`>EpP15%)UFt`eSXJW7l5ZJOC|_N$)Q{jkZ_)0@7|>qMtk0dPYi9qQcmvh3T%`^c^NXGs4Px7S?B|O;00R3lk_a*48i;u;dY%J~v$ju(D~v##Y&dqOTBcaBhx?PQ-c}SG~qq`fioxWq{FUW~H8)WSXRy1lt=chJ(2@Dn-qs98y{lbuUWpYF}8xz$Lz`9<B9~(-ySr2&};R$h=C&)B~GMHd0_p_d6OkvC(0j2eY|iSx3|#48CK{+gD7^tEGOvlgE_WwK4)5^o_veWDl05IlZKINuI{qnl*nf1E#me3JxU8_HS6}AzN4vj5*bR!EWCQC)bMH$ro0Nyc4`sTRkwUxvXOM*#e`PnJu~RAB+<H?pnrZwS7-fz`bx5my|0tki1|B?JZp{1GLVU63|z)T=%agFPIR6K(6hW%L{}StR3K{YA{^D<D5VT7YJ=uT$xx@fE95`U>_wMH^hZu{{bQb%;?@`_)sh%)tG3t3(_)wNcw;u;`^K{{{uv%bC8GYm=RJtyqQBPIT?|otz7~HH^Z&Jz|~IN=@=?`%vDmP107TLYA_v5ev!23hJT6w8(8+ttDg*I*Y*R#v%oM6jzdzbu(#;mW;n?vh8u+Z^AA|tMq&}&N3!7HhkAs=HlRS+VB6)ay|g?7tn<XDwP*bW5q?|y>JBBw?CX0XfVEHOD3_!+c!_8CHNRKMdHOQrFFydniLPIEezg0q;7b~a^v${51r>426{aQ3r9<iSmoCr*ONi)d%@=s|>#O_GL{5}zUOzhfBI#&%#z@F)<nUpnayu{VCS&<O42aHvUf5V^$9FUOrbamu0@c|NIoX6QNaP2rz3*|lBH<H;z!ZIv&2A-Qb=SR&Eld{Jto?`Ne_&iMQ^Xt~7-}Bw<{%0X@oEQXU!JLFTNYZF*XFz6u%?W-f0i=gYy`sP9yVlTcG=)WK4P%UkV;vRHM_fAL4mEvwUQNMO@BGpIO`s%SxaZ+xuCM8GW;Qos=GI09x@A)iR{6&BRa=C=sSY;GEZ)w@qR`3ir{IDg5oMBa7?Vi&S_wA!QnY#TY^+B1?>TTi()f7`o<uLYK{7cwji^qKPrHHv?_4FRON$xRH`U>`c}OH$<O_*p&wd4n*5>pFWAd6z*z^z7X(6-l~YoOt-T<v7dC51N<veLLq@l64AGz*79i;nRN(z$6%}4wIUcgP9m6pfY{ss79vgjQpsDTezKN>xGY1`0so$hr>_sxNWoKotr6C*cqkpsD8tIEw9ce%cjzYD*F%CSeLA^tg^#?<Ky9{~Kj)W+CCkQevGUolwgEj9;F81e@)T{G|{VTSzBi|{qvlOf`1<fSISql8qm~W#04P<DE*?Y#WbN_&CA;*a*f}Oc1YR6f@6Rj}1)<(8pQh4k?AOc`2<MiG$VluwnF%KMSgi54-7Ai90v3r2Qj)4ii@Bd&EcD{f5&bpxpKeNEkVd+2ge83mw@Ic5Xf7XaFIxgD|GvNJp{^jLpX_ob`;7b(P2<0Qm3u244>=hy2GHc8(2Vq6Pb}5#5GO4?@zu=c{q4%oaDu`EGrhgSRi22gyp!)CF%R0aZc(ZQ|8|kX?V1cWK3}DH_*qA#g>7}h7>%CYd3!^JSu^q&y?QjKwLmN$e9u8tK4=KiaI)*x8^ZCMR&Ocpy&TEhFDVU~d`~9KhLJC!3R7e)XjlevPofhodf&poLQ}SX|&9_Jug)3ml3B^!ssM2s>IF_Z|H^O*{RUk6KH*&nZYb>K8WZV05m%0N()~nqj!ruux$Om0O;)mhs2WuVP!qh`FJxlD-ayu?;AXAlua;rToe)KF>L8bQTianFqjE(gOACRz7SwC1tEOK9j=<qa%tX6`INWTv@CGj^Y2g~B_nPY8NL*@)yNBAC5vBche1qex>q&CMS2rbKISt?vf1TyT8!qitgA(fi|c@(&b76}M;0LO2o9il7P?m45X(28AuGMzeBoipYx)wwgQeDBbP*;xVmqxwXt!P*2z?!=FKukg8<bqp>C50U+_e4)Y!vieraw@C9C-g2lE8-*66nGi>SOy;Y>F8^vpE!$sKOJ7_~#TALs>`MPA@flH87+E|QI9ra2VH#(4B#=cQtF845Bs-+lMl%x3)c=99uu}uAI|u+D_ORPeu2<YN(4e!3Z*WAxSGgsUBulBov7S*gGh?IUj*xC>Jt-h#z^N2`Fse%~(c60=4WD*=2s>W}SyT&>VCg?t(9Rxv^%je)GX|{Km6qT~Q8j~FMOXdBIzA!`>VF4c@*uX;3c-yW7+i|$T1UdfisQjm1u??K!>cpeArz_RRW5E2qF#NqkR<ddcD*o4)<q|#jK=5&<#Iu34XC^FT-xk;zGd=-g-nPIY_8rSQ3<f7{o?+oto1@p$w{JK)s?A^7!VU+18j`q3PKp8jiqMZdDHt3Y{nG5wtx^d<Q;i*5Nm};buBhcJ2PT)$*3z6(SyM`I+ns>z5aZ{I(IB3rfn>4s*qdSnHS;J@s%RWfkDWMudJw>mUI$kXkiYGd||NA^@AY+DeV_ywi?))E<Gp5YdHt63|!u4*1YAdF7s%XgIe<oBHtSIEe^R5`1Jagn?1nTU-joNuvPo+@Cr3b#=9H`ib<W{@R(-*lJwEQq}1&PL;TbhNQxa$37gr&M@w?jsy=)<Zs^Qd@1qLVfI08KU^iiWcm6x5D(g@0e_*eK=F|D#z)U->Ki&Tha#!-t{(nV_D#$+r{1to$l289PS_(5{r5SafK;pDZ)$o!|(8AO70oZQigiNHC-R1CPm3Gd7<WseIFgc$vgy0q_;_3&KV4Vxybz*a9@4+JN7zac?Ain_Poi~V$*fpOM8Ic)UgCwV35Z+vFutJ4LKOn0+ntk4h=whAnZ<h#F@qt(FJ`0&E7*|Vn4Gn>$^k9darV_LgNwk98?oAsNIQ+wRM#B_);Ind`A;r!|d;gz_(7l~VT{igc^Rx1zQx&f87iZ}zVOi&WXd@7wz=?S6<#yj^i>9-|U-a%|lr5$jSqVg!&j`ri&$hKYdvj)a6mRx*G^a@O{)zTdqC7qGRnZnTXUsLrm*R>p>N`<o|2~XvQFA7Sv}4U55SCS>_leu$9pHc`jiQ*N55W@&6B2E?@-Hx|8tR=!cM0tFg*)0&6&pH7{Gx{$Y<&4S{CtBj1rzz|4#intlMLsLU$lI%7tvrdc1}Ob>(HZAei+eNH)uaBgXzTa`WwUodk#IGXHcFFJC(&$j?YBr5jg^YOTvF#B66CBKw}q13ZOuNc5E)rQcKkDS)e#8-EBpwxURLLJ5q{i?ZAd3A5`^9drKZ_1&Tz^RR}KS5<5Vw&lP$ds$vlJt$;u8d>$yAlXp?PnsL8HeiLV887}XPs}0UK6Kjo4!e78YKBqh~WL6M+A?yYFQSrTpkGZhikq@eUw9DYxwIQi#^C4Zy$cYYE$;Rh8>Ok|U#9W7xm9=@>#!cw`6hS*q36WjSdFFx&`$Uixf-?f7A8Sb4IRQ~bml6k>;OrUqQ{;}MNoK`U8M6kdV+`P9+Ng)uV{G#0Ue_2QgED4Lv07|MPk*StXF>oP{q0cxyyGL4Gcs+&N1sE<W|}MDm?^iTThM=pj``7mr2|!AZJ)`pi|fA_wnsmGA>O83_&o_yCe|ds$+=)*F1Jp1gbPJsq=fUbsHy}7C8@Q3lk--bwjwmXFm7}m)?b~GWY#`@X1P3j(=$1e>#qIdyeOPFqr}5;?UQC2<xeoC9kiDkVI+>1=@j~m<HLVJOC)P7m6uTGzk{#-iRHWgPjvR!;kF)W2+@r#U#y|m3x?vqmmBEoN`}GaoE^FM5j0O5hx4UTkKF`SikQBGLJ&?<cV9qLJ_f?u2D(ZF1|H{^Rqip?+i|mq4n7%qgRJ=f^hO|Cwf#&JBKamr(lhBaq%T1$ap-5|p%dTi2+`?`*cbRdQu-_Sm9M--|3M34Uyg&Pa#9GM`6D{T6+l?i2y|m9cJXVJ7AT9>k-s<A=>i=!t|uhk2+V=5UBVaExl4S@t+<1#P6h((=iY!$Kl4GOR1ZHl)&=v9`+<d(^+1v8o%kE|8KQ8HF3lmsSavC-06b_Be|HHKv><bcgYDMO5}Hf8@b-~g^B!eO5tiZYQ@K1y5mZ<9tr3li95%u-XgCy<6uB@w-d1^5D=Tr_QFNRUC<2BL+=~wWjly$Bl3KO93Uv2#*iu<(3Ut*|k>bswgH9gXxh7Svd>8Ae;RoW(pEMw7I9OuXUJlP8tGMt04Vn2@LvG!g+Qj-;timUre|X6?)u?R2oPvV-S;Jgc73vzt6Cu-CAs!~jH4c&x<3m2KN87>iHcLzfa~x5E>=Eq>Gqifj!AuW=T7_}Dt#-M946QpADj>U^Z|NB$y+9m2ilb|JUj=D>TTg}qUw5>WMj00epeyB!dr$8Z4+W0_!-2$Y-;(Q*FoG_3H$GM>hdW46&W+LH!*+l)K39<kYX<?szxiebrrPa*h;#;-ejKp)P$IQcMB(jMUK_GkDYtuKx!a}t-pWzX9E?pYR7L;QPwsxVVY(}u6!?8T><kKn^QIxku9!4=ORnVYXO$WIt2}?f&XbEXVs5_}c1qjT0K~a{NJpZp4LMA69C08}b$>W7+Yff@`8KQVW9-zgA7Y~A;t@6y^RBRXORKa0AHx5Ny}SY==!}#5JkJUn6tKDaSNb>0Zc&feQI~HJVM1TRJ07Qot@xP+PNZEhMf{G-CSTy8yz<`782bl<VXX4Sib|i|^EcCKT;l#>?+eU*_&7=3i?1<2VC{6rL{a7L+jmU}_7wLruM*TSnqLr1ckn_NXWYEg$lXX>V;{O6^5=aW%-4bm!EgBL4)4*_b%=+wV&4Vx37VJ_w3FNW+OjC^al?%l4(FjNLrr(oG0MK8I~%V#e92WHk{RDD-#7H_&06`{x3zEC{fV;VFQ}ukkL>%&Gm%%^Z)b7rs}##w!t>{I$=JSUMi6*`Ew4E3fqz{u^^O6NFs=1v2|pxtRwv)rWtGyb8Ml(*{7y74!+9f%*$3;@wTVyK%TOK`ckdl2>JMG=XWo9I2R1B>G&<Z|$KsS7^dExexmWZBVil$m_Ih%Ih4`BdA`~9KSyvqBGMW1Yvt)I<C!cGlQcm}|u)Q!?qhe5A$M_##14D_+H7~5@?adK7AC*B2E+eMthxE#uIUX@?wta!U&yxkhDDsF!jzbVa!`l9`<oOSZ-i%}2&HK@~aYhj7sP~=;8-$ZR=^#x}Y`1=VIWMKu-yC!)WwLD`H#)%piV@dz3cUCkq0rFm2(Udo3EZRulF7xPuV{rM8DX4PN6ys^bjT;T_LbsL;O@tn95g%d1nAf%jJU)_MIND^w1+!nQ+f)#OsDcG_s5MBehMswbGzwh>$=>h3_5IBiJM)^D^-Rdw$BPXgZ!a$kLH~}a?F!Q=~AAm%essK^uI`*9u}<QMxt63|JTtsq8BfD_}!Qf(sWg?p)1Jq6pN9`KfFbl73_KNmJ|B>=p35}W-{5AEglx&@xb$?NBaj)JWgk9&^#31VFy3^Bd3n&&z2s`!<HWN!<HV?!<I-}5B!(Zl?1PN1mV+<P*m)VM0-z9c}N;u4t%p1+7kYKeBCBtY1l4j-%)`uxOd1BCA!u}Cw~ai2p63TLq~S!(C}>7=`^A9Df_8f`FfC<`PzjB<^-N<<0-}97_vSZWn+#<6>A8SE#0?X98f!T{yY811&l|c22@k5LHwkMlBOa3T!$`iNKh0Q`3>RZM-LK|Zn|Sxk5rFq!HUGIf`1>yMevc_l(ZfMcip3hYCMVs_@_U*IX#~K$kbqCl(r}b@AIRl@?b$65C33d-GPQ&un1k8UikO%PsI|x+#Uzd)=`YN{fL|+gE!e%SiqVLL*FqlNaYAnBhNsdpsPfI4KR0lt_bs-JR{O(-=cxNAl-i)WBe7r){iQnHTCiDFxrC;eI>Gx41D7itA#O&_%ED@X2NQbnec1Uh{ZvNNjv^UPNqj>_i&B!b8uzwC-NEat9-!;0KxbblKJoSV=gqReWy)9gb3vPkIkL-?MGz%J9%^tjsIDFI0nWlW)z>uSB)yRkUeKqT07-{e;!p}G4J*hyhsU<f`xb`X0UHqww{R&K=gA2ipcZQI*7Q%ugb@AXf^EXbwfdDSfax=B@F<$%cD&(d^+AJStC>*xpAbSd_k%RwMUhs-X3HGs;i8Ie;@f*K-fzSS@g!gj{+gW0*zab4|vwXIXvPzb$Hne)GhPmtaMc=eAtxZ8WsR#q40=AmM^kDzzaQsEYM<MZR(0PnNSpbAhkh)zy)yxE~P)dPmO*&Ud+Dwjy3RRQr1L_)fq~Vw`AKWPJG>LwrDLHuK2G$?CTb!0l$`gCtXkFv@`-oa;xy^iTmCfbDsG)JJuXCG^z?_unU9d#s(ASDyqT73<npjG5pSVx}aKmuVR4k$x%!v9R}vq&#SogG~yP=+^5y)rO;Py)lc)Z>NaJ*%GhE)(+N{#9sJB!f-iSW%`U^&2<dQF9O5kI1RYxDNa7Mk;kdqSH@G%%(D$q-CB~NKgL}Z!<I}bbt;z_AS?3VkUE=A9JK!9FBl(^1!f`bU$Kx#Shj**Qn1$gIYw*1emaup`v-lT#!r{FAbKuF?h<B0$60XOHTQm;FwIqLxCynda!8pOVk?wq)q2Dn%k|Gn<#^0rSl#KA6VTRckya(6UZi`&t`n^7`l&dnYsd3c9awIL;d(0H0^vij+=Fu!^rR6}bll$Z7Ahm9_qZ4&T3!93ES5HcE;(!)tDgFT&G#O8ii!0a~JuFQZ(TV>)+^H7-<_PQ4d)c3G=$SVcdg}YMux@=V9c1EN5bjGh=P?4buGlu=EwD>?e8^Uqn{4W#V<v+;Mp7xNAa=0e>-%sXkK@`;(2BV}%|Oq*Y2k|Uuzb&_QQC+xMQ57kiz&;=bec<CgI1(>kfvAV889YtO#f&+Z^jr>SK}Ra=lH+02R6nOJ<GutIOD=pqkLKzNzS=c(g_OutJsn~gMSK%%(yUd@sHFwd(lXmy*)<UkBJPqC@t8grTFKloR3L{X`%J+dgiOev-{`Lh_%SxA6Jif->ES7Q+`w6iTGpCqErOiH_!+!I=51bNtNCq#Fomm$M4AJcHS{A>r0KP(K(A`gc!yf62(cUMp<V*&EC(LO6DrZ)tDTel$)Q)-1SedwVHi-P5Rj~C&+bjVjo_M^Wuv%j<PjBsU4Jz-;tN}z1FPtSlZTI@^c=3%I{z#St@@vTPCf_7PrDL**0m3MAorX+NN(KEBc&xBrB!u+HPs7MEs``5Krr7s8@oHXon{vY9a9<;ugQ!Oc9hT=&7F;pNJ?T@OF8HAB^8lPNv4lru;V?;Jy7`UlN~0lxpz_9_+OERlhAhm1s5CZA+X_YuKcC6VW^D0>E$oj*GYM`MyaG#ChKDGq<|Ar<#v{HeWZ_Fiwl~lg?NX-<>t^_j!f(;2)uaFNKz4E2f2mr^P(uHV0m;%A-{7+PIJN@8!WSkKz_bNN3E&{S&^F-0@#LL4M0yE6%`{Gz&Z_;HfLjyc*^AS_2{%&rqs2UyU1q^|(%98v7G}2w`h<Qm!xg6~7jjL_gP|F)0JeVp{ImQgLfCQKkl2?s$S$Mr)Cu)CAE&9C4*a>;T@mJ<$yCq&zV98742v^KMm@cf)@l9?4YYD7=rV_s-dg!&g*A`^w!f-^+&x&m7ZIVZZeFH#WixC8K_PD&w~JZk`sbUwxJ13oqo9#^e+C(9yyZ6KJ>i#N;|!`s#7HOStwL;ym+jzV}bvg=5A35ivI<dhcxscXso(_!ZW#eU6`cv<fXCap$K|;3M!v<nS6<MD?HR5ZCu<CAP><kHS8fMc%D4hHZYS6(x><b@(r`z|+=3&TB=5^4Uc6CH0-UEl;Eo3dfZk_!YkvorRJnPc<feE91Z8v}kE}4gC?Vip4CM8c{28?cAMf_Dq?RPR&3Z5xr(hjM_8L?3x)AC?eER%_aW<lS~@x<NNKJi(~rN&L#9Ln-*$Fd*bgK&~wwyoU!bXLs)p1h5NRYWrTjC-`O#P{~`jir^<XvyAVFna@?|45OO`kh?c*~;Wg|P_OXW^dM(djI(m2;&CHA~W|;C5L5rv^_sb$WgEH}}9$nIE=8;$miTQ6qXnh}PR{H|mySQ8L8s_8mI|9+iGh(Fh-tz3xqUY|nMUUU2#as4mvJB-q6#PHDQB&sM5Oe%q^(>Cbh_GEQLkoK0<03y18MlQm^Sq<1$H)J?rb8rJj5mx&vH*`hZ>z<8Zq>(#TZnI1aoa9%A^v5SxI|fJiH$`;QH^+uCn9XYzwoc9__C{UzBiqPPmk}G@`6o+=kO^>gZAU;@lOJTSB~P@%cJ+ovxLJN`DaId%BRJdNkR2H*5x>EKl5=0x40UvN`9h2d)i>RQ)}1SSUXgU1x0w&R`XpS=k&Yv=)G6V(uR<6dDgD{D7$?*2pqcBTn%NNQbkr#1}kmQYo7?Zg>}eM)lc<QS0Kq*tV7z$zf;s;OHEqdGBXeAsAx&l6?~mNCcom>nvWxBBxfw7lYKqrjM-fht}%mXNz_5+MQZ7Zd5=~L%Wv=pZP@}?noUIXjyQF6t7x1bzt;?ldYf+xw7{cud3`?dX8UQez|1i<`(nixvoGr|aAZ6F(qB=VU5_qat$Yu!iyKjkbzBy5UEl4L2)`69joOiJ3v&^P7CA`C$R706Z;Makw)iwpixQz^%t6EsaWUtk6VwpJVm%>Ro)-JiLe!6XEB&=5Q*+kU-E3RQ&SINo>wbKq6}ZK(>O5Z}?t4DHlOG@l^Wi7BYd>LWVO-^dlo;Q4XU20|n(}U)xv;#H-q9z)Qynk0<)z%}lsPn{YfL}2+bVd17AOYbzj%VAm;3RFh$w?E>+q<)fYssMjJSnSgt&!%Lfm4}5^L~kH5ca`mzHtnBgLS+E2{BMEU$<SMSJ}B;V&fp_e=QeVZRq;uqfV-?y`<fF2OpwyrS^Q_xe&#^|scduT_`Q>@2@}wS3~Z>(0P2-4b8+osY#?jOp_p_<=q+rrxoP%M%%Sln&3(Rqhq9g>$u<9aiJ_nt=x-LbeLD=^60X{(&ujgWKU1yZpRc7*js7^EiZOA%3SBNP+6iq)OCD?t=wpu2?f9)|w~&-_;`5JCV!z7A;eDWTYn+r`;k4d7R_2H907rx<#(@T{%*b)Y6p$--~KQbR%woVnp<=XwSoMzZac62twrcpIqa0lAdV+<`P<nB;AK%m8XF`bSmdd=u($w=$QvlIr<G`0VA^<u7W&p{^D>bOX!F<9kS?(T=?(9U&8n{v!1}kXn`tyo!k!;6LBlCHKXPEID=NCr+Qng!E=rE%%|D4BCbZON@oU*>-jpLh^Pe)5^;-PB~oXek$%Pqdz2j<l*J)081UdjK6xO6Fk)K3!N&C$9o6zHyzAx*Mrfo{yyjQ>+OY$3;mfZ5H2(YW?{4+vlTyyi_dXQ?-pDh}$0r?unig;fT0XRo;}xcX8AkOxNUTsNY&q~4;L-?*VRWpa%j^4T+!mi^w0N$~8#<%;WS0lgJet;+&~PJaab{AW3YKOj1zx-61Lf5`<I_GZai|hGGiY4N9X4iurpxPcw2pdK59g(EM4CC+t%Gj0;I(YpPc2#=ol<K@e!bono_PA>mMnnwV6AK6du(Ghe2-hS4qBb%K<;rxKE)+p_HALcMBHlGdZyj3pZaORhUEEt+RO7_+PiH`o^4$3Mo&YZCe1>gWyBFE*%L(^qhCTlpT6lGBh<Qag;7SlrZ3xUIUZ%bJJBietJ4yV^wQ<}>wH^WZ4D0EU(u%L@nB_~R!-)%eEF!;TmmQl_rL!G7zBJ+",
 "0|水": "c-nPV3vMMj2)vMYWWZoJOO*RxV~UU8M3FX%WV_nUrzq(6_4T#?Y_@%E?LT}&{C=;-%mbKg=k0^}y(ckIRclPxqV5@!1+f4A59AQN_4bK-9(a#ixw(fPX0cC&<K^Wah8?@P_{Zed1Z9&4Kj-%-H5yxVP}R9g+t2gv>0z$goj{4@BK1Nw<e{c<Z$%KnI%Y|Oh1;%kd{EuisOUet%6IOn$zy;B1l&gB(#zL3NGjAw{h=p4H~NFv%}2(9smIiccsC2UTig`e69GbvV&NyabqCP{iHd^_=1d3FEm@d-?Cke8(aut1QIgRFxK3=}O))w-&ZV6#t~~GB371tq#K&<6dq;D`ZaXGEq?O@zRJ?D377&^s32$jP$og981cG>ekjwQJkHBHy1TDI|o-WD*p3tU}QK4~^{7JFS=eG6$IufC_NnOm;0OaE39dhEX1lzp>YUs2QXLubv>1m9hOQ|q7^tWZQBmqaIYqxWU52UF@9D59=S5IMJ!-u!4*S!jMQKiO$OsY6Gjeuy_A=$(r3!SK4tJWkIr{%-phqHqrJ@(;YU$wgDn=TIxXmlyeoZFs2uR9x^;yf1@(Np$0#>q&B<xpswGvUd?P?eGxM$yPS)TpF`UZ;_mJGwD3h3-c2j*=7u7WM>xPf(_@9R(X{E1gZ1E~GZ^ipi;TFGkLriZdzkXETLp<K3nOR$j9cD%c<<!yOQk)*=Dz`-TuQ-IcM?XRyJxvHb!Cy*4J9?u;6N5cIU4BQpZ!U>Y`<L+dw)jz0Ez{Yd2vGWG*e$?XM3*i7Y5wLXnrod<RBZ_tQqrswzK1BPY&tFJNF#}glpX;(_-2X(zx4F^+dFDcolM>ywz8TNkkAx6?;$`~WBKo#5aA%IVGb8C1!vuCsP96+I72pEd}Wk7ijy-FVpz)nJMgnYgt(qr-IsaiPPn{D$K0eS^;Ob{*lN&scH;^jbiz`igi(cKkFuDiFO6oauk8-`tR%B`$C<@WMI*VQOW3$&^o{Vw0DrmMw*cuTfv3HI(>ps}#aaR!zbaee3ZF2gDB5-;*aNnNfuWoGzT2HwmIycgj=y<x?PbIY^>_&ldEfVZQs!UGIM#b_%}wbk@n+kgRH^%){tXx^$wh9IlDpLFGejE2t2Qw4^^kzL-sQ8d)nSDuOnUkLtsCjrN`HBX)@pUnL>WoQ%3SII1}s`r)yD^Az~!dI`RK33bkWygwB+NFh4ZF9xxHj3X0y+w}F+rtZ*s*cDNr%dPw)>Y#eUk?nYQvC4+U2DCD)q0EHK+3CrsN^cW#Q?!PJQ)L4d<c4LD<8~-vwMqALcW%QI+Wq`1<eZ;8C<2qw4fjX4s9H3Z!=hg%pLkUy#<r_!BO)s8KvHWKAfs6z#_=Ws|;pjC65jXadLn&##q$}{k4j>g|V0edV$L{wV;KR!b0NdW$7ww3qj<17HgZ31uIqQg+k@ac!JTJ53%5LSF*lYm?GGc_NsTTwf+A73*_x?76",
 "0|求": "c-n1O36dl?2>g)NAr5i8Wn=&U4JRPA+hb3}M5(espyX2j{{8#c{%gyj;I;o^vTc7>VeGcu{*B4bJZCT?x}dn^2nL&9&`6XDWZG;$Kr+egAN3vCApZPg$VV`Q`8nh+JYcvE`0@OIz|w)c@<5L$Ola?Yeczf}2ef>Guwp!5_|8FTo9Gn<Gv}hp*lSSby!I)`_i1#8`;+xUcLyAW<)K7p{8CkWsD)aCu=<E50nZ}}_AgV2i24=vcua3lDLH6}`-cMHS5_k~O0j+XGClrw*b3?zJ;`1%DA2=3R9#xM^pDV-mebo-f$llJZsVjMAg~=z-7ke3n_67ZWTJ)768b=p+#pUZ4?Kq}efAdOXZ%$1Y-AhfMO4EJ<Ba{h5oAnZ8cO^yM4>Q*_+yqsdOtrRR~L!ZP$lJcSx+!s@19vZL4zT*=L#ZX)FdJioyKKC6<Cu9-<ifTc}R|Adg!P#D+uZ2Rth}>8e+6=k?3qGC3!Oz5tuDS&Q6=sP_fYl@5j%mhoABN7Hff~sEGl=!Jf*hot|-yDHz_&mt8c2Jnhn_*sCz$-JDW5bPUl++Ijg1r^^TNfS^V4s-uF&Pw*c5@<C$Eod6DE2h*e4;nsa@TxT2%30+}Sgn6(CqiS8Sn@=tkaA6?G-+rE@3Lew^na#;NM3^U)$xuG+3J%AUQMA=*4gwxuTC}1#n&ZtK9H_fkCDyBp#3{ZzTQQB0<qs@fo}65x!iS8%dujzal6Czn9v|$}rArrwJ>TuTZIFMr{V!MEc=(j}|3m&&cOkVuI_7l2q6RIwF>o)pOc)cWvF{Fs&}pv!v^8l=<$R3*7i}v@c=|CczP*XaRz}?aDa9cm(~Vx{fs58eXSj(%$F%1j<^|1p`EX>*8JYoKxoyp!Y-M?w%qfjw#ted-4eOJ^*c};+2())N0s?+PMaoTbyS;YJ`-q>e0?Pc%mQB>fj;~WMg`!?>8zoG?H*nA*x}(7(efk-kozIvX@vK+Dbu9>b<<F6c)IMU*5b}$su#twJF~}#U+y%qr?f?#X8VmaUl;^LBlTH&sz~o*8gp#L$A_Pd+i=xnHj8)?39oq;iIzXe<OWy`oS=0v3XYR`uo0fy%VT8XBpilK2EVt#+m5QKF%R|Zk!)%;sZ#eFUoD(v#1jo@c0spoos|e9`R@tu(NVM@!{T6GGenVi;V}L}zVMX$JtCin3U%ZNZS+<I-tPixZFm(M|qt07Ru{!v-HV2s!-TmUTe@~1NELDGd@XGR>m#?x3Pumt|A7r_=IC!qnmxbosl~7N-^@$(|@i{mQK!Lh~DqU&Uky@EcxqAddQ)i!I184~V;!>?8Y}zadF6DSqZa|=!!m;q7TrVSjmqh}#3%zww($oxl=v|pDwu_-&>t2|PR_@|5g|47w33D1#qjO0S+OxEL#S_`rOX#5L&Q-%(FYy&qvNx;enPu&S{d}y!gp}cg54@t57-X2Er}xDZZ$$^j04^_m;l(Wtx5^&n&?(Jg#$};I`Z9-Rfr-=Y5*4Pgw0(e+aIW|&DAy^qdhS`44m5jdc&@(P9xiu!2dHC{_N;u!WyOvmBlRwEAkf!N;>okDov>dCxZ}CHvDImCCK)D+*YX!Efvdhv;f%F!M@uRI%?^G})S+dP1!>XuLR^qIZiZB$tuEVKf<0=5t2O3w>Eq$iEAY1Zepjt|R`}w%`tn-OJ<B+F;;oi|Xhr#ids=-clLaAo<$u6aeCPtjuI<nodzc9_D-{1;(m4zlAyrE}aT9GpTKFy0D_$bAl7*4iD_t0|y+V7jS)t|lnq)2_`ihFw!m)eeVuV(r^$~GYe8@R%vEhII{P`P+MhlS",
 "0|江苏省姜堰中学": "c-nPcS+XRlvE5L#jCoj#OrLN6TX<)1$jGc}lXYD<5rE_PghQnM```bT|I}Va+fVvWsdMl7zlT_vX$o8TyNso@`vg|=T6qX7W0hQpjns2BmRE0;SZi~2V?CELh^0|-V3PxLj9FrcvPbR9q~x)U)zxzT!4gL6#(FX-c>*oM)*L1!x0W<Q%QdZlM!Z(itUa)q8sE!%mv)-sDThVBeeWME=i2h=Z*j6|XFLn2*G1-~S;{(CHKS6mbvI*suD1RK%b;X<G3G)y{a>(G+f~OdzfhZ+8Ausz1y*Y^$tA5BSV529Gy7m44xnvX>zh*;BiH=RQIL{${pS4Qcv_9RYa20*)aLM_fhc1wt=+!mabQJD|Hfv56bKumE{_39Ta!GdJVRJ!?{jy_;{wsqwhq5HGvqMF*brf2rJVOhhpbBv=0@Mf@~U%w)6&a?R{UUTZ}GV-P-yzvPS&+rDh4q&LP}q>h--v8q&i+h&rQ?FqlSF9KHC%v=A1R&3mJV;(lGp*&p%kUI`SFff;E*s#-RnA5t!Q=IY!9~6CqeqZRTo&D2{C~kI=!26`m{J1Zf64q$j&iEVrAZ`yS16ttBi>p*FesUZn;&W_I(|w`s36@7{!A?L)r6l%4$IfDXl*d!%aG2Sj%K(oV$>Cas?8iav8Rhd`tngRiy^xL1&w6Xfg%eDQc<u}#t&<csIcSwaEJr1A<}_@6;rW`Zz*t^9y#wG>QRu+xE!8LhGWF-xdytDztR614&hrT&oqS8Uw%>AT>$z=EllP!Y(otXLk<?@+G={g)})d4(FnFBF@i)JMEmcCE5v6J&>4!=&4yF0OL)H?rJE&Ud-ThG#O?jyZv(6!ixycFYO1i!&isu6u(Mi2goU9<v#P0v&&pQnOja;)m}s2Z>EA;5YVS7FcEa(&#<)Gls1(7A8oBlZ4(2o5#41qr-13!GCB7%<NbguwK)EM=K!-4Z1dq*JyyPZxizicK8~B4VM0Z5PmoBYsQp6rUFX6^RH3)NKMIe!Y_Ye8G4g`#W43VQ~42Cc#%=+k7R$qmk#7U^U<rTEzsFofAuPYk+%ls{|p*%nN854b$DZ-a@W9Gb;MIrm$(xfMe6|13SSdg1V)r+Bc;~XejqSx*bSAu16w@?fVn;IA(C+D1)A0m_93{!yQKMp!PoU-Y<Ck(^D7UF;AwmQH39`N2ZRTNMVfN#3qu)eh$JNGSk)TuwVb3Rz4q}!BpZkb+HIL^J)i`$#t;j(OG^Q1EteDq3R>QgQw+S}8~VS32oF~NV$8pR^t}7U>Tz7tT<<j@*r7w~y>{{rh=N}$`~&sV6f$}QtK}J<^2{&<>xY^PzUbaHK~et|eDQ)yKgKV(W=%8rn-s(m?1*8!5-Z1I159DZKWi4?ducayXIcPk!idp!Sx{=Jf$b9Fc?D{NPvu+eHU`M;TRP#ABe466D(2DmoNqS#4U+*&x&6V}7x)pA5BL(OKfteXuJ*mK?0}T3T3`q~nGDfdl5oUHD|-bX-rMm@Ua;mKCRJ#KCH&JT9L2Pih6m~?nlG3j#{di+V|0WaUjKv*Sg<!E)(*@60z1rj3vkq+6Pr3)?y=W0Mc6!5M>;Q=c!BV%VaPHze<h-Te%R5E*T7~jCJrg=c?Rg{G(iR+H-CcM#R<%a%mWPfH2*XI?;i;tu*v-<9bQ4a<Qan8*hPIXuxcsHCYD+(PRiQO&{xjDdXCrf(V~nfPy&fKIF<nKEPL|a(Dq_gt{l9~KN$F%4*MZlipJ6QVmT|o0e?n}&=C*INHfY0tTNc~7OJ$f?g+cQRo`JrU<XR<jKDFoZn0E<utBF8P36}UcXRXX(vl_%EJKD(3U=cyFhmd9-C$FZqHU%&Yi5j`4p!|%f&niGicz%*5|+J+9R}vShvCG}3cGr+VtbLW2U<bi-O$3YjKBty3SQZ^g1ns~B0Ew6>A@!M7s7tKD%ecbArLVvvV|VJI4@FT+mGC?MtS@NGo)k%=zVxXES}Rk0hoO$K*UNB?;P#=0*@ZLd9Pm@Yc{U>rP?G3eyM#K0f5{J%wLeZvK~IVmD3zyh>aEO_6o4{umUiHZN*w+JM66<=(Y7E>kwtxn`0w6gP&b{ZGwpOf+5%zbu$?@2Fe<vL*xvCi8Tj9YPJD{^m$(n5OT2mX7xT_OzPoiJGUAEu9QU)wvo<cVVnhrHsZ}}3=_ky(8ECRY#(I)Jag=&lHC(jVcYFoDrx0Mb9ljhckOSreh-c}JNCfy$4tZ6VB=sbpJ49|W&}+3@@Rh;w-I)jB!r|bh#xuk@En+27|@y{aK;|zS_Y+|w7zH*tCn{1szDM)=rS}T{0=l1OBEWlR>XBLK|%yq6o?`oZN~t&n)<(Bkd{{RciX>Wx#aMdpSFL&(uiI7tL+OzM4S~A=h}h|oe7U02#V=g2a?s@5+XLdoy6WDoB!H58e1dm=*8~7MQvecgpD4C56+<5$gR0b4^o=L_{5}Y`KI_!Oku?G9upw5brwZPO{{x^#Cvar?U)@jz^jDt78WpoGl#J#D>*I8<|Q&F@REJTtT%HimSn^eXF99c1eC!@!Qe~~Eh|DT&CLf24h2Z(^qW!%n}xn}4vg7e3vKIRkg*+(Ee8D1oTp1{WNX-;9u#pMB4IL^aD9Vc+~iiU|3FZ|Tw`&1jEpdBdU3|em+Z4R5S09l!L+ZiTM&-qK)GTfJ7$uKV{C2$V+?rD@-2&(;=e$MXO1r%iCIo3)%V3<!IfZyN9jGVi9wX459Pr!Y3+Zp9T~<tdOgbHmP}>;s8g9YXo8!Jd>o8I&LiT)9%iNNx#ls6aJ>P-G5kh~HKnw|5%xa;wnA(XUBw!{A$TtbG;rd*o=Dxt2iTfK_#9#F*B1L?*t?#M2>jL5@*_@KYn+H~4>K4W#h@SH7-sqi-NGisCgzQ`)|A)b;zW=$^LA<rW28{)aSj2nW!@n<SQ;m+bEJe46W~LctpZaYE|l8WB`3^#o%c@6jez9F882`gR}C-{n+dy)bw`Q3D0a&c4nf|AJtzbj4Dp-Tb;iaSyV4W7v|~9S%V{5<-WVzW^ExA<6r}KMZ;+<CM)Mj;2<$+xzm9?SE<Z9@;a@{-ijPUWCytp{o(#l38B_8sna$b9?u2Qs^K7Vc@vi@kC7n|k?1=6hN=<Bk;?0tG#DS9u-yeF?+(}l3W#?#qQ4oBFLV(*3no>lkFypdaEOQ%BzxJ|1lfw@fiWB<)>NkgL;b))=3Gh&PILW52bQ<UGOFErmgY2y<Op+s=2v+?n^#9HPk6Znn7nAR6|ADR(0bO<}!QR_>H#qx`)S}PvwFqD6SuS;up*dd*>rBkaA083-BJ2o@0;)83{{^AjCk9(*4QTJ8)5$m_IxW}7(oD?L0lZB_n><cE{DL*GlZIN2!|=SF6@W#XX9gLzH<C)z22vx8;1-BZIq0gbL{heDhkCe$ZL<}tA{0D4L~ziKUOP*vc8uY_j$7nn=gELIEY6t&hOmLJw9i(M)NT}x8HQ_N{2E6ysU5doID%Ch_OOR?e#Y17Kq%dqE9?@r%FPEesdg_6e?1U_tuS?nfu=1(VkRQul)FiWSvlJZNPO&mp%HP80!P^oh&@$q--hK+QDHbQ-}{fd34)k^^ooEPJvP)jk!)Z494$U{H-b6X_=ECLYsKy<*CT+1X4N5LzwaVU&fcVgf^`ItX?Jf4Gqy14Xz@6VehE7d_H}Rr6;+bJ7RhJGmG)v^bzjbm!&x3pflN9cSq^0^I1nwz9zJ~$8EqH))k`FN__SX|0KUhWkJkN*9BkN!ayxH~fl6Tg=xAYZ>*V_Sn3Kc|pZsWYF769F=csCq2t#8d5WSYGx10<zRr5>HNuy{nbsYFFV5aXrljP>C{D6#-yd9Y^;z#G(EYr>LzrYkm3u~qKU+}ZEXpCrA7y`ocBB;~l3hp|uY+Zsrw)I2#UohB#&(PRL^k0l;@d2)nwWd2)W(XVSW2xfE;b!077_8iJS7^Mn4sdblO2NXuQo%nwO`kvX9Ji+TX8plnN_?^5wzXN@{XK}zc)H^7OU)ZQRIBY!Mo+UVXN;P^*zl(1@au*Mf5$%I2{T*XIeZ{kbYIyx%SkJ|@*MAVr|_@U^7A%cALz)Dns(on33=lPW4gB^mv2Ij0Ke(|3-(GkQlYG*FANsts7{NGZsiudy|qzZW45o07;o(8_q**e1l|qw`nDKvTEem<pGcN(hzU&{_oX=Rma~}28vyvncyD3z{B>PQc?2s$rET&o5VUk(tAc_ar?L6`u@~>hkszk7-*#`FJ5+b4Ah56G!$&gkfGx)su<vy+Ojlc!#Ul)Z>)a6g0+|(8YuNL3uvL@+hkp8O{GXd8{U+#wX|L<-Hsq*T)oZaa;{iyEHw%L`gV3520bUEhEdZ>p<INmd3ZU?@*@t%!w(5YDdkD<>M69!(cPsSO@n+rY^qV$}d5=K4mxK1={6%74<A9)N2b#3RM6sVaC~r3$v`12xvhssfCXCwwN1QA1<hG96DWV}qWjSKVcY5*Vak14tw_yGXwo;GyU~>?m#lN7R4iMYN{^ARiq=_noDgB^W*c>w$`}BIl!h4bC3&kI&*xbW(o(w8hZU@+r`ZNH$`*px(#RDsDXx!oGobf?`cbjj>u$rUAkzu8>WThdjvmCXEbjcfB@Q60aqpzz088Z}kJoG{g(+x$Uf*nGAB0ZSvi6nS~u{q0$KrX<c+aNlZ&EBW~<CK_&$)mQjNCP4p=aiUhIUtA&L%dH+2+_CAL1=u#H#&Itxr&oL0;_LdLdM6LIHuEdZQ-7M5@h0818wZzk2zuHM9m?=eg0Ueo8$YE#<x$0aqz(ywz6|wux<NH=zBl5gF;i{B<JjsLTvvED%^!X-hYh$S2U+R)*n6m3#t>7KYI8pdegCAJ^TwwlQjS6;i5dSz{|~1v=f^I>r}X1cJaMkV%Q7#IIv^edThsrv+><n9^ZsX<fT2|_}tf|Hf(<!p7wRkY>LA_XzDmtb~Y#En5Xte9UxCE9ZSNFhcQ$NO<;;Ek0b~NE}e*Bo;hNqI0WV9>bQ<>(y{C7M<C<M07ChB^lre1NFu;s-zFr786o*BGauX3e8qx9t}8msOZj&0=vQyxsaN(LR%XhMz2WsLd1l@QzFJ!&|L43OX2V374>XexX@s>D9xJsv?wh>H_C%1~=0WdWj&rOj^xXOwFgoLav-=1E3%zzesP0!wm^pz!cP-wHW^7BNgU;J<-ZR6*<b2Q_>3Q%p!ULd%30`L?R+uQDXdg*BNaYbwxboaj-l89g80a@gHqsecf?!r$-GulbYKM-Bf0bdNuSjwDgjyJrx^_fu24{yuHQnWbVLd1upl8clxOb@3`-pefS+EXfl(-DERu7F}j>mVKVBt%-?CQ%mM?k>!`&dRETsbl0gL0ySJ|pf9g+l=fzw7(BnU{7>54AujB2{)7&Q~L~$RoQWU}eVLL=1H$5w>)Hot>%uTD~maVRJ884JzdW{G6|F<ZyHSs2e%!d(7Wh_Kr2p?c-pA*ag_o?|lTGj;p;dX$qTbc*lxZdL585D$@g=o`q5zA-{=9MDxk3%70+Z_d~(gBa!f~>zo<Z6L3ujowi%4-qz*?kNZ+PAY#MnDem0w*lW!nW-R6`%MZ9=7JZ7@<JjdN-JTluW$>9tK(<ftv}QM4{D6uk1EjDSoHfTZcif19H8?$f2>RHgd6F4#tj-;mjmC}Du?zd8+kJVLC}IqoGsL;&_zT#*5jOy8Ikse{dprc2>J=)SN8DeyclZ9$t+N&<3$LhnPhBbYmA-i#31o`5Y<&%U91X|*r^KB=CYsK>peL+RPajUDNYUTJ3C^LH6ohf-5byFVbw#%GsEp27BDGsTva@=e#v`^$*O;wy|75|F9tDv*`(A@?zR2_RV<GE|tEXRJ9gM#PMkYVYFZxpfM$cyt<;D7r0Y2bj*l?Q{_lZs8SwPz4?Q=@(O)p9QMq%uuARo&A2G$&x3k=3CwQ{%vmZ?)NZs<<*(%+v@unyzt6TLTxg_iL_OW*Pkh~2ZtfXS%`>=8b^sX5@AZXIU*EBJ0c5gP6CGZ1%1x_R&>32~D@GI<lv-M2pr`2u0sJ);{p!RnM0r@*ycFtRyc6dmwQJ8wn#8>u(gd9USXWzo7=Fs=*~Zri-O_(;nee96^b{O0CI0<n=R?N?T5664FTk5qq%{~LI}mNG-K1GmYY=;d7Yh1Yd0qV7S+@Soe}T8!>3;Wx;Ot!h5!xQm|R#&pa3R}#Jmx-#=3{Ucp}0}-0WzC_^k#oW5{x>CG!fdK@ybwzu{UD}pv?mw>j8>~a0F!65wiHx9q4uWU(=U#6$eb1-(xLaG7eM2ZF5aXO|#kM)~YV?}xTuDCejVFaEax8I8nvurm+Fg&2lw?ox^c|C|bC^Ke?s5Dv$Ia;QBer~Qh22ci?k9QkGRK>{Imf&_(+(0aKt1=U=DL2HQMb2?=MxvXuXEw+a}29H&O0t<^N^=seQLhr0D)`XVU({MXWO4z{KHSE@(N#hE|PuF_rc)(1mhdb{36o3o|+vX@goWZZ%Q8a><?ZD`V5OX)fLX`1%A>r`Ub<>F!+Hn??8P!*T*Bj_CpfD$l&t>qc|w|0^2cB=R}a;Wc2NUuzfH%Qq28kT;E`!D2&rw-;ZgU{w`DlMLq`%DTmHW(wlXScjDIH!JqZu9q9fi3T4^n24ZPJ)u4<A>QmBx^tGXrj|E{=%|9SC@Cw8zj9=sHyMDOenb3`|_jW{+<@iCPJ`?3iZC>U51LfBk^|uGEf1t0?Ak1yfU&=n{dlFEc5;=^|bkS9$3g4Xh5ccLG6*98l$9eI~&Jx$ASMC?2N%P5DE$#47X5@8^^Pl&3oV?u}7>0Ci0i++Xg0=A#>&nyC5Y@PrO1Inlq5USxc^xyl#NsEV2NE}_K@iVVma~MTo;77`?Bk}A4i;OW#7%ZS<RIQ&{^U3=O7OeB(pu!y_F2v4b90&BUe2_gr_nw!UuIy|JMKQf!>vOmN;6K0_q=1lUWK9EX<f1=KgxD;fZ=waOhkB%vAa6cTKDVEd-0GcKNhyBM)-0-2IJ>$*lsb{@>g@d;1PMrauSRGyuO<i3Fljj$_pN6!dT$QJwx8^Qs3Lx_p4T-G)HzJdml@Q-ANDLtWl1!LYN&LWNg=f0{(A?_0Ksy**Az)0^-Ya2<UjHKl`(y`tYf4G-donO+^;^;|L38W9LV=p7vAHLwfpCA6;37KB<3ygTX%7&f{W8jHN;G){G(^k0`bWwUUC47De<{UBqD96hSB<Et^He;jlS!6^I1Ee#M4-+8*g7JjYs(PsN`6aGJe8*g0s!1<Q`Ts)|I*ql7LYJfILk!NGiaO$;^CqfG#Z+%BRgwA82^5;U?ISyW9SX8MQ$Ptjit^Kd*2pudQ45YOl;XHWS1D5%M)J*cXT$JqF1e@T+KM(t6|2Xt~JHR5^@)+kX?+XIPf92|e^b`fHX7Zh4yE6Ey*Fyp96EYYl`M>5Wy@Gd*Ub_!$25H_qbIwR4r6mYasRQ|0l!u!?oD1!!b3*DD-f$4*`P4OZ<vp$km{zXlrVOh$fz@V(B>_>K+f0K&{RN(Iv60s-DULUkVE+8fPCKG>q6!CXN5r5~S%oqQzD1x%=B8Vl)*(`xQT_kc1u|!1(&nZIGG3g$YZ!UtlWU<(X>7r{A*(>EoduRB99z_Iq1CpXO$Am@{2iIK1p0u>t3Mh>$uVvR#^AXo$N0}GNc;DLJ<0STwUExw;!Op_9C_<Rmqg)O4L#(w>!yQ@%hSW#bCl~d5TJr!aplpRQAnqYlY9$zn-h-!fK<)``qsyWt$(C41v$8!{QLL-v7z#=?on8luq^@698VB&B$`C*vP$Hsd;0);WJx~1m=xu*thUNA1+Y8(Iwk!mJA2P=$7LXeRO^>$$%%S?Z+CjXqPr-ju-oa<+)88D9GoGGd<@v2tP)0iW+#iE!tbJ?Eqr1l5If`ka(SuQOnlr<!Fu2IF3*0<149oryi#S#;J{lxW$?>h>e%hte3lV=IILN(QgJkATs`Vy}r=I)TGVxA(tnoVgn?zJ24$A$NCQK&0=^33PbA;g$mS^M<)cZX1YowEHZSOfZ&Oz;jb8R(0D3za!GUAQgS1)xwdTt@+IuLP<Z?(HdTpvF7*C516`KV`YwSMKyNK~sG*PPG0y%lh-lRv{N*)pMXcH#74#d1bJnje3+A)Gp9m&OvkUexxZw|#G&IGv+iB0VOb`=fWzfw&zuO-eOs-JoGgNMZy07;z1%JNc&UBs8u-+lqgYggvMy^$FX{pTQ}^Z=ys*Ar1b0xb^W(M2~>BvWEB<wRT2OFa1!)-eKFLPx#^jt#;-WyK|O^sKyfQyxxTW<T*<GGRem1@SzS`%VG~e{IxyovJuzt77TLnuV%oK6u9BC?L^og`!y{k+G*~hiqwf}wdsd4&W&^Q59q*I8L<P&rX@TU`<$mnevxmUt!7H@*E4s{IBJXYj+#p1gl4N!iW;vvqC`YBcvvB>@hzBaIRj=2cv-SaKC65&5XDUR*ELzpD!)f}t!H$!m4^Se)7yGRKP*S=8mN|sc5OaFq6SY08(On{E9vOBR!o^|8aW4@h3<vU+`oE52cGGxC9TkBZrw`#Jlpq8wrl6jM7Kmor8P<n8W}^D+Y4&`!3<b#UNty<Vm0ZZ{EH8wgZ-+PLI1}8^o(HxtZ5Nnc!rEkIo?#CEcJG4q-vg;dckwqf|A$^16}pP5CoR5_*akUL>p)8pavy6Ti0OY{kCRHJ4j8o#iX{;YFfi-g`ttzS`1rf#Bbs)O0(>s+RV@B9FOfp89WRT*Z3Cuj8B188d2jlYJPxUn%f1PwVwHja*ZJFasG}prg)ZhvjQ6)@$A&N(j#g-C*qlg_i8L<>brl*E35SQ6BOc1t(e!?AR?~8jI53HOlw9B|LU2u`g)5N$3HqWXuX8!8Ahii8eVtmGyB#2;2Vj!#<w!9jeR3ZnK~b}#S#(eEi|X{za@>MEr8~D7X~ZK`;oqKkQw$(uEUn*P@|}0?gi}_cPh?Sf9yATeq6E6p41EbL%%ECUht;4#Gj5r>Gnx|?~l(N)jLN?mMq3Kj1)8id)FxDJSC^a2;w|B?C<;ce9R54-)6LVIiZnBf$U(W?V-&QUotICiJC{JjM{5c;_9V^Ba?y}GEXVbve#U5ul<M><630@K#Z&cHO@6^TfLS6c-cqaVFM+<{(&8CDEPczxu!kv&%UTMPK~xqn-h&*Eak;BqHU3N$k&2VBBcR|;rG5Z#?tH5*rqdJ_joAvb!w0!y{$M)xU7vvPbxjWO>6tuZ>`v3x~4Wc>?ie4JhlH*i4@qLC5;gL6nFRSWtq-Ck5*B8{JTDyx3pCwu+MSzPh5y+^1kx0H!4{(Jgg*D65FniYay+coPB&;N%nZ!UD*STw;y9$tx<!`YTQ6q*T%yHX0vaEf3KK_kLoMvM2U#rWE-~C?h10$xGz#WUJz*9Luqf(;BQcR{LOJi<ix~LRh(79FO-PrO}@pq)hE0YztZsc@(p%?cW0XHV8d*ARN3rd)dPEyR*B+DM3iwhoYhnfdqBvxKP7h$>`CK66H$76<+(z~Dr`ud?voU=CJw?sR7Nz?Mwe#P8l<r$CM29?z_Z3}v-ZzeP38lu5&`_VqsC}Pex*W|h(xWigtq<m()+1FLPVLZ8%HNS?i0RBBPfL-s`y;eS`n!lQEf9*LQZMjQ4%dt%cdo2;1D8=COK=+OO%MHMx3dX&)oT3{1g{v)XYorRFq9}ft33hlPB}mFjFDzP)%AwLeL*%+t;KlW0W;XB&o{G>C7uHlZa}RoN;QfWxQO~w2y1ddNDU3Th}s^K1>>@7p244PIHHK({rtZaIT@PH*5rt3H<Abyo<!&rL5a)#C5N?M(N=?Nv<IiJooeIUc>qsQ4Oob`!c@L-muDgZaE_kiENfgjShawW>xqclrAmcx)9U3f--Ser5ZKONLdn%z|;w(E@lg<(`+phq?mL{I~ro1*7>~M8f3yL6zFDyZZ=yDy~XF65j;tQ|7ekX<X9Y2?bHTswXfoZiZ;j>X(N1NZPXlTD&jicJ*&?1DE)&G6y-IhZJ5PrZU-*lnSXWDJ+LQ@z?>1Yhl=am1A8);nC;?<x`sB3{IqT|BH8R$HTKR?ELpUXi~Y*>uy^w1GoyO=qM4>MKgkhS)HRMw3LN)vtU(D9m-?f1GOw8hBj-QX1`$ih1m%HJAitv09=Ar_ql{`sv^26=&Z)MrJ+7g@PU~Rn%~H8FmTJ_jrB|y;XijKqu?@-VXq9ZC^noSHn)i6poE-erylEMwIrbtwtdwTTIoMveu&vfHjde8D_Men_Rmi>TA6TMg2yek>{n&{S`ff`^Nu|VU^bRg{X2zY_1{aKIjTW<zcw5mSuaz3v_f00%MJFVy!8$art!m6f>KSn&uU_`!y9W)@Xhca^^+#GvS&9){8xKFa=vvKAkG+`tuc|S7%Ot96XhZ+5n%}~VWLx>QRa^HN>`Mnf{R;yfoagWCb)Ql+j(2Lj^4Q>yTBK}22mOvB;|6Ku^RAs@gM1Qkjc;|XgCc5{x-zq_@fagV4ZK2$nfrD*SWZoJ=EEhG>Zyq*gOsbbf=fO?nVy5JVu!SLNOD)4tWvo(NO_0c`zKsnW42rAZs>v$*FZJmo35zYrFLs9^;=_U+}if&#p9*uQ?djf$184KncxnK!ppN=7R4nZK6$}-I&yI$KC?tbHR2dE`AwF_sWm?1+mfZm<D_<LT%&qwYD1n`&i13{irINgDkN$cp^j5y8$=K>2hNDk6<r8VoWCh!DV-Y68el(TemthqY~2f}%I);Y{>Y_lzHrTXswO(s1A7`r&M0}oiR{_>bgbpal2<P$IRAVkgf?bbr?Ye=B!u{+)>*^(7CpY?llY`2O9Ljgn{P|5iBI}mY0hL!K;LiAOq^CzT&hdjcx1kZcC<q^ZCYptxxmA?6*_GVAD2tyncA_G`>pZWI5lZL#~f#+wZ1y^&;dw&d}U?uXpDzjve5kUd{iDC>0A+fL5YYC&c-vbMpJ7v3eO?u<Ex}Dty9Ci2dw@OCp;F%^l2y0IPs?F<PQ!F=-?2Y#`~#(Vm*_u;tdvl{xl_Z`1j#8g(*36DMgK+CXUQed^XBnGLbu@dPi?TOH#Z2=y{BXnR3R`0F6uvv<q>6>^GgciyNLT=gs+>*XVubGj~W8uMztQp1->}7Ehu?C#1^HecTFKgs7&s*ps=-Gg&_O5f*SBB`f0OXZm{Xb7A7JF~i4}Jip{~pE?T%Cwvgb6EQva+Jdr5zNlRxFUP4tmPR9&#7~vlsll@IGr=Jb<eApTp9gui<<vADN7p(?0{EY3;mAd6FYa=5v@50zZ6Notn&Rw-FERI-?+AEPR>P$pwGPhmha0-Mi+@pquBaD3o43Zdh{%RuEPhJXee6H^){5FdBrp&c_$z(<`|u}LhM%F0pKC_M8#&=s;VP4-S{33vf0yMOJmBYZMJ&QQpQ{}r9X*f3T;kwO+(Ou%k)s(>JkR|2ySD?rc*ryJmp)Bvxm4#<(+KQSRIAi(ZLmZ{w-R8p(5Ej(byyVs44r>xM>u`FtZAQos}WHR?Pk3-*g+z$sSP+k?K{Bh&C3ry!so#~?SXkl?t!vqi3DYh9A3A!?lZpG<JnA{JMD;MaPxG3-x^CPY96l<QH>+lsCi`eEBWMoiN?crah~*Z9*&8|_Kc#&dm{VRFh3%$(LXTG(teZk_WUKgdx;aL##<nKwvI$@jv$_4CABij;qto;KQCv+xJI_nn9+b2GIuQ#ln~z-;JT+HpOit#Xu48BnGn^`{toT;y+dmbC~zdlNL9~88GW1(+v{eF((=)8A-3MME%nqyBW<rJ%V7%?2?$TL{91>s5)nN^E%9yFh__SA?2pgYCvnP!JxQijXTOpj;_wJV*$V!;yPhX=5IB5<fAnU+JL$Q6hpaHIwDo<3PLCtk;CjrD_mrnD)X3-Xl8F%4;DLB~#y3}Zbw$r5$-;R_Mt+(XS@e9XMjR3=4>Vx|XXmX4J%jz2gBN+aYG{WQo!z%2c;kl`dVCoNJz&+QB+{jEYM39t?3l7y6ILCi$Dg*jKlZB;L<h!HEH!!ehKOstRYSzJ#S;77XLQoyntHEi4y0f6(A;5@CZsjy0BJP^z5~RYKbXJ#*hF-J(&PWXjtPG=;f4GoJ`+*UgbYsK{Hbim`$4`l1RQcW9TUMf&ca^Od6Vtr4gD71_Ot$&f_BGSY^&OS+>>rpWj@3FvU}leBhVxJ;u51B_rkXrm1%yN^pkSEnb{{J7R?A2k-zxioBu8mQ7^4UO>e3V+ot<$-O)))y>BuWoM(i*Jf3z^qBDzAntL_ROf|Vn#5KN^xhiTWu9q`+;+$h}o_yx2d5tDZM6T>oCiG_SA$9G4|NGzn1Ejl469",
 "0|活": "c-nndTXtk22;2~vBPg%6<YfQbm;&{tJDD>-ed$tp7U<{a=lH|oD<+LU;=@wEsIYX)RajuHA+c%RP-Yx#a_TfHVX1Fu3eRXL_`y=7AQ>ZKL(4)}V=`nzBiywhXN%lMV@_>tnx4lIopZIimD9F5*i>&vW<Y3c<Tb&tR@etX8H=-{aG$<Go~E%up2-Ik)13mJ2<n1kY*0N`9*}id8J9I8*D<7sOdHg>wnGRo+l&hPPR;P8qmyr}C+G*;l{xxCJopC)%PY0P7*h|p=Fn^~?TN+=krg=M&<|`lO8cDV)y9Y0dQ{?6M1wJ|%Eu#sw&dOQ-&mb68F34-oI`)1j`aFQ+2eqT%?BLcMT3KEjcO6+qG~95yNBHmx{R5&6k-pGOf@>$Wd1}Yq3jz)JcSlvgCA>wiWa(JJ$x9D+lPnA?WM5Fe^9A3omLCs|A629vDbfrGNm&!b=>3Vz1aDlGLiBNPFp+H!~9neeZ#{pXnryX@q+BUD~kfywGJ}9*QI*fmE*01)!e53R_tnx%(>oZ@l2?Hf^Sp<Nptu+2G4ap+&#l5DnTzCul!-Etk-6E!EV#^%rRcC&2>iDYZJaW@^tHq!*6Z<)SpL+%a2n36BOjy<mdTU6m^U6o~~%o(*zQ#*<&hV&)knYvi3|GaoZ&^+$v?lobpT%MK|<L^}IUK3cWEgr%y=GWb+t@p5xK*YHSEKYA^WYm(At+&bcoT6guO&37&ObQOavtz{D;h2A1D8O;o!{@iJ6o;RdJz4cuH3Hyg;%u29T-9NwUh3RIVGL&eF>a(HycPhE$b`;4o};)Xdax=r?}s}}z6k<v9dsPgU;FiHJJuX)>asLF8x*WBElf=GPby<MK&=jL%;V9V3{gP)wv$gLIg!mk6kA<yuD_Vt7Su5S%^5P05n<&uqJM$1h?zZf?Ag4dI8U1KK!*YWihS2Sj1C(JQHZow+BJ%brnYkmR#gh~*#S%Soao}IFSoI0oVjUx)xo^l?Hk3l_~8TLUB%F%y>aJ{!2MuC5oS3G7s$gdLUt5|U%*1r}LItJxdIH;87)t+aewAnUV_L-V>p5(H1`)o6%5OkGET~t~4Qr|gKX-?`lf;i!!)b~?u#P&*FWXHli$?*$mQO|nZ$-P)-F<Ow`ZWs`#+$t2g1<AZceEo=U2+>y+CzA!u%1wQl`l%yK5+r2<{f)81wHGfjgNL2d#25eCBf{=FMCHp~#J-kLhHR-eaVL-JKuO@!9Mo?_b<$(6zGI8!MIL)_0gmL>UTVvt55oNDdv_)2An!PkeCTZvJ{oClKpCi5f~(CCa~(G!Of;*E6oiE;4aO9P-&$K~>5r`x`nCL4rTW(*6Q-}$F}ymkpryB<NqY5Sd;4Nk?lkpiQtKy_rw)+ycNvxS>&4n4CeoV6p;e)In?_tted(4rFkQ5<PGkp+CN7g*WQwj3lG!;}$QzUvghx#&F9#>0#X@ruRLCu26%Ncgh7pW~w(grYt=#aXo`3}jO*^c%O{QYE9$vu@6t#{O(LtuBgc4qIO)=c9^{+*5;#Jrfw6)O6Mj39>RM>6!>+3H-ufR_",
 "0|物 理": "c-nPYS+d+X47-psC2H4MQn~*%1^`L7+j;rOYYW!G6{MWszkiqiTH7}3RsO5H%zFM@#MWMQd}F=T+Rd?6n`5<BU%O7-4)xmS611AVu-5F19!p!PhgjXa&N#x>Fk!2W5u)_5r?7eU5?1?OW52Lk)>+?c?d(&=_ZbFBYyFnx#_F2=<kB@lv(kLKih0)E0`=4orB6HGma2QrIsbu`J<Dm|YoAzcwFlM%D$`8JnxU-iV?(>0f(0+E!FM&6_P&Lkb!MKhs6^>jMheoPnPctPOW?n-Upj28rxL$-*ud6#?&!j7)f&!Nt=A>64x2NDKD!Cr&8&s(&oQ65cG*3QZ=(bV6NM^g#o2R?;afJNa|E`I7>g*XR{WfTB@xkWBQT`S8vU#QNAbh0w$>w9OPfP`(iSHp6VeTV!`k%akxc~W-m5>sFI%={b&VHx5HI0})Vt&1xF1UCHF9UJ=5F1H`WN;IiCzvKzeA^;idg#!u#YI8IQ)qG!B(-cWW>@sHgxce)B6kDZFU<D!fS4?J?C*F!kT6-4&tb8bMV$>A10^32#JjZUCi!MA!{50PY9Z8Z~KBOL#=+V#NWN1+cQ)u)O*Sy#m5S4K_*d8o2A7GZMEZAU*X<`4Xdy1Ju+Y{n`OQ*<Vw!Vwf!J2>-QOb_HFxHmJZ_`Q5o|f*3R9VcxG+8=P@&70vz1Gu>z^=B!>6IkPXT3Gx)6_gHk?3RdN56ot6h!-Q{4Mb_=-8CxU$<?fM+E&zE=mDM;H_9Dq84G9D2#=B{VFVhf1~0{ACr^_<AX(VHLs#E>3|%_w5KkJB8ZdqeVej$>nIX}hsq;G<YPT6J*2dM6J#!7Jd)`VwZ%<gbU+KY{h^jQ<X%@#RmjFQ+efYo`CbtO`U9X6d$5oR3dSQu=@mN<`$LPS@txIMcn*L5Lm#h?rHv78|j-0|bG1a*T!ye1qVgwO`ARwYKba&}kEa^)1l{dx(xG9c{jp+{pBtd7ER8@weSRJoY2_@Wrm6-}43s^XcVY^cSc$uQ)*SQJn@K5%T~)p|w$o<~s&qVB76GSRWF7g8Cu*2aGtPK-PvIGi=W~|AC=LI_0(YfyE(TYj5l^Z+Gke#2#z!GZ0-XlO$#N2?OyX>R!5iuv?bL+K<eic^_GR!0xpSj)8C{T^o8^6&N)dC1|rX(Yi21X^_tv;x08bz)$ocUX2uSi1*=b%vt3)ib7;gL9KZ2rX(mqo(=Uow?*3Q?deojku85QnWtA#ko8OjI+%6`7u0GeQ8WNT(J8Ie0qNSz4}*w3!EU|*n<BMrd_FxCL!aGaJqkV=0S7@1w+gbW(DShYD)9*BnQ&2{y^c8|e_IP_(XE!_ym{JfuWBG|&jR#BE5t=H@4BHB^-l@*GCX|JG3X&w*6pC<Yze}G>g{2u9-8735Z9Z|J~q!D!)KzWj)@i3O&1b8EW5)Z6RRP<LQB-Sq4w(wG+eG!v?n$X9S7Tffh_Lnk&`zcD3O8EHwdYzUl?_c1g#v+L^(~7P%nGYC26ANjhO?)HK-8o1(rTSxms~$L)Q?ej{z$LRiu6K^0=6&6KPGfGVmZxjKm3jW*f8e7__@HeF2`%uGLByb53*`epNCrA_V)cx{*See(o*1?r4zkWFQW-Ns~L`8nDxB15ws=c889)io<Na@*5RuT6=@YIFFcSz1{x71yNlUy0CuR(hvaNnLGLE^ah>1HLArzrpZ8a6j_*gh>mBppmOx4sr_7idAv8YnmKpC$$nKqYm&KvuAX718;JFq763N9ci%Mn9Zu7)Fr|Ph+ZS)pgkXvr1PM89^1hG+(S~jgu<K|UdEggu<kN&fW-kx{;TMmCWY|eBX6ALFe@;hLJl-DSMs0UC7<+r&z|NkjDLM|nC_?)rNZb#PqoBEZhhIO@y)_<?c4aFXT@aj{F%7+=;~BhhWJ<6_cjldTKCyA!2Nk!YOdmKY?uNL8t~<C`G`w5H6=0?nRw?dr1b53gMo*8+ovuObT(WqaB5aM4ilH_%eMT@6Tk_+vt<ND(AFLhO&+Ge%(}Be;;tND<iwzOQEkU%z3V1T#IthZnwI{N%^#qX|=C>8Ey8>|s*XI*-g!NvI%Yc(yyLo1#xzwkO`_kqh62fPWnR{;39G!k}={+~-pL5WD-4oIOiXsuPCDR(AUqpOp#O|1iE|kuIm|<gFq*38@GjFHmOw<8kD1%Aw=!ubt^4hqIGkV$H+--IjcO<;-s+gapWe=1<IgJ~(m(zX#88U3N>+MRfstALdkw9mt%+5WlW+0t9$_|b|D1Hnwf=@b&*1d!I=NJ%cPZ2iixpxr;=Fe<+2zF+v^Nl`z0u*)LGqTom&z;*(dsee`ND)HUx<hL5t6TdEMGsZuZo#iCiGqMUr;#U_(+J-9R`e7sK{SY#HF`py9o9vIpKOgj#e8mOXPB&V`d(l6)(`4zSMCkE-^@VDmidDcR{he0htuA&K4Z&4MaRi%gIY6Q&|=YWZ00E_zGXPL#<8!GLU7D_ULfiIE?;N|yg34sozxui`1eqnb9@W*WSEruC+yh+!)<f=N0UDHt+e?^ok8~giiKAwc-Xu^k1+ML=h#;;>Ktot!VHOk{zfi=+LQ$-UGTk9AN@)#mnv{I{9=U1W*4q5>XeZGAS!Ll-{Oy)i0Pbwhy~qOqTC;+&;qzUTJa;GF?>*Iee@!>FLhg}zQZoHhu|Fqjod@DUNQ}-@KPF~`hi`<UUgp_@exa~P<K;oix)liLRr*dI0-Mb7a(k>>doKfkLLmp=me?-<tR8#;t8|@4TF)+#l+*bp;}OmD3)Unf>7#`{O3Xkp*|12-F5g{HYkNpm*{4ctB*?!JSU%Pa0>`^Q3Du5TeWLmzE8VQ0Ze464Y4o9@7M-@;v?EqRH$A;0%%PXHofRr*z}q{iwjnm9J44Iya21KIfPV@O<y(aLeb$bLhA}+Eq`bi?sm!>RFP9JQ4%<rRZfA<2ez_G1zc$^gZb28@B!s$ac5)}`c-}I1U;c-UE*!D)0hu^t1sZF6Y(XuXL&I(MR33Lp&J|FovG&{2o}0j7q<?v>QRp<04}L`9JE!SQQAof^ulE^#hBv|p^aO#9;1T+7*O<2UDhSif_cycx>_((^GDgHxrV#P2`$aj`hCI(bw?;aX$c+yv&njjVXi^gxP`D41JWas5sl2W>dIgewA6aajy)9FU^<TVjK3GE@ATyiQwG~n<l#w(RA6?OnIjO9-g$~wJ`vfP$#s-h`;%=7=|CrN2kxZyT%uBB^Ajjzp#oHLU1&MSOg-kMKA9NRP$HdcmUuQqH|I^)iA=YBfGLwh3uXCIWf17BX_0!(md`XV7STTdXTNk|W$3}-&?Ul8fCf~LYFfsbg3yVOzM+pi1`$w*H+gP!2^^8ekXNMbTN#V6_atB-P*Fw1iUD0Zmq&%7kwM9W#265fc4dwtQ>pSP_{E4}h`csWSTyk*>2Y5iDZ3S;m%gW?<6ApI7FUV2GJH8<TxtYY_e9s6ir<J_f#uSz9c?&YxsMd*P7KSlK+hE|H2;6GiWbrQTta*_$jK~JDhx1R?JQraNidotKEgU8F+v3*;-k(TShvLOd}7h?5eookt8mo8cR<9}KAMyuC6g?^3rZr(qOapF+|w&7ah4J#xt>@NeFU{N+v^N*mb2#T@WhfABRs+1F=~{U`yRa`4ofsYox1V8Y}Qz*YmPu9xZPl#W^SIxg6VaXB@^$r*F21nBULRMKQdK>TAlYy?W8^7US4u@7ia@7S49H;;t6u98lWe-_z}74zK6efVu{sxi(P_U{teD|;7%?JPo@OgQ#)`cZz^~)C6HIN19#Fp&>xyk{PPh###oXpNI-utsf9D@BpH&_-^;qhCnN8U3BI2mpWK0x>2%qPQ8&`ov~ItnKv8mAUbfauJ(V1xMBs^tM#QnNsz*f`@%K7UINKoY2@a~pW=xd<dCxDlrfvb(YIHqFGx^qVo+BEuMxub3ZlcCa*L&FvMS%YoP`$o@K<uy+QVN4si1-M9@dVNmy`bZ!99%2O*k@uVFD#Obji8UPMu?AmPZM9^hK5#ahb)qeays9Uh1SjyXR%1i@BUPBq$j&a?E1J?CkSU#=yn;GzgKw@4hwoGqo<xDwhdqaQ>$f&0s}MH@OSKjg-CZs0d1pqT*I|qy*ZQXoX=2HtMQ*A5~b1+jo8kr2fg<!BSr=eG-ilbebz5zhbdQ#Wes^|(@&>llv9@I)S>5SP%>Ci492ekdavvd&bq56+d3QldifnwIP0*uRZpz9F~Spzta?*DQJxqzmorARCD+chCoSmppAu6}&noIod#X*SrMo43#9Ik(B*inXx?PIfx`yTL_TRoo?CS0ICNv___niUr@^6~*54}=$WB_B{|1(+9DntxcC<jj2`_4_~gXH9sGQ>xPPj`0g$Xj`ZT?Wg#J~JBITp>P!O@wH~#!?yXBVKrTy8JGj`R;NuOZmQ}H|4RCd9<0SVid?v3)@`jqj|q0^NH(vvLZRsd5}D(`f>jJ`SU;B9~iL",
 "0|生": "c-nPV+mReG2uujOKnM`ATsi+V+#qS{=GOia+k>EaYQMg|e(`Tvkus?SoBD?u^9&xqhN`e%P%^wg(;V}FwnVf*w;1b!L);2ns&>KYX>BuO=D47kl}+VzKHdkb&(hT4VtGN!(AHGTt0@w>$|ho1$I%!SNr7|eJUn5EIjFh0*#_Y>IRUb-9LJ^xvnoMiw#ch$V=QSDl;qG?jWrvD(RD#+&eiB-^GkJcboeYfPe#X_h^4ULIWEXKwV5hxp6FR7cl7@N+mUF>EfX^Ofex0Ka!4(`NgcU{Hww*lsT!)jb*m8b11*Br?pQI#M$sUTH|DkNu1xa}W-BMpk0}0$D*Je%uuPpFD4LaJqZXXE43U`|)hA*#kF_?+Gvfnw&Jm9V-i1^PTXwzK^n+T6J<KpD2NkVWsIFA>=MNA~2g9%X)ku}5m#goc_^^6`HvovU=I|9OL}3iVD=kH7sL3mXw^9BJK6R<WE>QUiqKj2t)ow?U>(v-tsYB`Mp%-}Dty8y5U!7TwOio+fCVo-6{r)2V0e%~zHo5#K7CF;4hIHPlx$Xg+y2dRUQqY+A&>vWWc-%q+dvDnAV-G$S%ig+q?12k!A7>MPr~C=+?z-4rj;O?ebj>27SW<qkcBbE5&M1?w574nE`?frr5i^MiruRTSo9UtRT31aQ;1^aJCReLD)NtY#L_8gMdwQKBa$VFzGA0e9UWhsxExUC>rx=zc*ehOQBu-LjS+XOJw%cNmtnH#s+2U9<l=e&!FfJ?!tE?Zf`UZ`@RNqTTXte-J)P!jExhScEnPgO#gBH~U8#%=Z$G0yGewpsjrFoSB!5ct(M9N1?%7mGkWe+=OCTUX?ocL8}l7V9B4)7A{hZeJKK~}mbDjpXvx7HRKHExBquUY97W$@xH)}2LB*YMiogRgDOlcGw3vBdM*Z)k}|R!PD3!t>TB=E<GBIVj<efS1BFn#fou3MYOw>V#)$i=)wUQFm~&b@3HCWo!n{qX7G|?fPgJz7thBYh5VDPG8Xixk^+;js&%Z=<GB}ZoaXv!NP7glo?s?{GuyP0kl)yje$a;VR$DJdE%Y1N>gV6CvPz(PW&nnkWf@)7?Ao<4hk9+n3O+%0mwTKI{",
 "0|生 物": "c-nPX36dl?4*QVokf@VynehL=u>eSAXI0Ne*i#Zx2M_R2|M~N${(I)OYNh_$+|FtL6=Bv!2Uc6}eFrwWSu6iwq3yY6fad26g4Ty^3$SgV0=Mt#0oK}&6YSMyEZn<!-+`T-NA6LV&j5FwC%`)Q?g6&7V*6TsxIlA=7Wb@OM@ZCL-6{Lp(^gz$K1O1vdn}whGwx|S_33ktodWG;iJg8P(OV65ray}Ju}zBi0Xfo^yVe%g@ZEb_<M=odh!(gea_FdwT7@w~Os}I2x~F1LPhxP;qRT97=B;+$@?nF=5^KjD7)>))VsK(3Hrlon+L!wwh9g#rJf=-S2Nt>R_qhWbEmWH)Z+Jm|=A>x0+MMZ<y2cU)W~{V+gC$218(Pv~*<3uXcW4)it=`6=B=FIdWcAgyF#g86xsMr@=$o1awm|2l^T3|CcFx&DymQi+v+otsjak!nv$_pR*KkBA0TTG6bglbJvkwqL%PJfYrW+G7(M<KUzQZPCaUrqYhTr2(U5c=|J&86O$W6sswUc(51A=gG8_?`3wn4AYh+U)kH)MSU1|#<Cidm(9g+E8y?m#Xv3;|kG6okeQ6{}foA<J-xtaxK!WoV6F>x`^W&q{@1g&IWe;9D+41jEh*$LdM>u?|^9aDnDmXLnO<;l#c6C5&%{QAIq>{>}ijSanYfJZXvz*guK2z1AH@g#QEcwz_{>Ec4MPhUB2V)j{&iM#zr3qtc&wEx(4)%RDW%3@#1pATU;Hhk%zI3<_s{8wij9ds}wtwYtqnJceAgFAovxkz?vkJB)MAO;N~eN$feOwQ}ZaehDyE7~Cd!mtqbdk=m{9ed&X&U?F>lY^nLM8J-1idvX+8f>S64ne?_Je~MGEU#fHJM3InZYR#=j7k*kC%0?_3HhA1?>nvrwH@3lBB{NX8UkrK2GIMQDY??v{8ham!Z7e0W&p16X<UPs<_n}M#c9@=&rut17hMirQD1Wh$%jW7AI&rP9b49U?dh`0T4yWka>NUgEDk3Nn{JFeAUU8{gktfomuo_~U7y`VfD0MBx1VlNRl~DpBPa(r*@q~e-7}IK2Ubyzicn$Q<!$7u3KRl~{`sX)BUW~D;U8i}s2#Iksi=p(ah!glA>C(=g5$~YdV*+L>r3==VyBU%NC&$RUQ7cX+md1kgEs(Ej>kE9@zZ+^&gdSYscO|n`HV3!x;QNUB-1ok$foRiyVJ$Z^Wm;m$Bhl7?{u!cuI||abKo3|qifAUv1`~!p4B?w+TXZ!QSupPz8@W}N!*e^sHo-_(Y4gz!ic2I^xG_^aM{#5`@843s_>-Vm;CJ&z#`=UH)*b<^dk1<8i=CwOyABYW%ls2VV2oRBCQ7qf4rC-xjk}}9L~dA_-5*h2`QnlIZ`i8=1?Fm!I=Z-Xy@&Fnb#ozszdZlx_+ZEvCMv0;bZ>9Y=?YZm&#-z#fx$OU%;ucgBtgjH(XdRFOk&{KQWjxNv<up(EwWrw3-}N7`Wj&dSohw8YM9-ay8@8d$?irn<cVX489<($2QtGi*{iLpgd=bvH%2l=(~;m>(aR#O?3G8dEV#O!g;2ZT%zlP#RI2ziuc#jAZE~Tnndt<4_q+(zux0c&#K=X_8uSPa`?1GSMH9DS_Z0M?|BCDFjDA(>TU{|@sOHLvCxMjz3m6yqeq4m!_%}L`ViO#8&5T~JW&4E==o;D)FQKcA=du@yUUlAM5%F=?_U6xBh@+9YcXt0J7kb?DTZg}*%nnzFgXfCbFLbbaC2D>>i+4x7eAp#f(#6?iMN@>veET<wA~f4Q08M3rD3Tcy?2n?a>0pUp6b*g8@$jH($pia&yS-7+Cscc%fHKshhP`iV?1Sc)U_ann2ZYY9zx2grt@dx**z+EK+i{96{~vw(r?da_Uns~j_qX5C##H~Nh@r7fKEBxWLSM{-VtCkmv(%8}s(my1CD@DnFC~7XpD_iGz**nm%6x=Z;+Q{<Tr=VnS3YhSM_m>gp*p@WV?KCxqiu@Hfrrg}?%{KtY50ssO^aJznfXWZzk!CQv9Aa0(O9DWvS%f_CxNK&i4B+OSyE6eu7&X2Q_KAc!ez?W2=np8tLqOrd{)f$m9stsdJ<WP4)jl}r!Z0wE|~HeBqV07V$^`p7f3*Og5iJi8-0rA8t>xgj#u%WWBgl46J5^%mDB{a01GkICHyc;ysl%mc<mKO0>lxcz?ZSjr;d}W03Mu3N8%SHNkb$B=ZxqoaIN@{-*a+!3UZf*AQ+Y(5{XbPdht1A#|N6iTj5Mr!Mn9}?3MH=@uzdn2~gDS5_N~wsiBxP#RvYy2<q6gQs?Nz4znUD+*6<$@=^Se2mfLOt=083Jdp6{#s5Py;3!v3y)Ww?8V&B%j3@A<kcBr>0-dQ7c+%EN-b@K(a-G1F^bP!NjqZpU-9dIp77#JMOKRcdktA!q#CO*WxRFbb!};BUaXf*N>2}$RWSVJd8n>pCMSyGdFtnCwRPPM^3`RsWBaTBALHvVfeAi{dakZ*Ho{GB{<tMa!=$`a!$99}0f8rL-IK=g69h79@NPeJs)+u=6sAZb9OfQQP3@?~zxbWM`;5PI#sM2c9um?Mr=f$V!Ie==-nT9$+B?#{{SVy;Y{uZ$b4(um}_zI)Rcl@m}<ZsL2DqPOP2w4$7Koou;aR~Jyw()nw5dK2oP?!SKhn?|TxEVSBKr`u5=-4nd7RoBSZ2ZT)c)_h4ZrBP2%I#~$uom!C?KoHsf{LvmD|oKgFs{VyQlpF*kdkl#*A-kXDuO>=6a)p{6$3E`5x5F>v>4$liU3De_*luiR*aC%i{ffh&!#AX+Y9A@ywF&G%RocU8HcAq_M*Rf;1>t12vXT3Vym1SF&Jb|CQ%K@9$1Vz!CtVF8WFGulu;iI-*d*{!ZonKN!o%)JQTmAm4+3+$*ChU^IVh@v<Uip63QB98bYTTLxcv|uA$+#D53~~_>uwi#fKWUZDA?M1^#jqgn~VkRgByWR3WaQ9yk2yj0pHT;+r0XjX@4Gwuo|Au`&K-T|6=11$>*a5;G+GrXGxc4Q#MP+u8?4>6>zYjJR62>vY~C9bm`?p<8&0rwh>xVHZezBlqULU88enn{wcW9mEGC2fqb9L0EXDDb!;X*`$3lSB{u5u=bt7)eTYKRM2D8o*8fFYS~3Nq*f!-Cc~27#ed<@PfcD}sb4wwNU7tL6Z)+nI!>n^%7HO@W?*OA3^CouI?P%w;-Yyj`W_`8xY74wGXIRh?-r@uIf4ZGlPCZFhSxqAH58(GroQow$d$QoZJlZA2#f_#h-Nwg-&7opvCPDwY$Y7=YmrjW#~8Ykc=N`LnZh;e96jG4C*sy>$jR)1*shUOxCa*0i$6wWY<wec&z+&Eh}F8CC+H;Y<0`EVZOP63tmMrn?_(<;d;7IK{Sf=KXFOh^{M17=L3ZXTapnkHheqhIbW0@dlfI3}Q5?~?;XktY@$?RFCX>k!a%S!8BYH-4N`8>#WlxUUzBA=uY82L`ERa)~!I-J}T{&GivpAZD|Ni?Qg5)sb",
 "0|界": "c-n1N39e%)47?CC^1|k`eEs`hqpNIqoung0!qfx1@S2~WANgN;Ut$e{*_z|G5i=d;#5~+IF*6mLA6Snek=Tyi3tK~aVQbkcEMm^WhHg99TC#|ZC3>+rXD7CG?Qt<58<;B8tar?|&4~BAu46BMx8Ysq-tSy|`nHEN%q6C_@6-0mt5d}M-32~kCcXavN_1bJpojT>y-jcqJu1rzvAv@hUN#BN=t-wb47=b6@q8b=?hgp7ua0;HACJ9Wmu*YNhatpZ^-oGqu#$WC_o%+U@(Djd)i8a{6M&)!N_>K`0w5*pCiC78?+GrX<~d5=41y}!<(T)S5ryh@zenc~pNTqxc(fv2dQY`FRMxe%rVg*Oz3=Nk*?#pdo#(7}5Vs^2W2#?t#XNeqT)*nn&_qo-QtP05$xde0<?*(udr~lD=+f)%5J}e<{dLs3Pr8;8X!)V*8fz5lvp;7geD6e&E^}WLwYd^~&9|W;rJ)ah0%5ZD(F?a9Yl_^f2eZyp?}L$*T71p?=v9YWtGBJVVOJA5FaGNWC9it0Aiw6#kg53wy$_I3so=`q;{gTreM0jjw`^2@1#Ba|)<ySNbr!L`ZxvLGB_|nu-lP{)m8X4V{ga>~I!9^Hc^VSFOYxHKv8y}E+;i1+#AVL{V^^?bgMb|@TvqXCN?$OnUW$%dJx*!6o{u749~ior^?fhTN<id+U4<(~Wdy1r{D6pk`W;v~G*emC{{e?rtsr0bv5j1aQi;coxS;k=LVrOuJGNgi#5exIRJ?zJ>@<2n^sY({8SdptL^LY5kS62mWUc5)8o8}}^hyq8Zk{o)H%C{NwV^j9hz=gMs>0VDHa^h->ZGIo3tLQ=Qi(Dw54|)lWYC#%9mA$t9J;n1XZW;H*@^@_Cn46H6V$EtlWIu1oWpeaIfn|>Z0;CFXMhQOHnNS=kGI=69%k*mc+q{OX3#efZQ$v4&-Je$hTFK^^11#M#CRY5<Mze!*!KR)hdvu@8sD*p&CA_y*u&-J?l<fUm4bl%*luW6EoUGFw8oYb-V7_Z`9UE`Gs}%MG~JZ3Dt-({Uk&-&nNUbN45v<&$a8+6c_a>Z6n!+zH0J@(;VwmQ+)=dA@XsVkAz70ktKPVBd&q)dHhpj<BT_Z6)RujW<aRUR;lNrvk*Whsc(w~x?1)-JH|Ts5R-7rZ^FWGj4ZSmm)RZ>0<$#``j9ng3qA5-z>c<4E4Mqe_775%*2erlzBnfC7y;w&aF&eB~YfzmcImFQmX3++fb*Hye98e0r3?Ej!sYI+t<P)r1oc@D*sMrEd^~bT&D&Q4u_?DlkAI%YiDV>Y3)4zP!94)+M+lY>}WkW;|P}UIEXejXfE3gD>%W+6(wZ#MY`^pd0N@%x9PFOKPQ=EjbBN}bP;S3~J%<~lI!rF39VRm4bBIXTtDUt&WTOHsB2A!<Io#^fj|CqBE!w-rY$hXgiv6KHnHk85ysdJ4ZMhhu%G$c1K!E@HKR?(%Qv<^-lO#RgEc@)l~Es|>MNHB9G42)!wZ*2&HW+n?yLe=GmJ!OUnznO3&iIO4sm08`hsG&zKZ>t~QScz~9T$=wEHbg(Z@do!?H{nq!T9Q*ON3n}M6q5<dc3+Y#T6&SmfmeH_3jURrIG8IbvYKF)bOFIpsgP!lC|PmWtX1CDj&3K3%-hV_1o9wvaAH&v=g0jJhxyzfM*9#YNY?Wz&V-<4*vpz>w_2#C-{0RqC6XKr",
 "0|练 习 册": "c-nPZ36kWtuDp=u1p)47arpk%_?ZbnUDclNh;frCip0K9_0K>5*#Fv`XYZ$BFjimxKA)Jc+eSjm&H&U~8+RwR-4`+6v){z7ol9(-X#w?hyO1@<3CQf437fM`VC{c*-)$!_yI0t`(~tea=AP|*zk9Iip3gIYwc+j`ln~n1#e}WdJ+b53&TntF3hT?n|G2H*J!WJU?6rMszu9<%wYyjCw|1M9=W3(>g68Ra{l?b1zoFCwvH2U?yW1VYrk&t*LlmLIb@I?{cb|CmuJ#*iK2Bl-N(>Atwmf3E#M#=0c)lrVI4lu6kkTI>(PxTj-_zR=c<=SZpcX<lx?5t9T^H!kTtLhAJc9OZH@WS-bz;5u)ozju8_*drfqksr?(+(q$NEl2CKwgChwYb>k)XlmQb#_|jl<`KN&*~hCFN&d8wu`px4^!3vU8^25XD|+jWSf1b(F}AGVZeH|3KpU+@0RmK$_V0yJpgT@8~0BK^N@lHPC#p4db>D&>c4f+1o0&xju&nhLuS*w)8j!u9t4eS5`{LlILqMT?;k9!;&8O(hYiMA3G#|;aYnJI7iR3p@kl=&oxqEcW>{xa_y6W!3WL^u&tTlXdIY<K$vCQpD{|r!*cs~;QEoT4H*45($BhKwiH=n{q|6512;j8Nh1QMcS{gPyu)xEs!Iy*pkqmi2rQ}D1(^lcK6}q#2xx~M`Z~AX#)`1#b1e9?cGB?I@FJ+g-cmO{E!jalOoHGHBesO~3=h%~LvzOi9iK2<{Fe*QPP?b8&)o9*Sl>beWdQ#MiD`OLf(s51Y5@hImJW#xOXIsMBmsf?ooS`;9)U1-PeX%nM}jcU;1Ch|-Z;od3n#`VvnPZg9L8e{@j5^R$prg=KPQNQ`E9y9W_waurYnMO@bj83Nq;r_W4Z_iXD8T3+7+y7q}%!0$<I*u{pIorehPRr2=F_A3@~xJAXrZvJmwuUmeJ1wI}Dp2f&K%ke84wB@mJo^36baC^zuo_PmS<H?_V(R+Rw|^oHGgsq?N>M$|+GeAnhgwS$@?G2#e?ZDjfRUNWP!RADE9TF5V&mYO~46{e{8$*R}6=ZS{8N_Zby2ekidqL<cIM=83@luBwLBPraALito1WeAlTQa`^DBbz_P)TLVUu7;@e(Y5pXOk9uI9RN@D8O)M}n^@5h1)u`e7V#@utS45}}3}N-8alWU1U_Z|PLmg@mbN`J&0$Zf)o`oZ@urZtMrcV;vN41nk&icUqcJ7NY$icaUfklg?!)Ud{8v<$8KR)2?Dp(HWT<ff>){|F6YV+PQP&Tj3?R-Pw0k-oV45Q7QJh4wm70O)};ch|Zkr<ITTh=xxKvvKbRu#p~$zsV+qMn-zZx)cK8&Q!3XuAdFC<u0>2$Ux`NpFVy73Uz@jRNPmnf%*%SDuxL!~JA|%;Yx`yj2dHLH#ESF3&o_=7d9449(igQEz2ZUhst!@X7Rz=)YUM4avaZ1tNauIiR8vE)?lu$|yrztpe!nJ#4gR-ANASNeG#>%c)QY76!J$EKujf84P6G!*O@kj*cj({g5K8)D5duy6c8=|K-kBygQUXRjGo#^9!5EDY0&vTY@-l2DtXlm6<d+xKTHJg5+e@+mpGQth9GW=%)pH5JWAkAose0suGn|j4nNxQQ_U144)P=^K2C02>TJ~yEOersRmx~{P`^O8+4&Quk{nH4<Cbcg&kDtHVQ=bFNwpj%#%#`$PINtC|T><x*leRo@>sPMn0mxMb9y0&U|~JAhoDkCOo3#2J4Jk1}&ZJLXul8N@=9vdrNc|iiv^^1z&FKsE=m$A85OJqG)L?e6Q{3EJ)5^trm44)R{urEs6z0R;XyOuZQbWcCo2_q6?-z6J^Q`kZzG+2Pug{_bX9msSsA>Zj3Lxobmsoj#KRxih3`D0?jW`bXiduH6+?R426ZaXecZiSb}i-D7FFGOco$41g+cv2`<sw5y}G%brVEco@cpPVUSxk6|mzMwFnky_fm&(Qnnf}wq0mP4oVa<+=+tgh%B8EqvW!X^`baKlUV{lky35VjTk1hWoH2fZ2E8XQ`|83-v6TnMC0bA#uS%Y-WKKwi!R&Rh#Dh};|(ewAWbHBh2^3A2o#iioz=5yZHBaS{zDfc`uPuMe?eu5?W`AsD=1<#FaNsE1Wyp*szTUB%d=F@Ab3{5LG-^_fk3q-!i6R}()9H9V}vRhQ5Bt4)-p5Ze_}(0IGqfoZ`s;FzpZ!!dfRKPG~7q&<|dIR;>8yRi#)1KoC#%==xGzmEjO-1{?sLeV(Y3<_hPX8vL^^)ib3S~>95+63l+K%QFf72VV}1-#bG4rUm)zNtN28?dZl|&?&uzC!a7P1u=*%(5nJ2qqS+9?_a6dbpi%Um?&bH0F_p9K>x{c)QT9O+Tq3%GFA%-sy`NmN2=^93f5l-8&C|XG_X)ld=Ibb)?MoFr=ZMK4omrJ9AIfDI@xIP44AvKA;zfQg7B46dyYgKz1Zgs^Zays#_C5ZC?Qz$aMXNIQF~4lze(H%IFZlp@1F-FVJtzm=_e}vCO`duI+HC)&2=Y*GBj`tm@PWbhn_gaPzdIsy#+@NE)vX<)32T=3p2X0)M?6LJigHT?t-dSlxWBZkh!>h2pz>Fn5vPB`4h0X}6!nyQf7O;<1-CC1t(%obvh=38zhS?Q@qX9zsO3@RrH)|s8TlQ>O=)iMYA8^Yw4SUE1nw1u|IW67D9WoylT4@u!p!3ys8cnC!d5f+!SYHg{oHZ(*Zl`kM6}o!ox!U7%Puo->QEuy*K457Sj!GLqwGd*@j&m5yX8N+<~=>`9MCMi+2??x5YCxxy-AIoZ`L-w>Q}^(w!dz1wX{{i1heystO!Nb0AY(l7mDx9wy>GExB;25ul>X=B$yG`h`f5Mgb($c?8{DzRy-@IFh$Vdt9ICDWXA+WjZ_8vz*qKbs8Guf(G|742whoC$~)N>M0vBza<IeAYaSG~6~HjGC@0^0>OUVhjn3=1@&@MVBo}41zu~tET9)ml_stJ5DxJ@}t6$!dDq@{hF&(AKkVC+QS4-K#+`^m8f1-b%Bd#+LooCSxUv(uZsLM*Q16e`|Nqtnkz8R|WbbGD#oR#srk6IbFAyG$(FOmkjA6*B*3U(2nUvyx{w={KqDY)^|!m78&hz}SlZ$>f1+f1c1G#|C)vMwPp^qnF-V<Vc(v+L~(-9{AvFy#(m9Az_pASinnV?nadw}w!&A^Av}=w4UFhU3bmh8SCAN!`C$%PYfJc=N*z%H#c>V-{bK#;&RwUFOuME2iYtOB_94hn-Z`9k8zO>BhYIZi>b)?|HXXt{I!zF<P!W+8f2H3qo336>Z@4CqH|j3x1{7^9I9sdvZ(jbHzuAPs>5^nD-6VV8SUYU#CUaXT0O^-%*=i){cLb32MpW(pTGBeD~qSN#*6<Q7i|#5uWc$ZC-=$x}@(P<LxQ1)+&|pLP3TK>c)PFT{rHx5G@OvyoZSzU{!W-M5pY+{U;T97B7rmYy1oJ9~8-mQqnTkqteq3-i7i6-w#|khCtUN5h1!FC#%}$Yb%F%edh2y@Cn@qf;T=O5r9T}bOnP*j0dA(2nepC4-_3w?a_@FAf%km1xP1&Aio9#Z8<kXxWWUaC_?Q~!sK7eAxOs>ZblY%3}IQ;p12<eb{_5pT|?MY)SL&ARILy+IOn6#0SFIdU|cvJbyaxEH6&p+?l5XI%;JRetVercgZ;>t;Rmpop>6N8S`1OLVa;lK3tWyzRWQE;KNdGikL3sqVk91)o+D6|qs70^jFWiiPPX<VAIH`_!KC%`Pzv!PUxP$yNe|&dqNC?(yA*Ve@#?KHwm3D$`Mbu>H?f&6XgPpg#e{#KxTFyX(~2)jSfr^QtRPQ!x!8&u>{Mc}F$sF{{eUJ45j8B5pYFGJdyq1efB<o(;pPGjQK3HkGM|^hWQDBtIF>jLupTdMe-wR@$2sE=MFEnZJQ4*y9w@p4LJgsUVBzU}l*0jSyvYSfS$H7l281l2z>10-58|T`Oc_&+@z^?9m0fYvt!C1R5z#Y_C=uBbM`SN&Jy?qw85MgvjQXJFKG^1JDMF+1&gK)Vxe`(NoJT<hq4<nPnE-(XS>W=R)A9FF5ar*VYq1c^WhI^a(J4v)^#`S~3R3QXeZ&=#7g9wO2NzyTHH!%pGYE>h=>ZN9|Kbhj8~U*b7I0m>jrROOL9ez<TY|UvTF|&DmvS=_fgR)|O(b!6K?W%2$w)DHpn~CQN7aewKky*FzaTzgsxcn(TvO=MsLglAXCOpZ&Ki-3oROScGYW~qQY}WogA}rXqU5Y6K6$}3U@Q9Av+0w3xxG@h(yv@-q|6(F&7)dyxlD;KAe28NLJ;DCE@Kg-R*S%-5b_3&8~g;7htU8>i!^?2W}6U6-{5^15mBhXDmahDN65`Ufp?Wf@pkT_m9Q0q_0*pIiFc(>?e6b;*qzQI9mR-<-h)A5^u+ZSk|-hyql->Jgv5x5R)QPYUQ`;`EB1^}XcQ}SoF`}%SGS^CbV?FBi)Th;!zv^RQ@h4m1O+$|(ZcA4=gI}ffXf&hAH?U(*?4yuM06fj!b~kbV^VvIve7eyf7T{8Lj4*&anFb%>Jbt%u3EG$@z-g6hlpmh%w03CS~Mcj$q~=Y8BZVYjP|gK7IH*B;x`pY<AFpfpd_dVX%mTG&*NtU#K}i|lGCWwOuI9WtkNdh#<($+UWI5zIaA)L+Y!3GVLjCAs9m(@DvP9KDPdUwD@`;%C@Pe1S)DiwCKWEKo)!_UJh4(yj6cm`?ON|)6{zbYW_V9X%uqH>KAWnnI2tu$J;mxN&%;U~F~dqCF=I7F%2Z*-Xw?jwMoWT~y=H?|n@)GW=k<&@S9+Yl8E92r#{V(mnOdm|kI!`iD?1`F<0>buk_4qdX-M+;|HJQXu7nYzm9yZT9I0-EU!s$tZ1jwyRWnM6tAhtoO&+{>m!7<IL`1DH@23ON47G{)>oJ?bQOsbs9hTK+l)gB9v0fEr8l9XuR`RosC!Kr`r_Ycz<xE<oO}@i-R}{lLc8MAMsKbk+KXuqAniTxg35a#PL2wl|sO@nUi*?y2Bh;mBD{3I)pnu1|*o8A#WJF=C;%Zksi~TO2YZt8IYWYL#&Qrv#u_A{qlr*}rS~nsuEhBjkN$jGGdZm7qES;y5I>quB)hzT%{ptisol*>|BaYJ*iKGXUHJ8=V&XiF*`v@VLAv1Mk)gJXFQ~o9Iq8gdR;r*^y?u&9^yAy>ko*DZI*)BNcEsd+87S89vJMuZdTIDlX6>l?KJfJ`0hzMuI2W6x4VApys4;PMD;IeuCl10yz5%?R?I6>0YXuPw<5fRO>i;z*g8~;gycqfomydTCh(Mi6Agr_oQ5s{~^9&%9;C%nH>S{e}%?|jBaG2XLB&wI#)t3b8t2Vb-^Bcf-(DL3g>Bg!mhlP9#2XQSlt%z_r~2_)hR+gWfMpDta!E94gKBHx4kx`qCzTS_o;IOWObVXgEbc8<~t_v5~i12|%DoEd@g5~62Z$q1$s)GP0rkw&goR1C^4Dc6itu{~7;qmAM8_$cd_y)PrCJe8}sI<gGg-cEZ7$<tmaPo2O{jlFQRznykODQOq2;%a#gtr$MhTf}5~>V9XWgY^9DX-Q{Led>haK}(#De56w%3X6X7(Ow?<t0QV`6-PYFUfoh#O<pJayz<-lxvum>$%hwr4{Hrs%O<QWQhr1!?TTQ=*c#r!Smy8SWOR!erEqEnTah2N*d-%M_#dl0*7xct7+*-M@9?pT!Z&%4$EhBS(Wsf?&d3NI@tPhm%2((G^S&{ek;BtIDUJM@87<jH*{-akf5skqR*y(~BKPCjzyJOpmQ*Y1",
 "0|英 语": "c-nPY36k764EvC?B~tfWQu+Tk762)`+sSNgW@N~ccz}mIzkmNO|Fu<DUsw6B)M{4$T*P`As|D72K;D}RX|v3Liq9I@^zNV7FMu|BAGvmPZvnPq`DVAdW`I6>3owKUuvwh5+MeCt;9S1PS-wKZ4N0u#LEhudT}$bK&AQqLM#)#1JJ-%WM`*ZHo3*Nsns!*9!hD%))jsC_0kev2{a}0XSej<H#Ab1t-=NVtYuDydFT*@cxNJ8Mtl5aAbC20fST(o6#+-Wz^JQU`fg?(NVXc);QQWunSUY;zuJ`)xHQ(#2JFVh-m0Ptk&0pB4rtLN)NRiiy-S%jfHa3H9!s?ps8w0V%I(FYaU0Ao84j*9A7FJjK!guK-px#1|PLB9D*2b>hzm~R!<M#InkkZ#nk{kPwxHVs+e{0rY_iEn;XnXhdvfU^vT=5C<3}R!fWJTY@wvM2iLcG2vSorP6Zo{PQ2i9N|JG3}qIi}CR;P@1|wK$@TeZnsx>vbPx$CxG__i-O!MNwgW_HEySSYIau`ox>_g^jw!S#yvrgzFsvOsuTck75<^VBaCt7qUxzVH=>Z=?I`Os1+|dx9pzjVt5N*e8_^VVatEOKF)w;OH)=smTMWKKF2P~X+HK!200v9l&O5d`eA49OpgK|4q<*E#($A)u%@tDak^4kEwxw}wjwLJX*GzIQCUHcvg7bOBet@T20~2inLLLWA$o)Vl9vdE1nZdn<o5;75VQ%O?>wiDkO=&O^Z|}ml((HWO$_O=Tb_dxKSA2kJu`Hzu&=5OPHrtRWFuwcjoPvjixdc&+}qjOLzvM{VMc_J2Zm7W=^1)SSU>UPs0+FF!La76^%~YjB-YmAjFzbaRipX*mgUCE@Uq5Pi~oeRk^4D(+d|#GazC%9;Ev(mKPmQwHPnM0HpR{-&&*Xv@CIZ&P6iiURTI|TY1KAcR?W)1k$FWF{28ovQo#b7hW!ja%aNG(o_~R5`H?6&zxu8-Wk-_AR1dpE#fKE7jTdOWAyJ;?aI!#0e`4nx4>lSSf7$~QSs1CTM|LE>=qy0=jD+Qe3>F|V-^#LD_Ke1awJ-BgTXgsfv^BDYd6r`UbG{COEBbs()aGPQCE1akkAIQoLdmx4elfv13G(uqp&sx4a?n3PU#x7e<sTp-I+`1V<j#)55t1qjXqno{KUTm)l`N#HfZ(UCVh7G=(}Dw56vY9L=hDWw*LD>Q4GhV<PaV5k+7?T)+#gc?VisqsDD}Vr<sPC;L&|61M^Ql{3hR!{U0AmQowm#)b0Tl501=%i!jYoEhrI&@V|wtqpyA1F?{2ap3#|h(_A`QzQV$A)>=OiSwS&TVk>!z-);SB@jf`G94x1?#ddQl=UTbcPW^T6rl^0|Lbh45C+w!B>09{Pmf^~DG!Ll%mCE=G}<Sm?^RiUFj4HQ1=p8A51DHp;k-~IFsR6y$-I)FbZuI+^?61G95Ou>vaZ?P|$&5=7m#1%3iNRA({X(kwF!+YdK+Zw02T#+c6lo6R@&)tq{b45O|QD(l04kN4jCzpKAyuW;*=)JQzTD97b6+G*;S)2PP)=;McjN1AIvZL?o*lYGkk|+{&9UH*<!Ex4%ek?v)%U82N$Vg=C4=BKvJ!XJt71Sre+<w3j*B~p8zmON28YKltdcZnkiJ-e3uRs?qW+7dNF6dWQ)XFvTO>`qGj`=s(+Tr^LIFCUe?BOaf1jH5P;b?=NwQtqw*-un}S#h}#$&wD}86#DFgDtxYl=gW71-6JSyOjqs-!E;@GBGi|KwQv@zbv%imD;~eiC(bJ`m*^#>mL_Gv`@Pp5Qb4pg*wr1tm$4*8nW9r_@V}Ah_>J_bgl?55N;gRH*N*xkh7fh`P`*HczlB&j7OGhR$sA!j=r7Pc*1BYhrB}$gq!E6N7T;x7bwc3k3$Ev2I`)W=l4x8Rvnq@$({ASz5flqj+(re+YjjX2B5@N{rU#ymQ!JgUQemQ1t!05AR^1j-MSRMPJ*7yZ?7zWz*-jS+W}h;A3U+cXY3RgEfnT;;%lJH>2`Daern_v_4or~Uz2NbBRn8fS0CVO-_>-GPv7F);HThAUE~|Yjw5cvp!FdRDsfzzk@3>O8x3Fd8~dU71ER4zsUEim^!fsE*?-O{y6hv>j6L2Gog2%S?EeIDc6-1XiDjQI02Ycb9<cG9S8#cr`OT-zdV4Itd3=Kb;VxQkf3fY<DeGx>Zekb;vc16%!P{7os{RdrXalg-kq4dT0k&$PBRa^FfskY3g7hIdA|1WKUm(JAgf;whPyBYZ(`@#<IU>V<D)fLKvV(cm?G1LU^Otv#TwA{R@PIv#6#8V$1AcG|663o0Vxf25Kfc)d2=qbgNA!PzpP>RU>KHS8J1vZzaBgedUc0}NJz?6=zmC7Kf(|&oVNH9yJ2G;I`HKc$^4#1A$$|dHZm_Q04<GMxDZwI*qao4-gAgWYPC%R}d|_U==j#PR{Zfa9j_CqfF4T8Cp^~9xU3?wC5uqBQG$Z+_QADmngv+OET%4d72&Z+1^}=mQUc-e4TN}3Cdcp|l|2$QWh~Nn}L#3ZOwp<WGwRueZzC=Gjt6YO3qU*uLN{yg~grOw(e@Y{6%k8C~bfb=x4oL$|ff`P~`lYRxAZ~(70Ir#u?U!G)U%lEz3G2RExf&NBhr{n;FgS5>VJ{a*qf2CO7oxsXJi`f`MabzSzJeFIUB{fqTi6RbHlj!@$dr}m!}N53WUd#*-YNcy;lNJo(xm`J{sI}HW|jI--3I>A7!B|AOW$S?`fXm~v_q+W>1yBj`%;NRD7jzSgu{C2c7k_N5rpDhEK~3y<Fp()mSf+hvvDqZlxWQ$AEZ?8g<8xf4sq{A+p8`b5@ABOXFxbbazaQ<=xiR0gJy`)MhuY_aZS*H5CdoHvSI}mz=h4E3;H&Wh-ePD!3!=ajdP6%NpzuS)<*%Fa9?Tx`Mczh1ilow9KyKrEtZ!+K{XIvO$I0qhKp&OMK}_Kj2o|Ti1+aJEd*b(ID}4X_Y)4{p>ZmLOB-$OsLK}j!>)8CI#;kewk*__9*8H3N-@Ja#AkXYM(ciBX{&nsupT>-Nn})7t_Qc`NjBua9(IJ+v<5HC7=lO0b7CS%3JP!`ScVC8uz--QRo|!vlt~ZMt;%K4y1-2O<b<E%m+qmcTAJiqWaqtdECND_J&!h$UsFzJ`W-1`gnh*gEg}CJnMC*KJIpmB)DTOIC{Yhl-Xfe3v<O{QZV(f~>sAiMLI0Jpig;GSU`#|7Lqb!Zg4BxaHAbir0?Qsy)}f1+q9<5vla>lfx*sg?8c&5IBBCY~gdEm_s8CQy>{4=1t)rW@r{=hWcGBtKGDbuc5AYM|6-GrQS|uGtMljXMUnOEgbz<>%aW`<7aYs~5?cyqVT!%GhPmJPiQD{@!{<RC=7VS2lI4_q<)0VP8%hWxdddeBPQ-10ZyHIcLqJ&81fq-6vpR_D39LW+RCOf4WepPbvGju0T4vV(VRLFUeMmQ5mWXZ~PK$N$%CwHm$I=vZX6C^|uv=;RXBO!Wf9I?KIA2=HMgq!NcKeTyh3%xNSqB-L9@75eO<$S$mS?7rvUb1KxRth5dg#8q*VI?w-^QI@_I3<EfRv*+ua;6S7N<UAS$pW&2{>7a~yHK**)-~-Jl^m4=-5D}qcyn+>L^@D@NUiFMpBKA0&tf+(&3EZXywjs$GkS6o(H!d{PFH30$sJf5<!Rz9i>k@|Td3wEpAjF-T{<1jisqF8g%9R4Sqbfp=0{Xc;Am!CosS_$7*a+2@mJb*YFy4bzNtS0IqL>G6;rEXllc~$*GGN)#E3ap(Kv|Xyr?S}870#bcX1P<IoB>8<xTsI`-$Ev_ntTb?V3qye#7FY;`sJ}pOBIIY0tr;!0H<7ASZN)4=;u_249#gkDnOfP4xva8s~{;>C7lD+>iUp5<H7%Dm&vRPNt=#t#;=rlBKiI`@JWvME2BU7g;JaB17nRF@(BN$9R)IqE~WH?#F!}uQ0#pNo<5H@}?Lm#13D`C-plzYdl=q>FJ365%C@kW$h8~5do~IL}HF-6?#lk+lUxb@fTj`Lp>SePl)FD7Bf}k@^)!nf431{cE%>Zmuf!rV@riD)%3kQM&&$dWcL$Cem^aai0FwpEFX7~#U6q4vbAvb3Gx`)`<M?|h(mXMqm4MRV+q>QEHeWo3t3m{r_*;im5WtDorW^Xc%oxP){l5+9#B5$fByXWA4DvqT>",
 "0|言有物   行有恒": "c-nPb2eRBY484%PhrOI7llxyIuYg)<{WBBW<P!@BqLJX{pMU--e{$J-%<CupNqMia{=Epc-S)hIb$oBeMsBME%XzLojLp<5ppxcX*-#myvsuYwt!XUJRyZ6#mToNdqIPK%d>5A1NV^bIwTv`JCTVr9nmvB$7)w}BrLVwxZ(CsASWbW~7FO11r9DAlyUkRdz0tX}(dRu&7S{6!rUW@JYVsag6u+?DYg6AeTl7u2C1IuRk`K1mH!a3QG{&pX&RX8syF6zh*mm9fNzR*Nb>tbG9woRB((;JSY{A7^`^ws-G1~If_1@t;XLjF$t!_iRPGXJiQP*PMo^vsUHLcmW=A7D?XS_Ajl3*oBSj?MuXS>IeYqt!ozGjTJY8yq^?8OwfJnGKER+?r3K7#l!4DwpWyD!$z>weF%>cob<DY>!QavIS!S5jB;DX*BJgdBj0Z3ZQ2m1V4q9u#kE^&6{e)-~RJYoDWy_Z&B$K9tNfpi<oLyn3rKZKeVW8%IOttx7L&WNezjY8K2{%RCKdJNyGXiov;a3oy@G1w#2tta+uKJo!wy<^zr*_2hn~`3?38d5YQhN}fHXz3UUCtd1G7h2A+?-bQH$%UL3gk>`36PEk$uPy;(w$yx|+?y;82O%OI_Y&<lrr@(S3T^l3y{e{&!dU^M4skiwxN2NISH!T%>>r%N@b{<F2=hhs3mm>~~TP_1ydVXQ#Ri=VJI}>bkr}~^ln*zyQPja-U(9=+|UHUi@vBU5;u(}>8IbsYpj4yF&FeUXgEJsCatGA4$!=91TE^o1I6(z2)?Q}$>KneE$V5x$`>(%uyNKP&HwVz%856l$J`tJR}YT6^&w6=U48@Ik2tXN6x0i1}vRvlvowjm=mz;pzA>@e#eY^9X!wI0189OLx9r-4nI=In!@4_FqqAX?V4Yc~k9+hU@+YYz7~-}JytmR`OHe}dfe`s!P?hOaq3JiDpMe`KCyjPtHD3u|i?>jB)&4y?~DGYbpXC5pgGg$!}4S8H_&!x%GLB67*a7(*2AbT7&6N{2zw@)B%DOajH&)|Z5t<*YLo1tTXA_Cq!>%fnfT(q7%YAtt*m4+-se?}o6%i%w}l=nb|B(@r8`8b*C$<PNNEUI#4JELbi$;sE;yR}cN~fx*E=aD+(9M1u1W*}p(olIY$>n*qWIS<Z4R!QTEw%-cNVKMRpYUH=P~wP)=Cj-VLf!;FSt*NiBwO!ELH8=@3sbdxqgz-d?4_JA-gYeYk!=Ksh2)pT#^gcO8Yl^QHS=(468wv=+rBje*xa+e@-c5uTQjj^lw0yk2uK#+VG43qvb2vUbwH<+-ayL~D^xN=)+7~f)w=tpCxI*h+bUprGZr039$7;?k-8DtP<c5H-%*0#Oi2Ob#pAc7Y`b5qw67F$PPh;C$66Rk;LEnKWl1D+SiGKQ^=l_0oMXbZOI5nG)ZRSLuELU0hU+Mhl!%$Du4+X@wc@mxL_fJd?3K2sg-Z69`_xBJ36MO+vZ!CXZ+S_8vJThw%DDY+qx{=#NUVIMwyAwi)f8`Mw54`cUTzG$JjG|4+W&<BFATixO6o}tDA=bNQN1tt&fAsE4UIvAAX2_#~Q5gSfW(F|m`8G`~dVAKdG>X=~^Zr;_96WE&NHaH@LE$WDStElKXR1V0Lt^F(j;#U>DKcG82{%`|9ekt|MwZhnXzPbCs&Mv6$Ry1|*7Ux*wdsjcCe0JZ~y(5ZQUsmW>@H1)urHWY75jE>n79JR%Bm9QF`{6X3wcqgGpupHZoj+Kv&5<S!V=&CdP@3-BR`bSXux9#noMPV&lodcm&#|nd8G%fT88EW3KEja8Wf@8m#`K5bpFGk7n>d@z{p<>?!orm26u|O`Xf!DKKsUXBu=!&=m&F+<CC}wQD7o2`{=f=ZRsP0g^k6%4fD~qVfVz#~pxDCq?5Vg2Aj9<>?!y5qz%q_k$ncS-a4m*>;Zs)g)F3~HSx5X)%muKthO5ZCwFAO}M?^T`wF6v-B$W(e(T*}0Ijuty0+)3>O*125g(9|kcp5tO8Dowe-V1?O>nD0dl>HP<@vR3h2kehck#x&gNp;HXV4poRg8U*|M+U{RAsKYp)NVLM?*hy?Og^y&*W-PFmUJK3Gc1jnOExasd$>fC(uRC9V?Q{RXa_%MS?_zrPPesf0*~@y+8zc3o71G7SOsQ~8w8Q3>zENX!i_toCg$~5@Fv!eV6SSiXtY;gJnvqQ7#lJihSHa1l<8q^j50%@u?fxgudI+Dh4{u+gcUrdN_(H!-dVS7ci&70Tt|M+k>k+(B;<irUeSadDU1Px^%PzLds%&1QNAgG7g}w-DSl!JX1RWPa`A8-<2imX=%xYN1oEwC_d*4x&|J_xW`McGK?g^^T|(gI9qC3iK>_9j-youw8e!gcoJMfb40$5QrvypK7fAuqh3q4pya`iegcHX~(HZ9v@h{_i&_nE233GaGXMn-L=oXdd*E$2kIUyuFA493zQ(e4mUj(8ZY=<=f+j~T|!5I3K)OQHukfLk6Qs)j8;5|u1ZXti21KRJv>jz_TiqA68u!+&GHQjp9xz*nH2o;5OG}yK;YpJ8Kdg3eWyH5~Q(j4bc#09<*<~-9I088!*NMH>%Mw^;SJIv`56Upk+bsjl^G4KfuN1xNK?w;c)ht2qsGK3Yj5I>xU=PmKE*pUc?Ws<{%DN8#*pf=KAMoXvZEqpL`X`i-p<CNkv4-YtjB8ZwjoKcm^{7|YWpW%<j8FzGUr9ezD0^BfUmUM6>=9;v}reN39qA7fFS;wJu1(QP2&2wRd5p+$3O>t-LTQyDw8y6$+Jbb8yS8n+nit<^)h$}_dgbx!CfF5m|y&M$h$2iq)91RX@Bo1QkZoQ6!rnp&xAWHCm<Tr*QN_;CTDEJtEc$j%wo`^j|y;46Qyrm3d!2x<55Kd0kw^2Cm*{53~My}<M5BDw%+j2_=BT9pIzdtmEYuXb$zzMsM<a`E#h<revs&o{9#XI|lGno7e<B79-vn1Qj8n+t+$M7XGHugxw$l<)1E{S#smb<PsZ;wt8r;kW&?0G~7XVm89oEsg2+E{U@mBY)0<42KUBB!GzRtTAwrGs;f*-siI;dFUe3G0x2*N^rsIE09}$%Z8y-e+)VpIh++2axxfyonhQjC8n$=&H(MWkwBWkr4I0zEqs?gBbh*5t3S95ZmQ@d&<<F(U|9(o00cOHL?hrebo{+3nt<$6K88*q@~$zO~fgBW}h`m+{6&=&?Mh)gAMJp#o6q>w9RL&n+Xi73=i06pBf~`hn58|&~Is)P8&g^_EDO!9J);RRgz4^NZm(xOwf*nSaA<67ZadwSKcfPYxV`UIec2#v+rYGU{soHY|FQO%1mt7XViH(hybef$PZwD*5P(bMoWVsI9%yD_qZIIHvw=K_6Lyja?}at3-TQor2Q~u(*W4ML62^gsBuFMbDWM!&5f|vrVMub*eAscz9v<^@|bS4j(cQm_c7=l8y=2oIbral5Vc5y5-$g03r1>1sfxtR<LyyOuRgfJ{vE418S=fhfDv4%f591G8p}E-ePh$x5A$gAP7EPIwJF>E28)A((&LaT5CMRrSnPNY5aw4_0-<I%mk7>Cs;2NQ`OX&KM=)bmSsS!-a7GYOlIMoQya^g%B<^cQb??3{fPcxSA&j}x25=u|9xQih-FM=VAXuSuacbD<LlKti(>P6TJ@X9vg;XM3B#8JZ`@$gYo52k`;q!70ufj7qHq}wz^gZ}<%YFeBYW1_ZSO_eS)uunzULy&E5F*+CVok7@BMijxBI3ymV*+K$<sPA|5L%ytL~CA-A+WKt%)jVD0NdL)dLPM&P6U)YZea5n7iMy=bK~hGhR|N?JI7CyhwT103Wsu1-fJH)g3Aieo5ulH$>lG)ZZuJaj_X>ma<-kYcOOd))s9Q1bX?NLiG1u=aQs12+$x^_Fhr3B$oux4Yv3H|#6<PA;G3>8+J1qQj^*oI^(SY(!GZHdwj8Z=h-%#@cLaxXw3kcq6>Q31;M1J#21jLc0+W2YcWk^{qWk<J>0xAU+JD2Uu6ypyTe{h+yo&DkHdiSic<eU^ABmtqAQl}j;rRw7XX@@-#g9m8qME*K=946t@ikwUjQ|(Shwrmbe(J}U;ro@KBDg}+pW4SEbAG0%2=2&y+&QYBV(T<sNh+d@2lFdSMU>Ys<CUiRxv#b#c`D9@!_6wML={miyR28HiYst(?~$tdfY0=h(3;~7%1KrUJ!zhktr9rT6P=TpBC52_-zd!8cqOce@<~8_Wvq<0zv(*Qou&f#OgjIDKHW-#1fGLf<gbX%7RSz$z#<4&HOn)D^`l%zIxQoGMU+BXUOB8EW(8Uet9FuDYzx;DsjbLj32Z&iVJD3xlnZ+0v55AO>v|=!h$0}|?@ZQ@l7Z)ldM+5ngxSM1pIp|Da*?aFXEKXm&1WA^HjAhj{YqyE#rCyVK8xrH%kG5M4L&kj#)eW*cS=hj;?DfcX$hnXJ(F6ZG@alevRXe*HSh6EYiVPfqqIARCF`Ip@E6F3H1(O;B8V`}&qq#bi{QBue;Sv%;x6_Dc5Hun=0OM+ipVoz@^dGqADNXGcv3L0?k88HiAwITq|S?^NdAy^z32PF(t^)<X1N6B=}Y62=Ax9}59K1yMQlyydhSG*z#0utri&o?J|3yACok)~k<sfb*`<9L{h932e$n#3SEBf6d|@~%tylJs_7!KpG+#_C4&-0?#20vP47>A;_qBz4=K0rVe<*r7qGQ?aEZ571{f<85;$s<q!R~a{4L<T-pAmlrU)}kF1_6|>6J{K$0U}J6>cV=*F&`kD_3|q@gc{u-+;S`Jb(sNh-S6MRu>r&2#b*lG+?c$>VlF=@#6|~};xXQnAi9kCP36K-&1W10IU{^6pU@;HI3N{4P&~Hb5vll|^$F@errq7ApNP$!_L*m-=^Nf1zVks**6TBa2y9!OUmz3vBc7P;6~c)~qWE?h2k{m>%AX_qhoT#N(vBcvI&OQc5~67qKlyQ!^yFNram$u<IUgWI(igBa2WLeHJi-bi@QSs|hxle<JBb8vU~<12c!01lV}14JLoRdfF;AS;-xS^8M~vBhD2;(YD6b<PDLGF9(P>8tZ-VX%?kDL_u=p+HySpABe@}EX?n%)H)Pt!nZZgcv<%^p@W^dml>B{t*_y>5nsowpIo6mVZjC)Y@xeobUm9ak)4(Fs)V^kdLS2S(+b_7jA>wZ)J263D(5!ycbV<s^5d#d2x7g<Bel*rD`6G#``#r`ii=dB=x4k7=I?#S78*u8sC5p~5|9z-YWM$e-?1oB52Kj?j@B`_|v@Nc_?s^U0l3(jNbO~L(&5q_>7xoACk4VgC-hcgJD;<gPkSP!{+BOmBT*zfn`PZWXIp5=Rl36{ju-^Xn8eue*}jE}T^I))vZxAE&ak9ePPu6OTe)Nkf|z$YIuz<D`Vc3c?}#fh)S{*-)=(Bu8<b1NSL@+->sS!I7o$gdzT!^U6z0|op~y7EQVjcZ<6|K^MA>DSP|<*FB%*sgx*B~!W}db$h2S&~KmN@896D*9aT??oy$zFdB=r7kW4Etj8z;NKcWOua5Y76a5SKaB$^_@LA<pnmCErPiyBOA!x50=s$n!Ce|CupVvZrCr8)VNj=<V`w-}zZhaacIW6dT{vL)rx{peauKs&9GzGYE#T0v#09_hOKj%9BZ>?EqQ)Yic_}7e`P%7P;!k2x`rp=tm{zV5|DvWNGXxIySi%O|H1Ho6!tOcR7Ixbj3=QX{3u>tA>X$?e;tl&LS-}w*gXydR)$QeyHHLM<sZAlvNY}`h<O1#!QL^6@B~Upp-IH$YD0h(aRgei5X{Qp_1Wt>eli%@&BVr7Uq&7J2p}Aj&rE)>Kbw!14?Ck^_X#rUz0DgqDlpq!qa!&p`T!cmG>5`!*G|e#b4j;6}d37>1_yLq;0D^rnm%t*{%v{t|#8>b^EGIu|6w#o4SOf9r#IWJ8qT&+tiVxA1zmz;ttZInbyyOpX7=Z!MfdD5@e&B?2O9(g%{0Ba0H@U~?R%2uFL2?VNET7%Pc;x3qckqf+Ago1AMaU*3R4xYwrcqd}s8CS9M24h8Jhhit1++r~&OTlq#c9OERphWZM2@(EP1IgW8M*ov8_8E98Pc8Aj4w4&A|m^M67|+ZP_>1)A6v1t__$~kXbo&vXkcIv{P2!8BXcqS#_=FZHW6Hz5Z7k(^L#Ajdp=qdjO3S$qPP>0p+QUVGs{dc*TSP{mXN?BUPe@d%&4_?*`;}E3EyZ_B&qyah!EExxH$J+zTH=eGej+Ba1GuM&Io_R7noC&h^R&!BiWSF_UgN45ROs&hL@YK?^=;?%pwWMG?Sz=xJ%B8a(yeNT1MUcqT1ekAver37zM;+FxsM8rG9Eq9A5flzru#d8Bwj#?9<4LPRK3u{Mio)A(_0y&9+8r#n!5+6<dok&ZRjeb(BUZc)XFPLK1NemPUvlK0>53tWB1=p_j+u7k@O0O8x%EmgS1)#W1cJMk4zyn?~UGdFE@}X;B7Kl{-1C`Ff4n)sJ{DhZe1reKmW{v3C1A(ocS>A4_fAHI&-CYjlz8)GB$BiD=(J6%p4KeeXWCwoJ93rmM70O%&7R_9HKg9@?WUbJt#%(l5=iyo}HX*Dy1zRrW)5mC9YC?y<FaEgW<DwXjO<)F`(*9oZ!vq~~K9DCygBolK{{sn5NlqLmUk+9*x!M~kJ`8b!OzRjr#7J+!01Vj!HuAB76AS14T$@Qfph@Gll&&-`6Ku!1fW$Zk=L%5WT|%a@^i&~L<J=9ob(7XyiPMo}r<V{$x>tM~)DV#GBDV+_PZ3wVhW)#Yne9MTY{;E(nQe_zba7ym*L+O6;MHO4WDf5e7;^>=YXIOdeabgA7nmd2?mvSLVOs!<Z68e^t<e`~}st|KazpdF`%5_BSJgOL|zklx}T!4eVGh=W!?yN3q*yJ!)PHAusm5%+hkZ?l$9O}rMTR7>6m*TlWez0iut=gl>W&RCy+#)z1d?{NH(g%6IIYVmX0(%ENR@vAk2qiUHw3UPi{zd;UlBCNs3l|oMF8%sj8T6jFZTP*%*9z$`~{5xOa>#i|0XZWt!85}6Cca0@{^N$or84=fDHTVmu_(7mn!&Rx4Nefy#3}%h7uz!)skeETTf3%rN3%_eVX*g%`8VXB9q<`cKTZ^BaTwnmMHNcwk#O>TpVQ9HIlC_^)C)Ki2!1+CX*`OLDBCmlXa3s%w*<rJbe=M0q2mZ)rF@QzPTNLcMRHBB%|HZqHA|GHHNvk+PE{HFplchZF8u=nb^EGomR!csU!`1+fJ`S%XRg|uE%h^1&T+B1?7^N7tFl1L!eoHcOAv%|UUkzMp;!@oV`cu^KH%f?s#a;f`nKx2ZKCWUEBdTFOBd)E>h+A?5M4j>^DuKIETRc51BASoifaomZ8c!AVrmV)die0I&HtwfUIHqi!@X2wfYADThYOu0uE$b#6I$f9hv6N0trF_>&G5coKh=UW$vvY0yE)K%}8xaSgZH)&_d9_wKUnim(_+0s2t1Ub{Ax4+3;O~q73xHPcmK>>gOzaA5XpB;LTtRC|7XC(wN0zBkz&%J_lbqr2i`n6pJs-ZoI{5!h;1M{IzHw$zpfNQ9N0Pj7W>HX8;|LtdvV;*5cg!`8LRk_mkXC({trMOpb)pQ`M&Gl~l)y73@5qF{XUivNAZ41J{3?{X8N4QU>%OHxQgS$NUaO@_<*xB?G>NE29OK3Tkh{h2nol@p_n`~krw$&aG#}4ZJd(*4RE)x3I94BxF`p6FAO-Lp{uy?qbm+Tu3|7CwUsd^|%5x~Jl%IK59=3(3)>-0Bg+_r7109#2vU>!Mln-UFP5!w=<(XE9YCXo(3(3m!KKW@{MA;_7S|P>huCau^+IN@AU1O=<wRNel<i$8<mz>qY>l%L7b&GItP_paNI5qksSb(aVi9#z3%TSZQ4VEsy^x|7%KH#XfnCipZoe?eBuh^c!*H(D-s+g$4s|j&!QfJBedra8n`1Lw%U}j5E4UMYMjw)T@YcjqOt@g!~zeGB1ce#cUHT;cMw8ZiVu!{U%r5(g8J%WD&5BtgQeu+f9($?FyX3|pc8n{ajtGJaV(sOEEbe<ah1N*MvCplQ<Nk}p2EYd2ioBY&OMTIXi;+v96E&#E{HS@(aT5oZ_#{OaN?pk3fc9XwwFp_Q!Slk)aws%EQx-@_?-`kN^A*yxK!7Gt;>n8O<^Qn~Y8gF;%(GF^cu2M7~JTFQ_RKrSzxQ0=L__A??hP&2SBBI(1eHUfCPt^AkyXhS(M~}FU?rR*{4@%FDJ<@l7qveyW8^<crM&=scQ2s+vUWY_>eCx9M9dq%aPM7^`yhOzsT3iM3-e^S4t=PJ&)>tB<mau%_RFl<UW}v}pwB~Od5B60Y<WJ3vxVGKT^Qlzt`4&dcmos>#n3QV`kd+R(@b4oUuObm$wC(lLZ|<n^@tImnbKGx7tu<bQf*!>hjn|XB^mGkTN8@dx<V7XU;M$HET*Hp=*Dy`{&^j;L`sLR)#xYX&`p6}I_x&7ku3ub&z4mvli1;8sbpZ;iC_2qua#k0(;u7&DerxUI7k$~`3%OyQF|*&GsZAD4CHR4;L61-(q8dgZ;u`d}!H@Z!NE^In=WV-I%V-6<)TZyo*@~@IQ!BQXWN9wWDXD|y?vzNyOC7eHh-+=}8%9#}#9xf?Rd186<Nx=G&)S-$T%~z`W6O5=0c~SE2n*I^`8)!@@0bsB;g2Xoq{d%Xbw^0N2iAA>1Kw6Uv}mPVqh=p9)~?#*N<oWkh)Q$aHI(MQYrNl2r#8qF&f<LlRYX+d&l`mJ+Y-M(ow=07LDx(%IXI8Jz&iBeQPO38S82cw&5^vomK$*mItIJjW#?ULcWqv7EvXaEOL@(w(uf-6wle~>?23;1v<$rBFP7^fI{i(3##s^9?e(Y7Mr-N}Ev8;K*+}m)*N|>b%%dI9=?-h#r4JpE75}$N{!LVGOf`UVMMx^aW=D<vXdM*gX#|a=j0(B8nI+JC*y#?r?vjEIndff^x@5j{4NOi9=Po8omy^@Ia(0gC%nPW3BzMIqe6_^?OG}^5V{mlNBFZ2gU1<>2G&*PL8fAd0i9bpOaJQHxNT#~8bol|@!2S_&O|4*GM{?GKeHszggmbm-#~Q!yo9cyH3BK@qtU(;g_ln39@<zS`HUcFgS`m4I^*Q~*1P!d8e@(|<$8~0foCqr1SMH(qmKp#{)fEZ2#w3q;4NJry1^PG6gEnw8zvDeZZQd<ca=+<4;#{X6|Gy?0#fdV?E$mshv@*>EU*@;se0kg(rN@%R(z?H~CFM+<VA2XcuG`0H1g=)I!+P~i4tiI(TTEhU6j-57+hh$8&iyqfSlUq=^Z{yZzHpD2*vr8Qeczsse8H~SH-bavl-5VTDOxnUO6}Chb@E&G6Mus*lx?j~93rBY+5_&zktNF7p}L6{%bDe!axbc<cI3!>ZL#m-3rl66n)Ha)+Zs-dDyK$1lixZcSl7#u9+vpsHA)s|QN&{XDzWe8$q1RJmRjz|zyJRGA8X`I4*",
 "0|语 文": "c-nPXS(fA|47?CC4<Qh6mVSNzYfMB4T$%3akE+CB(7xeczkbz!-QD&m^<P^y>-b%WjR-;3wjXHK7!z0>bL=jxTea1QRi7>Qb>GX&Kft<oPiVH@OxT*yP2jNVeGxQo)gyP-?X44R2AWB+?a^BkIO{%aEMnC`&}}SBng$uGc0#97cY@o(x4=Fjd(x~nro{A^cDQ?6dmoxJR?_U<VGVH~t=E~tgVGjFi`~`|7=5ff-ujN2AZ<1Fk<%iNuWfrC<~!1syEf}rOt4STTqg3i^CX!0?n%xeZ;~5h?ljQ0ky_6^V(V;!p)4ISJ-o{i&F4NOW5F1Cx<Y|u9H8yuW7Dp8#u|_}U1sf=7dxS?oI9h%IX+wL^tjE{jz|^!7o!Ch>8UlM226=9_kQ;It_(D52)}l$I9K%V7+vtj+Aj?HwMfi{A7eYMO-**+>)3TdZecO~g*6|;?%6tL7uH~i!=u*W!m8JU;eF^V9A&8noHE>B7-VUb8L@OjDZ-QOhQp4bdtcLv{O%{$PQCz}^BnDvy=vQN?IcUzP<-ep^7W82q?ov_wRSr!fX26UZMLbj|HOPU2EVig<<;ZcDoDLLzKwUG4;v%GrnPTh-~^a_`>cWe#jbB-PgIl_w%jBMl41A>$XSv745_`=kvK;8rQ#J&)&#gJerk=_$3L)7W-DUU{a9-CrfjXd&oz!oM_bAdXoUKfwqIkl4Eh!8_z1;G)wM#;ed-}g79*n~x7xwX5Y8&OtL0Io0XBXr4ANn&7^1gbJP6XmGr_FG1W{@g9q`*;?SOk{(!fTe%`cFGx7t+qbbhp~Qpn-y4=dE=RNSJkFQF2&et0Ry{{ZRkanNyC*<M!HVfDz0(3&%g2r7Zf%@0Zqx{rPd^wwo%<kwZJ84BY%RvF_{sBiP3YC*ogflqr92*)Yjf-b&bpWEf94#!>)1(agKqP-qH8|uVXu2*!&v(xKH$8Y5N;e%R;z(^3TNwCA-w%*{FGcu3SCF6p4ucU<m4sZ0ara)}4)w)tn8uktP3R#%N=enpF!Z$&b_G@<ZO9gV<)%t#c@XsEPFCg9)Xx(lsI9hWPh<1D(bc>K<kgywIs3dd0!R$QW$LXNnUX0M<vJ`)c^njnj2U~c&)I?LM`)v>m8VKc=={l;`+4%|XrTA#!c7q0OFIv`66tN@cFc$uohfml21_KFiiS;Lqy`%PKbfG|Bg(6!Cg1EKy0x=}DCy5;`MgfmG=P4pqF~JB#RK!~%mDK~nUbVkLl-Mk4DCigKxvwsy&4FT{8u^od18Kh38${BZ$`{59^$OXS^@Us*B*&C}&UDYGI50m)!M}i?j4%_;nd1}ubZZYr4onF-iDD=`tl&P(b3)fZ>>jkQnsX7W&%P8ejpi)t{WKG-F?j6A!Ly=Q9y4Qx!hD@{YrkN2(5FD%3ho$pQ{0IJxDk%Hwlk1=zk#cXHPQMwfBI>1nAiLU{;bPVF0}k=M+fwRIg%`DTwPa($Zmmvn&S(kY1fDc3Z)%d@srB1n$J+rMz8V<o)U^d<%i7zDMcyL+mA{M*N?2ghA6zg3QqXK>;a?4IsE}5|Mvk$Jz{P)d!-^eYaEHr^!+W-16KA1dyY$;fI@NEAPZ7)@b)XvZRc@Q?u6ba6d1@nL+MP;0+H_-O1QT?K8N{pF9xx=Dh6&&k(Y}zJu;baEz4H^|DZF=Pf-T__&fM>9KB<;H_e87Vg@o~da%~}l|I@JdIkyn&e`55+UvMY4k$0AMBAF{K~W48vQ`oF{&bp1Th;ZU0D5O{U-!~XHdsDU^mxBj0`;mN^k(xw1KEFo2wLy&^MU9%1LFrTw1C$Ckc-&4XVvKb1c7r-PJJW#D>S~!?&CybjJ(|Se;6u4-~K-RiLR*-y59?K>BEIQ+hxq76B=O68w2LuJGSB~gu#@cO~2z1ZWcQ)L;DIeF~lhCyjDzomtr4E5=7tZm-9NaL+n6h0{RQLGW2dm*yshfAk`c~c)@cB0Stud;8xfGi5W4jDxrMoWfct%X80}4bgKmqT<wB27o^n=KX8~uTJ(ZTE{z6jc~QT|<b&x{wHD^aEw0ln2-7G=xh8%JWsQPaj_>djQ!6M^^w|JZd#*?TWVpmR940pi?1d0`?$VO~tXf%VSdtOc$yHk=u(O|KFG@iadvpPz2zErKzTm*lxIQ|Mg%vz$>9wFbtKjjs<`Q>G_*pp$`XH^#KaS&=iXI}X*P;YKBgBwvWQ>}D#@g-%E6QB7W%O|MLqtA;DwjZ`XnY0*98(v;WQ-=P?*;s=x#X|q5?n!A*+imn3AG?s@FrczP3ft8NH>jTn11-gC9dh{T>8L*UkIrs&%lqQi(i;8moVeVC0~}fUd<Iv3(wXJjsb(n<_MCVORxn4_4lDz&Ap9##dc)4rUbBJPz!|>`NG=SV^9sTf(VM7#Q8q-M4azsHLx_OdUq0^L}W(Tv0}H1oOSSn_@;QzmE9+VDJC=gb<yNI@{@~@F!?^ipQieGqP1u$g#!jr46OK5oM_dbr@<8wafigPRE|Qtv88nKEu5V1{Ys5|HGL=GM-9CnKf2E=r)1=xVpqJ#Gc6G%ts$v9GnjfPyO4~tOfefZUnuGEzwqPU*@ivXNe|3{-=dmkEH$V#rfkN4tXOiWGMd3e28$F!o{_2)Ge%xxjiMHqE=Zf(FhKBxNNG1ui48N35uceN7G#wo0LK^!R4Q0{Ig1ryQ`%;M)T-Vmr&aN!c?|bI#0j3%B>3^eFm9S|E{1$GrbtU&fFoIfvaCkItZ13crd83M!I16fvPq6>P*fV@1QzE7PT=^?(|BR$0e6T^m1HhF*kq|mS`?Y0r<wLqLQhC=c5!R_3aa-q6LB9`2`R9SNRo%#_mR)mdEf^QLm@blKtzgFvvh&&g0)j!9-}2zS`+w!koq)Wi|>L6OFr7rEV^dG-k9{&tNGh<iEB7!4&5@i93_theiOxwsqoT=j;$vsT^R#9fj!tMA(;9|18mh35Afh45(U(xV~g&N=LrNMfu#tLwI)F*McPtVbV*-9S0`7OHo_VAk&>Uo;We&^=!y8gzT}E#%qOmB!hDj~$2Bj5ks)*pIx{@;Nv7rBJm#fewO)l`?Kd9zxlIubl(DYHv>6xhYdsF}qKj1OgK)fIAjgXm`|)HCleMOw=#<STwc&fw2x?mI6L(Q7&G%YKBfSG#qa-K&7&`u$j7rUHlMFe&S5-o}*f)ihqV*{<EHH7>Gz&y$EGv!~2dm`gIa-Aowdzw9(7Se4u%&FfrI&?xWTo_M3cjwM(x?Ca{rf*A{kJ>",
 "0|课 程 表": "c-nPaSrXj1j=Ydw2lwSH9ew|6OfDcxRrY+?7E@e6089W>`QLy4&HtpG+icJO(myGemgj#Dz+CEXMc`a@2RPCygJ7;>)h@84TFMf*c6Y}z@T88V<9P|JJ+(dwR!p;+z}EK82Kz3v7#t}L4X-Wlxed<TlO(F8&z%jf-gEVwd!%YG)ta@TGTWR6Yi+$5tbJyKSa6PR+1G4dz2=qL7TC+KIfNhBoxr@u9tI)t*4EP+X`j_o@BL`5jsV-J)nF@q1-QD^nP#fP3aKN-j#6DI_Fl`{)h3$Qa43GwQf-Y4%yX7H_nsEMtz_XdprPRzOC}G`GY@YwjlPzL=hmR6A77|*F3<S_Th5R_Kxibai4MlvC_Rk1(81uW$Lt2R$(>@x*2`MLMsA^^Jo3)M;3?%T4l($s#m;L+w?81rS!#G-Djk0HjWu{i6IOSP6~^A({UA}8V5ge9umrRJV56R0U~FGoSl+G28U-guSlZ#FA6a1V@TZT=f59LybRP39c>52wpguz>T)yR6@)QPjha=Y6g|vIv0$CqJWT-^YwL@K;U)aYEZ8UfLL+5{iu;1VT9H88(A)L~A*d~ptUL8ib3^Y5HhJOU03(mn80Ig1q>hQ(D=4@4y*A#4&#wxpi$#9_~Y5E6D(%blkAbkJYb@~UsH)P+d9bf~G<*mdwc2upg%_=(v;ToLrZ8(a8Q}JW-kHmk$uD@U`&SITESYKndxBmeHi}w8XQ_51ly!nG1pVzqe!O-Nnl=lI83-LK<A7TH3opXz!1*Y6z&|D2vY7(d^R1V>jNA?*I;!rAYPPy2dd^mPt$}gIdZOWmk;Ik{tH}j>k`uM`qKYQ)K+8V`L-@O!vHb@W8Gl($JgNi@qNwEqvIF`Y=0XnS0rISa`(q`9o@-C^@*yDzN6xqNEB^zve;Y1NEtwl#@YD5U!HUYPoax$11Tnxg+9YHffRCwynt2x~CKF)RyRz^GCyCHB>1cM%Xxc<(m7zAUszTa-5kd7=NREc2bxKt;p*&rO(LA5eBFeRsya$QanHcphm){6C35h#MbFt|()FRj;h2xd8-$TJml8f2^M<R~+E25c2JD;?ap&uAR5*gDdTSZD6(t<Qq2=*?RM7qH+iKG|qc!3rh8X5Kk$KYHw(S=CpD^9I43;2}?$Ni@zzkSQ7K^d4bI5kkndL2O?ROflNr)pXEGGggr<I5xh)I*`{GoLXAR+ZaI|DX+jLwB^xonEDImY;W`E9AUYB7AcP2pyheQ2{J-}4Pg*N;q-q2gM5&MUJOCqEM-R(r~@H>OM3^1ev&XD;oPx5xKv-Fn}UP2u6j}&aKx{DHUqcYW*1=N$d3I)mJG4lnPEqgjYyJb2mlA%rYC54)T_;9B7@TF8fR8TSMfnLNk}ee+1`Nwb~P}u37fs8JdUmq{+&4?LG9~+%6?M9q1o3xO6kFHDc85t$m7af`3FQG&7YpD#c3-@0Ln4IJ;5DzJg$g5(D|lLaLj-~ZTtlV%eqwP_4qO}^mP_P=2Z>~T54bC@PmHaFrzN$HI4|pGtjoXISk6WuA0j<`=$k9Lahk1qeVcN`K|@7oiZ0WEHn$sflD~xmGp;H@TK{Ky?q^IxzisYs3Mg(J?jhydXGixN6rz+FN%`-gMruTkq4ujvxPF}-8o`Zq!1TFSf1mDGCq?34J_E<wGo_HnMy?vA4fx|jYI|&WR}N~vXTOo=#As~w#AQ!ER=B?-I%VQLk^`Y2Q5*K$*&MRG@OUw9x>=f`PpX1eh3SpLrLK5V;|1K5gANV3TPvpo`|ka+s3-bYa%C!(dCj>@NZdUEwOxpVwTTboj4RfU`FOM0)+F<FHD1wwbwwe+S7nQ22osvZzP=5sBWR-QvX1a)Ewy(i$ychsxzNyS!!5>Mf&&=Yw^(k%KtYI>0m$0<GA~@yg|^2R|lAn>fxQixrnCwIxP&EA`wB@&c7%OHr8=G_|tUkWvYKyONVnBQk3~C7*qS~I89r&^#dY_*pc;|@d^-;K;EV3X8nu~p<WnV&jFN!kz=2{p_b@~<SLTA-FBqIAAyeg$Y96%f5Tn|0o6vr^afFNmLC%{O&VX$Kp9!zeEH26cwEdW&HVO8vvXQse)}cR$L(LD{|$Vdnu0VT)n5>F-46&$TO^j9&Z3Z4N1|Fgyxwe%oc@iehB%oo$fWrO0}h$%S!9WRkYS9_MMxv;GDVVPzhIpVn*!U3I7lda7MRmLz@3UD#0>Wfl-M8tPlLfPE|`$L--XiIHtM5&WCGFUFSVHgz>1Gl-S1IBjVbnnx6E>8?R#qPdzH~I0U;MsXhZUKxeCv^(^<*6xT`aeyTRoHh3yU99U$1|sIxvP%nO@56JJ9M#VYS5cyPAM&m)S8fo&UZ<gy1FyE#EcmADUvGWmI>ZZ8aEU-Hjb9L*Ne-8Fa;qW(OhRAfTqNW7YFKzNx^&#7)(0g|cB`)KGs#R-VgmgNhT`btW8CGZ*=KA!7)iMNHWEH6`{e5<LyY_1EY4R>EZ-f@*6N8$~q!dpLOFQ)eG+21f2a`f>t_yh8ujn3y{c0?sX6am?Rq=Wuypp$nLuGMDN4FXZrj7}X3FBIFI0fu+|h!ZyhMV64w+1Y6cFJ;MTuFP7`u@-9H6SY>{-x5Xr8Mn`arU?`SeP7DDzQtOo!{gW@^^CHFXp5>1aW?xX@}eE7a*67_<#lA>b+U{9)z1u3&1tn1xnlm*cuA4xf?bIeG@r`R0oY%M1&*-G!NyFs7Zh|lLd(VWO7$#*$%nJgwXQ@b;mV92F}g94$iE<lPnU1Y!IdCp493|r1d0y=-vV6_NqL{2!O8%!gPhx025Fr*VlbQ?fqGgVy`sjt?)ME|N7dbK`2xkldmQHhQ>@hgK$*P+WAB`=L!gMuQB1UvkMkfAa-G>u0{w+<Bnaz|8F(eL?rL$_f#4E3&zEG#U5*kGLXPvUFLYN_GIq-14<MSMwezWE<})v}*y5|qNoOQ)Lk$>*Xza6NoD5$|@ng*HXBXtl-=m3=A;-~#ddk@ws)9Hevmcuy4DEB?%At%jlFvJeGv7gJy9`;b!C8(TQz}IN?_F&X?PEpuJ?`0tUVIaD?_9rp;e0Fm0uiF3RutO%xf^TsqBuNJFsFGOB<V86rEwl7cw>Qj3g$Pux4Dod_hIslDrY$TEetvr?QyfXKUM4py&uhtu6#DUaz5y}EX}mXJm}>zOf`b$5m|Q+hT|1%pa~^x*au6*3~=&$l?g_TzN?jeKK$i$YRZ*(HxUk!P9gER41Gtri7LzorDizO>5Eg@!o?s&Xp;9SJDC2H9O0m?xB`5YfeT4d+!mHOTFkKejN54t>N@u)*c%whngngNqlYnDWX0{HU$}vt|8p$4+PQIjqo_J&<iPt=;!L=IeDS-~z#X5@h#wmHLffZipU4d2<K(3$UD~%izNzd>vP*k!kNOMxX4BVKnlBLHbNCLY-`g5wdDDp;@_=&<HBn?Q&xzoAMNLz&iTrVV2`<wkH>|tdo(w;XE~#8AUa*Xv+RtdZ+-g7T+}rNAMDVb5(z1zo=Jc(#bgt^)Lrqr}t=<$F)i4?DRdka3a^YeA0r?4feGShdH&qg!bpS42eSb+rmc`;4Uck4PdYAXZp8)iWRVAq0<H;v32v+U+Vr|KisD?hHw*z&9^~#StADii?2)%z9mz>{MT3>DeFvYjDzr<vv*sJAVP+#-UoQW0C{|DaTFL!-|OO5{*ymP*XzZUvrzPt|qBg=TD9#^Elf}i29h2G#5>962t&iAQ&E!3E+t*^^CrbvCLd;^!4ang2}MtA+Zd%yWA97V&C<hB%USQ?^%dx8{BVz6?{);!$i<d!IBvVC(!ZNl90d_EpZBZ2;la|TAx<vA+gwV$2vh@&#bBUgnt<BUkwy&r^-M;QqmA5A?%B2K|AVmxPIXSgRaQ6>8;JqX3RbcgFbdtjOp_;45Y-tK~0W#R=L0~7)dQy}8P8Cj7>f^iM#lMdnq=CoM(fqAqC2(r^7qTyaJJ5fxH1+*Q0qRknz_|q|T2$H}bEzs~#@kigqKqnh=>p5}h&4C(}9!=w)2_)`p#uWS(E5sABp-D9%XM2>yp&-CyltdrVSR_13n2@UR<BrRB;t2WvnE|Dww5lXEmUD=Zw`Ar(b%Y9_8_qV{1Gm>L8j?6f<LTXOORNG=hN+ZOuPET7oCDT_trUzg38vClK$r#w5+$KDM#AWy>mb`e3iCL=;Sk^nbLP)GEGI9A5+EvvQ{abELY3SAp75^d9eX`eVVzIIdkWMl{(b!8r1Ef5KA~s!Xqp70Y}Xm`aA4t*gsIs_)<s%gyQk%x_0jiLj(|F76I359Jqq|O<6pG+I3E-{x-04!Gah9-h(<j<Vq`w%N1wG2w-DiVOH%ezF&R5l2s0lg(s+wL{;3UyKRO2w?Ly@~%MUnmen62%;iO=6S|KO)KOQBNm>08Gs+2-bi-BAT5_NkGv_>P+Ev-K44$9}|;ZAHx4^UTsN(z;1KT-*hmrKzkm|r`F5}*oA+wkwB#F8Hs?BH(E8P;+4hvl=)!4DtYB<S%`h6g`ILyuK9lJ~-O@j}TzAQ(><jZ;3|!k$=KZV8{n3kgJNKqc%u<gB^@0)&vM5Qu+~mFp4NF8U~10z$>11a5#ipgryx5O{P@+zzIM#bm_s&;;G`az}BDu?x`<nJLE^CKr$(%m;cZrv*JC)5aeg0PlpDil9u)p8ZS1%5hMpTuZp#YZkZ}p3XbXhn~%?7Av@gF|D2zI7VY7XQfvZBJu#>jh>-*WGE7j@;3bKmT6M+Vcz~3R~~;Ll*E+WKLo6#NRp<08UV`XuiJc^f{O4la@XT3{`nbVj^2B9SQJ$+*3+2>H8I`GvbS))_irS?Wc=co{aY{i2NEpIA~_dVfIOl)WMg>8d9@?Z9zW+~)dPiOgT%_WdHmj9NI3q*m3pzaYy|Smlc&{MLTgcHI%gWgu|9x2cA1FwfH4TZ+2K!5>$bQ*GL+WSPTOg5H`<l=PWibH@11+&9`#OgP#)Q#a~5h)v%tmiL_{l4gV33OE`dX#_x_OuaU7T2JxhP|UI!_6vPVBH+Msh5wOaU+EmrA+*M96ptNDi|Gc4v-rT1`;9tSyyL<=huaf@C>#4XN1+xv%#3h?vVJ<;aJcjd|LcmZ+g&Ev>`^m};$JiOp6mF8CG6A>{Qxqv*-)q<sks09xx@Q|W}hd0%DA|hYH%E)huE=UUOS71^9T&^TiF?tpUO9n~I;$N>Kdh5M{nsA<E|74Qc2j7bsh!=8&^AD|cX5kF%nUziP=ShWUS3S$(9x#i%0Dt2NyIqzHt;|`x-jbGL56mf;v4zg4ug!Ti3w)ldgwDp}RX#fFXNAsSQBI4!s2BN5frsn8yxiJdw?#eA+oCS((KQ1zW2S><<`dHft<LaVs8895z1Ul<SiohdyYNTv;A5pRo3Lb*6RYUtpyI<?*rWUmr6-?=Xg%@=-j~}_;I-!Q1W)!)((pH)=xgpd-BbAue?r4w>6Q9<hgF>IXgA~Cv!=6K?R}ncl%M;kem5UUps<cg;^Akavm-v$)8cNy4n<6B9QxMD(N6VVx+XsQ(FC8yxUFryC@&WdzANHuKdsZE_tVd8Bc1>uYB5paj?49Oo`T|@v{tz%fG3qLd)>C2j^gsab@njB&n%~Gm(OXGztivS<+LW{kp{&P<O<D#TBWdf(Jj9@f)d!$^d9P4r%{af;X(3hJ#ma|N~Vn#*|eS3?mE-{zT>A7t%|r(A!k)wsgM&-MASmkf|ygCbTbVH15}-2jp0~DC-q`)kHbzYSR=-9jK(SfgAE#dt=a3yJBZ<By9Mo0R`F6H_aKHB6>RRs-j<B>aTO(;iF=>~%CZYf0pxo=n~Q$LnQTA$*to6b6_y!{zRCBpgI4A^c>$uK-kbTzV6dMrQuIU#)Uqt~wx|WlStS{zqI8y%TA((xqe4AH`%a;8^6^AO@37m<tlhe1FZNc34Zm(!&({F_9|jd#tjdY1l1{Y5OI1lfWRYGpMq~AEvy3T3)Z#2VTIvO!sA6dTa@MO@YRJiwC2AH*wr`7Cz&O`ulArtV>It*tSe+|d0_}aD7362|2RuFgy}EJsww!#bx78l^wpHjy^e3H0^epIE9IN!yqGhX~E+}q|@E*;nL>=?Gq+ltCp4IOvPlpiIpLjx)sbVSq4~g1Xw#W-u2C*t_PXCExtRez`CFb`YM;w|Gw^mk`dM{mr<Bh1LUeHE$b*CpHdWTk{9o)iGPp1X;R&PaE?SY6}?8QB}-sRr-UTh<rd$fn-=DjP66+WpA`Jmo4B6>%C!rJkUUPoQ4N*2!gP^Sa@;rI4y;_%31f1#)Hz5GQu{l$eI>pvFh(kG&fkl~)#JK}p)UXH&X{%EPGyliAIobtN8cj^SK;ob5noz~>d0%uZBMC>}L4c|NPwqfzTR%b63y|R0!W;yRTD<E2)7X4+M6-J3Ycs<HLAOA#KvvU<?C3R71uD<X7HW9t!4Md6k@u{wQcgw1rJtY}yXYiT7fb)is@BMp!>V=3~>{S;Tz@<H8T;sN=OUk1itz~^i3ws0aRxzzDLd(=+qtQ;QbMHd*j(RD#MccJFRrDA6nW`n)l{*SwqEE<Y*4=Hs{*q{A`iy*DCzxD#IkKKJExxMfOw&{O$J{EmY{!$ygLxd^rQgy&9shO~gV{gryYw?%gXk$mOL2u!#@Vl0>%@){XH1MK9;d9u5rJ&Fg3Hyj_H%Bj!SOk_)MY=d8SkcdB#94~?-e{h|NHO1{{u8;Eg1",
 "0|越": "c-n24334Sj4n!|hp5O|SXX)tsUt=B;VCn1I4y#3Galx7Z_2<u@^1oW!-2M5d{I9K1%KG~_XyZ&_ZS1y%wNl412kTy=^#FURy$PJX4hzt1pP}vLl#<)eDO20qC~H-Ly=@!X-e$QM_1XK3?S1Wi0$lA>iB!+rdj_~Uv<hsc^qwncZBnS#UQdYBt<|kFYnkQVKK9h^az?*cKXso_Xta@+_kt*)y3IaP_R=kmJXTK&u#Pq3@`H3KQL!E-u6xeb(jL8xFsE${8sIu-hnBOL<w`r2vLi@IaPGEtD0JFNaBmBHlv&4EDH8Y82Mo=xJ{WO0v~ho02xVf~Ssa)KDx=!tmMpeY!{N4athHHJ>M~Ip2+!VV*{z`o$E|%5GPj;X_+_WUeR5e!+*`P{5o%>g;ytbr&{B7lJx{8^vO167d)76}sW|W#gr8as2n{pD28Rq`W7k|~r<Ey;-~Bh%#@u$J=A2oDVaGHck#dGG)}P;^v{6?&y|T6RZ)~3y>xhnXu~ppgZQ@3|m@Ua-zWZHw_TvI9ta0zK>DKFWuA7m?S3XLk>$Ezio%xLsKst}Kx0x8>=koQ6N!!JCA0Z!Feq&$rVJ!N_Uj04J+x)`%w6@Zo8BsX9?XX>s4ECrg=j4Gi2teREt2x*@p?N`k8NqU@*$Y}z<XXnd52$>b%U<+Mi+r8!B*xH!ER1ZvXoEckE)GcHOSNRbYQ<8azUK~_gwbYd-mN5oEOH{iwRV!<x}jOnJJ^c@_ekH@)l<kZNBUtl(k)2x!_ln=r<7$iqt0#FlT+|nx`IF)xqDn8$42<D&^XD5g|BgSw@iyNxFnft5rPRSF9hy3<|p`>w<-58$T}1zQh}{fy<JF6Y2xnAa5rcz73n1x+MFdz)qI22<K`rZpKFKL+|BPx5S8n#N{NgT-lw9SjCu-Qi-Jhl+rEY+u~(G2cB^D91>pi*tzU3PjrABR8RSg@DYHB>6I^bfFOWL5_YUx6jKfWP#qQnYeg_97R=cgdA^roR*Bo~{?5Sj;N{Y$<iDDi(3sKMcEfMA7^l#b!3#^_ODJRJ-3jM@_aspgGvbUNmamCf#)W*nywYM*j+%!9PdyN>HRNMC+8!9-|eA~a}0keK(ygd3JpdzE(6PvdyHImz%ktpY%h(SC3yoMXjil6Be=FFx6mF7JF$5>Q&TCDdnigVSm#psxB*cb&@>0F@mYkCx|QE)3k{w^g-6!FDPwSKH0%}mhOMJFj0C-ieIO;lS*Kq!~}qI0DH>)Mro+S$1fPp=2Y%0}Q#k$*lLJiJDil;|2Yx<=Bo-(!s|+W{Ucud{7OFZotE$we7fnjzsS>jw3{$u}X-^%({ti1uMxI3!XZ)7eGwXjqX}W!(}b!jJxXL1+PD&Kfk21ktI9t+E@2hU*1OS0@$Po@^-zxoT;GNfVtk!{`J^@MLf1jb?6NmzdjvymF<TdYf_b|Le$3%aIr!%C3++&xQIgLEAy3<kHMmg!;BZ%69CQLX3|_Pq3BU#+Ro@N?B}X!$^3hkQDT>zG&E+fLl`NTk`Vqlb2;cU5OIa*PQhHD`@wOaYKst!--JG-}F?8&VE*KzOBB;H(H38dR<4Q`v!T^lqe)PuDqQD`b7$UvRWBDk0Reon)(+?^ZuiQL0*w<<l^|btw#BF8ar19FYuP=Ynu-p{*8WtDoMYwLI$4X!E)__e7u-~Sx4Kq86uMHi-KS9ldNefdi!E^>O4i`i~p}cpM|2%{jcJ2vCqmwgEZ$CM)TEgDZBdFPz(K8^SqOg(4W=u2mGj`bRT7nuZmlCC-8ok=2x1J68=j4U)VmY&lfX2C3=J8ZWPYdB@TqY+Pl)*H8uKWzg$(l>U@KgFFi#*x6_<@8vefMr>tL*oc`+C@p$l7;J*2Km6XucO!C=Nj%I5ndM|s$(`KHU-SJN|vUgeeZpCdDPZ5YEZwS`b%YE+q(xjtG<@{9u_=m`NDrQh#ct_)1Ko#{73qEqhXIPatRaMVPL4IiB`7zD<6G+TBL`cjyKuFAt(c(uJXtdv1d1Cd}<($BqtLhmVLb-7M?Hq}mqR_k|SIUn_+n4Dwjpm&Vc98Kr#<h|WahJ1xeB_8956mmLszLSxu%jqO%j$Y1WK{P%b6L-wNf#md2HqUeWj<>4o%tRint?-MRZpoH^>?-(tycI4j+9~)qV|dJLo>%wTz{|dmOsAFYog-HYo(9Mx-++Vb<MR;*6;6ZJTi=5t~lsv6dE`0$l^~I{?{aG@DqRd;idP`Lh_@ljjI=`ss*6UV#K$lZ_7Q$w;kUQ>-bFHh<BO=e)NqeEDs((S7-VOep1{wo;X(~ayeX{IE7|GXC9qm=whfLR;26nks~^V*<z+@!@rDJsbup%g3&_o<10CUo$3qO&5>eqL?s*5n$qY!FcQHfVW)@La75pH<cNfI1zpkDCt=PtoEy!JXCZ={&`l}PC8!IfXp(3?(>IyW9C^)%N%Vr%h$bXwL%1V1IYzxRH~8|%m^Z0BhQh>-yTNzMT+w%R)yE?HG*N^QDWdoW=lIu%5sx2=8K7pqZoISOBS$pz*m5sQ9S=fh0zDT3_cLW$k5qm4>u@0cQ_vwQwv1tUeC9*Uw-Y6le63%A+t5Y*E*Hb#DvYi}f8>3_i`gCe0+$)<V|Jl_G3U9K*bq}Gp!~PR(7pBeXQGtwRLO@cAx|aK_TP^>NgxPTrsOxC)NmTVAH@$4@uX5h?c{?Zjvk+xhI}O$RiNqUrq3MZt3CSL$wXNW@e_b}_e~dv#~L5hWdcze)x^<-6R930inHlNYL2)qs8~-8tGQQP5o|Lw!cHrVW3q_LLooYHqAfSNltVLako^(DZ+7$Yo2nZ_{QE?r6D1l!pB_nyF)T}IXsQ@IOOTL&2>prdC)k5Hj*;h0jLzef;fCe}{+ClYK8J8J)GO|WjQJosZpH6iex+tRFPGieydKpBAMQtgWT_J?O;5X+Jy<}N1=R>kJVDE(1ip8ZJYFo^w2#+j>F!l4hh95kNb*u?^#>WQ=2kVsXdhOHE3u;ln88gxYVXWPJ!kIOCm8&3J`2^cf~pP0hFYT%MFsK?S^#8^ij)6dF@$318q^9PA5xAm7mKMxt&G={P65FcZq%N$@S*!swo(LoB+f{trXYav7%NrWfuceWj2x0^tWe8Au6f#NNFuO(L@IfX1uwep9^F!3OzsxAjDMgLAL2cW;S#Ngwkb_~P(g!eDOn;(c$b-mkUujGooRN|47T|RJy72k1*<<|;$UHqT<gDPDvN*r{{26q1G#|",
 "0|追": "c-nPW363Nw4Ezw&!YBAGt@-~qHf%$7RqeD?Qj(G2BYaWc-`{`c*OcY%V}9}Sx%}@a&?5E$Wy=9K*(z))TVph32Nf8y*99p!6126aTyX9dDX~Z&&{pkanc;6>t~RY{Kj+O7<w^R0<XZ})i23N3>5a;YSl4{9&_><qqRwt-FRYD&N(j?Ijnako#`P0io0;FvV+jvuys4UBLbi$CtV&R}_D<R}_5pd%)viuvy`VKGY$9*aL_j8e9GynKK9x)%H~%nalDM_uGN<rv&~)~3-mFa#*sgFS7bg3hc2d4+gCNN-XmTCI+~;MQ`UhsrTMOG;k8Y%juEvm6hus;gF?TuG4vWG-57WW+@=PwIPON<~jkE<yL*60eU>vfaqpX4gcvrzrd(*oqPx|Llr^#!bq-z>Xul1A^kSu*IJXjy3pBPQsEe{#q<`GY&WKUQpw|NkT;3a0d4pSgQd?)5Byw8G2_EaI_FrhKyz3S}rbs{`PA?bg8;e@i|cl=n?T>S$hq#o<X;eUWtiF50r--(w03KCk5`RDmpl##|KkE@a|%Gs<EMe5vcfp+3jX-Bc`<ZO16oeoS@B*WQB$dpPlrKP8@Wid}HaO%GL+tva}Pg4OscjFHxv^$qyP79h#7srbp1aeiUeYNO-<xyPQ#gInpxEaf?Cd8*XMSG<y0Oa`*kQIH*M?S>*9c9veB_Nq}Hwu1lV@6wq;6``c34*?e!BVI)y3VnIK}@$$M`k}Hp!Zb>A%Nr9fJSDu6`3Emhl`?hma-?$n{JohOFA#gzL<K9ti_9O5X0@5aGGJE=*c}B@RhF<i1_M0?$HTflz3L|pZ9v9P>FIvGUj&_ZZzp=%Y^TIqD8Q%eM6tU5)=cVeUoi|XdpBND$76<-2ly{C-4|W2*#ad(++1CMctziDBTA`Ql2ib0<Ew?M`Cna*=Q?qcCOpbFk|K+99A_bu735*J08WsfVKGnx*A-%+DtHf^!x;NW<j56WMZwR(zJDBva%lX<TSsDd1^P-agM`o>LLE@tcJ0T^i61884y-`)1N4!(*|UJJXt{&>?c<?ZVxx6?j1eOO1|M2Iw17Zy|lo<=9w|xmVUM@+$SLU7C2gEHVqIppL|Dev6?1sD(k7Zf}r#1Lg*qp55r{i^2a7Pm0<XjWf&9ImowD3KN53R)!;#kdx}-NF$(7Lw!c8X;Ub#-N-EdH6K_~z@L;Btd$0`IR;)rGe6Nhn=j>%3XKYUiGH|ja5bZ&THI?HF@?vc3CHyKkkx2QLOE`d@TN%D=IDUx|3k1aITSh9>76J(=Z=UVmrsC=AETK?GvC#rj&@Pc_Q`(jWBNuSlto{-VoJTb)wB=f-{Ft@g?Nn}(e!;yXQr4^wG(w)2kq2rub5E5Hj7UlSeUFr2gGZ{Cp@Umu3F4!wOe(gc)waysrS~N*uzo=&-#cIHgJI>P?ln7~`I>ZL?Pr}E96`@Do|q*yaPR~#y#&wTmk(87)E-9RO$}!R=LD&!gQ5xd>Mk)**VUlV;S)vqr`tSm77Mk3_E_UoH=d&!azblV843+tV<bt%ElR;w290n@Mq`c&LeiST*V%)g)*fugZMi2Emsz<7q(_UCnbNBR8kW>2RR`>{dF+c`8f1X#+{<g=uT=F8k%8NXBt7}Gv)n`AOK~%i3z&~o7qec;^Oh^UZ!i!#QYvy4Ny_$|M<{0{me-#8fM@hFO~a1L&lm`crJs1Bf7TM#VoyZ}5Ta#C7JIpo1_Mf+SGV<2soW^VptzXsmw9aR7M_IE*^MXOk^(L^Qe_4ZlG4(IpjA6m`JqVkA&`)f#S`S!62Zovy1oN~E%lG2@+i8Xs<`ar6pF$!1vA^T`sx~hdgui{!LrriNBWiF1E!Ss!+L=aRCSnM?Anf0!HKGm0Y`Ux3DjF^s;xTIq`2lL@(6<TIEid3*{drJJ@@Z_MTcM@",
 "0|高": "c-nPW3v%Ts47?D#B?*1tEUCHwHMS*z^Ww>-DrIN``n1&eeSLk=zcj`79`x@dm(71hVze|OF_mBg_D_PQDhayK<O2%H;sh7PzAN2*){&-@E~tBZVpI9qJ(qKVyqC^<<TC&C2bhF!(ib>s!%~CK?m3;>b;Pju0iBFz*<rEu0>#|r*={tgz|9`l&{C_FPAYm`YBzy}OQr1>2wQ!|=hn)=GXAvjn=`+8UH;kn5nkoNEI#w_?aGfN3RWh_#7n-x8ObVz+9gn=hz8-H{6esioD!Cs9FSOxeVSYNtmIg_(hMmfngbdmCk>jnkBsW5SU$0(&g*k?T3OWoTr0p(SL&bcq>C%6lF8=Y55{H{o@~7k`TR`7C#G&E{lI2bF$c+mC1Z)LJ>}(!Fp1l7d2@ve-zVMBP!vTmeCf#8(}jY3+s&W)?vnWgV@?0uT-l%2wR(+w^7MG~%_k#$tS{af4Ic8Y5RGYkO`}dL4`^!Ya^(oC*82^kh3b26{siYlzuQQIJ9ycHhDM@OmfX5S!7I%|Q6qL6dM<V;^h0-!O1#lUkgGmHb?u9?opUi<@}MiYJ%hFNMhUsq4i_qw-2ERo34(XQDUCt+Y@hy|3wbFJC4Z{Rz;0vP<|%$*$i-P0)Vp~Tg*E74{IpZ}JrWghD+~&tCrtbu(3QMERrJ{b;YVQ(g+6UT>eR;F_(+i8zOa43b#_ZCMO^T9+5+p(b~y@$W|Fg=PlgahUKm9YB=1Nk3Z@Ctsm4eCQZXtTU#G87As)S%WUm*7*6@=xfP2|t%=E5AcbAVeAw71$Lk{t`lB1!UZkD*Mza^|s<QaY#v*r7&REpb|&{CU!p$k{Q`f)(>hm8EN)i;}Uc|2Yfnwh`;hd;e!bc!=gy!(!pU8!PFqZKShj|{u1)Jn$lHaKpk4guE@+g%wx%Muf^acT*f?1o_`Kin|{)!PtMD4G*O=QJk(k;|hR_%PV~7m8B0_;EnrET`!oTctZVS%0`y5pL^lU~#=meZ};S)#lZQryZ~-NM0axbjx4+W#WCjO^L;$B;RhKxc99B<PzjJ8uJMZeHN=x?{xo2jilVl$s+QhFAy$5a1OZVX?=9*vE;X4zbQ<KR)3K#E_``?$^!ZfVqOI#uoyQhywTpHqk9fTRh(4+21<Tz%6tDo0e>MJrop*{8BfeGL`mb)D$QXXdvK;I*Ugcsv^5}Co-3V(^C&V<NO<AtEg*EZC2{y>!i!2EAY8ch39@m5k7|t_12a!sX*14H(}NzusP+)_LkD(k8}O{eg>9^I3!(!VtlCCRK|8I(g5Mb%t(pa9hJU~BAje#Kh6EwPTwN;#E1~J!y*ha0(+ALeI}l8UH+-ZO8Hg+m4;z)NItS+o)yeCe95qY(kx0$7JvuWGl1R^TPx{dWBt7|F`V_>JNYBdKTv^^_OcircV40UX5P2~fnw|<Ak5N|$3NUA@bC}C(f#TWe1cYrRoA}Jei^{Cgz^sQ-`7RTnfJQYfZduH<{mWcrg%u~1WrrxsCX?kTk!NMbRpd&(0}E0N<*IsL>;d2V9FhZ~=frtVtSlx@nT^aMe#!)ml643wS~qeHdL7q)qk!<Dg4KaGp1BR3o3o4spOO=4N)#V~I(wKWU|S6Z&ryAgdk3EAjk}`B*!0Ol`jzisC=GDi!m0JW26=~Km4M;)bu>y<IyND?O35BVqm&c(_*$dnHf^97Di`Pqa8?bNCyiBo8+lj_7Y+R4s9#NZ;#;eSGVra?!#S4r5MQI%xzaO0xMoW5@WjuPy8ZBk8$HCreTI8%>LHZYp)P4SQv+tJJWz=!uu5LWI3m&HDLUeb)L1i-Pd}spouj_%KuXTM(+7U$ZhmrBC!i8hmzjrrau2&EpFXXcvD;JG{nb}hiRcjgT*zpkJ0%9$wLV%Nu<Y2zZBz}W)ihNb=pS@)af|O}_*q?*vNw;gc_p(@5THHGMDeKKU9ALEeembce=DejkN",
 "1|不以规矩": "c-nP+S+X1<66A$SZS2cg+WK?ue}(ZSf+}fjKJ)~hB*_xQMnL`dzyGcOS!Im5KIK2X?cMtSKEU>BXV<^6Q|dUA*u^UW%~Lm^QQF-B-CL@leOonF`|gKWE$1e-QMa&qPGGI>)1ur82;gybJ3rCa>cd}Mw;3C|bhT~HF%8Xwa>NdvMRl94BDObPF?RZ>>i@zQqTF4xtFLp9X6&L(m!Iup_i~KYGls?qAL)U$xwp#ox~m83_Oh<p(pJlIz2Bj>w7Sj>Y@q<Ly2q@6?KRbw+Gk7b)Ov|&xbxjHj<7yT53G*PzO{QWr_nyNz6qOmXFqB`E;q|?TUKrO@;?~f?1E~)3H4ot9Zrm}dCzG>*u1j`*5@)d>O6mAm89iv?D<cA)iT%&^!}a^*d3k2US~bi-`smv4O3lhtQ%NRPhCj4`x|szRBo3Rbc~0+G-36YsPBwZ^zLrA?Z7aIYA=X)1$I}{@<Dy)1nJf4X{@U!Ssc8f>1LaQqz(q}M&D`-@i`mK*BI<MVj9ajg^Q(@mSjuP;}DdK?j+?kELUP$Nm1-#GKgV(T2N!{rXEy#YEVVN7^%M1TYMJX0Z9>?_}2Qx{;(}*dth3S#J<Y~V8?tATxFM;Z_j3|uUH!gb+==1)tL389vD1W46%B#rmw(V){1f6>a@U~G=9_xgL?+0f}+U42!6-sbTS8nD?g4gYk~dnx>BP*w~nMaaz|qgoF%|ETNW%yIT~qK2`Wm`UKrSD(5eXnbICp1IRAnJt8xCWp8p@%e`pkpt@MAv15T+S7SoB90J7@(P}gV$sO3zs-&~ictl@$Cl@S$8NPX`WOe;aHR)RlF9L(jqPRNxRV~n<SwG-k5gP0=V-f9qSiU|fY^mw-0!GZ(q%XMPKzJd#^DzKcQGr+R~9OtIIK#Q+i)O)^;#pq6gAqR9%@d%-k7JM63FL!b7T#cZtGGowB$g?{Z)}cTw{vf04Qg@UY)nVjK)8MiYCjkzOAHlD*z3fLdHtS6`fF*GPyfHRNKr;RdS{xE2Pxd5C@PQp5mh}w~3o1ZNO|bNNOL3jE?ifaVWq6$oknav~fbI4u883IP6W7RPWDpIHasz8G8e|29V5jI8I1U7<UvFgm26wB|uS+l+TwseX`4yn3FsOHY`Pi5ptJ7n2YVemaA@|om1BXEvJ4Tb@FToOX@s^H9%QJcQje?viV;Hx@CN%_sWd-SvMSaQC@&p73a+oCdEg{qfDA6s~sOD&3jQ#ckZATx;ef*s-Qy(W+Q=cWJ#K0O`ZssT@c<2BdIxg8xE)sytwAH_I`wNz@!q}~6`~ym<AcnQE6C1&?igc#{%Q3yx%8?P+tf~=|Ug(m2_LN9{j{p~xLzmobgw})wR__WHzJiGk(E8MHHt0_|awJJJCos7XNkfAu5DPzN4IeTF!VcC3nI3GTkrxLBB3?OeNttV6u+3k}jGm8qO~T-HZ6~#6x%oqvR0d+oTYehjwnHR5^#*+@-6g@Wf}ITLdBL4Fc}R><Yc~iE8jPC`{c{HPMsl}3g50Qc#F(ex!kFbq_EkcM00LfXko51@N57%3_nBk>aw{uK_GnLe6pV#^tS_{)(w+eGTFq=8G!l9fN3dE*jGo$0@2SBw=}-n6__im!K!gPi)|^~$n9^quCP=V{wlbqbjhs7Z5IoWCY#SOyHMvn4GPr00nX({V0tC0}ra??le5l!KQr{siTqouf>^T=|cjN1V`rwk#9fOQ2-trJbODOJoNxH;P_IMc!aV;~#PR?!+3&0ZuGh_7t!3C;8$_*17Mk^)Ne61`tl??WgC8?JOm{viN?PCzi;Y~1lKE8YlbwVy1q$L_nN?tggNGvkDLZ;;s0ObXP8)EIzbxd#w28cfodl5~U55s)&{K7`v*7Hc(Cx-pW-XEq39#Vs}D@2r=1XZ~{icP+SZ)5S8oxBd!r@j3UCn%-|F9f3v(OvHZcd<rDbHp@Lpyt<LrF|rrGWCZMLx&0V>la*95(Gl;2;wZ0#=Sv^;TZUFgKL&CL#!2<{K9BN#@m&vQQ(ukP?WpX0Vqu^Cy1>u#w8M;ZuNmXY<=*PlW&uaL?2Ve{{=#X(ENjuJXQ_{q^xWokZ2G`E4Ro40FCp+@HX)qny_E1yPj}H{9?2SZT`_65le5|qf);*46MW`2RR;OQL?`B)&9Zw>QVc^W=^g~O*Q*LS3ryx%zT>Sg|_(qrF>%GMlmUEQjV5LB!=lRc5`h{@C!lfz1W5;Bc&vEo3T5SRkR&#d!~ND5|CE}R1}=JST!dEr6CE6f{vtGLaQp|m>Rd1wnMoX2bsvQi-Hx@H#b`TF}_FMgof1{U58zM<s-p#<(pswGOi)>X0lYN_H;2pT?wv+o<Io}M#Cv)pCVdV{ZbfA5@FP3&19PfU)Zxz+Xx@i;Ia*wk$$&9_7K#$p~%@Q)_Tx;vw2Ka^D$Vkk!_C}=sx%!O(zWjL{-cBpzt*N@gT|eudMpZe?}iq*SKJDM3dA1(W$s37A~fK$_+IhOc45mhV&6JCZXB|wxPXccexnkdV6{!NV3^Q2ceeV4O;Kx+dA~pUQ0R%a+Ila%02aXZ^O6l{rsf@wDfpN%?sr)N&7F1%Sae(kx*!~d_U6n(uV-6cxwq@Rp2wBX4oMKqHV#5K{j>Rp$3i|I>x-zl8Mo$7wS=;nsBHU?bcsC>TjKANlw}c7()Q*(M`;?mRM65@FDgFY-RK0D>3%er2~l;PQ@fDD1Ua-!b%UCqHUy4w6Akyq?@+wC!uK8RSgt~K24Vz%u*wkim@G3n7!20N7B#FVh$6hXhu_sU7UMiSS4w%vGKwnG=43!zj$=FVEP-A6Ia;oB{jqFfr)5h@W75e0$@_Brn1;X1C{zzK%)lh8maJf39n+V77FE-mlX{1q@6>fWB((#`ZI`ru+_|_s2zo1cr#llD{^MZor2S*cKZa)S35-=Cgj3b(?FvACC4Cbx4`JR64uh01$8F`h!%BV(-cLmDku+YpjxWP-xB0AtK83MUrGBBY{%s!CelFn0xzw<a=9|fm*U5k(Ch!H|L0GdbYFAyJK+J!iIh4rFz5w#x8Ih|hHeD``qTH_5Vo{oN*cmsMxVdTC+g3`JZ`p@j*}RxKGTx}(b+}H{mI84r{9;y?bqF}5A(Uv|6lC)Wy;GFzWSsgN?JLF{>IK*Fm^>q9kB$%Ixs^ksTvY1)+3T~v<_B6*0X<Dt29KAtS~Iy_=KFt!irfnKOtAFImV5~QTZ^GpZIp{FKh*Sgb{udGXeGWJ1AAsU{tG<avE>#b3FS+JYlJ0)NPAjg(+|Yqv339F04vn4by8Z2XCaK)>|mzQ-fU0&9mcC7<~=Kz@R0;!A#ByDA?Xe8-v(gV_RcsG05Cl(lQ-A#5FPK391i-wxYg9r?9n{m7i_$VoQs$E-9tSa(J{5>-O^=ZN{ZWRnp5NE#{2)t~B`2SXR7S=pYnUy(>nnSPpY!b4V{oP0Q*g?X^d?-x=@8f_^d7TvZOUm)&R~n!|%d2%}fMu~h@omdq!=9@rh#TWsS-vB7OV3+8>|12o8ng=>xWdN(nJE%Ucnrzv~)s2=oJtiJ?b&}M7XJYZ6-t(A07aiN4h^n>;991i*r)Q&~dF0d5*(&ZAXYA@De3z8kVmo&(7qdv62B-?h4@#S8qmD6oIu+U#SV^?_g=IW*>)zeyn+PAEOf3T6Og7#t$EKC4=qm{rWn6s7aJ%gNfO8$`&1DH&6Efv_V@h+BI_sYZLD7Pt4v}(irBqnoMegyk-ft_wD9uOk#?!LpDkz<56xBLg1RQIaw5U7EDZGe^34zuKX<w+_UTgB>rNg99^Gc?HP^N9gHhlYvfG3-fTmreOqyUTyjN?Quh7IT6?<Hx(lGejY=RK*|Zp;*~gyFouuOx*u>!<(ON(qMWI1Ar}#q3figf3Om&q#<v9$idbVw0FEnl?iOO@FH-VGO?Y0<Mu6>?(One0I+gn%aY#u{7QI)YASXFwGaf-3W@o6TX)~(d$=kCoHNH?8y*HRt<gvD41WhJG$`ws;R<{l?Z|AiBO4PKH2C)8s<xAYFt1%<V6%6QB<gJCm-&&rJsK!EV`XnEjRL3LF9b_$24elyzH&jujz;}XV}L*V2Zj2K7xxb&lSx=l`2k)P(HArFbvElf;gkcGPJzx@8NZmO<>@G}o#%-efSM9tut2uf;|(o>+>UoQpkR8g=5y55G|35qLj0k&ZuPuOZ{~YwtSMu0LK}&#=v3|t)j!HO54YV009QDXE4AEUu7k_h;9G8^zYTK?NAR@q9G7*(j;Q$cit!k`B(GQOjH~<#1#XiY3<XzUItjm&672qWzvamVtuXo}e+7uVe2l92l{9}!IE{Wql2mTH{(i*N)52*-hDrSwmOD}<cVHy2X=REvyzzxx?BU)_V}!y!z1on<-lUZZ5<3i-<(j&b%?we@cuK=s;d{rF_aLKgj{DD4XiqSL7gCWO&n;bZGeSDk9<iHnAH}rnQR|P55BjU@`G?Va-UJ={r5nwS{18OAw=H&iC0{q&S2XlHW0Q^h<)MNc`Xs%X@c1IQOcVsM&s6fhdo#HQ%8|=e2@Rl!s@9+Lz1^A%usf1S&Frh^Y)D$Gm*M`?6s_EHp`j6~9-n)RTk0(B<ZdgbDA;QI8cdJipdxke>eqE!NQqW6@B*VcPud3DjrF*-#H^xdGcHUkk`&C}*!-fZ8^%j+>W=Sd6q+913&+D~QK?B>BVDqh@^Ezn96dqFWPu}f&_Zq$C7~yt1Y?8;gB)6d_r}*x32jAN(>3=u(n7P1>fP`eYq~s^Fus#s-c}WK${Na3d9ej=|5v;=*i3tZtG>n7zFmh5xaCBwPVhp92mK>?>ZW??mHxh6)3o|w9!1e!|6udj2n7}@R0$)ul>MewmZva!gJTji6sbIGt9WZcc5E`+lCgjg5-qWe`ztaN;v2mNmh@P(gKH=)<oeX5UyRb%?xV5NR?Qf<x>Gr<4wO>p)q1QZjfSrbZ7(M87ppho=-#{br~ds7Ec0uB&$lh@1&n>$%xFaWY<{ph?Y!l_%}En1Hy{*@7c3?>G@whwqUag=SWASLP*=z{mtBHE*jKDJm$uVbliZcc(4rq*>sC-o50LhqUDeS@3%(d5e|OSjzq?4C!3dmt{*iC<wQk9GYH{#X-&ImqYz;gl^p6*h)8?}#rwviF?i!lPke}Wg<HHd`v{U*qOT{ZEULW;s1aC&fMh_$Q>aKdzS&*B5<2w?Z<dtkGUv6@M<nC~+!-jPeEM$}&s#AMBV0<SZs|k!cz%)r(&1i-fi9`?ve}K;;)V@sdM+vCIN;Z|KlT7~YEq`Telgq~7Q|4Mvy=~;amhJ6`5Gs47vtxSS65rS{=+vQOQ+?s}7)&pi-)&%NPU9q-%#uUuacl!;om3<v{$%F2!T*N`xP2Q5Q+1g0Vj5cv##H=7L|&$<Fy{_^6{=b+*SS(pDY*qr8e}*~Z0*kA(bMW!%9OyyTw+?7q)>8ZGJyJH2^{ZcP#3B<q42HLon*o4ysyIT>VR^u<vfF)Olf)dVcb|YOQA@@dRlF;e44ivU>3z^S8k3pS&7EZy4v|_bnk`PR21?hbtO%M4PJ0uj><z|5yNhE(^#wFuYnK>I##rix1i=tXs%-nt2+D=xmDY~X8F!NSd<@O<m`0K@xP!gN-#H1e(At6sGAyeb}a(9zvlZc(=w`kZP6|9rwL*JTVUa>`+9a^rf8d{X0$q?*flKAuvv=6l~8@{UG|hqm4Ay9U#Je{!fHR+lzM`i%h!vEaW5xIo>c#~I7dV(<f7Xek09rjBf~+BlFwGg+&Jv9WDFd^RD8?V!@FOo9`vH5!JX<Kg=T!k=B_Zt!AHw?Sl=bL%6`GOb1CqIvUC~86yOc@4U{}y$00l;>b8&9?}$?UitIh9(OYO>_|iv^q0;@y-MtwV8PcW4>e(k7*+~fD9D!*U;l?rn4c2sy^!ECQMvM?T^`>+CJkI;0IUad6GQca{DELf`DBzm{@5l*Y=E*?V^q)n1So@AJc<Ttk8XMtqtJRiPK=Olg`V4z8k4(tJm7!d@xkWGo$?A7UfYDu!#j20~p&JYfA_%$u9BCmS>UT@vLe;dSuk#r&m%%gv_EfY0UaR3hjP{m{ysf#{O|XTt2fE&?vZN_0#Xp^gC*tBDkzUi~dDpl-`UiL;NNJs9ELU5ho{FdBphL?}iFR&I@BP}R_u0{O_DAqw88w=8pIOrD(?xHC&<|qYC3NchwMAP5xC4ZIiU8KHPwPG(UGFES@_s|V$4;B-z8I&TyP+ysGQ6G}LIG;uL3#nL=J-0~P6YJMSMu5WqkQY+hI$%rt2~cqv~#o*PCB%=hv~<VgJ7D}zI$k6IY|2(tJf)|Q-qz=eQFO^)KU~<YIw=9sYHd5c+zf>FEL`C*AB}?1xG~21>aj@B-V(a65W54;ND~7!7Fs{SQ_DD7hRlC(s-;wwK@VcT)QnJjr0kfEfX<9QH!#}Mu*P~*g$jK;=ak&j(YHiiWQ972&DCrB{;dfBg*=;K-cqqjS`#Ye>8+64SEQsY7{J?hx&;z$g&`Wkr9jSTlTrK$Nbg{YxqUd$3_a#Q$qT@O-G?M<Jsvxcx6+{j^rJ#VS4>SXnQBZZOBst>5mbrEkvQ;(b-@6NNru?pxrT#PTAv)S$J=Ho;Kq6>ZngRR`wh97vz~i(yVOHSY6Z}Zd5ydTnWY7E-!9B&;6{V9Pb#*R}@|xH75<D!qX(t1iPK>$^4-*F(60Qjk}T{BO;~b{#B^<GTUpMWwIFaHgQWYtUYPn&hI|GIrrzsSRUz`wbLy2rgXj~z}!Fw&G|@}*f~~?L2#1zdcBTBdhxv;ojtwdS4+|xY)f1846T~cOo*{4Sr}m*U<5af%)$inMjlm>1gkfxJI}nl7ujoX`R#rm7~2OY3_63}wmRHNNUYhfg9)88vDhEQI^8)lHTNSj48uX#H)7I4rFjOD!1CAx#;H0+VBRD`OH^;A_V*bW6vumJedT1=l}AE<7EE3A6?n3H&n~{hsJR0n5aPi5+T8*|euMOR{ICbitG7i<9=w#>G{PW@?D<C)*IHK5$OKATDRkS=A?$K)Uas8C+euiCOVkRA?PaS?EB73_BP`XfIa=r@KK$u1EwMGSBh2en77_N3{gWbV7`ihl2l{H;p~1CB@MZTE#&dC~oHr{{_e~+IqVI?dO72%ddgbZAC|UM<^kqT#M<2@1(YiSCrq(h}F=N9^PGcpTw)FqjTe~9c!bzOmzbgDZ4ikMzcxAzPAGLBjAr2Eg7EL87;?Qpdef#8M@W+0>JP$Ne!@CdNX|yC7j%XYuan$)A$Nq$?w|_g<WOjrN@#vf8#IsdSuHp7vPc40f);Vj=q@#;8)e3U;Mo3M@-8%Qotf<mk`dD8QSVrU9W7gti#exc#@=F{yBI3W2>YXrno@7d&w?mUV)Exg6;af$^B^3$Hm|VTyq!dW|)Zpl^WQ2#55vThM)(FRovx^2J&MsYL{!lmgBM%^-9j;R{G{a(lM`+xaHizZ3eA7?#LVm?2C(PVj_LJv9yzJ+f;O2?*BDFM!Msx5S0jq(I{cs6?2+I@x%$pVLM&-#A5ayxO2XxT1Sx-Bu?tGWmj2(HQJZx|DrVezzDqHRd3FU#G@Wid;i0AFl^|XqFp0cAXEcdLpmhz5t?35gbUhm`vH>dkNKV;8+N1<~^(J#TC#tqO|Uo#Z|l4~>}eKtgYcAUP_5X`lw<qktP>wRvFcdmr!qHz!>Yg@^(`yFXZUmwx5OdDq^8}?!j+KPA}q4IXy6dbv3z2?(|{UbYY#(}uOEyqMjR7Sr%>TB;p0462guj>AztlhVn)M(qhZ^eP`)?!~#4ULV#*1|#)nEvwivlNa)1kI|xgYu4LxALUr(V?Zk_H>25EoJ!@|3YQ;I;uw?<K7)tdS0`r`YBH4$0*{(6%P0L(KXHsyZB+}Q1+VReeSEV<gFKb`Dz4d{HyupO&Rf4VT6?L*fJEqguWG*VeFQxxJ&kGRoEM-rHw|aPB8Igce|xZ^V9Ur15DfDAxRLsGVom(2P;7c0mqR*V9W=02m1d|*_L)KFiz*_<25er$jE1#VbcNejT*#XQb988b$#U_gCC`F@i=XaW=TC@Da2b~TPZx2S(0qto2z5)(7m4r!KP)*kPPbNzY*=+^El5RhodOOEB9Vxt;)%ho9e;R6^ZX_K3Y#OHxOGMRFp)BNpH|dlWC1duRrRg_RiYC0!U!c%^^SW>g!3Z79qfL;3OEa^;KtcU&*d$zj_!wpP<}jKNob^GM<X#s|py(hKDn|jyT4zF5(NS6AUnIsFC-%(6&wC0@~3!!`Sw;cxRerZ&%Y}9#z&eQ|Xx*=L>%N%mfUTHV*Kan?8y-{7x`Din4XNK-9`rllRRu6Y7uNITgj>J4|M-ikSiZ^?X%t9yWGdG`-@F+K#s)c$O}!1m&#QEI6t4&Lo%fRdiN?y6<r5ul2VS$0ibty#Xr#ZF%uQ)k~FX#F|J4saI6@DqVZLRi<q$ah;WV-kK3b`T{BpUNe{-?q-9I!tQw}R^ZC8`?Zqa;zQNvk~a98>g1&Z#k;*d_c;IXj)w>#_zOJKSF?0(A0?PU$GxW7SS7_GC^*g|{`t93C(q6N@nsFop>3(X>$afU;#Q&dz?#=Djpg$%`VO7PHY~G0=N-t(I0S(0b@CUq`&}1QwCrR{XGLETuSl>kF3*x?dn&8<e0=v)tY{v7+rA(OOrpGkCn6r+4GaWh^L(`N%I%CffBGuH>U*ME+-&eiM`G)-PveHWi{M%jolN$gU}(GI?pdX`XZ4+1qKo)Sb0}_&1DXVN{ftA8SC0>slYBY1APMS*A$tgRl7V&kzu3A?WERg)=RRM6d05J4h7zQ=DNZJiov+6RC`_WU@;k+jh>F3_Z_j_IHxGyYg@L@htEn(ygU}S0nYsds1JstO_fBhz@Ae%5;cZ9w@}C-7!Y3WM3HlzY_Ee%8O2Q{&v=US>k@U=vWjg)l!>&F^@xBvcX0|tEU>4IY8oa|H+n%RGGDuG#H)92^Sw?nU4tj!VuMvc`;5w^Mnf=kxCLbZp3txoAd4`tfwg|o*S8bOh7$+oJMqzm}eAQXYvvvaMK9=0PCl@X>f3chz{&hkif$sCK+(1jv47jdz^Hn+jZ`?yw=KHh+RGzn23vY9%%;YXxg0Z>%HmC$f=zPsP8dM=BPr~)-F8p+yk*l2yCEFN!SIzLRFX(`_M?^qdhPlPYywR1B8Yz%;Gsg(G{9hkSmH!=K@G#vB6=Ae@u9u8Ee32%9bU#OI!Jur8fNqhBYik~X&9~7t(!r+7Y-(J&^Stl83MX%C`1<dw_8amZh19`#>&^%#&X^JDEA)G5LIfH8(Oo_z8XNnTfBwGUCt?6pLB@*b83TiT|Kl(cntrUO(Ypl^$@1)$-*$aXoQKNW@OaT`x%FB`OLnlH*A4O{=U_Xu%g(}fQV>7Ouja{NqSA@t;;kg^L&?@6?so4KrcI|T?5-#!MfoGemRsCHp|*uZIeIqX+6!aj(_4;0d8Rt*9l18|KbEJ;jogC$GQ_K!kc@r@3njyS`_8Hg&6^co@E&`++I@F|J*Eg6h>g^e`>;fz#l&?F;QmRqYsW#>7nng1jNBm{H?IER%<^oBZ`X^%bRuNffM%Aby(Rv5NuHn(2d&;Hsl4|m8MUseaUfqV<nCR5g0(z}kPNikbeB~Lu^WdYSL#S@#!U_{;6gf5b2Hzm);~Y@JCv`6)27eT!mdu`!BJBRbzjNu==5-XH8uBli@;ChD8UvtiqRLJoF8)IMm!6{fl~D;vwBSzof8US|3cfJQAv;l?XZ&E-k|n!Vsn(YSv;-ctk{F(af+vvd@uIPh(e+7dc0ASc+1VL?V4wJ-L4v^Uodw$qqXENdOhjbWq+Z|?F>suzQo9(2p<0#ufd&kgI~^QlKYqXD^&dm5-Bs4_NutL&+~JC720S3qg|2!^8O><sdJO6D#*q@<b&5*q8XR;Zj+Ll-80q$w2=eWzNa`cu!E?N)BX7gc@+)U3^}Sl`V((1tER;9RFE*GzWa~A$E$A~B9VlSgPWCGrMW00Dh(v&BM#OL+Hk?Rz10PM0R<}l%F#SCTJug<f5+~hYIhpY|5mJ0Ds&F{p(^iOQEq&UI9EOu1MPzhPR+>i1~-h+r%C@JgThFE9K)+;SZ8tKn(y#kAB2YW%A@5~?j-IMQmgPeEN}y+h$uIr&aE6%Cv#YEJoe_(hv+0y<K=ohb4j!V!wLdcTQ=Ike>xAp*$%eHC0UB4)d$tUuc&_@0LTygE6TC&FV`>%(9W9=gtKq#qfhnoTl}Ut8de7Cn;+kD>K3!*dZw}DxK-6z{e`YpU(N$&#&`I@dNQIMbZcmfADhGt+>*P6O(tQ(azN^1GZqT;2Nd?Pt<XAKe26eNk(<nE1fdQwlFA{mdIr%L7dY};{HAXfx$$-9HdAb!+c`dZ?)wOcZ?xLiIza&I`PSF<t)A`d(TDZgvN+xzrTx)!EqdXLqony`YL(2fZ!Ep^1>*B&-_@g*IgX1)!t=+u;~eUmf^$tF&h6=W@XZcPaUPt5K?21k=*)CPx_I<L3aK9X{xPB)1U4k+$J=ILRv$f=Pgpo-RMx9gGjkI;=wUwC0PE&MKGDREozrvmZ$?Qy8=Pr;LCO?`X`5)LFZF^PWV~mUWD~CEqAb?Vdc|*eBHV~_tdI4|9%_s8gYRiv@b^Q$)Z}L%)8kH?cUM4PNa0<1e0j-CyEUnfDU5FB%EvX0SLciztho;zOVxK=sQv7RzK5A?m^Gg_fHlX|$H&4N=Ff=c79&LCpvpzh5MS<cb%_zW!jSs-l4;}nV*$~@ZTx&IH$Fz3n;#?2@tuW#{@#l3X{|sW8gUM*1|wg6(Wp}O<<7^YwW@@J27UbzQ<w+mI_VEo*+ql+`*E+z>tBsrTO3c!sNA^tixhIpInIF)<yZ={>2-@Wt>@x(9@+YGE5=%_#@b{&pifIEg%uY$tZ<}==oxUV+qjVk6r$(8Jc~0;#5v9RjGSnUbRo%wzaRC(l)R&VzFdjChn&dwi(J$~#JR;bq6NMShSbXEzLt#mBI34euNCJm-w~2D*vTE-BeuA|9DCC;hxyUFmL0@9`KLy{l3Q}5G}Br&J2?te4{;lPUHB!}v<x6`VQH^8;FmJMYYZvy-N;pP8m>C8u~?1r_lhU;xp=v7u2$LSk_MC(qDUTiG-9qnu7Gcj$EC=BeA^Cq9k<-7Z-r5ch(-`n6iW9eZni?Jpwi-BdGBFNeeoAKsS)Q!yr=nNN;R4HkS5SSSqhAu;0c7L^GywMx*c*Ua}=~+i0b5**#h6VQ`ru+=e@_$>aA+$S46E?@7y4&<(or$d^ZwSzH{myI0jAF-)GEeB*0&IpHua{Hdv`dWKn@*QS?gXg6{rdSd^ny$R0mdjbNC4T!R09yxf6_j6jPZz%B&~tCPExUAh<JSoLHo!^FqOAW-e6zIL&d#Z56#vZnR1LV}O&S1V@+Kz?JnUd<dmYwCd7)mTN1Ol5O@lWx;A;GYPgbx%d)P&pCjxLi0`zAYD@(Q~P9#Mxlq!;4n%vF{XP=h$>-&>;Xh*0dF?by%c0^4+Wy-6MHeIb-+G&8}sm?zQY8r%0XJ+22+&2MVUu+MBB+pFWvGVt-@<K{tWQCeFzJZzTH%>Wd^C3W5(xbwOFa#w5rR)Gh%Go(Q5B&4X<DfHgqRXHLoaVNOXD+#hM?{C`FAsxlAqhg?TP`ngKrq5j8`_^554uKz)@9}dF&fM_|MpY>sF;2U5OvQeQxK(<-EpzQl-)S#TP06Pb*jX5U4NFbr5%t4m$fhubsR?=M=R37UisEl;S0_6jND7^%X5Zq4;lmCxMZY5RVD9M)b{~pPP|3Bt}G(kRLoP4OFTQB?20x-M#&}gv+_@TyUCGtaRRAs0M_0?$Eap&2E>PE641(jc;{%1qwL*-9Nsy!dYW<bJ1wYgbu{m7_+bjAaH0>T<OCGiw0lw>%BAs$>d5>gU5Cozx3NsKRtnv;tEp`$1XDGVVk7ZB7F47C(be3(k{mnEP^;*g^dmy)*-wah7rHWnu#KB1+_GywO&18Hx7Akn3);eQAmCCQ~wNZKB-MefqwB(%<HBxd5`Wq3!#z{bwtcu0&9>8`{_f(am&l=Nzd?#`T78J3nMI+>ttRH~NdhvY?0ks~>Uf=*CPqblZ0@CI``)ikEYdP<uVwom+o0r5dqRD6r6F<uU-(O(X!(K5HF1oC@YoW#Kns@98AqhxLgCz7hzs*!6_Me1Lit%b7ARIg8Ur@3><!fGg&RyAuXUsA;^b}4deC}!e~Wczw+nsbWMAX#SNY87WdWxRW37B7{?)W?@-PDoKA&bbsOUov-M%}p$vDd90m1C>lhRI3yb)zVs&G@BUu-VjgV2^%BMfvo^>4u3xkYIF46#NwY=>Qk#*UuV4%$(_W*A(Vc~GkD5bG((<rNSl1dQY`J>qL#w8h&1nrocLYg*V#Jt0fWbbhu*t3uGU4X-A?rZl&=1ZaWEc?M*wnMrfc!CkcI%t*Q|6d2O-Wiwh{j{eM+s!O{`bmo$IqLJcr7?&AI%H{G2RXqXfnvByudp(nY!AXUjaF^|4;f5tcqTYFuZhw4+EIUd&v+HFGS*F%`#P+%DbKQ~IgCK81+Cu`Lua%5}cS`SX~OIw)O4OT;^8TZ@4>pL@oLYi>Q8l;eC)JyJV3o_dcGoX^!GwV#L>EdG9YVykN@GPX_6HJ-+2^p6xmy6^=}6N}G?m=@&LxTI};9SfGveK{KOafztam8H0<B!ezfq-6EBa-Fbr(KFP*d6GzFiUEO{!^+^ySlm{ni0B#G$hoM_5pR(*-SW9wM!buf^=z3UyQK|TJ8BXCb!tbB<LvQ1xyH1r&Z7|0g+>>mj90?@20%u^bVy)dWW#VaKd-N3%N$rY!=$>Xr-P*%Q4V^F-j(;nwUo%sL1Brp_KXdRsunp$jdTdYE`_;Mdlq6jhB*LD<a;A(5lt-8%6ac~*CNYxN<qSy$uf7UMvgmkJm~JLmhcxT%&n9=j|qFM?;*#7l{3D8??G4SdXKjz^~1K_R}%mH9{RvQ9KScHmQkazVg`Ij3X9J0EhEmc6sSwuoKjTRB1avA5?d01I7WVG#&{lqC;#U#7iK##`cggAYPQn?2ciclB5G&#C`E7C;>MABqr`D>Zhee6NBxW%o4(G}zL{eRqm((Mpmk*qsl8qfsXbo~sXbl}somcfR09z`1HRcZNg$?neL19d$=qVA_|1}|)Mu<QUY_7weIrQ3tBU+;<#-YwTz}$&oqUdCt+h$oB;p+DQ`9=&Jb;$Wp}{ARdb7e5c$zpn4~gjcHoqoE+?gX?i^@mR^)8QllXLG!*VOsh<CA?~Cv!*m$5&elUmVk${EW}nPJSj1w}ac58@UfdoPA1atAFg#8p+Ga+0DJloynz_x%V=^c5ac=kaMW-pj$nk<{H=hWtgKJ^B3iKfN*fe#0Q<DZt7<{ayAGtvZPk!<|c)6MT*aFj^K<OL!!puIuqZeB?-PX#9xGWt}{^`wPHT+UVmJP<K@s6BF>Qm<LlnFV%!E}FMMgl#9Cn-m2a-%Y4=6BqqRA)s`z|a<{aWRbCgq*M_LaPGmR7xJtK}fMe`H0?B_RoJGshLa+6k8=D=U(pn0kHHZ4)owfVK$`0@EBr*7o9kvpk}Ny0MjZczu7M&{It+=LFfsL4u;ozN8-IKHIC8b`g>D)A2AUGfL96iZL*ZkJ!6wL9W_^Qr|h&S;w9xiq;2oo+$nT+(TsBBFLSjw~!MX`?9NlFqg2XMPX*pz4hGx@++lFiNY_XuGnwkZLz`NBGBgAqa=`UB^Zw+en*HtyYWC^04r)Mrp}xG`-Y(k9DdRwFOd3&n4d%XiSK6ECu<$B*&D3-jF%=Xl9P@QJ)y@ZPQHuwygiqAfNlU-x%1ss9jlhpdEhh{-K@J)YVSLlkvHOU5T$ks#I_Bbv|F#*-6E0PcdbYUUpJBY5tHdOd+I+8abBY=JdR#m-R7Kwnv{ma^?f%2a+V1m4T5O(nfg(9VsH3O|%#*zy~dy0wR4^CHY=6w*ik3qFke!iQGsfnQAj~jM43&)-J8GqYpee-nBY9+GxZ%mO?wNw^B=`jc1xb`_&$~G!}TE5mO}k-uZ97_sF+YOQDnOMvkdYt1fcnm~4Ui4qm`O%VnCN!-JlVVIKp14}*y6MBk}j7k>e@&>AfE$uTt|$2dpczq0J9P-?y$zDGYu_&Jz5FGpv{`Z)Yr@9<q|CHxIYzdK(o>*YFY$8&vwDSB!4cr9aFSN4eglSam$D>I@Tbh9<-UUA9&(er613~+GMC3&>CYWQ4|#3OhjhtY{q^0=HB7yD_}N3&+vP~V<E=Qevwr;fhR$!&J_Xh)B_$A!IZnS-2CX*;Kg(=RA_v>?ayT$+yX#kPvFn3^|pgMAaC9s!^1quv`Fllt-HLc%A<#^b_KSeb*ARB1aciIbj2Ps$=KS*BL{b+KN=cLz8y59s@>?*P9x;v837c{$J^5$99`=C^tM(Hq=|XyiEu%xS%IMQMe!x57zT9zl*}eL3=Sj($x!-DdDet$wa>dk9YIA+`$k$B1*(1a_`Qtu{WFJ$9&<pO3FH5l&tqsogI%bgtI*cnG<MWjJ^%t&M4qWV1G7DyNM=tHAmaeZcZeYLqZXe!fy;p>88Rl2_~Mx#)$q19dxVPknD$6PcqXx}ToK{ta41X%WdjQd??__3OLFt=f&RRB}vO$V4KCv8?@ZQ{*_Ko=rZ}==%$p10vzfWN*&X!PI_QMWLzEJ_>zMzVVtRnOf!LXnozt@h++ZZhQ0v{>G?t+6DlhN9yBK9?I$2R*qW?JD(8;g&awlgSP0oq|5=G35i_&2#H+#7;%nYXM4PN!LQ@F^cNnP;;-!<@#};2XT+^$EiB!$E$S7i;9w38=IBUHD_7|FJ}-xMN)tGk5ys@^Gqi<B<WMIO=lBjd?a_=KtW7<a)D~Wd`0FgSh{!MAKD*E(F6TLQLFz@8PLNs~{L>-E#Q8i+^1bq&ZKT%6Kj`b+j9OTOYnu6WwZ*MwJ7(r8_juS3&n-rXNaQdsM4aoKNqj}x#p#^MlR2!hGq|0k9R<x#`8aT%_wO5V4)1|>k5(i8BE^!L6|8VxspZ3x&T%J7?}3{h$gv|{;8cIP@^MXmZ$&L^%f;wj^!Q4nc4|hBM^rAx(*d_i2@#zw?upcogQuM$(%!QjIe(#jd<nh3&?C30yHVf2-cCcmFSpnHb+n&|bK0%rbMMI%=Va&bsvslEaf6OKbkehw;zpkLeW+E^hOoVINjan-(FEUPKZ-YixGBW>dtXp3>fdGU$jL6o-w*HL^VLUcKc7o~5x)4IOOEK@e0?WHN}^xVG%3=nqki0;mgAz)xH&G6>X~ETFA>$rvDBEVPEx;CK~gK}+H)&DP+xAFGbpz?W<>m~a6R{=<ifSyUaqN~Uz*pu(iueITm_L^ruoRB_VF!={t<C*#tInTgJtSwPW!Rkp4GT$&z3WzRzrW@-0KsC@Us5RjXjOTrcHw9%Txe<X2g4eXf^qWIRm)@d4;5}QXIv|E!U~sLTd3{aYf$uv}qst+2Jl9YLf4FgYRyPwGWT+j+%8?r>H<XcziaZ7QW}-+}hxzMx+6r?f0rnPNs<H8FxHcdd3&{Q@)X_d}n_AQ^@T5qV41jP4=d8mr*03@#467JW&f*NQ`HT@l-94E4-y{%h#;bsF`D&fC2|pC%BtROHw+uGDrTX_yLV>V=PC>9BGNqBq?`i3<bU-UD&Dma(rhKQI07hdQY_<BH9*4ZgK0kygJca$yEIP@C@>nH1rqvT)l-g!NU$dh0LD{Lk;-nXC>-%ZhTZ)_KI+DhwZQl=w^EE4PWk26LF5Exa%7m)qH1te56r0_kOoa@|}@6ZDjLZeS!F5Tm5ymqh*ep+bnH9L42_v8f&Ij$=p$jh@NrZn(JCQrsm1qA(!HF^H1`EnmLx5Tt_Wwf)p~m9bP_~ZD~k)PbIxNkeVxVSno)E{2LR(A?LQ&`%&uS-!c}>6Pb_ZxdJ5r7!uB(GWW#|8`9p-HJijISAka?*DPD$-U1(7;p$OU>f>XS!Us#6c3FcEJ!2`Z0{51EUzyWdXT4rITqoSu_gZ1>&3HMc-m^A>Pgr(PAEI6)>xFBxQt$EnQCs0kHP7PQ@t^qTZI)waJZ@T3s)>`9mqQ9v5ILsyc{xVI?3Y7ouO}NRr`pGN)(PK~f6_Ra+T-Pr+WqB_+AVWerHJSm>tj3BYNmF1Icg<0bCk+_cUd-4F0$1#<+P->f(wcR$rz&HaJix|DFv1JR}hP0dW^;^3hUB)j{B+#R#W7c1JoG$U^D=iX8eal!L5uyf%+q%;S>=?jDWa!vhK=2b&AM-x&7YbJ1w3?FZ88|np4=EqU@q(eg|q@^i+{}3c0IMUg`Y>s(Pw^L{E3V5@C9d(^KHv{&_`XQ4HKH5r95h-L#)}&-|>rOWjfWCintx4!z<vmoYdD$q_%{RqJ{#jwPItJK`BiF}lY&mQ+sqEoh&2Bj0UZl#PRMzA}$^Qz(Ce^om{cs^tsfy33zHLpG~&?-^@bnnD=e6^6|g#@rVFaGujf*H4N21sEq=7?2&m=T{g;8>qj@F0&Qx7QfC`XgF?k(yIAlZhd^?iTc341fjEoEFek4-*CG6s9YpWUN_rWzB*oZj2NKh0YYOSRbsdl|Ahu!H;7ST?d8yPa2+4nQVLutatbBm{5iCY^Tv*NemGMrbBsn)44SBeIOk8RSt$*GgRS_^%z0(#8j;BH%R6#Gmf(*bI&_coQtvlU5^nkYGJtGrykzKblr>MzuArdIlY$Ea$JDpMz&hk45%KrKlVrYNQ#hYX%JQ5q&yM=1+b`q}uNC%{biCjHLV{h}Yf9D3jqCU1kM%nxYT=I#kdzczt3lES_@R}bglLM~RO;jN{BHP;99~y1MVJwzE2>quU7~Xkn~2-|LJyaQ@_y^^EBE_~O7x#sT(g%DL;j-uY9p%PuSwmgfM)@CGPe5nHTffJeyqaK<u0^1UvR@8X5=pk`wDE~&>yoTQfN%%RLdfwfdJk)Q~Cl^{bX*Caq!)fIX%;yG1d3WabVdV4=z*u!u;t5$HBk9U3lK2@Bl>oZfHE@aLssSeX^K2D~~+{8URPzXaJlWqXDqKA=JaE^f*5N(_{YtOpo;gFg@lEpfK<8128@M55V+jKLFFC{s2sm@&%UDLS2GD7qJ;ox}P6_>Arseru+H<6m&j+0L7$_A3)*i{Rd#Ww=W>#RqK36q4fGly5&rhvzT9!rzqDS6@Vh874qDvo_A9#>9%H$rO+5(DR&`s^jubpa8kO2&TTBkdV8(_(!9gIV<D-71}whB;YTogarfo6lUa<+Ey@72$f2!F(Z>_HVoo-m5>qJ0Z%A0x;vAW$`04)N|Ni%X0i<{1p8",
 "1|不成方圆": "c-nP+XVx7d4&{c*eaKL2>C^k)#@rxL&z_kd_J?jIf>1*6{`=qm*8jBH&aO}SPd|OF{=Wy<9&7gb4>r$w2e46kuhrN(WANEg&pOB0o_p)Q_U?BXJ7v9{7+*I68@&n}Wsf&7JbHxn`@Xll?-Dl0Y=Mn3Utz2Gb*I#F{5n*|RX(-1;m@8`<Gx;IKdxTye%+a<s#>vn--d20N}I*4I4|GKUU|!|uH9QseP8uddADEp)_qzdwtHKC-;0V=-M7|>9(~(U!}_YFPD8!!p^l$(w-Fd#qR&qBL_nqKNwmMNco{H4{p~ZLTHdJ#`)oCv;EqGnQOjTK55V@ea>3fFKs5i{r+e7~*O_Z1h&l*7?aVj8S*9@7CU3-85gTo{mY<nt8tfRrnIOkQVB7D$-(Ii5*-H#CIwHZnT7HM4BXE?G<9Wz<1{+2vK#ZP0H0GP#p+PgqRv27kMV0XJ65TOpK0a5;R*torzpe=rOt))uJy$tzJl^(PzH_x(`3ipO2FbL++i!`kTOY#*eP+x>u-y)9oSb5Bsqr!}Ud+$8=ND=|yJs6&={F}gMyXDNbCw-oDS_42PfCGpY><-^>)Ev>+4cvlvk$+qu|w+rAMAinf*3@DX9TCUvR^YQ26jYyTEQ&qS*4ietzbOsKLguJ?Qe5~+KIVT!O}arWA*CC>lt7dgYO#yTQ}$WKf_h$S~EZ}lUr0r88JNXDe=nITi4VXn^M>ys~H&HEv)bnV+BGmu*>^wY~IMu4n_kX7(A2&F=+2eto7)jQ@<N?iuO1846kg>ced4|i3M*weq}i$x((nvJ?k-vc7kp0VVQAx6(G7;AfIplG^l@!5FiEC<%4*dqUp5$`xT4fQGcr=5#HY4YO^V=?db0Y!7YVQXG)7I=GLRDh91JiJg&(*x4$}3qoHwWZJ+`I2Nk8-);{GqY6W}zBV#+B^7QPVRQNc*LmSrqFL<a7{+UhxH~6b8FnW-U|3GyM8M}q%X_XRPSU<t?twKpk8$m^%-<ohdPOb01wfi^``mS4~K$WFtY@09lxL+*|y;b7zUPtIl$Y73um|>^9Ms<e;02Dxv7UP@2itQYH)!=E>N(s7VM3pdbm^=berQi~b@Uc$A_uiJnMMJ;?3tn^&LA+F}kOn^40YYuPs;ByI1jvdCTr2t#3hMQ|u3ytJ&EBC`qAyPmkm^{VnLj~`kMg~7<XkV*)%T6=^@4AN8nE?)F)O8wtoMXq6jZ_<gSdH%DvjG}On&H(X%>Y7Ix+udEf5a|DSQpmitPR}p7!LQBPTz_?D41Pj2<f$T>AzF`_SKk`U_oyLF(~JaA#C}%2+Z8y%~=$42f$brJ5iZUm&}&=i|puLm`F`hw=uO7^EhSkMA`CJpIiYWy3$E2G!WCEDD$*RN@?XI=}<lBftgAM4(<CU@|4^m@S8(j*nwLMa?m^(Z=`etmUYXd}g5ehE;@0hP(&A!jKOTQp-FE;Tm@N?5)`RsvEL#<wzFKG77w4wrL?E=C311a+hJ<3mFPmK;XKfu0fA>a|g_pHIHXmNyB#Soa30HX(cWg`!<!@q-kxb_RUB52ccQE)R90KnePnn-NhoJjx>aKqp4=;dsWzO5b{<`pY4b_VCYkd`xD*sa{GqN+C4;GT2Tu|zSZAuF%;|IE7oZnM%0dWQ~4Og42U~%HI(P(9FA@)p<w!=$TA2PcW3m885G~Xs_4hEN2d&%LG8Vk*<|H}NpL2=<&7B7kc?eM2gU03*}&^V3gIsd{)4o!`XpwQ#*2f1)<k7w;t*?fwZteOgrOMEVleDcwT&JP3}&?yQG>%3--Xzof#q$`ed|a$l{9oPD`3OvHt2-tR!(Vu_L>0;HiAq8*n4TaU<$hjAi6?LV(f;z;6|a4gZ#c*y>iDLR`QTGg*aI;{kNp%U&;q;1PvkVirn=snv@(0Smp860}uKY)-G$&W@jT{Le>zY7pvz^{Fr6bJ6C4mzEfB|2#7Rg7aY$rg`vmtJ{XDoZf)dbV-i!sdWxZi`K@>XjHwgCVNDNDtr*60`*T)dqlFE;RC{6UpBM|wKUI%1F&VsWu?qSLA~VJj4z8XpEhThXc=gkDuo9PSmP+jq+_UHF+h9b#mqFX~7vAuAXPQ$#HKBDMwYx%ZE?TT=MIWh?=&A|2niv>llKSbh7mI@rKM)L+?sh@1hl+z?J7n~t#u!^;w0|Edgm&#FsbOL(4Hs~<xd(=Baug;AB#&OlDQ)Y_;)2*5p}|`Q4C*&6fW0kR5kjTev?BBDtT8aC6k@ZclxuJF$+|{eLhWPE`((qVbpG-S?X&Q2MbMg=p5u*hd~>_gdeGFKEwm}@Pjhkq2Da~_I19!j+w~3D{2Bki+DwKW@<RWHDkhBTJFf5;b!1yv$ryeZexBMTCHzQ9@!8l3{nVq|*Q3qzwG<7Nt&ibt$t8Hd*dI1nz7ED{6*m=qJ}?D7WYxjd`^9Jr{P5FO;7V#Aj#oG{*As?Gk-`@y76-@%LJx)7<rLdMxKW9|Aaw%V5rF74)@&a%8X7ThYlq7P!5^QInPc$k5vZB4XWOSp`ZZnKr%4#lu_e&1DrwijZJ#cI%pYUtjTvj$yU(c6b?u-DPH5R1!D=hL_$KEjz#X1&lh6y0Zd901=_@n}+3d9#iJu$GRVsMp@JL|H(ro^|1EVgZjTGuF%s-4oV&PTRFBH^L3}U=Txi?nDbSb~q{fZ->@EY2<Eu_H#Y?m`{18pC`=$zSTS+&H#^vQnoYyIqX!@6EgY*7>>pLsSzaJ?z?<(T~qg`URSdQJ0yB2izZza46&o#EQGKGS4i|5}Eo0xl5Adh}(mG_+LCQ+Po&4Pr8j)lZE^gt_*Ynt}~Fw)G19%g}oL3`_1SFrZhZ;85Y{&2=I`3|BT?_g!Ea%IAZPA7MK1+|iteFbQe7JLHt!rb!SO&Edc03S5V>)g|>Bjhhy>-uG#4d}9~;l~)MtTwo}lstJr-_637C4Q+#8=nLTV^nx8x()_Lrm>Puc+i9p5o7I>y*K@eB3GjWINt+7Z?^I|k>@J%8o;H*s(X}-5{*iyMo*-mW{>9U)MZ5tGkJ#cG*Od{g<cQjRZ4Bz2wCJ}(Z0*Mgsu5LfHJc49W@QB8z4jfPwH@HuX{42iptnz!!&*8eK0O125!AvjD_2QRs07!W0wkpNOyLEontE!6hj1B1;Xo^!!O*iIh6c2}!YF4qc3wzGVO5q!`Ojq3wP~>iw&5@)#p?AXb2hL^9p`l@8$yMS=(6E|!j&VokBo?(vDNYk1xy_qk-YEBCQATHvG>5>TG_W~wwMY{ysD5%FDF_tXSZ9@BA#66d!w#0Q((_TO%&#%d$24M0MQ8+RHX>iBh@B;#)ld0MPJJz*|aZ=$v+Sl=C@+K@A2y*WT;-3S=lly<yg3Vmy{;z|0a8}f4w<iYuc=;5!23vJ9}!D>{^Iv5k|z6$ouGhYEf%?jZEu3)R2l())9P?7E=bAImYa44J;;qJgQ)W7=Zdq7^K*640rYDlxw<-P7lyn>KIhr3QsF-T_W%<2r7s?s@E4esRHAy@j9d<aEj5QBfSo}@*6vh_mRFDtGD7C1EqLY3l5JA8G9<}QT&Z@2~kr8dfy9sl=CzKg>8!^DzJChxP-I5YhdADx75*;^l3Dw&#BncRR6UJ7d5bzzW(gVK;-ho>Wufj3;@_)jVkZ#f?tR-+1%aY$$cUQ*=&&jc@+|p@xFuMPiW5{#ygOR!FZ#L#Mm6KV)lHrzFq*plfz#)luG8$JBl#MyQW#^T2(ws6HQRKQH86-5nRB?U5qRx;b9tly@LBsylK*&u`ID01Wc=<j(Y^BzgBcVfdybA7MJ0o)(}na3M&D<IAg-T=t;44<1%Vs8TV*CRvd^`s3fu1KEX;aJ#j%jIrDYUN`Y=KlmW{b@xz&etAXbq?2Tmvs6Jb96l@qRV`1A<vX?DG0UeOCXx4P1a{Z`iImHfGiB&gZ%ZoTI6eA%R0)}c2E}6OHUcVm2qepVLzF`9qV?0V2m@cq_d8%ijJW?s7+^OdZl<^LCRoxL|rqn(jNxZG@)NRuoTP2nQ3*L#k4aWuPFHd{8#29yxs~xdEb-R^Vd11B1eHk=^3{M@q{$Ci_PFkUGvDDoO<uNi8(xOjxna+r)H4N%PtE($8RWl``(6$@WM)eaqTkHFJ-(JyvXt}Tz(|Y)s{xI&>={bubf@HSBXN@`4xjL_Q+}VQKFZ;Qudd#zwr=_?2EKK$~?T^frGc-M9*m-@$WItw5n7gy5JfV3Z3l+Y7+=rSv$_f=+vw993D%@U5OF;%>#^%z3)`$ix@4@EV^a`hXp@cgeL1SW)K8n$%-rpGY9r5bfv#YNw-ZNUxzCO8T%23tG0mz8;iU>SF%mHUbzyR$dhH7Ljd)mAlQ-}<&li#Vn<%fEaKH@-R9Ik$OW%$}BOBR^H2)L3xOUs32!Uidc1H9UJb(qYtE**<n0P9`<)|U(_NEI0dVO7jbJ5jqr(wOy}cQW5MKt&z@{N((|5_}_(C0vD)(QWl5U6wHD_ONZPz(Y=H3E@9~3IDOV!ea27=y%1kb5(l<$jpye1uf+ob`h@VUuVKfjvNed$Et6>Ga>=KeRiQ1OALZB<Idak{+aC)6C{`m{F-*FXOzGz-DqmRu}Y7*6e9U14)l-PF+e3&{^8`+9Yc8+t>LYNS-zBtWe}EW47!3}F)>o6L$%i$Yd)+~Fj7f>4Du#SA4qb{a4#86ComDrWRbSMdMe216(<@|0rudU)~?mQAZt!IM&Re<?F@X?@zqnlsz4~IXwc49mU;CXYPM^xkdDytEA@Fv=U8@sggAaMm>Z6y6<AF1#xW$~wRQ+C8-w1VRCX*0<^&uT^75ju-vB|d!b`-QpJ87+&re-+tIpJo2*p9=q$OV7NIB}COlVsBigmRaEZ3CZ;03P{D$D++<<Tzjbmf|cXLY6mQ2wT~4~g=I;Zkw}4{>goyQ^B}j!BC=?BZOP9vM$nSR|Iv0G<*SdA}(!^Xi7uPXsE4Qos^SIm3uk&Bxz8e^YPxoy@lzBPD*J5fW9uwraVve|!=J;y0Xgu0Mq<!NukoOO$C4WB5+UcGys%tC~Gl&5DRYvd93QW1ZbWC0XUMI9uh=7{mY^$4EMj9D{eswVaZT>^I#3x_8D5=p$nDKia*I?JP(z@YX!@GOgo&BNs(9xzVc%Eu;x*ek@vO8)<KP%J#SYh6o(1@!Dn20EWXy<2XnFu5SS{fzElERs#x#LK@mhn2uupxt#g4-st7^EkChmK9Rt1CrV_^=`&0?kxO(E+TpR_&sLDZ(Jb4iTuE%v#QH6f#1c_Ng|r~lA~DLDNqdG5VNTaLN1ADy5gu~>OL!$2_|<wa7moFvYA*P5xrkt-bP0Ul6~T%+qAOc2f;BE+jszt})$m<%AaCN**Od*ne{)x^+47Z)JKEEWg&={-e$?=^o+ExDklAN=#8xKV0}hcGebgCnc7P&61(7P?WZ(1MXnTo_^}Vr=@C&+n;DWKfR3l^4kH<PO=Wt??xptRvL%k^O^%uC$ih(@YYjvf2w7-c0W-G@_WoP8W$^>QeBUB}f;cay}*DwO?%j>M2&Q&rxOa*(*oTJg_HJ2K@bb5lbyawUN=7f^@5L4pK8lhp+gG*5!pbT(TDV89W@1nFXjh(YHBx{y!_Ld=Bg1GT@sEt;BfJ&}=essRla`tqzWX1xp(|_WfX<;j)=xmP~gzMS~M!>24uq#T_{hq5(PI8J7Y7vGM2qAIoIXhuaASRPt=P<GVWV}86<o$gp!Zq|5^Fz%m+AvH?&XwYYF?r8d5Gs*!{0sIO3m297B{>BY=;nL2ZC@L6Vc-`@k(^ecCQCXJ&M?_wo`kk=u1~BbwLWvQH8OSes)o}lywDZS^*4o}OkO+s7`Bv!6x~izs2|7Dmv?(kNsg^rd6c*6OdhdZF~@>4-;~YZuIbgDepwqH?$n?axN-A>5&mKrW9HMa9_@F+i`>avwkY|?9@)c%5m_&AMbeK!M-ct;1nGXuTjoMwf?UuR7)!gZQmNLm@6HaEd#*dvjQNwDZGC)l3YNDxm7!$(QlRqmmE*SaLp3#O$#rUhvuU<5>8{_74*^@~x+Hc+_}o1irdsd+`B_u4M(vRe2e)~rQ1Pmlees%djsa$;-&Yxa$#dx#)*tyt{;RRRT$8~VdEJqeR?E4Xl{o}9fMez5rhJAq<<%3hV=mmhOgPClz-qB~_-g_TN=Bo*uTR?6aQ}bQOl{ZyhnG^<m7-ya_7Y338iZWszNSU_0unMZE(eTQw_-x*m7*=y;-w5OQ|F2})Kkv0GIM>c{Rl#((%W`~X}GS)4f7oKYQG<YV-f3n@GI}fETjJXWQs_PyeIEvc15CTcuUk~#jbn7#l-u9eb)_X7F~2ZS+mB%!=L17x1nCcsW7uW(|vcjHAv}K&wE8xktq@>4eM%-@n+|aG46Yn$!Ev(J@35zIFglO#YSlE5P)dvSLSd*D{>c0OY5)P%m`+--X8Pfiy|H4a&x&;r@s(iSJzx8q;!WMocJ42E5?H^GnCBY9ly%%+o6#=!u(!pWji<Xs>Src#?|u<;>&}I<>T;o(}82I?d6(C6CF&3{d#eQx5gy0D>-}a$6)X;C&_{$`fKx!W*+!59JaTn9)n5RYj|g|-25kXsyilf`a_gN0_y4ay^Qon2C70~p<f}PooS1=reV{23cHp8RKM(vq|Z-)4I6Ngc%Q}^Dqds6*R|u(bLH=#9zhsc;j-pp+8;$@+UUPd>mS8KTL0UP{-d}v#BpwvDHr9|ra&*xEi0SfjYmRj<hqO*VP&B*iaqAHVT((oxq+vod51bAca7arwLz5B7~WB@5?wbR30B`#B=dmXqsN#e9calJ*?(+2bkq**z&wB)ollJZ8d@(`87-}70LL3{FtajJ7o9$oIw{4snVT2r%@!#Ao4pwJ=FE#aW_H=oUJhFlD~FP4p3bD~bSx7L!~3_c`}&T5fqQ#tglmu^LFPmKCY};x++1rT5s@^uoMZSi?Y5$|wr#FCyjpc0>|bDJ%l+D5lQ9-2(|i(&D{(dye+1MtYifzbDKLM25&&xMQ6NZF;-sCAhiBwl;yZV`Dv`ihK%dWW7xT-!Rt%SN!mgS#D>QQ9wJ2Va;D|gWRJ>d;R%FUA<E^=-!7@^vf#D;isq#HpqcrsjH&sO4MSnv(UUM;Ql5_d$-64O=k6r;9djo0Kj{E!#1bqe}!0vc+%?PJIm5GI);X7VBc)4%pw48If!{(=lp$n#Uc2np&QHH;4xiG;bP$pSL^b!i@q8a^cxl2zd^CrWj8`<2cG!Tp5Z$xS6MoONR1_Ql&J^N?9!??=8CR~(s3FgcVja^n}@?)DPV)3!i_~&;SqyI=L7#pWWWc5d)X%9`TPh35`xD*kq7H>(DXpOt;E*h|yiStIZ_Oy}cX<;*rdD{hXSKe6kVB$-n*|pp$o)+l3yG58m^R`cZdliV`gp7(ru9^pDr7aS<1{%mfpiX1Je;mid{JH4Yb6MudAqjQ6b7CB4^GeQtw%c)9U|2HwwfD0{a+4g<yAO+kH^25?m*dyK0Q&aWxm&Mk{W_)5=+(~5wTLa6tK7)Ld#%4;?fTwSGbX3Bi>7|h3~Yfdl*;&tmA(D$kM7?vys+X%*nTVL<M}pku5l;X!7v5aw9+yXd)5exz5V#IM>_%|m-R*f&us(PyJwG`A)zZBh-rFJS-U@5+6=zO4tgxB30zK#sXqn=gn*Z_8#9@+QnBRUe#8untzDeXMROpTF7hp%#u}jNtbh{N{R32Z=bt#<xak$Y;LRk;)JJpK);pmlW@;uMwIGl>Dy@oXpMNN*oCZillf8@>pmu*ff17OGZjE-g-y7S>8)L(lmki^T<MX3?q}~k0)Dqh>z)xCq#g+teA69~q<Z|~M|H*)_legNfWo}U&{W^cl@?Jj9fqT5to`__%(!Ze0{`Ml~R&Al{^{VaNr$TfxJ0gs<yR3lL^%<F#T&@Z9dJ?~}z<pyDsD4Ry+9OTa);}{IHqo4cex~MbH=#avbjh&It)(q9b|swiB!c!6R9o8I<7pPVkYrco?z5WPL8LPBfP?xI%2-VAkG0LulIOZq1YTl`oi$Oc_xywx7H#t|9=>4Ga*+2rcZo{Dc&BNq<5eSe`;8>`pXP}r_xn7IA!gNIpwlB9%-#uRDpOZFZGd(dzU<CFzlUX98;OT%gvHhquq!NWx!p%P!orDnV2x-YztKyA-gd3p#KiBziRFKOk7W756e94Z_nqwn@4qE-T<eNEE048sGAvj=D&!SjFK3jNSaCKVz0-SR+L@zr??!+&RFrdB$4oF%;z#a#5ICH&3bVpzMhN806<8zqSS94AvG>iY=eaZEvV7%=#L{XLPi%Q(ytr%MS)1wka(6$t)w}jHKvtO+X*c4g1{3uDT52$QumLK3?0xc1t03rkp#{yIH7d!K-ffj2>;!K#j2-6!??%YTU)6_l1xp!F0p3$ye)xB!WAqmYGpd^{WB1J;Z4c|sdle(O|Bp7+<O(C(7NAzA|5{_zri$Seg}aWV?e_KW^kac^v!7q9S-YvMj@uQjHC9T!o><FD@Xh7Oe!H$S|4UdLHKV%6j=GkTN83D{A`YGZo){q}^eI~2m=2Mj$+fb<mBH+y$iZuwZX_@lJ#*=sU{3tjLM0G;ongma&B?DrQ8#Bcp8U?>Lc)mr#JrKom~tK8NHQkaxCAK&IpbnFP{2neeSuFtF0VvO({m)Kn7;E2o$Mr#nOe_p_#2?;Sb5VuOWtYa%WkbB08p<Q)`m5$gx9ZcMy?6njT;~MSKv?Ri6CKa)fbxEwjIbwlp8(bARuo)6?!6R?TbaRi<H{xfX%t@bt<CM$u1LWqDS1SwcGRFr}XDLK#CwV)SQ2v4?|^hJ*>>&_@mwMd2q}8RKvVM>uW}7(|?{2Gc!7IH&QzqljAa(PT&6yTGiZS@SFT5v_{Iu$o=?6%Z#8^9C_f6#pv{F0}IWhoNI^vR_yMB{`0f%yZp$Zbz{Jg9dAm}wK9eaCG=*+wiv+it&i8Y*3AAkvvgR}8}`MCqgJFR-!Wr{O?r<yervbPR+=f^-^-4z#R*(OwU8?`&3+xF^+s@@rRA+Nw_-=&j~0BtAZ-0)AJ9B%<fn7++L7D!(xqb+c7&pD+OyE_Y=vC)u1b52TvON(F=)&@_NoMW_x9M97Zt}}jFhTN{-JEA3>a_=QSaVvtWA$Gyo}H&dbe^VU#CbMC#2s{N=TCWjaAn!m)NPC*kXF5K5?!@l^O56<9T&KO3%ByjdsrF@kxIzsPZtGYB#LhP@+z!IT0X?%uHECvH!cwZ(3AuL)AjfWhe<m=hIyaqTcl58YkWmOpEXCUn7W`<Vt0nt|kj4kGbHPAgPAIqkG3eE%5X6UZ08Q(?CYM=E}^|L^d;(uMu-|`aao)=i``<GOw*wzWtlmxYn&Zj|6#FnyzJMl%+~W+=`u84qLGRp;MqDOjGXy1bd;yNg?kinra5`zqMBOY%3==pIzBlZ;a%Z@#|z3pizjtZwyDzg~q;q%-Y<vx7sy}Zw~U^-zV1K`GH2uNYU1;41bS65ehJ(^cb|A=-o{C86}V<b`^_GlMB#!PZ3K^H6H16nHG305by8#GAC$l#32yeK`^hi5hn$dPmv6tbf(OibJeC-+!VYX<(iGLr>WL@#r?=_t@TIRJ8RA}onc&{|Ao^Jk3@5ae@hex{(@q0KBQDE51cNwZ!i3PR4@3Ppi~4Sz)qJ?JR5%>g$Th(kb*v)h4byH@_h)`XYs{w{z<7=9$0AdtMM0ePDRuj_eg30f_9T?hB(0mS+($>K>3&jZc2XM;;Ny-GA}UqNU1(}De8Ru*o-13@;-h8pcn09i|`lhqT)f{ypQArAc&Ud@EfP%?_)`Wkp&qCexMp}c{HQI8>hQUgx*KHN7!4qpm(F!ri-x2A6TbPljLK<zA3VrN~nHN7$WY|YigBnw5MqRA*ml-my)Dg455L4OVoOJAcn2H2KDXhY#FT|E^a%M0j%>F(SBBVq>xCDTs6oHh|0(IzrMzAFH?A4h$xH;ZCocGskBB?U>x18K^DH)CclMk;j?NFy0)Qjn|clc^f7X)GCeXJ7L5)G+=ZLWZBUC3)IuDVQwZ0`n+6_|Dssy#oq;w@y{5#N#@D4#n)6a9&5_jNn3cyaAoF8{n3}9P-lRzaFCIAV9R42eBw`8^y)|5ukYOTXgFtK&rY`lMxB$%Ld6|W{-H&NGgono9rl-0~QQ~8!YGun`KL&-xR{&G@vZ;8zR-RO?@jf>H_5MM2>GA%`K^lAxis@lawl@R2G%qz+dc5O?nIU!Zdz!H<p&NpNV}KG7T?3A<SMTeuDm^xPgb&_riug{d@qN6mcY?v0QD42`TJ@|%ZarI49i@S1y=S`PIZT4;Lli{eZf`eNX<mw@k(A!>K29pYyW*Xu*rG~A6iPzMeGWD7Q6T6gm~YkR2(UqHp2wVnI@r1Hcs7RDbtmyLvau|2(4*<cP4{6M#0Q(M&V?k<b)R5HoYnNHFC(gH3LFQH@sS#ptkaUf$7)=8U3;IFP$x@|4?~1mO+W;1AvgGtGL?2v<}>iJM|3Cm?qFCluSG2<_DKTLn-bxq5TQs}EvF)<sop?yOxHazN%7jW_@u}^NomqjRB2+ebmpbXqq}93T11sgjSyP%3R;R?eXnzBze!<sFyRlVuGPoaJ)^s4oOl9$&!g)xzkzd(D=x)@KXqL^@41h+h?AMmq3hx^<M?`aT`2H*T`lS-RDdXq6<36v7{<L~l`_?5L7^8a+US!^d?(&gP2uZ8OyQkEOraiN85=urzMhVLvE$XjfXv$Hk`vq!VZ;>g8jo|VJ9^01RWm5Nit(#H;9-(a1`&+|#|Lk54?^xS>ACq>709}JC?UmTROJ}W>Z84=%!vfWcGpYI=m~KuGzhaae1;c~MKPtxNe-t@@(fXlh~5IF$%Dci0s$7+B#B@uphQG>p19L<p|C_mt);YN8`}Lk+o-k|zU95tWa)8Q6O7@9NSvub_4s0(tkN-!cs&mLP(9ca{(6h=Nr<on1(+1afMYT57;(h9#;-pNW_EG8N)Sa!p@g}f6iSfZL9sROo8!mUymvH@@W)36wU=}6y%h0sDYOmkXs_SW9$(j75su!_7;&Sbud62@O^ldA4+^n_s^%q2o5J4P!C5S+KTQqJ%X<6sXl$EBEqj->Hg(8<C#a4Y#lteY))ic8N#P4ji|G0~u((!5p+9T6cb>RY*T5ki<KD#+E)ijipo*b!rT8(2AdaPl0YTSF7-D>JLHZX(q7rTo><`w01M{fjU>?6#(^?;Ab!87fkkP#Pp#`ZnKeP?Zln+e|^%*DCWAlNs>S>ma4{!IRe`r=%5<aA+Q3@X084oQGHVhICB2Idoe|r?kkx@kLD2c>==(k5Jzz~MKpl$=Fohafe`j+(_{QHPcF}$QyY|p4JvI11d?6AoWljMfrhJ04v;V-ngij#jIX?Q@;<MMp*7fRekba{^=MxnU~{=t*tm%)C1UiUe;^a=jPw1^_LUKFVuqX=zG{~_u-JebtxJ&Lp-TqN@NOd)FPhvS1DeZ+UDstdFx!ANwno*API59(Q0d{LNrylCT;q!tH^qiL~+((0E&2}(RElvceIN~>H7CD`vlZ9PLoOaUC0zQv`4rv%zJi8yV<5|u;0h=}6gVytDR_DWtLM@tz|SP>~#H4!mYibPaQQ%yxuRt_zcgZP<-3oRS(kd(us>Qj^TGz4iQZ8DW)Dl1ezX}H5yKUeFvu%BG2mtv`0sz^EoMXRD-4M`hG&W5^cv*S{7QL0f^#lfU3QJ)62txH8sGMe4%myWvG?llL7;0T9IKHCVtO<h@1_Dj-BHcI|LKuqY3DY-Bq7<l%=lsxdYLPSyxIIqi@Vg?ZRpG^%U{s)CRNn)59_bq(qc^rXe9tck!c3yLbWzf+R4zCF3bp-`F+Q2+!pJmM~L>@cj>_GgF_wk)#Bi^OE=l#MYqUYA5`czBi<+n6bEbX8=`k5P#`u02b<J!5G*eB=>&rgi|?3D1j#u5=R_~e8wl=Gr`+-W9;wb2(vq`s#T5wSF;R$mmZ8Zk`ej!Eo{DdD`X2$FDJU-z9WuIYRHx~2(pe~pL&hfk=F*{zuRqw7*F>Pz;iY)ky_*2<-E=?%*L42iFaZwhkS(^6`H|EfeX<ShEsDM$lj%j{t1_l-@_y)MNP5%oO84o~>(vbnh&Cd8D!P=gw%$G~WhV|77co^=`M1!mNZ=4(*C7@47QV7PdIo1K$q3SSpz;eV9yCXKX9?Na6OoBS5OfzRp-=v{qXT326Y4O|!16VJ)6cAt!>b%(LgVH)^kRQ&(&WcaR(10D>e>(X`|(o0BC;0Yo@fhUNV;v1k5yX{Aa4PBQ<qn@3Vb>b}QZuRv@o*;+Vih=RL2(&jS&rX|#*EPe57b1R+ca6tqBM2|#F5k&#T2inMbhpwhh!1j}YzLMGXQL>d;>^1pUnb4~?d+zA&r5-;C~bm5&r;&p^4R<`pY6#Zl=J3Ya;o^L-}%=c|Lo1!<SN{)J9%Q{AeYNWW9m|;VbX1bpe~1et<j`$!)wD7d-eo{JK|1p2uo*Nir?Zl-GeA~@|ySzvU(iaH>wM2&C}_Jw3AA!Bz0&Q9U{8M5}&gvglj@fq1KC5lD?qQNQ(8;-Qrf^J=&)dYY<d(%}lW;)JBa1+CFGrx$P_o5!b<=;3j9Ub#Qe}NKoiqA*R5)Q0+d;j6cod>*8zS;CTh#2Dok%j<2K*ISV{Gim$OmL~RF$^VpIh9^~nBMoh6DoVWYl$?I-Ii5BTjTBkHtJ<_bFTBPS>VY0O|djedL)MklDe4(FyW!Bc$yZP)4UF%Zl{ZONgq<9zIgkz1zud_ESq50006z_V8*b?V6JL+ki-@DvHUXp=_{~w<GG32d|m*Xl#*MP(P7>dTLMAJDa+T8O}D9ObUg>luJ6j2Z^H%K#pB}liRUX>o_?F*lLR@BR9gy<UYqHCp*e)%oF$=_o=MpC?su7kLT>6^MPxhtIRgt%_JY}<PLQ$fP%UwCX^-o-IA#rK`0co%&RjnOQu72j*8V`<!HDKW!!-8><Fpxmv=A(WFr(R!dfu)l)0bl$BN^^g<YoJE|R=jYnv>*{OaoP(BboVT3C>N9FkX{eU6huYrrfznx0+8PgEhs`u(^I2zZB3EyoprmuCfrfoWQq)j(BB_~#=o&Q>b(uJlrO_`%{njqkEKN<ZM6WU^l<0Yyn!4-h;hqAg=W6GKj;r*aXHJ*p==ry`Of?=Ky|ckb8}lV7%o<%2pKWk4PnzAw&(+6>srCpl#W(Ox;$3bIVqVBr#A|bf>~NLL-y@Fe(gFKDap%aIo%@`g;Xkj?tmkxIFF~OMWQ*deS$~|?s1o=hs3QFF{vqL=>u?G#Xl0IfS1r#0hwbB&6?j}ae--A)?omAt`^^1<J`p17um{;2Ui;(XAN$Nb0bJ{TddsP<wJ4rUr@N1@6}8Vh)m37vf*NjvDb`B0Q_n-{@4{tQt+290=Q$|U5qEEC1pNQ_?(exbsMERViFbBChZa>X_f{>9;+<UM^>QxPbGg#1S#>5?gmI^OP|xsL^}H$mtM@s+Mc25P%vEH0L@t#}?Z<bkmj<t)#l!C`(b|6NS=r)v&Uc@9?u-%?+lCSmwf1#uO{opITheBCjzftS@u)YB%-(Ojg*_EqNA9`L@myUa{sP~?k)H9+-QJ)M#({VH=tkn)b9+2SDDAd`@<=Ztx`w*6mHbI=EkbmSccBIzF_l_UoGY9;l98JnS9^{M$DM7I_3P5Q6iXv1=(r7Cb|lXZWF1P6e@lV*hGsjGgDf$@(-b$n@osOmCcY;}Mr{}zk^T7OSmGPn%iFVfz$>rs>C^($T8R1#rLAY3O2B7?=o;QfF3{LA2aLzuY*}P35n1<IyA+>WL`3loJE(*H;*rhAUiqTm%LD+8G$RM#-P!GnqE_&VPV<64D0=0-6P^?iQ+$Tc9(h^2GDYIxpHdWFW+R|3(lRb3#q_`p4{V8-cup6yOq@i?1BH3r`HaN5-NC=L!#41`^Gk@&%~r|lL22%GDR>jR2IY41x@F{2PnhCeYKNl^D(#@mV@v~a`-ZsA6i<(1Ykk<0OEW0<ddbo39_biO)Zb&#uAIP~&MjfS$)Xf9XEjNU?TilM>&g(ObgXqL^z53KLOs^F6l%TtrO=|)f;vO^<6Jc2dy%g-4k+zaE`>VIH>t_Im~$y|_zsHu1NmO>3M0;Au6=+eOPqsAP0c@3N3(;8A(}_*FZ5eb)OeC`Z}z9=e7m#12X!blD0?JPTq5Fh6(&gFO^S{%+sW7ay>kS`-?N-dmeKdPsfEA0H07(QG<Q<yrO6~7XVQ@3HCa#m1q&mh6zpb*TecfZTw4&ez$*)_T8{oOwTGELibvvql<<Y+ck;`Nh-T{RdWu@GYt~>kkrRjTb?9oJXv>7&2^~MB(S0XpYSq`7cC?d%O~k{8mZY2T!F(sxnlXF^?=@mB&7kz0?o_rDOJiP&2~8uZSEa|v-ogiGmEXc=gy<UUGLwQOpk9)cVz!$RCtb0Gy2@r)(6G8L9VZ-mU`fL+N-4}_ZzOQ3Uy7v`l*W%^<b@!v4{?Dg#*f!(Qj3ceLUfH|&Jpu-C~@7$6iee=3MKYwQ0(1tDU`JMVU83|MAukiT`bGVRlK_;zleJ@($LJSvTxjW_C!qz8eP}qBk;#>c~Y3S((|M?-6=Wf(oPBze__6Of2K=BG!D=Y{N30k-N94bxFy0HR$L<Dw=|ZBh^p~UUnAb~3+QVeW3;wg#2WJ}9%+7yZ4{-vIHt*|E-W#XE+~|kd1s1QcTBf)z8!I<<W0W?C8qENg%UIOf+~-mRorwjV)pW%dY%z~=(#1!abf=PEGQ?Lx>PRJgVNVo+V7<%OGK2h2OKuvI@Xj-7bM?{&rq7wx5ag#KCMKeE<{Y}oqCIUmnCHfu6WM17H4s_f-^2C@DXQYP}It7t?RksElx;8iFuKx4!<Qt6x()^;$2LpJZ>Lb%AOa$aFi!|L%p<f+<S5Xk!_yfGnd-DizDMZIm(@gD009^igz(dQt?(EI-u*zW6N<xJteP~(k{tC<{t72k)3=-?lGl4VK3Hft&&CkJ@))aiqe^~SN4nWDVd!zi&9G7E`R9Dh$vXT+zFaeiV}>oSZ^WDd22gMrIi$GwrAK<bFZNKtu<{Q=@pjVlGLWXM^2EIA&yr0#M7y?(f#<eIpK$hxNh^VLqykD;+uRY-_E=B7UJNbDZkOBc`0fwesf;URfDoNpjKF^A0Y3NqSh)w(b}ZdxvU$B(~}IlZp#|AzU8lM6G;lz1*J+ksdMO|*urh}J2?M5?tF$mi|x9~5)o0br6|+N3Jcfv?n>)In)?lF+t#=j1M6e^+tmBmPN~;oX+hEYwRJ3ux>S2a)wX_<CuOUd+vNEBa<3#G4=d!)slW1Nc&48bQ|<BHPWxpxFt00djf<E<>V4;VeA3mSok$B%Ge;#MY6GoJT6)t~9!f+cKTXwqPS32k<{I-W$|J@+;lBLW@6@+w9jZlxxo}Kk)}1QVr0^~7@_*&=3FmcrOTu~G-_xB;_f?-k2N)Uog{2x~%~%(G!R>?PDA~jP8T=*F*F6u5@@>oy)c2T(pzFSqI1>rAGOSX))DBARV_F0A8O#M7BU=8NV=ogHz>#k?g}an?s4pnz5N~p>VPVQ36R?VZDX1{rp)je?zqwbGRwyvi7hLW?Kvh|&0VNjK1pIB*L9NiYSqJxFv~c)NQiXLF#TKw7;zG1e*Q*mI@eIEC%KlYJbr!{vnkD`@DiP5&P>emepCDPePuKgqURZ=iOrh40n{RifB}?s6=keXDnQ*2a`<*P6OEI^YcZ=_cbKEqmJ%Tl<!DrqWPwra~5)^r^CPglU9T<HEE5(Q@v}WCFqq{$qRN|g(NmX-<Df25lA<g*nvOk%uul6xBoDsdq-S3aDYvw}39atPkHvD;+$`5%YU!U6}c_!X@eJ4xvQazrN*QIAhyoE;=fbTeAHLZ0Ut5EI-Yf!8fN{_dvx>_|T9>Vc5-=!3%2Ne~Gi9{zcMbAez>I%z`&spKaad(fq<LbRTUg%_wH)`x~2m=lbGx%9_!^<rc4)!uMp=-VqU9>6O)KZ2S@GAcXuy82mypyGIDZZr;5sL$7p1+i#OYKq=3fz*?F2!paAeHK+3QLcVb8(4ZcyAlfd}pa(L{N$r8AoqAfwE|i0dH_3a?uEsk5<RlkJcEpp#362?mIBy+dh)_)sN(B%17cW=e;C~JTc{xsPNezi58vpk<7rEAIVg(ktELoRr&Exp77FpR7;b*&_0qmV)Y}L6<9u!nQ8AOxt(U8k7S10{z&rFN>VJS%Dme=J(De0jv0eG5^g*n-PF!&4D!mgISdQ&x;OPuaS$=ZyBJWm_+)U2*ByE$PM%#>@Vtxf-O0=3UZ?ST0;^%-8S5Cz;*(ODcQ_i%-9SPtzbUQBvSK|pkJ0C#hNO=vOD)<BJ#^sF)~lY<PV%q*?|=XMKmB1jM*",
 "1|中": "c-nQCiEU&#3`7%>7otuo7Q^|cu~kLtcee+|!1&bDNs5PhzQ4b}>VIvvv1ftMkJa;22&*sa=P%f|Z|e_is{xMMw$BHyJ_y?!=Ybo05su|!T<B(8bFAgPB^<uC*nGCJIRdq#1&M6zm|92M!FsdpWOI+Uf<e8x#JbmH)2GfiPIn8$&4h-{mT32;T{};Chs~p@-B!C(Yd<U0&E;)(EoR<kG7PDjXx4pwvd7F2e>F9lY}GtgYjqzD+q*SS=FO;h^V50{);q3&?5x>mG6&=xR$fxD(dQasI8UO}<`$Z6VOuDIn-g23=eX5(cd_A~C*H7qk1gO@!H#Ka!?G4ybgO<$CpKJtFu<x4uj8pjAHL;aZJwH1^fhd2F3#y;fi7c+RoqZ8P7V8F-#A`Bvktj-qcbG~R1DZUE#{6|kA~GV(rfzh6;V-JpO(y~a|`2D=1GprZS2(4zpox<H;1XmJEL<?+^1bQpatPtH7yFbYzXcSjV{DZ3p$Q?r}HiYQuTz`X%pI;E(;fHg4Xu%I~`6F5L(@h4E`O^*R{5eEZD4hY6-VLGhjb=O~gQN0dcFrn%89TIUm;{7)62zLBEazcMJF^)ONQadzfzNy61@ladHlf_!4B$B%H?+nx8uo9y}AmS_$j+mHUi(Bki>6aiUk0!in3=W40$wcb};xQdtINg9+m@I{w{}Yp31YTS#A6VYk}eGsa)AH>9Bbz;LgQqmO5#$C3KW=b)M`nXd0l*MiJ*goo)NAyyY0uX6$pEjeJqadWPnIRhe3-hptS964{MsS#&_+cF+2f_ZpAN7YHll>~>~(5Q{E5fDi_wKU~z!Ck}dwJum&4Dr8i`B5qhip;o^BIYgWwsEP>C%Q6GDt3|Y!XyjD=T@-AawRxhyESZMY$&i0XirsD$@=<L0&z{23!M7YT84k_6$L3u=t>H|-+n2bGpL;hJ}MZK&#PKT;31=&@uEGPpL+X#mHY51hxdQH3*O!DgFc?h*T$~x?7yk$>K=++A}XqlXRKvNBS3~f@Puzz8$RZx9Wj)tXZL<7E;SR9Pfsf%Bh_$iCY*D}!U!|tnh7H58FS{?Oy^%JfyjSBz1K^PX*_d?UnM${NDLi49tg52V=gGxzjV5XW@C?YSKZBKm<Dy%^UAR89eNO+3D2|YUGeP9=lAs^cxt9kxM_~eEQ!#v50FVWrXjh#XLmuL7FM%Yq=07DuJGs^Rh?dt_3rWhfUL9m(g@a~MkDn+yWh9LaNO{7q!kYfT;s}-Pc=XJI0(zOd`I~c``r$*zGkm}Ve^5fhu$E)p7HyQ{C3L5L_dGSS(n8~xbbx@z9UVqgpG$>!quh_l<<$(Ak4b<8Adm2eumsDm%f#ef8g6O-yfs@u-9bJZxr`};KLtJ!@38FM6FeVM2n*ge@m@hqTkdaulU<)d5Qk27C0<sDlrJXVt6i?4n=nh5-sc{q845>aJdp?nfVWe0z~^!!p&xjBh}J5DdCxsE&L9EM4}c}Cy5qE!3{yxCy7KYt}ve#S6{b<S2CUk#m2bWQa_V^O`6`8QKBWJL#Kr}a^E$%dzY0cji=SEXtWZC_@G^+t)zWhvL#1rP1L_2dN*Je<PozlX4Jyf@vOsZK%or3L$y#85cP66@pxeeotvl?`7ghg;wc=%g^6lW3c(lI@x*nJ6(wXa=XFUj9D#0adAusg%P!n(lwP?1EJNQ_roJ)&4WvZOlEGgf*EooJ$o-mzKUeN0p)DEK;&oD_%cclFpkcYuDr*)c9eziOj&ITPf~Xh0eby=L;C}FWI=2cJqJu#o*=8-fmCao?A@-l4zQ+vN=ujvbBs!rKq7xK3FJcHGrUXuL7P%2T2o9!5!*xSlT{eu0D;``7U$(dci~##|PU9CXo*Ul7X*}w*g2U>OiyDOIq|V7+EKSW3ldz&9k^?Z76m=9uQ)7Xkh3X!Dt)N57;Rh#L6448_^_0LDwvaf9iYf;Xu2Vk}5dBC8+L*h}(np#c*5@I2Eo@OlvA}C_*Dx|WXm6lZ!}R!~SW3hf8;0oIO(MSVtR3;OAr!gPkjn8^<c+cKIa1F%hQL4z8K$+DA8?L>6A(eH?1?ms9tAfMu22p%3Onwt;)1yi-qmhJKco4rDMG80;=s4)ClC-GoGK+g@hy5Y0_|P&KR9^yp+hwZKUL5Q5p#Bk3|04#F=?+Gs+Cz4oAT;GH{&moFViV3&gDTjb7o{-W>)w;PXoHy>^EZ3x!C~S?S?YL7@b>J+ZZJbZ3X9vAdk2aKTI8LMGA=^B8_~4>BVkfAwX#A0_e&xJp@=V1XPxj5(raqCJJi(^YimRYR@F7",
 "1|体  育  馆": "c-nPc334qduH8`j2Q%baI(q-x_-Bx~*RJY{vW*Uzj6xC;<onNm{!{;Nl|9;e%K!CJ$C>|qg!S5{u-V=!Y`$;pL)g3b4s4Fuh}H3q5m+nxCC0za*m>L1yKT4m28N{G?W3K1Zk3_7jCxiNY_6eq=O22Zxizuk_U;$m2&~t2h`sfl`EEgPfsN8mUB>p@qZ6z3oOpM=N9`T;Mau(gwXt8L?cJhnv(3JV^@*Mt8?_ugHyTPd){BOCjJM=t4ZUZR#~iI3V|AaSYUh4WR8d!V6_}KF<#VMPt8b0+>RYC&UG05m)-jg4wlG+U?beR5v!c5wZZyA(|AGbfez)6#)*Bn8zRmrp#qC>bV^TE)do_1=owJvRs<-Yo?=p(}R#uNT?}}G7m1hO#?d<N??BcO$P8ofSzzRC7+2tTdQ!o}=Tu>_})!4?Ew%^>nPhT3AZ|v=F7w1)U+f6<ts_5m^9Z-x)AElIdtX8yN*qkxSr;fU-u!EulBd3XxYpous)9Q42V1_KOt=5mRH>&MeA%<#?HFdCR-Mq2ZGy|PE&v27D1I94ldwcCA-=6cL4eBil6a?<^(!gY6sT-^3U3|5@B_HctC4}}Z?ZwKOEUm4D2?z|`(5rK;VC6SgOB)CIfq|(7^%4yRgl-V)XMSGoVgdX?`vNPHN93_LYu#Q{jiqJlVw_rggWq2a+3bSO=^o;@bqES$J=W-pg<Jz`HHH`?AY_l|>e>4Ybqgyxx&`4?)eg*W$gP95uQ$cvF|8rCT0y5{@+mY0m6(O21p^2xd`BzxTc=hNxO>;+uLdzp4D2w1N!roy);Zo-O=ncd1!9mW!G&xC7^{{y*=VVk6|#9JYrP(`+73o9dfAF5xwesV4cHOq*H$k3u5u(gu~JGb%rnO>Dz9*fM$;fzjDeM+xjj}PhGUlb2P<=ol^8_q53zRHycc8(tXFsf+;bY-DWH$pnqZ^Y4p16|;Ag0M11}mor(F=W3!IpQlSQ`r8pQIA>3G>`VV?<U5PojuTss9wliU)>xlXAv+#cwnP|K&VAcJ?>_X{a&?1fAZsfPvWx;LgP#OM~g34|CihGMGU-Ya{9+*9Li2>f^(3uOj)%Im?{=p)vp!5J;z8r1-kVK+FW+$Y;k1@Ol7P}BxCD6Wi^>|+(93A`#`SE^8h{hXCxsZk_f3b4!^Hw;%kNj5Qfwc{7qA?w3>k-Yk!U=6Jzx$zBj45OduSp08{EsD@2V9h{U1_-l7wNhE^c#;}H7`P%e;atT$#Z?o^VT)-DmcHXj=;!XidC!|gifaO#*-WtEo3D=^V+&38PJ;`pC52PzuD#A&#+(>q?M>ST7TP=A^MOvJVAw0_ftWn0uwX6v$yG}(?<0{da6%{rnEZ!zT2r$@iV51~4HNIYr8Pgd`&GxZmxe(sj8u%~o_adCIG`TO0rL0C)eTYQ67gJ*hI3TJQmyolj7$)VWnUp#U%%eDZfZ)->VA`R(?Ga$1|65?bja8r*|Ap*(O}X<jxQ0mFxb=J4ucwRqflXAh7IPszXrjL*PKA(48mf%%0fVD@MC-T=a<2IH1P)KorVfCc^SO29ENTyE)pVOj+9ly(i|pLi83)uw0Z@uv0@p^3^WGK97_iVUSKItH_hxCU@|WjUR^D!2{V5WX;xvWGWLLR6fd_LnqY%N+WFg?u8oesRb#++PoBgGm0Wih#BisD^bsKc3J&SL0Nb?8z<edEPMX*Og3)8M02Z_89fLM_fFtC?_!wRjn!QBhF`5aMn4STnCb06BH)aB3>6ySF!1|5BOszZ)In3Z$p&_7XXygBA|58Hacw`OInlLEY8sG^r1}4I8GeDSJ0j940+9!=pE$Z6uCgvMV0|jrFXnS8XtI;k&i;QMqfTQ&3)eL6r3C3XdkIfSx1^r0<jkUOj?W%TS8$6ngubSKo7J-p#tOx6(gf0`a%1$u`xvqUM3TvTBxQ98e^zKJtL{~w4!ENhXYKa)_<-poms&-PM8^ez3bX%0IB?fa%=Hmt%BnDm;roFkbA(_kPcJ3#7P22D@N8q`=-8BxaG0UA_Dv3r?X~O0V)`mPC+VDZr@8E21l(Y{nXXV~l7V8jphY!!a>Km+w7DBMa<_-&Dg)W0e#X1&79*X8c5UY9USQt`)QTBhV5%7X}5?p$6?6u_(*hl(NysZ=1VB^KaNzn<cm-#X0)z%dx$p|UmPg<`~JgG)uzsyiZwXNh2?kWt@ZVV8+mUyz9kZus~oO-{W+7T)!3^vpgCT+jVzI}{wDu)#hQWa!9r@50KPfI_n$RPAz)N_@6Yu8}w&`?$>4W?0O*RC=2utQHrMPQL-m0M2gvUctw9aQ`=yXAG0IvolD4y>mhDtCmbiydGI6@axE3Jr^>hjjZ$W^`@@2+bH)EyiYs3?JB;2U`}}(xGZb_)}``5XNVR0NDV8BfuF7#MVf@9ph2yZHU*g$l^&XqLG>^__abAr(8!L-E%DI72>vIjk)P{VO6;2ttWQ5eQ^H}MRF=Um~ZW2#@3IT+uY^^NNFc<LBvOyc6$)KikCYmZ)7^Pu`%+Fs{x-RmYas&dkee0)>JcH+pha$^OJN7WQps9{Jxe`B|pa7cMo6XY!aweL~jbl$lxk7`+XG!<a5Xa$n!n|EIp@e<eKdA#0J>f@{=^*<Mq2wXdk%<abebIl-1FqF^e^1ldJ0+<PMh}z<l|YW3oU7uB@8++k!Dg1ZuW-3~ImKie;A2@TUhb7$}^JwO%Kr#ez2VSB*BgqJ&-Zu8m;_X8m~OT6&DYM(GV~-rC5(PlLF@GI4n@tHX9^sg&Ah?_XtA{lVs$_M|{s<cw;o%xbv}G?xBLZm42m6<PFF4%xhdZphbxEkFrdpwKa+A+0p=jiH+se2^<8teEoI%zuO_>O0|vpeG@pL?gU+E>}(zYyf*;z2}46AsD=3;`{AV&-$)hZ|8E6LXd{VjE3kyC$N@<y*b#}l*>_8D1M^ig*CZ6h`D#LPS!lt6!tZIIbR;YO7lg&GAM_XE-hSHU8dk&c|{IiFk6ZyTZiA~J9HLUS}y99=4K1O<M;$Av{vk)zB;SD*s;hf`elhwU&^J7;YyR>(0}M)LkR_p@{X*mt{qoc80p(R*Fgzhd+ngzcT)w$WRLfnS65B30mUP|bFpSlv16QT$55x|UasA%PaFL`cH^c~kt(>p^4ZRGDpq;eeosaFr+*ea)@7h#C0>hd({UlU@Kx9_gkCM^#ywtQ+7}j^WI1*;FNN(i=aFp(?YT}#<ZAsjZRTSp!VB8ok4mTM=F(_cgh3Dt0Mqb<->l31DGW;>42O)3G(`=<j-~9;Kyk#v6j|W}r}PS&W!LGEg26r0^rp+@w`aKD_Hoi;pK{yx8D-cGOJS+@aVg$yK%1W(iPfQ;@8iua1SdiLpvnj=WEG6CyB+D_qyI21u;S*uZzzP3k*Y3XkTpcy0$dgr|Ip^=`K3kCx;J7dSe4m}W5v-wn^ag#v$hEQ<u<WKWC=Pmw%6l^P{!3m!$z1xEwRi7BYuAFU4I9qXBX&Z@iQeK3ANO(zZbj34ETJ;$Tp24mv?JNyG$JbpJb;pM5PV~w5?ene@_@RBR%Hd;V6!bcU0FE#LbC3<_)F2>643KD9nXVC@WV5#CZAx-wcebYqyMB-WPUcwvfYSx`r^U4tzGcZ(>-^d5;4v)bD}4v7$ak`$)M6c~i5$N1J->EV9i*B2tQ>r7<xwOjkcf%#^L9ut&?7X-q$MrJ=NDk3p$i5jRq+X{=vvB5TIq81%{U?iRa@7<U;OYR8!AxvsCo9W`Kj$hF3Wop3e4JUH4sa%0ugLsaH+@4592jJ{xDkmKnzqSiDvW;(I(&Wz{65ZEJhK>Nf!urseG>YXzkWe_J)$M4<qgT<!fJTRM9`h&5pG<NODy)j`L(DUYietE?|rb>Vc2&D*^D+JUpjNWzGiIAx|L$Rx_pWW`9G2I`HJg?dL8J90-{HHBn&Ui&W{yNz1s{iuD{R?(qCSNOvA&bV$Ok+B9D}%s5<n)&NTb>GggS3%-Z9W!-^8(!Y<O-hA?lyclC55~;$1z|fny8k=+A1T|x*XxJ*`dhIr8d@(L%*Ofq9M?$w#^wfRK*dYk42>hVj6cqAtcMD`Y^_@ShM|CC70DaOUa^4W3rfp@q~j%RZ_qX8{3JBhjtsxC;V6(!BXb84~N1B#*V8EJx9UyZI4UPG8V>}iWsikbhcJXT7SfHE-D>=#;`7j!;E&)6H4b}N$EupE8iA+<!&zuq}nq0+B(z8gceao>m@2$ZYmAl7Jk4!13<MAMxcRVkP*o6RB(e9pw0@&Q-Nxtk}ct+O?*TlWct+=?)~Oin_N{b-P+V6G0<yV4?@jJq7ZJs9KM|4w?xPQ%Ah5CNQnxhAsy`YhEsg4<hGAnL7O*&cPk8wvE|F0)~v=ZM=m_t&*|AM!Rc1}-_Ca~)|Y{1$4d6;0nXTnj|j(0@YHZXyjT=2(q2h>>B$WS4`qTU2o|;5UT%1`E7E0f=8g<vq((E#4M6vKnXTNYDfqB2H_5v$gK<)W;PrLPvSwiEKkOqmFN%5haBE;VgU^c%LAzOMNV{@9>R5`sM>9uwr|ynJLDk}DRF{Jy#)ux-0B!x)17MdG&Agmn8>V*5mFQ39VGNhqp?!jlKEk_?oS<2Pu{#uNPw6%z?tf1QS>#2}xzULt7cEMI;jtj74UU{I7`c<+@nUIj9P{}FYP3QIE1vkj(V+uFiGoD}jU#kIPwdZ!d{c?O+bWk!q9%H7JflS%Q|Mi>;Feq4n;xVQBPbW`XyL>}@go(^UEFE-sy`5Fv6%X8S5v4f;zk~tAMa7ZKbZ%Vr1Ek_jBql@O9inQfx)$B>b&#baACv{J^JHBWmx9fTyI^!gOHlO8&m4<9o(LVOU8PH>GYFDVcQ=x_-Lfh%<qrz&82PdlgFmKs>8P=G{TcTPuCb+VQ{1u@h7eS=XT~VTE4iZr|J4_BcQcD{6+B7tk(v8S;eBtyk6|iQ*=2&#gD(vk+^|%S;Nu`8Xz|tq1i8cLx1)fF`IMSna-G+t|G7fWrv{r>j^IJ&g%T|Mb~jj8}d8bE{pxkUiv(=A=A&_;&z-?`c?6P(LVk*F+DPl;}yFYp;s^4&=>Qk$o7uu(^J@;mE`f0p}#yMC&tGr@Z0@bb!$4Rr(>zPY?f=`A*aN`#IM?k<x-3@mJv9VjhP40O8EY@kf9~CkH8X}+3eUxwH60_EHRe1gCl%%J}&`{?PGkSrxaPR&%#aemITAdY$uL^N@q52*S|sTT<m0FKsf3dd4{r`kAXYF;)8gw??70DF5CVHyAe*R-ohfa*m~tt>DsI1+p*>C5yn^5VdG-b$H@}YBXc9VI_V=7{|ChOSQ`KsxtCYU-R6&S*AndhGVOpEYt#g(o8|lqQ`9H9mOU=uv}9BtQ<95uuUyGI5Gbn^Cd=o^^uk}~=8x9umOFMx)&&R?Y}qq<Z1nmZ(6PI8#I8_Be&Uq)NL#{3ejMY4)!@TFKEq^B$e7`T7C3x(oJTTtvP|xn$Cnf%@A-IgP2pU1;M_-+zgk&F_j%_r&K=>dMK;p@*R1t@;%z(TWV|n*;~YBHn5K~#0qj&~SVq+E!((ynor$LT#PhY9%R1h)jokhF^jy(%8RW>*Z_n2eA3c}OUWka5<%N$d4=L!#;MQdIoWXx%$qYdM!OnY{&m)I|m1^nQQ-0Z|j!UV1Jbe&Y1X8fYNJ|du$9xC98aos$Jr_4HX!$A(D1{2J1)D9Z$b%6h!(EEx+2N1pMmB}EfS-#9m@M8EwU*e#^cB$v3mapQTHDKKtSBuVOntk#ur;e!_~KD*W9eV*vqmchLv82#z_&!pE<Sr6j&1S`j3hfhBY>|%Cvmf)-t8z)?8h<d_cmq4GU^$&Ar{9hU<~YbvD1uQ3sk0+UEp_ja~+CJ9=T}CipbZA<BD3!rF~21a4-CYuq%HpnoF`GR<loX^GsJR6`n(~yMO)Oz@(=mw<RS)1#^_U9?Obw1l>;oGU#p>c$ncnVLQU}_|Yj4Ztrlc4<nRDbiJOe*t1GaK{?j20p>N9!%tsV984&mpi%wWib@e#=f>RC8w!BRJ+XOd^jfHi5uv_&MmuF=AatDDQG^zLnc`4AvF-!4a(J9#uRkR~U=(1&?jqtzt1+LnyaUS#UB&0-Rc~E^t&~e2|8P0sn1HF#{Vrr=i%pbHTz&h8IT))ufcK7_{(_9N=2?sDZICOhC+7XguhHw+DD`k&u9IGuaE8{jIDLy^%x^ERHq@T+!N_bt(1x;;ctAX$@R7;rh#GjjIn395vD;0JIk7!2&214}GE|rQTRWZlOnFu!tRC7<mb4>@VBnsWmK|r11}~AskOZTY%P3sNK9@B1dDF|o_>hW=gFIYN+!YENDVLfWW&1xT7Pg!j3gg>Ol&50Uvt`?nlczJ28i9OlL~Nm4$pQni_{`Zy#<w0}gj&}Q4+o|_&bl$=_;*uX(#QV`%tJ~)xitTY&SJkui4#da3_Mpvx97F#>Cw;V_}+c~-IW(P3jcv-yMFKM%N_JD7r?)PHE(<TdjEqmq!9wGrUC=FGQ{)?RDdg7^KXLJZGPg21i{n_b^`>+!*Y(N#M#mx20>!p?-iFH-QOCqJ$Nsck?R&tCsjjdq%ofoSA%kI5i!r7PbBQ$uynfr_zbA*Hy&AC?*;8|hW7b-l6!aGIxF5QSD%=&>1ZkbqxfAfEeyRAW9E{4x6RS39|dc7Sfem6;`N?B@sZ1nAeFd{!WCPK8kfWbh7*h+PjmS$U>pVe`8owTdf0#j%SrPb<D9jZ8D-KDoftzzVaNBZ+%Ac4KSfRNg|-3bzMdPck=K6+W@wbVm3=#u2PyK5`8W7Ilg%E<KcG*%NwU-y6=B#)90|xB6c6RZ2~em_A3FP~pD074eLfR}Dwnkj6Z4IVz%gNsmAEJ)upZw8<k6eJKIT|%BM4TX@6g4O!0yeu@?j6Ck7aYrXAcS8aD3WS0C}~d?l5mwyj(Iq0vmLX=pv-=u!%R`H@Tg2Hp9G$y}nM@OrHh70O$Oal(CI2lfas;PUvvx&e<*ZR70Fm^n>$QzU-6zDfigZJACU^;2Tj*hWfKTUOwN#spa93U*K80#TlScqmig2f=Va$PXq@;J_=G{mh<(J@qkjp2-Dm`JoUH+<?E_M>B+Ll&HV>kx+y7q>x2gx1HCTvnum3Tj(c_FTnSKaoU_Uf3$&bYj)Qya$$9c7+0GP42>tB#kwb{3erKiTEeuHWs|<<`Mj7Rm$2(hbjVLDocIAw7ym1&v({j3FL@m#miK7mBW|UEnWWJ08w7eFo;i77`=X$r)5#_A7Kh^RMfEXP$yM*<%cCO3x<DjW=^v?$p)0e~bqpjP|x7SCjD$ccj97Hu7h(^=y=cK>eu2>%Dp2-R$uSvCa92OJX@VJtD5hutck@C97J!CD3c4l04%4nN-l;>7`c?)~TH`#f1A3-j>L~}X+#tFX`GVJLiL0c4SN|8KXJ9DoKh$0y(!%_41>Ycpy_`SqF{>y)Yn%&m+RXq1V`4{T(47T?sO=w<eta%pdM+f91ICytOLKOr5NxSDR^N1kS^)<4Km)YVT*R4z@aa0x_MV@5aBLnyh*<59FqG2C%py}qDXAzR}&ABbv-7|BIRyj7z;#@?DYCmP>NPB{36B2xTS`<}h$l_H0Rg65h;#*Mdy1i<~wvE1Noqf&DzoMgklq1l%rU=Q>6I&6q0z;1EZ(sS&!`tQBD)&0mjX=nP=_79>wVqs~FA?PZpKI8BqQry8F$3NAf>)kC|IuZD1R=zu3%(sLFg_eXkV}5W9iW~oZ0Jnh&mR*G>aoYwo;Za1F$-Pn)%)~0M&Jx<eEu>F1>RM6WyHv%zy@c8Q4g8tqQUiDcJ)O|1~Ypp``fB@<fPZX;P-sb8G7XxNFSQT(fkPZxiduC<X8?=zLyZdB?or;6qch4;d_Qr{#p7r5~I(2^boZT`@<N7`R0YbdwX4Nki}r(QBq9JdwcX-q<s4O53t1X;oSRVD6M?SlX<s#^-FfHc4beV#U*+Jf9*53A8_Q^bfYUTGB9F&H$eAf#JG!m7ubV0@|RL#-?P*sZxjf{-k?Y9u$-Cb8#hx%-t+m<?dFvzz%2J(EBFLkbpkBb4IS~>u#smEM&8{b$}n~;ytwX5bmxtVbRrXc^$icNkeb2+Cc>F{xAJZd8J6v_bWuf3^xk@zarxs%7uHjx<Xt<VJ)4_nM1+o0W0mr|4vF3~D&u?#(AO(`1mZ3ennPp6eUH0iIbzoc=3g7()37EPebG1;((+pF2bEVPnd$K2ZTG#2lk<qR;GjZD-~P|{#pP0WuDq}T-n-d)Yn;5FCyl0;!T7kDAE6z7w_^G{NjW8r(Ki>?$1S06W1JBN2t%BS-lcV;)I#I-Sveoo@uny$`@`1!3`dJA`=3qadu3tK5!FOX@kLsy(G)Ll9u_HIX2E-J575@lnLDxbC|?5hT+fCg6*(Jmc=X%c33iZYtG3J18G~z=9XD*&;$T5<sU7Ya+VLfW_HwA0M;q=!A8{FAq<`(_ey>2zfSGf=PWUVDy=gf{WQa?Xzd6e*{TMoKnUW4{=r0oSAWBN`2+xn}ry^J#vt`^QhlqFDj-UK!=2f;oN>o06jL(;!-j66*+^hEQc#7*Ob$*AftW%~VpLy$3ZO`xRd~qo3zvE#)FhR1S{HPDzz3I0aoK^*8;=2`gd-;;X`Y7rJVc_H9y!Q9U8`X8*|2n-!#9L18a@IZ2oJR?*2bP`Z*Us9yb>waLNrwTXMfJA3FyfP(anB`xHdDL_VISVtnm{s+E2lqJ4dPu59e(&&lq)?THA9aA;}|KuIH^Tfe(8#zYpEA}y{oA0<l<d-kA4H?zcgr`+t%!~*m~DIDMTA!hs{;K_<H)R*8Q#s(Eq?7da!Z9536Pv!3Zh*erS97LtRd_pfGbtb>uHm^Wo<Unw*{Z{m=>1W!v&eJjHzFP2!KY*DR0ax)eUeGA#voJ)c2D-^hXGgw(neQ}a@MvJp|4tc!JamB}`;)vkf5ofH%)nB?&_3#E2R3cGfsh$s*EBJyS)sii!n&ZU^zmtw2=?!K+AL9rcdk3ZW6u78Yptnt)afOuA3rid^Psu#?MpLHpeD>>!VOllUUh=^iO%cW2=kq@Q!G%Hxy*w#LF$iW1A=+yAtYy5tAgA6F2tb7tPCg%?HH*k~^@1e}P9$)`3&itkt&^P4y`!xLe4jA%j+7G&P)}sEY1eR29eJ$R@Z<pd44oW|KQuBw!C&ZN6j~b-1cr;)6?gJ!DJN(gDceJb}h2Iav0Dj!t;c=1RP`}w8_f{i_GPMMif}t4H6#n>jsqn$k_j~hEzRVEegY)EBS&#A+q!qUkF~z4iW;!2fE+$WyTbudX6rbV<%XVtew91zolpl2y5)|qp5)|qp5){|U`W{b?^>*!CC;Rco0fir~C9f*h%%|1rgSHSkHTarb-el`>4mk3@v)L=TUr5YRhc(k<#*l)=6I3M^aMrY{h&S?tIfOhmlL8;<X{k`-<Z^Lj<!rW?O>EI0#?Ae~7@lzNoHgkN2w!k2dMh;!BkM6D3fnxM5U{heQ3i5V={=UhV<z1zu94plOVWGWr8LbLc#L0`@O~dU?J**%GsPNQ3hU#O;w(y2NN^~;%;S@?lwh1cMnrWy*;$`^bROkv?;;$lz?Nj=T426bfNLm^ojmF(do0sOEoM7gwxv?9_^J<5G>A>{(*$%Z+sVz3$`CQ-@#467bRUhA9(zdX*2h^7qXyM?m#{{WA|eVk2{FZ|P_{3Gf!Ca``$EFmiXsZB(~^Sx_0zh`Li`YM?MR&x6n#mZ^-1&5vE7l^wg2IV@Q@-R3LHkn6raLc^U((0UQoX5IN_U5i-H7DzP1L!H_H_dLmnt!Yg;(hy@T5w@<939Z2?CUF~z4g+o>^!K2yGQ9W1&>h&3N(hcj1wLmIl8AG>PO?3^d(>mm>E`fBz>5g$Qy>ZP(`l!$Z8JjZl*Fuz;=5<f(|X86>8{OJMVhrHn@`Odr)QfDLut*3X7XNC1)+@uwi!i)w5ji{$J)51B2v*c{fOL0s%HtUWObbV5lsmC8vFpjp$TJEq+oUcB>qA_BMPoW>OWSyFqVrm2>3EugmHABhK%D1FuerUdFT~{nskw?T7B`z%qof6;<TKOe)oe)!eiuQ>0pyXCh9XU9b?P|>WNKZ<G5r=I{t*N|b{VAO#9NNfUSL~P`<x5K$$Cyfz!90GPuQ?J<X>8d%ALnZXA%BdBl1)L|!a4-+Rca0KnNm9_Dll@W6y(Fflf1yn<GrWqPjx~2nbI53aC9}rO>$Ap)1^Y_G@k8u9t&ogmBPTo=J2sQmMJ4c)MV<3?}Vxd7T6+>Pj;Jw53F|mrO;rpPs;?xg@vIgBkP$?>}NS~p6$f@oOp{?{v(lyKaY(YTK$hSDpVx-M`J@>{rCnmTEUqXt3ZoCzKMz!(+*$~W7nO8qN&44_m@9a{X*4m&py*`e|$Zde;<ET14S<<Ig&e2)}%J594Mg<rQ**cGN?hS`{J^mL?5CvXqFID5ZqV<@mW_?seIpDCtlcFHHa-@zCTw)9E+fud9Y9`mS^>+3^W!%e9@KTCCc5}@ucd5U@&3|HA5WuoD}w+kMqS|!qHn__JpW*zD5m(LIsnLR<fOJnZ<5Z8<V2QrGWMYVWy~PgEPrt<FSi^H}CkF8GoOZDSlwg6kSeydT7f=d~lQIjUP9KFW>FT1E+I~__~I})Z?>*o}-hL76|(1`=d}t18dNq0YJapKet*qN4V%c&dSLiRhG_tw}tDBCHcvs{`J?w^r4WD{GjM~WUf)BP<&`@NWe&<K!iM&A6y)4t`sttlg0xn0HKbza)O{9i6zD~NtQhyG(_Wt;lOA~3li#&Mv8x1B+tWVSSca2Kqb5nGdNa|*Qiqx2}%>zk`yH$;Hniz6s7z)OCZZ@m}!$00?a56O(D$&%f$aPIs_>sA%yvno#6hkW61L=#;`xqv{16p&l2y0i`>m2gqCThF)7FpTLA*|aHybzVE{=x<1fa_$%(&@ob9L%l)s<^6<ndFt3TEN6Uvm<2@E5oh=>A*3o(VKpxUc19}kKr{;2-;K)K70$9AAK8X)jUMT33OmS5Vg;E(DH;h5Qq{#B_f{C;?z+joie6rc77BEd;UMDZQIYw5fnv|kGzf6*}|AqdcNc`xu69Z(WNW|1P=A5cm{D8QJI)d7P8Hi={cP$t<Q{Dm#&<auE7DTyi|QnXnF1hY^gh_#~b<=R-wcFWjKjW0)xBj=B2aBMh6T1XI9?7*7?uc4OMK@CVfzQ!aRY*Kxtd@4mmc^p(eeeM*oie_dY6R<$=9a;1QAA%`usd9~xCIJyilS~|g1kE<3k)Vm^G?+G@=}J6mB5jXM9<laE>QV-49x>__BVJV-C6@C=5ua~LGp5+hprVVWm>TO+9Hbc(C7{anr#pyqxyVKtl7}3~aR;iU2I%C|np9JYi1NsNl&4nV?UDBAev-PoC8eiOgFj6`qe%H03F=`X@6~WKDavMQmCyjxtvjg7O&)~K2>se9a!ep`PNp%<JJXtKrzyf&pm=}`FhjN@u}7vUnlnQwsOq3zJ@oinn!;(vz9ST#)!)9x7k7Dg_s1QcKg{@YS6GwUlyck;Igk6tmWrz$t177+r8s3lp;vX@ed4R#(Wq9i;6ILxD4Tv%mTt?#J+-XAuFbFw7uNK>pHfTw6&=>87WUjrqAx6<cyDU<-_KnYlrj<nk{J{e6b2SY6a*A5S_Ax8-{i8ln9x&vx{2abe44X0A@wE}lD`EvA^#YzpOT2m!+P_fNSDWQizvK92^Jy}d5t1-T?%zJmsyy~yv{PqrO+F!5y!-pg5(OSQ_xYas<*@;xo7u#6nhl3?Y46#g=v|v6=!w-FrAI1Xe20PAY7Kqq-3XL3<@<+q7I8;QWW=M3iNHLM{eg<nL|@NA&HEbLQg51MB(?Nk|d{GW(f-Ii*~AIl|p(y{$!$YJS|3<m12_lYNv4OB$vWeO$vPHr!{}VIo6snrplWXQ{`L=sj`!T<WWh*N@hmiWy-V|&(CZc5yknbm*Pyepgaeh(Vp|p{E>6SFJ8_*k_*HaDy2}!v#nM7f<_ATr$vKO(1lv!Jg&sk2%}lEP~(-LCWO+2@i65);P+@I<d=`&8)v?1hc@H!p2*wO(HI+vn+Zz<DI%g+0!yklk58J<kSE=(RuA$R*NZF*rA|;2dSpUBO$jZfs1$>uA;8rtAxkBQT87)QXhrZxc1fopvExamc;Um;d}(s97L6HHG%t|(UM9b~Ha0E8op~6Ip;2PEb-@T-T8#^{wJ@7LLBlf}1Eb{2GkQm5j{79v6QvSHzQ^{nA2JbCGh3h$L_Ja8y8T;3awLcZh4}$uito&~NB`7Y=D%LkM<eeemc}^};w-cnDI$80rEnfR@B2}{M7!|AS@Dd~SmWHk$st5ckpsjtwqj5pH0zY@&XAxHQ;j_R_-Gtc=5kYuDI%g!7k7Q8xHf?#g;H9*6zT$EiskWc)s&quA&HppqoTyu%QdYzLTa&gOE9hO@%VGq#Me7R@-c<A7u1l%pLaD<>g}NT6xZiyCnO(b;b@koq}r9cmXXWSn|8Gj@!;T7l-V=Z5m%Kd=_6{O=@syL<%r^!)cEbVseSR1p$^W{Zez)oMz3s5D>ZK(pDd5Bb&t)pfRXpgIo!exB6<=nrnZm+*`@Pc^$#r@(6IjJA9zWf=SF;QlAoLzluNQsm7+mmio5GAMD=l9)}YoPCu4Ny&L@@M@<|$Irr2s4Kaxale-CO&CZWgUWSQJ|cqG^k%4@Gwti6F1>7$>6&MP6N_$2DoPKod6UGFWi`c;Z4?lWnoOX`o#O=TydJmM^A+%jiSJUy}&^|bd_oRK#uk1oek?_ti3m_iM(bcQ9SQteVq)ucGidbj4R2oa^HsCS&l6(vM@z$aH$yJLntS>|Y8w9_0y&N@kP?glrC8hMVoW>Y*d=^sFkJhw`XOC6?&Xv{dy%=ZX#pFS>y-hvN<;ueZ|T4TbQ?^OlKwjlX@dY@N<d4g_9DlSMbBc}Ki=EA!*=sxFrSIJFr35rM5`FWHfJ8Qx6Sg<#I?`>f%EN+swcfi0arMt$g2PI2~-v?f>Czhp#Qu9(LD3z(yxKwBA@ewtrde)%4b}6J<y%cprA)?*_=l0ZEbaQuIlcM%nC;Px2G2d%i{bv8)J1d;0m7}B)lvR1SR_dkDG9p3YDI%t*-&lins_I%vNlVhV(C!GHq?m#o8C0Q`q$9$!0=!bEs)j=S-ias=c%=qb4NTRMR1yC8oRaX$a>XHq<?(5iNgNibPrk0gcCcKxg>BqP@hNhNwtP;#L21Qtjm7FXUJqJvUKu^9SE<M6X@pO%R#DVIuMknxr{hx8r}I+Orz@x>YG)qHllMd;D80!%@yj7~E`|1=q`cxJ8AA?QMz)-3&8DRrQjljs9pOZj#}xU(ytE(XOV$Zr<RHlj@-*}9L?TXkXTGK@iZaa<r2?N`HD#-$t?fGMH|jY_T3L9s^k!HIwj1`f1ZW$a92bp-d4m2f=wj!QTZLFN%Wk{Wu<aHUG`ckRxH^0Wr53B@?OOgN<*uYK-AW~9({p%tt+ckoGA>>Z)^V~yM%W?z7V<%Tz6WY*JU)<i&@z6EAoDs>?eS%aw<twK6!S=x$m5efmv-di?f7Z8OxEDq-^YlY+=Wix_vUrg@Ro9GK>o2yhW?qua+Nn!gU`Vd=jE7JtC%T%o;4|^W>EZuG*6tplGiVTO@)qX`>`=5;5Gm2k@$@idL;fl;9ck2J53yYU-knrRW3z;5uYxi=rG*BC_edSTU5L1qid0FMcL(t4rn2w=n)p;Jd_S@J=z~B1#V6Xsoj&JM_KQ>2H=pdz8#^|u9re;mrJRQNinr<-cbp+N5Cha)VR=X&HU*ZW2^e5*y52C-gyV-X=*m7XUxHg5;GPQ=k?~n8hbktM=6l%>r#AbUW%!c6l^el0_T-wWr{Hnhdsa#uo?W}gN>RuxXX9XoqB`vQ}w>bQpV#??)g2seiiC0j8v4zN1|WGHXCPJwL{zUp69D*<O_ZDLgNPoyFhu;RW1P~dHq3GsT5fWdWY|-Ot*1FeLOqucg1In8nFe^YEI3hDqF?c-7>ZlJ<{&Qsgikovato4_rYigxIi`-PZ#qX`H>|cocXelgfm~-!tXK8^4|IwYI1a`Mtyd+gL4MMFIvS+30b$kMMM;9;M}TA)xe(}dB7ikalvCkUwye0ezf}4H;sg%VwxY0uIGK5%cZATI%|0y=VCj^yQcaHN~OTo7sr|s|Dk`{TbN%qew0T}CC7Hp5hHPwg<b)#IoV-B;=QE=W2%4TS+_)y)E5pLCgclxbI?cs!-M#Z6vk7%b*f#8sd}mX_+8B(xXy?vjEN9ae1~)EndTe`5yiP{Nx`-eVv6rjuS^HuFeAOktnA8lR3Bdl-DuhF{81kI$1}zL#?5XFfZ|=*$-FfyB&hWmF@?2)R&VvsseP&bs9fn=m&Z~xf|cz=kBftJgDE1Sh+`zIb12W0FMfgaGGYp&Cqxwb=5pJup$E00qxsQ>tvIbx&@@3oNArV@Th@&5#i*rZ545ZDC833bcm2)W{VGL7ZHXCk?OqGHIy&3IGT(fUrFb4VE1V;TqAO>sT?$Xto7Y(8dnwLXNs2Sc88!DnmL13?e;UTAajC-;5m5||o=Y)BL_MkuqrOBGi9tKSb=wkpux7MneDctq;g}5rIOHIW5}(4l-I6_eQtyd+IU^iz$=%N2G^6jDmBAEB@^KfXPEyd{o1sBj343x@I1iq`<vi_EjU!+3Oz$!Ol*}7!i`t1D^u}7+(`7Q%FSVH>A_}b*B8u_!#ro7E*e9FE2eilAjAcUq`(hKXh4TL3c0`jYAu2^Buq3yWC9ouo3#0c8iYYGR{xNT59-myFcCvNuQH^m??Xcvw;;bqYR-O@4jK-o)S%6OUOTCYuRy&2GhGR}HkMmsvajq)$k10j}O%;#4saH>BtJe%JSa()9(;Cmtc^^4P#0R;={KAtN<h7mrBJL5Fm*&+NoLnCvL6N6P)#O37pl4gwNa|IJi1Iiqpx%)Z<rR_=MKY#mAJ}S12CZ(bcdaqB@u1ZwD6C6L2l=mgC(QXiML`_x^f@nTL*+}p2<I6GNj{~@rI4aF2}&s<SIh8eQG@Ti-#Uj{W?U^J-7>BPF;cG(mzJ>w_{wGoYL>@{Z7EQ+QA|m?QKpS6-Oi;ZQ;+`@6yrRQ;`i3${GF1vl&>22oy1d0SjM)6*MI-}-~R`54`9R",
 "1|卓": "c-nPY36f<e47(7M!t9)7YVLoHNV3iE?o3jZd@OiiyvU~W`}gnqPo47)E5GVL&Gu>SPXXBW+P(h-@9B$}?c27XZgblaHVt1m*v_fGu+L_W^}X5<*6yycaO^f>VLR<OxY{1R<!CKeo?&hKIXhPlvwl*c+;jAO>XqiTwOl#ZI&qzQs$XZUQ>*rDy^XdU+`O;AQR}?{*6m-9vBr+C_uRw5eQtccTDJi288Z$acM6*oBVk{R{x`7mViw@4OI!9%UnDr(6@A(``T4HXSLzZ8-sXGWUe^uqToX7x&H%Wl_8h(4mZu+#9mJU<_ndYe+-KVll}5j-=E~8lA4LD9o)ro@*t@wot1Ro_+@TScH9rS;wD=l<;t@Bd^&7XegN+;<^~B+I!>bOi$(#Qoi2bL7G(w=ZJPyaIX9d>wZr#DwW)HNVHUjPSoInSHD!{&S16bsqK<(sF7>DszLrNsN&l!%|y14`5F08+5|DbKQyu#S2!e)j!I@e8g_n0--wmRBF_w=<K%(pLYEVMEZAKJV0?Pu06Ypbl#7hLnUwKF^b;fD4$$c*Z3IYoR!Ujp!8<2C<-wpt^B%=Sv~wt5^zVuTeuARS#RRX}W2&&tKb3h<+WeeN*k-P=jQ7C0?8*kN*{AbgUC(IA1Y{uFC1cL?hIe&4^MW)<P+XtUWp7yburxMP3lT-_<u?tLik9_YCB?XcSoy4|CnM9(qTArqG<j4~V@AoiQ+Jj-`LLZ3XX!xPg{MBWZm{OOdP$emF@X0JC-S~aX_^AmP$+l-UunYk2IV0vj-Ukr1ZUXHdCOTl&6&B4(!>OjsX?7e1PVF82>EE;GZJJD5Vto_6Xs4@7%zN9*6EK>ceVoummw7kFwt>$a%A-}zSv0UiNB<u2Xan=E8JhZ!KDjaq`Ye|bFxceObz;EZnM#x<iP5A49hz!<Da6^A8opTA|pY$Paig+QYf{-3CL_7nb?wQV>Y$1x`%j=Hf2Rmv@)Vi91f+{h1xMhV>X6Ww!1Cr|cBfg75U&vZ@*;{$<G=hz+6X21Tn9iTzt>|eM_xwiPECa>ML3#*2fVGQQ*D`cacz_F>{nZ`wQzkltC|U+qkvd3$8#TPc4cZS$Q&(2OT=!~iYz7kCS-lrny{OQ>Qn@NZTiBXWkU;@gd(pWG9p63~gqWqF?#S*!g_CrA+{Y@~Fs?8#YgFAqdMaP)#TTrT1*31Q<no^wN`YJntM|a*o~?CRJ{U0wc6ztN>fL(<xzxkp^*L=I8FVg6P*}5#gN4K{HFONc;&`xlpsP}_b0NmwAh5IU5Vr8GW6P?^?scQz3=G9_3p?)`3uV~@GCB;>8H#qADot?vQYv8wn?3t!4{&rDGg@qN9#!d!OdUP)x=q*scaCV0RgGljQDfbmM=^_5rMEZ&nNf+g*9n70+)yI7*iJ)XFY@|fvIwKc9aHP=SoX^=2>yoIrw=vV=m)k@a7?^`kWNgsUeT~4_z;?HH<3<HE8AfK6FEKoxOLUtkbBYO+hrmMOB0}Wq8lyVxbKLc$^<Uodi3TUiarH7WQ>OS(3Fgfy);2bmvA#!(ADc2wPgUIo(A)>V7W=_aFg1F3uXj{8bsca?O(jJ$b!N^Na0;nA_X%TIXR^3ksu7SiLqZKw$9F|Qk4-#a?fwUfGQz)F715ZNo9MgO`|7p^6l{%>4>J&LuP!(s@{Tu^|9u+R!0k4jZOz#6b7Y#EZU!wOn|n(?|5mhoq4)@ycOkyNa$MQb9KT&Bp||Qa!y(X&Z+VIL?zwHR`HauPbeUYaPa{9&JaA~)AUeoEBmP1!_X1Wer`T&%qhaVs1dvl)4qlaQMMDzyYvMv3NU+m)5GN__%UyNZ~Jc`Ug7~p->X+iym1Y2KeC1Zc5KezsL#vwz3x99tEy9v7jkIycg()La@vcaZ(xV(6?%N+B#5R{EHa&JbTn_Nm|URaANs(SxYrMT(rVun|1aomh(9>K8aP0pzmems79}%YWRNt3Z_&Goz4+UGh^PJBMajnDDk?yj#TpqGvzS;^0(6XA(E`*B5SX4aXjEV)y+rvtVu;`FL$D-@z5<HBHHNjU>qGpm6X?KiQFjC8gQOv5VN9hLI0F;vsL=93@*zIoJ_KtQtF<(d9{yVx>ZXFk5i>ib4QYkM8$n^(1iVQ}!&Xorl*9b3F~l9N5Aln`eJCw8#4mb!A76e%kz*?mW84ZvA9Ha-)zP05ZpSZ0O<)P0_Ig;MA;4Ty#URMbsmgG`J4-;PgM|=f41icf%YiaEC6#ueq~R%)IK<N#6-a!Kb{HL=`V)j4B@Hp#iry!nb52kbLRQqe@wdkC7OtTZfbf7<DK(jU79>6;tB|Pr(i|Pbd0$DV?UZ02gDFh3ZD>)1goN7?aS3gSHO{-l(F_SXK@s)sC|k&5>4aYtEDa}=#{y~t2+i@Nn#iw7N68&9dQthCND;a~<}WB)Gg1T-dIbQ&+eh6Dvj%GMU_OVCMND3NY(50TVo6gR8g^wzY+^C69!JF)Q8;=m=R%EmU6-oxuV$dZ)H}MNX$Fg6LxAe7fp<aSOWlQPN{HqkA;KJ)y5n?36n%Ju;UH}9H#PXF(H~M$IOg@2HS{%wF9^FXEgcsUjWQY0<E>;$dTd-jK^8V71RoQ2UE&Vyn}iE0+t4}`yo|B0?f^o=h=?TUNyH_tS~Rxna*F1~iUzV2;u2SZMs4~DwP;>{Al2!In(Gc6os$ys&6tbFJr5kDY05@gLi0zb6F)@c2ae7R$?YXXbNpt|iebS<r|XrZyYsdRI_r>7XH9=R!GAG=2Hodo@p);6V0XkN=pw|m#=XIJrWPEPA7^1FHANbMn?u?wB;5!R#z(ooRJF^dZDh|wo3-3?@w=Jd=^Os*dt&A0N@=~h%OFB&(96(FeUp!X44=bU;2#s48K??%n24kqb2@=WC~ASoC^Uk0E0kOX{1)@5FN$;}N1+vBo_Y38rTtwRq2Kgnn4~)kXr9DdP>V=31$BZorGST6Mat6eD9B23Lje(M174gO%x8+4l3YR)>fpxY+-V97oO%>UhvC@M3HxRs(K#q!E}?tzG}Rw>`IlBAE^!r|<o{=c!N>Wp&YPLgD}&Rm%Y;79L9oMMdV6rzqIo^y4b7Agm$(Wg1gPd((fn`|6K7zz7veo690eO_d;YE%;&=KGC*Vl^t&0%s%`LGvC#XM;f}|m4QAxCK=WkI{h6IA-!&&<9AzThgLwo~T^df>T4EuVqS3S`iiY3B(ks9P@UJqCsf+cBwvhQqRaB`+gDgi1A3RQ(IE1^g0^4jMT`B|}=t==r*m*rb{&@yg>)R$Bw_MI(<`jP$=X;~f^F^ZE{VZ`)*{`~nDF|PSC",
 "1|堰": "c-n1RS(Y3*4!e+go<!|u>DTwa#sDCx%qsiCwup$(!WC5d-+%wD|Ldo>b;>^&S>4zED+KSYqY3QR*AO^bzh?>@qu1@Aom&0Pxt28tN2})wT=%^>t#$wWG@FjCTFtTBdXE>^*weqhcdi5%o)a8(-Vy7pSp#fsZVRwsqYh5I8jEAr<{&m4bB;O33=n$)h;bb@_xJ-{vkzZtwsB^nJf5S=65QQZfES-7y3M3#Y;fHb=xJEQQS1Am8)HYYogL^s)qL79_jM3wZOu<R#_6$G;|{ve&IJOUZFfi8ZY{vi!Ro3qHPPK?3&Wf`^WBY2y075eE4Kh^`N{gZ+s;EBg5f@sj@cdU`|L!UogIGh+3V^y{M|j=33LJ|+`Vm``8GQZyLGg;lbaoPR^P)sqpd_Y4B@Elv}1!O^>l4$IZ>$D-vzwRL&IyjwSDXdiUGYR%wWESzk;&TS?!&HdlcI4X9sikBVTM*>oX%3J^|i$u-R^+)<5skSskTcKZUjBi`n{UaafHBF2X+1jd=3iT7Ui}XLS^2h#8P6_LL>t85R@tT5({4X8XnlI<)Nx0_&d}-}eh|FaFKFiQPTj29@79I;vfFnL1&a1nC`)E<}E!uwe@n&XXuIT%w+~Jc}UWV_v+RDDC9vXm2%IEH(y<C3u#HGxqn4Ff0>-onz?-!!F!Q=pOqd3cZ??VDoFc$Qiy}==ko?7lLUw9T<*iHD`blr`z$ucDaX_Kk2g%#VhV!8+j%c>j!#vlP@?=qR7hE!S*oNzPlT&+B2sG`qS&(V!tqWAI>VUE=#p=g93Yo0jdo&P!t<09eyZ!1Y(!@CYGLhbJ1$4C*=q2vS!*DgHA?pUYIf$M=o>ltopoyS|}N#zYqC0up`&+=j(LFBKPj&K9Gq_7O3-qdoo*KYa@Nfb61gBKN{|fC5|UME%Q>(Z88(3m)fNy&@59k4r$|PA$$=j(B`pg0>`d5bCu^W6m%5tjPg14UPqeBWnkRe1tQ_($EIpQ(E80~m^k#g+&@98OW@jRbW2AV`s97ix}*wr-yu;ynpSV08j2B9lo9}v#IJ-rJ~8`A(qEP|Y32`b$lq3$7*lp4v{^5oer(8H;Ga7&u18Gv$ZfL%0kqn_PR*1qaGjc;vs??i=RrzJ9Dr)&(s(Yvz+k8UAu+giFeAJ(68N293j!-DbbyD((=NZOJMy27ea4FuRA*nk$(3FKLD`UkmUFoubrErI>lfI+xD=~x_t@$EzPe0qAimMtn{r$D0Q~Y*<uKUzDoCwS$8w=h)<Hc8Uu~c4Rwva^B2NXTkF<EyBPQ^Oyl?EnD~CJPzB911JVM3KoK#m-JuPhT$spSDSZ#YaRU~%K)_emI?^G3JsCsO-)<!@Z{6*NRv20I28%*IXFeFVYUtE$H`Ij(H=7hkqG#$#}3TS(Ne%w_2$oGcyIO1G$x9yAa5RUC}J@#4rVo~u|5Axold#LURXc#;*Qxjy2Qt`}wWIR7O;6pdCh+C}X%ti@~m6p{iXod2br$8i4r=rSTUFK$b-6!@Ee$l@?wPw2d39hx9z`l2~{;W}b){n12@O>lN>}G?(4n`nZ=MT_3F6c*F!a_ZnM<jYS2g&X2FhvRkh3?KqY$AR8=QwV6nrG?%By6DjPEioBt~PkGIdOYAg1rqBr}GFpvxCgZ<{;Ze2XRX8;?PXoSR4^`oiDI!Y%wKV#i<EUix**J=baVgD`F+|{tIkylN;cU=o7t^j_R#oWTDQQ)TmyBTPpeSJJG+iQ8KQIT=vWf`sIC9{Wfw-jn-7N7E|&NIxV#KSt`phR}JR>g(-dei>Q}zDDMFT)~MUGF*+AIXl-lnFs6J#-sgOk--?+2!jOFEhgAe87T)o#z4(Dz)@{N-i__mOwXS7Px3Jmns?DyDG%mVbVNsE!C6GyCFhh;^23=j)%TZPRmA_YWK3g}Snc)Dgwta=3Zq^P8gRmfc+GzLL(8*Lw-|<rIgXd2}&|Wp6C~Wm}8B(7@=O;K|f~qB;h_@^ne{JQkkx9%?(XxAaF_f12iP;E(;NOZ(BHh^A^2WZ19VGCUdubwmz1}|Z+aQDe;{*tl;q^>eHw=lr68hK-I~|?}d7$tg@-uBOnE`jo?f=5SXyl?Dt%GaDR#Z6DoJ?W1BklKr;?x7v{m55VRJA?++E|h3u&FbBI=W?4LNiajD7#r~h8LUuaas_IEBm0Y@XlXloEeFSz_Fu<R3;~4sOBv(Wf^VV34*8siihlDX^Vb!k)ZA^eWkONa4ac9_d5?N@g4SIO{E~P?)9vy*d<my_E2wU&IirQyFrNFaWh)_$z0oav|+Wctc7UWyT>T3F%ol+s%R?m6fmvID3o_=7{l-RGF^u;PQ4ygC>t?d(;ZW~Zx}MP2i=UA&u&!4n$%22*m6<4S0jbkMxi<J?G86XtLqsF*?a`ny~=xJraRW^dEkco*rM<26u{DJbusBAaL06$IqYX*HC=A}guE1MItxydeN=7FQ*4qaD8Id0VDA#Be%K{gah8JB-&Wvg!dhK<T2Ksc+nK}yN>Wijsm3}YGTz%QZc<G-!NF)qbrLM;rHQ^2;0UfzSuJDEc5i|=H4S#|Wu2KXmO;Mpt3r~cpqcioBKA-1{{s6#CXE%Ug|CSXhaMgs1#gMM(OR<B73tO4Lc{{EPlUmEJwuh;)9Y>)O5}qTw4<S!TFG4F3JNcJ3nW@;exHI~J+aRor}vy<=f`<aMP|<zbz>oL$GxI%kZ+g(nc8AQGcUS8cxt2%_VU{|bkM)Q4Xs%GL!<h;#r*+V+>4_B^j_angY95ZS(cD<;_3{mv`iQ?Z~0oyQ=)xnagPK?%B*DJ%}u2uQUMIs{Td2|*s`mtap4sAq3V{de~q}?*=nF)@;i9@>a_+4qLXA^hQ{YBFY@fG+k!UY^Rau-+<ubL+Ij(oTG2f^Ew7{r<~Hqo3ev^tEUp1}wt5FVI4%s|FBtIZ>Q{rk_0@hQnkH)e6SKSr%DdO!82S(|HqX<WiD9b%jp!7cMO$y5cHu7^<Y9l?N?niqeYX55XrFKYf_;DMMB=AEw!d`+{N2QRmoGZiW?t|%-LpD~);Vq_2kKz|CeZ(UU0dk+>2U|jZYvgAv86`)#plScJ3fyK@<?7Sf4HCzChrF;v#5z?8C>ndTI~Hs(|DutDrzj;nOt92kIduXdKU-C&Hf|Vc)y&H<WK);0`8QxLiEgC>~SGf)qeA?J$=Gf_E&ahrc?9V7J2=n#Bt-Mb~E~7X(0pg@G>!U{(jx5H)F2KCjJx3Irsk20_zgz4^($AaeAKQH^^Hr{~c;)5rU56_m93G=>-$*UhKNk>wiH1MFKjth@5~&z=WrASPLKU)JU$FNi-A|!a|~u=ra(%s_9TNBn@{hkbH<2N6g#tFC?O)Kmkg1@B#RSGy@0^)cm7YK`~JII;TJZ@^<`-tmeaBKvI2(P2M8YAm2jL5CjP&S*3hc{9DxHA^%b0kWW{U$D`ch!Q^Uy;6id-6dpX7JSHG$OjUC6-=h40b`O$<QwLH?2Iay79SEv{^v;G=xG<_Nb;c#A(e1}XlYkRTsq{iH%QC8jRZ!1GKQ!KWM&a_Mi9h~U$H?$!NNOArkyPVNe@48;cbJ)zw(9H7f>~9+kf};Tx^KE+L>07E6pyG2pfK{UUW<*QA8Ek&#x2SzU_EHF#I^`QgItI&R-b|Y-k1zCVLlpZzyQtPot2-dL{Jq2+gA?4-x%?bS3BgfE)hvM5)qg9mJ!h;$R2vGpLm2D-faF|FM4iLBiMovm-H4^P+>y5TKu`MP8{0P4+uV5A>kZ6jfJDfQQ*>$G{jRJN<A&Te7dE1PFP*-G;+qFS&j$5c}7PhoE%REMvUPYGsgIvUZRSK`iL$=Bobwj5{JDPs8X6j?(Z=~rYfKiIJ^$nsmx1+5(apx>9H4V?FNdWG=SAdpzvxoBmPsgkBE#X;YI!6hh7B}V8tbMBd#2A3F~8bZTXuT5z*c_;+rF%@lAE>+|wws9}G<k>K#5VZvS37;#p(330~@oam)ZQ#<Nf{F@`WHQCOu*<aif}8c*&IPZSpi|5ALLqkk=_cymM~6;8w@ss5z2sc}409&U67B;%%rN;sb@8<V~nV%QYJ_!}cCU`sm1pASh0J0VgD@)7@+LffuH9)$+j?-_QkWbEtF{Qiu)I<Xg@lk0U!P%_exDMAhL=+8~hh{GgJw&4hgDJ7f@smCRbc#j{?n!YK{s}1gFa5@Y7;hAw3?WOUXO+*ssJ0a1Evb_9X2Tj|_ZnB?DBsH(+z4Y8hgx@tLJmn&ol#&kJ8A7re6CctaH^Z<)xMki#aH~#(cru&0(3!okfN2{T5eT2Yn3TrR=INw3X7~6)dF8XNSm<;aRKupKr#Er%?!nE4=+yeoB=wYFUa*7WS8G1vADswA8SM$5OX6Ozrrng7zvY;=_$E}Y8iv0)AHMThrmqkYjHs9luomZYq{$u(Lg-!hXdI#6O^MN@aB>Mjhp0<w7T45@o$(h%bntSb#t{)cJKAScC$1ecn_SOr#!>9k^=V%c-|SwlTzhaS=>;BSi_hhJ8WC|VRgQ@088jh8(qz@c4n$7Syl_<f4%%_f;@ah|_<W_LXR<9q9)uTp>L__#j)>?@^EangY^**<e#e5V=Q;!N`Ob$Ce=*F{Vs-|QDuBt|v6pzp5S&Exj5zh8eUdHcxqBUPhT+bAa@Q*KvMsHxU8DPy-9uu;^qUgDL7M5Rl;HeD&poY4v(&KL);J>a{Mw$Rvpw5lKJ2w?*Z8~eD!sdHMQkq5ued*cS`X9#{~N4#PJ%EelbI)K5SNDCHCY91SaHN9guW1$4reHSh2WzZk}>(Ag!}Iy2I6d}n|7Qs;Y30t;X7Xb`foh=8zVf|&V1CLbc(;N*c6UAwHJd`{J9eKsX9>?L+nh__r*I$+?h*9=PrIF?6c6bobUk`(Xe+~>P08&^eSdjm*_{BQ&HRy3k^Q#Kg>GL=h~;f;kQmXptDK-A$@8zpTyA!30+4~EkS?c1Jo1pThg+!d|)6`XcqCuc_DGN0cHAtiM!1ACJuUC;;21oaYRHCaVkiGai}~#cXnCeW7_M9y(+tF)SpC6P$OPQ3QL$=5+Lub<;aC;RS9uuRAk1&AkkS$jgeN@E_UwcoF`#)_LEu|+9kSQdlGTZ<nA)VJ#|Ketjsh#G0@HE2u|C`byk?R!+iYDN>0PgPcuD9^rDj}7<8Nb#!PslaBh}EgsdE2qc)$!#5JD8Q0^%WeM3agn9#YBmv@%R_9T|l`XmO$O$mXdnZ$F1gID!P2uxu+r6Iide*;$1R+`?K#+cNqrz6hZQUa4wYOxzhMq%j^Q_*Cg$;T$kLVYQ`DhNYTh_{fG;`pta5Kne1B)&yU`F}HE!sGL>qAX~U3|R=gEXZ(Jy|HwQ`8JkqT3IQ8|5ZeYOMGh(kz=#l;q&3rjr35{8Ay^v6t;M2S35-lLE4Zkl_i2KwLQ+-f)+WmwI?lc-JncrdJtkFE#k9y?*F@!IR6`ub6t))dAT#+BMwYN&zfkFUwyT6#fp3P!bajjBq<ZAh)a!4n+Thd*k$oOPhw{^iAW-0Sx@3yJ0!AVA}O(vX-{ISV<B;NmN~!GHa17}dN0Q+e?(Mv8rz}~CD6+wXObt8b2F}-@{)Hm=0Y;^@sRY5{#Z1l>RwMaLu`NKj^5qT4QBRx%ycd>O_1G17Gwr&Odj4|iL&3|?wl3EfB*d-H*z~I",
 "1|奖  状": "c-m!LSGFXnlH5?%J7}?%KE3~Kj0tx#tLLL`f(3zaTtn19|NK+_H_lkIfBuyJm0J2;|9-w;`Cni6l$MyG+s_^e)p>x8y5>o&&q1i~+j~H5ZN56@zO4$I<=#?-ty8wKp54tkhG#NW6xL6VcDwJ@gw=Zt9rWgArF0LmO088>8K(}<Zq-tz+Ktug2@G>rcY^~5c4zauZMSQzwd$pfvh&^6ch@rdnX$ChMw?sMs{Oq?kFhdixvTEE)nCJ`XUzFFO{Jb1%b0i1HigxG*54Q!)e}=Gr;*6D-E;0+g=SpaiJir&$32Ed@%}6<XkKG27Pij>{9o+Us&;p-vI4uSupP)0-R)bjx#Scq@0`DzeYfmX4k2>hv)$VvAp~)KhSv4uusgR!GeWUDWqYl+oNY4o+pgaQErWD@VeZCyy;scG!K(3Y-=LbXUe^ii?j~jg#g=#Ml0Us;;O!PzTOufa_ZorqveaKAr)Im{?J~#A{>o9ix_gT;u*c@wil;fhiCq(h_HP~C{gpLa%(?BmC8Cd_w+-|ttlU15EN!bDn#ZQy35GKUk&CIEJM=0fba5sXI$~jI-rF_|<%GLdZEQlQ)Egzg8(RmPK&;#$?g0ks6t-)ZD+}!G+Qm_IpBC7L^b?zaPGG%Xie7^(@4yy@BcWPvJ;w#v8>igJE72d`n0mL?GGZ<r3WLnj$|xt+2L7pA91nH1g9M{bV`tWB46jIT(XJ)+K)lk_UmYhl{H%2~m-6J`Y7;b<r+@Dr#nW4mU_;WxS_Xw9u#F{YxgAssEVNmZR0jriqIUZUGxXb*zUWwNUCDcM^4;F4|Bcn#wMBid8!GA6Rhlr^jGRktmLZJWL&Je&t8yJx>kf?b|5YqCEYE+j)27-%h}zEWkYcG5;$LIeux+Be^hE4#h!s}7PH@54M^vtt@*12$R@81lVI||<<xN{NyPM=!VPD2w6|?fD?Gj9|dK=zINJ%izn$n`6O}#N=Fl+Ox)DFqtRg%jgR?H5fYj!Mqco8rFQ(^#mf~$;;(1kL=X79Qnv7$Q^sV7onXDd~NksC5lLC)?MG1j;udZExnyIZ>k0E>t0!2n24m#+xG40-hh1UxZBigKYHnt$`tFV^dp3ISJvIf6e+g$1Tx@-?H7i`kbz@NX={bN)lNh^>YM9|Bko7|-BYSS+#eoicQaduuQmBbO`F`bR<lbsu!;buNQDbOW>r)+cOW%`?C|Z!_3uXdnx=!C13eg4+%5z5~NX#M_X?*kGt(2suGaeCGzp#tO93Ahl^@jDb$E1u#n2!>o31EPRfbBzQMiuv%ycf_FkfYRi`|#PB8)_NCRpe>gF7xK+(Ghbap#gh5{3!O@{bgRAW_3dD{C2D{OX(M?E^Xr|AAB}_4q<M-#s@Kc@!T|d1IUo74p;6kki+M~pLXt}f&@L+Vvfvc$#(nBT9R|K{dN^s>4Huwy+ruA-B({3<<UwgalPFFc8!Shg!27jCryQk#kGe$|zX0!mI>%y!*cjreE4qPSgA=tmx@Rc_GcFPRCmjLOv3fx$3ylyKYK}r|kOl-Wy#=77QghwV*MDXiHA8>qe%MI;Y!=IC0lh{4?eP8-prV+GlIEeHHg~7!P|8Op_Y>Hyga?5-0Muh1GST-DkkegA$<vtZ`V2-A5V{k$>`t>`<bI#$i2cyC^v~Zn6nCKIhj41fryavC{WJ9b1RV5HQGb|*0VK`+5zwr(Fv@im+%4IMkOJZ=ejBsx0(efJ#A)u+zXV^Nm^m@h&4~63}C@}ck47%<iI&aS=J>Za?=NPP~JAb@Qcz89WUV<6K<kCX1p`#!>G=V8x=rP0wt>u;ta|`cf%W@Ng89c!TP!&6v=mvrJ3^}V`4`i>tQczxywdEX|)yIw<-{yY`&$6au<e@qKWp9>f`X6k}qgV+R_=F#ifk|9qa7<#&4Re(Jf~>v>GHu#<v;Kx?3I~5NsZPe435JAWQzQJGatXC9H3OG<*9exVDK=B{4{q)m9wS_^FkpTq8Oi~e6k>^BbH42xa4JL9O$Ma_A_R_c7JD~{&7T>XlZq0X0_iuX7}_90r07%n-ynI@AebzsiI^kUY|>zdDL6OS8S&vXr@%g(V1V&m&<OX9AQfb^#88=$czrU?%bdiUQcwSPd}aO{^+xtW;_xQ#EQhVCZO+Sv$Vs4I^piCqCV%!fyCP-x;@qD+OaO3fLq6n23+!@x?Cfkz%b?~E4o{5~L3d1R&09mfIzuMQX1}qwT`2^+MhsC6wp7v37UA{73lEF@%~y21VXe}_)g(6PFbaFB0)EZ70k*dCZK`#HZx2DJzH{R9#OrVYyxT3@cgK;-^PzJRU6!QJm$Z1cdT5%xmRAEG^`_f6Q_D5T%LqeVS8!T;s-}Jo8(4c=Y71Gx80^HcrCr}t8nkJ+tO_s<F4~^Ivn$yCX^g3vfEY;F&+ZZTL%i6ZbWMbOV>q``zP4}3+7d$-L2Y<K$J*>`KA=&yf^yn{9!rbNTp5}AgAzozZ|H`gLuMT+Ad+2SIXbnjARw_H8GV-((GIafrXdDB7q7ydQ38*le#j0J3d&tTFQ)I%<@kvtR3(XZ$9v^F6{d0&rPDZPf7I-bct)&ZIQC}ndJ>|0=uoMJo#c!a+<>uLvLx2MYXqqCB<AGW*A@eEileT&!{o!u@J>`ZthopTJPumt&YkFyHA4*cBu;8o;Ulze4BOV3PH|wgl)}=SnCtWrLW<<NOIS103B%Q$SC~x5{Rok=E$OB7Qo2?PquwH=)oz4=aFhF5i7jVk787>)Zc`!&a^J!vKq_GNjjg17rUu&A8SilH0)x;z*^A5%)MC&527{>`;@tJrqK6pi;zENvk=FW3<5D8Q{6jlt9M*OupUpDMRiD3%4ZAba3?)<Du-x0bjZS(Bc3I*ItU#HJKXjp)X%sJp;U<WF%#Lt5r564ub&8%eOfPa)2*Qz95(**tx8;2F`}T>DX*hoayDc^MNA8$+vunNqVkVjr+A9|)EHX1Avp;|6Duuj(i`I(4Cj(ZcuG7T-kt4dqaDyBg<IGSTLtay2^p|~-P;zki7kRu8y2D+<t<fw`eS=#?D<riaDsUgE6ezTw7?a*pSVa7qI+VT=*5JBX6SQXNib7)HMG*yA3mQ4r2p-(db&gQd1ex@6CT)&f4<gc5lmTs_sOf3gh5HY<&(eCZnwyIpYd9m_*Km|9ufIpjJ#G5s5oMoBzyz4iEJ)cCdzs)BZn?wyCJHmhyJJBx$uaj4VXg8EuyfsWzscFXN7fi&eX?tZ3AP4+#Efj{P>fc0IbS9ayCxn!kuy-2EmF8Y>*);pr3E(o$r<_RL3yNXIJtCz-PX$~l4(t_o1;iMb7eX$ys11BOr^OZNiQ&D1*)&@90)?`X{z%i9DIHC3H?5k9xul|>SK4fK!{_V@oPCx?2t7AJeXW0&!m<Qf0nYZVh-3ZS)=eg{>Y{5PQPLEdJ0v!mH-;*m2wJa#!dxnWNMBGc8fFK>n{;--eKf=5IhaXeC3CW*KLtw0NqP!6dm!%%^i1s)sX|dN$VeAkt($}Rg;`>{=%DDkx><xxvN4RPZVB@;}hm`S5Fko=vgT>mMAQHk0eQ3x!9MOD!*Fb)ak+Yn)NlMV_+09%4>QsMtF(!zBMEXei$F#<aRhzz@#NrdfC%XYU<-gZB77AO#LeE@Ne5!6vhkW{zBoRjcaEXfoF2cWJv76<CHD32RkN8&pA<Lqk>d7`4mA^%iY@Raqoqv>7D&5W+>SaOZ`!qVRVH?R4$ZxZKI>KTt(Gkh|sSdA2oBGK--goilL+5NE$k@UXdyrboEmN84DO?v>nn4Q?SfP(6LFK{$foZ5PZdb2Yba4uA{^V#>$uHpsNtVn7qvFq^>)e?EsrREn>B(ZR>ld8u1aTx#6oqv9pna<T*i3>}ARG{74`Vt{m?`a$_)TYK;y$Pl*zpEs}l+Z_h(B-mjTf5=wRC;Hu0t{9OlO5pvZ>hDta>+M7nm*3f7;@RXdF0R9UdBe(&Mdr6D6N+#P{p4LjK>Cm0%JSz>^bOJ~D-AMZXag=6G?*(CZ@+rm1sCe_4!VyU`jFl>=>3k&42+Dob(J`{oom*@xX!NT9+Bd~EA~7oT<s{ORkG3UpbgRD(RwM|2{S%(IT3o?}^PIQwdG;}%Wb>SP#Zdzz!)MV?bfCmy+GL22+vd@-T4av0-^eih@j<im4szX7sCFrl(7JD7{RQv?o<PoaJa!t9k9dhS=R+xhiSmpyQm1cT<9m_;2eLkWk-YHIxo_Y|$j)?I$87JA;yeQZ?`^i2ZfcfUU!L~Y?Hx=#n=(ukJ;!w>6~8NkwdR?6B)*?H>zT6Z_3NIjiNVh2@lQ%mi%ettI*<synmcH}2K_Paub^#3$^Rcc+h(Gk+?%cRn{zY!Dc#L5KJq<%e?ys&-uA;uo7uk_2Le4^r1N&n386sg^_w#A^-?0w&g4?3rxBCAaC=sqeSJ;(b@oB~@O5wR<;iGpXhc6cUJMN~p0A_R+MefHsWWS&3nJ+r?94N{(<48xL(V{{NrQ7kIqLAwv;nqD^xD2z`xytELL+OBu-mCPfeH!#{9LJV)7|52WA^sOO233DKZlAs>J2g??y9-2n?AsJt{qPXp|~PLU7W)Zy-wKmu2Y(%Z9Aa@Cq$s<KE!gn4wC|`Ep$TraiY#q0PSpKO&1)tGq?t3ay<TsZ2FgLdER;BT<aH{nSO?gH*c<X<;hlEX=Zucn%O>BfzpEy>PzF+ygK*i_XN1M<T`C`_rVdEU_SKu6$seFMdoOTLjqmCbD^2#(bKPwcivI%UnrtmgSC|N(hzBMum`<9l$QnMt;8Xu!8*d<`Rc_p<LIocxB~c>=<%>F9f<Q>g(A|$?mk0b;O@6%1m#5oow?_?=brm?IMMxeu2#kwcjTd7kt3Walg~z(rB1ZR*%%X(=P89@IY*$-%IhF~_Z25I4=m=XfDYwC@z{^*aH^dz4<8T^)Q~!~N?P$eJ)M{G%!Q8LZzPx*24vfJ@cOP#5ak5}_W;kWW)EK{yO*z)X;AjjFT?yq_X)@Ou@P0;i<B~FDpc16|NI7vl(E)=yBJUBd}mzaDK)O_h?C>y7E{dQ{3T2!t`a0^m{$;GuMgY4N?CsF^DJ*(Nx{Cfx&O0QD~^AEuy+Z-Sk<Lf7@u3eyYIw`oxlXC6?}W}?$^@kqcLAN4w;#XywP(eV2<sq{D<e9o$YIUgGah4JTvdh>JDNGI*0b{({i4iMzRF^P|~kD4PL2lIJTZ)_mRioOR0}&M>b0-yM4cTNnZwiM}h>QV|=T(J?S|1vvl(K)h3Wb)2BvGR9(iQ#VB8=5^UVX1Va~L{*x&kGJEOZIMLqD{dzKM?8xXmowN3il<05%@-msN?8`SG+%Nf@M>6U%&SV<gnC!CCU^oF^Ylif-`+gM-ZgR`a&8<JPgwGo{v7nar10gj^>8v=NwHsKKc!HbT?#pz}cM`FF9L6$yob-)ICg?t#5&BYi9=t6LbmM}N=DEz6<$i;d<?Bt9J!prw%uESkZjbIf2hf4h=KaB!BaU;L-`$v9m+Oj*S(3O9xBHr^g@r4@3{jse8|v=j=kKfuWVmck{W+A2L2vVM(6>tnm6ii)l>5>%x}ijq_~SdD<$Nx+;(6&E8D-_%zI=3e1}kvSboAG|IQ_$17|1%OecRo*BV4ujj|sc)<lXbK@=9Omkn?5Xwq#o`kDKm2$Q(BglnzhfBR_iLrTkZ<DAzgm154gGF=%C5bgA)an20`0`SAog@BP@cV6Zn-o-UWKaojw*j<fEkcrg1N_O|ghWbS&#nMEg1DTC)+aZ)1zl4E^p^_z~F8zcAx6`d!)_j|n`I*0oPXu5CO;`sH?&u0){HAABo8~07F)BY9dgswA(w97p0iqw2sFW9V7{B~LCG&;NJ%>FZ;WtQROI)dMHyqPhQP)qv5)WhUT)cRBSyxC?2shbz=`P@y%$-R8jte3H>G}rAf`nrcXq>m58ANVdR{~RyD$34|&g}fq}V0_5Y7<j)v<3c^tG2aj?ZppNovERFur`xc%Cz!?x#%7-I8cK^iI>Lf|o-dHsfAe;#sM-678`{s+E+V(JcDSB397BPbj^Y)?_=KfN923lM9~uLu+~DDFE<oyFLxQ=?5noOS4D-;QKP_<hcJQ+V0;{hPKgz4m750vv-UGcw&*v4(#W73V<`Ndi?Je)L7+kiCF9@!2MaoAvk(I4+A3=wTd+z6$#kTdlW+NxE+BrfH{`D+#hrYQZg5&!8fDKW6AcF!Q!`1O55U#lei`Q$?tMt*<*HInZXv<`8FX}rXX`ALT!BvX~f&DuF0{w?M5r*zfaSHyTH1MyhRz7f!KK6dwSsx)$V~I#rjXhK%ua}lJ(5iK`7O8lfT!?G%)tFdnq63eA^;{7TMOcVyYz4V!vWSeNcsA4|Ac(L(LR{l}YN-{m1UE5iT_qx_vDL~N^bO<~|Fm`pk&&L`X%x+cG=Y(Aazz=`m`bW4>S_x!P`U!j;saxaf0}jU%zzBnSejYmJCIS|ox<Dh#Wm<_^zix|?lWray=D!2u6Gr537=Sz^nglmL88XeI9XdNeeCoKAM8mr7@KxEA5nL+zx(mAgK#KNpsJyCN7i=zsI}Nn_{EB4+Ng>3TyiS>5)l_{wrWK5j3xHebH})w&AUm?*{_CK5pk_?m&rkzHTRXzWu6!;32ARv#>kysq%7&FH7vB6q?zUd0oQW{bHXR-ruSHy`_;C0GitG$u5o=@k?BGzl&o#il9Vz9@g5P^&Na`w26F%lj(>U&T7mbeo0JTk<Bt(t2nU@j_Q8%lV?C6Js5U<pyXgxCbc=XdrOLx}%fjcXjgJu5_zvIotTi6zqP?wHQN@a+tNB@xpL^E8;THJVSEX`Z4W+VQ4W+WOR@I7#o&hghA7_0&!0`)ueAsq>)`xT+pZ;O%`5F4<CEU9B&wXH)1*`K1F^JRYNBCnCSV@*X@pS-jezekjy&ffAn{th3)@<#2_B=Ks61VQlhYQv0KcI;SKq_%i7SXUp@v=Z+RfXJ_WpdlcNy<twp}vThF=fpU8`GnRrXz~n%8x$);hM8}xPJUoZE**=lV0cGK=?Ovun`r>QI<JX%tABbPGdn@yH=wQ9Y|ymTiueO#8^8>Wb)12)-scPmGnAUYh<DOY8*+#{8UpFuRikLkM-8HepN`_=w496@^TWfT)+zLHmorz-6w0@XCnR(W09_u0FfM$&x;t<->bmBp+rPAwxV>jY{_S*WJ|s$je@@)9;;V>@pm{vBcd859Mfb&SU#A-u42XSM<$XeiX-1;PyTl2aN~Q{ppAHlQvD4NOVB}4gLPJGd9lJL5$*b6tNHN-4&jsix+UM~ug0-j)(*#FPg)i6$@S}_8J1vsq6RCf)>G6VK1hud>(_G~6~YK%m*fTV_eAl2@IbK~e|Hoi<dAp0);=)XLv*`DrPiVCS?kfDxCm*$R295pl8^*VziVJ|z*rx2El-QT*F`vM;B>4?)>5TfvW8i?rX6JoS}tlRaf?Q7HkWQsi{#5P-3%AeSZ)-H?IZt6Op4!+xDXKiF!o0e3q5e%fUp*^4%bwJiw0RojsZL%)KtV%?17vk{9-;T@^`riZ2>hQF98YyT0v%+#rBarL7Jftl+)vHbFot8bSecc7E|L_U_N|=0}ZNx5dP8>n%*_hPo?&1)SHKh`b0}AC2KgT9JFj6k0Vf}s-<u|w|b>g;d@qEY{k~m3;Scg;&>?DN`+fJGnA;X{4u0v#+i>?A6Mj0Ho1X(*XvVhztwX7T!%OwEX#Y%)tsc#d^MKFtFhEy?XvW7M%6ghD3-6_XFu24g_AoyUiCh>HiQ$=Gg1gM7;nd9K~#g7sI}|{R01_d><QOXK2jKvd8!L94Iu2O6apk1k7QdR(5R`1r!c0Hb#nXp$iTw;IX8-c(3ZWy3gUs%Bjm8^qNb%u+Wv5>M%IQ(MD&asOKDSW@EswlanUntY(?W`rBC7Jb30EG^PM#;U39n>P6;%-hhqevO0F%uEjUf`R`Cm4;^M&XN4^sv*c&-c@SyNOW)cw0rW`N)LgHM6<c%nzVUHquYEf(-m=+abXVIU`5g?cuU82A*Y=nyVg;{VBif>18e_#S!TpwtB6*r%LWCZ|0^UHeU7iwQcs7|y|VwNiOxF~OeUPV~UVf!f!OQE<mtXq}K`)Og@5lsuE{dSQ~%6?u0y$tzH+M&Dbf;=<N=YBRoU4ASv<leeevxXfQ=+}qF0~<CL^}OFBj^}cc^$y>a+EXjG*8UF6e1M_Hu?@m|Sk=&~5T$?k#i<Ydg!8#;kP|(VdgO_l#$0|zt9CyA&_TUx6tN4)%TIcj3?}}5n5y%A$OX<^P@hYtXF+SDL_{sYFhrupcgn{f_zCB8?_Z^nzz$03xrVKkTc;8fgKG<Nu?qV<uZHoIC-OXYJTn!rM%l4(xb7ac1y0}{b{{N_O)79NM3=?gBE7|sjk9X_XHx}R)o7&8>ji6&0(PlKP5r4~jSjIuDf@)9tIy`uvUH-hpez@Z;*!zghqVjOmh#{WYE{oYIux*ws8Kk3*7y#X+sS*CI5XFv;?=sD5`2gKTCCSc&&AiwPziAjs(3+hFPRh`hOJ87pqW7@>Up)EK%YchW2;I|(0DA>p0y$T<F6)!SN5cNvQ%r<2FK#N)-L3u88uUu6xMDol|DY6HJ8t*frrdX)iv&B$r|R#1hzkWoQ=CuiKvDhBjOrcaSxky58vUAx`tlb$eLP_lRX}}c;-%P{#=KZBqfJ570-i{Ck(xBB)Nw7WcFRd2;y>=`m0@*h^R&!vzD=7;(9>q`g8RGrD(+7Ej0}g1p)Z$mfK$Eam)Q3fqjZfg}z&f5oV_jrb=$Ab(V;zMjR`W^T0dEelB?c#~D!#I%0x*rZ~$rjAB<29KgHe&W=vdi+A1qg%MMyex`W}U(vF`s`DG}Da|*P@L&STErDwktpVKV(OqMI9Fw!|;4%J3FjMb!8nep)VCWfqTWIet3aYe9)YM9??ImM1hlWtS6h>GzYP_X4VFUdgJ?F@|PDf*<e2j=gpq<%Em*3-3jhglrMs-XFCX65;0msj15%^rvL3~n2N{(2X{nb#KEo(<5B6^0}WKXUUFIkh8<#UZk*PgPe`~km9<Z~Y&5+`kj(sR6L#pkB(xU_2X)o71a)TVZmh{G}Vu!-myOMKVwU6zRG8GGO;+Lgj!gY=w_uS?c6@<_g}#QVp$l%~>wv<jlU0-BP%#8{^DpPx0?%)63~_G%c9Nbog!A>tZ)A<qx{4D=A_4cMQc+)^TU&RR6H?xEeRIWx|hv$G|kE~lQCcH>v$3!2ZzVm!0(b6Hs8u)x07%9~Jnt}sS;Woy@n@2t@_u(fQs?1QWYYdnkQS5RGE5dMDnnTT&}_QgmKk|pgeT+i=&HrQG<#@djMW%;9}r<<wO(pMxuNgDYLvk})oAxPvD%?2ZD(8eEjt5j~*hDt;<9%prPymeyq`9`ONYu_2<(gXFbK)#IZHy4b4JWtM}W$jS%*;<?hPi?|So9>eyGF{_icUh&6Z+Lg;c-{`^vc*FQ2S}Z@6r{M**OCq3wRe88++~mWjY_Z7I9eY|wZ0lkpoVKa^>Lq)O_tC)YRYvCBC=fQg*t1RE}$9xI%zPMdekPUH$hV$3VIEAPu3TIJx|#&mu}QFo<`SdS;AbS#@%F&#GZimbw`cd!F}>MFXza)E?X{Ap8Ft=8h=ruM)fo9j}ScrzNoLg29&@FQ9In%MnumJ*9Jt=$P!l@HLiQS8cM5Y?Fj$)!x`a=GZ62xwCby&#CXaz@(SOTW)Q9bYbN)Im%O*+0?=EYxJu-nsIl~(!AI%vQG8Vue?L45?uwE+tW!TsgsD$(V?XoNZamYjz|s#`^&yXQK(`oijR`UElap!Cj{{n2hzs13&$RC<wO3>I>=03nINvq5GM&cfHT$gOQE5!@lAfE-u&@0v6(|0LF6Zg0@8@*vq@K%55DqKbk27-pqvy88!ntBe752c-zmy<dq|cZlR7@fYGLK5{-Ze%H@bbEoV@j~%UBx8cgF)o&!_3-XFPO`4J{DAGW=&LbslVD~>Er*PtuqBFM79{RH!$ANPV*w#Xp|h!lf7dUCo%ON`xNDAH{pZ&Q$Cl7oOsr0b1lWR%;c==tSDN+0{Op(8I>b<B6>!gd*qhG&#Gs}(#;yUm3QujJZk<YOlmDF<I>3*JmvxK*f#@Q>aWI9do`|M5mBwi`r4zC#?%PZG>=N~Cp!I!SS|K}o<~rE>*ha66;qi^dG`JGh`XjWkW(oE&1>gMSIPr>VH9Z%y?4~UBhVvNpPMZ?193U=OOI4DV=9)<<!1?(4`yzqe|CwaJV-hekC8W-_?D){UzBF@E|bw?{P49~o98jYAiqeCSb~MhS~KrjQYDv^&zg3One+N=jx3wvztUyZy0Z?&cEvUP{qQcA?+vlknP(_|k29u46erUgRYpQoVvbqaiW!p1HAIck9`ha{sXPkFnpP^=%&0)#ua6AqLC|tJ`c!G9zsrb#k-@g#Qyn9?w!=eG4#K4tHD2Lm{9s>$-##pPs`5>lF=Nzlc6tf)8Eo+wrzxXmi$H5IBDUbi?|v>z!n7Kx>$njmuDyo`!FPn{Sra9?Y0XlrSp%)rS`se2(Vs9qQKA)cO{JYR(o^s5m$&H=G05+(-w3nV_lBSR@4x>C=Eb?h",
 "1|姜": "c-nPY334Pi4Es<|N}}$!Z2AA+2mq3r@obWcZ3(S|;sH|HKY#v|f6DH2^r!q|`^?gR9%5&nxq-FT>)66-S#=3pd)4Mx9kvIsZq4R$%&P50Y_4tQ*ckIPVfFNwyXS1&w~tx3?_ssqa)gyJd_8NsR$&19acu0;wQoCT4aXKm5H@D_bJ(V^!mNzMcudKBti-;@W}Cw1EV0MwyO^JCO$%(+z{;FCcaA1mDkKP*&*)Z#St%p;C`;$SAFCnD92!<eSs|XZE3CmVaa?PI+qTp4v~}(#XjN?Q8eN9AtTuN&VWHjX`fXik3J3ba_HKvcS{?mr<xD$TZ?rRoHOM(MuAdPWZ`fq>7;W5>wc6Lv+-Y;i+`3Mm!e-enUxUfJ&H<5I%*A>8c5GMIe8Ye8G|aWIF7$JX)*CyF+vb3`NIZC4Y;j6C62;ascfMZRDmq5N7Jl5`3g%EPr_~eVdYRkRhd7CG0ChBDKv-Z10F9fBh*)n`sn2FfhwR2^BR19^CuEteX)c4rRZtd1{l?m;KG*UbMH(X3Pl;jh<f?e?G>2m{jIdVb`HdmKPYr)WkjO%xScP6FUWKQf@NarGp>5ZdZFWgq4}2+{3f2{6SgAd<f?zU}#Ba@8ui6#9aHF~ReRSA*PBH;p%7lGHWIsoS#QsoehRcw_4W`)17(+YQS>eg1BNA(+o|rk;aCI^aV^>g(OK0WOn0waJ)B@wQaPHG22>*tPTMy5x3!6o-3<QqUKI;g7pKVV;I!s^@-(<v$l{sQLcz0N~;iN@#5v?Pj3eFU?>Wt89$BDJt#K$iO_z$dDu{8FETG|(O3Rr?z>t<IcixQW<EOgh<mb)WhdhjLK0>>q`O8O_5!ITTiCKDzzcyyOdN=#<x;@|RiGLLFuWAsn~$y;-g#*!^ysp@knXtGL`M$3V=L(9-#4-D}ZhGb^?T5rIQrGf*FwX{&EWw##Qi1Y<h>b!5dNOP38@4?|sK~;<n?AYk5XfBAoufX<n9TaBJz`_ekVUXmw3jMtZLTRzFsKdecY%tXjRzb!|h9q?d8EpVHN&N7MvRSAwf#Z}QCa(fs@|rYDv2_BAt^NFhV2bdN0^1&6kZ~R*iMfdHa42<;;%8CHcd(our)CWi*vL)#1fd3qVj`B@d*1^};cN}0ffHyg$bXLRUUMv*cKQm?WJy%q^Ad%RlMBEx5F0N!uALl8&L&v3epU|9))&|iWeAU#``;xT#;rhAImtrMo^KC#4-aJg#-XU4bbUzuq!^zp@mtMJDZ{OC3o8&%h*`9HfZ}I?s0@?u94J}fAa2qLPPfEnZ!^Fw%8<sa)tG%*ft8Jm-TFPtLgnQndr1#$Flu$BML_6Gu0@J}17f?rp@#^P35q&y1LU*_l1aW6Xh=FSTP3c8XO%lL_Ni@*;P_6=r=!lYotv9m3;Tcov*al5LG_)i?Y+?l2#RsHM7p*R-kRu!;JP(AsI&&SSLO-3UTtsIsK}2)B7uck&~Dv5g39{5)#f})>O~NoC{*jn6?aQ^F)xi?bYrk~5alJ3#@v@q)mW>(RMgJ6c0h%vOL1V<9{IP84ATz&wgf|O(onjjiujk*x-uT%S#IB(E>yb+SSu5CWquMk87m=ok}9mc-gPpl#=(2#F_MbQjik`dXXUMp-WJ1Mp=_6NMjp1yi~a3bD7t!!Q<s?r^Ky?$J2fT3g~@G$Vr!RQr6R#w&4akh(l%{d6NM^>c&Bic$JNYZVQ-fm5-Td?Pe~c>w~iXFNp4<{@Ud7SGP<AM-6L$hubxZD(64j$iPF&$T`R${VgZ;gOg!6aJHc6VC?ablx+35Zk1cuF&l7UtVvuMFqYj`6f|b{Dl$;z#P^FN^O&uH?HS`r1=9l8je1RsfN!`Ls(m_jK6T_u$TUK74K}Hz2Oyv7mA)Vi{8hNRn2D1u9$+Kg#sOMxR249-2!|p=cu{1C43*j_I^31U?<aFLzxHqmmT592Plr+Wz{e@Z%1S<#Rb(hefXL(f$fGa|;Id)u%^xXCO#l<3*9Jxl&`<i#USj^Gm?;8@JFE<U0T=sPXvx{DrseV8EMhCC#o_*nSY4UrpA~p(?%X<38U8m<*zYBhqUG0YMFVrt4j;@|Tc9`THeOnjK2Cs=4&3VwnJJYV732r?3LrT#-Jk3a!69^8>a1=?Y*z>I5`<umWVP;X(@;X~S9hre${|~&ElGn!*%O^-Go_@_Cn*^B89aWdb<ehnZARjye)5Dg)_vS6{S08cFlsEjoHt%eavOwN!bMJWGKoxAc^<Nk2UuXO;@ZR{fc|J9Kg87&RaEy~Kg344k*YS4#wparTY<>}becVUv%~e5Qdi1)XhXM-WFAz#U*OGqg!3_`_-pzZwF`XnjFY`X$m|m&ZZ*cW_1fK2niqZ<o20iVRs93#rDRRt4#!qbfYlqjaH!1o1(fA<9e11bpESHQ)Da1g~m)ukg=>aYtEu8&|`6FL{lVgp?m;T{w#+NjIazrxA>G=@QKcuuCDgp)eyL<PG92j9{=C!=g_k7fH@Hn>ow&<8%4zWgmuV;F_fhSb!cjrC)=@r@Rf+~-H=P*F#Z?Aj`Ozp;lh-f-9SU<;Qgf81H8RAXkKDB!O@~2yrco`<;zTNTyn*))-{izWp%+A^*A1K;KL=-)+$qC{n^!j)jYcykyeEZc~9aV<@{T^CXY<{OLzruf`p7czydRN5#(b3g2LzP?T!BE$=cw?P`&KA#|ejD~2O)rbb8P<%RqHlT4H<Vbk&>-=CKTb%$kZRWt&_4!Ohe02c1L8M&h954j77<yA3nE(hT|Ks1^l<5ZP{ut~S7t;STSPQ+U{uFk{{~#&mwKBmBHFL{4jPHyK2PL<NW`d)HMKkL4!CgPr>Tc|$nvI#c5m(M4V(>eZ!$Kn*}!pPlVqS)ebXZfexo&Wq*@j|?CQI3-*3l$z9!e>y3&&N;+{w6qr{YaXccORnsV(@C(w<Y%iw^xT=7)u@oYS!G=aLC;o(o*hNOpT3_tpY_(F?_dTbH#6G4uKmBdZ>jTLxeot-Tr&Fu#nkv^)DxUbG#e82wqO4?yz-a=1)j^F4(6S@=PA_E+|i?A8Hs6g<e-8qV*^_-(o9IYoeRGesGKixI>e1aAc&Fha=QZmQyN8i^Sxw7Z-^BnpH!bGi(p6qbw#q?%b6Vd9U+qG?b{B_?giSy~7O5_3b1TmUyKwF5`kyFuvbi-}5*dijyu)?5jblSz!@(j{ElAXTmIn?MAAbgWgz;Wn05(KV;3-jaua9{`<{-c_?1L6RNqvC#`18_Q*(Pj)TBmwi_s|+H}bLZrGS4fG>UHkxa+;w{po{0CfI}a|UNGiKM%2IBR2Rqs0!KDTn0W}yH@Tsaaal1heh=(^@2>9qBG|(cV^8v?7RSNSJI8Way=M1i^9>4Y5>%OLXh;HU5w)Vrqgst<iB=A;wM!CCTeO1)FE*f1$MIMQk-%YMk8Tgwzl3XBBUd*bfQ!Nl?^mtYfZ55IFsV#dbpiv|8gxYUwhpOioBXz*KzPs;i;VQB$>C;K5l8$HeC|Q*g%f(Qs@_QBO5$8Xhnyg^nA|g2{|4!#`3WIB}E$aadE6}*=@Ij7)bpoJt_2wjMY&|j@Q1LBe2MuwgrBh;HXuo?9yJy3jq#K2_w?_8p<MMS+T(ry~qF(cGj~<D(Wp5w1n$s>@^^$OtfI*5*k(OeLg!>Kf8X>K3Y|&HZrL##=l+TFRTJ(^4pE~GawC{NO)AYAJ{uQSf^u3m2L6ZJx>a%+E_>5i$N6X&OXQe{j6Vc+`(tD)%M<vyKqOqRo4dyUdM}F{ZZ_tY$IRkd4Qf2#xexOW2e|X%JST#KE;NbHLmafVQ-kRBC=W!px-w{px?a^d4@aVaZd!A@g7mMfe;na#nPp9u3$R2nYET)_T9iit<xZCt5#DO%@8z^nC$L4v^Qxjj2N<>*8W_-}gB_O0BaW<@t4@yrkEPHCgYUWKSf`Nn<{Ym;ma)t9K4&Y>vSYZqALr+ZvH&|Ovi6#b!YdNhx%DlK-LUmBF+zP*=C+C2aXc3X#(86xj+;W92BI*Ihl2x$^Z$$Q%FCrVmXP4%4C9TMPk!O&6#BrcLFpg3XasWQ4{Gzzin^*zsD5=9a;jPN(up4`9q8h=?NBOfN5W!)hHbfGt48a(I#H#87xdg$l0Tm-qPvggXY}xIN=qYN{s<%hqm_*bg&UjE{H2Ms`yZ@4r>F-h#TIbvjlaD>(7NCdRCw(wYK_@$R;)-p@6n&)z$>2OJH-&T%LOGp(OEf$FK9Yla=-#YG3Lm+ok+f&_pr_i1=qN_&rvQF1wm8@4F<3cT3L%baE`6hgZ%C1-?c8^U8=H3TVN2MMDBT54<6(Xxur+zn8Bg{QE^r@2sXJ76hw>idn4=Y9d}8s)R?ld?ofa~RXSat{h<H!>=COOKgQ`*wX#tr-)hntKxRFjl2>**>+XK3k--9gBQ<L5cM(9owWDzfu9##M1a{P5SrH_*EX|eUN&~|#q-$#lD#G={h8GoPVIUGdnO?+i7Eph;N9*=TB40zYmi0t6iMq`VJdfh9L=wYYRqo+A6M?G=|SLx9+RSiP)jdPF(yrLLQStNVRm@9gNY5P&7Tci$6S9$6xqFvZ}m?f1wnO|H{)R`7BF5;PwHa3f_w7i(`x{wteqD38Ke5QFtkwOSuMAd*6@X1d^_NR|{<-_b=b;ZnjhRT(eRa#IJesN+I%eSkapPzpL@6A<I",
 "1|学": "c-nPZTXH423fz!-LPGDgba?;Un9Kxpj_1bxur0DwdLT$Z<-dRb)_>~mwsxui^k#jppCZiaHDGqvY2C4P<{HFKJ9P(U>nvhx_jw$fW6Vix_OYg8W3;L9@OQ>|-O!a-?{!4KcG^-u+qYlGs*SDjY+2_Vf7sFPb#QO%0jh&Ww6?Qn-{w>IyXpvVps6K>Jh9lVeORpzT<dg#d)V9wp0PE@S^ER-Yfb99^Xv6dr|Z>DE)lyouBO{KQntXcwm_`)(=*iA$M=}Cb?UpXw(9G-o0imfUs4*ug_UYdoLbAC3rC`(zI(pC@75b%ANAI!pndw_>!aQERC(5De0|uRBf&f8;5tV?tHtZB_Is(2F;*T~YdA@DoYrScurGgmu4%95I8$%WbKC0~XNEuac^h*IL-QtxL-dYq-Ss9vH+r6vuVX#;`jGpn_}rLBYJEDobqRdB)Ujxby{^={%{iqZ_*AaE!qQ#Au&ohB-S%wKZ=L;&aEP_~(2<2EWtdAl?7NPWjyPK7vZ2M@1Kahw4RnJ>h2c#YRN+R^GbXlU!<N8$((O!J(dIWCOBj68>JhkY)E3~qwFz8Qy@NOfLGxk}0l_zhgL7S9BeY=V)6BkRyiDgd2QA<39mgJT@8gu@Zs1c7i*5JaW_J(<+k8l$_nvAliXpV)c4mT{b-HfGjopoTM|ItdZOwH91ID=sgrScWAog+vt{Mx3v5w{)7hXRB8l2xjo?uMg$)pY*vp7}x=Klk+h?azi^Vi!@BF-bQ>RS9|J7XLz2)kNoJo2JHa_pWg4xT;^g4Iq;-R^Zm8L+(?{0zJGm5%|vCVw?5Tj-=)q=V4s9Gzo-@uzDE+OGY>LD;iUxJ`CFIIt7ob6Swp4v-9&;Km{QsIgV|@3vwtM3(j8CI_{^1Xtgof<AMxV2w2##VM~G76;^Ka^bHzz_a7dp2>q90n*WZMiO?Tr8|f-3Kg`?fZ)g4Yep8MZUs&lXQ;s5vO27Po<y;6pNl~v`!dMN(6Q81w^^#Yk53=~>ZSp6sP*Qk(0p_qFo;BHd4WDVu*VKS!3L>=yFTNlVz90iT|p4<6sV9G;1hN(Tr0K!#Xajla?u^dTrX}R5plHdxzap#O^u6Menmr~NOQ(RxnoDEoHW}zV#9bmK9P6FxUFSKL)_nSkk$4apKPEDwToopf6(XjGPXGMUm(n`2WbS2$yzH?520VS1T`^t5ZZ4>YWOh&qfqdC?BR>wzOtqv6LJ(vdLvv$9%oIEO3t>{LvMP?@YwtveSUBFHwr=xiasCZD6f%S)cw)<X-?9JUwh8a`2_lvGgL<A?lI$YKBTCKBjDi-$56C`dqilePhYSfXgNr=))n!pj*Py`vZtM!DfH~Fl`3v=5T?}_x-nt5^l_j3KOmA$WxW*?HqyZ|L#XZJN;X6%1e?`#d*$9mlSAPFViT1~LWWvloK+aC?Y&JM3j8P@^9&2{k*Q&z>aWKJk>H;%8IM&+FakxGZ8h>$C>4pbV-0L9?3~_bV4@xl5*ZeGqn#lQAOoEim^ONu3j}aXW8H&1#G&3imj^Z@vbO>D)M4C_p%BVOfYLfzhRk-e-y-jN#`MPPT&81iMy1D8kVU^4xgUthix=i)$aJ}6_)@IcU;*mZ!k)W_)Neq^ocsnHmtf?-O*WJu%eeBD;5k2$)tpR|lkocV6Wu(M1fgI*=GHQwM>ea{&ohO<dfM{$<lqfIZ`fkm9TL*(wk&%Ja3fQZW-6j^Zb&EXPV>nm;MrR{0ys}{QM=7gp!U;u5)_DDi-*;v!-J{nb*E#5Oc1Nr>oE3=i!g{IB_lCO=0_P|TSFoWo!3!WjF{{8oChqXN)rk5TafdpYNwiKiI6#m8zZvY`Ib)BmwVhSa4^YLeGT%z_SC_gTBnZE?xyCzfNme-RdGG(rYTM&2)$_{M6@i<U@@o@Wp9k22{Ml-D2q){5r;v9iFKavHMhCb#^=}%a!i6>5wD|a*4|Bl_JJTiRr9RpAJ}AwfKZDh82)LfPsW=F#pCk2e|*LyyZiM5&OJfvDmT%yz8%eL$1feuvm_WmTfQV@9nZRpa-Z{-GnATeH?)#;jJw4@IM0(r2~r!{A`8irlO&6@W3F}iqMiL4Yc;IMP-I6aA<2m{dV8#d80V+hkKJUiO_h3)3sw(CgKupwXIotPz=?+!-N<!^1<S#2uNVC1L;<;iNx;{=?JO#r++kq#Be08f*8HyFm5*Q{*<(M<;$Ky${bJ4SVF#6ls@|3BLt(oW=3de)r7jt0PXkq<6jk(Mq8}LZ5>?E|GorqY3#864J#s12r<l#}7+%FoEVc!eXebd#Y@b!LFw2U1o5CXU&Dt^)<b_UqwJE|#Z+_2)X(9yOxLA<c$API<D*nPqqllG#8OodE7Y5REBZHI2VXxRd927A&urqWEg(y}dv?>X4Z@r%Hako_zi_@AT6+m*6vmot@?OvoFx+nu9@3aZgyWH<BFYk{~chyM8EP|i)xMSlvC~YH#QZLM;dg5b>M0s4>SMqhkP;00zBRZ=9B|UKN6;(CUQFrCfHE7>4LnBkhaF0{ZtH=k})|?Yp7WtMunF%R5ekjpvylL2Z7vM<_^tN|mcZz#J@FOoQa(S)2+W}Oy;5%XM1}zL$MV?%+HVLfywI9#*=2DV+DorM~5!aZlzMBp(X7#nym+tl!H^HFLbTM$u@OTQhOB2wIpvPDnnIzrev5yzQVP$!NS?f*;AkBDoQ6t+VmZeJlED)v)_Y;UErU5NxMh^BH%n(_vKt$;DN{&?CEk=OIUbg4+ZCM!aK#l0H8%{aca6nflz!SIKrqU)rOWOxQod6NnT7V)yfv?0c6k?+Xm<(V#rU3Jz3_KoH2dF5L;bYnDnKn-P#?=`T&9;J4R3WHJ>VCJO<ns8vR>f(q6L~oA9=zm<l#r>5d6A3S=hnQfQW$?_c*HYh76R|EEE71T7jZTdg9*7RVKy~BCY-D|c{!bzUFQ{M$Yw1|D_XRJ&si(4A^q;J@{aw#H*M{Oh%fM~F!j7zxBd3gBJhJLQv+1<vZ_I|@-dkD`ykOW=rfS!kooCB@jEYsSZ#=VkP|1E<YVpY%G$4Qm2m9LnwxTZ&#6AeUS+8Bo;@>ZSo8I7GYD{*yuq5cf7ofWW~OAkqV#osvU`{%T-39#ZLj`3{{09mv%KPh2Mq-s%ZMv5zvO(Sj;N5D;=f%avpMGbOriz9s`U63cLa(*q6Dvi`q#}P0;hFP3&6~;(9QG#44oa%c5*{jb>5AazKtkxIeE>}YZL+RCRLRZ@1d0m(SttaQ)EZ)tH3MfMmo8JL)kI3*6Vq1JF{}+`zo?s<FgC4^T7N@VxNywJu8Eu0Gs>a<%rMzDf^dhcezg5{X5>6on`#H>RZ+Po6%jlB-LL2b?Npzi}t=jC>Eq?$3;ZX4+ftrK_yYC;+8iFa4t)IC=_cR)Qz@&fc}Mx6sQS5TsCdTr6Fk)R)zWO6o1|&0l&3))#0t15;ExqeRvwd3k3v#l;A~rCho${@s8oAX-rD!DaBy5=!IwI64oNbrRHPGZM-#8;&>Xjzm@eElW_>HTwEn^TeNO*KSNAli-;uR2R}p7EdE^Y3Fj!<gLaA?i@bbh%qfP#@4{dlJ7NpfLr6E)sgQ>Hzo7mpT~P*EDO*JJj4dFe=Cff>YHSfv&xIC#RCuvC<26TDa7P|dNXmX8q@HkVH&=gWg@mG`G_0j5A;oXBu=03@-D2FPm3c4relv8g?r2QTHB!<#xE_DTp4_oC*k}*?Y0z9tN*nRJuxxJfbhY+)5?Z^bbk!oFXOK2E>=N;o(&Y$z?x(^tpw($dmveF4s%OB#0qwfAuA=9nBH@c?t97!qc1l+*B9ho^r-WXJ4M5y;IQl96feguYArcaLA-jQ{RXuBL5z#Z?jn*o=W($dLNL4K&dIqWST}iTVA<qMPNW36ms?}smSO(T5ienSY*D|~VJ4(Vd)QHAb1F|%LIUq}?P$#vmJ{W{!sSg!|{yr`}0V~l_%8rV1FuE@s&pn3E*-e9*_wP9wXOJJmSzv2&4p=l?gIj=;!i$uA8nlfL@-sA#H^F+KJ8=dmk&>FdfKHS#^KXmhF6`rL!r6jVM0^|zBWh$EG8S^8H(um|PIQ+2RH}5PKwV51uxE0qvkNz0L*Qnxj}}{-(F7NO1ZF7Cyy-66<1q0%j`oCMxf#lBsT<H|7k%P)VTIexpRr|6VyiuA7k}4RK^zN|j@1Iyhr|{rG9|Ryem#X3zx@#2IHqWVtu~*;4UZ?G)%ugrYL*gJ&vE4d!Y4=3!LT*QlhB$yB`TQj>LOYA#Jg@wY#~PosjF4|UoV7DNPZqX0-cDzM{>rP-3gk+PV#n|KS7utD8Ya@>1e`F*kZ_2>lPd+*98s)@rmU?a$q*y%6Ghg5*}T2`mm2i1Ci754Rq6?VG4Hjiv@4Zkak&xFVBMEX{}`!;-GvoJ{N(%q<oK%_*;gP5m>~VgJj~(4%0<0R{U!Kext<|`7`VqA=Yy>@5SEIyLz#=h-7k!uv}>xX)XMU*6R|qgN(*RGsKP5tq+yx5j`#5bHpjQvX!I29$6xqJO#heB6+%}kc|0UJz@XG&AI}NWPFK8<J<$s^<%?|#Rcj~N@o!0E*+meB(9@|gkAb>m&^b*C&VT8n$(2$2kZ3b{vP%%#3lB^eEK$lg0uK@1ss%*j=02LSb@?`6erl}pf;q5?t2f<Yy}a|gL$>$_9iRVIrgx%Cep?8>RRDGS4j9R9W_r+)H)$)-j<wXU`zw~nu;ZU;4!eX|2vm~dmV9!z1VxbXO#9Er9O#lzllh~nFx_|+3TjXd0sUoqisMEKN@_Q_e4!K3jafn|Au3JmN)_adz?wP2Aw<N5_$=73GYGgUaos<rNr0)UiB|rK00UdGy~&p1~9i{T6=#It$l=K@LHqW`Z@<sc7??M<KP}lDINCZ`|~|8Oma@`7K_5VWkv>)HXNmiVp*%9EGmBU<E{224mOBzh*PjV*({U+?Wn$jCMfNgV|dfw;@dOF0Uf7Am2hG1d?!{T2}Eezl<w^eia?8qp0Nc)|Hy>~RHO&|+oK8UTSeD4Yy#yT!7Rw?gtA^mA&fyd9f$<J=zY)u-CFipOfqD%Y^{?L7YGhEy(FCRS0wHW=LYs$E>BULW=kjR5_?%loVvP04mxHLO8|oRE1-Zm@j#3Ki08l#;1fKM6%xXEv@jli+3<fqp@BH!8sq|>Deb96gv8~n_9UvHKBFU%Eg~{<sE^L$5-Av~vgyxS(evqUL>FpLI^k3|tw5IOrc0ZkyKGkowQ$p)<;5-inO@`4WyIilo`@krBzZLH`HThI>KQ}G^^6S4e4P>civ<?3phw16iz+}c3?wfG5#=DNjRkRRML%B2@tLLs%G#%Tt<1y^J-IocEQORFpuvL1Qw8P>=qNK|l&8pTqQUCLGkfJ01SDWb073wT00;qx3_t>2W`)yUg@%V-_^4D{E-YqtEXFfNAe9KI+3~VYq#(RAo6(+)*8t>x<?qBhOMQ=>Eaw?NJ)UsP`XpvSL&?eT2G=~4r*M(eGnT?bQvp|)Lvn3}B_NNgG;g$0qrtMgaL;fUUT|;(q&_Q}toll%1BF4+JkepMAj2S3lsy2Vg?RYH-{N@#JZ5+kPiZ*r&G=iqil<w6)2|bD>QI?a&1y>-JhOlrg{0ieBc|f#Z-(cz<LBq+U-&5ZVg",
 "1|崇": "c-m!JS(fam4&0FI9cJ)a`t<&{@nVq3tm=<j7s8l9Xb8#q&p-eCl>e1=dfiX?U)!V2{qOS&>}S{ZUU04faMa$*Nbv22BS)Y8T><Vg$0RuWC_TZ}wnnbqTP`$qf@{1rKn`pI$Gay$V5PQxgyG>a*2bP1H{Z8ZV`J7@g{|3Q+<e#U!rB?z7*4ofV&j|{Yv8O$n;B!y5#!#sEuHV(Ip3ORXx%>Qyla%MBe#9VioLwE7%Tg2zp*QBH2>S}vyS6k)%QJ>V(+{4{w9Xe#9rLR4(#-%6BQit1h$I~-uhnNK-1ZDi)S@&w4GXygj+`~UZV46CCFNuW!qcbN9WcvW1Tl6te@CP@AJHRweYxsy;x8?UT^WT(2e=(WG`3CaZ|GGyp|T&>SqbVd2`)bbuYNZ8uIQsrLZf^i#4dgNNnywv9ym^Fzz(&rPT=m8mkA}B34dafl0W+S{WhIxKc^m2(G&vLA{2g+Tv=$O77%d2E@O1Tt@B=Sgn>ytLOC+=Rny5>n+B;!<)mJdwL06XlxFqIE;0eZ(xwOUVYb|vAt6JsybLXE4EUwQ$h2sA62EYe06C9VJxM+`wxWUH0gWC`NKwWo6_h8<=HWAhJE8sYVBcX1=`{}>DO-8dA%oij+%BmyD#AFC$Z7%Yf-En@4{OQ-OBmc?S_w%c=ihEVB%3I3EcVHSGtR1VXs=!ys4EMH*xGZ1;nXU;cC|P0>}5>&v*kWuLO%LT%klo21ks}FVraA@He*Clmfz3cPMH*-CA@v(hd}`dB1tVx_?38e~IC&K7GYSg@*I~g^h5k@b*K-QK4QZG3a=;;Ba$cFm3t_d-n7r)G_UMQxn42-YTz;t(;I4xYBZ7?-+75HV00tgTeR28tV;{8CReCLAW`V=LnxR6dj1cF&4`h9w_9=YqtnS%Duc)qrl!(xJEhWgyV*#$^y%2kY7Njy<E2Jy>i$rOBzsiuVVxT<D#grQi&J>%-bs;zl6|L6weB*r^Yc5EswE2*1X%(4V8KQ>uBNX9bf{3as{^98(7$5j)9L;{4UyfU<iZS?<Wck7@4jSJM5uRaPRMHDAW#4zQ=66hhm#T{60a)8|8d<0VVOJ7D+x-c$cNQ8u@^+DQEU0KJbR}&%GdBVK{pzI~*1?LLl`t%n7Q!1ya{8NGBtZ_MERbNL}D3N=`&8FVtE(`dRu83?j-9OBWvCp22?{Z2p5nPSwk|IeMaBGwdM>MASa=N6zBxH_;dI*eDDlcv(~Mc)pHGaPwRQ%R8m81XqudwEMdOgz0LqmX&+u{Le3$mN(4y7d9OS3L<lO!TNlQ4SHT}Iie57w9zNSLtsnp2{bX^Y{AhO)`GXe>vZeuy4NZdmhR(B$&h-THcc3DOb0Esc_CheXG0v^C(OFk#Bff(%Xy7~EqTNH-ESOo(8tJ4lo^z!j*WmLtd<_{%5se%ng)hQQT=X)MY(S+0jCqM?qbu~kWN4+eHhM~0*AZr-Da1*ll;KK6Y~nXv4%|#`WMawF~I@#+jt~zjaz;Fp){ZSX*)Q8iF075iTgn@$_TaXfBNkOm9><}024g3T1>(G3|6b*K6S1O7T;qy3r`t78~3!rh<b1eY_s=RhKxf5v(!i~elFXU3kf$%6bciL0p2OWv6-+4-S3Dkf$)qlSJ-~ZX)O$)!9IV)cK027?p}QWp_n;rb0|t^F+}4y>-gF&{Xw7zcVmXXJnf>##HAqk%#i;WWU7(@T+aoApB9nQ1gQZs)KyZ}qk|#obtGt?P3`dftM8G!57u-IQwKF40J&}{5%?<60kG^VyM>%itOlC*rXoq_pR}n9PK8n&rj5jgZMaf_FGvqA@Ll!Z9Jgj3)5cwV``ECymL9cdP7DiAmkx$f&5Yoq*Ig&_WUzmm-mj4_o&Vn{-){Q(Yw;JlR{w4@LcW!*^rZV4PT;po?DD+lDlLUAu#WqB`Z;)+oe=_bZJVwl$<4$c=7Bs;JZzs#{NZ4i*hR&Cue_ji?3cwVR&n?L0l_Y{dW)n^B?6{PniG`of*_<`XxvCvMtF;w5#&eYWGE2e<+Rr_Bm6*R?)^eZkFq@w2k^rLkxH&_((I8VG$EX~N5027)jRSo3%EmOmG{;We!AjNYfz7@d1MNHb0<15WFWo$1t~bs$)^c|`6zp<pnNxogI6ift#maBB9y#N<663(76H3`lZ6G@)bD&x41x)m*EusmDAM%EpxW}YCWoy><dP<A<@T&&q>Jy$0R={ZMIeKK4n9h%(O}RLwzH-LLV3iZ!B_f6uaBHL_H;5l^oi|A6vz~=MQ0Fhy5)SGNu&w}@I3p@*~CTR`ECH?M4A#Dr{2YRQ3Ah2(Mc{;<mn}a)@f=I+KzZCuokiSwrO%{X+dR>=D7?Za7ly7lCSaJy2kram+tI4t1d#KY}Si;`!6gR#C;XC=sNGa0wU9%?e|u|eCEBF-1A_J%eN65cGS)0y2`@}g+Lhi<)lSd$YR=!=9wUl_9;|0vF`5@o6H9BTq7A16GUJ&#x%rO<soKNG}i@@^=QfpMphGq`nja_rk{t?_Bf<^{eu;k6+f|vo><((;ruS`8Ye8FWDIWbU^=1#^mPKXG*`dw^<VIJ)t0FwqkWZ+xYUCD{xA9_Wx?(CT+4+$qbwI>$folWiVI2brZbhQ6UU0QmMHB%2?Mg;09#g*hY}luK~S|61h)g->90osL9(MP@*4wbavrwlj*Oy<w+Uow6(IHyT&=$+E1OjnU4bN0nUszmx!oD>tufLQIA6;;86rcUncB6W^PRWVe-S;EGFN1qh+mPxDhG+zca8Ly9xKvCm_-&{R2VQAg?VuU*!$zCn00H=%z0j){gZaTWpsn<=DG~8Yo_Q%lr|9RW1nY_va_DR65-FES_y60m%;ocsum?R=96iIOtO?N5O;L4hEl9Wtz;EpxMC)7+``4o%XDg&BTH)Wy|?k1lPAk<ZiM%+g4(kfLhkX)G?ev$g8v7ck>}SjPktNN$+;_^X3=uFLQz-N&CAWu>!;ZB0sALIEu<a>S$2rZ;3NZne)6iKgt)z*kr~IWtNvs)C<?F}zD6KSIx@0CqxX~}s(j87_VW9)zxT6G6>}AOZW0Enwtbnnq4_4?QOGq4rhZuvxS(eMdAO^&8vFC-gAfwE-2<&VnVmj!#0)#r0cc^jI%BmrJzHgE$RK=VOE9-}<2Mv@`mpQ6Z=kL_-!3J+S`~k?2qGaCO73YC>2gK@5ip~zCR+xYA{eLcJFmRBv#+`CSXE4Qx9f%~F$-zN8%8d@JMEPQ!dd#$)+Y#ktCoTbYaB-V%>vr>`29-^*f=XaLO)_K5fqvQN{>ZIG|G}h&dX0GM%N|D$W3P3Mv)WV;L6ga!Eq0KT}T(*4zxiPR*Zf3y<OENgz|>2(zF`$ww5tAh_;#DM;G<=M<61~{`J9Aylh>rj3_&7j$lLQy<>TULgk+>kBQ=9%~GnE%q$U+=jj&(k1R%ET1lipj;iAgGUT_X?z-Uf^E;h{S6z-`@TI4I1nG#{SmIBKxdQ)_pOzBMn68rR9gAS#v82?Wn}9<$`YBODcbU=t{7!D9H=b8P@s4$k6B$iSo35@;JEa*H+;vHejrHoB)hVPCos!umj(c{Xqh4D@))Tvx38%n7$-G;HjB`<bO%^&Yhr#-<<42qGrvLDl;qTglRj2(OC1XyP`iI*&e6_En5uT!(88Hh=mJLNn#Z{7h3s;D>)=|cwn}xVSr25OPCgJ2ZGrWGQF(0Ro@SkHrj7~V4uWFL(K0-g!4wZHSok?$p=-;nUWH%Q)36A2dTRKvP{u4C(uC`B))es1hi|V4DEO_18Q#Y*{tm5Vtlw=tFq%?=DEX=>(WJOl5dw4%Cx4q-4Ev+z$&*`0OGH>yWX+^4sv@I&P`DLJ<NO#x->o;L}nTN+m+c&sL3w|txnk8(poTRfmB2Ht0Hb14M=V_{M<p*<qtMcc8B$V?lVX?T<<c>%_z4BS5#>>j>tbb6T{9toKjf#o^;;;rkGy){^^mOOF#mL=Q?sj==$0ypp^hwFrlHbp8DaHPZQ=a>yfS}^z^C7w;%2}B}hH~$ftl|0j{c{8`s2%zNBYN}ud}>nR?BAc4yw1Fp>KlsqK`N@@Sf>Xm!}Z3T^3jgGNF(C&)B@>?5R2pH^{QI*9p3DloH2CPJz`{M*tKrnA4%W}swpm0y<Dhdn&ppDp>S9-ycwfhd@azoal7dm8dtwGZuM9wK5<-55T8+)rC5nwVfkh_&WhuU4*aqizdk+ZXP#>pmrC=DF(u3^(tvvD0(7U`g_2po02wEN{=-l6xH0_W8W_tK5%q|V$G<tM;3|j~kADeaygXepfF5b2d;GFVovjK@%vBrSYuh6?MjiaydN%N^^0|5#rO`v{VFu2miUq?f!UN}3kF6O!u8x&CuX^h-!XDS+ny%qDWRUzo<pj_xa|iwIx?>fcfhUFP`wTd9oZTl{IL&$dWdxq*!EHWGffPyZ!z!T}2Yb}(D(}t~e@5UQXenEdZ<k305%)L>^8wM>aRxs33dXUsI3G`&^0ah$T0YYrwbwWA0VlF&kn|`;Q4Rb>i#O&TCEst4GHKCcjRyAcGzDUQKjp7xqQ_^*AeypX8aaOr(Pa1TVF%*RuvfP3Gq#9m*P4&>4)yRJ-|ZfW83so$otAgbn;wz`^^f}ds)trB(bGG8w|maxS)#`spX_z+13OTV0AqRdTm>msWrai!BNq|vjIC9&2Nr`C5j`W0SyTbyFU|biD_~_IwhrFp;;D27TGgAkshh;e{kcEfiXsC1f$hOPgoe7Qts2SJdb7vYI=6=w+;;ZRTI=@ES~Gh`qaJ_w6TYY~(oeQlzdf{8yFIj4y*)^&yxBY42lZN#D6}CWIxSjAyP^jt$QBVj<2&4^EcN9{`L3i}XhYcDTl9>!Qi!NW+pE#zC<II(wm(`at!{*++KR0q)B@_gq}%WeIbIbpsU53>mqZV=Nzc0O9T`3N_v0|bDhOJSe;CB-sS({YGz;PEF|XpUk5~XRCvl62v<}im<bq~-b?yWE5m_*f=gYIeJ43TvcWjH+&v!L)QI8;rZT-YPgs2C7Y0#1;isl(GlkGvXw8uXc1GjsOsK@y@i%15`JEWFf_s7q{ATsD}^>*~m9eIf88KeN8+(l|S{4p6-m!Ag~&(s^-8QvQw-_vui&e>Pa0_*n3H%|nc?$hs~#T`grEHk{P&kDYg8WQZA(e93fR_VQv;P9<zJ;|AJ(H-@}kyukPhcpx|BI*(6bM0(%FDIWt<2u4U7@T?-1>fqQ0jbqb_TVu!TK-db=NWzW@#wkyu5ftMJ}klc=()-P!aEUZ9b0|e9!K@;4bH&lS^*Z$I;KAZsI^M;km^1SJf>CmpgG9oz{}Nxl!UmqVx%Nk_hY2rk<iMz?=$w~C)9eQhj9<b><2rfKYjYMa>v|%xAZ8h&yFc)KG*#ahfR0e5UfehWzWK4w_W*{TCiaE8o&KMuF(ywe&r-tNcL>aH+#}YYOroz8bQrysUv%4k2V1Q;m@tMh8{iJKfGGE{nOWs*hS-S)u53a$4JPC*yZc+SDHMkHCbAmJ!(0uKYEL&J-4?NQ@cDv#o3t_SCM`GCe4U@E4-pSG+XkM>E{&(eDCsujLhocJZN1X8RyZ>sKpby*U2?%oKF#(h<l9FM4|_L-jQIyLfqqgwA*<j`jmgoh(1U5<XamfKJ}|UxIZ~8coR4q`I7e`TUE$?ASNCb_YDzBUJxTRK-UecfEmap_))OqWW8CZaPvag;}Z3egTbv}9<9RvqglyOJr9h9Q!3~|9~g!>7V1AAxgqQw?po2C5FUueLlgr}&%d^CiwF-n2GyYQxm1X)kv)jXqvc2{lo>ne%F%i&Y!T5j;yf1Lg9IoCK7e@HQ*&!?T$KMeH+dciN^uV7!Ks7}V(81gRk-#FGpcg!{4pbcoiJo#1FxV(L?bB{PAM5-?|29Q6#UiNx5w7Hz5e*!byx4v8`#Id-iF*F{zgyFv=8ow2Y~)jTCbZ}PJy1HhKzZYkSBXeU|?_i(S`6!W98LKcxq83(W4fP+e54N>^1s@^7yCUb#jJ!dpI5u^~T^fv2yjMaRegPDa5}zxkAl3`QDuQo<=JJ)3GUx>9g<vdI0gSXhIg#&B^~CbAJYa$L0>pYtf|9yXhO`O`g<A3P?pX>7=w&H`PhZ+OO@>4s__Q77_L6kVf`6YVuvX)b;4OF8~2kh<hA0>277^2()@Wy*jRnh<hA0Nd#r@2;O=wyAm$_`)Fc~9wknyD~m1<h=iPs+T#(sVD)2QgG2cWYnTHEb4lN=c6<BrXm5!dzy>8O1~0~XS}6SO8%>7!CxYF>P$;j=yp)-$@+^KKX=Ks*gxkoHg{(Ugm#6w1NeZ)X-PA(@<2(i~^)clj(|VeDCO4s`x6MP;+_sFrh9Hc{4X+0dT-*?}5K&R75jYhdC{qWSLQhRRMG)0DP0%bnP;dqJLeI_iAPS$@EjRAy`*1tbHprG?*c&I4myjD_>{eRGj0W+|i3uB&H>YI!1b1!5%jyKHC9)R$MGum2j>3!t*@u%7CNcojfsmQa#HhvAqr!QIbUG}d%b?vV*<*@ad6nG6d!BbcuF(_(sP|FTfEee~koCMX+gM;kTa#$Ak<&6)jUHO8Jh;d6z#nwwYC4%txN}ub$$g{2q|0R!mPJZ^q&GZ20d<(OQ6Bw@ic|Lxf+V6d;N24K$}AH5aSBMf0YDw5k?5<<A0rIt{tzp{U$jmromH?BQIGh}9!E7kcaQjr9yiFEes^rwc3E+9t?T$%@x@S{tVCHOaD}BtuQ8itMkLV??}e2y1y{CMZBnnj!XN*7Q#kIpy|!Am_U+MP`R=}UTB9eUVzf1Vpqi3ZgxV_UR~tq(qs<Bt-cm^jCWx+@utFN7)mpBkrTio#OB$^<Zx5|DZVxRQRP<<C_4arlC3{0HB6>#t%Ftl*Wk@*LqwnEpc~#+{Brdcn^6_~!VOS9h_l>=@-+g26n?1%*Mq39Sx+i*8eX)WIClQcy=D8lnOHy_>F$)t*S2F1C?NaCypH{-VM3b?x*wK&-S2vZGF!fMjfn|FU$MvC*J$pz@J=)LMV!9?nWvkWfffZ`B{1|@%EW|yIBCAts-<Y1PWOQbGE6P$%#fqaAc`<Xf*EE?mFST29&gQ}d4+S7Pum}L^Fb!yKl6IU&+WC|Sk4M~>FFp0rZm7J{KlpNw!J8I3>43;Vi#inb*Ez^m5*nIK6LqQWo|UJA3IF@={{db7&WZ",
 "1|恒": "c-n1Q36f>E4ZDz>61D3rQ@;N-0)V7m_ax==d=c6x?tJ~{&!2zlf7+OJ7XDrg{w>1n-nj|(dv}0#kBuR)VjSSU%ZRmVy9c&LpNn9<w_1SHuARbT?(8eTVW&5O=eC~P`>2<f+dlW^_I9>)g6kY>3C`MiyUl}R6Ktaj9Ba*Fv(?kIz2nNavNpe{)qUTYX3kRGU^&6Q`UP0;9PP2RkMWuHjPY*oeJx&8_t-Pf9Q7Dks%!0@E5|uU+m}^K8Be^K*xZlxwNGopAlDS!-hRv6z2+@vwdD(ci2e3$I&qCBVJ+Hxe9(13jRN-=Bf-5ToqA?%X&Cj^IwXi*`$_N&2?FmJ=dIl4AkcjiTy|sxP(r??;bE@Dw)cFu&oQ)}^88r3&D;pau(Z|LhqQR-9C<sAlD-@69(hq(I;``(QWypUHZ<A;AreRLZQu5_j?mWIO4$vZ)f}B?y|qxjpDRuhz58@W?|3quFb}`2+ngz?Rk7940qakc*6--HmTUK!FdL#U{j}tEuGK)>6GE>QI~|>Aiya2OmxE+HP=Ga--ZtaGy*Da>=&XntfexPQC=NS`rgZ0L866`FwBCGK$N2uwU6X=zbd8KJK<|!s%{~6!Uu!xeusOA|pNXjR&^DyUz98;ze_fJnN6fRgR!D^??IGMqH-8(g(IxuXqkpe~XbKGoKJnNwGp>Z5$9*diOUrKwwM!n0RP>qjM1bwueU_#9HbfK?Sl3N6Lr^t(1VR;J#~0G&dT>=ZN^W-^sr^8D?^8V1Q{UC$IHUH<b+owfuO|s{-KL}irM4!l*L)sdXO3B)Q?G+niW6eVa=JUsk3nD9U2#WmRJkO>%n{gbO?N=9J?>D7atzKM7*g34hTwc1gLt<v7<-NLHWG(e#w&cQ)O%^RPByrSFoekNCxM~suV02R>=?{f851Ut{{n-_QDa~SE*==H+p)Q8+%dtVBrJc6J8-k^fWyYJPP-BG8300VS3Lg(wpx8}tzQDY2;N09%w%AFADL8Vz)Nr}h5ZhxzI?N3U3xK$AQ#RH(-4T<{B|oE5`;gzOv$w3CNy8BY>eE$?FuR0lSboXToO$Y_%Dn?Q7J-^1$4S}iTsVg=@>$Z5)(tq*^X)7WXcJePE8ECdB>VXPZl;k!e}@oKQJ?`g=;WN38PI1c58DCxjEgXd0ubx)}C$vH#O&Nq<JgQ>kX8HW6Qc~hlbL^!ZmhQNVp;1-#rDeHh|h<9mDHTc}3+1RwIXQrqkFPm5i;(jJ%_{B5hT8UAPc6pd#$aFEE+nw|O#(mVbUJ4dC>21aI#n#DMB&I<|JQIB}4oHcHKE>Arm|Un#?J5RrFn2S-bZjm`k$A@j^&6OXpoj_4R1F&HWlG}UsU7&y;zF!HVf9?B~RpD(wKd;Cn;`nhRe4$O!GaIHIbfNjqJ+q(Y5L45=WFByJGyrn4tIP{_=_?j;AA8ccO&v^CS^?@zerVBjK`gNH{f&CM-_rB`I-rv|6H#A$<1I^1N7-<iQBgZ1Vh8C|S_-PTQ8Sx5Ap5yVpW}<h^ka>Sexx$d2knAMN*ywEiC=}{M5gO=MQ`Ds@(u=fLf54LwON9O?RjPZC=j4~PE5(sZZ(>>M{Oqn=OT+a+x~f<Z7}@Ig-URmY=NKM4A2T?ocsQQ@;{{GDbe^m}B{>~vKgx<gx&Lbj0B-d_mu=m<$U}2ONp2sLEo<s}-pU(=_K%LGuCqLf|7gpq?AN!yG709;hXNylVO>A1PRRga^`~|If6Vr9Ez&rmX846g?n1!Z?)NoI5C}5uno-vKjoTtNJx&mskTw7ElUg%1e17u(F#Az9eNOhPs$>tRMvGlffXl=oTC4kNT-d~(>iQ7k!c-8Wx|(g&0d;4kd7>slCip7!3xCi(2<fR7<P<Md!SGJ4B2GbF0$GLxn0dH<#-o14G5C5eL=hLeBSNVDN5E4v3JE3es5HEIscP&JM4hWM5$Cg&8SF6C1*6PdH$l|;lE<K3B*;J~A$<;umC@8M?9YpKd=o(Rl|3}WgbGZkufGRn+N*ceY}(M2p*r{ecAfKNL`SCE{a9(!+_d)h;lvAZ`P~Z+BZ`^|N!x?GLW5<z?tfVK>cp@)d9?fxV_$`ao13@BJaazqgwOS94_wWB<+5xLhK>?=kSe~F+iS18`@4PB<An=S!FT&UUd)X3VP1W-bYy|BH~+G9ZZ^83GHN>S=*827=TXbTvLa1=Ea}@0a(Q-munaY7C}>`Pw}M9-=9PxK*%+?H-Dl+77ma&%$n0(w?B09EksXhsqp+571f%YeyTg|wRCTYt)$YwG`r-eq>(spW8Jh<KfUx|eL~yY;@-G7G)i~GN^|oe~571_vp21dxZIw+>orBT(slY<Z;h?=9Z0>0Gn@Y~8KH)d99fFF=@J0&TET5vPL~Z9M=I1?ngDQM|bYNQ@jm>P)YIoXzgJPq+ZrZ_(W}<uZPA>>h?kych9Flvd#?a73$u<`I7YF0J48f<eedoT}llg-@Y`*R$MEnb7Lp=gL8LZ9gaiP({DRuAo(gJDrG)@0>CG<wosJh2O$z2};-X}PCo})DUJR!;eSjOx5?Tio$gz>&RdfWC{GT=Wju>$ug-Vo3(otmO<am1-v_;IYMkAsO9pC6hd-V0Ds7(v)Uq4f9FWDaqnuxUqV&>Scu)isAzM1sOTB2IOjiHfXAo|+ToXLgQ=hypLIC&g8rCy7slRL!diVVFTnk(`lFa$Re#)V?KZbCmmtckELY;G+{1%GouF3>g6!`AB+#kw70Rg;9`jf^Q<!iV_fiErzFX4KE^8ivkgT5lA$|FM^a0PeJ_j1)ME%en10P++gPv)fULs=!nIcKeZPBbPi)HM3SN!+oK>XAWq@m!b+kkoNxr|d(;NC9<@NtpwL=!L_~8FBcAIN)v<#@zA9SXU9`YE5h;PAK9e%;5u!Qn;hEY;lj6LBnM_AUMrv3YkR>&aUz7np?D#G66hO%2YDN%mb}dS(SO8R9jZsK(h}4IEK*<NcSgRoo1?-3uTnj$LA|NnG`IFJ&d>8Wp-i9YAsuhem;MHJ&?4c${-rq9J#iOA=DHXjqMmSD=pGHD-wpMX9k3dQ)27@=5w^93WXiro=szpksju8S(P7kpe^(t?{Z;^Zr4sLK2Q=#Oi@^t3`4h);~@8k`Sa6}Yr5PX9pf64NfI7J^W;iZNCJwkres+3w74NkDKeMs(BptuI?QY?UIM6y{tZTOImiWlg`U>7=cQ50yLBD&@H;FRqHSPtTcG+m$|z7LM&gIR_TI)96dq+q?+E(G0HV8iMl;F5^+G8_0RC=D0<`}z>-hPUbt*c3F+UG(1JL(X1zV4Hj(UZ#lQqw%Q25fM>%v5@vCC~oQHi^9W6G8g=d5l)e+*und}P7w~J`|V)E=esE4JX7M<$R5Q}O=@fOZm-UZ)Q{v;G#`920C7$RwlymL2M&~GMMzNK8op=8Pr+-5ICW?zv{~5%iVvT6UTE1nsY;^<qOUY|cslRXDHo?4+^OV>6|qt>;|LivC{%D55fMdvB?X0}`^Nv{Q8;P%+zv|eL~t<#qnta%=XLv_{hnVGR!;G$J(kqeh{&@ET1Zdn3K2y)3$fgH`%hV4N#n_rvX;z_6(K=^mqWSuN{;rUc1THK?H0&h6(yttaY+L>2on+`&IRSeSs-t1gHAX>=|LH!BuIn}L%j8`;_R6CCmB<HXNV*0M@=c*S8=r-CY<v!Xv7v{?9d!i7apV18o3E}psa<Y#UYR4Z}lM-V!7<3!MECE;ByM2xszH9#kKfX2vM3--2q?bpKoIhzRb^lF(;hqL@e|IUFh#tWC6T+g~N*J{Mx~ks+c`kKanp*rNO9Llj16rAWat127@p8QV=ITiRjG1RXo=z>>E8Pu9`g8Z(x$+xqc=%ClVB1OvEYffqgbvIsYuDdD(7*T?=tb?u^w?oFcL@OA2ucDnvDA%Ar20k6Oi7`zcVk5T~GQA)=&ungA)7F6>pGlwqd`5&8}SQ>E4JbP+n*aJS=yH{FM>!+D8cIIq&5V*JwjD2$knoVwNB&T|&S&8<ms6<JjOr~t(Iuw1fUGjMUlB<)nyhzKcT#=no^2zync8>>IgtF1Rye?pw%Du_y-hK;qL<|PTHQ6Wx2*g~9wu!TsHaFQL~1NVYlmx~(m)lhaTEAFqXVGVyW9y7kE5|e_9xPiVUMLiui6_w|(2^xZzCd}V41Pkz1x%DA8rcaEQ48$0I2`5!DhH=1J<Wk@a6OOJ@BSm*imcCw)v|vvoG7Re9fBy?ZERyK",
 "1|慕": "c-nPaTe97_4cw4CMexnFxaKqa-$J?@043izl^S27MNuG#H&1^5{$2hlYpmX$@=vRy_Wkek`xn5|#_azWEY|n9;5i#$J#$-2aMZH|)_Lyht51HY?ql6CE2W<yY+5@Bjwz_sX#wHk_IahOe7TM(Y|XLaBi73}U0_|S1~}#%mEb(BtN@qIA;#y#mjc`ad<Yz^=S+Os^r4Au2S>HkHq2+@iwR;k4z68mg0q>vzHGE{!QQ4bzgkOhn1lP2{5saGWxLdC+X=R*4>fD8+^@GTfqW0GZNv6{f(NfHfql&QP|vey6;nro$0Vg@$7<}o+iF#>TZc*n*jt&0;4C=c0Gkz8nQ_Lc`TE`xNE>_3mLCc!0mM7WXKLJ7r`peL{uMm)Bjk`$H+#=5#M!AIKLy|Wz}|iw5wvz+MVtnEAvjJ;bvG>~aEy7ixVKgX)_Ls$!tBB*>j3vCTTAxcQgCIL-h-pjbLLueYCql1xF8jXU|X~HJ9Eiizyl`SHBZ;;b?>$koV7UEPuj+{^j@v*pWv1I*LnN}gVZ6o#HJlB2(#{qK_SKCz^Mh+XVpA1Qv>71zUM%Hu<ICp40HQ>Hfo;2#L+pnVC53yXr;uv|8oe$&Ng8k`&h!D6mS>9`jmemcB)wE;Pg0T1>9>J;lem=pXFx)PV?2iim*D}j``U&{OD88bU{2uiEp;{1N(@%uD$Gs=<6}JAt1pDyv8iY4FmqpF)OwtWeozO7Zi4Oamm9Gm`e&y&Sqe958tlAU>$2^$4SDrV?7K<oUVna2)X#+cWSIRu2_0a{+66mr|<A{Z0UlV4o?_V31+9=nnxa;OF7!@s{?+_#NeVr@O}81wFU>2)9Ub7A&OCBx%_OU?F44a{c)vFbF5Wc`|D)CXZFR;EFM8$)x$9!#f;O|4i#M|qT-54P(YnT-IqBVzEwn!t54uvqC=>eaS%{IJ08+Dcz3K!lNUqm>nF_i_&MOHcMr=uC4=Ef1Kl02CEiR3uX=Qa{iSV(a^j=SR$!|Kc3_r)F{B2=ar*EJrz$Y7c0xO^Px*#R`oON2dupuB(BcoYpa34d8FxbF#ZCKW2@3tL6IBlbgTryLk5ok*mU)cF!!-kI9?|M4DLg|U${fg2?l@NG<<zly_yx@KS4ViLih0#pfvfiAV9&!Wq!JSKB!w6<kTSyslqr`|J1lC157^5wMDb=}?`QhEwf5P<wqf1E?CL-x^ZG88Cg$n!BNy3f%qz@;9_{hWaDy2!>@bS`i51B<v8nxf)Jx1oTHYh72w#=Fl+3w=VQFFmSx34-<^aUt8fx+~t7O1LVduM{Km|K5_Zx_q#42M#U_32hku!LTX5zUHiztV)!ZN~;dW4s*T?$zgu^iKB3A+IevtazhlqNd{jg|Hl9BIj*G`lpYKwElhDN>&%jM+k92up#@)V@V0=I`1GkAVQ>qQdEhONPZ%c?YK27lRr5yC+rBus5X+#a_#TGm{4@boDJUWW&ND{r+M&W(y<N<DXb7&I^)+>3buqdkcGuf#R;JNSzb9at{7}<vBd<AN$X*k||VOuv9%{>KkC&14V-#_mf#2WdG|A21B3!1d$zAxv<ZUZ;<42;ja-S-J2GuQ^doTdPP?r(XXe?D9%LOEX(Z!l~xD_R<z<1k-;k!n9GG<dU)8b`b|75$GzdyV!M_xvC)sm=F(bWp~$%e_OrtSc3<vIMG!hy@mFUXH=fchJGjyT_O?;NI0%yq7GZP6KeEa?*G0n%{{Ue*(1IuG#&FyaIs@`A4~a9=ij7K8Al#N^CNP*3E49B)4<<96B?R7ZDqWv+Y@ZaG2Ny3VTQ2Fr>Q`FQojIM&g#Z_M!?O6yzIkG2s^tu!Fo;v^+*yFfO1#|{3_&0iz3!A|Kaa{6dcPFr=-WYLO2JUg{Zy564jRimfvCtwyk3+U5o9<De-Ae>v`IYNnQU&v4+j_1i2z}nzUJ<wrCQG89PR6(k@k(X9NcH8PM=Vjs^lq@U#Ypkv1S?=Puf3z#op);92}!$$Ym(7*kvk$$3d4SqQ}Vu02!jI%uYQ*LOr%?g54|#sXxx;58c#QS=A5Jyt4G3$jJK2JY!Zp`4-@Ic{SBFnffRq{mP6dTN(!j=v$cCDnPbc-MevvHLFtu|CEcp-IG@^iyrLG9bNlHF>#Zx$>1rlws~7OYaKURB-=J_SLK8`HGLpgnAMu2$SAUZqtNYBPnO6G0`mmgZwJSiTRIw*ri8n<bC7x|5cRz|$_(<hsaB$W?{x8pmf`59&xJj>7~!)m8wW_Nn5hf38+SHl`gS3Ob1sTf!v!{PBj-i!t2UeN(GPvD3(`_tKYF=+g0<YVtso`8sPa~g>bqUk)b5e-G>dv~<@g3y_>l6^Pi!H;%6co5HcY#;w0A4qiGyB)c?;x(4^d{~`+O6Ka=q-E2o)9E4#L5-T#{WqZM|6};>d59)q4MBMl>i@xr=n>#>x-4qesGEbFKKC40y#GV{(e2sj_mGt?n*%mgK7T-6^IxP?2r-7C4F)KHj98;j4BOTL>%R|Df3;bE50&z9r*?A9lTalUXt3rt{W0kkARWy;0akM*5b1f;v@;>kJYMJL$iW%)5H7bF)Yk0%5qD$!Lf}4G)2BM(F@O9P#qFHCrl7n>WCe>vxcbpQu@i`l<r$Ef=xJU>&EEnyJL!<+ks)+5UA5p{gdf-Dg$RTmiP)BRtV5Itab&em<RQ77B;jDI&zpG+s5TZ~6X$-xe6^;GM!8xuFV0@<T)Yo6RjG(JoAsHZ!|r%2x%}8_Dp==CAkG#?5*Wmh^SH+ud)D8#?nxOYz2+9{o0DY@F=iuGjzE{HK3BYZUN8DafC`=G!NQkJu&VqMWtc6O90czjmVzT#ug>*xlK}G{P=~RD7Wsq57wFZP$x++U30;$fM~v&l_c_vwjM1rx>vnp}=)I+@K;<LFyBl?$O_491h42m%Xrz$Tx6(968Fsm4-p<4^)jUUpJa#o`#ucqV3cD_mW&-)X+kaC!bKIn?Tf?t;6@M48Cwruws`2GUP<1tbyJj2Ms*#mf*u@g7OEx>~`nt*;tLpcOc1R!TWUDSyV%^OZE1JmXV>aT`kA?TDHiWUDt-BGcQ(}dZ7`0%bnUS!fZ6f^sN=ls_&I-&Ebw2tlX(pNw@omyJ*G9WMW!h8J<Y<>w0fdD!Uf$V<r-e6c+>@iE;m&7%C4}C6-z51;vS}R!aR`4MnAJTCM$$+X(63=f)`Q6dq}<do-C-FsIE-p()jMz7Uh*W9?Qo74F04z4c+`to`D{_cA9_Tu5$b7S?f0o>o9&GjAoj*Z1GFU1$sS06Kc!2dyiyect<|HTuc9*B;*5s%HPlSJ*3J?A)n#{RSWu9z9cM$o7Q4-%(+^p9^KI>%AA^<(XRv(vDJ6#Sj)F5z~!IT2$-q@sN&;c5m-8x_k?O_BIVZXlHpJHLvx|+7K7oiWMlmKx<Tv1&M_11aHx-TfaOYT}mnfyxyi`axm7Y@_EE13ai2<{Ja--cG1)BjosZ^du`or3HS%PkXiX$iyHrzr!1~!<#V?QcLXovEi-EwITQn)AFICoyT5|<4KWAx!|`rOOQ!;tZPS}Z_mUb|^sll@;}^iu)}u4dg9Xdp6T~(y=q=<TCcZYVNN-nH^0K9TE>KbQVUymj>MMgnyS+X3aMS9QBP&s_`|98D8^cm=bVnLG&AWTGSWaAPcW>{(w9j?tQ7~X?76*Py5$L_IY<bmMB!UF**DYn)@&c8;%GLh|Jl7_f1kdwrTzNL<m+7TN%frE;t1Dz`HtvV$X`er<oeS1Nk9@(YD^SFkR_~f@hkDEW{yd<mAL^GMz1$D6A^N0?O?k2btj;_y8}o=5VEs~LT*r*E-7hSVux5uL8=?00uP+AGdVhtm@`C0IGH3Jdd_{msQ2t+0#roCZl0EzPe*L{c$v)s0{2NE#ZrtVkQ_sFH{|)@U{dQ~K9wfb96jf#ITkAwQS+hH<EoPX;;!)96yOmbGB`SjS@T{ulrMY6A*E()A(Wzf8BGxMYBLH=G%Z!kBZ+EHdk>t=L<b6tqN_pb3=E;jzFy~-n+|L`8x+9ml4J{~X6k22Ney?QD$dq#AU5;7ohdwVaQEx?d%6l;~EYj2yML?FIp5W!3JBnvd)Dd6u5@cq&1=a6y^9u!Ak?8ZDCM4<3+JC^2cS}e*BH8KXZMwbXM;fFG>QN)TMSw^!vjpCG<w@xGC%MOaQKk#9Zz3%<X?82wXrQ_&I2i3JnL;#6QK7CBk#-zirM%Yofa-1p*j6;K3jSBWSG=x9C2w!}lbFy!i;l?006rJ}?6A2CL#)x6w7j0EG^)6T#1TcO&KO`4gw476+zY|a%(VRPl4WI=<n!&q*4)29f1}cT8Uj$0;Wgfz2yv=D{0&r-Rr#n~ilcd{jnR6Vjz|>b?wuu#_-qtCo3RQ70=<85H29BfvlGh*2^196rj<uNye%+-e5$F4&`5|rZ4W%Qv_S824S#?brfD)uF0~$+6Q<*(RxYRfPu##0G#pu*POZoJJI)Q#6BUjK>_`lhLZXDhyI4=w!k+^*E*)$08F-kYV876I{HL|KIr0$;9*&6IRq$QqVVEE9X{JUeDSlaBS$8j#^D8o(tAYmjCD$o0ETZ#;>w??Dm%1KcC8Vd`pK*#@iu=}mrko-EC7$nb#F<WQtO+;Uwo^SQy@v!G1>zsiNQo_u5cr*fcYuY<FJWaErV0TtN2(`7{HW&OUyMew&@_6y=PVqHwdP6z7EoWbUa#PJ41RoIL5L_xspnzB_4{+*GR4vIh&1X+&Em(dLK^@2_go1yva1p&j+QgwcH(ID-oblF$${#bJ^tKP0;?eR@XC)Pc>kc_dO3PL9uS8&1)|*^3i|}bOaE?s=3gHi5fL>XAx>!)-<x{29)EsB?Z**P#+f*!E)~MR51p#TDtL$I8WdOWL9uyIsrLH)0sa+Ln;S07jwh;_Rp(lWXeLKQOwSrekN-vm>p#*Ba7U-vl;d%Paw{mVjS&$&<4kCS_M&g<+pb|;m+Q-%#49-@zZK?CX#|R7s5m(y!hKRVkjl5kFBo*gXt1K73~-I|k#Ip!6m{JA7nCMIeh`|@2Y*Kl>jVEON6Xi-h*-k1s4w8*Bqol8Xw&cv6<)n6j9`Y(l#geR2ZbX3(=&J}N1Vbes8>}YQ3pLo$uDRX`V@&C=`}B*{6}dTaiyT9uM!m3v!pr?@DR~6;80SadS;KFAE)Sb?NZ>3$V>6P?Q3E;M4W=c*U6Q-xMs8{NkOEV{n-(p4egerlN99dv;7O$pAe_8cOmk-Fe2m%k7ruQBp*kdqH>K(L5XOp#nqIfaw)1PXUjYar9f3(p~6z?<MO2RsKPtXf$|hZRit88^N7HB*e}IcJA%T$@Uo0|`ufs{h?JHdcwQAIJ}w1=RycNwKD%A2fvT6P53jwGvWLdt6m<KczO85KFV5~Ez8~z8+&%ViKj%RJ;M?Un8g#n7M|lNJ0<O=l|1f&}j0V=jn-H%GuI}+CM?~}tqN4wo#dE})Wv7@ebGF}^60Z#5@*9l@Lf@elH1W!q;z!W99%uWST!GO^N6^U!zakX_UKv-qM+(L%^5aniVx;nm;w-jMBZeuW)yIE~(<pE%d3Dc3KU6absGMb&GWjW|5OzKMDpzEc<%m<*DUqPCTOv-ux5>wCf5reVBw~@`O;C(xHK|I!#aQLf`lIK%+!1akBNIoADM4ApDY;E%1d2Hp=>Zgw3sRkT455WkAZa<gFCOq4gdimyJO4hu0<@CmBJtqwqnHDT0@Z2audCq0Y*-R!;D6)=0Wq`fp^h=6{&9QS=R<w)MC9QEH^qmPhKv+GG&l;j06n8O7(7NqF2!eC6i4k+ha)1Qh=XU3X`5LvG)`y7-Zl$W|MhwY)sg)6pcs1^5m6iw@mMrCA|eXrD@0T!jx&-@`-q6nRjX42`sD?dAs4_tF6vb9<EcMJbWTnoZS>i)6XJAZN+~sBv<(WQRg>DB#gM2kY_8Xnn%p<Pr!_g6BdIN%h@Nr8m1Mz`7oSfLCoLq{ujDCfcT!ZJ5|Y<n(s}~_bsi4!hm9$Y_QM~OQgzOQc&$*4n2kWK7>>e>l!o&mrQv!=>D)2X5RgrMN&Fj>c)@%}oC0TqnTV&_^YQ26jX1)dscFexSfBK)D`)DNDCLj%rrQ$@OV%idz8{>kt`#`6M<o=52sulrY}|D))crFWwM%hSgMx%{R4NboGM129E3E|6vS4FXKqM%#vVtNXU_o4A9jqo*9CS-mM^DmLY|{m~e4E{={Wu~@o`Oj%g^aWb8Iszj{99u<@%K>|4D}>8?<x%?UR2_mDosU=N|#yHNwwt&Jf{*%or#E|!qudx#8Pk>X&r8Qz9;Qxh9UCWp;9JNVsZ#()sdjqiC6yrr+kEGU`W{^wT~2obHOQwTJmq4DRzjtN=E7Pn2}1!G*VhCw*ZxML=<yeCawx#*669ho4Y;uNdE4^f5m3llOZho^)N38*t0e5$#FinyC$@zJH=$VUy5HRcP<Mk?WR0r!p0n^KmO}HqcQV*ox*y&u{Akw=Zu;luED>aJD=j8<{|CGm-Sq!gLM|OJt@v=M6`#_cen@N5l4JiGvPR`w%8y3_1(&O@~656XJ^tTr@)Ik9fp%KoQth@Cf@Z!Tn}8UyeeETC=KCT5fnToF#fUXDK7<4dE&{W6EUcICC2!v=kklh3q@)9Oq7(Jqtb&iCYFn7<4N|!><C7{o(FTD5_Yn^^6x=OP8_Y16n28q<Nrq&Ohgr-2RLIKr>X${ojx=er@?al?wJ4241)>yuVm~nQ?N^cQ_ZgTy>_V`?@2W@vP<z9a}7^AG|Fc%UV}NCF7JFx+$gt<R0&LK8rH%BGFI%28xljTWhh96cKnMGm-ElSD=_2)#RDjpD$bA#K(b;hW%-vNGI3K`(dwLhd5Zi5<p$HfOUxba#1~|dAfw?(#lz0i=J`4$<E0Thg%v6t^>jv{rtW~iQ+uS$(CTH*9v}!$3J=Z41O3Ph`m>r3@f4Dk)<eJWz@=)`sWq+_T8u8DrpKA^Nx)TQD+a0V9+w*KKO#PH1wNObCEn=uyrgGEzAuGQTbIJ9%}Zg_#-%V~mKYR!0qs&4wVKq>>O}MmI6Q;@@LQu+F2x9Nk{TKjQLNx9Cn)!L^n5a9(};);cSht`84WxC^JI@nL{j*do(pT1^laRRQ}k-wM^N-?HK<;hB+|EfG@wr<;sqXOS^9V=Ad#;}Bq9Z+r&QtK`9byMq<XTCceqNVDoR=&|9`uhnoun%#rGc6VnB2~^em5|cxO|A7U7i?>n*hzyb;4j3mY!-nMiaTaSE#pcB@AS(?xi)&d~;{mlCFIkb&5%3pHw^?aXe9mmgmKa1SXVPt1BmeV$(!9}SingYBs5S@k=mvXRB$s(B)kyyPW4DWAfP{Q)xl@4x>AqpMc;",
 "1|方   与   圆": "c-nP*2eKq766J-m#?ay{V{`v&>=W)}R_(5}^)GlqARN~a`QQKk_fPpx?WflJDgS9>%sKw|5jbwCz{;5@0>k50+TH(Pz3no9)v{*|Y@lT))<*3ku(PkQKJE={wy`I%QOb>X=h$8SjaJ49Y?o=Qk5L1=qi<oO?PYA$bE+|~1K2LDM1Si>e`mDQG?!hQ$L(d*s=2g%#x{o4dL4CO#m44rS7VggjbPo4Ba~ZuzIiTaB}&zMqut%JafGs0>z>IdtzAKNw?O6+oyyu}-@x|ndJ`|!5!e}Z5t|z;3ycIHHZHa_M!mD>UC=Z7>*w^Pce$EaMB7^v)|!p2vq8>3oZcC+kA02Z4#B!c>)8?`cY+Ojaihz*MqdIKwk5%eZ4h{O8=f~e_2~89+6u<%Xu8$1k6D7VI#_FNf#`h3>$QR`0>Q^Yi+1O&8ol4SV@lXsG$si0_2iH#N)oJZo(%*ln$jSD2Usz_L9j+Mf$<KeYH*F<*lJD`h~4%;b%JLT?7_2jg7f3;6*R76$Jl-L8|?--BO0=0fS_A52=SW%mh2KjV!A=X&+^dq_VqxDy})vAET^yP4eIv^QSJDznZnqLSYrbPP2sgqGl@X|v%MEzzAX2gIlYx<b&n3oC~Fwx@CHF4&%HyGwuK2&Rp&8#JmxIzl<U{qnfZDnwGHmpPJp$p;I6r9wv;Lp$ak_Oluz*C8^;r;@I<R#PB3OGWd?R@F$VIKXh;EW|A4j3x^{p))Btp1F%Na{{7BB&U|oZAwb<NEooTQ=9)h+BQbM=XP>`iUZ5b?k^x$Aj=~(<~khg({s=5S8S179nMxT~lux|)Tqa+C&yUu8csh45V@1v#kkm;o)sC~i!l+pDzRs%^$OEEM|Ei?sz^<^0^*u@)@H2af7qM=Mw$Atd{S0}3{GbDJWq3eRY1oYH)rK|=BrtH$b6o?1XN(kJRdM#|6XnDb%23wia6OtGNsC^cAi`M-|`lWWYq~7fTPQ0a-kSNKHH(*FtgL*x&4UM`((Z{-B)F>q)hKMHYRxNQtL5E$3;({F%cwyla%+-Vn69)0O)d}v6hD%-Uao2raLjDC_n58#1w3AFA#p+FR$&we%Hdhm77H-A<E)n{}VD4;tHVR#j9NR)hC4&xgY;1QI58P3*;S!q@3+5HL$FwzvjeT#EO9YNPlR~6Kr}X8l;n2uIqJ7EksI&OyfEjAzflZzT)p2`od&x9n<J+)kDFfzZ&hOis(}ofJ8GFxT5aL<igyeFJ6^cQu3pIMw@JB*qeKZb?X}WtNi)I9(^aM!(O`W7qutBwIkzms7vryX$tTtl=>%vxj<kXxU`vA#k;)`sQlE4u{W#>|UA=ny`7K-bH`Gda)F5woG;BRex)8eRe!#!~~#CnGYNFQ)ZuIOEa;<@E6ZS$o6m~I4Y7ctE8q-zl_74*~z*Ps`=y21{$S7306HS8`chJ}JY(qr&EPbj<&opUvnO)>|z&l!HV2MJ*PFfEOdeg-BFE$=DsuZMQT(?52#AMC%d2K$?yCZ$o7>fv)?N7phz;h{#ebb{NZwl&tFIru7iIAPBRdGTn|($9vF%FU!WhFuwQcL+V}g;vEo3w4toFPt0+Ya7;4a(lLfuxX%}TLdKS>+qN7)znn2RADfTwkc4FyM}#+lP+Tj?=^j|a_Nl<6m7$3cjzsfq`OKuMbJ!k4hkIf8kSs6p21PV%E8WXg#zzt>3yYF^W(vTC(>|!Bcg)oc|ny<Pk>b3UL_pmVAeYA8&puQ1hdu+D=Kh=f>gtpCBnE<6BHZDK+op~6ujRJ-t_SfY2Xl`*gv&r$iU@aR56iJ=!l)DB*@mf*3b;_$swIa*KDC~;G1LTg>G8aKo!k+{ZMS#R<4fGRUTUDo(6hP4mNv&d-gXmYQ(>or$V8oK&1rK|J(~`{$dUG9WmRq_D4Kt48dos(xCKL1KV3h5MtD1SQ}j(XkF=K^A{noO1I{(Qb)w@w(gz%bw>%6>YbS932Z6orBukB1cW!1yX*FsfsxD}_2fiOo5}@@es*_n^;v;wN3w}LUIVtT`qerpMpF0ie>^$xf|Nb^VDEsgwL3J7Ee)`(7wNDCF)PVctpJBi9I;RVP`ou>OoyT;(-CWO?4T1%i>YZ}5PjGq<Rm~_4LLaLoWF?HQ&1B6_29isi(cnO&ji7nj(fr%6gVTufO4KO;|%V4x<JH8k;kgp4#wMI960PINN+%3@3-bKP~Z{pof}jJ*Ca@T8=!nYO9~{<ApPYLk>yBQ$n}o6bnci^%iv>V!lu#4ub2{?nH%JQsK@IAvK&l#&$7OS%5NvYlaUkDE%?{qzTjnpJtvQFsyaFwX`ji#=+%>-(~&7zy~Zkk*dH<X46N)YVHu^*WS#<RxT8a8#3!+><;?9a5JW6JV~w@c09%Ca3e8go#Jmx>=P)n+R1DMq1sMp}&^{#5{~t{CClHQ-K|~s%yk;5->@G}NfM>0ok|Pa*m`D9<cL~z$#_s0e+R|9~E%7#!06}zkd&l65$KRG!s`(X3iy84$rQ&rUI8u(QyzNNLtO(I6vr0M3bRh^vtJ*#7{^kBOt_0I&fYqFVtKlShG2smhY&GZ;TCj#%h%Ga#sn6VS=(Sj3cU)>iS88I{*|5GH)Dk0uT4@BM3PgnF6bJ&`_15E5z?TP%Q42AK_<dIyne|@PAZdz!Cu46tshz>}ppV>R2k8Gw^N%rtp-K<`T~0)7K9pHF`ZdPgE3IzJ>?uGcR|Rg8TOe4G>BwI#TmM5#b0U!xdf}JtJGh|if5A;F`j066-{6n2z}p#T{)H*C+%vc$Qm{e7LLYJ5)ofN^pU?W83pa(y-hb!!<wdBGZjD0Eav7X(&Yh)u*)M=lP4PNdZPlQTf+#V>vCal~5f(cOd$E)tZau+^ApPk9c7(-|nuV+H*O#X3^v;^ylZT*h+cjo?YHrxe7(q^&MQ$<k6gi*K!%bS4=C(_hNpFJGIgtt4bp&{?6?FZsecgIJr3zKt5=<YhoXCU<wEieRUEY*;DD_ibmrhzT!!uf7l&arU5I7aSk#jzGhh)MZJZCu%)Pqg2p+iRwh?M6z!THVcHQb=&-2J>`fFZ5>rug&aZHk?A!Z}FqfiW3n@F^6gx}!%pTS4zr8JrrVYZu@s)}!Flx>|zZZ-Fh`YJ%N)c-XcUIvicX>>FHXu9y+xm}rTOiy4*7Z<n-b1o3)oLSH?ob{PgmJe5>~=+6kePD>?nlP6!cN?^5S0f|maVrIS{#OgC&htiAu;u@iK_f3s2e<nshd)Ek)oH8PoSy{v`slX2Q%25s+;IMt$Iz+4=hb&k)oKPEH1aOc&gHP4Lw<w_?&Sg^EGFE$Nm)lapTMs`G;DkRN8CV{t8T?8kTw$;A(s#7-g?cy<voO4}>zRoyg76fqNxlZ`f*2)}>#6TR^=SCDiTA6zspI4A$>7QgkNGu&G$5h6BR2++2Fr$WJrduaGakmS27LtPgP$34dz^RlKsEVwQ%`wH&G{+PJ&jS%Ocp?9fUGaiN;7!gt})Bdli{)<=JPb8aw3k_#OFTC{DCT6Yb99Vx2J$c7P9jsFWNO)D5a;EeGZK3^5bK$ksNg*i?vI*9|t?>91aa|K+T7Rh!1+G_9Gi=?9C2Tw&BYYDqwS-8Z*hoA0>J<V+JSQ4W)>l^M)M*DV-wfvCvEBSoAp0i@B3-gi=JU+~{gr^<t;eI|2XH;k?n~2}N$o5z+k%=DAy`Bnd@KBocj%nsxq-!7Mo;^Mp(354-bfw~r5_V_$fvVx-eH<x;!CW4JjjCn5#<aoS~tU{o@+F!&tNuE6N~gt^8h+)|1X)$m8*CYazSPUGv>8#)NKm3FVnhNLdpViB=fsNhM{FYGzTCmp-`wQkT3Q>kXOtI7CVzEPD4d5kF+6a3rLM5GV(JCh2#;Mv`he6F+;7X||nBUI)~O@KX9MwHzV?Vc^4PB;8QaLK%`R-bFa!{GJFGsp0DN^?4YJGB6>$d*?pZ|OQ?wql)H9yh_w+SSdTp_x_?Kj;6%oFu4UX_$(FJmKeyjX3PDUtbE?QJ%Mc1C<$>?wXnIFVw!g`QBvs9^S(np?&@OHxnq58v$TW_(!DYF3L55fGfPWd6#*(f46l(RaR%$(|h`E*ZSH0z?zIfID>Ii^A}c{6jS?#eQO0vv`IfWFnB2z>|lrKOi=s!)DQca$8vZlZ!cF0y9#5WW45)DN0|Qd0bzUn@eaZA8C?s-v7GJrIW>IPI}{9%+R5g>I&VoZL*JVB4+vK7kHCA=9j**z>?mXe0^L!1V0(wMST8@?;0}keoj2U`$~z~)@w`c3@KI-OIj;g?MuJQ2srry|g^x0o_pmzxk1V+@L)w-n;Q%{`yR&7GjT)#&-1m*<8nan3dPb{LA{6sX3Qtg`#gs<LDd}Q{$#Gv`RFAVABwMoaYl!tcxr649t$;CG_n&ci<`G(JHeD8SUi!}Qz#FdNS0dk4sJt^GtV*tU8z7i%)<||j`K**ku*vb!X2xDK-GcfuFG^E&Un`nP9Jr}9-b`J#@;I(QgVbc*ut+6u$;dCLK3x96(nzDfoj$<G3qzMT6vC{)CHM3|t@ITr#a5ze;LoB{D-2Xgmp7sz@N6Wi4t;Ukl{#Y?;i3I)r8a#%>*U<^bIb5dp2C35@nXRR5vtvu=gj--zd|k?<-q|B0l+klZ$fcK;gP_YZtvpASAF8~muk5Op0nCD+N;2NT*~^gKKflg{U7Oi-8@kE3FiV+s2e$8f;?a}KR$a7aP|P{WaR64CX@McdFN%u(MkV?3z?3nw2=YAtqKv@am9upBTLK8*RdH)<o}}quMSI61D;rA9hnc9E0~(ch7MrrjhjH)(zrZ^*y=evH`3(oNyOQaM+J1!i)F@SWRw-b+?l-G6>7HEn>_5u_{Xc7jV_<3c+w+LZZLwm3_lLkam@QLF%_VJ`a+NS%OZaw$o4sXWNH2|S}by9#$40a0f6=H)0A1x%65fEYC4>$BRX6f?DLb<C%AZ0>2s&JbwUft%U??Sc|VCknx;=)B0d)w?qOfyMhdh;-{p5D23B^!Q0+Bom;+x+enVs&HK9D=DUtQn)FVd-`!MqD%Uq6v1YbntvcVzE7=$-z!5G+=1bAi}-~gi!w{$+1piZ|02G9OcMy5&QHu=_XAL8&hw7Rf#jZ(c3JiOPVHGb*4zbEREUlb_ItNfj{y}*61^MsJrZ0RIK-X2X*ISlSuo%#9;EJukPu^5XEK-|IT@%phn)s@9QW1dIZG~YDYNhC4q_x1+?Wz}_xZ|y-auhZt~ps-L~gAU4TC^hwa%S3vAwK#(;-*HUxkzt%>xMCQ%>LcIYJp#VG^7p4j$nh^2d=AW~eZ&+r3ycF_o_%$?2D+y<eGm;WZfLZ$;>5O;*-uDHaLuiV5iwzTpqy5FxxrQ(CvK5o`EzBT8F0RP4}W;J68!gz>4vj;daWS(NNd(^oVO5cbX%NVs3{V|zU1FrIclDDf-OgaijaKTx!>!hPsv^%OvWV`$G`n&cNu%@WS~!OZ-TKR5IF7->11d6W(?0J6HJ5J;m7BSpp|Bc#Jg20!8NLvnSm5R>_Krpqdb}5fw+U8cTKNSUla!z2RxVHjLS;c;hR$4oS@PzyxJdF;=am=V}60vSMnM!?6d?UfNFWnrh#|@Es$BZ04YL$vo>{^>G2n)C{Cd7@k%>hpYXJIBa0xyCrv#rq{@0IXRHe#Cnrhe<{s<ZX+Abjf;FESv6?_0etdjm^r<&#ppSx*M`64^l)ZxIyi*nJNOkxUYR(eDw7fnnF}Gr;&Z_sTjkZLYAUw7Qf_EKd@9Si_z-`v9G^&XOZ`B{(+JhGso!xN+EikS^)|OOD3yEDnZ{qnSM4mbQVLbHzz`zd29|H87s&+DI?tDpJjHA1cy>mJve0GAq(xchzH28z_@Mj6BwE&*(y@jh-k`#l%W%%Q{oToU-jjLdiXP8U-#?aw4W$#?OFOhR2w$pWmeQYUZshHpQ1Oj#TqYnzoeBw+4EC-p%=+p*rLRok%_9>`Hl$IJ7>I6=Eg*>@Wn?34{EOOPYs8oeKt?+?TT!9h#bs-}{5lLjXecRS)IH}zd$CA7!|G?SfPWM+$_>`$<PF_e}H-NPmJ*WS^0O%_+{eN_h80WbAXZg?9?LR&X80_BofFTZe#U%Xj!?ywAny;eA>)UOnWU}MT>j2NXDbH2n=wE4zK)-h@+SkFF5<j1K#{n9hws#rsdsUPfi_EYO-aU)yu6K$tTAcs=(edM&acF+(b42wqj+gfJ4zPsCj`R#y<Y8i&k@^2RYD<|G?@z=g7XA1hqQAS=^b^5AaUzgc#fa`Wuk1VrNbiwK!yq_eKc6zcboe1J+P3HxAzOWe<)<*cM)0kPQI3uB!;+`cf((DTn}wGS0xhXrzGtreM@`f9UwJru9?g4P`RG5=pj2C+aO;!iIv(;ta(qZcZn$}afnj#~5mTRned4ltxyet^T5fyV%6{i=dBU821SZ<%`_SNv&bT$$=6AC2rcR!I)t;JtQZ_T&^*kAPCGn9)#RSG<ekO8#$ow<e!7q`dYINS5XfC&muh%ts>mkl@M@b)jrkhamBOXU0cm0d4h>43bff;njMCd&8tNCeR<AUc`PS5w+=a1nzoxWnG$6k!!q>az>-(cso_^RYLzPj~$1>>thE<%SI_YoqaMfA)#qV6kF8h?1Vf}ev~iEXD>{<NP@U`F0kkRLBo<qK<JS?D;Yq(kBFk#0MW^W#?1ED65T^pQDXp*j#S8q%vvgL&6!e1nD~XTn#QMtx03u+qr$BX`hZ4KHG1l#rK)M^BSMG>;G8S6W&_s*3S65U;~gxPoGLB^}3#q-a;tKhVN2gyIXInRf3w&VHXP<gUR8$H#bax=u9jDb={1O^i-y+;+`R6PS*n;V?T!s#ko2$e_g?gxZqxOohMPhQsT${t6Qt{Xc;Jg&+4}%Cq{!1R@Ah6H$#gpDU9E9~wI86Dbu~b=Qh&<-<<`^BM8|`eYA{2y0ks1!dxx4JH?1iEl(RTLJEM!~}>>L}h{5O3m>W8$qyP-m4S8rF>A&%7{_&5#RAmK$qI9p$~MY*;KZ>u3&vwf;_WZ@bAadhslI%_o=?XQ86G9*BV|Y63;N7@o{PoqN=(pSPmS=e5t!bpH8t0B2E*+YNM1bNpaHH2a4ER&_&tJJ2h<+j=T5qhBXet`G}y1_@SCVkr))t=Ugj<aMjP^PV!&WxN+dLc|Wq?a4JxgTZPaP>PRS`j(834l#lbz>Xt+i!5WFRKKA3`3PGL9%EAo7x+t@Ue_3160KIF%C|3*>cXCvkQG*47S&$lFaegFA(EjVXOZJDUX{neS#2o*-MhaqfKEA~K{ro%Ph#CgOT9p;TobgBj7<mC~!6Nt?;&Qoss7yZ4X0*?Z4WKZ6B&E=Zz-zDqYAymIXQ)gzh$bKMky&N1^x+V|I=M*1V2OL_8kwnTcOOH|tZBzbvd|_A;oYrgP#TDK@V}qo9k`U$xoqK!h-y7rvWC~t$0)BEyAl1=HHYAu&xexA#ea?q<3rBY95Ka@w*JEvlG>l?0to_65{sjU<pD?eD2RmD55=thF(*8b;|i$nkCp+I)jt{oTmid<|6S`Wed1!rAT_}VJ{W@$6B4x<Ej1gk7jHaNpVeU?l!&N?9*DTc_tdAZ5tEo7A0e#|`Csp!5BEa1voXu^@xjg|+DIWjMH|fnuTvST2TTsJZ(O+mH`0TPn@1|mS36M?ud6g(jisJ7^?5)3-cG#>(RJtcfz}bnaE_R%$0dm<J>|U*!cEmkGcT8G<&?ZbAeMYYFcxbp!gK5MBTmA<eYm&@edLS*>eyTMfPZ^)5zL4-vZR0@0OC{dA08+o0R(1OAPyeH0|@{is5-Id=D#1QKS0n>ijiTtHft<GZi|a}3dJS=8m0>mq|6$(^dqYVKEs2z;_<P?q!hZye?FGt_Q?{7#_t!!JzeD=a+0_{_37+~9ILG&KFE2NeexOkS{vTUn=@-{MUM5MpGsN7BkD<M&+&mc=nZtu2ON|T1dStNr}=>EBve1z<jH?O5{p6k|A-y&FT`F&FcI3w83nY_pjj*9fiw=ab9d1ixjxN7tx-O41yVY?rJDM{q_xm`qMyl+Z5jEhI?~3XgrE`s>w-T^VDhYWmWZfEhV5BnD+o`Md1){-dhX977A1IQ4Q$E}J>v5ca38N4`{O{~#%v%#6TSFj6bS#paqT^$$a_4F+_E;P0x0;BIhMxG+T=Vs5j_JAebi*-7@z5R=p5oRYcx0<J?OH$KG`$gX*1$kb1bfLXD{Q`7HP7xPvVEPv5cU^y>V@k&WDJe0l%cTM&H~KQbH@*6sM9k%(GDf{Ur;u1fAKKwQ!1Jf0XBQ?*sQ>L~UUI2G%zuP52u%aVSf3XAK;H5)nP4`v6x$9KtI_dM;mNKn3&6cu1My?}riMkS6E%(|#_2f~FqO-M$CSNXLjM2=5G0Iq0G_ka6L+H92k?kE2i5(1Q@wu#-GuA9i?HnmudaMzt1)2%lV)d*N#Mu2w`#4O$OTaL|$p`OanJj&ZlNYpQ7vYVt1m=umeiU!(MiYslj88nr=pjINor3w4WXS2dRAtFbg*jisJ7>KSSvE2hcaDp{jOg4FrE1F_<Vzg^&iU!KnxQ4J2nfM4t&a&&4vjGzMqms-@Azv+c563ytF@IBdlW{3EL3*FR3iSN1AF4unIJ^pZwdeMo1=E%8PVRB~h6~<mULMQjM7@>2=WSaOZC>^}k^~|O5YMrHze`%(p&rZikagj=Nk6bIXf9vBTV&Qa>l$Pj4rH_B&LO9KIagF%OT48^Du0Fx<z0%s2H_t-k&9i0=?gJuo{BLuO_aGBpevNCi<QhSx@oFsfS7Q%{h-xkRRIPGFg@~SU9{1H);tWbqsllvwNsd;;^?Bd9uXHzxDNkDRxmwB%>A6~#<ad-u3DR5ZBTnx_nxR88=((K|;+$tSbz`2c70wKDCO4xOa!-9Vj92nmJFx~ONqXUoDXn&Ju!b_CrdH$&1->q=sEOmq*WTNeoV<c}&B@lul=b~;)cVvFJM{~-jjcarlX9zGc-o}rmQ>ax)7Guj$2)71Vrnr-DocB04VFT!w?jQhF_EbC&}ZXmVd`X!S1Ie~)jH)1|4SMhJ(rsjN1W6Uhwv+4Jr8*YPMMd}JHT~%ZXZfGJtMnD^q5-6t#OPl{<JmVbFHZDun($X#|Cz6csCiuK+|@6#B_q?H@DXky%g6lx)9g6o9opWBT;WDUWGJH&}B**dFLLbk1q^PP{@dDYy}TZ9Ldj%{aiDHCG3M<yJ~~H(ursvxIgH{G6p@^Fa1c>=#kS`U*@yR5)nP4B;Hr!y34DLpoD6$Dg83+lZ?SjP)!M$PA-S7asu2XB6@E!zQE|R@4(`j^wMVdxQM9bj+UAyJP4GCXtiiHxQ3deAFff9U<uYRYOtUv5m62A5OIyI4o10N(fa85@ytjiQo>ZKF`ib-5-eiYxCh*e@%D&2Cg-}+=cfNHzg?yBYABVPHI~YW+BkIlPwXE{<K%8~ZzttJ^W=4G?Y3)&vUgt%JcxCS<6i1V&yV8`;>^rQj-X%sT$<=G{AjNRSrB3^Rm4kO+6I3=q+4(nDabKZ<8h-}2R*m;c3AI<x+iO!{I{dV6zqh&Or;=Qs!<yp3!LXKl7PiC#Xp5%(S0p<wA5TKLno|5JmC@%c?p9-G(CLj@<Fek;kDBMz&rhYc@Tqse*5@1PBlGqmH^R&ye@f_Os~?z*9Q!|1mf{TdCiLJP}IbPDKn`4E`|A0)igSENCOA?Sh0aac(BoA<5Uu&nSpcMQtzq6cby|xED_N&mWYge2A!3)!4eUr8Bk(&p}EFVdo`Bot1Xs@s74%=aP-ZfT+cOY2JS*!Lo23N9Md<Ih=}s+;l3Joq-0HV<o}MxhWA1C0e?|iu`4R|nYE!35j{h#GdgpPcz-qSZF@EDdCl5k?|irB%(w<gl}bzzMUAW3uf`o&uf{!?uSO4n&*xiTPhMh4zJ_bu+Zr|UnBMb8^u(D=56<f1!6xabmzk{|HMc?-@5DMY)OxObhH&!We0rB!SoRN*n-S-SpaUnhpY=6Lv%MNh@IJDJ(k!n=FX(2CB}5`oTY86xo&g^_^*pt{G;vD5<z2~ca58US4}15(2V}|L8S-uvpAX5Hv@EUjeKr+{Yt*~at@fp)L#Q!r)oNHZTN&Dv7B;R%1Xi!tKs(&hr=^#-m^_mwKs$WDx_m|4v7gUS!vl1wyc+fH^A1_+@0mQuXW!}JDRvUg7O9tdmpYl6wkvy}61{<_EqemaEDZ5xW){wL*1_C*l6SwlF5^u{r9C23Qdj$+)rzvx^UC*CCZoz{OK0uMB-FwGJD)+j`BYjspI7Iu#)o(LxAqo)Km7SEf4b~if4#8JO+=>zu(v!Z(XQ~<<|fY&d{jbQ&t;35F~c7E65@uW@`qY|1j_p+{N8ojcVjEH9&dy}MDNXy<|F>ZU-#nFt4b?sQ^zYjT5+G86=!EEktU=@(R)nifiBh0NTKra9dZ2q@KTnq{OsnIKC+xVDuL%U<vqDXL~;aa<H@}55l<c@L9Ts^R=A#vF2e8Yg+0u8#_>4%lH_dI03%y7+bChRvJV@!gU|ilsAx%=%1_2$uU4^|ODAfkGrR%m0@v`rJpuGLnE+L0kEhoBMXjY>S=igfgRnR@;z`kbHI|5o@`J}y<W^Gx>n7rwMkrC^rGbUrUgDPpK3nz8g;d}fiTIi~O?l0BY9AJN3*5ZKpRQqaaTb3ybz%KWJMB`98hc<*{?gGsl#lN=@`rLb`l>!4Bz|HpnkRV42kNFtk6BNqh&xlhKAgil&?8d^N0UiqJ=cn$%Y;M?JV7LC;0YqGu?N`PX<vBo1aS~ijfZ~JeB!Lug4R8Ff*i7BbMW`W4^Fmd%`3%zuHC#mHzeZs*ox<hTHj@f+~t;hr$&uGf5g^H9vN|dtFnFUSxLbaHU7c^Tl>e2i1T|?|JDmj{Awa==#SbaYCNWGQ6q1%rzQW4IQJ=dmz*koYES+e5$zFpVsqD21D7wJ`EIA`xd-Gy?JZ)sg_vwvHrtM8u931kYWzJ0we(pqOS``s$Ksf#AWGC4(l7jVqP2ONthr#;YqF(AXKCE5!Gl-p;qg%7Iq~%2G@c1@4YTIiucA7a`m6Cgo2@k$;VstZQhl`=GrLI%tx@}cwex3k{DG!RL~H}V?~I=m%S=Q=LZSxh5{Vjk7uJ5tzE4<sKNnvM2hS_7IKg%NB-lUcGB5Q2kLLZ1B_ckMUn~((jgq>uM$dy0pR}TJ&P8j0AFOrAhT|_vCDx~TYDHRm@3GpElmHiGZLvfoN7(J@tmV<oXS@5EEINNOM2Kr_#aMLP;&F6R!y1}>&aAQ3A)*yA8^PzAr*V$=xQDzXpAUagBIlV0xvxU>j68;Q==?#YF<%X(F<uQN=%uI~@-0UYXAy@6TZ)TSf_97AQHhA2p$0v;#0Bf{9U*!K9Qt#K3;6pGdfq)AMknGLTS33B<GT;MPcew-8Fve-64$N6+ZB_Do^kJp_(ld>aSvT%e>-bz)!DE5Je(E#RiDJU@8%^+IG>v*#1GWFB{_te&oy}u<TLd`ocgnxBSTME(-Nl^ZtkUi^jsR+IAze<jdDw!CYs5D(vsGvdroR->SSqYTRe<jc$r13mCalqU!k+z+)<Owp#{>~@fRgpDAfinlMp?lWuh$;N3zu0tI@vISF6^hu1T-1S3{}ItPQpL_-38(#?kGg^ss-HoMz7v^7p_0{U6=Ut-A",
 "1|有": "c-n1P3$h$J2)j@xWx(IFq;mgjtR!&HB%4aTv@L(YAi$nqzkdB_KP~pO{<NPy)^Yp&5R9{%|AqCo=86Qp7iM!uP8@c2fj;^f0&Sg9V8onS-B*jk#_4SmJ2B?nvajAup!<AR59>#uMXW2wXMt^9+3lQK-LQLt=1@HT2CwSj*u3Oen<uzDCe4yyJJ9&yVQogOZhM(icAwm)z-X;&<``!Y1ZKVON5`@e3H8~#3v01fVsq@oXo;TKTHz+lpjBdf3{CUxwi7xKDpkCXHVX5$62sT;yfcT+G0&)Zdrj}c949Kw+Ykm}R}=Vj35qkX!ua=yDrR-CQ4EQF&MFB5R-q;VD)iD=hm@7ec(mP2L%|vIYU1lqYD63>$hM_}EMSSmuG3!kq6tNO{e`VKDWXxq#CAJ9_gk=3VLO`Ci)N9>^)nOd0cnD;OPH39KFixUDjbviS&^rOrbqUS)qKvvO1+R}6Z6)j-I}u(;`_+PYez2$n7(qi10jXMcac~I7j?(9+HQOLB8I0u=LVq?T0M3iB6dsV5PoN;*=I@Uw279Qk6H?MWsbn<JiUW}9*Q%Nv*)S$<SxXPud-5~Hsr54y=cOS>4{a4QNTo0D39#j)99Zx@|Bs|8}#2`SWEqE!`uZ9P?^hZlOYApV~R5yO|(#aPg78t2WCn(7?Sq;#&&GwAnO|>P3+7i5*SpCoac-_tzFAn@lmlUWys*d!0M@ar{dNF<F#~L+9C{N2m{YjtoJkm^O}{^aZDDp>8&(&h|2B8c%`lb2j~>XD!@rSQQpYV()gSqY9RQKo&Tgf@?lgkL*qHpQV6h1Qn+8Hx7R8WaG3Tp1XGb7X<g~oT9p)H&{X?1N-HuyO3mXXw;g!`0o^aV2X=K~_R1U`h9tIk8!wjUZ@bTN*V<I#YHNUXr3a&**j(2paYLg`Yn9ET?W5GtMC)&i#g&dKZ0&J`ef)^r!+N7C-1~LzVf#_Zg|T*l%JM3O2=k%~V*BJw9C?&8=Vr!Lc}10|Jyo6)JiCv}Ht<K_M|Vet_gp^Psv3h7vdt6h)=tI9u|5-IlqZ<U_{UeZ6#bZH1dd)OGMYbCnvhw0b~-Or>aA#pLDEyoccl0NQH#nTYo0q(DMO~iDbka;5_qKa)=<h5G!<c4zO@Q9gGAR%9@ow-!@Q5A<MzHKv6o6ruvO_;eG;k*1v3+_9Erg%^Q+Ved(YjxZ_CARv^6<8vH4yK5c+u-5P8iiyiP7B81G#H4DPk1dx=qeCw2p_u|Qa1wq}`!M<@obajm<V-vzF!+i-2~h20woi+ZocHm(zwZi)n9va%Vn9kO(S20s<(w(^MnR?H7*r*ahA{{$d3`ntC~YLhgXr=R!kcbSh$-R_MLMWM)tfUrMrl%gaqw0ADNT}&Hm-)#rXUtxmtUKJKoSq0B~d$qidCAvplD;@srg@PWXf}69z=QTPLiqJi-VzDePs{4E%;+_n)^Hy=OUSqlJlyu);!jNH-vtuJcT=XS`!s&0ceN|pZ4o}uMQtHlyy)uU&*>5E)qA;GzIBoJc^(JYwv`|G~p?D*hxCXDnW`z!9W9?wNX%)KqN)KCn%75tcAoo=<5iy{UY>q0BcU}<#!V;uG?}KHYld@>W_ia<z4Gi^rT;#9HjzIT((P_KpRtXil!N@}IQzTto;O89$KiMj@zekupO4PVy1c9u;WoNx$g)k1_eZR|#i{Q!XR{>e0Ofc8y1Qj~C^0e`ybV#C>(Vcm#P7B)i`@qBP(6cHVuO}4_d`0ML5!PdVMRWVyAwEgq|DYZ{?~AYPy4d~+hU*drQsFi9zV7l_ge7qAeFpLwrVGK$7mBoD|1G{>%JerT?O%PnLHkD<OAzQU(Ds4h@kd4RfAvhg@g$NxL#yF$s5hS+Z|VWZjU`h!?>!pV3r6_dK$d#MxsGG!=?}>T9onPG>*TPWCi__rg$+!jv-@-Ol>lz3yCx5nND5$!%IzzTd#X3EpA_6w7snLe)e;gK!!dEGG-V03gzR@6dQ*p<=;2xgR5K4}y}h05s)w1V<0jJMf3zq;V{9Q<t2Zc%vn8E)hc$G;Nj*4I4!}hc9;KAmZvCDC)j_(-$S`d@<P9dn&P4F!K=#Dmse!RY<n}b?>IGYOY||RhV6#Uzp)=E>yGA6D@VK4R*m@L#c+xz$tm98~L*_8Yu&OWq&z>$nykMd9)ELsVQv#d#o@{EIo$7HX?kI~$iV;z-mt6M3pP(0IID8*nZ~z5u#%6o`WRu^W&Gx{;GBE55(#Uv-%tuiPfYeCY_&y>RprA^!I=<*}|M3JA67>-Qkxe7?s15;wk}8Y*&TJy5a?ZR&AvJmq_>+iwsN!<mcwI<`W^V|;4jq^|;`TTzNKEa*)`{CYq*`3^u|>aDkJ1N`^0%Dt$q}+L+sJg)1SL)8qqmcja2~vw&Ylk(=R*B~=UmpI73dB5!bk%;Pq#}>$08~N0&oRw&#!0GXgb+9od&tM7Ucscd)!Vl*=p<dXnk@e9mE~z#>lZ&d#2B+8dTJ8e3Hj;&v<|tRz?c4D3YZzBT_4}ugWvNNV{qxT_UyVCk)I*Z>7Z`s8O^OVXOJuL#x^CiCG*M{}{2zdsGVP8X}b?`Q6zxc>vS&vy6$mc6+!P;C&1vbwG=HWRHg6?AEWLh-9yo4!ULF)^cc6njTpR4;AGsq%34^6-YwuQMTG>#-oQdXa)XlHOB)2>JfA7K^oGd3u%Vv%4L`<l+buK_eF+AS{8wk$dNmh#z9r2XXST((W7950_UpU#Dfq~lIIQ>pbp?Q(wKgH!50ZHo6rRsabGIyc_5@}p2=$mguT+r#`jSi0z$kh?2wExpcIcRjGmepMIBIrMn=Yf>H|`7w`_70^^=<+!a2ZGAoST&6J@hkb3W{;i8cFCc|qmjfMTGv^btj)aaOg(CU8raIH0(cnSMb*<BV!ssP*VacneM$)j1@>{B*G9WIh4M*jESMBTyYCkNy&a)m`^(G}gN9_3(nRi`Js}%*4u!JJaqkb|k5pDE3<?7~PwQ6p2iFIg`p$=M!(5bLw_grlvb?Oj89dQ+d+;pGgdHe@cUyWk6Dnf7kAjQhxvb59gs|8U",
 "1|求": "c-n1QZMGdL2;7jFBYwM<oa}!aQ&oWX=FR*_u2$QKfCcpX{rmT?`cFOA>Mix3X6IP@QwWaQ@A`>ZUp5@HZUMHocN4fEDZp-{`|E9;mEc`fuh)HBzP@H3o8TN{&H!icLo#Q#nXeCne1WaCle?c8psk%UZJv1D#tE69Q~n>=_h@rJu=P&xp5E>QUHQ?hj=*khjSI(UJ&#^*s5w^aJ9MwBooxi?9W_BbZW1{ctQDYzJzxXa1|YET#h7*6fLb*jag4q8b*%R~rm$(dJ2u){+f}^MhS;srMFw>Uc5ZsL-&R{-t1hY6cdfDQ+@~F3W88fA43m1@*6I1K`yW<4E4G#P#O(IELzN1H2y1VTwzkZ#5d0f@zQb_rDV4vmIhtZ=AtsMQ%T`y=?Qy~YZQUh};gq)y2Q!|m*N?cftSdV3GlyfB(Mzl$#uM|<K(N4&0i8<s^p8#2y(Ue1Z__vEHB8dAE-(g|W3gus{{vaeg<<cud{tdHFsy6Zv>8t0*lgCd1DBa&`|c`h>U_cwlzj+WV^!Z4zUvBFH??DZ?L#xQ&M0y$o!I22Sa<uBiCYI67^1@0kpN<ki(4<EctJ7r_?vqe+m!tS(+vS;^lV_@A_ZtY3=3fv=Bo_{cSMFPyl!GI2Y0_iul5a!ai7%%_Z8i0gt=qg&br!`*FS>s&MH;Tb0h>;scf5fHJuBO5Su%dK{O~VY``0_Y<NJybvE2Vef23#a8E}Vx$o_vVz%dwSiyCZbIq_vh|8F@3YuGiO{@?$uybG=N(;ln*yElltm2_X*j^`)N*|AWwJyi1<(r1slPjJ*`@vq4cE-)aBBB(w^<%p}>(R;ZQ^yPMJG8}yF~TbKh=38j?}DC)6!1+j6b!tMcIYH!$K+aKHg=0ZIS||w78NdbdB(&r1S)<VlraR}dwWt16CgpG({7w(TtoEzVk|*a+zw_vy^g$rl<MFFl{+}h;{FbD@Nf`UY6Un97gOLmJ8q^YQiAiXs@DOsd&=vfj_5siZuK~b+jT<6Iftu*xID3QJAHQt*NU)#w$ruQ$WR#~xDl=mJe{Pqkp%s1(qnjkRFgu`u?InuwW?0tKa|py!32I1moBoegt{5WNKVyPuG)h1M8uBuG<k<|Zt}k7n(?;i&cW4tTvFvH2T}Y)TwM{LG&;$0ZPj=i7CsiiMnd+3lPn|JKp-<*kr<ukwzM>_LGdaK3>BNyn?Y%fc`LZDb$4S0N7u}{WA5uzhx%;<n<8d)4Lcs5zjG`ue`a=vWZbAw2+rxA1^pm@2H2`EymQ4JhFc>pMuocrROu%Wb;iw#tG44ofB;+5vJ_g)!v%Zy^QtCLwo5=lsZpBhvJ1@0ZrypNBXiiR_h#G8(c4bG4D~`&)CILWY9Cd<Dmlb~S+4c$>0a<#1!FtI5=0oT<0xYLB$^RB#4L&8nz#Wb?qGn*ghCB<bW3y(j|cGZyt!88v!jg4Kv&wOBS1$=IN+D#E{vEEKfyF{LuOqew>1?D-xo}@wSBMIR+tO?1e-fpt)<Wx&>*MVcA~1?enqBxOIw22s3nR5!ov;q<;~5I44ZF;{^OnC6R#uEHBWoTj!TL{dZ%GdYTLp3=`kcHzq>HOPHU-ja+D++sGS*mp%PrV7joTkZB^JLYM|KQgqy8Py_p1Fy(Sc-6nwbQ=)6wj22ts?*ON?VV-&6SdJXSsL^k$1vJYBW@$?r7%VXSlgTsu<UY@d?3Vh$wUF!PytiL1yf;`!Ofem{cVLz!%>C4fto8Kp_>qh`d&bJoX!vfvu2$0aWFe4JxlW@|upS_@91Whxmsg|y>>lOLOgFQ`)yPpx-x4K##91T{=JuD%E$MfoXSF7~5KYgk3H7EC-mjQRX4L2+bl4Gwe4p4;oI^f7mc0H#`scP<Tcx}ELax$}ln`ZK#oeg%7zt_3R5?@h}J@_L!YSLEpjYv(SdZU-6gMm?}cfc!h26XH5dP{erm{2UMGp#o}1RNKAtvc%Mj#J63A`;gR?PJtwxRp#xNOS#U?Z$?=sF2Fy0?zkF7ah{cSEEG&2SmjTl0iTf58c=^J8r~Zb~Jba-0a=Zjn1O6;8EwZZ|~U(M6ZS_XGcqC*&w$4x*S{dlCYJHr0I*r-yN5shSOPVe9cg~?+ucdAc3JY(^<!-BEWW2wqvplRT{ccHGk{5!fbdG)<yW?Y)5Vu{V1wYfXiR6@vX<gt&w&ZMXZHNc4vX{i$n2mKo*d>MMitIAkxtZY*~JTNVkq;BYh+p@&pRKlOHDNL;o;guL1#&`1g=6=ItraR(v+_<ZzA}q<J5=w4u1O84a=SINE=;Z-|OyJovup3Ye<($Bjo#A|mA6_OemaCoqHJFUQ#)M;jq)W%38}!L#3;m~J?H;!WmwE71Vd868m1Gyv<Nu2#Q;);v?$7OUvH&Z7#fT>7w8A<>>pWinP)*vTGIP@$?10I5)<e3ZPOln=94Z;rrH@951UiPbOu{-kG=ko~0<#@EjbgmRe?>1f>#-3UuZ=ckz1(`HC8?|c5@KeFR9|JmI$6H?<%u0}?@Apz&j@0tymCzgr|;VtzqIF+GliIF#Cz~~_qJS?%OQ{TzSovO&vUzIDsD?fdGfb3rR(xb?2FC1r&j@aIZL3Y2s4}7;WE9cij`_htMrp!M9tn^;bZ-XYfd)eDRBANpD=S3RP-Fwfpd)$Sud<wg_@9!@H&(a4X1PL121o?5NWR?1#mAlUIQ|3gfvY)#nSU}rAfA6vi1)Z|>JIg3M)+krMtynFLCj4NG!Nm#!olj^#5Ojg{OVdr#=+vBn68S9zh-SA4(F{dX!Br~WqiclcIqMt|$(f!FNf`yTDkRO^9aqn*SJz|3%r17gkb8Xwc|v>!nL=D<!#kA3qv76hL`2Uh6DR6BR}%4=-f1~o7$M=|GIECY4yhRbXh^uMz!~^AHREW%+2V+Z-aGN0&Ii2VU6%q{E&hDG{h*ne2aWjLXIeSlGvatpSrh*kChNA`f0Q6Z&vu+vT7&jw`R%h=9Pt^nCgL;rm6_OdO+hO~&lLsil7#q-t2W<tDfBDf)qC_7k(dqlpU?OXJRSbiXg>eZTlAV{iVjAJTNm<B!I(+`{9h3Nm?^R}0-}PEeKv|mKIaT60tF(T`3$-YNKyC4`wpHd{^=U6Bv$gdPQ=mbIinQh6_Xz%PjY=`MSJ=Vv-*BZy5Ra+$Fr_yU_nQGhLuPRrktQ>nn@S<53C9)ve}|$i-?|a1e>YG0^JuqcPkO^)LdF~M43M0sGXcG;Y8#IYJJ}f8WV{bZ?NTzjxPGDi7a8f;PO9~6eR(awtV2a70&iEJWcIx;G*$n*s9aOegqofycsv!IYS!MySk{tX%_Li+&4ZZ<A}TLbf(-ZDVHHg9d(LL3c<7M!HN<8Y@(Ae+!%J_UG|Y7$Dn2KZVzLI_+lvQn)bNtera`mb2d5Rg;$7kG%aV)SF07q!Y41a69`7*=8U6p-V7t0E@n8nB<bYB2N97VM`OMjSB*Er2v;L#7>$;*Md^IE=^5}rt$hcKM$H-NiL2#VQ4|rMwSwSRsntonMU`BGSgaCjG0hZJf`mw(5`uS%u1q5v_z;(eYeuY{G35Ic?(+DALbYeZ=8ZyKDn~**1MnTbE0r2U0`IxZPEF}xmq{IZN|6NSErk+f@-K%<|KI=;gP(?q=*(0d!GHvIIRq`j;ZE+jE&Pn$bYFZla@KHK+`Oi01OH<Lq)FN=pjxpoL_wgM1weS<VTGINqI{cE9Pt@WVmO0tv5)M{II3@k5sK)Taa7NHCY*?#L1v|-o61UcF)mtbrt9VtQeG=6pMf%~H@72si&o+TE2Lq$g2v@T8H^-LWA`+WOyUM&wQzIR=p$APH+)OPXYS=5GsHE5Sxkegf%~9v=Wq8R7!v7l)9gr~;6zofMv^1vIV+MAVMsH7wu(R3iG@QI_4q!jF$3R1wge&_L$<c@_qj$q#t}@Pv%?V)UWi-3mC9DQjhOim&@Q@uJX$Sc1wyN+MCL*9fEu7u1CNOmIqXH<G}s@7n^5o_Dl?^VR1+u_Q~{#o<B-Dei?YCnOKZ6sfAJ;_0QnTH8g&+Mr2fpn-yTC0u&8Bw41w|#ph>W=Q1WhN)hc@;%s{(hU3k*qcR7+Ij<~~Ii-4Y@k8I@V%4%528B4Izc^@(*T47c-a=D;kaIdQY9iWM&?db`HJS!Xl%7v99$aPUvW#xq1&zwx|s4)!;GjqtGf)jW;Y>QN{ypAC#U+Eu752!xtz~7i@2tU*NH&l~C*EM5_tg$u5(Ji;fO(dX+uB7>xd;)jUT3~$6<ipMAR5IZ2^&x*x4AFz&!J`9`gZ_jqIuPPBP!G)DUnd)k>~tZPghd>AnV7j*1Wjrcok}lILd`LJb7L&5C_e*Z%PDgd*wK%S<NFZLScfTwxJ41~v$p9zq^WKU$+kWe+ZX>*NLe05h1b}Ha$9;4g%^e|XlkId@IlS0gN2nBRV>Sz&im)jpML>CYti2",
 "1|江": "c-m!IYt|&U3foX82mJP0a<czzTuFetC-+CsXJnTPgLt^+pMU=O%l_^@`dlCTdo<st{re%<jt`px%}0T=pS}tDY^^8Qea%MDwzZL<k24)$zjKb6ptWgyQ9sR2f`0othv3?GtOU>LmoMtGd#jaatv(3$z3N4N_U)ZuYi;k^(@&>L-S%x>Ag~Lt-2t6Sr9B!|YKMm}<#9@_+&>2CHilL%nk&K4S3ExNH7_gir2^0JTDg|B9V_joo^AK(Q+vAiTb8$eM!aY~%h%c4x;RvV7wU(e6UHfU&8|HUOq(io$@gv7;i#=e_t?Ysn6kOw+j6(=eO#IRx}}1>+1zsDoO3<!Y?mK?6zu(2`1aVI>Bc_JIePqBAGHz&Fs+0_W%9nEWEZpgErs@3A{N*=-+MsTzJh|!i=e7ofamW1Kp0XC23po3g<8;hm20^!xqfZdDM5jKB2-+4v%hUD8y}taV)TR2=F>+$YZtWnFX-06Hi6hWHFs})Cn-mH!kfpI`&w&-fdP6NES^RFIc|g=*-<M8Sii!#<EAmZ8=NKZK(%@~c@v<Of!*fF#}N>5?l#Qs{V%qCMl>R<dti8Ul52h742i8~$}WiSz6&E4#UR8@?zgvX?YDPVAk!#_L_JF;B(&jou?H^+=+ePSsNC!#u7XZDPhksh3yQ%JiQSoO8q>G17cju?49I<1Zg<2Q9veJXin{PeaG`?>cH<15{OH@EbA-?s`Rqkh$!{>;37ZV>ZG<x>j2#%r(Y4Ner!J%I)<lF$pC-0Uc^QFUyd15~7Rdn`<T_s~5*ta7>x`M}m#aVN_YaJ$jbwvFotWLB^tbnJaSq?5%N_{Uz{=lE#`wkl3?`fn8~qo&q_jXow!i76dBB6nm*80XX@V63H&RPaN0GDw7j2Q?9H=Eq;om)JzQER;iS^c3Y>8mY^K^!Hfnz2~`W+{**={c6Y%bjUCc&n`zM+ucqK*nkfG@^SCxOR#X1CO6?=$k`V^}ik+>?hyMsQEpf{^o*3BRr4!0us9ziXc&RqokAwVNPbe@=kdKIu1<+Wrc%Cxy@e4C#&<chbLODvJr+HghG)Qoej4d3k|1v_v@@^>k<M7sv{o@40&hJGkRh2nG+398J}c-$V8N(<{ib|A%hYo<#3Fe{>*1U;6^ThLK<`tDfj<WK^Nb>n+l?Y{!kN+t^qhC<{^Tpe!DCKI`=`Z4`<iE44tP+93l(IXm+%ny$!Me<;S}{W=z$;slC<eqUpUo=29kyCOo>@;JQoQS|}oYF}8Z1v=UKRVU=AK|;5!XNKq^qs?1hW<X5DzGyFcdmZOwGLiAV)eI>15Q<P})i^PFgYI~5e{aJ%JY&fGo#IZ5xBWV3K*<{c^EFP?{Ah-rCy<s$CZ(2XE>NW32m~|@;~8gp5|8zvIzmV8A&LU>H5o`05yF_X>SdfIQRq*P4h_&V$6A!fYKFFrIPh=Vgl!|eApNfMx*^&>!tu+Ie%N9p_4c>NLU{_Jg91ffbn?wI4X?dllcsX?`qn~Q8=1}EzdFP^D-sH*-R|oLxg`8PZ!0sbGDEA}6>Dz<yZ?5SxQyK7-fW|G*fZ0tuja*^><Y!+D6@a5mp~6AP?QgJuw{~U9pPF*fx5cJ&7hc;iVZcHfs!PJsz-{J&R4o(C~SoKw}D0$L?sTCS>mBLm-3cXV2?WGq}3>pEt<e@yF033MMsb1nxGo|K(VrxqR@|A`_oxpHIvc4ej9T%L_M;_ea&d}H-Tnnk}2&*W;tV3@F3_B2|}^gDApj3BG6FWSAX}Rn};wNx$aZdDWG2M{qAGg5SuNlHWvjPH!gyx<S#3D_WV{YiA<N^E9(N|UZftYAQ~?2ZRdfw=f<@Sm#a$RP@>0861nGf*kh}kY`@pw$kw_&p8mGPF=Hi5-vjePw|IAW;8cf>Kf}J@jnhzz_nvuTAz%0hBWRWEkmP!pRTwh6zq?yDhK4j(9O-s+H-#fk|N1hn5h$cT_uZ-1&^K*bj?DfTk+Qv#>q7U)X4Bb!m2a7-KjQK?W7lO8{J!=s;K<hkLAhc*I>P9=e;J1xR@|!W$Ce;mQ@6_ERORB{qkEdMLR3EE?M+*bc1|4}HE4-gY(Wadaqozg<CHPk4aMWQdsJkguhGeoq}R)Oc}X;t$Zs;$9o|--&A*X3MzH#sgNaa|3GBdhmHCn3^)bcnH>i;1EKH1i`92olmaZF@^P2cA5gtAtc&2o(ix_T8-y8S6E@HcCLM0nBT~1s#yvnRyhC@<p=jGMBc{Y0m105f{AuJp1$aL)TRW7={{CkG(s3=@k%@Vpu3toRS8W#4OWFPy!E%Wn=^DgyXKH|#b{ABbm(0@?9Ke$<aqPgH{ak(KP>Es-DMO*kmAA_G!(rBdQXsgjXVda#>9VQX2v|Q<uIO<Po91-Djh*`uaeoebH?7*K^Ht31U(Zp(;3DSlXdg9HS&$)JKA3Ylq;zo0-YgnJp(I2rN_mw35$0ur?^q@X*283j+zIAq3!{q`bU7Se=;9p3z0Wv36b#9Ed^~0|x%|pWLaa#hK5BHC9CQN~5QBUA1h!;~88COT+5y=8r3kFqIqC>zXf-v!o(dD!rgUUP`7vf>=NED3;8U_3;C+Pn-0eSSCppH5_{>B>Q^VV{RQ(yr{ANWrv!x6C=FEP|h)<+uk0beO;fu5g0LK=J-excX-#JsGJRErM%<FY0G#R#iKWQ}07l%_^RGzY2k+1Q282+<r@VNc!X9Icq<#Y5q+o2zj8Tp!H`w~5o+`go!dPZtuhm{yCG!f67v6&meT(&RHj<Wk_98k}-B=T#=<coATVF5nuP-xgLEmFSou&)6prNm@k@$+H}JdlH@KPr}IUNf@Dmro<7-N=X>mE~#k;BANqkj0v%XBb!gc2#rrk7+HT3M%JE$k$Fi?_$P|CaHF2$nUTe}Byq73k;HfPl(@<-&oDAqa6Uc_MD)*;7;p$X&$vSDgdg!H*gft*&d`C)UA?t%&Ff9VIUmnKgTtTr#;Ac8TpygKeGmsCK9~-otDK-Yqom=|0`7{xT&@?OCZSn@x^w^{0s*6sj)+!7v3j+55oEDdHi3>R-+nYAqO<edkWNU%dr4<~v|86{;b?v1bG=3=F)5+r(Q1`1;TQHekx?zwl>}X>@yO$kRF^i9%H!F35YgV8<FD0OsJ$+NxZLjjQGq*#zaM=BIsT!<Au=}7zB*?leI!g3BSN0Tp#>Zw+7OJYatJj@8lu*rZ0YM6{$d9W5vwQ-D~G6UQ7REcXj1W`;)q#fY1J4M4N5uy!Us2!PyC-mjMkGlnk69!*~S9V91bmHzBwXZbJm~KKB0-+h7ck5V@fc8mI^|#ndg}wRaKmeQZ2``GBs=tM<|v6A(BKU{6+9+2%=z($|fKbMsWy#!7vREp^sPx2uu@oz#L5IdjlYFOf&&sFd^Q7?T|FYENG|h4y3|_zN&z2kTgWnCm-ZO5Us_K9)fSV1F}0N<SZm}NE%`mEsyd%5;rCmbpRP4X$TUK8ar(QLnxe48quSv|K$+8_Mjh>&=7xTOO(Nwf$yxtEV5Z;dsJB!@F;ryNpKyJkdTeMb6(P9Wfr12u418y0)<guC9!OBwQfx+ohqcS?653F+qAPlrNjdC=GZ7PP3khuc3JcKKThFHs5>$gdk7ZANH|OrRuWe!Df&x~EhP%nnM1aOF=Tdy6#c=6HB3WhgcvfJb5rg2VIhkU`LK#b?0jyFz@-=<al`;_jR9O71NJcB1{v_ddzFYkJqC>(PS3Q9T-%BfO|Jd--~RzMl8TD",
 "1|江苏省姜堰中学": "c-nQnY1ZYat}WW36*;KEZ8_uizZ*}p5O(Cw_anZ5xv)(kgb<SWzyJHc{!i(%j^|hY>9w4v{=Xlw{_GxDduDIPSQ%phJEgZKtc|%gur<%_!s_as*sPBqEvxhaXhafN`{#N3)A_ny=X`{nQU*WU)|f-s8h!G0ZS2{FjdRXYxz_!@KG)zkdRdRlwXxbm?9}RS)Oki@UCyjiSb4ghU1c^ys6C+F_D-yi!s?ybUhG+wJ$1@`bnK-L-H&TmRx}b=i>|H4b}Pi9fw$Zqjn9tvb!(3aXq8&C*x0N|->qh+luG1`+EnU1Yj!^QtTGIhxlnABJ>4Vc^ohogda66_>^T;(80=+id0a=|wfWJx4_YwBIL|ax565fF5|0QQr*W*uoH4-0)Pgb5;)J5FiJjeMK3W<fG{(@=CWdCL(yBjNo<~Tu)zH(9pKQ&oYWe<|By!I4?8zoPr<&wy>m0x_KrAM&)f;=H*XsH{6Mdqd3*r;DgRWVw^pk`7fYLZN?m5hoAn?XfjT(5Gw8>WV8S^S9UC^3nq@1lsTePd5-=FeN?eYB~aEx9y!SYPa#D-Q@U?rwYb-}e_niJeTV1c{t=q!NI%VQgy>*(>A7N;3}V#*Vocu3#@sSBJ@DTAn-z!5zz@Cj0HemuTPFnY9~<*)CmclO>#6}Y2Q_0GQPah0BD7QHk2Imnw$uhErye3WOD<xc8u=4dfB)Jfy)QVq`NZG!ACgQM^}H5km8#!7qi^jfW|k4GKR;R4U>2GL@DJl<HgM>ojt{QrV6w^kblLD&S>5&;6tD)pyC>o2cee0-EsS906vVwQ{=N76L7=3<qCPU_m`xAkb;Mz9U@$9Q9~8(=Xtmsu6xM9@qf%(ZwZgCL&uvdE>UFDpH)udrArJg*P9w7}kzPwZON#wb}_$+NPDgDq6A9x*9)ovzT@$pvo1V^Fs_-VC0jHnv$@&6tm|BoK@by5%QcRo%n;bU#jJNATP=<iyOX0)ufMgIGQFc<^;`mmO4ArbZI;U0}>|kL1hy_N`HWd1UZ?KRw$S+gJq~CRl=V8_X{5<0&;UEOf;7c!oi9i5R9)v*7aN@9&6jE`P%2@R&97PrY#_gYM5Uv5uI#+3CUY^E>q}AiF(FU`&tX$#(*f#!MU(NjNL8)R~OHj0Mii<+a2SeEBl-AJL#hN)2qKx4VQEzb*#&nRnH9kC)N<bJugt<`z6<{u{irx&1Tm$o>VE<S)zYDZo+9h3h4jkhHM&6Pu$O3~cJ@Q*!DJEhuDeSOQcsYTks6Cov3|!FeoqM2EEmLuASdVV(W1DSx%`FVK~Ydf(3AV$Q`UXe2wh?>)8pw3ZJ;i1U(?V;DR)xVpf1B;K_PEU@L`>hFXU`E)<dl|Tyxnrp^bpP`aL$n{)l)g>v*dWGFlfMD5Yny+HDF7<wR4-EXju%P0ygw>oiT1$ZSWEQ)k0l*4)marhb%4f@Xrk-7=Ey~<c;}A`SJvE9FEA^ODa1{y&V$jY{3<{womo-$c#qumna&9zhV4?gQ3bN2wV<J^|$$H${eahqIXH(J%k?#0GF>tKJ^{!FDEgQQogrMb-h$jx~7DJjVRLm09_X)^dP63|SE?P!Irf5P!;*t0f>o?XHRHWqYqD~i^sEMHavUcCrAdo$3{puE_ss+aoyZ5w&6Jp82*u)GiUizE(E9HjVG%T%&|H8m5f1HEuG-HxrE5!#xBw2i7<=$tx-=bIZF^bHQpGgfPNKV5X>#d8$WEK_-@G%DQwXyZ@Cu=lY6bu<nbN-2e78Qa!2s<GjNNS6fE4dYhP*U6FL9wiwRYt+%uf!6!xN9oGa=rWqS&5j+-d^Wtqqxbb)6L#PZrqFI+VHA2IRI>1NYjZWrH^5tn<D1aoCX$*Ps19L@BFYw5YCv%FrVI!sL(3~roibMm|^}hxwipUgDbn2ViQ$0sIeToB5OWfW8ZRXHFwv%so)<jmz&(6n_HFGz;NP(2wJn#Pt0XZ^jJT)M>Z(Da1`r?Bx?-2R$|FKqarb4fLPwxP-`2Rbz(7$+(%zQF|f_8aEqVv3sWp7Si5<4kWOQTWA|Q4J_(^fSoET?*o-Xi%0-B|%ZYiGB(g%*tNLh+NfK-o-)J@H!OvDo5NJbeJdMRO+`iT)Bp$O;st<sjkW&4PUbLZ)U2Z+OyFyL>g<+q^O@0Ufmp6I(_wurspjU2(du$t%6LoADwdWjVnL9;a9BnX{)hjVly>oBcAGHnaspgJ*6mQjX9uM@Vxl=sCu?T`%%UJXu)ffE<0?8d+kCi}s&iVAaO=ENWv5Ev(h$PY^jI3UWIg3k2=R#m?2hkHVH3G|hEo6&)b{*Aaj-7kcSb*8w9t&l8vMxj47@&~vE|kiTT%Q`mN4{@FbG<Qzj7unHu8TpdLM*tA6;>@3Q9V9icP<R|kzy;>ajz+h+fQhJEL32fiIJ9uDH>_Y$m)Hl<$mLf1<4grU+iMsEg=?ArBI*Nvl%^@8W}-Ml9kv}b2%aX?1)XbW&-x%#`e)nfU3-08eC_1X06AhF(F@QPTu-W>zEo8PyU7^S726cq3f*%iAuF3mxZAbc2y4{)rdVnapCcRDoN$;I^D34X_jNkdg~7XmTkMr$DWc)%;=LFe=<0%{oRUyC6Wq8sQm@>02ZKXZmT*pUsbDbZaKI+m*f)PZtkbp3k?cxu?u@lD<kVxImpIZ<;qgIp89<j=3>!^RlykKU}BhTu1m~yt@>J((TvB!fu-RN1>qwR@;T2){fbquAz<B!)}Quh-8&~KfZ`<AP;d@YXqDnBmi3aFoto?ZynLXMUucO>C>0~6T*ZjAumrIlCK$Ud>3;&-ISW$LQ)6GB@>YnYD%iY$0qn){Kd3aNwbT4~F0lZE4j+SkdPe7#;B9lohD2CP3aVm$0&|;CvF#qN&yyTmicW#sdaq#P&6=l}ao$jXsJuyOc##)@5SyjAirRYqR|-1Xddxa<S=n1p2h%rUhme#zq=`vsAsxGQ?R!Q)sXB_aO%2*m2zo_3TWW-mol==Ep_G{AsBRHb;9Vffv=-qj(~rBodR8&_F1eA4#a~KZZlsp_GUh>@|D*Kcdj4<l-B+Fzv0HLd=oW(ab{#LwZiNA5K^-sT2LI%GA3#q{_to=*D_8@8%^u(P?z*?s3gke!Bi&MRf(v^_2ewGMl%I0Th9!{;bi>{wcZ!dgYxJunw2*UZ<)hez`?FL}Nc2h>eMh@3dp)Uqi2APTqmymz{|??mF{9-gi(TQP-DrCy!w`NKb<we)@8b8xjzeb?GZjj)8P;-|%K`SCVoR?!DP)5+wEnkg-OW0==x%RN_BgC;tf$>u{*~u9ovIq|btJ@(a<z$T?8U`vB%Nr#vn~Im9{%pSM!g!AMM;gaQ*e!*&vy3t$cYUsc7BqvLby%L#}Mrv^Q;u^M^1mVjGAMr`j06hy5ynsJRm>R972CKSthl3TKAwSD^>tdFG%U^xX<?!V&+h9K6!$ZOH1ck{MEuyBFYXuxny><qUYqPRYGe>qxeP*N(@<tlPtA*HFYxojrC)0MXYlN6;c-^CqNRZ2ZXAcP}kV{;1G~kr6ATuIVZ4?Vkst$5FW@t0^7X`3#xVB#on@Ttq$q$SgBRCvQTrJ{a)gu+ebpf5MDiW+H<NXrOXg>h270<>>D5Mpa)JVhB1&5TXu?fLB&#MR4uoLC0NlAky&^~?RYu^s@TT|PZw*iGPUwZ=5LIwWW|Qx**mAt)$+A!!KbA<r9qxDMO;?Wybq5l(!Bv{mquPj7ep20M=Yj<zmU4F4w6@+LK4u}cS;k&?!+!Dw|gO|6mhT=UIKfp>}an7J?LdgypA=)3XhKcl*I64O^`*8cs+DH!qz>%&220e9`Vv(10KPSE*svUuEabeLSFF*`s@g-`6~804j<d!EW96+dgIJ+O^(ztm3kD{*qhAfDzkfP(m#5=XjmCO2D|5)0eV?1Tx$}XUeI|Okf08t%DYx}N&0_Y@sikRUZ?Lurn3Z}6pmYO$U0i5A@>O!sa&traT$c-Tp*+;k6lSkad0?ObI4mO!TzBJYsg<t72BJ~y64-Rkg@jM|59-WX-<n6DMhuvjzeJrU@*4e367cb1nWqu$i1+|^58eZ<iQYTu0RM6Iq|k+Pl&7LCqXsOauY3s5uDjZ?D`V409apL%L|tG5Ukwx{3qD|W-C5B9668$3Q`@iyyO<3Rq=O6-#+r=J(dO^O<nxw?681i41uX)385kO4#KW{1;Wz_&$yZ*e7klZJm#r;X)9JVfh~`~By9^EIVo^Dr>YO~2d@fb**xg8UM-f7hmse;*nWBKIb?bStsV++?Iq%f8MUj|GIp0hu}7>@Q<6NaT(+^sRZ7Q^Vh;fZ^>mkfo~#gch&~IwuY@ksk3VDO3VDwsr+I1p=fsN=1h+`glK1$o*0<^@b!ct&8Rc0svE(p)c|vQg*8ufVwe-}_LCvMN`q$}=DYK@;^Zy6d+}9JV+ATqMR<^;I=03dlp*q0JIbzSBPk$zm7#zU%_}Hr15T-)xox{^lCnUgvt7-Pa074SY;&Glp%msn55%DR1uV=X=Rs<iod8!3CX*Hy6%&9Ips8S{P)cjD?R}%=<0@EMTp$);{R%&G|Mz>_hPx_G6v;t*l0x*w5<MC&><ZB8stoa2<NrP3giuiBP{FRUUq%yfUzLQ7G^%C*C`|H$45S!wpWqk`y?LbnN(8EPWSzT5>{P59|JH4v2hB4PDBg|9W=)*lG<cln}I;_#YMp=RJ^!01J1qv9G8;76+6Ur<3zO~!AzxZP8HYw$FLI}*trp7&`uvoMt(m})DzcT?6fegC-nlZ@{|C(DboBXT~{{wz%_!Th!2mAXoJUQ1%xR>8bB~<S|ZEvQJ9x{T@`g5OMv4Pn#+UTp#spe?ICcB4~B?q>!JIyAJ`f+gKl!3*`oj_3Zl-v^YN{aMq6EoRo++m24CqbN-7_2@g#-`5X6w`jFMKQCUtWr(24vj<5_VUkjJLwD3V96|gP@!JFOg2O*wx|R<-sTG<Ep-6$@R8tIO^=^DGe?>R08AUF5yV8kP++CzGy7l<)8Cm;KiJ%5FMmfHJX!BZvJS95=4n`~haZ0%l(r5f_M6+*98vCZgP`~j^BkE!YD>_~at-%2;-X43ONJEi*gi>`3V^v>UF#XtW=~sp<k1Q0jlG<x2$HNpO4tNTt!~UU;_7Lu2C!=#=+lSnz%ZsJVTmXJr<c0^Jc%?-vQAOu3vvO{em@%1tONL8j11T7F{(|)xfYxI;n<8?Zf<Cd!Mpm!PAA(UHISF3e#bTK`%*||$z@}V)ZGAFxiEx`wOV#>)g+B}w<I8G7qo=PUaG*Xp;+h-)^7S+J5AqOO3sC+aZ<gu-A~iwlLzUtpz#R?z*=l-Bcrf@R?67DTD1W%6_6bgx-pE3F>Ut&LaH!0^Of@&U`4-YeXbozbX(cmAQTd;qYtitwX9^C{scI3eg|KyyBn-c0#l3etNu<;^>SNpHK`ULIAT_aI^sRHrE96#23We*{Sfu$(D2RzVM4Y)-tM5D*Uo1{u_*A2+*WPttO`z5i-jZZR6S@AAq0ApdBMLZ+XM7BMgu%ywfoani-h<lfddfE<cYO)Jhb;v=R+0}ka1vR15tEDZmMB7kk8uGq)uBG;Tt~4t7-p->RFRhbL;bM+J9gl1`=4vBh+}sJB~5(q~cSb#B@9y3(VMAF71UUHZH=rg(2qUGq6|F<nv9;EbA_?wS8Qd2c`^P`{M#hcgps9`>UJhc*JaLg2_wME-I-?^7&z#fstEOU}W=L^+q!AR};ESYkT;BH#P>_oxD>GmS@s@(stD_-^{P3p0?O51GVeYW{y&-=jUar-S)g+KKl;YP8HW**y_{+))2e4zd#8C(;y~s%|4ktvaI`Z(>*Mg*0YmS?C6pzLxS;XY#!S_$4qL^koKh>!fBMT<>O9^z5y-RVXIhj_E^MiGW5KyjrSE{U8m219s4o_f3NuouD@)?&Pl*yd^T<Qgq!SNb1zL0zKhu`cWF(mr`D5LS+YsTT9u3Fw5Hl-)Ld+*#=8WCWVy7h|16@`dykicoHSq=FB^z$s*X(3O(CFxn)0i?dXwC;kH1(*|9%v5iZN)9rGnQ&S)pdELxda*TjJ!kh8V9X46Ox^d}E%Ku02d_uIz#k)6si#7zL=c<EhIMv(K;6LK;YHU55FBcSJq6A;IP6evGZL>>kltV%GeRG;69jvzam*0XOwG+Lk#;9tKoe@rpxTMMjqa7bkLVL;6$g&r!^2D+g5l2?raC-PJ@3`>dMcy^RoiE+QyrtHBV#9&ac|?p6A`uNypElr@MHy}*1#&|eCD(#7QqffMWK<BTK~FE$-gu&6Ag(k-Hen0Jg>gWEr3ChX7OAOuKla%dgM3YM96?d{xcef(IxXwyoCplyICDp`3LU~nUePpzdEs%$ixV7-cy7>Z#*t3Y&7jo!Wb^W@WIdM_1H*zvbt4O*p5w_mxe7j96DxH&q|O(yhQvHycznIbTYJ`coIowmn<u-)4$1)AXg)m-wq!dT7YC-nC{gMYcxgDs7XdZSPLaoMO4bl2iT&y!%QkKZY)4}slEI@t{W8+@&Yd-sGduht?>y8wFG3+(jABba7}X=YGi+A3q6zc6@G$o6uXOO>5QtM$&7XzAe5c7Yw4%cT(xI7yE4z#f5^EfP7Rn<p>jDq2dDX-UcBiTV%st9n~9q(a+mma08R9^)u%dPfw!tn<`(f6tL8*~?-%WwlrmZNwa#F4F>cs>EzOD?;kB_Jk{2ViJ$aE7U)?JI99z)%ZLV<7ChwPC1@l#MI~S9`(uNwfc(q7i;~l`gpYIEFIds{HRXF8qA+><sQm?o$AtTtnKbT<KJ*h%9FA#mn)1R)C7F?j@O2+RY&v5kgo-F%T>QZpW{QZ57xTP?n-L1S{gE5uZO^f`Fqc8ATXcnC%eP4x|bZ$LbM#YT*A(aSd)(zmb|FFK4INH79=k#{Uz8A-OZx|%49bkiVU4&N}W>axG1xWkYlYy@8T}pLM1~C`dd1&p7#{HUsH@E6ezaVk;-q_N2A)KgyVgid$Et&vtR4}+y=85vc-r-4<9D<v?(aL3FiAeS73gf@3W9oUNvQp#YyaAkD3sb7R7!EUe05sTw))Od%mY7Y)O%u0*E|dLy&%Y3NJp~FX_{Sk%ae~=HtkbOnb+YG8m`;=i#2WW*`k}X+a*x*4MM`%Ft_)o^4*ss~>JDl|=1oLbj~dfsQdt>m?dE@^xOOKRmT2U3@XEy?kG{^wQGgr@R&qt-(ptc5T`@RNB|rbn4Ruob57L>pf>jOLazJE&LrAw93M(c!h7T4`aJJ=lC_MY<snGK^)Q9Xw2e8H2G+!U#P}5I4vNQG^hp`tixb-#Yul2*papDv$K4_e5EW3a{pcx+q?9?AUKP(aq#gmlj$-WR9}>oU1{CVo}Al<N4=-K@-98{0}~cM8+=#!%gTZ=*v~Pj;<1vrKj|)2UXB!kWbx3ZGh4N}j~afS3qEemiZ`Z;IZp=5KB>Wncbvx|HZPWmY4a+X$M(h)cKfoa+&yf3eNM~Em(nxp3#ERzz~y*c{!mkhN;>U5og_nuD#@8%m1DUrgtAQ}dA+~LvhB7})5-uGA<u&A2`*yrD%qNaZSIej=0ni-y4x38?^BX3*`5kcFNqf$dsm$cJXK#-Vvq<PKRt)3yw4P5+qyF>7L2M1+EPUf@K*9==L^TN*4kZOD|`4q9}^bR+L`tYyoXzt+thR&`(Q1#Io0kU|Hfh?sud?!aISIh5nXxG7I2iik@z1O<b(ZJEy}!d-&@;vJ$s-15A6Hw)k(jESm(d;!^e8nYTEiwy{GrJ-??1t*tXw<o?v{1X3<qn(fTT=k8Q27L)xhxPlImMW$fk0uekCuteVFMV0S6-*X4i(H66aR^GV))eUU2-KTNFI4?UHR+`1p@erM0a^2RN&4h!ySRogI5(vI=mMPl8vi+6!)^w_f^TqX|H+H;X`OBNb}P?2iC?W>8X_vD0jR?D4qXW!FuSM#K6c26rw$o~7$8q;}b_V3;9XG{Hp>3fEzrz!6je5wxw)2#tmo*{MGEvJg3`s48KlT2N<eOYe9=}cI*CDh#G1&6gh@Z4jL*gZR@!h1$nDQ(bzu%zA;Cj8RWtdTn0D?1DZYaj+EV43Jm93BgkO)~97bc{#~vnm}fBq2fR6Y)86iznraF}nP@3Ylz`4#q3D4hy7%YEQ9Nx1|N`NV#3-*n)Z;S<D-atG)p?RJS@tK1kag`n0DO5-}XA^=&hoV8#A;H|C8aMh#rc#uqEAyX|JEXKl;dhi3YzsWJMDt5=i1u~>A943GD@t*5a%w;snD*QPiH#U^sZQnS|AZC9rdAysAd{;@-QFceZFPbE9O9oY(K7mTI)KTV~%sTq%--5%GDfGY~Ta@E?fva^R$-G=rfThX2z5?vdEq1INp&T#DHRdp>lNecV1g{M>!JXp|PE_MnsUrC!&?u@n-EaMuGubz}RbezaIHr*4-u_(B~O_fVY@0q`_X48r}vl&GJ6=-XpTK58BQ~q)0ijcpgs%!5VXhL$X5~(~sbogK)4BOduTR;Y81z`xbmyT2Q8M21F&gm>DR`Dv`8+MK~gSg$^WT-})|D41f`bIe-jhz42@#-@ZJN%Sok6&_T4|`-^yHajBw=G&)OFA|yx=KKFBEp8qC#vV`c-CW+RBN<iA9u8au9z#P?esBvZWs4v!i!R=rny_$5VoI_G%H<gtRCIxME#zWjeCIK)8-k*SsvJ)hkI$IN2fcfbfbrt*+)<Fllm(EF9G~7bazPQb@}@X!&xi0)NAFyUN3U$Qp_rHi@xCOpRB?jP-$yU`{b_eV+y=F4Ay=e26>k+%xX{dq_Ljn*5xwZ9%QLcJa8s-2jIAg+9rqYAxr7%Pf8cYXp%teNiI{{zu%Ucn-Cz=R0LM6>XhRR8F`uv;me0p<WQ8C@L)M9dC<IlP*pC4q&AFP_qLP_HIJOeNOhz=URbJGY)n@#9#f)|<S3Sl_E6*^g6GMa+z>if#mSA{b-4PXFeSIASsy;}l9Iu@!(#n-xhLuj^kG5b8cbaCCp}dDcEh3u!2xDUcbFt923ECmmM!V74#8V(ZC3uI8=cTt$!@D|RdahP2f0)@!<9YXaQAd2)m+jARL5Eh39}pIS&sIt_BrDx_VD)lz~<HH8;|5YZfhrZW?%4u$&~lAy(iOwZJX`Pd(Fi-(zf@s)`lk~sc+91N}K>Y^%6dux~$^w&hGDCy!&jge0GrKU05Y4T2Zo+o6*uz;7%oWzafhXP6QLYu5hnqPM_tzGR48zE!v={q;CtwS@%)u1S$7!t9V|)aa^Igyb=&*iA~LeM_95OZ*Ulx(|bP6H^fTGrTyBm)OOE*$4uV>Xsj%c3|pV>HgjfY#Gshi+l*~o71#|;P(A^}zF^N7Ml~I2%E!A?do(ZH>9ZLu(jWiqW0XHwTznLE%-!qm-aB6HExtyrzAS1yew8-l)(a%3X%ddO(}EJ%1f6QF-tQTDzY%sijxuw}OpEGQ9@bf+4CYd5=r_jF$B?4S?_4%`EoZ}Zoc(Mje0WO}zS&z&rj_RQ%XZSVZ8eV_@NCQ7L+aGVYqS#cOWYJ;4pSJpT9WY@E@`e=qicxNE{7a1NmY2zw2UbB<WMvdd52A|cVH#Q2WRE&FNyK%en5?1wZ&eB%aVSs*eEegXi433Z~GeH1VO010<1CNP8oqB)F4OE;83^hkc^|jIy-_A`ndV)Zz#BtYEO-<4@(h%?C}f6JILGtC7P5BSCgIKwaJ`ju0$C;P-C**7nJm3n8EDYt=O~DIpLXE-K$!>wnL<M2BiG+**{W+cYMm)ef%I79Q$|oq%@AfUnc%C^0v|hLTYof>W#bCjw4oZ1}B|28nGC?s+g8?K1&RHGc=xF8l9;gZN-+hIykrJQ1|MqX0vWYzhq9ba<!4?UnnC|7?sYJU3ZP+&6U~9H+I#q0geXR4X(L%0o_*{W~GCSd~Ku}d(C=Za8=ti-Q(o6u{1Q5^2MdEdeKWX^*#0fqATt9Vz;XkqEvcWEa`X9xLBrh`^uu%`T8qt_4jQ2i$1w>gfJuHdeY(*g6ccK3Z!RoO`K5dGadfZ!A|}?J~K+w8;)f6kyb{Yx#r(GBg<M1h^RhxFQ?@sPn~COBqSl_!O?$!cV}{SbpHm^qNU>CGCy>8UCA{6qymHB>^pnUmQ(ffaR;z04l-bnVNnReJ}IA06SdVY+lz@IopVgc^&}U#F-Si1?QP|Mfp_08J*ZBizu0ojvH(j`e}@gao_^`EbB|7Nl@w<?B9o1;y8LBfukQv6`V_CF{nj-VC)j1xrjK{W*>zYRc_Ezjm!gS0W9YQ~FE9iWg_hy2!r<fc+@3z?1Y`TDb8g$A|G82Ow`S6@k|9w%X84=2FY~owRC;R?+dAm&G%qul(M5)}7dlf>)R|y~yW|_$U%$^PO&0lVsVi;%OlE2Wv~L}`4*s<6ugi69XEHK4Bbl`$n+&M7#sx*!W4@&x0WiExuqcA`$dDEKveli4Yj{CBjDP5&AsB-mu4QC@r)`?gR>=9VdaHfyiVOX9LBCv<w$!qAb8KD3zHn?NaI)M?!O%f=hVA59Thdsre`Z91DtLaaDIA$rHfm|uLy<qJs=U2XuN}un{e7KBzDrkmk2gMOy$0{?GrILgIcy9&k@Zh2`ZnI(G@~`@=ndyqs=*ED`BencQBo`Qm9fi8pQU#9VnspAzDDPNUbDS>mIZ7b$0J)aC(84rA;z-8;SbL(nx38rN^S7!v@)&_z*Ixl%b}`|e5L)8RT02cY(_2RrcKbCqoy$_!3;T;fgc1aGEfK_iWwr%aTNagP+I(+lyC^1r+%ZW{{^P`q~2+D^8+J*3(8hwq&bmVr05Y+>|D@O^)meGkd`|A(D55bV`^m?FM|ugr#Liry%N_`?M8REF$9Z_Ctv`dW0`SP2E)$?#MG;bn2m$v1k<8C_fUMiC~785&y!<6skhD@7{5Jagf_6wW-U_@K0ad71^X+gF-~5SLt(pBZ@K(^+jzs;=Xnc3208lp_Om@rhbeF)&l(*V417Zr0HdpvwE8Ev8|OwSduzGVS`K=eoalQx5@JhFjz2VPUvgiZc31&eeY(>=GVU&;?(JCn#$rfhCVfp(0iF!FLtSWs|BgvU5Hajz-hSEX%0O@Rl_B9=sEAq5x=dnUam$C+f8^mHkB(=q6pc1x(#t6S_V312^hl&wwy%%K`Mk1c2*rbQU4z(&*dL(W4qnhi%W+^Q{qH=*tLt5(PwGx9zMce=?J39FBF;1G_RHO(R_n5C^Hg1Vg!h{3U*L|-p(0jBD^`x=@tIV~lXrrSC>a9S&hg#pSW;3!L$KSLblW+QZMVUE`RulKEFy{#w)dWw4AVe$zq5DW5UQ}TzoaRNpwMLZ4zSk1;O28(I?AZGue`K)2rv6N9nk}X;9Y-zZzO^d+KRS}mIBlIsFQ6wPn2tr_9rVVy4p2prtFp9vMVl(6Q5ftYjabv{snuQ<_SFZV#{+)q24?8`Ki^+Z~&dulBl)hJ)_(bw65=l8*&Anbbr0Oj0MN9`B%(^KXl@g#_y|0StrfaM;--ne!@-A>V}>=lP&SoUZ}n2e2QMO$^#LflYZ7ob=SCqxZ$9aXw6R8SB;f^4J2w9{`?i;ooMc9N7{axXD0gY)??|j%rrjA`j|mu{7*ORds)F(kbKc=2k{3sF)Ks0|0g=`28ZZqj(!n+_Lg<iD8?rUe&mtx(pnvv;FsD9gB`MAYQN4!QyzO4aT@iM)F+L#TcR1-<+?ZneW~fHzbZDMRshFCt!2wL4F2r9yi>BNSC24OE}fNOSmkgzHXKonK95y5W9JeCtDR?>^nzGsqW9qF29f$hgQ%j}I~?YSpsRHSP@1wX>*{vRUTpU;;JRcJ-DSBCY;;caWYmw3#E0-Md5J;M;TlmNx?I;Czg8tL`vRCok^Qmr%3t;Be>EZ9B(6igQ0wsSME`)-qVo@Jy7Po6)wO?U&zIVuojML0?>VwX!R-sKL4Tt_KlT~>L)V>?u>gZ6{D#re#kQtS9%x8?c1<o;nbv<sGQ0YbkYTN3-_;DX2~?uIo^L6k2UQlIZxr7tBGgAxH9Z!HUL9bmUaqQ@?{;gE^CRo<+HU6NxxPxolGkvcYZTMMo5ww}8^Nu7Hnel<wF9L`o<TkH-(!}i5bv1lh;rAz$m3&${!$Xp-(EWOar<4YX}T<v#F7s6oQP@vp1wAm^(hrF2-jsB4j`Xvg<NQKM80#=LS>u+qQ24)HV#{ciq;@syUITwKM<f)HVTEAZKCvN`SZ~Qf<2aW9*UWAt9f~G`Amxs`VkS|TWbCj{H(Pv`YH*(Z~bqyeU$6(8~z*ZA35_=Hm&vke(!&x-#46UH;MjPDJT4Wh_!Y<Rjy~{xZ1wO=ti=fYU>J7*PpMXYGdY&N5NETo`cNk9bqrlHUNalBsVO3Ke=I<*WBqg2%wDHS~^+lX<N?b$v;5csv^hR(eAe$^Z2__n~UMQWSyFF-aL*SQ&Vh#WU4^_yIdhJb<p=x4+@Tm3oSiIwl4$=S$M^!WxjG_NJ`ql#GWZTH*N4*hNh-`cG94@&D;eniWrIuc+C*DW7!8QQAl5k+_wJfAEo@Bwo!&kYQN%^OdUI~QOhle<2H8ggbdzY^j&nZljXS=kG^M~Dx5UE?4PEGR5s)@b!N-mMqbs`^GYffv^PtS9e!?@hjqvuep&f2ZMWs`yT+9Q?3#Atm{AbP_~*;61y}B(?e43!VWdKmul-yAW>~;}IT#t;QMl8BSc(beHX5#i$(2gc^=XJ2k&CLV^`!!wxkOYt)+;#T$y&nuL;(}g+T^@v>pL-cDOA+|vEw6)$AuUQ13oV}Gv;-=8~_ZS{K)w3mC9ZRsd1&)8~qUR9PYZE`utjR#TlupuIb~!1vBp~c-PA@tTwqGqXbjWS8{hjFe7Bg49K-TPgauIRqkH==~Pm{og){b&+4KJ+}M~`%Xb}`>lObY@C@}t8lMBBCid%lM%ikpBl}0V+pjy{kY_1CUFY*Jup)?wqIK?+PWL@sXfS6LxI%J}6>Z4u)n8w!+3q&n1QsnDcE+ylf;Lp{X;%Pn9cv<6_T_?z>$~ZCN`Gs@s>MMwcD~WE$`ROnx`$wlry43?>mLR%Q>`=TH!$970?>KIUn%y>H^^p^>QjkPu@LxtXxY1iAi{R&a4N;cnf`hV2bE6`t0h}}@X5-g;`kc6{xyJqgNjem7*^tfX40*WdO?V9T$<pgl%S(c*C&th0U}_MbXVtG^2sY_(sKgf@v%=(?#^kvlUdb_zoic;#&XS72UyzVw#z3^$(u}|bn_ceDt_yy<)`NzC1cMVMKJa)aNO-4+=4ZcW3DClJb5N~V-5Ye;SBkBVoxf=>Sv#G6>K#xh9j6pu^AHM3%;Y)a5A4p(EkC}?dX327D_vMr@1HN{5}Trc(>6ZaM)|-h*JhAG2wQ_gF7eNU+29DbWBe}T`rj1??Lpqqf?H{z@D`5tPT!Ctja<@T2hi)p6$c)I^K=sL)D#bpQ*|Io(y|Y`@34gDn}(7F1j?BH?&sAfg%=jPqwrUIE6;bAfPzXyodIr!{-;oOsT%lswEL@ht0dTg9PERq<g7sz)^97oFv-v8Ss-X8O8S?kSuMut~0g-eN`*`Ns=9$X@lYGOb1XpfIMJJFe47}6e1@Dq7?dapprGhDX}hzc$b6IaOI)EmaF<{K7Xu^cg4vUQkBAtmCIpHaf9x~M4ZpQtEZMcj3wU~vK`K|U2ur<R2w^|K4D+u;qOY6@xgBlN3L1Et)}qWqXhGgsn0CkHTR4(6Hd^F9N$gj=7yG=*yp+Ysrsa@q{*HZ$Hhgf^j8|%HC>pm0SQ3qyX(4b^pXN&-kqg7?<%Ez@yJEc>fW?-CXyDMAMy>}ux<I0ky^N1UdxwzI)j*>aA>eA>DBywLV1=~IW%>HiuRE8u8^;FC&F*%LN{hl<EY$40ZnVy_HGNO?hBJ)LAL)B(k$b{@LQM?Ix}|UZm!Yk*w#LWitzKD_E&o)sCnJx+GVGRXPTD)-WcZWn;T9p1DjEpC`&%eaEr=$vq&I9eeX0--6$->vUc)o^WN0B-kBF-<M7$_ynVA)Ms9u&)EPLm_?SIi%_ujev1=>u2{Z(zyqR%dIb_}YJL*?>I;l{D9KW(+x)A0Yf0jfBSKoBQy!2RK<r@@nNz56g6L*fJkZ_}er==*tX@fZ0NG8ZV{-5uuS)dE&U8azoi|xLKXZMB)qG{jN9^d2i@)kKno^#Q>I;IcXm=nEWsMo9i+cA-B!-#-m`|`HD()2i31yP<b%A9EA;^){{GCaC^vJ?Ay8^Tt*P>MI(L42eEIT?Q2zA<;a@=k_K9M>%Xi`AHp^gLEcQaBRUbXKwMQd_Q$Jwtf{y>@bAI)V#OL^t+vi6gcEg<8>NVF_pS@`d=??FDPy->uvOL(Sn+hMl{b=T4l_pSv}95JkzyNV(b*z1It`yH9(#rBHX5J9D0W!<K)T!oy%{8uFAx|B6R`w^q$dL0&IAQ_Q;8r}ps{9U0EKbE!@=HRN}m1B^lNx6;^xVqTKh)ls4bG#!)6Z%T=8IQH~npd56AW?vM25F69#<G|+%hHtpZ&m?<#`rHRMZYg9uv_f#y-jAUB)N>u$uNVmz9J>SCL!WZC)zkeWDZC+RZ%iwq@b2|IA6I%g&4VtT^cCmqw2jMi%0+1>sC%-{6}0v>)XiXm67$kWWIGt9P}?O1Q9SLhq6{i>UeU8FblTsb1At>d>lN2&l%dPepF8CDR&8wjWl8sqf?ro2$dl-{gAx>b(*0?^+}xp2+eM{4m;3g-b$E5U_vElqq)S8WJOgf667qiHD>pT`$uIR+U#Ws^GGcN>-4x~!D0=v2=4fIQ55*k{Ir&~ALtNZ(dcP;e%dP0wk7bOvzVe;O^V*SUx*Fxh-+|fXRh|qd`)0g%4BSl-(5Qe<*c|tm=sirM)l#B25;P*`twfVm+$+UZwq4_Wxf2piPmqzJF@W+6!PfgNKlXYG+>>nFIg;c&5b-F{w`sL`foit-v-^ZXsR4Z>(`GP!pz+q)@<RChTBUN)!34@Bk&P=Q9e}sw8|o_r<$V}H>H4D>a%G>Sv7J|eWLSHkxKhpXEDn4Vwd(&n(^_8n`2{;KN_6y}C&9Z5$lyc(n<Jaq!V4Yf-DyUS0hY>{du{O_-c8~=?Cw^h$z@FEQ_CU>KH>{P5qYs^6|IqarF*o{7ux(Mc;jiZGlSo1ubzu_vvs2NBQ3$a>9b~-P4rssm+NO{H*C4IS<iKuHvs9lre^F(&g-;Qf(^ueC%X<k(oBF?mULA!FMuZ~v)oEEsKk!L=K27)`C#H3n^$0yDdjwO_umw2g4XNLp6^#|WYyQLV&2)9VLt>`U8?zngm6pF?Qr%zX{GV@UD>epai7ju_#eGaKc<4eK)TZEnCYa%FfyoLyHa_3uXt?3Zop&$)(^L9l-qn1jOBA*DQ4X3>5c<$h=s_@xt%<+ZM;S+!JgApm!$orAO5!TzrY)HU!cxnVVP3ies|1OtTZnf6ve=3j}37?gFZeptz{>Tk!RyraWW#sOKvsI9%HdsDJj((efZOHmGS#!z}k`$sxCoE?~q(Eeaj^^iMhC@&Df1KOU0f2G6t>=O4%)476xPHB{<XEwCwvd_a>iPyY%#uN$vFy;Kw!1ue%_?__liUU#i9a*q`w)CFDor@~SKU3;auJE;NbIEx-FC1j?%YV;}s$<DA3T^Q;qKS`vSCx*0@d*!i4W9P`GJF+{1-vfbfeT)f;&nK!;;i`|${P%*aWDxj*b)Vnegc79by1tYCev7elIquOUjOk*Ss?MZFkJ;@&J6&zzj+mFnPaZy=<)}6g$i+85aLdL8nXbv@~gU)IymR<jxoZX{=evg=Ojn$16cU9cD$m&?TH1fz2U>dT-X8)w9(x`%W(9_nFzs}!v-ANH{+~8xaUxuK-3^I=KF+Oj2dn}C8v+|<8U!#7j8q_+hT8bXem4M#sjy~J&dNYsjiEkO&PF-MM%XSU%DF4{{s%5kmN(7jll3tFzL9klGQ%9SUHBy4=<9~K4kP9;YTRT?(gJRK+ifN|F%izjRZP991VzobE`-+PUd1?cTldNsjG^lL%=ol#U>god=3?!PDwzO*$+AI%h^HA2gYrws<jR7vQVlaW$I85s((KKpY|9sC9DDqeXg!9@QvtC|r@qU+dC==4hzqTYVt(M<=dxZKHh<gn!Q7ra0Xv!lGnk|~blkfL@?bqIoH&k!&eRyCd$ocDgB~OCIcUead7jcp9TM+C=rJ?CQebG8-gRbuAC$eVnCKy-v`Z`o-5>7sTql({yUzTig>&cGpJ~ZPYttC@n3~!d+*;%3O06BMI?sVqN%MIV|P=pJRTH0XpHe_FWl-k*zSKRT;(()#+3hxfs<M`cwcs;zV({B_Xc6-qwZ=+RRf*G>@QvdhL@0G^w0Mp7Kbz`{mJLMs)4Ef63p}(GYoiWX1vQZt8hSbq*T$J%100tdx-#Y6_+I?RjUHxt?doh>qyl>W^f^u>TY(X7YiPKP)d|Gke0cJ$|Jf;JbMj&|=J3tyaiw5sNb{TBbZBM}>1S$a7JwWJggveSq(y%^ur5M#gn^<#RamT50x#RO*Uh~<FJQ+Xc)v@>2m+3EXJ4i52ESg(%1*ag*kz-NP*RJh!rv;doc3v%Z#|k3BspoZ&0P{kOdlL)5jM$YIvGC&x(hR*+cJXyc?H>ti-$?CWu=#S>4mFE8+RlKlJ#Vf5!&{G=V|4A&FL(pYKUV^e383u^Y}LHdti1da7r&;)V;vc7K=irT4g2*G0b-61+b7MMTA!6McsrxzB?x~BQQ^E`nuYaGB`?<sv9FpvGrpaO-I4PEHk^d0IX?Pp|D?ypSEo9quBJLsG1dS|*~?hYSNxvC(b#S<XM$<%@Y(mw;b_6{IS)Vw7r)Uu_#u0DwEf&gWM0?1&sn^U{r?S4xq-INS^PfNyDCqlaG`Qm=^o4BMr9L1yN4qe{MTe#*FW<wbf4psiI}cE2hKhPL3u6P1dEyF`;pepef}C5C$oKYi@uuLB2vEK25xC96$<Ohb8Yz^W}-LR>SqyO_rA6Ektbi5m*D*S(tUjumM~ID^u~SI{qB$#FFtV;maN#sf}t)bw`1Y9Rvk^EUbW!7z9GH7l2_1$CBF`@<x5wzqWQ*g0oq}J>Z2q(7zNr=@q8_z0OFcjfk7IH%CAgE5V{eK=qj!PuQE?G1-ctBP-T5bWvoK|Ru^Z~!<XS*<-_DWbC}G1(f4TMT4)FByb(nHLN$|wo?M0Nt3u33^^{67#8khUg-(OW<+HPtq5CI1Prn-hNGm?ZxSKsZpTR!*HT9uXv=dEjNq1n`ch+?6ujQ7Qda!Sm%120~5ma92pxEY=l``~cExrVb!cwgIzNy!jNfN#H_g;@-2vNBH#!*F9c7UbNKN+4d(Yd{is2TC4J2ar={XF?%+0z}osP27VyPDmtx1!+^rHv1#QwF!`b~62YcLQ`i4x00kD%!mcx7SyE37K(Q|DRFqh1&h#-W0FSc|1PXytLCX)Tf8#(`B;x`}4UJio)B~vtR2ANHM|A9Ze{Wg&_sewC%4`SjbDs8GGKpMD*U@mT`-P)+eXBH_$*4ZNiQ(W#2bI)b-)luD1^FC2lW`_mL6LaL%=}6&+_o8n=(ohlrx~h}V^{0^JSw{uZK?A4pHBgYFs3gZsQ(3Hv7|ddR@#zBhde>ote!w%GJGZ>F^0cgAw5*O9D4AbBzfSoE2zFm8bQ*H59#xjMs&)!b8!_a2#+uF^oUx$vg4j$1bQ!oAp9W$$U9gR$zp8M^##jr-?f&RX+~r+*?I)sM6(OLE^K{7TS^GN@D^FO@-&m~nY>FVtU$&rivFlnQ5-JAa;Z(<|3gxckO>v8Oyx=owPuyEEoy%+bmUPjxQ8kQ80=7BsRq2N*AiW4@9T=7lI%R_X7hGwteV0eU~x@>VH=_6TSh37?EOoec7jt-o5*cI^=<nhUx6XNGWAu{6{mSlVBKVu0m7@H3A~8XvzgVY;Jq{^k5ZP_~S(OMd@Ek15|-af*Vm;$oY-<;$zs$|c=SGjpCY)bret%n&)JeD=!IH^}83XdKA2+P!{UV3{`4M<AeNjW<Gjc{lI52ffz^5VSGvy?j8QDGH0Uc6*7)JF)WVOxXL&>3ZPS)w?IRw;1ghl3BxaR5o=sW$YQEi%~FFPUIeaC@Vo+|CT+RCo$#Pg<uZBp<Nbz`_93<5V_2kmFnDW?s?uRN$cs?s#9z*9mwjupq<yQff#q`&Aq#xb@$$m232{}M}i0^&jCv-bWn>m;B|hs>Cr1I4Ro*C;Pnf7nPR6CpzaLpDc6h)LtdXd?V;R~N$K<STh5oLwUVy60Cl@jgO}QUIIph0UW+WK_$jy)EElDb$7ziw+zCQWC=d=mf&L%D&<7L#$*>TS_>^O)_#kWSB=fiP)9(yI5Bw=VU!up<ler)Ycu_bge~@x;|ICH>%HMPwbI=q{_<RZUK`u(_PWTpIh>n&rGMM2{h;mi$)FlZ_&CKC_d~d%s>wae}LceJIPaDQoOQfEkrc?AOQa@SN2tV;}FgJhtozD@+Ti6D+G+IoNLSK$=Dt><qD~`L}BBVkLa_(_GDHg_r_`wQL6BZ$fabdCqbfp3rC4Y+zL*^<{Ke^|IsPV&vcT!9SAtD8Yzs1{QtI|n!EE$rimJU6$oC`+wgFZ#>R`EAdQFH$mt&R8kY7&-0>HCF_+8w?V-x`@?Jy0M0hLUJ8d$58Y_U*x@UeX-~F;fwhqUwGKr1rSENbR1vhpC?okce;euyVj_<{rEOziU)52B12&=)t$}-ooDkk5#(r+LM^f{9TtG0ACne))T3<GxsnBggKPjnTt{g;pq!A9=!ehWTp_y(hrDpQ7UBmptHi?DpElBTi_McO1efW_BzfLrhxFb$W=Vc94Va0odMms;D<lx(B+jD)rfl08WhQ>KC7VuD9BuV20g-eGZA_AKzt+e?9=E@^tSFni5A4WSOy&w<@H|7gs2IJl63T=2#Dz$6HhY+zoQsm+El*h$M6Nt<CrW#Yn&WG(J?j9gqWl;i>T`ip*V<5^DL4_$>4gy?#MHOB_hXU{{=gtkt+VLPVOJds7^7q!Bxok@UD0x-yDM+6*(>)528ZHg-JgJUAi)ZzL?5Ho54%PUC{XA3>p*dsBYSHGI&8Sf$5HGN@~h>4`%%J&>j<($dJ<(eG}}nlYQdYpf~isenYC=98&e>_D|2M7Qmx|>|>^a)jNk&u*l3ss_t8o_)m&t;uY^Cn?S10n?r-g%|)vAn~PL!nM2p(y_^8VC*Hz=L28bhi`49yLkHtonjH|2?OGQtAr-qJ=Q>kAS>6+$k<)l!2sk2o4$L{;*~Os2*ulKT=8qYs7Rum&G15-PJV6Re9#hXR1{C!Q9vF;|TrQYga5f(L^mqW$wk&}|jzH?C^F2Hf#W-m32^7_-xKh)({aZggJb&?eQ0s61fCtM5$44dNf3SS5kn#U-h#3VJQF4HpC>av)4?*tb77f7#4&J&Kr^nRA&BmPzs!E|W`<<mwnv7(kib1*T=@vYrkp(Lky%PdjBbx!<z`AwG&Z;ii{G1T6;DS`XCFl`5M1_lrzd!6ErCn<k%oxA3WYB*@W7Po-%=iJq9!DGSUJYB+n7n``!P2n^bmfk|?i}h-oWoU!e0Grxg64=Qhf)(g!S)4p>UTXC?IxleO2zkdHD6G?e&>QSqbG<chf+}kY7Js%A1xg}MQCN8pzWTS^%pCi7W2}6qBl}8$FZB%Dw%Hlu3LaQ+PR#Az6gC(C7v*Koa1+E@}$_A1ZR%#Q(xbL9k<}lG8t*Xdxa>6QYgLdZ^-TYmU468_8SOuF(yQqdr<1h+{Sp7%r($P<j5c4Ig2fN<#qxpzu2??6k;uQuRkbw8v8c3+dm=7MJXc6#dFc`jZ(Z)D|1*og0D)$q_^WM5;Nj`8w;4|7}VZx4%9xJYcXq~bay=mMs_)eTUF48Mv)H3Tx_4(fMpWjWNV{RQE!qFqN>5IM*3AKoLVrlM$VyBy*a#W{B)`iEsf@pW}`ErcW5ONJ%QZzH-?gW3Qx~`Pq5?6p-WIPO}^vWFc*vvo|%mbycQi1sh=WKC>015O_7K$;t%-0I~lBR{kY9SGElTJI7>)%L|X`nv4xJ8;B&!9VlJvo6o_Iq%Pa^Pq*<ia$s8&eJh<^8;#hyl#8q)LVBhLu6xnE`IKs-IRC5lWE}D=76Z1zd5m3y2E-1k{;|FqtfG`dy5d0*5AQb|N@u(&qnAQ8{umw_?&cV~A?Mq5~vJ%drI;-9sx}aR510!2NNaWFdm^{jX1xKyg)Nl32->0S#rck}P<4N@-6_64|x}XV6m#q##FFZM)Ig4w~XUrPq9;_G`&*L?Oh;F6hYSQyJY}i)MH3YmKD+488afE)?g66fLTjDD}?f`?sL{6K*Smh$ibW{lM=IV#|6!?vw3>14GT_TRvIez4P4isA<iU*OvhDM?SWQHh6GQ%p5ESeb!>|P|<Q?>xWOtdHfXM%+U;7km10L;Y0*x}T>LyI4^@!?i&DYGEiVKbg<1P)A;tL<o8rwhn|cStjAbAuWHyr1$r@Q$s%)=q5av3_bj!8^;%K?)iaPKFYw^Prr9N=`{EKMWc-a6ib9sM`-)Kn&HdDp7yM32e)MXmd;$C^+zj5Pg=D*!BG^4*akvHVHbA6i66=ev}>p0)=S#jQ@X<8)C)`CF55Rj%IWG|I;oW(?Ut96L$6?C7+VJElTi^0*W`1oL*Wnxqkl5;qh5^N08gtm>qZyw%3vRDR|C^eGL)iP%21maNR}tME*_+Bp#$UxbBWvkNG=U1o2=DiZ?e7_))xxySedzOFcIi-vXlCLO;i|)c3)Z7_m_XIiXVh=C*Sh6QtVBJxBpzUE=LT^aYec``Gr)6cFanwt91DP0L(Jk|Q|5EG1iu_HDI~EzR6U3O&U(9P|)M_IxM4PU!@xS#Iv2pBE4^Yy5_u;+lxm)16~qqBM8AxMWVft6fTb??H|wAC$u0kY5NUI<N|G^@TNWq<}C7i9LFWdmR|2@OLg8#DkR%F8oYkJ}4LR083MLAkO^(+l~~r2+B?3K=>O{_zG+Gpw`%l?c0Wxxfpkx0P4iJFYL0OpCS(+3=t9MLe3=8-Gl6FE-(WNVaTECUG$K?^4#8ivX^3{fhY$9&%W_q)`h8)IdHq6mo8f3q>t}$x+_&~ZXgAOxxlemqD(a~>&XwKD2ScT1{H8$6!Q;=ayYNV1@wwu6@PySW249uIIh-n-2DY@;v_&PG^{adP6ZchjGA+<^q8|f=Cu4fl#Aa<yD*&VLD#xZ3PC<QdP#JK(R!da;TM<!!godwcJwgSWJ&>H`+|z~7PdY1bvUZg=?VM}BlVL>o=QcZ7O_Nd$^zt;jOV!K!HPFheopU;KCNP~V8M8nR9C@*Tjo%zpyxS8NR^(sN*oA(Lke%=s06>lMeeGZY88F<lpIZrt=0;#aU#sc$^!3lotb0&_&XOJ;&tWNB8A1vIlN)q+)!PVLkg7M#3w*w=u@`6sLy8UrV#%A);ii?Iy+EKotuN=YJX^u)J5I{948|R>(e)807`SjfP-eXlxfhlJ%7;>D2rc@9n1(pZE%mF)VevOX69mjgD=mZ&@UX^hHt^@$={`F2)u)5vF%uT@jE37gcc*>9Ny3~2R<-H=J1Bzk}pm0In+mMJl+5v%ATL#h^RTg2fTx~a-<=1<M*!Cf)4<B%!&9rr5oay)8ta%Q2f1#deHNj(^@H~IoL8Uzzo+(C|oP_I~6vZ`7bvGuLD;}&H%>&xdM=r;&-lG<g`GXi;_T`i?LlZb9e(d<GMUD)??-7gY8664{2h8#z0wG$AI&9^4;Jqh~GL%A&5DEC{L3!9Pwfi14wrOOmH?L%EeoVXxD;gYJQJzUqJX<;Nbk)^#n!EpvbAd29DoJk#O5aNbyNthf5n5R$y{Bq!#9pb4WeTAr?oZezJC+!Rv%D7yX5^)2V)m9)f|SEF5O=WFg9-RD7L08F!HCch-e?)Q$r73~5EbvzLfRJ-GtS&D2i;vk};hh;qw4vDLfSY`5$Q_H+OC3wntoJu&<FyV{4*8re&+TCmSJVhekK3he+lU%@+9K`)M*iw!pU=PD=}+vK8>v9kz%t}BjK@PAyUD5I+=p_2NI_{rz+cD%Rh>v-S7H@Q`hZ^e2mQ^?t&U5I*iX&s^s!AB;!#thywWA5sxbYg={B?q5_t^=E6ZJ()_!0)7FKC|yTky<y0x8o}u_mG!htmx;U{J>kdQAeNQj_^f35r2QM1Y4BgS4G>`Pv-5g1tX#yN;M#Q3!Z`IL23%5@T^LfAAi@DIHVFH&f$Id0(&>)7yZt!6OSI|mPV=W99zRyJvql_wutixh;k@3zzg^s=T|d@u-%}SM>B4amK3QD^AAYU3ufZHxyHGfIZ#&1T&#_xGp%^gZ9tbam5VPEVJ_B<8T~!kpL3wbnOiY_u)<y(ztu55PzSL^(J!zNo6?5`oy`U{*1EqT$JR!F;&yKRwjOAYVjPatM3DkQE~OmwsicCK-MIK`QN~=@cN1X_>Zqve;(Uk0A%EwJx1#<lR!YS`=Wi&<l~OfBUD)$jS0Fud+=Zj<YG3&wpkL-5q<)GQ!(Iv`a~R3$9G-z^!5sRnBlVN}6Rcc;D2GyrOE9??MR;QTu4v<|HQK<n7`98eqj~jrRL0F=d}ihj^bheHR~baFL|81{BqBV1=PI+I&wzr1Tm$a&Fy7pxo*mSv-=#2FKOyQ*j2*^MIkYDFn><p#Ma{XA=zCE!?tSBL)ML6XdMCa|l?wDUQ0Q>J!%v&Plk*XW7KqXzQ)S;=q{_NEJTo&_`3w*$fTA@Gr$SUF#YpZLcZDn14aY$EozFEWk*0H^08oMsK+)11Ka8EmkYmJt?n&3Aawy$6$6}1cCrN`bu0oV6nsHsc6>BuOEop*t7Be-uB6-NrYy^cA=i+bV;+vGgkRsw4uzv9PP=v1oDvq`v&Bl-*@Y~_cfl2Nz&~H7rWIRh=aN=9=A<%OhIU>x(m?I*qya<%SKaMRleo*VNE*s~=!ADMCHy8bVq{)ktK_#1OYW&6f;yJyg=?k9k^M@;X4rMpAPY6$ygD0O@TNZbGNWtvNxq-v%adRVb{pQd^=&A0SA*#iCG><Tn`zI@O;G5Je#pFP(oP!rHN~@mePatm&C1u08)qB6q5!*Pi#Bn6&ky1d|OHgq_wW*^`=rV~g7n0QunQ2q9f@^4`e)5|T9&aJXMC=9q-fs@SacrSJ3=VL(+MkJY{`r%i1#F~MQaPNL)_krbhu_%-;<tT~Lhy`iZM+?`ifc#w{lVgD`?ro15axiRUv!X*6J7i+ssoO<jI1YXy>o0a+N|{%i{qX-P{GO^o(bM_hMqe={w`j}o<$F{o}^oh=A~;Q*)MFr$2Q*AVJ9K$2$)A8$9Lj4&Lj3Nd!c#U;efJYJzkveCwSeV#+y_Z($RwAo};oR*0<;8V)g@ZZsHB`PwyOlC+9S*Cqfc9+%4?~b1d3GNp;6sOGLSN4*vYQDjuE(@Bz_1HcFM7n?IH2+yovq+pNouQQ_~D6*pD>(ZiHf4{SV2&Ud6xGtd6RcK_r)%(w8J{4K_32anuZ<Ir063tKest*G5lE@~a~T5jJ9hgTDQ#?d5>-&s#SgJ-$k^6(3%UhGe%+RY(VotuzUA+2$hQEJ@Wc8)RwQ{A~!VC#auCZCVhNxvzFRJ*x~)KB5e@mxIflivbT`#H|RhZkNDTbu}d=Rps0<~-=#{!`pKy$|n|WHsF)t^rJy%%Q)~Z`uR#Ijn!A-M|m_a#g=UqXH>N{F5ml+<8Nzf|;cp_V3#{)oSHPM`}Ow=3+#ikvW_afkGrRfNptEq>{j~M(EtAnXcLPu}l-99?&N!NYY`9G`PN2ix~H_-f?)?KHaK$g09&r%_Hnp&<5ou_zpDF(l%i|jj`a&VXC#81LvzZ2VPJzH~9<@{uVfDK)IZ$dTuUKb>AHL)yiDVM81jA6Y&aO$TlEVN9HE+pZtHx^~vW)@<DLLDt-q3c`^qIz(|t|BgL7j9C+EpOeGD*>bt>(#o6cPEOrj_8Si9{JQB}xe<W_%okJ;%*r9v|j)~uMG_gKB=B8Ll#8Jf=z!k7Fpu~xFAEQ0RO@pR^D2GxLh)%rm%rZw29&Z}^(ggN0k~{|GUEO;L83d9?O243R$b%<k;e9MwQDP1xbDc7@r7r9puxB|v<z$%GalZomU>`sk8mR+$UlR30*%}CcJCv++!!4q};&)vm0eo|3kWv?<8Rx)Xz?Z~d3cfdQ4hNtO2y-|A?Kg)~BXf|pvC=pPS^i`$=o*M}cso|g&HmgmAMpFpip~`j2-nS+Irv?xs8(2<=juQgvOH>5t~}pw?tz@|9G~HHkN3sePtUu{!oG@Y0LG5{%9cA!@ImFkF(4tDV}e#dA>BJS?c<hr1$eJ=weUEbN7vf`EE-||tcYTnCMwHDm=qwIX)Qh<XBx)S3BbOoz&xo;*?CTyNp_-o1SMcMu4p~^Ba00IlWC$lg)jHBdIYAzddHDXD~zHF?5-4^ry?k3Ei^rSRDvd%G}4sSu+#GbJi^s^di5bc>O=!jnbXT=TqXPnj^cSZuScAI-gnIBR?PL7Sr1v>>jV6hOqTrtRz}U&<7}Y}a@D`=X}^Qr2|xzYg|@XcxV0Uwx`Lh3WnMr_0~#5~-k{Jvfd&gIQ6|$w1u#ui&4)cK?SXA*3{&As``TL6V@lH~LgNBEtg>h#Y=a4Yk>7Sb_`dyq76xauO4DuZm6nn`W|y0P<pDd5B5k-p%LSS|`xM@#`J6hLrS+WZ0fPnF+$zL<rF8>M8ElWM_wmg#fuIe9ijB`B;|1JMHrW8vG$Yp7!fXd#W%x-Q^kfH_U_?QM=!Y!vj-&n%y^-=%Qx2;JSdD80Q2*x9A50S!fc~W+gAM!#JBY<Jl(79!F*y>@2oYYJRfdTVmi|SuwPgyvhl<<$k=BkhfV4FPjU#CFY)=Khjqg=0$QEEFSIs>RXFlKI*}@NeTQah(({07$L=!+Wi5gJF3VT2RiQ#zx)pUOVcEtJs^L8LD<zxAKVn!-P%CljQ9|+kMQ^CTVi^&@)AnF6O5N|8&XT1cEb{58C4X<Vnztx+odaZI5Hu%s8(H|g~3XsgLACNbPfqUxyQ~<0(-Xyq_uhNuNZcUZOsw^fm*9R<&7OFB|h2!uO%Z9?5DK&2nJpnI;d3)k<F5U@_g<dVgru5TaD$6u<Omwb`sxhCWLQx1R^CW-e64jkYT^~&zF9YPq=wJ3l{PY}7Fjc^5fc$x3MDNrqkEUS`GYXOo%LxNR#}>$j8Bx#p$ivp*r-%J4zY<xM!Gl8sKQMsgpEM?q<il0LmS!aUc;pUSO<v>41QJzen)xW*KHP{ywm#g5153*>iv-2&=>lA7$_4m1$KFei(&xJtsSS4xkOKz1XtF6{RrNE6&t*O;!8GZxeb{y5tQ1X(b(aeiu<O!D%arP&6OGy*X+@X|>CTf5>qBXz`SL!E^`Xc`&2Op~pnY}$>n&dDF;;~mWH|=uB0D_FkoX=vMYu0K(AMrZH-1Ev3;E#C4w26>HE%B1EaZ9V1`pbR((-bFz2XAG-;e@ANgL1bS=AN`AR?5;AC0WiJptV8h`<epl&w^|Ii%{%Eu?-5?!y`psc+9>3D<?1?q&7&{B$Hei#RP}u|j~qr^{&w9!BlvVom^2uER|Uzw5X8<L_LZaV;Vd<xr~Qy`06dit%^(D*=ynUg1igAU*z0Dc}hTBcfc87ZHj5>`XLNE<@8p#xG#A0@Vm-_5*GdtyG8z#DWu|T)aJ2yob|CIh5@8ErCcfDviAeqS7QN?Ma}EYO(&5PO23TfbSN3!Q{OK))Ugh!+9t?-Y#A>&<kKq>aT?q5Dg+<$(OSuCS1kfH%9g!OT!Z!_?dDk>p%Ve+y?c`@s;R!@xOROOflVh@pLf0nz;}&A9|7Tog3eZXO~vC$d#49p(Gq`C@mt&972DoB(5U^S)umT0McYe3A77{6);T}WuTHiJ5iOukMsr8HlWZIjKwJSJ_{9q%N(1+)XH2;c|>`Bmi*~}W6@AYVl~9?^ZhX2UFLlhMK}iN5B3X*9}7Xj3c(j4Rd(jkUvN%R<=AsIbFoo)xKGe0;P}VAgI(Dm?H7!L+ydbr$W26X!<oh_^fYLTPq-`jre^XpHL^W+ETk)8NkD{zCe<Vl5`|_dXcIJQ_O&jz(z`mR!TJDnH>8iEiMU=OHgJA^uGs-{US6fuo@6m|pr2sg#*~c;a$9LK(0HMXYIYv_R@tCPG%OmSc~O3(RW%hj8cw<RiRJLAPfkU!LLka<27%GlWPoIq<in^BBtGiQ&%;#C63&p|=#Ll+Tok)==OGS+zabU;og;prsR2<)s|(#IXh6e-k%jJ<qkEv=1p$y*2@iH?$p@>mmryO&+8NQu)Id!kGXX5<t6o5lb0_1;-T2aafhv(ys7mm02nCiFTk)cu0Ml531W?MN;Kdb`QZf2Tr{aflvU5+>YQChcg)R>5rE~!tYrCdAPIWjE`og0xSWJOnex55j4@r=ZHW5f+jw?4X1y;^~&V7^=`$oNY@;$T&Z%rAPQrnT@<rQlwyguudCfS!(2XIeB{kp8$F%96s8GqyefEC-Q0k{N!op$LhoZc6JktYI3!y=vw7;Ho<%t?LCUY6!_2F`tl0XP@X2~uL0)6WH9Tv}m)S!E{bG*NLi7?svRF9gk8T*6r44qN5<Sm6wdG*P{SkMl)pt$t)N)dOvTTO?3DGJpP*xTPNFi{zr=TJs&x`;Mjty*<VbQpI2yo2UTP!%c3V=JyN01-QaPv&xaP(gza`G*w=hl}?xR!_>`$`6HY}q?4jEri&?>18B#n0hXp8h+IjS24!F1{QR68sP*F^Di0H;&%S`G4x-Cmr`rktxN-PVt|#hKrOyZ8*iNDXICAR)aNrkvNnc^<_V3Y0pK9fTDR83hb&N|PeS2IuM&$!AeJ%hK-U<uq+TB`uUeXO%iyWPq;Nn&7;{~^_O201qKEX{Yi)o<rBOQ9&$>o>DG}!u)Zawl|f%4GBx&Vwm(F9n!y#OEIEanp9=VDvqLLVSH0d;%VqFslrwVMo^zlnbO<GcVU5{BGWR_eHE9BGV;h|WK<SpSruN3K*%+^TW|EBzWg(Q4!9ON;09xB#5JD*|oQW~V3;3>}^%TKJ_5AR=Z--!A%b=_~q?%CPN6`p?D0PxT|W+S}_L(%g|7z(DCaE5k5~jEqt>a*V#h&?SzX!ayoU)fTL<2sly|mjsk`X-s`ew`ZaAGjh)dn7`~4_xil!B1W%aUANaY)j5%+CxMf1g$M9E)sZIEBruYs3_N5V=Ow8^=JH&Cr8}L?rGAF9vWm%(zskFwr~#H9<kWg8(_?-B`qqC~4%4H2fRY_#fc%J@$+WKCqX%67a4D83A1*a6AjZI|r#Cv?(aA2v9nLoY=nmOK4GNVjOB#v806wG-(bz*uU@=i46?G4ZL~0bgRFAlXemtLdaPDAmyj|A^_$hyOGEG!9MXzH#yQ%QdZJZ21B&9Un%GFwscBdzOzJrfoEKdErw0_>f53~!grj0>`9Ak(9h<GGn#gn=Monku0L};Aqn%Pc|573z=s+uxP13oJkZg>S(I0VNZ2N%LS*kj8j7+i_PR5AUCH=8LfhFD@TF(v(o&!z)s`DHQDDV7D-L-YX=yU~Hueux6tDf$X05IaR=iHI|a8o(n&4Je`$QT2z?^97V1AE5v8Md~pQD+ky$#d@WxPltv=C9wcEiB65dq8KAeXF!eal@N6l<N^O(Kpn)#^&<5;<8VN@QurOGAz@vBp{npH35qVw=UlOIAJNz{4S6g9212UrgY(vur~y@SzW~Pt%2{3fo@t^kQJE$x0CgISm!+yJ-9PW(<BO<bI-tWrQr!YPD9EUQ#Xt`rXSot94eB+300<Qk5aN%%f}<IPJ*c|!7BSj>i5g&OR7~o4c#LN;b+X#U7M4%N_*qSLrZGn@fHbDW1(06t10cQX2SA!ZIuhWr@Vo%i^Lzl3<$i&!4-i!e&N=p&CLz;vzQATBN!sF4o6YDiz|xbb844dCL{)<Cm>2NeCo>RPZpvom1<+c0@waV&@ztIe&@l85z%gnU=%hlvS;uwyk&{;k3QRYxpavMv?YRJ=<M>57-9?l#p$1sGso45RDC-ixrIr2xnq`<fJ@`J>!_x!x;G$~)=|-W(K+}&u2Z6;k8p#|Jz)K;4x9+u}{#;DzBCi7V1FX9??3WjkLptW2g5HrC%y+Ogz-qoYILWAA2}N?yeg~U<nlg+e6gKF5dYwIOiEUWM^_tC9k&Afu0XYv^B|FSl*rfF7!zljvP=eJXo1!V7vt&ToffB6Wp)^sIpp?Mp1Z=)fr~nGl`vsmWOlYx?(92>eZcvhbKEOz^*nngayy%Qq43v=f5#c1*)sKijFTucmy~0hW$`8kBp^7C3N`TW%m5olOiLTE(_6uN0R6;ZcTha;>wJK}UOrHzDOQFIbtIDeZ{~?VRN$i0|y}vE72aZ(;!TVMW9R$NIyhs4w$2aSd&A@o5>2bvnYY$vSX0=X(s~AveKBs|#9d3oeZIyj3uHQsN5>(g05AY+*ihVO@g{w$~&r+4s68=M)9ptt!Jzs$BYI;s3*ibcD^%%FN^V7+b=%<s{1>BwWHh)3-bbn~%7(NJZUfDQC?m>y+5=aYGSQ3@ybE?PU7f}ywtY9x*VMbnMBVS<z?_z4Le(W3z(TCFK0`PjOa2KocCBuK{3RFhtdax_5FgdNVuXh?VAc4gybfPMOAHhRquJ3d|9{}mTUx4l6i@IxyAG@0TwpPve^q4u=lKRvPHpm@Bk^-lb@g-u`{}L5|{)OFTm1(#Mm&LRsnTY!fu=HTX6ikxoF<$^nt)3G<)sKU{<S3R%kNyGpf%XAf_Nil=iSElwK@7D+A`$0@ds+Np_)2vUBcLgIrRF|%IPf!yKaO=-E}+Ii*o58WTLJ{A=S;YyNCp7ajCxpN-x6?Z(j#&lsf#g67=W<5>Kv$ts7f%t8wp-R$uuPC1VD6pPO|o5bfU>VIJaVh;jy%wFg+N{M*w_a^xRl}2YJwXfy0oV`vQC%K3rAKPZfTADklFf{ir4%#|UNVPmgIB%D+2k-+_YZDR07xKL$WjkOmY*IMd?-@XN)uR6k#0UE$7K;d@=>?40TK0V>l(1u!OD{Qyi8RlvD3?pM^O>^(@13IbCRO9kQb@kfeG{m5d{TJLd7NL8V9y#Rc@E1bxyyuB-&$&n_iVPG)Y{eBkv5TmZg%8F^j>&N+`=j{*mlJxvYBl=BMD4L3>G)NN_KuTCIux~w<!{+X+hxsY#l!PnoIZSI4b&x^;mE>%IKb995q<a?gY`~AC8g0&$=F~JWICnZxmB5dM>x-r-)1a#a7%7g=iRkoWA*%T@S$Yyx3G@xuHtpw_W<MGrW8iZ`y{=AXn7X;|tTg|aA6jo89z^y-hT>(OaU01l)VO|fjWU4U{9@#%Zh$|o53rKu7+|~9!u45^*V`5aTVi}AHJ{C3{XN)>0IXu_Q~iixkYZ*rVz7#7p!6eSsfjx<-mr?PwfYe>u^sbCX`%v9f~WySV?zl|LU?kzm?aecNN%~!`p77`rkJlkW{xuXH**w2JRgbeyu45g4%ZibR_XBpI@3foE5S=p^_g=Yd`zeTFsMalAWnyxs+f8Vfi>zNw>L?FK@EyuJ}5hkU)?UScyf05M=!-tA|gXoV1s-q$<lls92d)woNg=pb`$kyQ5p<(h>atjQALQ3su)gnQ2okc+MVdfhxHIcVfyJWa2T=o5LF5M_^^d)K2{PHbJZWla4r{s4_<|PLESz{WDqe%2bLr~7+*|)4yc%BSZ@Omfe=ip4hI2Ogm8ue_h(rJw$Ras7t=&lg3VAby&a?;+wWKOQni+81{*g30S95Ks$xp{M+PC+MgsAsTx^U_^ReDmhemBV*qVe0LXfD*f#k)|ss{LD{QyWS9IFAO8FkgbLu%?o6@wK&GTN$%pJ|3(6`(F;k7*G{To_ZK87w|)Q~-G^o4o4VeD;R{rWpp>0NSD#Il4Q4WO!(?9HklI+tO!Mny5<fWD-J6bp&;WR~M=S2#WYbKUAnk{8GwN?T(9oq%0*VN7IePB%Xtf8x_zP?H#1;9WeIDaFD6;o~dw=sqk{Ia)Gb#hOcmaukw(`e-}_aRGQDN&pXEZ6@EaU(omuqh{018Kq&!`fZC!o1iJ*Pek7_A4D~xc07wJNp*#)oAJU*2EscnxfJ-3}+;<94ny9|Q$iM3YfN&u|$m!B)zS)4jvOWOc#|EwUD|+*O+rs+Gv=HG}D&ntHg-5}ENaNeuin;^=RUI2Ogi!&ic;z5m^z`tV7RE)W0gM2mDd8uTSidYLD#TzLHNetfM9q8*@96xBh#ztU0#d~vu`Q+N2RIkdOCd)HaF9m*I6eTU7(X>Wt!4AI&f&904PabQU0ogQG^(CJSDL6w0BC%X0sgo?0Mc!K0HoV^0fw98n@!sMv2iFxg-o~h0*pt==QQW^BNm)F9K;%Fu;2uSek7_Aq)5C&90s98T+Cd%GMaU}fJdJr_jyFc`uhlYMgp8KgOkvN%lR@c;4uQH^ID0jBYNLUAB|rGYC2`<dh6jI8F;_FO92_Zxb{>8?)feSkJ3a{0supHKL+??e*r9>dQMBDepEbgedXcO!cVCl{Bd#>Q}Z9LMy!~+kUvf?Ya)k-D;gIn4HSPIL?tK|mgdNr9GK>Q!$Hd_it#ybMktEa3$XO0#>*mp;nt<S90os<<t#HtvLC7iO20DQ5`!Hdru2$|Oe4(WD;M$+7Av0x_ydp}IQm}r>XS=j^HNZAozv)RHEI&MUV&8-tVWLMbv^*nYrg<?uLyotb=$CiTtqdtOjBx2V5SUXfa#}x01kY40q(Q;smB@tR&rm!a&o;pK5h22?W<SaVXeq3U07bwO)KDOFfpw*{)Ulhg&}U0nJMsF!WW|8b{%|MmgP)0TK@{Du)nXkWVFh1Ki|hUs{{h>7hZMZyHk{IAAq;16r#El2KO0s-Wa3nc`%eP8^%w1DcXXbmXUj<@iL6A>*M=jz@%YUjC-2&Qr<aJU!a#PA(Ennv)`ecWAp)jN`M;5Ci|WnK3+bp-M3;VdyM^9ZTyW86czCZssbuxny4;K!muI+K~(^aN;fR}HpyA3(vgYoO11;_<G8&^>pns_RK&ix@4%7-BV+W8`lJ1_mvoC1b&i;LN2&@0cfe(lP<8qSC5T@{1srN9iMj+T31{#4qjyl>Mzx%)4vK`)dVQ>PQwcsY-x8309?PdH0a;M9Ve_gcD(>{i=3PTX6Ttg0p4%4-@n)gT7D|+4yI9QE3#}(xE8yY9K;T`n@2zmBOVj`_v*O)RZX9ovTDR)3;jRy_=g`<bBnM6)F(su-dx54jQI!Bt_#(fQj|)`^md00fb^>o17ZdyBkB9dgNtl2Kjf&}#TK#xPrxM|qJ|t(~4+fEi&)N2yKORmGiRVi5ev)RQ<Ksd_biC4uwc9UQvY0lBCeiZ(SOp$l8)o{@Y#{NgwTJgMoe#j$=pb#)ovt5%>GA=P-p>m#&HKU<;LTC{10cQE3p{!sQI)`tyfI6Jt28goN&sozo0S04yeumLq<LRf0!Z_cECY{zB&rff^QtW0ZpJk4$1=eC&iLFiqh}S`3+Og2w9xl-k-@T<FVYgD92YRRA>S#Np^!x=6i+?8wvKn&`BFRHYNyNU#K-g_i<!nyr^!EJY`W+UEK{m*17Ll5a~<A?d3!WX5xS%zMoIh;X+s<}YGB?+R1c+}3&7o}!kw$i;i)2WN<~<wswhtQ4{4whNL(@Yho=}j96csM5e{KU6IGwGI{{1s{IR_N#8EvbjevfH65*M?7>!>kFEDvk8rL?_hkoQ$YNAu6_XX50wXlEsw7-qhpmF$Af<vMvYc^oeIDB%eaP!$(Nx_E!{u$a|(kJ5GAWf72WL%>Hu-+mpM^)6TiclLBG2*JidE}4f1N8fd?<B-$!ITsoq$22?Q3DWx5E!KD9`Z~-FEChwpZx-OQ8%rl3Ye?%ORWg|RuS>7Dg;YKoRvfcfT6(gu-cW=>G=Ve9v|Rgny3KY5&3)ora52Ar$qYz^_SJvxPV>2=jE2rkND$tU$tia$J>1Hb;Xcz-w6G@gD>^ygAxvjL@Y-?F5Y^nv1NL#7XaPsImu)C5z>}|4LQBW3rzh;R3(_^w>8+4AK-KTEI)vXc{WVeiJx-S*^K=HERBh$fPfWIdR$DpJ_PVFY5*&|iQiPnIagmmBt>G?R~qMEdufd8H&FvD4LSeh{hRaWVmg}_-4iuHTGwn???7=}%yA3b!p4;kK<-dJ({#N6)2)6=hz-6>nzxto!qb%cT1tJAJ}pbN55UVi_X}WYfj1<6QV9x;LREsLDUXRMF<s^hP&VUp+E__Ilf?FlER<}HcNQb1oC{EVc}u{P4%Zh0RXqmf8H!69mxq!Uc%fJyTn1I_c)gw6ojey{X)lN6vozKVND8K$tmSp{Vojj}z_1bJvTonS$@FO-fTimT@B&W0$Qw=msB2aIQlxpissW~X!D<4$Y;}JCirMP}P!OLVfU^5|fk!_QRSBlq7Rmff^LEh$>fHpi&zj8@qkd?;iY))%|NH*{KJzWf",
 "1|物": "c-n1R2XY`c4*bygiaET+<^O-<IslZsceN#n?BOsVGyu;2{rBI0mH(76%Di9sPd#&u@y{o)-B~xl*4OF@)-}%{c+adez%ttc)^}}Z10yuXoWRB$n8sLNb2nmRH@ypN&3QTB=$z2lt+Q!dZ)aX%wT?cy#%QbcW32byy0C(g#>QTQCmD4PZ>7$Sfr9E<UbbSAt?A0SwFWk}gfPk)E8bmb3hML3PSzf$3M*|t>}bdRuGw>mbxIZ1){Wh*zWX7DRZF}(&+2;j%$>{5I?fc<*6wk#uG#h;(h$!-+R>Y9zZKdn9yj~wF|MLbMfN_hJ!1ue(h8Jf=;Ah?qTM={p`A9cZV3@XI?xocv5Hq{w^)n6q0t5xXtV9s1G{Z{Hi}(XFLP<bZI?N`5$<VG?CsQb{BCcwEp4uq5IdCK>JfHliFZ3RFA*0gBOnS}&>V3vNMh>{y)>xZ*eXzfrh~2d82vzc!uHwKTNzltY0HxhV_3F@v*2}OvmMDDo4noYj)k|i<pMuCfra(dyGy*fCM;7B)ETc%N<&WCr+0_b)S@@B@zRV@KpF;{cv!PnP$r@6LD9C4?)zgtaFLDU{zVgP*iN1oUPrLiepVb9=CC!A$_%024O1i5OYJeR!*J#h2%8N5gI!mMf#AYCF><#7kNHck(8GA46zrMcDDd->+Jh?ztaseB5Q<M=ul2-8X#Na?AQ+3IoqP8b_+zhYEuUu$JdA;(!cYaya&2_YtYd5)ZyoXlbN=~ugNXh1I4$gx=Wgwfwd=UUn}qhlLSgS98t)uJ&yltDYOt4)Q$7*>kRwEe=N3`vVO9;Ct}|jh1ZXCphg)d})*du+$P@y1Z^=p<tYMw?8x{zCd+9!BZ!LKl#wBp<9`BY5S~XTul(o!RydP-%Br}mO4DJ$As|91*A4XIWWbQP`5S1elD-1%exq6-(_7I+p2AT%Th;US&C;`^w)SZUKDR;`3#vUW@sA(H{avUP~5{!I8ZqQU(8w}K@UKxo3ywje7-LB9?gJ*Xw-gd9S{O#mAP<N^VR=vDVeQbyjK91h5aF4J{oD8phj{7zF6}G%Y5eVWl{JBPyY$D{C5v(`<z|O_wBDHfyxCx@#(YsnLw|zuIU^Q4vVC12ou->09D(sdE@@px@Hb`qw%Ss(|KyeV{9<i{42f;_DSPwidF~Dy|2IF+F`YZAx_64mqMAwLTmnJK4zI355JFyNfZ8r0xKCX4$v^X))a5FgTm0m@#>-J!~vTlE9S|#?pAIiXG^di1I6wGXDTvu`u8cs24Fsp}xkd1=i$3wBOi6b&MZ(%ia4EZ=g#XNy{KlimrEk?l;ITk6Ti3?V-bF&+CWZvs-)`u#B3thD*ipa79y*KmGdM|`)mh5B1V%T`Ig+oFs)zIXA!N+!nzeMNb`VbTTmt$v}H%LCRJV!Oi%;;FT*it6-*RQlzC~UX|T3YA<`AqOC7PAKktv&X&=G_m39E=7zYFfr`tC#8EL;JEZo!~N~OyFf=B-*#JvxDN+uic*7{zX0iLQR22`{PJh&q<{rpGu-(6p1ZhSHt#<;Biuwos=eXY?!I%yokRJf}qi{LN-XUk<mKO_?eg4c<~Hy&fXKHBSubQ9+Gi`U^7#xrzXn$FlJaS=dDWjW3~HcSO_~tf8;P~3KFL%Zx0RrJcDp=&9TTRm&JhiltZ0@%8|}^Lm?*<L+voqL??rTRl%Gk&;=C*t<6^Q5G%8ZlKH8VBJY-&-IKZUYoRdg8#3=m3A)k2)&8`Gk{QJhDz%>!ZfAyk{{&|*s(rvJC)EoBxy`H|$%l;iAb1c&X|!%C_g=lu-1j_b-`yE_O6fZ}0Yzpw84A<(&Ogz<-aay#{Uitx3C%Dr6pR=sH1@{MV0;kVBWIw?Ssvy+{b%eM|067B@Y^7A@1MnbOrSLIZOj@_@|{PJ2>!}SI*-f3S%PUvRB)=JdXzEXoeKNADgr<Y^_go^c~e;-Jug5&QusYgY!lRpl+WxZK4cK1t2zS3Jg_>-YZEQKJL>li*_I>%mIf*~GlV)G4ps0ln3jRDD|`QxJ!S|6Royj&{lwaKVLVz~a|U>r5DBD3B-mX#xnfM#y|O%pqa=m4H)DZPH7F>-g_2XXGB~g&$S^37I{g{x`kv|Pn{xY%G^Dp7W|yu~e?rb-7Aug6?K@AA*YGwb<pv(aMpPh=TOJ4wny%GP28PbU+_mbH<aE6a@ueg?Qrr=V-pOEx45s?3r$pW=a5@b`-8JX<lNkOV*ypd1#zI)P7^t1vPeikLFGcl0lLZa*sd2ON{*q2#s2{^ONULTFbD1Cr1Hoouw9fX$P3PrD<~6(%(H+wEHHDHyc!1WyS!<>r*t4MO8y-PCn>M-6dE->t%3+=?s~ky}MyOXa%~4$^a6DC1WHG+KxF}rbzp^iaKLUPW{THaL@()ndC-ov<Zf|uHcY_VK2ex5r8^5y8yisUl{hS@jFh`*Nei%w(-}yxOFR&uf@kP+gSO5?2HNeb*KqW)>Z~uC`%;SN-)<y*E-npv{<=7$hmW7wXAGFea?z{8lslu3M{o*^^ZJPz}D~O6xF&8x>u3$<<G?Vq`Eu09tUDN75Z$cQ3Dkq3|XA)k>XRc~WhB`!O*tE*7xWn{ePzw>{El@6VyZs6Apl6hc5?Il@B#)p3-U;@MQc+eDjQcZzSW_6-@(m1+DB~s0yg|_Y9**!+5(I^n`NLM&4~)P&@4e;DH&ie1hx&1@>A-)O%?G%fM<S1_Pqm9y`6&nONz`RpId%OMIVI`gcPjGZCI1gB<tJNa>F3}I`uGvBGGJ<S_xbh?<@!1eThGdGtK=ZKUy=zun@M0zqrU^S7GN9CD%VU^tV{yR3<>LcK8=X??jHC|nm0+F?<Ez=8Vtf!-@v%%FTV)1IET{x{EvL!G9=JEx6JW#`g4EO6ZuDDX_zX<Kg|gPe=O#22XYyR<vbp`zVAUMI%fZ~-YmZh!-xK^U4Wh_eh`fBtFL*X5Vueu_lNeVuO}~X{-+lImB$nZX+=E{Z#rkq9InY)lPq`vuCf6|psy^-yF`1pOSeS|zSn4ZuRm?IrJQ$(wT3TLm`1F)ghIK}{(bLKc@zIXSn=I-*?Cn}T~Mfk&Wj;f<<=JlUNFB8C0|~4#XVlx)4TYYtMCg)utQw+aNoW(gSPX&zPuYQm{MFrmoA?-!{u#M(Y3D2o%x&zM(1m2Sn;#omuT0#l$5DmQmvx?8Y2UlZYi>AeDtJ?1K;j&h17oB4z^$UJND8NEbZ4diY)>j+<#rJP)@(^jEvs5*2`;vcKbj>Dfu!1P8Pe}z5o`=FEVLVNt|`WW#sPyHF)<ge`3lihRo@j5w5pO8gMTRsb;4a!%kc%mP~vF_8IP;-;xTiwZz)_4FUwQst6W-feHfP-^?3XR#a852%2ntj;zR`(JEh6#tx5Qi^v<v_nLb9GveO)jJS6{Bko}q&3iRx`TV@*dR*aZg^3y9zNQ~I3tIQ}FiMDfn3ITm$jS7cvR2P9Uk@z^Dtl<bMWVOVB7$B+N!JR`t~n9GXih+Kq~06qVV?`DY(K;5M52fHh`2`yQl8sq#|%W=Lu$da$W;rHn@`W>%MJQwG3gHzFh;gMf0s4B@w3!Ji=$NpxHVr7`{#3UhFjzHI$9UcHL`FdpWS?hbf(Fy@f)r3xq|mQe6I6tN)P7~+u--dXjSD<t+55^Z|{Y(pF9KiuX9+Np_OT^P<JDHlPgg7vQ|o+&lT+<W9uP$^%LSA-{H=-du+ArQPz~a0#5~*8&PjllbBPq1lIcWT;WVOPjubG{&`0Cz)~FD6gh~4Sw4TIV+-}#>p`BaydEWcqeqM5Os!fEl=TUVlr~GxUZMWl>(#JUNghPp;8{&KTu6gHeq;BS<O<T_$Iz<Kh2Lo5M9Oa68n1UhkCx2~$LhM^M)djoT(&D5d+D+Xws>0ix>}#>MBzNUYHg&BpPo05#4JSI<0#5S_Z~hCr6^m%D1K>cx@SgWf)=ExL<GqpPTKHO)w`b&^)Ska-qSmH*DGLDL;2ezCAWy|_g=+Mc_U}6=NWFk2ditawI<tbu+2s*u?K*6JNTt3u;4dzgl8%tP<wy8|7j{cP`$DBIgB>gwGsDlb|UWS9j>DF;Cp(mbi+7yr&5u3nSJCLe4;``JA-w=g1Wd)d&FLwA_6}TBb<IthEeFTMMOQUPQ*Qqg10v13A~8Vb4vouAjCb6qLhX;Hp4!fdh0Xd-u{fZ*Fu|G0db`l{z$iEZ=9o@_H^5yg>Y9jG+hVn50*7-gS4@eJ=hppMAU;t5^;~Cu%9ZgQVTna-WZ=o>q1vJ&fqVCYW4AY<CCSkH#91&TsUoBvSy2SFVP!ZYZB3EA(ujAsRs#_89n46Y!T5jzQfhUFM}uLyF<@tk=)CPXYM&VsYMBEBpHSLseSGto)1|cvrX_kJ(XPHo?^gAzXiWY58@tc<n`EsMMe({g%%O@U^zsh2U{ZI-l4bA24$bfIvRP<+)5@r^fPhfVQ=xdo}Evlb%oj{ZIjP6C+E|=o&`H2vnwJn^+$G!A6b@KM07qxk%k!VTP<W>@Wk?o%|80Cy$c#3r>msLZ%CL@KJrRfGfvi({NguS(4*33w|ew+DxOZUr`_UnMvr^to^=+)Ib^t4T|SCD26;3P$p9IMo-gm0%t5ZXvHOzkqt;haQpcwPeSs(R|4ZO`5U;olA||RMRFXK%R6!q>flbP0Ab41f5<<qt`l*G%42Ebj?tRKI_y*on^HWsyJAesc5=_OTad~Xwyk+4J%56IG7bEI5${2_}hrU2x(W=55S<yB@#-t8xXP*FdG>F03s{v+gW@mpSNLe>`t9h`i&rW-(c1lF5U)okz$|coO#j06R2wB<g!EJcS;+vRG65#XZ<FG}u@JPPXUa$FZCJ-58(^Ume!pP3%SG{u{5N0B?_~?3^;iE~&8a{49uYO$8CtPZ*&yN6qCa#YprtFQ>_Eo17Le)G%IRKUk<CQg1GAjl!r;8?wl~4AA7>J;#TS_(|R2~3-5d_sl=tE>wU<8Elr>F>`!UKgwG=VCUWOIHZDf~sc>E`(0ziMti{gj&nf}g9>MFxlm@^3)!G9`vM1s;eIc$)1dKPpzZdzay{RY}{?BTan1x>o}N399u2wHcG6&Hqcr_{W)H8X#*~DJ%ghmWKIv1d0Lslf7^tdQ>~;1&pqM#lPrrGK6i!W04|q640VzG$7<MN>xz5qVXxM2F6s{MG=!uJe%wQW%jRF%*ktP8;y}iU~-3347m_3)lKFiOv+^3A0Nmg06}&#a$5YSAk17~Mia7JZbCuOoEQ!S2Og8!@E0Uz4N9-Nw*~}15MSdj96?R|1+lpa32ZmP?08dA01%>rLID1vs8sV3`V@KqAypCsgP8F^B{(3+SJ8-nkDHX-_)+qdVN}&~l~J8BTPDvI|6f=37+<0T-lnZlREK}Rn{-*+B=7NmTUFI<l^$1VKVmw!i0By<BbIcJc!^%edtJ|^a`GtSmFHAzM2{^SxFfMh(KpxpoX}aCy0ZRQQQCq&rTLN3DEG0~^HsWzvmNHGJh=ImQ!`RV?#k$U{}t7_koLgbn_2L3FS2p>7F*1Y&2QsVY>Zxa%ye&bS5wXn2CI#pJ!J``M037cnTs%UR<1ll%k4!BQvVFzWu#DPGczd?$7b5)B&`4Q&p-bKP-54;",
 "1|省": "c-nPYTeci24%`sk2k~YtKHmQ}CL$zJx7?nO>w-uUgcN$EfBpJZ|E;r)Jxl%9_Gxy07h=60+rn%&hw2_}5n8+M3+x|&w%0uZN4qn?G3FcsdtWQS*|E8=ygOIUJF4$_Pi+CNZgzF{K4T|1`qavEt>)>g^-Zv~y<1Pv?&t)^u`wRFIz?(<2jMwIYM1Z>`{AD5*6Hm}aQC*JNH&ewU9HWBokMWgg$|yWRPPwQ&9{!4A-J$(Zdgy3-UgJ}dl;f$(}t_!=8oYijdG8<dkyQHYS*zo)(q^zCOY}H6NbHW-zE%4CwAA>8MsRKcdY^yG;F?QZITl>e8s6S-_){3IpfrcZKMKNFEFW181(oD)_JjqL4I1~n5D#fR0`LATx^fqWjF{lLQxxJ5Wm8}yu*SCeOV7ljGG9X?QVxwwQ+SQN$=R9`M-s0MtzGew5Vglh6o5TPAps955=}}6Wt~R87UhK(`7?2cy@oY*NK}+-UACe2C}y%td5yjJ6kIGXcI0ox7O9OR*(Jma)Il(GtV${m#NKNM)Ze63$uGdVlcwD!@h}G53Hs-+n#NQ*87V4!vmTictEIW;Q(J|y~es(ttm>JSyP=IoYXo<o|>X?+7I{YVV*hH<;|>3J1e*tx2R{I<XyX0K3XTZo$d$;^m1j~3#!~%#epAKL&y?U5YKiEOM*XIw(64^;bu|3y0LF8Yr$<<AhZl(Xt#ZDQl(cncs(s0xpjD}U!yOHOzf`e>z+4)O4Fvl3zrKuN06+0o)v0_E}Dxxq46LKLz~o6Lt^;dQS7Om?(5iE^9XB94UX+w#m8#!8W*Lfv(!qW1*Qa|sJ3?<@iM}76KIhHcnbJ51wy-#e>yWrfKP)T5MGhN5a2=zA=vHq2a+=cAyAEj#)8ZOS4Zei5LOn5^fq^Z;DEqE?!7&y4S|^%c;-b0A@<=-Z+FDoQgo;s;cGhx9fVy$1nUA3Ku>UIpLwo>yhS+6+Iu;;5gdXR)Qy8AL(&X;1=wnW7PrLf$dy6d1KZ?5K~m6bG{-=t@d96h%-HD(E7Sp=^as|t|G0Yda3v+ZaQy+h2<onBGWP#R2lIV<=(W)Og@+`%S<Fa+jyRC$8MTM@VbetK4s=v^1frl(m}HKg*qosNXu<-7GFEDO_lM@5DyssVSmNfJs2cM86*QSh&v~nDHI#)?B4799E-)g#(7RnyP<ZE_7k=fUt~H|eYRKlt&9b(|>k(J~`L00_hh~qXK4l)%jzAi_dJrZ`BgYQ&>8}mODwp+De^kX>ajj}I(X+Z=VTPXxWwqkyK*W3KtU=*$>DV_t_1^k+VB`uKc`o=VSpT}iM3LZ;A}Rt$Gt#7Af1xn^=y|n`T&^8hqbB3J(yP$jMhe#ZIDTQ&Ya?xjIN#k7>p32nbRiE7tk}}zpybu-G-&E}km-T;n@;0(pra!zb1<#m9pD^M@(wS!eFHB%+@>f|9JSsPr0QI(2szLEA#AI80WX?`+OByRqNsBjmql>TJ7gGsDUOPPwC+qOxNgeOJGCSfC1#fBD9S(<&lt#u<3A?*vbR>5eKCXk;q>;!AsubkzUcNXB`dRLp6qLK1x11PKy_^dy>xh#(8|yA>}(m#ug=pyyoSa=ARUAn+p=)E(E}-XMpuR+TNTp}`Wg!yi{$(K%8b>BXJ0lDiDqJ|2s7)2(Hd@nq<pfA`UK+o!!3TGw`M)@iSK_0KY8^7n%cNOH~l->*dP44!CyhNRAbIRSE@z*&!&Gxe{5ifl@R-w&z<_+D&+e`5x26So~rAR(_fi`w4?r)8LUQ~Ar=v1IqQNC@v<mZSo3vW2&fymJF+*tOSSmv(I<s#s#X{w$WX7XE(0veb*!D#QH-buJ<h73s9}}ydid8)p?%%UTkun(QbL<+>TE1|O5LFNTVBMkplN4QqU}JNEF0Hd!@n`0fQ)qrO5(kpr#GnFyAHNdQFUcM)jl<wGge6ju`ik(YC`Q<t5J8HgTSRGZrsouI+m`F9r(A0%3qv-PIokgt&xf)rHsab9~p?PvqBVmoh__ZPc)gxmf8<Jel!!P3Ro*BO9j7Xt?DJ%^hd>QS?Kp0?9{rYPb47UYl-CZgl@K?w)Rl_1G>(W;VPR6M3axdZ&*?vIB@GbzG^AjV0=EB+&lDng?D^kd~SR$=oy(jhIR1(J#<?S93BFDMcPWY#@qUgfbO)Oths7@8)`o?4dPN;4kCSKVC(+b1V`WdqAJ>EH~q0!2CC3eZ_c2X#Sxez5FYoy$qzZ+I)6%#{7zyBNHa9oNBFvZ;xGB{?J0Wv476ULD0(BHW<u}r*#@^gFGVscXv-R5A+o%GkwYA@mp0Q&)o3P2Nd%r%-|I?*I_Q2tkVU84r>q>GEc5wPrb<u3|M=22UT2;yjf$Ds<Y1<6LjhWJk_}S4s&o%mXZQ9J=r4Xz1Gx*#hbdHAg!l}dH=F@T(~P4YGo+(}jE%pk*~DnzZ)=zC@5OBRdp^T^{DNb0EFaC7A-0qTS(;Aw5fGUU|Kb_{s@|iV+^Oq?#ZmD(zfHb_ce~$#IG_7@lOrNpX+`^vsuS=I-_?g3Nk!>&KfO04>$^K|+ci7I5uf#t`s9tEMV~SC*r0ZG2b5H{pm}{`!@n3oGO+@FT=)^e#AP%{#SzVr{6GpIzOofPS9pYD79l?4D)^)qlNzCxiW!oFR;wx!-iSy`9JQV^NsZH8pQxs7^6$JmP--y*%^CX>TmByH(|BWPkUTp-ZG@fBgKO4Z^FBk=M*9Oq`s4^HC1)IsoI%cpO0Kz_=**e8OvRs}Rc5P?%1txiNb+X>Y!-hm$%Ny63VHDK;?HFx;uW`*{~N-Ao-3UosuUqH<EoQ0zEk;Jv&P+pNK1GJA=Q+E8m!eC@8I|2je7CV+kU^1GcbS=w#n`d>}X&@lcgQ!^ZTA{uEuPYS$Jz0N4DV#4t9+RKP90HF8YWm6GGH=^y(<w{*<jPM(Kt4EvIlX1T8wSSn+EYyeiul-d9TFZHw!H=fn{G6M}j{6{Fb*)9GcTKu0XqCB&bRaM(xxCjeE1N)(c$#unEW!AasK0yH{>J%ZC=>YG(Jmd`p}WTde=-Dl>Es}2!Aflj!Je-A}KFG76ARfjw2J&umOnepD~P#o=*v%UPbKBJ@2;Y1bTB+hiJRd+;nr5-+N%;X|;mF~oWUPvVmvaP!dDSzM*t3=_2v=IyGe5H8+D<qk3qXj}4@q8^CsiK%A(v_~gtcZ*nlB1Z&><v_CJgGT{F(M+*Yb4DfYuj51^QsioF1Fu$-0#E;5+DjKo(l!w)_!SR0PCp@5R2@l;P?gYo!b|`m}z&A<M0GUMpTHX%JC<{p@KlQgg<{qV(__W3;fcp#hXf&jG`_D=w&RB*(xK(Ec(#j7?O09hpbZ&J>_^B<0`Vs!hMR&3`Sw*Lpa^`A?%J=DmLL4p;bftB2H@v(qOsg8R`_e^&=bO-XV>tS0p(^XeC2LYa}=|;|RydVqy!3!XfX$g;-8mk<pMEm5K3-+~`9bh&XWr#Tp$^wSc<BFS4eFi1tXn%E>qlGYxrE_aU@_hC>xOemN7m@muuYBM2byBZUwAa@OKCm|I+f&QVMjZ$waX7Ds#rGQ-AA|25(xiy11U3%hbRl$0p9F3-5IY>#0r2lk~r7iJwr-;pWTE_=PRxSzPIQGGLT3H0z8M=VEk2D_k;%o$_ldNT&m`DP5T<IP~x+usS=kBFXuaF_Q}=)njLWXxKn96VEAWt8#8jH~R@&)h@kiIm(Kh4;*IhTB4LmEy*8Ip+lOQ)mf=0Y&!lr2c%20m<msICLynn6d#q45qvT1`4MducBb8yB%^FERmZXI`Qxcmgrf_RD*}dJ&xJr=Hw^|X+rxk_KI7pDC1~6i*k`-hQOi%1A%x=AL2P`4@F)iD?CtRfarpmhKN9nHQjv_9;+e<9tWTD>XzD+Rwc0l1g~>5mDH!CDy_UUW1eRGK7MDW8r`lk;VU*HKr+kFT$KUeBO9`|QXT+Sf?n|8x2P5Y#7a_2`CF7^0jb(l#=~#%DwL(854&Q&hc}kco)K6L%t#KTkq?<9NXAT`N|7%ODlzV;NtpLxgWtdZ2k4X^Vg",
 "1|苏": "c-nPZ3zB823fz!2q4-}*NAG_dlbL|`cE5QM(^Z;!R1gxd=GU)Z^`CanY_rsV?6!Hv?*h!$K4yPmr*0d-dYi2~bla|nP#<<oSg&<&O&hn47TCVlh|N3da;){!39U6}59l_>c3bl}X8rCfY;21yuvgQzd+rh6_Pw`bIA~zg=GC{WLrBLqWV?PmJF&+-mBM1(9g+>RaV16F!~Ddf-@9E=6>>N>>sXv;n`a8F-zBKp-2vHJRDiA7TP!!uUefVukRvd|3}W*xi=%XWafF@QT%n&k`vZfR#0IwAf!(TYA!>inGEHl1T>sQ+9aqayu*6!|k=xz9p2Y4ERCi0r`qZ=oF%lZm6E1VDo;$3@UE9XA6(^Zh)7G8S)!EM6YYXf9UdOiWO+B?QS?8{E2%ELJRWxY5I%bg9F{?v{*RWOSxZd1%M&IU+@7nUCRbGu_Cq<}d;PU*u<0eK4B`OF1#NOTfV7zsp{|{{3WH?y&X=nSAw_AYYoZ~ZX%ccn0blYn%U%LUOt2HPsw1C?^Q}?zz<Z`UhC0rVO9@rhSNO)f#p)G6X$5|B$4y?`=+MhM%wbQONF`M<+w~cN(HSFQUyh{0njlA_*do!J-gLh5}0%Op}?cBZ+#3{H-y|~5)l2i!J^taZk``|ZZP7rnOIRk>1ao@T|pJ9~nk4bs!?mgV2(VnT7`nlzXb*rCb-tg$wM{_;XodP<|?Y=!HZ=5Cd!OGJsK_oE`!iM3$OSd+AtOxq=>%isqk<JiTZculux4OAe8~HA<JG#%S@5mdRp(}5&tH4f*fzz)f7hCQ$xW8e^2CM4KwZp0%qny&pP8PPbp!yX{CV57hXP}9ggA?n5R<EHdTc`VaA3roO__)Gg{y|m>1j1_225$Q*Hr265&1n}#Ck*%f!dlmDz+%QpXvvl#S4#}%)M_?bxPk2^zNziADfF=QCER!hHmoY*RPkb9Fxp#ayfTp3_8M4N?*6m~^1rw=f~(b_tiBF55QwN3UW7P_cqj0AG`1dys6V>%9d|kK`O%W_!JENtERZa*P3MlNB|z(D$YO~3;XU_WW0o9QU~m(+Kn|b-LS57HFbdlQXHv-k)tL6Rj}MO8bK-70^9n?;>f3<Bf?>MG9R%Nn$`(9q$IKaqj$EMS=TLNj16SXD_jOikoMi0BgeSzzUf1%C##0Bptu>!1&kxY<2_4aR1C$RCe3_2<6`Tsy2RN1=5q@><OPzN2dl)U*!aV%zTAzZjL9GsoPs2t@2{MYaEVv)>u2*yOf$@bOfbFWAr1&Jj<(kBL&~;$luA9o??g7GPmm2|iDfVID4)s1JF(*@k*rk0_#1D0_LK|2b6ebLW7%^V+q_>U;wL(T(wu1`{^3oR=i9ongSRh<!OGA(q*;1w)ZAk9%@lSAd_3Iu8KQk$nRQ@Bc!r_9W;hh0)ctViAGJqfDZb@6@{}JF>Bi8in>Blp_nhC_ge-2`Sh^0H#26wBGxriuZ;;zmjl^5mv$k824?;hg`UY(b8AZAVu_QSM5AkxG*(DMkykCOqv&+2r8{J4cY)gz$vc6-hQcRCsL+tVYeVvE4^anD{rA%4G*s0WHErjvG^Idh_cY}F0qZp*Y`Fyj@-6fVHYyj39c%LFa9O6QH4EvA|?xTjy+&B5t7QK}$NlqY%E)p{HYwv+36Lh_9g+*sK`xKHX;RmP9Xk@O^lzkUKlY=~>wbTIdtPY#DL<-5235?m0ApgLyc0*KGaQb?X|8sqSt?V#cav&GhKB_QaUS%X5k6Ca5FWP;U$4J*7fvo2<mB8yMy*P5!!AO9v@K?dW2Zta?Dsx(uw%Yy8Crt(mG$*_`@{{fdvj-;{6jeVu<&QK2$*u3ISmT;<L5te9@Vq0AQ+1PS>1bN<>n;|MC1+Fu5F6rCp4mHa=!+kLmGsnn!0Qs`tGI%{RdYD%5dY5Shx=<o^_Y|0PcnXZS#`O~n6y?w!EgW#4FkhS}d<_O*>465(=5n`2?Hy8dPh-UZpY!7GBc_6rj>T?+$&+*1?DfW6(Bt%s2R1lTXXEL2eAPuDDRV;vx@{(EVKqQupNaOIy3^gqV}>!Kp7oh6&xO+@Si?R?R*f#?c9kPRI_-&Ytp+bYZt9AGL4&Y{)Yp>>d~Bgxzb<?*Vt2UInGw$7nL$3)k-Y~kyu!}F_ATNj%`YxI-QCt)sVSBfD}%AWN+^HW%RL!+NuOzRG9R~lRDuB_aq6B5pw8L}DwX)t!w`UwzWfa;Ay#I5S4$IuTX|u{LMSbWsf6kPrfhLhpko?w7Ipz5LF=l)zOEEfpdS7%1w2N0J@1h)H$rF$u%&NyPcc4KqNEh5{x{Zih*T$|s|sE|vZUrkcLcoxl(u2Q{(jL?!ImX!mJXg$-+0q#9!~}C<xeh?#a8+=Y{7Ryj$<Duk7ts|j0D1IPMqgWq+WzA59Ur;H6BWkYkffGP$IwcXhYH79|>Lwjx~?JWWWjQn>mNx)!KnGd`{%GG%Cs$$^kYN(}wGrkF|QdXJxtSVAnHBM?`*Khhcudt@M1=`37+uvv^8-bd`YvwD-a_(v0fQYsg)afAZDQh6mf9ucy8nj~S6-O@Af?o4=3axd8UwANfFA0k)l39b^9S8vBQY{{{AZW^-`pkqQOo`0)SGE8u7>Y#(-Yw=iQc=U*58&6}1A8hq?Y+PI7Z0zcOFUg`!cI9am|e}Wtzt$}F}T!bMnP0sP0Li&3$f_zNxoXDAX&s<8+uYU9w59?8m=qYzv;Cr$g3`7r%_f%ZyqXMK&ONBeg!^U}^Pd$#jWY%|g7avOV6TG3#`r+~Sya(-%w4%>L;O8~u^J4fPSkJdXVPpF)eY|2J7<90{4XEAgQiD)3EsQ6P@%4yWw=8W;luh|um1@9;nS;$$<ErCvys6gyx>MT2a```n2+regxwz2G=itic_<i0?Ciy_s{kTt3L_Ne^VYra2JFSaO5XWb}t*|y6ewTA*DH_jL?<$Gu6-6#E^36!Y#Y?=b8WD!{q=m3O^BFGR+PfZ(!ztWee&UTNooXX>^~aiy<UGBKZ`JXx)5miw_&~h&Oq8hWC1uy*xhGx^gqr7@_3KR-hmX>})vwrq3--(sQuVZCW6fAR+<#6xcK7d*C9ih?IFRST{9{b+1+I@b5yZf;o)RMW@yCNq2~aY`GY^yBjJ0Q-eAB5f{I3zk#lH2WNi#~NSB7}}N8##deKgefjng7we16;YIP6)`w)*nYC<5&}DMSV0X|zG^j7Koo>xBbLnoNS>Vb>J~Gj1=YSiZ2>SGof4L9XCx{E7na`J(A1GLL(Y7Y<GDdYM>Kc(0tk!Wy$oUl&SRFOkVSve7j%KrnS3@%FP`sP@44^GAjQ;$h5^iO!bQgx$|8WxNple7`fH)a8>B;9m$51@ads4Yi20${x~Ir~|#OF}8?ojq$saJ(P7CleoB#0-h`W1mdk5Jp+dt_|c!V@U!p|ObWq1zMq^GKe67(-4}XbGh5!{3S3DuS49hFS-$(g?uPxQc1H^}l=plVW{ZYsfvD>7Ptt<RU=sM()PsCj$rOtj%M2Bh+azN@vSysj&&k%x9#32~TVp)G<j{UI&azTV$ceg4+O@Q!=Q^>F2tPwU=^Bh;Sjpnl*cqvjnUA3*<Z5gdpRN4{SI2&$Z~R1y=h+%NMdOk|c%v3|e`?+6fjA%=?_RrC=n}b=iSWSlg|&EBov9WmF?xf04I&x?Zje~vORaXZ$5uPp<B9og^RobNk|Sl1L~fDGZ$(Lj&d9U6w7O~RVt(&9ClT*KLmhhSx@lPt$L*x`5b+*o8Fx4J(6W`i(cS8lL<l!ZtToxP@p@dZzg~B}sOJ{f-rd%?Y1tAoG*B@9Nm|r3h+6n3KRTF+(#sSM@iTh5F|aoX|BVsH?CU$wI!=+QLFHKP<j}1?QQX?@E=Uz%P8!4Yp;i13D#XD;K$?0Jy%9acQnrdeR`Y=ZDJ{0Vu{mzml**w2EqI&dCZ`Vn1}6gGorNO;P>1s`JwuCaa=;~`!?z*<wvH>UJ(;Ds_AMrbcC8+)3G%k%J<LSxGNpFjn$bh(EhyLVZ>k4nz(bq-)m!`Zj4dMSL0Llf8za)yo3SRf00kg4=)nbb7g7V&SA;OYO~Ly_xd(rnH<>~qZ7WR_*Ps%#h)`p<VAPkag*`R5Hmdp<Q~AlNPYz1PrO?2r91lzZx6=k74)oNVT3sx`-`AV80NO*-n>5Ot;)n!B1V=du#CybB^ib!pMMPt?AzYQ7ir8v2Wc82_vPFbrz#C0ok1A~O@2=iM#>y5Ejp2%Tsd8ECoVAE(Y!$Mu{%(T?V}{!F7EYCdfI<)cH!WH+J!w6|>CXY_d~`w&B@CMM9hq&rB2e$)XJM{m&3nZ6>uvd*_auo<yk8L5c|_a^QbhdIS$IMo&Tj+P;^WeXaOhc?rNJhATv`<l8Dtp9<%^F?2I3$)&+z$3qHz(SO@3q9<E+7N_1&b4^ILsKoNO@N&q)Q`Q~L?W$z|!{0J;9nAP!?o$G0Ft?V#3ty}=d{88@s6Cu`v+uoxlUgMCeUjqD3&@o{+#;s!zl)d%OK$Eqd-0nk^Eo7pUIUj1d7Z}xm>@obDA!z!GVa5nO!9+UVt3`ex^DIg4S5a<a)=$RBEV?cl12L!PsF@8fXZ&v&+N~!@tQn@+E4FlR9%3)8D2H6$su&(&X(84&Y0X2193=ZB@3@qjbTo~)P2m%74g!l>P1#>An0NND5PftOPub^P5izteeL>U!}yBzPgc$$V$-v2u%@&jcU(4uQoM%f^xBd%%mV2W*fkGQ=aS}?Hep@pl6-sbJ_TkSx+lOlDKZ1od8hzl7-@yy$x8p?>J*;C2`0THOoMSwKn12AK6;!tt{*)$xqM4X4eM)R^!R73Iq+{0b?O?0*jPsr?uz0WPy=otg;?V&5j83VPQOpW7m6Vi$h<vhq>`6%5zUvJbla**mfU_WHxU0HZXj?X{Z^y=ST?=|0#xff^e_ub4jxt`YLDmWqt^<;Avoe;kfZ`HhniXtm`^Ui3V0wz_Q2IGU+#i#sVj+l<fhMK8WR1h%{LEqa}5HqAD{;tuiT2ZEqk8qY9i|E_qN5K*FI*X#L@P8C&DnalQEtr*(WFKQs$3Uuy77>QO!f)s!WqJdefO_P}1+yp-9NQZhfMf~=g_~(FT3~VFXCe_zM&{xvSXI*#jG_`lwp_T#d?(`he19w`#Cw>8ZJUy6wQ#Z7Q>*y1fbhz1y+?e%9tBvhN4aM9cs{PA>lY4#Xy)>w1p|y856syzKH(s#=HjqbTlP#i5sk5h@8mg+nF7b<2n?eHoIx6IBPVHS_#DPp&nK7@z&%C9GOg)t?uK>PDlKk?8x=Wxv0N8B^duINhqwVh(OO9?TP-3QL$8yDyhnUw4;-r5;!EM3B&Rhu4TJ0YS%7y^o^EcF#JIZ-MZA*$Ju4#lk=mp?;+;8^6ohg?<0?9Y8*?blJPdcd0bhjy&$7o^#{9}HmKj(NCn8Rdk{hGJqQLX!qgK(M73gXiPSMag6k0h4V=X8+n!F7sN+yEEX~sm3T^Aurs|s^3iZiB5t89&%J+_bs<=AGc`2RB|d=Qbw*<whK-tqwCJ+`*J9&e&$k9j!P)nCUvBR|<=x?quNvNT|}X;HVRtclQ};4psw{{1hk0@JY",
 "1|行": "c-m!IS#}#Z47-prPt>ln^!5JN7yu;Yr1@wp!CJV2l>6t;pRf8~YopCw>VIR+Guq!m&@P6J;Oy3BfP3^~1V`O=0-VkIB-qZ%-QCvd#Q2$@jaGGJUGKzN&sxCx-FwHvdTs43(E5#QxULU^XIr}oj;g!+={H5Mr`bLN>#?1n)urvYXO0Bxx?SMd^KB2=`>w6echQ;x7mbwQT~%kUo>E>clR(SPu~fX(C4J_pBQ<Z>Ev$~4*x1dqyWiG(fQu$1C_klp_H8<{)=@+9*2k9J+Ma#K<!$eNxV;USH7@EnXi%L-Q^j^{nNkOb_ZkYpSMWc<eNT(qN3SM@4CYJK2heo|e!^&sapZGo0dpnjW^>IRwvR8QQxe>@`!%P27PdAeP=jvo?h{f{v6K=<B6g}}6pcP?9)WX>@FR>}$B{MWGiIL?!9(x`E37sYL+wKExEc<)SKdKf#?9@(D;_P?GEds7ZOf0hkCEOP5$a4HIf7EG))l|g=Lnl?It?a@HG^T}fsed!j85;KOS8pZg`slp!j*wtY*%ug+XF*RTu<UKptOMRg@x;hMIMX}#g1dQoikhq1eq{|LK48mQpaF{>G?l)ACAqi-l1O{g78D3y<q29b}1GyIKcckc<O2yta)!hYjh<QEZt6E6W$lbj0?=hQJz@@7O$9b9wL3X_4?x++dV9RTU$N<V0P#9b!&|kSnZzR#&CD6VvjsTN{A4sPiPGS?8#x2DzL`w!VolXH;BNTN78W!zNyFuW+%m=v>8-i5&`NJ9sye3k#QYiKTYVowPu3M3#Sv@(^`V3_vYwDwBN@Ux9b4=@Y-k_q$&_4WZFww<blw(cG4Z{4dPBH1Ww%tQ^42uPvVYcEiOZDw3R5BvOBs{f;H|Kfq7I3UA=Edk6Eg)_Gr2E(at({^UyXw=$diB%2ET6WF(N;^7{a!-~J^*1C_R48sMsZe%YYa7Zn3_&D;&rF`NUz&JhZElcIa?m=%T>eU}90aauQNCyU0JPLp;XRn5`6Gc={kl7l+N@M~6g25%GBh&sXfSp;uu$|ca$%t8VVM=q*3L9_&s&Q;9YYx)#Xx5XXJ1_B_P2eb#0=$^YjEkW}_a?<&b%zGJR_RT8qP9pYE8&!G+I9}yf!S{M&=}dsNMFCtR^HX*2pSp&X+ZVE=Cl+*J3rU!AZ%`$T1|A&y{L`S=oHrd&?}noVf;(Pwg(TAD-!0kfie8a4yS~QbMpaFc^!OiBD~+1H&JI*l)TOnND^X*P!sVVU=%PRJX=N2jhac2h1r|zGW}LCn;^m+yv?JN!ggxr8ULVL}r&uKkzm+Dot39(7yru>NQd@nuKnlfqLvx!4p0iB1ByoR0<<af+gI=e$0SkN%xMwy;cb~6Oh6``;u4pGY;xN#ZqfwxvsXl?Obziz1)D)rUW;2=~IilK8@LaA{eRlNDbZJ9II^zs9F!OaGYI%jyNP%9^MXW_twIqQvoS}i<EKR5p=-+bf>l4X!dG5#zMVY(KLqkN7=!8a&Cer%WO|a1IpPQ~T9xBk7=b@~>U*C%852+gVWUu(CXDyp~CPTDIAh%axkTYo2{sl?u)4}@dDS+gB<@(Y`!s^Okt%wXY?)Cc<D&JKmmET*SiO7(!HQQI^7}#t)4%_N*>z$9Ub`YR_Yvl6%@eS*E4me#Q##dmL#5C!;XvW6b%e!^E(E_QbbNcg_hTL(Lu<W91v_&IKVB*@q=n7#--00-8_s2~w`#n6WhHpJRdc{pQI~AiXi*Af9g~V%f`4xjrn>oe#6M=b@y!EZSo3lIJ*9b5@ZT-ATX6S)M38)|WQ2V{nL{6R=ci?rmJYLWk&bWiIBMiJ9=Z#x`gw;0>{lJokHVS35^Vw*k0(mb+jKm?#*3C9OxVvUOc-YtHy}+(T8IDe6MMI8YxXKwmcJc<W*!JWU1;y(iyO#k@IXj;b-W8&kPm?x1T%C%{-*$SdKvM^4RR_KIbZYSWpqjyM*0}{QPX`xCxOfZX4H+Z(?&d6nSdI8K@0!29{c1ty@+lHvx9EIt3)OL^w?h7F!gAqJgKL6{|L?>m&n1cCsb_)Vfo`FtjcD#SMnU6<ooL1BP6vDZY@zzUf^69;#T!BoWOoK?b)1P}Z0<F%VkoKij2iG|kwPe()h*oj8S%ENsW)z3@wmcc6=^3BkR_-2TSe%nW2;7Mdtil!gr2Buc$R`5-`ix>Wc7S6R|SxRJ*!>3l?1X*C(5?Y(NC{YD@%mXaeIVAeV*^*rb9r_v5plsY{%EFgX`883}?nlRB;E*^hg$nXOC}3JJsED{w9i0BtHm5p!FR^1|5}O)av+Ic~qEa+`mBoAh=);rOK`NEJ`m_7&NT9mY>syT!6Kd5TVAIhFD-eM6tsgR#}TraK45x7uLuGfN=Efeg!&44e?&;wI~viR3IJE5)9R6QCEbQBVyrHM-f#@goXvXsKdt|?9^I(i*1TG$PMZBlNW4xYLRRCxqOI=+bwDg@X5Pd$k2TVDuNmHu0e@Flqy$I6bp#IpxNaNG=vcm%~}!SGp<5iGPyvbv2q5dYqgp=;b>UBpTD|Sj|JolXA&1OLQyV2D>!OVszDjpN9{SD=a5)o&CeKi+N&r7&`wZ~)aUrna1_!O_tR8}je^uI-n!O;9!N0E!XH&lrp4a^?!Z5(*?9oAbYFRkzLy*E*T0j0eO1jF-rBm@&DwdxPBA#@D`$g-;%YY*&LrY9N=519e~2C8Q(>d{vi2=dSl{E^MtOAZF4(Nw!4+tV_?>j%30SEl#fdjo9juoDVD;j%U{Mhj;q&^4u~DSq!l@{krn-Z_g}+jox*%{oZo}THl?c|N`oQmtE<-sm5Syu4_hWdR?$XASYDg(7UN*2D%V-Sj4=LMl?W$|X(aKq!VKHS@;mOxc7Pe!gGB#CK@VCeTid2p0CZB;uwb~ss8PDU*xN5!`vtq?;b0Pg55zo1gk@+Xa?q>wGgsU+2O`kWaPkoe-m4;x9x#sjMHT2lz8RN||Ryaczz%Ft>B8@Y#0Stnf7BqYo85|JIq#BRU79$3mM#iWB{hPetqxNRT5fS-{UI(%yx^RAf-pcxBmm?w)3t7#yRsuE&4th|}$RDE{nL<gnTR|7Rd>NNuY4;;e95LUf8wcVsvTIRCi_JJfKkm7(jP{$e$%sEsblBQcK?c|{L;H%TSJ3mvu|}K9j6m_7n%@T18n~h<_8P4Uh5f%ATIYtEGmY{HKhTK8O^ALegp6tsqgj759xqQBy-HvDN{;HAVN`F<kS2{qr@u4#o$`!7x}tM^`)16fCr8{HGo6q#)2cj^I18AfLuTOjqFFb{$r<e?b=@d6oSByF?qxdsgi)CWm-4#%;4GAF+ln<5Wkcl#q8VaT$Y;jA%6N{nmopSMR6C_RG93j>jYwnCF(I#8hBRU^V{>Si_V9e^91+oXljlMUCqe3Z-@U`{Re<p_q@0$ay5VJpfBXUr3GUD@a0cBCv1{rT@E0@e*Z<<NwfFD+2;z`ScEanj`1g{R^drP)CoZG6kg7-ku{k~w{XT^0VF(?JmctIqg$_nbgzgmoq%8U$jEHE)5fQH}+;fO%*5j1%zT>&(m+@Zt;ucuUhe$9O;&asV?5^%hZ5DoB3}|FA!+vnPl7~mFBEARlkKyJ;kAj(o_!eBQ)&*V7;EcmlFw+p<g8J13p<TikdOyI4m`#uE<rz{v3%2K(&nk0?QK6jRh*1->?$PAE3r75rGQR7KA0he<#=p$26OqQ)@)?O@x`JMLR#q9+XVz&?8B#M@&wGpO72E5h2>I1-whkzaDl3J|J-j6l6Gm(+nvtY`|Nal;h@Bt",
 "1|言": "c-nPY3yvK*4!clwV9Ecp1iAk;hNPr=ogM^>Y}+hbmL=-rH@|=X{%XJ49c|vH{TgfZx&Ax?=iFxr^fMB3x7mr!<JSQKYwPqQtZhrIn;l`JwR;1b4dRLU+G_;1hIh#`Yc>PhJ}%ew>u2`FrVq;N+kNlE`k9m1+~b^-ch}as(NF2JeA_10&GU%qSBTxyauqZ<F0A=Z%ufqVS|2O7THlR({azfAW@!*4EW{BqC}n}&aT4qX9VF0p?+K1Rc7UtzGW6_sNgF@APFX&5ba!jDZk;hqm&4sl;`X)#4m-UR+8uV6xyG2YK+2b0m-qA8ex=aauj4noD`VetPBCPk>D)cq?Yl&tVN<TR+uKg?;(zk9AFpHX357tpbMuadOHT2|Z4_qXOcS_UUeVmwxIsGcOW1J>B7SZNgU_HgSmLWdoE$X1x79JddC=WXZFXRSx{o^9+Kmuc@J7(iC7aIP*IQx>yqhAxv=M{~;2XpI^ws1khbp-dBKDO_kJ(M^A_C-5(oR@M$cF3Zg~bDd{e~F3<}Rq8Aj5je-ffK)(PU>NL~jY};b1BS!fERsx9!Am*Dj198CY5l%kVX!bxv$0!vY&~HLY8#_rxYL&WcNnmd9f2)+LZocB*$gEZkvq%VY0Op2B233^f!lGV*)I@V$CO@hJ$oMR~_BH3)3%CA%Z*%&^nQJOQ@`^9U_Bt=eE-VP_6OZLO0K{6yVAgW;*$Y7x|qSlg?%UNO-pNLv_rF073^OS!2)bqq3#4F;{wMRMv%*-k?Lz(zYu7I0~rpzY(*uu|ohQZr&rU>hw1bujs9J8f0l-^(EAcC8$zU!8v1*|)YY>tV5rP^g3YDzM*IrFLTbCyd@uRT7Ac8>~BM4BK|Iy4c)JPB5gJ%+<Ew1?h-SwRfX_=-Mb`V<&bjjO$FCft}ulEaB_SmDuiy!D+!7yHr}n$plOc#|ncTR$y)nEMd(3fpySU^4e}bGL>Xhqkb++40Tww$<~DnGb4<vfWS4p0s;kAcQcgpo}rFh;*zJ5oLB~(Ie3);mL&`sXH{0a$f7c-t<x+MR%Um@pOLHyUi<_rcmUc;x4Sa4z#h4c;NqBIyW5hpUX{rh1GW7|U_j!i9F1sgDj7DLRb}$>vcXDo*E!6)L8XEeO+VOG8LrV_$p%D#E&~f&ngR(14kAY86}yl^D6gS17Lk(vsDRZ9fi$}vE&DjR@uE)^&?JqNYmnNLGQ5|R`{Ymr@KUn{HHwzFL%6-^W74RNz|aY$CVsL}YtBGR>>d@HX3Pi4h1GP|wm{IoYf?k|GiS00SA5hFRp!Dnb`D>E+0#GRI=yP4(wV@wQt`Te1hOi=++uS3A37KBBGkt2<#on+pnZPm#mXjdT{}f3rm`m*HRzQYwIZmAB*jD&-6gO`wfKr^zJfVO@#7`371&ns4snv(KOAFG@JB7ispi#CyKaD}b<-**&bWQ`pu|p3lN=;ZuS5wyJkhFc%j`56>FOPC=CIHvTFjkA-SiX?h{{tLP(4I|*-j~awlwBM>a84zMAt*+hpDCxR{HF*lOXI*!ta+kG`lC%C(C=U>`^?LfN0FBNkIkgTX%#fR>@SN_$mt&=a6^>POq$d#A{(_P;>KX=zIjOPXHhUeFu2D?H^$O8$417{){vw5C#+YExeIwPk`568%a`tpD1X|r7Dpha3Qh+MD0mxVE64Sz=^6~=Xf6h!i2Ad*;T7RGvE>g*-wD%eKVJ!6^QK!pxVx6{04}!c&ebSF!2~4SAq&VR2sY5O;qF)w}gYt$IF=;D<?wWEzV$WfL@%jwPv^oAbP`U0Wy36#tTVRVI51E=}Q~Qj(R)<Phu<bRvN=1uL@i@n^UAjJW2!f`!*z=-i@B@2l)2DVh_Xo-{|<3d4SFvXQA(SLB2)uEc1H%AX+^Iyw6SaKPbncD`ULS%g25=3ByF=h5h}qMDe<8=@EFW<laiZXjN}zRBNom0<pgeu_z&Qp~BVLzC2PLURHZmA24pDk?+4kWYJF4O8{RNg?hcDk-L`PL|ZkbC?PDFaoBk~k$q9rQ?WJQvVfS%JCwnZ4lF|o-OH!Ls1!4*BM-FAa?a?l24_Y_7#UOnqU{lgvb<lAPgtdiY}fumO<nhkj!bgsBF9H;gb=pJ%O=!1p#VCpvEGYW)yr?Mf5g~{WKlhgoV!{HU|U!0pp_y?<27FFh{y1cI`#>M{<b_H@Owk|FBBCa3c{Rd80)O;H>}>k8n14dzdt4S6Jqv_Uf;qo^aA`F0NQQ+%yim=;vy;`i*UvvvdrF(Dlh+f3{QXXzE?kuznt+9N`gGv95;Im%{|(4%^F7ii5~~>Jiur^CO@D(e(<iqzpa(yVGo(#@Qlz(J;e++MTz8U&bWtrWp;Q4I9AHuAswgm_0I5JDNHL-g!4R|zH^_$><DiBbIm$OL^K;uATh%#=;FC=KKkAm-@>7t>pbx3(RXPr9OnVmH;sts8)l8GV@7<|%qWlFC6jogJ|UAQ_nM(f;~|HC(i80*Mnp8jZG^;(t02jBTO^M7t`pFn1|pluca5HrSMDP}>31T7%?#Es-Ch2npUfl$S|h?DZN&^S)dl1KF`_Qgnyd7k=fUkrx;hN2aIp4c33iK6(0~g@pj@EZ_CQ|OcQmn&j^Q_S?!>SGa(Q!51AORl@WV?>TPOod=~7?>jHA1QE;EN@Vh(ZX_VCdAkcWhL>xVM2%r#ig)ZhIq{dEaYb4uQM%JL@<pzvqDregT4)Den_X)yGSA^wsS8bXDg!%Z2nc0LfeB)7)^e_}wA;DQ`M#*Wbg14vDr0Et|WW3NUqW77bo4JrUs5@dgEm%LP*V}y$N&S1JbbLNfa<=$X06af-5uChxOOAm4x-|dcKK9HI*=1$JEr!!&{cQg{e_b}Qbo8CCs5eMQ|;E=0g#PkIc$%ltVrFdO{qqA#vscs`8E<h!`3FA3v6K)kUYbE!of}+)X0@3WiD2LZo+TsWeXU;CK=}&Zykd-HdW|V-_)k2^t1P)#2seP0ZsrPWkGh;@1_RfqFYR1tz?+l~0bLOs9MD&dT!E_-*lNS80)+cl!Uu7kXP!``A&YRF$MJR4$HA9NQ;|4*a8AFb-7V$^i8BjW%Be$B-{ao!4b-)=F7R7|==MbS|QLxq{hJj$<iaZCW;)D1DZ)2t*zT&n=5#8|jkrm)J%wpIdxJEzT<Mo9Ts6pJHHpN|5Sdlh^zAIK@#5nE|^BlFBX%F{CnxSv!yRYX;F@Yo6J7+9sw4InhoYC4Nm9XehJ6eO$h}xh)1(9HR{UQpkf~tDS<JAkF=(j<1#A83=FCeT@YmFy0KE$^6VD?IYFxnVb#WP4($6as<{TM;WA6;d)2Q<@v*ug88LmrI3pj!;j19rs_iE_md63`2aV1Qs4$;Dq-ErwkO%OXr9Of4;10eI}b6V`Y5Es7J%evb(g7mdR))J8C=oT09v*y(p4Kp?YP4|EXtpkM<8dh16pG}ZW^-`oJfmde)ryJKj`D}0EX-g1WK2%{%{6Ac{n*s*dy@m*SPCiMNzxC&QPLuP2w;(Me8Tw91{TE!IAD!lbQW+Ydupq&a|BBBi`Gm1na5JQnOL=cixq-oj<p`((5x@;e3gBu=(g!P7J{$+m7<Z`=GhG$2%qV`9U80-hvJ7drHCXm5iqml~~50gv0%r%0wYqlcQ#7rF?s_zH|sjDJB;CM10e$TP)#;cMVOd2s%-$;8z?`Y~G-(VY&vM~Ge=RX&Wfu{",
 "1|越": "c-n1SS+XQIj=WH6jQesHS>OK};|svds_qZHB0Lxj5<9@uzyJRGPx-&LXB+2(Q7LEC^`FlV3UG}xtHDv$?e%Z4u6c&Rx)W@3k1nv)b_47KD-fJ#w;7<O3hXyNKGx}V1FNNsn-k~iwQ=IT_07bJ^9np|?fg!i0q(b<dQQBJlf{z#f6%R;T4Tfg7JTf#K)xXmM?A@yb88j&bBwxuwASmr{V&e6wp+{BX9YtE?!H&cV_Zo9^Tv8_^Cf|G_T)?*J3yS~?Wo?s_H94s`-|?}W31jwsf`=P8BZM#gbY6XcKdRw)LJ=nfCc-_^e3^~vx4vK^md!U8ZS3J7uHHiaP)QjcEKqF1e3Pjo<FKt`ZBg^3k=fTU2o66YaFL;h+I3LweFm`0qb?DaD2S3qy1pXdlQ;t3v271#QO1J`o)qD>}v^JwZFH=tzAsJcfOf-PBE=f3vxfZQN>2R(ByX-sGGpi=lTo$m0%TL{tF~<R-bviv@vW3njE0EOJT!yax<M4PK->-<=VVbuiko^SZ!24Vf%~(q3^P>-V4ki!4P)u6-NlL3^)tFp56f#1cB(=u-;H9Y-eag?XFs4=Y>qsaTbj_!C~gMOQr<a(uU5w+7Z26X<=6uET^5)WzuV`wTxj8a#n3zeOTuMQ~rYRtx!g|Mq|C6b&bI%8XFfP5XOBPTc;Fb4Gb~%B>z6qiWj5*+eR8)u61+Fm<8e3N^#<G1G}|cYv$_y0L-k(#0RwYCbpo&!oY?W7}QCdYirgO7%j%00Ct)4pz2c9&=_K~Xj-LZ1XOm_mgOj8dt=!g%Hs*-)Vn><9LECdPuJj+y4UMC#uT>TTz!l_!%_A0)|_{TRkCfwiooKyP;&T^z{(yrhTX6C(xI_SigHhBv6az|A*fMo1+v|?I6RDbWj0wg6zdEtS-a*++jqxTdD_xFZH(a5US~@07|>$g!Yen7`oz3+qEFv3grPQXc!aitOJUK4jxVrodxr0c#il)XmkSSxCFdBnYbsCmVz9rEL<5_euyt!ltW|Q%5?c?80Ne-Vlvv-_-<@SAW`&1aT6qZUTqy>4GR}F}U&h#5xb`0i3o9-_i`xwO<D1u#IDLe`a6||7bJ|Wl!785+Txb|fd)trB;8UNw`>gOH!)KspwRRSmQK$(Hqkw`PrK~#?Vfw72l~`}@vHfo3K4jxsS2}TFqVbJjF?48!Vvpw+XSwDuTubB&km7EEWz2v(pI&V!O%wJMc4S~{EmDMx*dP0#7Vl2D3NZ?PFQmhWtNZ}dZp-aeCyI?BbN{IozZld<p10yaD>S9S&XtZHq!Z~spep2O$@EHz+QN5#lUd5XR2esntmex*7rfJfQ`U8q2UIww8=JYUNJT5PF~pHE8~ZG=>CTmD22knzE_~Bex{Tyw?NCTr#7D`%^D0PFmF0j3VHpDgl=9X2jxo|Q>LkmJ$rB4p!)0>O%swQ8A-0BGNv{s(je)Hp_X{?cTn!#an`2fz^3^LHt<=`o2{fl0>-&TjR3_WPz8a+Tg%}LC23Ag2s*ALu<vf{=FwESKDM}IQS2OzU!GT(O+SLhbMtXqF|H<TXs19LQ2uG?jb_UyLlI80!GQ=Sf?%^CebI>lG%Dhe1ez&m2h!#4<#{#pckS`{$lrycGn}HiGnn_hlwSvANv2|9LY=uHFY$$sKYhss^Ra1cQrvV~M^XseZm7WNJ?Zlcj*{HP1;ETL0X1wIsE;qzS7E($Kzbv}QzYNwDS-?=8q=QpJA$&;5btNK0nB9<z5IDijo$9n<Cj_zI)CpU>xK92D_!R{`Re%hr0_(|8H53dCt{RT7Px=92lzf2j&?CT|=BFYr-oC*hEM3iDeCGy(!>MUUj6MmD6$*2c9Ru9(#}Vz*xRCl-VUQfBD~4tluh_YGfbw->=69E07G0(^=@GCw>)RaRVTL24B+jfWXKr!5Zlq+1P3BOlvTAB8Vh)N0f%T4+%w$d}@MoLYrzMG;azyqrhTI#$xih6<ifCJb&j~||Dp=izm9~sz)_RG^JX(GRfzTU*9Fplh&x7smh@8kuVZH|6!4W!r988=UvbQ{>mV5yLN?)y62n{Xuzozw|cG){a2i}h}B14IwHR*@UqMFqK)OH1n3aZJNS%T{|%Q#i9(+UHopR6OyiproL1qib)a~xV}upE_kVs12QXmE2k3+zxL20PPHA3F`4esmu5XNT^?zF7?s`?_9a0<j{%5)KOy5p(_aO}!{!bPbm875RTjr}2{!u>sNJ+dZwMsITBwL@*3r0TW{1wdcIl-LLxvbes^tSOU78-6gdbzTAdS^`TJ|jI8c<8d#Mc1(;@|TqH_47VoyijOwV-nzb3?2pPZ?AwdzAjUIj)IYx`H0WA)>F6I+5V;Xeq90ABy42H&OmhxbmaVC)kd0&XNAZ!G`pYw#F%w%MpAq6J)u_KhF@GaKnc2lm%Dg(PETTc)Ts}(nOT<i&*E35&D)OvH(BNK}7oOL_90)hV2{jRHp@_Cl?l$ZCwvL;bwEjofLEBVe2iQ4wyF<+CQ^bw-ZU5#yVBK7Fm^Mb7mJD7UET_Ug&LKBKZXO{^A2p3c3Ljv8IAixF8o^v<z8>8ROPT6@Z=*P|;2|F>7BSh~)AUS7n&o@(vx<GI+nT6qs(2odv-^o}H3XQIVP<S9O3lr+OFDFC4S&C3r=0+jN{dzKCRLC;kO!&;e;5G6HFJgk>?fd>irF_{OdtCgVXm7>(sc)bZv;Pl+k?Ey>>k9s<T>$Nl`f;l=6FGt7`I#!C@XToW$^BOIu(Mh_S<7D^pd*RQVorQBSXR_1aGwr`IQ`ri-&r*nWNsbt5LOf?Lfsh=Z804VFq35n`bJ1=^~K$%R)~xxG1XSaZbt2`BH|zSH!=;`aK8Z}_T_h&4H>*8x(;KNUV<I%<kr)-)6KnP2X4y@M%j>g8e2{RC#@>75IQh{u>OqXPds1OiTq|-$NNu!Mm}dh<H9PyaGj_>Mlik8X-i}XozULMd9QCnpl+wV8e=)o4SJQpkibr3XUzLsc>I%jVOI3r$rlUsEK!~y1~Q!XdIZf*3u*aYne3-C9&C+A^}%HRuZfMVv-a1LEHoU#em-7(i}2?*;YD`L1hZmhQM5N0J;Z;0vxbocpfl6(*&~(xRRo`RcadG;Orpk*6R6|Ot>4aW{jOWT7YppMjvf*%>9`T@s_P5b@X2_DT49EQQw;)icT~C)owk3nHzqA(A2%;7RyZdlMrGuU#l9s}cd(Ne=u@iRes5ObuOo*68xyU(Qi+tzy+d2(irfZ{KhN9ACPz7yHi3>5FSNDqyrP=SOd_><l7OU!GxnZ+5b=pl%50#B^PcHc2dWXCN6NB?4Vbq+DW0*i&O-uq(#4J!y?$?l;8a#<{p#~=L3de3-?iXw#YceB@4SHddaB<GA-s>e&nVK&{l0~i&gfSahS(IAGgEDbI|0`HTHbvn%2G3I_4VfZR`1<oy{pk`D@8hYX7WaX>d%{1Mk%%5ki)LL8bTn8%@!tKPnXo?7CQF&hSj`Q{N74_Z-@RD_<PCuu8jTw2TLNQoi8)1E`mAuDqN)=x<}SsgZz{29d)6~yFYtvDAXPABC0Wg5g4^WTpJCy#A?esp2||N8hrU5I|@T<t}@eH08Mx3=5n)HUS|&VbD1fhmkdzBwRZ-Smy)5ra^LEkJ1wTWzYQsOEULP?wSMokOExuY)|Y>Pzu6<WuFW?d_?z||-#oRbB`x4Oe3{IIF6x2*Zj>SjRNqGYU^_&C>LJTz)Ee*|#J(-{;xvL7jumOYBMrCxTHfVFpZdL}DF|K8`pY>jTEo@tNwM^05zwLK)U;&zRbOshUU5;KDN@hZJ8|c2&nJ`S2wZ);Evk0wU)=uvRl>XS{1e>nmO^`OdVF_81V$6yiMTIEi~1CQ<ef^4OZz()E$rLB8`w46wJYqWywBqc(dYVl83ghkrvDotfBIL~J%1b8oPmz-3T@UFEv)i>eNdG%Mk^d<{deFkzZrGqx4lCBR!dh`s_tXG%h#>TN8h;S&Hp!hFF!wE`1xf?-YY58@wUlme^Ov~C&2USNcg|VzFA&mbZa-0>g?OP4KU(dkb6q3!-}IZiFEdPV3_xf%KY~8=Bni`ZbYY5A-czfLgfWlhUofJhLxGWf2cS3#cn~Kw|{$Yc~zsY<$>FeYj-=#_38Kb9TK|H{w)Q++-*`vp#SpLiDj>E-`RUNVrqYknCcic{I^A&kDoVD_hZBqW~~B>{J)>|;kM?dmJb0q8(6MFIgt6``NjwNcP)Mjjc*)!4SunTs<EmlxcWXpEmIt|pw4H1D7f{xpA$=#k3wAQAJnG`%m}5JkCRJxfbtoK$j}h&)IUbj@}a2>)mI)Jz7@|9?;o{4bUsO~51Zpj@xAe=0jdYZGMu{@-QVjNwb+wR#FGtw9XuZVx_G?0Ppo26_~2e7DUQZ^)Y2J}%2Sg9(=jCc!J#D)oE$@n7-FED_%$TrA31t`8Ru^I<5+>eA3p8t#Jmz?4Dp6i1D*&n)uNCEW=m+0VEJej-r%$K)uq6ld<4&$3OO<kT+t9ShKCddwU$GkCWaLUfm<1pFl)LFCpBb*64yt$Jp42%pA3&b5-<K8#Y69fAC^?$Cb&+QiIbhXeAES|m?=9B$pa7Z8EVOnqj)h>hod|gw*e%NiEjf*3Y!`ws4*z$8Wh*lA$0&Bmj_e%CNT{KIz+uVx(@(x5`}c*BzUXlsrZ=3(whhkcm`4runG=Ah9beiBQ;(DK?DlW_#hrwK#ej_0a3|Y9L7g5)j5jocS?_Pu{4D9=#rn_D?v$f$?Z|Z<7>+tC9H^cGptyPvRFakFGkeLEviU+gVN{(RmqNKvjCTxSwv=xa2+G~aHP4`6zVF@rf)UWTMUa$S2#?e+6H&R9xy_9O$sBV8$lrr!sz245@;17rchON?%&@NjxR_!9@U__%xULdv@<G=PYTZA2&39gs3en!C|EZUQ=HXk7J3iPQ_t-O5Qc?>SD=F3M}f~onyn3AhoTPUM@U#WBBE!IB-FNV8;(Xq^bFLY@`(bM^!#`xO>ZW}S%>;7Ux_SD&yT+j{7|E1cAM6?KmH*bi#Z{tIO~AB$`#;Z;Yn3yAete($@9Vm<AK5+q7Enz_Xn|2!3Z&m54aBmNm3e)4=D{Xaefr_+oIqpL^;gDZE-VP644ETR57g4Bf@~1EU3}2D9dh5WU%6M&m_)(C1a%9r5mwdz2^gGFJJFDoGZ<t8xmp)x+laG^az&G^jlSp=(dA8Uf&eAPHT{FXH&Z!x-dNh2YI>Olm&RSlEO(bBBE!+X&L%D;=G^hJj5sML}y*Jt@`l~bA(UYig>g%BBE!YCTELUTtP^RfQTv1n*64|N73;4v<(#tD=1nMLxe3K?@@b#V&rK-@vfbSseZ17d@U2KK;%9NaiR?Pa=Bu8^~=?&2~1(IzYhI;xqWnMCSIU524iLnDHIFmrVD9LFw#IgSCXO8-bpQuKK`+uo!3t4&@s?yj4*JT^iZW?J?4Kac8Hx!hjy}QMJRPFB&*h2k)hw=dN{6WeK{<;C?{(Q<8Uy_5%Cw_r5VfdU?k@f)Ui7;wH4L;qabbTICAsf7&c5A1?#IaXpFiHX^w3aBzLGV<55jY?~$@47mi{T=9U+JOP#ce!VaoY_47XrusdxI8^ewa!-+HcYK*^}uei*AW7w!T*iSeAxfiHMyWUInKIOvk7o*0#isC3Ko|HRp3geA&ywEwDcXZec{tAb12)xA~D(pF`Ok_pzYL~NX_cM+lFKr)(=IG-~R^pY3m{=jcbOH*qh`11?437hLS4|Z1<s^ZE0s18Zy17_M$Xx<kG3EsFO@SPdbnPEz(m*I9*e*0$%}E3m*zPHT&X3{^>;Tp-&y0zDK)oS^2V4!-irQTTGpa;V8luveAK7|^8t{oXj-!LQ3Rf^j*oPFI|4t9tbmfmB{Uci5YoLPt_>#CGm^OshsxXPa7~#1}quN<Sfn!qaN;SfvtDG|15PGgN3nw>}*w(>phM9~6pixVTTgNdZwZd|&n1CWvW>RbnZp(4|+?wP1xh2N6XvRmH3G`5yJP`)x<QV)IF(#AvlDX5(G_$8t-N_=cN35aR2YbvAeRH#FsX<BQRloRI6|<U{EK^X8W5ek(j-+Vd{ZY(!M^Iun<D}Btrkr>N%V|PHk{U9q6vqyuI-wIf;k0qfH}G%}FG%GiP)w+&lcUOF3Eoo|3zggEv6Pxs7Sed`#ys1$LQIi4L`=ckRrsc=;9C)jE3z10Zi+&B<L0Voop{z^lO3kmqy`*y*rKTlA5sx<s)9EDa&^3?ooRG}!rtQyO8&4bBc|XG;P<<#^NwBnxxOcywxQVAs0w^;z5r+O;`1G<0`_TbS}f$L)iOegg@Rgs*1T(ZKaX}&NHr=_iaJek)Prg;4Bk$3`xL~p3KMpRia#}}@Cxo4YjjsqNBGD8`w{=&lG<5yi9(vipU~EBiBVc7s9sncllxNHOU^eUqPUO#o>3w@D9+++_mUd+(V=i%ce#9rGn@88+|TX7YkXZ?;;8MUxZ_UElWg0HGwjEgTm^r%W|RACtfp8>xu(>pJPIRfmMhg0JhR)Rj}Rj2lFyLEaVzJ3^xQf~mqR2doPkJCc!zFF&Z5$3>AAkn(9AqRp@VYeIjq<G4UKmuiX-a0DRzmNrKqS8&UdBB8i5l*RgH+~87T5b{iTY~Qd$1#YPKS@5HZy#6}k>(T<quax$oks;Y3XF2SC>O9u`2vw;>fC#E2=(Wa{eth8asC-y~c5A||rdEaI0O_L}56IVe9toSJ?{>O3vL6cTvbimjic_9%J=dK`UEc%}c5&tfV-%^Im^v=G<WS5Yx6T-IL|9cBG&DAh;tS$PykBPhv1oR_v1as5%la<DhWsP6YnZAePSa;H9=pcsiAmq$ih##gry2ZO{-is=c{m0=%AFEo-G^gWE=T7~#}aap7JqBP&B>CY<jsh&JzcY>V>>1SncvkK8O&SGEB@2!uXx0aEF=aWV<8$nLul>D-q!+&xT>fo`Kv3sVGl%QN?vO(ykDdS=JwCJA|*HqJG&HWgWl1(PcH|r*hm^LTH1iHMsN##XUN^DwQPL$2k<H2LNhe|gF0}jHecMyZ=qFKyrQ^{z{w6ym}iJ?L9n=Eu<7gx1f7CO9Aiv}CJRW4Z8fBy5I{|6FIr0x",
 "1|追": "c-nPZ3vysNioDS44T1h=>6rUpV>1(wT@^FYVOym1^g)n-s{j4>-}Zk#dRzBv|7X_Dwf}s;nw@U@e_&0bkJJ1|ntL8fHrHGMtvNK@_uYYPTZb#PzV7IWE${krV2+X4y~l*DmeA?@Xtr^t&BXSalUT~v<{6UPxP|SpdVF{H71rCf9ZQbU<8a;E?y<8IU-o{?v{~m41DneOvr&_6yKNC_W4Aa{#}@bf{t?*R1H3qkFtdI_MFTrHE5Lp8Si{<MVLq&n#PFZ6jwyR$vqQlG=NdJz<30tBc2~}b`|TEBDHPio7T9cOt=u>+D88O^jK4wb(c39-k16o_x)02C90!}J$K$T8yWy|}t*sf|eecxI>1zczZPX>e<k|`l7FM8*o*<5xI^So_SbKFld8>Qu(4}MU9##n3^H3%>4qHgj^6Skl<!#%FahRmG{;tvYaZ3<O-dN@|C?-JjduM<=ZkppAmLqA<X~(?20CA}&ePGXZa^$fB%~D6_$E(&FiCHVN$7$EfZEnlO7p!RKf!ZywHJ_=CwR4?$?c4x;teYU1Aan%7OVj!V(n|a{Q~XcxM{_WHm`9$ndry#e72w{ZM#5=gp=;w&Qp0@&2zv|54o3`dkH(SVi5NkY9waq|+qLl2-e7Ax(cUd|5Aztl5}k0q7z>-+HN#r%B+3g<^kDQ3bo5j6UOH-`XL_O6;t)W+_dsznC@JUddlfoYco?<<8z^+8Lv$X^9%?5~fn&b0bnMU$l=kKw@a(*t^)s)-f8xe@&4ofKp<mco>+ck^&Ghr_r%-UT2TgQ8>!INAV3hQ>A5;MeYI-1i>yuxuao<{v;lZ`$!<KVkFV>8$LLUTSuf0Z2YK~xE{cVXl7D!)BJ8TPzC1$%q6HLG^V@GeP5z#NLP~>2{unT7-wtK~^hK+T`Fc5ErKk9vR+?bCs8~u=b86)i%C#m_yU_=gVU7UqjpEI1yz~p@hBIgGNj=WkH&YX1T4RNarvsH|PjT~XHmQmOpif*Hfkl1kz!+5uZ<Z{HIiCpy@*G}3C#>V|hp%;vr7^3WvLhtaA7~``p<IpDZu-t&K(KFcDbRDd31d%)}bUSGqeSsh2u!eb?tYE@x@>5)74<mq&$CmLISFgMMIhm8I{=zyUrq*?sP4eIXy~TVCPL&~zsrkU_nFaVvgZ!1EENd3nKJyl*hpE6sVJu1h?V2>Omhb#F0-TQ9y}}8S8ZEoP^0(rS$u2rFB+IyNii6zVej$%WIN}&!?uwT!Jj>pEUBOmdTF71Z%25wlF7u9bKZHfA904}w;n3rx;$hpNJZ2KD(g8ScVB_X#aiB8-dv^9PQ^+gq${e9~yA|NY)3lH>Gv*uGGE`&!hQ(Hli9l|7fqSMfnpa_<1SQD75{oShHS^YL3B@<s+mGHco$dluY^y$vTp5;dW(`A_RT6v;3@I}b&LV8q3OHg@(tDqgb*0k84x@kOC>JS%FeHYRq9~>+T-E)+qfG7{-jEjMO;*8ZI4kRb3246kQaGQ=Gli8!`D73e>|{3UBe@#$)j1GpERuK3mPSikRDLgxNDR?SWye{SMI&A;Q3&E|t7K(#_fWD`_Wo1URDk(i{QMW}SKbGXN7nH-2D-i9ADNSiov_+sE^tK90IYWBeZQ^nqI~_8AhrGy#vjmr<%Tcm`mf;oTmzI<^A1lCi9ppSk?g({0QHfd*iwJl!bST;On%|pMTG==nvF7f98RFo5EBH=xd;G0u?j?HWb)#+W+e(<j^aPb8B^CWgw31D2ad5-F1l<x!Ml(A-3=a+C-00k+7MX!=1AmHQ8L1}Uz*cZ%5b-*G7K<#4`qOSyvDitiOc=T$e5+YCSm6L6xbt`LA;r@AJ;vArB@*@mrxQ=;9NVHdU)*`gnpCJ=gr&(j=zJd_iCl^zG%jZl35ZG#5hrDzhKoGNg7s?Q8JiUkzT1_fvR>?K}J*y(8cOV0A`sKK4-x}@L=8o*HO6)aL@NSbFlzlPKh&2mE`=qzq5Fcfh*i!s(_WnK$ypTs?ETi;UhBPDH}&+=9LddeHH2nSN!Maoq`o)ndrz=w6i>T#@t87UwZU2`^-Tmx@#o4I4%~GmgPpWvFi2_eNSWu{^M?{cNA)I;>x$7Ffk*7ZBUPne6l?7is(Nm)5@O|x-$hIe}O}D1!z528hV)!Xi>KPqYN?P3nK1Xh4CREo=a9K_fM)OP&q4f*!)e$xEee^s)!nvW(y9%WxOp$_Rw}d!07(NApgKDQ$r)0KKH*}eu=7VjWV++i5T(y)pgMRZ2@Lv{HIEb09Uy%>LtyHYb?_PjYRT>WoG#>Qkxza?zTvCW+rVqYuT9!Le*c9{mZ0Exj)s7TjqlZdng6U%t}9*{>rLQAV#=t<;6HM(r9A1s}};sz42DI@ASWdMXLfog2ftPKBv9P@IAE+nA|gaR<*K<y<V`0SE@gwlE0^`-&Bf8dp&tzbS;HMz6w_61BoJW$lCU_2kJE`YUcg6g*&|-wYX1v1s_;8UVK2qqk<qpdXL(cuG;*sSB753pvz%49^flTwjxA)UiltOpcZ1j@cXG!d%E>(IA%T5bx+y>xDa*XeF2WxZh}gB1FZTDEWxxzAS}=dJeDJ0?lxAw-NnOIV)bH#9rb*(!Hy7c@;p^0je1_`ESdA!5p_zu@<AD=9w=e+@$qCU-zTBf(9mKasrSixzxb)-z~vUNVhCHU9$>HMd(Ei$uh^4so`ad?t58@8|D%d|R{nfuJO|<oZts1PufZa)mn!09E8cpLx~*9`f9dj9v5s(l;>rQGStU0Ttk@AUoKa;cGXKEZ$+EFURjVDHXKtY3SevS@H;+gb;yiBk>awg(i6~z@j_LFLYWxZ~sMJQO>DL>Nin>74l!#)rxDhNiZ;?w>hthsN(aJ$tOMe;f3*0oKxaaNlNCbw+_b=E+F||iT2qKSiMbQ?<moHsN7%PDDZ6YY**V_*wS!fniZ*^RsKM!3$BNvj+96BExt&`7k@WrTQg2a(7<@1>pM|nI~y!`TIr6b<}vF)N~CL={VK3-VD5}^V{sFyG1Gg)8x?=9(H`DA(QC;b{K<>eQ*UN@2UTHYe=&Bn{1PEZfj{gXPN$c~5UQFX68Z&>+D8xO2UXqckEl=u9Y;twOkkC1UC`jc?O`gfxFLK`WGrPYHJ_aDjTZ;uV<A65ol`58`r(rxtcTM5H$If1cauY`kK8b%wB73mjgp2y$!<54<m%SwunDJIvBaVu%~&8t622NKrR^Eo*w@1OYRpfC?VKkgU_W5mF7al3&3r6V9|_*^A0YJsm~zOK7x0)Q3~N#_fMk|S;)jm+=xJ7y6fFo}kb;b%!2Um%i*OFHV~%G?3>h^p&Dc8ed4Y*?XfB9d12@$zVT$a(S8)OXk-!hNEsfQr6&onldi77<Cr2Y!yE`$hlIES!Ne=?q$#JNOxi?|PFajII1G=IcOAeg3ImK}EO|arJSOf01bjch01dowIYamCkSu*RJE-)J<q<uth{8fjc$4q?hxdg8p1(4#M|GB&AM0qi=-78#^Vz;(g%!x?3a-ACfTq3`zS7M5l$lcH^4bHCo-qlW+#>Pr_-;pM=wzrR0dSjG!Kx?<>wQq7V4+Jds-5T}l>bh|`|?ksD26Ircg5qchz0MSq-uc!xHc`s|B-t;hWv`!o_nh1M4Vk2ta+AX9ydEh3Vz9*~fr<J7#@ZSrotJ+B%iIV{KMW3otj8?`9g#T^I<iK9?m0hNT7?UJAgjTV^+=gsIg*>YN5+^wu*mMzJ$<`>V%VI8y*c`-ano@MeXL;_Z9uG#^=LlRT-iKf#-W=Pm4Jtrj0M<gU4{BHg+3vDoNlcTVosT0x45rDg_oB=*0SqNIbT1iN$5aIBnJJJlDh@_TtN)z-IeW$Z8_T7>uS3fDCP-BaTB<PcjBMB$T)1F#SJJ&4I5H&>&q88Zp?Uv2<DK|u721!k%%Ls4E1NOjQNSuU*gF47>NLU!@L4>rx+0Ucn1lYFrfvsa-t0jsiPmI6Nv6_hQP@D9QIUvOq(0~_y^qd{*a6KJ{=AiXtek4Sig8~Q=nNP^d&Ep(;(Ae{%#3m9QWb~@B@fVAzxe0w*01y^bSVxRTM;r>DLq(hcK6?C<Kf|5DI&x8XFFW`dXo=FQ{b^U0=F>^o3fW;go)S$`ml#Ay*B}*zflglRDq?bx*&pUQi>63gqN!OVLP}9yi{EIG0!$M7+LO@Qx1>utF(Q<RZ<4lVVQcRvp|#hO(Ax7!+?A)qmb*QPG~1qpv)e7n=-%f^bpN;BB?&qa^^wfDdJrLrZl*+n<mjkqNT5NP(hI2+lqsggImxr)M2x^Eu@bC<<ASNtz#z3rzN8}sa<VO0#UkRv|M)*<$Z9!^T&38|F&G*Q4S#0{luMJJ;nDJ`%hA}F@&)`(Nt=P07!0TSup18MjcY2*C~|~xJI@>^;KbTdZ4^5QcZH&;j8Gdt;D>t0;;l27$O@ro$(E`q+!#opgNR0K%xY6<IJrE@V73PHjK_FB{)IH3gpn!?P%W{QeIPC{mIxP2iKh4*WJ-xmurnxI><OAhho~A5{6Nn(M$@7}$zhCUM<gX^m1gPrJwIXxf*-7RyzOvvA>nf&A>mUZA%SQO#BTE8_Ng~0|I*J--bLIDeO;;m)na<hzzH@N4ws2dhywWc(~iMB_O)C9<3(>WVj5}ang%XJ(wcD(DtdIEp8}@guzWx;r7`%87J7p%pup(YR-oiSLgFY)BK=1nC7njC_N2=e5lO&15nc1-sQblZo$yXG&`7rWE@@K3{8sBBAwW%rA2A+S7qvQm6b6x(FfEmmKT<~|-yeA+KIUC>sknVw#Yu@Q%G^yn`iWOX79S-~lnFMQn-gN`{Ud?4M3Ii0LM4bFeT4gTlAnwTSoVpCg!ebH<(xX0Mp>=EWcu?+nLj4lt@h6oDU-)<v}oDd1@g>Lj3f{iT3`GNRp1P%nj7&6Wfx|R@6bB_B(#pDq_pshQVYRpg{E0%?Q9}fIoV`s@ab-u^|2gb6Yklf$zDj@IqZqqp$>tIU2#{uV}=(Ut>;CB3GXkg;Jl;pFme>Oc%YP+PTi8^fpr)-D(qX&lJEf-zdRKl$PQ5e{(AW3&|YWM6NuB%q^n|llvqqX=)Bs|$Gt|ImXU2bwCTF@bn8*fNB@jAeJ<Pj`^jyw(`c|0%Q6f3FjTqCx1vFpM;6Dd<D-L+slO8q`aQTgc!MMr+{m}}YERM?>1~wL(FH?dtFI?<!CBIp!9<av6X)dw_vo4)FR|q>BA9R@lCXlUk~qrAV!D3X0sB4T3KUHwBr>?zJ@RfE0)HeiuB}QIL7a#<3M%k2N@_w?JDc}|q$c^E2{HABY)DCuCs~t;kKB*$nN6}X{8#@X#e|UgQp=>!t9?F}d^^4+edBgSlW6ccG6ftB5h8^xUQYpy`h>)v%W*rON0bN%L==RSPAqDA5_Wx}??3<fe;h5F9{",
 "1|追慕崇高   追求卓越": "c-nNmS(4?rt}HsC$ZhPKv0QuepT>hb9H1gA&qrm69$FGbf*^YSzyJ6D`v2xyz3-nt<$tBNv+Mu&^FYH^>30zueXKeD!rBBd@2=B<I?rgt_S)UCvg<y?M%#q?y`=&fcNYI;-@Prq@~$!*I<xIgXly}uPk-m_r#8K_l)&0lKU&+nIab#7k7DQk53KcW-|WAgb)5MZHtOk(Si46UI^2m_2dmyY_+j??+4t`uY3!3eqm+ArE$fT!E3FoGWt|dO9eplhyX>o1tTQ*UHJgT@W6&Jydhh$Re_(xMvI83neeQSmnZr^J`e&d0hN_H>`|M=~I~MO9^N!*)G3RNw5j*Spw9Rc_-id9^kkQP!i;!LVXRLZ`Qi%nHt-kN_H`FESw9h^RBQVBo)4#&Laqwwl#lzM;g%2B}=(}vb2EX6tvyCBa)k>_NHoCCA{2RK_r+TtatA|)!C+=Iz$D~aoWnr!GQ!C!Du8ejku@S_*rgfM-E?5k|vCov*tL$}uVK=7sRDGBhRJ%4L-rsG@jYHB4rrj}2E9bg`wuQ|_8te78>YcMsDClpuC2*@CTgQ#qJa-Gzv~nf*knC=g?pQlrkDJy0%vaRfy~p;;!Xa+AuA#1I#@Yhe3)&n_u%_m}Jaw<W{OiYcLOi)XcQXdz*t)CwXxh>ul*?`y)p_48Dfe$|+bSc`wXywa*GOk}5n}P4*r5B;9=K=x&z?S=Y{p*WI@a_BBc5-V5n+&FJ<YMz8^>)J#a}&d8^7Z+?Bibj77NnvYsOZEjZ;XPw(`2(d-fiV**aXp?yOF(t*q);jLER4wHEia?ldei0fr?;dNmT#Z;!D)es96Ysn4r*zL(8v9Ijq+ms-gE4O>PB#B7!M7gP;MpZiSz0Ha2JQx7f-$hx|nw(ikw@twUkyAWpGC%xI|Ydq?<nIt7$qb+rA&Ep*W%sKs=uo@<5#HcYkJl3ha&nWNu7}c)vFizj%y~di)aqQ}~_GN=Blk7v7k#a2GuGhwDO+p7|lRdr5R|8dyS8_A8PqVcrY#j1Ptm+~%!B_ecHe!zZV)**GX9nqPf8MO|iaoB6{2IFnTeTnl)YffckOP2$zv{L2-Af#y%odmn4#tS`9rgp~YWtL)_x-gJNh+OE!57=DlIz$jcF@nh(;wH*St5eDDZ>~WIx+GWFX4!0m#YaE+j*yL{F>Zr^T@8)W`BK#TJcHirSu`hR$_HX)7^})hf^6O6=8T8v8CCuA#Cg}=0SJm7JiIoyt_u0#^Lz&wl(;KH3~kII*jG}r@9b=wdl=a+dHwA<k}%>xn!c9pZ87f^2SK&RyQsrGGe3kF3c7&yK9@~(ud}@gx=QQ1n~>&`~qY9w~7q0lTtR@$G$5#UFXJBLU1Cdvw8R>nPN?7E5WP8nre*)+AH*9`^6yr+h^3F--451h{0O6*4VTu#Pf_?rdYADkIi*bA);uijZ^b+M*dYZVMER#sMxo6%wnf-X3s4#V<AsgNi~49B<i$p6HTmsR%4I1Z(+dZA;Ye=_h{L*5HRe^f_*|{>>B13uZ85muJl#K1nsxRW{BCY5U*%lO~!S)R${XsO!oK@kV)2;jLg=av3SR9S6X~6#xt-nxF{;5q@?Z6{j@&9Xiz8kUaUl6wgkD~k<0Dhqime2MxX246vc{(z~`^USU#L0_O^oVi3lihld3>e+F0<LN$|~Ob;11)x)^+`nv`y%1<bga)`H0ckgEQ0I)m?T5H~Sy?CKB2YJ#Tj=ry+Pi$I&kU^cejZU-?x0-={VXcQ!{a?$bSxiL48^>ol)dSWE)JH7AM<tt2s@ihl+bqCoEY#JPn`)F}C$ix7*(YR*EM61m%+5Tm6PLPx_2ZAQtCdfq!@Ch#MGZ`jJYbL3iIM{Ll8ZY;6FE$KYU4oA3U<lg)ugT)NvjxLF6}vh?V+R@~Tj$IBY1Am$M~uz8WRgsP#fJ`?KrGlp{m;K>j^K;dJ-^e2Smfm_-NCbJd?r~Q$Mf|wN69w-Rb$nTaeRtwyNHqF#>g2?+HS6A06aED0q(+ITgQT88~8onZA5Xa=F$}$fS+EPd{FtwX0#nF=zx9*t`^ctgZALh{P0Ms+5|t_+AX3^`^`D|qRGMR#t~!KZ8!J#*i(`WLFJCU54YXL=f`d=K?s$Ml3+;@?Uv=lWxZHh1a-w4YEQhe@2b9nvDQY2Rag){M&Q@lyzsp~#5V3B<73O_Ts#5M=DGU9s@J$xXc5%rd@`gl8c*0xg|_4Np&MP@`t!?dV7ge>{8DOn&_uqYLF&H88fYWu{LDn<QUU~rBxajbl`<8NG;oe4&@^j-eMwI|VD)<7Qh$<n^rzSwD6+P0%K&f&CDcEzph^R@w?GB-j?W{7FNd;=5#zHVQTSM_t4G>2K@H|eYRsXy?IJdAL#i1sHP;!Kkp$41%jfA5r54jheML$cgrc{OlQm@OkYS+e`FfV9Z!bUASlUC5EH1XmZNJlA(>3VU_fniR=2)SwQX=;C9HuA}Opnj4v3}FGL)R4}1w)q_YaeS{uoKZ<H8kZIA}YBt>P2H2v}R(j$^MQ>F9c}nty4e7RC5dE-^uqGm5yt@erJ#xH4#l&m@*C}2M2BZL&G;(bda)>gU~kpW28v}1F!H2ze7~8O+r?OY@3y(;y?!SCECJzv8iElF=9dmLSObFH>pAPi`<cnrQ8z+jF|6=326c9b8IsY3ln(C)}8(8bGGZFzL^(I<4zV_pOF<<jU7HLY8$IrG6xh^fwuMe+b87h7>=^P!U>>NeU+K4Sz8a|OLLZEZ2aa}-l=WI7+b7Ik?z(ny&a+*EMPfY{{lOfk%kL0zB7y7N7eV5Qm#9D+JbHFmw3|Xy=ozGMLPJ5H^#o4Z+DnQcj%VervMwhL=yXi>0fLwYGD(w4p--heb(63y9ogPqHgk*c6GhFog!7zXrt*i?9WoNuuD0Xnz%j0>D#c_R67N0{dh<{H(u+qj7f{5#*eW*>(x8KHpPo=3tXY}of)I6ZK;C|>6>BEimf|%_DIbLlFZTIV)R3BxXzJ`dG{LX0tlF(E$k91PR`A<eAtSp+U4Kw+hFkG&mmlgh>`4YP%#N%wfY`3!j=vY9GakY=%gm0wf!-tnL50j&kbYrzqL4msh(F8JGWyy3{5SjVhpI@p>!PQKVzC;83MgHtYJg1HbUCYIX^cR8f*W0B=&3PbNOzF12l|(Itk)8l~7n;N8Ei%WgfKP2jkRw`dGO44rV-p%ngJHFg286<0kX+JKvHw#WU{2_{l8&o>@<<QPXpmi-jYs2e9hT9#f952<v~*61VS_*>$}o{w%=r<Z`rE?(i`<vSj|9cCmbsQJ#@=BE+31N=&0P(R7tT$v|quE>@l01twkC3N2z+vxGp}XcBaXjE#?k$DL;IVO!;u0G4~5iFY+t+0<?Y;Y~b<+(^D4<5DMvJiKOb#fVx?%tJqAIJ2{d_i(1=CNx$~PT!{B`7@V^Br8B4-0>tU81=8e$MjKg+MYs(k!-jQ4RlsA=3SzezN^;q%-M#&uLSX5(M5OTvD36$Y2g?%!t<$3XO#QdI1%|V_KTsd+kRbgC>Omu<vA@O%DOfN1FNW~sf#6ylpqXDn1ff{-r;C@zQO0U`3Ls#HKr%$i(MNJ8f3`*wJE~E@bhbnwT-g7l?HZnt=1~rXbtNiFcT<glbSV_Z@Kh>)KJjfm*ch^+uVnKNf!>WlnZUyOgAf;Dx27L-%y=m*5Df^UAakW%IUkQmAdsQ7KI5%{<PTNAhFcBzQ!Vqa2;+JN)NIRS}GH?;H6K`X5`Z0U^`c+PutZrNPtNm8!Dn(ML~|CX8mQcgq9`O@fWM%nJUn?gi%PPUL6#3i@qBA)eHsADW;~Y`@{xO!<7Q@zcpE0WYwc<YRQ(cwb4Vov7O#6RZs5;VY|G!yQVR)%Y}aB@L@T$a<ng;snh3aM~{Cy`NOyP3&H|(m;MY!?}8JZ`XS%hf_1NkX~VVr5(I(e5`V&Bp-`?LPnU(ub1u`R=R@*-4PC^A`|{bgQg<q0u;h{{zT=u0ls||6(G4+A2R1opyR2X;#%klQt*|`W*d~wp-i&oC#bl3|k#<7=-ZqeW`7nZ7Pj>z&jGu4}8c4NknY6TIKN>BzGK3xY<63BF#<GU2Y-7j1V{_yTz05QQn4Vy|jMGuQ(q1P0Lf)g<BNl{$zmulDT|MGJyNEAKCU~grAypbgU$K!sJ*R4LXOm&3nozFIWcm`5HYP>Ic8e`bQF7p!CIVCP<G#6y)J@}T<?o?v;l^#YYC-x^4r38i5Xkr&G|7DW*Vy#<BkK+c(v+#Kv4Bt@MNn464hNFtquO%m8ev!8-Hc+6WQqnu($%1~xYK5=>OCv(d}`!l2c~jt?Sx@Bvu(6)NkgrsYHG^Dk;SANht*#Hl=ru>n2xig=G%Q@3LS*JWRbdBj=jYu-o`m0E2Q1LMR?DzasL<C!^1=H%IMc+G6V=JbG<`CHNh)QZ_EDxFhu1ZUY-{Go3fLJj^G-Si{*zU7y?zSKR#0;EClWPSC2+mO92`gOD4CKAKio-MQVqyl?Lg3cBvB{+|+Deh)#wF$gqQH32mbIH=eXy3^D-+-QVL<)^f;LoGWG{jKmGb9$D>7LOb4@gDLm7V58StOka}5V+!8&i8!1nfiAHaSP&B=uwH-9hQ{6WOcwzfjS=ekDqCc*-A(i76Gmj9$@tR2Y*P~%Z0Z0GN}2%(ORR&{ozCrJ@EIW;@tKmVM-tHn-8#LTQQnP5x&xlA4?4FD*$^;<0cw6yz5jwAVs~xuZ*Y`YE4Jc~e>#<~A;#r0R)f$lt~a51JNE2ku{SsSjC^^`zMHgMt2o@O0oL##G`g_#o_P}Vz?>FR^p`>Y`pSQSH6*t7zXjvW{J+7Fa|!kqEV78)7fjFoOt?(q=Y7iW)!`ozh$Zh}E=pssde1;;gRoheKrDU-jYG=Z3PRih)1o)B>$S@NQKy6}1E0%o264?p$ESN~rm%Ec*$xv=w1ql%?2_UeHat>6(}if@c-}($9RF;E;W^l~_-(I0+E^Y9PqKbl9b@@I*S+KK9+6RM3-av(KWFd}WPu~6GN0*#QMADWGU-ARnY4C-^0C%-V}N}B0R~z4H->$r#*4AR&`n=zcBZ<=w=pIlu;TGzp(FG26hjt9LX5Y`Jg&!8*MKmA-2?nQU_*2QM-AVxhFIX53e`y^q|rvZ&;NmC%nY!4=rJEfQDnf1d)5d2u8wU^3Ah(x=Y-)gz}_SuQ(-v<#$!De5PX|9I&xF@m^V6L6uq{3Y&THa6>aHaA+{SB4~dm2rhD8>#ck<`$y|3uvwuDI*m&HKddp4HL-i1XxwM%o%ysk-$&9ld54P;F-8XuB8PFDN-sC@zt+ipgJ;VaVIM8ApdvIl-%Rmf+WC8|~V9;0Y^Md+Q4jALK{>F~$=bdIb$2J1$827Y>)VBgp7~`HM#=)@+!P*)4TT5$<d^;K8YAmr%kB|!m(O7l$u+pIHE;*Z6ddqAxo5y2FcUSmn&Dp2fPnb==Q{7!5p@zQyi9faPXOIiVX@wL#JS3x=;wgWIO={ud>84?fE!h@6CI*eADagdtQ+=Q^+O~lx*YD8MHW6>jI4T6=IF_1u_O4A0RKr|PVG%a>Y$^>=!N(&@Jvszf27cAp>4F6Q0e#F1#dW^lSXbO*d-1F$oGG@H3Xd>qtKc#tzM{AoKsQ$Ou0ZkfI4_KjFh$L`_fs1a4>_FWD0;VKfZX$xmC&#uXvmhp=ox=Szda~V1JGfD3rbOxWJ_Nj;*tDu>AS6PIe8>inx3GPY+4ddTA8cMYrt9<b4);XLbe|aX{c4PZxv3CfKEhLnII|p3{y%3>F}4^?M!s4hC=3+ndkAsyZj9!1EhTiRM3<xB#C99M)y5+|B_yKW4UsC*&@^s%rMEDNOPixPz5BDjHMa3!3{^>NNu;)BKNBOCPJ~xoe?sCNDL9yL4=fp=gI(6QURzhtpa%%a$kp!0d#p49#9`~*++K0=fuhsQUCb_rGfg7RNDaysW4cNLiLw#x1_t+SaCTCE=3`|pz#m*1jL(K`7aQzEFbq2WN+%G2yBpucM(k{SEcQG`!9{NK1EQHXweSv?a{xn8W@BD1+D(VOtWzlsa&(boSjwK3V|T>&*S}8h^5h!`m9^8C;#g4e=r(vc35WLz$REj4f@FK^?ze4%<hY=?zZz5rke`AYj{SAO*93V3K?K~D1VhsSFyV<eqD?3KEr4<`}x>oD%2W9+D_ZymVQg!jeO3dIPi|M92<9CJuf!wRH(k+_7BW`Aj04l<i4hu2V&mm5dt7FH+PRPEY;90sl)m%UJ<h3fuAExuoW>BksYJ(c*B;)U<AK5%)`Uz!<kjs_26ZU_VunXfZk;;sVtR-jjQfmb>+5*zz>s-VF;&Dc0p@RSZ|r+(xx!vyLfiNtnphBU<zaWt%uV3{OP@s<P#=A^iQF=o}}d%22Ik<J-?xkYW%jM57v?K@eTb3c06tto;Hc62-qJUOg;0yCn~(>#qNoO1c}885QT(Nt7O(1tHZvl?7$FWL@Z@gin~mbiRjQq8>c79Jad*QN4@)fH8?~C6<o*Mh}{q{I<6<(<T~dr?CCm33bJv!?osz?)-ah$%29;PHbgN_k91!$X*Z-1%n&`M6d@br;)ydLkSa_Q*&=!a*isr&2n$Vyyq}Nd5$|9e664In{?)>v^4QHS;amG)UD+-b(PzSf1r<8f9E&AXWD{=EDBT91T`uG@+}~&0!m!=Z!Eq!9H0(IVL%_pj-k!u<&znfo(It|YsM}(4U1YYYJyoA;{c>pr5fCwJ5kKDb9Sw4-0=^s4jWm_RiKT*8ynhH5_b6+o90?QQ*3b|d)<k!oTY))8*zgd46JWOb+)Tt1Hk*uKEi!pZ$kF_*YZAp~SGO%?xRjGa3L6sHk|}mKJ~!U_M$a~+;=%l;1Fs<OQ>h`F6uU&Y_0Y5HzKU3;^W~6AHmIgQ5J3Qq<`!9obT&mqUxOHZ!rxPtl+cnE;=-NF!3{%SM1WUyhVe(T>C_!xVsCT@MCn7^ptp!wZjm9=u)6OR*n?zDVme#aacKYzT2q8LhH)KW3)6l|5}hKKY=c#-tv{cJO>L~~H2-`UXiu*egNpU?5&^!(Ttznwgz%UKIdDl})m=snv1viE%oTu9R8tTAPXVQ2x@Z|;@nvoZ*;Y72S`lc+^gCm71qh?EB0j?A+%guUueVmfiaqFPfj<kh(bJuB5rfW{_a?Kic7q5M?IDbS(3o@PVOdK;XbG=wOD<Au8Tj*T4yODYB^^GExna(~ZYl|TF71;mJ!1Xsl*ZtF1`9(=#U<;>F#1Zx0b8&2j0>(S|LL>OhCrPVKTzg2fTq7Fz(yhG5J|2=Bm0%a3eX76P3lO)(Vd>R<Z)Udah;8%TX&cgw_sBoDiLvXoc1a_6n858N*acNEki?Q42FHQlp9!2ucSSbiJW%Rmr-F)s~HkA^~n8+UlCbW1TNGXcUFl&dqiwxdME(4Ew@8&8sP1AhCiQlPXl`_oWY1gfjLH1)?EV;LFg~HVcEJf*Jo#(o`Xo&P>7H$Qx)EEHv{*bWUzL4e~tQ!r0GR%?$?T{u#+p~w<`h}7|jO6Wa$QIJX($rqa&Z*l@Y&vxLkr8YYEIm$N(b(xrc2N9SUC8L-noDkmNDxp$-{%XbD!VVwE)SHZ+38O#_wDD~c!U$4!Blpo}Gtz!c0mw=06fL;XP=+}GR>=?3u1usKCawtZ6{2&;Hn4gvOzwm-83xa11#wdUJx7oG}lhbjH5v;6s3w!UC_qBy*z3h;%2RFfeGdqg|e|Ct8dPXx^Sc3wYj{0#rEu>2o|#nKrnkdiIGF_*Lnz*QmqO@<qQu>1WA^aW^=m&Q%XcttqfI&r6ZZaV!Db<iv<F#KFSqV)mR97`2UFtAWI^y~w7-<qCy!{gbmR|haGQ*v5FoIs(BNDzeO>c)tuq@q(pxfTDnbzjBGM(*}C=VlgK0^Bh(wE*UQjxQyvgREogDU8Ycd%iymJCZ`VL3T+m_Uf$!aNo-c1!m9xmN3)YjE6*TiE~BCo};9DxK`z%chJ=e$=4;permXaDpnfxkTqQ~ZZ9XgKL>X0D&o=8x?j75bp#Jc@HN`)?5=TS8Dnb(Slv`jYKd68Gj0zVPsJ+0CPU5-r3*@-#Ia{8-Knk^xilJ5TqxECeP!Z!s#7u1!2JbCCDL!h;n5=)xnZ7qb$@}<Q-Qhg+QVgy?f$shxil5kvw+-Nko0Jqf#(U^$`$9nTju?K)4p-1(TV#vZVM%8$oVir4+Dl^TarZCp~oK|lkrIL_FaUH8a9QP*%4lDVE9C0$qKET>9`4#$3+gQdwdYSq{S<BvOb|>lK1{RUui{*le^^TQWb}Ap`6y;rTuwIo2+lsU62|*uI=jk*PvwZvCd+TF@=Ik6C)>M%iNKg>WUQBr+up{NG<Pk(=64OuEo8LK0JlhsO`q?<aYKFtAe*J50;BaAnx9iE2_vPNv^O-07gT7iQm7p=<@b%i0P{0qg-x$TL`}8vFEqb7Nk1Hei4z|-;IS&5?I7b7fH;)odQ7tK`GYm#M~vDv;Owr&*z?_2s&dhA_lMX!!JVZ7=iYBMdTvxUvsab5G4(7*pFSKe>>_-&GoZg?CE|N;~*iy%`oAVXDpm9rZN+_u6V5$ow3QFYWS?$6+s-4A&h&Z!`HnTiQ{!>2~QRiA{olx3);8ua$iKx5y&+Xo+4mMr$;Aa$CRh+V<MSM{BTD=Y_<`aTA%SXZ=191@z>L)e5Ie4h9X&!oqAo@4zF1G-+A_ezcCMv45N-`eE$ui6HZtqEx{Gmi{_K-jy7PXuXw2dppJEUx5{HrrleiE{Yy)R3csq;PuSRi%_);mnv>jt;@Hx<gLB8rM;SGWdzkd21oNo)QQ>M@Q~fLAPvPGxCAA0G&x5>+m`6+Tzf|SbR+<Tl>{ysD2WMz)rJYbdVALy0Ge!=Szz}1Rj4jpDcEzHf52acFj7*sFNW>O-1l)#$4bKdDtc16>hM9_>>blgZYC*9k#l{C#smhKiywHS_9$17og@F;nVML>Ji`vE6TdG~Hzef)4sNW=k>dAwW`yda+i{#-;%Lc$TWs@=SGG6rJC7<yT0p&exAVH=Lg+QwEa>ERdZ&T+ZI1$7V%2-P-R1r_$?|Hg*-3;ab^D$wAEO+mb<sAEA{p8k`pv#Qo#f>x8l5)K4iL1o|LrRd|ePzf8JxX2<X$))Dw10v1wg4k4vtc0wrW6?j00x#3p*yvd4;U-&%S8SSYAk@oHfEn#XMmB>*$W(10>NAzL}rD9=|Hu8(Vck!o9t*kDxw(Z=^X@R(l#(-`BJVmFvFjFaQi~Lg<@2VZxnygzBPhjn<@_##Qcm%kVIsMgXxe?S3zOcWQ(xbLS-3X#G&_Kf&iN=2VpD%X2SORrD2sQ+a(pY$9ov);TqQ7>gMbU76WzUGwE>Q1dA&dnpfOj)F|&o--if0{2>5Cr*9SE_5o%_v{qGutar1sn<l4F0SF^JU*m@U7SRaA+zHkrdxU-T@?YuM!R*NY*dx-&rZIM%%yb92fN8m+5Z`>#CmD;r&~8>$%BuIkJWj1MZ(ERJSvo3r`72!alaac>9ijqb;d3fV2>C>mRageEJ07WZJLY9iXo3pemKhyVCb~9(!T?^c^L4}!jD=ixZWbjp0#l4qe>|eV3RzVEOmb53HTB8q!+T+=@}Q#Fa*O990+Xs+QTL}7cjhW1w!Ru`U2|Aj`{PQ*nquB1tKTgJ8)Brc%G%lZ4(AxQ`ZWK2xdE{tQ|L}FVW+(Af|Px);?q8#7QW#x=0VS1j6s_d3rYC%Mr>HNY&-Rdju89clA&aNBoU+iuDGg_{CS8_n2RUOWNnTCEg;$j6kM5c^w=$o23>7e4k5P{k74Lf_^g}z9KD;N7rnSIYU|n$-T4DHwqn~=RiM<VDKOk$CHnx85qvxmz!s}}wkLhIp}}i2HV(+(9&a!dr-ptgim*NNVPcsyN9;7ufto!eBn2B*d%ZSQgXD%Y!G8rLP4P+mrbt&8<zu@cCgtO8+zlQ<7opP(+FTF&xZM1C(;a80zaC32KIyt|CPq%jP%}tENYruNPfE;ksXM8RQ8SK(PM3A{Y*Dum7kt-r<yO-JvE9Q{W}2v=VY*2DtjpCNqAIW%5Rw+2GE>p6$ibyZJyppC3&UOBSyYxfM0J&H!Mq|Yk}jV)zd|GBh^`x^ff@;xUaK&$>Jc?Z>fuMB$w;M-;`1-8g)xKtz3jiB<HZ~s%a;n8&XJmI=76d*feh69bR_+Vzcj1y5r9%CdUD?rss4d|e!R9=NZQAM!Q<=Os233}ur*YViAF_OK?sxb9e8MWTwX;^gi=t+)t7dt^95#VuK`=H5-JQUisxfi6`>hrylP}a7gz$|(BXX^245J|eLN~r1uTF;cJN5WJ^dAPR^JL+6vrvZk!ve5K?733Thl(=6K$AniC5+Jj(U=XAR~f;SlMoBELUSRX?Jibz}2Hd`#V+q%sem1qKl%cs$o-TQy*Tr5tV%$tHW(WeaMY(SV5Is4?}Jajf_H$DkX*;IFCOCI1MsppvYwDHE@6_xCs8My@V;^x<{}Cv88Pv#g*c>E?RU{QPL}FrIoISvQS>wS%0FDG4L)6G#E*I#X7Qt`qC~mRTP&ZrmKt`P??q^$^g^dJ89VFZfKRwt!=;_8>`HQY`CPd<jDjzO0?{X*9OrlkfDzhbyq~Y8MTYZR#-yq1Mj$660*VcuzO(Xm;&I!!HOQQUEHwPK8q8+C9h@~3}t?b?0iT?vQT-#@YoWDz8H9^hZRbr@<b^&qBwvtCwq=kzL7uo^QpKN-h(gS4YM;bdFR7n;XHduh8kg~&LZLwLih7Y{KaI;wD!d^S~BvefuV|mC)6M52Q$hKX8;YbS-kFJ)%FHV(npO_xZodfe0qlZ3?d72V3vt8EMlvmduh(*mH3)f^lTm@POzMm;8%`m?9w0~xdTd+`U3g1yOoI@^6LT*_3hWB#v2UU<-;;oFfL={w|Ule6&FZ;U&0g0+q}GNK|vWkEo2CVR-q%zEBsib&|wCqfH08$`Nh6YHa>68Fl|%~srC3utBgVj1wL-&T_XD@!1SB<NYJFVcklS+6o$%1{_O=onl#npVu%t+`+pSwh{}Xs)lUyF43Z`5%JdhTTGGD=R{S*}y5~FO%>LY%p}tkv3Zk;mJ^_U%vG*g}PiL5(mnxc)fxPOrza*6nyRmPTJwZ(YfnmMrOva4v428fvH@@n`dJsU^x>@s3F$9X3s$fJJYjcN8#clVi**Uh6k1!X8z2c^Srop@DkssxT9ZnTxp2$5S-5)k{NtZ2)b&lseYVaK?FI8d*&4Q6w8l^*^DX7rkKsZFm-7%75r=_tXkm2giBdcJ^tb5zxmIM!zCg#=4Q4!w37WKi#l5ZW9rt(SlVRHz}vVJ2}91!o)jF~*u#i3u#uq-X)#uL?Wc^lHsf_p<GR9LP3XoT<3>fV_Hnl*cDHC~j9^SQA-AlL<j)nAFS<OEGLG-WQpZusIM(txsHyVGK>R~+1Cw^dn~R1%JRZkv%6e)W~Bq}eG-FMz?$C~yTmO&t4#F*j9ffT-mBD_Ed>GBMMGOCfS(A+2^pV!Ro%@<dB&nhK)Xl5*z@nAyr|#hzT6%!Q#6LsrYOOpjyQLX0|5p<`3{QJB*B2uVkkEQ}QH4A6MUiFl~koex95o#tu@aW83ZCBHS|8Y|Pd+YJd#UpZD9MQuUsC4yHaqZAFl>yorTYYjTq=IeB><m^y21~XZdd0!;@kDdwNZ%-bc&c@+XP7A9`1tSe(k=v%++6b9W*4LLH&0tD($*zMyZs;Q1Ho~49>unZQ8A5D1=km|TbQjiB!)_s~;41JhCm6QHsKE;`RPr8&TsRokDlH9y5LaBj?KJ5SL|p+2%)?m{!83~I{H=E<?SVA-eV&PR;(q*b$bJZ-1hXdscs)sg<9gko!BaT|hV^yCXaa-?;&}-u!zGZ0)t^tfGlKMac~~DQ=}&p#+;I?y-`G6sVyccULDdZ(;jZM%`=VT!{FL2vzy(EqA!`16n(SNwws_uBz5<6*G9dCjN(`kE3Nr`f54{SWb}*v)H$Z2_TmT-!01(AMJ-=7xDu6$qViMLihPypHCyFBj3_tb=<_OR}etDLrN}UnhUUj=~abdsH55+*#?21P&FHqh?UgXP>qu_?edNtf9D*k`SJbm)Nz_jp2ej32=s&-bw5eR#^CzIk3ivYW)7xy@<;SV(%kG1bCt`^|*!vIE<IU<NCCbw7nc^CkzhJ&>qYJly=2^KY<iKwmdO~3u)ocVZ{b}Z2mkw>Y${vp5Jo<@wyKk5-wWY<eWQ&SBKAI?b7{}V|&UjywQkHpbr>`^qFqbgSsDs-$d+nJBshK<5v+4oRH^4J%GvUp_Htw)$%x5AgV$gD?m>Nt%WWZg6BN@hR*wcG#OhY@ua+4`pAMx{qrXRn_z!4DG0OONRvT8Re@3BSNKe2`E++J7$pwLep(nE{5a>ge1iV0jEo=v#lPSFNc(idxj2Jx4RrG5GU1L@8pX_;Q>D<E!AV=n**g-|OY(ctorMR$HDW^#yHc-EU-_i$U66#IktV%vk>o<w4yB<!4v`jO6&Rk`t4AiiO+r#>ll^5<~zNFd9FiD(8}C3VFEP`=Cu3QL%O_dc*=-ej>+;C1}gu&kI0rgCoT;O)xZ0b(7JMdZcS^e~O1?weLwt03$!WMU{#_ABDPowxpG(UD&k82Thj9q1kVaU{f2)rl&6U*#lHgbq!sfpw0wB1+C!XQ;CK3BOcgxustQ{AYmsuq#WwV%=}{IZD)oZ*U2Ma$3fXr!q4QOjNPZ_KDW}e|9y?@L1B0I@fotjJWiTF9=XU@NH8T-Nr16*vn(4yk$(w473W5?SR&vbATmDP?4VOPIJNQeE_dx8S`V6=8M?|dlU#g}XDkfKYLDgM&d=GAotB0$f@|pPk#*zeTj#jguRRootE?_herjjrhT7uXy7t*+;c;>+io3IkP0#l&T`n*Or{}Hp_ZCS>WjucQz%WpdlVF7YPcRG*4*IztD5V+l)P+^hPf~f3=*_?<)SPiPR)Si>1xZW=DNAHE0z@UfZ&ore6!CW>qMR)N<9xZS&G&~M;I1(@6>1C2&^wi^2X?lfS%jo4x)T1>{{;^#5${S&Ya~Q^VhRE%5mQ7klF1N;T>k^U&p~2f_mQk_!u4mm;jo0_<DeX4am)?Dh{97w&o6Ah5wc&qe~Wbp-+NpvYH=)|_h|aAiIW_n@41zxc#3f=-E%l+FFi*+k3@5OF6T^snbxN#bpIm3^NW5RtdXT4NxhuE!Bag6wBE-I7|ZTueNIY1_e3>_g9xm@$hv;s{%AeHs;U;>YKH`oZSUx631TOA@FZm;P*Zg$qeL0dECW?SVg7}V+~J8{6_$&$*NEca5t(1y7)lgbU@Ag)O3<S-6{2s=p~SapuZ5$U=%>_mV120E`4}o~|A&5lRmaK_JwRDZM9O&0cjcKjBUpds$y;H6Qu(4kj8$8KCaob)v#a3sy!t)D-=ch*>=S?JxK_ZJsb{ro2wJA5jL)KK*dJt0&`EJbv6VQwk{iML*JY1TPUfF)sNe|Kr$0dj&W2*q2*Ti|EV%Z-8d*{b(;*u5FFJI^1Xur^UGob~FZ!<s6v*K7@0XRTq@C9<MuqS7`wKqV&K&UJ2htTqANwSV@0ZW|$g#>0?8hrT^wbM1a$B!DfZ`YWV!%=2Cd4My+%1$QL*~LU1?-f`e(NtmtVBI=g58}ozKNuKr9+~?#1focvAN}>be8+plOJsL`+1@;&IEIrQ^IP=^-3S^RcSJ122fv=OkK*8oCbolG<Ybt9C~0LB*chFp&OQ@Und@UR-x>RZ;$2alXBAcn>ynN3vyAyiVDE11GDthPTwg`A2E;RCdJ1}J^)JeR_yMHK}FferK-Ftt-vo}8L~gWCCZ2Pk3nScPzhCU_Y#sEnMh3@5kg3<n<)`qqthb;eZaHw{o70!R3BEwT4TbQ*cJsV<J%@9=Ty&prz!%HXury#Qx5Gj%2UcrOf<^kjyQ%FDATu95`Feq2DAr7?e&yz$5BajI;sMMjb9&eQa+v~%I%Mx>eTWx<o<k$dJsjNYgqJSDJ?(2k_z>+vzXjm11%%pmN~{zhKP#Rxz77Lis-CgIvMA3rfm$>Q8dGh$oM5^6Af-eskn+C?wVG?orgMf%JG3l6?$ZHuSA1Q_s{5V21UrqyMl6P8LWR(B-6o^&#eSOm-ge>p>Qwri%%7&zvbqLWjyda9w{MWkk?>hq=U#ZCpMgEL=o{X$6}g$m&$r)3?6yvnwb<kQf<r=5hB)|RDR>$k9si?JRXVa?u{UdWLyO*r)gl`pxpGZ{6e2NrN~FmbxZ*s*1;$i^#OODgiuYAPb&sv-hLgmM6{?3f{|!!EZcVm)}K~@4N(NIsuHDp(%h06d@N3HC92Y?B?3SQra-sfj<eS-!Q7OS>XuaH)0VH@1IOH{;F8XiBibd4lyD{fVIa0n!LYa0RP|VaRTaQbm^5~JD9f>L=(*4|xaBE(3pU!SYFHzA+lm8X>PPpLr9=f&lZz!|sb9@~#?eM`!ZtxF{$AkpQ8S&JDju4Iw-_d_;-ilZCYm*U9E}nZ5#Q&ir*5d!n;U?1mRv-P{!tXe{uN{JM{x}Mn*ib9%tY%P?v>~8_3|+xZPZU!g1|m`Z|oX9>XnjD!0w`>(aMP~9Ia9wR+&bL6&VKh)SC7;$=aD)?S{U0NYD&6zUijbiasOBOJ`&CH~`u`1sd)CHBA_$tw3jNe5gxWgyv3<nt3bFIO_jdkNs;zIV;i+B38ql2=hPRb$Ft?kHPJEXC8TyvU2&A1+Sbkx}h@L=bvb1MG!UBPelM`ZhJ4Dq3duLf;<S=oxCfAikk=0jnBJK9aj|)R6dM;r&5xMCj-3ejwrAZX7-!e=l$d0x~NSUXDf|oXwjjcJ-u0#c9YndLWL-qR`oV9m|F5|rx}E-$bX?>X#`3$k$3C#{U7wBF_m{7V1MTJ!a<T7_1O~`Nv1TTR8HJfsI04xX(-UF^62OmmxA*!UlvE3nO<14W2j&h2lk~I3LBQoz2}#~>L^2&$0^0^ggRLxiQ`XZ0O(Y+djCVA;U52m){j~Gy0PRx=xr(|^cc-$<t-fqmy8Bk*gBway<PJWepY|}y-2cS^>esM8rDBxKRODEppJHDL4d^eQl;Kh$#0t~XV-clQCjvhgEtOt_J{xn&nsyh&diGBDo^?zQKJZ8gf(U*dw}J3`CB1EJGgztGB6^IFUFocAa_K*BS9U=^E}r8M-<B2`N$*Pdc@JSd=Jjh`1x(*IVGI4&k7mXcgR<Iwf+Tu*O|`G;u!}$3?7Ri%-?WWf~a@n9{&;Jwj!4DYoJ<T*&I>g{ST6yWyl_pdkWAC#ju)iOz#X|)pMk>6o_m3gN`48JY?l39FPG*NA+k0X(voEKI>PO5W#W1sB#(t`OM<3?o*R-*^2K?NkKK{Vn(=W|BP{h?PGkI=`Z>W(qxq)k6}+A<0P;1df>@LjQFmX>cv4~@$)PU`sQ-_j!YY9&5@(;*lnQMqnx2?q!l)`bZgZ}GX)r73<gT7W0HT<ok8r2g(N*-z6E1mBhDtOX<agj&~r=b9XssFYbut-$nKmZIOVoC+N}Pj>`03H1*Xb^b*^*Ke}P%l9l<%V&izD@!h&%(?#y!S^!DfCFJ9)jzUhS&vUE~Y3tQwqO;-22M@bOX<-gene`=f)$|A;Z_3!J0WHM>Krm5^}oXkXUdS*oZ?9@AgN1{M6F{4XA&C8^%$4*pAP;uoPjEG2%gC5Bq#hGjRk5NKFUbSD~MxAD_dc2dYcODX!9hyAo&3hiM@44hw`0mYf!sz9dnp+4cbIRMwLzn|ovHA+_KFB|!&TIOA0U9-Tzq2PVa-%lDGV?vA33%as<RkXvCVlzmJVA)3%y|KXn$pHNu>!_h0fW)VKEfl|;}FNq*ziA}LbWIq5*%j4RAgQkz|3?yDn|k^k_$>itPwQP(^IzKa}KZ{<#E+C(VHqeRH9ggy$Gt-$cMcRmL&9)Dv2Ecw{!95JY+ZBv^pNY9_g@+@+AamMj^ODWEin_%X1|S9?s#|3Z6BFA}GpdqZ^F2`}x{1tBxjcFbI<&hn`7>lc)n!>go4$W`S4#cZX)zjAxz4KUo~BC~Y(tbJ%2`3vFH&mL>S)=6OS3E+3|6wAWW0A$ImdB_U^^yg#8v1(mW&zAa9XDlK``LLFkAMZZc2(_f=}Xk|?a1^+=IXX;+%(Eeem%s8@4MNa;p-cpv3F|Op|2Wvz{1<f2p6vm{cK^KCe4_K2^RWlGV8X#gZ9Sj!=UWEuO2mP=?c1oc-CCW&HRW2>>Um&dyUg>iM|J<?fl&A|1kTwnX>!urYyV~(dh5*<V%aOKrU~!6L6v_C*x_w1i81d=VeWU%G7DEs*G6W+&3m}B!pRdsg75)%P?u?-H1hF7Iby4%lT7dFtY#g`{AOd{c{X9dW+V%pEf7q(%Lr|Xc{oIl!DvT&?lsoQ<;IOivi^<kQ-%3=e;SO6nc;H9(K-^MO3_~(th$TLp8Td#+r^xgE^tzQ<MxR+<fBEcFnEK4vq;uH$<bBd^7OM%jLX%zVKcIH9LNOvhxt3B0CFZ4+LFs!XIDB}b$b~=BM|>b)G_Z&vXsTica7pkfkstV{DNI16V?=_eU3%7DabRJr-^LS_RfOrrs%lT|MJTnN+gz^y^Qoc(lw4i+Dm=J({TT<F=kNer$jg?;%hMqKsEn|R+5|D6nCw!qAB1ZQi<$@}GN%b{KjWm}l)eNbG9wJlyfMoEDtw$^Rq|3C3Cnj^FEvmiB%PfP&t9%peEe!nb&P|}wO)p@&U84}AJ(mP6`*pwVwkglQ*5V=p&KquhEb20C&AV9Uo;kw@zU2(wbtLWC3l9=8esD;uUi$p2)h1mLTeHO!Z|!=)^?VWpd`l=3-EjA)ww<2Cq{PduUFr;Z~eQIpJmh{%BnJ&G{E8qb+F2QlB|cj!E4%ry06%CjVxA@{P2qDC{~cW5C+R7I#p68s4<U2?0s!@SH?clahB@%1>Wj0XE3LyrXOa8n%gBnj}c^Lm9Tp>$&znhL7MFHGF~-}FsxVU#G;u+4PO{vz6bC+=tl^Ah49Q4s2?tVSyfRwPKb@SZfB7V(o<S?5Qpx;kt<}XEd2izwDvh%<_l&pa8!XHh?-6WZ4o^wV+}uNBBZLu;^bXAqZcqFD9c6riW4Rx-2F?tMD0jL*0q$gcr3v74Ez+>zh?kskOYVWTC#`P-t}n9D@>#rh(xF$+m`)_$m$mR4NFUR4?f*JRwxec(fI}^wg%K|@S&K^s{%WCXH~-ecz60~V5lZA@|jH~E_FBuyAx+2FVr~>(8H<P`V55a)&4}26LQGh?#WPG?WmvH>n+Y|B`6`Nr7@KU7<g7_OaE}=d2N1T!+GRVSw_#}#B)=snMV*Fn=iKB){(#N`zHI&_jDdR`B#rnrZzu4t$rl$APlT=oqG}A)4h({V4?D$Kcwu-=og!e`z3!q)vjIip8mx8I97>slQQKCU{t;tX|v!#1%71NXU{A=&dE#jC}XAZoZqW6z=A7#Q8zy;tmn!LMSDC!#D08LUMO@syt=tj_GL8yl&Q6!m0MKFqcT2Zkl-&9^E=(Qf3}(QP5eS<$SgHOp_;7NzfKsUa1r4&RmZ3je1|LDT$VKa>DcY|<O4;+WK2X;$^bD{8h7zP<p~YVfmU*YqbZci?(#PZ=`+sfSvSpuAxPm=&j7tb<R6bRO?@(hA6^78&^XBw)ev^tKEuIO(oG0s$&OR*aRf-%RowjlOYUR!Nr{upm<}+C?iXr2p=QVNuLb7`hen>2|N2YZ7<AUF@Swtzarn?w2;z%Ws!ZgqI#}{)%45n8ULwDeRt96&j+$V5_A^qbU-#D7e1{*I^T&hi!+<tYrL7-jeLR<sDrLBZCeF}okHSYu_c}8)()1FClzvS-tR(3tg5^XG7XbeJ78Q(h>CES@+9&+5JVNxNHSG++`i)+h3u>GQ?zT$F`jtgu(@=WTzf{vw>QS~tRqXB;ng=Mj6|+bFw+>FB8MDX}orf0^CExoMr<Ar{4~Wh9$^)0bLRT@ALXGDsPdPIRVOK`y{|Y@lu914i>PZx`l+ZE5Sa)Ig7y7K1I2n3I#Mq9P-3;*=QK*5E6Vj4|)=-tNpOcm8U_vK0G`;PHwtL^v&1+?#IXuj9w!uu%kG?a7oShWj+<f~h7!GI@{u%RGsxDs~ak*huxGT!D4^;RLNpa;cOx0L)G;@?^8fPz$^HXy92u65M264sdfq$9~Xo({y+Wxg^{h~5#Mp2aAwrH<u%8e&>h?h^tEmsVq=Qse3v*BNG81EhBuZXV})#`ple4!6JGRo((Y?TbB$%7T}#c!>AVwvxbaPE$n)|ld%N0`LvaZWmG#n}uk?5H<Sck9nQdRa5vk5{-!BXN3k?{8URQ(keH!FgMC9-y9)7%IlDFrSD6<C!P1f7&o6iqr+6VH2VRp;P56d?x}~aKlT%h7Xpspu-g#B$OOQ81B3vq$+WenvkjDMPgN@fnysYK>LJ4o9<DfpzPD+Zk~|QKC0Z^RDr!F<qD7U-4U4IK7sk5a~<v7PsxRiEyIJIYVbT{LAYPvX5lfB7ew&PRz@^B3L8~0Lf0uwb9M9yx&>9smW~lGp~Do0bm<)Nq~=yfoH!0+V9Y}m%WJDEA_l9^mWE=hTF=E7B{;JLu58LqN+^XKQZ?(K>M)0s^1F!>H%g;~yjyP;OxY1s4qMBaCyqXO7Nr#u+Q?va9#7P}wv&(bDUA4|y~i?jOlcdaDHo`i%J`Vdx@%d^!cG{)dY1Nx@~;l6ECG)AiZSSK@2eqUxAY>|re9W?zcM`|GJhL00K_@Q(?aO=|5c2a_IG3)IvsyZzOUHwC%R+%DZxZl<B|s6@Hf=+T(T=GV$_dEYh?)NFP90-BECf1dCnDmSA#t*y?H3lqczie1_uP2X)l)qM;@sXEbC5$D4Azjot?oWWAiX+65>qvs0v_xPiP@pRW!eUgbHI9D~9|fsf+`bq1fd;Q^u`|IA^kVh|Y{V`pF#YbV|MylaENwYLS0FXE<|kvg}294h7Y=a<rzOc1D2MU|p?`M@uDK+DwO%r_lcSDts)pFM+9}JViYB>?p%>US<-?>Z+dcE-U-+!l&P^w@{x=fr9g9=t_%l%k~W==v(DCU@k5h5EEywe1d)!>rpxf44Wg51yaBij(yEIhz~uU^s38=^5<(>^0Svz*aHTfa0}U@)}by4_X#uts4E4?K;P>5$ltDF|8XN{=n$KAPqh9@2z{F;acZsRcDlo_)-#W#JtN@1!H>!8)}|v#vKRtD9qoz)f-s%l>J>VTJtbehQOB)iB?cbPem%213jP7iL$OczB(CottomBQ_;X(s=922Q?Vynv{``~|Zut2tHN4Xq+x$+|>;dTYEWb8~PEV>EsbU#-Wf%Q?D&`SX?Zc+??HyCHd8QWf*Rl%UHGI%{K)8oU^%6;h08s_NkGOd^s(R|1vi`sSw8ISS=L8CjN$3$J$HUd#v1C7%D$tQ0=UG&*;6M+{$ybEtA?e*og~bNr=S(+a$r(jqb!XZRMw&}!l}!CSY|!5i{1-Sv&i;(f$Oz!iIF26s)Mv!URQ0*<++?vX5(_r<pKq2A2vD^aUVI@BhISM5pf)8iL*kOv094?_h$7+!9%kWtmu_P7D!lNf<@7{$>Ug$cqp#|(8OTTtP!8!4^``l5oQ~!e$=?57;3HF#zpFln{mV4|1%7RkVAyU|v{kYK>mFn`SiB~|rJ_6$UkH$a#J}faGY*a;yn_v`G<`<EG>)vUUK<>Bx<ZUv89n-$iN!P2d?wPO$>aSz{4**RG(^t%$*riY6O1T*$74J$wlaG3V|-k}7+>Nox>P*i@iXcx0tv^*2bth^)Mp$6{R=c{!t0asU?G8Z`SBz?Yg#>;1xc}fZr2Jrnnkg5qwRD;8Vgm~n~t;R0`#bgk&*5V33x-(8-eZs<tBg8um)~eE&VL%bnN80;Lk$SkXPu1g+}J4H`>}%@-@9RJ*?$@-`tP7>uXfqgF5<>`_%Zsj!EnE&i;JE@c|;m!i#EoF<^r6?mnaEHd9_arQ<ZRFbqeS+;=N|Gx-H00JE15Y4+-2w;gJ05OEJz%E!a8SaH&QA=%9pflKXt2=2fr#2x9@n4n#BV0_yVaNKwfq{^(^;844Ti|*qjHu<UsIC4oNDZ;T-&vr*u6W?|7EkVM0k^`51@dI{j$E`P6OpTrRCJAqz67KGzQT`Tde(kUk2mEz^tqc_Xf^boJHJIDqu*a$MAK7AcMS8X<AI+&$JbC;0s28mQzQ5NJYdY%vW;uI;)x+qo4p?#?rCmDOb*mauq>nd9%3ffs!4In*n%H%`G;~&VGf*KWE$x5g8eab)69>Txt~`}D;}(oPFBhjEWXEER{iwA^77)Aq)wXPdKg^<_m6pkQU`~kIqU$vj6?7=Xq&MD)mFMxB%^8k|o+TD1LjU@4Rk@m8@~bnNXr<?8hFnqN%r}C~10A1-c1ChT$#_@3C1L<a$p=QbR>~jk)f_A7(r>Kp?R9-Wk#g{o9#v0XAp*?#pJF4J?J>P9P8`)nx`?i)ZHp9iy@+zf_yswuHd@Iv%@+C-?<`4>uDp0ePzd=8RsQ^$k1wvFu<7zK`7P#jc%FWe>S9#I&*xA#f~$Mf6-2At+?R6lKcR;Y9M5pE^Ca(w9i|m~!J3FGIezBtE0zOD<?Kov?Fld{sDJx-{5U5+HE#x(YFLSrO@K~@XLuabjP>}61ef&XB(eX6W?{JRx96^FwA5oi8^<|t$s{Ulx=D1fYy_BflispIxmlI#*)@jA>m&M@+?Y(rI75dEp5V&^+qZ|*rOVxq{Zz?`oc8|GZToZe;?N%zGeAOJZ18WO<}+k<FFfd;&W!KuDCay?Y$aD+NBEygWVDRAdv!Zsa5K4kM6G>L)PvByAFho;0CLQJBHTuvC{`(QMt@md@6YFmN}zerQDrEw&^%7LzF3Uz8<eNOo_y?cd4KqN&-6AZV?Cd$9M-y@h}n^J?ETt0bB?`D@A!E#nVV>2WmqNAIAyLPpfkSgm|7D@N9<4z`a7HK6L13$sEp8z?Fnj{^2W8yYHSFUP*GVNXAsi!=#fPFG<FhcFOd-_A8Mn=uSbUOE>GT!gV>_R7QisUw9M7ODhUTpi-S73^1}7-YlmgNo$Tw$%jTRS|MoE>zw*PC#WGW}kPmg1q%q??JCYJ_NMCD5<(@C;p0K5T!TZ?EEj4^wcSb3Inu#0jlUxd)vF{K)4nO+yO^RqJ0(Rt}W>uDWLU`y}rf&f4s@mHSz~BCUTU(Lw*?4m8jN_|sh<rB#&*@T$=UxU`dM4>^VGeMWjW)$6_1!a6L8v3`B>I~<=sj!0LivY%QMU6NJEcyt{ifbxc&Ux~G3Vnc)_3jS#omdU$RGz>MAZQePybgjxe#r7)M^MB`T3W7S0!ztNKTSBuB1sXk3j#Z><QK{i4@S=-(fSi1m)JOAjBTXLx+k?uLlt!Q_?zyeUA!?7b(~gFm=-Ph{V8{_Vcn3&P+Pr842=<0b?4uy3pktZpcoLgoRH;(oW}n&Fn&;k>g)8ai8}t@%XB8*F>Y<b<K4A#$3;)n2pj>*~tuz`iT<!pdWE{zjghQ=XVRwUwNdvOZfR)i*gar^rHI7H=c4uWCWwkl840fw5%vcrE*1z{3#~|x?qI;6aI*bGwXLjfEKBJq+FdYMD!Iud7JoJE2<BCn1~4>IylsbF?ji+U&$Q>$wEv9I9d-V`j8`&OFa|8p>vj_S_%8bnD4Bw)92few#VrEIvY7R%pLkwtbu40fGIj)ifFj`pv7kwCMvG!;P{y;ZgSoB36R?}mS0;h3U#k2gwy(qo7)-h)IK499}4^Eq!0a01d^Piluj!*X>_YTTZic~#My%QT1DT4;B_*HY1Fs-9UjW;j!~TrNqIWMI5J*|0`=W0q*gKr<K*Cs@q#-}M$f&ZY(vv$Gaf5GINn0RJ85%$oN3Ir)J+jln9htkXteHXM;qhj>b*SeHR6YIr+lUJJ`3Vz?A*W+)VXg2zZ#kPi#;Z*E6}GK`*MV*WX)o1Qjh{2eH`;rBGHOSapC#?^K1=n;knHv->2QY-0)1+=YY^C<S_&Q`&8|E3R?0cc%4xd=~Cu5P^7bpmLzd>%I+#$!CKEk=^1boCTyXZ_|daWM~4NVNA!=*CjrW+-EcuxS%WHb#=K`y<fnfQFUv~*K;4PMFUIk$Ler_=Gp+$B_I_>m3cUsz9_?3H38-l{I}UJ-Z>ud<Fi!4TJ9;*bJD*Jk%zI0QHoO>Uj02=uNww#V<kq<zFIv0vOwK$sb)K9d8tKVfKJ!M~uk#jU!~{8D%aFJJmm|f!t|(S~&oB3ihwn&#?n;Xhcj_Z&NRo(cX?KgDY6fk!4iAseRNq?2s`O%s@4krj{=b%$hF&Ck|Ah56lQZLcRm}UB$PYBi<N&QJ&>XSM+afAOt(}PU=_)NFRO_AhD)gjf@HzVswKgJ5v@^qL>3rkZl)4O)zfL{I*m&GNWdnpACGm#rwj&R&vjkO>%;HDFx}QuEQu(lk_QbI-irrKt0CiLjeSdLiOZhtgdPJHOoMIOK$kcbs$1~e9HmbD8a~i!g5i%SU-A3fremt6tw|7g*46<wQ!}?q7CFcBVbh#){*OdX6R)f3481!Y^D+(2xz7Ts%<c2&m)W;tEZ}7t>j5!y#M6rxrf}W||b*LmU<<&nk5FOYmmHqunohI=eIM&VAQEqR+a&a?5Zw4<?WL=R1Hd)3}J<ubq4BSPzjH#1hwKrwHR>Wfk<%JzKlM=wkj4YbYw(oH#Y&|~cC-<33!`sidN+wuloD-M%)ZngR+l`!tu9|XsPf0c$Mlr=!{enWS;g8Q*zf591itK(v(E+OTaao}*5tI%2mSkNCKFbI}PpGiv^zFKmgl3#4!G3zd6jaUc`6885Zr>gA_Nl;%F>gzDtP>D|>%u7NRW8<S;oC}kYyFtc6Krwp5k(G_;cuU?ic)pxpfRXmfpJu9V-j~@O1^IO#RxoKPMj|N1^?NhJOJ-k*V7aG{rSJZUq3%DvNZLCwV9^rMy`>LU@ti2;ihQ?HXU77;Kp#&a2ktCwok4P1XV@e#W4}E8C}(2j>BE)CBSS-OL(r8mUZ#=^Dygd5-)Rh(&Lip|GmZ$4s`hJICAS{>5eQv`SEbW6e8<G)@-6fIgaOoLo@7NCXeXUtt{Drj)f@DKM|lPR+|E2>H|2HP<7!x!QPXn^yvhrOo+><?(xjgCT}jq*Rwusn0JfHCG`6;d?xd16y5f0ckb8rXuQ0YXYu+mCK)X<U#++Evi>Fx;g}&bzleeeC`|d9#8LEsjV(RUQ&T-os~1idU0E<UwfT|<jb)9+U+C8x&Ew4!1-eohcOSJ=*z@{iPL*wuJM1cNjeK(~S@zUrCzy{@buSq-_tK))Wyyb{CQHZC$w=0ZTkv~pNe|h3Y`sri%gU=2gD+;kqO{3}H=YO<`3Lyt_Z~3)yo0~d6GbJB*(qzke`-v_V{ilPap+~rU310ul@0}fI?}adp?83kgXln!fxe@3PS+6^v5){p&65w0n<LWTjaP-tHv5j_EOrX@lNso$c@cuhbOrkN?g{&-Ds~&=(}3{2w~(SztFVnnezG|66W|l#g70<)HZ4^QfqhhHmNZRU0YJp+C>iX;J~lF==2h6}s*dmI-XS-S9)a^EjV|cIkqOY)S4v6aQ<(Jy2|lzwSq`99R#ELEf)S*j&Rn2PheS4p&?nksL-;;6oHXqdiD&3dSIB(NjcDP<)42j&{e}uu@@*O2{37x@lj^k9WVx^|f8(F;aY`Kr437HSpaqgipGWY`j_PZwG~SZMf(~Kml-~R9HDR<z4c3*EnCS!k$x_IG)iIKG>&*2g`+b9pAXlL(N4%&Ctl~H<;0443&D4-Mahhl(OrjD?O;E3*?=`^4<NWGsAM~?6AJ6$e&^IopWvTQM8B{=nZ}+Tz(NPX9>@7TSCD61~d?az4Ni$@Vh!_H(nOKpz3Wnl<M`dOpN>*rU*u6cy?qvAA{d@-Vxa5p7Ca3-4QlU~2))sSqU)k;t^Sk3!VXY-Jq090IQOh>C=Ost=nzOP?0?cHqkB)P*mVHMQb<YQcBPDCj<7H8~A9Rz?P4)JLJM~ZYUNZ*W^WG?=+VZR)plMR52-8S3N}GNb-;K&cEn@`;x}w(73d(n>xZQaH!`JJuGA1p<obS+iKhMzL;Wg@hOeE@ej39&vTKZ@)#|z#UPm~Ela_i%7CUG)cxgoAUK#%l%2V?;23Y}v){s3L`99c!GBZ^*SD3QRSC+;|G@k5qtd$k>uiVNLjMG>9xQ90I#lAc9J)Dl!-n2{oXM-)x*cO%Uz!HB8;u$Dz7|5v?AJhOOlrmr1!MG2XH9$$EsK0g*rmF=cTIYJR%QI)g5*<D8kIB{l3YyvAPAN9;{#kgT6J%qAG-#3``^uy{EZj524MDCv15pxkWaoYDQGuHkK8uj>rjR=_@0jfe{9>hyA3@Mv_&fbcC&M5QMzakGA+K-=Zot%D02xgodOE8W{95`<zKvCE8n_#1{RpQ~J5f;LY%43>(76F79#qE>F0FMx3W+=Zs>zrVtUB%-I?|bI39mP-i`$RY5h$UY_S->2iBB<NPMu$c1CpA6$$%wkRna$UA*fk4_#5tnqkg8_1jCTHj^<(WY(4&KE9w-FREg&_{;dac6VIZb41o9C<yS2X9eq<#cKf>;9V`D2>p?u^692w$4QkhoP;~Wv5YnO8|P}j^O1tV3AeV2@$<whXhAfL($bFG{pmaO<?AArpBikUq+ELp9qCc)OJC^{w{g~X!+YQKh69OtPTgpZfbw4`Nf6limKjny)vKm_PrwTE621gs22ni?}KB~=-f9xhohpZZNymct3f0mgZ5S=9>bvgpvc^)`a#27uyjo0H&C{i|odOr5KKHmp$2{)M#+pyGz%!G6C$lbl7^Cv=;WWs1Ujf;U&^9Y)xhH<I0H>AwD@0*<fbmEzb(_I&c(zrgqVp@ZPOYL1xCfW@|X_K=NbjXR@OX$uScK#W}X0NS>O5Bo^t>vIGTmb>r_DWoe^fsx-*!QukE$UXm6uXd<_g;(^FC1=ol>ea+D_I$vIwsojwl=K=X<9Kwa<x-;K@Vc;G=~s~l!1nf_a9az3Es~3ANIFP(uu7E=1&$U7Z29in(yUJKcxmQcZVXyoDj{uBhg7+NicOu7%stEE0aS72-XeHqAXa1hImA38Ccx8ZWqoD(2TEieKf*f#R|d2{FVNbv>exU8*zg03cXp`3gzJYGhXOXB2o%rIV)2OphXkhd1rk(ooy@1>&s~=3SLx%x>d`sRq0r#vark%&W`i@(yvla?yNAka{VE%d4{u&)vY#mQ%Mn&8S318y8F#75cATR!;`lj^k=7(g(CfP4)b;pvi4txZcQtf0B4;ARZ<4>ns3>}jWisNB>7`S`2Wvcv48ov;mACyw=bru^fONKg)Ud(xI^7C>qL}?qSv`sVkBWAl@fqB0M7hMjz!A=rwgQ6qsK9U`bg+52v`qg)IgTE*d}4509&niKdq|=n7)4r!!YG~ltEv@V9R-FbB15u^Itw&Icm@w;^e%lt>{wpuFsy?B!FzwaPELvSJmn~;(1Avfi;7F}%=+Xml6GDlW$+;!eevTlYDt1r3V*&Q1c9*Pc-#^5SW6b|jEFIC%Qy}1glaM5to$VhjHnt?RJSU~%}4UY@Rosv$?-9{^(K>#vp`p}JDf}FX#}GN%gBA>6_*|I^tnMWyX|KKl2&d~x$1U3(;Ir7$DKxLqy&E*g~Ml#8YY_>qg!f(srDM@S(=J?BU~{Lap|ZIqnL!=Bgq{qCM-Z6Hr6tO^yVp6J56lIg&jpO_5a#1vSKsTkXs`<^O<8;#{a!QOo$hXz6BfqWja-DiI5cgJ6q<XX!eXg!Y&wKhUE5s!o1a^kcVlwGsLa_qFct(gF0if9evR)J<U@+kJx0lR1{{|xa$l0%cKwce@D9i*0|d0PLn8#bKbv$ga)0(ijLXQgYhgdcg$zNjl%>7&Xx`}BWhcG<^Q=()c1*sWL+n7{yw9VwqhLz`Ux)>83>1y^+K;7SqB3Z%u@x3`nE5pl$Q25Zf{4O7iiaTAF0sNis+BsB)lO%A~dpB@@lL|ase5}DRDM48Dezu=%n#cz%Hv*E8wihG~O0Qv++?h?})>E#`sv4ymUDu>5{x|o_~c?{6dq_DY#yEM8@KQ+Q(hhmw4)W@E6#dRE9zU#bg}oM5v?;A4A6P-$9^2ue^UO3=&K<4>hgftmQr)B}r-oZ-5KGK;=kF0*a6{-8)m%%1Ri|FhJHW9|KJN!HMBC(K1WN^!NsFp%hEJEd!$Z_{g(3Tv1`*dxwneb!2}#@E{qsts|6Dm&fK9<@m;j+nOlceEp8J5DWza_`H9lu?oY4XhfwjfZlj+RvLli)|TjLMF2C<q{uvf7$^*~LS=HIK&USsSvHgMN-H{<GE!|)9{sh1fkr*OktLELIYa@bk;WGY8K`Hc=+F{MNTVrEL6o`CH&anno#jTNJfs|05q}5t4V2Saifdd5H4vJ0`g*1*<84u@tmjeR_=*xy{Uuf=X7hB#bwPXn{|x<q-2@2uMLe|}&TU7$wSOG(R{y~Y?CelC`Nsd=*t$QCc+2iu<;M^0xj*X%9hg70`~a{iwq2RpogwoFUow7-71iQ@wY{m~(w~7hR<^31%9bf2wk7`fF$jLu)H*-=2h+KJ?$6O9%MTfP>p#^xGWb0EP7||S`7{)N!=>#ZwsN^JP(v6g!G6G?U!5P1UBcC{1sbjWgRtUgtsjWK(ZcUWw#E;Vp}hqc9D3o>0dO21?S0}G;md}<-Nty}?HuFP{fj9R5Fh9ZX9`ziWoz*pq7`3_mJPaH0{*d&=8V{v+a;#hrUCPWw+&OMSdy4;w(mA&$WI1Bu|NE^ucP~luI<u(LFEKrWOK@g+FaP(oHU!k^24W?cx4yXGjeb^n^DlpV|g%eHY&WdJBD9kDnPZk#MkK3WH?h2eg<b4hmQB%ti?`Xx_-#RY!#s8UuJ*);q==7NAXMV3tr4wF?NaP_}Ls7&Ru@Ey<?g&ceunD_@%uDRI>Fc{xEMHT*Zf>8-~PZ+Pe*jmUU_rwNP>gh_~=Oek4D@KNlYck|~@fx1pO>u21(5u;~P9v#T$$U)A_3{28CcUp8Bg9Zmkho?;(?0W}tAe<H&-$fkf>w!P5);1kp^=P^Mb@}`gRPw-a9mAVh@ABeXGaeO-GkH0Hwk#aHGqi~F`ugp=jim+~+0rrKtSZbkym+e!AY_<xiS1n#0wJL_A`LeK4YCc35j3L%BG!BQ9>y!dowQu9Qnu%FBd%`QsLUV2=qcyDuyV^5bcC|;eZ1YAUNh4e5Q-FBOM1zk0`}>I78#p<BRn_WTPCNR-o`GomOKs%r6WmS*+10LoJO~O(5)p6Vu7+j7-x>4d-<=Pb_(Mco0R(olW#bH_`D(Mb8=($v<K4ap^(DRX1aOpr?b{a)uYmAx);b_QwrrI6_v3eB>CI^2t^@iduQbVye?R_q!w)E$%Wh*e?jPTFk*`g}Te$1k=u%)Y7Hgc83a#yCw!M+_8Vj~RaNDz8$69{5e{65$W@LL5{(yeiCW#g=#}8V(v>WFSl@C<#G9}giBf~7{7CM7R+U{l>Dfh4jj%W+0aRuS{>4v%NPKns8@OQrxI5sRUMzCG55$CI>y&1D7ulIX!FDVCXh={k0_K0}P=*U)v8^d`8wyoCj=X(oX$7&#NN3tCJ8h)+@vQA)hXp{o{YDLSw6jg2gC~U{EGWd4e=l$>e9^ez}gx|Wbw(5`97$iQiRyanBS3h2GpZLVxY%M&2NK63`Z{e<qck+Fh8vK3w8Y(_nYGE~Di}00izXSECg`KCV1>+GAZ{dI?PV)6Ru_pkzIYYRS3;5!3#per_0|0E;E!ga@Z~gdj`{7qZ@Uk|qZD6J@F)2PdH&{r^i6I5r-zjA9YVT+*Uj4WU!<pBP)&XMx(->OdSkhia!s!_QE%nfPGJR{uFfDDRz87MsRz4A1zi-#W_ccDB3=1sEg*9&D#$YHT+Q0T*EMqbryCQQ@>o_~{*5<C($&cBs<2yJ0uS;kbquBGQ+&ApH*wTD&!$hKo+-Cf$MvK2g%U5#2m7W6G@*3ZwNMFnRG192iF73j4$Ie;DtVa$T6UXk$Yx@`Xb6>{)b=g2T)*nBV6sKb#YqnkQOZ9$|g~MxS$`ty_7OtX&FGbHAxABI3yns3T*nweV^XGPG3;|~Xy1fxsII6;1Fs|b6+Wl|1viV~7VI;-hz3w>h3PFrR!Exz79tQ!~^t>M~JX|2I+ZzSra-v}hgV7foMw<(o1lgrwOV_vo<Hn8LcG9&!gNX%#IkL5D6is`8Z7Q~QPZ2tQxZl`1u+>h^Y&YT$pc_E;2RzMItLarV;@|s&7B5ZHm_J<W)yM#U@s8W4+u(A$vc+iYgM^O%Prqzf<PCC?uUeZM8y>IhYD()5s#Cg$7*W6Qhc>E4u<}$83<<k}jO?Q;nKFWt_;-FYaf}89+d3f4K$77E@Tx@%UANERtQDwZ#T!P*m@^W#UECJe?dR6Gu0OZvx)$E?L&`MtU^4MVc5zNz+jtCJW03G8AD!-l=EGA#?mr&?g@M9=x!D85;{(EXZfGr4Es{L-7yn!3U^NahmjZPhUpSqMBU)JCJzJ1>hguwN?2{C48)f3DA;%H|60N~S71Ob`sE%lYUpRenlQ-bwY<jIpnZyXw$kT<R3T4T-Cyn+M-Nt88G^<dg?eEnG0F(m6TNoT5-ZE|n>s#gKi$fNxNil8-VavoD57qFyj{eqdO`@1cBN^bT+gkKiH6DWEA(fl9{fnpncz~{79kt-$_HUr@XT5U7TgDKK@B7J7-FoeR=lh6bZE$aFAO-y0$Hj0cFaCW8q+tDYYFbd_LDgJ@m=;Xb^1n6jHMyT(?P!^(QB9<%(_6UeYBgIJDD&>Ma#6PyhD(p|hN~ae7SHPD)m_m##D6@L8!iHb>v$2EYGM|u`qb_-hS@r5p$bkf7=4oL#mF}xY@r`L|AraaYT+*2-Pp5c{XjTxr?C^i!JQt(0^I-Z9K7o793@<}9WC^@gYr1HZRs0!j!Qhn{^c{h21A231y#y*N?w(0*%c_uHPxdrbG8W{L4>V~akjZQZpyho{JYa2SPl@i>@F}W@|_CSgunY145medZ^zaQIe}XT<`v)JbdA%4y=QFU3N-I6ScxE|P^lq~-;$DfWh0?h<rNVA%~}{6+Lx+rEfwk??Z4Hw79iegm=&-NN?fRqfWLbc0Z=#)Z#6Jk(tOtn0MeWR8wYX3TXrWzSC?-fu@sCO=N7yOf~->(@QV@lXJXVbp5zn2LFs1%&0__4%LI5|E57=1)v^W70FJ}=5wGAs<XI2}Kv^T`3@gNS?8{wIE1avpa(CqFhe4@k3x6xw!qrfV^T3fOwHA(gwuaAxb5pyjJO4&ABxc6v9rSS2!cOe_@`&9Q`>UG~2R4ZtEr=%&SBCRQaG?>c0p5choKFG1a$n}v%v~D4slm@G<f$HG2I~YY6Qoa^NzK1=yCjYsqx$dG5C7g;>?HU;QY54ilSy18ztHCFKQakg@Sw{$d&VLuYPpsP1ECvDu^*P7Ci_`&ooc#TbAKEmkxdB7H}odEg4i4_2+$?<CaM?Glwh>HxRGlX9M3q0+fc#AYyqp`qPH3Y;-U{Rq)iH=EyU8^v&8{b3-5%Yqh4I<YN6;LWLO3^SgTxNp^k6lG;QflGGfG@IpVEmSFjz>63(lYt!-B@F<iCm>c`8>`dzrYuvLEiZd%|ju1?%(41C&#GO6&Pw#zgoKD(PI?8;^;T6Sf#rIwMzG?JMl1i$Lp!d1%_u4=Y6u7I#*Zy@3=++}^C&@yeQ_}}>r4fxHL-ARNkBlKy~mxnLfzdwk)oV5PoYQglPmT3*J$*{$5#}`p$Lp=sZ*s^(?4VD<r1FmdYL<`26mMyzNf7H@9c#B%fj8^9pe*COaq-p|*7Va8q;WvwRApaXioe2L1BE{WqH^TgYp!vIjyU??(k-)fkYj(`*{_*mB#0TzlD!4!VJFTg6p#L{p7|Wv8umwM$!gE_42Zk@G#7<d8jYQbuU8eYPTg6G1{&%W@z_9`-k@E^Fy|--3<=xy&h#w%{7xc>dNn6c?nT+2^+T|?YA1~23K><M2vhl)rQq7w*tIcfLm;mwCf_V;q_ZF^>TI?D6a=h2*V^Pm|wQsbb%HnRf4g%j;ar`3VI&l1YAuRjXuJC=aHu-l7ox~T$jeX&o-9Y#^*to$pI1iwHtb*dJ|8j+URMWI~As1i{H!gw#){n;=5nq^h|Jw7z@AuXq{v8*LAdMCrdCtQSwUXu;+_VO0eyN4Ei50i}cc5D$&Y6$*g|s_ihFa(kXACyYg*jqBiR15uzq2)DRJphzu73GGZ%uGFGWeZ$V$G9YR?{2YG-hiBE3SLXenaH7Y)rXs7mNttsLnAjj8x~x^G6qWt0B>{-x&vA<h#o_F#hf}sF(3_N4$l*?Cr(h(0}~zBj0W<U&Xwt*@E3~17Qm|41Xs^f`9jMF}wlctl+AhXkolM5&q5a21Cix2-@gbU$(v-U+cA;aF_;8Oqmn{?O(gHS=s(KSiUz9wqW@_(K;}GU$szLa5Y#a-TG*6w>`omXZ)&W>w1f-+yXZ>uJ2`K{V6bKay*TXBa&9ngh2=^z<<ZzU>^LLcBk!Livk<MD(vdVi+UraZQ9!Pq(Z;K*Ya<+o~QApd7KLDiw-EkzwhX8T<>rIO!%|7HYc212MAlZ0>V3u$`Ll;aZ6*uNmjB2?<F`u$vff1?9ms#ldZGW>yvlFALhO=_`2{raunbboWtFNa6_Um<S4-5vT#2guWqzpvgF<DHF5h6Ut=6SjN-}h?AgL>Vt(1r4O%H0Pxcc%TQw*WG)S4qXS0bSeU@vqX7}|@0Urs{M7-6iQwV!aD#qU*6_6_iT|1R?Hn)u@dgn83yA$d=O<G$~T#J9F%7WTeM7)K&4*u?cn?L;f@maxLc<zj~f|bM8fLYq!H)tUmbd_R{aISAx@RiFD-G6wu`^kYDC-$Q>P|lNocb}xaort$^7krs|AFqDAJo(so!paujwWEcd3y8Pygf(;L!j6si`TXH|KuBlU(eQVVRlu&sJ#J`s^8Je3jeAvz-3cp|JAzAc;M}0=srdsh_ZD|2?pMCsAK$0hmkF-{5x*1r2KN3Z8K2l2>0%hMazKqldaifOVM$qPd}wJ>S2#g~q`ch!XoBXQaGb&K;=UEA5k$OYlx!ohWRu3#iWYn@G)?pExB@~R;&;{jThW~~BHKQNQb?C(bHCcznz#bO*7|W|(_VUhj@@~<Bly*dmdy`hehy_!Z`t35TXO3U>Y`rmjsEub<8i<K_O8|$u+_q7?JavA5N{cOAu`<}Y*#Q5bLT?QH@gDDzu7a5GaR=m+nqqX#ozF^{G06-*SL+B^}oi6u5ltiAQI^z$cXZ!1iu>D>bL^J-%b6F-&bL*u6hcR-u&-1-)Cb@{=zH#U9IK6^Hu|H@1&H6WHB75>c<@5+wga<SAsL9{cG7WDaU8UTQGIkY{A&wqSav!wlAWjgBVf%om6lJyapp$xC?VM{3)1M{MLU5SHp^y?FdA?h2LPNeg1eAEuSsS8vjP>0G0UY+VgDp_0V^u{-a3caRUObfE0JL*t}N!NBV>}tKx6og4YF(75A)MyRtiJnmVwJH~ig=<95|bwD1)A(MVZ*-pUr9aPke?-^ZN`2kvd#VK*g#ZM(fAY}tOhO)l8fZ2WI%Rkp?t(uNLADW{=l9SHx1D;qPKV2~z;zk6|H;PwPV=w-4iJX0+^9k!O{-$xt>Th{BgvSnY>cDC$m+EHt5c)5%lId`+&XTg!U{cpgHOVRIvL`wfVxtr}UjttEMM&1ibAoAJ~A0@cKFy8(}7?YVT>#>cEw~#l4-)^p3;tfcT*(`4aafP>xm|M;^pE5y_SPz^{(4g__Go5yAWDoRd_7n6+I;^?+YtSI57}V^vi|66Fl$UJvYW4dn=6a46!V(L(5mx}N%88csn0J$|i5IMLJ`-1EWy`M0%$8l15v>O9)`0MDh8G~@inuB*Tez!c3vVvj!rHviYIr(0G*{yV??kVin}V-ywZN}%w;$RLp5+|OJ*e=E;y><AwocXoEm6KUxn~*0E~h%9+l6_cOyoHJ&fO5d;cwmfTKy?%Z9S#t@0wc2o_F8}bSlR>!RlaN4t<68eaD@JxB|lO<8Sa=e)|Ev;CIfm3a)_gZ{S`fpMob~kK=l`XKuRL$%%|(poaUFvv#RxTn|PoIH7k_;<SH%w$a3P-UGj#t*YazidQvTwx;1n=H8DZ_Ra+2&$Krihu-Agd>)=l8HG6hP8vLLRr8ttKG<qUw(Q$X?(q^byjmw)cC~i4VBlTZva2<twTT1a-!Ptd=89hP8#qcEqX2g}TX2xWIZkbYI7aFC=z{Zc-1xWi!%^fManw(YAV;2I4kgBnqvT_T){53fuP}-$<{gN)NC8DH)c!~2%66Uw4h4<f_Z;v!X!G6z&m9QJ@VP~=@QwT(A}<h_!Lhb~fA+$+```Kx|4u2ExQ+LwJkKi|Z?(Y3@dkh9X#NI&AD+TH$v<&rGou!Q65t13{zV95FvP76(CxvO*|L9s5WMesu=sBLeUsY&M~<W?Y+@vQT-@bsy*56%$#=bl8DpzqHcS2uQ7iVl?!U7)o1C&Kf7-ul@eRBh+3NZo`@$<ciDSk$<DDFrij`;xHB7%M*&4V4k}dqrza8s##@{Ap1o0evgHiFeJ-~}=ZKDt*b!<||#=c^-?cw!~<L~Sze}muh8+aG)_PNE=@fK3@;#It%U}Sgn4820{xOZ?iF}GY}dxENFv=*-L27e~zyk`p((z4b3?cT!taGuyA-GY9d%0VHR_ominAPl)Tydscc+|~tc2-1$nA;F$SI$P0e_H{+CXNeYKVi-<Sf-?Z|7J0;p7I_^)Y&g1*qlmC&@~p2vjxMiOw0JeMHGcfJ$+N)0sF{*y5%HGsM;o_8EelB#{5!3MD52y?NEeVdJPVFH0`~y6a8-A<Ft1B3RDyz3va82#VPuPB6r8+?zpv{$9<;#|E!>6umRy5!8)K7h%5^1M_5>hmA);wV3s1n#y^s3h?>wn*o*%Dlg!g&xxcfpH#W#HDbLZc{8NeBL$Y7wX<8tfd*SdUG>Fs1pjUtQ?$6OIdSiK}?Mcg2+i8_EV6-Nm$n1*3XdIrOk{GlFg!+;(-P^;p@5CA1q4$YN-$HRD^*gFs7hUb*7)AXI<wTK9jYn5JB-Lc#wjea0@MFCTc51~u94*wRoaS=XRJ!BGfA9zjF0sfJ39txQ_KXIF<UHJ3xWOoLuPwd_ICw#{BAuPPkXXuZN%P4+F{fXP$$ICx1q8?(hd3Po1ckmiN@exDlxo%tKjXFMAj%p1S2Udej_j4oaKfxatXUj*ua|r2w*4N_mi3-@9G~96nkR0{{5aPoKh$;#~q=0<3KBfpv5$Xekcpk(ESH=GD8iBzNV8lWD0QmA*KL7@3mIN3O!H9~gsoXQZ_UI1$@znSEy!QUj&$p}xAl`-nH;N3>x6nPUuf0EUo4%HR#H*UqDWZvVoA-ks%8%<JIz|pS>US_W0KM~2O~!HhZPS+rCyl584uwx;eFQ@an)kyD`U4OQhG6jO`3%7+I2Ym$H~5DD-aW}P^bB0j^?*Z~<&zazg+Fq}onUy)a4!L($nhxINqZ1|bn3L}qwaiw9Ki<}Ax4Z%Qg9NZlN|7PFND@sh5|;&7oI^h0rZ+rc7Sm-47U0GP_70M4DTk5`R8L1GFqqkB4h}o04M&!0Kl67qn{WMRj<!JpNF_81xzuLN~jMZSGGUH2k7#S^8whgod82388hkUV){@J6~H(z4bXo5@Gta-`uK9BJ!F!(fs79>_W_I%F1mver}Y7h8D>nd2Y4X6U$=R@Fp?iCgQ!{;fUYC<s&$_z|08ds$_?ckN;dm_p<qLqrW)aYLohNuhW>{cP5U3ahR|RS3}%EZ)O&9uo1-!w$+I}3AMBA2END|b@->1j1bG`(QI81h5?Vf=%rQ_TG(v-fI#AeS^wZ;q{F-6Q0;>O!sNcbB4yJz!;)?t>k3{o7dI+$;1zZYs!m6LLjQ`;pKXF!78smR?n?JNMG`J_A@4^?3@>T#gOa-}#`0E3>kV$RYWXKH2z_jo#sc=5#zPfnE@0B<nw<r5|Za+S3mwebcB;#`#ek*Z_*Nn~;z-tEY3g~3Pyv_Lz|H$yHu0VNQGlDAsTr=D&09<=)m;m;=K7iM&d;na}`v6|g^8s)@KmFkK{Pd%9f2l<M4(<)?m^K;i9^(Prf%v;Q-bUs7lGE5^Tr>&B*E_}rC5(YOz#wtlrhbrc`8(e*b$uUzC5DnR_KyJk1dO@3=vTm$aL!xxLIUxV!`u9h{iEOchKYJ7cFkuv(D@9;{rgWkf6kujTW$b~x(Ce`P;%Vick_3?qWlGXm9KrQ+s2UGu4nL#-v7_Xv8Q5Y;3W)mQ;08r&IgtG2AQMo>!n~?g_h5#f9}9y@-cN0L)YU0lk<Yv7ylrWBx`i`k0Z+i7#{%7@bGHX-@<j=ac!?ay@boX(Ee4+lQPPWBc82cZ1^BE!<jPpE&fgy5O7=B_xcD<QWsw0yr8WAzpFDzuwBK0=!SA&<OX{&wf}9@jT1rh-{ht;kTH!A0wY1izYV~JN40-uc4WXF@2`74j9{N=PNAuVHOGN}%eMh|zZ?@daI#=Rj;qD@XD(lJ)rte-Qt0XS$N@UfbE)>Y_2tQ5-0W#Xp`sIJA*lhTytcn%$!qudCx{<%nAa<d%qN(OlB3a=_xU$ak7Oo?n;#1Blcw)h{uXQ;KJb39seIr7A@kT5X8-=&e}m24A}c6p0Jzm^Hn_q8V1a_}-v+$Upmr5fVh6Q^;h_SX7Z*;{^270MLic9@c)RdicR6HD9{3}9d8!k!x*}9R7z{tt^ZPM<th5yNK{28}fBO}6_xz{WA<Bj_MD`HOK7j8hiwaxvF)MvP8&)w$KNfZ0PjHR2nI^{`8;<rDVbpKHfv1Rdi|nl8ps<CeIH1j`VvDv;@(&K%CQhvNi1T}3GY8zqcrB&+jV%X6cRSppjH$Sqzzf^Mo^cGtxWV+<v;jWozud_>5>+lwA?3r+=)624y4nVau44f1uU|W}MpMM6A2oXKCk{sZpS;5Q{7=vP`ldUV@6YM<#!ohl@E=@KNQ}l;`b6pccgv^j9`f-#mXAB~QBxeOI_w9B1oo{#Feq&=xh>8OIH~CZtXNk4^&MFHjV~g<-yc;&+v$5f>HH^LrMK33Q!D=`>iO~?+K7iAi-AM{TgOr@Iq2(O2E_Qc*;_yvY;AH6jZ0%O(d1uA*g5~bO#V5}pF+~0v7@F$N%z^?O+IjX+Is!>79svmTvBRS4ByWjAl={2e})2x|AXsSJ&X->DXRVWVz20s#5eyxaHL~(7AqS4!X7~Yln<K?1HcdRngH6@u5@0{l896cg>4DhG&sJL&o({ZPW($)@*kkr-uD6?64Cq?M%jdBdot&1{DKBx=Jec}#VLZxPdpV6#<kqh`r*T;@>+`wu>8-;?pgmUa~<5Ug}~y`tH!Jkzdtk0nJ`md^F<Mv2HX1oU|Pd|v=Z_Hh93I1RZQD}{%14*kK23Iu2azVR2_h%omJQXp3JcmfS!4L>=ClM8s%~&{v1tLb$}<yxUE<pN6pzQ@ZIzt3V(4Z98gnyo!^grO*M`bh^IOB&PasqG=KxJeAz4%3L6x_*0v(lGzF%a9Ok~aw~*ffirWi*h`1;E5uL?sI&|5tI4k03Xtq2;qWon%mxMkSAhRydod)m*JpKWA#D?GXm|h%e3LT42^uDHpeNE>8n-2o&j~>Av(s^j)ne9nAl=$Ey=}a|P&E`qYiBgA`hqGxZ#0iMTzi0rWaWM+eod{|UXbN+$%H12#dBMGE+bP2HZ}rL9b&<uT!|}5{WTY7#fVgGX`OJOO@%zE%g2^llYC!UF;Y4crkjH{(Pyiyc5SGQ0zCz!K{>$Y~P2q?J8USv+#luVCiw2uJ%84pi<t^XeU~|!(sB+k}Fnw;oiIcTn<@K6EMKwi;YQ8-|w@CdBHkU(dx1imAs&XAG{8j_J(4Yq7W@a=1+;SvyIdpP-u-VDXiE@wioUe1|gY7h+7pO2kVBQ`a$&IFR$Ebb_Kt<JTgX5jmH-Kn#y3&nIFS<Y55~&+;aC<PiENBKAZtCK&6{=_vqW^NEbh~i$#U<O0hsC}m8$e!27F(HGYQ}|GeuC{}<H$aa#oneLu^nmdZ{~5LkMPaABBv_Hb<Wp9%Qb8OI;7rop8EF_uVd(Q1MsDOKsNvmJMl|D>jd`TIN1x+0?)w$6n*xOYo?lAi1bIayqK-}NDP|`rqQJXv6I7Z;k7k6@<^PNrTN*0^lMX&0^RbEo3&>ko#hriGfjhEl;4@E^$v3Or1i3Gk4v&Sq&gHWM5x`BHIrysJ2Q)!LwVSpQ;|lDPC(r%G(hrDkH7K9)*OWyoXz~#G^javgp86Yj~g`yuYD&VSCS?#k!DAXL0=p2LW9~PUoNwnAnda<=yw8nggh)TYKou%)QjpUdrLHV+Bdn>|9)Ij)8__2*9IKWf4SaiB+|&o_F8=E50_NFy$^1!rvW+q5+`5)_|(?~@`7Xa3*AcR<So|}sl=#j<VPM6?Q_2N+C~G;{KxF5bj~+B>ckMuHx*gja(@+S4zvS9?3lt2n;q)MKxh-NK1IP+LJ_EtMiYO4k%8K+H9V+XfD`>(YY;Y9RA}CUv+%i9pW33St>`tAn9Xx#hB~i}cAyE51z72$Gcq@PV=5R9%hy!Fo^RE27x5IMf}P0RV2e$?7`Ei0S-@xjCUgMLmC_$(yZV}NKnKvqd>eqrQU7PcnlKwRPy^qXqXH1D16}SpN<Nf|f~y}(vfAcGuDm;@*puzVa<nc?qS%s$-f|;!7HtKv^CPDXR{3o<InT8_u|Z_QDH3H%2s+2$(|C6j#R0sq`H?;!ai+YHcb|F7JKmBx>cHz<^OE;^L)Qj8(4YoL#78}j?fq}CxsjcyZm=Fx<fXypCe*YbcdBN;j3&p6Ca;YJoRi}=0DWx0^EaMLrb^T>z5NwOo@-4`Y0chjO%6MvL9I^-YH}_>#+5vSe?L|iGK_A5gZdMdoTLYvOX@^rYI{sh)q~Bim3YbVxZMe?LR1xIP><{sQXKvy?MKYvw?H!^2RP|l1TC=@5T0uR%<7;4Tv4i=>7+x0t~~tQv&2$E{Z1qli)dc}-QZSFgcriekh5z`;tT4xKx=9oz{lf8%|V&O(VtC%2%%uhQBwhE06F6~dE+a|Lks~lY7V&32wqoy1V4Hfz+#V~>7|z<%Vu~7&@xOR$C?AmHbq(uTaPjj2WSAeI~gU@>o05xw&@{zEx;rDUI3F16V;cZ9}_SKh87dfo7(CHpaI~<An_18v2kH@t1C8QQy9f|CV+*+Qt=UgNq#M~QR`&AQC{E8!3Ok4G?9a>3{-@$Ss6G{t!_gx^t}P+-+0bC$ca)_DS9WOQd<Rkk5ST|h&>uiL>RHLsbB(4@dcD*j`|B*mMbsoRP5Tc7~RUN(v^gDs`VC4zzX5;`*AmDlq=e1I}?pdlenT22{i|aYC^9X70P6=S(2Sd$Q{472(ts53+6<^@VGsQ%W5`vCGmue22eGOCisd5vedsrGc@^=H@VU^`*k-te2WG(hlaY*EssVM9@`^gOYk6K!#N0?El15jC-LJ3z<v;HE-5P}R!LXF#6h<WIG{ldK!e_kgJ@?1;4K7M`c^so+HY}CQd>%{mmA1R8d~$?1PEC}@1Lvp-PyHd4570Pqi`2Z@i5w*s5gYfF`L_z#KwZmiXK|F)C6etYXd0cxq#b=payvS+5lc~ZvbU_7SPU7xkT%6McW)6rlpf7fFAfJz=*mXG|WQ`O~E)Dz&rKF)(!1lHoyCY6^VtveS;%m1Rb!2B})4Cqz5*jM!&Rgo1&SsE&LjDK?AhE=!}X9XZjz7f`&OWXSctw-N%~d&$a*>*=_o+oh!DohSt8OlD6PNv(OCinf^-@`y{e@{hm4Tne9y;a9?YlWAV$rS`2uC2=Sbk)g+?nV$w$IT?=4C(sQL(78?6mS8i)DqXrIw!X0b1hVXpf0xmD*K$m5pHh8X>a2OWP24H{O6JW(hM)vh~A{ND1Xxh4X79d)_-TzsNdg<uBPX(380yTiR<qF;$zoN+{Icz<~6*SAw<njE4t>?Am$1>Q{i41tN_1J~js%@?Jy#at>)Yb~89n0*&FuL|N5K9e~O|@-Q)m(dc^W6h)?SFX7#Cc@XzRz72@7b~cJGOq$u`L%<(vbz<u_>z?(iLz^vBw-;SBC^dgBl=Fan78nT=kkxoHt)(H4?>!C0+Xd6x61*ydj$$V4Hnfo7|zByjR;-c|>8;E=5ao<>Wry<jvaboE&aHcexzOkDNVu$^)~>DYL!dFntdo1ycyCV^p7bWA_3m0)_EM47pV|d0IC+*^V+%x^t@>f!SPJ+NQo)Te&%o7EARNJWtPkDY`V4{IZ)Jdz<`*n_P+8n^p%<f7*dKwEA`ck`?(BH#<=_`49&U0Jn@QUtZYc7aq2})`=>|Xb&1__RHuf8pzQUsfH``t-e+Deal*UfWGj~x7=u(d~lncs6)$AngGpN3y|UY5<k%EmzSu6vPlO32k{1Nj=n^FB(&p*Q)pUjuD;_G_KgD?G~o+*0k5)1ksleoc|`dUPV#f?z#H*Gq!J>Kfxxh`tV2J?0P;8)y?M(!G93W*dKW;jKcWF9+#fLlVe@1mZ`7azkjyqvM{0zYmKuO;MESxtyV{OKb)|O|<U~8z@>=!2(F|l{g#d|;vq)3WC=nRTiXN$5KGb~)4|>jV8$k2EoXguAk%DgD0-)Qw0ivZcCm^~#8z8#f3pmXUY7Qkf<kSKK-OddV-D(2}-q<!k^!+X1q>zj`_dba?sD%#t?h811+^9KtoVqxVi?$&n*M-EJh>yOe<zi$XpaxJKZ2@rK=$+^fv<*7rS}Mm%DPoDxF*F^ym#D{@qk3X566%#$jR7<Po5PDl`GGaLvo?F$Ho1(71~s618MR0`CZ^=dF;x%3a1u}R2nRH%g<l;dx9T62f>B69cb4@SiDGNXR3nryp%MOuVk09z(hy>eqRM#DXfSGki)<vDU$Z`Se#GtkwoHqR3}|>5HNXqV)c4&ST)1-*OVpX_VgQ}TE}vr6p9#F%BQK~q)Oxy<;BW|X9TqK}<E|rfrJ^^7!y!aJimn=d@5;k$DHv~jMy6t%k9?#0qCuSpVSrV->)2Xdc_jX+`?-y7D4n1vox+`uT*t^`bi*||JLRC$Xw!s=J$Zyst$vH*Vd|`G`P{}xgv~`SO8O3t_7S6&Ahn5LOZZyi+j`5yG~sUp5bl=e-h?7nBEfSL_m-fzuz8MhA|Z(rHJ1RpuqA*oiG(*!1YU<azBT~va{&bJC8O89--ty^UEIix0JO&dnw&SAJT-qm0W|Ej$7a9HCKt|u26*Npo{=A-D?b~+BT^!^q{9JV)o1#ffI<N2!fgHc+nRKt0#h~L_}COYXs|u2wp9O3zt97FZRtwbJmyGrNM4T@!VJS^wWY-N5zyC5bJ4n*cLEA7&>jrCz88#=&TbfuY@s8}GV^T!j~xb{rO+aZu+|dXx);De)-4Y9#TbM79KcY0ibtIGz#fxgPDvFd!A1X)2i6L9i*GT~q4x~JCxg)AZvoJX#5(|JF83NhA9j#85xV0iD~zvq@;V`ujRtt;bn+Rv|HdS<&8BS=OV1t{R|bf-{2tr<GOO?2hjya`AS5#~5epW}3o)vDT3etKP~y=xfKb=lBXtigb!-OO;fZP)Xvehx&r!t2P85AY<*R`_CCNirG^mA63wc=-PrgMv__5aewm;<b-Z}x2(+z}9mRNQhc@L40`6&D(X1a<_EA<G!#*R_PzIK^ZI_u<4_<!DV<Soz(aG6}XL}PyDYyF9n&(MTkw*F9*fhNc3-;ZbY#<c<ur~wjTD+e-HlygloK887HP)`L+PY>bGEvKfh3Fy$~c+UNz?|mGF^+DODW3-|{%|Rlq<o2L_-O`R{-P&mN0rXjyT#Eo*6G+?8Io|DY+t5mWL^@t^ewsreHN_BW3K-OSW@L2GLlAYV9No!tpmNg4ACb!mQSJeB5WZhM=V>i;-vH=m1J1vZ(X$oo9Dpt`*BkZYX!P<i89;)vQ%H*I&OQ)+Zq@iE@KBf|qoD#go<{4$YBy@3Q+qrVH$mIgX^Q;NdO8aFxi>(xT6zMapK}3RU?CCcndc7jYa5_>4%8PO$(cl#o~v@Ht*Q^2`Bv+)ml)`|C8M|G@y6&iH_zG1aqH2r_pE+uYk?8{&`|@>n4@zN?*1?h3J24g-t8Dx?P0Po8bI7eQ!u0nxq8<S!#MO^Pz<pQJontoLZbeyEsF<t)N2~l08_y=0k~g!{LRGo{F&`dXUn((eMeY+@?&aDMF02CY;Q#BC93~B0k~g8(Hjv8OlGz>@%#^u9m)DWfZ7CT<cC{fV)md1>YRE#zy<2d3^WjQwV-`*^hdNrz>(oY*9P>z@mz{dAyvcNw$ZtmMuqV<g91YhG=Tb6t^Rm64c#W76ZTC<@SD%)H$0d)tL<a>jl=yxpY0J%C*J8*#0=egE1~mSK1TKd>XLFzj-=OC@WbviMen&s=N?7x?^b=<qs{6oL`!pY7&mgzOs^6c&C`yEqd%hQ7wfTNzI{LqF!A*Tz^xs??(c*O0TVWVk5Uw$paT%M_8I%RRp0I5j)G<fKETJwF3{B;G*EZ%>ly@kqWpebIqoF7d94N4G~!^fJh|)Q0QKD->Q<St_5{)&0bB**A$D^~gR1OJ1cm7d8i3n-Bo2K%!u=Xt=V0SoT_Sg>W`C(c9}BpdSx-=B%54u^0Fk;J(4giZkyqsr(bv5J6ychHU*K0=>$Ug00iy4|0NO+I!ROV9+s3Wbw}SB&cLOw+7zNPcMzMQ@8X&P2Koh!=&#fDH?YY|2jhyO}-?4z3-ltKH)%&0U&Tq&^*4bQ2!lJ0#c3}C#lILyP5Nn_YNbC!Mn>$k803<#GNL@~wOIzjGhR>&gcW~Sh2Re#9`pBv1yDi{kJDT3IjFHF+$HH&=`WA3G5!3)Qm)S(qLH7+n$&pdt6kD5s)%era5cB9_YjPWN-h>Q*a=914W;q#oZ`=xsxgh{r%4*9qvh_2Xx>moq)zg)tx#ea6qWiT0qER9PK%uk^pyQ7Pe5OIo!TONNKc+QP{=0w=LjX3*2Z_4W(5_c8l3;scus+jt>YE9N9_yP4_e}uv%NASA4Yn-~X7#>i<d2^iMwmdDkN48J7!Uz?0nbGRbK#rsdW%l>d?lTHY)X0qY*!saYs-R~*48sNBG_j5{aD7N<3GBu?Q5}f0CjK$lAj9)G+RDaTe99hx-a`<+=aw8TF)&+yx<-H+$?h{VIw{^BHCKvWDWGJeSUA_9BZ-abt+pv-&(z5(i%{}L_gPalNV+nru6{SbG|XoE#@7UngIDdT&s8IUZ0lTjaXYwWaVk?ko~3h&!U-Cv_GX~*9o?j2d|1a*xa`TTkA^zCPv17)!6LH=N5F@xmrwZnkMwdt~{Yi9#p>{1KK_b8V=nRsn41YU>{naI41zz7VvNzp6;3SJ*@`x{np=+Lz^SF>9v`uFX@xIki*pP$JcU7n&gI5c2p{bkSN6_Dn~CWeW)(^Rh2!cLW5deC~#3JT17eX#>lTt4moa(M;<@I3wTvCz~f|eZ<XUGMOWoCUhMoeszHUWt?1eS@U5tdJX8waRF3yl^3y6g#FV|CO5Q^yFQMPhy>Y0xzPMHgbxMbG%6ATx&O4V*L6<L=FF72E2Hi4M!Mv@nvrZ!q-=b^!nt;pXch^?^0^PbnB4vH*dQro3?*{IIvy5pMTwYk^)7ZtOuyWR_Yuwogz(uC6zV`Y3i0_}exPXcq%10jecqD-4D4oUm{RH?X;5@XJk+0f690GF9suQmXG%o4nelXuWsaP<gK@Dhg2h>1{PF>s$;+9L*Ea_z$)EolzmMd4!YL3#8qPlX2t^1bFj=<0q*9IsL^~I1NF0+KK(qg>vo#GJsTYxqLEOb{&`i*i}3PV4eSY8n+pZzKwCp3DE8^Dx@7VkbzSUOs0HXk>2qE3{Suf8&^6Qu*tiAF!?3wWHU6Q$)-jHY$EbO1VWS2|@^J_%Vm)+id(fJPMP0Js=hd9YztI^{Lkd?U5C^@9R%37`&-mye0-k7#Zxb*7?q%xnR?@tc7BCF*3X`lFxRBMhAWP{!5CCsN}_PCBh|Pk8PJ7H#w~#|sVW`x)7Plq9=ya=ELM`%yjbL!Z7$_?)km51vqS@Q9?))lZoyT{7j3yt}&`)Qh^jzUo{Y3|^b~avu~8>IPyUt6;W1xzU;%y#pw4TPf(!@5c&O`dOjf%26CcgIbR%7+xtDUOCoVXvz8jF7A4~$=Mv&UtZ-wsMFo0Ls(^BjX?_?cd)CmG`;#%mKet)nQsp+(Gy36pDU(~`jL+-*wt*_VAi><k}LImtus}d`u0-aPkYcgR?^%8eY6c|$uxjzjiLcuNYe#s4kdn|e(eSK4Qhb=o()jZL3e;WzPv>>H=1(LdgSbD2cfB90QHfd`%m@x@qPBDuMKE_dCpxa@AiQPprdL6I&oKWMW`zZMdKxC0ObByz(F5L5oJU{qu90~=I5;XoQQI4HOHLUj+BGj$Qg6z>|6Is0F4(0kZ%evd14PV0JoMO6W}uO!c6hPTb|fvb6`*>7M4=R9G5L)E)9T-)4y$0N`+wv4B!>eH-PISpAFE(>r65k$i6jJW7XgHn=h4Z3*dHEu3^mw8R;Xlxf`6w)vV(t+UqZDo;@1(x`GCf%qljl#=D0)H@_;Q+?#F{Oy6#EwzPJ1GKnYCYg90LkvlTaC~0)E`qRo0`outswnW+Lxzi>bi6@4gHSUFcpmzPamc$c7AmYHC)~N0?Zy`S>af^fRx#ry-9w(x~)Sg)#a|4k|ZPkm6Yy)tgwHYL~P&%lA9?KvA+$ScS4Mk|w{{)_B{s1~d9`noR4CHb$&;V*1&;h7{Km)u?##j{Lz!ot&jR~6y1Hd@x3((_o{wm)_6tm$lY7V%sWnDmH2n=)M8Rmv};7PQ-;3?XcBetdIeTBOnXhwsCzp;4ml%!#Aw%lV&BDWD&E@d_iY7RyQ&*in`XLJn@29PVqHRxu`c=5%@nDs8$iOtU}Yz`6`MKL!#qBh`SLBJI4*OGWK$J*Aun4OuCU0cb0&;U&HH39CK<`QRzrYbI_<}PYSq6%P+)7Q$2R#y%{ih*mPbMLbgB@Ve3T1W3o$L-4p>q|bGCAX}yk7nsGcj+Yfk1`;ADwpo^G4VlzT0W#t<@sGcCSE!r9yEZ)oDPzgeG@_(wG{e|h~l@ERLZ~#Rww>TE>LARf<Ye}@cfPEtQ|;XI`Oi}GzQuLL~9*5fER91zxLw=-vU%~`OlSo-$M6e0iP2=%^~{1QnF&B!C`x1D!j8BzSWiVoCTMgxw#g4-0&S5)Eol*u|5Ea=LR4eH37vGE(Hnw3AsnZjj{QHnnOYiIsgeV=m3<TQA?p7R~+PWTxI>4KyF|@{swA5V@`39%fY-$;l2l(i%y~pBL@U8`LUF|7s@`XdBhwByli54AY+B?fbQ}N$M<7P=zI(I0Hgr2|DjG(wDxka_mb;=$!GsZxg5}{@&rVywgD6{z7+jk8Tl<V7H#Tb$|8$}l~tcYz76!=ie3|NsVQzxUFZgS&Lc{FD~H^=v%WoRwwOCgJ?9p?1Dt;YH6ZQlf@O<9=DuPnSMFhlR$S!)aBF*ULd2&kd{sGZ8lzWRS#n*}z+2;%LD<7V;<XJ^(f!<psfR460S0wn0K?P+*=p-Nh7L-5xGCCHN^)4NlScM1r7o#ltue;{O66{*mU{so{enFf4yG2PZVxVUzt)(0t}*5!bZ#-Rd80~>aV2-T-;XyDOsj9bCX}b#Kn-Y>At&v!vvny%b}9IFRVExwS_*(&j?7((s8@>Q{QEJ7j64PHEC=2jiLgD}TO{jO3Z_Oj8V(igqWo@T2Bd5l`@WU@;6#J+7Std@7eFsiAa0d;D>`*a<=(%+=DIjhMfWP2+uOtDzEw$s8Zb91$F;ptD6knIk;~+7KcWdt!5l|>C<b>L$g`LNzn22W|9<)gsHEPu)#VeV81v<T@q<GdMPM}XDKvjM$a*QX^FRYgRy3=(%<Al+u$j?zfL8Y`#+He!i!=K$Y<HN=bCeV5oM+<z@VJGR5fY$ShH27u0R2&y3v??fb#e7ILKW+#9Na{I2H@E=iPr|4(4fu~r6diLtxk!T0>+mEwGX;YK#_e)(UQv1lB(DuVBf)86~(YO>h@sY!O!(Ak9Pyk<Wbo(F#T)*MOPyqDTnFFp$I*tKt5`jt@^Z*=O~%`sf&BxHAe?|e)*2s9;wSUI?8sT;s@1<burpQniCUa0Mz{6fICGGkRDKlvI6Ff^o5IlvR7vL$ZKivYXZ>&??0LLbE#mzg(ba}0kqfq=Mp*(AOqG|=&k_DPqSa;%Lpay&!)90Ix0AZKpz~gixXeaOlxp=Py?6>?*ia{d6g$mjSRD;D@pWdI5st27!aPL+At=Dq9?I!<^~+c1{_1<26&kF8>n@%5~cZl^Lgm&+yK#6ZGh;jZ2<Wl8zB1p765&|8zB1Z3wZoSP;)5pWQxw5&645X0Oss#0gq`=bCBsZfy^Y#DIUmW8q_k@=Dc6a4!Zft`UTT;0lI$06T}?@jmd&42VkC{$^&4Y=o3)TmgMZ}lgJd}*e)gCd$W!CRzn5!KNAjX{ER4OBbM|5S|3($#R}HrWE!m<6B*P1Ys_~66cRKG?|%OcQ|DO=8m}eKwHeCr&JGFtDc&MAz}_;u%oYd5H5q6CGG&!?%zjB<T-#O!HSBBg&Kf@}oZ}wm*S+l-cw6AzzG%L4M<5#;w83iitR}u`C?YjO<)E>!IP097knB|k@SYMIM7^)xcL%#0klDKbyLH3%W@@YRmZf8_<ujWl|HP8xR@rN@bZlNUsDb($=;=IeJ$}tRbnbIxdK>7Xn|=-h@83WJv<Z{}9;bBFMcxY~kA<?UTgh3W<b6?gXAnL)nmJC<`mybx0|cT$UEALy^7H&r%|JneQVu1`S5!&nIRDJ{dYVsu<b3-rl!?-<N0P^7;D(-gkSG_`vh!%kE7WYhtJI0|mn}PwmfS?m7FSsk<&di+bMQu<ySG+XE4gxREH`W#`Gp4cBTA%nEv-&PRl_&6RrNs)$Z4~5JfrORS#s+fXaLnqrsQi0(z&hD;kfdxgQY`V15E>|qh1Q*_7E*!;svOXnja^inrk|ofEq})&j1?r;t{{49kaIKP#zklseb5t1MXQ{H;@#HPC%89y{0Z&i{*5>PPm6HwIxvsrF&HBP<+@tXLl+}<(@Rq2MuZtB~sfbeS7?c&6a^X4Kx5v;jVn9z#u{P&yF%MYIX4;vy6bx%D^<Jfh+nW0NnCwt#}JU>vrt{$d%B~+3(ef^!OKn`RJEE0r!z*^P8gG8LP*)<kYh1R<|BNBe)z|X~|K#e6^qc48XIxT#`zTO66;nOD;)42cS}e29RYS_vwE!RUSUgAZPqil!NjO+9j9Wl7DvDWmkVDV6lXjg)#ssdinjAgEfr&I;eqbzQuq>cJgqGLCdn40M)1kNT15#s}h>RO#vF<Y_oxCD+e`n9&S!rnr=`W)>3rVa<Iw)T>1$|{~Kt4Q*`O48+iW)n_t^0f~wyGP)HTV`(sIjjV4rl$Wj=|a^y+<5#982Z5#l%0qA1`9%xVlDw9!n_CxFGr$-zp6Qy$l^_oTZc<J;Jec`@Uen!u|`m{$g@cj)mfJ!Rs*)cLhpWgy*CxW`@(8|MG6*{mNw$Wlrq=w$A(5bzW2WHtnN`FM_5vwho@eA9NO!XE}1F07^yw_;x2>i2z-(%!iW6qKnWzeJ7#~>u}Jf@;YU6^ejmF?R!|2sARw^T4X*+!lYftL=}m+!3&eP0`Z!af)9ppId)4kGbpZb+u0@3sL<7RLsNzP<%Of6oG-zk36i;;s!4{hb>i`rFC@{cYuVm}|({vlxl!;U{g%O!6&&*@)-7?czzxbChLFbCgc$mOboB-gcrv4Iml_Olm7>;yF*Ap|1sKh{=(rd^>yTz;EfE_3}mQ`XgGX2VovLVKYbl<vCBDa)>E;VU@3gFC7{d4QfD-OH)6#E#;>*0M|t_s}skIgG8S5i1G_~mB+rut-Q9&ZsFsNF8@|J>S9?}1L?N&veS1SC!_0FjZCY1yvP%Dp!e458^?Q(Hnq7C`dh$9In?{sA9Ap%&X}`4mD^2#`W8?;;?W=lD~F!Jq1eHt7{TR`?fNqTcctdMpaIl2nsglpz7#rsu(|pqYN$V6XzJ{F>AZRQ%J9;`^nnIYM`>8uOD~x^k9=C>d!=OEd%>;?m8$?6ghm5sFo6cpTq)lsB{@^t;{kP7N~cNDM;sy_52%L+wWVP07c#vlSO(B4skaEQ`Pr_C&CmWp2e`I!D5Fd`*p}BZJ6jG@K}YX@5eIvel|q)4qLP*4uvSOeqGfGbckFJN(>)qj9ThegU40wWfVpYHwm1y9J)qmQfI_?q)Er7|pq9dd`vf%yG{Txkc)Ts3cq19P99W-PHTEoLA3BPmX>}o6RUyjDanI}FY%x;kl_#`<1`j~T-%CEG)w2RNT@$!D6v{zR&teKCCmPg%dcf$jae&(T)C{CRRX>s10NG=Xl~oFYRSK!~qauZ97#TGdenrI^95!m4*tbWn@fKSb;lAf<Q!oueH(}c5m?cg1X%tVdS{}=pwtDs*o|>&5;DQD<phOuVZ}vZAizooluN-~^`hGTm%H0!4S4u^A#iw9?qF3KaV2lnxbpai{ug4FxiZhj1n$635-J1|J0Ne+tl~UvJ8`LePy+ahUCFtQ$yhQ5GB(B#+f~<oqvq*2P7IOpH9)qTp2Jq4p3$TLP8mRivmfkPa)eWUv9ftZuONA{B1pO>M)@E%3Kp)oxP;$=5n<`F3NU}^gXwKRIkFE)z9G%gBTI`s59r|XT3n2Q&vI)>lgBsw}$_Bj9Xjva_c{#>HMjptrP>c>h+}5Gi4zf_f=7G#XE~C$;akb%RJIHFB`Nb0-Dm`cvEOQML)w>iMnl1n|yCMS+&B8mt`HjgU3vUt;smu))uVVuwqTjL|FeW^Od;v6ezGDMORA*a~9~7n8VvsPQ*9P=C&1V&jRP$p1tLa*6u`J&(Ccd=>0v$m81s#B106J_KWJS_z^{F^DW}7qen1CN2uFYipEZ}6m<v9;^7Fnz}vS?<d#foGA^=C8yk9StiPfP`hP#eI=XdBQn%})S&<$;yZy#!3bTn)-Utqa(~p(tlj|3ja8YS{qhmvH>=fBy#++5ve",
 "1|高": "c-nPZ36f<g4!aQ50cJl-Mc@A#Bgr=ZXU<GVWF-h5ix=4@`|sbsf9gMV^tnc<|8$#s^nZ(kciAO~|K<pA_PdCU-rG)W&8dlVuHF*d!!&bOyKm;P)d-&1Ywok^UYp=OtKS629X!!!^)qwVeT|@ft+`LFP2f3o1$dS%&FrhT8Q`6B^GIW~YjL4g=N<Zdtl48`Yjf~KV^+&sHZ$7}_C74Z)pel(3ADuawk`~(ec;?%_nCM0+~r=0XsmkP*R8gF1zN4|<UE^$XQzaZ)#G5FxldhhO^9<o2}4H$p_8Xc8{0pp_5*CE=kE9Nb7D}2A04M`j&<Ba^2N?|I5s;(C`r<a99!EZ-s`r2_P!EhThNC?XH>^31bPEot;?uRU#kb!&k(j&vsi82Bh#y^#h0+gZnE3mmP6ytI=}6^{$rcR{DoZ{MW0T{c?*N}xyA2(jxX06lrDEUXUBPayQk{YyQlfRy5W+NNVQqxTRUA_3}|J!NP0K8n6Lwz2rTYD>XUjOP-D)^^`O2c3&hy<YxLRI@jcqw@$IrMRp2(Eu)b|=7cqn#*cn?^4l{sxIR?KJwDvI<`)ITo32Kbc;;`FY?gR4iPvL1ezI1^j@4%8*%ue+aj|mMCYP(xZo0NqxKz=$n%G3_korp-g&7oDpV8^>^u!N?$G%Yzs?&%C=u)`6b&Sw1x!xi!lG!Vz?3Vs^3-uoL%N3n}V9vF53+v+2@1XSg&VrSjt+d(_m=Le*70(^I&<LAs-VcG)scwj#u6oG4`=i}%rK=^B}*|^p(wr}s2kXdM@S@7)-3@Vq@@cZ1r){!;9-qWX>JYLvs`E8$VNV+uD7T9$N)YN0zpiG5Pc7cIkwZ-nKK&<7G-OqvBxchWr@BsIaHXBSs*q-5C4P147ImC?k7FI9<v*x;QI+d>nojSIu31QE^pk(-vj!e36G9ka}d>L6JjI&*OU|L_#<W|HQY@r1?ohiSu3PA-q$t;95S1>WeK7I?iTevkOG#ibpox3gffQptd5Mi8;$Mboug{^<E79q*8L;r8p5ZDq!kSmI*HLrH6NT;5Cc7A&NDD`WLS>4wec!R{u`;QPm-_4XTgjk0VTsUWi$=2~G7v9oDE)_JBJ6b5LLYcuXCZZwM?;LJpN-6}=5nZqN@-|_kh7Q|q9*k=bKc(#;#Om_B<t5tS4TaTYW)S1uft?+;sHOc|a6n+q11I+Axn8eLv99(P5pmb%f<o>Uo{|BkiVy;WN^~_4_e#jKlsX>!eK5H~5<{D3{C|+zd=yf*%YN-lkTSEZUkPJNT_P@?_i==1P}_RR87OA@mB}0dDm8K0tey0=`)#f~N-4m@r3mU`4noTz3!BIX18ip~3#^8i85nY0HyeYp;yxeiWj6T0$b2xfXCh}wC)mgG>>xg<Sm1d{<Olq^5D&Lpm`o!R#O6At!omZmi~YbOJ|Og3GQa%|o{x|KE?ph8Qs>)fx~(DUt?xugx}4=9m$zgF(XTAhUOd1RZffWTwLln9OX`x8CqBGu{kF{WZNQGT2t<)mkN?6*-NM5C|Hzrv@rmXMjKIjR+C}1Ozs$Pj)<10h3k-((leuL|LxqE9*LI&Q;r<SecT!`z66o3^7g(YtFO^1HztPe5y8+N~novZJ`k8xSb{_jbcDG1mj_#9bh{sn)KQgq<)r59(SfY})&{qxGfoy#Nh_mKqN+%sf>`yU(_^Kawe2fZN0_{iW6C+|Hk}n503c)}-V~Eh4hxM1sWm4gRDvmh%snq&MS`$(X33P?}Ks}Kq3b3tM;oMvowMSe4%FSe|pEb9OfE8<A>nIHQwdOl7Y-R}U_a@C?Sy-jOjiUH%MvfOc?Qs`S<d(&SVQ*F1x4`zPBR}Yivp*I9qxL?2Z^rt|#*c#mM5wZ#R}g`{e3azu9xEDsN(|<giqkYwT9pC8eo&?Mho?p~cDMTlPB?9RkIP0fGH(P>#KK5C7A(T~yxy^Y=2=W*GB4Vo*NEHw6^7k&ImCQBmibuoB&8#CMbhFD{*f;r$)7dyg&Su^K=S+(>BWik178l$D-0eKWmZqo)|VK;(@=%^eNjzDX{fx@B@;!ybU55*>!+;hSJ7AC%i!UK$fm;vB54>^PdK788c~3t2j5&pW>kK(F}JIih7MUs&{oY_s?tjYE_g|lp_fN?@Z89Dx{_;wn<4NQ*cBfGWcFXezI)7ElU2K_vYAyTD|n~kVPKIgw3&+kU?%DU$$0QZZ8H;VFi<%AyOGTUg%mH#_Rj1Q?Cfi12vjP6=MJ!@0k$!mYgW&|W_sRou+5!`=p)6i92wEWBhCQ9MX3ZHJv|t(o|Q8}>_JKWW_qsVQ8%ZV1xCe2te9CY-Ies;=3S8)LTv$pTSG(b!%?5|a8uZ>pwlyB_9{x?Cp|`LAF4!R5L%0zSzz_FM@cRp7M#TGW|qJz*1=EZh@F;W@VUfbrT+Ctn3z~SqV~Bx=hA!JboG8&9Nd1y+2{PE@gH`Mq?osa$;|*;e(o<yf6|qo(tB)VD?G!P(Z$TjshJjaKA0-j?N?OsInXh_t7Um~c7TyoD_OlRVO}U03K7jU*)vlX0mE+u>J$NjXZ)0H_3*XG_dIg@>*hE3oeX)+SNx$f>-cze{0$DbSMYa@mm@wE2dIKFp7y}?-9e;J`Q9g9*E1<YM!XAl&uows&yx?2$ww$?!&fStJ3`Nfd&YSVecDOtri7u#;jV@wdX#(b%zyF}0iH+=nb^g|TSFIhy(cd4>v0KVABz{bM$7h@o0)RfeznDYMm`9%C(HVIb8LJO8ZOK>vcx=m^b<&~8{cmh%7qbE?@yX&pLasi#C4sG`FZik6+hP6UgFnOKjd>sq*(3C{~l;x<tISLX5V?ot(P(-tF52+_1*z8$q4X9s6?vjiEln_6i+{s5Ki>~hBETW_b^Lwv!+mUn-!T^9T~aXPP$iBACFj|rJxh6oio==KW%N#osUdsM6!l8<8yz=@T93H73yuzeX`B0jX+$%9QK~0;R)7#Bc%L0tvx0D^}dZe&YR$jBf;<yKm!bq3JwO<L`eELS<k|kAY|bLgETAO+P|*-F2nS~bLY+{y4(hJ^Zt>zeuE~LNiNBJ`hTPStH1{uB!MK^W0lZzgPlpGiN3f7f?M<bxn*P^7+<?x6w)q&@p<2EFLMGLJE1v|-MfOfd;U=?s#sC{t1Vv~!kYQDSKl5q>dD6t&~bn9C0Vxl-$}khkx-^Lv4WefN^rf#`)>DvdbQC}!ykU3p8|$&?O~Js^VYx$It+&VYY#QQtliHGMteNSBz*7RXiG1T6;ANZSB?H6s>kbhvhC!2&v<`e)8o8T>3$U(Jt*RUs*!vT$m$N!bw5pzgPpwKP%q#-6P;1oe1lHQ`Nv89(eS@e=9DEKxa|EQlV;~=FpJLEU5XH`hru6)-}1frr<3@(0RKfC+qLLV6ezrQLyyf`IKW$icu>XYXy8;d<uNF$*K(AjBUb46U6f2y+~7j|O!X#Oqj+J>XKEk!nZ$eXw^DD}>)qnBc@(g4apcp(%+u6UE5~pVB*ewvy!k{6v%vUO4>O5)4+hT=(5|nE7ShJ(fhIItautq%*p%d{1?$TmTBt^|ht}!YyTXZRj4hsE<f-@TU9LCs4wrk)A2;Gkk_)_n6yWzm04_wbH_+<%sp|2&TKq)?sef@qXMyS(G})v)1JR*HgkuBegdce}z=9AhBI;qL5btpo<SBANPEmYZS`m)Z4PWyVAFt{G2Q~S_t+!qeRTw-1Kl%=(5^NqnIyI=*$F(0^!V&gBMg=^JAMb6ph^TjpBi`ezj-R96Ek54WBX0PiT##-TA2;=|9`@|Y8c`h-M|5hQpZDl~2c94I_c7hUvUh25^Z-d|QFru}8k$Cnh_pfrXwhpOW1Vu7<dJBgMMSG$CdxHYbfdINbGwC5i}IyLn=H*eOA}nVg>yKU4vQt)a`V7+WUsLx_Ccwk4yzOXMcNBEZ`tcDwu-;rc#mUSy~9?F8Sa5aDFI|91!a2izh&TGv|z#F0OCHbtzoZd<(L-a@-4=ErsM$;wpboJL4@sn(TWFM#Ba9Zd&&k^mT2iGMM-ZfScr3rm8x9|!h=}3V@QP@&g+d?hBr8Cm#MoI6hC6hf}2RG7zCG6;Dt>>P@K1rWfeqE{AeAu`s;1Bi0~V5mw~ZN5z$*adOnli>FhYMBi@6=Ae(M(`-KX0-4zPcPf;i(9S!oqkt97pkj8yWauJaS$k;&5UB#h+h>2tm!UW<yEX4)=#D!wgYAe+u5qEyeFWdku*6z<#XdH?-1@bvAKirnBTObF`#3U=%O#zb9Szr;>o9@^2a@}n5wl#a;E!oCw&q`YMCPmcJ=DLmv#Mh)G?H!y)B}0f+z)~6)zq%cB2e){(ZuZ14obCK`f^qKic`|@p7t&-o7Ysn$XvB)Skgdkezk|aQ@g8R_j*B7S6B=LZvDnGptj^2c<2U4)sr|%mm56%B`ObToMK%%L@r}Z8Mbj1VZ(&tzdf9+t8Q|rzLOJSRVL_v&WjC0?iAo?0lxrXfQ+Pn^MZlHS!y(`W3fFAzqU0E%niKRT*W<d=*V(>~^PSQ8!AN@H_Evj63UUxpk2r;`s~W}1aS26a1A)n5k<u59i%L-F!H=M7aSUG-`4`0OS&Yd9*g}S$J^J4${`@Z-rEJ&#xYilm5l*`PV8B<6&H%48fzQB1qKDvU2z#a=hkwz+*l_w;#mD6(!m*0NC=%1+<Kj}N*r0S<u374c%%w4%gXg(9Q)60_EfTl)CiOrY&<>Nj?AasX6LG@V`FRhW8c7i!M7=!mS)4u7DkdpbJ=w>Ko+K!lX-z~ww1{X2o|=dplPv_}=rw*LL}T2Ulr>Yg)U*dwu$d$3F`_cYng@T{gAk2z7JWmm$QDDfddzNN=t@69py;ZJBorCzp?w|xE~<vXtLUkTQ6#u3OORk<;A$?czDM)Y2d)Q3oCLS@2X5AZ>NSluhRjMtJ;vvjJ$=K|${!gjIqr!GYz~>L5?&YqWF!;dZ}g-q@-FuBr(FDt79^=%P0^Y0TKX3bJ$md`YrLKnpRH6^ICP>DF;|B1`Nmgg@c2t(#m0*G__y%y2Buugm|1aL85`e+P}UZ&JGB;<lzd0g6}2EJ-;6(80<OU1kZUtc+@hor5YkEIx$q+lD9t3ai`)nv#sO|bXcajge3Ao7DMn#WO=K0ro5ncDz$U^s<`zsQWMyUya)*d|keiVA9YeQAYvCNH6yY-PBe@Cq5H90QBq$i*$6#d;xHyu(t2bfOAXD)+ezP|m1-+_?&*6ija;(e6j-%LZdVsER8L3wB+Fq{}7qq#MAz9}bs*DO$=)%8fG1u}jW(pkForyEuPywYDLS^<SkN$c*gk^6FC!!v|>95E2#_MtCnZ0g)<h`Di)G#Ksz!lMBtDWpswTk~wW%3as-lLz$YeII+o>zzwp+g*Xh)SY>n0-j(R+yxy*(g0XadA1BUG@Wmbi{jf1nf0@rdr=_Lnj)}?6qjz3rEHPMTDC&krehTDtU*UoFN8LOl6DZjrW>b#b2(3v)pYn`LhYp7-#k5PqwOM57w#KdTA40TVxk<;2s^8^(0zlW=u$x%D&`Nh<e75d^0g+iy^^#O9^Z7zt9S2;8-4r8D8e=G5n0|E%WqN*AZTOrpF2~GgIfwY<YYo(n^N)T411drPkiVEW1R!G8jeU*MlZoOv3%USu}oq2d=<$UDS41+;C41=S(E(t1nn>F!<HX1np*kV{n_FED@25>14~2vU%RN$Stov0*|bCRa&a7R1x#lBVIgAm2dO#v1LSho%r|P{{SRdWr+",
 "2|一": "c-n1|QIf+T3_~xZbg(fPpCyy~U!yW)vZdY02g<_;Tb$=vURIjPz)@aP)C+{Q)!}_XQ6Cd(^kF)ojVQWcwJNL9ytH*(y1CQ^o7V-)=w`8?g$ZHm!gKAW-TkJ+tNC}W^kz*r+hca%AzKGYBlXtoG3N@6ZLZ_r2>$2}X<*H;pJy;8f&HpGn7u1bpeEP{;IJCg^Ea1|Se^tw3ZJOAq<^n|9&dZQ`<1sx{+^ofq`xR6FBF3mNK47pZps4TU&@X^T6NGS`xb{&Q*rUR$D%=<s-<601xS~1pg{|j3Jlr57NWE_kgYuhzd0O~E{WI<b*jqE*%=6D6^nIw3AmdH@Km5@)d25~>$={VN~u!",
 "2|东": "c-n1QTecl54x3P=7Y6eh%UyT=(`ZSy$w|6DPBy40@KZLGfByOBSNo6kGy488>g}#(|9(P!_!&ZNPMe9Y?QIDiZTCcbYwb><bM}4`^=`+7p1apd^g7-oI>u}}(J_}VtsU2_z_o3dz`f_l!#F-i=$gk;+;R395_imb&rS56ZLx#zQG&TyTQ@|wEth)t+h%~)x7W7QZWr37mjpg<6WI4MFA3UiBh>XVywqLyu2|dlEou8$ZAu5*ZI!*+99=3v>orpXyVE_Ey0zz>1B=NIHm%=V-nnbbwzm58+}EbV=5ZLzP;0%-9y^?VdWvg(d7`jJnb9D7?}7TbJyF|pdY}gn3SBq#HK<<TS@xxl`<>O@{xpsJ1eb)**KG-oc~-i-*-EhYxx%%GuO1jSI^o1V5t0J??HRLl(b)m+)gp@UvYlKBzedO-@XiU$%{^n=n|XkJOb^k=9x~}q|MhOj9f5`boS9r}d4lV@g-7nN9TM3@`dK){+R203LM(ofrKj~geH{xoJ2E#xUlC_GZjLZfUvotU8l^~ujzhjUXRbceaNX0D_vG25Bc4M^oHG-IwkKTKZy6IQ=PiusP%O?FyRRPkFz;+Dz;n;IVPcw7pd-3g*y!TSSotF#8?0r2#IkI#AGk045g_uavT5AJdc|>wEO1s7_Bk$MQ<zmI?tM<2;=2_Uv<7<xI35|{trk0Co5v4u#tqPmiB{Vl$MnZJ2ywV7K-i-w=QfWmZ9Q_iNYdC6Byj!$!A<Ld=YWI-g2C(c?P~}_3Y0z*0=Ymtttb~O1vNhf8B+G}=zH5EaSMarJ$o59f{oyBCxDh`7v}pUZ$JYS6oHJ9A~a-*tb4&mkGaOQ{r!jwCBpO_hg-S9`1<*R0LJ4dyf1CwhFM$kY?%Uq{LVrB3cV+ieFq5ourM0D(5=9>w@khf)CGc^HnoJd?T!M+I8<ody~{c6G*W~@e%}-x!`XSd+g^3}27%B<4x)PJY=#~|)WA_&qEf`l;c#+-2=8?Sw!3SkAJmfAv!B`%VY`I=E)570i-pE|l3+(XZGrPttTt;>90uy6c5JZLl#YyKB{M>{NgURcglwIAg^iKy01~=8FzcQe3}&+Uz1xDV8s71+?dtvhje$JJU+<z^&V09@h^YaQ+O2c9M21~gibpb*_tEh9Es?LHc`W#}Ck7(&h!Pa)KeR>F8Y@qwO(Vcsbxp0IInWU>zCG))1Tj2830_uSCe2V`ssVt=Ju(%sx5{tq<9;WGTs}|a3U&)#hQP-opV45AEHkJ+k&-A0RUzS2Q4VM(4bQ$N^k9T!&AmvI`ICiyU>&XD%pxI;g6xn6RiM~}{2*FZpa{O=XeKhU+JAC6^&cmw;RolVt3!A4S9L&-i3(59#(hD0;4B`@9%YZ0@euY?cXc1NfH0IHXnlWk5Q0|$V}ASVhg6{nsuip@%feA$BR{{Z*xd9oV(h#<7l@m3whbOAW;*Zzoz>8S7hxbPr{rwt6UQi4MPvyC85Y%I?Ct-6%d{ub)?bXl-W0wquuKJ%AvLuUWxIGDJ<yd%JkZK?=miHgLNgkH@#{wp8OY!2Ae^e41k)mWGl}vX*lJf24I3-g#f2aUEDVfXFDh7$H~zv<z3=|>RfN37t7xuIVrWY9)!B0$vabo#g`zMMQz5Hv_C~+oMN;;{X4ExgSaq&o0#_2DSw;tt;^D3%ZNc)Zu(6~qZeZ0qA`Xs{62i|+UIf;b9{8EF-c_F_)}QtlRDRc`;)dG|S-h${9V;*v@5o6?67Qaw%~(hACW3VCne}kKhzcYYS0H70L}e?IA9=BC3#nuE;*OpawP0Dc&Zx!F%tHseNe;+xI{~h0h@sB$*b~%oEmcDjT7dBL`e}mz*F1lL5V9)Fx@YB$6xW|LD$L<=b3|94REG{8<u)!StQiS{mSZLAPJwWa<$d-?iQ2d#5d2vOd0*8^MCN`42|a}{@Mnq1%GJMjRjtHBs9B)wO{&zRuMBjIQCCR>9ySZ~M+33Z*X0ftK@bFqR8CoYdp!}ZkfG`suc^7$Z=fLE`+BO=^PbPk!G3o}T!_NfETXl8-!vhXR{z#EYEkTq>&N3H<lxDB-;CPw>!)dfj@PZBD93FBy-~MEOH9f@?QuVJ59<y#0gvl;n-v;A>apWW^T#do*Xsn-F{6e)3bh@#AeP5vfAF$8Y3%Vo=!;m5b?=CXuTKzcIqha{Ab`rcs7AQ~FTz!V>LUnjw|jX4_ph*HTXag5mi$@)UbX5bap&lH7`n<bIWE<>sszdes_WFwxB;cTj{@i=(z=MjT@J=g)Z$vtzIgxsK$IUbkfHWIF@bsG!vvVGRV~7O23>Y4{DLelj6%^_)h!005VQkfZmq=aJ`HAlR8AF-p~raNr@)<EM2Wp;?FrXp$-VFThAbSa7AQx@pZ>h;s^mib_i2dlspO8@67_hiqek|;c<cOvp%w&WyWTBoXdxTrQ_Y6H!>FR2cj-lk0Y`oM`qN)uvCdL$fx{i71N0wo;BKE*pcKI|yJ3g|em`OJ!-3m!XrF4x{jk8a(D3`IAwY%Vj6<|eTuOU$^PL-v4?Ln)yN~{%{l(vUvxUE*8AtQYoFgLK0<!q05am|bkh?)b2&avg^9;4=>|@b%;%~p%{-VuU?ZdrOiHTd~vQI9D@jr8%toUKyiV+daCM<J4<s9M^M4$_ne|XMU@v~!u0tR7szShA+L}JFx(E$PBKFB4Gi0}YxxxYoDQZxuC^L^{%n>by+u=|OD(+3)HPmSgWa7rv(9W)BHY0#z_Mt#;y4roO5jEYk>OXXz>&0@6cnH<D-DItvq6Vl>z4IHH1@c2{L02Vv#6Mx{A2VOmK_J=@ZiTiXWA?%NhX;umiE6SWW`Q{M6Q!lZ%{!(h3BN4Gl9LUpfrX)q<h+7W+XknBqWS-aw`NAQ0z%AjnPv0!>0`#f9;BSv%Z;+}%jHaWtT_d8I=K=E_M@0HKUBpz8N;IL6BR3)>XwV1?h6{}vk){CwJ%S^V3^OK#y(Zjj#N-%tHf0O~5tiVQAG}~Yz0q=r-y1`;Sq$1+4yG-8I3Me|FhUq3R)U;)QwW=fj#w!~Cp)tRyQnqnF(RU8%q^~#Xjs_;(KD`MB*ZRFcFUPYo->3GgNP<%HX<vONR4Vh{~KOF=m?1!-UkvhTzHWeI8D@R@RgCi)PR`?jC>|}8yQZBo>{Kcdm4Go5F5r5)Gx&hr|auRth#)z8CUVSr(}@oi+b6OF?DlBLPtjoyNhHoV$rA>q(aoz43gdUW{?c^IcB&WazsS##_k8U35_tqMIdLW^&An=GsurNA(|)D9FB<S8SH!zEh733=Hc`Bmd-CgL}F&n9k^N=O-2bMnBfQLJ;_#*S{`XcG#lw7%}^VRaoo8QHP*PLxXqA;0yH5F@@!?PHTtm;(KGs){tRDYM16AB!_P4T@1l?U;=dbk`TqDd(8O+mQ%YHLc|21v#^}}z_a?T?b|N2XI~EAe5bB6;F+QRiX`l>1D)2!p=ZkzL+{6_2eA&R(M(PyN#il&U-ZRXCvBAl9nDY{LGv#47aWmKktfIT6pAYvc@i<<GQ}i-^;TsKMeK5T|0SKN^8;1t%V`pS4t@sxs>@G&e8(gMr1v~W^f~?3@DhOC$-_VxWy2TLGMrNb)03lFR?;$51=t~?#rPQGgRiR3<_9l;QDkx!KEK~|pAqgQVtcT*%R*GY|VhDl(8|%IW2t=sj3@71%D35+>F_bIl5*4v9@T7xu7Th5xNJhy(St3uE3$t=Tj<cG%a-`hoY#mn3xN0+VWN2q2K}~f!@kL&irmhhY#Umq^t7Ard*NnNx)#}fTb%RLExM~rREkU<>uBK1;V&29|zT<Dk(Wx2pb-Yj<7J;eSf^PL=_id`U{KOJS%vLgYusTZ>*?Ye#+-gP=5WmEXtR}lX#%Ng$>8vr5K9E+Ys02PZy~h5XTBBD{?&KQ~9X%5@k~I(~iQK?~hlC^3vykF=@#Enyr+TnOS0YvL?a@>Z7MV-`*@#~lK*K}m(_I=6j3nL$rQ?AvFKkd+3|Wz>ck0ZDVGWn05or-^|Ni@5M_keK",
 "2|中": "c-nPWQIaGp2)vMQLlgwgGO_o+#!FJI>6+dB=nzvxgaoU<zP|deK9{Ap|N1W(vV8t-FL11`wl27gm`lioq6e|iIj){}9|SXc*9&TL_mrW2!H~i2b2zMDFnto#v7Uo6oeoV4v9n#J$0F#{#?jQVH%EA!+vv2#V-ybiIYu=m9a8a}*W!}S?K;IQ0YdI(Yv1yX>P+1R(j+cAM{Kiw(ItXogwU&$HSMA@=SF?aaY5Xl*y^5oKutXnv2K3Bz*#$ZIhi=3?z+RQz1suAual9q$Lg|SCwa)ugN~C@7kK-iCom5oUg*OeYOJ**`wuiK2pgTIJ^W8}jO5j@-+f)Q`}Rx}IXj@{JZ2@PUR90ZRP8xn?4rJux_!lSHK00q353Z;yik}m_q3M*fUXwtItyTqF7|Q@*OuOYTmT^0p7FXXK(M|0D=Yxbyx*u)=oi7^dD1l^P!9yb{Bu#5nn@5G@sn<eWzOyDqUUsENOWs1)YvPn1sarpf{{7CDTIP(#kQXLux){Sjl7I|P?3#MLXI@P$y&&g@f?Cm;8q0KpRJ&078pyrf0jfQ)NT<^=~UrasJv>dY7{AXYIJBFqLr_w?qGcpT;k(Z_&@4?H?7jlc<KXjbSD^37>iGnn2+1XL~PkUMk6;iVr-<#Z9@jfh*{k3Yl0mc)3}&{-o$jeAIvj02A<@_tY`b^RBT_e&lTPIWTfFVLl{WFZL(`IO&Q~QJRPZEM$mxA=aW&~T}bg8dx%tJYF+Y^aYfCseSWA}Vx{<#!$m#c<}TNZV-{r0Qxt!zp2E;Ok2w!J*p57o^1d#FIw=ekKDU^Ne5ZFqG_E-j7K5PeTx)%oSKlp~h>~dNZLZf?2iw^~P`Jk!m{}ZsnjIlyt)u<Ol8a4VOR8J@gR#%Ze4e}SmWYSX$72xi?tL@#*`51gL>k}sU_<S$a<7ZdM{pXb^n`Ce)PjNw`HX#mp36=y7YH-|4Ss)ke1oj!Ppmf2v>(j+6Z_cvdZPXWKX!jVP=5uV?LfaoMni5`9~e2Uc%skD-dJ*YmocL_vY}h>dB=N#1->w#EM^q3T3q562#&&vkQZ|`Opokst|OOnojG|XOnXgB&Nk!7+8d@@ri0eB7miVnC>R@QsZfw3&Q`M$(Wj7ewjXnhjrCyBFr$doH5=1uiLvqhUcF(quB*5nyZb0N`?-VCXZ(sZ=xUq`cfgNq>;W(Y^CbTo7`IJ)S-Lc@8-RS6tvqNyqBbn7*a|C;XblU?w*p8{F?z$xB79U(f|zbOqk&1nrT`(=k+E75fLg$4cY`%FtH)631!E7INykn387#f@OK-0gUdqN<N&T7imibKTe4LQmHF}W89UPk#7Zi7n>&<8>SC*FdT0sTO3-2v*JBi}L3VVA&(b!08^dn+iN5p7H#Hd@8dR-oGt!<C5iwrT7P`(G|wE!(dg1ZqTc*f1xhXsbG_|f>l3Zh>0CqY`VsBR;$R_Wj=4QJF5Qe$JF8rE5X(8r`aZr(=e4-_X-UoN%P_?bRXnV?vaty$yif<F>K%Pmw*8|CV#v9VAZR!hJG43t&cV58IrYyvH*;iR?c50p1Rq*xJE4)qjN^Qvf7eVh_trJVRNc(+taNlr8wO4LrNS+BC;7n4cD%ul@WQDU_dpA%T%Hv+y%Fxw*PdmhmmW)!gpFM#plH8ws<Xa|^W5xwA`P(*3*uUm~?;_u)81N2T7YX",
 "2|二": "c-n1MZI<mI2-^^SM?OSd%RRIIZM-11*Xj66jR;B5_Vf9ae_C2mqw-J0I{y$L@h0pOYURd6dr7Q!(TQ>Mg=s0;6B9EYiS-OCZoN)~wNyYCu)?Eog66hB?_T8<$<jr5OBfi+mcAFhCRs0IXBc4P!hM$lP#Kwgle}ZfmDygW6)a3&b(9&~FGgBM@BX3=u#C4z$Z;MoI{=#ha_tG*ynXU*J$MSQUbUU!*3(DI*7`>?relcF^&4weY$T}KGND=ni3E9AO;BKRqsPxIjf^!TH;yh9d?wh3=5dLD71>5lkVk8LgNqU4wDrWi7GL&MYjuI}F>Qo<eSx)0VrIHZSND`t?sZw$>2J_=%61*=UPp@8Nz8SWeH|UTj%HrV_x{WG>)4{}*v;$I_Z<}OT>X7s7_`T`7OuRCy?F`Vn(A8vZmQmfef7@J`u0Yo%I(e9MiFOyI}WhjAC+%+@NoGy?Au77w=+-6^ND}&MXddGclMY+$&O`@3{P5)s*eU8z1*MSWBai~$7cR*JHQWu@YSjX^U4^pim4LxSi{sBRihfU5QuP#hlE|k%vfe(qbbl3*l0Rc9V1pTtz@2PKu$HLaRw)6VM8gJ-$#pG6kK_gI7)PaYM%Sx3JQ}A2!g`MeW#dkrLh7FIg`aJ@Pd)%Q+Gl~I0Wb*hny%Mafp`O?=)580FF&BP*1Rm^o?@6MI6sSPymr29MWMxWJi&j+CpZ*DoQqTqxoBN#Ypp_2rQ?V;QDzbjieEV;CaZ%8_i3B(LJXkq$G(UV%`K*a^#Hj*b|Z|7#Y_Yt#Le)Vv|;J%RnvEm^7vsTgj=SPOKu+Agtz;3D;=;i5tocl91E@Ikm|SBUZsg+MKR{rfZ60FjBJ^N=q~knXoZGT*!~VW?Wj5O7l)b8x*P}E3omNRMLnLoSec~1V%=5IQkqY`i`p=T_T9akN4;2KWqf|V*",
 "2|区": "c-n24YjPbc41_l{Ng>{>CFT8Z<9=$1@v-ava1Qh^phv64<ln!4f6CvsdudPkThBRVd_A97TW5`y*s?aJz;(t-a7^n<;B4!z{C@rJXREa;q^+G`J=J=Eb*`D<th>d#Ht&YD?o*Gzvg;1e_Bm-!vC|Xm<CtEbXRR7wIpdTX;3)ZeX<#$J)(;?9?aM}B^{l|wUZ?(CXO)fm=Z0XsQtb0&>@Kse{%Imu+s8g#ai5pjr^_B2JQ<&{@gUX_7T+Lxs7tHgq2{-bnfqr#JV~dg8JW3z)@O=8Fv8u_)i&KR(WCG<&p7=AW$f&phK#bNuvUkq!D|Q9`<&?){&Znuq{($P4iq-W%8>N2))2OO`VU*i3~bk#QD3~X10yAY_0m@|y6?zDIkP9UPA0prQO_^pSHjlY|ARiVZDYP@Zzi;Ly9H6(TxSdI>$0-8v3e{W5a!*Wmr;e1GJ7|$VN2**rR}!@tOdGTy-VTJI05cbZ?V{(Y1grr?$ros9Cn;jiI!oO=qNo=JF}$^XY6)vy|HbsomN^_M``^xXv29Lufu>y9);Z!?7L;=-IuiKB~4wsU-PZKEbMisr?VvGq%y+B?DHq~gVq=NX8*8LYk=Qn!ro^En8j2)?t#1|2VJct_||6a*82$XyNJ<_lHgnHw(2@*&npVnW-oE{w|W$~T6%(4W(wv;cz)>CPR_i-^+zX_(SD;9!I-)0-s>{d3p2M}v)r|Vu+Kn8f7uLM^DtZe*2u=L@O6waFTc*PU|s9@kX%HwR_xkFzocup+eGGu*>BS^w^FEbanZ3$aD-xO>uoY+21!Qk^}J|5v9^{n)(`Zf&WRVts&|w*%S;T`PhoVWq%zs>$92sL1Wn25MG|iIHV&$Qy&WSmGuO>kyUUfANXc~zrSld_zQ!d9iK*IeQyD=As?wUIvy3ZiB-1JDzFA3zFlwRBWMU^1ZM33yI~=#fq!XUc!Xeq5h=(M0)NzZH%r%|SA>ql6Rl0hw6e!PFy=?6V!D^Pp-eIyAN>;5mtoqYrGHzjtSN!~i6~y(|yN0r5J3VKQ8j-pMdS)3ysMHJDu7MGoD?T$QK$qHfeK>7uw`Jv)d+BoDAVsPSD(+r!^Rc&G9XV>EX~wdU9nplIb7NkP@>+J^mtq@Ta)?^!NeLb0nC;P$bqCI>><atYx~giba86p~T;pgl0_W~M4?cB7)fbxQx?v}Y+S2M8JHeqUaBxh7BV$#%MQNcF_aIJ;m6c5`8H7@Yk{MRE3<Yu<^=kONU&%a@26#W)y&SRAiNnviZU0#KV}0&<r4=vZ7_LAy!*-08D3Cs#Y4$=75w_x#&)S?LIuD7UnzF9B%#H|LA9tlyix`z&v*#hp8OwocrY`StLaYn*ykD_S_44~i)*_X&L+FgE%<SR<Z>2x`Hh^+7iHMey;z!Y}8R$HF-|H+lqVNbly|<Bqyas7PDH27ucc9+tQ^B!&MmDkFw0m_%HAh@$=6fGU_}b~QmbQ5B-dr(upniQ#unz87DZiuTjhxp<%^Q{9OA;OI7E<j??_oGLf;@+9-;4gj&ZN|=cZW)MjkT-Pdw(;;dj<ti#M{QmSBXY!9i_Q(T;3p~Cb-aK6QMQ{kjNR4p7#@C(i0-R3~zp%<584!(%arjDH#WPP+oOdNh+dz*UZ}rLkKC*Fd#od27S);t8fXgx9JyisiHF96!L~-W1*B6L$pV9tE9hJ-*l6<imf+F^!h5H8@|mAa~-<Fo0ICsi0(8(!d?Dv;QR_C4Q~|oWf~``cR=uV55E_0mi3p_tsQkJD);O+l$4F^T)1>8>F+n$x#Rlb3$aOCBE+eyexg31toa2!Yftsy&Qbw(i<FE$KlA~shYm&_XdPdG|JsAg43O`~-NS@O%lp$}K%mCs?BYhu9Zg?GWR058@j#td+&b!i#XIYnF<{+%G$;=rYodt%G8=*R6GMI>h=%0kLCg5tnsr8pzj(IuS<FU0^ObxakwA4-O3RONkKm_oET8tnXT65Ye;;)w6pERKJf%a45d@wGBKpSKlS2Yfa#$Z`8uAWt)$N5E;eiqe1a+j3{PL-#;dY2w1k|JGLo3gD^jUD89fQTs69K3=X#6Qruq2T0S$Rx%W;*O6BxZ!va2Zt3?9p@e1>txLs%Q1la|MCU^}yH1B#av2^PTzV+?huEea6YlS9=B+V2L!}x|`%jOdaOOPDk_%yt`>STBChulkJgo>O|W!f=zeE2pZ<hk6pzPJ?m+RSm~ZVx(dlp_qvB6m?cEB?k2I}jFtV-b7fL^cckl?uj)^zws3cFj_ayB7c&{*QK>gRkmJtWWRJ9F4D8Xx!tG_Dqt50VL$TZ|q207A*-G?knFbl8(Ryb-n(xdb=FxGNo0rj}4-I0@=DHUVM&hpaM?=FFwyPdwdcLPX<K`iFq<y}HJM6n472{Fv_|oPI&s|vLhTZ2m^3G%Mv@nL>M=i?F-ti*rV2?bWQ~02@I0wl!KdDB*z`1mq%$Je=yo%1Xq}di`3ov(%Ynab9KFHR|G5<2cX1AC7^YIr{DCW!8BSq(C$FulP4Vvt!IrarcJaoU{3c)i|K-@pP6c-4W2Ve2<=l)mUnQtZAX%~TLW_}#D=syQyblzEul|{O34^HYPf-Cg;8j<J7f(Poj@EK(d4(ov@$jzj05zgjs5Yk2`@O`+-)csUn4%OhFw1Q^J$8(i>ld>8p;=ux`aP4|+<=PQD_`!|kzP7UP(PhpTa*AgF1KbRcAo5O$$xh0QH}#)WbafKxIgXh#!TF&q@oGF*sPP~W&E&tkd*1kZ45baYio^1Y=n+FX1OG5VZ3{bQp08cmrv=CS?0#p>S!#}GMphh&nXjsjsB)bW{=Bx!@Ye54Tpu}uN6snJ#~z=rn#&<7j%&?x^Z?drss~-X(kDjHqvnJG*V~v-m%PRFmgdTdn+$hC%O5w=BjzejH!UFzRB9-YtF)_iFITCBXx6>{9647+yZ~dy$W<gJF#^zA=wGOjSF$T^G)8~l;(FmlokR3rhtUIiURhAn;a7mKudn|ACx<5j",
 "2|堰": "c-nPZ3$i0A4!jUO0pfp_iMjtZHZvua%bwYe@H1plAoNKI+<*W5cm2z*^-}+8wr*|z6d?7~{(rH0&e=y;y!k@<8gmR{w(Ipb`)KD}VW-dQSlhKtVRzZ`+0MPDcY8f|I5zLzg4&&q*xdC9vU$3&cJ}Up?HJbvgmP#dU$nKc#&xW3i*3!im#=V!FIp$&+uwrJKKk}e++KaY+ORSE-fV4sZee58(E}T&>)qAvSb@!TwAoYlJ%KH2QhT*o^W8P=$`t3WTw|?H<+WAYey}N7+TP8ccZU?(pw|?6HSX5xvOQ9gGq|cjjX7#g)39FqoQYYbAU5jV-}{2JyXUI|K2XAPsgixPz&iEWLYMh%FRT!dO_%MA*5<c{>1p3~pts}#X)ila=K8j)oi#(=$NqNa9PP_Zu;{J(+na!`8@_34)#=!o;hU=-*V382M?lnmeTCJ`!qu^DY2@rNEJI?p*u{(hdqU^gYhQM1la?m-6Bx89LFNjT_f;XCtOft^Js{4;)?}?8i&rO9CRaLV>>PLGg)dL~41?*HeNWf$Z;kI|>se`uN4g5nTlaexh=?944&pGo*u^)!{1?`a-PnJURU&`5*12#Tv_|Vyy8A=JuCw~T(J|q&X!X<Jw29h+#feVqibkQ$rv-yt`GLUNs-{I~RD}@H4*d|ceNO*?2m+yV*gjt<-G^cEeqa7GrhTnM2Z9^gTP9$A&1zrLQ~14}WqhODXRUIIk4~Tx1l<Gnq2R%C``HiNruskxTuuq2DzrO!I&=?G+JcUWWr=OPV*+>Y@p2vTImvS&Y=Q<W`0EJBFghYg{0^1eB-+kEbZndm`gK8xj#&f@EV_?NIBK|Qn{}-jSc{-P$Q=8793scb>@}Z_wRZnr*ETq-eanX&Hf?_I0~zkF_1-Y8w(X9$W@xmrt-V!<=B_sOOVc#t@K<G#7<M;!=50DQuW7o+#4ijPb4H-v3%d(imKc)w(JqkAa)}M`0)vZY;7d<n+enz;WTZ1;*ldh4Go_W@8O5Qey?j-q(3&iIWW^5V2yMcTM{{h49PREgB}X^pj<76Ju?GW;XW;?JVu9J?q)rh33I0)hwZ{o&2Uq`q$hOVd0c3i!fT<w609()+B58CdhX!{FaNpLPa_T*iC<cNgX=JxB9p*VBsAb2LFYv69V7n-}9E6Le<>C9=K`1=D3r@PsL2DMWgZctPsSpg0@}c>DkgYPajN4IY{Lv=%49A9Qx&@ee$9_@SILLI6+3@Um9U=v|_Knpy%7F|tL)GFS9?xH6Agq%XUv_(;9igh~2c^ypVndQu@B(W|LvXDb;8`o!7g32aKp>3P0+hN1f<J=&5oqSQv5ni}bvVjV^f#2t<6q!~HtqNI+ni6n7Q)6_`xWVITlOpbK|Z#hU7p$Ik1|lJob|!BS9zeS_JF6Wz!(h81ZTbTU9LGenipcQ>3G1c+Vt^uPnLCfutj0(AW{#(fm+~sebW!=dwqT|&x9~;|44Ks5QFcTvDd0J3Z0$@Yo;pYo$;~9sT76GX*sZ+F4h4vo@Z&i+#SRYQ<aF$>xq!jm0;`LId<0>BT=?MvjSINkqSwX*XNu&#WX~nzdd{U5SF&%+Zi`~h~CtEB#f6+&VIy%<5Maa2*H;gP;+3=srk5mM`G|>&-K<H!DUiUHoJYmF&$iEw0xaTBoMpJksy(F+&VT>$bkYv6b|QJiA|*gcwEm7j=gk10h2rh5{@e71;EZFCeJ8BDzy86k(t&U&ju6p4F4k`LcV4(gMz**pOOboZqOMgj{pHyY{tRcEo&~Gs63F<f7+p2{6zc*d~t(Ezq82rECU~K7C~X1hHXsB&P@G2w!v}3!SiteXsi32x1RZ{ju$Nk_~%vh`=s!Hp$Pwzv!VobT36v2;_qXg01#%o=BAF(W4s=HyaN)Vgz;%{FnqKE>-e-dklCX^XkS^ap-kv4QE;KM05)b%#eOm^;w0-ug4Bh0(`sn7`FP6iJ`}Y>@&`+{t;N8B^I<d;n$yQFo}B|l@wp@}PJbhnJNzsyKEMHOCkpj?(VquTp|@5?!Fj23&=lE0BCeJJKH!noTrx0LW*)=JzBTM8!T!<0UG+0<>=&ey(Z|a4`W|5P+=Hi3SMCPW<$hsyH^l8v^rNQd$zIAoA1+j`aXZ~S$uHJU1hMU%cM3Q=SYS6VOOOpmcd#wX`-l<tLfPt}$y0$SKp>7gdGbU2wC(5`d6=rYNOF|*%fC>R;p0J(t^$n<fIogqQhi>WhG(8ukQVE5^kdqJQvJjXyTvsaauZlSz%~2(9z@`&d7lBN>@lgI93>!<d0;E5bFlrgkm=mr-!~ruaWIaN;E@)u-+uEx1VMcR9C;h0Q@tz4Qp%e(AN*vTsH#!x`X1rDQAI*So(-UZee;G5IbXM0C@iClYpqYE&`LIo36UwL?gXT1$Dpb0@3ys{+nKE+XRW8ktC&o;F4VCFworUJ*5ft>;nZ~L1jiY1!HB?W)fEG@26$m2_bdpwLT03(=1L%0_8fWg_0!@$0&`Atqc#ic$J)ZcX|c}U;Zh91m=S&$x<*vTgvh}m4_G1PStm+igv_+qB3$0jCGg$6F@rvv*^ixBOQw&)$pb`Yws?I<#r`?f$l`ffb?=ISbj&<MAdDPDz~&Kz^+$Q4?H9!H=j3q~&u2t#SOQULvG^TreqC;Tvq2wlpZUWZoizMIFeo*6qx#K6$b{2_6K;4$95z6Nk^W%s7MIUt<?`oMPH^BoH@Pt`hq3Z;7Bt>s<^foBw3BnoJ2>RX;p7aP=C#1$9f5QE=s}`>;_|e`d&>ZAdlXy8oOy9LS0u7F^S%!G)z=1p&Ak5uUHUE6x~JyReVSVbgw^xPt|wXGgl%bY1jUIgXtm~v9>>c0mDqHt8<~-3ff+ZbI6!RIk;=I^>em^WRd*N;B5g%l#N+3%-;i2;PLxe~K?p-Sc!H-z(|NK+GEXcv4nFJ;apNfIC{E>hTyTQ(4M8L0H__lQwyZtLqxZ<)2+N#TKN|R+c<2sFXU6b7ZA<pPJWEGT&x82u*06>`8Z_dBPFBk3ul$w39dWLR7XL9Jilx@_=M3Hxxf_GABS$0kdom+i^`FcOf*P5(d-G}p4^PgBy4_U=(QKrYSxdZP4QXJs2wxmpGb5Z35*CP@2VtiN2AC}43hAVJc5W;#GZ{_u3Jc{^&0l~p?zlF_=bDdKs8PLQ-<f(KM{Ecb738d!Jp7+)GcS*SI02>UT~R%^yJDm&eg{`xxAO!P;724Lww&>w3y3_veG~`qZ(i7$)#6u?21<8?J=Ed_JHp4*n`{wLuNI#1n#wjG#nBYh;KHCCe5QJ*IO4rq9P!@7TKK3WR0}nD_G-~+@h&6^IfvGx9F)i99BdI`59tDDi{f`NP(E8k*aLe)pZN4#j}kOrVTCN}Az%zVZ?c?b&`dYy9OvnAEg|YrCpCM>hBzS<PsD8lUl^%koA-y{dpwh5o1<#+d@mdow;!9xXL_!rCLC$suf){iD$!%>^9=KCuAuie)<c@{+R=O1gJQoSP7o}mslGzp%@z@jq%54tdz^vqO3n)$eAAQ%5u?x^yhkMz57(d;d`vyIdh{?p-jgP9U;w$qEZ(xG$5C9x^+_2iUDcdet7%PHj4Pv8{XNQ038dY_)v4X{=!IHz?e?&ddjUO_KIk5D+zY&i6tDGE4yr{7yvLE~HPOCsuBV=R;|^I|j-4Kf@>I`{kHo%-L=Tb?`Skdndk>C}j(86`BN9F6lSuTq)_Qu3h5hzHdZb7TwNTM>rDx%bqrFFbKfPKsTErxLaVC#3w&v4gYdk&19-}}WiDJYN_FxqHmZA^lppDeV-vYOmt$2hn@R}b%3{eT*$47iY4eOcgDE!1oh6Sgg6(J1P)fEBR05fWN$VoA~hdZ_aVo+6#?Qjp`D{OSFY@fn?d;1pZM{NY^PT3K-j9YK_vMt-A(CeQ4VdL^XexGR0!cnvfp<NVkh&(>f?!mXH3yLRn-jvwj$Mu9~U_}!@BBx;#xKqq6oX@+wQTXI&^mq-3+8iH_<d32#%kUY`oX>h(OKUo_!HA_fbrts1BtgT|I2Bg8MaqS4VI?h&8Sy}cD5hdhO|BZvQP`W0Xn41odY!El6w5f`Jxnh|+XXedGq@^haYQ|;k7^v%jYy-5jtxrSe?tgrA(e?<<Y=NXhO_2Jb%VNz<fa~5BYI9_q%#>B)fz8(n+_};$*gOuO+90ah@@oV!RksP{86Y=Yf6i1QGuQ$5!g7<;UlAf5YQ@q#zQ4s9C7_!f6t_Owy53cQ4Y%E6v&Z~N2LgFpgYZHzB)!xGVgJuDAIe7Qz=uD4dKOqkHKN3xUB7w+OmhJE3#^1d=zsGaU<C<#VKMP1o&i+0nI4vMZ{<bH=Hyun~0b#1Y`Et`aHwz2xe2n<1bo}LO(v>2vK+f^h+Nf#nJMH8FPy6@YhF5D1WC$kEdrt+VM*X{)XP5=_b8)`i7p#OSv)nj#3gT%t9o4kO~B0O5@%e#mjl-Lh44!!QX;Z>e*0R;g&dziBjrRifbHGl+HV%lh>dAUnJyPLe#5UGWCerC7GhfRzFXVKDnQs-XRi}mmh2=3i)yNCh6urJ!qIn^ynikdz-uFbGI?^`t;a3(PK`e2g!w?U-jiqPyqDcIiI8iH*ejZ9@XO;#Zu5u_YgibOeaEhV-R?tsifg;B?4IS%ZodNwnw&6+bj>|v6W=UN#s{(;q;olL#xv2e2>(CY5a<aza2;>g&lv^z;q#@x9%fviz%fjv<zZqk9%oPkGm40#p!@_B)Pa+D|$#yg;Idvp;#pY?Qq1_$y?mLKfu26Oj5(p4V7~fk=UUzVMed4phXsI)pdlajDhZvj;#x6&ohf2E4NCu`yAu}c=>(aYFtpg8cS<)n_dM~90?*JD2&_9ie^;+QKFs`QhH7!dbqSYG@|n({ucgM2%y?oi=9z?7NvFO&JgpMR99Ov61_na@;{Dfdgp4HhQ^W)V-8=;4aHW^o;;+-V)*Mz>pFfEgbC&2*HR0Ai*7$q)_8*tK=5qg(NGJXQ1lxT`uv5AEg+^A|EEb&4gr7|6eZ#t!RbvDJM6Jp3j$btif=@=H;4R2%?baBCZJt(EaUg`ru=7x+bafEI1>X@p*bG*97N>w)CZ$V+$|m@*WO@HBBp%Mk<lHIo>}@MU33*j<WfHO-#dsiDEe@%k0P!;GlOOGqiPJwQy7#ZWwM5q;;5gZB!OA6s4K$?dTLTBy=eX`)+U`u2Nyh26ql;FD!1n8et8Y%y&41^6&VvaleJ~hpw#UZ)beUgC4_J$ar0zjk&L|pTwV`)qE?}?qdMdfr+8h;BX9B3TH%RZ<xSy<+!J*1kmq+%1o9-N7By1L%Tj#1et59&(PX{pO$=0eRszGfXL@Fj6-}m&Xfi)WDZp^?CQE|tr6o+p!?6x)Di2oi<23j~X4B@Ps=#|H`{tGBvU$266S6GV98Zm2qrhj8=qChM7!L<4P7cgk%zgBzfByL&P|%+u",
 "2|姜": "c-n1QTecmy3Y<_UOX$s5vNHc^+^PcPW8Zx2V~JKvJc<If|M};izuMpJZa?S4$o3lU|9+DCxU)-oW<M5EYi;_L^bVV&q}zu}>b==Ysf}^917y9;l=jw!cIalUpOS8GCTX{MbKiF6Y}&VvaYpXj%$LW$^X#)Bg>alTuY`Myc0;)E-jr}*LC7{1j@WbUk#ED8vqC9{H6ipnJ=I^`Bs1$Lj)DE#JcNDuvOgV|()KsB@zUL<jU(Z-b$SXhvPt2->-p)7d7Q%Q7*<gFzI=W5>8<>6e4fjdepbo$@YS`Y`*Y{q)`kx6U2n_9TkG0FxY8MGh2l8OEq$@p&^nxZ(id&Qfs`HFXOw^D(7O)Mtdw2vhf3R?D`kBGNR$C0mhTR8`DOw)DVhl3mc3A*rwpr>WNSp6ZMp3$k<DBMSH>zkCo#g&3Pt9e8N0jJ(Fq1Pr_ASGlC^tgC=3j^hYX<cl-)6gWOG`svoTx9y5C%92ks78ONaJ8fJDix-J7y~ES%?~&g~b7k!;^RQU*XQ$;MqJgV#bvm*u&{vLLkY?WOZ{1@gF^^p#(j{1Ytn3*$oB@?p<^%LTN#j;BnB7g%nq2rb*DbKAyoc?Li=LUtk(I}#|&ZD;LN?_eK~q?vI7o_atJAWYB0$M?!wYwqEx!6cG)$k7DGli{rGam46;d`Sk%Nl#rklBxifa7(HOByY*EGGTi>A_Q-*bqd}~sOodBM?6TPcz1!MewTqyJ+sf+x_3yn_DoMLIKw5|%L{$2N#}rY$biHZ?|NoXKX(hvc9Ep99atJ^Cs|+ihp6qj=O3>E^Y_mau&}WFG_j7X|3hO?NcTT1Lq`7L6tmTmI-jgf#3~^Ld}}*o)huqfCx`%?Q`8l{{fgH@1_~5Gws}Sda)9A1_Vc9n;ik}v^z4U-EQw7snNd8ZuMpbHzSDe%(0o67XzPURwrynxT`J*e#kT-rzPv|ORlFPZqcL%ctWOq|)<G6U;h@VK2X#Q<rnCdSAszkrtCPr)5z^CN5kUA_Xf?sYRaj8hqX5F`m7vf$%O@Vbs))=p4<Yh$rVzvt%Kq{wR<71Vh|*L-fGUn(w^gsvfSb@C<a+PZAK;M`b<Ii&KDesDD64bT4giYO2kus3#!rt*|3gS<ooH)Rz7ip-ZW0<2TtXBH?{U0uU-u6o>a(v*F@R)7Qv{M}$z&J6k3IJuRUD|uZ;gVW(<4l<_x6W(=oigL+pm5Z>vuFsrID?Xv4^oJS6NEew&-V&;hBFXl_f-HR}Bp+cbp!nlX|Wj{unrMW_7|oLn{&Wq-&7*4Tz&Z^L!imh7L|bWOw>~T$n6_#>S>a&pckjg94gKw}FM&^RBE=FbA7T=I0i(t#+D_FyYr(hi4mz4ym;wfOd```=i?!sLwlBvX4v~K}fN(tz9KEO1cy}H=876Zy#xo@0|exv)xdAp%d;&ad)PR=5AIjfGQv%YDUW>LONQ!JokP{@VvfRiYo~`TXwkc-b&)_V9bz$nX0wM79;(cZNOhb2;d(c9ebAa02dK>#|fESorK-fD@eMOE(9%ng<6p6c62VG7)nel)*8UWo#AWt(j`Uv5^GUsasxQdMyhqn1R!*$T7pqYPhcDoSUah7?A~@PUHg<;AeE6pKv7>wv8Yvva<rFol?CXdPD+R6wg5)C3#?gPc89q)Q~)k}S_>10Wlrq<+W8q=Gzi;Ww*j~C066p3uGl}B1Bvk5jm&2wC@C7{3OOjFWu~6nP5}WV?U}z(&Bc*~jilA=i(6q@+{b+0;$Ecv2{59x?02OByh2|TpS25MXJ<h~X&eQ{4w_zhAwz$hYr9fDZe+Y>lpoOr-{i1U&<E@+yo)Ay71N_xMJpFqweA(*Y~%GDq)?tbXf!OTwLg&KZWOHZ^SYMJa`3f{lJ4UzSseSO6kR6(8Pe>k0_9fw`YGsN5KUaJVfo0V|4~N%`p=4^L_mb2H2dwnunS>UT=!YL0IjxXA$uqTVm)FBDhO5*iqInFQnVC>T^ts5M<(W4^wTH(h(cS3fi>Buh4c|tf2|Nmxs8gCqm1OfYqWRqy{H-~o%_N6x0)T_7n)}$0M>n9D6D6Hfvezt8G#;X{LxGSxcSKd!uvvwUSg&66lRdzr{(*&A5?5%N$?V`aHRkOzN6TnMH^mAowvN-I>}$s9}QA43_8E;Oe=Z2x4169rYpWx^qu|hejiN^m@oR|_3Hx-xGaQZ(CQD-v)a!t`={`=<Iz){xCYpK9}|pq>qdX?yJ7->rVt7KAc0mbgw@;ii^N-Tu_$f;_K+$+FCf1Of29;49+!;^1@=3`V#9-8cs*_4%(yh&_M(m!^Th4ytX~H9ym6WRpDWIf&nhK+ceqHa-FgVysB_TLw;MOWS=a`r-MlG|f;L!l=0fQC5)mb9#(i{EKhAvf-!85{h3|$d454$<jTv#Q5`>FuR~QEqwix;96PYg3^A)yrzz=cZe)-lr>V4kKPq&xCE3f8Akg7^(0&c9tRj8n0usJ^}`MaYWexeBBZtvo<LFXYHdH==9zCAxlA?OhP18)9sK7Mos{>DsvjK7$T_iTJ2;cn<DKSSGTQjN71d*k`l%Eb{SnDGM~3J!jav*91LjhYd=U|%&326n@!_M{xOz;r7Ip?!L;c7$<}BxV~LQxY@qne+@@q{m9F`Qe3aSXYojD{42MW_UKGCqjqO(-VH#)F(W_J)w&d2Y)f6Uw9r0>W3iXr}I#B(8}PaXJ{e&z;ks(hWiT2B!2QI+GwO5ezNv(cUYxHF;>#oI-Pn*AHBzuse$s9RUK7=`tUqtM90;;i!pHZ;D{1wMy;rwY)9hu(WtBRT%o5}4u7HXep>V7UNKU9o?qk%YAzdu2jW7z=;T!>kk=a}IvpqUO}}YI@6n5Tk62-3l$GJVNd)OUjKCRPy+2!VFvAy&g0sQ@rdu0W1X{u?DlhDkB#GH1ZiuAt`}+81#FcpO-_~wKbe+j3)O39u^Mv`098sUpYm`p7KKD3_2Y+f4=p}eWkU<f^k$CL{n4u8Nuo((LZAmnnculL@d(Udd?chg|EC#-7ygy$#MhDN)rw<t&MTP=RxWpKua5J0=nnK5+fFMwVVF>t9H|Z!HZs?~bg-zN?r&G82opc%A=1!kIH_2h2EdE-$3$|K~$=q5cz)(&L<3BrMv~nh+WQzb}bi#R-&<a^2OYD<vBLIUPR?FaU5q&9zKW-8ffz3V(R{L~_d_dYF^fe>22&f$?$h18VM3#xH87c>p!ookd=QsdknZ!z9C9*V-EwoAYD4m(sk(x}|K?`MpEMp?SbU2m7OkgE4XXFfQf|4s|;^0O+N<}!+h+!Shk0NLn@e8+8&gU{zay}O<sI>N!2eqH&2?Pt)iAg*7V^a^h;A*If$HD43L6^c2C72;#w2DEZz5XeB26AS%V){IRI|xUVXa+?Y&8SrPms3695>^Wy=^r8^h6VW|(ew!%p+#BKX9o})Rg(YU^7Dl{>!WIn2L5GUC@?_e{dDysz&wVb(oEaw2Pzi6{Je(rQ;qT5-k55`aq=(!<x~$i!EBVRGsXZEil1%~DAr&peUpHjfx^p3TpIc9C`NR?>;!h#jF6Cf=cj8E33<g3PvMK6J|SCkhyZ|?l{}zjB!PyY21v!$z#J-xnh)3wrV#i51<o`)AJ>drJ7Z|r4Q<#LS4EAWOU%%%AT!jDAZO66C}WUr;7|2K;6qeVecVFDL^GjQds4YijD?7Brs0()%EtbofzZVeC4j_53rT1D3p&FBz?J%;3qc9iT3k4w7~>MEddvc#0IiKy&j>@tN!6EMV)#+qgitgq=u)C+4%$s?g=1jN27?>VI2vz85O~c1KE0cVacdr-X9CrsBo9M%5E{V!EzX7Uuu%OIN;>)}eH4ftx$~_^C^njDNA4Um<A@SQ3A<u%?#5^#X7VOn35W7HMhh{cK6E7<Dwu&C5woz)BkF3#BG2i{oe9kxwlLM>VEIcLSWF0xOa^2E^MPj&9F|GX<o{H3c`Pdb3apa?RwO<0UpFR}ikrjzVWuHy3b5B@1)jnK)dPw^1yR0x6zu4oCe4^%{O_Pf<i(r~62b|dxFtP${t1^KXB@HpY@%=x$^AS#3080va<#f3g3FTTRl)I0bO7mnrJeMJhpIx5ZZ>@*I70-iiHamW5acXkHkQsT%*m%hxMjgsRr;dUWK*VU<p2Kr@BaXp2@<F",
 "2|学": "c-nQC3vwi@4n#Lp^8)c_Efcf<ZQP@jD7QWH9N})r0wMHCsrvWt-@nTLYU}IR!(iAc_U8$3*V-JMR!(BQ+U}06a;#l&&ZULh+Po`=A=ANA?Tib~=2$Du>P&1}FUvveHm}GzN7c$YO0NknTSF_`=x1NhHF2<y(eBD!n`yf*yoc`v>fl7ntLCv?hl9(wM1t1#+JL>x-Ft$i9WC6aj@)gh*^)-{aD0N>#?aw?^_C)y6T1$teXZ2p#<97>9_1cx{Zv_4cL<Ef-L}j=r_BrEidZ@Ou?x1bm(0Gbyer4-Q|IjdVt8Dt*HZUAr<Z!VEL^YVn13y8?tScf!O=|D8FTG>c3->8M03yU$udgQ6?dt1UktNr;V~=gf<v2oDW_h2#=?C9&pfU<7(q0J)wxSzTugei&TJ$$dj#9w*gmkXfNpbgmqd1nnCjd-G2%$4V*ewzd}xAQht!kz@t<R@oE=zgER<8QPhWwp#-_k#t-|C9LA6^b*V>u#94@SJDuygd0}}M~IH8?3T5O&3)bCgsn_*zqBia6i*(CPT@TB6Bi~b3gVXdWu{km=ZKk(JZ!Re{<sknps`@EqN@bva+h@gbiz8TEH>XG<qSx=VLPZ{4`VB}i;0TIGSb|fV&Y(|a~7^1g+#3r7QMYK_OTNw-(C6x9Ytrpm_(-qXUTAr}s2W1ZOM{Xs^1&tFd;v_;MSJBNHdndMMBt!2zBgV!Oc@od3BnB&q7>MDTF<$G4NbMx2Sw`Rq(|4$IMjX}Q>F1cu(h`HR#1yb^%Ujglcc_e4M#?*THf0EDIc^-4t$1^uOnES2oZEJXr~|8HwT!oUdNHd<*xD$Sdk-WgY``5iR!10q;rTqHth6$$v#x$8?9!%Pr$P0>SZ9?q{4%Z~X7iXyt5{p%T3EGSi?*nQ3wI}@mx@~J5#hsZmz?G%P7+-=Od(weG0}aAzH>x^$NDW4Yc*~YC<oj+b2cHOQK@e+?uA4O)JlJA=b4bEP>l4}G^eOQn~l^#`IQoSyVV90jgxD~x^j68^98zYA%Mghln^S~wapi5ws*Bxz^HLy<j#H%+h>kI?N;C>-UyJ4{kj8=3bcRSY@%%qbo?|7&>8mAi1Zoj%)bm?SHDH(!#Q>B@wXpoYu=js<#X!u>VL%tPwV=LB7S9N6H{kPF=}le5p+Z~xIkK^2w0pv6tIPQc&}wn&_6Nq*mB`)mqBrLnUYwDfg4)Gw*~sq=LPC&QqV5jQUX;xxbWK*jUF1!RoB}Ac|r)BqrVMM<X@TN+#bXzxjhz+x~`ECxK(AQ7p4SxYzdm#>yAFVKpK~8_w8gG;M{L>aju#lAU23{_6e5v;t8s2h$`&obi3}^3GI_~UrOFEd)Du2_qUwv8cNd(uUk9Die<yH^4mVE$GXw?trTPAsf2YB78Rw;4`Zvy?fuOuo)Yws`@?zv^6|H5uxKjP-+PxESSh!nz~d{yby6be?g4I^k5mw$v7Ks_O$Rh)eFq3H&Ajq#k)YArrfs}}{0c8z+pwiYBojZ`$057KLPB!nW=ykBq}#MCKn2x8$#q6r7M?2!9<*IQz&C|8JaG=rz2%zLWR)Z_y4-b33GHaIP+wUk>9G?daKe_}_?#4(FC72m(0|hH=l04i)0Xc!5PM(yheA|_o~80jb$qgR{dq~Mko~mLTk$@@=Iv2(7wj&GXx_J1c25bMbVygCw~SBLhIRY#S>tTpHRp8&aTP_4PG-Md|EB#5aMx_>h^w)*(u=@ldAKy~;q>vv(a?Agl(ZP{D~rDpI7&cY;$8%j1xNy2t};BPEO?u(U$@zm2E_XpgOO%&S1awS&WwoU*L+bQld0+d%T)n>={-$Nb9xn{=?cSi&zf734n18i-5+mGdxZ}$XL;Y{cE9K>Z=vEgEm7LZmoj;a4HYUq_V<_0=qKiV8|2j~61Uk`3Hfjto$LLv;HxT9bs_LSz`rrlV>GBH#^IAu=f7z-7?nrNOISGrg6WB`@wG*>^2FM%*?LG6kuD{Ze)WkrP2Y|bHT*~56Yt4T;V6&XLd!ZTGavTHXBv*jXBx6_K5B+(Pag97i428=9{5u<h4F|P{-qtsXq6kv=q%C7DTUBxzRN~RtD5<SnX)<XvDo1ki`~AnxKaE*V?VshhK5tOS=z@-s;<sxXtW=0EqxK$AKBu;7-6~R<cJHnUvw|NANdg0_E`*BS$(24eql;h{MtiJW40a9%yEByB&|JUjVKXTV87q9++Duzyb?*IJM&R}XXYbEBoT2g)NkSnvQ!;Cs)dRnzDe0Tt0j)stE{<GTur@y@QLV|m+^D3MkwscyIcF!USc%EFsQ5wd8EM;4GdmS@5gLEfyB(Ub3?itsL_vJ#>~z4_yV>)Dv<4|G4KcL@l*Q4F>c`T^ca}JBy8^c5T~|4GjiWlAZ&Roxq9-IkEY$3$B75VjO(JPBRS*fiA+%)pFHz_$@CEw%S2)^6LM$1TI?d+kuEoMP97ecIvvUgL^Iyc=p3J*aat`OIr7TnJViO5AtkKmBbO4hUh+KMK@wcjdv{r*-P^h)rZn@L`i;Y$@SZ^iCXV0}d7eIzDz3k4t$n1PbtLJ1N+Thmi|gUJ7Ba^pN$Tb$!6oSp5v9;nwRaW1AK3s1n=C(O8Q+h3h*ck-`H;Zf?DUiUd*zTl`%wo3!~+d!;6Rrs!5(5oJpoa|E6NTFpgV_{)Zp{+A1qDps$2_Qbt(TIIqZBtJxt40mWQ20NsOC!=4O_8H1zi1^Vkf;eqDnbp@%Mq;;1hTT%5$p2h&5nUXk|T=T{CQ-KMCF#v&mM%1lG@96Koh{5yvs%VjDS6n7qfZ(I)dR`?rSh-M=rLz>5^=Zs(?iWKNX+O!<Dhna@x4CyKQIFJXTNVH(4Ay45^DZ$Nophgr+GShJT{hpck;<g%!y`07L`?q-!JYO@M=t#`AGoMqflGAIfKUahZ-%h+iB8+y;S@nwRs}(iEiJ}_SSah@RY&m1CcjiGgb5@J?IHFm79Jw<%&-((+e2=GURbK!n`{T@F&tNz!N`q5%Nj9r4{ZS7F0W;GO0)nYjWU0115K93ylyvD-bsmVxD9Ow;<S8ATs&V!2NAEpQIWrA;+E}h_$Y;6Mo`;!+Jf($Jmqs1pfeHr@g+x`93dIBc=0a)mS&N2)n4TFgGsE2LJw^V+f|*0(4C>KmkrNlogxrA9<wYO)YF7UF^B>fXlob",
 "2|江": "c-mc93z8(M4!aQV1sL=3Svuza*H}pgs=7C#CrKqATb7M$e|~=cSO4GE=(}*xs?GVY2;8&JA=K84e$ZHJHKD$$S)x{B)<oyF(GH6LR_+ki?4o^ITSTozUl$$CZ3-O+nLXTutZ9C%!nnCk>b2Lm=ib%2P{4L<wFuwZp^p`Q(B7&y7rMus`=C~LTIH>KTom?gG1DWeU3B#BiEdx(fHN$#L0@%UVlZJJ!^YhEIDySp6EWSp%`+DV$I7`DSa;AmeWkhJezvzm+j&}zb?pMnq6Usf9oK?UbEfSG^MkGxBheMpu3fTR=#1L#S+m2S49$v5c^_k$d_Zj4Bg|LSoZI31WieKgU{+^;+_sbqu@yHAZOxQov^uX3b$MC~c~!sB?KA0W?jx=e@xA2+_6dVcC|HL<s8<L!hKIbZt05i-^}a2q`W%;9>m!B^t0R2g9T2-6XNU0&YlwNG+ty7GxW3W=3m-Sd5T-O1Qto&CSPknj6-piRd0=e{Tw}jv*gl=04aolTf_M*t9kG23f|X7XdYUg2b~7#a?N0+(MQF_W;^$ybASyz?J5C%Va5eaO1+>p{SoU%t`q=Vk55IZr6*FZ}wD6-TEE(x}P)2u85?WZL5d3T9h}lhG-Ek!eAx?7CrX#jbX3M!}8|y;{bTpPgn12OXTTBwy9BKI~3v+@Xj(ikDSe?c<qrWd~9y;h-c#aJk!PeV7$cV`!u-xLRW_Xk9yT8LLw6c;UsP%%2kf9v(&stO$f_@1ilOhPpXb<cYRf^#JQkH{%+HH`X-5nw9O)70$tyk`A!4QIh;awic9WF=V?Ju`cv<3<4Q1z>jxC25UZGYhz;s>&`H_@>t5AR+_dwOeWdzP4c_^y=-{w~_KCmbONdY|dtq(POUR{&yEowIkZceM`_=cq|_KH?A-Ek`1JBF6ed>~m=%VpAB3Zo60J-aB{1z4LBYUAgJ^Ey``$N_&i+A8>#*9o<I1cO$Mq6$2E;*u<0wSe_M~SGPdObk_?uos-|Q@GcaSoY-Mmk6)Ev_nZ$;aJh6&t{|7(at>1<UgD;35Yay%*pOUwA4VRIFz#_chvM^!!+AT6jCB_~icT7Yn+APCg3wTcptq%u;CHk%s4-$^`AHqtv>oR*|IDmNkJ^9jsVa|RHGdti+Ks5ix1o#$?&8?LTvB{D^Y6>~U*MxDudmZ4Jw|mSEad1f@@c`GHzJ=48h1yu`6r?kozk*Dp+}*H+Wv^-fK(GIQ<7Sp87>TU$qrK!_k}QAg70kfP@`nC)h~HqNi_<s$-V1P?=vec#=P#}=GgwHpj-^fwcBxlLF}%iL?WMbfsHkj5{1_<L9|?nwWxqJ9M_VrNpy2-9c-VvgOavWh6p4oLiuXo)VQuOe$PXZb#K47Lz(PZ1wY4TzxHh(#lYV4%MUeZsKwt7e_@Xp^{^Dg7lAAk(B?PMYKxd7pMbE={SBP1jK~7?3GgW)PY3{i;1sT^#^aFnR*TYx&s7=?L$Aa)4Xxl!Lx>dhUwMa<(Uqzg!u8gRWQ!{qT#w4Rc<wW7c;byiK&$Ad#IV8-w1LnpgZ6TNe9&n_r*YUv>0WdX!M(nU`V~HB4k07x)yX}ckcEa$2yaC3>_u$)#Iq<(rWL$th+IWOE-~PW+<4<$WD7p17z2WW6*hVd=jj_7e!gi~3uqNN6VDP!9$qx+1uq(T!3#%Gc9CAtas#D%__c%=j&?z06aYR8c`{628m)qPnjd%;aa0RlI0BWWi}(T^X+$sK>q?)YUk%ZK;R@5Q4?wdPRX+p~ALa=n-ZTUgbf3%cMAw<aUhrE?L*yq~81;;Ra2=@2UV&#({n@qPO+$yRMFUt;HG;T{I>shxfx)B_Y_M-`qJoVrS}y#FaH^GoNczElqpDNZnhC^m7w$0LI_}O>@;vUqo$>_i0Fv){^PIk)W!NQUFBSA-=LAi===U_bA+$780Y=1I4p+sqC{F<exR5DKEi|1?m8mf=EB|y{r73iZ>l>~Z+<$i_g~fGhUUAK1#6Ox6)FV7le~5oeK#TsSQLthN8HLeVq=R^1)i<o?Huh}9XYCPZk$y1da=&l#gZ|`Uv<@3869Xq#oUC6{__yFD3E77vZa&U5{F{q9tq7WfT`GMH(!!+6R0D-^zi=9e7E2IRqoP#&Q2RL|!g=I`+$eh37z;z*a*C$vi;Sl6iXe@a@md5X$)~0PC84S*a)GXNIVBmAP}#(YGP3%mAo)_9`u`b<C?l(81fNi`I51|eN?7SdG46a8u0bIwYIa!?@xm&=EE4T}Mh;miF@q*dWI3vyWu=6>YFJq@dk&#aN>b{q1^2Ip=rnMhZtegGP1fQLXpiw>t41NUQIJ$WQ5;YVR@P6J()I7(zyARGkob`",
 "2|省": "c-nPYX||lV3fz#ABhb7SAMbw~uc|=0?T+6Mr-4rcV}Wjd{rXk^t-G$XOZ~T7tKNPW%2v1DDXVAo6S8^Qaml97TsP;4Wj^LgQ9ols*3O3X%4!{wIf#_Cxp{5debo7<%-w3;S5_;p^*YYDchu7<v*TC0u|_=<ZG6qG!+jfNtJ?68^}ZWbF`RL&Xv3D)jaGZE^JY!5K7FUG?lH8t<2v5^&!@1B(>#T~aioM$VW)7|?6l7OjMG!N*6CX5Ymd8q!%H%zce8bcZO_p1oOxxZDFC)cyVsmK+LUvu&D?Bt^eWHRZZ%amoW!f$mMbdSJ$z~*6q@HLIlOE4nblG_eYH4pT@^>|t%V4wk-}b09{*U^Z1?}1=TOn&=Hu5GXFi3FyIpl)?Vd^#Tz3_>v6`%D{`{!mQPzFDdkl<@934LY61L&C=M%O`HIbFo&(E1ks<wUBpUYj@*AQ82SBN?ps*XMOHQlyN>fT}Ie5P0IqOi5|4604;?aiiT0$N*I=4Y8@?joRChAeG2#|L~R*+KziEgVyxb)QI(tn%7aMxX0;9j(VY<W$PAP$Fb-mfJqt;|h5D$+~>l?X)cDJ$nz)v|}$9hpctf%eX>wq$7nm*)l4Sp*$pP&C{*ch!+$h-ZRU{`i4g+#67p*;Qwucj=uLT4_gSPwl{h<g}W(y?(5u?K>3VFD6ehZd(H`9q_#EF%wc9ExUGu-$RcSDt9#4Mj=G=i6Qd|Zc1Ux$w%?k8Php#CeftFfpP8e~z?t4akyb$_YHZGX<_2gBlVJHp8b7;-O4dhDA<SL@Nxk;W@CJLnv8y#(3ZwzT$6W{q3hHqnP&|bL$tTUNzTNYzCA^0H7gSJbJ%D%(^LtHS3JyJVs{>IAj5}jLU!2`M!Q$Gtvl8Iu?ayaSok)Rt&UN_!peb4A?(+o)V&&SHZ>6;@|Dej|c!_a(6gvv8Uw}oX3-KGiy-bJCqVJ8hFX&EoSuNaa+_V~S;f~#H+#`EUP-)j3Lv^SJpm5gqTRN*L+RcEb?W@R|q4sXGA#6xV=y)zj9wfN7qt*7;L~2xCtIgZb%79aLWPd`yglgx^eF9k81lpd@cq`m>XP$cvpla-B3N5f}1OUOM(?6q46Kah{RZol4P)W5%aWY;ZLnn>a)u!iG3@Tl4i#Z|SmgF+^VF=dBb*&~QT~JZ*=gf>Si;)5zUI9~>MOwh4EdXk`W!%w&<=f@{$yqA(^J5Xu(c%iYJg}^pS+(nwF1SVU-FXa7tdYj-?QsR>tF2(7xwUjWfP6&~19$2Lw~3~qI)WK#8Z5&s_y2@GcHMt&zM?x!6}6rK7tLldL!z_W*q_Hqmg>D~teMg@vY#mlQYMY9ZCk8bb!Dbl4xhE1o+BS{!Bt6U$>};^t;>RH>{Th$P#Kd*JLgM?llQ!N2G=hM*@pYqnJ7#j_e^?C!UgeNiI9hICrDBV10}@F=((E{j=YK?V66S+{l5xv&%>`5(7(t&CkVIzBjA6e{TK$;e>Cu)b^Az%aiKh_sK2#rr*RjiZ+rMTS9)Zw*T)9ZI-NJ|N9yTPXXpKv!YAwEoiD&!L=OYc&0fGts#_5;dp&_slXQ)H0EQV^3!IsELIxDDi%WW&IMNF>TN2UsJrbSTdtAgk2q_*rCvHa#S{{&PraZHKaX1_&Dd4l+E{ARrch#S9vnjAl-Abgm4J^>LqH=#cwOs{`R?yyTp{Y44>$OvqB?fW|J0^i!y|;G)nbvzq$mpW^?=@7s51>DVd#pDpuXwMZn(jcy#w-+9)5+1Y2mWCMv6Ca{P7vdhD%Tl43dZr+vYOb5iBYo?+_(}<kjhmL7@|s#d(j|9PH1cliN(!#yf!u-G6_T|vv~YW0A%8Lk6G0=z%#KJv%8OYINh1n8*Gb-WQ=^J^44L0b~1oKU=~1N=M|W)cZ_D3r011|2Qalg5uy>E+N-4qGp8<Kv$+jQRVP`mX&4@Yp0bvm0zs+Q@n>HUuO~DCfZfK36sobVkHjVPd?ch~NTPNdUQ9bk8(X=qB3L>PUGP{s9zM}tXrIke{U%0Etj_>#4u(pW*|KpPV;eHQ_CtnoEXGwtZ->1w)1omTX)?Izk@2Smq^&3DBJ@?0GSJ~9;;Rj3*86+UBc|WwQSaX`K3my?+<2w_39o;Z=`HlV`3gUKC|rI!;ZLvqn-FQV?dzJ9LHG*^TF`9pj|QWb5jCL@f5GuyxE$Xd|4f{Ls`%H$ky?-ANnE|e%{-eNU=j!J$`6AZPKo|*n6zv>4r!=w@+@ZS)r%4ws$=k9v=33@2dasxCFeS4g<{G}oye1QIhp|s(uB4acZ7}jZ9zh5Sg0CAUKKt@Of`f<VTP&>zwnkwylOT%N=Jc>$~FAroFMVLgA7X-&y-#~nNB;YK2+mHNHcOIQN>uHGQ=;oi`=*y7jPRyFm3DlU7%u+Qc5JQ13t>3NPW0ed5;mtXVEJM?TIAU0zk_-McUyPa3K;$KvmTrk6J+j$DuyXF<pa$aXeK*)xqQHm6)-MRpg7n#lgS<+>D+|PUq|bAayOk?@rPS*Jv$7tLSOq++NgPTIIGNt$-8BZCJ}Jp;6Fog)KDA^g;-IYB`Y`*oanYJu(gnEr~dwD*wD;8c{f&>bsgaI#7`$Ik<w7;JC*r>H0Q`zRTH?JI|EAsVfZ<M+%)NvxAh|yc{Sv`ex43s&u^}Zzu^)s}L58qS#DkRVx6ToHE%8szZ;*!(VWeR>h4Ze@Bq~?MWJbiy)06<O&Z1xbOpA4tE#L(O%$1QFshNF$PmnH7LFqK~+W>MIOUX5b!vh#|wICMNz=d35qSV$Ww4Bd>>)i$OH5tS4-p5mRvL%QM)F`9oWai5e`I4f6znw#u@}=2iHhZ^3I0-8XM7gN=OtCys-GfwH=u~!1c$Wq?m8Xk-95`^2;rzJ409H9iGml-f0Ub%HZHnY~mI=fvfRjK^gOVQ%{{zSz9bFCF7=^b~ywM0~7wqK2i2KQuT2?Ii(mW<jLhGDM~J<Z*d=W*_S(_N{lqplak<|acC~CK^GLVseK#s1l~YzR>iVtSiey;pxiHqI2hyLemQ;9?W9;x!RZEk*P8|7NeM}CI04VB7+SDC_enES1gqc}73P)8^VE@&<W6WET*rBxpr9K>`Qs)jO2ko4Xp!xr>f=DQb2;Z8+91DB-l$9Xg|^d<09a}@lhdlkN>p9I8hvl786&vX$02ti366W{GuPY@-m}N?6#C3w#Av@iPwdAvQpFPb8BONBd`%D+*Y7uCxu4AB$Y0Moa$@(MSw~S>^WDJvq?xGoxIwDK|MM_HswC^eG2uFWogR$7$WsW_KGVDOncMAs1lqJ=5pw(E*w*hi{8#vAD`1?|N{;EyL4~9ja=M9_U-T@ao;^sUE3;Jw(MKgRm8Fm*{hK6HH%Z`iP{?kaA;>Sg=ubr$gMvWz<Fi`nEMP?8+Z2Vdr?kLpq>(86g5hCEPh_EHB0)DZ9|;U`06IkYzzji>^8=Ss1k9&hC<}gI0;68Yjcl6H80X7ZW~tp)sOGqye~0qt_wWA!3_KgF",
 "2|苏": "c-nPXS&ke#47-r?V9EPgg53WakEAT8dw_h*beZKvD<#+O-@ogBHhb@<)c;!R=HpKR=H{)hz*<{@jb+;dI~O|pj4o(a4-C`$h-quo*sd+_a|k=VPGP;ab2P8pYTuBLQ``4SpVmhIKEY@6F}@}7*;nh|0{a~M%x}ef&fNoh2JpGY{(;$S)kBtg-0S!U_SXKw`?l9^{{n5Axd-T0>ze-pKbQNcyN^%72}0>=pBe&eK5L(!rXV<L9plqx1dmx=pT-5)?Rfok!Y7u#(&CD(u209g;5gkaoWE?PKx0HK%~AbH?h$hX(moZ}xdFEAr!ii11_(D291Z(CaOvpfYroYtLU2gC^Bi-?Rv2&VjFw=B76iSY`p%h)F6-UWJYHLO?$~kiyhq#KTT#^!^PUc0t=2AZwp7Q)f>#BOnd(@_%pG8#E90fQUvRhF)9b!qJ1v*PJ6#9)_Lc|v=!*{Tw$~HMkt7n{ki$C<@;%QFb1)vp6zKI>f>23mjCpBI#C13MV)N~fU`H72;XlE@MDz0J3$tMgjseXtRN+<aH<|^})O~iu(D6*$y7!bYy+S9y*n|bbv-9+e^{K?^y&`k&8N0^XMsEfUz+&|}7J(g@9|YK^U+KXyMHkPlOzAqheR@?f5j6FjO6;8Q6r#EAz;>@E=8*v}#^Z!p-4F9BH~AVT*CMGR96)vFp0Sp4@I`}U3AZCf_Elq5=p?N6eYcxf8<EgYZx<UU+yR?Cb&<4Nad4X1H;cBl_e=dcef9E-UZ~A8;LfUh1WMw1C;~80yw6-kFnH{6=z~nwaoQ$o)qE!_v^tk|Fc{h&)mZmgBKJmSmoH3>xobk5OJ5cCDRIDBNp#{ep%X$})xcW|VWk7W5=pbu9DGBx@0#3=fPz5-bwtHQ_p%dcTb5kVYn^ihifw1IvaCxKlFyW3&mNi~tXAs4Fu9u9eupvTMp&U&v!v^WqzH?3<U(3u?RCNv)^`%*L1as{+J|MLLqZGdqD1WUrK55U8L}=Ege=?r?m7{A5jD*Y6uY6YMuaA1vXBZ)ek(jyAj?aT*vw{QySJE$fbi@#ER{majL3>x*5q33e>)D4M2Lw}xi0@SM6`W7fO5hw0iqmPyBdK2R#=+39^jh8!p;EgvpW$h`);?5X>0ZtT2@ah%lph|r2Qkw;UXqLd)^GJ3}9hn+el&pbqSjYhf5I9b_+vGk$n+EzKCgCI;YL4dJK}D`$~;|aB3|HCFg-ybq2WC5(Aww^K0*3!-ei=sX3_5i5G(iQmw9j`!Pf_oFxAnD(hX0s^HfH8}J3^jsW&mk$D$v?35IpdtJuzTI&%A|9R3F8kfKxx1)Rv*&m%uVv7xdum#ifB=;8cAV9q&i+CFHDC=XplnM$9{y~7%?pgI#EC<bx+h5mlmf{YCjMNW|YR5#fPiS31(;*PHyc-%C$Q|<ZoxN#A2M|Jn&H4+b7A%PvIN6qfFvnCLwg$qyB*zBCl!y(aks?9jI>VBv9Jih}w5n;|bB{-1Z5Lxo2e?pz+g-iv75vL0sO{$_l2xSC1r6MDt!Yst&>Wo%aTL5@Jk;vFE(o@X5&;I8nIK@hed&45n&lkfG;eC3b7w~LrPS`b-%5yHTOkd8Nm_*Ad*tC42rYFEbQr$Un)6Z+7<6P$RngJ(s9OHFRRY(+H^Cxk1a8$rh@-BR*VkTD*%^fd@%Pabo+vsS!I<4Ay4P?sUO#lR7m1+9^=Ll2?mg_k5yM$z7n;QxQOYv>I{cemADuG0_$XRvZ!PaJa8>vpoyckHT^m*y48~lqJRx}__}jU(`77Fs89}*sl#E~5oCFFp<sHQ)+!Ddw=gvaJ!g&c|^_9KxMhOa+>#~qNE4s#T#9Z&11Exi@ds~>9-q|zm8Wq)K=X#{WX#!F8vSmiI=rOati@}}<a$-o8Cn@M#Eg$T+Q}}wL5CYc(C$d(ojGRhOp~XF7bWlSYA8dSLG0I1_GUVF;yT6MZC`|Y6YR%FgV|b5=w)|Zz#c$$;v+XCCl|#$>T0Kh4d2NNdMb)A+?1d94`WC3?OOR)iMEibM2qn8Np)mfkY!4^uX)M2ACBmuhw>b89e^%L#Dtgw-21HfKJ3@M_PoDv{j9Mjt-?E&Y7Mj$s+x~l9<((})9JJl)n}}G~_W(q^y_xxG1N@ea6R$qH*`lL6+1J*gek@w#ywJl$(W|2nwVwQd+Ss;0x*#d4x;`g>XU@Du1mqlIp1+qOY(I210zT>5u|!8B0`FI!h#h^%coz&-ii_cXnr8r#FerO|>se*nL#+Gz-hp~ObkqH!Mf4`2ip=~6=x;a`o{_21A7F_j0`=kkq)NnJj5q=L0Gg7g+4!;3Hr<-=zo2g@(W-EIE4n_S|G}%f!tlOwl~x?i#ven3$Kr721gZ{hrBV&G1G5+YrdB{q*w<AvTP<KFeeyvJAq861iiz2yM7hNO!Y<GC$qX%#aYH2pVZJu0i2s;G6)5Q51x$hll5Ze1o{AU+s5Y_Ot=)mq7@8S-QveB~y(zLpr`WIol$OqrnUZr3+-JDMnmR({0-uOz1RU4?$Pm=`qW5a75kN)A9YF#jcLbS)$ca`Cv^du#b|2vyzmJEG(j!VFOdv1em)h%@{-vKy-lSjX9}kt`F+A(B75YZ2aZD>}K#>yA8p>OJBZh)Zi8+`l=T}CQ-xv6=X+gDUW>9672dF3=)}tH<XS`5145-&4W^4z)7|G1AKe{j^okoxpot`Tfd99513OA$0_^!Qme6QeJkap728u4lFH{#REk#^utJP#a!?nJDC9*ZLxZ`0S9v%>rE68GODPhxcKkPz=qy}RMR_I4F1rvZyZH%1KXMAaF}#UhXjno6}Pt>d?d=K$fxpc^3S0bZ!A!nAF~Bi^FzRUd<2(5W6fe~Xv|wFM(R;w|V+_W}Hl8jrYrV$PsAgicWh#@~G(w``##RczB9G3qzkHA20^H4sRQT3GFl_%w2aP=wKBGl1MhG=T@^K#kyH@G^)aB1t|ZAq5PL8U}>*V5%0(g1jX$iD%ID6oX!-tAN3ucp{<^@WFSA0Y1SrF>+?Sc99fJ6j7JwE}AKa!7g|z@g+bwtZM3?4d&DPp_qYPg~W()fTqqu0cgPP+r{Kgy@bRFVIr;U>F0Mey`XSUsWYe;#nSejLf}Bf54x`s@0H5L8wH6}fa2KDV#8WczjS#(O^1AwD|kjN>iRI7qn;*{aYOZf%^61WI8otg3~wqMlIldes&f*8o}wTr5mgE!WE4V2%{GDt*|sD(HZ5^k!cVcgrWbvoM}~96N3MmyN<hR$iR8mikpRp+W4%yv6)fVKf?UyC&gbOt6HX-WS*+|O-b)<fq(6&z#uMXJBUIqR7}y0#lPmRBXYh&jEJnDD@mq_jmI-H33>KrDe6NCNtW%PlBi6E_N>F+zh7dyYfWH_qyl87}D;yhnc!W<QM~JtgR+L^To*}~^5jo=`UINhwM9qt;>8pvJ+I%C<8aWz_e!iEU#2dpT_GAchCy7A3F$d+e$<XELQiM3t-4u-I?Tg+k-_d9lA$NqCM50DF;x)sLPkwU5Cz@;iHC%fm?%C3eRIP-IyTVR13v@;-0;&<fgMnPC;uBR}CV+;3H$gzC{8E1Kx9HO<@(d$A;w>75$i9i+q6PvGT8qg8@Qc1fkCRZ*RSppHMqf_(yW>&yjdd<YlOxus7*YI@qkXHPP8QB&-BDqiDy&7y6IVTMm&2T$!>zuo*o}yK3i20c27{j9w-{*$a;i=c@6}uFVN{xSrE6O_^Ut6E0da?0h5",
 "2|西": "c-nPXYjPc}4&2b>EA#-wT2k5nHg2mW#wU*N57&Vn5J+l0@bBNhe~tgf+{64C|A|DX{CNsI!v)|7AKMySI&~#Db?l36KMARZcw^g#ohL`bRcE82x;Ifh^Obp2$0RyUO$(J_dkfJ$r$nQ&juJdLwJ#thYx;9PH|YCpE)`pAw^CRbyOz$itZyJOZSgGGE5>RR_kyn66*l`Y9pW-e!trR$RP<;RI^;B{(@u$Xac$G6ZMQ<rakoYt)~3Nk!}K1eM_MtBc?Do%(MG_{?`@}fnI;Czcs0Yt%C^hKl>mK?l^@)pTB9?xoderk(2sigaavr1yX<4>a#?b%W%HOOW^t}-(=&q{TIT!i)@Z_<G0t77+xGfKL7g$@{28Rp%sh|JVT^Nr20ymvF#Yo*M$PwJ`-0QU92RQc;Fj{;@a;5mf@c@g28e16!p&x7_%v68M|XJ+<kM52EyP!WC+_J!b=Q@)4#os2i?C}jw6C;c7fS&``2yk8)nK}~%rQn-`Eu=f+D4i|*92M7E8#V-l^X%S8`Ldz&xj@7VCqbU4y^5SjupE=)OBWqxvBW=F6XWktym&^8pNG;2kw+s{kU{|8LSkor9)_e+xnWa;mi&%T)sWL=CH<gZ=QbqVsX9Z2*dLov^ipb2Nmp?-$7Yx{3CP3IseEUx|V(ekskMK5ce$$!&eq{5R$<zbBwv>>})aAOY`w6G$8U~Q<^eIW}AJuy_A7a`vm`vwKpma(GZ>1WJib<h)njCsZN1@=1polCMZKtRwo}rRvaZ$kGD)v584xiM!ns~3eU1+FyYNoU*N&%ol-28%>ofkdSxQ+3IxgTO4OxMU<ztb+?1!sxkUx}HpV0tC=NIG!0FU7_E$v!jc2V~ezReK<A)dm@fI&fDAF9^C$5RX)+mwgH<=?QSLqX9C1M~+F_{7!?KF60YeR9Vl_VmheiH|DZfuU#5oO>@Uq(Cb^;8bWt>@}+TnbHFyV0otRjD=JzUo**NhnqXY*S%}`nIiX4I34-?5x6Iqq<7jsJvG!`^n8e@quEb$TXypjodk#O0!R$>)0vIX)9(1%GFkE-dBm`wGLvWm4zw(B5@L1c9BEg><Wu4F9@ASXUDC*Y)WTLiKR{dX>Tr4Da8<Gw*M|vZ|Hp%FW5mkwV9(lHP*i9+(vAv-n?k>+@#qQn23L3uvjN=oF=od>qb;R_?FnRPRIyi6xzbht+yzSR(to{o#G?8P7GP4se<BCbvfe9_J+ivBk_Bh-3E8i8**f<_Aa^@#t`(turLLsi0v+)hGP$r6*}c&Rwqm}b{E^h9v4X~wq48_Q{rE&g=*D^*r+ZjF?5C03_fmN0D~);M91Y1Fl7K$q+e{%D(HP>eqqkm8u?~^LT~E0V7HGEW9WOo!8EVn^0}8m1}HGIxL^CB7(Ty>;&&yoUv+sP(|IlJ*}EmUvu*j-XZ;LHUjBQZ_J7dN{Ea#?*T1OxD!E9-J})Y(9udeTd+M9lcQs6g6!&I(JE4W5!G7gtiefX7-dyXVyIXiXV-QO(ipvw7=S{_i+EU%R+8SfN=%@}Fy^_B-L;74*m*arEFACq*<6>1hFZ8xk*Wq927c;)3vhO<g!C}m<&uvLx4SfE^=Q2TY9JiPE@N=TW=)Bb$eOEF6#vqM}gb|;?T1C_w?5Ivd9E|-l{Aph_$NHHk5=7$l`I%7I%;V{1pP7gC77s)JOi_H6;cXe8x$M_H^fT$v-gvwCXL799;wm+77X9l@@|AAiHtDk?df(4Kf<NtU4B&6HJs>U<L;mU$1H%yfVwOYWf^-P#6?#EFq!0o*OgbT}p(^l=fo>~@L?J>TgBC*1h6Vdha&^?iYL(Cr&=w4!d>oZWP$)t()1UDDC`e|7)C_`&)XXt5{P6~8QR}<$mN<n-&2TOe&aelKhp^9*#nHp}fPmx)^aSFU-3e|4peLyg=7;)?99?Ar@A0K9w31z4^r^39xx}Fs<0ku-`o1_z9LKRlWK&t+GaSOxJM;rg3YXAPSRC*ft$>vf#1pa6dI)J=Lrp6*irb7wlK?0q`5}jZ&clj@bPhaqgmj#7^7Dc8h=+YV0`eITubDSIkU&17HP1Cde;ST}A96Vs8;^jy0q2lg@Ry3Grub4a3XW%|g6IeMv6zO_^*Mb*=$!+5FwPNnJbWsn!~i9EpY`zlibf4+9<?3})1ZhCpgEckHsm)rxdzCt_?)r;Jp3;Sf<Dn4Jun&Xlj_wd@{V?Ogp~nsVxu+7gJ32YlX^iZs7AYHASKPqTj`9`OhXE3K8+GjTSnSg??lK)25^!AMo0xRx>oVxz<tSp9E0uX*Vve%PY2!kj?Z7rIE0bxVLOk01v3uw7qh$}Ui*j#wj8(|W*p+HkB3bWO2UKYOh_&?n}|eK)cl2TqBGG7U1*L5ivJ`)Y$Es>-}#Ff(Zyk2V~z*KkPoLs^<nu%;3F?^K?;sui?32AqqE5mc~3woWVNteLtG&5A#?$9Mc$KI!BmjJgaeKVLV~XW=vFGq)gU*Q@{yy`=VY)&jV0*>FOW(cU<+v|h*UH+)wZA94rY)53{w2D9-;i^C=muYH~^pV?VbZX8F~VeQhr%CH{{0jEl;roC@*tG20qUkiR17=83P8v+d<fH0PAo2{Wjl~iQ6kBk2{Hw%aHDwhbs?hjuPROfqQ0b>XswlJ+n;fsS%G$7!KrrF7Oz9@++N|N_xtpHejFN;Z-KUK+rMw1hQ>k;{=Vv1}#xETGv!LqEk7`yrsF57D${%<=rX4-r0D#x^9?w7MMx|9Lb&0m-)vTZU5!ZOw(R!CM`kpXxicMzI>i}eXe;Os|l}`SLc`HPc)gyY{Wlf|2#-3I}gV%g13e{BbP&zDAX_76A+BZ>V@Kj50<*7fgyoTf+2SgVcb<ilmaYg^9l$TuR4}#&nk4%l9}%+@x`vvQ3)?`xwV6l<2_+jK~#B{W0r89qE(H#1F8V6I-M)B)>~7Lq$&<2Z@vsiKKY+NfBpx8%19O"
}
FNT={}
def cast_text(message,face=0):
    key=str(face)+'|'+message
    if key in DGLYPH:return DGLYPH[key]
    if key in TYPESET:
        vv,ff=json.loads(zlib.decompress(base64.b85decode(TYPESET[key])).decode('utf8'))
    else:
        if face not in FNT:
            choices=([('/System/Library/Fonts/Hiragino Sans GB.ttc','C:/Windows/Fonts/msyh.ttc'),
                      ('/System/Library/Fonts/Supplemental/Songti.ttc','C:/Windows/Fonts/simsun.ttc'),
                      ('/System/Library/Fonts/STHeiti Medium.ttc','C:/Windows/Fonts/simhei.ttf')][face]
                     +('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',))
            f=next((t for t in choices if Path(t).exists()),None)
            if not f:raise RuntimeError('新字样需要本机中文字体。')
            FNT[face]=bpy.data.fonts.load(f)
        cu=bpy.data.curves.new('字形生成','FONT');cu.font=FNT[face]
        cu.body=message;cu.resolution_u=4 if face==1 else 3
        cu.align_x='CENTER'
        ob=bpy.data.objects.new('生成文字',cu)
        me=bpy.data.meshes.new_from_object(ob)
        assert me and len(me.vertices)>0,message
        vv=[(v.co.x,v.co.y) for v in me.vertices]
        x0=min(v[0] for v in vv);x1=max(v[0] for v in vv)
        y0=min(v[1] for v in vv);y1=max(v[1] for v in vv)
        vv=[(round(x-(x0+x1)/2,6),round(z-(y0+y1)/2,6)) for x,z in vv]
        ff=[list(p.vertices) for p in me.polygons if p.area>1e-8]
        bpy.data.meshes.remove(me);bpy.data.objects.remove(ob);bpy.data.curves.remove(cu)
        buf=json.dumps((vv,ff),ensure_ascii=False,separators=(',',':')).encode('utf-8')
        TYPESET[key]=base64.b85encode(zlib.compress(buf,9)).decode('ascii')
    DGLYPH[key]=vv,ff
    return vv,ff

def typeset(message,x,y,z,w,mat='胭脂',face=0,max_h=0,slant=0):
    vs,fs=cast_text(message,face)
    f=w/(max(i[0] for i in vs)-min(i[0] for i in vs))
    d=min(f,max_h/max(.0001,2*max(i[1] for i in vs))) if max_h else f
    B.put([(x+f*xx+slant*zz*d,y,z+d*zz) for xx,zz in vs],fs,mat)
def onpaper(message,x,y,z,w,mat='墨蓝',face=0):
    vs,fs=cast_text(message,face);scale=w/(max(i[0] for i in vs)-min(i[0] for i in vs))
    B.put([(x+xx*scale,y+zz*scale,z) for xx,zz in vs],fs,mat)
def freetype():
    for f in FNT.values():
        if not f.users:bpy.data.fonts.remove(f)
    FNT.clear()

def inscribe(text,x,y,z,size,delta=0.,mat='胭脂',face=0,vertical=False):
    for j,c in enumerate(text):
        if c==' ':continue
        d=(j-(len(text)-1)/2)*(size+delta)
        typeset(c,x if vertical else x+d,y,z-d if vertical else z,size,mat,face,size)
def rimlight(x,y,z,sz=.076,mat='白灯'):
    post(x,y,z-.019,sz,.025,'哑银',20)
    post(x,y,z-.025,sz*.8,.01,mat,20)
def shutter(x,y,z,w,h,mat='哑银',n=11):
    box(x,y,z,w,.044,h,'石墨')
    channel(x,y-.021,w,z,h,.06,mat,.027)
    for i in range(n):
        box(x,y-.042,z+.036+(i+.5)*(h-.072)/n,w-.055,.036,min(.013,(h-.08)*.5/n),mat)
def swplate(x,y,z,n=2,mat='教室白',socket=False):
    box(x,y,z,.086*n,.019,.086,mat)
    for i in range(n):
        X=x+.086*(i-(n-1)/2)
        if socket:
            for t in [-1,1]:
                box(X+.011*t,y-.010,z+.058,.003,.003,.012,'石墨')
                beam((X+t*.009,y-.011,z+.029),(X+t*.016,y-.011,z+.018),.002,.003,'石墨')
            box(X,y-.010,z+.028,.003,.003,.011,'石墨')
        else:
            box(X,y-.012,z+.011,.064,.006,.065,'鹅绒灰')
            box(X,y-.017,z+.013,.062,.006,.061,'象牙瓷')
            box(X,y-.0205,z+.022,.018,.002,.003,'铝青')
def drawgrid(x,y,z,w,h,n,m,t=.004,mat='墨水'):
    for j in range(n+1):box(x+w*(j/n-.5),y,z,t,.001,h,mat)
    for j in range(m+1):box(x,y,z+j/m*h,w,.001,t,mat)
def fakeprint(x,y,z,w,h,n,mat='石墨',cols=1):
    for j in range(n):
        for k in range(cols):
            length=w/cols*RN.uniform(.65,.91)
            box(x-w*.5+(k+.03)*w/cols+length/2,y,z+(j+.23)*h/n,length,.0015,.22*h/n,mat)
def linked_foliage(x,y,z,size=1,kind=0):
    with at(x,y,0,z):
        s=size
        spin(0,0,0,[(s*r,s*h) for r,h in [(.13,0),(.14,.03),(.161,.23),(.169,.26),(.17,.302),(.143,.308),(.139,.29)]],
             ('象牙瓷','陶红','花灰砖')[kind%3],22)
        post(0,0,.283*s,.143*s,.008*s,'soil',23)
        for j in range(16):
            a=137.5*j
            with at(0,0,a):
                height=s*RN.uniform(.385,.65)*(1-j/36)
                span=s*(.077+.26*j/16)
                wid=s*RN.uniform(.027,.058)
                root=RN.uniform(.011,.055)*s
                def path(t):return (root+span*(t**1.71),.29*s+height*(t+(.16+j*.018)*sin(t*pi)))
                pts=[path(i/8.) for i in range(9)]
                rows=[]
                for k,(u,v) in enumerate(pts):
                    w=wid*(.065+sin(k*pi/8.)**.82)
                    rows.append([(u,-w,v),(u,0,v+w*.23),(u,w,v)])
                strip_mesh(rows,('leaf03','leaf02','leaf04','leaf07','leaf01')[j%5],True,False,True)
                rod([(u,0,v+.006*s) for u,v in pts[:6]],.0018*s,'vine',5)
def flowerpot(x,y,z,size=1,kind=0):
    return stamp('pot'+str(kind),lambda:linked_foliage(0,0,0,1,kind),'盆栽 · 阔叶',x,y,z,RN.random()*360,scale=(size,size,size))

# Matter common to conference rooms and laboratories.
def blind(x,y,z,w,h,mat='布帘',cycles=16,depth=.048,wave=.008):
    n=cycles*8
    rows=[]
    for k in range(10):
        v=k/9;row=[]
        for i in range(n+1):
            u=i/n;t=tau*cycles*u+.21*sin(3.8*u*pi+v*1.6)
            row.append((x+(u-.5)*w*(1+.026*v), y+depth*(sin(t)+.26*cos(2*t+.2)+.4*cos(4*pi*u)),z+h*(1-v)+v*wave*sin(t+.9)))
        rows.append(row)
    strip_mesh(rows,mat,True,False,True)
    for idx in [0,-1]:rod([row[idx] for row in rows],.004,mat,5)
    rod(rows[-1],.004,mat,5)

def wall_door(x,y,z,w=1.16,h=2.47,op=0,mat='墨绿',jamb='铝青',glass_h=.69,glazed=True,side=-1):
    """Door leaves open about the jamb, viewing from -Y. No static leaf across the opening."""
    t=.067
    for sg in [-1,1]:
        box(x+sg*(w-t)/2,y,z,t,.228,h,jamb)
        box(x+sg*(w-t)/2,y-.115,z,.088,.016,h+.015,jamb)
        box(x+sg*(w-t)/2,y+.115,z,.088,.016,h+.015,jamb)
    box(x,y,z+h-.064,w-.125,.227,.064,jamb)
    if h>2.4:
        window(x,y,z+2.255,w-2*t,h-2.319,2,jamb,0,False,.041,.085)
        box(x,y,z+2.191,w-2*t,.183,.064,jamb)
    if op is None:return
    H=min(h-.076,2.184)
    d=w-2*t-.008
    with at(x+side*d/2,y,-side*op):
        with at(-side*d/2,0):
            if glazed:
                box(0,0,z+.013,d,.052,1.054,mat)
                box(0,0,z+1.067+glass_h,d,.052,H-1.067-glass_h,mat)
                for s in [-1,1]:
                    box(s*(d/2-.069),0,z+1.067,.138,.052,glass_h,mat)
                    channel(0,s*.024,d-.241,z+1.048,glass_h+.037,.019,jamb,.035)
                glaze(0,0,z+1.068,d-.276,glass_h-.002)
            else:box(0,0,z+.013,d,.052,H-.013,mat)
            for s in [-1,1]:
                xh=-side*(d/2-.081)
                box(xh,s*.033,z+.821,.047,.016,.192,'哑银')
                stick((xh,s*.036,z+.968),(xh,s*.095,z+.968),.016,'亮钢',12)
                stick((xh,s*.09,z+.968),(xh+side*.117,s*.09,z+.968),.012,'亮钢',12)
                box(xh,s*.043,z+.88,.009,.007,.024,'黑檀')
                channel(0,s*.026,d-.18,z+.118,.816,.014,jamb,.022)
            for k in [.23,1.075,1.87]:
                post(side*(d/2+.002),.024,z+k,.013,.083,'哑银',10)



# ── 广茂路一侧。临街山花与校内平顶柱廊分处两面，球面落在同一楼的偏东侧。
def acanthus(x,y,z,k=1.,simple=False):
    kx=min(1.06,k)
    with at(x,y,0,z):
        def turned(pr):spin(0,0,0,[(r*kx,h*k) for r,h in pr],'柱头',24)
        turned([(.338,.0),(.338,.085),(.284,.099),(.302,.139),(.291,.19),(.25,.234)])
        turned([(.247,.215),(.252,.28),(.235,2.3),(.209,5.74),(.209,6.12),(.245,6.15),
                (.245,6.214),(.217,6.26),(.31,6.54),(.349,6.56),(.348,6.625)])
        if not simple:
            for j in range(14):
                a=tau*j/14
                stick((.245*kx*cos(a),.245*kx*sin(a),.295*k),(.206*kx*cos(a),.206*kx*sin(a),6.099*k),.016*k,'柱头',6)
            for j in range(8):
                with at(0,0,45*j):
                    beam((0,-.213*kx,6.22*k),(0,-.312*kx,6.452*k),.078*k,.055*k,'深线脚')
                    ball(0,-.322*kx,6.49*k,.066*k,.058*k,.074*k,'柱头',7,4)
        box(0,0,6.61*k,.732*kx,.732*kx,.083*k,'柱头')
        box(0,0,-.10*k,.71*kx,.71*kx,.113*k,'细砂岩')

def medallion():
    for w,d,h,mat in [(2.9,.064,.841,'细砂岩'),(2.69,.092,.7,'柱头'),(2.541,.101,.567,'深线脚'),
                      (2.485,.115,.506,'柱头')]:
        box(0,-d/2,-h/2,w,d,h,mat)
    for i in [-1,1]:
        box(0,-.096,i*.43-.047,3.212,.226,.094,'深线脚')
        for j in [-1,1]:
            pts=[(.22*i,-.127,.063*j),(.473*i,-.13,.174*j),(.84*i,-.132,.089*j),(1.04*i,-.135,.132*j)]
            rod(pts,.019,'细砂岩',6)
    for r,c in [(.27,'深线脚'),(.237,'柱头'),(.189,'细砂岩')]:
        rod([(.48*cos(i*tau/28)*r/.27,-.132-.018*(.27-r)/.08,r*sin(i*tau/28)) for i in range(28)],.025,c,6,True)
    ball(0,-.175,0,.092,.043,.069,'深线脚')
    for j in range(8):
        a=tau*j/8
        stick((0,-.182,0),(.162*cos(a),-.185,.125*sin(a)),.029,'柱头',6,.012)

def cornice_line(W,D,top,full=True):
    for offset,z,t,c in [(.146,-.793,.13,'深线脚'),(.25,-.671,.174,'细砂岩'),(.353,-.504,.078,'柱头'),
                           (.514,-.332,.078,'深线脚'),(.637,-.254,.186,'柱头'),(.74,-.068,.081,'深线脚')]:
        cove(0,0,top+z,W+offset*2,D+offset*2,t,.79,c)
    if full:
        for a in (0,90,180,270):
            with at(0,0,a):
                w,d=(D,W) if a%180 else (W,D)
                n=round((w+.68)/.321)
                for i in range(n):box((i-(n-1)/2)*(w+.68)/n,-d/2-.216,top-.428,.177,.439,.102,'柱头')
def bottle_row(x,y,z,w,h=.808,n=0):
    n=n or max(5,round(w/.254))
    box(x,y,z,w,.296,.114,'细砂岩')
    box(x,y,z+h-.128,w+.075,.294,.133,'柱头')
    box(x,y,z+h+.003,w+.132,.32,.041,'深线脚')
    for i in range(n+1):
        xx=x+(i/n-.5)*w
        if i==0 or i==n or i%17==0:
            box(xx,y,z,.236,.284,h+.075,'柱头')
            box(xx,y,z+h+.046,.313,.33,.096,'深线脚')
            ball(xx,y,z+h+.199,.12,.12,.124,'柱头',10,5)
        else:
            spin(xx,y,z,[(a,b*h) for a,b in [(.073,.11),(.077,.215),(.048,.269),(.079,.434),(.036,.71),(.067,.804),(.06,.913)]],'柱头',8)

def cupola(z):
    with at(6.2,3.842,0,z):
        with batch('北门球顶 | 鼓座、圆拱窗和金属泛水'):
            post(0,0,-.861,4.03,.866,'柱头',64)
            post(0,0,-.524,4.185,.183,'深线脚',64)
            spin(0,0,0,[(4.03,0),(4.03,.177),(3.64,.24),(3.52,.339),
                         (3.52,1.953),(3.72,1.988),(3.72,2.211),(3.553,2.35)],'细砂岩',72)
            for j in range(16):
                with at(0,0,j*22.5):
                    pts=[(-.492,.32),(.492,.32)]+arc(0,1.065,.492,0,180,14)
                    front(pts,-3.505,.127,'g4')
                    rod([(x,-3.573,u) for x,u in pts],.055,'深线脚',7)
                    box(0,-3.576,.34,.051,.038,1.209,'柱头')
                    box(0,-3.576,1,1.02,.039,.051,'柱头')
                    post(.675,-3.452,.329,.089,1.49,'柱头',10)
                    box(.675,-3.452,1.819,.243,.229,.116,'柱头')
            post(0,0,1.952,3.731,.092,'褐铝',72)
            post(0,0,2.161,3.747,.177,'褐铝',72)
        # Spherical triangles from five trapezoidal sectors and five apex sectors.
        # A half icosahedron clipped precisely at the equator. No central gap or seam.
        with batch('北门球顶 | 三角球壳与斜向网肋'):
            R=3.581;zp=2.34
            p=lambda i,t:(R*sin(t)*cos(2*pi*i/5),R*sin(t)*sin(2*pi*i/5),R*cos(t)+zp)
            a=math.acos(1/math.sqrt(5))
            N=(0.,0.,zp+R);U=[p(i,a) for i in range(5)];L=[p(i+.5,pi-a) for i in range(5)]
            fset=[];edges=set();pts={}
            def keep(q):
                idx=tuple(round(k,5) for k in q);pts[idx]=tuple(q)
                return idx
            def tri(q,v,r):
                poly=[q,v,r];top=[]
                for b,c in zip(poly,poly[1:]+poly[:1]):
                    if b[2]>=zp-1e-6:top.append(b)
                    if (b[2]-zp)*(c[2]-zp)<-1e-11:
                        top.append(lerp(b,c,(zp-b[2])/(c[2]-b[2])))
                ids=list(dict.fromkeys(map(keep,top)))
                if len(ids)<3:return
                fset.append(ids)
                for e,f in zip(ids,ids[1:]+ids[:1]):edges.add(tuple(sorted([e,f])))
            def part(x,y,z,n=6):
                def pt(i,j):
                    a=Vector(tuple(((n-i-j)*k+i*m+j*u)/n for k,m,u in zip(x,y,z)))
                    a.z-=zp;a.normalize();a*=R;a.z+=zp;return tuple(a)
                for i in range(n):
                    for j in range(n-i):
                        tri(pt(i,j),pt(i+1,j),pt(i,j+1))
                        if j<n-i-1:tri(pt(i+1,j),pt(i+1,j+1),pt(i,j+1))
            for i in range(5):
                j=(i+1)%5
                part(N,U[i],U[j]);part(U[j],U[i],L[i]);part(U[j],L[i],L[j])
            for idx,keys in enumerate(fset):
                poly=[pts[k] for k in keys]
                B.put(poly,[tuple(range(len(poly)))],['球面','球面亮','球面','球面暗','球面'][idx%5])
            for i,j in sorted(edges):stick(pts[i],pts[j],.021,'褐铝',7)
            for co in pts.values():
                if co[2]>zp+.002:ball(*co,.032,.032,.032,'柱头',7,4)
            post(0,0,zp-.08,3.639,.168,'褐铝',64)

def gateway(detail):
    # North face in its own coordinates, +x to the observer's right.
    with at(0,0,180):
        x=10.97
        with batch('北门楼 | 三拱门厅与山花卷草'):
            box(x,-10.027,0,9.257,3.604,2.598,'细砂岩')
            box(x,-10.08,2.598,9.478,3.663,.092,'柱头')
            steps(x,-16.376,.022,8.44,4.466,2.665,16,'steps','ledge')
            for j in [-1,1]:
                with at(x+j*4.35,-16.385,90):
                    front([(0,.028),(4.57,.028),(4.57,3.44),(0,.578)],0,.367,'tileGrey')
                    beam((0,0,.58),(4.57,0,3.44),.429,.099,'柱头')
                    for i in range(13):
                        u=(i+.5)*4.5/13
                        ball(u,0,.82+u*.62,.174,.162,.162,'berries',7,4)
                box(x+j*4.409,-10.174,2.685,.331,3.147,.789,'细砂岩')
                box(x+j*4.409,-10.174,3.474,.429,3.315,.094,'柱头')
                acanthus(x+j*3.69,-11.197,2.79,1.032)
            for yy,w,d,z,h,c in [(-10.049,9.34,3.813,9.68,.24,'深线脚'),(-10.058,9.66,4.,9.92,.498,'柱头'),
                  (-10.102,9.945,4.092,10.415,.093,'深线脚'),(-10.157,10.18,4.316,10.508,.173,'柱头')]:
                box(x,yy,z,w,d,h,c)
            for j in range(-14,15):box(x+j*.322,-12.079,9.963,.18,.119,.246,'细砂岩')
            front([(x-5.07,10.677),(x+5.07,10.677),(x,12.988)],-10.092,4.181,'细砂岩')
            front([(x-4.27,10.789),(x+4.27,10.789),(x,12.684)],-12.193,.049,'柱头')
            for j in [-1,1]:
                for d,t,h,c in [(4.46,.238,.05,'深线脚'),(4.644,.117,.236,'柱头')]:
                    beam((x,-10.114,12.99+h),(x+5.25*j,-10.114,10.594+h),d,t,c)
                pts=[(x+u*j,-12.255,h) for u,h in [(.3,10.942),(.806,11.03),(1.03,11.372),(1.474,11.403),(1.85,11.141),(2.583,11.038)]]
                rod(pts,.058,'深线脚',8)
                for u in [1.03,1.513,1.825,2.215]:
                    ball(x+j*u,-12.268,11.096+.1*sin(u*2.),.185,.067,.075,'细砂岩',9,5)
                stick((x+.418*j,-12.291,11.318),(x+.821*j,-12.264,11.905),.043,'深线脚',8)
            for i in range(2):
                rod([(x+(.48+i*.114)*cos(j*tau/28),-12.265,11.525+(.49+i*.093)*sin(j*tau/28)) for j in range(28)],.052,'深线脚',9,True)
            ball(x,-12.29,11.51,.278,.085,.394,'细砂岩',16,9)
            for i in [-1,0,1]:
                u=x+2.065*i
                box(u,-8.573,2.672,1.986,.293,5.582,'木窗棕')
                shape=[(u-.922,2.73),(u+.922,2.73)]+arc(u,7.15,.922,0,180,22)
                front(shape,-8.775,.169,'g4')
                rod([(xx,-8.911,zz) for xx,zz in shape],.108,'深线脚',9)
                window(u,-8.928,2.716,1.833,4.413,2,'ivory',.975,False,.068,.104,1.078,None)
                for zz in [4.925,5.69]:box(u,-8.938,zz,1.754,.106,.056,'ivory')
                if not i:
                    for side in [-1,1]:post(u+.124*side,-9.054,3.688,.024,.571,'黄铜')
            for i in range(4):rimlight(x+(i-1.5)*1.613,-10.535,9.672,.095)

def northhouse():
    root=find('北楼 | 主楼')
    for ob in list(root.children):discard(ob)
    discard('北楼 | 玻璃门厅、金属挑檐与北门步道')
    root['球顶位置']='对照广茂路门前照片、校内立面和屋顶影像，位于北门内西式柱廊楼。'
    root['立面']='校内平檐柱廊，临街偏西三角山花与三联拱门。'
    section('08a  北门柱廊楼','08  北侧楼群','03')
    with using(root):
        W,D,F=44.34,16.98,3.92
        with batch('北门楼 | 半地下层、分层腰线与退台',.018):
            box(0,0,-.13,W+.58,D+.58,.51,'stone')
            box(0,0,.38,W,D,2.164,'tileGrey')
            box(0,0,2.544,W-1.43,D,15.958,'墙砖粉')
            for s in [-1,1]:
                box(s*(W/2-.366),5.175,2.544,.72,6.63,15.958,'墙砖粉')
                box(s*(W/2-.366),-6.925,2.544,.72,3.13,15.958,'墙砖粉')
            cove(0,0,2.23,W+.35,D+.35,.24,.46,'深线脚')
            cove(0,0,2.479,W+.65,D+.65,.215,.62,'柱头')
            for j in range(4):
                z=2.69+F*j
                for k in (-1,1):
                    box(0,k*(D/2-.033),z+3.297,W+.078,.151,.208,'clay')
                    # Return each course onto the set-back face rather than bridging open air.
                    for x0,y0,y1 in [(22.126,-8.473,-5.358),(21.744,-5.358,-3.907),
                                      (21.412,-3.907,1.858),(22.126,1.858,8.473)]:
                        box(k*x0,(y0+y1)/2,z+3.297,.159,y1-y0,.208,'clay')
                    for y0,a,b in [(-5.358,21.746,22.206),(-3.907,21.419,21.822),(1.858,21.409,22.206)]:
                        box((a+b)*k/2,y0,z+3.297,b-a,.123,.208,'clay')
            box(0,2.421,18.465,W-2.245,D-5.047,2.933,'墙砖粉')
            cove(0,2.421,19.383,W-2.163,D-4.965,.185,.146,'clay')
            box(0,0,18.472,W+.39,D+.39,.081,'roof')
            box(0,2.421,21.347,W-2.14,D-4.94,.228,'roof')
            for k in [-1,1]:
                for q in [-1,1]:
                    box(k*(W/2-.351),q*(D/2-.35),2.583,1.027,1.027,15.45,'墙砖粉')
                for q in [-1,1]:
                    xx=(W/2-1.468)*k
                    box(xx,q*6.243,2.624,2.161,4.671,15.123,'墙砖粉')
        with batch('北门楼 | 连续檐口、方齿与瓶形栏杆'):
            cornice_line(W,D,18.55)
            with at(0,2.421):
                cornice_line(W-2.24,D-5.047,21.57,False)
                for j in [-1,1]:
                    bottle_row(0,j*5.934,21.578,W-2.3,.889)
                    with at(j*(W/2-1.191),0,90):bottle_row(0,0,21.578,11.583,.889)
        for k in range(2):
            with at(0,0,180*k):
                with batch('北门楼 | '+('广茂路' if k else '校园')+'侧窗套与双柱'):
                    for j in range(8):
                        x=(j-3.5)*5.539
                        for a in [-1,1]:acanthus(x+a*.41,-8.616,2.953,2.152)
                        box(x,-8.63,2.618,1.949,.825,.323,'细砂岩')
                        box(x,-8.67,17.281,1.989,.874,.472,'柱头')
                    for j in range(-3,4):
                        x=j*5.539
                        for a in [-1,1]:
                            fen(x+a*.751,-8.518,.749,1.202,1.12,2,'柱头','g1',0,False,.09)
                        if not k and j==0:continue
                        for i in range(4):
                            z=2.69+F*i
                            if k and j==2 and i<2:continue
                            for a in [-1,1]:
                                X=x+a*.907
                                fen(X,-8.539,z+.7,1.608,2.131,2,'ivory','g4' if (j+i)%3 else 'g1',.287,False,.125,.064)
                                if (j*7+i*3+a)%5==0:
                                    box(X-.372,-8.651,z+.764,.697,.045,1.336,'night')
                            box(x,-8.693,z+.541,3.933,.377,.143,'深线脚')
                            box(x,-8.64,z+2.839,3.972,.381,.155,'柱头')
                            if i<3:stamp('nc-relief',medallion,'北门楼 | 窗下浮雕',x,-8.546,z+3.703)
                        for a in [-1,1]:
                            fen(x*.953+a*.826,-8.442 if k else -3.57,18.822,1.31,1.738,2,'ivory','g4',.23,False,.122,.058)
                    with at(W/2,0,90):
                        for j in range(4):
                            z=2.69+F*j
                            for side in (-1,1):
                                fen((5.77 if (side==1)==(k==0) else 5.98)*side,-.054,z+.695,1.748,2.134,2,'ivory','g1',.26,True,.108,.065)
                if k==0:
                    with batch('北门楼 | 校内主阶、窗墙与平檐门廊'):
                        box(0,-9.981,-.046,9.855,3.726,2.735,'细砂岩')
                        steps(0,-16.75,.032,8.744,4.948,2.659,16,'steps','ledge')
                        fen(0,-8.539,2.699,4.942,6.73,6,'ivory','g1',.34,False,.136,.087)
                        for a in [-1,1]:
                            acanthus(3.916*a,-11.148,2.813,.97)
                            with at(a*4.5,-16.761,90):
                                front([(0,.02),(5.054,.02),(5.054,2.697),(0,.232)],0,.448,'tileGrey')
                            for i in range(19):
                                xx=-16.626+.258*i
                                zz=.22+i*.137
                                spin(4.5*a,xx,zz,[(.092,0),(.072,.17),(.095,.283),(.048,.615),(.071,.693)],'柱头',10)
                            beam((4.5*a,-16.751,.925),(4.5*a,-11.768,3.584),.371,.19,'深线脚')
                            with at(4.498*a,-10.08,90):bottle_row(0,0,2.689,3.387)
                        for s in [-1,1]:
                            fen(1.209*s,-8.541,10.817,2.421,6.488,3,'ivory','g2',.196,False,.156,.076)
                        for h in [12.31,13.872,15.316]:box(0,-8.72,h,4.94,.122,.086,'ivory')
                        for z,w,d,h,c in [(9.305,9.536,3.62,.171,'细砂岩'),(9.475,9.752,3.93,.682,'柱头'),
                            (10.153,9.96,4.115,.141,'深线脚'),(10.294,10.254,4.253,.147,'柱头')]:
                            box(0,-10.168,z,w,d,h,c)
                        for i in range(11):
                            X=(i-5)*.842
                            box(X,-12.164,9.622,.388,.175,.362,'细砂岩')
                            box(X,-12.26,9.683,.259,.047,.242,'柱头')
                        bottle_row(0,-12.024,10.436,9.849,.857)
                        for j in [-1,1]:
                            with at(4.826*j,-10.226,90):bottle_row(0,0,10.436,3.568,.857)
        gateway(True)
        cupola(22.434)


def northgate():
    section('08b  广茂路北门','08  北侧楼群','03')
    with using(None):
        # Close the old false gap at the eastern service path. Preserve all of the eastern wall.
        n=prune('东北侧 | 沿街围墙',lambda p,d,l,h,m: p[1]>161.4 and p[0]<38.9)
        assert n>1
        with batch('广茂路 | 入口两侧围合'):
            boundary(SIDE[2],(22.111,162.638),solid=True)
            boundary((-21.818,163.55),SIDE[3],solid=True)
            for a,b in [((22.111,162.638),(9.32,162.943)),((9.32,162.943),(7.973,162.966)),
                       ((-16.221,163.429),(-21.818,163.55))]:
                boundary(a,b,frontage=True)
        # Wall and gate coordinates relative to the viewer looking in from Guangmao road.
        with assembly('广茂路 · 北门',0,163.133,178.79,.0) as g:
            g['对应']='北门校名墙在铁闸左侧，门卫小屋位于右侧。'
            with batch('北门 | 灰面铺地、路缘和金属导轨'):
                box(.91,5.416,.013,45.11,13.611,.103,'防滑地砖')
                box(7.642,3.58,.104,11.621,9.12,.025,'steps')
                for j in [0.,.411]:box(7.613,j,.127,11.9,.06,.017,'亮钢')
                for j in range(8):box(7.614,-.827+j*.11,.13,11.52,.045,.004,'灰钢管')
                for x in [12.74,17.87]:
                    box(x,.478,.116,.559,.568,2.437,'米色条砖')
                    box(x,.476,2.55,.653,.63,.141,'细砂岩')
            with batch('北门 | 红花岗石与七字校名',.012):
                box(-2.607,.216,.117,10.223,1.11,.395,'tileGrey')
                box(-2.607,.339,.512,9.803,.828,2.519,'赤花岗石')
                box(-2.607,.303,3.031,9.839,.922,.083,'赤花岗石')
                for j in range(8):box(-7.495+j*1.395,-.077,.533,.009,.006,2.487,'深橡')
                box(-2.607,-.384,.125,10.35,1.014,.284,'细砂岩')
                box(-2.607,-.393,.41,10.15,.848,.081,'soil')
                for j in range(39):
                    X=(j-19)*.253-2.607
                    ball(X,-.449,.564,.226,.34,.187,'leaf03' if j%3 else 'leaf02',8,4)
                    for s in [-1,1]:
                        ball(X+RN.uniform(-.105,.105),-.39+s*.159,.729+RN.random()*.057,.06,.052,.042,
                             'petal' if j%5 else 'blossom',7,4)
            with batch('北门 | 金字与铭牌'):
                letters('江苏省姜堰中学',-2.66,-.087,1.926,.843,1.28,False,.074,'gold',1.05)
                box(1.405,-.125,1.063,.181,.047,.38,'bronzeGold')
            with batch('北门 | 平檐值班室'):
                box(15.172,2.411,.103,5.388,5.095,.221,'tileGrey')
                box(15.343,2.457,.323,5.04,4.66,.865,'面砖粉')
                box(15.343,4.68,1.187,5.04,.213,1.961,'面砖粉')
                box(17.76,2.457,1.187,.205,4.658,1.961,'面砖粉')
                for x in [12.947,17.731]:box(x,.262,1.186,.239,.259,1.962,'柱头')
                box(12.967,4.369,1.187,.245,.418,1.96,'面砖粉')
                window(15.337,.259,1.193,4.517,1.941,4,'ivory',.379,False,.058,.1)
                with at(12.95,2.284,-90):
                    window(0,0,1.19,3.739,1.942,3,'ivory',.365,False,.056,.087)
                box(15.3,2.417,3.129,5.526,5.183,.202,'面砖粉')
                box(14.82,2.17,3.326,7.649,6.02,.399,'ivory')
                box(14.82,2.17,3.724,7.718,6.099,.085,'ledge')
                for x in [11.432,18.11]:box(x,-.371,.117,.204,.209,3.213,'象牙瓷')
                box(14.906,-.031,2.748,3.346,.079,.426,'墨蓝')
                typeset('校  园  值  班  室',14.906,-.078,2.968,2.579,'ivory',0,.279)
                box(15.327,1.54,1.176,4.611,.662,.072,'榉木')
                box(14.951,1.643,1.246,.226,.257,.395,'石墨')
                box(14.951,1.569,1.47,.595,.049,.374,'黑檀')
                box(14.951,1.532,1.501,.554,.011,.328,'暗屏')
                rimlight(14.499,.884,3.107,.134)
            with batch('北门 | 电动伸缩闸、铁栅与门禁柱'):
                retract(8.39,11.921,.201,.131,12)
                for x in [2.613,11.77]:
                    box(x,.008,.132,.266,.262,1.353,'青铜')
                    box(x,-.126,1.119,.203,.027,.213,'黑檀')
                    box(x,-.146,1.297,.082,.02,.013,'出口')
                    box(x,.008,1.481,.274,.27,.103,'哑银')
                for j in range(17):
                    x=-8.072-j*.205
                    post(x,.247,.114,.023,2.148,'黑檀',8)
                    post(x,.247,2.261,.053,.168,'黑檀',6,.008)
                for z in [.459,1.816,2.102]:box(-9.698,.247,z,3.624,.071,.064,'黑檀')
            portal('广茂路北门',(2.3,-23.42,2.512),(.268,7.39,9.476),24.35,.098)
            portal('球顶与三角山花',(-16.186,-17.58,16.298),(.5,13.802,14.161),29.6,.06)
    # The old row of trees ran through the newly positioned stairs and guard kiosk.
    trees=sorted((ob for ob in S.objects if ob.name.startswith('香樟') and 155<ob.location.y<159 and -20<ob.location.x<21),key=lambda ob:ob.location.x)
    for ob,(x,y,k) in zip(trees,[(-24.86,157.14,.929),(-19.05,154.42,.72),(.578,155.268,1.07),
                    (6.418,155.682,1.15),(12.371,157.26,.943),(19.281,155.553,.907),(25.843,157.116,.841)]):
        ob.location=(x,y,.118);ob.scale*=k
    for ob in S.objects:
        if ob.name.startswith(('香樟','银杏','榉树','雪松')) and not ob.parent and abs(ob.location.x-4.26)<5.35 and 124.9<ob.location.y<135:
            ob.location.x-=7.46
    with using('北楼 | 主楼','08a  北门柱廊楼'):
        portal('北门楼校内立面',(17.354,-32.177,6.482),(1.193,-6.091,10.429),17.552,.044)



# ── 普通教室 / 实木桌凳、磨石与随堂物品 ──
def school_materials():
    for name,h,g in [('水磨石','B59494',.39),('台口','775F62',.31),('灰磨石','BEBBB4',.35)]:
        enamel(name,h,.36,0,113,g)
        nt=MATS[name].node_tree
        col=next(n for n in nt.nodes if n.type=='VALTORGB')
        col.color_ramp.elements[0].position=.33;col.color_ramp.elements[1].position=.66
        for t,v in [(.421,h),(.566,h),(.652,'E8DFD9'),(.32,'524D49')]:col.color_ramp.elements.new(t).color=srgb(v)
        next(n for n in nt.nodes if n.type=='BUMP').inputs['Distance'].default_value=.00033
    enamel('板面深','184B40',.72,0,4.45,.22)
    enamel('玻纤','798281',.65,0,46,.18)
    enamel('木封边','825226',.45,0,43,.11)
    enamel('浅粉瓷','E9D6C5',.29,grain=.025,masonry=(.3,.45,.00086,'CDAE98',0))
    enamel('条砖淡','D7AF9D',.52,grain=.05,masonry=(.19,.057,.0021,'BA897E',0))
    enamel('白墙砖','EFE9DA',.48,grain=.031,masonry=(.5,.5,.0027,'BFBCB4',0))
    enamel('深棕地砖','836862',.42,grain=.036,masonry=(.6,.6,.0016,'99857B',0,'floor'))
    enamel('青灰乳胶','E2E6E5',.7)
    enamel('杯蓝','456D86',.24,.51)
    enamel('软包灰','777E87',.74,0,36,.19)
    enamel('书包','303B4A',.79,0,57,.11)
    enamel('朱漆','B52724',.47)
    enamel('黄星','FFDB5D',.56)
def desk_single(mat='课桌',hi=False,shift=.0,skew=0.):
    if hi:
        plate(0,0,.729,.604,.43,.031,.013,mat,3)
        plate(0,0,.722,.592,.421,.008,.012,'木封边',3)
        for side in [-1,1]:
            with at(.268*side,0,90):
                front([(-.181,.006),(.176,.006),(.176,.73),(-.178,.73),(-.178,.538),
                    (-.153,.531),(-.106,.527),(-.075,.508),(-.058,.484),(-.056,.374),(-.13,.054),(-.181,.039)],0,.029,mat)
                for k in [-1,1]:
                    for j in [.267,.635]:
                        u=.106*k if j>.5 else .012+.058*k
                        stick((u,side*.014,j),(u,side*.016,j),.0064,'木封边',7)
                box(.014,0,.002,.31,.031,.01,'木封边')
        box(-.015,-.166,.7602,.151,.048,.001,'纸张')
        for i in range(3):box(-.044+i*.031,-.166,.7613,.018,.004,.0005,'墨蓝')
        for sg in [-1,1]:
            with at(sg*.285,-.057):
                rod([(0,0,.688),(.009*sg,0,.666),(.011*sg,0,.61),(.02*sg,0,.609),(.022*sg,0,.647)],.0049,'亮钢',6)
    else:
        box(0,0,.729,.604,.43,.031,mat)
        for side in [-1,1]:box(.266*side,.052,.003,.032,.264,.728,'直纹')
    box(0,.17,.276,.522,.024,.453,mat)
    box(0,.006,.533,.526,.359,.026,mat)
    box(0,.19,.66,.563,.026,.068,'深榉')
    with at(shift,-.402-abs(shift),skew):
        if hi:plate(0,0,.406,.348,.26,.033,.021,mat,3)
        else:box(0,0,.406,.347,.26,.033,mat)
        for s in [-1,1]:
            for t in [-1,1]:
                beam((.15*s,.104*t,.004),(.132*s,.086*t,.411),.035,.035,mat)
            box(.144*s,0,.124,.028,.197,.029,mat)
        box(0,0,.177,.284,.025,.041,mat)
        if hi:
            for s in [-1,1]:
                for t in [-1,1]:post(s*.132,t*.086,.439,.004,.0011,'木封边',8)
def pencil(x,y,z,t,mat='墨蓝'):
    with at(x,y,t,z):
        stick((-.068,0,0),(.045,0,0),.0045,mat,8)
        stick((-.079,0,0),(-.068,0,0),.0009,'哑银',8,.0045)
        stick((.044,0,0),(.071,0,0),.005,'石墨',8)
        box(.042,.0045,.003,.046,.003,.002,'哑银')
def volume(x,y,z,w,d,h,mat,ang=0,detail=False,label=None):
    with at(x,y,ang,z):
        box(0,0,.001,w-.005,d-.008,h-.002,'纸张')
        box(-w*.5,0,0,.0026,d,h,mat)
        for dh in [.0,h-.001]:box(0,0,dh,w,d,.0012,mat)
        if detail:
            box(-w*.333,0,h+.00025,.004,d,.00047,'纸张')
            box(.008,.204*d,h+.00025,w*.624,.05,.00045,'纸张')
            if label:onpaper(label,.008,.204*d,h+.001,.101,'墨蓝',0)
            else:
                for j in range(3):box(.006,.205*d-.011+.009*j,h+.00096,w*(.2+j*.125),.003,.00052,'石墨')
            box(.01,-.378*d,h+.00029,w*.347,.009,.00036,'纸张')
            for j in range(5):box(.01,-.273*d+.009*j,h+.00045,w*(.47-.062*j),.002,.00035,'板书')
def notebook(x,y,z,angle,reading=False):
    with at(x,y,angle,z):
        box(0,0,.000,.296,.202,.006,'花青')
        box(0,0,.004,.291,.199,.006,'纸张')
        for j in [-1,1]:
            for i in range(14):
                length=(.102*RN.uniform(.49,.99) if reading else .11)
                X=j*.072-(.11-length)/2
                box(X,-.083+.0114*i,.0102,length,.00149 if reading else .00052,.00027,'石墨' if reading else '浅蓝纸')
            box(.072*j,.081,.0104,.068,.005,.00031,'花青')
        box(0,0,.01,.002,.197,.001,'鹅绒灰')
        if RN.random()>.54:pencil(RN.uniform(-.02,.11),-.026,.015,RN.uniform(24,86))
def bottle(x,y,z,t=0):
    c=['杯蓝','豆绿','鹅黄','哑银','石墨','深榉'][t%6]
    spin(x,y,z,[(.031,.0),(.037,.006),(.037,.164),(.035,.175),(.028,.178),(.026,.194)],c,18)
    post(x,y,z+.18,.033,.035,c,18)
    post(x,y,z+.182,.034,.005,'亮钢',18)
    post(x,y,z+.215,.024,.002,'哑银',18)
def stationery(k):
    rng2=random.Random(193900+k)
    covers=['浅桃','花青','豆绿','墨蓝','胭脂','白墙砖','纸张','鹅黄','浅蓝纸','豆绿','深榉']
    if k not in [0,4,14]:
        n=2+k%7;z=.761;side=1 if k%2 else -1
        for j in range(n):
            h=rng2.uniform(.009,.028);w=rng2.uniform(.173,.212);d=rng2.uniform(.235,.272)
            volume(side*.161+rng2.uniform(-.007,.007),.064+rng2.uniform(-.019,.019),z,w,d,h,rng2.choice(covers),
                   rng2.uniform(-4,4)+90,j==n-1,['语 文','数 学','物 理','英 语','生 物','化 学'][k%6])
            z+=h+.00031
        if k%3==0:bottle(-.218*side,.154,.761,k)
        if k%4==0:volume(.0,.018,.561,.181,.25,.032,covers[k%len(covers)],89,False)
        if k%2==0:volume(.05,.015,.561+.032*(k%4==0),.181,.25,.02,'浅蓝纸',84)
    if k in [1,4,7,10,13,17]:volume(-.129 if k%2 else .129,-.029,.761,.185,.265,.021,covers[(k+1)%len(covers)],k%7-4,True,'练 习 册')
    elif k!=0:notebook(-.142 if k%2 else .142,-.066,.761,k%7-3,k%3!=0)
    if k%3==1:pencil(.006,-.174,.772,5,'胭脂')
    if k%5==3:
        plate(.162*(1 if k%2 else -1),-.138,.761,.194,.061,.028,.018,'墨蓝',4)
        box(.162*(1 if k%2 else -1),-.137,.789,.169,.003,.002,'哑银')
    if k%4==2:
        with at(.216,-.531,7,.018):
            softfront(0,0,.21,.188,.147,.42,.06,'书包',4)
            softfront(0,-.074,.132,.167,.075,.19,.041,'软包灰',3)
            for s in [-1,1]:
                rod([(s*.076,.071,.34),(s*.105,.141,.242),(s*.109,.136,.085),(s*.09,.068,.064)],.012,'石墨',6)
            rod([(-.057,0,.406),(-.031,0,.46),(.021,0,.46),(.04,0,.405)],.008,'书包',6)
            box(0,-.111,.18,.136,.005,.008,'哑银')



def double_light(x,y,board=False,detail=True):
    with at(x,y):
        length=1.496 if board else 1.218
        h=2.998 if board else 2.66
        for sg in [-1,1]:
            X=sg*(length/2-.166)
            if detail:
                post(X,0,h+.081,.005,3.46-h-.081,'哑银',7)
                post(X,0,3.439,.032,.024,'铝青',10)
                box(X,0,h+.063,.044,.044,.043,'鹅绒灰')
                box(sg*(length/2-.008),0,h-.016,.026,.172,.083,'教室白')
                if not board:stick((-length/2+.017,sg*.049,h),(length/2-.017,sg*.049,h),.0145,'白灯',10)
            else:
                box(X,0,h+.058,.01,.01,3.46-h-.058,'灰钢管')
                if not board:box(0,sg*.049,h-.011,length-.04,.033,.024,'白灯')
        box(0,0,h+.034,length,.172,.041,'教室白')
        if board:
            box(0,-.054,h-.044,length,.055,.102,'灰钢管')
            box(0,.039,h-.024,length-.032,.115,.061,'白灯')
        else:
            for q in [-1,1]:box(0,.082*q,h+.009,length,.013,.035,'哑银')
def fan():
    nx,ny,nz=.0,.611,.792
    def fanpos(u,v,d):return (u,nz*v+ny*d,-ny*v+nz*d)
    stick(fanpos(0,0,-.068),fanpos(0,0,.175),.069,'灰钢管',14)
    stick(fanpos(0,0,-.081),fanpos(0,0,-.07),.057,'黑檀',14)
    for depth in [-.053,.058]:
        for r in [.075,.183,.246]:
            rod([fanpos(r*cos(tau*j/40),r*sin(tau*j/40),depth*(1.25-.55*r/.246)) for j in range(40)],.0034,'灰钢管',5,True)
    for i in range(36):
        a=tau*i/36
        rod([fanpos(r*cos(a),r*sin(a),d) for r,d in [(.06,-.067),(.218,-.045),(.253,-.028),(.251,.033),(.21,.058),(.069,.068)]],.00155,'石墨',5)
    for i in range(3):
        pts=[(.019,-.021),(.172,-.053),(.217,-.03),(.221,.034),(.159,.062),(.069,.046),(.019,.019)]
        v=[fanpos(*rot(x,y,120*i),y*.53) for x,y in pts]
        B.put(v,[tuple(range(len(pts)))],'鹅绒灰')
    stick(fanpos(0,0,.16),(0,.118,.38),.021,'灰钢管',10)
    post(0,.118,.37,.022,.141,'灰钢管',10)
    post(0,.118,.496,.091,.022,'哑银',16)
def teaching_ceiling(d,detail=False):
    for y in [-d*.298,0,d*.298]:
        for x in [-2.864,0,2.864]:double_light(x,y,False,detail)
    for x in [-1.389,1.389]:double_light(x,d*.5-.796,True,detail)
    for u in [-1,1]:
        box(1.42*u,0,3.338,.237,d,.305,'教室白')
        if detail:box(3.66*u,0,3.404,.046,d,.056,'浅灰浆')
    box(0,0,3.46,9.24,d,.147,'石膏')
def projection_wall(full=False):
    box(0,-.956,.006,6.494,1.885,.198,'台口')
    box(0,-.942,.204,6.522,1.87,.034,'水磨石')
    box(0,-1.882,.211,6.538,.047,.03,'灰磨石')
    box(0,-.076,1.095,5.41,.124,1.506,'铝青')
    box(0,-.16,1.127,5.39,.059,1.492,'板面深')
    box(-.729,-.209,1.183,2.087,.065,1.323,'黑檀')
    box(-.729,-.243,1.253,1.873,.008,1.168,'荧屏' if full else '暗屏')
    channel(0,-.172,5.581,1.06,1.634,.217,'哑银',.054)
    for X,W in [(-2.257,.957),(1.561,2.322)]:
        channel(X,-.249,W,1.114,1.511,.081,'哑银',.032)
        box(X,-.266,1.144,W-.061,.018,1.447,'搪瓷绿板')
        if full:
            for t in [-1,1]:box(X+t*(W*.5-.04),-.293,1.156,.015,.045,1.42,'灰钢管')
    box(0,-.192,1.041,5.633,.316,.042,'哑银')
    box(0,-.347,1.071,5.613,.016,.037,'灰钢管')
    # Workbench with writing surface, monitor, chalk box and document camera.
    w=1.838
    box(-.157,-1.394,.243,w-.083,.551,.884,'课桌')
    box(-.157,-1.394,1.124,w,.633,.045,'蜂蜜')
    box(-.157,-1.392,.24,w-.06,.568,.073,'木封边')
    box(-.157,-1.678,.432,w-.171,.018,.534,'深榉')
    box(-.157,-1.69,.447,w-.207,.019,.504,'课桌')
    if not full:return
    for j in range(14):
        y=-.322+RN.uniform(.0,.036);x=RN.uniform(-2.2,1.62)
        stick((x,y,1.094),(x+.076,y+.015,1.094),.007,['纸张','鹅黄','浅桃'][j%3],7)
    box(2.179,-.287,1.084,.158,.071,.033,'墨蓝')
    box(2.179,-.288,1.117,.154,.065,.021,'课桌')
    box(-.647,-1.328,1.17,.383,.282,.044,'灰钢管')
    box(-.647,-1.328,1.216,.32,.196,.005,'教室白')
    rod([(-.813,-1.302,1.193),(-.834,-1.252,1.465),(-.809,-1.297,1.597),(-.714,-1.35,1.57)],.017,'哑银',10)
    box(-.708,-1.351,1.546,.058,.112,.048,'石墨')
    notebook(.038,-1.403,1.17,178,True)
    volume(.426,-1.39,1.17,.18,.251,.036,'胭脂',2,True,'语 文')
    for i in range(3):pencil(.246,-1.391+i*.046,1.178,83)
    typeset('不以规矩',1.54,-.277,2.134,1.405,'板书',1,.26,.062)
    typeset('不成方圆',1.64,-.277,1.712,1.457,'板书',1,.26,.062)
    for s in [-1,1]:
        pts=[(1.56+s*.88,-.278,1.89+s*.19),(1.56+s*.92,-.278,1.89+s*.374),(1.56+s*.831,-.278,1.89+s*.483),
             (1.56+s*.683,-.278,1.89+s*.499),(1.56+s*.588,-.278,1.89+s*.459),(1.56+s*.534,-.278,1.89+s*.484)]
        rod(pts,.005,'板书',5)
    typeset('方   与   圆',-.729,-.25,2.159,.658,'铝青',1,.128)
    for xx in [-1.039,-.419]:
        circ=xx>-.5
        r=.158 if circ else .16*sqrt(2)
        k=.16/sqrt(2) if circ else .16
        rod([(xx+r*cos(j*tau/44),-.251,1.816+r*sin(j*tau/44)) for j in range(44)],.0052,'花青',5,True)
        rod([(xx+k*a,-.252,1.816+k*b) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]],.0052,'胭脂',5,True)
    typeset('江苏省姜堰中学',-.729,-.25,1.437,.589,'花青',0,.072)
    for d in (-1,1):box(-.729,-.25,1.837+.504*d,1.343,.001,.008,'豆绿')
    for s in (-1,1):
        box(3.059*s,-.077,2.879,.207,.149,.291,'浅米瓷')
        box(3.059*s,-.156,2.901,.156,.013,.216,'石墨')
        stick((3.059*s,-.157,2.973),(3.059*s,-.168,2.973),.035,'哑银',10)
        box(2.935*s,-.051,.812,.206,.084,.353,'教室白')
    box(1.693,-.054,2.903,.668,.068,.243,'黑檀')
    typeset('08:59',1.693,-.091,3.026,.548,'红灯',0,.176)
    box(.703,-.021,2.789,.839,.023,.558,'朱漆')
    def star(x,z,r,a):
        B.put([(x+r*(1 if i%2==0 else .382)*cos(a+i*pi/5),-.034,z+r*(1 if i%2==0 else .382)*sin(a+i*pi/5)) for i in range(10)],[tuple(range(10))],'黄星')
    star(.423,3.207,.0839,pi/2)
    for xx,zz in [(10,2),(12,4),(12,7),(10,9)]:star(.284+xx*.0279,3.347-zz*.0279,.0279,atan2(zz-5,5-xx))
    typeset('言有物   行有恒',-1.385,-.036,3.077,1.752,'墨蓝',0,.163)
    for s in (-1,1):
        x=2.453*s
        box(x,-.026,2.775,.431,.016,.531,'鹅黄')
        channel(x,-.04,.386,2.795,.489,.013,'胭脂',.009)
        typeset('奖  状',x,-.052,3.19,.156,'胭脂',1,.044)
        fakeprint(x,-.05,2.921,.274,.22,7,'胭脂')
    for i in range(3):
        box(3.488,-.027,1.321+i*.333,.731,.016,.312,'纸张')
        if i<2:drawgrid(3.487,-.038,1.35+i*.333,.65,.236,7,5,.002)
        else:
            typeset('课 程 表',3.488,-.043,2.249,.208,'胭脂',0,.037)
            drawgrid(3.487,-.038,2.016,.654,.201,6,4,.002)
    swplate(3.427,-.053,1.093,4);swplate(-3.56,-.017,.433,2,socket=True)
    with at(-3.63,-.192,0,.003):
        box(0,0,0,.637,.371,1.436,'枫木')
        for j in range(4):
            box(0,-.19,.097+j*.324,.569,.018,.28,'木封边')
            for k in range(13):
                box((k-6)*.041,-.255,.1+j*.324,.039,.145,RN.uniform(.164,.246),['墨蓝','豆绿','纸张','浅桃','浅蓝纸','花青','纸张','胭脂'][RN.randrange(8)])
        post(0,0,1.44,.139,.093,'象牙瓷',20)
        spin(0,0,1.533,[(.089,0),(.125,.055),(.124,.263),(.09,.291)],'浅蓝纸',28)



def backwall(detail=False):
    with at(0,0,180):
        box(0,-.06,1.269,4.643,.103,1.087,'搪瓷绿板')
        channel(0,-.126,4.718,1.231,1.168,.049,'哑银',.044)
        box(0,-.101,1.227,4.79,.198,.041,'灰钢管')
        box(0,-.161,.006,4.818,.293,.719,'榉木')
        box(0,-.165,.723,4.869,.338,.034,'枫木')
        for j in range(10):
            X=(j-4.5)*.476
            box(X,-.319,.062,.459,.03,.641,'课桌')
            if detail:post(X+.163,-.36,.497,.009,.091,'哑银',7)
        if detail:
            inscribe('勤学  多思',0,-.019,2.762,.246,.172,'胭脂',0)
            for q in [-1,1]:
                box(3.17*q,-.029,1.226,1.382,.057,1.144,'湖蓝')
                channel(3.17*q,-.062,1.427,1.17,.781,.014,'浅蓝纸',.013)
                for j in range(-1,2):
                    x=3.17*q+j*.357
                    box(x,-.073,1.528,.304,.008,.53,'纸张' if j else '鹅黄')
                    fakeprint(x,-.079,1.572,.281,.382,14)
            typeset('追慕崇高   追求卓越',0,-.115,1.843,2.705,'板书',1,.252,.048)
            for j in range(-4,5):
                box(j*.431,-.183,.771,.397,.154,.259,'木封边')
                for i in range(9):
                    box(j*.431+(i-4)*.045,-.201,.772,.041,.187,RN.uniform(.224,.344),
                        ['花青','浅桃','豆绿','石墨','纸张','墨蓝','鹅黄'][RN.randrange(7)])
def shade_panel(x,y,z,w,h,side=1,light=False):
    blind(x,y,z,w,h,'绢纱' if light else '布帘',max(5,int(w*6)))
    for j in range(5):
        stick((x+w*(j-2)/5,y,z+h),(x+w*(j-2)/5,y,z+h+.064),.005,'哑银',6)
def board_lighting(D,high=True):
    watts=149 if high else 68
    for j in (-1,1):
        floodlight('普通教室 | 灯组漫射',(j*2.189,-.264,2.61),(j*2.189,-.264,.61),watts,3.634,4.042,(1,.982,.937))
    floodlight('普通教室 | 黑板照明',(0,D/2-.845,2.933),(0,D/2-.1,1.957),51,3.87,.311,(1,.991,.962))
def gridpos(D):
    nr=6 if D>7.26 else 5
    gap=(D-2.536-.996)/(nr-1)
    for i in range(nr):
        y=D*.5-2.536-i*gap
        for j in range(8):
            x=(j//2-1.5)*1.911+(j%2-.5)*.67
            yield x,y,i,j
def rowset(d,variation):
    R=random.Random(239+variation)
    for x,y,i,j in gridpos(d):
        with at(x+R.uniform(-.018,.018),y+R.uniform(-.022,.022),R.uniform(-1.4,1.4)):
            desk_single(('课桌','蜂蜜','榉木','课桌','深榉')[(j+3*i+variation)%5],False,R.uniform(-.045,.045),R.uniform(-5,5))
            if (j+2*i+variation)%3!=1:
                m=R.choice(['鹅黄','墨蓝','浅蓝纸','豆绿','纸张','浅桃'])
                box(.129,.033,.761,.226,.211,.045,'纸张')
                box(.129,.033,.805,.23,.215,.003,m)
                box(-.099,-.049,.76,.21,.297,.009,'纸张')
def furnish_class(d,high,variant):
    # Local X across the board. Desk tops z=.76, lamp centres z=2.66.
    stamp(('teach-board',high),lambda:projection_wall(high),'教学 | 推拉绿板、讲台与投影',0,d/2)
    stamp(('rear-board',high),lambda:backwall(high),'教学 | 后黑板与收纳柜',0,-d/2)
    stamp(('lights',round(d,4),high),lambda:teaching_ceiling(d,high),'教学 | 九组双管灯和两组黑板灯')
    if not high:
        stamp(('rowset',round(d,4),variant%2),lambda:rowset(d,variant%2),'教学 | 木课桌、方凳与书册')
        return
    for x,y,i,j in gridpos(d):
        k=RN.randint(0,8);a=RN.uniform(-1.6,1.6)
        x+=RN.uniform(-.019,.019);y+=RN.uniform(-.025,.025)
        stamp(('desk',k),lambda:desk_single(['课桌','课桌','蜂蜜','深榉','课桌','榉木','蜂蜜','深榉','课桌'][k],
              True,(k-4)*.015,(k-4)*1.8),'桌凳 · %02d 排 %02d 列'%(i+1,j+1),x,y,ang=a,bev=.0029)
        k=(11*i+5*j+9*variant)%18
        if k:
            stamp(('stationery',k),lambda:stationery(k),'书本与文具 · %02d 排 %02d 列'%(i+1,j+1),x,y,ang=a)
    with batch('教学 | 弱电线槽、明装风扇底座与窗帘轨'):
        for s in [-1,1]:
            box(4.54*s,0,3.17,.066,d-.137,.054,'象牙瓷')
            stick((4.441*s,-d/2+.062,3.113),(4.441*s,d/2-.062,3.113),.017,'哑银',10)
            for j in range(3):
                box(s*4.541,(d*.5-.132)*(j-1),3.098,.224,.027,.038,'哑银')
            with at(-4.43,s*(d/2-.351),90):
                shade_panel(0,0,.219,.538+(1+s)*.134,2.845)
            with at(-4.43,s*.226,90):
                shade_panel(0,0,.219,.424,2.845)
            for y in [-1.24,1.24]:
                # bottom of the beam z=3.338
                stamp('fan',fan,'教学 | 吊扇网罩与三叶轮',s*1.418,y,2.821,0 if y>0 else 180)
        for j in range(3):swplate(3.079+j*.184,d/2-.043,.419,2,socket=True)
        with at(-4.449,d/2-.958,-90):
            box(0,0,2.919,1.172,.284,.34,'象牙瓷')
            shutter(0,-.151,2.923,1.093,.124,'灰钢管',5)
            box(0,-.149,3.119,.078,.009,.02,'墨绿')
    flowerpot(-3.99,-d/2+.497,.005,.96,1)
    board_lighting(d)
def faculty_group(d):
    for i in [-1,1]:
        for j in [-1,1]:
            with at(2.09*i,1.33*j,(0 if j==1 else 180)):
                box(0,0,.727,3.044,.738,.04,'榉木')
                for s in [-1,1]:
                    box(s*1.411,0,.016,.066,.687,.726,'浅灰浆')
                    box(s*.61,.168,.777,.26,.173,.03,'石墨')
                    box(s*.61,.167,.779,.045,.041,.252,'石墨')
                    box(s*.61,.172,.954,.529,.046,.327,'石墨')
                    box(s*.61,.144,.976,.486,.005,.283,'暗屏')
                    box(s*.61,-.094,.769,.398,.156,.019,'黑檀')
                    box(s*.61,-.652,.397,.444,.42,.068,'软包灰')
                    box(s*.61,-.84,.456,.444,.061,.422,'石墨')
                    post(s*.61,-.652,.041,.058,.364,'哑银',8)
                    post(s*.61,-.652,.012,.233,.036,'石墨',8)
    for j in range(4):
        box((j-1.5)*1.36,-d/2+.218,.016,1.323,.415,1.953,'鹅绒灰')
        for s in (-1,1):
            x=(j-1.5)*1.36+.315*s
            box(x,-d/2+.447,.095,.618,.039,1.78,'象牙瓷')
            box(x,-d/2+.472,.997,.528,.01,.76,'灰钢管')
            box(x-.197*s,-d/2+.474,.803,.032,.038,.125,'石墨')



# ── 教学楼 / 每一开间有独立地面、墙垛、门窗与上亮；连廊口为真实缺口 ──
SCHROOT='教学区 · 东西排布'
HALLCOL='04b  连廊与旋梯'
ROOMCOL='04d  教室、备课与设备'
STAIRCOL='04e  楼梯与平台'
COURTCOL='04c  庭院与花园'
HICOURT=1.51
# teaching wing, clear bay count, storeys, local angle, raised ground
WINGS={
 'A':('教学楼 | 南排',42.,6,5,0,0),
 'B':('教学楼 | 中排西翼',42.91,6,5,0,0),
 'C':('教学楼 | 中排东翼',43.67,6,5,0,HICOURT),
 'D':('教学楼 | 北排',55.67,7,5,0,HICOURT),
 'E':('教学楼 | 横翼',34.62,5,3,0,0),
 'F':('综合楼 | 北翼',36.82,5,6,-39,0),
 'G':('综合楼 | 东翼',37.93,5,6,-91.94,0)}
FOCUS={('A',2,2),('B',1,4),('D',3,2)}
def fullbase(code):return .44+WINGS[code][-1]
def interval_bar(x0,x1,y,z,d,h,mat):
    if x1-x0>.001:box((x0+x1)*.5,y,z,x1-x0,d,h,mat)
def span_except(a,b,cuts):
    x=a
    for u,v in sorted(cuts):
        if v<=a or u>=b:continue
        if u>x+.001:yield x,u
        x=max(x,v)
    if x<b-.001:yield x,b

def metal_rail(a,b,z,h=1.12,mat='亮钢',verticals=True,spacing=.84):
    X,Y,ang,w=between(a,b)
    if w<.02:return
    with at(X,Y,ang):
        n=max(1,ceil(w/spacing))
        for j in range(n+1):
            x=w*(j/n-.5)
            post(x,0,z,.024,h,mat,9)
            post(x,0,z,.051,.046,'灰钢管',8)
        if verticals:
            m=max(1,ceil(w/.134))
            for j in range(1,m):
                if abs(j*n/m-round(j*n/m))<.06:continue
                post(w*(j/m-.5),0,z+.097,.009,h-.34,mat,6)
        for i in [.1,h-.233,h]:
            stick((-w/2,0,z+i),(w/2,0,z+i),.036 if i==h else .019,mat,10)

def gallery_panel(x,y,z,w,level,glyph=3):
    # Through-open X-motif insets. The whole facade remains open above the low porcelain cap.
    with at(x,y,0,z):
        if level==1:
            box(0,0,.258,w,.276,.537,'面砖粉')
            box(0,0,.296,w,.288,.401,'面砖红')
        if glyph and w>glyph*.674+.164:
            v=.638*glyph
            box(0,0,0,w,.253,.218,'面砖粉')
            for s in (-1,1):box(s*(w+v)*.25,0,.218,(w-v)*.5,.251,.604,'面砖粉')
            for i in range(glyph):
                X=(i-(glyph-1)/2)*.638
                channel(X,-.038,.638,.217,.627,.319,'象牙瓷',.091)
                for s in (-1,1):
                    beam((X-.234,-.131,.53-s*.224),(X+.234,-.131,.53+s*.224),.054,.057,'象牙瓷')
                    beam((X,-.133,.53-s*.179),(X+.179,-.133,.53),.039,.037,'象牙瓷')
                    beam((X,-.133,.53-s*.179),(X-.179,-.133,.53),.039,.037,'象牙瓷')
        else:box(0,0,0,w,.261,.823,'面砖粉')
        box(0,0,.823,w,.312,.083,'象牙瓷')
        rail(0,-.002,.904,w,.218,1.609,'亮钢',1,True)

def through_open(code,level):
    # Central open galleries join only at the actual wing ends. No opaque glazing.
    if code in 'ABD':
        w=WINGS[code][1]
        jog=[(-w*.5-.113,-w*.5+3.216)]
        if code=='B' and level<4:jog.append((41.204-26.3,47.512-26.3))
        if code=='D' and level<4:jog.append((43.745-22.12,48.033-22.12))
        return jog
    if code=='C':return [(45.342-66.93,47.455-66.93),(18.619,22.015)]
    if code=='F' and level<4:
        return [(15.026,18.167)]
    if code=='G' and level<4:return [(9.891,12.677)]
    return []
def gallery(code,w,n,levels):
    label=WINGS[code][0];L=w/n;H=levels*FLOOR+.32
    with batch(label+' | 开敞外廊、拱券和方格花窗'):
        for j in range(n*2+1):
            x=(j-n)*L/2
            for k in range(levels):
                z=.32+FLOOR*k
                if any(a-.15<x<b+.15 for a,b in through_open(code,k)):continue
                if k<2:
                    box(x,-6.082,z-.03,.524,.605,FLOOR-.052,'白墙砖')
                    if k==0:box(x,-6.082,-.103,.593,.67,.809,'灰釉')
                    if k==1:
                        box(x,-6.085,z+3.191,.618,.711,.641,'象牙瓷')
                        box(x,-6.45,z+3.292,.348,.028,.378,'浅灰浆')
                elif k==2 or j%2==0:
                    box(x,-6.076,z-.018,.518 if j%2 else .588,.591,FLOOR-.052,'面砖红')
            if j<n*2:
                xc=x+L/4
                if not any(a-.15<xc<b+.15 for a,b in through_open(code,0)):
                    arch(xc,-6.088,2.936,L/2-.324,1.196,.417,.339,'面砖粉','象牙瓷')
            if j%2==0:
                for k in range(levels):
                    box(x,-4.824,.32+(k+1)*FLOOR-.5,.294,2.57,.286,'教室白')
        for k in range(levels):
            z=.32+k*FLOOR;cuts=through_open(code,k)
            box(0,-6.103,z-.331,w+.12,.583,.332,'面砖粉' if k>2 else '白墙砖')
            if k>0:
                fac=n*2 if k<3 else n
                for j in range(fac):
                    lo=j*w/fac-w/2;hi=(j+1)*w/fac-w/2
                    for a,b in span_except(lo,hi,cuts):
                        gallery_panel((a+b)/2,-6.095,z,b-a,k,3 if k>=3 else 1 if k==1 else 0)
            for j in range(n):
                x=L*(j+.5-n/2)
                rimlight(x,-4.802,z+FLOOR-.213,.195,'象牙瓷')
        for k in [-1,1]:
            post(k*(w*.5-.254),6.186,.085,.079,H+.245,'ivory',10)
            for j in range(levels*2):
                post(k*(w*.5-.254),6.186,.312+FLOOR*j/2,.086,.048,'灰钢管',9)

def flanking_room(x,w,D,z,wall_at_front=True):
    # Two long faces and their linings. Local coordinates of the original classroom strip.
    slots=[(x+q*w*.246,w*.404,.885,3.039) for q in [-1,1]]
    corridors=[(x+q*(w*.5-.927),1.134,0,2.92) for q in [-1,1]]+[(x,w-3.664,.952,2.92)]
    courses(x-w/2,x+w/2,6.015,z,D,.233,slots,'条砖淡')
    courses(x-w/2,x+w/2,-3.475,z,D,.227,corridors,'条砖淡')
    for yy,sg,pt in [(-3.352,1,corridors),(5.889,-1,slots)]:
        courses(x-w/2,x+w/2,yy,z,D,.022,pt,'教室白')
        courses(x-w/2,x+w/2,yy+sg*.018,z,1.573,.017,pt,'浅粉瓷')
        for a,b in span_except(x-w*.5,x+w*.5,[(u-wd/2,u+wd/2) for u,wd,s,h in pt if s<.09]):
            interval_bar(a,b,yy+sg*.032,z,.021,.112,'台口')
    return slots,corridors

def wing_structure(code):
    label,w,n,levels,angle,raise_by=WINGS[code]
    ob=find(label);ob.rotation_euler.z=radians(angle);ob.location.z=.12+raise_by
    if code=='G':ob.location.x+=3.1;ob.location.y-=1.31
    ob['层数']=levels
    if code=='D':ob.location.x=22.12
    if code=='E':
        ob['楼层依据']='2022 年航拍正面三排开间，屋顶白色花架露台。楼梯间上出屋面，不计作一层。'
        ob['屋面']='可上人露台，主体三层。'
    discard(label+' | 屋顶设备、天沟及检修构件')
    ob['门窗及走廊']='真实窗洞、开启的门扇、薄玻璃与外廊花格栏板'
    ob['说明']='房间分隔按开间复原，使用类型、课桌数、楼层分配为示意。'
    L=w/n;F=FLOOR;H=.32+levels*F
    for end in ('教室主体、挑板与楼层','架空走廊、拱券和方格栏板','门窗、窗台、雨蓬与设备'):
        discard(label+' | '+end)
    with using(ob,'04a  教学楼群'):
        with batch(label+' | 架空楼板、墙基和天沟'):
            base=-.154-raise_by
            box(0,-.01,base,w+.159,12.389,.106-base,'tileGrey')
            for i in range(levels):
                z=.32+i*F
                box(0,-.021,z-.215,w+.058,12.372,.18,'石膏')
                box(0,1.261,z-.035,w,9.523,.035,'水磨石')
                box(0,-4.864,z-.035,w+.066,2.73,.035,'防滑地砖' if code in ('C','D') else '水磨石')
                cut=[]
                if code=='C' and i<4:cut=[(45.438-66.93,48.486-66.93)]
                if code=='D' and i<4:cut=[(44.225-22.12,47.441-22.12)]
                if code=='B':cut=[(45.343-26.3,47.451-26.3)]
                for a,b in cut:
                    interval_bar(a,b,6.116,z-.092,.232,.092,'灰磨石')
                for a,b in span_except(-w/2-.073,w/2+.073,cut):
                    interval_bar(a,b,6.072,z-.191,.36,.219,'ledge')
                    interval_bar(a,b,6.095,z+.107,.219,.081,'ivory')
                for k in (-1,1):
                    if code in 'ABDEG' and k==-1 or code in 'BCF' and k==1:continue
                    box(k*w/2,1.27,z-.161,.212,9.507,.187,'ledge')
            if code=='E':
                terrace(w,H)
            else:
                box(0,0,H-.215,w+.26,12.607,.453,'教室白')
                box(0,-6.201,H-.494,w+.55,.423,1.309,'面砖粉')
                box(0,-6.201,H+.815,w+.705,.493,.327,'chalk')
                box(0,6.064,H-.157,w+.266,.328,1.136,'面砖粉')
                box(0,6.064,H+.978,w+.467,.439,.165,'ivory')
                for k in [-1,1]:
                    box(k*w*.5,0,H,.35,12.42,1.048,'面砖粉')
                    box(k*w*.5,0,H+1.048,.421,12.46,.106,'ivory')
                if code in 'ABCD':drained_roof(code,w,H)
                else:lab_roof(code,w,H)
            if not raise_by:
                for k in [-1,1]:
                    if code in 'ABDEG' and k==-1 or code in 'BCF' and k==1:continue
                    steps(k*(w/2-L*.5),-7.314,-.012,L-.55,1.047,.33,2)
        if code in 'FG':lab_galleries(code,w,n,levels)
        else:gallery(code,w,n,levels)
        with batch(label+' | 外廊端部栏杆'):
            for k in ({'C':[-1]}.get(code,[])):
                for i in range(1,levels):metal_rail((w*k/2,-6.021),(w*k/2,-3.514),.32+i*FLOOR)
        for i in range(levels):
            z=.32+i*F
            with batch(label+' | %dF 分间与内墙裙'%(i+1)):
                for j in range(n+1):
                    X=(j-n/2)*L
                    outside=j==0 or j==n
                    t=-1 if j==0 else 1
                    if code=='B' and j==n:
                        # At the end of the bar the classroom wall gives way to a full-width open stair landing.
                        box(X,4.978,z,.237,2.222,F-.215,'条砖淡')
                        box(X,-.024,z+F-.439,.249,11.875,.231,'教室白')
                        continue
                    if code=='C' and j==0:
                        # Keep the gallery on the side facing the helix. The west stair opens into
                        # the back of the passage, where the raised garden meets the landing.
                        box(X,.028,z,.194,6.964,F-.216,'条砖淡')
                        box(X+.102,.028,z,.019,6.921,1.534,'浅粉瓷')
                        box(X+.118,.028,z,.014,6.932,.113,'台口')
                        box(X,5.981,z,.196,.124,F-.213,'条砖淡')
                        box(X,4.726,z+3.114,.201,2.461,.534,'象牙瓷')
                        continue
                    box(X,1.27,z,.177,9.451,F-.215,'条砖淡' if outside else '教室白')
                    faces=[-t] if outside else [-1,1]
                    for face in faces:
                        box(X+.092*face,1.268,z,.009,9.259,F-.221,'教室白')
                        box(X+.105*face,1.268,z,.015,9.257,1.574,'浅粉瓷')
                        box(X+.117*face,1.268,z,.019,9.257,.115,'台口')
            with batch(label+' | %dF 门窗与梁下雨蓬'%(i+1)):
                for j in range(n):
                    X=(j+.5-n/2)*L
                    hd=(code,i,j) in FOCUS
                    crossing=(code=='B' and j==n-1 or code=='D' and j==n-1 or code=='C' and j==0)
                    if crossing:
                        # Full-depth connector bay, accessible from the gallery. End opening on the sun face.
                        through_bay(code,i,j,X,L,z)
                        continue
                    sets,doors=flanking_room(X,L,F-.216,z)
                    m='铝青' if code in ['A','B','C','E'] else 'ivory'
                    for k,(x,ww,sill,top) in enumerate(sets):
                        with at(x,6.018,180):
                            window(0,0,z+sill,ww,top-sill,4,m,.466,True,.061,.133,latches=hd)
                            box(0,-.143,z+3.136,ww+.29,.32,.094,'ivory')
                            if (i*7+j+k)%4==1:finned_unit(ww*.26,-.078,z+.165,.942)
                    if i==levels-1 and code not in 'ABCD':
                        box(X,6.398,z+3.213,L+.014,.832,.155,'stone')
                        for q in [-1,1]:
                            beam((X+q*.43*L,6.034,z+2.687),(X+q*.43*L,6.748,z+3.186),.06,.071,'aluminium')
                    for q,(x,ww,sill,top) in enumerate(doors):
                        if q==2:
                            window(x,-3.481,z+sill,ww,top-sill,4,m,.426,True,.059,.122,latches=hd)
                        else:
                            wall_door(x,-3.467,z,ww,top,None,'墨绿' if code in ['A','B','C','E'] else '栗木',m,.86,True,1 if q else -1)
                            if q:
                                box(x,-3.637,z+3.055,.534,.054,.186,'铝青')
                                box(x,-3.668,z+3.061,.512,.011,.17,'浅米瓷')
                                if hd:typeset('教   室',x,-3.675,z+3.144,.31,'铝青',0,.107)
                    box(X,-3.741,z+3.261,L,.117,.108,'象牙瓷')
                    if hd or (2*j+i)%9==0:
                        box(X,-3.673,z+.702,2.264,.121,.094,'象牙瓷')
                        for g in range(8):post(X+(g-3.5)*.294,-3.745,z+.736,.019,.114,'亮钢',7)
def through_bay(code,i,j,X,L,z):
    # Hall in the end bay. Dimensions are aligned to the bridge centre, not to a classroom door.
    mid={'B':46.397-26.3,'D':45.833-22.12,'C':46.961-66.93}[code]
    wide={'B':2.01,'C':2.981,'D':3.01}[code]
    mid=max(X-L/2+wide/2+.298,min(X+L/2-wide/2-.298,mid))
    top=4 if code=='D' else 5
    slots=[(mid,wide,0.,3.212)] if i<top else []
    if i>=top:slots=[(X,L-.997,.882,3.142)]
    courses(X-L/2,X+L/2,6.011,z,FLOOR-.215,.23,slots,'条砖淡')
    courses(X-L/2,X+L/2,5.886,z,FLOOR-.215,.028,slots,'教室白')
    if i>=top:window(X,6.004,z+.882,L-.997,2.26,6,'ivory',.411,True)
    if code=='C' and i==4:
        gallery_panel(mid,6.088,z,wide+.015,4,3)
    box(X,1.251,z+3.391,L-.211,9.186,.177,'教室白')
    for s in [-1,1]:
        rimlight(X,.98+s*1.935,z+3.39,.174,'白灯')
        if (code=='B' and s>0) or (code=='C' and s<0):continue
        with at(X+s*(L/2-.155),1.289,s*90):
            box(0,0,z+1.062,3.453,.108,1.341,'ivory')
            box(0,-.064,z+1.107,3.356,.031,1.25,'湖蓝')
            for j in range(5):
                box((j-2)*.617,-.092,z+1.229,.536,.011,.84,'纸张')
                fakeprint((j-2)*.617,-.102,z+1.309,.412,.679,13)
def school_inside():
    school_materials();roof_tone()
    section(ROOMCOL,'04  教学区与连廊','02')
    section(STAIRCOL,'04  教学区与连廊','02')
    for code in WINGS:
        label,w,n,levels,angle,raise_by=WINGS[code];L=w/n
        log('教室分间 / '+label)
        wing_structure(code)
        cname=label+' · 室内'
        section(cname,ROOMCOL,'02')
        with using(label,cname):
            for i in range(levels):
                for j in range(n):
                    if (code=='B' or code=='D') and j==n-1 or (code=='C' and j==0):continue
                    X=(j+.5-n/2)*L;z=.32+FLOOR*i
                    hi=(code,i,j) in FOCUS
                    # Archives do not identify individual class locations. Avoid fictitious class numbers.
                    prep=(j==0 and code in 'ABDE' or code in 'FG' or (code=='C' and j==n-1) or code=='D' and j==6)
                    with assembly(label+(' | 备课空间' if prep else ' | 普通教室')+' %dF-%02d'%(i+1,j+1),X,1.27,-90,z) as r:
                        d=L-.228
                        if prep:
                            stamp(('fc',round(d,4)),lambda:faculty_group(d),'办公家具 · 桌椅与档案柜')
                            stamp(('lights',round(d,4),False),lambda:teaching_ceiling(d),'办公 | 吊灯')
                        else:furnish_class(d,hi,i+j)
                        if hi:
                            r['依据']='公开课照片、教室灯具改造公告。镜头所示教学内容及桌上物品为情景复原。'
                            r['照明配置']='双管灯 9 组，黑板灯 2 组，灯管中心离桌面 1.90 m。'
                        if code=='A' and hi:
                            portal('从后排看讲台',(1.234,-d/2+.424,1.566),(-.201,d/2-.554,1.591),19.92,-.026)
                            portal('靠窗的课桌',(-3.966,-1.93,1.39),(-.819,1.068,1.219),26.55,-.013)
                            portal('从讲台看教室',(-1.038,d/2-.631,1.923),(.41,-d/2+.36,1.557),18.3,-.022)
            if code=='A':
                portal('敞廊与教室门',(-13.227,-5.524,9.663),(2.753,-4.218,9.517),23.4,.007)
            if code=='D':
                portal('课堂与天窗庭院',(-3.788,-5.871,13.929),(-5.797,-15.464,6.169),20.27,.066)
    # Keep the older oblique view of the teaching blocks. Camera 09 is revised by staircase().



# ── 航拍可分辨的三种屋面 ──
def roof_tone():
    uvmat('水箱青','219EB2',.315,.154,13,.024)
    uvmat('油毡','535A66',.825,.01,6,.23)
    uvmat('毡接缝','646B74',.714,.011,8,.161)
    uvmat('天井瓷','CCCFCE',.525,.02,21,.05)
    uvmat('弧廊顶','29AEC2',.28,.19,13,.04)
    uvmat('桥顶灰','8B99A0',.667,.06,7,.12)
    uvmat('光带青','197B88',.31,.2,0)
    uvmat('横幅绸红','B52618',.581,0.,17,.053)
    uvmat('横幅绒金','FFCF63',.591,0.,8,.06)
    clearpane('遮雨板','6ECCDA',.24)
def water_tank():
    # Ribbed cylindrical roof tank with a steel cradle, float cover, supply and overflow.
    for s in [-1,1]:
        for t in [-1,1]:
            box(s*.879,t*.859,.003,.375,.371,.143,'石膏')
            box(s*.879,t*.859,.146,.081,.081,.561,'灰钢管')
            beam((s*.875,t*.86,.16),(-s*.87,t*.86,.665),.046,.049,'亮钢')
        box(s*.879,0,.638,.109,2.304,.113,'灰钢管')
    for k in range(5):box(0,(k-2)*.466,.736,2.256,.076,.087,'哑银')
    spin(0,0,.815,[(1.053,0),(1.129,.061),(1.155,.202),(1.155,1.468),(1.113,1.588),(.827,1.76),(.396,1.832)],'水箱青',36)
    for i in range(6):post(0,0,.98+i*.256,1.179,.035,'水箱青',36)
    post(0,0,2.646,.351,.116,'光带青',28);post(0,0,2.761,.393,.066,'水箱青',28)
    for s in [-1,1]:
        h=1.04 if s>0 else 2.332
        rod([(1.075,s*.266,h),(1.373,s*.266,h),(1.53,s*.266,h-.149),(1.53,s*.266,.078),(2.264,s*.266,.078)],.052,'哑银',10)
        post(1.53,s*.266,.497,.088,.086,'铜绿',9)
    for s in [-1,1]:
        post(1.582,.953*s,.098,.028,2.756,'哑银')
        stick((1.58,.954*s,2.842),(.153,.954*s,2.842),.024,'灰钢管')
def drained_roof(code,w,H):
    hot=code!='D';m='油毡' if hot else 'warmroof'
    box(0,-.073,H+.236,w-.266,11.948,.078,m)
    n=ceil(w/(1.07 if hot else 3.646))
    for i in range(1,n):
        box((i/n-.5)*(w-.284),-.073,H+.313,.034 if hot else .049,11.859,.013,'毡接缝' if hot else 'grout')
    for y in [-4.971,5.067]:
        box(0,y,H+.314,w-.53,.186,.031,'flint')
        for i in range(3):
            x=(i-1)*(w*.5-1.104)
            box(x,y,H+.345,.387,.451,.031,'灰钢管')
            for j in range(6):box(x+(j-2.5)*.061,y,H+.377,.024,.391,.017,'石墨')
    for i in range(round(w/4.806)):
        x=(i+.51-round(w/4.806)/2)*4.64
        y=4.141 if code!='D' else 3.997
        box(x,y,H+.314,.384,.402,.105,'天井瓷')
        post(x,y,H+.417,.082,.586,'灰钢管',10)
        post(x,y,H+.949,.132,.081,'哑银')
        post(x,y,H+1.058,.219,.084,'象牙瓷',12,.139)
    for y in [-3.148,2.857]:
        box(0,y,H+.314,w-.469,.078,.042,'灰钢管' if hot else '天井瓷')
        if y<0:
            stick((-w/2+.192,y,H+.639),(w/2-.192,y,H+.639),.031,'哑银',8)
            for j in range(round(w/3)):
                x=(j+.5-round(w/3)/2)*2.99
                box(x,y,H+.32,.217,.244,.138,'天井瓷')
                post(x,y,H+.451,.02,.191,'哑银',6)
    if code=='B':stamp('水箱',water_tank,'中排 | 旋梯旁屋顶水箱',w*.5-2.423,-1.921,H+.314)
    if code=='D':
        # On the pale roof the drone sees a long ladder, a dark service cover and ducts on white portal frames.
        box(w*.5-2.841,1.11,H+.313,4.097,8.417,1.153,'条砖淡')
        box(w*.5-2.841,1.11,H+1.465,4.273,8.606,.141,'象牙瓷')
        box(w*.5-2.841,1.11,H+1.605,4.072,8.419,.052,'油毡')
        for y in [-1.012,.614]:box(w*.5-9.016,y,H+.524,8.217,.102,.119,'哑银')
        for i in range(16):box(w*.5-12.924+i*.52,-.189,H+.633,.105,1.716,.079,'哑银')
        for x in [-22.1,-10.815,.51,11.835]:
            for s in [-1,1]:box(x+2.35*s,4.98,H+.318,.366,.398,1.821,'象牙瓷')
            box(x,4.981,H+2.139,5.153,.508,.267,'象牙瓷')
            box(x,4.982,H+.364,4.262,.471,.867,'哑银')
def terrace(w,H):
    # A single deck over storey 3. White stepped frames are completely open.
    box(0,-.011,H-.219,w+.054,12.412,.184,'石膏')
    box(0,-.004,H-.035,w,12.348,.035,'油毡')
    for i in range(1,9):
        box((i/9-.5)*w,0,H,.073,11.911,.009,'天井瓷')
    for y in [-3.187,.194,3.576]:box(0,y,H,w-.239,.077,.01,'天井瓷')
    for s in [-1,1]:
        for i in range(8):
            with at((i+.5-4)*w/8,s*6.088,180 if s>0 else 0):
                gallery_panel(0,0,H,w/8,3,3)
        box(0,6.087*s,H-.619,w,.509,.622,'面砖粉')
        box(0,6.118*s,H-.636,w,.546,.066,'象牙瓷')
        for x in [-9.827,-.096,9.644]:
            with at(x,4.299*s,0,H):
                for i in [-2,-1,0,1,2]:
                    h=1.786 if abs(i)==2 else 2.542
                    box(i*1.143,0,0,.229,.378,h,'象牙瓷')
                    box(i*1.143,0,0,.434,.527,.218,'浅灰浆')
                for t in [-1,1]:
                    box(1.719*t,0,1.569,1.364,.409,.235,'象牙瓷')
                    box(.562*t,0,2.511,1.363,.42,.235,'象牙瓷')
                    box(.568*t,0,1.013,1.256,.305,.178,'象牙瓷')
    for x in [-15.368,15.366]:
        for s in [-1,1]:
            box(x,s*3.201,H,.225,.274,2.612,'象牙瓷')
            box(x+(.913 if x<0 else -.913),s*3.201,H,.21,.257,2.616,'象牙瓷')
        for j in range(6):box(x+(.181 if x<0 else -.181)*j*2,0,H+2.576,.154,6.968,.221,'象牙瓷')
    box(-w*.5+.095,1.361,H,.221,9.509,1.152,'条砖淡')
    box(w*.5-.09,1.335,H,.178,9.531,1.139,'条砖淡')



# 北排的西端比南排、中排多出一格。方窗、圆窗和首层入口在同一个长立面上。
# 顶视轮廓取两帧航拍中外檐轮廓的比例，地面开间与花池参照庭院近景。
NB_C=-8.818
NB_L=-11.459
NB_W=5.282
def west_stair_bay(t,H,count):
    t['端部']='北排独立做法。西面长墙上方窗靠车道一侧，圆窗位于朝庭院伸出的末端。两列窗口错开半层。'
    t['尺寸说明']='外檐与主体转角按航拍比例，西面三处圆洞和门前踏步据近景。短侧立面、栏杆、楼内细节及屋面缝隙为估计。'
    # Base and gallery. Keep the old interior landing unobstructed on all five storeys.
    with batch('北排西端 | 延伸梯厅与三层圆窗') as bb:
        box(0,NB_C,-1.659,5.083,NB_W+.018,1.745,'梯厅砖')
        for j in range(count):
            z=.32+j*FLOOR
            box(0,NB_C,z-.232,5.092,NB_W+.021,.197,'教室白')
            box(0,NB_C,z-.035,5.092,NB_W+.021,.035,'水磨石')
            box(0,-6.192,z+FLOOR-.416,4.92,.263,.185,'教室白')
            with at(-2.545,NB_C,-90):
                for sx in [-1,1]:
                    box(sx*2.398,.119,z-.035,.475,.471,FLOOR+.036,'白墙砖')
                    box(sx*2.389,-.122,z,.133,.039,FLOOR,'象牙瓷')
                if 0<j<4:
                    round_hole(4.38,-.064,z+FLOOR*.5,FLOOR,1.192,'面砖红','象牙瓷')
                    box(0,.128,z+.702,1.306,.229,.087,'象牙瓷')
                    stick((0,-.053,z+.377),(0,-.096,z+.377),.138,'石墨',24)
                    for i in (-1,0,1):box(0,-.105,z+.377+.059*i,.194,.021,.016,'灰钢管')
                    rail(0,.212,z+.737,1.295,.293,.56,'亮钢',1)
                elif j:
                    gallery_panel(0,.089,z,4.393,j,3)
                    box(0,.089,z+FLOOR-.387,4.456,.312,.389,'象牙瓷')
                    box(0,.087,z+FLOOR-.603,4.451,.247,.213,'面砖粉')
                else:
                    for sx in (-1,1):
                        box(sx*2.009,.061,z,.351,.326,3.521,'梯厅砖')
                        box(sx*2.013,-.057,z,.174,.236,.376,'灰磨石')
                    box(0,.074,z+3.417,4.477,.421,.444,'象牙瓷')
            # The short end faces the inner garden. The recess is kept open to daylight.
            for sx in (-1,1):
                box(sx*2.27,NB_L+.163,z,.475,.444,FLOOR+.001,'白墙砖')
            if j:
                gallery_panel(0,NB_L+.181,z,4.119,j,3)
            else:
                box(0,NB_L+.181,z+3.433,4.144,.367,.428,'象牙瓷')
            with at(2.412,NB_C,90):
                for sx in (-1,1):box(2.329*sx,0,z,.431,.362,FLOOR,'白墙砖')
                if j:gallery_panel(0,0,z,4.356,j,3)
                else:box(0,0,z+3.467,4.363,.367,.391,'象牙瓷')
            rimlight(.28,NB_C,z+FLOOR-.241,.206,'白灯')
            box(-2.257,-6.096,z+.982,.079,.563,.417,'石墨')
            box(-2.211,-6.096,z+1.237,.024,.451,.048,'浅米瓷')
        # Three narrow slots between pale transverse members on the little red roof.
        box(0,NB_C,H-.231,5.152,NB_W+.065,.321,'教室白')
        box(0,NB_C,H+.083,5.253,NB_W+.092,.673,'面砖粉')
        box(0,NB_C,H+.754,5.39,NB_W+.182,.121,'象牙瓷')
        box(0,NB_C,H+.874,5.214,NB_W,.061,'面砖粉')
        for i in (-1,0,1):
            y=NB_C+i*1.24
            box(0,y,H+.935,3.081,.413,.013,'石墨')
            for side in (-1,1):
                box(0,y+side*.244,H+.935,3.218,.091,.146,'象牙瓷')
                box(side*1.579,y,H+.935,.093,.424,.146,'象牙瓷')
            box(0,y,H+.958,3.042,.329,.028,'灰钢管')
            box(0,y+.113,H+.983,3.048,.099,.039,'象牙瓷')
        for side in (-1,1):
            box(side*2.589,NB_C,H+.923,.171,NB_W+.097,.153,'象牙瓷')
        box(0,NB_L,H+.923,5.34,.183,.153,'象牙瓷')
    bb.ob['依据']='独立伸出的一格。朝西的一列三个圆洞是贯通网格，地面与首层台阶相接。'
def west_stair_steps(lift):
    # These steps rise eastwards in the model world, parallel to the descending car lane.
    # At the main landing a separate oblique stair rises to the raised garden.
    with at(-2.541,NB_C,-90,-.12-lift):
        steps(0,-3.946,.071,3.793,3.951,1.879,11,'steps','灰釉')
        for s in (-1,1):
            with at(s*2.032,-3.947,90):
                front([(0,.045),(3.961,.045),(3.961,2.126),(0,.329)],0,.251,'梯厅砖')
                beam((0,0,.341),(3.96,0,2.14),.289,.082,'赤花岗石')
        for j in range(8):
            y=-3.908+j*.487
            h=.365+.222*j
            box(-2.65,y+.241,.049,1.026,.498,h-.049,'梯厅砖')
            box(-2.65,y+.241,h,1.026,.498,.05,'soil')
            hedge(-2.639,y+.238,.936,.453,.341,h+.047,'berries')
        with at(-3.174,-3.947,90):
            front([(0,.06),(3.96,.06),(3.96,2.121),(0,.344)],0,.135,'梯厅砖')
            beam((0,0,.339),(3.96,0,2.13),.177,.056,'赤花岗石')
        for y in [-2.864,-1.141]:
            stamp('topiary',topiary,'北排外阶 | 圆形灌丛',-2.672,y,.378+(y+3.946)*.452,scale=(.584,.586,.633))
        # A low pair on the planted verge beside the square window.
        for k in range(2):
            x=-2.592;y=-4.431-.753*k
            post(x,y,.318,.047,.837,'bark',8)
            for j in range(12):
                a=j*2.397
                ball(x+.249*cos(a),y+.232*sin(a),1.078+.29*sin(j*1.38),.261,.235,.217,
                     ['leaf04','leaf03','leaf07'][j%3],7,5)
        box(-2.59,-4.795,.069,1.077,1.588,.191,'梯厅砖')
        box(-2.59,-4.795,.258,1.132,1.642,.044,'赤花岗石')
        box(-2.59,-4.795,.297,.935,1.477,.044,'moss')



SPLAY={'圆窗梯厅 / 南排','圆窗梯厅 / 中排西翼','圆窗梯厅 / 中排东翼','圆窗梯厅 / 北排'}
def align_edge(a,b):
    x,y,ang,w=between(a,b)
    return at(x,y,ang),w

def splay_wall(code,side,count,lift,H):
    # Rotated stair footprint joined to the actual setback, using an interior wedge and a short exterior cheek.
    s=-side
    inner=(s*2.545,-3.46)
    far=(s*2.545,3.416)
    wing=(s*2.545,-6.19)
    def join(u,v):
        a,b=rot(u*s,v,-s*39)
        return inner[0]+a,inner[1]+b
    back=join(0,12.351)
    corner=(-2.545*s,9.019 if code=='D' else 7.746)
    end=(-2.545*s,3.416)
    lip=join(3.216,0)
    face=[inner,back,corner,end,far]
    piece=[inner,lip,wing]
    stone='warmroof' if code=='D' else '油毡'
    pad(face,-.149-lift,.255+lift,'tileGrey')
    pad(piece,-.15-lift,.255+lift,'tileGrey')
    for j in range(count):
        z=.32+j*FLOOR
        for pp in (face,piece):
            pad(pp,z-.24,.207,'教室白')
            pad(pp,z-.033,.033,'水磨石')
        edge,w=align_edge(*((corner,back) if s<0 else (back,corner)))
        with edge:
            openings=[(s*1.342,1.33,.961,2.637),(s*-3.321,1.372,.762,2.884)]
            courses(-w/2-.033,w/2+.028,0,z,FLOOR-.218,.263,openings,'条砖淡')
            for x,wd,lo,hi in openings:
                window(x,0,z+lo,wd,hi-lo,2,'铝青',.302,True,.057,.161)
                if j%2 or lo>.8:channel(x,-.176,wd+.32,z+lo-.149,hi-lo+.30,.198,'象牙瓷',.161)
        with at(-s*2.427,5.58,-s*90):
            if code=='D':
                box(-.631,0,z,5.612,.249,FLOOR,'条砖淡')
                post(-2.979,-.216,z,.069,FLOOR,'象牙瓷',10)
            else:
                courses(-2.199,2.207,0,z,FLOOR-.209,.241,[(0,1.449,1.032,2.631)],'条砖淡')
                window(0,-.009,z+1.032,1.449,1.599,2,'铝青',0,True,.079,.144)
                channel(0,-.166,1.779,z+.869,1.922,.211,'象牙瓷',.174)
        # The short return repeats the red panel around the corner.
        plane,width=align_edge(*((wing,lip) if s==1 else (lip,wing)))
        with plane:
            if code!='D' and j in (1,2,3):
                round_hole(width,-.107,z+FLOOR*.5,FLOOR,.883,'面砖红','象牙瓷')
            elif j:
                gallery_panel(0,0,z,width,j,3)
                for t in (-1,1):box(t*(width/2-.103),0,z,.204,.304,FLOOR,'白墙砖')
            else:
                box(0,0,z+3.247,width,.301,.624,'白墙砖')
                box(s*(width/2-.113),0,z,.278,.337,3.247,'白墙砖')
        box(s*1.067,4.963,z+FLOOR-.312,1.373,.277,.09,'白灯')
    for p in [face,piece]:
        pad(p,H-.211,.455,'教室白')
        pad(p,H+.244,.071,stone)
    for u,v in [(end,corner),(corner,back),(wing,lip)]:
        segment(u,v,H+.177,.329,.702,'面砖粉')
        segment(u,v,H+.879,.417,.219,'象牙瓷')
    # The pale eave returns along the angle on the street side.
    for j in (0,1):
        a=lerp(corner,back,.08+j*.816)
        post(*a,H+.286,.101,.841,'灰钢管',9)
    if code in 'ABC':
        stamp('水箱',water_tank,code+' | 转角屋顶水箱',-.204,2.092,H+1.072,ang=39*side)
    else:
        roof_unit(.311,2.447,H+1.076,2.232,1.947,.799)

def east_balcony(j,z):
    # Landing cantilever on the courtyard side of the low wing.
    if j==3:
        box(0,0,z+.647,5.07,.225,FLOOR-.647,'条砖淡')
        for s in [-1,1]:box(s*1.878,0,z,1.314,.225,.647,'条砖淡')
        return
    lo=.644 if j else 0
    slots=[(0,2.439,1.93-lo,FLOOR-lo)]
    courses(-2.533,2.533,0,z+lo,FLOOR-lo,.244,slots,'条砖淡')
    if j:
        for s in [-1,1]:box(s*1.878,0,z,1.314,.225,.645,'条砖淡')
    h=z+1.93
    edge=arc(0,-2.432,2.452,180,360,34)
    ring=edge+[(2.452,.068),(-2.452,.068)]
    pad(ring,h-.26,.221,'条砖淡');pad(ring,h-.039,.039,'灰磨石')
    perim=[(-2.452,.035)]+edge+[(2.452,.035)]
    for u,v in zip(perim,perim[1:]):
        segment(u,v,h,.231,.926,'面砖粉')
        segment(u,v,h+.926,.283,.08,'象牙瓷')
        segment(u,v,h-.344,.235,.356,'条砖淡')
    rod([(x,y,h+1.15) for x,y in perim],.031,'亮钢')
    for x,y in perim[::3]:post(x,y,h+.977,.018,.174,'亮钢')



# ── 现浇梯板、半圆旋梯、圆形洞口和按层连接的敞廊 ──
def clear_children(parent):
    ob=find(parent) if isinstance(parent,str) else parent
    for q in list(ob.children):
        if q.type!='MESH':raise ValueError(q.name)
        discard(q)
    return ob
def reset_component(name,par,loc,angle):
    ob=clear_children(name)
    ob.parent=find(par) if isinstance(par,str) else par
    ob.matrix_parent_inverse.identity()
    reparent(ob,loc,angle)
    return ob
def stair_run(x,y,z,w,d,height,n,mat='灰磨石',side='教室白',rails=(-1,1),fine=False):
    # Continuous soffit with a tooth-shaped top. A flat return at each end bears on the landing.
    with at(x,y,0,z):
        run=d/n;rise=height/n
        with at(0,0,90):
            a=[(0,-.218),(d,height-.218)]
            for i in range(n-1,-1,-1):
                top=(i+1)*rise-.035
                a.extend([((i+1)*run,top),(i*run,top)])
            front(a,0,w,side)
        for i in range(n):
            Y=run*i;Z=(i+1)*rise
            box(0,Y+run*.5-.007,Z-.035,w+.012,run+.014,.035,mat)
            box(0,Y+.026,Z,w-.097,.023,.002,'灰钢管')
            if fine:box(0,Y+.061,Z,w-.098,.014,.002,'台口')
        for s in rails:
            X=s*(w/2-.054)
            for i in range(n+1):
                Y=d*i/n;Z=height*i/n
                post(X,Y,Z,.019 if i%3 else .027,1.101,'亮钢',8)
                if fine and i<n:post(X,Y+run*.5,Z+rise*.6,.011,.859,'灰钢管',6)
            for h in [.303,.94,1.103]:stick((X,0,h),(X,d,height+h),.036 if h>1 else .017,'亮钢',10)
def tower(name,code,side,refit=False):
    wing,w,n,count,deg,lift=WINGS[code]
    if code=='C' and name=='圆窗梯厅 / 中排东翼':side=1
    t=find(name) if refit else reset_component(name,wing,(side*(w*.5+2.545),0,0),0)
    deep=name=='圆窗梯厅 / 北排'
    splayed=name in SPLAY
    if splayed:
        tx,ty=rot(-side*2.545,-3.46,-side*39)
        reparent(t,(side*w*.5-tx,-6.185-ty,0),-side*39)
        t['端部']='斜切山墙，折角圆窗与内廊转接。'
    t['楼梯']='双跑回转梯与半层平台。外廊与梯前平台标高一致。'
    if code=='E':
        t.name='横翼 | 红砖方窗楼梯间'
        t['屋面']='上行至三层屋面，出屋面梯间。';count+=1
    t['层数']=WINGS[code][3]
    compact=name=='圆窗梯厅 / 中排连廊'
    if compact:
        t.scale.x=.694
        t.location.x=-w/2-2.545*.694
        t.rotation_euler.z=pi
    F=FLOOR;H=.32+count*F
    with using(t,STAIRCOL):
        with batch(t.name+(' | 砖墙与方窗' if code=='E' else ' | 墙身与真实圆洞')):
            box(0,-1.337,-.123-lift,5.08,9.675,.231+lift,'tileGrey')
            for j in range(count):
                z=.32+F*j
                if code=='E':
                    hole=[(0,1.438,1.376,2.948)] if j<3 else []
                    courses(-2.541,2.541,-6.124,z,F,.251,hole,'面砖红')
                    if hole:
                        window(0,-6.164,z+1.376,1.438,1.572,2,'铝青',0,True,.071,.124)
                        channel(0,-6.301,1.816,z+1.201,1.924,.179,'象牙瓷',.184)
                    for s in [-1,1]:box(s*2.443,-6.163,z,.222,.271,F,'面砖红')
                elif deep:
                    # This floor continues into the separate square bay at the garden end.
                    for sg in (-1,1):box(2.321*sg,-6.071,z-.009,.362,.333,F+.009,'白墙砖')
                elif j==0 or j==count-1 or compact:
                    for s in [-1,1]:box(2.251*s,-6.103,z-.031,.444,.429,F+.078,'白墙砖')
                    if j:gallery_panel(0,-6.091,z,4.27,j,3)
                else:
                    round_hole(4.56,-6.284,z+F*.5,F,1.224,'面砖红','象牙瓷')
                    for s in [-1,1]:box(2.349*s,-6.085,z,.244,.454,F,'白墙砖')
                    box(0,-6.029,z+.71,1.30,.288,.142,'象牙瓷')
                    stick((0,-6.261,z+.383),(0,-6.313,z+.383),.137,'石墨',22)
                    for k in range(3):box(0,-6.318,z+.383+(k-1)*.061,.207,.016,.019,'灰钢管')
                    # The low inner sill carries a steel guard without closing the round opening.
                    rail(0,-5.941,z+.821,1.36,.254,.6,'亮钢',1)
                for s in [-1,1]:
                    with at(s*2.409,0,s*90):
                        lo,hi=(-5.882,3.207) if s==1 else (-3.207,5.882)
                        on_side=(side==s)
                        # The side next to the classroom is left open on the gallery side.
                        if not on_side:
                            if s==1:lo=-3.437
                            else:hi=3.437
                            box((lo+hi)/2,0,z,hi-lo,.242,F,'条砖淡')
                        elif deep:
                            # Single vertical stack of white framed windows on the long face.
                            mid=1.855
                            a=.235 if j==0 else .118
                            courses(-3.433,6.177,0,z,F,.334,[(mid,1.517,a,a+1.598)],'条砖淡')
                            window(mid,-.066,z+a,1.517,1.598,2,'铝青',0,True,.075)
                            channel(mid,-.208,2.014,z+a-.217,2.046,.203,'象牙瓷',.227)
                        else:
                            hole=[(-.162*s,1.491,1.028,2.706)]
                            if splayed:hole=[(-.162*s,1.491,1.028,2.706)]
                            if code in 'CE' and not compact and j==1:hole.append((-4.708*s,2.118,0.,3.21))
                            if code=='D' and s==1 and j<4:hole.append((-4.708*s,2.118,0.,3.21))
                            courses(lo,hi,0,z,F,.334 if not compact else .349,hole,'条砖淡')
                            window(-.162*s,-.061,z+1.028,1.491,1.678,2,'铝青',.304,True,.072)
                            if not compact:channel(-.162*s,-.173,1.841,z+.853,2.028,.192,'象牙瓷',.18)
                with at(0,3.305,180):
                    if code=='E':
                        east_balcony(j,z)
                    elif j==count-1:box(0,0,z,5.071,.214,F,'条砖淡')
                    else:
                        courses(-2.534,2.534,0,z,F,.211,[(0,3.173,1.823,3.749)],'条砖淡')
                        window(0,0,z+1.823,3.173,1.926,4,'ivory',.367,True,.064)
                for s in [-1,1]:
                    box(s*2.193,-3.247,z,.31,.398,F,'白墙砖')
                    post(2.589*s,3.074,z,.071,F,'ivory',7)
            if compact:
                # Horizontal louvres visible on the garden end of the stair tower.
                with at(2.552,-.415,90):
                    for q in [-1,1]:box(q*1.401,0,.194,.132,.201,H-.006,'象牙瓷')
                    for j in range(22):box(0,-.041,.916+j*.855,2.813,.321,.091,'象牙瓷')
                    box(0,.028,.372,2.794,.101,H-.367,'面砖红')
            box(0,-1.374,H-.201,5.238,9.868,.37,'教室白')
            box(0,-1.391,H+.149,5.505,10.099,.581,'面砖粉' if code in 'ABCDE' else '米色条砖')
            box(0,-1.391,H+.718,5.56,10.146,.277,'象牙瓷')
            box(0,-1.391,H+.991,5.327,9.985,.081,'油毡' if splayed and code!='D' else 'roof')
            if code=='E':
                cove(0,-1.391,H+.875,5.534,10.089,.432,.205,'面砖红')
                box(0,-1.391,H+1.071,5.043,9.544,.038,'油毡')
            if splayed:splay_wall(code,side,count,lift,H)
        with batch(t.name+' | 双跑梯、反梁与扶手'):
            for j in range(count):
                z=.32+j*F
                box(-side*.018 if splayed else 0,-4.524,z-.236,5.054 if splayed else 5.09,3.347,.201,'教室白')
                box(-side*.018 if splayed else 0,-4.524,z-.035,5.054 if splayed else 5.09,3.347,.035,'水磨石')
                if j:box(0,-2.979,z-.392,4.813,.264,.209,'教室白')
                if j==0:box(0,.215,z-.221,4.61,6.133,.221,'水磨石')
                rimlight(0,-4.383,z+F-.239,.174,'白灯')
                if j<count-1:
                    mid=z+F*.5
                    box(0,2.029,mid-.221,4.602,2.373,.186,'教室白')
                    box(0,2.029,mid-.035,4.602,2.373,.035,'水磨石')
                    box(0,.972,mid-.387,4.62,.261,.179,'教室白')
                    stair_run(-1.177,-2.851,z,2.127,3.694,F*.5,12,fine=True)
                    with at(1.177,.843,180):
                        stair_run(0,0,mid,2.127,3.694,F*.5,12,fine=True)
                    for k in [.305,.94,1.103]:
                        stick((-.166,.843,mid+k),(.166,.843,mid+k),.036 if k>1 else .018,'亮钢')
                if j==0:metal_rail((.147,-2.851),(2.214,-2.851),z)
                elif j==count-1:metal_rail((-2.224,-2.851),(-.142,-2.851),z)
                else:
                    for k in [.305,.94,1.103]:
                        stick((-.165,-2.851,z+k),(.165,-2.851,z+k),.036 if k>1 else .018,'亮钢')
                with at(-side*1.944,-3.337,0,z):
                    box(0,0,1.13,.421,.132,.467,'湖蓝')
                    typeset('%dF'%(j+1),0,-.069,1.366,.314,'象牙瓷',0,.213)
                    box(0,-.07,1.177,.322,.012,.011,'教室白')
            if not lift and code!='E':steps(0,-7.267,-.013,3.613,1.076,.331,2)
            if deep:west_stair_steps(lift)
        if deep:
            west_stair_bay(t,H,count)
        if deep and not refit:
            portal('圆窗与双跑梯',(-1.802,-4.706,9.548),(.35,-.766,9.769),19.1,.013)
        if code in 'BD' and side<0 and not refit:
            for j in range(1,count):
                floodlight('圆窗天光',(0,-4.777,.32+F*j+3.092),(0,-1.028,.32+F*j+1.343),52,2.6,1.7,(.86,.925,1))

def curved_stairs():
    # The local -Y sector must protrude into geographical east. It was mirrored in the exterior model.
    core=reset_component('层叠式弧形楼梯',SCHROOT,(49.85,36.815,.12),90)
    core['方向']='弧段向教学区局部 +X / 地理东侧突出；西侧为敞开的接驳平台。'
    core['复原依据']='在校生旋梯照片及模型委托人指正。扶手截面、半径及步数为估值。'
    F=FLOOR;R=4.608;r=2.089;N=26;L=5.022;D=2.095
    def pos(r,t,z=0):return (-r*cos(t*pi),-r*sin(t*pi),z+t*F)
    with using(core,STAIRCOL):
        with batch('东向旋梯 | 开放平台、片柱与顶板'):
            for k in [-1,1]:
                for X,Y,w,d in [(4.817,.298,.41,1.309),(1.807,.34,.49,.912),(4.79,1.926,.423,.336)]:
                    box(X*k,Y,-.165,w,d,20.236+(1.575 if Y<.4 else 0),'白墙砖')
                box(k*4.819,.298,21.642,.494,1.391,.119,'象牙瓷')
                box(k*1.807,.34,21.642,.571,1.01,.119,'象牙瓷')
                box(k*3.299,.326,20.983,2.847,.457,.439,'白墙砖')
            for j in range(5):
                z=.32+j*F
                box(0,D/2,z-.338,L*2,D,.293,'教室白')
                box(0,D/2,z-.045,L*2,D,.045,'灰磨石')
                for q in [-1,1]:
                    box(0,D/2+q*.856,z-.495,L*2,.346,.161,'教室白')
                    rimlight(q*2.037,.994,z+F-.342,.167,'白灯')
                for s in [-1,1]:metal_rail((s*(L-.052),.078),(s*(L-.052),D),z)
                metal_rail((-r+.061,.048),(r-.061,.048),z)
                if j==0:metal_rail((r,.055),(R,.055),z)
                if j==4:metal_rail((-R,.055),(-r,.055),z)
            box(0,1.032,19.288,2*L+.201,D+.137,.341,'教室白')
            box(0,1.033,19.629,2*L+.36,D+.254,.224,'panel')
            box(0,1.033,19.851,2*L+.187,D+.118,.082,'roof')
        for j in range(4):
            z=.32+j*F
            with batch('东向旋梯 | %d–%d 层 扇形踏步及梯板'%(j+1,j+2)):
                for i in range(N):
                    a=i/N;b=(i+1)/N;level=z+b*F
                    def sector(lo,hi,start=a,end=b):
                        return [pos(r,t)[:2] for r,t in [(lo,start),(hi,start),(hi,(start+end)*.5),(hi,end),(lo,end),(lo,(start+end)*.5)]]
                    pad(sector(r,R),level-.283,.244,'教室白')
                    pad(sector(r,R),level-.039,.039,'灰磨石')
                    pad(sector(r+.034,r+.252),level,.003,'赤花岗石')
                    for s in (.112,.19):
                        segment(pos(r+.269,a+s/N)[:2],pos(R-.078,a+s/N)[:2],level+.0004,.019,.002,'铝青')
                for i in range(N*3):
                    a=i/(N*3);b=(i+1)/(N*3)
                    vs=[pos(x,t,z-.296) for x,t in [(r,a),(R,a),(R,b),(r,b)]]
                    extrude(vs,[(x,y,h+.213) for x,y,h in vs],'教室白')
                for edge in (r,R):
                    ds=(-.027,.007) if edge==r else (-.013,.023)
                    for i in range(N*3):
                        a=i/(3*N);b=(i+1)/(3*N)
                        vs=[pos(x,t,z-.339) for x,t in [(edge+ds[0],a),(edge+ds[1],a),(edge+ds[1],b),(edge+ds[0],b)]]
                        extrude(vs,[(x,y,h+.391) for x,y,h in vs],'象牙瓷')
            with batch('东向旋梯 | %d–%d 层 双侧拉丝管扶手'%(j+1,j+2)):
                for rad in (r+.071,R-.071):
                    for i in range(N*2+1):
                        x,y,h=pos(rad,i/(2*N),z)
                        post(x,y,h,.023 if i%4 else .033,1.138,'亮钢',9)
                        if i%4==0:post(x,y,h+.094,.054,.084,'灰钢管',8)
                    for d,h in [(.017,.258),(.021,.917),(.041,1.134)]:
                        rod([pos(rad,i/(4*N),z+h) for i in range(4*N+1)],d,'亮钢',10)
    with using(SCHROOT,HALLCOL):
        portal('旋梯与外廊',(64.215,29.51,10.631),(48.892,36.19,10.933),19.863,-.009,9)
        portal('从平台上旋梯',(46.85,33.373,9.686),(52.818,34.172,10.141),20.72,-.038)
        portal('东侧弧形楼梯',(59.906,39.979,10.686),(48.909,36.31,10.327),14.154,.018)
    # Move the isolated planter originally inside the eastward arc, including its cedar.
    yard=find('内庭 | 树池、步道与坐凳')
    for v in yard.data.vertices:
        if abs(v.co.x-48.612)<1.06 and abs(v.co.y-15.815)<1.06:v.co.x+=6.55;v.co.y+=11.86
    for o in find(SCHROOT).children:
        if (o.location-Vector((48.612,15.815,.468))).length<.21:o.location+=Vector((6.55,11.86,0))



def open_walk(label,par,a,b,width,base=.44,levels=5,roof=True,cut=None,endcap=False,piers=True,canopy=False):
    X,Y,ang,L=between(a,b)
    root=reset_component(label,par,(X,Y,base),ang)
    root['连通层']=('一至四层' if levels==4 else '一至五层')
    root['形制']='敞廊；上方轻质弧顶' if canopy else '敞廊'
    cut=cut or {}
    with using(root,HALLCOL):
        with batch(label+' | 走道板与栏板'):
            for j in range(levels):
                z=j*FLOOR
                box(0,0,z-.293,L,width,.249,'教室白')
                box(0,0,z-.044,L,width,.044,'灰磨石')
                for s in [-1,1]:
                    for low,high in span_except(0,L,cut.get(s,())):
                        u=(low+high-L)/2
                        length=high-low
                        if length<.08:continue
                        with at(u,s*(width*.5-.094),180 if s==1 else 0):
                            box(0,0,z-.397,length,.26,.403,'面砖粉')
                            if j or base>.66:
                                if canopy and length>4.:
                                    box(0,0,z,length,.233,.829,'面砖粉')
                                    box(0,0,z+.829,length,.286,.086,'象牙瓷')
                                    rail(0,0,z+.913,length,.236,1.224,'亮钢',1)
                                else:
                                    num=max(1,round(length/4.86))
                                    for q in range(num):gallery_panel(((q+.5)/num-.5)*length,0,z,length/num,j,3 if j>=2 else 1)
                if endcap:metal_rail((L/2-.059,-width*.5+.121),(L/2-.059,width*.5-.121),z)
                if j+1<levels or roof:
                    for q in range(max(1,int(L/4))):
                        rimlight(L*((q+.5)/max(1,int(L/4))-.5),0,z+FLOOR-.294,.17,'白灯')
            if piers:
                n=max(1,ceil(L/5.74))
                for i in range(n+1):
                    along=.169+i/n*(L-.338);x=along-L/2
                    for s in [-1,1]:
                        if any(lo-.201<along<hi+.201 for lo,hi in cut.get(s,())):continue
                        h=(levels-1)*FLOOR+(FLOOR if roof else .907)
                        y=s*(width/2-.136)
                        box(x,y,-base+.037,.346,.374,h+base-.04,'白墙砖')
                        box(x,y,-base+.031,.398,.421,.617,'灰釉')
            if roof:
                z=levels*FLOOR
                box(0,0,z-.293,L,width+.277,.304,'教室白')
                box(0,0,z+.01,L,width+.334,.165,'象牙瓷')
                box(0,0,z+.175,L,width+.152,.067,'roof')
                if canopy:
                    # The satellite image identifies a blue-green roof, not a sealed glass box.
                    for i in range(14):
                        def q(t,u):return (u,width*.488*(2*t-1),z+.245+.767*(1-(2*t-1)**2))
                        p=i/14;e=(i+1)/14
                        quad([q(p,-L/2),q(p,L/2),q(e,L/2),q(e,-L/2)],'skyglass')
                    m=ceil(L/1.813)
                    for i in range(m+1):rod([q(j/14,L*(i/m-.5)) for j in range(15)],.046,'哑银',7)
        if label=='中排至北排':
            root['核对']='采光庭院远端桥，按实景四层栏板收头。楼层不通依据委托人反馈，年级对应以现场为准。'
            with using(SCHROOT,HALLCOL):
                portal('四层连廊与五层断口',(13.028,18.026,23.364),(44.338,18.592,12.727),30.713,.041)
            portal('连廊四层',(-L/2+.335,.566,13.189),(L/2+.889,-.312,12.955),22.189,.022)
    return root

def stairs_bc():
    root=reset_component('中排错层廊道',SCHROOT,(46.397,44.135,.44),0)
    root['形制']='两翼首层高差暂按院落台阶估计。'
    with using(root,HALLCOL):
        with batch('中排错层 | 两翼之间的短梯及平台'):
            for i in range(5):
                z=i*FLOOR
                stair_run(0,.047,z,2.068,2.581,HICOURT,9,'灰磨石','教室白',fine=True)
                box(0,.004,z-.215,2.062,.092,.215,'灰磨石')
                box(0,2.748,z+HICOURT-.231,2.062,.244,.231,'灰磨石')
                for s in [-1,1]:
                    with at(s*1.128,0,90,z):
                        front([(0,-.287),(2.863,HICOURT-.294),(2.863,HICOURT+.696),(0,.677)],0,.186,'条砖淡')
                        beam((0,0,.683),(2.863,0,HICOURT+.705),.224,.072,'象牙瓷')
            for s in [-1,1]:box(s*1.121,1.552,-.264,.246,.461,5*FLOOR+.667,'白墙砖')
            beam((-.956,0,5*FLOOR-.15),(-.956,2.862,5*FLOOR+HICOURT-.15),4.992,.252,'象牙瓷')
            beam((-.956,0,5*FLOOR+.011),(-.956,2.862,5*FLOOR+HICOURT+.011),4.868,.067,'油毡')
            for i in range(4):
                y=.184+.793*i
                box(-.956,y,5*FLOOR+.07+y*HICOURT/2.862,4.919,.076,.061,'哑银')
def teaching_walks():
    transverse_walk()
    junction()
    stairs_bc()
    open_walk('中排至北排',SCHROOT,(45.891,59.299),(45.891,70.171),5.346,base=fullbase('D'),levels=4,roof=True)
    # Narrow ends of the northern four-storey bridge close against the wall and stair tower.
    with using('中排至北排',HALLCOL):
        with batch('北庭连廊 | 屋面返边及透气格'):
            h=4*FLOOR+.241
            for s in [-1,1]:
                with at(0,s*2.503,180 if s>0 else 0):
                    for k in [-1,1]:gallery_panel(k*2.719,0,h,5.428,4,3)
            for k in [-1,1]:box(k*5.393,0,h,.173,5.259,1.066,'面砖粉')
    east_walk()
    admin_walk()

def short_rise(label,parent,near0,near1,far0,far1,levels=4):
    # Normal to the shallow stair landing points from the low side to the high side.
    root=reset_component(label,parent,(0,0,.44),0)
    a,b,_,w=between(near0,near1)
    c,d,_,W=between(far0,far1)
    u,v,angle,L=between((a,b),(c,d));rot_ang=angle-90
    def local(p):return rot(p[0]-a,p[1]-b,-rot_ang)
    def ordered(p,q):return sorted((local(p),local(q)))
    m,n=ordered(near0,near1);p,q=ordered(far0,far1)
    length=2.756;w0=min(w,W,2.461)*.462
    def pt(sign,y):return (sign*w0,y)
    start=(L-length)*.5;end=start+length
    with using(root,HALLCOL):
        with at(a,b,rot_ang):
            with batch(label+' | 错层步道'):
                for j in range(levels):
                    z=j*FLOOR
                    pad([m,n,pt(1,start),pt(-1,start)],z-.284,.284,'灰磨石')
                    stair_run(0,start,z,2*w0,length,HICOURT,9,fine=True)
                    pad([pt(-1,end),pt(1,end),q,p],z+HICOURT-.284,.284,'灰磨石')
                    for sg,r,t in [(-1,m,p),(1,n,q)]:
                        metal_rail(r,pt(sg,start),z)
                        metal_rail(pt(sg,end),t,z+HICOURT)
                for sg in (-1,1):
                    for y in [start,end]:
                        box(w0*sg,y,-.384,.227,.232,(levels-1)*FLOOR+(HICOURT if y==end else 0)+.384,'白墙砖')

def step_connections():
    short_rise('北廊',SCHROOT,(44.974,95.389),(47.863,95.389),(44.348,82.475),(47.318,82.475))
    x=22.12+55.67/2+5.09
    def world(u,v):
        a,b=rot(u,v,-39);return (20+a,86+b)
    g=find('综合楼 | 东翼')
    def gg(u):
        a,b=rot(u,-6.181,-91.94);return (g.location.x+a,g.location.y+b)
    short_rise('北楼转接',None,gg(9.911),gg(12.638),world(x,70.592),world(x,72.645))

def staircase():
    curved_stairs()
    for label,wing,side in [('圆窗梯厅 / 南排','A',-1),('圆窗梯厅 / 中排西翼','B',-1),('圆窗梯厅 / 中排连廊','C',1),
            ('圆窗梯厅 / 中排东翼','C',-1),('圆窗梯厅 / 北排','D',-1),('楼梯厅 / 北排东','D',1),
            ('圆窗梯厅 / 横翼','E',1),('楼梯厅 / 东北','F',-1)]:
        tower(label,wing,side)
    with using('综合楼 | 东翼',STAIRCOL):
        with assembly('梯厅 / 综合东翼') as e:NEXT['梯厅 / 综合东翼']=e
    tower('梯厅 / 综合东翼','G',1)
    teaching_walks()
    step_connections()
    # The previous world-axis planting bed cut into the skewed corridor at its acute corner.
    beds=find('教学组团 | 梯田花园、桂花树与绿篱')
    def trim_point(v):
        if 75.47<v.x<94.93 and 76.211<v.y<83.41:v.x=94.57+(v.x-94.57)*.782
    for p in beds.data.vertices:trim_point(p.co)
    for o in S.objects:
        if not o.parent and o.type=='MESH' and '共享枝叶' in o.data.name:trim_point(o.location)
    with using(SCHROOT,HALLCOL):
        portal('三层横翼与屋顶露台',(86.155,-26.742,20.481),(64.336,14.038,9.162),27.739,.036)
        portal('教学楼檐口高差',(90.187,6.291,55.472),(46.173,20.471,10.688),30.331,.017)


# ── 蓝顶敞廊。四层以上收弧顶，南北排五楼分别留在楼内。 ──
def transverse_walk():
    x=44.398
    y0,y1=6.174,31.795
    L=y1-y0;w=6.522
    ob=reset_component('南排至旋梯',SCHROOT,(x,(y0+y1)/2,.44),90)
    ob.name='南排至中排 | 蓝顶敞廊'
    ob['连通层']='一至四层，五层断开。底层拱券、二层浅色柱、三层红砖柱、四层轻弧顶。'
    ob['横幅']='按影像位置与校方公开育人理念排字，非当期逐字记录。'
    ob['方向']='位于南排东端和中排西翼东端之间，北端向东接旋梯平台。'
    with using(ob,HALLCOL):
        with batch('蓝顶连廊 | 四层横向楼板、柱脚及花窗'):
            for j in range(4):
                z=j*FLOOR
                box(0,0,z-.349,L,w,.307,'教室白')
                box(0,0,z-.042,L,w,.042,'灰磨石')
                if j<3:
                    for i in range(5):
                        x=(i-2)*L/5
                        box(x,0,z+FLOOR-.563,.381,w-.288,.228,'教室白')
                        rimlight(x+.964,0,z+FLOOR-.358,.175,'白灯')
                for s in [-1,1]:
                    with at(0,s*(w/2-.188),180 if s==1 else 0):
                        box(0,0,z-.456,L,.483,.459,'面砖粉' if j>1 else '白墙砖')
                        n=10 if j==2 else 5
                        for i in range(n):
                            b=L/n;xc=(i-n/2+.5)*b
                            if j==0:
                                arch(xc,0,2.784,b-.359,1.089,.485,.397,'面砖粉','象牙瓷')
                            else:
                                gallery_panel(xc,0,z,b,j,3 if j!=2 else 0)
                            if i<n-1:
                                u=xc+b/2
                                if j<3:
                                    box(u,0,z,.472 if j<2 else .394,.454,FLOOR-.349,'白墙砖' if j<2 else '面砖红')
                                    if j==0:box(u,0,-.413,.537,.541,.909,'灰釉')
                                    if j==1:
                                        box(u,0,z+3.041,.578,.598,.391,'象牙瓷')
                                        box(u,-.307,z+3.092,.289,.021,.287,'浅灰浆')
                                else:
                                    box(u,.028,z+.863,.081,.11,1.963,'铝青')
                                    box(u,0,z+.874,.193,.203,.173,'哑银')
                        if s>0 and j in (2,3):
                            wd=21.615
                            box(0,-.271,z-.204,wd,.06,.939,'横幅绸红')
                            for dz in [-.126,.651]:box(0,-.303,z+dz,wd-.18,.008,.017,'横幅绒金')
                            msg='高境界做人 高水平学习 高品位生活' if j==2 else '追慕崇高  追求卓越'
                            inscribe(msg,0,-.309,z+.271,.527,.599 if j==2 else 1.086,'横幅绒金',0)
                            for k in [-1,1]:stick((k*wd/2,-.272,z-.23),(k*wd/2,-.272,z+.751),.044,'象牙瓷')
            # Short end piers support the arc without interrupting the interior route.
            for s in [-1,1]:
                for x in [-L/2+.169,L/2-.169]:
                    box(x,s*(w/2-.191),-.413,.346,.386,3*FLOOR+3.124,'象牙瓷')
        with batch('蓝顶连廊 | 弧形雨棚与金属檩条'):
            z=3*FLOOR+2.635
            def q(x,t,d=0):return (x,(w+.124)*.5*t,z+.742*(1-t*t)+d)
            for i in range(26):
                t=i/13-1;t1=(i+1)/13-1
                mat='弧廊顶' if i not in [1,24] else '遮雨板'
                quad([q(-L/2,t),q(L/2,t),q(L/2,t1),q(-L/2,t1)],mat)
            for t in [-1,-.65,0,.65,1]:
                beam(q(-L/2,t,-.057),q(L/2,t,-.057),.068,.095,'铝青' if t else '哑银')
            for i in range(11):
                x=L*(i/10-.5)
                rod([q(x,j/13-1,-.017) for j in range(27)],.047,'哑银',8)
                if i%2==0:
                    beam(q(x,-.947,-.098),q(x,.947,-.098),.077,.082,'哑银')
                    for j in [-.67,0,.67]:post(x,(w+.124)*.5*j,z-.019,.021,.735*(1-j*j),'哑银',8)
            for s in [-1,1]:
                box(0,s*(w+.07)*.5,z-.073,L,.185,.147,'光带青')
                box(0,s*(w+.07)*.5,z+.063,L,.202,.044,'亮钢')
                for u in [-L*.48,L*.48]:
                    post(u,s*(w*.5+.032),-.334,.077,z+.364,'象牙瓷',10)
def school_xy(x,y):
    a,b=rot(x,y,-39);return a+20,b+86
def junction():
    # The faceted tower on the south teaching row belongs to the A/E turn.
    ob=reset_component('旋梯至中排',SCHROOT,(44.395,0,.12),0)
    ob.name='南排 | 转角塔楼'
    ob['层数']=5;ob['形制']='转角竖向玻璃窗、红色竖幅、屋顶小机房及水箱构架。'
    o=reset_component('连廊 / 横翼西端',ob,(0,0,0),0)
    o['连通层']='横翼三层及屋顶露台直接接南排端厅。通往行政楼的另设二层架空走廊。'
    def g(p):
        a,b=rot(p[0]-20,p[1]-86,39)
        return a-44.395,b
    a=(-3.465,-6.187);b=(-2.669,-6.187);c=(-2.669,-8.758);d=(2.684,-8.758)
    e=(2.684,-6.187);f=g((54.978,49.713));h=g((62.29,49.713));i=g((62.29,62.043))
    k=(3.266,6.182);m=(-3.465,6.182)
    outline=[a,b,c,d,e,f,h,i,k,m]
    sym=ccw(outline)
    frame=FLOOR*5+.32
    with using(ob,HALLCOL):
        with batch('南排端厅 | 折角层板、门前玻璃及塔楼'):
            pad(sym,-.141,.231,'tileGrey')
            for j in range(5):
                z=.32+FLOOR*j
                pad(sym,z-.263,.223,'教室白')
                pad(sym,z-.04,.04,'水磨石')
                for p,q in [(a,b),(b,c),(d,e),(e,f),(i,k)]:
                    segment(p,q,z,.252,FLOOR-.246,'条砖淡')
                for side in [-1,1]:
                    box(2.276*side,-8.761,z,.802,.487,FLOOR,'条砖淡')
                    box(2.276*side,-9.022,z,.73,.091,FLOOR,'面砖红')
                    box(2.69*side,-8.749,z,.185,.637,FLOOR,'象牙瓷')
                if j:
                    box(0,-8.726,z,3.994,.291,.528,'米色条砖')
                    box(0,-8.708,z+3.286,3.986,.278,.479,'条砖淡')
                    window(0,-8.742,z+.526,3.819,2.769,4,'铝青',.59,True,.076,.165,mid=.684,tint='蓝绿玻璃')
                else:
                    for side in [-1,1]:window(1.564*side,-8.709,z,.734,3.011,1,'铝青',.64,False,.077,.183)
                    box(0,-8.726,z+2.93,2.412,.198,.589,'铝青')
                    box(0,-8.692,z+3.351,4.181,.334,.509,'条砖淡')
                    box(0,-9.712,z+3.119,5.945,2.187,.118,'光带青')
                    for t in [-2,-1,0,1,2]:
                        beam((t*1.365,-9.001,z+3.797),(t*1.365,-10.616,z+3.226),.066,.074,'哑银')
                    steps(0,-10.027,-.026,4.178,1.152,.345,2)
                for u,v in [(-.461,-4.903),(.563,2.466),(5.718,-.413)]:rimlight(u,v,z+FLOOR-.273,.194,'白灯')
                if j==4:
                    with at(-.132,6.074,180):
                        courses(-3.409,3.342,0,z,FLOOR-.259,.237,[(0,4.332,.911,2.998)],'条砖淡')
                        window(0,0,z+.911,4.331,2.087,5,'铝青',.53,True,.073,.142)
                else:
                    for x in [-3.308,3.134]:box(x,6.048,z,.342,.349,FLOOR-.247,'象牙瓷')
                # The oblique east corner faces the lower flat terrace.
                with at(*g((62.217,55.879)),129):
                    if j<4:
                        box(1.263,0,z,9.7,.166,FLOOR-.252,'教室白' if j<3 else '条砖淡')
                        box(-4.814,0,z+3.105,2.572,.196,.528,'象牙瓷')
                    else:
                        slots=[(-3.821,2.021,.874,2.837),(.638,3.942,.871,2.998)]
                        courses(-6.168,6.159,0,z,FLOOR-.258,.208,slots,'条砖淡')
                        for X,ww,lo,hi in slots:window(X,-.006,z+lo,ww,hi-lo,3,'铝青',.471)
            pad(sym,frame-.253,.473,'教室白')
            pad(sym,frame+.221,.093,'油毡')
            for p,q in zip(outline,outline[1:]+outline[:1]):
                if p==m:continue
                segment(p,q,frame-.164,.346,1.063,'条砖淡');segment(p,q,frame+.898,.414,.222,'象牙瓷')
            for x in [-2.296,2.296]:
                box(x,-9.1,3.724,.678,.044,15.532,'横幅绸红')
                inscribe('追慕崇高' if x<0 else '追求卓越',x,-9.126,11.487,.511,.957,'横幅绒金',1,True)
            for y in [-7.259,-2.372,2.515]:
                for x in [-2.381,2.381]:box(x,y,frame+.234,.397,.432,3.048,'条砖淡')
                box(0,y,frame+3.167,5.176,.439,.368,'条砖淡')
            for x in [-2.381,2.381]:box(x,-2.372,frame+3.167,.397,10.212,.368,'条砖淡')
            box(0,-7.259,frame+3.532,5.261,.573,.107,'象牙瓷')
            box(0,-7.26,frame+.719,3.816,.293,2.539,'天井瓷')
            for r in range(2):
                beam((0,-7.433,frame+1.01+r*1.812),(.907,-7.433,frame+1.916),.178,.19,'灰钢管')
                beam((0,-7.433,frame+1.01+r*1.812),(-.907,-7.433,frame+1.916),.178,.19,'灰钢管')
            stamp('水箱',water_tank,'南排 | 构架内的蓝色水箱',0,.581,frame+.321)
            box(-6.714,.386,frame+.311,6.247,6.561,2.716,'条砖淡')
            box(-6.714,.386,frame+3.027,6.441,6.761,.137,'象牙瓷')
            box(-6.714,.386,frame+3.164,6.223,6.495,.058,'warmroof')
            for s in [-1,1]:
                roof_unit(-6.854,.429+s*1.273,frame+3.225,1.437,.928,.741)
        for j in range(5):
            z=.32+FLOOR*j
            floodlight('端厅 | 顶灯',(-.413,1.023,z+3.367),(0,0,z+.36),106,2.693,1.938)
    with using(o,HALLCOL):
        with batch('横翼西端 | 竖窗与行政楼接驳口'):
            with at(*g((54.978,49.794)),39):
                for j in range(5):
                    z=.32+j*FLOOR
                    openings=[(1.796,3.118,0,3.119)] if j==1 else [(1.789,2.547,.912,2.973)]
                    openings.append((5.335,1.663,.974,2.931))
                    courses(.012,7.312,0,z,FLOOR-.224,.241,openings,'条砖淡')
                    for x,w,l,h in openings:
                        if l:
                            window(x,-.038,z+l,w,h-l,3 if w>2 else 2,'铝青',.528)
                            channel(x,-.159,w+.278,z+l-.138,h-l+.276,.152,'象牙瓷',.145)
                    box(3.648,0,z+3.473,7.332,.366,.219,'象牙瓷')
                    if j in (1,2,3):finned_unit(4.114,-.128,z+.182,.922)



# ── 教学横翼东西两端的二层架空廊，地面一层通车。 ──
def high_side(lo,hi,y,sign,tint='条砖淡',count=3,rounds=False):
    # z=0 here is the second-floor walking surface. Solid parapets and apertures, no glass.
    h=FLOOR;L=hi-lo
    with at((lo+hi)/2,y,180 if sign>0 else 0):
        b=L/count
        box(0,0,-.492,L,.419,.501,'面砖粉' if rounds else tint)
        for j in range(count):
            x=(j+.5-count/2)*b
            if rounds and j==(0 if sign>0 else count-1) and b>3:
                with at(x,0):
                    round_hole(b,-.152,(h-.263)/2,h-.263,1.215,'面砖红','象牙瓷')
                    rail(0,.202,.579,1.807,.5,.87,'亮钢',1)
            else:
                courses(x-b/2,x+b/2,0,0,h-.275,.239,[(x,b-.497,1.105,3.138)],tint)
                box(x,0,1.099,b-.351,.295,.099,'象牙瓷')
                box(x,0,3.081,b-.349,.318,.073,'象牙瓷')
        for j in range(count+1):
            x=(j-count/2)*(L-.279)/count
            box(x,0,-4.268,.401,.404,4.192,'梯厅砖')
            box(x,0,-4.271,.473,.478,.482,'灰釉')
            box(x,0,-.677,.486,.526,.337,'象牙瓷')
            if j<count and rounds:
                arch(x+(L-.279)/count/2,0,-.992,(L-.279)/count-.307,.617,.367,.302,'条砖淡','象牙瓷')
        box(0,0,h-.277,L,.412,.766,'面砖粉' if rounds else tint)
        box(0,0,h+.486,L,.468,.087,'象牙瓷')
def aerial_slab(a,b,y0,y1):
    L=b-a;w=y1-y0;x=(a+b)/2;y=(y0+y1)/2
    box(x,y,-.317,L,w,.275,'教室白');box(x,y,-.042,L,w,.042,'防滑地砖')
    box(x,y,FLOOR-.282,L,w,.258,'教室白');box(x,y,FLOOR-.024,L,w,.061,'桥顶灰')
    n=max(1,round(L/4.385))
    for j in range(n):rimlight(a+L*(j+.5)/n,y,FLOOR-.303,.172,'白灯')
def admin_walk():
    base=.44+FLOOR
    o1=reset_component('连廊 / 行政楼转折',None,(0,0,base),0)
    o2=reset_component('连廊 / 行政楼北端',None,(0,0,base),0)
    for o in (o1,o2):o['连通层']='单层架空廊，接二层。只建行政楼外部。'
    with using(o1,HALLCOL):
        with batch('行政楼外廊 | 圆窗弯角与架空通廊'):
            aerial_slab(40.481,58.493,31.051,34.443)
            high_side(40.481,58.493,31.211,-1,'条砖淡',5,True)
            high_side(40.481,55.029,34.289,1,'条砖淡',4,True)
            with at(58.331,31.111,90):
                high_side(0,3.332,0,-1,'条砖淡',1,True)
            # Keep the original opaque office envelope. Guard at its exterior only.
            metal_rail((40.586,31.305),(40.586,34.173),0)
    with using(o2,HALLCOL):
        with at(58.493,34.443,90):
            with batch('行政楼外廊 | 侧边透空方洞与压顶'):
                aerial_slab(0,15.276,0,3.464)
                high_side(0,15.276,.159,-1,'条砖淡',4,False)
                high_side(0,15.276,3.321,1,'条砖淡',4,False)

def east_walk():
    base=.44+FLOOR
    o=reset_component('连廊 / 横翼东端',None,(0,0,base),0)
    o['连通层']='二层。上有浅色平顶，下层通车。'
    t=reset_component('连廊 / 东端转角',None,(118.341,52.861,base),0)
    t['连通层']='二层。向北折返接中排东翼斜梯厅，错层阶数推定。'
    with using(o,HALLCOL):
        with batch('横翼东端 | 架空廊、平顶与方洞'):
            aerial_slab(101.973,120.197,49.433,52.861)
            high_side(101.973,120.197,49.537,-1,'白墙砖',5,False)
            high_side(101.973,116.477,52.726,1,'条砖淡',4,False)
            with at(120.04,49.51,90):
                high_side(0,3.362,0,-1,'白墙砖',1,False)
    with using(t,HALLCOL):
        with batch('东端转角 | 斜接楼梯间与短梯'):
            w=3.726;h=HICOURT;v=2.672;run=2.694;u=v+run
            left=(-w/2,8.209);right=(w/2,8.999)
            box(0,v/2,-.31,w,v,.31,'防滑地砖')
            stair_run(0,v,0,3.118,run,h,9,fine=True)
            pad([(-w/2,u),(w/2,u),right,left],h-.299,.299,'防滑地砖')
            for s,p in [(-1,left),(1,right)]:
                x=s*1.713
                for y in [.144,2.546,u+.121,p[1]-.178]:
                    low=h if y>u else 0
                    box(x,y,-4.273,.304,.323,4.273+low+FLOOR-.27,'白墙砖')
                    box(x,y,-4.273,.424,.439,.562,'灰釉')
                for y0,y1,z in [(0,v,0),(u,p[1],h)]:
                    y=(y0+y1)*.5;d=y1-y0
                    box(x,y,z-.441,.278,d,1.475,'条砖淡')
                    box(x,y,z+1.029,.298,d,.095,'象牙瓷')
                    box(x,y,z+FLOOR-.428,.369,d,.905,'条砖淡')
                    box(x,y,z+FLOOR+.472,.393,d,.101,'象牙瓷')
                with at(x,v,90):
                    front([(0,-.457),(run,h-.457),(run,h+1.063),(0,1.063)],0,.257,'条砖淡')
                    beam((0,0,1.083),(run,0,h+1.083),.292,.08,'象牙瓷')
                    front([(0,FLOOR-.428),(run,FLOOR+h-.428),(run,FLOOR+h+.477),(0,FLOOR+.477)],0,.361,'条砖淡')
                    beam((0,0,FLOOR+.529),(run,0,FLOOR+h+.529),.389,.103,'象牙瓷')
            box(0,v/2,FLOOR-.261,w,v,.283,'桥顶灰')
            beam((0,v,FLOOR-.115),(0,u,h+FLOOR-.115),w,.278,'桥顶灰')
            pad([(-w/2,u),(w/2,u),right,left],h+FLOOR-.266,.29,'桥顶灰')



# ── 掠过北门看教学区时，同一镜头里可见两种不同的屋顶。 ──
def lab_galleries(code,w,n,levels):
    label=WINGS[code][0]
    with batch(label+' | 米白外墙与水平窗带'):
        for level in range(levels):
            z=.32+FLOOR*level
            cuts=through_open(code,level)
            if code=='G':cuts=cuts+[(-w/2,-15.51)]
            if level==0:
                cuts=cuts+([(w*(.5/n-.5)-1.255,w*(.5/n-.5)+1.255)] if code=='F' else [(w*(.5-.5/n)-1.255,w*(.5-.5/n)+1.255)])
            box(0,-6.101,z-.405,w+.122,.457,.418,'米色条砖')
            box(0,-6.146,z-.416,w+.148,.482,.087,'象牙瓷')
            for a,b in span_except(-w*.5,w*.5,cuts):
                if b-a<.2:continue
                m=max(1,round((b-a)/(w/n)))
                e=(b-a)/m
                for j in range(m):
                    xx=a+(j+.5)*e
                    size=e-.576
                    if size<1.17:box(xx,-6.034,z,e,.221,FLOOR-.242,'米色条砖');continue
                    spans=[(xx,size,.971,3.005)]
                    courses(xx-e/2,xx+e/2,-6.077,z,FLOOR-.228,.235,spans,'米色条砖')
                    window(xx,-6.054,z+.971,size,2.034,max(2,round(size/.991)),'ivory',.528,True,.088,.138,mid=.292)
                    box(xx,-6.273,z+2.966,size+.501,.451,.156,'柱头')
                    box(xx,-6.192,z+.682,e,.249,.106,'墙砖粉')
            for a,b in cuts:
                box((a+b)/2,-6.118,z+3.061,b-a,.292,.625,'米色条砖')
            for i in range(n):
                rimlight(w*((i+.5)/n-.5),-4.757,z+FLOOR-.239,.173,'白灯')
def lab_roof(code,w,H):
    box(0,-.067,H+.237,w-.314,11.929,.082,'warmroof')
    for x in range(-15,16,3):box(x,0,H+.318,.046,11.812,.014,'grout')
    for y in (-3.52,.083,3.682):box(.024,y,H+.317,w-.444,.042,.016,'grout')
    for y in [-5.484,5.318]:
        box(.014,y,H+.319,w-.665,.195,.051,'深线脚')
    if code=='G':
        box(10.387,1.011,H+.312,8.14,5.478,2.14,'米色条砖')
        box(10.387,1.011,H+2.452,8.427,5.636,.18,'象牙瓷')
        for x in [8.,10.41,12.824]:shutter(x,-1.757,H+.738,1.778,1.257)
        for x in [-9.,-3.444,2.12]:
            for k in [-1,1]:box(x-2.39*k,-4.774,H+.307,.384,.409,1.913,'米色条砖')
            box(x,-4.774,H+2.219,5.612,.445,.237,'象牙瓷')
            for i in range(5):box(x+(i-2)*1.088,-4.441,H+2.412,.144,1.752,.139,'象牙瓷')
    else:
        box(-13.604,1.107,H+.316,5.328,5.841,1.781,'米色条砖')
        box(-13.604,1.107,H+2.088,5.571,6.08,.213,'象牙瓷')
        for i in range(4):roof_unit(-7.801+i*3,4.039,H+.317,1.684,1.445,.747)
        with at(0,0,0,H+.31):
            for k in range(7):box(4.832-k*1.658,2.433,.052,.206,.866,.261,'浅灰浆')
            for y in [2.129,2.582]:stick((-6.547,y,.378),(7.862,y,.378),.069,'哑银',10)

def slit_roof():
    # The separate, pale slit dome sits near the turn in the northeast roofline.
    # Cylinder, rotation track, two hemispheres and a closed shutter are individual parts.
    with using('综合楼 | 北翼','04a  教学楼群'):
        with assembly('东北综合楼 | 白色开缝穹顶',11.733,.629,-19,.32+6*FLOOR+.317) as ob:
            ob['依据']='2022 年远景同时出现两处圆顶。屋顶的具体落点和半径按多角度影像估算。'
            with batch('穹顶 | 圆筒、环轨、检修门'):
                spin(0,0,0,[(4.047,0),(4.043,.229),(3.164,.259),(3.168,2.009),(3.783,2.062),(3.788,2.261)],'米色条砖',60)
                for i in range(8):
                    with at(0,0,45*i):
                        box(0,-3.143,.758,.811,.103,.912,'铝青')
                        channel(0,-3.211,.873,.705,.999,.133,'象牙瓷',.071)
                        box(0,-3.22,.842,.046,.063,.799,'哑银')
                post(0,0,2.254,3.835,.163,'灰钢管',64)
                post(0,0,2.414,3.725,.138,'象牙瓷',64)
                post(0,0,2.541,3.664,.21,'石墨',64)
                for k in range(24):
                    with at(0,0,k*15):box(0,-3.668,2.515,.256,.17,.175,'哑银')
            with batch('穹顶 | 通长开缝与弧形滑盖'):
                r=3.749;z=2.701
                def pos(a,t,rr=0):return ((r+rr)*sin(a),-(r+rr)*cos(a)*cos(t),z+(r+rr)*cos(a)*sin(t))
                w=.180
                for lo,hi,key,off,n in [(-pi*.5+.002,-w,'天井瓷',0.,25),(w,pi*.5-.002,'天井瓷',0.,25),(-w,w,'象牙瓷',.132,6)]:
                    rows=[[pos(lo+(hi-lo)*i/n,pi*j/48,off) for j in range(49)] for i in range(n+1)]
                    strip_mesh(rows,key,True,False,True)
                    if off==0:
                        for j in [6,12,18,24,30,36,42]:
                            rod([pos(lo+(hi-lo)*i/n,pi*j/48,off+.004) for i in range(n+1)],.011,'哑银',6)
                for s in [-1,1]:
                    rows=[[pos(s*w,pi*j/48,off) for j in range(49)] for off in (0,.138)]
                    strip_mesh(rows,'灰钢管',True,False,s==1)
                    rod([pos(s*w,pi*j/48,.153) for j in range(49)],.053,'象牙瓷',9)
                    rod([pos(s*(w+.024),pi*j/48,.033) for j in range(49)],.05,'灰钢管',8)
                for t in [0,pi]:
                    rod([pos(-w+i*2*w/9,t,.149) for i in range(10)],.057,'哑银')
                post(0,0,z-.056,r+.049,.121,'天井瓷',68)

def lab_corner():
    # The gallery continues around the turn. Its two sides meet rather than ending in open air.
    f=find('综合楼 | 北翼');g=find('综合楼 | 东翼')
    def edge(ob,x,y):
        u,v=rot(x,y,degrees(ob.rotation_euler.z))
        return (ob.location.x+u,ob.location.y+v)
    A=edge(f,18.41,-6.17);B=edge(g,-18.965,-6.17);C=edge(g,-18.965,6.168)
    D=(134.163,136.859);E=(128.364,142.785);M=edge(f,18.41,6.168)
    A2=edge(f,20.85,-6.17);B2=edge(g,-15.51,-6.17)
    poly=[A,A2,B2,B,C,D,E,M]
    with using('东北角 · 教学综合体','04a  教学楼群'):
        with assembly('综合楼 | 折角过厅',0,0,0,.44) as ob:
            ob['说明']='依据综合楼折线轮廓推定。端部空间只设过厅。'
            with batch('综合楼 | 转角台基、落地窗与压顶'):
                pad(poly,-.481,.219,'灰釉')
                for level in range(6):
                    z=level*FLOOR
                    pad(poly,z-.272,.235,'教室白');pad(poly,z-.037,.037,'防滑地砖')
                    for a,b in [(A,A2),(A2,B2),(C,D),(D,E),(E,M)]:
                        frame,w=align_edge(a,b)
                        with frame:
                            slots=[(0,w-.847,.976,2.973)] if w>2.113 else []
                            courses(-w/2-.055,w/2+.057,0,z,FLOOR-.253,.248,slots,'米色条砖')
                            if slots:window(0,-.04,z+.976,w-.847,1.997,max(2,ceil((w-.847)/1.199)),'ivory',.474,True,.078)
                            box(0,0,z-.287,w+.08,.355,.286,'米色条砖')
                            box(0,0,z-.356,w+.103,.431,.075,'象牙瓷')
                    rimlight(124.591,135.836,z+3.577,.257,'白灯')
                    rimlight(128.911,137.618,z+3.577,.241,'白灯')
                z=FLOOR*6
                pad(poly,z-.295,.478,'教室白');pad(poly,z+.183,.127,'warmroof')
                for a,b in [(A,A2),(A2,B2),(C,D),(D,E),(E,M)]:
                    segment(a,b,z+.299,.241,.715,'米色条砖')
                    segment(a,b,z+1.012,.318,.144,'象牙瓷')
def aerial_corrections():
    lab_corner()
    slit_roof()
    with using('北楼 | 主楼','08a  北门柱廊楼') as block:
        block['球顶位置']='临广茂路一侧退台屋面，偏东。与东北综合楼的白色开缝穹顶分开。'
        for o in block.children:
            if o.name.startswith('北门球顶 |'):
                for v in o.data.vertices:
                    v.co=Vector((5.357,2.934,21.573))+(v.co-Vector((6.2,3.842,21.573)))*1.136
                o.data.update()
        with batch('北门楼 | 南向露台沿边和屋面墩座'):
            for y in [-7.838,-3.998]:
                box(0,y,18.554,42.593,.174,.044,'深线脚')
            for x in [-18.524,-9.264,-.042,9.253,18.532]:
                for y in [-6.46,-5.226]:box(x,y,18.551,.324,.251,.327,'米色条砖')


# ── 地下层：把庭院顶板和教学楼下方的原场地剖开。尺寸仅用于视觉复原。 ──
GARCOL='04f  教学楼地下停车场'
CARCOL='04g  停放车辆'
GK=-3.34
LIGHTS_U=(10.82,29.52)
GX0,GX1=-1.06,41.399
VOID=[(X-1.932,X+1.932,55.118,58.982) for X in LIGHTS_U]+[(39.497,41.255,50.37,61.187)]
def cut_xy(label,rects,z0=-4.132,z1=1.15,world_axis=False,required=True):
    """Clip the open horizontal part of each island in the original mesh.
    The side faces of the cutout are separate retaining walls. All coordinates here
    use the rotated teaching grid. Original uncut faces and their indices are retained.
    """
    ob=find(label) if type(label)==str else label;mesh=ob.data
    to_grid=ob.matrix_world.copy() if world_axis else find(SCHROOT).matrix_world.inverted() @ ob.matrix_world
    mback=to_grid.inverted()
    # Work on the original triangles of intersecting n-gons only.
    orig=np.empty(len(mesh.vertices)*3,dtype=np.float32);mesh.vertices.foreach_get('co',orig)
    grid=orig.reshape(-1,3) @ np.array(to_grid.to_3x3()).T+np.array(to_grid.translation)
    bm=bmesh.new();bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table();bm.faces.ensure_lookup_table()
    def intersects(poly,rect):
        u,v,w=zip(*poly);a,b,c,d=rect
        return max(w)>z0 and min(w)<z1 and min(u)<b-1e-5 and max(u)>a+1e-5 and min(v)<d-1e-5 and max(v)>c+1e-5
    def split(poly,axis,pos,sign):
        done=[];rest=[]
        for p,q in zip(poly,poly[1:]+poly[:1]):
            a=(p[axis]-pos)*sign;b=(q[axis]-pos)*sign
            if a>=-1e-7:rest.append(p)
            if a<=1e-7:done.append(p)
            if (a>1e-7 and b<-1e-7) or (a<-1e-7 and b>1e-7):
                cross=p+(q-p)*(a/(a-b))
                done.append(cross);rest.append(cross)
        return done,rest
    def diff(poly,rect):
        if not intersects(poly,rect):return [poly]
        out=[]
        for i,(v,sg) in enumerate(zip(rect,[1,-1,1,-1])):
            piece,poly=split(poly,i//2,v,sg)
            if len(piece)>2:out.append(piece)
            if len(poly)<3:break
        return out
    triangles={};mesh.calc_loop_triangles()
    for t in mesh.loop_triangles:
        triangles.setdefault(t.polygon_index,[]).append(tuple(t.vertices))
    ndead=[];new=[];cache={}
    for i,f in enumerate(mesh.polygons):
        if not any(intersects([grid[t] for t in f.vertices],r) for r in rects):continue
        ndead.append(bm.faces[i])
        keys=triangles[i] if len(f.vertices)>4 else [tuple(f.vertices)]
        bits=[[grid[t] for t in tri] for tri in keys]
        for r in rects:bits=[p for tri in bits for p in diff(tri,r)]
        for t in f.vertices:cache[tuple(np.round(grid[t],6))]=bm.verts[t]
        for p in bits:new.append((p,f.material_index,f.use_smooth))
    count=len(ndead)
    bmesh.ops.delete(bm,geom=ndead,context='FACES_ONLY')
    for poly,idx,sm in new:
        vv=[]
        for p in poly:
            key=tuple(np.round(p,6))
            if key not in cache:cache[key]=bm.verts.new(mback @ Vector(p))
            if cache[key] not in vv:vv.append(cache[key])
        if len(vv)<3:continue
        try:q=bm.faces.new(vv)
        except ValueError:continue
        q.material_index=idx;q.smooth=sm
        if q.calc_area()<2e-8 or ((world_axis or not required) and min(e.calc_length() for e in q.edges)<.000018):bm.faces.remove(q)
    bmesh.ops.delete(bm,geom=[e for e in bm.edges if not e.link_faces],context='EDGES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_edges],context='VERTS')
    bm.normal_update();bm.to_mesh(mesh);mesh.update();bm.free()
    log('开孔 / '+ob.name+'，裁切 %d 面'%count)
    if required:assert count>0
def slab_cuts(x0,x1,y0,y1,z,d,mat,holes):
    yy=sorted(set([y0,y1]+[y for _,_,a,b in holes for y in (a,b) if y0<y<y1]))
    for u,v in zip(yy,yy[1:]):
        cuts=[(a,b) for a,b,c,h in holes if c<(u+v)/2<h]
        for a,b in span_except(x0,x1,cuts):
            box((a+b)/2,(u+v)/2,z,b-a,v-u,d,mat)
def skylight(x,y,z):
    # Transparent triangular panes, no cap, no floor across the well.
    with at(x,y,0,z):
        with batch('采光井 | 反梁、花岗石边框与不锈钢压条'):
            cove(0,0,-1.02,4.36,4.36,1.997,.256,'白墙砖')
            cove(0,0,.928,4.561,4.561,.146,.353,'ledge')
            cove(0,0,1.012,4.269,4.269,.139,.179,'铝青')
            a=2.064;h=1.397
            for k in range(4):
                with at(0,0,k*90):
                    stick((-a,-a,1.119),(0,0,1.119+h),.049,'灰钢管',9)
                    stick((-a,-a,1.126),(a,-a,1.126),.047,'哑银',9)
                    for j in range(-2,3):
                        t=abs(j)/3
                        stick((j*a/3,-a,1.128),(j*a/3,-a*t,1.128+h*(1-t)),.027,'哑银',7)
                    for j in range(1,3):
                        u=a*(1-j/3.)
                        stick((-u,-u,1.128+h*j/3),(u,-u,1.128+h*j/3),.024,'哑银',7)
            post(0,0,2.478,.091,.161,'哑银',12)
            post(0,0,2.636,.124,.127,'亮钢',4,.021)
        with batch('采光井 | 四坡透光玻璃') as g:
            for k in range(4):
                with at(0,0,k*90):
                    B.put([(-a,-a,1.11),(a,-a,1.11),(0,0,1.11+h)],[(0,1,2)],'蓝绿玻璃')
        g.ob.display_type='WIRE'

def excavate():
    court=find('采光庭院')
    # Raise the garden to the teaching plinth. The freestanding retaining face is on the lower side.
    court.location.z=1.879
    railob=find('采光庭院 | 石质栏板、镂空回纹与压顶')
    railob.location.y-=20.237
    # The diagonal guard is open above the coping in the reverse photograph.
    for v in railob.data.vertices:
        z=v.co.z
        if z<=.861:v.co.z=.006+(z-.019)*.131
        else:v.co.z=.1163+(z-.861)*1.116
    bpy.context.view_layer.update()
    # The inset rectangle is paved flush as part of the west court.
    hole=[(GX0,GX1,31.74,80.943),(-13.285,GX0,53.843,60.117)]
    for label in ['沙盘 | 分层基座与金属细边','校地 | 街区边界','校内道路 | 主轴、转角和侧巷']:
        cut_xy(label,hole)
    light_garden(court)
    pool=find('内庭 | 树池、步道与坐凳')
    for v in pool.data.vertices:
        if abs(v.co.x-38)<1.05 and abs(v.co.y-66.988)<1.04:v.co.z+=1.872
        if abs(v.co.x+.47)<1.046 and abs(v.co.y-56.89)<1.044:
            v.co.x-=14.32;v.co.y+=6.89
    for o in find(SCHROOT).children:
        if abs(o.location.x-38)<.25 and abs(o.location.y-66.988)<.25:o.location.z+=1.872
        if abs(o.location.x+.47)<.25 and abs(o.location.y-56.89)<.25:o.location+=Vector((-14.32,6.89,0))
    with using(SCHROOT,COURTCOL):
        for x in LIGHTS_U:skylight(x,57.05,1.811)
        with batch('顶板花园 | 侧向窗带、外阶与入口台阶'):
            for y,streetface in [(46.85,True),(67.25,False)]:
                if streetface:
                    slots=[((i-4.5)*4.114+20.17,2.682,.32,.957) for i in range(10)]
                    courses(GX0,GX1,y+.08,-.121,1.76,.218,slots,'梯厅砖')
                    for x,w,a,b in slots:window(x,y+.066,a-.121,w,b-a,3,'铝青',0,True,.039,.123)
            box(20.17,68.719,1.517,42.46,2.943,.392,'梯厅砖')
            box(20.17,68.719,1.906,42.46,2.943,.044,'防滑地砖')
            # The west stair follows the oblique end wall. An adjacent narrow stair reaches the garden itself.
            west=[(-4.026,68.013),(-2.951,68.891),(-1.059,67.25),(-1.059,70.187),(-2.54,70.187)]
            pad(west,.051,1.855,'梯厅砖');pad(west,1.906,.044,'防滑地砖')
            # Garden retaining walls stop at the stair and at the wing landings.
            with at(GX0+.104,57.05,-90):
                courses(-10.2,10.2,0,-.039,1.699,.211,[(0.07,6.257,0.,1.442),(6.672,3.126,.35,1.033)],'梯厅砖')
                window(6.672,0,.311,3.126,.683,4,'铝青',0,True)
                metal_rail((-10.187,0),(10.15,0),1.949)
            metal_rail((-2.864,68.94),(-1.053,67.199),1.948,.982)
            # East end where the raised court meets the west stair of the other wing.
            box(42.694,57.843,.031,2.64,2.538,1.919,'梯厅砖')
            with at(41.305,57.056,90):
                for a,b in [(-10.14,-.448),(2.082,12.931)]:metal_rail((a,0),(b,0),1.95)
            metal_rail((41.387,56.607),(42.487,56.607),1.949)
            metal_rail((41.387,59.139),(42.457,59.139),1.949)
    with using(SCHROOT,COURTCOL):
        portal('采光庭院',(-3.017,46.31,9.878),(20.868,61.097,6.426),25.329,.033,10)
        portal('台阶与采光庭院',(-8.024,50.932,7.91),(.986,69.896,9.7),18.706,.024)



def parking_palette():
    for name,h,g,m,r in [('车库地坪','9A9F9C',.047,0,.361),('车库顶','D4D3CB',.058,0,.72),
        ('水泥坡面','9B9D9B',.14,0,.651),('标线白','F7F5E6',.023,0,.51),
        ('分区漆','358382',.047,0,.422),('停车灰','6B7775',.057,0,.34),('缓冲橙','E79D39',.063,0,.32),
        ('橡胶黑','282A28',.065,.03,.53),('管道红','B74135',.037,.37,.31),('车窗','334951',.012,.89,.16),
        ('胎面','1D2225',.034,.03,.57),('轮毂','ACB4B6',0,.77,.237),('汽车灯','E8F0F2',0,.35,.18),
        ('尾灯','A11624',0,.16,.183)]:
        enamel(name,h,r,m,24. if g else 0,g)
    for k,h in enumerate(['E9EEEB','52697D','A8ACAE','414D4F','913732','1C2B3D','D8DFE2','3B6669']):
        enamel('车漆%d'%k,h,.233,.42)
        bs=next(n for n in MATS['车漆%d'%k].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Coat Weight'].default_value=.47;bs.inputs['Coat Roughness'].default_value=.19

def garage_shell():
    z=GK;left,right=GX0,GX1;top=1.623
    with batch('地下层 | 地坪与挡土墙'):
        box(20.1695,56.3415,z-.297,right-left,49.203,.298,'车库地坪')
        box(20.17,31.829,z,right-left,.178,-z-.01,'车库顶')
        box(20.17,80.856,z,right-left,.174,-z-.01,'车库顶')
        for x in [left+.081,right-.071]:
            cuts=[(44.35,46.83),(69.89,76.08)] if x<0 else []
            for a,b in span_except(31.756,80.899,cuts):
                box(x,(a+b)*.5,z,.171,b-a,-z+.086,'车库顶')
                sg=1 if x<0 else -1
                box(x+sg*.095,(a+b)*.5,z+.012,.025,b-a,1.132,'分区漆')
                box(x+sg*.094,(a+b)*.5,z+1.202,.025,b-a,.121,'分区漆')
        for y in [31.937,80.749]:
            box(20.17,y,z+.018,42.07,.026,1.118,'分区漆')
            box(20.17,y,z+1.202,42.07,.026,.122,'分区漆')
        # Upper deck under the two classroom wings. Both land just below their original ground slabs.
        for a,b in [(31.74,46.84),(70.151,80.943)]:
            cuts=[(GX0,6.314,44.332,46.833)] if a<40 else [(GX0,.953,70.201,75.984)]
            slab_cuts(left,right,a,b,-.302,.266,'车库顶',cuts)
            slab_cuts(left,right,a,b,-.038,.104,'paving',cuts)
        slab_cuts(left,right,46.836,70.151,1.515,.276,'车库顶',VOID)
        for y,s in [(46.841,1),(70.091,-1)]:
            box(20.1695,y,-.333,right-left,.311,.384,'车库顶')
            box(20.1695,y+s*.138,1.391,right-left,.184,.147,'车库顶')
        box(20.1695,70.033,-.037,right-left,.18,1.551,'梯厅砖')
        box(right-.063,58.468,.041,.122,23.246,1.892,'梯厅砖')
        box(left+.083,68.673,.044,.171,2.763,1.568,'梯厅砖')
        # The edge of the ramp is guarded, and the stairwell has a separate enclosure.
        box(41.329,67.295,1.725,.143,5.342,.217,'梯厅砖')
    with batch('地下层 | 柱梁与管井'):
        for yy in [35.95,44.93,51.01,63.17,69.14,77.84]:
            ceilz=1.516 if 46.85<yy<70.05 else -.302
            if yy==44.93:
                box(23.905,yy,ceilz-.344,34.686,.349,.347,'车库顶')
                box(2.93,43.883,ceilz-.344,7.764,.349,.347,'车库顶')
                box(6.657,44.488,ceilz-.344,.309,1.575,.347,'车库顶')
            else:box(19.269 if yy==51.01 else 20.17,yy,ceilz-.344,40.28 if yy==51.01 else 42.155,.349,.347,'车库顶')
            for j in range(5):
                ycol=43.883 if j==0 and yy==44.93 else yy
                x=4.69+j*7.74
                box(x,ycol,z,.426,.446,ceilz-z-.281,'车库顶')
                box(x,ycol,z+.014,.438,.458,.965,'分区漆')
                box(x,ycol,z+1.07,.439,.459,.106,'分区漆')
                box(x,ycol,z+.019,.481,.506,.206,'橡胶黑')
                box(x,ycol,ceilz-.514,.769,.772,.201,'车库顶')
                for s in [-1,1]:
                    for u in [-1,1]:
                        box(x+s*.218,ycol+u*.221,z+.212,.075,.086,.676,'橡胶黑')
                        for k in range(4):
                            box(x+s*.219,ycol+u*.221,z+.263+k*.162,.078,.09,.074,'缓冲橙')
        for x in [4.69,12.43,20.17,27.91,35.65]:
            for a,b,c in [(31.78,46.85,-.302),(46.85,70.11,1.516),(70.11,80.803,-.302)]:
                if x==4.69 and b==46.85:b=43.983
                # Ring the skylights with trimmers, keep the glazing aperture clear.
                if c>0 and x in (12.43,27.91):
                    dx=.707 if x<20 else -.707
                    for y0,y1 in [(a,54.413),(59.687,b)]:
                        box(x,(y0+y1)/2,c-.219,.309,y1-y0,.223,'车库顶')
                    box(x+dx,57.05,c-.219,.309,5.314,.223,'车库顶')
                    for y in (54.41,59.69):box(x+dx*.5,y,c-.219,1.031,.279,.223,'车库顶')
                else:box(x,(a+b)/2,c-.219,.309,b-a,.223,'车库顶')
    with batch('地下层 | 金属管、吊架和线槽'):
        for i,y in enumerate([37.14,48.13,53.024,61.164,67.373,72.374,79.669]):
            z1=.514 if 46.9<y<70 else -.86
            for off,d,m in [(-.106,.073,'管道红'),(.124,.048,'灰钢管')]:
                start=-.961
                if y==72.374:
                    # West wall is now open. Turn the two runs into sleeved penetrations in the slab.
                    start=4.465
                    cy=y+off;radius=.221
                    vs=[];faces=[]
                    for q in range(13):
                        a=q*tau/48
                        for k in range(12):
                            u=k*tau/12
                            r=radius+d*cos(u)
                            vs.append((start-r*sin(a),cy+d*sin(u),z1+radius-r*cos(a)))
                            if q:
                                i=(q-1)*12+k;j=(q-1)*12+(k+1)%12
                                faces.append((i,i+12,j+12,j))
                    B.put(vs,faces,m,True)
                    post(start-radius,cy,z1+radius,d,-.265-z1-radius,m,12)
                    stick((start+.051,cy,z1),(start+.115,cy,z1),d+.013,'灰钢管',12)
                    post(start-radius,cy,-.584,d+.013,.063,'灰钢管',12)
                    post(start-radius,cy,-.34,d+.037,.049,'铝青',18)
                    post(start-radius,cy,-.351,d+.018,.017,'橡胶黑',16)
                stick((start,y+off,z1),(39.256 if 50.11<y<61.412 else 41.311,y+off,z1),d,m,12)
                for j in range(10):
                    x=1.163+j*4.31
                    if y==72.374 and j==0:continue
                    if 50.11<y<61.412 and x>39:continue
                    stick((x-.038,y+off,z1),(x+.038,y+off,z1),d+.017,'灰钢管',10)
            for j in range(10):
                x=1.211+j*4.31
                if y==72.374 and j==0:continue
                if 50.11<y<61.412 and x>39:continue
                box(x,y,z1-.125,.043,.592,.039,'灰钢管')
                for s in [-1,1]:
                    if not (i in (2,3) and x>39):
                        post(x,y+s*.256,z1-.104,.009,(1.52 if z1>0 else -.302)-z1+.11,'灰钢管',6)
                box(x,y-.107,z1-.203,.047,.056,.068,'管道红')
                post(x,y-.107,z1-.241,.047,.019,'黄铜',9)
        for x in [3.582,13.642,26.721,36.893]:
            for a,b,h in [(31.765,47.563,-.868),(47.563,66.654,.72),(66.654,80.673,-.868)]:
                if x==3.582 and a<40:
                    b=43.814
                    box(x,43.713,-.861,.193,.199,.564,'灰钢管')
                if x==3.582 and a==47.563:
                    box(x,47.53,.714,.181,.194,.81,'灰钢管')
                box(x,(a+b)/2,h,.2,b-a,.106,'灰钢管')
            for y in ([66.644] if x==3.582 else [47.572,66.644]):box(x,y,-.868,.2,.159,1.694,'灰钢管')
            for i in range(32):
                y=32.263+i*1.503
                if x==3.582 and 43.78<y<47.563:continue
                box(x,y,.71 if 47.563<y<66.654 else -.878,.203,.078,.019,'铝青')
            for i in range(12):
                yy=33.115+i*4.212
                if x==3.582 and 43.78<yy<47.563:continue
                bottom=.824 if 47.56<yy<66.654 else -.773
                post(x,yy,bottom,.019,(1.528 if 46.84<yy<70.14 else -.298)-bottom,'灰钢管',7)
def garage_entry():
    with batch('人行梯 | 花园下行、休息平台与栏杆'):
        x=40.376
        # The two runs fit entirely within the actual opening of the raised deck.
        mid=GK+(1.95-GK)*.5
        stair_run(x,50.742,GK,1.724,4.585,(1.95-GK)/2,16,fine=True)
        box(x,55.959,mid-.228,1.723,1.272,.228,'灰磨石')
        stair_run(x,56.596,mid,1.724,4.591,(1.95-GK)/2,16,fine=True)
        for s in (-1,1):
            metal_rail((x+.804*s,55.327),(x+.804*s,56.596),mid)
            metal_rail((x+.879*s,50.37),(x+.879*s,61.187),1.95)
            box(x+s*.872,55.778,.051,.052,10.817,1.486,'教室白')
        metal_rail((39.497,50.37),(41.255,50.37),1.95)
        box(x,50.306,1.414,1.83,.126,.541,'梯厅砖')
        box(x,50.266,1.379,.123,.038,.112,'灰钢管')
        box(x,50.221,1.164,1.003,.091,.274,'出口')
        typeset('↑  出 口',x,50.17,1.298,.791,'象牙瓷',0,.17)



# ── 库内停放车辆：截面放样的原创两厢和三厢车，共享重复网格 ──
def passenger_car(color=0,estate=0):
    mat='车漆%d'%color
    # Wheel arches are part of the lower edge of the body, not dark circles pasted on the side.
    width=.923 if estate else .889
    length=2.268 if estate else 2.31
    def width_at(y):
        return width*(1-.053*(abs(y)/2.38)**4-.135*max(0,min(1,(abs(y)-2.04)/.261))**1.66)
    def hip(y):
        return .907+.044*estate+.031*y-.063*max(0,-y-1.324)**2-.061*max(0,y-1.91)
    def low(y):
        q=abs(abs(y)-1.401)
        return .207 if q>=.364 else .324+sqrt(max(0,.364**2-q*q))
    samples=sorted(set([-length,-2.23,-2.14,-2.061,-1.905,-1.78,-.99,-.79,-.15,.3,.783,1.,1.821,1.929,2.081,2.182,2.245,length]
        +[sg*(1.401+.3641*k) for k in [-1,1] for sg in [-1,1]]
        +[round(sg*(1.401+.3639*cos(i*pi/16)),6) for i in range(17) for sg in [-1,1]]))
    rows=[]
    for y in samples:
        w=width_at(y);z=hip(y);b=low(y)
        half=[(.0,.259),(.625,.222),(.729,b+.01),(.937*w,b),(.996*w,b+.021),
            (1.001*w,b+(z-b)*.44),(w,b+.714*(z-b)),(.991*w,z-.05),(.943*w,z),(.877*w,z+.02),(.595*w,z+.046),(.0,z+.057)]
        rows.append([(x,y,h) for x,h in half]+[(-x,y,h) for x,h in reversed(half[1:-1])])
    strip_mesh(rows,mat,True,True,True)
    B.put(rows[0],[tuple(range(len(rows[0])))],mat)
    B.put(rows[-1],[tuple(reversed(range(len(rows[-1]))))],mat)
    # Curved greenhouse. Shell edges are covered with rubber trim and body-coloured pillars.
    add=.137 if estate else 0.
    top=[(-1.177,.003,.806),(-.955,.174,.786),(-.636,.414+add*.5,.742),(-.349,.543+add,.704),
          (-.178,.587+add,.692),(.165,.608+add,.697),(.599,.607+add,.699),(.91,.578+add,.708)]
    if estate:top+=[(1.38,.549+add,.714),(1.653,.46+add,.756),(2.093,.0,.792)]
    else:top+=[(1.073,.533,.718),(1.349,.338,.752),(1.763,.006,.81)]
    glazing=[]
    for y,delta,w in top:
        base=hip(y)+.029
        pattern=[(.854*width,base-.02),(w+.023,base+.818*delta),(w,base+.939*delta),(w*.864,base+delta+.008),
                  (w*.544,base+delta+.042),(.0,base+delta+.061)]
        glazing.append([(x,y,h) for x,h in pattern]+[(-x,y,h) for x,h in reversed(pattern[:5])])
    strip_mesh(glazing,'车窗',True,False,True)
    roof1=9 if estate else 8
    cover=[[ (x,y,h+.013) for x,y,h in row[2:-2]] for row in glazing[3:roof1]]
    strip_mesh(cover,mat,True,False,True)
    for s in [-1,1]:
        def sect(idx):return [(s*row[idx][0],row[idx][1],row[idx][2]) for row in glazing]
        rod(sect(2),.036,mat,9);rod(sect(0),.018,'轮毂',7)
        for j in [1,5,roof1]:
            a=sect(0)[j];b=sect(2)[j]
            dy=-.221 if j==1 else .285 if j==roof1 else .038
            beam((a[0],a[1]+dy,a[2]),b,.107 if j==5 else .15,.071,'胎面' if j==5 else mat)
        for y in [-.969,.188,.971]:
            rod([(s*(width_at(y)*.953),y,hip(y)),(s*width_at(y),y+.022,hip(y)-.125),
                (s*width_at(y),y+.062,.391),(s*(width_at(y)*.988),y+.059,.26)],.004,'灰钢管',5)
        for y in [-.11,.871]:
            stick((s*(width_at(y)-.009),y-.07,hip(y)-.127),(s*(width_at(y)-.009),y+.086,hip(y)-.111),.018,'轮毂',8)
        beam((s*.759,-.751,.941),(s*.932,-.725,1.029),.073,.058,'胎面')
        ball(s*.961,-.738,1.044,.101,.079,.068,mat,14,6)
        ball(s*.961,-.706,1.044,.093,.067,.053,'车窗',14,5)
        for t in [-1,1]:
            y0=t*1.401
            def wheel(lo,hi,r,material,n=24,r2=None):
                stick(((width+lo)*s,y0,.326),((width+hi)*s,y0,.326),r,material,n,r2)
            wheel(-.193,-.024,.326,'胎面',28)
            wheel(-.027,-.009,.326,'胎面',28,.307)
            wheel(-.008,.001,.236,'轮毂',24)
            wheel(0,.005,.207,'橡胶黑')
            wheel(.007,.012,.071,'轮毂',14)
            for k in range(9):
                a=tau*k/9
                beam(((width+.007)*s,y0+.051*cos(a),.326+.051*sin(a)),((width+.007)*s,y0+.205*cos(a+.108),.326+.205*sin(a+.108)),.031,.023,'轮毂')
            pts=[((width_at(y0+.371*cos(a))-.003)*s,y0+.367*cos(a),.324+.367*sin(a)) for a in (i*pi/19 for i in range(20))]
            rod(pts,.015,'胎面',7)
        # headlights and taillights follow the taper of the bumper
        beam((s*.384,-length-.017,.693),(s*.711,-length+.037,.734),.067,.098,'汽车灯')
        beam((s*.458,-length-.019,.672),(s*.701,-length+.028,.719),.078,.022,'哑银')
        beam((s*.406,length+.014,.825),(s*.71,length-.018,.874),.053,.112,'尾灯')
        beam((s*.71,length-.018,.874),(s*(width_at(length-.285)+.001),length-.285,.874),.046,.104,'尾灯')
        softfront(.578*s,-length-.008,.381,.171,.049,.083,.036,'胎面',4)
    softfront(0,-length-.009,.516,.821,.029,.238,.065,'胎面',4)
    for j in range(4):box(0,-length-.026,.434+.054*j,.734,.008,.009,'轮毂')
    softfront(0,-length-.016,.72,.752,.026,.091,.039,'胎面',3)
    for s in [-1,1]:
        softfront(0,s*(length+.039),.513 if s<0 else .616,.372,.021,.112,.012,'墨蓝',3)
        softfront(0,s*(length+.008),.284,.967,.066,.052,.014,'胎面',3)
    box(0,1.23 if estate else .829,1.579+add,.089,.111,.063,mat)

def parking_lots(g,markings_only=False):
    with batch('地下层 | 车位线、轮挡与车道色带'):
        for k,y in enumerate([34.622,45.826,51.157,62.85,68.051,78.07]):
            facing=1 if k%2==0 else -1
            first=3 if k==1 else 1 if k in (4,5) else 0
            for n in range(first,13):
                x=4.69+2.58*n
                box(x,y,GK+.006,.078,5.003,.004,'标线白')
                box(x,y+facing*2.466,GK+.006,.362,.101,.006,'标线白')
            box(20.17+1.29*first,y-2.471*facing,GK+.005,30.96-2.58*first,.08,.004,'标线白')
            for n in range(first,12):
                x=4.69+2.58*(n+.5)
                for s in [-1,1]:
                    with at(x+.729*s,y-1.834*facing,0,GK+.007):
                        box(0,0,0,.638,.152,.041,'橡胶黑')
                        box(0,0,.041,.624,.119,.068,'橡胶黑')
                        for t in (-1,1):
                            box(.128*t,0,.029,.109,.158,.084,'缓冲橙')
                            post(.263*t,0,.106,.019,.008,'哑银',6)
        for y in [40.197,57.017,73.084]:
            for j in range(2 if y>70 else 0,9):box(20.17+4.337*(j-4),y,GK+.006,2.174,.079,.005,'标线白')
            for s in [-1,1]:
                for x in [16.027 if 55<y<59 else 9.808,30.471]:
                    with at(x,y+s*1.414,0 if s<0 else 180):
                        pad([(-.881,-.102),(.184,-.102),(.184,-.397),(.943,0),(.184,.397),(.184,.102),(-.881,.102)],GK+.006,.005,'标线白')
        for x in [-.681,40.656]:
            for y in [37.968,57.047,75.192]:
                if x<0 and y==75.192:continue
                if x>0 and y==57.047:continue
                box(x,y,GK+.003,.169,8.731,.008,'缓冲橙')
        for j in range(6):
            box(40.363,47.468+j*.444,GK+.008,1.68,.224,.007,'标线白')
    if markings_only:return
    with using(g,CARCOL):
        rr=random.Random(2119)
        for k,y in enumerate([34.622,45.826,51.157,62.85,68.051,78.07]):
            for n in range(12):
                # Leave a few empty bays under the light wells and in front of the stairs.
                if (k,n) in [(2,1),(2,10),(3,10),(0,0),(4,11)] or rr.random()>.433:continue
                x=4.69+2.58*(n+.5)
                c=rr.choice([0,0,1,2,3,4,5,5,6,7])
                e=int(c in (1,3,6) or (c==0 and k%2))
                stamp(('vehicle',c,e),lambda:passenger_car(c,e),'车库 | '+('两厢' if e else '三厢'),
                    x+(7.74 if k==1 and n<2 else 5.16 if k==5 and n==0 else 0)+.102*(1-n%3)+rr.uniform(-.014,.014),y+rr.uniform(-.058,.052),GK+.003,(180 if k%2==0 else 0)+rr.uniform(-.728,.728))



def garage_lighting():
    with batch('地下层 | 吊装灯带与支架'):
        for y in [39.642,56.78,74.084]:
            z=.496 if y==56.78 else -.759
            for x in [2.531,8.593,15.163,21.355,26.956,31.969,38.127]:
                if z>0 and min(abs(u-x) for u in LIGHTS_U)<3.667:continue
                box(x,y,z,2.387,.181,.097,'教室白')
                box(x,y,z-.032,2.35,.14,.041,'白灯')
                for sg in [-1,1]:post(x+sg*.904,y,z+.081,.012,(1.516 if z>0 else -.302)-z-.081,'哑银',8)
                floodlight('地下照明',(x,y,z-.061),(x,y,GK),108 if z<0 else 162,2.38,1.449,(.925,.968,1))
        for x in LIGHTS_U:
            y=57.05
            floodlight('棱锥顶漫射天光',(x,y,1.789),(x,y,GK),259,3.566,3.566,(.861,.934,1))
        for x in [7.605,18.019,28.68,40.11]:
            for y in [49.101,64.66]:
                box(x,y,.563,2.187,.169,.09,'教室白')
                box(x,y,.537,2.16,.147,.026,'白灯')
                for sg in [-1,1]:post(x+sg*.83,y,.644,.013,.898,'灰钢管')
                floodlight('地下照明',(x,y,.47),(x,y,GK),98,2.092,.93,(.99,.98,.944))
        floodlight('梯间采光',(40.27,54.835,1.284),(40.146,50.993,GK+.23),65,1.166,2.281,(1,.947,.872))
def parking():
    parking_palette()
    section(GARCOL,'04  教学区与连廊','06')
    section(CARCOL,GARCOL,'07')
    excavate()
    with using(SCHROOT,GARCOL):
        with assembly('教学楼 | 地下一层') as g:
            g['依据']='委托人确认教学楼下有地下停车场。天窗与花园高差按校园照片；地下轮廓、分区、坡道、车位及车辆按使用逻辑推定。'
            g['结构']='停车区贯穿中排西翼、采光庭院和北排局部。坡道与人行梯均为模型中的真实开口。'
            INSET[g.name]=g
            garage_shell();garage_entry();garage_lighting()
            if 'parking_lots' in globals():parking_lots(g)
            portal('天窗下的停车场',(5.092,55.832,-1.304),(20.106,58.432,-.614),22.25,.026)
            portal('教学楼地下层',(35.973,39.881,-1.835),(20.063,41.877,-1.829),23.74,-.045)
            portal('庭院人行梯',(39.886,47.882,-1.432),(40.62,55.129,.161),19.314,.035)
            portal('停车场坡道',(-17.419,55.237,2.077),(1.973,57.217,.198),25.021,-.026)
            portal('透光天井',(13.226,53.188,-1.684),(10.769,57.136,.751),17.685,.089)



# ── 北排西头树下主入口。口部与圆窗梯厅西墙平行，在地下转至北排下的车道。 ──
# 位置按用户在航拍上的圈注。车道宽度、坡度、内弯及构造为建模估值。
DRX,DRY=39.37,144.94
DRTURN=59.52230655353378-DRX
DRR=10.8
DRA=radians(39.)
DRL=DRTURN+DRR*DRA
DRW=2.714
# 立面与航拍对照。校道旁为平缓接坡，近墙深色横缝处进入明显的下坡。
DRFIRST=6.26
DRGRATE=10.48
DREND=34.27
DRBLEND=5.3
DRTOP=.084
DRBOT=GK+.004
def drive_z(s):
    # Match both straight tangents. The lower easing comes after the bend.
    p=max(0,min(s-DRFIRST,DREND-DRFIRST))
    e=DRGRATE-DRFIRST
    effective=DREND-DRFIRST-(e+DRBLEND)/2
    if s<=DRGRATE:q=p*p/(2*e)
    elif s>=DREND-DRBLEND:q=effective-(DREND-DRFIRST-p)**2/(2*DRBLEND)
    else:q=p-e/2
    return DRTOP+(DRBOT-DRTOP)*q/effective
def drive_xy(s,v=0.):
    if s<=DRTURN:return s,v
    t=min((s-DRTURN)/DRR,DRA)
    extra=max(0.,s-DRL)
    return DRTURN+(DRR+v)*sin(t)+extra*cos(t), (DRR+v)*cos(t)-DRR-extra*sin(t)
def drive_pt(s,v=0.,above=0.):
    a,b=drive_xy(s,v)
    return a,b,drive_z(s)+above
def drive_tile(a,b,u,v,h,t,mat):
    top=[drive_pt(p,q,h) for p,q in [(a,u),(b,u),(b,v),(a,v)]]
    extrude([(x,y,z-t) for x,y,z in top],top,mat)
def grate_drive(s,width):
    drive_tile(s-.155,s+.155,-width/2,width/2,.006,.031,'橡胶黑')
    for sg in (-1,1):
        drive_tile(s+.154*sg-.017,s+.154*sg+.017,-width/2,width/2,.012,.016,'灰钢管')
    n=round(width/.044)
    for i in range(n):
        v=((i+.5)/n-.5)*width
        drive_tile(s-.142,s+.142,v-.011,v+.011,.012,.012,'灰钢管')
    for i in range(7):
        v=(i/6-.5)*width
        drive_tile(s-.145,s+.145,v-.012,v+.012,.014,.012,'铝青')
def drive_flare(s):
    # Widen only at the street. The low kerb and coping follow the same curve.
    return .422*max(0.,1.-s/1.324)**2
def flare_strip(a,b,u,v,z,h,material):
    outline=[(x,d+math.copysign(drive_flare(x),d)) for x,d in ((a,u),(b,u),(b,v),(a,v))]
    pad(outline,z,h,material)
def drive_deck():
    with batch('北排西端 | 主坡道、过渡坡与车库内弯') as deck:
        # The approach at the edge of the campus lane is paved. The short visible incline
        # beside the stair tower and the turn below it are separate parts of this mesh.
        samples=sorted(set([0.,1.012,1.324,DRFIRST,DRGRATE,DRTURN,DRL,DREND]+[i*DREND/161 for i in range(1,161)]))
        for i,(a,b) in enumerate(zip(samples,samples[1:])):
            if a<1.324:
                flare_strip(a,b,-DRW-.061,DRW+.061,DRTOP-.283,.283,'mall' if a<1.012 else 'paving')
            else:drive_tile(a,b,-DRW-.061,DRW+.061,0,.283,'paving' if a<DRFIRST else '水泥坡面')
            for sg in (-1,1):
                u=sg*(DRW-.31)
                if a>=DRGRATE:drive_tile(a,b,u-.041,u+.041,.006,.008,'标线白')
                v=sg*(DRW-.083)
                if a<1.324:flare_strip(a,b,v-.084,v+.084,DRTOP-.083,.226,'灰釉')
                else:drive_tile(a,b,v-.084,v+.084,.143,.226,'灰釉')
            if i%8<5 and a>15.36:drive_tile(a,b,-.039,.039,.008,.011,'缓冲橙')
        grate_drive(DRGRATE,5.037);grate_drive(DREND-.62,5.01)
        for k in range(1,6):
            ss=1.012*k
            drive_tile(ss-.006,ss+.006,-2.611,2.611,.002,.004,'grout')
        for k in range(3):
            v=(k-1)*1.289
            drive_tile(1.012,DRFIRST,v-.005,v+.005,.002,.004,'grout')
        # Shallow scored concrete, including the short steep section in the overhead view.
        for i in range(158):
            s=6.509+i*.17
            if s>32.93 or DRGRATE-.198<s<DRGRATE+.205:continue
            for sg in (-1,1):
                left,right=sorted((sg*.078,sg*2.312))
                drive_tile(s,s+(.031 if i%5==0 else .015),left,right,.004,.006,'灰釉' if i%5==0 else '停车灰')
        for s in (17.471,25.094,31.288):
            for sg in (-1,1):
                ps=[(-.956,-.068),(.219,-.068),(.219,-.298),(.825,0),(.219,.298),(.219,.068),(-.956,.068)]
                q=[drive_pt(s-sg*x,sg*1.244-sg*y,.012) for x,y in ps]
                extrude([(x,y,z-.009) for x,y,z in q],q,'标线白')
        for sg in (-1,1):
            for i in range(20):
                s=13.568+.976*i
                a=drive_pt(s,sg*(DRW-.174),.082);b=drive_pt(s+.447,sg*(DRW-.174),.082)
                beam(a,b,.029,.085,'缓冲橙' if i%2 else '橡胶黑')
    deck.ob['可见部分']='红线所示的短斜坡紧靠北排梯厅，外侧在树荫下接校道。水平接入段和坡段已分开。'
    deck.ob['复原估计']='横向深色线按排水沟处理。坡长、纵坡、分道、弯道及地下落坡段均按模型净空推定。'
def drive_edges():
    mouth=54.619-DRX
    with batch('北排西端 | 主坡道挡土墙与压顶'):
        for sg in (-1,1):
            y=sg*(DRW+.119)
            # Low kerbs by the lane, rising to the concrete cheeks only as the grade breaks.
            x0=DRFIRST
            turns=[1.324*i/9 for i in range(10)]+[x0]
            for a,b in zip(turns,turns[1:]):
                flare_strip(a,b,y-.125,y+.125,-.152,.364,'梯厅砖')
                flare_strip(a,b,y-.1355,y+.1355,.212,.048,'灰磨石')
            for k in range(6):
                a=x0+(DRGRATE-x0)*k/6;b=x0+(DRGRATE-x0)*(k+1)/6
                za=.212+.171*k/6;zb=.212+.171*(k+1)/6
                front([(a,-.774),(b,-.774),(b,zb),(a,za)],y,.246,'梯厅砖')
                beam((a,y,za+.025),(b,y,zb+.025),.291,.053,'灰磨石')
            w=mouth-DRGRATE
            box(DRGRATE+w/2,y,GK-.205,w+.034,.246,.588-GK,'梯厅砖')
            box(DRGRATE+w/2,y,.382,w+.056,.301,.056,'灰磨石')
            for k in range(1,5):
                x=DRGRATE+k*w/5
                box(x,y,.438,.011,.304,.004,'joint')
                box(x,sg*(DRW-.006),drive_z(x)+.108,.012,.009,.254-drive_z(x),'joint')
            # Only the exposed drop needs a railing.
            first=DRGRATE-.067;last=mouth-.227
            for k in range(5):
                x=first+(last-first)*k/4
                post(x,y,.432,.023,.729,'亮钢',12)
                post(x,y,.436,.062,.043,'灰钢管',10)
                if k:
                    x0=first+(last-first)*(k-1)/4
                    for j in range(1,9):post(x0+(x-x0)*j/9,y,.513,.011,.598,'灰钢管',8)
            for h in [.515,1.109,1.168]:
                stick((first-.024,y,h),(last+.024,y,h),.035 if h>1.12 else .017,'亮钢',12)
            for j in range(2):
                x=DRGRATE+1.209+2.294*j
                box(x,sg*(DRW-.019),drive_z(x)+.279,.325,.052,.137,'灰钢管')
                box(x,sg*(DRW-.05),drive_z(x)+.299,.257,.017,.089,'白灯')
            # Follow the curve to the aisle. Raised first-floor landings allow the top
            # of the tunnel to stay above street level until it reaches the basement.
            limits=[mouth-.026+(27.996-mouth+.026)*i/68 for i in range(69)]
            for i,(a,b) in enumerate(zip(limits,limits[1:])):
                u,v=sorted([sg*DRW,sg*(DRW+.246)])
                points=[(a,u),(b,u),(b,v),(a,v)]
                rim=[(*drive_xy(t,d),1.576) for t,d in points]
                extrude([drive_pt(t,d,-.421) for t,d in points],rim,'车库顶')
                p=sg*(DRW-.018)
                drive_tile(a,b,p-.024,p+.024,1.128,1.011,'分区漆')
                drive_tile(a,b,p-.024,p+.024,1.301,.085,'分区漆')
                if i%8==2:
                    x0=sg*(DRW-.065)
                    beam(drive_pt(a,x0,.291),drive_pt(a+.604,x0,.868),.082,.119,'缓冲橙')
            for i in range(24):
                a=27.902+(DREND-27.902)*i/24;b=27.902+(DREND-27.902)*(i+1)/24
                u,v=sorted([sg*(DRW-.007),sg*(DRW+.056)])
                points=[(a,u),(b,u),(b,v),(a,v)]
                extrude([(*drive_xy(t,d),GK-.064) for t,d in points],[drive_pt(t,d,.122) for t,d in points],'车库顶')
def drive_cover():
    a=54.619-DRX
    b=27.996
    with batch('北排西端 | 梯厅下门楣、侧柱与车道顶板'):
        # Flat lintel set just below the raised stair landing. No invented height sign.
        box(a+.099,0,1.441,.397,5.948,.245,'梯厅砖')
        box(a-.138,0,1.495,.347,6.268,.113,'象牙瓷')
        box(a-.114,0,1.598,.182,6.14,.139,'面砖粉')
        box(a-.157,0,1.709,.298,6.247,.069,'象牙瓷')
        for side in (-1,1):
            y=side*(DRW+.127)
            box(a+.064,y,-1.521,.377,.285,3.211,'梯厅砖')
            box(a-.164,y,-1.457,.119,.329,3.063,'浅米瓷')
            box(a-.167,y,1.445,.252,.441,.158,'象牙瓷')
            box(a-.166,y,-1.129,.148,.356,.886,'灰釉')
            box(a-.258,y,-.923,.038,.251,.831,'橡胶黑')
            for k in range(4):box(a-.286,y,-.869+k*.193,.028,.253,.076,'缓冲橙')
        for i in range(68):
            u=a+(b-a)*i/68;v=a+(b-a)*(i+1)/68
            points=[(u,-2.92),(v,-2.92),(v,2.92),(u,2.92)]
            extrude([(*drive_xy(t,d),1.491) for t,d in points],
                    [(*drive_xy(t,d),1.691) for t,d in points],'车库顶')
        # Close the underside where the teaching block's raised landing meets the parking ceiling.
        with at(*drive_xy(b),-39):
            box(.016,0,-.304,.141,5.826,1.946,'车库顶')
            box(-.052,0,1.339,.093,5.637,.108,'浅米瓷')
        for u in [17.144,21.402,25.501]:
            with at(*drive_xy(u),-degrees(max(0.,u-DRTURN)/DRR)):
                box(0,0,1.412,.212,3.623,.08,'铝青')
                box(0,0,1.383,.173,3.532,.034,'白灯')
        for side in (-1,1):
            for s in [16.873,19.557,22.215,25.613]:
                x,y=drive_xy(s,side*2.638)
                with at(x,y,-degrees(max(0.,s-DRTURN)/DRR)):
                    z=drive_z(s)+1.443
                    box(0,0,z,.591,.124,.136,'灰钢管')
                    box(0,-side*.065,z+.019,.532,.023,.099,'白灯')
    for p in [17.144,21.402,25.501]:
        x,y=drive_xy(p)
        floodlight('北排坡道照明',(x,y,1.323),(x+.18,y,drive_z(p)),107 if p<19 else 214,2.167,.42,(.966,.982,1))
def north_drive():
    g=next(o for o in S.objects if o.name.startswith('教学楼 | 地下一层') and o.type=='EMPTY')
    g['依据']='教学楼下有车库。用户在航拍中指出大入口及贴墙下坡段。其余由地上层高和通行空间推算。'
    g['结构']='大入口位于圆窗梯厅外侧，坡道在北排下转入地下车行通道。采光庭院西南另有窄口，东侧为台阶。'
    with using(g,GARCOL):
        u,v=rot(DRX-20,DRY-86,39)
        with assembly('大入口 | 北排西端树下车行坡道',u,v,39) as o:
            o['位置']='用户在航拍上圈定。北排西端圆窗楼梯间旁，树冠与楼身之间的短坡向楼下倾斜。'
            o['尺寸依据']='根据两处天窗、斜切墙和标记两侧估计宽度。校道与楼下的高差分配、地下弯道和构造均为示意。'
            drive_deck()
            drive_edges()
            drive_cover()
        with batch('地下层 | 北排通道口与西侧花园墙下部'):
            for y0,y1 in [(69.885,70.128),(75.831,76.091)]:
                box(-1.003,(y0+y1)/2,GK,.31,y1-y0,3.386,'车库顶')
                box(-.838,(y0+y1)/2,GK+.016,.029,y1-y0,1.12,'分区漆')
            box(-.981,56.991,-.009,.172,6.305,.159,'梯厅砖')



# ── 采光庭院西侧的铺地、短墙与通道 ──
# 航拍中的窄坡位于南边。仅作辅助下行，不将其标为汽车大入口。
AUXLO=-3.476
AUXHI=8.134
AUXY=45.582
AUXW=1.116
def aux_z(x):
    return .068+(GK+.005-.068)*max(0.,min(1.,(x-AUXLO)/(AUXHI-AUXLO)))
def secondary_access(g):
    with using(g,GARCOL):
        with at(0,AUXY):
            with batch('西南窄坡 | 沿花园的下行通道和防滑踏步') as walked:
                def band(u,v,lo,hi):
                    top=[(x,y,aux_z(x)+hi) for x,y in [(AUXLO,u),(AUXHI,u),(AUXHI,v),(AUXLO,v)]]
                    extrude([(x,y,z-(hi-lo)) for x,y,z in top],top,'灰磨石')
                band(-1.196,1.196,-.294,0.)
                # The geometry of the sloping strip and shallow foot treads is a reconstruction.
                for i in range(21):
                    step=(AUXHI-AUXLO)/21
                    x=AUXLO+i*step
                    z=aux_z(x)
                    box(x+step*.5,.217,z-.204,step+.001,1.407,.189,'梯厅砖')
                    box(x+step*.5+.008,.217,z-.016,step+.016,1.415,.021,'灰磨石')
                    for d in [.032,.066]:box(x+step-d,.217,z+.005,.014,1.37,.003,'灰钢管')
                    for j in range(5):
                        xx=x+step*j/5
                        box(xx,-.78,aux_z(xx)-.006,.017,.472,.009,'停车灰')
                for sg in [-1,1]:
                    y=sg*1.147
                    z=GK-.176
                    box((6.315+AUXLO)*.5,y,z,6.315-AUXLO+.018,.167,.615-z,'梯厅砖')
                    box((6.315+AUXLO)*.5,y,.613,6.315-AUXLO+.026,.214,.069,'赤花岗石')
                    for i in range(9):
                        x=AUXLO+.044+i*1.423
                        h=aux_z(x)+.864
                        stick((x,sg*1.069,h),(x,sg*.982,h),.025,'灰钢管',9)
                        post(x,sg*.982,aux_z(x)-.067,.022,.939,'亮钢',10)
                    for u in [.524,.879]:
                        stick((AUXLO,sg*.982,aux_z(AUXLO)+u),(AUXHI,sg*.982,aux_z(AUXHI)+u),.034 if u>.8 else .018,'亮钢',10)
                    front([(6.308,GK-.166),(AUXHI,GK-.166),(AUXHI,GK+.182),(6.308,aux_z(6.308)+.188)],y,.168,'梯厅砖')
                    for i in range(5):
                        x=AUXLO+.89+i*1.979
                        box(x,sg*1.062,aux_z(x)+.637,.35,.028,.117,'灰钢管')
                        box(x,sg*1.041,aux_z(x)+.658,.29,.019,.071,'白灯')
                box(6.402,0,-.402,.19,2.496,.447,'车库顶')
                box(6.407,0,.042,.183,2.495,.554,'梯厅砖')
                box(6.401,0,.596,.227,2.521,.086,'赤花岗石')
                with at(6.278,0,-90):
                    box(0,0,.211,1.765,.021,.264,'墨蓝')
                    for dx in (-.27,.27):
                        beam((dx-.139,-.019,.412),(dx,-.019,.28),.031,.031,'象牙瓷')
                        beam((dx,-.019,.28),(dx+.139,-.019,.412),.031,.031,'象牙瓷')
                box(AUXLO-.095,0,.057,.161,2.019,.012,'石墨')
                for j in range(49):box(AUXLO-.095,(j-24)*.041,.069,.148,.015,.005,'铝青')
            walked.ob['说明']='西南侧较窄开口。走向参照航拍，内侧踏步、宽度、用途均推定。'
            with batch('西南窄坡 | 地下平台与步行区'):
                for i in range(6):
                    box(9.647,-1.935+.652*i,GK+.008,1.682,.211,.009,'标线白')
                for x in (8.432,10.89):
                    for y in (-1.762,1.887):
                        post(x,y,GK,.147,.062,'橡胶黑',14)
                        post(x,y,GK+.05,.082,.751,'灰钢管',14)
                        for z in (.37,.627):post(x,y,GK+z,.084,.096,'缓冲橙',14)
                        post(x,y,GK+.793,.092,.034,'哑银',14)
                box(9.66,-.433,-.621,1.735,.134,.064,'灰钢管')
                box(9.66,-.433,-.651,1.641,.112,.031,'白灯')
                for x in [8.938,10.384]:post(x,-.433,-.557,.01,.258,'哑银',8)
            floodlight('坡底平台灯',(9.66,-.433,-.694),(9.58,-.413,GK),123,1.634,.343,(.94,.987,1.))
def west_paving(g):
    with using(SCHROOT,COURTCOL):
        with batch('采光庭院 | 西侧铺装、侧窗与树池'):
            # Close the superseded centre cut, tying its paving into the existing apron.
            box(-7.171,56.98,-4.135,12.241,6.302,4.184,'base')
            box(-7.162,56.98,.047,12.256,6.304,.021,'paving')
            for k in range(10):
                box(-12.859+k*1.267,56.98,.068,.012,6.251,.002,'grout')
            for k in range(5):
                box(-7.178,56.98+(k-2)*1.237,.068,12.182,.012,.002,'grout')
            # The front edge of the raised garden is built with the two separate stairs.
            plate(-1.928,50.167,.054,1.582,2.657,.338,.18,'面砖红')
            plate(-1.928,50.167,.389,1.682,2.73,.071,.2,'赤花岗石')
            plate(-1.928,50.167,.458,1.372,2.465,.046,.129,'soil')
            hedge(-1.928,50.167,1.257,2.265,.363,.502,'berries')


# 圈注定位以北排梯厅和天窗为锚。保留原树种，将根部及树池移到坡道以外。
def drive_landscape():
    root=find(SCHROOT)
    # The aerial view shows this island against the gate building, leaving the lane
    # and the turning area in front of the ramp open. Transfer its whole kerb and hedge.
    island=find('教学组团 | 梯田花园、桂花树与绿篱')
    def corner(x,y):return 29.785-(y-132.334)*.793,142.487+(x-38.296)*.953
    for v in island.data.vertices:
        x,y,z=v.co
        if 33.21<x<43.377 and 129.133<y<135.58:
            v.co=(*corner(x,y),z)
    island.data.update()
    prune(find('行道树 | 石材树池与铸铁格栅'),lambda p,d,lo,hi,m:abs(p[0]-37.994)<.891 and abs(p[1]-130.979)<.891)
    for o in S.objects:
        if o.type!='MESH' or '共享枝叶' not in o.data.name:continue
        x,y,z=o.matrix_world.translation
        if not o.parent and 35.43<x<41.21 and abs(y-132.334)<.016:
            o.location=(*corner(x,y),z)
        elif abs(x-37.994)<.011 and abs(y-130.979)<.011:
            o.location=(50.287,151.231,.349)
            o.scale*=.574
        elif abs(x-38.775)<.03 and abs(y-132.364)<.03:
            o.location=(30.025,144.869,.431)
            o.scale.x*=.688;o.scale.y*=.701;o.scale.z*=.966
        elif abs(x-36.373)<.027 and abs(y-137.679)<.027:
            o.location=(30.162,140.491,.431)
            o.scale.x*=.605;o.scale.y*=.612;o.scale.z*=.938
        elif abs(x-46.156)<.017 and abs(y-144.96)<.017:
            o.location=(46.26,149.188,.35)
            o.scale.x*=1.162;o.scale.y*=1.157
        elif abs(x-39.451)<.065 and abs(y-143.772)<.065:
            o.location=(41.611,153.182,.351);o.scale*=.937
        elif abs(x-41.86)<.068 and abs(y-149.463)<.068:
            o.location=(41.55,149.648,.351);o.scale.x*=1.085;o.scale.y*=1.129
        elif abs(x-48.644)<.04 and abs(y-144.874)<.04:
            assert o.parent==root
            u,v=rot(47.574-20,139.227-86,39)
            dx,dy=u-o.location.x,v-o.location.y
            pool=find('内庭 | 树池、步道与坐凳')
            moved=0
            for vert in pool.data.vertices:
                if abs(vert.co.x-o.location.x)<1.045 and abs(vert.co.y-o.location.y)<1.045:
                    vert.co.x+=dx;vert.co.y+=dy;moved+=1
            assert moved==16,moved
            pool.data.update()
            o.location=(u,v,.468)
            o.scale.x*=1.111;o.scale.y*=1.097;o.scale.z*=1.509
    with using(None,COURTCOL):
        with batch('北排梯厅外 | 树岛、接坡铺地与侧向排水'):
            # Flared kerbs return to the existing lane, without a step across the drive.
            ps=[(33.39,140.035),(35.3,140.12),(36.616,141.109),(37.352,141.57),
                (39.383,141.653),(39.383,148.229),(37.438,148.258),
                (36.041,148.722),(35.447,149.321),(33.39,149.321)]
            top=[(x,y,.084+min(1.,max(0.,(DRX-x)/5.4))*.011) for x,y in ps]
            extrude([(x,y,-.05) for x,y in ps],top,'mall')
            for sg in (-1,1):
                curve=[(x,DRY+sg*dy) for x,dy in
                       [(38.499,5.414),(38.501,4.653),(38.578,4.212),(38.764,3.826),
                        (39.035,3.516),(39.42,3.227)]]
                ribbon(curve,.046,.217,'stone',.212)
            # Paved through-lane. Two grey-green margins stop at the driveway.
            contour=[(31.78,137.581),(32.309,130.014),(33.452,126.498),(36.639,121.892),
                     (39.553,122.674),(39.471,140.742),(38.619,141.861),(38.395,147.944),
                     (39.399,148.254),(39.343,154.316),(39.16,156.286),(38.80,157.518),
                     (38.07,158.552),(36.913,159.26),(35.275,159.591),(32.76,159.829),
                     (31.56,159.827),(32.026,155.605),(31.99,147.641)]
            pad(contour,.009,.091,'mall')
            ribbon([(38.955,140.612),(38.955,133.05),(39.073,125.746),(39.437,123.011)],.101,1.355,'停车灰',.009)
            ribbon([(32.346,147.026),(32.418,137.752),(32.749,131.109)],.101,.558,'停车灰',.01)
            for x,y in [(38.22,138.516),(38.272,134.395),(38.294,130.197),(38.403,125.687)]:
                box(x,y,.111,.274,.469,.009,'灰钢管')
                for k in range(8):box(x,y+.052*(k-3.5),.119,.225,.022,.004,'石墨')
            for k in range(7):
                t=34.01+.714*k
                box(t,DRY,.094-(t-34.01)*.00203,.012,5.651,.003,'grout')
            for sg in [-1,1]:
                box(37.918,DRY+sg*2.659,.088,1.242,.193,.012,'石墨')
                for k in range(22):box(37.918+(k-10.5)*.054,DRY+sg*2.659,.098,.02,.179,.007,'灰钢管')
            # Ground continuous below the front piers and around the two beds.
            box(44.87,139.537,.008,16.653,4.894,.068,'paving')
            box(46.726,151.197,.008,15.831,6.738,.068,'paving')
            box(53.497,140.098,.008,2.421,3.753,.067,'paving')
            for x,y,w,d in [(45.637,151.26,13.303,5.932),(41.136,139.784,3.324,3.945)]:
                plate(x,y,.046,w,d,.196,.542,'梯厅砖')
                plate(x,y,.239,w-.038,d-.033,.074,.514,'赤花岗石')
                plate(x,y,.307,w-.359,d-.354,.047,.41,'moss')
                for j in [-1,1]:
                    hedge(x,y+j*(d/2-.504),w-1.141,.491,.488,.353,'hedge' if j<0 else 'berries')
            for x in (40.141,42.005,44.649,48.065,51.093):
                box(x,148.04,.057,.019,1.095,.028,'grout')
            for x,y in [(44.85,139.616)]:
                plate(x,y,.039,2.156,3.836,.214,.296,'梯厅砖')
                plate(x,y,.252,2.016,3.651,.104,.258,'soil')
                hedge(x,y,1.712,3.348,.647,.355,'hedgeL')
            # Keep the triangular paving at the entrance, next to the original stair.
            pad([(48.171,137.323),(52.412,137.323),(51.951,134.868),(48.351,131.635),
                 (45.31,135.249),(42.337,137.428)],.004,.07,'paving')
def finish_driveway():
    SEED.seed(621363)
    bpy.context.view_layer.update()
    g=next(o for o in S.objects if o.name.startswith('教学楼 | 地下一层') and o.type=='EMPTY')
    st=next(o for o in find('圆窗梯厅 / 北排').children if ' | 墙身与真实圆洞' in o.name and o.type=='MESH')
    wing=next(o for o in S.objects if o.name.startswith('教学楼 | 北排 | 架空楼板、墙基和天沟') and o.type=='MESH')
    # Clear the actual curved path beneath the raised landing without extending a rectangular pit.
    sections=[(DRX,DRX+DRTURN+.35,DRY-2.809,DRY+2.809)]
    for i in range(7):
        pts=[drive_xy(t,v) for t in (DRTURN+i*1.174,DRTURN+(i+1)*1.174) for v in (-2.798,2.798)]
        sections.append((DRX+min(u for u,v in pts)-.03,DRX+max(u for u,v in pts)+.03,
                         DRY+min(v for u,v in pts)-.03,DRY+max(v for u,v in pts)+.03))
    for label in ['沙盘 | 分层基座与金属细边','校地 | 街区边界','校内道路 | 主轴、转角和侧巷']:
        cut_xy(label,[(AUXLO,GX0+.007,44.334,46.831)],required=False)
        cut_xy(label,sections,world_axis=True)
    cut_xy(st,sections,world_axis=True)
    cut_xy(wing,[(-5.92,.954,70.086,76.058)])
    # Shift the first suspended fitting away from the descending ramp, keeping its suspension.
    lamps=next(o for o in S.objects if o.name.startswith('地下层 | 吊装灯带与支架'))
    for v in lamps.data.vertices:
        if abs(v.co.y-74.084)<.17 and abs(v.co.x-2.531)<1.24:v.co.x+=1.926
    lamps.data.update()
    for o in g.children:
        if o.type=='LIGHT' and abs(o.location.y-74.084)<.1 and abs(o.location.x-2.531)<.1:o.location.x+=1.926
    north_drive()
    secondary_access(g)
    west_paving(g)
    west_garden_return()
    drive_landscape()
    with using(None,'10  日光与机位'):
        portal('台阶与采光庭院',(28.176,125.182,10.12),(56.875,132.765,9.726),29.731,.002,31)
        portal('停车场坡道',(40.31,144.338,2.534),(54.61,144.94,.546),25.841,-.021,35)
    north_street()
    north_roof_detail()
    S['车库主入口']='北排西端圆窗梯厅旁，树荫下的短坡朝楼内下降。入口与下坡位置按两次用户标注。西南窄坡的具体功能待核实。'
    bpy.context.view_layer.update()



# Raised landing visible just beyond the bed that separates the two flights.
def diagonal_guard(a,b,z):
    x,y,angle,d=between(a,b);n=max(2,round(d/.824))
    with at(x,y,angle,z):
        for h in (.092,.706):
            stick((-d/2,0,h),(d/2,0,h),.031,'亮钢',10)
        for i in range(n+1):
            u=-.5*d+i*d/n
            post(u,0,.001,.027,.706,'灰钢管',10)
            post(u,0,.002,.048,.038,'亮钢',9)
            if i<n:
                stick((u,-.007,.097),(u+d/n,-.007,.699),.016,'灰钢管',9)
                stick((u,.014,.699),(u+d/n,.014,.097),.016,'灰钢管',9)
def west_garden_return():
    slab=next(o for o in S.objects if o.name.startswith('顶板花园 | 侧向窗带、外阶与入口台阶'))
    # Retain the rest of the garden, changing the guard only along the rebuilt edge.
    prune(slab,lambda p,d,lo,hi,m: hi[0]<-.61 and lo[2]>1.941 and hi[2]>1.954 and m in ('灰钢管','亮钢'))
    # Trim the concealed corner of the support where it used to project through the tunnel.
    cut_xy(slab,[(-3.065,-1.072,69.478,70.219)],z0=-.123,z1=1.301)
    with using(SCHROOT,COURTCOL):
        with batch('北排西端 | 分向外阶、三角花池与庭院入口') as deck:
            x0=-4.638
            x1=-8.238
            y1=56.401;y0=53.064;y=(y1+y0)/2
            apron=[(x0,52.319),(-1.045,52.319),(-1.045,63.681),(x0,60.768)]
            pad(apron,.048,1.858,'梯厅砖')
            pad(apron,1.905,.043,'防滑地砖')
            # Match the oblique return, with the edge tucked just below its tread.
            cheek=[(-1.047,64.341),(-1.047,67.283),(-2.959,68.919),(-4.055,68.044)]
            pad(cheek,.071,1.835,'梯厅砖')
            pad(cheek,1.904,.043,'防滑地砖')
            for yj in [52.89,54.402,55.921,57.44,58.959,60.478]:
                box(-2.851,yj,1.95,3.556,.011,.002,'joint')
            for xj in [-3.38,-2.14]:
                box(xj,56.463,1.95,.012,8.212,.002,'joint')
            with at(x1,y,-90):
                steps(0,0,.071,y1-y0,3.601,1.879,11,'steps','灰釉')
                for sx in [-1,1]:
                    with at(sx*1.799,0,90):
                        front([(0,.042),(3.628,.042),(3.628,2.142),(0,.317)],0,.239,'梯厅砖')
                        beam((0,0,.342),(3.64,0,2.142),.273,.083,'赤花岗石')
            diagonal_guard((x0+.048,56.597),(x0+.048,60.679),1.949)
            metal_rail((-.953,46.874),(-.953,52.387),1.949,.849,spacing=.876)
            metal_rail((-.953,52.387),(x0+.048,52.387),1.949,.849,spacing=.876)
            metal_rail((x0+.048,52.387),(x0+.048,52.894),1.949,.849,spacing=.876)
            # Sloped planter between the stair faces. Levels follow the adjacent treads.
            a=(-7.870,58.159);b=(-4.667,60.726)
            c=(-4.667,56.587);d=(-8.164,56.587)
            def rise(x):return .293+1.839*min(1,max(0.,(x-x1)/(x0-x1)))
            ps=[d,c,b,a]
            extrude([(u,v,.05) for u,v in ps],[(u,v,rise(u)) for u,v in ps],'面砖红')
            for u,v in zip(ps,ps[1:]+ps[:1]):
                beam((*u,rise(u[0])+.027),(*v,rise(v[0])+.027),.144,.077,'赤花岗石')
            SEED.seed(9483)
            for i in range(10):
                u=-7.814+i*.323
                l=56.752;r=58.04+(u+7.87)*.795
                box(u,(r+l)/2,rise(u)-.065,.35,r-l,.146,'soil')
                hedge(u,(r+l)/2,.36,r-l,.351,rise(u)+.053,'berries')
            for j,(u,v) in enumerate([(-6.471,57.924),(-5.319,58.875)]):
                post(u,v,rise(u),.046,.723,'bark',9)
                for i in range(24):
                    a=i*2.4
                    ball(u+.314*cos(a),v+.287*sin(a),rise(u)+.861+.298*cos(1.147*i),.277,.241,.252,
                         ('leaf02','leaf04','leaf03')[i%3],7,5)
            # Low hedge to the other side of the garden steps.
            for i in range(8):
                x=x1+.225+i*.446
                h=rise(x)
                box(x,52.341,.049,.458,.964,h-.049,'梯厅砖')
                box(x,52.341,h,.459,.977,.076,'赤花岗石')
                box(x,52.341,h+.074,.453,.821,.042,'soil')
                hedge(x,52.341,.474,.724,.368,h+.086,'hedge')
            # Existing paving extends to both flights. Finish the meeting of the two grades.
            pad([(-11.689,60.314),(-10.19,56.28),(-8.144,54.135),(-7.774,58.314),(-10.809,62.039)],.013,.059,'paving')
        deck.ob['参考']='照片可见分向台阶、三角种植池和交叉金属栏杆。平台深度、踏步数及其背面构造按比例估计。'



# 体育馆前阶 · 据 2019 校庆正面航拍和南门斜照判断转折关系。标高、进深及级数为估算。
# 局部原点高出全局 0.10 m。首阶从 +0.114 m 广场起步，半层平台分流，左右横跑各上半层。
def forecourt_stairs():
    grade,top=.014,5.59
    mid=(grade+top)/2
    front_y,join_y,edge_y=-31.08,-27.82,-25.47
    half,end,outer=4.39,9.91,13.36
    with batch('体育馆 | 扇形大阶梯',.012) as stair:
        def flank(t):
            return (half+3.584*(1-t)**2.04,front_y-3.677*(1-t),grade+(mid-grade)*t)
        def point(t,u):
            x,y,z=flank(t)
            return x*u,y-.683*(1-t)*(1-u*u),z
        # The arc straightens into the edge of the broad intermediate landing.
        for i in range(16):
            a,b=i/16,(i+1)/16
            Z=flank(b)[2]
            row=[point(a,j/14)[:2] for j in range(-14,15)]
            nxt=[point(b,j/14)[:2] for j in range(-14,15)]
            pad(row+nxt[::-1],-.119,Z+.119,'steps')
            ribbon(row,Z-.031,.062,'ivory',.034)
            ribbon([(u,v+.074) for u,v in row],Z,.017,'steel',.002)
        box(0,(front_y+join_y)/2,-.126,2*half,join_y-front_y,mid+.126,'steps')
        for j in range(-5,6):
            box(j*.8,(front_y+join_y)/2,mid,.009,join_y-front_y-.025,.002,'grout')
        for s in (-1,1):
            for i in range(40):
                x,y,z=flank(i/40);X,Y,Z=flank((i+1)/40)
                curve=[(s*x,y),(s*(x+.249),y),(s*(X+.249),Y),(s*X,Y)]
                if s<0:curve=curve[::-1]
                extrude([(u,v,-.112) for u,v in curve],
                        [(u,v,(z if v==y else Z)+.963) for u,v in curve],'gymWhite')
                beam((s*(x+.124),y,z+.975),(s*(X+.124),Y,Z+.975),.295,.078,'ivory')
            for j in range(9):
                x,y,z=flank(j/8)
                stick((s*(x+.04),y,z+.861),(s*(x-.129),y,z+.861),.018,'steel',8)
            rod([((x-.126)*s,y,z+.877) for x,y,z in (flank(i/32) for i in range(33))],.036,'aluminium',10)
        def terrace_slab(x1,x2,y1,y2,finish='gymWhite'):
            w,d=x2-x1,y2-y1
            box((x1+x2)/2,(y1+y2)/2,top-.787,w,d,.745,finish)
            box((x1+x2)/2,(y1+y2)/2,top-.042,w,d,.042,'ledge')
        # Projecting terrace with a central guard over the drop between the two flights.
        terrace_slab(-22.048,22.048,edge_y,-24.25)
        terrace_slab(-outer,outer,join_y,edge_y)
        rail(0,join_y+.092,top,end*2,1.1,1.25,'aluminium',3)
        box(0,join_y+.089,-.094,end*2,.183,top-.692,'gymWhite')
        for j in range(-12,13):
            box(j*.78,join_y-.007,mid,.009,.011,top-mid-.781,'joint')
        box(0,join_y-.009,top-.087,end*2,.018,.055,'ivory')
        def fascia(x0,x1,y):
            x,w=(x0+x1)/2,x1-x0
            box(x,y,top-.864,w,.235,1.871,'gymWhite')
            for h in (-.302,.537):box(x,y-.125,top+h,w,.025,.273,'gymBrick')
            box(x,y,top+1.007,w+.014,.281,.061,'ivory')
        for s in (-1,1):
            x1,x2=sorted((s*end,s*outer))
            terrace_slab(x1,x2,front_y,join_y)
            # 16 risers, carried by the inclined slab. Ground access remains behind the columns.
            with at(s*half,(front_y+join_y)/2,-s*90,mid):
                stair_run(0,0,0,join_y-front_y,end-half,top-mid,16,'steps','gymWhite',(),True)
            for a,b in [(-.839,1.006),(1.006,1.061)]:
                front([(s*half,mid+a),(s*end,top+a),(s*end,top+b),(s*half,mid+b)],
                      front_y-.102,.265 if a<0 else .312,'gymWhite' if a<0 else 'ivory')
            for j in range(5):
                t=j/4
                x=s*(half+(end-half)*t);z=mid+(top-mid)*t
                stick((x,front_y+.022,z+.835),(x,front_y+.163,z+.835),.021,'steel',9)
            stick((s*half,front_y+.163,mid+.869),(s*end,front_y+.163,top+.869),.036,'aluminium',10)
            fascia(x1,x2,front_y-.102)
            fascia(*sorted((s*outer,s*22.048)),edge_y+.032)
            for a,b,x in [(front_y-.21,edge_y+.048,outer),(edge_y-.073,-24.119,21.945)]:
                box(s*x,(a+b)/2,top-.833,.216,b-a,1.845,'gymWhite')
                box(s*x,(a+b)/2,top+1.012,.258,b-a,.056,'ivory')
                for dz in [-.302,.537]:box(s*(x+.117),(a+b)/2,top+dz,.025,b-a,.273,'gymBrick')
            # Beneath the landing the shallow return has a window, louvres and a split unit.
            for y in [-30.353,-25.174]:
                box(s*12.555,y,-.078,.741,.691,top-.701,'gymWhite')
                box(s*12.555,y,-.076,.826,.775,.638,'stone')
            box(s*8.58,-29.518,-.113,3.776,2.838,2.906,'gymWhite')
            with at(s*8.58,-30.965):
                fen(0,0,.796,2.901,1.684,4,'iron','g2',.366,True,.113,.069)
                finned_unit(-s*1.786,-.001,.443,.973)
            # Open approach from the sides, visible below the outer corners in the aerial photograph.
            box(s*17.39,-24.808,top-.975,8.431,.342,.191,'gymWhite')
            box(s*20.618,-24.731,-.128,.613,.571,top-.732,'gymWhite')
            box(s*20.618,-24.731,-.13,.739,.722,.714,'stone')
        # Divisions in the stone paving are flush and follow the shape of the projecting terrace.
        for j in range(-20,21):
            x=j*1.042
            y=front_y if end+.1<abs(x)<outer else join_y if abs(x)<outer else edge_y+.14
            box(x,(y-24.256)/2,top,.009,-24.256-y,.002,'grout')
        for j in range(7):
            y=-24.569-j*1.043
            if y>join_y:box(0,y,top,43.752 if y>edge_y else 26.43,.009,.002,'grout')
            else:
                for s in (-1,1):box(s*(end+outer)*.5,y,top,outer-end-.14,.009,.002,'grout')
    stair.ob['依据']='校庆正面航拍，2019 年。弧形下段至半层平台，左右横跑上二楼；上层露台中央为护栏。踏步数、级高、进深及下部用途为估算。'


# ── 体育馆 · 沿用原建筑的轴网，场内局部 +Y 朝主席台，+X 朝东看台 ──
GYROOT='体育馆  ·  正立面朝广场'
GYLOW='02a  体育馆一层'
GYMAIN='02b  二层内场与看台'
GYTOP='02c  桁架与声光设备'
GYSTG='02d  主席台与控制室'
GYMEET='02e  会场铺装与活动座席'
GYBALL='02f  球场与器械'
GF=.289
GH=5.59
def hall_materials():
    for k,c,r,m,f in [
      ('帷幕','714B3D',.91,0,54),('深褐幕','51322D',.92,0,48),('红毯','D34B46',.8,0,67),
      ('毯缝','A32D30',.91,0,26),('台毯','CE3331',.84,0,42),('丝绒','781229',.63,0,74),
      ('紫毯','59376E',.85,0,29),('看台','43434B',.66,.08,13),('踏步边','90618B',.66,.04,16),
      ('橘黄','FF942D',.34,0,0),('橙椅','F5812C',.33,0,0),('吸声','DED8CA',.77,0,43),
      ('桁架','E4E4E1',.4,.19,6),('馆墙','E4D7C7',.75,0,5),('赭木','782214',.28,.17,5),
      ('锦漆','531712',.3,.16,11),('胶椅','F9F6E8',.38,0,0),('折椅','312C30',.47,.07,44),
      ('功放','232029',.59,.05,72),('铁网','30313B',.68,.22,88),('灯架','24252B',.3,.6,0),
      ('显示框','AE9E91',.31,.6,0),('运动蓝','337CB3',.44,0,13),('深海蓝','145386',.47,0,18),
      ('护垫','2E695C',.47,0,22),('比赛红','AD2C27',.47,0,12),('运动绿','396A60',.48,0,15),
      ('暗红','8C3026',.63,0,14)]:
        uvmat(k,c,r,m,f,.08)
    for k,c,g in [('LED白','FCF7E8',2.2),('灯眼','FFFAEC',9.5),('LED金','FFE390',1.52),
                   ('LED红','FC5329',1.65),('蓝黑屏','151323',.21),('监看屏','255876',.85)]:
        uvmat(k,c,.46,glow=g)
        if hasattr(MATS[k],'cycles'):MATS[k].cycles.emission_sampling='NONE'
    for k,t in enumerate(['DAA35E','DFAC6D','DFB070','D39C57','D5A05E']):
        timbermat('运动木'+str(k),t,.16,1,.3)

def sports_portal(x,y,z,w,h,n,opened=(),mat='哑银'):
    # Horizontal transom and full-height pull handles. Clear central passage when open.
    with at(x,y,0,z):
        t=.092
        for s in [-1,1]:
            box(s*(w-t)/2,0,0,t,.19,h,mat)
            box(s*(w-t)/2,-.095,0,t+.047,.029,h+.054,'aluminium')
        H=min(2.68,h-.507)
        split=.13 if n==8 else 0
        dx=(w-2*t-split)/n
        if split:box(0,0,.018,split-.004,.162,H-.068,mat)
        window(0,0,H,w-2*t,h-H,n,mat,0,False,.077,.159)
        box(0,0,H-.049,w-.14,.18,.049,mat)
        box(0,0,0,w-.145,.21,.018,'灰钢管')
        for j in range(n):
            u=(j-(n-1)/2)*dx+(-.5 if j<n/2 else .5)*split
            # The two centre leaves swing out from separate side jambs.
            # For the 8-leaf upper entrance there are two open pairs.
            a=(-1 if j<2 else 1) if n==4 else (-1 if j%2==0 else 1)
            with at(u+a*dx*.5,0,a*84 if j in opened else 0):
                with at(-a*dx*.5,0):
                    channel(0,0,dx-.005,.024,H-.078,.077,mat,.058)
                    glaze(0,0,.075,dx-.11,H-.18,'蓝绿玻璃')
                    box(0,0,.072,dx-.108,.071,.126,mat)
                    box(0,0,1.13,dx-.11,.063,.046,'aluminium')
                    for s in [-1,1]:
                        hx=-a*(dx/2-.137)
                        for zz in [.92,1.48]:
                            stick((hx,s*.031,zz),(hx,s*.114,zz),.014,'亮钢',8)
                        post(hx,s*.116,.869,.023,.679,'亮钢',10)
                    for zz in [.2,1.38,H-.275]:post(a*dx*.475,-.032,zz,.019,.113,'亮钢',8)

def gym_ends():
    # Match the surviving portal, curved colonnade and all four corner blocks in the original.
    shell='体育馆 | 结构、底层柱廊与四角塔'
    def infill(p,d,l,h,m):
        return (abs(d[0]-41.74)<.01 and d[2]>18) or (abs(abs(p[1])-20.04)<.012 and (abs(d[2]-7.44)<.01 or abs(d[2]-4.28)<.01))
    assert prune(shell,infill)==5
    def covered(p,d,l,h,m):
        x,y,z=map(abs,p)
        return (z<3.96 and y<20.806) or (5.57<z<9.79 and y<20.984 and (x<5.28 or 8.53<x<13.59)) or (10.59<z<12.6 and y<20.805 and x>4.52) or (15.39<z<20.51 and 19.77<y<19.895 and x<15.994)
    assert prune('体育馆 | 横窗、竖窗与入口玻璃',covered)>440
    glazed_lobbies()

def glazed_lobbies():
    with batch('体育馆 | 挑台两侧玻璃门厅、上亮与落地窗'):
        for angle in [0,180]:
            with at(0,0,angle):
                door=[((j+.5)*4.13,3.10,0.,3.51) for j in range(-5,5)]
                courses(-20.9,20.9,-20.04,.248,4.223,.69,door,'gymBrick')
                for x,w,a,h in door:
                    sports_portal(x,-20.362,GF,w,h-.041,4,(1,2) if abs(abs(x)-10.325)<.04 else (),'iron')
                    box(x,-20.371,.255,3.36,1.268,GF-.255,'steps')
                    # Plinth at local +0.255. One intermediate tread from each forecourt.
                    grade=.014 if angle==0 else -.033
                    landing=(.255+grade)/2
                    box(x,-21.645,grade-.054,3.153,.475,landing-grade+.054,'steps')
                    for d in (.051,.088):
                        box(x,-21.882+d,landing,3.032,.017,.0025,'灰钢管')
                openings=[(0,10.26,0,4.03)]+[(s*11.12,4.14,.74,3.92) for s in [-1,1]]
                courses(-15.909,15.909,-20.04,GH,4.754,1.017,openings,'gymWhite')
                sports_portal(0,-20.436,GH,10.26,4.03,8,(2,3,4,5))
                for s in [-1,1]:
                    window(s*11.12,-20.448,6.33,4.14,3.18,4,'steel',.72,True,.081,.143)
                    box(s*11.12,-19.523,6.275,4.29,.287,.062,'浅米瓷')
                openings=[(s*(6.58+j*3.72),3.58,.329,2.199) for s in [-1,1] for j in range(3)]
                courses(-15.908,15.908,-20.04,10.341,2.437,1.017,openings,'gymWhite')
                for x,w,z,t in openings:window(x,-20.462,z+10.341,w,t-z,3,'iron',0,False,.078,.17)
                box(0,-19.689,12.725,31.92,.506,2.821,'馆墙')
                for j in range(-3,3):
                    x=(j+.5)*5.28
                    window(x,-19.746,15.477,5.281,4.882,4,'iron',2.311,False,.098,.118,tint='蓝绿玻璃')
                for s in (-1,1):
                    box(s*20.625,-18.502,.246,.55,1.272,20.337,'gymBrick')
                    box(s*20.59,-19.454,.253,.574,1.31,5.33,'gymBrick')
                    box(s*20.829,-17.93,.229,.66,.313,20.37,'gymBrick')
        # The east gallery had an unguarded rear edge in the first pass.
        for x,w in [(0,14.66),(-16.522,3.927),(16.522,3.927)]:rail(x,24.126,GH,w,1.06,1.46,'aluminium',3)
        for k in (-1,1):
            for y in (-23.437,23.437):
                with at(k*21.958,y,90):
                    rail(0,0,GH,1.426,1.06,1.14,'aluminium',3)
            with at(k*21.429,0):
                for s in (-1,1):
                    rail(0,s*22.774,GH,1.108,1.06,1.17,'aluminium',3)


def hall_flank():
    # A continuous head and sill trace the original parabolic plan. Flat glazing seats in the reveals.
    def curve(d=0):return [(i*.56,-20.80-d-2.57*(1-(i/32)**2)) for i in range(-32,33)]
    def band(z,h,d,m,off=0):
        pad(curve(off+d)+curve(off)[::-1],z,h,m)
    band(-.13,.4,.96,'flint')
    for z,h,d,m in [(.265,.165,.79,'flint'),(3.88,.26,.61,'gymBrick'),(6.06,.26,.61,'gymBrick'),
                    (11.41,.26,.61,'gymBrick'),(13.02,.26,.61,'gymBrick'),(13.33,.89,.74,'gymBrick'),
                    (17.66,.42,.85,'ivory'),(18.08,2.14,.91,'gymBrick'),(19.72,.25,.98,'gymWhite'),
                    (20.22,.34,1.05,'gymBrick'),(20.56,.105,1.135,'ivory'),(.3,.21,1.26,'ledge'),(4.41,.21,1.26,'ledge')]:
        band(z,h,d,m)
    for j in range(8):
        p,q=curve(.218)[8*j],curve(.218)[8*j+8]
        U,V,A,L=between(p,q)
        with at(U,V,A):
            dense=0<j<7
            o=([(0,L-1.29,.772,3.611)] if dense else [])
            courses(-L/2-.035,L/2+.035,0,.253,GH-.253,.511,o,'gymWhite')
            if o:window(0,-.167,1.025,L-1.29,2.839,4,'steel',.5,True,.071,.17,tint='蓝绿玻璃')
            courses(-L/2-.036,L/2+.036,0,GH,14.22-GH,.511,[(0,L-1.28,1.04,5.21)] if dense else [],'gymWhite')
            if dense:window(0,-.164,6.63,L-1.28,4.17,4,'ivory',.958,True,.073,.224,tint='蓝绿玻璃')
            window(0,0,14.22,L+.04,3.44,4,'aluminium',1.12,False,.077,.17,tint='蓝绿玻璃')
            for x in [-L/2]+([L/2] if j==7 else []):
                box(x,-.355,.215,.72,.529,13.117,'gymBrick')
                box(x,-.355,13.329,.72,.573,.893,'rose')
                box(x,.224,.283,.59,.424,19.914,'馆墙')
    for s in [-1,1]:
        post(s*17.28,-22.18,.27,.275,17.9,'gymBrick',14)

def hall_outline(t=.04):
    rim=[(i*.56,20.8+t+2.57*(1-(i/32)**2)) for i in range(-32,33)]
    return [(-19.737,-20.82)]+[(x,-y) for x,y in rim]+[(19.737,-20.82),(19.737,20.82)]+rim[::-1]+[(-19.737,20.82)]

def hall_landing():
    with batch('二楼 | 大跨度楼板、楼梯井、边梁与门厅地坪'):
        cuts=[(x-1.712,x+1.712,14.251,20.384) for x in [-14.876,14.876]]
        slab_cuts(-19.094,19.094,-20.805,20.808,GH-.528,.50,'馆墙',cuts)
        slab_cuts(-18.985,18.985,-20.804,20.806,GH-.028,.028,'防滑地砖',cuts)
        for s in [-1,1]:
            with at(0,0,0 if s==1 else 180):
                pad([(-17.92,20.782)]+[(i*.56,20.86+2.57*(1-(i/32)**2)) for i in range(-31,32)]+[(17.92,20.782)],GH-.528,.528,'馆墙')
                box(0,19.046,GH-.862,26.33,.482,.334,'馆墙')
        for x in [-14.876,14.876]:
            for u in (-1,1):
                box(x+u*1.807,17.33,GH-.911,.188,6.502,.417,'馆墙')
            box(x,19.533,GF+(GH-GF)*.5-.202,3.43,1.778,.202,'灰磨石')
            stair_run(x-.864,14.251,GF,1.65,4.398,(GH-GF)/2,16,'灰磨石','馆墙',(-1,1),True)
            with at(x+.864,18.649,180):
                stair_run(0,0,GF+(GH-GF)/2,1.65,4.398,(GH-GF)/2,16,'灰磨石','馆墙',(-1,1),True)
            for u in [-1,1]:
                metal_rail((x+u*1.739,14.24),(x+u*1.739,20.46),GH,1.116,'亮钢')
                box(x+u*1.73,19.997,GF,.271,.382,(GH-GF)*.5,'馆墙')
            metal_rail((x-1.74,20.432),(x+1.74,20.432),GH)
            metal_rail((x-1.74,14.202),(x+.069,14.202),GH)
            box(x,20.481,GF,3.541,.148,GH-GF,'瓷裙')
            box(x,20.479,GH,3.54,.155,1.169,'浅灰浆')
            with at(x,20.356):
                box(0,0,GF+3.903,.846,.083,.494,'出口')
                typeset('二 层',0,-.043,GF+4.148,.57,'白灯')
        for u in (-1,1):
            for x in [-18.97,-11.477,-4.417,4.417,11.477,18.97]:
                box(x,u*20.684,GH,1.135,.45,13.59,'馆墙')

def glazed_sides():
    with batch('体育馆 | 弧面分格与可透视高窗'):
        for a in [-90,90]:
            with at(0,0,a):hall_flank()

def gymhall():
    hall_materials()
    for c,col in [(GYLOW,'02'),(GYMAIN,'02'),(GYTOP,'05'),(GYSTG,'03'),(GYMEET,'01'),(GYBALL,'04')]:
        section(c,'02  南门与体育馆',col)
    with using(GYROOT,'02  南门与体育馆') as g:
        g['实景依据']='二楼内场、镜框式主席台、橙色看台、紫色踏步、钢桁架、控制室、红毯与活动座席按校方活动和排球比赛照片复原。'
        g['推定']='一楼用途与器具、内部梯位、看台分区和排数、球场具体标线及出入口尺寸为示意。'
        # The rail and nosing materials are registered by finish_palette and school_inside.
        forecourt_stairs()
        gym_ends()
        discard('体育馆 | 两面弧窗与环带')
        glazed_sides()
        with at(0,0,90):
            with assembly('体育馆 | 主场轴线') as field:
                INSET['GY']=field
                with using(field,GYMAIN):hall_landing()
                for fn,col in [('sports_ground',GYLOW),('arena',GYBALL),('stands',GYMAIN),('deck',GYSTG),
                               ('ceiling',GYTOP),('assembly_seats',GYMEET)]:
                    if fn in globals():
                        log('体育馆 / '+fn)
                        with using(field,col):globals()[fn]()
                portal('体育馆二层',(-8.791,-9.163,GH+1.89),(.68,11.245,GH+3.69),20.764,.051)
                portal('舞台望向看台',(-7.85,14.91,GH+2.169),(9.794,-8.835,GH+3.31),20.032,.046)
                portal('主席台与校名',(-8.73,13.462,GH+1.867),(-6.456,17.724,GH+1.542),47.46,.009)
                portal('从广场进入体育馆',(-26.311,-1.11,GH+.926),(-14.29,.28,GH+2.155),22.71,.067)
                portal('体育馆一层',(-10.693,-7.683,GF+1.637),(-6.074,1.158,GF+1.16),23.79,-.045)
                portal('东看台', (15.373,-8.871,GH+4.578),(-3.796,4.613,GH+1.463),17.74,.054)
                if 'sports_views' in globals():sports_views()



# 底层未取得平面图。采用可进入的柱网与独立的乒乓球训练器材示意。
def ping_table():
    for s in (-1,1):
        with at(0,0,0 if s<0 else 180):
            box(0,-.686,.732,1.525,1.367,.028,'深海蓝')
            box(0,-.686,.691,1.504,1.352,.041,'墨蓝')
            box(0,-1.359,.76,1.524,.02,.0015,'板书')
            for k in [-1,1]:
                box(.752*k,-.688,.76,.02,1.364,.0015,'板书')
                box(.693*k,-.685,.624,.037,1.276,.067,'墨蓝')
                beam((.401*k,-.185,.201),(.565*k,-1.151,.653),.044,.044,'灰钢管')
                box(.405*k,-.198,.141,.046,.061,.52,'墨蓝')
                box(.569*k,-1.169,.031,.048,.057,.627,'墨蓝')
                box(.569*k,-1.169,.003,.058,.068,.041,'黑檀')
                stick((k*.396,-.353,.053),(k*.447,-.353,.053),.052,'黑檀',10)
                box(k*.418,-.344,.098,.037,.052,.064,'哑银')
            box(0,-1.153,.261,1.144,.041,.064,'铝青')
            box(0,-.215,.128,1.1,.361,.063,'铝青')
            box(0,-.681,.76,.004,1.357,.0018,'教室白')
            post(.891,0,.646,.011,.272,'墨蓝',8)
            box(.8,0,.666,.211,.044,.03,'铝青')
            post(.848,0,.621,.006,.052,'亮钢',6)
    for j in range(9):box(0,0,.763+j*.017,1.784,.003,.0023,'黑檀')
    for j in range(93):box((j-46)*.0192,0,.759,.0022,.003,.151,'黑檀')
    box(0,0,.898,1.805,.009,.0145,'象牙瓷')
def ping_set():
    with at(.363,-.921,24):
        pad(ellipse(0,0,.155,.167,24),.762,.011,'榉木')
        pad(ellipse(0,0,.156,.169,24),.773,.003,'比赛红')
        plate(0,-.114,.762,.032,.126,.023,.01,'深榉')
    ball(.061,-1.183,.782,.02,.02,.02,'胶椅')
    ball(.166,-1.035,.782,.02,.02,.02,'胶椅')
def sports_divider():
    for s in (-1,1):
        box(s*1.114,0,.017,.031,.028,.727,'灰钢管')
        box(s*1.114,0,.006,.059,.316,.026,'黑檀')
    box(0,0,.717,2.255,.029,.03,'灰钢管')
    box(0,0,.099,2.206,.033,.621,'运动绿')
    for s in (-1,1):
        with at(0,0,180 if s<0 else 0):
            box(0,-.017,.64,2.192,.002,.009,'豆绿')
            box(0,-.017,.142,2.192,.002,.009,'豆绿')
            inscribe('姜堰中学',0,-.02,.396,.134,.066,'板书',2)
def gym_bench():
    for j in range(5):
        box(0,(j-2)*.071,.398,2.3,.064,.039,'课桌')
    for x in [-.89,0,.89]:
        box(x,0,.36,.049,.354,.041,'铝青')
        for s in [-1,1]:
            beam((x,.113*s,.383),(x,.163*s,.033),.038,.041,'铝青')
            box(x,.163*s,0,.051,.052,.03,'黑檀')
    for s in [-1,1]:
        box(0,.121*s,.342,2.164,.033,.048,'铝青')
def sports_ground():
    with batch('体育馆 | 一楼地面、框架、通风管和座凳'):
        pad(hall_outline(.031),.25,GF-.25,'展厅地坪')
        for x in [-12.54,-4.18,4.18,12.54]:
            box(x,0,4.395,.443,41.59,.668,'教室白')
            for y in [-16.52,-8.26,0,8.26,16.52]:
                box(x,y,GF,.636,.636,4.711,'教室白')
                box(x,y,GF,.667,.667,1.604,'青瓷裙')
                box(x,y,GF+1.596,.682,.682,.047,'铝青')
                box(x,y,GF,.694,.694,.112,'灰釉')
                box(x,y,4.092,.789,.789,.408,'浅灰浆')
                for s in [-1,1]:
                    with at(x+s*.319,y,-90 if s<0 else 90):
                        box(0,-.012,2.617,.309,.021,.36,'运动绿')
                        typeset('%02d'%(int(round((x+12.54)/8.36))*5+int(round((y+16.52)/8.26))+1),0,-.025,2.79,.221,'纸张')
        for y in [-16.52,-8.26,0,8.26,16.52]:
            box(0,y,4.461,25.321,.402,.595,'石膏')
            for s in [-1,1]:
                if y<14:box(s*16.067,y,4.44,7.077,.381,.612,'石膏')
        for x in [-13.761,13.761]:
            box(x,-3.684,3.994,.587,34.326,.337,'哑银')
            for j in range(14):
                y=-19.432+j*2.438
                box(x,y,3.965,.63,.052,.396,'灰钢管')
                for u in [-.301,.301]:
                    post(x+u,y,3.939,.013,1.13,'灰钢管',7)
                box(x,y+.59,3.978,.369,.524,.021,'石墨')
                for i in range(9):
                    box(x,y+.366+i*.054,3.966,.382,.017,.024,'哑银')
        for x in [-3.26,3.26]:
            stick((x,-22.98,4.265),(x,22.94,4.265),.047,'暗红',10)
            for i in range(-6,7):
                y=3.25*i
                post(x,y,4.249,.011,.818,'哑银',7)
                post(x,y,4.138,.018,.126,'黄铜',7)
                post(x,y,4.128,.046,.013,'哑银',8)
        for x in [-10.42,-6.3,-2.08,2.08,6.3,10.42,-16.454,16.454]:
            for j in range(-3,3):
                y=(j+.5)*7.23
                if abs(x)>15 and y>14:continue
                for s in [-1,1]:
                    post(x,y+s*.89,4.012,.014,1.067,'灰钢管',8)
                box(x,y,3.929,.249,2.651,.124,'教室白')
                for s in [-1,1]:box(x+s*.058,y,3.893,.06,2.597,.044,'青灯')
                floodlight('一层条灯',(x,y,3.865),(x,y,.234),123 if abs(x)>15 else 138,1.17,2.655,(.953,.974,1.))
        for s in [-1,1]:
            floodlight('馆内梯间顶灯',(s*14.876,17.37,9.663),(s*14.876,17.28,2.67),212,2.837,3.039,(1.,.956,.907))
            for k in [-1,1]:
                with at(s*19.456,k*10.325,90*s):
                    box(0,0,3.126,.79,.068,.323,'出口')
                    typeset('安 全 出 口',0,-.037,3.287,.591,'白灯',0,.188)
        for x in [-8.36,0,8.36]:
            for y in [-12.39,-4.13,4.13,12.39]:
                box(x,y,GF,6.465,7.88,.009,'运动绿')
                for v in [-1,1]:
                    box(x+v*3.211,y,GF+.009,.04,7.86,.0016,'豆绿')
                    box(x,y+v*3.919,GF+.009,6.38,.04,.0016,'豆绿')
    section('02a1  一楼训练器具（示意）',GYLOW,'04')
    for i,x in enumerate([-8.36,0,8.36]):
        for j,y in enumerate([-12.39,-4.13,4.13,12.39]):
            stamp('ping',ping_table,'训练球台 %02d'%(i*4+j+1),x,y,GF+.009)
            if (i+j)%3!=2:stamp('bat',ping_set,'球拍与白球',x,y,GF+.009,180*(j%2))
            if i<2:
                for t in [-1,1]:
                    stamp('greenstop',sports_divider,'挡球布',x+4.18,y+t*1.17,GF,90)
    for s in (-1,1):
        for y in (-14.476,-6.213,2.077,6.271):
            stamp('bench',gym_bench,'实木长凳',s*13.076,y,GF,90)
        for x in [-8.36,0,8.36]:stamp('bench',gym_bench,'场边长凳',x,s*18.565,GF,180)



GYN='02f1  排球网与裁判台'
PLAY=.012
CARPET=.026
def arena():
    with batch('比赛场地 | 纵向木地板'):
        for j in range(160):
            x=(j-79.5)*.125
            prev=-15.37;end=-15.37+RN.uniform(.48,2.568)
            while True:
                end=min(15.784,end)
                box(x,.5*(end+prev),GH,.12415,end-prev-.0013,PLAY,'运动木'+str(RN.randrange(5)))
                if end>15.782:break
                prev=end;end+=RN.uniform(1.427,2.338)
        for s in [-1,1]:
            box(s*10.061,.207,GH,.122,31.16,.013,'栗木')
            box(0,15.623*s+.207,GH,20.231,.085,.013,'栗木')
    with at(0,0,0,GH+PLAY):
        with batch('木地板 | 篮球油漆区、中心圆与排球标线'):
            ribbon([(-7.5,14),(7.5,14),(7.5,-14),(-7.5,-14)],.003,.051,'教室白',loop=True)
            pad(ellipse(0,0,3.59,3.59,72),.0012,0,'运动蓝')
            ribbon(arc(0,0,1.8,0,360,72),.0032,.05,'教室白')
            ribbon([(-7.676,0),(7.676,0)],.0038,.052,'教室白')
            for a in [0,180]:
                with at(0,0,a):
                    pad([(-2.45,8.2),(2.45,8.2),(2.45,14),(-2.45,14)],.0012,0,'运动蓝')
                    pad(arc(0,8.2,1.785,180,360,48),.0018,0,'运动蓝')
                    ribbon([(-2.45,14),(-2.45,8.2),(2.45,8.2),(2.45,14)],.0032,.05,'教室白')
                    ribbon(arc(0,8.2,1.8,180,360,42),.0032,.05,'教室白')
                    for j in range(11):ribbon(arc(0,8.2,1.8,16.36*j+2,16.36*j+9,4),.003,.05,'教室白')
                    ribbon([(6.6,14)]+arc(0,12.425,6.75,-12.102,-167.898,61)+[(-6.6,14)],.003,.05,'教室白')
                    ribbon([(1.25,12.8)]+arc(0,12.425,1.25,0,-180,32)+[(-1.25,12.8)],.003,.05,'教室白')
                    for sign in [-1,1]:
                        for j in range(5):ribbon([(sign*2.45,8.54+.93*j),(sign*2.71,8.54+.93*j)],.004,.043,'教室白')
            ribbon([(-4.5,-9),(4.5,-9),(4.5,9),(-4.5,9)],.005,.05,'纸张',loop=True)
            for s in [-1,1]:
                ribbon([(-4.5,s*3),(4.5,s*3)],.0054,.05,'纸张')
                for side in [-1,1]:
                    for j in range(5):
                        u=side*(4.691+j*.351)
                        ribbon([(u,3*s),(u+side*.15,3*s)],.005,.05,'纸张')
    section(GYN,GYBALL,'05')
    with at(0,0,0,GH+PLAY+.004):
        with batch('排球 | 立柱、海绵垫、球网及标志杆'):
            for s in (-1,1):
                with at(5.311*s,0):
                    post(0,0,0,.162,.053,'深海蓝',18)
                    post(0,0,.055,.047,2.519,'哑银',16)
                    post(0,0,.024,.112,2.084,'运动蓝',20)
                    for z in [.12,1.94,2.018]:post(0,0,z,.114,.038,'深海蓝',20)
                    box(.068*s,0,2.121,.082,.125,.144,'灰钢管')
                    post(0,0,2.526,.058,.044,'胶椅',16)
                    for z in (1.426,2.411):stick((0,0,z),(-s*.511,0,z),.005,'墨蓝',6)
                post(s*4.509,.01,1.455,.012,1.816,'胶椅',8)
                for j in range(9):post(s*4.509,.01,1.554+j*.2,.0124,.1,'朱漆',8)
                box(s*4.481,0,1.432,.05,.016,1.001,'教室白')
            for j in range(97):box((j-48)*.1,0,1.438,.006,.006,.986,'灯架')
            for k in range(11):box(0,0,1.432+k*.096,9.6,.006,.006,'灯架')
            box(0,0,2.363,9.66,.014,.068,'胶椅')
            box(0,0,1.43,9.66,.012,.048,'胶椅')
        with batch('排球 | 移动裁判台',.014):
            with at(6.042,0):
                for s in [-1,1]:
                    for x in [-.316,.31]:
                        post(x,s*.383,.068,.031,1.926,'深海蓝',10)
                        post(x,s*.383,.01,.063,.068,'黑檀',10)
                    rod([(-.316,s*.383,1.932),(-.316,s*.383,2.108),(.311,s*.383,2.108),(.311,s*.383,1.938)],.029,'运动蓝',10)
                    beam((.31,s*.383,1.399),(.684,s*.383,.063),.055,.058,'运动蓝')
                    box(-.02,s*.379,.293,.678,.063,1.681,'运动蓝')
                    box(.02,s*.41,.333,.573,.021,1.568,'深海蓝')
                box(-.304,0,.074,.104,.748,1.439,'运动蓝')
                for z in [.193,1.311,1.931]:
                    stick((-.317,-.384,z),(-.317,.384,z),.032,'深海蓝',10)
                box(0,0,1.32,.716,.837,.079,'运动蓝')
                box(0,0,1.394,.684,.784,.021,'黑檀')
                for j in range(5):box(.642-.069*j,0,.191+j*.249,.104,.744,.03,'运动蓝')

def sports_views():
    portal('排球场与东看台',(-9.327,-2.719,GH+1.883),(4.887,.581,GH+2.631),15.707,.052)
    portal('比赛场地全景',(-8.525,-16.769,GH+3.509),(.591,4.313,GH+1.386),19.737,.08)
    # Two static sports views, no drivers or handlers. Share visibility keyframes across the chairs.
    for col,initial in [(GYMEET,False),(GYN,True)]:
        action=None
        for ob in list(GROUPS[col].all_objects):
            assert ob is not None,col
            if action is None:
                for f,val in [(1,initial),(46,not initial),(48,initial)]:
                    ob.hide_viewport=val;ob.hide_render=val
                    ob.keyframe_insert(data_path='hide_viewport',frame=f)
                    ob.keyframe_insert(data_path='hide_render',frame=f)
                action=ob.animation_data.action
                action.name='体育馆 · '+('比赛器具' if initial else '活动桌椅')
            else:
                ad=ob.animation_data_create();ad.action=action
                ad.action_slot=action.slots[0]
                ob.hide_viewport=initial;ob.hide_render=initial



# 三面看台。环廊留在阶梯板下，南区较低，东区中段容纳控制室。
RT=.328
TD=.70
def orange_seat(mat):
    # Injection moulded continuous shell, hollow scrolled edge, steel pedestal
    box(0,.069,.049,.114,.137,.239,'灯架')
    box(0,.069,.008,.254,.17,.042,'功放')
    box(0,.031,.264,.327,.276,.053,'看台')
    rows=[]
    for v,z,w,bow in [(-.194,.286,.191,.049),(-.207,.327,.203,.035),(-.204,.36,.214,.018),
                        (-.169,.361,.217,.013),(.036,.322,.223,.044),(.093,.328,.223,.046),
                        (.142,.37,.223,.037),(.183,.572,.224,.029),(.204,.659,.219,.033),
                        (.215,.688,.193,.041),(.232,.69,.191,.041),(.247,.669,.206,.038),
                        (.217,.557,.212,.032),(.181,.354,.211,.029),(.148,.302,.202,.024),
                        (.063,.292,.204,.037),(-.105,.309,.197,.03),(-.169,.317,.189,.034),(-.179,.284,.19,.036)]:
        row=[]
        for j in range(-4,5):
            t=j/4
            row.append((t*w,v-bow*t*t if v>.09 else v+bow*t*t,z+(.025*t*t if z<.48 else -.016*t*t)))
        rows.append(row)
    strip_mesh(rows+[rows[0]],mat,True)
    for i in [0,-1]:
        B.put([r[i] for r in rows],[tuple(range(len(rows))) if i==-1 else tuple(reversed(range(len(rows))))],mat)
    box(0,.204,.608,.043,.027,.019,'浅米瓷')
def girder_seats(k):
    for j in range(k):
        with at((j-(k-1)/2)*.501,0):
            orange_seat('橘黄' if (j*11)%7>2 else '橙椅')
    box(0,.074,.076,k*.5,.107,.075,'灯架')
def row_seat(a,b,n,prefix,step=TD,south=False):
    w=b-a;k=int(w/.501)
    for j in range(n):
        t=(j+1)*RT
        with at((a+b)/2,(j+.5)*step,0,t):
            box(0,0,-.182,w,step,.182,'护垫' if south else '看台')
            box(0,-step/2+.077,-.327,w,.154,.163,'护垫' if south else '看台')
            box(0,-step/2+.017,-.027,w,.039,.026,'灯架')
            if j==0:box(0,-step/2+.039,-.346,w,.087,.313,'护垫')
            stamp('阶座'+str(k),lambda:girder_seats(k),prefix+' · 第%02d排'%(j+1),0,.083)
    for i in range(ceil(w/1.86)+1):
        x=a+.061+(w-.122)*i/ceil(w/1.86)
        beam((x,.173,.091),(x,step*n-.092,n*RT-.125),.091,.14,'灯架')
        for j in range(2,n+1,3):
            if not south and j>9:continue
            box(x,j*step-.285,0,.1,.126,j*RT-.162,'灯架')
        if n==12:
            box(x,step*n-.112,0,.114,.13,n*RT-.17,'灯架')
    # Solid backing below the seats, low ventilation grille and handrail.
    box((a+b)/2,step*min(7,n)-.113,0,w,.077,RT*min(7,n)-.158,'护垫')
    metal_rail((a+.039,-.193),(b-.039,-.193),.023,.82,'灰钢管',True,1.292)
def violet_aisle(a,b,n,step=TD,bar=0):
    for j in range(n*2):
        t=(j+1)*RT*.5;w=b-a
        box((a+b)*.5,(j+.5)*step*.5,t-.174,w,step*.5+.001,.174,'紫毯')
        box((a+b)*.5,j*step*.5+.026,t-.016,w-.047,.055,.018,'踏步边')
        if j%2:
            for x in [a+.119,b-.119]:box(x,j*step*.5-.003,t-.087,.057,.011,.022,'橙灯')
    with at(a,0,90):
        front([(0,-.043),(.02,.029),(n*step,n*RT-.058),(n*step,n*RT-.254),(.307,-.069)],-(b-a)/2,b-a,'紫毯')
    if bar:
        x=a+.042 if bar<0 else b-.042
        for j in range(n*2+1):
            z=(j+1)*RT/2
            post(x,j*step/2,z-.184,.015,.985,'灰钢管',8)
        for z in [.223,.797,.985]:
            stick((x,0,z),(x,n*step,z+n*RT),.046 if z>.81 else .019,'栗木' if z>.81 else '哑银',9)
def cooler():
    box(0,0,0,1.207,.541,1.953,'石膏')
    box(0,-.285,1.464,1.104,.055,.371,'功放')
    for i in range(6):box(0,-.308,1.519+i*.054,1.088,.067,.009,'石墨')
    shutter(0,-.283,.184,1.093,.75,'鹅绒灰',20)
    box(0,-.344,.183,.033,.012,.756,'石膏')
    box(0,-.293,1.157,.159,.055,.053,'石墨')
    box(.041,-.324,1.166,.025,.01,.024,'出口')
    box(0,0,0,1.254,.577,.113,'石墨')
def seats_side(east):
    f='东' if east else '西'
    s=1 if east else -1
    with at(9.726*s,0,-90*s,GH):
        with batch(f+'侧看台 | 梯级座架和下穿通道'):
            for a,b in [(-11.407,-4.991),(4.991,11.407)]:
                row_seat(a,b,12,f+'区')
            if east:row_seat(-3.813,3.813,6,'东区中段')
            else:
                for a,b in [(-3.813,-1.838),(1.838,3.813)]:row_seat(a,b,12,f+'区侧列')
                # A walk-through lobby. Only the upper tiers bridge this opening.
                for j in range(9,12):
                    t=(j+1)*RT
                    box(0,(j+.5)*TD,t-.224,3.676,TD+.002,.224,'看台')
                    box(0,j*TD+.089,t-.327,3.676,.178,.116,'看台')
                    stamp('阶座7',lambda:girder_seats(7),'西区 · 过厅上座',0,(j+.5)*TD+.081,t)
                for sgn in [-1,1]:
                    box(1.835*sgn,TD*4.61,0,.126,TD*9.19,3.037,'馆墙')
                    box(1.836*sgn,TD*4.61,0,.143,TD*9.19,1.13,'瓷裙')
                    box(1.835*sgn,TD*4.61,1.117,.15,TD*9.19,.074,'青铜')
                    box(1.834*sgn,0,0,.246,.183,3.53,'浅米瓷')
                    metal_rail((sgn*1.776,TD*7.584),(sgn*1.776,TD*8.951),3.027)
                box(0,TD*4.5,2.978,3.588,TD*9.06,.15,'教室白')
                box(0,0,3.103,3.807,.212,.467,'护垫')
                metal_rail((-1.861,.003),(1.861,.003),3.566)
                metal_rail((-1.809,TD*9+.026),(1.809,TD*9+.026),10*RT)
                for cy in [1.16,4.475,6.042]:
                    box(0,cy,2.936,1.545,.213,.054,'青灯')
                    floodlight('西门厅',(0,cy,2.873),(0,cy,0),89,1.78,.905)
                with at(0,-.119):typeset('安全出口',0,-.005,3.329,1.321,'白灯',0,.296)
            for a,b,bar in [(-12.425,-11.407,-1),(-4.991,-3.813,0),(3.813,4.991,0),(11.407,12.425,1)]:
                violet_aisle(a,b,12,bar=bar)
            for low,high in [(-12.43,-3.776),(3.776,12.43)] if east else [(-12.43,12.43)]:
                box((low+high)*.5,8.999,12*RT-.182,high-low,1.209,.182,'看台')
                metal_rail((low,9.511),(high,9.511),12*RT,1.082,'灯架',False,1.8)
            for q in [-1,1]:
                metal_rail((12.391*q,8.375),(12.391*q,9.559),12*RT,1.054,'哑银')
                for x in [5.413,10.814]:
                    stamp('cooler',cooler,'看台立柜空调',q*x,8.93,RT*12)
            for x in [-9.533,-3.141,3.141,9.533]:
                box(x,7.745,2.764,1.588,.241,.078,'白灯')
                floodlight('看台下过厅',(x,7.75,2.654),(x,7.75,0),95,1.471,.915)
        with batch(f+'区 | 吸声墙、分段窗帘与区牌'):
            for x in [-15.312,-12.798,-4.641,4.641,12.798,15.312]:
                box(x,9.227,4.092,.597,.795,9.557,'馆墙')
                box(x,8.811,4.132,.642,.075,9.459,'吸声')
            for x,w in [(-14.07,2.02),(-8.754,7.878),(0,8.974),(8.754,7.878),(14.07,2.023)]:
                blind(x,9.041,4.128,w,9.334,'深褐幕' if east else '帷幕',round(w*2.953),.113,.026)
                box(x,9.035,13.39,w,.233,.177,'铝青')
            for x,name in [(-12.93,'一区'),(12.93,'二区')]:
                box(x,8.113,6.92,4.283,1.583,.852,'馆墙')
                inscribe(f+name,x,7.311,7.351,.412,.433,'朱漆',2)
                for t in [-1,1]:box(x+t*1.852,8.715,6.312,.276,.373,7.299,'吸声')
            for u in [-7.516,7.516]:
                box(u,8.851,4.029,.264,.332,9.226,'吸声')
def stands():
    seats_side(True)
    seats_side(False)
    with at(0,-16.722,180,GH):
        with batch('南区 | 端面低看台、栏杆与棕色遮光帘'):
            for a,b in [(-13.412,-5.147),(-4.108,4.108),(5.147,13.412)]:
                row_seat(a,b,5,'南区',.692,True)
            for a,b,bar in [(-14.475,-13.412,-1),(-5.147,-4.108,0),(4.108,5.147,0),(13.412,14.475,1)]:
                violet_aisle(a,b,5,.692,bar)
            box(0,4.127,5*RT-.173,28.939,1.334,.173,'护垫')
            for x in [-14.396,14.396]:metal_rail((x,3.472),(x,4.742),5*RT)
            metal_rail((-14.411,4.716),(14.411,4.716),5*RT,1.147,'灯架',False,1.62)
            for s in [-1,1]:
                for x in [5.35,13.743]:
                    stamp('cooler',cooler,'南区空调',s*x,4.362,RT*5)
                    inscribe('南区',x*s,4.033,RT*5+1.148,.235,.277,'朱漆')
            for x,w in [(0,8.246),(-8.607,8.161),(8.607,8.161),(-14.033,2.732),(14.033,2.732)]:
                y=6.469-2.57*(x/17.92)**2
                with at(x,y,degrees(atan2(-5.14*x,17.92**2))):
                    blind(0,-.143,1.816,w+.377,11.637,'帷幕',round(w*3.326),.133,.045)
                    box(w*.5,0,1.537,.596,.707,12.092,'馆墙')
                    box(0,-.149,13.387,w+.458,.339,.219,'鹅绒灰')
            for k in [-1,1]:
                box(k*17.679,1.865,0,3.638,.306,13.826,'馆墙')
                box(k*15.844,2.919,0,.411,2.363,13.743,'吸声')
                box(k*15.778,3.84,1.52,.553,.279,11.981,'吸声')



def led_tone():
    for k,c in [('天青','479DD0'),('屏幕蓝','245EA8'),('屏幕紫','584784'),('屏幕淡','8ACFDE'),('屏幕靛','283981')]:
        uvmat(k,c,.42,glow=1.39)
        m=MATS[k]
        if hasattr(m,'cycles'):m.cycles.emission_sampling='NONE'
        if k not in ('屏幕蓝','屏幕紫'):continue
        nt=m.node_tree;nodes=nt.nodes
        def new(name,x,y):
            n=nodes.new(name);n.location=(x,y);return n
        coord=new('ShaderNodeTexCoord',-839,228)
        sep=new('ShaderNodeSeparateXYZ',-613,263)
        ramp=new('ShaderNodeValToRGB',-178,160)
        ramp.color_ramp.elements[0].color=srgb('68C9EC' if k=='屏幕蓝' else '3E63AE')
        ramp.color_ramp.elements[1].color=srgb('163F93' if k=='屏幕蓝' else '85387F')
        ramp.color_ramp.elements.new(.51).color=srgb('1A64BE' if k=='屏幕蓝' else '4D3F9A')
        nt.links.new(coord.outputs['Generated'],sep.inputs[0]);nt.links.new(sep.outputs['Z'],ramp.inputs[0])
        bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        for att in ['Base Color','Emission Color']:nt.links.new(ramp.outputs[0],bs.inputs[att])

def screen_wave(x,y,z,w,h,m='屏幕蓝',mini=False):
    box(x,y,z,w,.018,h,m)
    with at(x,y-.015,0,z):
        for k,(start,top,mat) in enumerate([(.026,.203,'天青'),(.018,.161,'屏幕淡'),(.019,.153,'屏幕蓝'),(.009,.116,'屏幕靛')]):
            path=[(w*(u-.5),h*(start+(top-start)*(.5+.48*sin(2*pi*u*.719+.934-k*.326)+.039*cos(u*11+k*.4)))) for u in (i/60 for i in range(61))]
            front([(-w*.5,.001)]+path+[(w*.5,.001)],-.004*k,.0018,mat)
        if not mini:
            for j in range(9):
                path=[]
                for i in range(101):
                    u=i*.01
                    path.append((w*(u-.5),-.022,h*(.107+.109*(.49+.38*sin(2.158*pi*u-1.136+j*.078)+j*.072))))
                rod(path,.005,'屏幕淡' if j!=4 else 'LED金',4)
def control():
    with at(9.726,0,-90,GH):
        # Local -Y looks back toward the court, with a door joining the top landing.
        with batch('控制室 | 弧边挑檐、两开间操作窗与下部屏'):
            box(0,4.329,0,7.53,.212,3.963,'鹅绒灰')
            box(0,6.513,3.686,7.517,4.326,.25,'防滑地砖')
            box(0,8.99,3.712,7.604,1.206,.224,'防滑地砖')
            for s in [-1,1]:
                box(3.623*s,5.734,0,.207,2.733,3.791,'青灰乳胶')
                box(3.623*s,7.868,3.682,.207,2.103,.246,'青灰乳胶')
                box(3.698*s,6.335,3.934,.174,4.273,.986,'浅米瓷')
                box(3.7*s,6.335,6.155,.177,4.27,.505,'浅米瓷')
                with at(3.70*s,6.335,90*s):window(0,0,4.918,4.252,1.237,3,'褐铝',0,False,.066,.114,tint='净玻')
            box(0,4.309,3.935,7.574,.264,.981,'浅米瓷')
            window(0,4.31,4.915,7.461,1.248,2,'褐铝',0,False,.086,.147,tint='净玻')
            box(0,4.322,6.161,7.559,.272,.501,'浅米瓷')
            box(0,6.221,6.638,8.047,4.88,.173,'教室白')
            box(0,6.211,6.812,8.206,5.014,.076,'哑银')
            box(0,3.789,6.534,8.041,.068,.119,'灰钢管')
            courses(-3.79,3.79,8.476,3.936,2.763,.134,[(2.654,1.031,0,2.272)],'青灰乳胶')
            wall_door(2.654,8.463,3.936,1.03,2.273,75,'鹅绒灰','灰钢管',side=1)
            box(0,9.534,3.934,7.593,.067,1.072,'看台')
            box(0,4.066,2.309,7.393,.202,1.949,'灯架')
            channel(0,3.948,7.499,2.295,1.974,.131,'显示框',.054)
            screen_wave(0,3.952,2.396,7.309,1.789,'屏幕紫',True)
            inscribe('追慕崇高  追求卓越',0,3.877,3.523,.378,.158,'LED白',1)
            inscribe('江苏省姜堰中学',0,3.875,2.966,.22,.119,'LED金',2)
            for x in [-2.27,0,2.27]:
                box(x,5.063,4.687,2.166,.841,.053,'课桌')
                for u in [-.94,.94]:
                    box(x+u,5.108,3.936,.071,.712,.758,'灰钢管')
                box(x,4.933,4.749,.382,.206,.021,'黑檀')
                box(x,4.951,4.754,.056,.05,.208,'黑檀')
                box(x,4.937,4.935,.744,.081,.429,'功放')
                box(x,4.982,4.946,.716,.016,.397,'监看屏')
                box(x,5.304,4.743,.405,.154,.021,'石墨')
                post(x,5.979,3.936,.041,.435,'亮钢',8)
                plate(x,5.966,4.371,.499,.434,.067,.068,'黑檀')
                softfront(x,6.154,4.598,.492,.064,.387,.065,'石墨')
            for x in [-2.19,1.666]:
                box(x,6.14,6.594,1.264,.302,.058,'白灯')
                floodlight('控制室顶灯',(x,6.146,6.513),(x,5.945,4.165),91,1.664,.618,(.822,.918,1))



def rostrum():
    with batch('主席台 | 漆木演讲台、校名与麦克风',.004):
        plate(0,0,0,.69,.498,.051,.039,'锦漆')
        plate(0,0,.051,.652,.457,.04,.03,'赭木')
        plate(0,0,.091,.606,.419,.022,.018,'锦漆')
        front([(-.271,.112),(.271,.112),(.185,.627),(.21,.783),(-.21,.783),(-.185,.627)],0,.333,'赭木')
        for s in [-1,1]:
            beam((s*.216,-.169,.125),(s*.151,-.169,.686),.012,.014,'锦漆')
        for j in range(4):
            box(0,0,.723+j*.029,.422+j*.053,.36+j*.022,.036,'锦漆' if j%2 else '赭木')
        front([(-.287,.831),(.287,.831),(.461,.965),(-.461,.965)],0,.464,'赭木')
        front([(-.46,.957),(.46,.957),(.46,1.098),(.291,1.143),(0,1.174),(-.291,1.143),(-.46,1.098)],-.225,.068,'赭木')
        box(0,.017,.946,.927,.543,.063,'锦漆')
        box(0,.022,1.009,.865,.523,.017,'胡桃')
        for s in (-1,1):
            with at(s*.437,0,90):
                front([(-.232,.985),(.255,.985),(.255,1.041),(-.232,1.116)],0,.047,'赭木')
        inscribe('江苏省姜堰中学',0,-.261,1.049,.095,.014,'金粉',1)
        for rr in [.062,.068]:
            rod([(x,-.17,z) for x,z in arc(0,.433,rr,0,360,46)],.0028,'黄铜',6)
        for k in [-1,1]:
            front([(k*.014,.454),(k*.044,.426),(k*.044,.417),(k*.014,.417)],-.171,.004,'金粉')
        box(0,-.171,.418,.025,.004,.048,'金粉')
        box(0,-.171,.409,.116,.004,.006,'金粉')
        # Compact notebook computer seen from the house.
        plate(0,.067,1.028,.348,.243,.017,.012,'黑檀')
        for j in range(5):box(0,.046+j*.018,1.045,.305,.014,.002,'石墨')
        with at(0,0,90):
            front([(-.049,1.041),(-.058,1.041),(-.121,1.249),(-.112,1.251)],0,.349,'锦漆')
            front([(-.047,1.053),(-.049,1.052),(-.107,1.24),(-.103,1.24)],0,.329,'监看屏')
        for s in (-1,1):
            post(s*.316,-.1,1.023,.048,.028,'石墨',16)
            stem=[(s*.314,-.094,1.046),(s*.314,-.094,1.112),(s*.25,-.047,1.23),(s*.213,.053,1.293),(s*.189,.126,1.305)]
            rod(stem,.008,'灯架',8)
            stick(stem[-2],stem[-1],.017,'功放',12,.019)
            ball(*stem[-1],.019,.018,.018,'铁网')
        rod([(.159,.012,1.044),(.308,.072,1.037),(.424,.132,1.04),(.463,.198,1.061),(.493,.192,.943),
             (.496,.188,.336),(.541,.246,.043),(.592,.523,.007),(.741,1.064,.005)],.0045,'灯架',7)

def audio_return():
    with at(0,0,90):
        front([(-.198,0),(.206,0),(.206,.138),(.109,.279),(-.146,.279)],0,.58,'功放')
    box(0,-.177,.139,.523,.031,.187,'铁网')
    for x in [-.155,.155]:stick((x,-.19,.145),(x,-.198,.145),.085,'石墨',18)
    box(0,-.202,.043,.082,.009,.017,'哑银')
def confidence():
    with at(0,0,90):
        front([(-.166,.021),(.172,.021),(.293,.299),(-.181,.594)],0,.386,'灯架')
        front([(-.187,.586),(.277,.3),(.289,.321),(-.174,.603)],0,1.106,'功放')
        front([(-.161,.596),(.265,.332),(.272,.339),(-.159,.603)],0,1.035,'监看屏')
    box(0,.011,0,.772,.423,.058,'功放')
def tall_panel(u,v,w,h=12.949):
    with at(u,v):
        box(0,0,.026,w,.464,h,'馆墙')
        n=round(w/.94)
        for i in range(n):box(w*((i+.5)/n-.5),-.238,.056,w/n-.013,.031,h-.041,'吸声')
        box(0,-.236,.026,w,.058,.216,'灰釉')
def deck():
    led_tone();control()
    with at(0,0,0,GH):
        with batch('主席台 | 三开帷幕、镜框式台口与侧墙'):
            for x,y,w,t in [(0,22.684,8.538,0.),(-8.579,21.97,8.644,7.86),(8.579,21.97,8.644,-7.86)]:
                with at(x,y,t):
                    blind(0,0,.91,w,12.497,'帷幕',round(3.482*w),.139,.046)
                    box(0,0,13.296,w,.394,.193,'青铜')
            for x in (-4.305,4.305):
                box(x,22.403,.724,.632,.657,12.9,'馆墙')
                box(x,22.059,.917,.62,.054,12.617,'吸声')
            for s in (-1,1):
                # High side returns leave the two stair boxes accessible from the court.
                box(s*12.71,18.307,.014,.654,5.631,13.592,'馆墙')
                box(s*12.732,13.991,3.312,.603,3.312,10.27,'馆墙')
                box(s*12.71,14.731,0,.647,1.587,3.38,'馆墙')
                with at(s*12.554,18.741,-90*s):
                    tall_panel(0,0,6.538,13.53)
                    stamp('cooler',cooler,'主席台侧空调',3.796*s,-.423,.017)
                    inscribe('东区' if s>0 else '西区',3.796*s,-.765,1.179,.225,.249,'朱漆',2)
                with at(s*16.126,12.775):
                    for h in [3.302,6.28,9.491]:
                        box(0,0,h,6.55,.474,.363,'馆墙')
                    box(0,0,3.566,6.542,.302,10.002,'吸声')
                    for j in range(-3,4):box(j*.896,-.173,3.59,.844,.056,9.962,'馆墙')
                    box(.154,-.261,2.91,1.025,.08,.357,'出口')
                    for a in [-.316,.616]:post(a,0,3.187,.019,.146,'哑银')
                    typeset('安全出口',.157,-.305,3.08,.801,'白灯',0,.216)
            # Peripheral soffits over the stage and the two curved ends.
            for s in [-1,1]:
                with at(0,0,0 if s>0 else 180):
                    pad([(-17.924,18.37),(17.924,18.37)]+[(i*.56,20.816+2.57*(1-(i/32)**2)) for i in range(32,-33,-1)],13.498,.114,'吸声')
                    for x in [-12.87,-8.581,-4.294,0,4.294,8.581,12.87]:
                        y=20.785+2.57*(1-(x/17.92)**2)
                        box(x,(18.329+y)*.5,13.374,.113,y-18.329,.144,'灰钢管')
        with batch('主席台 | 红毯台面与两侧木踏步',.009):
            outline=[(-11.096,15.885),(11.096,15.885),(11.096,21.716),(7.419,22.589),(0,23.04),(-7.419,22.589),(-11.096,21.716)]
            pad(outline,0,.837,'演讲台')
            pad(outline,.837,.056,'台毯')
            box(0,15.872,.041,22.136,.057,.807,'台毯')
            box(0,15.837,.804,22.183,.023,.052,'朱漆')
            box(0,15.853,.043,22.179,.04,.038,'锦漆')
            for s in [-1,1]:
                for j in range(5):
                    t=.031+(j+1)*.862/5
                    box(s*10.173,14.287+(j+.5)*.32,.016,1.827,.321,t-.037,'锦漆')
                    box(s*10.173,14.287+(j+.5)*.32-.011,t-.024,1.865,.342,.025,'台毯')
                    box(s*10.173,14.282+j*.32,t-.021,1.859,.058,.012,'黄铜')
            for x in [-9.75,-6.5,-3.25,0,3.25,6.5,9.75]:
                box(x,18.547,.893,.006,5.288,.002,'毯缝')
            for i in range(3):
                box(0,19.964+i*.145,.894,16.606,1.563-i*.285,(i+1)*.138,'看台')
                box(0,19.196+i*.29,.992+i*.138,16.609,.044,.035,'灰钢管')
        with batch('主席台 | 双层显示屏、窄边框与后部支架'):
            for x in [-7.869,-4.428,0,4.428,7.869]:
                box(x,20.757,.882,.178,.201,7.618,'灯架')
                beam((x,20.756,4.667),(x,21.335,.953),.127,.129,'灯架')
            box(0,20.524,1.28,16.391,.314,7.43,'灯架')
            channel(0,20.341,16.481,1.269,7.505,.221,'显示框',.093)
            box(0,20.237,7.875,16.326,.096,.811,'蓝黑屏')
            box(0,20.234,7.819,16.314,.097,.064,'显示框')
            inscribe('江苏省姜堰中学',0,20.181,8.277,.458,.176,'LED红',1)
            screen_wave(0,20.255,1.349,16.273,6.475)
            inscribe('言有物  行有恒',0,20.181,4.98,.987,.295,'LED白',1)
            for s in [-1,1]:
                box(6.276*s,20.187,4.979,1.439,.02,.023,'屏幕淡')
                ball(5.297*s,20.184,4.987,.056,.006,.056,'LED金',9,6)
        with at(-6.798,17.137,0,.893):
            rostrum()
        with batch('主席台 | 返听音箱、提词屏与主扩'):
            for x in [-5.079,-1.694,1.694,5.079]:stamp('返听',audio_return,'返听音箱',x,16.266,.894,bev=.011)
            for x in [-3.393,0,3.393]:stamp('提示屏',confidence,'返送屏',x,15.374,.021,bev=.007)
            for s in (-1,1):
                x=8.797*s
                box(x,16.629,.893,.448,.511,.741,'功放')
                box(x,16.36,.924,.41,.039,.686,'铁网')
                box(x,16.339,.967,.089,.01,.024,'灰钢管')
                box(9.587*s,20.383,.889,1.56,.757,.883,'功放')
                for i in [-1,1]:
                    stick((9.587*s+i*.37,20.023,1.342),(9.587*s+i*.37,19.978,1.342),.319,'铁网',20)
        for s in [-1,1]:
            floodlight('屏幕辉光',(s*4.037,20.13,4.962),(s*3.936,15.764,1.819),194,7.93,6.096,(.367,.593,1.),.15)



# 体育馆屋盖 · 空间钢网架、间隔布放的吸声片、三道面光和悬吊音箱
def truss_row():
    for y,z in [(-.272,1.43),(.272,1.43),(0,.07)]:
        stick((-18.932,y,z),(18.932,y,z),.067 if z<.3 else .052,'桁架',9)
    for i in range(-12,13):
        x=i*1.55
        for s in [-1,1]:
            stick((x,0,.07),(x,s*.272,1.43),.028,'桁架',7)
            if i<12:stick((x,0,.07),(x+1.55,s*.272,1.43),.033,'桁架',7)
        stick((x,-.272,1.43),(x,.272,1.43),.029,'桁架',7)
        ball(x,0,.071,.094,.094,.094,'灰钢管',8,5)
def baffle():
    for j in range(5):
        box((j-2)*1.548,0,0,.059,2.666,.62,'吸声')
        box((j-2)*1.548,0,.61,.083,2.666,.049,'桁架')
        for y in [-1.092,1.092]:post((j-2)*1.548,y,.646,.008,1.107,'灰钢管',6)
    box(0,0,.302,7.715,.041,.414,'吸声')
def highlamp():
    plate(0,0,0,.664,.434,.142,.046,'灰钢管')
    plate(0,0,-.035,.593,.371,.044,.033,'灯眼')
    for u in [-1,1]:
        box(.25*u,0,.167,.051,.371,.023,'铝青')
        post(.237*u,0,.092,.017,1.665,'桁架',6)
    for i in range(6):box((i-2.5)*.071,0,.143,.023,.393,.019,'铝青')
def parlight():
    post(0,0,-.124,.025,.127,'灰钢管',10)
    for s in [-1,1]:box(s*.143,0,-.31,.025,.074,.215,'灯架')
    box(0,0,-.116,.307,.075,.038,'灯架')
    def p(h):return (0,h*.63,-.176-h*.775)
    stick(p(-.023),p(.304),.137,'功放',16,.146)
    stick(p(.272),p(.402),.153,'灯架',16,.171)
    stick(p(.387),p(.405),.151,'铁网',16)
    stick(p(.405),p(.408),.122,'天光膜',16)
    for t in [-1,1]:
        stick((t*.12,.071,-.279),(t*.175,.071,-.279),.042,'灯架',9)
    for t in range(3):stick(p(.093+t*.063),p(.12+t*.063),.153,'灯架',16)
    rod([(0,-.093,-.129),(.054,-.178,-.124),(.03,-.172,-.032),(.02,.021,.012)],.009,'黑檀',6)
def fly_bar(length,n,depth,idx):
    a=length/2
    for y,z in [(-.13,0),(.13,0),(0,.206)]:
        stick((-a,y,z),(a,y,z),.034,'灯架',8)
    m=ceil(length/.474)
    for k in range(m):
        x0=length*(k/m-.5);x1=length*((k+1)/m-.5)
        stick((x0,-.129,0),(x0,.129,0),.016,'灯架',6)
        for s in [-1,1]:
            stick((x0,.125*s,0),((x0+x1)/2,0,.204),.015,'灯架',6)
            stick((x1,.125*s,0),((x0+x1)/2,0,.204),.015,'灯架',6)
    for x in [-.9*a,-.36*a,.36*a,.9*a]:
        post(x,0,.203,.012,depth-.188,'灯架',8)
        post(x,0,.046,.073,.234,'石墨',10)
        box(x,0,depth-.104,.274,.342,.146,'灰钢管')
    for i in range(n):
        x=(i-(n-1)/2)*(length-.68)/(n-1)
        stamp('舞台灯',parlight,'面光 %d · %02d'%(idx+1,i+1),x,0,-.013,(i-(n-1)/2)*1.73)
def speaker_stack():
    for j in range(6):
        y=.012*j*j
        z=-.307*j
        box(0,y,z-.298,.778,.47,.291,'功放')
        box(0,y-.236,z-.273,.717,.049,.254,'铁网')
        box(0,y-.266,z-.252,.076,.011,.021,'哑银')
        for s in [-1,1]:
            box(s*.381,y,z-.286,.036,.406,.293,'灯架')
            box(s*.297,y-.267,z-.29,.021,.022,.268,'灯架')
    box(0,0,.016,.864,.529,.083,'灯架')
    for s in [-1,1]:
        post(.333*s,0,.035,.017,1.998,'灯架',8)
    rod([(.41,.344,-1.662),(.436,.427,-.947),(.402,.372,.013),(.346,.054,1.976)],.02,'功放',7)
def ceiling():
    with at(0,0,0,GH):
        # The old red structural cap remains outside. Coat the inside with a continuous inner deck.
        with batch('二层 | 屋架上弦与吸声屋面内衬'):
            box(0,0,13.536,38.596,41.638,.105,'吸声')
            for k in range(-9,10):
                x=k*2.046
                box(x,0,13.329,.123,39.713,.219,'桁架')
            for k in [-1,1]:
                box(18.895*k,0,11.814,1.18,36.949,.295,'桁架')
                box(18.445*k,0,11.712,.148,36.827,.428,'桁架')
            for j in range(-6,7):
                y=j*3.032
                stamp('大跨架',truss_row,'三角弦杆 %02d'%(j+7),0,y,11.882)
                if j<6:
                    for i in range(-6,7):
                        x=i*3.1
                        stick((x,y,11.953),(x,y+3.032,11.953),.037,'桁架',7)
                        stick((x,y,11.953),(x,y+2.76,13.318),.022,'桁架',7)
                        if i<6 and (i+j)%3==1:
                            stick((x,y,11.953),(x+3.1,y+3.032,11.953),.027,'桁架',7)
            for j in range(-6,5):
                y=(j+.5)*3.032
                for x in [-11.638,-3.881,3.881,11.638]:
                    if j in (-6,-3,1,4):continue
                    stamp('悬板',baffle,'吸声板组',x,y,11.775)
        for j in [-6,-3,1,4]:
            y=(j+.5)*3.032
            for k in range(-6,7):
                x=k*2.685
                stamp('场灯',highlamp,'高顶灯',x,y,11.714)
            for x in [-12.799,-4.166,4.166,12.799]:
                floodlight('场灯照明',(x,y,11.621),(x*.774,y*.816,0),501,5.353,3.83,(.986,.973,1.),.174)
        with batch('主席台 | 三道吊杆、电缆与灯具'):
            for i,(y,z,w,n) in enumerate([(10.181,11.297,19.883,15),(13.877,10.487,18.036,15),(16.545,9.727,14.282,13)]):
                with at(0,y,0,z):fly_bar(w,n,13.532-z,i)
            for s in [-1,1]:
                stamp('全频阵列',speaker_stack,'吊装线阵列',9.336*s,14.232,11.487,-14.36*s)
                stamp('后场阵列',speaker_stack,'补声音箱',10.697*s,-10.469,11.487,151*s,scale=(.813,.813,.99))
                for x in (4.366,9.55):
                    floodlight('舞台照明',(s*x,12.727,10.073),(s*x*.754,17.27,.917),368,2.568,1.443,(1.,.84,.694),.183)
                floodlight('主席台侧光',(s*9.51,18.932,9.196),(s*6.26,16.7,1.417),218,2.388,2.717,(1.,.872,.766),.122)
                floodlight('高看台反光',(s*7.216,.57,7.82),(s*16.434,.117,4.278),301,7.716,5.316,(1,.869,.779),.112)
                floodlight('钢架反照',(s*6.117,.083,8.179),(s*6.099,.037,12.303),866,13.184,29.65,(.917,.954,1.),.096)



def folding_seat():
    # A tubular folding frame. The seated viewer faces the positive Y side.
    for k in (-1,1):
        x=k*.219
        stick((x,.239,.021),(x,-.192,.449),.0138,'亮钢',9)
        stick((x,-.22,.021),(x,.181,.401),.0135,'亮钢',9)
        stick((x,-.084,.369),(x,-.258,.788),.0152,'亮钢',9)
        stick((x*.918,-.006,.257),(x*1.052,-.006,.257),.025,'灯架',10)
        for y in [-.219,.242]:
            post(x,y,0,.019,.04,'黑檀',9)
    for u,h in [(-.161,.083),(.163,.104),(.187,.394)]:
        stick((-.214,u,h),(.214,u,h),.0114,'灰钢管',8)
    plate(0,0,.381,.453,.438,.031,.057,'石墨')
    plate(0,.003,.408,.446,.437,.046,.056,'折椅')
    softfront(0,-.236,.715,.47,.078,.224,.047,'折椅',6)
    softfront(0,-.278,.716,.383,.017,.157,.038,'功放')
    for x in [-.207,.207]:post(x,-.231,.501,.029,.209,'黑檀',9)
def meeting_table(red=False):
    for q in (-1,1):
        x=q*.665
        for y in [-.168,.169]:
            stick((x-.022,y,.034),(x+.022,y,.034),.033,'黑檀',10)
            post(x,y,.039,.013,.044,'哑银',6)
        box(x,0,.069,.064,.426,.05,'灰钢管')
        box(x,0,.114,.059,.087,.61,'灰钢管')
        for z in [.271,.314,.357,.401,.448]:
            box(x+.029*q,-.004,z,.003,.011,.014,'石墨')
        box(x,0,.686,.059,.373,.048,'哑银')
        beam((x,0,.34),(.329*q,0,.69),.024,.029,'灰钢管')
    box(0,.031,.245,1.33,.041,.054,'灰钢管')
    box(0,0,.689,1.363,.04,.048,'灰钢管')
    box(0,0,.727,1.491,.486,.027,'木封边')
    box(0,0,.747,1.493,.487,.017,'枫木')
    if red:
        plate(0,0,.76,1.51,.553,.012,.016,'丝绒')
        blind(0,.266,.016,1.476,.752,'丝绒',24,.011,.008)
        for s in (-1,1):
            with at(s*.74,0,90):
                blind(0,0,.012,.523,.756,'丝绒',8,.011,.009)
        box(0,-.255,.66,1.504,.02,.108,'丝绒')
def paper_cup(x,y,z):
    spin(x,y,z,[(.025,.0),(.028,.004),(.036,.096),(.037,.102),(.034,.102),(.031,.061)],'纸张',14)
    post(x,y,z+.028,.032,.021,'浅蓝纸',14,.033)
    post(x,y,z+.063,.03,.001,'胡桃',12)
def meeting_kit(idx):
    rnd=random.Random(1123+idx)
    for s in (-1,1):
        x=s*.373
        ad=rnd.random()
        if ad<.432:notebook(x,-.066,0.,rnd.uniform(-11,11))
        elif ad<.713:volume(x,-.059,0.,.206,.286,.009,'浅蓝纸',rnd.uniform(-11,11),idx==3)
        else:
            box(x,-.052,0,.221,.276,.003,'纸张')
            pencil(x+.156,-.024,.009,77,'墨蓝')
        x+=.228
        if idx%4==2:bottle(x,.11,0,idx+2)
        elif idx%2==1:paper_cup(x,.11,0)
        else:
            spin(x,.094,0,[(.026,0),(.031,.006),(.032,.138),(.024,.156),(.014,.164),(.013,.177)],'窗玻璃',12)
            post(x,.094,.046,.0325,.057,'朱漆',14)
            post(x,.094,.168,.015,.023,'朱漆',14)
def assembly_seats():
    with at(0,0,0,GH+CARPET):
        with batch('会场 | 通铺可揭红毯与卷材搭缝'):
            box(0,-.321,-.008,19.04,32.352,.008,'红毯')
            for j in range(-4,5):box(j*1.949,-.321,.0002,.0043,32.346,.0006,'毯缝')
            for y in [-13.28,-6.428,-1.291,5.981,12.233]:
                box(0,y,.0002,19.037,.0045,.0007,'毯缝')
        for i,x0 in enumerate([-5.871,0,5.871]):
            for j in range(9):
                y=11.452-j*1.309-(1.749 if j>=6 else 0.)
                for m in [-1,0,1]:
                    x=x0+m*1.523
                    stamp('折桌'+str(j==0),lambda:meeting_table(j==0),'第一排 · 绒布桌' if j==0 else '会场 · 折桌',x,y,0)
                    k=(7*i+19*j+m)%11
                    if j<3 or RN.random()<.366:stamp('会议文具'+str(k),lambda:meeting_kit(k),'会场 · 纸笔',x,y,.772 if j==0 else .764)
                    for sg in [-1,1]:
                        stamp('黑折椅',folding_seat,'会场 · 折叠座椅',x+.374*sg+RN.uniform(-.03,.03),y-.548+RN.uniform(-.045,.039),0,RN.uniform(-4.21,4.21))
            for j in range(13):
                y=-3.163-.828*j
                for k in range(8):
                    stamp('黑折椅',folding_seat,'会场 · 后排折椅',x0+(k-3.5)*.563,y+RN.uniform(-.022,.022),0,RN.uniform(-2.516,2.717))



# ── 结合反向庭院照片与逐栋净空复查作出的第二轮修正 ──
def garden_return():
    # The original square return was diagonal in the 2022 overhead view. Its new walls
    # and steps are part of the rotated stair unit, so no extra storeys are added here.
    inner_garden()
    shift_spiral_bed()
def topiary():
    post(0,0,-.152,.049,1.163,'bark',10)
    for i in range(41):
        a=i*2.394;h=i/41*1.9-.9;r=.532*sqrt(1-h*h)
        ball(r*cos(a),r*sin(a),1.12+h*.423,.279,.259,.29,RN.choice(['leaf03','leaf02','leaf04','leaf07','leaf01']),7,4)
def planting_fix():
    # Correction in building-local coordinates, so data block suffixes are immaterial.
    for o in S.objects:
        if o.type!='MESH' or o.parent or '共享枝叶' not in o.data.name:continue
        x,y,z=o.location
        if 135.829<x<137.2 and 93.49<y<130.39:
            o.location.x+=.629
            o.scale.x*=.642;o.scale.y*=.642;o.scale.z*=.907
        elif abs(x-55.662)<.04 and abs(y-159.95)<.04:
            o.scale.x*=.78;o.scale.y*=.78
        elif abs(x-.578)<.021 and abs(y-155.268)<.021:
            o.scale.x*=.834;o.scale.y*=.834;o.scale.z*=.938
        elif abs(x-74.362)<.04 and abs(y-74.26)<.04:
            o.scale.x*=.754;o.scale.y*=.754
        elif 6.7<x<7.9 and 116.9<y<123.15:
            o.scale.x*=.68;o.scale.y*=.68;o.scale.z*=.74



# 校内一侧的短花带、公告牌和铸铁灯按校方照片复原，牌面只作图形示意。
def lantern_head():
    spin(0,0,0,[(.103,0),(.112,.04),(.093,.067),(.138,.12),(.136,.155)],'青铜',16)
    spin(0,0,.146,[(.122,0),(.161,.13),(.2,.361),(.159,.548),(.086,.635),(.013,.651)],'象牙瓷',16)
    for i in range(6):
        with at(0,0,i*60):
            rod([(.123,0,.157),(.177,0,.293),(.192,0,.537),(.136,0,.718),(.053,0,.801)],.014,'青铜',7)
    spin(0,0,.779,[(.093,0),(.112,.025),(.071,.058),(.05,.084),(.048,.12),(.011,.222)],'青铜',16)
def courtyard_lamp():
    with batch('北门楼 | 五头铸铁路灯'):
        spin(0,0,0,[(.279,0),(.288,.101),(.252,.136),(.211,.155),(.193,.347),(.169,.414),
            (.159,.541),(.145,.679),(.159,.747),(.159,.831),(.129,.88),(.084,5.233),(.137,5.264),
            (.116,5.329),(.139,5.451),(.118,5.58),(.094,5.617),(.074,7.056),(.102,7.103)],'青铜',20)
        for z,r in [(.193,.221),(.798,.186),(5.298,.167),(5.634,.121),(6.317,.116)]:
            post(0,0,z,r,.057,'褐铝',16)
        with at(0,0,0,7.084):lantern_head()
        for i in range(4):
            with at(0,0,i*90+19):
                rod([(.06,0,5.534),(.241,0,5.574),(.426,0,5.712),(.552,0,5.889),(.663,0,6.251)],.051,'青铜',9)
                rod([(.042,0,5.931),(.234,0,6.126),(.41,0,6.236),(.534,0,6.239),(.669,0,6.161)],.032,'青铜',8)
                rod([(.373+.117*cos(j*tau/16),0,5.962+.149*sin(j*tau/16)) for j in range(16)],.025,'青铜',7,True)
                ball(.249,0,5.758,.088,.082,.122,'青铜',9,5)
                with at(.664,0,0,6.22):lantern_head()
def campus_board(s):
    for k in (-1,1):
        box(1.967*k,0,.016,.092,.096,2.297,'灰钢管')
        box(1.967*k,0,2.284,.13,.137,.063,'哑银')
        box(1.967*k,0,.006,.209,.212,.179,'细砂岩')
    box(0,0,.561,3.904,.09,1.704,'浅米瓷')
    channel(0,-.029,3.937,.536,1.748,.145,'灰钢管',.046)
    box(0,-.061,.651,3.691,.049,1.494,'湖蓝' if s==1 else '面砖红')
    # An abstract view of Wusi Hall, printed on the school bulletin board.
    for j,col in enumerate(('浅蓝纸','象牙瓷')):
        pts=[(-1.826,.672),(1.826,.672)]+[(1.827-i*3.654/24,.865+.111*(1-j)+.079*sin(i*pi/13-1.33+j*.176)) for i in range(25)]
        front(pts,-.091-j*.007,.01,col)
    with at(.753,-.104):
        front([(-.732,.735),(.732,.735),(.732,1.077),(.337,1.102),(.276,1.166),(.185,1.198),(.137,1.293),(-.137,1.293),(-.185,1.198),(-.276,1.166),(-.337,1.102),(-.732,1.077)],0,.012,'象牙瓷')
        for i in range(9):box(i*.156-.625,-.011,.806,.089,.011,.184,'湖蓝' if s==1 else '朱漆')
        for h,w in [(1.006,1.393),(1.026,1.438),(1.047,1.463)]:
            box(0,-.013,h,w,.009,.008,'朱漆')
    typeset('江苏省姜堰中学',-.325,-.098,1.673,2.447,'象牙瓷',1,.262)
    for j in range(3):box(-.583,-.097,1.383-j*.094,1.937-.335*j,.016,.016,'浅蓝纸')
def north_campus():
    with using('北楼 | 主楼','08a  北门柱廊楼'):
        with batch('北门楼 | 门厅的铝框、竖向拉手与玻璃腰带'):
            box(0,-8.728,5.492,4.932,.136,.097,'柱头')
            box(0,-8.733,6.319,4.924,.147,.184,'象牙瓷')
            box(0,-8.691,2.704,4.891,.23,.038,'深线脚')
            for k in [-1,1]:
                for j in [-1,1]:
                    x=k*1.631+j*.795
                    box(x,-8.708,2.721,.058,.092,2.816,'深线脚')
                for x in [k*.131,k*1.489,k*1.761]:
                    post(x,-8.876,3.374,.023,1.328,'青铜',10)
                    for z in [3.482,4.591]:stick((x,-8.707,z),(x,-8.871,z),.022,'青铜')
            box(0,-8.753,4.019,4.847,.012,.089,'象牙瓷')
            for i in range(-2,3):
                for y in [-9.32,-11.005]:rimlight(i*1.427,y,9.294,.116,'象牙瓷')
        with batch('北门楼 | 矮篱、路缘、球形灌丛与公告牌'):
            for s in [-1,1]:
                x=13.174*s
                box(x,-11.882,-.084,16.19,5.51,.184,'梯厅砖')
                box(x,-11.882,.098,15.993,5.33,.049,'grass')
                cove(x,-11.882,.099,16.213,5.521,.119,.143,'细砂岩')
                for y,xx,w,col in [(-10.176,12.808,14.46,'leaf04'),(-13.73,12.734,14.298,'berries')]:
                    box(s*xx,y,.127,w,.666,.366,col)
                    for i in range(73):
                        for j in [-1,1]:
                            u=RN.uniform(-.044,.047)+s*xx+(i-36)*.01366*w
                            b=RN.uniform(.157,.226)
                            ball(u,y+j*.199,.498+RN.uniform(-.062,.037),b,.222,.156,
                                RN.choice(['leaf03','leaf02','leaf04']) if col!='berries' else RN.choice(['berries','berries','leaf01']),6,4)
                for i in range(7):
                    u=5.98+2.188*i
                    h=1.71 if i in (0,6) else 1.17
                    stamp('topiary',topiary,'北楼窗下的球形灌丛',u*s,-11.621,.143,scale=(h,h,h*.885))
                with at(s*8.657,-14.283,0,.043):campus_board(s)
                with at(s*19.017,-13.576,0,.149):courtyard_lamp()



def entry_details():
    # West-side undercroft facing the stairs. Keep a clear centre line from the landing to the arena.
    with using(INSET['GY'],GYMAIN):
        with batch('体育馆 | 过厅金属收边、格栅顶和球类图案'):
            with at(-18.19,0,-90,GH):
                box(0,-1.247,.002,4.721,1.387,.008,'哑银')
                box(0,-1.247,.008,4.678,1.358,.008,'石墨')
                for j in range(31):
                    box(0,-1.247+(j-15)*.0425,.013,4.618,.015,.006,'灰钢管')
                for s in (-1,1):
                    x=2.811*s
                    box(x,.014,0,1.938,.226,3.416,'馆墙')
                    box(x,-.111,.028,1.94,.078,1.236,'瓷裙')
                    box(x,-.153,.013,1.94,.034,.143,'灰釉')
                    box(x,-.143,1.248,1.94,.031,.058,'青铜')
                    for p in [-.918,.917]:
                        box(x+p,-.071,0,.091,.199,3.519,'哑银')
                    with at(x,-.156):
                        channel(0,0,1.224,.892,1.794,.103,'哑银',.034)
                        box(0,-.041,.915,1.162,.022,1.747,'象牙瓷')
                        box(0,-.058,.982,1.014,.014,1.45,'运动蓝' if s<0 else '朱漆')
                        with at(0,-.071,0,1.857):
                            r=.359
                            ring=[(r*cos(i*tau/40),0,r*sin(i*tau/40)) for i in range(40)]
                            rod(ring,.011,'象牙瓷',7,True)
                            if s>0:
                                for a in [-.657,.657]:
                                    rod([(r*math.sin(t)*a,0,r*math.cos(t)) for t in (pi*i/30 for i in range(31))],.008,'象牙瓷',6)
                                stick((-.361,0,0),(.361,0,0),.008,'象牙瓷',6)
                                stick((0,0,-.361),(0,0,.361),.008,'象牙瓷',6)
                            else:
                                for k in [0,1,2]:
                                    for q in [0,1]:
                                        pts=[]
                                        for j in range(17):
                                            a=k*tau/3+.448+.688*j/16+q*.327
                                            b=r*(j/16+.32*q)/(1+.32*q)
                                            pts.append((b*cos(a),0,b*sin(a)))
                                        rod(pts,.009,'象牙瓷',7)
                        for i in range(3):box(0,-.072,1.181+.067*i,.612-.083*i,.009,.012,'象牙瓷')
                        box(0,-.081,2.542,.674,.019,.025,'灰钢管')
                box(0,.102,2.87,3.729,.31,.627,'馆墙')
                box(0,-.057,2.891,3.601,.097,.481,'深海蓝')
                typeset('体  育  馆',0,-.109,3.129,1.392,'象牙瓷',1,.302)
                for k in (-1,1):box(k*1.186,-.113,3.13,.482,.012,.012,'象牙瓷')
                box(0,-.962,3.456,7.681,2.383,.115,'教室白')
                for i in range(18):
                    box(0,-2.114+i*.132,3.402,7.646,.074,.069,'浅米瓷')
                for i in [-2,-1,0,1,2]:
                    rimlight(i*1.474,-1.051,3.388,.129)
                    if not i%2:floodlight('入口格栅顶',(i*1.474,-1.141,3.303),(i*1.227,.047,.81),51,1.006,.54,(1,.965,.896))
                for s in [-1,1]:
                    for j in [0,1]:box(s*3.779,-2.345,1.2+j*.045,2.346,.01,.014,'象牙瓷')
                    for j in range(7):
                        box(s*(2.89+j*.282),-2.345,1.16,.136,.013,.079,'象牙瓷')
def final_views():
    with using(SCHROOT,HALLCOL):
        portal('从横翼看东向旋梯',(57.842,15.777,13.898),(55.271,38.892,11.719),28.471,.036)

    with using(None,HALLCOL):
        portal('横翼西端与圆窗廊',(72.466,22.603,11.385),(53.706,50.337,8.953),25.71,.007)
    with using(SCHROOT,HALLCOL):
        portal('横翼东端与架空廊',(92.643,4.241,13.979),(83.285,28.94,6.894),22.393,.022)
        c=portal('教学区俯视',(38.977,43.15,206.39),(38.977,43.152,0),38,0)
        c.data.type='ORTHO';c.data.ortho_scale=174.54
        c.rotation_euler=(0,0,radians(-39))
        portal('北门上空看教学区',(-124.884,11.674,44.922),(34.029,27.818,13.964),29.315,-.018)



def light_garden(court):
    # Open cells correspond one-to-one to the apertures of the structural slab.
    discard('采光庭院 | 地坪、带状花岗石与树池')
    for o in list(court.children):
        if o.type!='MESH' or '共享枝叶' not in o.data.name:continue
        x,y,z=o.location
        if abs(y)<7:
            sign=1 if x>0 else -1
            o.location.x=sign*9.35+(x-sign*10.573)*.895
            if abs(y)>4:o.location.y*=.917
            if abs(y)<1:o.scale*=.931
    SEED.seed(52201)
    with using(court,COURTCOL):
        with batch('采光庭院 | 透光花坛与横向铺装'):
            holes=[(x-20.17-1.932,x-20.17+1.932,a-57.05,b-57.05) for x,a,b in [(x,55.118,58.982) for x in LIGHTS_U]]
            holes.append((19.327,21.085,-6.68,4.137))
            slab_cuts(-21.23,21.23,-10.2,10.2,-.091,.162,'防滑地砖',holes)
            for s in [-1,1]:
                box(0,s*8.59,.071,42.347,.139,.008,'赤花岗石')
                box(0,s*8.733,.071,42.347,.053,.007,'ledge')
                box(0,s*6.691,.071,42.347,.154,.006,'天井瓷')
            for x in [-18.339,-.856,.856,18.339]:
                box(x,0,.071,.112,20.322,.009,'赤花岗石')
                for y in [-6.698,6.698]:box(x,y,.079,.29,.29,.006,'象牙瓷')
            for s in [-1,1]:
                X=s*9.35
                with at(X,0):
                    cell=[(-1.932,1.932,-1.932,1.932)]
                    for mat,z,d,r in [('tileGrey',.072,.343,0),('ledge',.415,.085,.061),('moss',.5,.044,-.117)]:
                        slab_cuts(-7.839-r,7.839+r,-4.778-r,4.778+r,z,d,mat,cell)
                        for k in (-1,1):box(0,k*(5.284+r),z,11.33+2*r,1.047+2*r,d,mat)
                    for k in [-1,1]:
                        hedge(k*2.739,0,.937,6.485,.474,.544,'berries')
                        hedge(0,k*2.748,4.568,.896,.472,.544,'berries')
                        hedge(k*6.985,.006,1.049,8.934,.395,.544,'hedgeL')
                        hedge(0,5.25*k,10.713,.706,.328,.544,'hedgeL')
                        for t in [-1,1]:hedge(4.959*t,2.547*k,2.861,.893,.293,.544,'hedge')
                for v in [-1,1]:
                    xx=10.831*s;yy=v*9.036
                    box(xx,yy,.072,15.449,1.645,.325,'tileGrey')
                    box(xx,yy,.397,15.548,1.704,.098,'ledge')
                    box(xx,yy,.495,15.266,1.388,.088,'moss')
                    hedge(xx+4.447*s,yy,5.97,1.272,.334,.582,'hedgeL')
                    hedge(xx-4.442*s,yy,5.914,1.232,.426,.582,'berries')
            for k in range(9):
                x=(k-4)*4.347
                box(x,-9.987,.072,.411,.195,.033,'灰钢管')
                for i in range(6):box(x+(i-2.5)*.061,-9.987,.105,.03,.153,.008,'石墨')
def inner_garden():
    # The southern court is largely paved, with a long planted island, four clipped shrubs and a small square apron.
    ob=find('教学南庭')
    discard('教学南庭 | 地坪、带状花岗石与树池')
    ob.location.x=21.761;ob.location.y=18.687
    shrubs=sorted([o for o in ob.children if o.type=='MESH' and '灌丛' in o.data.name],key=lambda q:(q.location.y,q.location.x))
    for j,o in enumerate(shrubs):
        if j<14:
            o.location=(-12.994+j*1.963,-9.893,.364)
        elif j<28:
            o.location=(-9.842+(j-14)*1.724,10.161,.389)
        else:
            k=j-28
            o.location=((-4.204-k*.639 if k<8 else 2.019+(k-8)*1.433),1.726 if k%2 and k<8 else -1.967,.387)
            o.scale*=.734
    for o in ob.children:
        if o in shrubs or o.type!='MESH' or '共享枝叶' not in o.data.name:continue
        o.location=(8.278 if o.location.x>0 else -9.158,-2.311,.391)
        o.scale*=.696
    with using(ob,COURTCOL):
        with batch('南庭 | 中央树岛、方台与花岗石小径'):
            box(.783,0,-.037,35.187,23.848,.094,'防滑地砖')
            for y in [-7.083,7.294]:box(.682,y,.057,34.316,.117,.02,'石墨')
            for x in [-15.486,-6.891,-.256,16.355]:box(x,0,.057,.094,23.729,.018,'灰釉')
            for x in [-8.982,7.736]:
                w=9.363 if x<0 else 13.721
                d=9.763 if x<0 else 6.169
                y=-.183 if x<0 else -1.783
                plate(x,y,.056,w,d,.202,1.297,'灰釉',8)
                plate(x,y,.258,w+.134,d+.134,.063,1.354,'象牙瓷',8)
                plate(x,y,.321,w-.269,d-.269,.081,1.193,'moss',8)
                for s in [-1,1]:hedge(x,y+s*(.5*d-.842),w-2.295,.963,.445,.403,'hedgeL')
            # Short neck near the original cross-shaped plinth.
            for y in [-2.878,2.878]:
                box(-1.891,y,.055,5.672,3.504,.286,'梯厅砖')
                box(-1.891,y,.34,5.551,3.496,.063,'moss')
            box(-3.827,-.01,.056,5.287,5.256,.384,'flint')
            box(-3.827,-.01,.439,4.882,4.839,.123,'浅米瓷')
            box(-3.827,-.01,.562,4.566,4.55,.062,'石墨')
            box(-3.827,-.01,.624,1.594,1.612,.233,'赤花岗石')
            box(-3.827,-.01,.856,1.219,1.221,1.134,'细砂岩')
            box(-3.827,-.01,1.986,1.34,1.341,.123,'赤花岗石')
            for x in [3.214,6.45,9.682,12.917]:
                box(x,3.804,.048,2.211,2.173,.135,'象牙瓷')
                box(x,3.804,.183,1.985,1.939,.052,'soil')
                stamp('topiary',topiary,'南庭 | 修剪球木',x,3.804,.235,ang=x*26,scale=(1.128,1.125,1.047))
            for x,y,w in [(0,-9.893,28.289),(1.402,10.161,24.836)]:
                box(x,y,.055,w,1.81,.204,'tileGrey')
                box(x,y,.256,w+.123,1.932,.063,'ledge')
                box(x,y,.319,w-.225,1.641,.078,'moss')
            for x in [-11.039,6.765,12.09]:
                bench(x,-7.997,0,.069)
    # Unify original detached tree boxes with new perimeter beds. Leave the central path open.
    target={(34.052,24.06):(33.776,8.787,.716),(36.5,12):(28.489,8.792,.664),
            (37.226,27.71):(37.656,29.013,.756),(5.9,26.15):(10.299,8.798,.737)}
    pool=find('内庭 | 树池、步道与坐凳')
    for p in pool.data.vertices:
        for (a,b),(x,y,k) in target.items():
            if abs(p.co.x-a)<1.038 and abs(p.co.y-b)<1.038:
                p.co.x+=x-a;p.co.y+=y-b;break
    for o in find(SCHROOT).children:
        for (a,b),(x,y,k) in target.items():
            if abs(o.location.x-a)<.018 and abs(o.location.y-b)<.018:
                o.location.x=x;o.location.y=y;o.scale*=k;break

def shift_spiral_bed():
    outer=find('教学组团 | 梯田花园、桂花树与绿篱')
    def move(p):
        if 104.828<p.x<110.887 and 47.12<p.y<52.318:
            p.x-=2.992
            p.y-=5.062
        if 33.372<p.x<46.646 and 131.468<p.y<137.358:
            p.x=33.491+(p.x-33.491)*.737
            p.y-=2.076
        if 79.645<p.x<94.851 and 76.336<p.y<83.314:
            p.x=94.586+(p.x-94.586)*.472
    for p in outer.data.vertices:move(p.co)
    for o in S.objects:
        if o.parent or o.type!='MESH' or '共享枝叶' not in o.data.name:continue
        x,y,z=o.location
        if 104.828<x<110.887 and 47.12<y<52.318:move(o.location)
        if 33.372<x<46.646 and 131.468<y<137.358:move(o.location)
        if 79.645<x<94.851 and 76.336<y<83.314:
            move(o.location)
            if z>.392:o.scale.x*=.77;o.scale.y*=.828
        if abs(x-6.392)<.048 and abs(y-81.292)<.048:o.scale.x*=.867;o.scale.y*=.861
        if abs(x-12.58)<.048 and abs(y-93.92)<.048:
            o.scale.x*=.743;o.scale.y*=.74
            for p in outer.data.vertices:
                if abs(p.co.x-x)<.968 and abs(p.co.y-y)<.968:p.co.x-=1.947;p.co.y+=2.107
            o.location.x-=1.947;o.location.y+=2.107



# ── 三层横翼内侧的斜角绿地和中排东翼四个分开的种植池 ──
def east_garden():
    # Replace the original two rectangular patches, keeping their plants.
    bed=find('教学组团 | 梯田花园、桂花树与绿篱')
    prune(bed,lambda p,d,a,b,m: (68.9<p[0]<104.22 and 65.13<p[1]<70.32)
           or (86.849<p[0]<94.877 and 76.176<p[1]<83.33))
    t=find(SCHROOT)
    bpy.context.view_layer.update()
    grid=t.matrix_world.inverted()
    edge=[(49.085,13.303),(49.773,13.094),(52.821,15.241),(69.591,28.832),
          (72.146,31.432),(73.217,33.229),(75.133,35.219),(77.447,35.897),
          (79.382,36.929),(80.127,37.895),(80.379,38.804),(80.231,39.69),
          (79.622,40.257),(78.563,40.688),(55.966,40.688)]
    edge+=arc(49.85,36.815,5.866,32,-90,24)
    edge+=[(48.835,30.117),(48.815,14.004)]
    # The distant tree canopy follows the path inside the east courtyard. No stems on the stair.
    for o in S.objects:
        if o.type!='MESH' or o.parent or '共享枝叶' not in o.data.name:continue
        p=grid@o.matrix_world.translation
        if 49.25<p.x<77 and 16.42<p.y<41.44:
            if 73.9<p.x<75 and p.y<36:
                o.location+=Vector((*rot(-2.618,.055,-39),0))
            if p.y>39.91:
                o.location+=Vector((*rot(.883,-1.493,-39),0))
            if p.y<23.8 and p.x<60:
                o.location+=Vector((*rot(.041,1.187,-39),0))
            o.location.z=.214
            if '灌丛' not in o.data.name and p.x>56.3:
                o.scale.x*=1.134;o.scale.y*=1.134;o.scale.z*=1.062
    seed=random.Random(330052)
    vegetation=sorted((o for o in S.objects if o.type=='MESH' and '共享枝叶' in o.data.name),
                      key=lambda o:(o.data.name,o.name))
    def plant(kind,x,y,z,scale,wide):
        src=seed.choice([o for o in vegetation if o.data.name.startswith(kind)])
        clone=src.copy()
        clone.parent=t;clone.matrix_parent_inverse=Matrix.Identity(4)
        clone.rotation_euler=(0,0,seed.random()*tau)
        clone.location=x,y,z
        clone.scale=(scale*wide*seed.uniform(.92,1.06),scale*wide*seed.uniform(.94,1.1),scale)
        LEVEL.objects.link(clone)
    with using(t,COURTCOL):
        SEED.seed(31459)
        with batch('旋梯东侧 | 斜角树岛与四组独立种植池'):
            pad(edge,.038,.159,'moss')
            ribbon(edge,.044,.162,'梯厅砖',.169,True)
            ribbon(edge,.213,.194,'象牙瓷',.046,True)
            for i,x in enumerate([53.165,62.139,71.384,80.552]):
                w=[6.02,6.212,5.963,7.042][i];y=44.599
                box(x,y,.048,w,2.165,.289,'灰釉')
                box(x,y,.337,w+.092,2.252,.071,'象牙瓷')
                box(x,y,.408,w-.262,1.916,.038,'soil')
                hedge(x,y,w-.443,1.658,.414,.446,'hedge')
                for j in range(3):
                    plant('灌丛',x+(j-1)*w*.266,y,.45,.542+(i*j%4)*.038,.884)
            for x,y,q in [(57.092,25.198,.876),(62.139,32.01,1.97),(67.064,35.644,1.311),
                       (76.921,38.807,.941),(57.941,36.272,1.489),(53.122,24.11,.988),
                       (64.111,36.64,1.058),(61.167,28.744,.776)]:
                for j in range(3):
                    plant('灌丛',x+q*.653*cos(j*2.121),y+q*.571*sin(j*2.121),.196,q*seed.uniform(.41,.715),1.134)
            for kind,x,y,z,k in [('香樟',51.646,20.28,.679,1.2),('榉树',61.303,29.254,.843,1.241),
                    ('银杏',64.273,37.86,1.066,1.147),('香樟',71.557,37.784,.916,1.209),
                    ('香樟',58.624,33.421,.745,1.217)]:
                plant(kind,x,y,.196,z,k)
            # Tree groups between the two large beds of the southern court.
            for kind,x,y,z,k in [('香樟',32.461,16.835,.675,1.12),('榉树',27.656,16.793,.643,1.04),
                      ('香樟',12.337,20.473,.717,1.18),('香樟',14.284,16.26,.572,1.05)]:
                plant(kind,x,y,.48,z,k)



# ── 独立的门轴。门扇、执手和观察窗随合页转动，门框和上亮留在墙上 ──
DOORCOL='04h  可开启的教学楼门扇'
DOORW=.971
HINGE_Y=-3.331
def hinged_panel(side,mat,edge):
    d=DOORW
    with at(-side*d/2,-.032):
        box(0,0,.013,d,.052,1.054,mat)
        box(0,0,1.927,d,.052,.257,mat)
        for sign in (-1,1):
            box(sign*(d/2-.069),0,1.067,.138,.052,.86,mat)
            channel(0,sign*.024,d-.241,1.048,.897,.019,edge,.035)
            xh=-side*(d/2-.081)
            box(xh,sign*.033,.821,.047,.016,.192,'哑银')
            stick((xh,sign*.036,.968),(xh,sign*.095,.968),.016,'亮钢',12)
            stick((xh,sign*.09,.968),(xh+side*.117,sign*.09,.968),.012,'亮钢',12)
            stick((xh,sign*.041,.878),(xh,sign*.047,.878),.013,'黄铜',12)
            box(xh,sign*.048,.869,.0045,.002,.015,'黑檀')
            for z in [.836,.998]:
                stick((xh,sign*.04,z),(xh,sign*.043,z),.0036,'黑檀',8)
            channel(0,sign*.026,d-.18,.118,.816,.014,edge,.022)
        for k in [.23,1.075,1.87]:
            x=side*d*.5
            box(x-side*.022,.027,k,.044,.003,.092,'哑银')
            for i in [0,2,4]:post(x,.032,k+.018*i,.008,.017,'亮钢',10)
            post(x,.032,k-.004,.004,.102,'哑银',10)
            for z in [.019,.071]:
                stick((x-side*.028,.028,k+z),(x-side*.028,.031,k+z),.0034,'黑檀',8)
def vision_pane():
    w=(DOORW-.276)*.5
    quad([(-w,0,1.068),(w,0,1.068),(w,0,1.926),(-w,0,1.926)],'窗玻璃')
def frame_parts(side):
    for k in [.23,1.075,1.87]:
        box(side*.024,-.011,k,.042,.003,.092,'哑银')
        for i in [1,3]:post(0,0,k+.018*i,.008,.017,'哑银',10)
    # The latch plate is attached to the opposite jamb.
    x=-side*(DOORW+.014)
    box(x,-.036,.9,.002,.064,.116,'哑银')
    box(x+side*.0018,-.034,.955,.0019,.022,.027,'黑檀')
    for dz in [.011,.104]:
        stick((x,-.036,.9+dz),(x+side*.003,-.036,.9+dz),.003,'灰钢管',8)
def door_schedule(c,n,w,levels):
    L=w/n
    for i in range(levels):
        for j in range(n):
            if c in 'BD' and j==n-1 or c=='C' and not j:continue
            center=L*(j+.5-n*.5)
            front=(c,i,j) in FOCUS or (i+j)%4!=0
            back=(j+2*i)%5==2 or not front
            for side,deg in ((-1,82 if back else 0),(1,-87 if front else 0)):
                yield i,j,side,center+side*(L/2-.927+DOORW/2),.32+i*FLOOR,deg
def room_doors():
    section(DOORCOL,'04  教学区与连廊','04')
    total=0
    for c,(label,w,n,levels,angle,lift) in WINGS.items():
        m,edge=('墨绿','铝青') if c in 'ABCE' else ('栗木','ivory')
        title='门扇 | '+label.split(' | ')[1]
        section(title,DOORCOL,'04')
        with using(find(label),title):
            with batch('门框五金 | '+label.split(' | ')[1]):
                for i,j,side,x,z,deg in door_schedule(c,n,w,levels):
                    with at(x,HINGE_Y,0,z):frame_parts(side)
                    tag=label.split(' | ')[1]+' %dF-%02d'%(i+1,j+1)+(' 前门' if side>0 else ' 后门')
                    o=stamp(('门扇',side,m),lambda:hinged_panel(side,m,edge),'门扇 | '+tag,x,HINGE_Y,z,deg)
                    o.lock_location=(True,True,True)
                    o.lock_rotation=(True,True,False)
                    o.lock_scale=(True,True,True)
                    o['开合']='局部 Z 轴转动。0° 关闭，%d° 全开。'%(-90*side)
                    o['初始角度']=deg
                    o['开间']=tag
                    o['门轴']=side
                    limit=o.constraints.get('合页 · 内开 90°') or o.constraints.new('LIMIT_ROTATION')
                    limit.name='合页 · 内开 90°'
                    limit.use_limit_z=True
                    limit.min_z=radians(-90 if side>0 else 0)
                    limit.max_z=radians(0 if side>0 else 90)
                    limit.owner_space='LOCAL';limit.use_transform_limit=True
                    with using(o):
                        gl=stamp('活动门窗',vision_pane,'门上玻璃 | '+tag,-side*DOORW/2,-.032)
                        gl.display_type='WIRE';gl.hide_select=True
                    total+=1
    assert total==370,total
    S['室内编辑']='可在集合 04h 中选取教学楼门扇。修改局部 Z 旋转即可开合，玻璃和执手随动。默认每个房间至少一扇门开启。'



# Roof registration against both overhead frames. Only these two corner tanks sit on the deeper return.
def west_tanks():
    H=.32+FLOOR*5
    for code,wing,offset in [('A','南排',(2.268,5.193)),('B','中排西翼',(2.444,5.317))]:
        t=next(x for x in S.objects if x.name.startswith('圆窗梯厅 / '+wing) and x.type=='EMPTY')
        tank=next(x for x in t.children if x.name.startswith(code+' | 转角屋顶水箱'))
        assert abs(tank.location.y-2.092)<.002
        tx,ty=offset
        tank.location=(tx,ty,H+.4)
        tank['依据']='俯视及斜向航拍均见水箱位于转角屋面靠北侧。落点、尺寸及管线走向按比例估计。'
        # The L-shaped roof has two elevations. Seat each rack on the low roof, with independent feet.
        ux,uy=rot(tx-2.545,ty+3.46,39)
        uy-=6.185
        run=-ux
        with using(t,STAIRCOL):
            with batch(wing+' | 斜角屋面水箱基座与跨墙管'):
                with at(tx,ty,-39,H):
                    for a in (-1,1):
                        for b in (-1,1):
                            x=.879*a;y=.859*b
                            box(x,y,.314,.428,.428,.089,'灰磨石')
                            for i in (-1,1):
                                for j in (-1,1):
                                    post(x+i*.147,y+j*.147,.542,.014,.013,'铝青',8)
                    for side in (-1,1):
                        y=side*.266
                        a=run-.436+side*.088
                        b=run+.782+side*.144
                        q=1.356+side*.077
                        path=[(2.264,y,.478),(a-.112,y,.478),(a,y,.589),(a,y,q-.077),
                              (a+.086,y,q),(b-.075,y,q),(b,y,q-.068),(b,y,.762),
                              (b, y-.10,.639),(b,-3.148-uy,.639)]
                        rod(path,.042,'哑银',10)
                        for u,v,z in path[1:-1]:ball(u,v,z,.047,.047,.047,'灰钢管',10,5)
                        for u in [2.565,3.642,a-.22]:
                            box(u,y,.313,.158,.24,.125,'天井瓷')
                            stick((u-.029,y,.479),(u+.028,y,.479),.054,'灰钢管',10)
                        for j in [0,1]:
                            Y=y-.677-j*1.742
                            box(b,Y,.313,.223,.252,.150,'天井瓷')
                            post(b,Y,.462,.024,.165,'灰钢管',9)
                            stick((b,Y-.037,.639),(b,Y+.036,.639),.057,'铝青',10)
                    for m in (-1,1):
                        post(1.582,m*.953,.314,.088,.184,'灰磨石',10)
                    box(.225,1.327,.314,2.047,.176,.133,'灰磨石')
                    for x in [-.727,1.177]:
                        post(x,1.327,.443,.036,1.444,'亮钢',10)
                    stick((-.727,1.327,1.887),(1.177,1.327,1.887),.035,'亮钢',10)


    # The three other tanks share the same tank mesh. Their mounting surfaces differ.
    # Finish the steel posts and pipe penetrations separately, without changing the tank body.
    for key,tag,drop in [('南排 | 构架内的蓝色水箱','南排塔楼',.007),
                         ('中排 | 旋梯旁屋顶水箱','旋梯旁',0.),
                         ('C | 转角屋顶水箱','东翼梯厅',0.)]:
        tank=next(x for x in S.objects if x.name.startswith(key) and x.type=='MESH')
        tank['支承']='延伸立杆至各自屋面。承台、法兰、管件的结构细节为示意。'
        with using(tank,STAIRCOL):
            with batch(tag+' | 水箱垫板、柱脚及弯管'):
                for s in [-1,1]:
                    for j in [-1,1]:
                        x,y=s*.879,j*.859
                        box(x,y,-drop-.001,.397,.396,drop+.005,'灰钢管')
                        for i in [-1,1]:
                            for k in [-1,1]:
                                post(x+.147*i,y+.147*k,.145,.016,.014,'铝青',8)
                    x=1.582;y=.953*s
                    h=-.757 if s>0 and key.startswith('C ') else -drop
                    post(x,y,h-.002,.132,.094,'灰磨石',12)
                    post(x,y,h+.092,.092,.017,'灰钢管',12)
                    if h<-.015:
                        post(x,y,h+.105,.028,.114-h-.105,'哑银',10)
                        post(x,y,.081,.044,.043,'灰钢管',10)
                    for a in range(4):
                        post(x+.068*cos(a*pi*.5),y+.068*sin(a*pi*.5),h+.108,.010,.012,'亮钢',7)
                    y=s*.266
                    # One pipe ends on the parapet, the others turn down into the deck.
                    if tag=='旋梯旁':
                        stick((2.191,y,.078),(2.252,y,.078),.073,'灰钢管',14)
                        stick((2.184,y,.078),(2.209,y,.078),.079,'铝青',14)
                    else:
                        x=2.484 if tag=='南排塔楼' else (2.568 if s>0 else 2.396)
                        h=-.757 if tag=='东翼梯厅' and s>0 else -drop
                        path=[(2.26,y,.078),(x-.081,y,.078),(x-.035,y,.068),(x-.008,y,.042),(x,y,.006),(x,y,h-.063)]
                        rod(path,.052,'哑银',12)
                        for u,v,w in path[1:-1]:ball(u,v,w,.0525,.0525,.0525,'哑银',12,6)
                        post(x,y,h-.04,.101,.062,'灰钢管',14)
                        if h<-.02:post(x,y,h+.02,.073,.097,'铝青',14)
                        stick((2.233,y,.078),(2.282,y,.078),.065,'灰钢管',12)
                    box(1.89,y,-drop-.002,.143,.172,.033+drop,'灰钢管')
                    stick((1.868,y,.078),(1.912,y,.078),.061,'铝青',12)


# 北门实景中，校名墙有斜面，顶层窄窗有竖栏杆。楼顶检修间与方箱在球顶以西。
# 靠街一侧的铺地补至门前道路。学校用地的边界和围墙沿用原位置。
def north_street():
    gate=next(o for o in S.objects if o.type=='EMPTY' and o.name.startswith('广茂路 · 北门'))
    def slope(z):
        return .125*(max(0,z-.51)-1.13)
    for n in ('北门 | 红花岗石与七字校名','北门 | 金字与铭牌'):
        ob=next(o for o in gate.children if o.name.startswith(n))
        for v in ob.data.vertices:
            x,y,z=v.co
            if n.endswith('铭牌') or (z>=.511 and (y>-.102 or z>3.021)):
                v.co.y+=slope(z)
                if n.endswith('铭牌') and x>1.22:v.co.y+=.024
        ob.data.update()
    # Same perimeter profile as the plinth. It only extends the context beyond the wall.
    with using(None,'01  沙盘与道路'):
        with batch('北门外 | 广茂路沿街基座') as plate_b:
            outline=[(-40.01,166.859),(38.56,165.281),(88.418,171.495),(108.507,170.739),(121.053,174.161),
                (114.219,178.24),(110.257,179.612),(105.319,179.892),(88.269,180.802),
                (72.686,180.188),(59.036,179.666),(38.692,179.193),(-39.887,180.756),(-42.325,179.024),
                (-43.093,176.634),(-43.175,173.291)]
            for k,z,h,mat in [(-.94,-5.9,.83,'charcoal'),(-.42,-5.07,.201,'bronzeGold'),(0,-4.869,3.86,'base'),
                              (.015,-1.008,.144,'goldstone'),(0,-.86,.792,'base'),(-.311,-.07,.061,'paving')]:
                loop=offset(outline,k,True)
                for i in range(4):loop[i]=(loop[i][0],loop[i][1]-max(.059,-k*2.76))
                pad(loop,z,h,mat)
        plate_b.ob['范围']='只向外延伸原有基座，保留校界、校内道路和门楼的坐标。'
    with using(gate,'08b  广茂路北门'):
        with batch('北门外 | 水泥路面、砖铺人行带与井圈') as led:
            # Approach from the public road. Pavement joints vary with the curve at each end.
            for k in [-1,1]:
                a=12.583 if k>0 else 8.203
                b=37.456 if k>0 else 38.644
                x=(a+b)*.5*k
                box(x,-2.897,.025,b-a,5.38,.069,'tileGrey')
                for j in range(2):
                    box(x,-2.416-j*2.156,.094,b-a,.009,.003,'grout')
                for j in range(round((b-a)/.857)):
                    box(k*(a+j*.857),-2.89,.094,.009,5.37,.002,'joint')
                box(x,-5.463,.049,b-a+.03,.216,.083,'stone')
            pad([(-8.197,-.717),(12.582,-.717),(12.582,-5.651),(-8.197,-5.651)],-.012,.033,'水泥坡面')
            # Shallow roll across the former end of the viewing base.
            for k in range(6):
                a=-1.362-.708*k;b=a-.708
                p=[(-8.2,a),(12.587,a),(12.587,b),(-8.2,b)]
                p=ccw(p)
                extrude([(x,y,.018) for x,y in p],[(x,y,.117+(y+1.362)*.0183) for x,y in p],'水泥坡面')
            for k in range(5):
                x=-6.047+k*4.141
                beam((x,-1.383,.119),(x,-5.612,.041),.017,.004,'grout')
            road=[(-38.74,-5.58),(39.314,-5.58),(39.511,-13.371),(-38.74,-13.371)]
            pad(road,-.014,.052,'水泥坡面')
            for k in range(-9,10):box(k*4.197,-9.476,.038,.014,7.741,.002,'grout')
            for y in [-5.637,-9.626,-13.336]:box(.225,y,.038,77.847,.014,.002,'joint')
            box(.226,-13.482,.012,77.888,.247,.096,'stone')
            box(.225,-14.445,-.005,77.864,1.769,.102,'paving')
            for k in range(-25,26):box(1.509*k,-14.47,.097,.012,1.724,.002,'joint')
            for x,y in [(-3.966,-8.817),(21.248,-12.051),(-26.426,-11.813)]:
                post(x,y,.039,.419,.012,'铝青',36)
                post(x,y,.05,.398,.009,'石墨',36)
                spin(x,y,.058,[(.396,.001),(.364,.004),(.343,.006),(.319,.006)],'灰钢管',36)
                post(x,y,.053,.319,.009,'铝青',36)
                for i in (-1,1):
                    with at(x,y,i*44):
                        for j in range(-6,7):
                            length=sqrt(.305**2-(j*.046)**2)
                            box(0,j*.046,.0615,length*2,.012,.003,'灰钢管')
            with at(-.023,.007):
                for k in [-1,1]:
                    x=2.364 if k>0 else -7.567
                    box(x,.181,.121,.344,.794,2.912,'浅米瓷')
                    for dz in range(12):
                        box(x,-.217,.311+dz*.233,.346,.009,.01,'joint')
            for h in [1.303,2.411]:
                box(-2.598,-.078+slope(h),h,9.69,.012,.012,'深线脚')
            for i in range(9):
                x=-7.339+i*1.18
                beam((x,-.778,.128),(x,-.778,.565),.038,.044,'深线脚')
            box(-2.593,-.837,.082,10.207,.105,.40,'细砂岩')
            box(-2.598,-.897,.481,10.29,.157,.054,'浅米瓷')
            gen=random.Random(81127)
            for k in range(75):
                x=-7.534+k*.1333
                for j in range(6):
                    u=x+gen.uniform(-.083,.083)
                    v=-.516+gen.uniform(-.217,.158)
                    h=.865+gen.uniform(-.074,.103)
                    r=gen.uniform(.079,.141)
                    ball(u,v,h,r,r*1.28,r*1.207,'berries' if j%3 else 'leaf16',7,4)
                    for i in range(3):
                        t=gen.uniform(0,6.28)
                        ball(u+.073*sin(t),v-.095+.032*cos(t),h+.138*sin(t),.056,.071,.043,gen.choice(['berries','berries','berries','leaf16','leaf03']),5,3)
        led.ob['依据']='北门近景有浅色水泥路、纵横分缝和圆井盖。校外路幅、铺地分格与井盖位置按照片比例估计。'
    with using(None,'08b  广茂路北门'):
        # Join the northeast tip to the side path along the bend in the original perimeter.
        with batch('广茂路 | 东段转角与人行带'):
            pad([(38.484,162.599),(88.58,168.735),(107.411,168.043),(112.258,165.861),
                 (120.119,173.776),(113.039,177.855),(109.46,178.994),(105.112,179.361),
                 (88.424,180.138),(71.892,179.646),(59.626,179.05),(38.494,178.659)],-.008,.043,'水泥坡面')
            path=[(38.53,162.562),(56.683,164.819),(88.549,168.811),(107.382,168.079)]
            verge(path,.034,2.872,.035,.063,'tileGrey')
            verge(path,2.869,3.044,.035,.089,'stone')
            path=[(38.619,177.025),(61.12,177.597),(88.27,178.357),(109.311,177.518),(114.136,176.829)]
            verge(path,.0,1.415,.032,.061,'paving')
            ribbon(path,.028,.165,'stone',.086)
            for x in [41.,46.,51.,56.,61.,66.,71.,76.,81.,86.,91.,96.,101.,106.]:
                y=165.998+min(50.,x-38.53)*.1245
                box(x,(177.045+y)/2,.035,.011,177.03-y,.003,'grout')

# 依据两段俯视可辨的方箱、屋顶小间及西端退台。管线、栏杆断面及检修开口为估计。
def north_roof_detail():
    a=find('北楼 | 主楼')
    # The projecting western return replaces the original row of windows there.
    row=next(o for o in a.children if o.name.startswith('北门楼 | 广茂路侧窗套与双柱'))
    masked=prune(row,lambda p,d,lo,hi,m: p[0]<-22.182 and 4.521<p[1]<7.05 and m in ('g1','shadow','ivory','ledge'))
    assert masked==36,masked
    with using(a,'08a  北门柱廊楼'):
        with batch('北门楼 | 顶层窗栏、端墙折角与退台') as bay:
            with at(0,0,180):
                for j in range(-3,4):
                    for s in [-1,1]:
                        x=j*5.539*.953+s*.826
                        for k in range(9):
                            post(x+(k-4)*.131,-8.614,18.802,.012,1.672,'哑银',7)
                        for h in [18.826,19.228,20.093,20.491]:
                            box(x,-8.61,h,1.227,.034,.027,'ivory')
                        box(x,-8.611,18.699,1.431,.327,.096,'深线脚')
            # The western end projects beyond the paired windows by one short return.
            # Land pad, a narrow window on each short return and one window on the end.
            with at(-21.824,1.086,-90):
                box(0,-.829,.009,10.737,2.786,18.342,'墙砖粉')
                box(0,-.979,.001,10.877,2.575,2.543,'tileGrey')
                for h in (2.238,2.477):
                    box(0,-.979,h,10.967,2.818,.223,'柱头' if h>2.4 else '深线脚')
                for j in range(4):
                    z=2.69+3.92*j
                    fen(1.073,-2.251,z+.674,1.546,2.103,2,'ivory','g1',.28,True,.097,.071)
                    box(0,-1.022,z+3.303,10.906,2.582,.18,'clay')
                    for sign in [-1,1]:
                        with at(sign*5.376,-1.296,sign*90):
                            fen(.026,0,z+.701,1.366,2.061,2,'ivory','g1',.28,False,.091,.066)
                for d,w,z,h,m in [(2.853,11.13,17.957,.148,'深线脚'),(3.164,11.417,18.092,.357,'细砂岩'),
                                  (3.312,11.536,18.445,.124,'柱头'),(3.152,11.362,18.566,.046,'石膏')]:
                    box(0,-.981,z,w,d,h,m)
                box(0,-.409,18.603,10.757,3.576,1.367,'墙砖粉')
                box(0,-.427,19.964,10.983,3.772,.157,'深线脚')
                box(0,-.427,20.117,11.202,3.908,.098,'柱头')
                box(0,-.427,20.212,10.883,3.638,.077,'油毡')
                cove(0,-.427,20.287,11.077,3.811,.279,.131,'细砂岩')
                fen(2.04,-2.214,18.901,1.447,.812,2,'ivory','g1',0,False,.097,.068)
                with at(5.4,-1.138,90):
                    fen(0,0,18.905,1.026,.796,2,'ivory','g1',0,False,.081,.062)
                with at(-4.143,.573,0,20.289):roof_unit(0,0,.002,1.519,.778,.759)
                rod([(-3.22,.639,20.366),(-.917,.639,20.366),(-.917,1.638,20.366),(-.917,1.731,21.426)],.051,'灰钢管',8)
            # A smaller projection is visible above the garden at the far end.
            with at(21.205,1.073,90):
                box(0,.054,18.552,9.812,1.923,1.123,'墙砖粉')
                box(0,.054,19.673,9.954,2.143,.149,'柱头')
                box(0,.054,19.818,9.733,1.926,.07,'油毡')
                cove(0,.054,19.881,9.883,2.027,.215,.125,'细砂岩')
                for i in [-1,1]:fen(i*2.926,-.922,18.81,1.412,.575,2,'ivory','g1',0,False,.078,.046)
        bay.ob['校对']='北门近照和屋顶反向航拍。西端挑出、端墙窄窗和较低的平台可见。东端花园一侧细部不清。'
        with batch('北门楼 | 屋顶小间、金属方箱与检修管道') as annex:
            H=21.575
            with at(0,2.421,0,H):
                box(0,0,.001,41.734,11.552,.018,'油毡')
                for i in range(-7,8):
                    box(i*2.761,0,.018,.019,11.514,.005,'毡接缝')
                for s in (-1,1):
                    box(.03,5.377*s,.019,41.687,.151,.018,'毡接缝')
                    for x in [-18.16,-11.967,-5.641,.532,11.815,17.916]:
                        box(x,s*5.313,.022,.415,.339,.018,'铝青')
                        for b in range(6):box(x+(b-2.5)*.054,s*5.313,.041,.016,.276,.007,'石墨')
            with at(-1.968,.87,0,H+.019):
                box(0,0,0,4.692,3.269,3.047,'墙砖粉')
                for s in [-1,1]:
                    box(s*2.248,0,.01,.211,3.392,3.02,'柱头')
                    fen(s*1.245,-1.661,.892,1.188,1.391,2,'ivory','g3',.27,True,.087,.054)
                    with at(s*2.351,0,s*90):
                        fen(.051,0,.917,1.174,1.362,2,'ivory','g2',.264,True,.091,.061)
                with at(.933,1.657,180):fen(0,0,.041,.956,2.096,1,'铝青','g4',.254,False,.101,.058)
                for z,w,d,h,m in [(2.86,4.867,3.438,.162,'深线脚'),(3.016,5.037,3.691,.173,'柱头'),
                                   (3.185,4.957,3.516,.117,'灰磨石')]:
                    box(0,0,z,w,d,h,m)
                cove(0,0,3.297,5.014,3.583,.229,.118,'深线脚')
                box(.97,-.132,3.302,.74,.446,.104,'灰钢管')
                post(.97,-.132,3.404,.125,.198,'石墨')
                post(.97,-.132,3.601,.194,.044,'铝青')
            # Pressed metal panels have shallow domes and bolted seams. The box has its own feet.
            with at(-6.534,4.221,0,H+.019):
                for x in (-1.378,.0,1.378):
                    box(x,0,0,.273,3.593,.247,'梯厅砖')
                    box(x,0,.241,.147,3.721,.121,'木窗棕')
                for y in [-1.229,0,1.229]:box(0,y,.358,3.854,.176,.117,'木窗棕')
                box(0,0,.473,3.336,3.336,1.746,'哑银')
                for i in range(4):
                    with at(0,0,i*90):
                        for j in range(4):box((j-1.5)*1.098,-1.682,.47,.031,.043,1.772,'灰钢管')
                        for h in [.482,1.351,2.203]:box(0,-1.681,h,3.356,.051,.043,'灰钢管')
                        for col in [-1,0,1]:
                            u=1.1*col
                            for h in [.917,1.782]:ball(u,-1.65,h,.45,.127,.351,'亮钢',16,9)
                            for x in [-.501,.501]:
                                for z in [.659,1.351,2.071]:stick((u+x,-1.68,z),(u+x,-1.717,z),.026,'灰钢管',7)
                    for j in range(3):box((i-1.5)*1.094,(j-1)*1.096,2.215,.031,1.089,.033,'亮钢')
                for i in [-1,0,1]:
                    for j in [-1,0,1]:
                        box(i*1.098,j*1.098,2.211,1.081,1.081,.031,'哑银')
                for s in [-1,1]:
                    x=-1.758
                    rod([(x+.086,s*.684,.773),(x-.263,s*.684,.773),(x-.414,s*.684,.612),
                         (x-.414,s*.684,.167),(x-.518,s*.684,.085),(-4.887,s*.684,.085),(-4.99,s*.684,0)],.058,'灰钢管',10)
                    for j in [3.161,4.472]:box(-j,s*.684,.001,.211,.204,.056,'天井瓷')
                post(1.10,-1.097,2.237,.279,.071,'灰钢管',16)
                post(1.10,-1.097,2.305,.296,.036,'灰钢管',16)
                for u in [-.244,.244]:
                    y=1.873
                    rod([(u,y,0),(u,y,2.76),(u,y-.194,2.867),(u,y-.313,2.233)],.026,'哑银',9)
                for k in range(9):stick((-.265,1.864,.256+.273*k),(.265,1.864,.256+.273*k),.019,'铝青',8)
        annex.ob['参考']='校园航拍中网格球顶旁可见低矮小间与银色方箱。按组合式水箱外形估建，尺寸、用途和配管待核实。'


def uncap():
    ob=find('综合楼 | 北翼 | 屋顶设备、天沟及检修构件')
    H=.32+6*FLOOR
    # Remove the old generator's complete cupola, including every railing and cap.
    global B
    save=B;B=MeshBatch('屋顶对照')
    try:
        observatory(-36.82/2+9.61,0,H+.31)
        tail=B.v
    finally:B=save
    m=ob.data
    coords=np.empty(len(m.vertices)*3,dtype=np.float32);m.vertices.foreach_get('co',coords)
    assert np.allclose(coords.reshape(-1,3)[-len(tail):],tail,atol=2e-5)
    bm=bmesh.new();bm.from_mesh(m)
    bmesh.ops.delete(bm,geom=list(bm.verts)[-len(tail):],context='VERTS')
    bm.to_mesh(m);bm.free();m.update()
    log('东北综合楼 · 撤除旧球顶及基座、外圈扶栏')

def interior_update():
    global NEXT,KIT,WINDOWS,LEVEL,PARENT,FRAME
    NEXT={o.name:o for o in S.objects}
    # Blender may suffix labels when the source is run in an existing session.
    NEXT.update(ORIGINAL_LABELS)
    KIT={};WINDOWS={}
    if GROUPS:
        GROUPS['04  教学区与连廊']=GROUPS['04  教学区']
        GROUPS['02  南门与体育馆']=GROUPS['02  体育馆  ·  南广场']
    else:
        GROUPS.update({c.name:c for c in S.collection.children_recursive})
    if not MATS:MATS.update({m.name:m for m in bpy.data.materials})
    PARENT=None;LEVEL=S.collection;FRAME=(0,0,0,0)
    if not VIEWS:VIEWS[:]=[m.camera for m in sorted(S.timeline_markers,key=lambda m:m.frame)]
    assert len(VIEWS)==18,len(VIEWS)
    finish_palette()
    uncap()
    for key in ('school_inside','staircase','parking','northhouse','northgate','gymhall','garden_return','planting_fix','north_campus','aerial_corrections','entry_details','east_garden','final_views'):
        if key in globals():
            log('改建 / '+key)
            globals()[key]()
    mount_windows()
    room_doors()
    west_tanks()
    finish_driveway()
    freetype()
    S.frame_end=len(VIEWS)
    S['场景范围']='江苏省姜堰中学本部 · 教学楼群、地下停车场、五四堂、南北两门、运动区及校园景观'
    S['方向']='世界 +Y 从南门指向教学区。地理北向约 (+0.71,+0.70)，教学区父级的 +X 近似向东，+Y 近似向北。'
    S['表现范围']='以实景照片为参考。已区分照片依据及推测的内部布局，详见阅读说明。'
    S['参考年代']='多时期公开资料综合复原 · 2026-12-26'
    S['镜头']='第 1–%d 帧为独立机位。第 46、47 帧为排球布置。'%len(VIEWS)
    S['核查说明']='第 29 帧前方横翼为三层加屋顶露台。第 27 帧为四层蓝顶连廊及五层断口。尺寸和年级对应不作现场实测结论。'
    S['镜头索引']=' · '.join(c.name for c in VIEWS)
    S.cycles.transparent_max_bounces=16;S.cycles.diffuse_bounces=4;S.cycles.max_bounces=7
    S.cycles.glossy_bounces=3
    bpy.context.view_layer.update()
    log('改建完成 / %s 个物体 / %s 个字样'%(len(S.objects),len(TYPESET)))

def initial_camera():
    k=FIRSTCAM
    S.frame_set(k);S.camera=VIEWS[k-1]
    for scr in (bpy.data.screens if bpy.app.background else [bpy.context.screen]):
        for a in scr.areas:
            if a.type=='VIEW_3D':
                sp=a.spaces.active;sp.clip_start=.025;sp.camera=S.camera
                if sp.region_3d:
                    r=sp.region_3d
                    r.view_rotation=S.camera.rotation_euler.to_quaternion()
                    r.view_distance=5.5
                    r.view_location=S.camera.matrix_world @ Vector((0,0,-5.5))
                    r.view_camera_zoom=1.5
                    r.view_perspective='CAMERA'


# ── 内置说明与手动检查 ──────────────────────────────────────────────────
INSIDE_GUIDE="""江苏省姜堰中学 · 古田东路本部

工程从第 19 帧的教室打开，共 52 个静态机位。第 01 帧回到校园鸟瞰。
第 29 帧看三层横翼、露台和单独上出屋面的楼梯间。第 49、50 帧分看两端。
第 27、28 帧看四层蓝顶敞廊。两端五楼间没有通道。第 48 帧看东向旋梯。
第 31 帧看北排西面的圆窗、分向台阶和三角花池。第 35 帧看旁边的车库下坡，第 51 帧俯看教学区。
第 37、38、39、52 帧可区分北门楼的网格球顶和东北综合楼的开缝穹顶。
球顶西侧小间与金属方箱、临街侧窗栏和校名墙按航拍及近照补建。方箱按水箱外形估建，用途未核实。
体育馆正面弧形宽梯接半层平台，再向左右两端上二楼。转折按 2019 年校庆航拍校正，级数、进深及门扇为推估。
体育馆第 46、47 帧切换为排球布置，其余帧为会议布置。可见性由关键帧控制。

教学区按照片及航拍判断层数和外廊形态。相对位置、尺寸、屋面设备、两端接廊的跨度与楼层细节为估算。
未按年级命名楼栋。中排两个错层楼段之间保留短梯，年级与各楼号的对应关系尚未确认。
教学楼房间按开间布置，南排、中排西翼、北排各有一间重点教室。课桌、授课内容及房间用途为情景示意。
大入口与短坡由用户在航拍上标出，位于北排西端圆窗梯厅旁，靠楼下坡。西南侧的窄口另作通道，具体功能未确认。
车库内的弯道、坡度、净高、分道、柱网与车位均为视觉复原。屋顶水箱的位置按比例估计。体育馆底层布置也属示意。
行政楼仅保留外观。室内、树木、校名和标牌都由几何与程序材质构成。

教学楼门扇在集合 04h 中。局部 Z 旋转控制开合，0° 关闭，前门 −90°、后门 90° 全开。
每个房间默认至少一扇敞门。合页与把手为建模示意。复查时门扇开启至少 81° 才算敞门。
在「脚本」工作区选择「建筑复查.py」，显示相关集合后按 Alt + P 可手动检测。
检查结束后返回原机位。它能发现模型中的偏移、遮挡和悬空，不能验证实景尺寸。
"""
SOURCES+="""
2026-12-25 至 26 日补充。影像年份不一致，采用多角度能相互印证的部分。
校园航拍    https://www.douyin.com/video/7080444101090479367
校园近景    https://www.douyin.com/note/7326102074930875663
北门外景    https://www.sohu.com/a/420248866_205298
校内照片    https://www.zhihu.com/question/28120142/answer/157161547
校内照片    https://www.zhihu.com/question/28120142/answer/715953720
教室照明    https://www.jycfd.cn/html/album/1383/2020/10-09/092447176-19720.html
教室照片    https://www.jycfd.cn/html/album/1383/2020/12-15/091449928-21322.html
教研活动    https://www.jycfd.cn/html/album/1383/2023/10-25/100655362-51550.html
体育馆台阶  https://www.sohu.com/a/345352432_205298
场馆照片    https://www.jycfd.cn/html/album/1383/2024/01-23/103612234-124033.html
场馆照片    https://www.jycfd.cn/html/album/1383/2024/01-23/105538656-124037.html
场馆照片    https://www.jycfd.cn/html/album/1383/2024/01-23/103219544-124031.html
会场布置    https://www.sohu.com/a/476575867_121123864
"""
VALIDATOR=r'''# -*- coding: utf-8 -*-
"""江苏省姜堰中学 · 手动复查
在原工程的对象模式下，显示所有相关集合，按 Alt + P 运行。大场景需要等候。
程序检测已建构件的相对位置、地面、净高、栏杆、门窗、车位、树木和机位。
测试点按本版几何布置。移动整栋楼或更名后，需要相应更新测试。
结果只反映模型。程序不联网、不保存，不创建任务，运行结束会恢复当前机位。
"""
import bpy

def inspect_campus(s):
    from mathutils import Vector
    HICOURT=1.51
    # teaching wing, clear bay count, storeys, local angle, raised ground
    WINGS={
     'A':('教学楼 | 南排',42.,6,5,0,0),
     'B':('教学楼 | 中排西翼',42.91,6,5,0,0),
     'C':('教学楼 | 中排东翼',43.67,6,5,0,HICOURT),
     'D':('教学楼 | 北排',55.67,7,5,0,HICOURT),
     'E':('教学楼 | 横翼',34.62,5,3,0,0),
     'F':('综合楼 | 北翼',36.82,5,6,-39,0),
     'G':('综合楼 | 东翼',37.93,5,6,-91.94,0)}
    FOCUS={('A',2,2),('B',1,4),('D',3,2)}

    import numpy as np
    from math import degrees
    bpy.context.view_layer.update()
    case={'教学楼 | 南排':(42.,12.4),'教学楼 | 中排西翼':(42.91,12.4),'教学楼 | 中排东翼':(43.67,12.4),'教学楼 | 北排':(55.67,12.4),'教学楼 | 横翼':(34.62,12.4),'综合楼 | 北翼':(36.82,12.4),'综合楼 | 东翼':(37.93,12.4),'北楼 | 主楼':(44.3,17.03),'南排 | 转角塔楼':(6.66,13.46),'南排至中排 | 蓝顶敞廊':(25.62,6.522),'横翼 | 红砖方窗楼梯间':(5.093,12.431),'体育馆 | 主场轴线':(39.6,43.08),'层叠式弧形楼梯':(10.05,9.27)}
    for ob in s.objects:
        if ob.type=='EMPTY' and any(n in ob.name for n in ['圆窗梯厅','梯厅 /','楼梯厅 /']):
            case[ob.name]=(4.91,12.277)
    trees=[ob for ob in s.objects if ob.type=='MESH' and '共享枝叶' in ob.data.name]
    def fmt(p):return [round(float(w),3) for w in p]
    def matrix(m):return np.array(m,dtype=np.float64)
    def co(m):
        d=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',d);return d.reshape(-1,3)
    cache={};info=[]
    for l,(w,d) in case.items():
        b=s.objects[l];n=b.matrix_world.inverted()
        box=[w/2,d/2]
        for o in trees:
            to=n@o.matrix_world;p=to.translation
            if abs(p.x)>box[0]+6.7 or abs(p.y)>box[1]+6.7:continue
            if o.data.name not in cache:cache[o.data.name]=co(o.data)
            vv=cache[o.data.name]@matrix(to)[:3,:3].T+np.array(p)
            dist=np.max(np.abs(vv[:,:2])-np.array(box),axis=1)
            if l=='层叠式弧形楼梯':dist=np.where(vv[:,1]<0,np.linalg.norm(vv[:,:2],axis=1)-4.755,np.maximum(np.abs(vv[:,0])-5.,vv[:,1]-2.14))
            if l in ('圆窗梯厅 / 南排','圆窗梯厅 / 中排西翼','圆窗梯厅 / 中排东翼','圆窗梯厅 / 北排'):
                u=vv[:,0]*(1 if '东翼' not in l else -1);v=vv[:,1]
                dist=np.minimum(dist,np.maximum.reduce([-u-2.545, v-7.746-(u+2.545)*.0876,u-.674-.811*v,3.37-v]))
                if l=='圆窗梯厅 / 北排':
                    dist=np.minimum(dist,np.maximum.reduce([np.abs(u)-2.545,v+6.1,-11.459-v]))
                    dist=np.minimum(dist,np.maximum.reduce([-u-2.545, v-9.019+(u+2.545)*.224,u-.684-.811*v,3.37-v]))
            hit=(dist<.105)&(vv[:,2]>.26)
            if hit.sum():
                r=(l,o.name,fmt(p),fmt(o.matrix_world.translation),fmt(o.scale),int(hit.sum()),round(float(dist[hit].min()),4))
                print('HIT',r);info.append(r)
    print('TREES',len(trees),'HIT',len(info),flush=True)
    import math
    from collections import Counter
    from mathutils import Vector,Matrix
    s.frame_set(19);bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    objs={o.name:o for o in s.objects}
    sch=objs['教学区 · 东西排布']
    A=sch.matrix_world.copy()
    E=objs['教学楼 | 横翼']
    HICOURT=1.51
    F=3.86
    bad=Counter();count=Counter()
    rows=[]
    def ray(p,d,l=6,frame=A):
        loc=frame@Vector(p)
        direction=frame.to_3x3()@Vector(d)
        direction.normalize()
        hit,pt,n,index,ob,m=s.ray_cast(dg,loc,direction,distance=l)
        if hit:return tuple(round(t,4) for t in frame.inverted()@pt),round((loc-pt).length,5),ob.name
        return None,999,''
    def sample(label,pt,h=2.,frame=A,skip_ground=False,rel=.073):
        x,y,z=pt
        foot=(x,y,z+.038)
        roof=ray(foot,(0,0,1),h,frame)
        base=ray(foot,(0,0,-1),rel,frame)
        status='OK'
        if roof[0] and roof[1]<h-.038:
            status='遮挡 '+roof[-1]
        elif not skip_ground and not base[0]:
            status='悬空'
        count[label]+=1
        if status!='OK':
            k=label+' '+status
            if bad[k]<2:print('!!',label,' '.join('%.3f'%v for v in pt),status,roof[:2],base[0],flush=True)
            bad[k]+=1
    def straight(label,a,b,levels=1,delta=F,step=.41,h=1.98,frame=A):
        n=max(2,math.ceil(math.dist(a,b)/step))
        for j in range(levels):
            for i in range(n+1):
                p=Vector(a).lerp(Vector(b),i/n);p.z+=delta*j
                sample(label,tuple(p),h,frame)
    for x in [39.723,40.376,41.056]:
        for q in range(2):
            for i in range(16):
                y=50.742+(4.585+.854+0.413)*q+(i+.5)*4.585/16
                z=-3.34+(i+1+q*16)*(1.95+3.34)/32
                sample('地库人行梯',(x,y,z),1.98)
        straight('人行梯平台',(x,55.38,-.695),(x,56.548,-.695))
        straight('庭院上口',(x,61.221,1.95),(x,69.91,1.95))
    for x in [10.82,29.52]:
        for dx,dy in [(.671,.546),(-1.379,.215),(.041,-1.761),(-1.554,-1.178),(1.644,1.455),(1.712,-1.448)]:
            check=ray((x+dx,57.05+dy,-.195),(0,0,1),8.)
            if not '四坡透光玻璃' in check[2] and not '采光井' in check[2]:bad['天窗阻断 '+check[2]]+=1
            count['天窗']+=1
    for u in [1.49,3.8,16.23,22.812,30.975,40.121]:
        for v in [33.42,37.51,43.876,49.222,53.14,59.11,66.772,73.58,77.31]:
            check=ray((u,v,-1.8),(0,0,1),7.)
            if check[-1].startswith(('沙盘','校地','校内道','摄影')):bad['地下层残片 '+check[-1]]+=1
            count['地库残片']+=1
    def check_drive():
        # 独立的测点。固定北排梯厅与车道的相对位置，避免坡道移位后测点随之偏移。
        m=objs['大入口 | 北排西端树下车行坡道'].matrix_world.copy()
        n=objs['圆窗梯厅 / 北排'].matrix_world
        t0=20.15230655353
        R=10.8
        arc=math.radians(39)
        L=t0+R*arc
        def require(label,result):
            count[label]+=1
            if not result:bad[label]+=1
        def p(t,v):
            dz=3.42/23.25
            a=min(28.01,max(0,t-6.26))
            rise=a*a/8.44 if a<4.22 else 23.25-(28.01-a)**2/10.6 if a>22.71 else a-2.11
            angle=min(arc,max(0.,(t-t0)/R))
            beyond=max(0,t-L)
            return min(t,t0)+(R+v)*math.sin(angle)+beyond*math.cos(arc),(R+v)*math.cos(angle)-R-beyond*math.sin(arc),.084-rise*dz
        require('主入口接路点',(m.translation-Vector((39.37,144.94,0))).length<.015)
        require('主坡道方向',(m.to_3x3()@Vector((1,0,0))-Vector((1,0,0))).length<.005)
        require('主入口与北排梯厅',(n.inverted()@m@Vector((15.249,0,0))-Vector((-2.545,-2.637,-1.63))).length<.022)
        require('坡底与北排车道',(A.inverted()@m@Vector(p(34.27,0))-Vector((7.1855,73.084,-3.336))).length<.018)
        for v in [-2.11,-1.046,0,1.333,2.125]:
            for a,b,dz in ((0,6.16,0),(10.48,15.249,-.7015)):
                start=ray((a,v,1.16),(0,0,-1),3.,m)
                stop=ray((b,v,1.16),(0,0,-1),3.,m)
                require('接坡铺地与下坡方向',start[0] and stop[0] and abs(stop[0][2]-start[0][2]-dz)<.034)
            hit=ray((10.48,v,.087),(0,0,-1),.52,m)
            require('标注坡口位置',hit[0] and -.237<hit[0][2]<-.199 and '主坡道' in hit[2])
        for j in range(209):
            t=-5.55+j*.195
            for v in (-2.393,-1.89,-1.24,-.22,.205,1.24,1.885,2.39):
                sample('西端接坡' if t<10.48 else '北排主入口' if t<15.249 else '地库入口顶板' if t<t0 else '车行转弯' if t<L else '北排缓坡',p(t,v),2.12,m)
        # 地面上方的侧向护墙和敞口栏杆。地下段的墙随道路弯转。
        for q in range(25):
            t=.789+q*1.036
            x,y,z=p(t,0)
            a=max(0,(t-t0)/R)
            for side in (-1,1):
                d=(math.sin(a)*side,math.cos(a)*side,0)
                pt=(x,y,z+(.156 if t<10.48 else .274))
                hit=ray(pt,d,3.,m)
                require('坡道侧墙位置',hit[0] is not None and 2.51<hit[1]<2.78)
                if 10.48<t<14.91:
                    hit=ray((x,y,1.176),d,3.11,m)
                    require('坡道临空防护',hit[0] is not None and 2.735<hit[1]<2.928)
        for v in (-2.067,-1.245,-.19,1.241,2.053):
            straight('北排地下通车',(7.243,73.084+v,-3.339),(38.231,73.084+v,-3.339),step=.312,h=2.12)
        for y in [54.99,57.75,59.041]:
            straight('采光井下方车道',(1.78,y,-3.34),(38.431,y,-3.34),h=2.12)
            hit=ray((.314,y,-1.761),(-1,0,0),2.25)
            require('庭院西面无车洞',hit[0] is not None and -.978<hit[0][0]<-.809 and '挡土墙' in hit[2])
        for x in [-12.623,-9.611,-7.194,-5.097,-3.061,-1.327]:
            for y in [54.41,56.083,57.911,59.61]:
                hit=ray((x,y,.112),(0,0,-1),.11)
                require('庭院西侧铺地',hit[0] is not None and abs(hit[0][2]-.068)<.03)
        for j in range(21):
            x=-3.476+11.61*(j+.5)/21
            for v in (-.33,.163,.69):
                sample('西南踏步',(x,45.582+v,.073-3.403*j/21),2.015)
            sample('西南窄坡',(x,45.582-.74,.068-3.403*(j+.5)/21),2.015)
        for v in (-.74,.207,.699):
            straight('西南地面接坡',(-4.42,45.582+v,.068),(-3.493,45.582+v,.068),step=.09)
            straight('西南坡底接驳',(8.199,45.582+v,-3.339),(9.602,45.582+v,-3.339),step=.126)
        for x in [9.02,9.597,10.243]:
            straight('西南下行通道',(x,45.765,-3.339),(x,40.197,-3.339),step=.124)
    check_drive()

    for r in [2.44,3.33,4.27]:
        for i in range(26):
            a=math.pi*(i+.5)/26
            for j in range(4):
                sample('东向旋梯',(49.85+r*math.sin(a),36.815-r*math.cos(a),.44+F*(j+(i+1)/26)),2.12)
    for u in [47.033,48.108,48.758]:
        straight('旋梯平台',(u,32.684,.44),(u,40.817,.44),5)
    for u in [41.975,43.512,44.33,45.761,46.758]:
        straight('南中排外廊',(u,-4.802,.44),(u,33.465,.44),4)
    straight('南排接驳',(38.993,-4.764,.44),(45.57,-4.764,.44),5)
    straight('中排接驳',(42.33,31.13,.44),(42.33,40.081,.44),4)
    for u in [42.043,44.16,46.739]:
        for v in [6.65,9.11,14.55,17.819,21.643,25.519,31.153]:
            q=ray((u,v,19.321),(0,0,-1),8)
            if not q[0] or not 14.54<q[0][2]<15.693 or '弧形雨棚' not in q[-1]:bad['蓝顶五楼断口 '+q[-1]]+=1
            count['蓝顶断口']+=1
            q=ray((u,v,13.113),(0,0,-1),1.76)
            if not q[0] or abs(q[0][2]-12.02)>.019:bad['四层地面 '+q[-1]]+=1
            count['蓝顶四层']+=1
    for u in [42.329,44.336,46.775]:
        # 两端的五楼均应有栏杆或实体墙止挡。
        for y,sg in [(5.05,1),(32.867,-1)]:
            for dz in [.15,.866]:
                q=ray((u,y,15.88+dz),(0,sg,0),1.615)
                if not q[0]:bad['南北五楼开口 '+str((u,y,dz))]+=1
                count['五楼止挡']+=1
    for v in [59.946,60.14,64.021,67.66,69.748,69.864]:
        for u in [44.57,45.77,47.24]:
            q=ray((u,v,16.68),(0,0,-1),6)
            if not q[0] or abs(q[0][2]-13.53)>.02:bad['北侧四层 '+q[-1]]+=1
            count['北侧四层']+=1
    for u in [45.887,46.501,47.573]:straight('北侧连廊',(u,57.581,1.95),(u,71.616,1.95),4)
    for label in ['南排','中排西翼','中排东翼','北排','横翼']:
        ob=objs['教学楼 | '+label]
        w={'南排':42,'中排西翼':42.91,'中排东翼':43.67,'北排':55.67,'横翼':34.62}[label]
        z=ob.matrix_world.translation.z
        top=ray((.41,.18,28),(0,0,-1),22,ob.matrix_world)
        levels=ob['层数']
        row=(label,levels,round(z+.32,3),round(top[0][2]+z,3) if top[0] else '',w)
        print('楼层、首层、屋顶、开间总宽度',row,flush=True)
        rows.append(row)
        if not top[0] or abs(top[0][2]-(.32+F*levels+(.003 if label=='横翼' else .317)))>.152:bad['屋顶标高 '+label]+=1
        for y in [-5.381,-4.553,-3.966]:
            straight('教室前走廊 '+label,(-w*.5+.41,y,.32),(w*.5-.37,y,.32),levels,frame=ob.matrix_world,step=1.225)
    for n in ['圆窗梯厅 / 南排','圆窗梯厅 / 中排西翼','圆窗梯厅 / 北排','横翼 | 红砖方窗楼梯间','圆窗梯厅 / 中排连廊','圆窗梯厅 / 中排东翼','楼梯厅 / 北排东','楼梯厅 / 东北','梯厅 / 综合东翼']:
        t=objs[n]
        lv=t['层数']+(1 if '横翼' in n else 0)
        for j in range(lv-1):
            for i in range(12):
                y=-2.851+(i+.5)*3.694/12
                z=.32+F*(j+(i+1)/24)
                sample(n,(-1.177,y,z),frame=t.matrix_world)
                sample(n,(1.177,-2.008-y,z+F/2),frame=t.matrix_world)
        sgn=-1 if '中排连廊' in n else (1 if t.location.x<0 else -1)
        if n in ['圆窗梯厅 / 南排','圆窗梯厅 / 中排西翼','圆窗梯厅 / 北排','圆窗梯厅 / 中排东翼']:
            for tt in [.703,1.468,2.061]:
                p=Vector((sgn*2.545,-3.46,.32))
                q=Vector((math.cos(math.radians(39))*sgn,-math.sin(math.radians(39)),0))
                straight(n+' 梯间转角',(0,-4.82,.32),p+q*tt,lv,frame=t.matrix_world,step=.107)
                straight(n+' 梯前外廊',p+q*tt,p+q*tt+Vector((sgn*math.sin(math.radians(39)),math.cos(math.radians(39)),0))*1.736,lv,frame=t.matrix_world,step=.143)
        else:straight(n+' 入口',(sgn*3.99,-4.82,.32),(0,-4.82,.32),lv,frame=t.matrix_world)
    for i in range(9):
        for j in range(5):
            sample('错层接合',(46.397,44.182+(i+.5)*2.581/9,.44+F*j+1.51*(i+1)/9))
    straight('横翼外廊',(-17.276,-4.777,.32),(22.064,-4.777,.32),4,frame=E.matrix_world,step=.351)
    straight('西端折角',(54.301,57.565,.44),(62.352,50.996,.44),4,frame=Matrix.Identity(4),step=.207)
    straight('东端接廊',(101.773,51.158,4.30),(118.349,51.158,4.30),1,frame=Matrix.Identity(4),step=.247)
    straight('东端折角',(118.341,51.158,4.30),(118.341,55.487,4.30),frame=Matrix.Identity(4),step=.188)
    for v,sg in [(58.539,1),(70.996,-1)]:
        for u in [45.81,46.757,47.384]:
            q=ray((u,v,18.044),(0,sg,0),1.221)
            if not q[0]:bad['北廊五楼端栏 '+q[-1]]+=1
            count['五楼端栏']+=1

    # Geometry only. The measurements here remain scene values, not field observations.
    import re
    H=5.59;G=.289
    def corridor(title,mm,a,b,base,h=2.,dd=.2):
        straight(title,(*a,base),(*b,base),frame=mm,h=h,step=dd)
    def crossing_test():
        field=objs['体育馆 | 主场轴线'].matrix_world
        for q in [-1,1]:
            for x in [-14.876,14.876]:
                for i in range(16):
                    y=(i+.52)*4.398/16
                    sample('体育馆一二层梯道',(x-.864+q*.38,14.251+y,G+(H-G)*.5*(i+1)/16),2.12,field)
                    sample('体育馆一二层梯道',(x+.864+q*.38,18.649-y,G+(H-G)*.5*(1+(i+1)/16)),2.12,field)
                corridor('体育馆休息平台',field,(x-1.43,19.512+q*.433),(x+1.43,19.512+q*.433),G+(H-G)/2)
                corridor('底层转梯',field,(x-.864+q*.37,11.184),(x-.864+q*.37,14.188),G)
                corridor('二层转梯',field,(x+.864+q*.374,13.058),(x+.864+q*.374,14.197),H)
            for t in [-1,1]:
                for dk in [-.205,.194]:
                    corridor('一层玻璃门',field,(q*20.878,t*10.325+dk),(q*15.021,t*10.325+dk),G,2.21,.113)
            # Measure from the paving through the first riser. A connected upper
            # storey by itself does not demonstrate that the entrance is usable.
            def levels(label,line):
                last=None
                for u,v,z in line:
                    sample(label,(u,v,z),2.083,field)
                    hit=ray((u,v,z+.09),(0,0,-1),.15,field)[0]
                    if last is not None and hit:
                        count[label+'相邻高差']+=1
                        if not -.047<hit[2]-last<.213:bad[label+'相邻高差']+=1
                    if hit:last=hit[2]
            for t in [-1,1]:
                for dk in [-.269,0,.269]:
                    v=t*10.325+dk
                    ground=.014 if q<0 else -.033
                    levels('一楼室外至门槛',[(q*u,v,z) for u,z in [(22.6,ground),(22.04,ground),
                          (21.712,(ground+.255)*.5),(21.209,.255),(20.728,G),(20.364,G+.018),(19.982,G),(19.363,G)]])
            for offset in [.371,1.21,2.995]:
                x=offset*q
                path=[(-35.931,x,.014)]
                for i in range(16):
                    t=(i+.5)/16;half=4.39+3.584*(1-t)**2.04
                    path.append((-31.08-(1-t)*(3.677+.683*(1-(x/half)**2)),x,.014+5.576*(i+1)/32))
                path.extend([(-30.86,x,2.802),(-29.49,x,2.802)])
                levels('弧形广场台阶',path)
                corridor('梯间平台横穿',field,(-29.48,x),(-29.48,4.307*q),2.802,2.054,.19)
                u=-30.43+offset*.66
                path=[(u,4.24*q,2.802)]
                for i in range(16):
                    path.append((u,q*(4.39+5.52*(i+.5)/16),2.802+2.788*(i+1)/16))
                path.append((u,11.51*q,H))
                levels('体育馆两侧折返梯',path)
                corridor('露台转角',field,(u,11.51*q),(-23.15,11.51*q),H,2.062,.138)
            corridor('露台至门廊',field,(-25.009,q*11.51),(-25.009,q*1.111),H,2.092,.141)
            for y in (.73,2.693,5.422,8.786):
                hit=ray((-26.894,y*q,H+1.088),(-1,0,0),1.07,field)
                count['二层平台护栏']+=1
                if '扇形大阶梯' not in hit[2]:bad['二层平台护栏']+=1
            for sgn in [-1,1]:
                for t in [1.132,1.63,.741]:
                    corridor('体育馆二层玻璃门',field,(sgn*23.891,t*q),(sgn*18.683,t*q),H,2.25,.085)
            for cx in [-9.055,9.055,-2.952,2.952]:
                corridor('会场纵向过道',field,(cx,-14.653),(cx,13.651),H+.026,2.285)
            for y in [-14.786,3.611,13.311]:
                corridor('会场横向过道',field,(-9.161,y),(9.161,y),H+.021,2.198)
            for x in [q*.911,q*1.562,q*.465]:
                corridor('门厅正门至场内',field,(-23.936,x),(-8.645,x),H,2.144,.14)
            for sg in [-1,1]:
                corridor('二层看台背廊',field,(q*18.885,sg*.251),(q*18.885,sg*13.247),H,2.115)
                corridor('二层看台进场',field,(q*18.889,sg*13.36),(q*8.873,sg*13.36),H,2.08)
            for x in [4.136,4.64,11.903]:
                for i in range(24):
                    for sign in [-1,1]:
                        sample('东西看台梯道',(sign*(9.726+(i+.5)*.35),q*x,H+(i+1)*.164),1.997,field)
            for x in [4.399,4.767,13.916]:
                for i in range(10):sample('南看台梯道',(q*x,-16.722-(i+.5)*.346,H+(i+1)*.164),2.057,field)
            for x in [9.714,10.16,10.582]:
                for i in range(5):sample('上主席台',(q*x,14.287+(i+.5)*.32,H+.031+(i+1)*.862/5),2.142,field)
        corridor('主席台净空',field,(-10.347,18.613),(10.347,18.613),H+.893,2.608)
        for x in [-11.427,-3.262,3.292,11.094]:
            corridor('一层纵向通道',field,(x,-15.943),(x,16.003),G,2.213)
        for y in [-8.931,8.929]:
            corridor('一层横向通道',field,(-18.345,y),(18.345,y),G,2.134)
        for frame in [46,47,40,19]:
            s.frame_set(frame);bpy.context.view_layer.update()
            for col,hidden in [('02e  会场铺装与活动座席',frame in (46,47)),('02f1  排球网与裁判台',frame not in (46,47))]:
                oo=list(next(cc for cc in s.collection.children_recursive if cc.name==col).all_objects)
                nerr=sum(1 for o in oo if o.hide_render!=hidden or o.hide_viewport!=hidden)
                if not oo or nerr:bad[f'切换{frame} {col}']+=nerr or 1
                count['体育馆布置切换']+=len(oo)
            if frame==46:
                for x in [-7.16,-3.5,0.,3.5,7.16]:
                    for pa,pb in [(-13.807,-.495),(.497,13.811)]:
                        corridor('运动场地净空',field,(x,pa),(x,pb),H+.012,7.019,.333)
    crossing_test()
    def thorough():
        for k,(label,w,n,lv,ang,lift) in WINGS.items():
            p=objs[label];M=p.matrix_world;L=w/n
            for f in range(lv):
                z=.32+f*3.86
                for j in range(n):
                    crossing=(k in 'BD' and j==n-1 or k=='C' and j==0)
                    x=(j+.5-n/2)*L
                    if crossing:
                        corridor('教学楼穿廊',M,(x,-4.05),(x,5.38),z,2.08)
                        continue
                    routes=0
                    for q in (0,1):
                        sign=1 if q else -1
                        dx=x+sign*(L*.5-.927)
                        which=label.split(' | ')[1]+' %dF-%02d'%(f+1,j+1)+(' 前门' if q else ' 后门')
                        leaf=objs.get('门扇 | '+which)
                        count['门扇与合页']+=1
                        if leaf is None or leaf.parent!=p or len(leaf.children)!=1 or leaf.get('门轴')!=sign:
                            bad['门扇或观察窗缺失 '+which]+=1
                            continue
                        swing=-sign*math.degrees(leaf.rotation_euler.z)
                        if swing<-.05 or swing>90.05:bad['门轴超限 '+which]+=1
                        if swing>=81:
                            for d in [-.204,0,.204]:
                                corridor('教室敞门 '+k,M,(dx+d,-3.997),(dx+d,-2.616),z,2.057,.191)
                            for d in [-.198,.198]:
                                corridor('房间入口内侧 '+k,M,(dx,-2.692+d),(x,-2.692+d),z,2.053,.253)
                            routes+=1
                        elif swing<2.0:
                            hit=ray((dx,-4.022,z+.751),(0,1,0),1.135,M)
                            if not hit[0] or hit[-1]!=leaf.name:bad['闭门缺扇 '+k]+=1
                            count['关闭门扇']+=1
                    if routes==0:bad['房间未留敞门 '+which.rsplit(' ',1)[0]]+=1
                    count['开间可进入']+=1
                    for q in [-1,1]:
                        hit=ray((x+q*L*.246+.231,5.119,z+1.631),(0,1,0),1.242,M)
                        if not '可透视玻璃' in hit[2]:bad['窗洞 '+k+' '+hit[2]]+=1
                        count['教室临外窗']+=1
            for f in range(lv):
                top=ray((0,-4.489,.32+f*3.86+.259),(0,0,-1),.491,M)
                if not top[0] or abs(top[0][2]-.32-f*3.86)>.024:bad['走廊标高 '+k]+=1
                count['各层标高']+=1
        dt=objs['圆窗梯厅 / 北排'].matrix_world
        for v in (-1.714,-.871,0,.867,1.713):
            for i in range(11):
                sample('北排西面主台阶',(-6.487+3.951*(i+.5)/11,-8.818+v,.071+1.879*(i+1)/11-1.63),2.04,dt)
            corridor('圆窗梯厅门前',dt,(-2.636,-8.818+v),(-.172,-8.818+v),.32,2.073,.073)
        for x in (-1.778,-.672,.426,1.517):
            straight('北排加深梯厅',(x,-10.779,.32),(x,-4.538,.32),5,step=.177,h=2.134,frame=dt)
            corridor('北排接入庭院',dt,(x,-10.72),(x,-12.76),.32,2.073,.067)
        for y in (53.268,54.024,54.684,55.391,56.166):
            for i in range(11):
                sample('庭院外阶',(-8.238+3.601*(i+.5)/11,y,.071+1.879*(i+1)/11),2.06)
            corridor('庭院外阶入口',A,(-4.739,y),(1.334,y),1.95,2.061,.122)
        for x in (-3.731,-2.826,-1.971,-.738,.883):
            corridor('花园西端步道',A,(x,53.38),(x,60.741),1.95,2.06,.118)
        for y in (58.224,59.344,60.344):
            corridor('庭院步道交叉',A,(-4.386,y),(1.612,y),1.95,2.071,.072)
        for j in (1,2,3):
            for dy,dz in [(0,0),(.918,0),(-.875,0),(0,.863),(0,-.736),(-1.327,0),(1.361,.07)]:
                r=ray((-3.111,-8.818+dy,.32+3.86*(j+.5)+dz),(1,0,0),1.004,dt)
                count['北排西端圆洞']+=1
                if bool(r[0])!=(abs(dy)>1.2):
                    bad['北排西端圆洞 '+r[2]]+=1
                    print('!! 圆洞',j,dy,dz,r)
            r=ray((-3.111,-8.818,.32+3.86*j+1.03),(1,0,0),1.007,dt)
            count['北排孔下护栏']+=1
            if not r[0] or not '延伸梯厅' in r[2]:bad['北排孔下护栏 '+r[2]]+=1
        for j in range(5):
            r=ray((-3.191,-1.563,1.361+j*3.86),(1,0,0),1.016,dt)
            count['梯厅西墙方窗']+=1
            if not '可透视玻璃' in r[2]:bad['梯厅西墙方窗 '+r[2]]+=1
        for y in (56.977,57.776,58.313,59.73,60.426):
            r=ray((-4.162,y,2.658),(-1,0,0),.98)
            count['三角花池上缘']+=1
            if not r[0] or abs(r[0][0]+4.59)>.075:bad['花池外护栏 '+r[2]]+=1

        for v in [56.951,57.567,58.598]:
            corridor('庭院东侧楼梯接驳',A,(41.361,v),(42.48,v),1.95,2.007,.09)
    thorough()
    def links_check():
        import numpy as np
        I=Matrix.Identity(4)
        def walk(title,f,from_pt,to_pt,ht,lv=4,step=.214):
            straight(title,(*from_pt,ht),(*to_pt,ht),lv,F,step,2.02,f)
        # Entire path through B, angled rises and both ends of C.
        for d in [-.411,0,.411]:
            walk('西翼穿堂',A,(46.397+d,32.707),(46.397+d,44.158),.44,5)
            walk('东翼穿堂',A,(46.397+d,46.818),(46.397+d,57.373),1.95,5)
            walk('东翼西端过道',A,(42.471,57.809+d),(49.772,57.809+d),1.95,5)
            walk('东翼北口',A,(46.961+d,55.3),(46.961+d,59.86),1.95,4)
            z=4.3
            for i in range(9):
                sample('东端九级踏步',(118.341+d,55.533+2.694*(i+.5)/9,z+1.51*(i+1)/9),2.042,I)
            corridor('东端渐宽板',I,(118.341+d,58.278),(118.341+d,61.47+.211*d),z+1.51,2.033,.105)
            corridor('东端入廊',I,(118.341+d,61.47+.211*d),(117.773+d,64.171+.211*d),z+1.51,2.033,.105)
            walk('行政楼外廊西段',I,(41.091,32.738+d),(56.731,32.738+d),4.3,1)
            walk('行政楼外廊北段',I,(56.747+d,32.81),(56.747+d,51.125),4.3,1)
            for x in [43.021,48.749,52.187]:
                r=ray((x,32.76,3.341),(0,0,1),.869,I)
                count['行政楼外廊架空']+=1
                if not r[0] or not 3.6<r[0][2]<4.298:bad['行政楼外廊架空']+=1
            for x in [103.033,107.606,111.176,115.446,118.734]:
                r=ray((x,51.147,3.337),(0,0,1),.884,I)
                count['东端底层架空']+=1
                if not r[0] or not 3.6<r[0][2]<4.298:bad['东端底层架空']+=1
        for z in [.44,4.3,8.16,12.02,15.88]:
            for dx in [-1.4,0,1.4]:
                # Bottom and top have guard rails on the side without steps.
                for y,stop in [(33.569,z>15.8),(40.169,z<.5)]:
                    v=y+dx*.372
                    corridor('旋梯步口',A,(46.157,v),(49.491 if stop else 49.816,v),z)
                    if stop:
                        count['旋梯尽端防护']+=1
                        q=ray((49.44,v,z+1.12),(1,0,0),.677)
                        if not q[0] or '片柱' not in q[-1]:bad['旋梯尽端防护']+=1
        def test_bridge(label,m,a,b):
            a=Vector(a);b=Vector(b);dy=(b-a).normalized();dx=Vector((dy.y,-dy.x))
            span=(a-b).length
            lead=(span-2.756)/2
            for dk in [-.38,0,.38]:
                p=a+dx*dk
                def at_dist(h):return tuple(p+h*dy)
                walk(label+' 下端',m,at_dist(-.91),at_dist(lead-.036),.44,4,.164)
                for j in range(4):
                    for i in range(9):
                        sample(label+' 台阶',(*at_dist(lead+2.756*(i+.5)/9),.44+j*F+1.51*(i+1)/9),2.051,m)
                walk(label+' 上端',m,at_dist(lead+2.787),at_dist(span+1.058),1.95,4,.164)
        test_bridge('北翼至北排',A,(46.4185,95.389),(45.833,82.475))
        near=objs['综合楼 | 东翼'].matrix_world @ Vector((11.2745,-6.181,0))
        far=A @ Vector((55.045,71.6185,0))
        test_bridge('综合东翼至北排',I,near[:2],far[:2])
        fs=objs['综合楼 | 北翼'].matrix_world;gs=objs['综合楼 | 东翼'].matrix_world
        for step in [-.341,0,.341]:
            start=fs@Vector((17.122,-4.784+step,.32))
            mid=fs@Vector((19.32,-4.784+step,.32))
            mid2=gs@Vector((-19.943,-4.824+step,.32))
            end=gs@Vector((-17.275,-4.824+step,.32))
            for aa,bb in [(start,mid),(mid,mid2),(mid2,end)]:
                walk('综合楼转角',I,aa[:2],bb[:2],.44,6,.119)
        for x in [-.864,-.031,.83]:
            for j in range(3):
                corridor('横翼半圆平台',objs['横翼 | 红砖方窗楼梯间'].matrix_world,(x,1.756),(x,6.584),.32+F*(j+.5))
        def see(label,x,y,z,top,m=A):
            v=ray((x,y,z),(0,0,-1),5.588,m)
            count[label]+=1
            if not v[0] or abs(v[0][2]-top)>.033:
                print('!!',label,x,y,z,v);bad[label]+=1
        for y in (-5.322,-2.813,-.452,1.331,2.344,5.232):
            corridor('横翼三层屋面',E.matrix_world,(-13.044,y),(13.094,y),.32+F*3,2.11,.233)
        for i in range(15):
            # The central field of the roof, excluding eaves, drains and rooftop service rooms.
            see('横翼屋面高度',-11.6+i*1.633,.813,16.846,.32+F*3,E.matrix_world)
        for x in (45.603,46.259,46.953):
            for i in range(9):
                for j in range(5):
                    sample('西翼错层踏步',(x,44.182+2.581*(i+.5)/9,.44+F*j+1.51*(i+1)/9))
        for u in [-4.103,-3.51,-3.009,-2.351,-1.107,-.542,.084,.732,1.111,2.367,2.981,3.557,4.113]:
            for j in range(5):
                r=ray((48.721,36.815+u,.44+j*F+1.633),(1,0,0),1.221)
                count['旋梯开敞面']+=1
                if r[0]:bad['旋梯开敞面 '+r[-1]]+=1
        for y in (35.008,38.622):
            for j in range(5):
                r=ray((48.721,y,.44+j*F+1.633),(1,0,0),1.221)
                count['旋梯片柱']+=1
                if not r[0] or '片柱' not in r[2]:bad['旋梯片柱缺失']+=1
        # Car bounds after transformations plus closest column and individual floor contacts.
        for o in objs.values():
            if not o.name.startswith('车库 | '):continue
            T=A.inverted()@o.matrix_world
            p=T.translation;me=o.data
            cv=np.empty(3*len(me.vertices),np.float32);me.vertices.foreach_get('co',cv)
            pts=cv.reshape(-1,3)@np.array(T)[:3,:3].T+np.array(p)
            u=4.69+2.58*(round((p.x-4.69)/2.58-.5)+.5)
            v=min([34.622,45.826,51.157,62.85,68.051,78.07],key=lambda y:abs(p.y-y))
            for label,chk in [
               ('车辆横向界限',np.abs(pts[:,0]-u).max()<1.26),
               ('车辆纵向界限',np.abs(pts[:,1]-v).max()<2.531),
               ('车辆地面',abs(pts[:,2].min()+3.339)<.012),
               ('车辆净空',pts[:,2].max()<-1.15)]:
                count[label]+=1
                if not chk:bad[label+' '+o.name]+=1;print('!!',o.name,label,pts.min(0),pts.max(0))
            for xi in range(5):
                for y in [35.95,44.93,51.01,63.17,69.14,77.84]:
                    yc=43.883 if xi==0 and y==44.93 else y
                    count['车辆柱位']+=1
                    if np.any((np.abs(pts[:,0]-4.69-xi*7.74)<.262)&(np.abs(pts[:,1]-yc)<.271)):bad['车辆柱位 '+o.name]+=1
    links_check()



    # 校核模型的基准关系。坐标用于检测后续编辑产生的偏移，并非现场测量。
    def spatial_checks():
        def test(name,ok,part):
            count[name]+=1
            if not ok:
                bad[name+' '+part]+=1
                print('!!',name,part,flush=True)
        anchors={'A':(35.489,73.458,.12,-39.),'B':(64.353,98.980,.12,-39.),
            'C':(105.45,85.169,1.63,-39.),'D':(85.233,131.407,1.63,-39.),
            'E':(79.6,55.87,.12,0.),'F':(107.15,146.12,.12,-39.),'G':(128.64,114.53,.12,-91.94)}
        for c,(label,w,n,lv,rot,hi) in WINGS.items():
            ob=objs[label]
            test('楼层数量',ob.get('层数')==lv,label)
            if c in anchors:
                *pos,ang=anchors[c]
                t=ob.matrix_world
                test('楼栋位置',(t.translation-Vector(pos)).length<.065,label)
                test('楼栋朝向',abs(math.degrees(t.to_euler().z)-ang)<.1,label)
            for i in range(lv):
                for d in (-1,1):
                    a=d*(w/2-.375)
                    pt=ray((a,-4.465,.655+i*F),(0,0,-1),.668,ob.matrix_world)
                    test('两端外廊标高',pt[0] is not None and abs(pt[0][-1]-.32-i*F)<.031,label+str(i+1))
            if c in 'FG':
                mm=ob.matrix_world
                x=((-1 if c=='F' else 1)*(w*.5-w*.5/n))
                for dx in [-.799,0,.799]:
                    sample('综合楼入口下阶',(x+dx,-7.057,.153),2.015,mm)
                    corridor('综合楼首层入口',mm,(x+dx,-6.692),(x+dx,-4.56),.32,2.12,.097)
                for level in [4,5]:
                    for k in [-.469,0,.469]:
                        u=(16.403 if c=='F' else 11.2745)+k
                        q=ray((u,-5.408,.32+level*F+.578),(0,-1,0),1.001,mm)
                        test('综合楼高层廊口',q[0] is not None,label+str(level+1))
        for child,parent in [('北门球顶 | 三角球壳与斜向网肋','北楼 | 主楼'),
                             ('北门球顶 | 鼓座、圆拱窗和金属泛水','北楼 | 主楼'),
                             ('东北综合楼 | 白色开缝穹顶','综合楼 | 北翼'),
                             ('穹顶 | 通长开缝与弧形滑盖','东北综合楼 | 白色开缝穹顶')]:
            ob=objs[child]
            test('球顶所属建筑',ob.parent==objs[parent],child)
        t=objs['层叠式弧形楼梯'].matrix_world
        local=A.inverted()@t
        test('旋梯平台方向',(local.to_3x3()@Vector((0,-1,0))).x>.998,'向东')
        test('旋梯平台位置',(local.translation-Vector((49.85,36.815,.12))).length<.044,'中排西翼东端')
        markers={m.frame:m.camera for m in s.timeline_markers}
        for k in range(1,53):
            cam=markers.get(k)
            test('相机序号',cam is not None and cam.name.startswith('%02d  '%k),str(k))
    spatial_checks()

    def water_support():
        for name in ['A | 转角屋顶水箱','B | 转角屋顶水箱']:
            t=objs[name]
            for i in [-1,1]:
                for j in [-1,1]:
                    p=ray((i*.978,j*.816,.181),(0,0,-1),.102,t.matrix_world)
                    q=ray((i*1.079,j*.859,.077),(0,0,-1),.163,t.matrix_world)
                    if not p[0] or abs(p[0][-1]-.146)>.002:bad['水箱脚承台 '+name]+=1
                    if not q[0] or abs(q[0][-1]-.003)>.002 or '水箱基座' not in q[2]:bad['水箱支脚 '+name]+=1
                    count['斜角水箱支承']+=2
            for x,y in [(.0,.0),(1.3,0),(-1.3,0),(0,.672),(0,-.671)]:
                p=ray((x,y,.05),(0,0,-1),.245,t.matrix_world)
                if not p[0] or abs(p[0][-1]+.085)>.006:bad['转角屋面与水箱 '+name]+=1
                count['转角屋面与水箱']+=1
    water_support()

    def post_support():
        for k,f in [('南排 | 构架内的蓝色水箱',-.007),('中排 | 旋梯旁屋顶水箱',.0),('C | 转角屋顶水箱',.0)]:
            t=objs[k]
            for i in [-1,1]:
                for j in [-1,1]:
                    p=ray((i*.977,j*.815,.179),(0,0,-1),.099,t.matrix_world)
                    q=ray((i*1.072,j*.859,.042),(0,0,-1),.107,t.matrix_world)
                    r=ray((i*1.108,j*.859,.045),(0,0,-1),.141,t.matrix_world)
                    for v,z,title in [(p,.146,'柱脚'),(q,.004,'垫板'),(r,f,'屋面')]:
                        if v[0] is None or abs(v[0][-1]-z)>.003:bad['水箱'+title+' '+k]+=1
                        count['其余水箱承台']+=1
                z=-.757 if i>0 and k.startswith('C ') else f
                for dx,dy,h,title in [(.085,0,.109,'立杆'),(.154,0,0.,'支座周边')]:
                    p=ray((1.582+dx,.953*i+dy,z+.144),(0,0,-1),.213,t.matrix_world)
                    if p[0] is None or abs(p[0][-1]-(z+h))>.003:bad['水箱'+title+' '+k]+=1
                    count['水箱立杆']+=1
    post_support()
 
    def north_check():
        gate=objs['广茂路 · 北门'].matrix_world
        roof=objs['北楼 | 主楼'].matrix_world
        for x in (3.18,4.726,6.139,7.771):
            for j in range(42):
                y=-15.107+j*.41
                z=.097 if y<-13.348 else .038 if y<-5.59 else .117+(y+1.362)*.0183 if y<-1.378 else .129
                sample('北门来路与门闸',(x,y,z),2.03,gate,rel=.092)
        def take(label,origin,direction,axis,z,part):
            p=ray(origin,direction,.224,roof)
            count[label]+=1
            if p[0] is None or part not in p[2] or abs(p[0][axis]-z)>.006:
                if bad[label]<2:print('!!',label,p,origin,flush=True)
                bad[label]+=1
        for x in [-7.912,-6.534,-5.156]:
            for y in [2.811,4.744,5.686]:
                take('方箱底座承台',(x+.111,y,21.919),(0,0,-1),2,21.841,'北门楼 | 屋顶小间')
                take('方箱支脚边缘',(x+.178,y,21.691),(0,0,-1),2,21.594,'北门楼 | 屋顶小间')
        for j in range(-3,4):
            for i in [-1,1]:
                for k in [-3,0,3]:
                    x=-(j*5.539*.953+i*.826+k*.131)
                    take('临街窗栏',(x,8.743,19.639),(0,-1,0),1,8.625,'北门楼 | 顶层窗栏')
        for x in [-.619,-3.163]:
            take('球顶旁检修间屋盖',(x,1.328,25.037),(0,0,-1),2,24.896,'北门楼 | 屋顶小间')
        for x in [-5.436,-6.534,-7.632]:
            take('方箱顶板',(x,4.221,23.997),(0,0,-1),2,23.836,'北门楼 | 屋顶小间')
    north_check()


    print('CHECK',sum(count.values()),dict(count),flush=True)
    print('FAIL',sum(bad.values()),dict(bad),flush=True)
    return sum(count.values()),dict(bad),len(trees),info

def check_current():
    s=bpy.context.scene
    if bpy.context.mode!='OBJECT':
        raise RuntimeError('请先切换到对象模式。')
    if not s.objects.get('教学楼 | 横翼') or not s.objects.get('教学楼 | 横翼').get('层数'):
        raise RuntimeError('请切换到原工程的本部场景，保持原有楼名。')
    k,sub,c=s.frame_current,s.frame_subframe,s.camera
    try:
        n,issues,trees,hits=inspect_campus(s)
    finally:
        s.frame_set(k,subframe=sub)
        s.camera=c
        bpy.context.view_layer.update()
    ok=not issues and not hits
    title='建筑复查通过' if ok else '建筑复查发现异常'
    msg=[f'{n:,} 个检查项，{sum(issues.values())} 处异常', f'{trees} 株树木，{len(hits)} 组近墙或穿插']
    msg+=['%s × %d'%(label,times) for label,times in list(issues.items())[:9]]
    msg+=[hit[0]+' / '+hit[1] for hit in hits[:4]]
    print(title,*msg,sep='\n',flush=True)
    if not bpy.app.background:
        def report(self,context):
            for line in msg:self.layout.label(text=line)
        bpy.context.window_manager.popup_menu(report,title=title,icon='CHECKMARK' if ok else 'ERROR')
    return {'pass':ok,'tested':n,'trees':trees,'issues':issues,'hits':hits}

RESULT=check_current()
'''


def build():
    collections()
    palette()
    surroundings()
    nursery()
    ground()
    avenue()
    fence()
    hall()
    gym()
    gate()
    field()
    courts()
    tribune()
    school()
    office()
    east()
    north()
    park()
    roadside()
    court_planting()
    tree_grates()
    cycle_shed()
    yard_hardware()
    sort_plants()
    fast_foliage()
    viewpoints()
    interior_update()
    requested_views()
    display()
    initial_camera()
    embed()
    meshes={o.data for o in S.objects if o.type=='MESH'}
    log('总物体 %d，网格 %d，独立顶点 %d，机位 %d'%(len(S.objects),len(meshes),sum(len(m.vertices) for m in meshes),len(VIEWS)))
    if bpy.app.background and not CFG.nosave and CFG.out:
        ROOT.mkdir(exist_ok=True,parents=True)
        output=ROOT/'江苏省姜堰中学.blend'
        if output.exists():
            raise FileExistsError('已存在同名工程，停止重建以保留原文件。用 --nosave 可只渲染。')
        bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
        log('已保存 '+str(output))
    print_views()
    initial_camera()
    log('完成')

if __name__=='__main__':
    build()
