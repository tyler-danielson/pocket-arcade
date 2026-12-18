"""Hand-built park and neighborhood set for the Harbor walk. Blender 5.2.
Run with -- model, then open Pocket-Community.blend and run with -- render.
"""
import bpy, runpy, sys
from pathlib import Path
from math import sin, cos, pi, sqrt, hypot
from mathutils import Matrix
from random import Random
here=Path(__file__).resolve().parent
lib=runpy.run_path(str(here/'build_harbor.py'),init_globals={'targets':['tools']})
start,pos,box,light,roundpart,orb,cord,post,disk,beam,sign,camera,hoop,ring,radial,mesh=(
    lib[k] for k in 'start pos box light roundpart orb cord post disk beam sign camera hoop ring radial mesh'.split())
iron='283240'
trim='f2e7cf'
stone='cea58d'
copper='ac7158'
cap='795446'
metal='8498a1'
gold='f8b542'
orange='ef6c27'
navy='24365a'
teal='276376'
wood='a27344'
turf='659646'
specs={"tailwind":[0,0,1.1,23.2],
       "timing":[2.47,0.43,2.87],
       "perch":[3.91,3.71,6.7,9.2],
       "solar":[1.71,1.71,2.2],
       "windplay":[2.97,2.09,2.87],
       "lava":[1.93,0.85,1.44],
       "hubba":[4.63,3.13,1.65],
       "transitions":[6.45,2.32,1.98],
       "funbox":[2.89,1.26,1.18],
       "grind":[0.35,2.96,0.67],
       "dugout":[2.38,1.08,1.56,4.72],
       "bleacher":[2.23,1.19,1.56],
       "backnet":[2.54,0.38,2.34,3.81],
       "scorepark":[2.86,0.42,3.51],
       "evergreen":[0.78,0.78,4.81,3.57],
       "reading":[3.95,2.84,3.21],
       "parkstone":[3.69,0.97,1.68],
       "aspenhome":[3.47,3.07,3.93],
       "sagehome":[3.47,3.07,4.93],
       "porchhome":[3.47,3.07,3.93],
       "signals":[0.4,0.4,5.25,9.13],
       "wingnet":[0.38,2.54,2.34,3.81],
       "sidebench":[1.08,2.38,1.56,4.72]}
out=here.parent/'isometric-assets'/'town'
library=here/'Pocket-Community.blend'

def spline(points,steps=12):
    pts=[]
    n=len(points)
    for i in range(n):
        for j in range(steps):
            t=j/steps
            pts.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)
                       for a,b,c,d in zip(*(points[(i+k)%n] for k in (-1,0,1,2)))))
    return pts

def circuit(points,width,count):
    # Raise the outside of each turn and sculpt the rollers along arc length.
    pts=spline(points)
    n=len(pts)
    lengths=[hypot(p[0]-pts[i-1][0],p[1]-pts[i-1][1]) for i,p in enumerate(pts)]
    total=sum(lengths)
    strips=[[] for _ in range(11)]
    along=0
    for i,(x,y) in enumerate(pts):
        along+=lengths[i]
        def direction(a,b):
            dx,dy=pts[b%n][0]-pts[a%n][0],pts[b%n][1]-pts[a%n][1]
            mag=hypot(dx,dy)
            return dx/mag,dy/mag
        dx,dy=direction(i-1,i+1)
        u,v=direction(i-5,i)
        s,t=direction(i,i+5)
        bend=max(-1,min(1,(u*t-v*s)*1.68))
        roll=(.5-.5*cos(along/total*count*2*pi))*(1-abs(bend))
        for row,r in zip(strips,[-1.44,-1.17,-1,-.86,-.51,0,.51,.86,1,1.17,1.44]):
            z=(.144+.385*roll+.872*max(0,-bend*r)**2)*width
            if abs(r)>1:z=.006 if abs(r)>1.4 else z*.42
            row.append((x-dy*r*width,y+dx*r*width,z))
    for i,(a,b) in enumerate(zip(strips,strips[1:])):
        # Paint worn red shoulders only at the banked turns.
        mat='57883d' if i in [0,1,8,9] else '424552'
        faces=[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
        mesh(a+b,faces,mat)
        if i in [2,7]:
            edges=[f for j,f in enumerate(faces) if max(a[j][2],b[j][2])>.36]
            mesh([(x,y,z+.009) for x,y,z in a+b],edges,'dd3a42')
def tailwind():
    circuit([(-4.8,-2.94),(-3.51,-3.77),(-.73,-3.01),(1.99,-3.45),(4.05,-2.82),(5.01,-1.23),
             (4.47,.26),(2.93,.96),(2.07,2.64),(.92,3.29),(-1.44,2.95),(-4.37,3.61),
             (-4.58,2.51),(-2.41,1.67),(.36,1.79),(1.32,.35),(.15,-.07),(-2.46,.15),
             (-4.18,.47),(-4.89,-.58),(-3.76,-1.33),(-1.84,-1.23),(-1.36,-1.89),(-3.38,-2.13)],.547,23)
    circuit([(1.08,-1.83),(2.66,-2.11),(3.42,-1.26),(2.48,-.48),(1.11,-.85)],.399,6)
def timing():
    for s in [-1,1]:
        box(1.055*s,0,1.326,.152,.176,2.652,wood)
        box(1.055*s,0,.241,.227,.252,.482,iron)
    box(0,0,2.693,2.48,.425,.218,wood)
    box(0,0,2.298,2.22,.147,.586,iron)
    sign('TAILWIND',0,.09,2.371,.265,trim)
    box(0,.09,2.114,2.085,.046,.082,'ed3a39')
    box(-.804,0,1.072,.363,.221,.766,iron)
    for j,c in enumerate(['fa4646','ffb953','4deda1:2']):disk(-.804,.134,1.305-.222*j,.082,.054,c)

def perch():
    post(0,0,3.31,.095,6.62,navy)
    # Catenary-like profile and a suspended inner set of rope ladders.
    profile=[(3.15,.106),(2.65,.521),(2.12,1.121),(1.608,1.939),(1.134,2.847),
             (.808,3.884),(.51,4.979),(.327,5.715),(.073,6.576)]
    def pt(i,j):
        a=pi*i/6
        r,z=profile[j]
        return (cos(a)*r,sin(a)*r,z)
    for i in range(12):
        cord([pt(i,j) for j in range(len(profile))],navy,.034)
        orb(*pt(i,0),.085,.092,metal)
        for j in range(1,6):
            a,b=pt(i,j),pt(i+1,j+1)
            beam(a,b,.019,'425678')
            if i%2==0:beam(pt(i+1,j),pt(i,j+1),.018,metal)
    for j in range(1,8):
        cord([pt(i,j) for i in range(13)],'283c66',.026)
    for j in range(8):hoop(0,0,1.042+j*.442,1.21-j*.108,'465468',.022)
    orb(0,0,6.59,.105,.101,gold)
def solar():
    post(0,0,.1,.652,.184,iron)
    for i,(x,y) in enumerate(radial(12)):
        cord([(.827*x*sin(j*pi/14),.827*y*sin(j*pi/14),1.14+.911*cos(j*pi/14)) for j in range(15)],
             orange if i%2 else gold,.048)
    for j in [3,7,11]:hoop(0,0,1.14+.911*cos(j*pi/14),.827*sin(j*pi/14),gold,.047)
    post(0,0,2.03,.375,.12,orange)
    post(0,0,.404,.51,.107,orange)
def windplay():
    for j in range(5):
        y=j*.466-.932
        ring(0,y,1.02,.776,metal,.071)
        for s in [-1,1]:
            cord([(s*(1.095+.253*sin(i*pi/12)),y,.07+i*.214) for i in range(13)],metal,.063)
    for x in [-1.05,-.72,-.36,0,.36,.72,1.05]:
        beam((x,-.93,2.39+.21*x*x),(x,.93,2.39+.21*x*x),.031,'953f42')
    for y in [-.93,0,.93]:
        cord([(x/10,y,2.39+.21*(x/10)**2) for x in range(-11,12)],iron,.043)
    for a in range(12):
        x=.776*cos(a*pi/6)
        z=1.02+.894*sin(a*pi/6)
        beam((x,-.93,z),(x,.93,z),.038,'97494a')
def lava():
    for i in range(5):orb(-.734+i*.336,.18*sin(2*i),.21,.292,.352 if i%2 else .264,'585565')
    mesh([(.12,.314,.04),(.91,.314,.04),(.755,.314,1.356),(.264,.314,1.17),(.16,-.26,.07),(.85,-.26,.07),(.61,-.131,1.23)],
         [(0,1,2,3),(0,3,6,4),(1,5,6,2),(2,6,3),(4,6,5)],'cfa87e')
    disk(.54,.339,.777,.18,.056,orange)
    sign('HEAT',.54,.352,.409,.131,cap)

def rail(x,y,l,z=0,drop=0):
    for f in [.1,.9]:post(x,y+l*f,(z+.51-drop*f)/2,.036,z+.51-drop*f,iron)
    beam((x,y,z+.53),(x,y+l,z+.53-drop),.054,iron)
def hubba():
    box(0,-1.06,.492,4.58,.98,.984,copper)
    for j in range(6):
        h=.165*(6-j)
        box(-.48,-.412+j*.341,h/2,3.571,.353,h,stone,.014)
        box(-.48,-.229+j*.341,h-.034,3.565,.041,.072,cap,.007)
    for x,w in [(1.827,.865),(-1.974,.46)]:
        for step in range(7):
            height=1.196-.154*step
            box(x,-.604+step*.314,height/2,w,.32,height,copper,.014)
        beam((x,-.76,1.231),(x,1.499,.217),w*.151,cap)
    rail(-.314,-.668,2.101,1.021,.966)
    rail(1.114,-.669,2.15,1.021,.974)
def transitions():
    for x,width,r in [(-2.32,1.78,1.25),(-.02,2.81,1.745),(2.293,1.818,1.14)]:
        def p(t,s):return (x+s*width/2,-.672+1.794*(1-cos(t)),.036+r*(1-sin(t)))
        for j in range(16):
            a,b=j*pi/32,(j+1)*pi/32
            mesh([p(a,-1),p(a,1),p(b,1),p(b,-1)],[(0,1,2,3)],'c3927a')
            for s in [-1,1]:
                u,v=p(a,s),p(b,s)
                mesh([u,v,(*v[:2],0),(*u[:2],0)],[(0,1,2,3)],cap)
        box(x,-.912,r/2,width,.493,r,copper)
        beam(p(0,1),p(0,-1),.049,iron)
def funbox():
    pts=[(-1.43,0),(-.48,.55),(.441,.55),(1.43,0)]
    for (x,z),(u,v) in zip(pts,pts[1:]):
        mesh([(x,-.603,z),(u,-.603,v),(u,.603,v),(x,.603,z),(x,.603,0),(u,.603,0)],
             [(0,1,2,3),(2,3,4,5)],stone)
    for x in [-.36,.36]:post(x,0,.829,.046,.559,iron)
    beam((-.616,0,1.076),(.616,0,1.076),.066,iron)
def grind():rail(0,-1.43,2.86)
def dugout():
    for s in [-1,1]:
        for y in [-.445,.445]:post(s*1.076,y,.694,.042,1.386,iron)
        box(s*1.076,0,.219,.171,.866,.438,copper)
    box(0,-.45,.442,2.23,.103,.884,copper)
    box(0,-.252,.425,2.154,.33,.143,trim)
    box(0,0,1.386,2.501,1.153,.142,teal)
    for j in range(10):box((j-4.5)*.25,0,1.476,.028,1.146,.037,'55929b')
    box(0,.585,1.313,2.48,.029,.14,iron)
def bleacher():
    for j in range(4):
        y=.429-.281*j
        z=.274+.291*j
        box(0,y,z,2.18,.264,.08,'c4c7bb')
        for x in [-.901,.901]:box(x,y,z/2,.061,.072,z,metal)
    for x in [-1.051,1.051]:post(x,-.51,.722,.029,1.444,iron)
    beam((-1.051,-.51,1.426),(1.051,-.51,1.426),.032,iron)
def backnet():
    for i in range(4):post(-1.248+.832*i,0,1.14,.034,2.28,iron)
    for j in range(9):beam((-1.25,0,.28*j),(1.25,0,.28*j),.013,iron)
    for i in range(17):post(-1.22+.1525*i,0,1.124,.012,2.248,iron)
    box(0,0,.167,2.49,.143,.334,teal)
    box(0,0,2.237,2.52,.073,.058,iron)
def rotated(fn):
    before=set(bpy.context.scene.objects)
    fn()
    for ob in set(bpy.context.scene.objects)-before:
        ob.matrix_world=Matrix.Rotation(pi/2,4,'Z') @ ob.matrix_basis
def sidebench():rotated(dugout)
def wingnet():rotated(backnet)
def scorepark():
    for x in [-.981,.981]:post(x,0,1.415,.071,2.83,iron)
    box(0,0,2.628,2.824,.226,1.633,teal)
    box(0,.125,2.453,2.706,.063,1.148,'17242a')
    sign('DAYBREAK',0,.143,3.236,.287,trim)
    sign('GUEST   INN   HOME',0,.18,2.853,.18,trim)
    sign('02     6     04',0,.192,2.366,.319,'ffba52:2.4')
    sign('BALL    STRIKE    OUT',0,.171,2.011,.12,trim)
def evergreen():
    post(0,0,.56,.141,1.112,wood)
    rng=Random(193)
    for k in range(8):
        r=1.181-.107*k
        z=.64+.416*k
        pts=[(r*x,r*y,z+rng.uniform(-.18,.18)) for x,y in radial(13)]
        mesh(pts+[(0,0,z+1.222)],[(i,(i+1)%13,13) for i in range(13)],
             ['204e44','2c6753','3c7d5d','34735d'][k%4])
def reading():
    for x in [-1.75,1.75]:
        for y in [-.912,.912]:post(x,y,1.263,.077,2.526,iron)
    mesh([(-1.966,-1.38,2.486),(1.966,-1.38,2.486),(1.966,1.38,2.486),(-1.966,1.38,2.486),
          (-.81,0,3.128),(.81,0,3.128)],[(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],'405169')
    for i in [-1,1]:box(0,i*1.351,2.47,3.952,.079,.112,iron)
    lib['kit']['picnic']()
    for s in [-1,1]:box(s*1.727,0,.26,.427,1.996,.518,'d1b591',.074)
def parkstone():
    for j in range(2):
        for i in range(4):
            box((i-1.52)*.884+j*.12,0,.319+.552*j,.891,.823,.562+j*.04,'bc936e' if i%2 else 'd7b794',.094)
    box(0,.419,1.131,3.564,.14,.946,'3b564e')
    sign('HARBOR',0,.507,1.344,.36,trim)
    sign('COMMUNITY PARK',0,.507,.977,.262,trim)
def signals():
    before=set(bpy.context.scene.objects)
    post(-1.291,0,2.481,.068,4.962,iron)
    post(-1.291,0,.275,.158,.55,iron)
    beam((-1.291,0,4.187),(2.811,0,4.31),.061,iron)
    for x in [-.824,2.51]:
        box(x,.056,3.939,.501,.286,1.152,'242c35')
        for j,c in enumerate(['fc5342:2','795328','224d49']):disk(x,.213,4.29-.349*j,.123,.072,c)
    box(.776,0,3.91,2.211,.112,.454,'23654a')
    sign('HARBOR PKWY',.776,.076,3.901,.235,trim)
    for ob in set(bpy.context.scene.objects)-before:ob.location.x+=pos(1.291,0,0)[0]
def house(color,roof,high=False):
    h=3.529 if high else 2.529
    box(0,-.32,h/2,3.179,2.381,h,color)
    for i in range(13):box(0,.878,i*.18+.13,3.171,.019,.014,'f2e6c7')
    for s in [-1,1]:
        for y in [-1.52,.91]:
            mesh([(0,y,h+1.09),(s*1.632,y,h),(0,y,h)],[(0,1,2)],color)
        box(s*.866,-.292,h+.58,2.084,2.841,.16,roof,.017,-s*.52)
        for z in ([1.493,2.892] if high else [1.49]):
            box(s*.986,.899,z,.754,.149,.911,trim)
            box(s*.986,.984,z,.589,.048,.721,'365268')
            box(s*.986,1.016,z,.044,.04,.761,trim)
            box(1.613,s*.56-.23,z,.082,.723,.884,trim)
            box(1.664,s*.56-.23,z,.026,.581,.737,'374c62')
        box(s*1.363,1.369,1.123,.098,.098,2.241,trim)
    box(0,.941,.994,.636,.124,1.944,teal)
    box(0,1.204,2.26,3.106,.862,.142,roof)
    box(0,1.197,.164,3.065,.753,.328,trim)
    box(.7,-.861,h+.784,.351,.396,1.039,copper)
    for s in [-1,1]:
        for j in range(6):box(s*(.531+.161*j),1.481,.579,.055,.064,.51,trim)
        box(s*.939,1.48,.834,.913,.091,.082,trim)
def sagehome():house('759395','374458',True)
def porchhome():house('b7674b','744b42')
def aspenhome():house('d1bb88','4e5560')

def build(k):
    start('Community - '+k)
    sc=bpy.context.scene
    sc['park']=k
    roundpart.__globals__['scene']=sc
    globals()[k]()
    light(-3,4,8,756,'fff0cf',7,True)
    light(6,1,7,598,'c2dfff',7,True)
    light(-4,-4,7,524,'ffe1d1',7,True)
    sc.cycles.samples=8
    sc.cycles.max_bounces=3
    w,d,z,*extra=specs[k]
    span=extra[0] if extra else w+d
    W,H=span+.64,z+span/sqrt(3)+.64
    camera(sc,k,W,H,z/2)
    sc.render.resolution_x=round(W*60)
    sc.render.resolution_y=round(H*60)
    sc.render.filepath='//../isometric-assets/town/'+k
    return sc
def arrange(scenes):
    start('Harbor Park')
    sheet=bpy.context.scene
    rows=[['tailwind','perch','windplay','solar','timing'],['hubba','transitions','funbox','grind','lava'],
          ['bleacher','dugout','sidebench','wingnet','backnet','scorepark','parkstone'],
          ['aspenhome','porchhome','sagehome','signals','evergreen','reading']]
    for row,keys in enumerate(rows):
        spacing=[[23,10,7,6,7],[11,12,9,7,7],[7,7,7,7,7,7,7],[9,9,9,9,7,9]][row]
        depth=[-30,-4,13,31][row]
        left=-sum(spacing)/2
        for k,span in zip(keys,spacing):
            across=left+span/2
            left+=span
            x,y=(depth+across)/2,(depth-across)/2
            coll=bpy.data.collections.new(k)
            for ob in scenes[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:coll.objects.link(ob)
            ob=bpy.data.objects.new(k,None)
            sheet.collection.objects.link(ob)
            ob.instance_type='COLLECTION'
            ob.instance_collection=coll
            ob.location=pos(x,y,0)
            w,h=specs[k][:2] if k!='tailwind' else (12.2,9.7)
            box(x,y,-.121,w+.72,h+.72,.21,'528751',.071)
    box(0,0,-.44,73,73,.327,'172c3a')
    light(0,2,21,18000,'ffe3cb',19,True)
    camera(sheet,'Park',56,49,2.3)
    sheet.render.resolution_x,sheet.render.resolution_y=1680,1470
    sheet.cycles.samples=5
    sheet.render.image_settings.file_format='PNG'
    sheet.render.filepath='//Community.png'
    return sheet

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'model' in args:
    scenes={k:build(k) for k in specs}
    sheet=arrange(scenes)
    bpy.data.libraries.write(str(library),set(scenes.values())|{sheet},fake_user=True,compress=True)
    print('Built',len(scenes),sum(len(s.objects) for s in scenes.values()))
if 'render' in args:
    for sc in bpy.data.scenes:
        k=sc.get('park')
        if k and (len(args)==1 or k in args):
            sc.render.filepath=str(out/k)
            bpy.ops.render.render(scene=sc.name,write_still=True)
            print('Rendered',k,flush=True)
if 'package' in args:
    sc=next(s for s in bpy.data.scenes if s.name.startswith('Harbor Park'))
    bpy.context.window.scene=sc
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True)
    sc.render.filepath=str(here/'Community.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

