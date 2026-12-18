"""Seasonal decorations for Pocket Arcade. Use Blender 5.2 with -- model,
then open Pocket-Seasons.blend with -- render and -- package."""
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
specs={"frostpine":[0.78,0.78,4.88,3.68],
       "festivefir":[1.8,1.8,5.77,4.65],
       "snowpal":[1.61,1.21,2.33,2.94],
       "harvest":[1.62,1.01,1.26],
       "tulips":[1.61,0.89,1.48],
       "sunflowers":[1.62,0.89,2.04],
       "snowmaple":[1.8,1.8,5.83,5.37],
       "wreath":[1.02,0.25,1.21,1.6]}
out=here.parent/'isometric-assets'/'town'
library=here/'Pocket-Seasons.blend'
snow='f2faff'
frost='b6d8f1'
red='d82a3d'
black='18213a'
green='1f7851'
warm='ffcf54:3.8'
def spruce(festive):
    post(0,0,.54,.146,1.1,cap)
    rng=Random(35)
    n=16
    for k in range(6):
        r=1.25-.146*k
        z=.52+.559*k
        pts=[(r*x,r*y,z+rng.uniform(-.14,.11)) for x,y in radial(n)]
        peak=4.83 if k==5 else z+1.64
        faces=[(i,(i+1)%n,n) for i in range(n)]
        tip=(0,0,peak)
        mesh(pts+[tip],faces,['154748','176051','20745d'][k%3])
        if not festive:
            pts=[(x*.898,y*.898,z+.277+rng.uniform(-.084,.079)) for x,y,_ in pts]
            mesh(pts+[(0,0,peak+.045)],faces,snow if k%2 else 'd3e6f9')
        else:
            line=[]
            for j,(u,v) in enumerate(radial(48)):
                d=r*(.906+.077*cos(j*pi/6))
                h=z+.231-.121*cos(j*pi/6)
                line.append((u*d,v*d,h))
                if j%3==0 and (u>0 or v>0):
                    orb(u*d,v*d,h-.046,.065,.152,[warm,'ff5168:2','49ffdc:2','ffedaf:3'][j//3%4])
                if j%12==6:
                    orb(u*r*.755,v*r*.755,z+.525,.124,.261,[red,gold,'84e5ff'][k%3])
            cord(line+[line[0]],'ce9e51',.024)
    if festive:
        star=[]
        for i in range(10):
            a=pi*i/5
            r=.425 if not i%2 else .185
            star.append((r*sin(a)*.71,-r*sin(a)*.71,5.13+r*cos(a)*1.16))
        mesh(star+[(.13,.13,5.13)],[(i,(i+1)%10,10) for i in range(10)],warm)
        for s in [-1,1]:
            box(.48*s,.457,.26,.55,.52,.52,red if s==1 else teal,.043)
            box(.48*s,.457,.26,.11,.54,.54,gold)
            box(.48*s,.457,.26,.57,.115,.54,gold)
def festivefir():spruce(True)
def frostpine():spruce(False)
def snowmaple():
    post(0,0,.152,.89,.31,iron)
    orb(0,0,.327,.871,.25,snow)
    post(0,0,1.94,.132,3.35,cap)
    for i,(u,v) in enumerate(radial(7)):
        a=(0,0,1.7+.193*(i%3))
        b=(.936*u,.936*v,3.3+.32*(i%3))
        c=(1.28*u,1.28*v,b[2]+.73)
        beam(a,b,.091,cap)
        beam(b,c,.054,cap)
        for j in [-1,1]:
            e=(c[0]-.34*j*v,c[1]+.34*j*u,c[2]+.36)
            beam(b,e,.041,cap)
            orb(*e,.381,.319,frost if j==1 else snow)
        f=(.41*u,.41*v,4.71+.29*(i%3))
        beam((0,0,3.17),f,.072,cap)
        orb(*f,.491,.47,snow)
def snowpal():
    for z,r,h in [(.47,.518,1.046),(1.052,.403,.762),(1.597,.336,.675)]:
        orb(0,0,z,r,h,snow)
    post(0,0,1.922,.425,.072,black)
    post(0,0,2.107,.276,.357,black)
    post(0,0,2.023,.286,.088,red)
    hoop(0,0,1.339,.305,red,.091)
    for i in range(5):
        box(-.122,.352+.013*i,1.285-i*.105,.176,.091,.126,red if i!=3 else gold,.032)
    for i,z in enumerate([.52,.84,1.118]):orb(.197,[.479,.344,.357][i],z,.051,.116,black)
    for s in [-1,1]:
        orb(.143+s*.119,.248-s*.067,1.677,.041,.094,black)
        beam((.32*s,0,1.122),(.768*s,0,1.444),.04,cap)
        beam((.603*s,0,1.317),(.612*s,0,1.529),.031,cap)
    for i in range(-2,3):orb(.143+i*.053,.26-.023*i,1.452+.015*i*i,.024,.051,black)
    mesh([(.165+x*.09,.281,1.582+y*.093) for x,y in radial(9)]+[(.31,.615,1.582)],[(i,(i+1)%9,9) for i in range(9)],orange)
def harvest():
    for i,(x,y,r,col) in enumerate([(-.39,-.046,.427,'ee641b'),(.435,-.109,.334,'ff971b'),(.23,.282,.244,'ffda87')]):
        for a,b in radial(10):orb(x+.58*r*a,y+.58*r*b,r,.424*r,1.786*r,col)
        beam((x,y,r*1.71),(x-.072,y+.042,r*2.32),.056,cap)
        orb(x+.12,y,r*1.847,.158,.087,green,.517)
        if i==0:
            for j in (-1,1):
                u=x+.163*j
                mesh([(u-.085,.376,.494),(u+.085,.376,.494),(u,.376,.66)],[(0,1,2)],warm)
            cord([(x-.241,.364,.401),(x-.152,.391,.323),(x,.392,.364),(x+.145,.39,.316),(x+.235,.36,.399)],warm,.031)
def flowers(summer):
    box(0,0,.218,1.49,.794,.43,'aa5f3d',.06)
    box(0,0,.409,1.58,.842,.147,'d78153',.042)
    box(0,0,.482,1.462,.736,.037,cap)
    for i in range(5):
        x=.28*(i-2)
        y=.127*(-1)**i
        z=(1.487 if summer else 1.059)+.14*(i%2)+.112*cos(i*3.64)
        post(x,y,(.48+z)/2,.031,z-.48,green)
        for j in [-1,1]:
            orb(x+.119*j,y,.635+(j+1)*.092,.19,.134,'67b955' if j==1 else green,.61).rotation_euler.y=-j*.49
        if summer:
            for u,v in radial(11):
                orb(x+u*.172,y,z+v*.214,.092,.204,'fdb31e',.43)
            disk(x,y+.051,z,.136,.106,'61342c')
        else:
            for u,v in radial(5):
                orb(x+.076*u,y+.076*v,z,.074,.322,['e63a67','ffcb2b','f569ad','ffeacd','f15144'][i])
def sunflowers():flowers(True)
def tulips():flowers(False)
def wreath():
    for i,(u,v) in enumerate(radial(22)):
        orb(.381*u,0,.64+.425*v,.151,.289,['297246','1e5941','4a9453'][i%3])
        if i%2:orb(.38*u,.119,.64+.411*v,.05,.115,red if i%3 else warm)
    for s in [-1,1]:
        orb(.119*s,.147,.309,.154,.206,red)
        box(.087*s,.128,.182,.094,.081,.284,red,.017,s*.27)
    orb(0,.216,.322,.083,.166,gold)

def build(k):
    start('Season - '+k)
    sc=bpy.context.scene
    sc['season']=k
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
    start('Harbor Seasons')
    sheet=bpy.context.scene
    rows=[['snowmaple','festivefir','frostpine'],['snowpal','tulips','sunflowers','harvest','wreath']]
    for row,keys in enumerate(rows):
        spacing=[[6,6,6],[3.72,3.7,3.7,3.7,3.18]][row]
        depth=[-3.48,4.3][row]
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
            w,h=specs[k][:2]
            box(x,y,-.121,w+.72,h+.72,.21,'528751',.071)
    box(0,0,-.44,31,31,.327,'172c3a')
    light(0,2,21,12800,'ffe3cb',19,True)
    camera(sheet,'Seasons',21,13,2.39)
    sheet.render.resolution_x,sheet.render.resolution_y=1344,832
    sheet.cycles.samples=5
    sheet.render.image_settings.file_format='PNG'
    sheet.render.filepath='//Seasons.png'
    return sheet

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'model' in args:
    scenes={k:build(k) for k in specs}
    sheet=arrange(scenes)
    bpy.data.libraries.write(str(library),set(scenes.values())|{sheet},fake_user=True,compress=True)
    print('Built',len(scenes),sum(len(s.objects) for s in scenes.values()))
if 'render' in args:
    for sc in bpy.data.scenes:
        k=sc.get('season')
        if k and (not set(args).intersection(specs) or k in args):
            sc.render.filepath=str(out/k)
            bpy.ops.render.render(scene=sc.name,write_still=True)
            print('Rendered',k,flush=True)
if 'package' in args:
    sc=next(s for s in bpy.data.scenes if s.name.startswith('Harbor Seasons'))
    bpy.context.window.scene=sc
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True)
    sc.render.filepath=str(here/'Seasons.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

