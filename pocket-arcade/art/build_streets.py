"""Pocket Arcade outdoor models. Run with Blender 5.2 -b --factory-startup
-P art/build_streets.py -- all, then -- package. With MCP use 'model' and
render the exported library in a background process with -- render.
"""
from pathlib import Path
from math import pi,sin,cos,sqrt
from mathutils import Vector, Matrix
from random import Random
import bpy, bmesh, sys, runpy, json, shutil

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'town'
library=here/'Pocket-Streets.blend'
kit=runpy.run_path(str(here/'build_town_furniture.py'),init_globals={'targets':['tools']})
start,pos,box,light,roundpart,orb,cord,post,disk,beam,sign,camera,hoop,ring,radial=(
    kit[k] for k in 'start pos box light roundpart orb cord post disk beam sign camera hoop ring radial'.split())
ink,wood,oak,walnut,brass,sand,cream,ivory,ice,leaf,blue,green,red,rose,mustard,iron,silver,palette=(
    kit[k] for k in 'ink wood oak walnut brass sand cream ivory ice leaf blue green red rose mustard iron silver palette'.split())
paint=roundpart.__globals__['paint']
glass='19345b'
trim='abe2ec'
navy='202944'
rubber='131528'
gold='ffbc52:3.6'
coral='ed424d'
teal='1cb7aa'
mint='82fee0:2'
white='fff3c8:3'
pink='ff578c:2'
Z=sqrt(3)/2

def side(x,y,z,r,d,c):
    ob=disk(x,y,z,r,d,c)
    ob.rotation_euler.z=pi/2

def hull(x,z,bottom,top,depth,rise,shift,c):
    # Tapered car greenhouse and sloping windscreen.
    verts=[((x+shift*k+sx*w/2),sy*(depth-.17*k)/2,(z+k*rise)*Z)
        for k,w in enumerate([bottom,top]) for sy in [-1,1] for sx in [-1,1]]
    mesh=bpy.data.meshes.new('Coachwork')
    mesh.from_pydata(verts,[],[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)])
    ob=bpy.data.objects.new('Coachwork',mesh)
    bpy.context.scene.collection.objects.link(ob)
    return paint(ob,c,.05)

def car(style,c):
    taxi=style=='taxi'
    wagon=style=='wagon'
    pickup=style=='pickup'
    cab=style=='cabrio'
    length=4.44 if wagon or pickup else 4.12
    end=length/2
    roof=sand if wagon or taxi else c
    box(0,0,.52,length-.18,1.72,.34,rubber,.083)
    box(0,0,.888,length,1.886,.89,c,.183)
    box(.015,0,1.216,length-.115,1.879,.199,c,.07)
    for s in [-1,1]:
        box(s*end,0,.627,.16,1.92,.175,silver,.041)
        box(s*(end+.086),0,.674,.039,.59,.178,mustard)
        box(0,s*.949,.873,length-.3,.044,.062,trim)
        for xx in [-1,1]:
            x=xx*(end-.737)
            disk(x,s*.86,.465,.406,.377,rubber)
            disk(x,s*1.057,.465,.287,.039,cream if cab or wagon else silver)
            disk(x,s*1.085,.465,.197,.037,iron)
            disk(x,s*1.114,.465,.112,.037,brass if taxi else trim)
        side(end,s*.633,1.061,.183,.084,iron)
        side(end+.058,s*.633,1.061,.135,.059,white)
        side(-end,s*.614,1.034,.156,.079,'ff2444:2')
        box(.87,s*1.007,1.392,.241,.219,.167,c,.056)
        box(.012,s*.959,1.15,.27,.036,.066,silver)
        if wagon:box(-.73,s*.954,1.034,2.566,.054,.207,wood,.04)
        if taxi:
            for i in range(10):
                box(-.696+.15*i,s*.96,1.027,.15,.04,.156,ink if i%2 else cream)
    box(end+.02,0,1.029,.075,.757,.325,rubber,.03)
    for z in [.945,1.028,1.115]:box(end+.064,0,z,.03,.746,.026,silver)
    if cab:
        box(-.317,0,1.312,1.676,1.473,.15,walnut,.069)
        for s in [-1,1]:
            box(-.72,s*.353,1.53,.36,.629,.707,sand,.133)
            box(-.758,s*.353,1.845,.27,.387,.322,wood,.098)
            box(.006,s*.408,1.352,.85,.599,.111,wood,.03)
            beam((.846,s*.798,1.249),(.523,s*.763,1.937),.049,trim)
            box(-1.501,s*.335,1.33,.958,.194,.024,cream)
        box(.69,0,1.609,.101,1.539,.696,glass,.024,.513)
        box(.535,0,1.924,.138,1.65,.068,silver)
        return
    x,w,tw,shift,h={ 'pickup':(.427,1.844,1.263,-.094,.886),'wagon':(-.308,3.235,2.616,-.184,.84),
        'taxi':(-.107,2.688,1.844,-.091,.782),'coupe':(-.182,2.589,1.507,.061,.703)}[style]
    hull(x,1.281,w,tw,1.74,h,shift,glass)
    for s in [-1,1]:
        for u in [-1,1]:
            beam((x+u*w/2,s*.845,1.28),(x+shift+u*tw/2,s*.772,1.28+h),.065,c)
        if not pickup:
            beam((-.136,s*.874,1.289),(-.249,s*.802,1.28+h),.056,c)
        if wagon:beam((-1.134,s*.874,1.284),(-1.134,s*.802,1.28+h),.045,c)
        beam((x+w/2-.063,s*.487,1.37),(x+shift+tw/2+.087,s*.364,1.229+h),.023,'5283ae')
    box(x+shift,0,1.303+h,tw+.227,1.705,.167,roof,.101)
    if wagon:
        for u in [-1,1]:
            box(-.498+.737*u,0,2.319,.09,1.59,.157,iron)
            box(-.604,u*.373,2.51,1.917,.637,.354,wood if u==1 else red,.119)
            for j in [-1,1]:box(-.6+.51*j,u*.373,2.536,.089,.651,.362,walnut,.038)
    if taxi:
        box(-.095,0,2.339,.901,.375,.399,ivory,.061)
        sign('TAXI',-.095,.202,2.344,.257,ink)
    if pickup:
        box(-1.296,0,1.324,1.665,1.575,.115,iron)
        for s in [-1,1]:box(-1.306,s*.839,1.457,1.692,.144,.361,c,.047)
        box(-2.099,0,1.425,.171,1.769,.366,c)
        for j in range(2):
            box(-1.16,-.339+.664*j,1.706,1.04,.62,.659,oak,.025)
            for u in [-1,1]:box(-1.16+.382*u,-.339+.664*j,1.721,.123,.638,.695,walnut)
        orb(-1.306,0,2.138,1.275,.188,'ff7654',.237)
        orb(-1.306,0,2.189,1.212,.132,sand,.06)

def scooter():
    for x in [-.798,.77]:
        disk(x,0,.373,.321,.253,rubber)
        disk(x,.143,.373,.207,.063,silver)
        disk(x,.186,.373,.128,.04,teal)
    box(-.068,0,.479,1.763,.532,.172,teal,.048)
    box(-.576,0,.745,1.039,.699,.721,teal,.195)
    box(-.549,0,1.122,.985,.674,.217,walnut,.097)
    box(.565,0,.947,.292,.656,1.069,teal,.115,.31)
    for s in [-1,1]:
        beam((.795,.2*s,.392),(.356,.2*s,1.524),.049,silver)
        beam((.38,s*.238,1.583),(.34,s*.405,1.999),.025,silver)
        side(.34,s*.405,1.999,.106,.053,iron)
    beam((.378,-.574,1.593),(.378,.574,1.593),.052,ink)
    side(.412,0,1.594,.219,.296,teal)
    side(.582,0,1.594,.157,.065,white)
    box(-.61,.358,.837,.564,.051,.106,cream)

def bike():
    for x in [-.737,.737]:
        ring(x,0,.541,.466,rubber,.067)
        ring(x,0,.541,.419,trim,.021)
        for u,v in radial(8):beam((x,0,.541),(x+u*.433,0,.541+v*.5),.009,silver)
    for a,b in [((-.737,.541),(-.211,.521)),((-.211,.521),(.431,1.232)),
                ((-.737,.541),(-.387,1.224)),((-.211,.521),(-.411,1.436)),
                ((-.388,1.188),(.431,1.232)),((.737,.541),(.32,1.531))]:
        beam((a[0],0,a[1]),(b[0],0,b[1]),.053,coral)
    box(-.415,0,1.453,.428,.242,.145,walnut,.059)
    disk(-.211,.062,.521,.167,.098,silver)
    beam((.343,-.363,1.554),(.343,.363,1.554),.046,ink)
    box(.767,0,1.295,.484,.51,.454,oak,.034)
    for z in [1.257,1.47]:box(.77,0,z,.496,.527,.061,walnut)
    for x in [-.33,.33]:post(x,-.29,.489,.061,.978,silver)
    box(0,-.29,.981,.792,.113,.135,silver,.056)


def crown(x,y,z,r,h,c,seed=0):
    mesh=bpy.data.meshes.new('Leaves')
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=2,radius=r)
    bm.to_mesh(mesh)
    bm.free()
    ob=bpy.data.objects.new('Leaves',mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=pos(x,y,z)
    ob.scale.z=Z*h/(2*r)
    ob.rotation_euler.z=seed
    paint(ob,c)

def flowers(x,y,z,c=rose):
    for i,(u,v) in enumerate(radial(6)):
        ox,oy=x+.213*u,y+.205*v
        crown(ox,oy,z+.099,.173,.329,'33896c' if i%2 else leaf)
        orb(ox,oy,z+.252,.091,.17,c if i%2 else sand)

def pot(x,y,z):
    post(x,y,z+.254,.404,.508,'b95e40')
    post(x,y,z+.473,.448,.107,'ef9661')
    post(x,y,z+.536,.388,.041,walnut)

def tree(style):
    colors={'sakura':['b34876','ff9db2','f67299','ffc7cb','e86696'],
            'maple':['ba4a28','e47031','ff973c','ffc35a','db5729'],
            'linden':['135451','228465','5fa553','9fce67','307855']}[style]
    post(0,0,.148,.899,.296,iron)
    post(0,0,.314,.865,.089,silver)
    post(0,0,.35,.782,.09,walnut)
    post(0,0,1.747,.169,2.872,wood)
    for i,(u,v) in enumerate(radial(7)):
        beam((0,0,1.882+.177*(i%3)),(.919*u,.911*v,3.222+.266*(i%2)),.097,wood)
        crown(.627*u,.613*v,.591,.245,.55,colors[0] if style=='linden' else leaf)
        crown(.806*u,.806*v,3.427+.36*(i%3),.834,1.78,colors[[0,2,4,1][i%4]],i)
        crown(.457*u,.457*v,4.274+.287*(i%3),.857,1.769,colors[1+i%3],i*.53)
    crown(0,0,5.135,.804,1.398,colors[3])
    rng=Random(15)
    for i in range(23):
        a=rng.random()*pi/2
        r=1.49 if i%2 else 1.29
        crown(r*cos(a),r*sin(a),3.541+rng.random()*.927,.079,.183,cream if style=='sakura' else colors[3])

def topiary():
    pot(0,0,0)
    post(0,0,.845,.092,.712,walnut)
    for j in range(4):crown(0,0,1.127+j*.389,.614-j*.104,.883,['21664b','277b58','329062','80b95a'][j],j)
    hoop(0,0,.366,.41,sand)

def planter():
    box(0,0,.271,2.14,.761,.537,wood,.062)
    for i in range(11):box(-.96+.192*i,.386,.269,.144,.043,.474,oak)
    box(0,0,.518,2.219,.808,.123,walnut,.028)
    for j,c in enumerate([rose,mustard,coral]):flowers((j-1)*.711,0,.593,c)

def rosebench():
    kit['kit']['kit']['bench']()
    for x in [-1.615,1.615]:
        pot(x,0,0)
        flowers(x,0,.56,coral)
    for s in [-1,1]:disk(.961*s,-.164,1.173,.051,.03,brass)

def picnic():
    for x in [-.817,.817]:
        for y in [-1,1]:beam((x,y*.957,.065),(x,-y*.442,1.127),.094,wood)
        box(x,0,.435,.133,2.385,.169,walnut)
    for y in [-1.041,1.041]:
        box(0,y,.551,2.45,.439,.137,oak,.026)
    for i in range(5):box(0,-.52+.26*i,1.112,2.757,.238,.162,wood,.025)
    box(-.327,0,1.212,.934,1.317,.039,cream)
    for i in range(4):box(-.712+.231*i,0,1.238,.096,1.306,.02,coral)
    for j in [-1,1]:post(.617,.26*j,1.432,.118,.481,red if j<0 else teal)
    post(-.387,0,1.267,.318,.054,sand)
    for i in range(3):orb(-.368,.179*(i-1),1.382,.146,.257,mustard if i==1 else red)

def streetlight():
    for z,r,h,c in [(.106,.355,.218,navy),(.452,.232,.593,navy),(.79,.246,.092,brass),
            (2.626,.112,3.653,navy),(3.571,.166,.113,brass),(4.415,.216,.127,brass)]:
        post(0,0,z,r,h,c)
    for s in [-1,1]:
        cord([(0,0,3.74),(.476*s,0,4.254),(.824*s,0,4.068)],navy,.079)
        post(.824*s,0,3.956,.234,.146,navy)
        orb(.824*s,0,3.675,.261,.612,ivory)
        post(.824*s,0,3.355,.145,.104,brass)
    orb(0,0,4.811,.323,.748,white)
    post(0,0,5.174,.248,.119,navy)
    orb(0,0,5.301,.091,.225,brass)
    box(.372,0,2.54,.516,.092,1.349,'ad354f',.022)
    for z in [1.911,3.179]:box(.334,0,z,.702,.129,.074,brass)
    for j in [-1,1]:
        box(.363,.06,2.559,.069,.02,.521,ivory,0,j*.712)

def hydrant():
    post(0,0,.099,.338,.192,navy)
    post(0,0,.622,.222,.978,coral)
    for z in [.257,1.012]:post(0,0,z,.282,.098,red)
    orb(0,0,1.096,.241,.408,coral)
    post(0,0,1.337,.082,.133,brass)
    disk(0,.21,.621,.181,.276,red)
    disk(0,.363,.621,.115,.082,brass)
    for s in [-1,1]:side(.238*s,0,.766,.119,.302,brass)
    cord([(.353,0,.762),(.253,.241,.372),(0,.397,.624)],iron,.018)

def news():
    box(0,0,.188,1.02,.78,.365,navy,.057)
    box(0,0,.986,.945,.731,1.289,'316eb8',.075)
    box(0,.363,1.061,.822,.052,.867,ink)
    box(0,.393,1.016,.679,.032,.648,cream)
    box(-.13,.419,1.028,.286,.018,.267,blue)
    for j in range(5):box(.175,.418,.826+j*.088,.21,.018,.023,navy)
    box(0,0,1.641,1.043,.793,.343,blue,.047)
    sign('NEWS',0,.404,1.634,.225,cream)
    box(0,.421,1.446,.536,.051,.056,brass)

def mailbox():
    post(0,0,.079,.33,.161,iron)
    post(0,0,.653,.104,1.222,wood)
    box(0,0,1.396,.665,.907,.547,'3178a6',.079)
    disk(0,0,1.554,.332,.906,'3178a6')
    disk(0,.459,1.543,.268,.027,navy)
    box(0,.46,1.403,.533,.047,.387,navy,.029)
    box(0,.498,1.508,.38,.056,.078,silver)
    box(.373,.202,1.762,.077,.078,.629,coral)
    box(.38,.081,2.011,.081,.291,.226,red)

def binbox():
    post(0,0,.586,.416,1.152,navy)
    for x,y in radial(14):box(.411*x,.411*y,.583,.061,.061,.939,'448c82')
    for z in [.109,1.111]:post(0,0,z,.466,.117,iron)
    post(0,0,1.183,.37,.061,rubber)
    for s in [-1,1]:post(.374*s,0,1.327,.041,.33,iron)
    orb(0,0,1.523,.487,.296,'3b7774')
    hoop(0,0,1.463,.461,brass)

def streetname():
    post(0,0,.164,.234,.331,iron)
    post(0,0,1.833,.066,3.64,silver)
    for i,(label,z) in enumerate([('MAPLE',3.549),('PIER',3.014)]):
        first=set(bpy.context.scene.objects)
        box(0,0,z,1.886,.127,.497,cream,.052)
        box(0,.068,z,1.783,.044,.424,'186357',.034)
        sign(label,0,.101,z,.327,white)
        if i:
            for ob in set(bpy.context.scene.objects)-first:
                ob.matrix_world=Matrix.Rotation(pi/2,4,'Z') @ ob.matrix_basis
    orb(0,0,3.913,.113,.261,brass)


def board(style):
    poster=style=='poster'
    h=2.325 if poster else 1.692
    edge=brass if poster else oak
    for s in [-1,1]:
        for j in [-1,1]:beam((s*.52,j*.342,.047),(s*.52,0,h),.053,edge)
    box(0,.086,h*.568,1.247,.121,h*.862,edge,.038)
    box(0,.156,h*.568,1.129,.046,h*.8,navy)
    if poster:
        sign('ORBIT',0,.197,1.966,.294,ivory)
        disk(0,.194,1.314,.378,.026,'da5051')
        disk(-.112,.221,1.364,.295,.028,'ff9750')
        box(0,.252,1.278,1.048,.039,.079,ice,.014,.389)
        for x,z in [(-.438,1.704),(.421,1.548),(-.244,.769)]:
            disk(x,.229,z,.037,.026,white)
        sign('8 PM',0,.211,.573,.222,white)
    elif style=='records':
        disk(0,.198,1.17,.321,.036,rubber)
        ring(0,.223,1.17,.279,trim,.012)
        disk(0,.223,1.17,.107,.019,pink)
        sign('VINYL',0,.19,.58,.29,ivory)
    elif style=='pizzaoffer':
        for j in [-1,1]:beam((0,.213,.889),(.334*j,.213,1.439),.048,brass)
        beam((-.334,.213,1.439),(.334,.213,1.439),.07,brass)
        for x,z in [(-.125,1.32),(.119,1.32),(0,1.119)]:disk(x,.214,z,.084,.042,coral)
        sign('SLICE',0,.196,.565,.272,ivory)
    else:
        for j in range(-2,3):orb(.165*j,.217,1.28-.04*j*j,.117-.016*abs(j),.371-.049*abs(j),oak if j%2 else brass)
        sign('FRESH',0,.193,.595,.268,ivory)

def bookcart():
    for x in [-.724,.724]:
        for y in [-.24,.24]:disk(x,y,.158,.136,.127,iron)
        box(x,0,.798,.096,.701,1.136,wood)
    for j in range(2):
        z=.339+j*.569
        box(0,0,z,1.697,.724,.112,oak)
        for i in range(10):
            h=.323+i*71%13*.014
            box(-.599+.132*i,.121,z+h/2+.056,.114,.379,h,palette[(i+j*3)%7])
            box(-.599+.132*i,.315,z+.166,.094,.018,.041,sand)
    box(0,-.292,1.583,1.634,.128,.351,walnut)
    sign('BOOKS',0,-.211,1.581,.278,ivory)

def rocket():
    # A coin ride at the arcade door.
    box(0,0,.186,1.849,.957,.361,'215480',.134)
    box(0,.469,.203,1.559,.039,.043,ice)
    for x in [-.458,.458]:post(x,0,.56,.092,.512,iron)
    orb(0,0,1.118,.944,.961,coral,.475)
    orb(.61,0,1.116,.452,.757,cream,.802)
    orb(.923,0,1.115,.201,.411,coral,.899)
    for y in [-.32,.32]:box(-.661,y,.992,.494,.223,.647,mustard,.082,-.373)
    orb(-.046,0,1.526,.473,.677,glass,.769)
    for i,c in enumerate([cream,blue,ice]):disk(.071,.41+i*.027,1.113,.242-.046*i,.053,c)
    for s in [-1,1]:side(-.879,s*.21,1.114,.154,.225,brass)

def dinerpatio():
    post(0,0,.569,.071,1.075,silver)
    post(0,0,.056,.366,.093,navy)
    post(0,0,1.088,.571,.125,cream)
    for s in [-1,1]:
        x=1.006*s
        post(x,0,.404,.073,.782,silver)
        post(x,0,.749,.356,.196,coral)
        post(x,0,.058,.301,.108,navy)
        post(.2*s,0,1.329,.127,.363,teal)
        post(.2*s,0,1.511,.139,.044,sand)
        beam((.2*s,0,1.521),(.278*s,0,1.783),.022,coral)

def terrace():
    dinerpatio()
    post(0,-.371,1.684,.041,3.344,wood)
    for i in range(12):
        pts=[pos(0,-.371,3.844)]
        for j in [i,i+1]:
            u=cos(j*pi/6)*1.642
            v=sin(j*pi/6)*1.642-.371
            pts.extend([pos(u,v,3.201),pos(u,v,3.037)])
        mesh=bpy.data.meshes.new('Canvas')
        mesh.from_pydata(pts,[],[(0,1,3),(1,2,4,3)])
        ob=bpy.data.objects.new('Parasol',mesh)
        bpy.context.scene.collection.objects.link(ob)
        paint(ob,teal if i%2 else sand)
    orb(0,-.371,3.887,.115,.245,brass)

def blooms():
    for i,(x,y) in enumerate([(-.674,.104),(0,-.087),(.698,.1)]):
        post(x,y,.374,.322,.739,green if i%2 else iron)
        hoop(x,y,.709,.32,silver)
        for j,(u,v) in enumerate(radial(7)):
            z=1.218+.142*(j%3)+.223*(i%2)
            beam((x,y,.695),(x+u*.283,y+v*.277,z),.033,leaf)
            orb(x+.277*u,y+.262*v,z,.136,.327,[rose,red,mustard][i])
        flowers(x,y,1.091+.215*(i%2))

def mooring():
    for x in [-1.147,1.147]:
        post(x,0,.599,.227,1.198,wood)
        for z in [.269,.887,1.199]:post(x,0,z,.248,.118,iron)
    for z in [.591,1.063]:cord([(-1.138,0,z),(0,0,z-.32),(1.138,0,z)],sand,.061)
    ring(-1.144,.233,.744,.398,coral,.129)
    for x,z in [(0,.46),(0,-.46),(-.39,0),(.39,0)]:
        box(-1.144+x,.235,.744+z,.261,.266,.221,cream,.049)

def tackle():
    box(-.352,0,.326,.969,.817,.631,'387fbd',.069)
    box(-.352,0,.692,1.016,.85,.146,sand,.044)
    box(-.352,.434,.528,.282,.061,.194,silver)
    post(.52,0,.321,.333,.641,iron)
    for k in [-1,1]:
        x=.529+k*.527
        z=2.741+k*.251
        beam((.501,0,.279),(x,0,z),.036,wood)
        beam((x,0,z),(x,.064,z-.673),.012,trim)
        orb(x,.064,z-.663,.084,.211,red)
        disk(.502+k*.153,.051,.929,.124,.15,brass)
    hoop(.52,0,.658,.337,silver)

def ducks():
    for i,(x,y) in enumerate([(-.572,-.23),(.263,.205),(.817,-.391)]):
        r=.368 if i==0 else .199
        orb(x,y,.782*r,r,1.422*r,cream if i==0 else mustard,.719)
        orb(x+.578*r,y,1.581*r,.536*r,1.211*r,'1d614f' if i==0 else mustard)
        orb(x+1.114*r,y,1.494*r,.269*r,.284*r,'fa892a')
        orb(x+.766*r,y+.463*r,1.723*r,.087*r,.18*r,ink)
        orb(x-.266*r,y+.594*r,.796*r,.539*r,.69*r,oak if i==0 else 'ffa425',.35)

def rushes():
    for i,(u,v) in enumerate(radial(9)):
        x,y=.421*u,.391*v
        z=.916+i%4*.19
        beam((x*.459,y*.552,0),(x,y,z),.031,leaf)
        orb(x,y,z,.083,.443,wood)
        crown(x*.675,y*.692,.378,.111,.814,'77aa53',i)
    for i in range(4):crown(i*.299-.427,.273,.101,.197,.289,iron,i)

def icecream():
    for x in [-.816,.816]:
        disk(x,.457,.421,.355,.153,navy)
        disk(x,.548,.421,.251,.043,sand)
        disk(x,.588,.421,.119,.042,teal)
        post(x,-.359,.341,.061,.623,iron)
    box(0,0,1.028,2.094,1.076,1.037,'eb6783',.129)
    box(0,0,1.56,2.196,1.137,.144,cream,.04)
    sign('ICES',0,.55,1.049,.421,ivory)
    for x in [-.856,.856]:
        post(x,-.423,2.162,.045,1.322,brass)
        for y in [-.079,.273]:post(x,y,1.831,.104,.419,oak)
    for i in range(9):
        color=sand if i%2 else 'ff6684'
        x=(i-4)*.271
        box(x,0,2.818,.278,1.283,.193,color,.034)
        disk(x,.622,2.752,.136,.066,color)
    for i,c in enumerate(['76decd',cream,rose]):
        orb((i-1)*.39,0,3.006+.183*(i%2),.269,.562,c)

def ballrack():
    for x in [-.848,.848]:
        for y in [-.333,.333]:
            post(x,y,.779,.039,1.559,silver)
            disk(x,y,.108,.093,.079,navy)
        box(x,0,1.563,.102,.742,.081,silver)
    for j in range(2):
        for y in [-.317,.317]:box(0,y,.441+.69*j,1.722,.078,.101,iron)
        for i in range(3):
            x=(i-1)*.561
            z=.548+.69*j
            orb(x,0,z,.268,.619,'df6029')
            ring(x,0,z,.268,ink,.013)
            hoop(x,0,z,.269,ink,.012)
            for u in [-1,1]:cord([(x,0,z-.309),(x+.141*u,.229,z),(x,0,z+.309)],ink,.013)


# Ground width, depth and height. The last value, if present, is the span
# needed by the overhanging canopy, shade or lamp arms in the projection.
specs={
    'coupe':[4.28,2.23,2.13],'wagon':[4.6,2.23,2.75],'pickup':[4.6,2.23,2.35],
    'taxi':[4.28,2.23,2.56],'cabrio':[4.28,2.23,2.07],
    'scooter':[2.25,1.16,2.19],'bike':[2.54,.74,1.63],
    'sakura':[1.8,1.8,5.88,5.37],'maple':[1.8,1.8,5.88,5.37],'linden':[1.8,1.8,5.88,5.37],
    'topiary':[.91,.91,2.81,1.94],'planter':[2.23,.82,1.01],'rosebench':[4.14,.92,1.4],
    'picnic':[2.76,2.53,1.73],'streetlight':[.72,.72,5.45,2.84],
    'hydrant':[.77,.77,1.44],'news':[1.05,.84,1.84],'mailbox':[.81,.98,2.18],
    'binbox':[.97,.97,1.71],'streetname':[.48,.48,4.07,2.4],
    'poster':[1.25,.8,2.36],'records':[1.25,.8,1.74],'pizzaoffer':[1.25,.8,1.74],
    'fresh':[1.25,.8,1.74],'bookcart':[1.7,.74,1.81],'rocket':[2.16,.98,1.92],
    'dinerpatio':[2.75,1.16,1.84],'terrace':[2.75,1.58,4.04,5.75],'blooms':[2.2,1.04,1.94],
    'mooring':[3.35,.76,1.43],'tackle':[1.94,.86,3.03],'ducks':[1.99,1.05,.88],
    'rushes':[1.33,1.06,1.74],'icecream':[2.48,1.41,3.55],'ballrack':[1.84,.84,1.66],
    'sedan':[2.23,4.28,2.13],'surfwagon':[2.23,4.6,2.75]
}
def build(key):
    start('Street - '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=9
    sc.cycles.max_bounces=3
    colors={'coupe':coral,'wagon':teal,'pickup':'357ed1','taxi':mustard,'cabrio':'33b892',
            'sedan':'6b79d9','surfwagon':'f0743a'}
    if key in colors:
        car({'sedan':'coupe','surfwagon':'wagon'}.get(key,key),colors[key])
        if key in ['sedan','surfwagon']:
            turn=Matrix.Rotation(pi/2 if key=='sedan' else -pi/2,4,'Z')
            for ob in sc.objects:ob.matrix_world=turn @ ob.matrix_basis
    elif key in ['sakura','maple','linden']:tree(key)
    elif key in ['poster','records','pizzaoffer','fresh']:board(key)
    else:globals()[key]()
    w,d,z,*extra=specs[key]
    span=extra[0] if extra else w+d
    light(-2,3,6,338,'ffdead',5,True)
    light(4,0,5,317,'bfd8ff',5,True)
    light(-4,-2,6,377,'debcff',5,True)
    camera(sc,key,span+.64,z+span/sqrt(3)+.64,z/2)
    sc.render.filepath='//../isometric-assets/town/'+key
    sc['street']=key
    return sc

def render(sc):
    sc.render.filepath=str(out/sc['street'])
    bpy.ops.render.render(scene=sc.name,write_still=True)
    print('Rendered',sc['street'],flush=True)

def package():
    tmp=here.parent/'.preview-tools'/'street-library.blend'
    tmp.parent.mkdir(exist_ok=True)
    shutil.copyfile(library,tmp)
    with bpy.data.libraries.load(str(tmp),link=False) as (src,dst):
        dst.scenes=[name for name in src.scenes if name.startswith('Street - ')]
    by_key={s['street']:s for s in dst.scenes}
    assert by_key.keys()==specs.keys()
    start('Pocket Town - Streets')
    sc=bpy.context.scene
    sc.cycles.samples=10
    sc.cycles.max_bounces=3
    rows=['coupe wagon pickup taxi cabrio','sedan surfwagon sakura linden maple streetlight',
          'rosebench picnic planter topiary terrace dinerpatio','scooter bike hydrant news mailbox binbox streetname',
          'records poster bookcart rocket pizzaoffer fresh blooms','mooring tackle ducks rushes icecream ballrack']
    assert set(' '.join(rows).split())==set(specs)
    for row,keys in enumerate(rows):
        keys=keys.split()
        for i,k in enumerate(keys):
            group=bpy.data.collections.new(k.title()+' assembly')
            for ob in by_key[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:group.objects.link(ob)
            inst=bpy.data.objects.new(k.title(),None)
            sc.collection.objects.link(inst)
            inst.instance_type='COLLECTION'
            inst.instance_collection=group
            across=(i-(len(keys)-1)/2)*43/len(keys)
            depth=[-28,-14,-1,10,20,30][row]
            x,y=(depth+across)/2,(depth-across)/2
            inst.location=pos(x,y,0)
            w,d=specs[k][:2]
            box(x,y,-.176,w+.344,d+.344,.27,'154b69',.045)
            box(x,y,-.061,w+.293,d+.293,.092,'8b9cba',.042)
    box(0,0,-.542,67,67,.447,'161c33')
    light(-4,5,17,4270,'ffdaca',14,True)
    light(6,-6,13,3970,'94ceff',13,True)
    light(-6,-4,11,2720,'d8a3ff',12,True)
    for mat in bpy.data.materials:
        if not mat.node_tree:continue
        node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if node:mat.diffuse_color=node.inputs['Base Color'].default_value
    camera(sc,'Outdoor collection',46,42,1.38)
    sc.render.resolution_x,sc.render.resolution_y=2070,1890
    sc.render.image_settings.file_format='PNG'
    sc.render.filepath='//Street-Furniture.png'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=8
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True)
    sc.render.filepath=str(here/'Street-Furniture.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'package' in args:
    package()
elif 'render' in args:
    for sc in list(bpy.data.scenes):
        if sc.get('street') in specs and (len(args)==1 or sc['street'] in args):render(sc)
elif 'all' in args or 'model' in args:
    scenes=[build(key) for key in specs]
    bpy.data.libraries.write(str(library),set(scenes),fake_user=True,compress=True)
    print('Built',len(scenes),'models with',sum(len(s.objects)-4 for s in scenes),'components')
    if 'all' in args:
        for sc in scenes:render(sc)
