"""House for Pocket Arcade. Run blender -b --factory-startup -P art/build_house.py -- all
Coordinates are shared by the walk mesh and cameras. In each room the front
edge is y=0. Both main-floor flights share a landing and run toward -y.
"""
from math import sin,cos,pi,sqrt
from pathlib import Path
import json, runpy, sys
import bpy
from mathutils import Vector

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'house'
out.mkdir(exist_ok=True)
lib=runpy.run_path(str(here/'build_venues.py'),init_globals={'targets':['model']})
start,pos,box,sign,light,roundpart,orb,cord,post,disk,beam,lamp,ring=(
    lib[k] for k in 'start pos box sign light roundpart orb cord post disk beam lamp ring'.split())
ink,blue,steel,brick,wood,cream,mint,pink,gold,ice,red,bulb=(
    lib[k] for k in 'ink blue steel brick wood cream mint pink gold ice red bulb'.split())
# Rear walls, trim, floor, woven accents and practical lights.
rooms={
 'family':('2c615d','613837','b26f4b','a63941',gold,'CARTRIDGE   CLUB'),
 'import':('303868','1c2145','805548','195787',ice,'IMPORT   LOUNGE'),
 'loft':('954c56','522d49','ba714d','2a6472',pink,'THE   LOFT'),
 'study':('395872','482e32','7f4934','1d5146',gold,'COMPUTER   STUDY'),
 'coin':('292442','121735','312b53','522d69',pink,'COIN - OP   DEN'),
 'lab':('204357','152339','303f55','23515f',mint,'RETRO   LAB'),
 'home':('386566','573436','aa6546','873844',gold,'GAME   HOUSE'),
 'upper':('a55a5c','633743','b86945','684056',pink,'UPSTAIRS'),
 'basement':('332b52','19192d','39324e','342954',mint,'BASEMENT')
}
halls=('home','upper','basement')
def panel(x,y,z,w,h,a,b):
    box(x,y,z,w,.137,h,a,.048)
    box(x,y+.077,z,w-.134,.054,h-.134,b,.041)

def window(x,roundtop=False):
    panel(x,-10.245,3.35,2.32,2.776,trim,ink)
    for j,c in enumerate(['ff8d59','f27371','bc6289','894f87','674582','4c407a','3e4573','283365']):
        box(x,-10.12,2.22+.321*j,2.061,.038,.333,c+':.8')
    disk(x+.45,-10.081,3.8,.246,.067,bulb)
    for j in range(9):
        h=.24+(j*7%5)*.168
        u=x+.225*(j-4)
        box(u,-10.038,2.076+h/2,.231,.047,h,'242548')
        box(u,-10.011,1.913+h,.061,.019,.072,bulb)
    box(x,-9.951,3.36,.083,.109,2.654,wood)
    box(x,-9.954,3.729,2.204,.09,.072,wood)
    box(x,-9.97,1.949,2.582,.483,.126,trim)
    for s in (-1,1):
        for j in range(3):
            post(x+s*(.953+j*.097),-9.963,3.31,.093,2.92,rug if j%2 else trim)
        box(x+s*1.047,-9.892,2.819,.389,.098,.084,cream)
    box(x,-9.994,4.808,2.648,.164,.102,cream)

def collection(x):
    panel(x,-10.186,3.423,2.32,2.59,trim,'271c31')
    for j in range(3):
        z=2.302+j*.761
        box(x,-9.901,z,2.321,.573,.097,wood)
        for i in range(10):
            u=x+(i-4.5)*.206
            c=lib['swatches'][(2*i+j*5)%7]
            box(u,-9.936,z+.353,.175,.347,.611,c)
            box(u,-9.757,z+.459,.138,.036,.086,cream)

def art(x,variant):
    panel(x,-10.142,3.7,1.914,2.175,cream,ink)
    if variant%2:
        disk(x,-9.996,3.854,.614,.076,glow)
        for i in range(5):box(x,-9.923,3.138+.133*i,1.436,.067,.058,ink)
    else:
        box(x,-10.006,3.456,1.355,.108,.423,blue)
        for side in [-1,1]:
            box(x+side*.309,-9.916,3.65,.404,.094,.592,'e34958' if side<0 else '359799')
        disk(x,-9.881,3.986,.232,.044,glow)
        box(x,-9.856,3.507,1.25,.093,.062,glow)
    box(x,-9.86,2.947,1.107,.065,.035,cream)

def carpet(w,cy):
    for i,col in enumerate([trim,cream,rug]):
        box(0,cy,.022+.012*i,w-i*.187,5.474-i*.172,.025,col,.025)
    for side in [-1,1]:
        for j in range(2):
            box(0,cy+side*(2.33-j*.104),.068,w-.704,.041,.013,cream if not j else trim)
        for j in range(12):
            u=(j-5.5)*(w-1.244)/12
            box(u,cy+side*1.97,.069,.19,.19,.012,'e3a463').rotation_euler.z=pi/4
    for i in range(5):
        box(0,cy,.076+i*.01,2.499-i*.381,2.499-i*.381,.012,
            [trim,cream,rug,trim,cream][i]).rotation_euler.z=pi/4

def interior(key):
    global trim,rug,glow
    wall,trim,boards,rug,glow,title=rooms[key]
    hall=key in halls
    w=9 if hall else 12.6
    dark=key in ['coin','lab','basement']
    # The runtime masks each well against the finished floor at its exact lip.
    for j in range(25):
        y=-10.5+(j+.5)*.42
        a,b=-w/2,w/2
        box((a+b)/2,y,-.137,b-a,.424,.254,trim,.007)
        divider=-w/2+1.489*(j%3)
        points=[a]+[divider+i*4.467 for i in range(4) if a+.113<divider+i*4.467<b-.113]+[b]
        for k in range(len(points)-1):
            left,right=points[k:k+2]
            box((left+right)/2,y,-.024,right-left-.012,.404,.049,boards,.006)
    for z,h,d,c in [(2.639,5.287,.188,wall),(.791,1.581,.241,trim),(.182,.259,.31,wood),
                    (1.548,.122,.361,wood),(1.626,.043,.36,cream),(5.219,.188,.312,trim),(5.081,.066,.262,glow)]:
        box(0,-10.47,z,w,d,h,c)
    for i in range(int(w/.452)):box(-w/2+.223+i*.452,-10.325,.889,.041,.059,1.126,wood)
    if dark:
        for j in range(7):
            for i in range(int(w/.746)):
                x=-w/2+.379+.74*i+.237*(j%2)
                if x+.35<w/2:box(x,-10.369,1.96+.455*j,.711,.039,.432,wall if (i+j)%3 else trim,.013)
        for z in [4.875,4.633]:beam((-w/2,-10.123,z),(w/2,-10.123,z),.073,steel)
    if hall:
        # A clear cross aisle joins the two wings.
        box(0,-5.25,.019,w,1.948,.034,trim)
        box(0,-5.25,.039,w,1.832,.023,rug)
        for j in (-1,1):box(0,-5.25+j*.772,.064,w,.044,.029,cream)
        if key=='home':
            window(-2.502)
            box(0,-2.32,.022,1.834,4.422,.044,rug)
            for s in [-1,1]:box(s*.782,-2.31,.04,.043,4.34,.029,cream)
        if key=='upper':
            window(2.579);collection(-2.559)
        if key=='basement':
            art(2.689,1);art(1.144,0)
        panel(0,-10.239,4.025,2.764,1.335,trim,ink)
        sign(title,0,-10.11,4.244,.302,glow)
        sign({'home':'1 F','upper':'2 F','basement':'B 1'}[key],0,-10.112,3.753,.447,cream)
    else:
        carpet(10.337,-4.92)
        if key in ('family','loft'):
            for s in [-1,1]:window(s*4.304)
        elif key=='study':
            for s in [-1,1]:collection(s*4.391)
        elif key=='import':
            for s in [-1,1]:
                art(s*4.253,1)
                for j in range(3):box(s*(5.642+j*.155),-10.279,3.43,.065,.093,2.977,glow)
        else:
            for s in [-1,1]:
                art(s*4.182,0 if key=='coin' else 1)
                for j in range(3):
                    x=s*(5.631+j*.182)
                    beam((x,-10.164,1.97),(x,-10.164,4.258),.04,glow if j%2 else pink)
        panel(0,-10.168,4.111,5.288,1.188,trim,ink)
        sign(title,0,-10.028,4.15,min(.521,8.03/len(title)),glow)
        for signum in (-1,1):
            for j in range(5):disk(signum*(1.756+j*.167),-9.992,3.665,.046,.042,bulb)
        for i in range(3):
            x=(i-1)*4.021
            box(x,-8.756,.031,3.69,2.471,.067,trim,.061)
            box(x,-7.53,.057,3.373,.051,.048,glow)
            lamp(x,-9.612,2.234,'ff9062' if not dark else '6c75ff',82)
        if key in ('loft','coin'):
            for i in range(27):
                x=(i-13)*.439
                y=-9.832
                z=4.954-.251*abs(sin(i*.357))
                orb(x,y,z,.068,.167,[pink,bulb,mint][i%3])
    lamp(0,-9.457,4.071,'ffba77' if not dark else '6f8bff',64)


# Coordinates match ArcadeHouse. A separate foreground guard lets the players
# walk behind the railing while the sill and the far rail stay behind them.
steps,tread,riser=6,.48,.24
run,rise=steps*tread,steps*riser
lip=run+.42
walnut,oak,runner,binding='542d32','b2714a','a1354e','ffc26d'

def newel(x,y,z):
    box(x,y,z+.445,.166,.172,1.068,walnut,.019)
    box(x,y,z+.113,.222,.217,.182,oak,.017)
    box(x,y,z+.923,.209,.206,.061,binding,.008)
    box(x,y,z+.986,.236,.23,.072,cream)
    orb(x,y,z+1.12,.107,.218,bulb)

def stairhall():
    """An oak landing with a short side entry. Origin is the turn in the runner."""
    trim, boards, runner = '50323a', 'ac684b', '26626a'
    def deck(x,y,w,h,rows):
        box(x,y,-.145,w,h,.26,trim,.012)
        for j in range(rows):
            a=x-w/2
            seam=a+w*(.28+.22*(j%3))
            for lo,hi in [(a,seam),(seam,a+w)]:
                box((lo+hi)/2,y-h/2+(j+.5)*h/rows,-.022,hi-lo-.014,h/rows-.015,.047,boards,.006)
    deck(0,0,7.5,10.5,25)
    deck(-5.05,-2.6,2.6,7.8,19)
    # The runner turns from the foyer into the open space between the flights.
    for j,(w,c) in enumerate([(1.94,trim),(1.81,cream),(1.74,runner)]):
        z=.013+j*.013
        box(-5.05,-3.25,z,w,6.5,.013,c)
        box(-1.05+w/4,-w/4,z,8-w/2,w/2,.013,c)
        box(-1.05-w/4,w/4,z,8+w/2,w/2,.013,c)
    for i in range(10):
        box(-5.05,-6.11+i*.526,.06,.091,.091,.016,cream).rotation_euler.z=pi/4
    for s in [-1,1]:
        for j in range(4):
            box(-3.18+j*1.79,.633*s,.061,.126,.126,.017,cream).rotation_euler.z=pi/4
    # Low wainscoting preserves the view back across the console rooms.
    def rail(x,y,w,d,h):
        for z,t,c in [(h/2,h,'303247'),(.093,.154,trim),(h,.127,wood),(h+.079,.036,cream)]:
            box(x,y,z,w,d,t,c,.014)
        for i in range(1+round(max(w,d)/1.32)):
            k=i/round(max(w,d)/1.32)-.5
            a=x+(w-.19)*k if w>d else x
            b=y if w>d else y+(d-.19)*k
            box(a,b,h*.5,.195,.195,h+.23,trim,.025)
            box(a,b,h+.153,.222,.222,.071,cream,.018)
    rail(0,-5.2,7.5,.12,1.27)
    rail(-6.29,-2.6,.12,7.8,.63)
    rail(-3.75,-3.9,.12,5.2,.57)
    rail(-3.69,3.275,.12,3.95,.96)
    for s in [-1,1]:
        x=3.54*s
        post(x,-5.1,1.51,.106,.488,trim)
        orb(x,-5.1,1.839,.158,.29,bulb)
        lamp(x,-4.76,1.86,'ffac67',24)

def stairs():
    for i in range(steps):
        y,z=-(i+.5)*tread,riser*(i+1)
        box(0,y,(z-.055)/2,2.473,tread-.005,z-.055,walnut,.017)
        box(0,y,z-.034,2.487,tread+.026,.068,oak,.018)
        box(0,y,z+.008,1.479,tread,.022,runner)
        box(0,y+tread/2,z-.104,1.479,.042,.199,'812e44')
        for s in (-1,1):
            box(s*.676,y,z+.027,.052,tread,.016,binding)
            box(s*.902,y+tread/2+.018,z-.039,.233,.033,.029,bulb)
    for s in (-1,1):
        x=s*1.191
        for z,r,c in [(.94,.083,'754139'),(1.006,.031,gold)]:
            beam((x,-.13,z+riser),(x,-run+.13,z+rise),r,c)
        for i in range(steps):
            y,z=-.13-i*(run-.26)/(steps-1),riser*(i+1)
            if i in (0,steps-1):newel(x,y,z)
            else:post(x,y,z+.448,.039,.95,'805047')
    lamp(0,-run/2,2.555,'ffb261',39)

def well():
    box(0,lip/2,-rise-.4,2.62,lip+.32,.14,'160e21')
    box(0,-.05,-.9,2.42,.125,1.83,walnut)
    # The runner, brass edges and wall panels darken down into the flight.
    for i in range(steps):
        y,z=(i+.5)*tread,-riser*(i+1)
        carpet=['a1354e','902d49','772442','521c38','371533','210f22'][i]
        board=['b2714a','945544','734040','583242','392133','1a1529'][i]
        edge=['ffc26d','e79a50','c07945','985342','763c33','4b2d32'][i]
        box(0,y,z-.136,2.25,tread+.002,.269,'32172b',.004)
        box(0,y,z-.032,2.24,tread,.064,board,.012)
        box(0,y,z+.007,1.493,tread,.019,carpet,.004)
        box(0,y+tread/2-.024,z+.022,1.474,.043,.013,carpet,.003)
        box(0,y+tread/2,z-.118,1.48,.028,.226,carpet,.005)
        for s in (-1,1):
            box(s*.676,y,z+.027,.051,tread,.013,edge,.004)
            box(s*.892,y+tread/2-.035,z+.015,.222,.036,.018,'ffb865:'+str(2.8*.54**i),.003)
    for s in (-1,1):
        x=s*1.152
        box(x,lip/2,-.96,.104,lip+.04,1.955,'331c2b',.003)
        for j in range(5):
            y=(j+.5)*lip/5
            box(x-s*.056,y,-.9,.022,lip/5-.031,1.78,'673635',.006)
            box(x-s*.073,y,-.193,.017,lip/5-.034,.054,'a46243',.004)
        for z,r,c in [(.306,.058,walnut),(.371,.024,'ffba5f:1.6')]:
            beam((s*.979,.03,z),(s*.979,run,z-rise),r,c)
        for i in range(3):
            y=.127+1.204*i
            beam((x,y,.29-y*.5),(s*.98,y,.29-y*.5),.032,binding)
    lamp(-.66,.45,.214,'ffb769',14)

def balustrade(x):
    box(x,lip/2,.048,.23,lip+.148,.104,walnut,.012)
    box(x,lip/2,.118,.224,lip+.13,.056,oak,.007)
    for y in (.03,lip-.026):newel(x,y,0)
    for i in range(1,6):
        post(x,lip*i/6,.522,.034,.833,walnut)
        post(x,lip*i/6,.744,.049,.082,binding)
    beam((x,.05,.896),(x,lip-.03,.896),.081,oak)
    beam((x,.05,.97),(x,lip-.03,.97),.022,'ffbd76:1.2')

def sill():
    balustrade(-1.191)
    box(0,-.042,.021,2.221,.136,.054,oak,.005)
    box(0,-.041,.053,1.48,.132,.015,runner,.004)
    box(0,-.011,.066,1.47,.034,.012,binding,.004)

def end_rail():
    box(0,lip,.041,2.366,.194,.094,walnut,.01)
    box(0,lip,.106,2.364,.19,.051,oak,.009)
    for i in range(-1,2):post(i*.605,lip,.522,.033,.83,walnut)
    beam((-1.18,lip,.896),(1.18,lip,.896),.079,oak)
    beam((-1.18,lip,.97),(1.18,lip,.97),.022,'ffbd76:1.2')

def guard():
    balustrade(1.191)
    end_rail()

def pairedwell():
    well()
    box(0,lip+.024,-.9,2.351,.092,1.829,walnut)
    for i in range(-2,3):
        box(i*.412,lip-.031,-.85,.381,.04,1.534,'6b3840')
        box(i*.412,lip-.054,-.235,.381,.022,.048,binding)
    lamp(0,lip-.314,-.482,'ff9642',12)

def pairedsill():
    sill()
    end_rail()

def pairedguard():balustrade(1.191)

# Main-floor descents and basement climbs point the opposite way from
# their upper-floor counterparts. Reverse the geometry before lighting it
# and keep the fixed isometric camera, including the true below-floor depth.
def reverse_run(sc):
    for obj in sc.objects:
        obj.location.y*=-1
        obj.scale.y*=-1

def wallpiece(depth,height,color):
    box(0,0,height/2,.164,depth,height,color,.026)
    for z,h,c in [(.111,.222,wood),(height-.091,.178,'693d33'),(height,.033,cream)]:
        box(0,0,z,.237,depth+.017,h,c)
    for i in range(8):box(.087,depth*(i-3.5)/8,height/2,.043,.036,height-.242,'594046')
    for s in (-1,1):box(0,s*(depth/2-.073),height/2,.224,.139,height,'633832')
    if height>2:
        for j in range(3):
            y=(j-1)*1.068
            box(.153,y,2.31,.121,.986,1.383,'4c2930')
            box(.226,y,2.31,.04,.887,1.254,['335685','712843','308589'][j])
            disk(.271,y,2.514,.314,.058,[ice,gold,pink][j]).rotation_euler.z=pi/2
            for i in range(6):box(.287,y-.367+i*.144,2.015+.064*sin(i*2),.055,.128,.293+.146*sin(i*2),ink)
            box(.289,y,1.814,.051,.721,.055,cream)

def backwall():wallpiece(4,3.85,'374358')
def lowwall():wallpiece(4,1.233,'445069')
def arch():
    for signum in [-1,1]:
        y=signum*1.256
        box(0,y,1.724,.301,.19,3.447,'633b3a',.031)
        box(0,y,.263,.385,.28,.498,'3a2831',.037)
        box(0,y,3.236,.399,.319,.164,cream)
        box(.163,y,1.787,.043,.061,2.638,gold)
    box(0,0,3.517,.31,2.825,.363,'744039',.049)
    box(.12,0,3.586,.12,2.647,.132,'efba74',.019)
    box(0,0,3.768,.402,2.954,.167,'432b35',.048)
    beam((0,-1.162,2.872),(0,-.64,3.377),.074,'633b3a')
    beam((0,1.162,2.872),(0,.64,3.377),.074,'633b3a')
    for j in range(7):orb(.127,(j-3)*.323,3.326,.064,.146,bulb)

def bed():
    box(0,0,.371,4.142,2.371,.715,wood,.084)
    box(-1.993,0,.899,.167,2.566,1.784,'712d41',.088)
    box(0,0,.811,4.014,2.268,.442,cream,.166)
    box(.654,0,.942,2.867,2.341,.463,'326c92',.162)
    for s in [-1,1]:
        box(-1.434,s*.537,1.186,.895,.972,.357,'ffdaaf',.169)
    box(-.596,0,1.131,.396,2.273,.202,'89cfc4',.077)
    for i in range(3):
        box(1.036+i*.211,0,1.179,.091,2.293,.026,'f8c586',.007)
        box(1.036+i*.211,1.173,.927,.091,.016,.271,'f8c586',.007)
    for j in [-1,0,1]:
        box(.297,j*.715,1.182,.261,.261,.017,'ffdb85').rotation_euler.z=pi/4

def pool():
    for s in [-1,1]:
        for v in [-1,1]:box(1.727*s,.712*v,.601,.381,.319,1.196,wood,.061)
    box(0,0,1.15,4.177,2.149,.542,'693736',.112)
    box(0,0,1.401,3.972,1.922,.099,'15765b',.037)
    for s in [-1,1]:
        box(s*2.017,0,1.475,.168,2.112,.173,wood,.054)
        box(0,s*1.009,1.475,4.127,.168,.173,wood,.054)
        for i in [-1,0,1]:post(i*1.886,s*.925,1.573,.141,.042,ink)
    for i in range(3):
        for j in range(i+1):
            orb(.591+i*.204,(j-.5*i)*.22,1.569,.103,.213,[red,'ffde4f','ee6633',ink,blue,'dd7ae4'][i*(i+1)//2+j])
    orb(-.921,.18,1.574,.101,.223,cream)
    beam((-1.768,-.672,1.557),(1.389,-.815,1.572),.038,'f9c789')

def desk():
    for x in [-1.467,1.467]:box(x,0,.681,.436,1.346,1.35,'503439')
    box(0,0,1.393,3.543,1.569,.176,wood,.052)
    for j in range(3):box(-1.472,.681,.29+j*.396,.307,.101,.062,cream)
    box(.063,-.224,1.554,1.096,.651,.155,steel)
    box(.063,-.315,2.102,.137,.191,.983,steel)
    panel(.063,-.338,2.422,2.066,1.327,ink,'284c66')
    for j in range(6):box(-.265,-.211,2.852-j*.178,.589+.49*sin(j),.029,.062,mint if j%2 else pink)
    box(0,.44,1.542,1.611,.432,.082,ink)
    for i in range(11):
        for j in range(3):box((i-5)*.136,.3+.13*j,1.598,.116,.102,.042,steel)
    for x in [-1.341,1.372]:
        box(x,-.239,1.91,.381,.421,.836,ink,.04)
        for j in [-1,1]:disk(x,-.026,1.912+j*.174,.106,.056,ice)
    lamp(.516,.331,2.133,'2efff1',36)

def shelf():
    box(0,0,.866,3.536,.857,1.728,'50343a',.066)
    for j in range(2):
        z=.122+.793*j
        box(0,.437,z+.336,3.237,.105,.69,ink)
        for i in range(16):
            x=(i-7.5)*.196
            box(x,.496,z+.328,.174,.108,.592,lib['swatches'][(i+j*3)%7])
            box(x,.558,z+.459,.146,.02,.053,cream)
    for s in [-1,1]:
        post(s*1.317,0,1.851,.276,.252,wood)
        orb(s*1.317,0,2.112,.269,.452,'57955e')
        orb(s*1.317,.14,2.237,.143,.278,'f18d46')
    box(0,0,2.022,1.283,.587,.596,'824132',.069)
    disk(-.288,.319,2.008,.223,.044,ink)
    box(.266,.312,2.103,.471,.064,.117,bulb)
    for x in [.111,.412]:disk(x,.313,1.917,.063,.062,cream)

models={k:(21 if k in halls else 24.5,19 if k in halls else 20,(0,-5.25,2.42),64) for k in rooms}
models.update({
 'stairhall':(24,17,(-1.2,-.6,.52),68),
 'returnup':(6.6,7.2,(0,run/2,1.28),100),
 'pairedwell':(7,7,(0,-lip/2,-.85),100),
 'pairedsill':(7,6,(0,-lip/2,.5),100),
 'pairedguard':(7,6,(0,-lip/2,.5),100),
 'stairs':(6.6,7.2,(0,-run/2,1.28),100),
 'well':(7,7,(0,lip/2,-.85),100),
 'sill':(7,6,(0,lip/2,.5),100),
 'guard':(7,6,(0,lip/2,.5),100),
 'backwall':(5.4,7.2,(0,0,1.89),79),
 'lowwall':(5.2,5.2,(0,0,.609),76),
 'arch':(4.4,6.5,(0,0,1.9),84),
 'bed':(7.5,6.4,(0,0,.777),81),
 'pool':(7.5,6.4,(0,0,.841),81),
 'desk':(6.3,6.8,(0,0,1.437),81),
 'shelf':(5.9,5.55,(0,0,1.112),82)
})
built={}
def build(key):
    start('House • '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=7
    sc.cycles.max_bounces=3
    w,h,center,density=models[key]
    if key in rooms:interior(key)
    elif key=='returnup':
        stairs()
        for i in range(steps):
            box(0,-(i+1)*tread+.042,riser*(i+1)+.023,1.33,.052,.014,'ee995f',.004)
    else:globals()[key]()
    if key.startswith('paired') or key=='returnup':reverse_run(sc)
    dim=key in ['coin','lab','basement']
    light(1,-5,9,575 if dim else 1034,'cacbff' if dim else 'ffeddb',8,True)
    light(6,4,6,822,'b6bdff',8,True)
    light(-6,-3,6,600,'ff8dbc' if dim else 'ffd097',6,True)
    cam=bpy.data.cameras.new('Orthographic')
    cam.type='ORTHO'
    cam.ortho_scale=max(w,h)/sqrt(2)
    sc.camera=bpy.data.objects.new('Camera',cam)
    sc.collection.objects.link(sc.camera)
    axis=Vector((1,-1,1))
    sc.camera.location=pos(*center)+axis*42
    sc.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    sc.render.resolution_x=int(w*density)
    sc.render.resolution_y=int(h*density)
    sc.render.filepath=str(out/key)
    built[key]=(sc,center)
    return sc

def render(key):
    bpy.ops.render.render(write_still=True,scene=built[key][0].name)

def manifest():
    data={}
    for k,(w,h,(x,y,z),d) in models.items():
        data[k]=[w,h,round(w/2-x+y,4),round(h/2-(x+y)/sqrt(3)+z,4)]
    (out/'manifest.js').write_text('// Width, height and anchor offsets in projected units.\nwindow.HOUSE_SPRITES='+json.dumps(data,indent=1)+';\n',encoding='utf8')

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
for key in models:
    if 'all' in args or key in args:
        build(key)
        if 'model' not in args:render(key)
if 'all' in args or 'manifest' in args:manifest()
