"""Decorative games for Pocket Arcade. From pocket-arcade:
blender -b --factory-startup -P art/build_attractions.py -- all
Use 'model' to save the scene library, or 'render' with the .blend opened.
Run with -- package in a fresh background session to add the gallery view.
The table at the bottom sets the sprite frame, floor footprint and accent.
"""
from math import pi, sin, cos, sqrt
from pathlib import Path
import bpy, json, runpy, sys
from mathutils import Matrix, Vector

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'levels'
out.mkdir(exist_ok=True,parents=True)
kit=runpy.run_path(str(here/'build_town.py'),init_globals={'targets':['model']})
start,pos,box,sign,light,roundpart,orb,cord,post,disk,beam,lamp=(
    kit[k] for k in 'start pos box sign light roundpart orb cord post disk beam lamp'.split())
ink='11152c'
navy='222753'
rubber='090f21'
silver='95a8ce'
steel='425077'
white='f6e8dc'
bulb='fff2ca:3'
teal='41fff5:3'
fire='ff4319:3'
candy='ff2776:3'
gold='ffb628:3'
ice='c6edff:2'
Z=sqrt(3)/2
turn=2*pi

def loop(x,y,z,r,col,t=.024):
    cord([(x+r*cos(turn*i/24),y+r*sin(turn*i/24),z) for i in range(25)],col,t)

def matinee(label,y,z,w,accent,body):
    box(0,y,z,w,.255,.56,body,.084)
    box(0,y+.11,z,w-.085,.111,.457,ink,.044)
    sign(label,0,y+.181,z,min(.31,1.32*(w-.33)/len(label)),bulb)
    for i in [-1,1]:
        box(0,y+.147,z+i*.245,w-.162,.04,.039,accent)
        for j in [-1,0,1]:disk(i*(w/2-.12),y+.179,z+j*.125,.032,.021,gold)

def slot(x,y,z):
    box(x,y,z,.29,.083,.404,steel,.03)
    box(x,y+.045,z,.225,.039,.333,rubber)
    box(x,y+.071,z+.069,.123,.02,.071,fire)
    box(x,y+.076,z-.062,.056,.02,.081,silver)

def base(w,d,z,c,edge):
    box(0,0,.112,w-.13,d-.1,.21,rubber,.048)
    box(0,0,(z+.16)/2,w,d,z-.16,c,.058)
    box(0,0,.269,w+.012,d+.012,.064,edge,.015)
    box(0,0,z-.066,w+.018,d+.017,.127,ink,.022)

def lights(x,y,z,count,c):
    for j in range(count):disk(x+.136*(j-(count-1)/2),y,z,.033,.036,bulb if j%2 else c)

def tilt(objects,point,angle,axis='X'):
    origin=pos(*point)
    transform=Matrix.Translation(origin) @ Matrix.Rotation(angle,4,axis) @ Matrix.Translation(-origin)
    for ob in objects:
        ob.matrix_world=transform @ ob.matrix_basis

def bank(which):
    # The entire scoring board tilts as a unit, including the lip of each cup.
    red=which=='roll'
    color,edge=('c62740',gold) if red else ('1464ad',teal)
    base(1.60,4.02,.92,color,edge)
    box(0,-1.90,1.88,1.62,.215,2.7,ink,.044)
    box(0,-1.764,2.55,1.55,.076,1.28,color)
    box(0,-1.702,2.817,.98,.068,.396,ink,.05)
    sign('0280' if red else '0350',0,-1.659,2.82,.31,fire)
    matinee('ROLL  UP',-1.893,3.32,1.70,edge,color)
    for s in [-1,1]:
        box(.773*s,-1.29,1.045,.08,1.433,.53,color,.023)
        for i in range(3):post(.773*s,-1.839+.432*i,2.105,.018,1.644,steel)
        box(.763*s,-1.286,2.929,.092,1.456,.053,edge)
        box(.75*s,-.571,2.037,.075,.072,1.865,edge)
        for i in range(5):disk(.65*s,-1.655,2.97-i*.147,.047,.042,bulb)
    pivot=(0,-1.216,1.798)
    previous=set(sc.objects)
    box(*pivot,1.444,1.92,.15,'163960',.04)
    for r,c in [(.674,ice),(.507,edge),(.348,ice)]:
        loop(0,-1.16,1.926,r,c,.036)
        loop(0,-1.16,1.865,r,silver,.035)
    for x,y,r in [(0,-1.16,.192),(-.486,-1.906,.155),(.486,-1.906,.155),(0,-1.644,.132)]:
        post(x,y,1.89,r,.05,rubber)
        loop(x,y,1.941,r,bulb,.033)
        loop(x,y,1.90,r,color,.031)
    tilt(set(sc.objects)-previous,pivot,.97)
    # Maple strips, kick-up, foul line and the wooden balls in the return.
    for i in range(8):
        box((i-3.5)*.142,.641,.942,.144,2.559,.057,['deb37c','e7bb81','ffdb98'][i%3],.005)
    for i in range(3):box(0,.814+i*.22,.981,.057,.11,.023,color)
    box(0,1.58,.981,1.16,.051,.024,color)
    box(0,-.546,1.044,1.135,.42,.087,'ffcf95',.02).rotation_euler.x=.48
    for s in [-1,1]:
        box(s*.689,.693,1.008,.228,2.673,.24,color,.037)
        box(s*.604,.683,1.145,.044,2.617,.042,edge)
        box(s*.809,.323,.553,.03,3.102,.15,ink)
    for i in range(5):orb(.71,.94-i*.281,1.191,.125,.288,'9e4a29')
    box(0,1.963,1.001,1.584,.194,.18,color,.043)
    box(-.14,2.03,.621,.74,.041,.209,ink)
    lights(-.14,2.059,.625,5,edge)
    slot(.504,2.015,.632)
    lamp(0,-1,2.85,'ffbb66',13)

def basketball(x,y,z,r):
    orb(x,y,z,r,2*r/Z,'f7721d')
    for side in [0,1]:
        points=[]
        for j in range(25):
            a=turn*j/24
            points.append((x+(0 if side else r*cos(a)), y+(r*cos(a) if side else 0), z+r*sin(a)/Z))
        cord(points,'412233',.011)
    for s in [-1,1]:
        cord([(x+r*cos(t)*.83,y+s*r*sqrt(1-.83**2),z+r*sin(t)*.83/Z) for t in (turn*j/24 for j in range(25))],'552234',.01)

def hoops(which):
    body='1946a3'
    base(2.06,3.72,1.04,body,fire)
    box(0,-1.738,2.47,2.05,.21,3.56,navy,.062)
    box(0,-1.597,3.18,1.902,.12,1.333,white,.049)
    box(0,-1.524,3.18,1.726,.032,1.17,'16335c',.015)
    box(0,-1.475,3.117,.847,.071,.656,white)
    box(0,-1.421,3.127,.722,.054,.51,'265097')
    box(0,-1.365,2.853,.37,.277,.099,'c53919')
    loop(0,-.909,2.89,.42,'ff5425:1',.053)
    # Interwoven net strands.
    for j in range(10):
        a=turn*j/10
        for s in [-1,1]:
            cord([(r*cos(a+s*i*.304),-.909+r*sin(a+s*i*.304),2.87-i*.177)
                 for i,r in enumerate([.41,.344,.276,.25,.254])],white,.012)
    loop(0,-.909,2.16,.255,white,.013)
    box(0,-1.596,4.074,1.98,.095,.445,rubber)
    sign('042',-.439,-1.528,4.075,.373,fire)
    sign('0:24',.453,-1.528,4.075,.297,gold)
    matinee('HOT  SHOT',-1.74,4.526,2.113,fire,body)
    box(0,-.106,1.237,1.93,3.42,.085,'aa593a').rotation_euler.x=.104
    for s in [-1,1]:
        x=.998*s
        box(x,-.025,1.293,.09,3.682,.629,body,.04)
        box(x,1.146,1.534,.108,1.44,.09,gold)
        box(x,-1.545,2.99,.098,.095,3.094,fire)
        beam((x,-1.55,4.36),(x,1.064,1.66),.052,body)
        for j in range(1,11):
            y=-1.55+j*.231
            beam((x,y,1.58),(x,y,4.36-j*.239),.013,steel)
        for j in range(10):
            z=1.816+.24*j
            beam((x,-1.56,z),(x,1.064-(z-1.66)*.967,z),.012,steel)
        beam((x,-1.61,.827),(x,1.666,.405),.047,fire)
        for j in range(5):box(x,1.29-.27*j,.807,.084,.153,.222,white,.018,.16)
    for x,y,z in [(-.579,1.269,1.489),(.016,1.211,1.5),(.582,1.356,1.49),(.332,.696,1.57)]:
        basketball(x,y,z,.289)
    box(0,1.694,1.246,2.063,.311,.371,ink,.044)
    box(0,1.707,1.446,1.916,.204,.044,fire)
    sign('HOOPS',-.213,1.891,.666,.285,ice)
    slot(.648,1.86,.687)
    lamp(0,-.763,3.64,'ff9734',21)

def plush(x,y,z,c,bunny=False):
    orb(x,y,z,.198,.476,c,.842)
    orb(x,y+.014,z+.228,.213,.421,c,.88)
    for s in [-1,1]:
        orb(x+.13*s,y,z+.414,.068 if bunny else .09,.293 if bunny else .19,c)
        orb(x+.089*s,y+.181,z+.247,.029,.07,rubber)
        orb(x+.127*s,y+.106,z-.136,.089,.172,c)
    orb(x,y+.20,z+.172,.083,.126,'ffe3ae')
    orb(x,y+.273,z+.188,.029,.057,'432138')

def claw(which):
    pink=which=='cuddle'
    body,accent=('de376c',candy) if pink else ('117d90',teal)
    base(1.71,1.55,1.03,body,accent)
    box(0,-.704,2.33,1.646,.105,2.63,'372953' if pink else '174463')
    for s in [-1,1]:
        for t in [-1,1]:
            box(s*.809,t*.739,2.35,.10,.094,2.71,body,.018)
            box(s*.812,t*.751,2.35,.067,.079,2.68,ice if t==-1 else accent)
        box(s*.822,0,1.936,.048,1.503,.048,accent)
        box(s*.851,0,.521,.028,1.471,.065,white)
    for j in range(7):
        disk((j-3)*.213,-.64,2.487+.272*sin(j*1.33),.071,.03,gold if j%2 else accent)
    box(0,0,3.722,1.807,1.673,.399,body,.056)
    box(0,0,3.942,1.76,1.619,.078,accent,.027)
    box(0,0,4.027,1.69,1.542,.115,body,.035)
    matinee('CUDDLE' if pink else 'BUN BUN',.766,3.833,1.787,accent,body)
    lights(0,.871,3.544,11,bulb)
    # Trolley, cable, spring, and polished three-finger grapple.
    box(.227,0,3.476,.112,1.434,.098,silver)
    box(.227,.428,3.377,.374,.358,.178,ink,.024)
    post(.227,.428,2.922,.029,.8,rubber)
    for i in range(6):post(.227,.428,2.75+i*.027,.056,.019,silver)
    post(.227,.428,2.532,.149,.257,white)
    post(.227,.428,2.534,.162,.08,accent)
    for i in range(3):
        a=turn*i/3+.23
        cord([(.227+r*cos(a),.428+r*sin(a),z+.14) for r,z in [(.092,2.308),(.273,2.166),(.292,1.956),(.14,1.784)]],ice,.036)
    colors=['ffcc71','ba88ee','6bd9e2','fa7e94','ffeca9','68c89f','d8916b']
    for i,y in enumerate([-.431,.035,.485]):
        for j in range(3):
            k=3*i+j
            plush((j-1)*.498,y,1.275+.041*sin(k*1.72),colors[(k+int(pink)*3)%7],not pink)
    for s in [-1,1]:plush(.428*s,-.274,1.756,colors[3+s*2],not pink)
    box(0,.863,1.117,1.485,.527,.168,ink,.061)
    box(0,.874,1.214,1.384,.422,.059,white)
    post(-.391,.914,1.324,.039,.21,steel)
    orb(-.391,.914,1.454,.115,.266,'ca1346')
    post(.372,.914,1.273,.147,.104,gold)
    box(-.12,.801,.616,.794,.085,.485,ink,.043)
    box(-.12,.855,.664,.719,.043,.315,'291a3e')
    sign('PRIZE',-.12,.884,.669,.147,bulb)
    slot(.57,.78,.636)
    lamp(0,.122,2.68,'ffd1f1' if pink else '9bfaff',14)

def pinball(which):
    a=which=='orbit'
    color,accent=('522283',candy) if a else ('135187',teal)
    for s in [-1,1]:
        for t in [-1,1]:
            beam((s*.646,t*1.149,.035),(s*.589,t*1.081,.976),.059,silver)
            post(s*.646,t*1.149,.07,.094,.112,ink)
        box(s*.672,0,1.13,.086,2.526,.604,color,.035)
        box(s*.672,0,1.424,.091,2.522,.089,accent)
    box(0,0,1.009,1.368,2.522,.374,ink,.047)
    box(0,-1.014,2.16,1.528,.515,1.917,color,.073)
    box(0,-.74,2.321,1.407,.056,1.391,rubber,.027)
    disk(.024,-.672,2.299,.401,.043,'9e415a' if a else '4f5abc')
    cord([(.575*cos(t),-.611,2.254+.241*sin(t)+.272*cos(t)) for t in (j*turn/26 for j in range(27))],gold,.029)
    for i in range(9):disk(.576*sin(4*i),-.636,2.511+.225*cos(i*4.27),.031,.03,ice)
    sign('ORBIT' if a else 'NOVA',0,-.541,2.783,.279,ice)
    sign('52300',0,-.68,1.842,.164,fire)
    box(0,.183,1.25,1.287,2.082,.11,navy)
    for x,y in [(-.28,-.203),(.22,-.19),(-.053,.224)]:
        post(x,y,1.356,.177,.144,accent)
        post(x,y,1.453,.129,.061,white)
        post(x,y,1.492,.083,.043,fire)
    for s in [-1,1]:
        cord([(s*x,y,1.391) for x,y in [(.097,-.599),(.46,-.556),(.555,.172),(.433,.586),(.338,.652)]],silver,.026)
        beam((s*.417,.726,1.38),(s*.099,.928,1.38),.061,bulb)
        for j in range(3):post(s*.443,-.235+.221*j,1.349,.053,.079,gold)
    orb(.283,.537,1.405,.091,.209,silver)
    box(0,1.231,1.153,1.4,.167,.546,color,.035)
    disk(.444,1.391,1.164,.073,.211,silver)
    slot(-.112,1.312,1.125)

def hockey(which):
    for x in [-1.383,1.383]:
        box(x,0,.619,.541,1.596,1.12,navy,.083)
        box(x,0,.353,.556,1.622,.087,candy)
    box(0,0,1.084,3.997,2.181,.462,navy,.079)
    box(0,0,1.312,3.954,2.115,.089,'b2ddff',.079)
    box(0,0,1.368,.044,1.943,.019,'ea2654')
    loop(0,0,1.382,.453,'175da7')
    for s in [-1,1]:
        box(0,s*1.049,1.382,4,.112,.179,teal,.03)
        box(s*1.948,0,1.382,.173,2.061,.205,navy,.03)
        box(s*1.841,0,1.401,.061,.733,.117,rubber)
        box(s*1.712,0,1.389,.055,1.805,.031,'2166b3')
        for t in [-1,1]:loop(s*1.133,t*.525,1.38,.224,'e9346c',.019)
        x,y,c=s*1.22,s*.195,'e12751' if s>0 else '165cbf'
        post(x,y,1.433,.205,.099,c)
        post(x,y,1.542,.077,.177,c)
        orb(x,y,1.641,.092,.123,c)
    post(.545,.036,1.412,.122,.08,ink)
    sign('AIR    HOCKEY',0,1.109,1.064,.237,ice)
    lamp(0,0,2.225,'79ceff',17)

def rally(which):
    c,neon=('d32c3e',fire) if which=='rally' else ('1352be',teal)
    base(1.724,3.02,.387,c,neon)
    box(0,-1.113,1.41,1.678,.696,2.669,navy,.052)
    box(0,-.789,2.137,1.686,.337,1.547,c,.044)
    box(0,-.576,2.105,1.552,.13,1.316,ink,.061)
    # A dusk road graphic, with a receding double row of edge lights.
    for i,color in enumerate(['ff9737','f55266','bc3399','4d2586']):
        box(0,-.498,2.132+i*.113,1.376,.017,.119,color+':1.2')
    disk(-.294,-.479,2.29,.141,.02,gold)
    for j in range(6):
        box(0,-.492,2.047-j*.079,1.382,.03,.082,'1b3144')
        box(0,-.467,2.047-j*.079,.236+j*.195,.024,.081,'364587')
        for s in [-1,1]:box(s*(.113+j*.099),-.442,2.047-j*.079,.058,.019,.073,ice if j%2 else fire)
    matinee('RUSH' if which=='rally' else 'TURBO',-.812,2.987,1.844,neon,c)
    box(0,-.48,1.272,1.692,.76,.36,ink,.047)
    disk(-.121,-.125,1.462,.108,.38,steel)
    cord([(-.12+.343*cos(t),.084-.137*sin(t),1.472+.346*sin(t)) for t in (turn*i/26 for i in range(27))],rubber,.055)
    for j in range(3):
        a=turn*j/3+.48
        beam((-.12,.052,1.464),(-.12+.312*cos(a),.084-.137*sin(a),1.472+.336*sin(a)),.044,silver)
    disk(-.121,.104,1.47,.118,.109,neon)
    post(.578,-.214,1.513,.043,.234,silver)
    orb(.578,-.214,1.666,.098,.212,gold)
    for s in [-1,1]:
        box(s*.803,-1.044,1.713,.122,.728,2.487,c,.043)
        box(s*.865,-1.071,1.772,.032,.139,2.178,neon)
        box(.841*s,.118,.569,.118,2.34,.341,c,.02)
        for j in range(10):box(.91*s,.19*j-.66,.555,.019,.091,.173,white)
    box(0,.951,.627,1.066,.93,.489,ink,.084)
    box(0,.91,.938,1.119,.864,.273,c,.11)
    box(0,1.25,1.457,1.114,.307,1.204,c,.112).rotation_euler.x=.17
    box(0,1.364,2.048,.784,.318,.432,ink,.091)
    for s in [-1,1]:box(.282*s,1.437,1.561,.14,.083,.9,white,.018).rotation_euler.x=.17
    sign('01' if which=='rally' else '02',0,1.53,2.061,.247,bulb)

# Name: builder, turn to face east, width/depth, sprite frame, camera height, light.
specs={
 'roll': (bank,True,1.63,4.08,6.5,7.5,1.74,'ff9953'),
 'bank': (bank,True,1.63,4.08,6.5,7.5,1.74,'3ffce1'),
 'hoops':(hoops,False,2.09,3.77,6.5,9,2.4,'ff713e'),
 'cuddle':(claw,False,1.78,1.88,4.6,7,2.00,'ff4995'),
 'bunny':(claw,False,1.78,1.88,4.6,7,2.00,'40fcca'),
 'orbit':(pinball,True,1.47,2.65,5.1,6.5,1.53,'ff4296'),
 'nova':(pinball,True,1.47,2.65,5.1,6.5,1.53,'4ffbff'),
 'hockey':(hockey,False,4,2.18,7,6,.84,'4fedff'),
 'rally':(rally,True,1.80,3.05,5.6,6.7,1.58,'ff4b36'),
 'turbo':(rally,True,1.80,3.05,5.6,6.7,1.58,'44dbff')
}
def build(key):
    global sc
    fn,east,w,d,fw,fh,z,accent=specs[key]
    start('Midway - '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=9
    sc.cycles.max_bounces=3
    fn(key)
    if east:tilt(list(sc.objects),(0,0,0),pi/2,'Z')
    light(-2,3,7,446,'ffd6ad',6,True)
    light(4,-1,6,462,'a1baff',7,True)
    light(-5,-3,5,353,'d07fff',5,True)
    data=bpy.data.cameras.new('Arcade projection')
    data.type='ORTHO'
    data.ortho_scale=max(fw,fh)/sqrt(2)
    cam=sc.camera=bpy.data.objects.new('Isometric',data)
    sc.collection.objects.link(cam)
    axis=Vector((1,-1,1))
    cam.location=pos(0,0,z)+axis*36
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    sc.render.resolution_x=round(fw*90)
    sc.render.resolution_y=round(fh*90)
    sc.render.filepath='//../isometric-assets/levels/'+key
    sc['attraction']=key
    return sc

def render(scene):
    target=out/scene['attraction']
    scene.render.filepath=str(target)
    bpy.ops.render.render(scene=scene.name,write_still=True)
    print('Finished',target.name,flush=True)

def save(scenes):
    bpy.data.libraries.write(str(here/'Pocket-Arcade-Attractions.blend'),set(scenes),fake_user=True,compress=True)
    print('Exported',[(s.name,len(s.objects)) for s in scenes])

def dimensions():
    data={}
    for k,(_,east,w,d,fw,fh,z,c) in specs.items():
        data[k]={'sprite':[fw,fh,fw/2,round(fh/2+z,3)],'w':d if east else w,'h':w if east else d,'color':'#'+c}
    return data

def gallery(scenes):
    # Instances use the same editable meshes as the individual sprite scenes.
    start('Pocket Arcade - Attractions')
    display=bpy.context.scene
    display.cycles.samples=8
    display.cycles.max_bounces=3
    by_key={s['attraction']:s for s in scenes}
    rows=[['roll','bank','hoops','cuddle','bunny'],['rally','turbo','hockey','orbit','nova']]
    for row,keys in enumerate(rows):
        for i,k in enumerate(keys):
            group=bpy.data.collections.new(k.title()+' assembly')
            for ob in by_key[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:group.objects.link(ob)
            inst=bpy.data.objects.new(k.title(),None)
            display.collection.objects.link(inst)
            inst.instance_type='COLLECTION'
            inst.instance_collection=group
            across=(i-2)*6.68
            depth=(row-.5)*12.7
            x,y=(depth+across)/2,(depth-across)/2
            inst.location=pos(x,y,0)
            w,d=specs[k][2:4]
            if specs[k][1]:w,d=d,w
            box(x,y,-.155,w+.26,d+.26,.268,ink,.056)
            box(x,y,-.051,w+.22,d+.22,.043,specs[k][-1]+':2',.014)
    box(0,0,-.49,48,48,.37,'161c34')
    light(-3,5,15,2520,'ffdacf',14,True)
    light(6,-5,14,2435,'9acbff',13,True)
    light(-5,-3,8,1446,'dd9bff',11,True)
    for material in bpy.data.materials:
        if not material.node_tree:continue
        node=next((n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if node:material.diffuse_color=node.inputs['Base Color'].default_value
    data=bpy.data.cameras.new('Lineup')
    data.type='ORTHO'
    data.ortho_scale=36/sqrt(2)
    cam=display.camera=bpy.data.objects.new('Lineup',data)
    display.collection.objects.link(cam)
    axis=Vector((1,-1,1))
    cam.location=pos(0,0,1.87)+axis*36
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    display.render.resolution_x,display.render.resolution_y=1800,880
    display.render.image_settings.file_format='PNG'
    display.render.filepath='//Attraction-Lineup.png'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=8
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
    return display

def package():
    # Open the exported scene library in a clean, separate Blender process.
    target=here/'Pocket-Arcade-Attractions.blend'
    # Blender keeps an open library path reserved, even when appending.
    import shutil
    source=here.parent/'.preview-tools'/'attractions-library.blend'
    source.parent.mkdir(exist_ok=True)
    shutil.copyfile(target,source)
    with bpy.data.libraries.load(str(source),link=False) as (src,dst):
        dst.scenes=[name for name in src.scenes if name.startswith('Midway - ')]
    assert len(dst.scenes)==len(specs)
    sc=gallery(dst.scenes)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    sc.render.filepath=str(here/'Attraction-Lineup.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'package' in args:
    package()
elif 'render' in args:
    for scene in list(bpy.data.scenes):
        if scene.get('attraction') in specs and (len(args)==1 or scene['attraction'] in args):render(scene)
elif 'all' in args or 'model' in args:
    scenes=[build(key) for key in specs]
    save(scenes)
    if 'all' in args:
        for scene in scenes:render(scene)
    print('Specs',json.dumps(dimensions(),separators=(',',':')))
