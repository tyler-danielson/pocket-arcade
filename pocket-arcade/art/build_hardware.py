"""Build the physical systems and individual arcade/PC setups for Pocket Arcade.
In Blender 5.2: blender -b --factory-startup -P art/build_hardware.py -- all
Pass specific system IDs in place of all. 'model' builds without exporting images.
"""
from math import pi, sin, cos
from pathlib import Path
import runpy
import sys
import bpy
import bmesh
from mathutils import Vector

args = globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
here = Path(__file__).resolve().parent
output = here.parent/'isometric-assets'/'neighborhood'/'hardware'
output.mkdir(parents=True, exist_ok=True)
stage = runpy.run_path(str(here/'build_neighborhood.py'),init_globals={'targets':['model']})
start, pos, paint, box, light = (stage[k] for k in ('start','pos','paint','box','light'))
Z = stage['Z']
black, graphite, charcoal, metal = '11131b','242936','393e4d','868999'
white, gray, sand, red, blue = 'f1f0e9','c3c4cc','d8c9a9','df2036','205abb'
aqua, lime, amber = '38f6fe:2','6afa66:3','ffb344:2'
builds = {}


def block(x,y,z,w,d,h,c,b=.012,tilt=0):
    ob = box(x,y,z,w,d,h,c,b)
    ob.rotation_euler.x = tilt
    return ob


def roundpart(x,y,z,r,h,c,front=False,sphere=False):
    mesh = bpy.data.meshes.new('Turned part')
    bm = bmesh.new()
    if sphere:
        bmesh.ops.create_uvsphere(bm,u_segments=24,v_segments=12,radius=r)
    else:
        bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=40,
                              radius1=r,radius2=r,depth=h*(1 if front else Z))
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new('Button',mesh)
    scene.collection.objects.link(ob)
    ob.location = pos(x,y,z)
    if sphere:
        ob.scale.z=h*Z/(2*r)
        for p in mesh.polygons:
            p.use_smooth=True
    elif front:
        ob.rotation_euler.x=pi/2
    return paint(ob,c,0 if sphere else min(.01,h*.18,r*.14))


def orb(x,y,z,r,h,c,squash=1):
    ob=roundpart(x,y,z,r,h,c,sphere=True)
    ob.scale.y=squash
    return ob


def lettering(label,x,y,z,size,c,top=False):
    font=bpy.data.curves.new('Inscription','FONT')
    font.body, font.align_x, font.align_y = label, 'CENTER','CENTER'
    font.size, font.extrude = size,.0007
    ob=bpy.data.objects.new(label,font)
    scene.collection.objects.link(ob)
    ob.location=pos(x,y,z)
    if not top:
        ob.rotation_euler.x=pi/2
    paint(ob,c)


def cord(points,c=black,r=.012):
    data=bpy.data.curves.new('Lead','CURVE')
    data.dimensions='3D'
    data.bevel_depth=r
    data.bevel_resolution=3
    spline=data.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for pt,xyz in zip(spline.bezier_points,points):
        pt.co=pos(*xyz)
        pt.handle_left_type=pt.handle_right_type='AUTO'
    ob=bpy.data.objects.new('Controller cable',data)
    scene.collection.objects.link(ob)
    paint(ob,c)


def cross(x,y,z,w=.14,c=graphite):
    block(x,y,z,w,w*.34,.029,c,.006)
    block(x,y,z+.001,w*.34,w,.029,c,.006)


def ports(n,x,y,z,step=.23,r=.071):
    for i in range(n):
        u=x+i*step
        roundpart(u,y,z,r,.027,black,True)
        roundpart(u,y+.016,z,r*.73,.01,charcoal,True)
        for dx in (-.34,0,.34):
            roundpart(u+dx*r,y+.024,z,r*.094,.009,black,True)


def stick(x,y,z,c):
    roundpart(x,y,z+.013,.094,.026,black)
    roundpart(x,y,z+.128,.023,.245,metal)
    orb(x,y,z+.264,.078,.179,c)


def vents(x,y,z,count,spacing,length,c=black):
    for i in range(count):
        block(x+i*spacing,y,z,spacing*.48,length,.009,c,.002)


def pad(kind,shell,buttons):
    y=.565
    if kind in ('nes','pcengine'):
        block(0,y,.064,.82,.33,.125,shell,.034)
        block(0,y,.128,.768,.282,.013,black,.006)
        if kind=='nes':
            for j in range(4):
                block(-.014,y-.105+j*.07,.136,.211,.037,.007,metal,.002)
        else:
            block(.08,y-.085,.14,.51,.046,.012,'bf4568')
    else:
        block(0,y,.081,.57,.343,.15,shell,.056)
        for sign in (-1,1):
            roundpart(sign*.259,y,.08,.196,.158,shell)
        if kind=='snes':
            roundpart(.259,y,.161,.159,.012,'a7a6af')
        if kind=='megadrive':
            for sign in (-1,1):
                orb(sign*.333,y+.074,.085,.129,.168,graphite,1.24)
    z=.144 if kind in ('nes','pcengine') else .17
    roundpart(-.254,y,z,.105,.015,'777989')
    cross(-.254,y,z+.02,.16,graphite)
    for j,c in enumerate(buttons):
        if len(buttons)==4:
            a=pi*j/2
            dx,dy=.092*cos(a),.088*sin(a)
        else:
            dx=(j-(len(buttons)-1)/2)*.11
            dy=-dx*.36
        roundpart(.255+dx,y+dy,z+.018,.042,.037,c)
    for dx in [-.065,.035]:
        block(dx,y+.012,z+.01,.075,.024,.025,red if kind=='megadrive' else charcoal,.006)


def nes():
    block(0,-.178,.097,1.18,.89,.192,'777880',.04)
    block(0,-.18,.213,1.33,1.015,.095,graphite,.018)
    block(0,-.18,.385,1.33,1.015,.271,'dbd9cb',.025)
    block(.361,-.179,.523,.221,1.003,.018,graphite,.003)
    block(.361,.332,.381,.221,.022,.282,graphite)
    vents(-.585,-.502,.522,20,.04,.235,'706f76')
    block(-.19,.33,.394,.844,.019,.217,'73727d')
    block(-.19,.344,.409,.826,.017,.18,'e4e0d6')
    block(-.196,.356,.487,.259,.021,.024,gray)
    lettering('ENTERTAINMENT SYSTEM',-.202,.357,.399,.039,red)
    for x in (-.408,-.246):
        block(x,.276,.121,.133,.036,.079,gray)
    block(-.535,.277,.127,.043,.032,.031,'ff392b:4')
    for x in (.298,.43):
        block(x,.302,.161,.118,.081,.201,black)
        for i in range(3):
            roundpart(x,.347,.097+i*.059,.013,.011,metal,True)
    pad('nes',gray,[red,red])


def snes():
    purple='634691'
    block(0,-.197,.142,1.15,.921,.28,'aaa9be',.061)
    block(0,-.212,.293,1.27,.954,.17,'d9d9db',.047)
    block(0,-.322,.391,1.012,.69,.157,gray,.044)
    roundpart(0,-.361,.466,.316,.025,'a2a2b0')
    block(0,-.348,.494,.817,.135,.068,graphite,.02)
    block(0,-.348,.625,.738,.107,.306,'aaa9b9',.034)
    block(0,-.288,.66,.512,.006,.161,'35314f')
    block(0,-.281,.657,.218,.006,.117,'8172b4')
    for x in (-.41,.41):
        block(x,.092,.404,.192,.318,.078,'68667c',.019)
        block(x,.117,.457,.187,.19,.068,purple,.019)
        for j in range(3):
            block(x,.071+j*.046,.494,.143,.012,.009,'9780ca')
    block(0,.098,.405,.378,.249,.069,'777689',.023)
    lettering('EJECT',0,.09,.446,.061,'e3dfeb',True)
    for x in (-.604,.567):
        vents(x,-.38,.379,2,.035,.462,metal)
    for x in (-.255,.255):
        block(x,.269,.147,.287,.048,.098,graphite,.024)
        for j in range(7):
            roundpart(x-.109+j*.036,.297,.147,.01,.013,metal,True)
    pad('snes','d7d6dc',[purple,'ad9dde','ad9dde',purple])


def megadrive():
    block(0,-.158,.15,1.396,.933,.273,black,.07)
    block(0,-.171,.314,1.423,.913,.129,'282937',.042)
    roundpart(.071,-.225,.395,.45,.081,black)
    roundpart(.071,-.225,.44,.398,.033,'3b3b47')
    roundpart(.071,-.225,.461,.369,.032,'191920')
    block(.071,-.242,.488,.778,.151,.052,'41414e')
    block(.071,-.245,.518,.725,.073,.013,black)
    lettering('16–BIT',.067,-.046,.483,.117,'e6be7c',True)
    vents(-.627,-.405,.384,6,.038,.289)
    block(-.495,-.079,.394,.286,.048,.03,'a83947')
    block(-.564,-.074,.431,.093,.09,.055,black)
    roundpart(-.565,.113,.401,.061,.041,metal)
    block(-.407,.116,.414,.047,.203,.038,black)
    block(-.412,.161,.449,.073,.064,.046,metal)
    ports(2,.047,.315,.153,.383,.084)
    lettering('MEGA DRIVE',-.411,.302,.278,.061,gray)
    pad('megadrive',graphite,['505563']*3)


def pcengine():
    block(0,-.176,.139,1.069,.958,.276,'d6d8de',.035)
    block(0,-.173,.312,1.071,.928,.108,white,.027)
    block(-.107,-.169,.375,.791,.757,.026,'e0e0e3')
    block(-.107,-.089,.394,.704,.599,.022,white)
    vents(.339,-.209,.375,6,.031,.709,'81838e')
    lettering('PC   Engine',-.112,-.471,.405,.087,'a83e76',True)
    for j,c in enumerate(['5c93c1','85b684','efac43','d0556e']):
        block(-.37+j*.084,-.356,.414,.073,.022,.009,c)
    block(-.142,.308,.201,.686,.044,.081,black)
    block(-.14,.356,.196,.503,.12,.023,white)
    block(-.14,.391,.213,.356,.055,.009,'c13b70')
    block(.293,.304,.101,.136,.039,.061,'cb37a1')
    ports(1,.425,.302,.199,r=.073)
    pad('pcengine',white,['8a909c','8a909c'])


def dreamcast():
    block(0,-.199,.18,1.152,.982,.354,'dbd8d1',.058)
    block(0,-.194,.349,1.207,1.011,.121,white,.04)
    roundpart(0,-.23,.418,.441,.039,'8e8f96')
    roundpart(0,-.23,.455,.427,.061,'f9f8f0')
    cord([(.011+.0054*i*cos(i*.29),-.245+.0054*i*sin(i*.29),.498) for i in range(26)],'f36328',.011)
    for x in (-.493,.493):
        roundpart(x,.177,.427,.082,.042,gray)
        roundpart(x,.177,.451,.069,.013,white)
    block(0,.234,.423,.13,.096,.039,amber)
    ports(4,-.375,.302,.172,.25,.093)
    block(0,.561,.077,.83,.354,.141,white,.062)
    for sign in (-1,1):
        orb(sign*.313,.621,.11,.139,.205,white,1.32)
    block(0,.552,.156,.241,.248,.05,graphite,.014)
    block(0,.52,.184,.181,.136,.012,'a6b6aa')
    roundpart(-.282,.477,.198,.076,.057,gray)
    cross(-.209,.644,.191,.107,metal)
    for i,col in enumerate([blue,'f6cc32',red,'45b284']):
        a=i*pi/2
        roundpart(.263+.092*cos(a),.529+.079*sin(a),.212,.039,.032,col)


def n64():
    block(0,-.18,.123,1.27,.826,.233,black,.078)
    block(0,-.18,.248,1.336,.937,.237,'353641',.091)
    orb(0,-.26,.328,.601,.311,'353641',.61)
    for sign in (-1,1):
        orb(sign*.578,-.176,.289,.106,.238,'373743',4.21)
        block(sign*.494,.133,.411,.137,.128,.057,graphite,.024)
    vents(-.19,.074,.427,9,.044,.067)
    block(0,-.283,.479,.826,.164,.043,graphite,.021)
    block(0,-.283,.673,.76,.123,.383,'898b92',.039)
    block(0,-.217,.689,.542,.019,.235,'214e76')
    for i,c in enumerate(['efa239','a1c55c','f67549']):
        block(-.17+i*.17,-.203,.68,.105,.01,.141,c)
    ports(4,-.467,.283,.204,.311,.106)
    for i,c in enumerate(['3ebf62','576ae4','f1d137','e34839']):
        block(-.045+i*.029,.301,.298,.025,.018,.099,c)
    block(0,.523,.086,.749,.281,.153,gray,.067)
    for x in (-.321,0,.321):
        orb(x,.624,.084,.114,.166,gray,1.803)
    cross(-.306,.511,.165,.133)
    roundpart(0,.638,.188,.058,.074,metal)
    roundpart(0,.481,.185,.037,.036,red)
    for i in range(4):
        a=i*pi/2
        roundpart(.326+.063*cos(a),.476+.064*sin(a),.17,.026,.042,'ebbc22')
    for x,c in ((.173,'24a063'),(.252,blue)):
        roundpart(x,.57,.172,.04,.039,c)


def furniture(kind):
    warm=kind in {'c64','nes','dice','sdlpop','mrboom','prboom'}
    modern=kind in {'steam','switch','pygame','gba'}
    shell=('2f2830' if warm else '333a4a') if not modern else '191d2e'
    wood,trim=('77412d','dc9650') if warm else ('8b4f39','e7a765')
    for sign in (-1,1):
        block(sign*1.448,0,.554,.105,1.65,.741,wood,.019)
        for y in (-.69,.69):
            roundpart(sign*1.34,y,.10,.074,.2,graphite)
    for z in (.218,.915):
        block(0,0,z,3.107,1.705,.148,wood,.039)
        block(0,.85,z,3.048,.017,.083,trim,.006)
    block(0,-.78,.546,2.87,.098,.57,'412730')
    block(-.109,0,.541,.083,1.63,.566,wood)
    for i in range(8):
        x=-1.309+.141*i
        block(x,.417,.576,.126,.711,.562,
              ['344369',white,'dc5349',graphite,'66a9ad','d2a14b','583d61','989acf'][i])
        block(x,.776,.731,.095,.018,.071,white if i%3 else red)
    block(.649,.223,.523,1.226,1.034,.398,graphite,.025)
    block(.503,.749,.566,.711,.027,.044,black)
    for x in (1,1.129):
        roundpart(x,.755,.479,.027,.023,aqua,True)
    # All bezels share the same screen plane for the live label.
    if modern:
        block(-.749,-.077,1.038,1.129,.672,.091,shell,.044)
        block(-.749,.096,1.351,.278,.57,.562,metal,.034)
        block(-.749,.406,1.949,1.597,.179,1.251,shell,.041)
        block(-.749,.511,1.949,1.489,.053,1.128,'10293f:0.55',.026)
    else:
        case = 'b0a999' if warm else '697485' if kind in {'dreamcast','snes','naomi','pcengine'} else '343240'
        block(-.749,-.123,1.821,1.589,1.122,1.651,case,.098)
        block(-.749,.427,1.949,1.522,.161,1.203,shell,.061)
        block(-.749,.487,1.949,1.401,.102,1.073,'112c43:0.55',.051)
        block(-.749,.433,1.181,1.442,.054,.179,shell,.025)
        roundpart(-1.334,.467,1.186,.029,.018,lime,True)
        for j in range(4):
            roundpart(-.485+j*.104,.465,1.18,.031,.025,metal,True)
        vents(-1.294,-.307,2.647,18,.062,.251,graphite)
        for j in range(10):
            block(.047,-.518+.063*j,2.218,.011,.026,.439,graphite,.002)
    block(.796,-.003,.998,1.449,1.659,.018,'392d36',.007)


def group(name,objects):
    group=bpy.data.collections.new(name)
    scene.collection.children.link(group)
    for ob in objects:
        group.objects.link(ob)
        scene.collection.objects.unlink(ob)
        if ob.type=='MESH':
            ob.name=name+' part'
        if ob.active_material:
            shader=next(n for n in ob.active_material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            ob.active_material.diffuse_color=shader.inputs[0].default_value
    return group


def camera(name,center,axis,span):
    data=bpy.data.cameras.new(name)
    data.type='ORTHO'
    data.ortho_scale=span
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    v=Vector(axis)
    obj.location=pos(*center)+v*14
    obj.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
    return obj


def build(kind):
    global scene
    start('Pocket • '+kind)
    scene=bpy.context.scene
    scene.cycles.samples=15
    scene.render.image_settings.quality=96
    globals()[kind]()
    pieces=list(scene.collection.objects)
    for ob in pieces:
        ob.location+=pos(.795,0,1.012)
    group(kind.upper(),pieces)
    furniture(kind)
    stand=group('TV and shelf',list(scene.collection.objects))
    light(-2.5,3,6,335,'ffead2',4,True)
    light(2.1,-3,5,379,'94bcff',3,True)
    light(4.1,3,3,169,'fff0dc',3,True)
    light(-.75,.85,1.9,4,'6ddaff',.6)
    large=kind in {'mame','prboom','switch','mrboom'}
    detail=camera('Hardware',(.795,0,1.59 if large else 1.319),(.556,-1,.751),2.72 if large else 2.31)
    station=camera('TV station',(0,0,1.5),(1,-1,1),6/2**.5)
    scene.camera=station
    group('Studio',list(scene.collection.objects))
    builds[kind]=(scene,stand,detail,station)
    scene.render.resolution_x=scene.render.resolution_y=600
    scene.render.filepath=str(output/kind)


def export(kind,detail_only=False):
    sc,stand,detail,station=builds[kind]
    try:
        if not detail_only:
            bpy.ops.render.render(write_still=True,scene=sc.name)
        stand.hide_render=True
        sc.camera=detail
        sc.render.resolution_x,sc.render.resolution_y=640,512
        sc.render.filepath=str(output/(kind+'-close'))
        bpy.ops.render.render(write_still=True,scene=sc.name)
    finally:
        sc.camera=station
        stand.hide_render=False
        sc.render.resolution_x=sc.render.resolution_y=600
        sc.render.filepath=str(output/kind)
    print('Rendered',kind)


def keyboard(x,y,z,w,d,housing,keys,space=True):
    block(x,y,z,w,d,.093,housing,.019)
    for row in range(4):
        count=13 if row!=3 or not space else 7
        for i in range(count):
            n=i if i<3 or count==13 else i+6
            keylen=1 if i!=3 or count==13 else 7
            if count==7 and i==3: n=6
            block(x+(n-6)*w/14,y+(row-1.5)*d/4.65,z+.068,
                  (keylen-.10)*w/14,d*.179,.048,keys,.008)


def c64():
    brown='473732'
    block(0,-.18,.105,1.42,.817,.2,'927a65',.056)
    block(0,-.183,.215,1.458,.836,.173,'bfaa8f',.067)
    block(0,-.424,.285,1.426,.336,.096,'c4af93',.034)
    for i in range(6):
        block(.011,-.523+i*.031,.331,1.285,.011,.009,'99816c',.002)
    keyboard(-.061,-.041,.293,1.109,.416,brown,'513f39')
    for i in range(4):
        block(.572,-.165+i*.086,.364,.122,.074,.076,'93755e',.008)
    block(-.435,-.298,.342,.473,.058,.009,brown)
    lettering('commodore',-.483,-.303,.351,.049,white,True)
    for j,c in enumerate([red,'ef9824','fdd445','74b975',blue]):
        block(-.297+j*.019,-.301,.352,.016,.049,.006,c,.001)
    roundpart(.573,-.289,.338,.027,.019,'ff2517:3')
    block(-.304,.561,.064,.368,.352,.121,black,.036)
    stick(-.298,.58,.117,black)
    roundpart(-.432,.471,.133,.039,.051,red)
    cord([(-.304,.4,.084),(-.58,.334,.029),(-.721,.214,.027),(-.705,-.206,.103)])
    block(.365,.57,.037,.349,.345,.074,'252432')
    block(.362,.627,.08,.279,.182,.015,'eae4d1')
    block(.364,.448,.082,.154,.067,.015,metal)


def gba():
    # Landscape handheld on a small clear display cradle.
    purple='5341a5'
    block(0,.012,.067,1.035,.605,.13,graphite,.067)
    block(0,-.131,.318,.611,.194,.48,metal,.038)
    for x in (-.41,.41):
        block(x,.149,.151,.09,.169,.164,gray,.044)
    block(0,0,.523,1.278,.207,.76,purple,.096)
    for sign in (-1,1):
        orb(sign*.567,0,.532,.189,.754,purple,.58)
        block(sign*.542,-.018,.881,.271,.163,.094,'cccbe2',.042)
    block(0,.107,.542,.788,.056,.613,'262239',.027)
    block(0,.139,.566,.661,.016,.435,'314456',.007)
    block(0,.149,.568,.61,.011,.391,'436581',.005)
    lettering('GAME BOY ADVANCE',0,.144,.297,.051,white)
    for w,h in ((.217,.079),(.071,.245)):
        block(-.534,.132,.593,w,.041,h,'d0cee0')
    for x,z in ((.509,.544),(.635,.628)):
        roundpart(x,.123,z,.057,.05,'cccbe2',True)
    for j in range(2):
        roundpart(-.516+j*.076,.121,.354,.021,.046,gray,True)
    for j in range(5):
        block(.477+j*.033,.116,.347,.011,.016,.118,'231c5d')
    roundpart(.601,.124,.763,.013,.033,lime,True)
    for i,c in enumerate([graphite,'676776','303543']):
        x=-.371+i*.355
        block(x,.539,.049,.318,.311,.091,c,.016)
        block(x,.438,.099,.338,.091,.033,c)
        block(x,.567,.099,.252,.167,.009,['47a9bd','f0ab41','f25665'][i])


def switch():
    screen='142139'
    block(0,-.082,.049,1.228,.511,.095,black,.046)
    block(0,-.24,.453,1.051,.156,.823,graphite,.048)
    block(0,-.142,.499,1.179,.115,.955,black,.036)
    block(0,-.082,.51,1.124,.011,.858,screen,.004)
    block(0,.094,.381,1.096,.179,.752,'30333c',.042)
    block(-.483,.19,.124,.056,.011,.022,lime)
    for i in range(8):
        block(-.361+i*.075,-.136,.984,.043,.056,.012,charcoal)
    for sign,c in ((-1,'00bee9'),(1,'ff4532')):
        x=sign*.656
        block(x,-.141,.526,.207,.159,.918,c,.072)
        block(x,-.163,.973,.157,.14,.066,black,.029)
        z=.735 if sign<0 else .482
        roundpart(x,-.043,z,.073,.08,graphite,True)
        roundpart(x,.004,z,.057,.024,black,True)
        for j in range(4):
            a=pi*j/2
            roundpart(x+.055*cos(a),-.043,1.217-z+.078*sin(a),.026,.052,black,True)
        roundpart(x,-.05,.297,.032,.045,graphite,True)
    # Grip and two detached controllers in front of the dock.
    block(0,.554,.087,.509,.413,.163,graphite,.048)
    for sign,c in ((-1,'00bee9'),(1,'ff4532')):
        x=sign*.245
        orb(x,.621,.081,.139,.161,black,1.33)
        block(x,.525,.164,.193,.441,.109,c,.047)
        roundpart(x,.526+sign*.094,.237,.052,.058,graphite)
        for j in range(4):
            a=pi*j/2
            roundpart(x+.049*cos(a),.526-sign*.094+.049*sin(a),.229,.019,.034,black)


def steam():
    # Handheld PC with offset sticks, twin square trackpads and a rear kickstand.
    block(0,-.118,.106,1.026,.492,.209,graphite,.051)
    block(0,-.204,.265,.721,.127,.355,black,.036)
    block(0,-.05,.495,1.416,.191,.706,'232530',.082)
    block(0,.052,.516,.853,.025,.634,black)
    block(0,.069,.516,.768,.012,.531,'185181:0.42')
    roundpart(.035,.08,.527,.129,.012,'edf4fa:1',True)
    roundpart(.034,.092,.526,.091,.012,'1a4273:0.3',True)
    block(-.141,.102,.481,.213,.021,.042,'edf4fa:1')
    for sign in (-1,1):
        x=.507*sign
        orb(.647*sign,-.093,.477,.135,.712,'222635',1.14)
        block(.615*sign,-.086,.843,.183,.152,.074,black,.035)
        roundpart(x,.08,.667,.071,.075,metal,True)
        roundpart(x,.124,.667,.059,.041,black,True)
        block(x,.067,.405,.154,.028,.173,'454754',.013)
        for i in range(4):
            block(sign*.637,.066,.351+.022*i,.047,.018,.011,black)
    for w,h in ((.121,.046),(.039,.14)):
        block(-.658,.076,.684,w,.032,h,metal)
    for j,col in enumerate([red,'e4c537',blue,'56ac78']):
        a=j*pi/2
        roundpart(.647+.05*cos(a),.083,.688+.062*sin(a),.022,.03,col,True)
    block(.147,.482,.073,.557,.271,.146,graphite,.038)
    block(.151,.613,.073,.331,.022,.047,black)
    cord([(-.135,.465,.073),(-.564,.46,.022),(-.783,.164,.031),(-.739,-.391,.261),(.114,-.337,.849),(.156,-.079,.873)])


def psx():
    block(0,-.21,.164,1.343,.879,.317,'aaa9a9',.043)
    block(0,-.222,.325,1.373,.897,.052,gray)
    roundpart(0,-.242,.363,.407,.061,'7c7a84')
    roundpart(0,-.242,.402,.398,.061,gray)
    lettering('PS',0,-.248,.441,.13,'b6322e',True)
    for side in (-1,1):
        vents(side*.528-.069,-.386,.355,6,.03,.404,'7f7e88')
        roundpart(side*.542,.062,.382,.095,.064,'92929b')
        block(side*.264,.233,.224,.427,.048,.091,metal)
        block(side*.264,.233,.111,.389,.056,.083,graphite)
    pad('snes',gray,['bc535b','46a590','cc77ac','6784bd'])


def dice():
    # A dedicated twin-dial cabinet for the discrete-logic arcade emulator.
    block(0,-.069,.127,1.411,.881,.246,'693923',.052)
    block(0,-.071,.273,1.306,.841,.117,'bc7848',.034)
    block(0,-.068,.342,1.214,.719,.049,'29242b',.02)
    block(0,-.304,.378,1.123,.168,.034,'d49a5c')
    lettering('D  I  C  E',0,-.307,.398,.103,black,True)
    for i in range(5):
        block(0,-.106+i*.069,.379,.144,.028,.023,'ebd998')
    for x in (-.381,.381):
        roundpart(x,.058,.382,.161,.067,metal)
        roundpart(x,.058,.462,.131,.157,black)
        block(x,.004,.546,.012,.078,.007,white)
        for j in range(11):
            a=pi*(1.1-.12*j)
            roundpart(x+.193*cos(a),.064-.193*sin(a),.375,.008,.01,amber)
    for x in (-.368,.368):
        block(x,.611,.056,.344,.341,.106,'ddbd83',.045)
        roundpart(x,.611,.163,.096,.119,graphite)
        roundpart(x+.106,.504,.125,.038,.045,red)


def naomi():
    block(0,-.243,.129,1.328,.893,.245,'bcbfc8',.052)
    block(0,-.244,.273,1.373,.905,.203,'e5e3da',.044)
    block(0,-.21,.391,1.234,.81,.091,'eae8dd',.029)
    for x in (-.523,.443):
        vents(x,-.267,.439,4,.03,.569,'72747b')
    block(-.01,-.211,.496,.836,.589,.239,gray,.034)
    block(-.01,-.205,.622,.778,.527,.032,white)
    block(-.012,-.198,.643,.656,.337,.012,'398baa')
    lettering('NAOMI',-.013,-.194,.652,.146,white,True)
    for i in range(13):
        roundpart(.681,-.526+i*.05,.246,.014,.014,graphite).rotation_euler.y=pi/2
    for i in range(5):
        block(-.452+i*.223,.217,.21,.17,.045,.112,graphite)
        block(-.452+i*.223,.245,.21,.128,.012,.07,metal)
    block(0,.564,.083,1.117,.412,.157,white,.055)
    block(0,.563,.168,1.069,.371,.027,'66b9bd')
    stick(-.324,.565,.189,'ff507d')
    for j in range(6):
        roundpart(.106+j%3*.137,.482+j//3*.144,.209,.056,.045,'ee6486' if j%3==0 else white)


def fbneo():
    # Arcade board with a six-button tournament stick.
    for z in (.083,.219):
        block(0,-.31,z,1.225,.62,.055,'217862')
        for j in range(7):
            block(-.539+j*.16,-.343,z+.061,.103,.253,.071,black)
            for n in range(4):
                block(-.54+j*.16,-.429+n*.053,z+.056,.136,.019,.019,metal)
        for x in (-.521,.521):
            for y in (-.558,-.058):
                roundpart(x,y,z+.058,.031,.134,'ffcc6e')
    block(0,-.084,.259,.889,.065,.073,'ebb353')
    block(.011,-.35,.368,.55,.267,.102,'53647b')
    lettering('FB NEO',.011,-.34,.424,.088,white,True)
    block(0,.449,.144,1.403,.618,.286,'1e457e',.061)
    block(0,.444,.289,1.387,.613,.037,'69dcf5',.018)
    block(0,.444,.313,1.337,.563,.024,'21213c')
    stick(-.377,.44,.325,'eb2257')
    for i in range(6):
        j=i%3
        roundpart(.101+j*.176,.339+.171*(i//3)-.048*(j==1),.362,.076,.069,[red,'f3c82e','3885dc'][j])
    for x in (-.45,-.264):
        roundpart(x,.764,.169,.04,.022,white,True)


def mame():
    # Bartop with inset screen, overhanging marquee and a sloped control panel.
    block(0,-.171,.528,.911,.784,1.046,'151526',.053)
    for x in (-.479,.479):
        block(x,-.177,.634,.066,.776,1.244,'304b98',.029)
        block(x,-.155,1.235,.072,.737,.056,aqua)
    block(0,.173,.787,.87,.148,.57,black,.031,.16)
    block(0,.248,.794,.762,.055,.457,'153057:0.6',.026,.16)
    for j in range(5):
        block(0,.287,.634+j*.038,.636-j*.09,.017,.021,['315dab','4852bc','a247da','f45991','ff9056'][j])
    block(0,.142,1.184,.962,.367,.241,'132150',.031)
    lettering('M A M E',0,.334,1.189,.143,aqua)
    block(0,.353,.269,1.04,.546,.211,'252339',.029)
    block(0,.353,.389,1.061,.538,.051,'47457b',.014)
    stick(-.29,.462,.414,red)
    for i in range(6):
        roundpart(.081+i%3*.133,.361+i//3*.134,.447,.053,.064,
                  ['ea535c','efab42','399ffc'][i%3])
    block(0,.622,.282,.501,.022,.066,aqua)
    block(0,.12,.072,1.018,1.098,.145,black,.034)


def prboom():
    # Early nineties beige tower with a CD tray, floppy drives and speed readout.
    block(.247,-.244,.686,.604,.853,1.372,'c7bca6',.041)
    block(.246,.199,.696,.593,.084,1.31,'eee4d0',.027)
    for j in range(3):
        z=1.199-j*.179
        block(.243,.249,z,.519,.041,.148,'a4a094',.017)
        block(.243,.272,z,.473,.028,.126,'d1c7b3')
        block(.241,.291,z+.01,.366,.013,.016,black)
        block(.421,.291,z-.036,.052,.015,.029,white)
    block(.149,.246,.621,.205,.031,.139,graphite)
    lettering('66',.151,.269,.619,.101,lime)
    roundpart(.412,.261,.615,.062,.041,'596878',True)
    for j in range(7):
        block(.244,.241,.142+j*.04,.473,.015,.015,'645f59')
    for j in range(10):
        block(.551,-.51+j*.056,.21,.01,.021,.252,metal)
    block(-.348,-.258,.354,.327,.448,.703,charcoal,.041)
    for z,r in ((.24,.121),(.552,.073)):
        roundpart(-.348,-.022,z,r,.048,black,True)
        roundpart(-.348,.004,z,r*.52,.03,metal,True)
    keyboard(-.122,.565,.054,1.018,.37,sand,'ece6d8')
    orb(.551,.602,.071,.099,.133,gray,1.43)
    cord([(.551,.464,.059),(.65,.261,.016),(.61,-.311,.025),(.5,-.697,.18)])


def sdlpop():
    # Horizontal late-eighties PC, twin 5.25-inch bays and a numeric keypad.
    block(0,-.242,.196,1.368,.839,.392,'c9bc9f',.033)
    block(0,.178,.194,1.359,.067,.386,'ada18a')
    for z in (.112,.272):
        block(.315,.226,z,.577,.056,.143,'383537',.012)
        block(.296,.259,z,.419,.026,.027,black)
        block(.413,.274,z,.051,.021,.097,metal)
        roundpart(.063,.257,z,.013,.015,red,True)
    for n in range(11):
        block(-.629+n*.052,.222,.174,.024,.026,.249,'777263',.004)
    block(-.514,.245,.301,.24,.016,.091,graphite)
    lettering('PC  XT',-.516,.259,.301,.052,white)
    for n in range(3):
        block(-.272,-.173,.426+n*.039,.423,.431,.039,'23252d')
    block(-.263,-.096,.53,.32,.168,.019,white)
    roundpart(-.27,-.23,.529,.041,.02,metal)
    keyboard(-.141,.534,.056,1.047,.473,'e1d6b9','c4b9a2')
    block(.519,.534,.056,.273,.473,.093,'e1d6b9',.019)
    for i in range(12):
        block(.46+i%3*.066,.408+i//3*.091,.118,.058,.072,.071,'aa9f88')


def pygame():
    # Single-board computer on its case base, with USB sockets and GPIO header.
    block(0,-.227,.097,1.191,.798,.172,'bd2549',.063)
    block(0,-.212,.202,1.132,.738,.073,'168056',.024)
    for x in (-.48,.471):
        for y in (-.482,.061):
            roundpart(x,y,.237,.039,.019,'d09c57')
            roundpart(x,y,.252,.021,.013,black)
    block(-.166,-.181,.292,.315,.276,.139,metal,.024)
    for j in range(6):
        block(-.295+j*.052,-.181,.412,.032,.273,.117,gray)
    block(.162,-.18,.263,.181,.241,.053,black)
    for x in (.39,-.455):
        block(x,-.212,.263,.124,.184,.048,graphite)
    block(-.017,-.533,.297,.731,.087,.08,black)
    for j in range(18):
        for y in (-.557,-.516):
            block(-.351+j*.039,y,.393,.016,.016,.124,'f9c160',.003)
    for j in range(3):
        x=-.331+.316*j
        block(x,.117,.362,.268,.294,.251,metal)
        for z in (.31,.41):
            block(x,.268,z,.214,.028,.069,black if j==0 else blue)
            block(x,.284,z+.012,.179,.012,.012,white)
    roundpart(.493,.112,.26,.02,.021,lime)
    pad('snes',white,['39a459','ce2d51','39a459','ce2d51'])


def mrboom():
    # A compact folding DOS machine with an amber LCD and separate game stick.
    block(-.159,-.075,.109,1.136,.871,.211,'5b6076',.047)
    block(-.159,-.427,.638,1.132,.118,1.013,graphite,.045)
    block(-.159,-.356,.661,.989,.034,.772,black,.017)
    block(-.159,-.328,.66,.916,.032,.682,'45271c:0.6')
    for i,n in enumerate([7,4,8,6,4,5]):
        block(-.547+n*.041,-.306,.91-i*.094,n*.082,.01,.029,'ffad49:2')
    block(-.538,-.305,.37,.063,.011,.059,amber)
    keyboard(-.15,-.084,.204,1.037,.44,charcoal,'818799')
    block(-.139,.239,.222,.279,.141,.013,graphite)
    block(.538,.459,.089,.356,.378,.172,graphite,.048)
    stick(.538,.459,.171,'df3155')
    roundpart(.439,.571,.187,.038,.04,amber)
    cord([(.518,.269,.07),(.613,-.169,.03),(.386,-.299,.127)])


systems=('c64','dice','dreamcast','fbneo','gba','mame','megadrive','mrboom','naomi',
         'nes','pcengine','prboom','pygame','sdlpop','snes','steam','switch','n64','psx')
for system in systems:
    if 'all' in args or system in args:
        build(system)
        if 'model' not in args:
            export(system)
