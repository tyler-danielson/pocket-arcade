"""Blender 5.2 assets for Pocket Arcade's town.
Run blender -b --factory-startup -P art/build_town.py -- all
Use space-separated model keys in place of all to export individual pieces.
The facade anchor is the front step. Street furniture uses its ground center.
"""
from pathlib import Path
from math import pi,sin,cos,sqrt
import runpy
import sys
import json
import bpy
from mathutils import Vector

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'town'
out.mkdir(exist_ok=True)
lib=runpy.run_path(str(here/'build_hardware.py'),init_globals={'targets':['model']})
stage=lib['stage']
start,pos,box,paint,light,sign,window=(stage[k] for k in ('start','pos','box','paint','light','sign','window'))
roundpart,orb,cord=(lib[k] for k in ('roundpart','orb','cord'))
ink,blue,steel,brick,wood,cream='151c38','263661','60749a','aa524a','904c39','ffda9d'
mint,pink,gold,ice,red='35fff6:3.5','ff2479:4','ffb535:4','a1dbff:2.5','d42348'
bulb='ffe18b:6'
def disk(x,y,z,r,d,c):return roundpart(x,y,z,r,d,c,True)
def post(x,y,z,r,h,c):return roundpart(x,y,z,r,h,c)
def beam(a,b,r,c):cord([a,b],c,r)
def lamp(x,y,z,c='ffac69',e=96):light(x,y,z,e,c,.64)


def banner(x,y,z,w,h,txt,c,frame=ink):
    box(x,y,z,w,.47,h,frame,.067)
    for k in (-1,1):box(x,y+.244,z+k*(h/2-.06),w-.09,.045,.046,c,.01)
    sign(txt,x,y+.249,z,min(.72*h,1.46*w/len(txt)),c)


def entrance():
    # Transparent opening for the live street view and sliding doors.
    for s in (-1,1):
        x=s*1.58
        box(x,-.09,1.52,.84,.38,3.04,'302043',.045)
        for n in range(13):box(x,.108,.123+n*.219,.821,.02,.205,'53314a' if n%2 else '472b43',.007)
        box(s*1.192,.131,1.452,.166,.25,2.9,ink,.025)
        box(s*1.162,.258,1.452,.056,.05,2.86,mint)
        box(s*1.954,.159,1.452,.098,.134,2.86,pink)
        box(x,.138,1.529,.566,.115,1.967,ink,.033)
        box(x,.211,1.529,.481,.054,1.869,'263269')
        for n in range(4):
            z=1.872-n*.253
            for t in (-1,1):beam((x+t*.16,.262,z+.128),(x,.262,z),.03,gold if n%2 else pink)
        for n in range(3):box(x,.239,.684+n*.099,.392,.027,.04,mint)
        box(x,.163,.169,.859,.504,.31,ink,.038)
        box(x,.411,.21,.754,.042,.069,pink)
        lamp(x,.651,2.4,'ff3e8f',41)
    box(0,.071,2.89,2.41,.365,.367,ink)
    box(0,.259,2.862,1.072,.064,.348,'006f66',.031)
    sign('E X I T',0,.301,2.858,.246,'a5ffdf:4')
    for x in (-.843,.843):box(x,.276,2.871,.406,.052,.048,mint)
    box(0,.102,3.513,4.459,.987,1.181,ink,.105)
    box(0,.238,3.518,4.521,.901,1.034,'a01756',.071)
    box(0,.489,3.527,4.399,.554,.939,'201f51',.049)
    for s in (-1,1):
        box(0,.619,3.511+s*.541,4.336,.072,.058,pink)
        for n in range(23):disk((n-11)*.182,.792,3.52+s*.404,.047,.048,bulb if n%2==0 else 'ff8333:4')
    sign('POCKET',-.824,.793,3.513,.482,mint)
    sign('ARCADE',.867,.793,3.513,.482,'ff7799:4')
    for s in (-1,1):
        for n in range(3):box(s*1.922,.791,3.417+.101*n,.276,.041,.048,gold)
    box(0,.029,4.14,2.795,.714,.178,'49204e',.051)
    box(0,.076,4.251,2.248,.551,.119,mint,.044)
    disk(0,.247,4.339,.494,.346,'c75522')
    disk(0,.435,4.339,.451,.098,gold)
    disk(0,.501,4.339,.392,.054,ink)
    box(0,.583,4.172,.461,.092,.128,mint,.044)
    beam((-.074,.59,4.237),(.071,.59,4.521),.038,cream)
    disk(.071,.61,4.529,.137,.096,pink)
    lamp(0,1.1,3.602,'54edff',74)


def facade(w,h,body,bays=3):
    box(0,-2,h/2,w,4,h,body,.064)
    box(0,-2,h+.024,w+.139,4.122,.199,ink,.052)
    box(0,-2,h+.147,w+.192,4.221,.084,steel,.019)
    for x in (-w*.327,w*.225):
        box(x,-2.12,h+.327,1.025,1.147,.417,'424967',.048)
        for i in range(6):box(x+.129*(i-2.5),-2.12,h+.541,.06,.76,.03,ink)
    for x in (-w*.477,w*.477):
        box(x,.027,1.71,.22,.195,3.437,cream)
    if h>5:
        for n in range(bays):
            x=w*(n+.5)/bays-w/2
            window(x,0,4.673,1.183,1.203,'ffaa61:2' if n%3!=1 else '43385e')
    for n in range(int(h/2.5)):
        for j in range(3):
            y=-.76-j*1.168
            box(w/2,y,1.844+n*2.46,.073,.756,1.096,ink)
            box(w/2+.042,y,1.844+n*2.46,.031,.591,.94,'ffa058:1.2' if (j+n)%2 else '343358')
            box(w/2+.065,y,2.008+n*2.46,.05,.64,.06,steel)
    for z in (.186,3.39):
        box(0,0,z,w+.072,.245,.128,'492e49')


def front_door(x=0,c=mint):
    box(x,.116,1.317,1.442,.26,2.639,ink,.035)
    for s in (-1,1):
        box(x+s*.319,.256,1.259,.553,.067,2.375,'283751',.021)
        box(x+s*.315,.312,1.594,.494,.041,1.338,'f59e69:0.7')
        box(x+s*.127,.369,1.347,.048,.074,.537,cream)
        box(x+s*.68,.277,1.346,.045,.065,2.56,c)
    box(x,.17,.051,1.963,.715,.102,steel)
    box(x,.509,.12,1.722,.067,.037,c)


def cinema():
    facade(7.8,5.99,'552656',4)
    front_door(0,pink)
    for s in (-1,1):
        x=s*2.298
        box(x,.109,1.56,1.8,.306,2.48,ink)
        box(x,.278,1.556,1.606,.06,2.279,'213e74' if s>0 else '92305c')
        disk(x,.349,1.854,.543,.089,'f26252:1.9' if s>0 else 'fcb65b:2')
        for n in range(6):
            box(x+(n-2.5)*.218,.407,1.459+.482*sin(n*.71),.113,.065,.06,ice)
        sign('ORBIT' if s>0 else 'NOVA',x,.375,.781,.368,cream)
        for i in range(4):
            box(s*(3.72-i*.112),.117,2.978,.058,.118,5.82,pink if i%2 else gold)
        lamp(x,1,2.651,'ff4891')
    box(0,.533,3.294,7.932,1.669,1.063,red,.137)
    box(0,1.347,3.291,7.614,.161,.619,'ffdc96:2.35',.05)
    sign('L A T E    S H O W    /    9   P M',0,1.441,3.314,.367,ink)
    for s in (-1,1):
        for n in range(29):disk((n-14)*.257,1.399,3.3+s*.421,.069,.052,bulb)
    banner(0,.432,4.728,6.327,1.636,'R I A L T O',pink)
    for n in range(3):box(0,.052,5.713+n*.186,5.88-n,.392,.135,cream)
    for j in (-1,1):
        for i in range(4):disk(j*.45*(i+1),.171,5.942,.058,.059,bulb)


def storefront(name,body,trim,lightcolor,height=5.66):
    facade(6.34,height,body)
    front_door(-1.357,lightcolor)
    window(.948,0,1.622,3.008,2.046,'f99c53:1.45')
    for j in range(2):
        box(.974,.248,.931+j*.658,2.912,.218,.087,wood)
        for n in range(10):
            x=-.319+.293*n
            c=[trim,ink,'923841',cream,steel][(n+2*j)%5]
            if name=='VINYL':
                disk(x,.327,1.219+.658*j,.156,.041,ink);disk(x,.354,1.219+.658*j,.057,.019,c)
            elif name=='BLOOM':
                post(x,.298,1.063+.658*j,.109,.214,brick)
                orb(x,.298,1.327+.658*j,.149,.312,'518e55')
                orb(x,.387,1.418+.658*j,.077,.155,c)
            else:box(x,.286,1.126+.658*j,.204,.136,.347+.104*sin(n),c)
    for j in range(17):
        x=(j-8)*.371
        box(x,.526,2.914,.373,1.215,.147,cream if j%2 else trim,.041)
        box(x,1.041,2.806,.368,.186,.223,cream if j%2 else trim,.054)
    banner(0,.236,3.596,6.298,1.017,name,lightcolor)
    lamp(.861,1.284,2.609,'ff9147',146)
    if name=='VINYL':
        disk(1.89,.199,5.01,1.05,.315,ink)
        for r in (.795,.87):disk(1.89,.374-r*.12,5.01,r,.062,steel)
        disk(1.89,.334,5.01,.742,.051,ink)
        disk(1.89,.39,5.01,.345,.066,pink)
        disk(1.89,.43,5.01,.081,.041,ink)


def diner():
    facade(7.29,3.848,'69a3a7')
    front_door(0,red)
    for s in (-1,1):
        x=s*2.109
        window(x,.034,1.793,2.182,1.784,'ff9251:2.7')
        for j in range(9):
            for k in range(2):
                box(x+(j-4)*.296,.134,.317+k*.313,.296,.117,.31,ink if (k+j)%2 else cream)
        for i in range(3):post(x+i*.638-.638,.301,1.163,.121,.325,red)
    for i in range(3):box(0,.489,2.916+.266*i,7.618,1.1,.254,mint if i!=1 else '146978',.104)
    banner(0,.942,3.553,5.419,1.341,'S T A R   D I N E R',pink)
    for i in range(2):box(0,-.945,4.024+i*.414,5.04-1*i,1.387,.447,'307179',.151)
    for u in (-1,1):
        for j in range(4):disk(u*(1.716+j*.257),-.23,4.105,.091,.085,gold)
    lamp(0,1.627,2.9,'44eeff',175)


def clock():
    for w,z,h,c in [(3.428,.168,.331,ink),(3.186,.436,.245,cream),
                    (2.786,2.588,4.316,brick),(3.096,4.699,.191,cream),
                    (2.739,5.912,2.407,'904044'),(3.241,7.141,.21,ink)]:
        box(0,0,z,w,w,h,c,.059)
    for n in range(7):
        width=3.457-n*.449
        box(0,0,7.293+.264*n,width,width,.277,'24606c' if n%2 else '2a7472',.037)
    post(0,0,9.219,.06,.823,gold);orb(0,0,9.67,.145,.367,gold)
    for s in (-1,1):
        for q in (-1,1):box(s*1.271,q*1.27,2.657,.314,.314,4.029,'d99468')
        window(s*.526,1.366,2.802,.46,2.14,'ffd487:2')
        box(1.405,s*.576,2.816,.122,.439,2.245,ink)
        box(1.477,s*.576,2.816,.071,.327,2.048,'ffaf5b:2')
    for r,c,y in [(1.07,ink,1.379),(.966,gold,1.441),(.887,cream,1.51)]:
        disk(0,y,5.924,r,.114,c)
        other=disk(y,0,5.924,r,.114,c);other.rotation_euler.z=pi/2
    for i in range(12):
        a=i*pi/6
        disk(.772*sin(a),1.585,5.924+.883*cos(a),.053,.049,ink)
        disk(1.585,.772*sin(a),5.924+.883*cos(a),.053,.049,ink).rotation_euler.z=pi/2
    for x,z in [(.514,.407),(-.293,.378)]:
        beam((0,1.606,5.924),(x,1.606,5.924+z),.055,ink)
        beam((1.606,0,5.924),(1.606,x,5.924+z),.055,ink)
    for y in (-1.62,1.62):lamp(0,y,4.725)


def fountain():
    for r,z,h,c in [(2.137,.121,.228,steel),(2.015,.307,.301,cream),(1.846,.463,.061,'22678c'),(1.817,.504,.022,'23c7e4:1.2'),(.593,.721,.399,steel),(.257,1.261,1.096,'9eaaaa'),(.964,1.733,.194,cream),(.84,1.846,.064,'44eaf8:1.5'),(.217,2.099,.53,steel)]:
        post(0,0,z,r,h,c)
    orb(0,0,2.441,.233,.468,gold)
    for j in range(10):
        a=j*pi/5
        def pt(r,z):return (r*sin(a),r*cos(a),z)
        cord([pt(.183,2.24),pt(.622,2.686),pt(1.15,2.432),pt(1.587,.537)],'80e5ff:2',.034)
        cord([pt(.793,1.882),pt(.959,1.722),pt(1.182,.532)],'27bdef:1.6',.043)
        orb(*pt(1.57,.56),.167,.138,ice)
    lamp(.17,1.73,1.32,'46fcff',109)


def beacon():
    post(0,0,.139,1.897,.251,steel)
    post(0,0,.461,1.424,.638,ink)
    for i in range(16):
        post(0,0,.861+i*.372,1.338-i*.034,.385,cream if (i//4)%2==0 else 'bc374b')
    for i in range(4):
        disk(0,1.234-i*.14,1.302+1.5*i,.196,.133,ink)
        disk(0,1.31-i*.14,1.302+1.5*i,.131,.042,gold)
    post(0,0,6.855,1.281,.261,ink)
    post(0,0,7.538,.703,1.228,bulb)
    for i in range(12):
        x=1.16*cos(i*pi/6);y=1.16*sin(i*pi/6)
        post(x,y,7.275,.032,.715,ink)
        if i%2==0:post(x*.639,y*.639,7.514,.069,1.31,ink)
    cord([(1.162*sin(k*pi/12),1.162*cos(k*pi/12),7.598) for k in range(25)],ink,.037)
    for j in range(6):post(0,0,8.192+j*.109,1.029-j*.158,.138,'9b2845')
    post(0,0,8.917,.061,.686,ink)
    orb(0,0,9.276,.136,.31,pink)
    box(0,1.315,1.26,.816,.137,1.828,'293458',.119)
    lamp(0,1,7.611,'ffc245',252)


def stall(color):
    box(0,0,.527,3.312,1.696,1.044,wood)
    for i in range(15):box((i-7)*.218,.858,.514,.141,.061,.937,'b7714b')
    box(0,0,1.062,3.551,1.877,.131,cream)
    for s in (-1,1):
        for v in (-1,1):box(1.566*s,.729*v,1.96,.096,.103,2.173,wood)
    for j in range(13):
        x=(j-6)*.294
        shade=color if j%2==0 else cream
        box(x,0,2.933,.298,2.127,.252,shade,.036)
        box(x,1.06,2.817,.298,.121,.312,shade,.041)
        if j%2==0:orb(x*.873,.967,2.534,.098,.191,bulb)
    for j in range(3):
        x=(j-1)*1.013
        box(x,.167,1.251,.912,1.118,.192,'814833')
        for n in range(9):
            if color==red:orb(x-.264+n%3*.264,-.137+n//3*.268,1.394,.145,.332,['ee4e30','fab52c','51ae32'][j])
            else:post(x-.259+n%3*.263,-.159+n//3*.265,1.481,.102,.409,['ff9699','eea444','649bcc'][j])
    lamp(0,.634,2.302,'ffb560',59)


def wheel():
    box(0,0,.223,6.53,2.86,.412,'333566',.063)
    for i in range(3):box(0,1.538-i*.15,.073+i*.132,3.12,.292,.162,steel)
    for s in (-1,1):
        for side in (-1,1):
            beam((s*2.515,side*.901,.316),(0,side*.385,5.221),.186,'bc3b56')
            beam((s*2.515,side*.901+.156,.316),(0,side*.385+.156,5.221),.039,gold)
        box(s*2.425,0,.561,1.064,2.269,.49,ink,.061)
        box(s*2.425,1.137,.591,.966,.046,.096,mint)
    disk(0,.213,5.221,.472,1.91,red)
    banner(0,1.349,.841,4.499,.746,'S K Y   W H E E L',gold)


def pod():
    box(0,0,-.245,1.096,.853,.669,'195a83',.193)
    box(0,0,.041,1.126,.899,.164,pink,.05)
    for s in (-1,1):
        for n in (-1,1):beam((s*.42,n*.349,.012),(s*.313,n*.316,.664),.036,cream)
    box(0,0,.66,1.09,.882,.173,'bb2148',.086)
    box(0,.413,-.32,.81,.054,.083,gold)


def bench():
    for s in (-1,1):
        for v in (-1,1):box(s*.961,v*.29,.317,.147,.114,.64,ink)
        box(s*.961,-.289,.826,.108,.11,1.08,ink)
        box(s*1.047,0,.811,.118,.736,.089,ink)
    for j in range(4):box(0,-.287+j*.19,.591,2.417,.166,.114,'c2744b',.016)
    for j in range(2):box(0,-.243,.947+j*.219,2.415,.104,.186,'c2744b')


def tree():
    post(0,0,.228,1.024,.43,'513845')
    post(0,0,.449,.954,.062,'284356')
    stage['greenery'](0,0,1.533,True)
    stage['greenery'](0,0,.941)
    for j in range(7):
        orb(.742*sin(j*.894),.742*cos(j*.894),.653,.098,.212,'f99499' if j%2 else 'ffe080')


def lantern():
    post(0,0,.231,.319,.451,ink)
    post(0,0,1.913,.085,3.82,'222339')
    for z in (3.499,4.223):post(0,0,z,.353,.134,ink)
    post(0,0,3.861,.248,.619,'ffd078:5')
    post(0,0,4.356,.228,.137,wood)
    orb(0,0,4.532,.098,.182,gold)
    for sign in (-1,1):
        beam((0,0,3.181),(sign*.646,0,3.181),.038,ink)
        orb(sign*.597,0,2.897,.182,.561,'ff4455:3')


def boat():
    for k in range(4):box(0,0,.119+.147*k,3.556+k*.336,1.117+.184*k,.163,cream if k==3 else 'b74943',.078)
    box(0,0,.721,3.882,1.461,.081,'9a6245')
    box(-.36,0,.962,1.611,1.189,.507,cream,.14)
    post(0,0,2.788,.057,4.52,wood)
    for j in range(18):
        box(.96-j*.051,0,1.23+j*.19,1.897-.101*j,.11,.212,cream if j%6<3 else '2794b3')
        box(-.935+j*.047,0,1.44+j*.173,1.714-.092*j,.088,.191,'e25155' if j%6<3 else cream)
    box(.299,0,4.939,.646,.087,.331,red)
    for x in (-1.213,-.592,0):disk(x,.599,.961,.137,.081,blue)


def van():
    for x in (-1.266,1.202):
        for s in (-1,1):
            disk(x,s*.876,.453,.42,.331,ink)
            disk(x,s*1.049,.453,.209,.043,steel)
    box(0,0,1.038,4.393,1.878,1.004,'ec913a',.233)
    box(0,0,1.653,4.212,1.774,1.299,cream,.229)
    for i in range(4):box(-1.484+i*.967,.898,1.732,.869,.076,.768,blue,.064)
    box(2.091,0,1.691,.081,1.577,.733,blue,.051)
    box(0,0,2.376,4.399,1.917,.246,'f9bf54',.089)
    box(2.185,0,.721,.126,1.978,.169,steel)
    for n in (-1,1):disk(-1.803*n,.951,1.017,.117,.075,bulb)


def arcade_corner():
    banner(0,0,2.728,3.976,.734,'H O O P S',gold)
    box(0,-.11,1.637,.157,.171,3.261,ink)
    box(0,.196,2.365,1.806,.109,1.097,cream)
    box(0,.272,2.369,.891,.036,.719,red)
    box(0,.312,2.37,.734,.034,.589,cream)
    cord([(.431*cos(k*pi/12),.73+.431*sin(k*pi/12),2.116) for k in range(25)],red,.054)
    for j in range(8):
        a=j*pi/4
        beam((.412*cos(a),.73+.412*sin(a),2.09),(.231*cos(a+.54),.73+.231*sin(a+.54),1.593),.019,cream)
    orb(1.071,.482,.359,.308,.721,'ed5222')

# image width, height, center (ground x, y, z), pixels per projected world unit
models={
    'fountain':(8,8,(0,0,1.189),72),
    'beacon':(7,13,(0,0,4.101),68),
    'fruit':(7,7,(0,0,1.31),72),
    'soda':(7,7,(0,0,1.31),72),
    'wheel':(12,12,(0,0,1.891),72),
    'pod':(3,3,(0,0,0),80),
    'bench':(5,4,(0,0,.56),70),
    'tree':(9,10,(0,0,2.858),56),
    'lantern':(3,7,(0,0,2.221),74),
    'boat':(8,10,(0,0,2.23),62),
    'van':(8,7,(0,0,1.21),67),
    'hoops':(6,6,(0,0,1.581),76),
    'entrance':(7,9,(0,0,2.16),115),
    'cinema':(14,15,(0,-1.65,2.86),69),
    'diner':(14,13,(0,-1.5,2.1),68),
    'clock':(8,13,(0,0,4.11),75),
    'arcade':(15,16,(0,-1.81,3.14),75),
    'pizza':(13,15,(0,-1.81,3.16),70),
    'home':(17,17,(0,-1.85,3.45),75)
}
shops={
    'vinyl':('VINYL','3c356b','943355',pink),
    'books':('BOOKS','285169','245f56',gold),
    'florist':('BLOOM','8b4356','ba4062',pink,4.125),
    'bakery':('BAKERY','c56c3f','ad3038',gold,4.125),
    'bikes':('BIKES','285e7b','158686',mint),
    'cafe':('COFFEE','66374c','4d2135',gold)
}
models.update({k:(13,15,(0,-1.6,2.873),63) for k in shops})
built={}


def build(key):
    global scene
    start('Town • '+key)
    scene=bpy.context.scene
    roundpart.__globals__['scene']=scene
    scene.cycles.samples=8
    scene.cycles.max_bounces=3
    scene.render.image_settings.quality=93
    w,h,center,density=models[key]
    if key in shops:storefront(*shops[key])
    elif key in ('fruit','soda'):stall(red if key=='fruit' else '2583a2')
    elif key=='hoops':arcade_corner()
    elif key=='arcade':stage['shop'](0,8.4,'563656',True)
    elif key=='pizza':stage['shop'](0,6.44,'a05451')
    elif key=='home':stage['house'](0)
    else:globals()[key]()
    light(-4,5,11,1340,'c9caff',9,True)
    light(8,-5,9,1170,'bb9aff',7,True)
    light(4,5,4,380,'ffdbcc',6,True)
    cam=bpy.data.cameras.new('Orthographic')
    cam.type='ORTHO'
    cam.ortho_scale=max(w,h)/sqrt(2)
    scene.camera=bpy.data.objects.new('Town camera',cam)
    scene.collection.objects.link(scene.camera)
    axis=Vector((1,-1,1))
    scene.camera.location=pos(*center)+axis*32
    scene.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=int(w*density)
    scene.render.resolution_y=int(h*density)
    scene.render.filepath=str(out/key)
    x,y,z=center
    built[key]=(scene,[w,h,round(w/2-x+y,4),round(h/2-(x+y)/sqrt(3)+z,4)])
    return scene


def render(key):
    bpy.ops.render.render(write_still=True,scene=built[key][0].name)


def manifest():
    lookup={key:built[key][1] for key in models}
    (out/'manifest.js').write_text('// World width, height, left and top offsets from ground anchor.\nwindow.TOWN_SPRITES='+json.dumps(lookup,indent=1)+';\n',encoding='utf8')


args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
for key in models:
    if 'all' in args or key in args:
        build(key)
        if 'model' not in args:render(key)
if 'all' in args:manifest()
