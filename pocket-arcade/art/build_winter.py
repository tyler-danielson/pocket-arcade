"""Winter road crew and three snowman stages, using the town camera and palette.
Run blender -b --factory-startup -P art/build_winter.py -- all with FFmpeg on PATH.
Build the library alone with 'model', then load the blend and run with 'render'.
"""
from pathlib import Path
from math import cos, sin, pi, sqrt
from mathutils import Vector
import bpy, runpy, subprocess, sys, tempfile

here = Path(__file__).resolve().parent
out = here.parent / 'isometric-assets' / 'town'
library = here / 'Pocket-Winter.blend'
kit = runpy.run_path(str(here/'build_streets.py'), init_globals={'targets':['tools']})
start, pos, box, orb, post, disk, beam, cord, light, camera, part = (
    kit[k] for k in 'start pos box orb post disk beam cord light camera roundpart'.split())
ink, iron, tire, blue = '13203a', '52667a', '13182b', '117c91'
glass, orange, amber, ice = '163652', 'f65a14', 'ffad24:3', 'e7f7ff'

def plow():
    # Short wheelbase, salt hopper, cab with wraparound glazing.
    box(-.42,0,.64,4.86,1.8,.54,ink,.09)
    box(-.42,0,1.04,4.94,2.12,.48,orange,.095)
    box(-1.59,0,1.64,2.34,2.07,.87,blue,.094)
    box(-1.59,0,2.04,2.45,2.15,.13,'9ba9b4',.042)
    orb(-1.59,0,2.105,1.12,.53,ice,.88)
    box(.42,0,1.82,1.55,2.1,1.97,orange,.17)
    box(.42,0,2.23,1.61,2.145,.99,glass,.18)
    box(.42,0,2.785,1.77,2.26,.21,orange,.09)
    box(.42,0,2.91,1.43,1.89,.098,ice,.045)
    box(.43,0,3.015,.37,1.58,.16,ink,.04)
    box(.43,0,3.138,.34,.53,.14,'e6fdff:1.3',.044)
    box(1.59,0,1.43,.94,2.09,.74,orange,.13)
    box(2.055,0,1.34,.08,1.01,.62,ink,.02)
    for j in range(4):
        box(2.105,0,1.156+j*.12,.04,.86,.05,iron)
    box(2.051,0,.805,.2,2.24,.27,iron,.045)
    box(-2.92,0,.707,.19,2.16,.245,ink,.035)
    for s in (-1,1):
        box(.43,s*.542,3.15,.35,.528,.24,amber,.065)
        box(.982,s*.966,2.27,.114,.21,.97,orange,.027)
        box(.444,s*1.078,1.465,1.35,.057,.119,'ffeabc')
        box(.19,s*1.089,1.65,.236,.043,.056,ink)
        box(.143,s*1.131,.648,.92,.32,.127,iron,.032)
        beam((.89,s,1.93),(.97,s*1.33,2.24),.042,ink)
        box(.983,s*1.31,2.292,.165,.159,.362,ink,.046)
        box(2.063,s*.77,1.375,.122,.369,.25,'fff3c0:3',.043)
        box(-2.935,s*.832,.99,.084,.294,.239,'ff2920:2',.02)
        for j in range(5):
            box(-2.61+j*.51,s*1.041,1.586,.085,.095,.776,'4daab5')
        box(-1.58,s*1.081,1.35,2.26,.042,.116,'fff5cc')
        for x in [-1.78,1.353]:
            disk(x,s*1.003,.601,.561,.485,tire)
            disk(x,s*1.254,.601,.372,.041,iron)
            disk(x,s*1.288,.601,.254,.044,'c3d6da')
            disk(x,s*1.321,.601,.135,.05,ink)
            for j in range(14):
                a=j*pi/7
                box(x+.537*cos(a),s*1.067,.601+.616*sin(a),.087,.41,.142,'293045',.014,a)
        beam((2.09,s*.857,.8),(2.74,s*.981,.48),.097,ink)
        beam((2.03,s*.39,1.162),(2.835,s*.891,.74),.052,iron)
    # Curved moldboard with steel cutting edge, angled to throw to the right.
    for z,x,h,angle,c in [(.126,3.05,.153,-.65,iron),(.315,2.901,.36,-.63,'e83d14'),
                          (.695,2.793,.48,0,'ff6915'),(1.047,2.84,.32,.41,'ff9b1a'),
                          (1.21,2.917,.083,.32,'ffde62')]:
        obj=box(x,0,z,.135,3.5,h,c,.024,angle)
        obj.rotation_euler.z=-.16
    for s in (-1,1):
        x=2.89-.275*s
        beam((x,s*1.66,1.15),(x,s*1.66,1.93),.034,ink)
        orb(x,s*1.66,1.93,.082,.189,amber)
    for j in range(-4,5):
        obj=box(2.872-.059*j,.372*j,.685,.052,.173,.27,'fff4c9' if j%2 else ink)
        obj.rotation_euler.z=-.16
        obj.rotation_euler.x=.47

def snowman(stage):
    # Sculpt each layer independently so the base is visible as soon as it packs.
    def ball(x,y,z,r,c=ice):
        orb(x,y,z,r,r*2.18,c)
    ball(0,0,.505,.622)
    for i in range(13):
        a=i*2*pi/13
        orb(.48*cos(a),.48*sin(a),.102,.16,.318,ice)
    if stage<2:return
    ball(-.018,.022,1.353,.487,'f4fbff')
    for z,r in [(1.06,.387),(1.32,.471),(1.566,.425)]:
        ball(.15,r,z,.067,ink)
    for s in (-1,1):
        a=(s*.395,0,1.388)
        b=(s*.828,.034,1.523+.118*s)
        beam(a,b,.049,'713727')
        for i in [-1,0,1]:
            beam(b,(s*(1.006+.11*i),.053,1.815+.129*s-.12*i),.032,'793e24')
    if stage<3:return
    ball(.018,0,2.098,.413)
    scarf='de1742'
    orb(0,0,1.739,.447,.246,scarf)
    box(-.154,.452,1.518,.192,.106,.568,scarf,.046)
    for z in [1.315,1.416]:box(-.154,.51,z,.181,.036,.056,'ffb323')
    for s in [-1,1]:
        ball(.167+.159*s,.348-.074*s,2.191,.054,ink)
        ball(.17+.218*s,.27-.102*s,2.053,.053,'f58979')
    for i in [-2,-1,0,1,2]:
        x=.135+i*.062
        ball(x,sqrt(.141-x*x),1.982+.015*i*i,.024,ink)
    for i in range(7):ball(.189+.022*i,.376+.044*i,2.085-.012*i,.092-.011*i,'f46a13')
    orb(.004,0,2.387,.451,.238,'177795')
    orb(-.021,0,2.505,.395,.547,'1397b6')
    orb(.004,0,2.408,.457,.086,'ffe38c')
    ball(-.087,0,2.817,.141,'ffbf33')

def build(name):
    start('Winter - '+name)
    sc=bpy.context.scene
    part.__globals__['scene']=sc
    sc['winter_model']=name
    if name=='plow':plow()
    else:snowman(int(name[-1]))
    size,span,pivot=(384,11,1.53) if name=='plow' else (320,4.1,1.4)
    light(-2,3,6,310,'ffdead',5,True)
    light(4,0,5,273,'bfd8ff',5,True)
    light(-4,-2,6,312,'debcff',5,True)
    camera(sc,name,span,span,pivot)
    sc.render.resolution_x=sc.render.resolution_y=size
    sc.cycles.samples=8
    sc.cycles.max_bounces=2
    sc.render.use_persistent_data=True
    return sc

def render(scenes):
    prefs=bpy.context.preferences.addons['cycles'].preferences
    gpu=False
    for backend in ('OPTIX','CUDA'):
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
            for d in prefs.devices:
                d.use=d.type==backend
                gpu|=bool(d.use)
            if gpu:break
        except (TypeError,RuntimeError):continue
    for sc in scenes:
        name=sc.get('winter_model')
        if not name:continue
        sc.cycles.device='GPU' if gpu else 'CPU'
        if name!='plow':
            sc.render.filepath=str(out/(name+'.webp'))
            bpy.ops.render.render(scene=sc.name,write_still=True)
            continue
        sc.render.image_settings.file_format='PNG'
        with tempfile.TemporaryDirectory(prefix='winter-road-') as tmp:
            for i in range(32):
                a=2*pi*i/32
                axis=Vector((cos(a)+sin(a),sin(a)-cos(a),1))
                sc.camera.location=pos(0,0,1.53)+axis*36
                sc.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
                sc.render.filepath=str(Path(tmp)/f'{i:02d}')
                bpy.ops.render.render(scene=sc.name,write_still=True)
            subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','1','-i',str(Path(tmp)/'%02d.png'),
                            '-vf','tile=8x4','-frames:v','1','-c:v','libwebp','-quality','93',
                            str(out/'traffic-plow.webp')],check=True)

mode=globals().get('mode') or sys.argv[-1]
if mode in ('model','all'):
    models=[build(name) for name in ('snowman-1','snowman-2','snowman-3','plow')]
    bpy.data.libraries.write(str(library),set(models),fake_user=True,compress=True)
    print([(sc.name,len(sc.objects)) for sc in models])
if mode in ('all','render'):render(list(bpy.data.scenes))
