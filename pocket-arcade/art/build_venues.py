"""Local Blender scenes for the eleven walkable businesses and landmarks.
blender -b --factory-startup -P art/build_venues.py -- all
"""
from pathlib import Path
from math import pi, sin, cos, sqrt
from random import Random
import runpy, sys, bpy
from mathutils import Vector

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'venues'
out.mkdir(exist_ok=True)
lib=runpy.run_path(str(here/'build_town.py'),init_globals={'targets':['model']})
start,pos,box,sign,light,roundpart,orb,cord,post,disk,beam,lamp=(
    lib[k] for k in 'start pos box sign light roundpart orb cord post disk beam lamp'.split())
ink,blue,steel,brick,wood,cream,mint,pink,gold,ice,red,bulb=(
    lib[k] for k in 'ink blue steel brick wood cream mint pink gold ice red bulb'.split())
swatches=['b73852','e07439','398c82','426ca7','a36ca7','f6bd69','6d4469']
# wall, wainscot, console, edge lighting, floor base, wall lettering
rooms={
 'vinyl':('492558','181633','623b79',pink,'452c4d','S I D E    A'),
 'cinema':('532237','230e24','932339',gold,'651d39','R I A L T O'),
 'books':('34534a','593535','8a4839',gold,'855243','N I G H T   O W L   B O O K S'),
 'pizza':('864434','662132','ad3037',gold,'a05e44','M O O N   P I Z Z A'),
 'diner':('4e9ba0','263448','b3213b',mint,'57495b','S T A R   D I N E R'),
 'bakery':('cb8563','803347','cb5671',pink,'b27856','S U G A R   &   S U N'),
 'florist':('32645a','143d43','3e896e',pink,'876447','B L O O M'),
 'cafe':('75493a','392136','5e3435',gold,'755145','H A R B O R   C O F F E E'),
 'bikes':('21576a','162f40','256688',mint,'4c556b','C O A S T   C Y C L E S'),
 'clock':('293553','4f2a30','924832',gold,'623d36','C L O C K   T O W E R'),
 'beacon':('314e71','15344f','ad4141',ice,'735145','L O O K O U T   L I G H T')
}

def ring(x,y,z,r,c,t=.027):
    cord([(x+r*cos(i*pi/18),y,z+1.155*r*sin(i*pi/18)) for i in range(37)],c,t)

def trim(x,y,z,w,h,col,inner):
    box(x,y,z,w,.123,h,col,.038)
    box(x,y+.072,z,w-.125,.043,h-.125,inner,.019)

def shelf(x,n=4):
    box(x,-7.69,2.04,2.05,.41,3.89,edge,.038)
    for s in (-1,1):box(x+.98*s,-7.43,2.04,.073,.506,3.89,wood)
    for i in range(n+1):
        z=.45+3.43*i/n
        box(x,-7.39,z,2.07,.65,.093,wood)
        box(x,-7.065,z,2.07,.023,.041,cream)
    return x

def pot(x,y,z,r,seed):
    post(x,y,z+.62*r,r*.75,r*1.24,'ac5541')
    post(x,y,z+1.26*r,r*.88,.25*r,cream)
    post(x,y,z+1.399*r,r*.81,.07*r,edge)
    for i in range(7):
        a=i*2.38
        xx=x+r*.79*cos(a);yy=y+r*.79*sin(a)
        top=z+r*(2.38+i*.185)
        beam((x,y,z+1.26*r),(xx,yy,top),.025,'317357')
        orb(xx,yy,top-.48*r,r*.371,.94*r,'63a148')
        orb(xx,yy,top,.406*r,.86*r,swatches[(seed+i%3)%7])
        orb(xx,yy+.29*r,top+.08*r,.147*r,.29*r,'ffe373:1.4')

def pendant(x,z):
    post(x,-6.26,(z+4.96)/2,.022,4.96-z,ink)
    orb(x,-6.26,z-.18,.18,.39,bulb)
    for j in range(5):post(x,-6.26,z+.056*j,.352-.052*j,.065,accent if j==0 else edge)
    lamp(x,-6.26,z-.37,'ffaf65',56)

def shell(key):
    # Open front and right edges keep the whole playable floor in view.
    box(0,-4,-.154,10.38,8.38,.276,edge,.071)
    box(0,-4,-.05,10,8,.088,planks)
    if key in ('diner','pizza','bakery'):
        for i in range(10):
            for j in range(8):
                if (i+j)%2==0:box(i-4.5,j-7.5,-.016,.994,.994,.032,'eed4ad')
    elif key in ('vinyl','cinema','bikes'):
        for j in range(9):box(0,-j,.002,10,.017,.014,edge)
        for j in range(11):box(j-5,-4,.002,.014,8,.014,edge)
    else:
        for j in range(17):
            box(0,-j*.5,0,10,.019,.013,edge)
            for i in range(3):box(-4.6+i*3.24+(j%3)*.89,-.25-j*.5,0,.018,.491,.011,edge)
    for j in (0,1):
        box(0,-3.76,.012+j*.011,3.27-j*.176,5.47-j*.158,.018,cream if j==0 else cloth,.04)
    for x in [-1.39,1.39]:
        box(x,-3.73,.036,.036,5.18,.013,cream)
        for j in range(12):
            ob=box(x,-1.369-j*.431,.051,.115,.115,.016,cream)
            ob.rotation_euler.z=pi/4
    for z,h,c in [(2.48,5,wall),(.727,1.449,edge),(.17,.28,wood),(1.41,.157,wood),
                  (1.48,.045,cream),(4.906,.256,edge),(4.807,.056,accent)]:
        box(0,-8.08,z,10.36,.26 if c==wall else .39,h,c,.018)
        box(-5.08,-4,z,.26 if c==wall else .39,8.18,h,c,.018)
    for i in range(15):box(-4.845,-7.74+i*.535,.767,.062,.053,1.12,wood)
    # Windows on the left wall with a sunset and city lights, or theater drapes.
    for i in range(3):
        y=-1.39-i*2.54
        if key=='cinema':
            for j in range(9):post(-4.808,y-.956+j*.24,2.69,.16,4.04,'7e132f' if j%2 else 'b4253f')
            box(-4.61,y,2.3,.11,.34,1.21,bulb)
        else:
            box(-4.887,y,3.04,.183,1.94,2.31,edge)
            for j,c in enumerate(['fb976a','d07b95','946693','5c618d','424e87','334275']):
                box(-4.78,y,2.197+j*.346,.047,1.78,.36,c+':.52')
            for j in range(7):
                u=y-.75+j*.25
                h=.28+(j*3+i)%5*.116
                box(-4.738,u,2.022+h/2,.039,.26,h,ink)
                box(-4.707,u,1.894+h,.025,.079,.117,bulb)
            box(-4.67,y,3.056,.09,.074,2.144,edge)
            box(-4.675,y,3.58,.093,1.789,.063,edge)
            box(-4.727,y,1.849,.43,2.159,.122,wood)
            if key in ('florist','cafe','books'):pot(-4.63,y-.53,1.921,.22,i)
    if key!='cinema':
        for x in [-1.946,1.946]:pendant(x,3.69)
    trim(0,-7.78,4.228,5.17,.784,wood if key=='books' else edge,ink)
    sign(label,0,-7.641,4.224,min(.571,8.35/len(label)),accent)
    # Low counter at the far end of the carpet.
    if key!='cinema':
        box(0,-6.594,.65,4.65,1.366,1.264,cloth,.117)
        box(0,-6.591,1.348,4.87,1.525,.175,cream if key in ('diner','bakery','florist') else wood,.066)
        for j in range(19):box((j-9)*.237,-5.906,.651,.056,.069,1.067,edge)
        box(0,-5.887,1.179,4.64,.057,.047,accent)
        box(0,-5.888,.159,4.646,.05,.153,edge)
    lamp(0,-5.01,3.07,'ffb07c',85)

def vinyl():
    for x in (-3.54,3.54):
        box(x,-7.21,2.076,1.84,1.24,4.14,ink,.11)
        for z,r in [(1.185,.71),(2.817,.548),(3.693,.187)]:
            disk(x,-6.564,z,r,.087,steel)
            disk(x,-6.488,z,r*.88,.116,ink)
            ring(x,-6.409,z,r*.794,pink if x<0 else mint)
            disk(x,-6.408,z,r*.36,.143,blue)
    for j in range(21):
        x=(j-10)*.216
        for i in range(3+int(3.01*(sin(j*1.99)+1))):
            box(x,-7.86,1.963+i*.177,.164,.068,.116,[mint,ice,pink][i//3])
    for x in (-1.24,1.24):
        box(x,-6.565,1.54,1.411,1.24,.211,ink,.058)
        post(x,-6.584,1.661,.54,.087,steel)
        post(x,-6.584,1.726,.491,.051,ink)
        post(x,-6.584,1.762,.181,.028,mint if x>0 else pink)
        beam((x+.566,-7.03,1.851),(x+.279,-6.467,1.847),.03,cream)
    box(0,-6.547,1.571,.864,1.296,.247,blue)
    for i in range(4):
        for j in range(5):post(-.291+i*.193,-7+j*.227,1.748,.058,.11,[pink,ink,mint][(i+j)%3])

def cinema():
    trim(0,-7.714,2.176,7.35,3.186,cream,ink)
    for j,c in enumerate(['ef895e','c65665','8d4970','483765','262259','192151']):
        box(0,-7.59,1.086+j*.432,6.88,.038,.448,c+':.9')
    disk(-1.852,-7.532,2.05,.821,.037,'ffd97b:4')
    for i in range(21):
        x=(i-10)*.331
        h=.174+(i*3%7)*.141
        box(x,-7.453,.867+h/2,.334,.059,h,ink)
        box(x,-7.419,.734+h,.092,.051,.091,gold)
    sign('O R B I T',.889,-7.383,2.477,.712,ice)
    for s in [-1,1]:
        for i in range(5):post(s*(3.73+i*.24),-7.361,2.291,.189,4.43,red if i%2 else '811034')
        for i in range(9):orb(s*3.58,-7.341,.677+i*.376,.077,.163,bulb)
    box(0,-6.839,.212,9.963,1.99,.426,edge)
    box(0,-5.843,.318,9.779,.077,.044,accent)
    lamp(0,-6.773,2.71,'cc73ff',110)

def books():
    for x in (-3.489,3.489):
        shelf(x,5)
        for j in range(5):
            for i in range(9):
                h=.36+(i*5+j*2)%7*.035
                u=x+(i-4)*.2
                box(u,-7.312,.51+.686*j+h/2,.181,.411,h,swatches[(i+j*2)%7])
                box(u,-7.1,.623+.686*j,.158,.017,.041,cream)
    for i in range(5):
        x=(i-2)*.825
        trim(x,-7.759,2.908,.691,1.24,cream,swatches[i])
        sign('STORY'[i],x,-7.621,2.938,.402,bulb)
    for x in [-1.655,1.67]:
        for j in range(4):box(x,-6.617,1.51+j*.159,1.025,.741,.15,swatches[(j+1)%7],.023).rotation_euler.z=j*.14
    for s in (-1,1):
        box(s*.423,-6.483,1.62,.87,.841,.154,cream,.026,s*.211)
        for i in range(7):box(s*.434,-6.766+i*.088,1.703,.653,.018,.014,wood,.003,s*.211)

def pie(x,y,z,r):
    post(x,y,z+.041,r,.084,'bc6232')
    post(x,y,z+.092,r*.88,.047,'f8ba58')
    for i in range(6):post(x+.61*r*sin(i*pi/3),y+.61*r*cos(i*pi/3),z+.129,.16*r,.038,red)

def pizza():
    for x in [-3.48,3.48]:
        shelf(x,3)
        for j in range(3):
            for i in range(3):
                u=x+(i-1)*.53
                z=.798+1.14*j
                post(u,-7.38,z,.205,.59,[red,'19886c',cream][i])
                post(u,-7.38,z+.323,.206,.077,steel)
                disk(u,-7.157,z,.103,.025,cream if i!=2 else red)
    for j in range(6):
        for i in range(7):
            box((i-3)*.659,-7.65,1.628+j*.352,.644,.39,.337,'ae5943' if (i+j)%2 else '8c3d32')
    trim(0,-7.375,2.381,3.678,1.617,steel,ink)
    for i in range(9):
        x=(i-4)*.328
        orb(x,-7.231,2.035,.175,.57+.435*(1+sin(i*4)),'ff5b12:5')
        orb(x,-7.091,1.932,.124,.406,'ffcd54:6')
    for i in range(3):pie((i-1)*1.416,-6.524,1.443,.633)
    lamp(0,-6.935,2.099,'ff6723',124)


def menu(x,items):
    trim(x,-7.739,2.86,1.975,1.936,cream,ink)
    for j,item in enumerate(items):
        sign(item,x,-7.591,3.54-j*.438,.234,accent if j==0 else cream)

def cup(x,y,z,c):
    post(x,y,z+.203,.19,.378,c)
    post(x,y,z+.398,.189,.021,cream)
    post(x,y,z+.413,.15,.018,'542930')
    ring(x+.19,y,z+.22,.108,c,.032)

def diner():
    menu(-3.53,['ALL DAY','Burger    5','Fries       2','Pie          3'])
    menu(3.53,['SODAS','Cherry   2','Lime      2','Float      3'])
    for j in range(8):
        for i in range(4):
            box((j-3.5)*.494,-7.856,1.823+i*.497,.489,.053,.495,cream if (i+j)%2 else '366278')
    for x in (-3.535,3.535):
        box(x,-7.11,.724,1.98,1.322,1.46,'763542',.09)
        box(x,-7.11,1.478,2.026,1.392,.12,steel)
        for i,c in enumerate([red,cream,'ddb15d']):
            u=x+(i-1)*.482
            post(u,-6.994,1.791,.143,.405,c)
            post(u,-6.994,2.035,.072,.129,ink)
    for x in (-1.55,1.55):
        post(x,-6.52,1.49,.493,.075,ice)
        for i,c in enumerate(['e09753','447939','c92936','612a20','ffb418','8dbd36']):
            post(x,-6.52,1.58+i*.084,.345,.088,c)
        orb(x,-6.52,2.033,.352,.29,'eda053')
    for i,c in enumerate([pink,mint]):
        x=i*.773-.397
        post(x,-6.527,1.747,.232,.6,c)
        orb(x,-6.527,2.054,.229,.25,cream)
        orb(x,-6.527,2.219,.087,.17,red)
        beam((x,-6.527,2.128),(x+.177,-6.527,2.596),.027,red)

def bakery():
    for x in [-3.56,3.56]:
        shelf(x,4)
        for j in range(4):
            for i in range(4):
                u=x+(i-1.5)*.456
                for k in range(3):
                    orb(u,-7.393+(k-1)*.135,.683+j*.853,.208,.345,'e79d56' if j%2 else 'b66634')
    trim(0,-7.79,2.649,4.526,1.961,wood,'743d46')
    for i,c in enumerate([pink,cream,'a15738',mint,cream]):
        x=(i-2)*.839
        disk(x,-7.591,2.756,.346,.131,'c57939')
        ring(x,-7.483,2.756,.233,c,.104)
        disk(x,-7.389,2.756,.121,.058,edge)
    for j,x in enumerate([-1.481,0,1.481]):
        post(x,-6.574,1.529,.606,.12,steel)
        for k in range(3 if j==1 else 2):
            z=1.719+k*.306
            post(x,-6.574,z,.519-.074*k,.277,'b4735d' if j==0 else 'e99880')
            post(x,-6.574,z+.142,.525-.074*k,.099,cream)
            for i in range(7):orb(x+.472*sin(.898*i),-6.574+.472*cos(.898*i),z+.12,.093,.239,cream)
        for i in (-1,0,1):orb(x+.194*i,-6.557,z+.267,.109,.232,red)

def florist():
    for x in (-3.57,3.57):
        shelf(x,3)
        for j in range(3):
            for i in [-1,1]:pot(x+i*.431,-7.281,.511+j*1.142,.271,j+i)
    for j in range(12):
        x=(j-5.5)*.375
        beam((x,-7.73,3.84),(x,-7.73,2.266+.358*sin(j)),.026,'486e47')
        for i in range(4):
            orb(x+(.072 if i%2 else -.072),-7.683,3.626-.316*i+.325*sin(j),.159,.358,'65a740' if i%2 else '2f744c')
    for i in range(4):pot((i-1.5)*1.103,-6.543,1.451,.414,i+1)

def cafe():
    menu(-3.542,['ESPRESSO','Single    2','Latte       4','Mocha   5'])
    menu(3.542,['BAKES','Bagel     2','Muffin    3','Scone    3'])
    for x in [-3.542,3.542]:
        box(x,-7.063,.69,2,1.499,1.39,wood,.066)
        pot(x,-6.971,1.398,.461,3)
    for j in range(2):
        box(0,-7.601,2.237+j*.813,4.066,.555,.101,wood)
        for i in range(7):cup((i-3)*.513,-7.529,2.296+j*.813,cream if i%2 else '4d9885')
    box(-.381,-6.59,1.577,2.256,1.037,.234,steel)
    box(-.381,-6.929,2.073,2.211,.354,.901,ink)
    box(-.381,-6.54,2.588,2.263,.923,.596,red,.085)
    for i in [-1,1]:
        x=-.387+i*.506
        disk(x,-6.062,2.614,.183,.101,cream)
        beam((x,-5.985,2.613),(x+.067,-5.98,2.706),.018,ink)
        post(x,-6.375,2.255,.127,.229,steel)
        cup(x,-6.376,1.704,cream)
    for j in range(3):cup(1.285+.177*j,-6.728+.173*j,1.452+j*.251,'56a5a2')

def bike(x,y,z,r,col):
    for s in [-1,1]:
        ring(x+s*r*1.499,y,z,r,ink,.083)
        ring(x+s*r*1.499,y,z,r*.877,cream,.021)
        for j in range(6):
            a=j*pi/3
            beam((x+s*r*1.499,y,z),(x+s*r*1.499+r*.91*cos(a),y,z+r*1.043*sin(a)),.015,steel)
    def p(a,b):return (x+a*r,y+.094,z+b*r)
    for a,b in [((-1.5,0),(-.71,1.268)),((-.71,1.268),(-.25,0)),((-.25,0),(-1.5,0)),
                ((-.25,0),(1.04,1.241)),((1.04,1.241),(-.69,1.27)),((1.5,0),(.942,1.76)),
                ((-.71,1.268),(-.83,1.64)),((.942,1.76),(.592,1.86))]:
        beam(p(*a),p(*b),.057,col)
    box(*p(-.811,1.714),.586,.25,.116,ink,.042)
    disk(*p(-.25,0),.201,.235,steel)

def bikes():
    for x in (-3.552,3.552):
        for z in (1.113,3.061):
            ring(x,-7.651,z,.746,ink,.092)
            ring(x,-7.642,z,.65,mint,.029)
            for j in range(10):
                a=j*pi/5
                beam((x,-7.612,z),(x+.676*cos(a),-7.612,z+.781*sin(a)),.021,steel)
    bike(0,-6.953,2.267,.732,'ff6045:1.3')
    for x in (-1.85,1.876):
        box(x,-6.247,1.634,.803,.526,.387,red,.071)
        box(x,-6.247,1.899,.457,.138,.11,ink)

def clock():
    for j,x in enumerate([-3.456,0,3.456]):
        z=2.548 if j!=1 else 2.658
        if j!=1:
            box(x,-7.383,1.981,2.025,.918,3.816,wood,.083)
            box(x,-6.922,1.129,1.407,.064,1.512,ink)
            post(x,-6.853,1.349,.059,1.137,cream)
            disk(x,-6.806,.848,.29,.096,gold)
        y=-6.817 if j!=1 else -7.429
        disk(x,y,z,1.005,.17,edge)
        disk(x,y+.111,z,.891,.094,'f8cb7a:1')
        for i in range(12):
            a=i*pi/6
            disk(x+.751*sin(a),y+.19,z+.862*cos(a),.057,.067,ink)
        for a,r in [(j*2.61+.37,.588),(j+4,.465)]:
            beam((x,y+.238,z),(x+r*sin(a),y+.238,z+r*cos(a)),.043,ink)
        disk(x,y+.277,z,.084,.034,red)
    for x in (-1.629,-.541,.541,1.629):
        post(x,-6.49,1.563,.419,.219,'b37138')
        post(x,-6.49,1.699,.199,.168,gold)
        for i in range(9):box(x+.429*sin(i*.698),-6.49+.429*cos(i*.698),1.558,.139,.129,.217,'bf813c')

def beacon():
    for x in (-3.531,3.531):
        ring(x,-7.44,2.987,.682,'f04032',.14)
        for i in range(4):
            a=i*pi/2
            orb(x+.682*sin(a),-7.437,2.987+.787*cos(a),.166,.373,cream)
        box(x,-7.07,.601,1.8,1.502,1.206,wood,.099)
        for j in range(4):box(x,-7.08,.27+j*.272,1.877,1.529,.054,edge)
    trim(0,-7.718,2.762,4.14,1.857,steel,blue)
    for i in range(17):
        a=(i-8)*.211
        box(a,-7.592,2.32+.112*sin(i*1.921),.18,.06,.061,ice)
    disk(1.19,-7.575,3.143,.276,.047,bulb)
    for j,x in enumerate([-1.488,0,1.488]):
        post(x,-6.572,1.564,.55,.211,ink)
        post(x,-6.572,2.063,.375,.896,bulb if j==1 else '507a80')
        for i in range(6):post(x+.439*cos(i*pi/3),-6.572+.439*sin(i*pi/3),2.056,.038,.872,steel)
        post(x,-6.572,2.596,.551,.161,ink)
        post(x,-6.572,2.751,.391,.188,red)
    lamp(0,-6.055,2.118,'ffb636',96)


def seats():
    for x in (-.627,.627):
        box(x,0,.396,1.143,1.027,.766,edge,.118)
        box(x,-.067,.849,1.134,1.067,.258,red,.113)
        box(x,.51,1.021,1.162,.336,1.498,'981435',.131)
        for s in [-1,1]:box(x+s*.57,-.017,1.063,.124,.912,.194,ink,.03)

def bistro():
    for x in [-1,1]:
        post(x,0,.12,.324,.139,ink)
        post(x,0,.536,.119,.814,steel)
        post(x,0,.984,.342,.172,red)
        orb(x,0,1.062,.329,.181,'d13546')
    post(0,0,.137,.467,.218,steel)
    post(0,0,.735,.183,1.216,ink)
    post(0,0,1.381,.872,.142,wood)
    post(0,0,1.478,.864,.056,cream)
    for x in [-.491,.278]:cup(x,.025,1.51,'3a869a')
    post(0,-.421,1.677,.124,.364,red)
    post(0,-.421,1.918,.072,.135,cream)

def binrack():
    box(0,0,.571,2.338,1.115,1.088,wood,.055)
    box(0,0,1.146,2.297,1.091,.118,edge)
    for x in [-.571,.571]:
        for j in range(7):
            y=(j-3)*.126
            box(x,y,1.441,.957,.114,.892+(6-j)*.071,swatches[(j+int(x>0)*3)%7])
        disk(x,.438,1.541,.259,.043,ink)
        disk(x,.47,1.541,.092,.041,pink)
    box(0,.488,1.162,2.349,.181,.342,wood)
    box(0,.567,.559,1.936,.049,.593,ink)
    sign('LP    /    45',0,.599,.567,.317,bulb)

def bookstack():
    box(0,0,.638,2.275,1.022,1.254,wood,.022)
    box(0,0,1.321,2.419,1.129,.132,cream)
    for i in range(12):
        x=(i-5.5)*.169
        box(x,.53,.631,.143,.204,.796,swatches[i%7])
        box(x,.64,.861,.119,.024,.033,cream)
    for i in range(3):
        for j in range([2,6,4][i]):box((i-1)*.764,.01,1.456+j*.161,.682,.766,.147,swatches[(i*3+j)%7],.02).rotation_euler.z=.17*sin(i+j)

def garden():
    for i in [-1,1]:pot(i*.533,.014,0,.497,3 if i==1 else 1)

def roadster():
    box(0,0,.116,3.132,.865,.221,ink,.084)
    bike(0,0,.864,.61,mint)
    for s in [-1,1]:box(s*.801,.092,.234,.382,.347,.149,red)

def chest():
    for y in [-.205,.281]:
        box(0,y,.53,1.926,.485,1.036,wood,.037)
    for j in range(5):box(0,0,j*.192+.112,1.967,1.064,.161,'b8794c')
    for i in [-.677,.677]:box(i,0,.547,.148,1.124,1.044,ink)
    box(0,0,1.073,2.064,1.14,.162,wood,.046)
    for i in [-.526,.526]:
        post(i,0,1.241,.287,.18,ink)
        post(i,0,1.599,.217,.611,bulb)
        post(i,0,1.969,.311,.114,ink)
        post(i,0,2.069,.126,.148,wood)
        for s in [-1,1]:post(i+s*.229,0,1.599,.039,.624,ink)

furniture=['seats','bistro','binrack','bookstack','garden','roadster','chest']
models={k:(20,17,(0,-4,2.15),78) for k in rooms}
models.update({k:(5,5,(0,0,1),84) for k in furniture})
built={}
def build(key):
    global wall,edge,cloth,accent,planks,label
    start('Interior • '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=9
    sc.cycles.max_bounces=3
    w,h,center,density=models[key]
    wall,edge,cloth,accent,planks,label=rooms.get(key,rooms['cinema'])
    if key in rooms:shell(key)
    globals()[key]()
    light(1,-4,8,690,'fff1df',6,True)
    light(5,4,5,1030,'babdff',9,True)
    light(-2,-1,6,403,'ffc696',5,True)
    cam=bpy.data.cameras.new('Room camera')
    cam.type='ORTHO'
    cam.ortho_scale=max(w,h)/sqrt(2)
    sc.camera=bpy.data.objects.new('Camera',cam)
    sc.collection.objects.link(sc.camera)
    axis=Vector((1,-1,1))
    sc.camera.location=pos(*center)+axis*38
    sc.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    sc.render.resolution_x=int(w*density)
    sc.render.resolution_y=int(h*density)
    sc.render.filepath=str(out/key)
    built[key]=(sc,center)
    return sc

def render(key):
    bpy.ops.render.render(write_still=True,scene=built[key][0].name)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
for key in models:
    if 'all' in args or key in args:
        build(key)
        if 'model' not in args:render(key)
