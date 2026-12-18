"""Game Console House furniture. Run Blender 5.2 with -- all, then -- package.
A unit in the game projects to (x-y, (x+y)/sqrt(3)-z). Each piece has
a floor-centered pivot so a single placement drives collision, map and art.
"""
from pathlib import Path
from math import pi,sin,cos,sqrt
from mathutils import Vector
import sys,runpy,json,bpy

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'house'
out.mkdir(exist_ok=True,parents=True)
kit=runpy.run_path(str(here/'build_town.py'),init_globals={'targets':['model']})
start,pos,box,light,roundpart,orb,cord,post,disk,beam,lamp,sign=(
    kit[k] for k in 'start pos box light roundpart orb cord post disk beam lamp sign'.split())
ink='1e1b32'
wood='a25b36'
oak='df9557'
walnut='5a2d2c'
brass='eba447'
sand='ffe4b2'
cream='fff0dc'
ivory='ffda97:3.5'
ice='75eee5:2'
leaf='428452'
blue='406298'
green='338b84'
red='d94a40'
rose='f78e86'
mustard='ffab33'
iron='38415a'
silver='aebbc7'
palette=[red,blue,brass,green,sand,'854560','5d91ad']

def legs(w,d,z,c=walnut):
    for s in [-1,1]:
        for t in [-1,1]:box(w*s/2,d*t/2,z/2,.115,.116,z,c,.017)

def cabinet(w,d,h,open_front=False):
    legs(w-.32,d-.25,.25)
    if open_front:
        box(0,-d/2+.041,h/2+.053,w-.042,.078,h-.161,walnut)
        for side in [-1,1]:
            box(side*(w/2-.058),0,h/2+.068,.107,d-.022,h-.156,wood)
        box(0,0,.182,w,d,.1,wood)
        box(0,0,h-.057,w,d,.112,oak,.027)
        return
    box(0,0,h/2+.05,w-.055,d-.04,h-.17,wood,.044)
    box(0,0,h-.057,w,d,.112,oak,.027)
    box(0,d/2-.023,h/2+.017,w-.147,.04,h-.31,walnut)

def drawers(x,y,z,w,n=3,h=.35):
    for j in range(n):
        u=z+j*h
        box(x,y,u,w,.09,h-.032,wood if j%2 else oak,.024)
        box(x,y+.073,u,w*.27,.081,.052,brass)

def books(x,y,z,n=3):
    for i in range(n):
        ob=box(x,y,z+.056+i*.113,.486-i*.029,.368,.111,palette[i%7],.014)
        ob.rotation_euler.z=(-1)**i*.125
        box(x,y+.182-i*.003,z+.052+i*.113,.394-i*.026,.021,.052,sand)

def spines(x,y,z,n=8):
    for i in range(n):
        h=.493+.033*((i*3)%6)
        u=x+.148*(i-(n-1)/2)
        box(u,y,z+h/2,.14,.385,h,palette[(i+int(z*4))%7])
        box(u,y+.193,z+h-.119,.104,.018,.047,cream)
        box(u,y+.194,z+.087,.113,.018,.026,brass)

def plant(x,y,z,s=1):
    post(x,y,z+.164*s,.201*s,.328*s,'c26646')
    post(x,y,z+.322*s,.224*s,.075*s,sand)
    post(x,y,z+.36*s,.2*s,.023*s,walnut)
    for i in range(9):
        a=i*2.4
        spread=.218*s*(1-i*.09)
        h=z+s*(.532+i*.051)
        v=orb(x+cos(a)*spread,y+sin(a)*spread,h,.107*s,.454*s,
              ['3d995c','559d55','86ba58','206343'][i%4],.44)
        v.rotation_euler.z=-a
        v.rotation_euler.y=1.24-i*.133

def tree():
    post(0,0,.302,.429,.601,'ef995d')
    post(0,0,.193,.438,.073,sand)
    post(0,0,.589,.472,.126,sand)
    post(0,0,.655,.402,.038,walnut)
    for i in range(12):
        a=i*2.4
        d=.39-(i/11)**4*.33
        z=1.164+.169*i
        x,y=cos(a)*d,sin(a)*d
        beam((0,0,.56),(x,y,z),.023,leaf)
        ob=orb(x,y,z,.211,.824,['246243','3c9156','91b853','31855f'][i%4],.32)
        ob.rotation_euler.z=-a
        ob.rotation_euler.y=1.14-i*.066
        beam((x*.63,y*.63,z-.094),(x*1.25,y*1.25,z+.18),.011,'a8cf71')

def mug(x,y,z,c):
    post(x,y,z+.112,.115,.226,c)
    post(x,y,z+.226,.094,.012,walnut)
    cord([(x+.09,y,z+.163),(x+.193,y,z+.113),(x+.092,y,z+.052)],c,.024)

def picture(x,y,z,c):
    box(x,y,z+.268,.51,.092,.548,walnut)
    box(x,y+.052,z+.278,.437,.026,.461,cream)
    box(x,y+.069,z+.297,.37,.018,.353,c)
    disk(x+.079,y+.088,z+.374,.062,.021,mustard)
    box(x-.036,y+.092,z+.217,.188,.026,.16,green,.012,.19)

def clock(x,y,z):
    disk(x,y,z,.333,.126,brass)
    disk(x,y+.071,z,.287,.056,cream)
    for i in range(12):
        a=i*pi/6
        disk(x+.232*sin(a),y+.105,z+.264*cos(a),.018,.013,walnut)
    for dx,dz in [(.128,.112),(-.09,.013)]:beam((x,y+.127,z),(x+dx,y+.127,z+dz),.018,ink)

def litshade(x,y,z):
    post(x,y,z+.035,.237,.061,brass)
    orb(x,y,z+.256,.195,.43,green)
    post(x,y,z+.461,.042,.39,brass)
    for j in range(4):
        post(x,y,z+.62+j*.121,.388-.023*j,.133,ivory)
    for h,r in [(.557,.395),(1.047,.332)]:post(x,y,z+h,r,.041,brass)
    lamp(x,y+.133,z+.483,'ffad55',13)

def nightstand():
    cabinet(1.31,1.06,1.016)
    drawers(0,.53,.331,1.11,2,.381)
    litshade(-.211,-.061,1.016)
    books(.357,.209,1.02,2)

def sofa():
    # Low back faces the camera. A striped throw hangs over it.
    legs(3.85,1.16,.286)
    box(0,0,.375,4.105,1.595,.422,'1d4955',.138)
    for i in [-1,0,1]:
        box(i*1.145,-.213,.686,1.144,1.203,.403,'428887',.164)
        box(i*1.145,.502,1.056,1.167,.567,1.111,'31777b',.163).rotation_euler.x=-.096
        for j in [-1,1]:disk(i*1.145+.238*j,.801,1.208,.037,.02,'194957')
    for s,c in [(-1,rose),(1,mustard)]:
        box(s*1.882,0,.761,.431,1.651,.944,'31676d',.147)
        box(s*1.216,-.079,1.244,.798,.491,.804,c,.167,.41*s).rotation_euler.x=.23
    box(-.855,.528,1.603,.872,.736,.1,'e89533',.036)
    box(-.855,.865,1.075,.872,.103,1.12,'e89533',.027)
    for z in [.65,.737,1.469]:box(-.855,.921,z,.87,.032,.044,sand)
    for i in range(11):post(-1.248+i*.079,.887,.485,.021,.151,sand)

def snacks():
    legs(1.94,.643,.567)
    box(0,0,.277,2.04,.769,.066,wood)
    box(0,0,.608,2.354,1.015,.151,oak,.061)
    books(-.72,.047,.689,2)
    mug(.815,.018,.689,green)
    orb(.091,-.019,.833,.304,.374,red)
    post(.091,-.019,.926,.304,.085,cream)
    for i in range(22):
        r=.241*sqrt(i/22)
        orb(.091+r*cos(2.4*i),-.019+r*sin(2.4*i),1.118-.54*r,.068,.157,cream if i%3 else 'ffd572')

def dog():
    orb(0,0,.205,.872,.424,'b34442',.77)
    orb(0,0,.31,.794,.367,sand,.721)
    orb(-.112,-.081,.572,.571,.554,'bc6235',.71)
    for x in [-.354,-.074]:orb(x,.283,.503,.142,.216,cream,1.3)
    orb(.311,.07,.694,.369,.732,'d58345')
    for x in [.053,.572]:
        orb(x,.061,.908,.148,.452,'7c3b27').rotation_euler.y=.48 if x>.31 else -.48
    orb(.359,.356,.591,.194,.253,cream,.693)
    orb(.37,.477,.647,.067,.081,ink,.73)
    for x in [.2,.506]:cord([(x-.06,.406,.773),(x,.419,.746),(x+.056,.396,.782)],ink,.017)
    cord([(-.534,-.084,.631),(-.621,.167,.62),(-.474,.258,.545)],'de8144',.092)

def teatable():
    for s in [-1,1]:
        for i in range(2):
            box(1.835*s,0,.137+i*.196,.924,1.061,.221,[red,'b83b44'][i],.079)
        box(1.835*s,0,.349,.944,.131,.226,mustard,.029)
    legs(1.8,1.16,.607)
    box(0,0,.453,2.317,1.541,.627,'27728a',.149)
    for j in range(5):
        box(.423*(j-2),.764,.438,.172,.043,.172,cream,.009,pi/4)
    box(0,0,.816,2.492,1.701,.149,oak,.054)
    box(0,0,.912,1.548,.794,.048,walnut)
    orb(.047,-.099,1.156,.266,.427,green)
    post(.047,-.099,1.384,.13,.067,sand)
    orb(.047,-.099,1.469,.055,.097,green)
    cord([(-.1,-.09,1.23),(-.29,-.099,1.48),(-.43,-.099,1.43)],green,.044)
    beam((.238,-.08,1.181),(.44,-.078,1.387),.061,green)
    for x in [-.575,.569]:
        post(x,.117,.957,.171,.032,red)
        post(x,.117,1.061,.111,.187,cream)
        post(x,.117,1.163,.089,.011,leaf)

def paperlantern():
    post(0,0,.104,.42,.197,walnut)
    post(0,0,1.157,.067,2.19,brass)
    for i in range(13):
        r=.299+.205*sin(i*pi/12)
        post(0,0,.832+i*.138,r,.143,ivory)
        post(0,0,.877+i*.138,r+.007,.017,'a96330')
    for z in [.734,2.59]:post(0,0,z,.341,.112,walnut)
    lamp(0,.062,.5,'ffae56',22)

def vinyl():
    cabinet(3.173,1.234,1.101,True)
    spines(-.688,.424,.227,9)
    spines(.711,.424,.227,9)
    box(0,0,1.213,1.512,1.088,.212,ink,.049)
    for i,r in enumerate([.469,.382,.272,.149,.032]):
        post(-.159,0,1.331+.018*i,r,.019,[iron,ink,iron,red,sand][i])
    post(.47,-.311,1.401,.081,.149,silver)
    beam((.47,-.311,1.49),(.097,.211,1.434),.027,cream)
    for s in [-1,1]:
        x=s*1.144
        box(x,0,1.684,.668,.856,1.161,walnut,.038)
        box(x,.407,1.684,.592,.079,1.061,ink)
        for z,r in [(1.49,.222),(1.966,.134)]:
            for i,ratio in enumerate([1,.852,.362]):disk(x,.459+.016*i,z,r*ratio,.03,[brass,iron,ink][i])

def dresser():
    cabinet(2.943,1.137,1.449)
    for s in [-1,1]:drawers(s*.667,.546,.366,1.303,3,.386)
    picture(-.164,-.207,1.46,blue)
    plant(.996,-.048,1.451,.954)
    books(.358,.182,1.451,2)
    # Little plush bear with a bow.
    for s in [-1,1]:
        orb(-.864+s*.234,.23,1.621,.145,.276,oak)
        orb(-.864+s*.239,.016,2.44,.141,.274,wood)
        disk(-.864+s*.239,.145,2.45,.081,.02,rose)
    orb(-.864,0,1.812,.307,.686,wood)
    orb(-.864,.01,2.186,.362,.689,oak)
    orb(-.864,.34,2.113,.143,.235,sand,.55)
    orb(-.864,.408,2.152,.052,.082,ink)
    for s in [-1,1]:
        orb(-.864+s*.163,.33,2.286,.041,.1,ink)
        box(-.864+s*.079,.312,1.905,.149,.063,.17,red,.028,s*.23)

def armchair():
    legs(1.255,1.02,.336)
    box(0,.015,.482,1.627,1.44,.454,'b54e37',.154)
    box(0,-.499,1.131,1.583,.515,1.718,'dd673a',.182).rotation_euler.x=.097
    box(0,.104,.758,1.254,1.118,.387,'f78a40',.14)
    for s in [-1,1]:
        box(.684*s,.097,.863,.329,1.472,.832,'cb572c',.129)
        disk(.372*s,-.201,1.684,.042,.015,'a23a29')
    box(.03,-.053,1.294,.845,.356,.777,'ffcc62',.114,-.21).rotation_euler.x=.13
    box(.03,.138,1.282,.323,.031,.31,green,.019,pi/4)

def library():
    cabinet(3.226,1.035,2.182,True)
    for j in range(2):
        z=.255+.878*j
        spines(-.665,.278,z,10)
        box(0,.052,z-.041,3.083,.941,.082,oak)
        if j:spines(.814,.276,z,8)
        else:
            for s in [-1,1]:
                box(.82+.325*s,.218,.58,.611,.474,.612,green if s<0 else blue,.013)
                box(.82+.325*s,.466,.625,.272,.026,.109,sand)
    plant(-1.14,0,2.186)
    books(.038,0,2.184)
    picture(-.387,-.133,2.197,rose)
    # Desk globe in a brass meridian.
    x=.93
    post(x,0,2.219,.265,.068,brass)
    post(x,0,2.366,.053,.32,brass)
    orb(x,0,2.923,.415,.94,'327d9e')
    for i in range(8):
        a=i*2.381
        orb(x+.28*cos(a),.186+.135*(i%2),2.903+.224*sin(a),.122,.26,'85b457')
    cord([(x+.503*cos(i*pi/12),0,2.928+.582*sin(i*pi/12)) for i in range(25)],brass,.026)

def writing():
    # Offset the desk so the pivot includes the stool.
    legs(2.93,1.047,1.259)
    box(0,0,1.296,3.337,1.411,.168,oak,.052)
    box(-1.155,.012,.736,.831,1.202,1.09,walnut,.048)
    drawers(-1.155,.6,.382,.751)
    books(-1.13,.095,1.397,4)
    mug(-.586,-.266,1.394,red)
    for s in [-1,1]:
        for i,c in enumerate([green,cream]):
            box(.124+s*.307,.149,1.435+i*.052,.63-i*.05,.818-i*.074,.061,c,.013,-s*.097)
        for i in range(5):box(.119+s*.309,.104*i-.099,1.54,.417,.022,.018,'898b99',.009,-s*.097)
    post(1.237,-.218,1.435,.283,.099,brass)
    cord([(1.23,-.218,1.44),(1.319,-.21,2.386),(.957,-.126,2.515)],brass,.038)
    box(.923,-.088,2.412,.804,.464,.32,'227c58',.122)
    box(.923,-.088,2.272,.741,.422,.111,ivory,.048)
    lamp(.827,.023,2.074,'ffdd89',24)
    post(.489,1.041,.437,.067,.76,iron)
    post(.489,1.041,.072,.379,.116,iron)
    post(.489,1.041,.886,.432,.216,green)

def fridge():
    legs(1.122,.946,.194,iron)
    box(0,-.077,1.421,1.539,1.278,2.687,'941f36',.158)
    for z,h in [(.988,1.716),(2.355,.957)]:
        box(0,.551,z,1.526,.358,h,'e93842',.116)
        box(-.419,.759,z+.139,.447,.09,.095,cream,.037)
    for i,c in enumerate([mustard,green,'f7ece0']):
        box(.136+i*.199,.746,2.31+.166*sin(i*2),.179,.041,.221,c,.024,i*.227)
    for i in range(3):
        x=(i-1)*.323
        post(x,0,3.021,.132,.433,[blue,red,green][i])
        post(x,0,3.061,.136,.081,sand)
        post(x,0,3.246,.13,.031,silver)

def bar():
    box(0,-.31,.147,2.731,.761,.263,walnut,.025)
    box(0,-.31,.806,2.61,.657,1.133,'864330',.021)
    for i in range(12):box((i-5.5)*.217,.047,.821,.044,.089,1.117,oak)
    box(0,-.277,1.441,2.937,.949,.182,oak,.052)
    box(0,.197,1.414,2.801,.036,.05,'fe476e:2')
    for s in [-1,1]:
        x=s*.761
        post(x,.627,.049,.338,.09,iron)
        post(x,.627,.501,.058,.954,silver)
        post(x,.627,.949,.38,.094,brass)
        post(x,.627,1.079,.397,.192,red)
        mug(x,-.281,1.542,blue if s<0 else green)
    post(0,-.251,1.565,.401,.056,cream)
    for i in range(7):orb(.196*cos(i*1.7),-.279+.174*sin(i*1.7),1.66+i*.017,.124,.086,oak)

def workbench():
    legs(3.127,1.126,1.328,iron)
    box(0,-.598,2.255,3.579,.146,2.446,iron,.056)
    box(0,-.51,2.455,3.343,.057,1.767,'ae6738')
    for j in range(5):
        for i in range(13):disk((i-6)*.244,-.466,1.854+.303*j,.024,.024,walnut)
    box(0,0,1.397,3.681,1.513,.177,oak,.041)
    box(-1.024,0,.747,1.132,1.209,1.139,red,.046)
    for i in range(4):box(-1.024,.625,.377+.259*i,.919,.093,.051,silver)
    for i in range(5):
        x=-1.247+.343*i
        post(x,-.364,2.65,.032,.742,silver)
        post(x,-.362,2.336,.083,.48,[red,green,blue,mustard,ink][i])
        if i<2:disk(x,-.36,2.984,.114,.094,silver)
    for i in range(3):
        for j in range(2):
            box(.633+.342*i,-.36,2.24+.45*j,.311,.269,.373,[blue,red,green][i])
            box(.633+.342*i,-.212,2.27+.45*j,.156,.025,.071,sand)
    box(.113,.022,1.528,1.103,.738,.072,'236153')
    for i in [-1,0,1]:
        box(.081+i*.297,.038,1.61,.172,.413,.091,ink)
        for j in [-1,1]:box(.081+i*.297,.037+j*.197,1.642,.169,.067,.037,silver)
    box(-1.181,-.03,1.745,.791,.782,.511,red,.062)
    box(-1.181,.334,1.751,.822,.091,.081,silver)
    cord([(-1.41,0,1.964),(-1.277,0,2.138),(-1.009,0,2.128),(-.931,0,1.991)],ink,.041)
    post(1.298,-.004,1.541,.278,.09,iron)
    beam((1.31,0,1.541),(1.546,-.088,2.321),.044,iron)
    beam((1.546,-.088,2.321),(1.027,-.015,2.686),.052,iron)
    orb(.979,0,2.592,.231,.441,mustard)
    post(.979,0,2.443,.218,.064,ivory)
    box(0,-.394,3.461,3.57,.469,.146,iron)
    box(0,-.225,3.386,3.207,.106,.073,ice)
    lamp(0,-.062,3.14,'99ffed',46)
    lamp(.916,.082,2.144,'ffb66c',19)

def storage():
    for s in [-1,1]:
        for t in [-1,1]:box(1.356*s,.543*t,1.516,.111,.111,3.031,iron)
    for i in range(4):box(0,0,.191+.911*i,2.914,1.188,.091,oak)
    for i,n in enumerate([2,3,2]):
        for j in range(n):
            w=2.596/n-.074
            x=(j-(n-1)*.5)*2.596/n
            z=.567+i*.911
            c=['a26943','e8a460','478290','618c79','bf7345'][(i+3*j)%5]
            box(x,0,z,w,.91,.653,c,.029)
            box(x,0,z+.32,w+.043,.947,.112,walnut if i==1 else oak)
            box(x,.473,z,.413,.038,.206,cream)
            box(x,.496,z,.232,.013,.049,iron)
    plant(-.816,0,3.004,.799)
    books(.713,.019,3.006)

def mantel():
    box(0,0,.115,3.47,1.387,.216,walnut,.04)
    box(0,-.136,1.05,3.142,.824,1.857,'793b32',.024)
    box(0,.29,.932,1.979,.094,1.354,ink,.04)
    for s in [-1,1]:
        box(1.239*s,.111,1.104,.602,.885,1.792,wood)
        for i in range(6):
            box(1.237*s,.144,.399+i*.285,.583,.879,.261,['b45a3e','d97a49','a94c34'][i%3],.021)
    box(0,0,2.017,3.392,1.237,.204,oak,.032)
    box(0,.344,1.726,2.096,.409,.162,wood)
    for i in range(9):
        h=.394+.236*(i%3)
        orb(.186*(i-4),.394,.609+h*.234,.142,h,'ff5611:4').rotation_euler.y=sin(i*3)*.424
        orb(.166*(i-4),.487,.619,.088,h*.594,'ffba21:6')
    for i in range(4):box(.37*(i-1.5),.54,.434,.461,.241,.19,walnut,.062,.34*(-1)**i)
    lamp(0,.742,.826,'ff7429',46)
    clock(0,-.044,2.523)
    box(0,0,2.191,.818,.326,.152,walnut)
    plant(-1.216,0,2.125)
    picture(.79,0,2.123,green)
    picture(1.282,.106,2.121,rose)

def entryrack():
    cabinet(2.646,1.051,.692,True)
    box(0,0,.766,2.566,1.031,.188,green,.063)
    for i in range(5):
        x=(i-2)*.46
        orb(x,.231,.328,.154,.234,palette[i],1.811)
        box(x,.239,.272,.314,.563,.054,sand,.018)
    for s in [-1,1]:box(1.171*s,-.416,1.978,.138,.143,2.761,walnut)
    box(0,-.4,3.233,2.577,.181,.393,wood)
    for x,c,length in [(-.808,mustard,1.774),(.039,green,1.364)]:
        disk(x,-.252,3.248,.074,.184,brass)
        beam((x,-.179,3.219),(x,-.179,2.918),.031,brass)
        box(x,-.114,2.876-length/2,.497,.331,length,c,.116)
        for s in [-1,1]:
            box(x+.278*s,-.084,2.398,.219,.326,.926,c,.066,-.145*s)
        box(x,.069,2.841-length/2,.037,.029,length-.247,cream)
        orb(x,-.089,2.842,.281,.337,c,.866)
    disk(.854,-.257,3.256,.075,.213,brass)
    disk(.854,-.164,2.93,.341,.198,red)
    disk(.854,-.033,2.93,.229,.204,red)

def laundry():
    for s in [-1,1]:
        x=.821*s
        box(x,0,1.012,1.608,1.441,2.027,cream,.071)
        box(x,.71,1.726,1.506,.082,.396,'cacbd8',.018)
        disk(x+.436,.8,1.71,.129,.087,iron)
        for i in range(3):disk(x-.497+i*.167,.77,1.71,.032,.044,green if i else red)
        for i,(r,c) in enumerate([(.594,silver),(.532,iron),(.451,'335171'),(.365,'39688b')]):
            disk(x,.738+.032*i,.826,r,.073,c)
        orb(x-.093,.902,.699,.277,.339,'73a9b8',.12)
        disk(x+.151,.892,1.048,.067,.026,cream)
    for i in range(3):box(.79,0,2.137+i*.189,1.106,.85,.2,[rose,sand,green][i],.073)
    for x,c in [(-1.242,green),(-.79,mustard)]:
        box(x,0,2.404,.396,.519,.758,c,.098)
        post(x,0,2.837,.117,.163,red)
        disk(x,.263,2.437,.14,.044,cream)

def basket():
    post(0,0,.501,.53,.958,wood)
    for i in range(7):post(0,0,.119+i*.137,.554+i*.011,.106,oak if i%2 else 'd38c50')
    for i in range(12):
        a=i*pi/6
        beam((.556*cos(a),.556*sin(a),.056),(.615*cos(a),.615*sin(a),1.043),.026,sand)
    post(0,0,1.015,.635,.108,walnut)
    for i in range(5):
        a=i*2.4
        orb(.27*cos(a),.27*sin(a),1.103+i*.054,.249,.393,[cream,red,green,rose,cream][i])

# Width, depth and height in game units, optionally a pool of light.
specs={
    'tree':[1.46,1.46,3.56],
    'nightstand':[1.31,1.06,2.12,"#ffaf59"],
    'sofa':[4.2,1.86,1.7],
    'snacks':[2.36,1.02,1.21],
    'dog':[1.75,1.35,1.25],
    'teatable':[4.62,1.71,1.56],
    'paperlantern':[1.04,1.04,2.68,"#ffb24d"],
    'vinyl':[3.18,1.24,2.31],
    'dresser':[2.96,1.14,2.66],
    'armchair':[1.76,1.62,2.04],
    'library':[3.23,1.05,3.54],
    'writing':[3.35,2.26,2.66,"#ffbb62"],
    'fridge':[1.56,1.56,3.31],
    'bar':[2.94,1.81,1.82],
    'workbench':[3.7,1.53,3.54,"#66dfbe"],
    'storage':[2.92,1.19,3.98],
    'mantel':[3.48,1.39,3.18,"#ff8340"],
    'entryrack':[2.65,1.06,3.46],
    'laundry':[3.26,1.65,2.94],
    'basket':[1.31,1.31,1.58],
}

def camera(scene,key,w,h,z):
    data=bpy.data.cameras.new(key)
    data.type='ORTHO'
    data.ortho_scale=max(w,h)/sqrt(2)
    cam=scene.camera=bpy.data.objects.new(key,data)
    scene.collection.objects.link(cam)
    axis=Vector((1,-1,1))
    cam.location=pos(0,0,z)+axis*36
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=round(w*92)
    scene.render.resolution_y=round(h*92)

def build(key):
    start('House - '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=10
    sc.cycles.max_bounces=3
    globals()[key]()
    # Center asymmetrical assemblies on their floor rectangle.
    offset={'writing':-.38,'bar':-.16}.get(key,0)
    for ob in sc.objects:ob.location+=pos(0,offset,0)
    w,d,h=specs[key][:3]
    light(-2,3,6,342,'ffe3c3',5,True)
    light(4,0,5,292,'ffebdd',5,True)
    light(-4,-2,5,306,'c4d4ff',5,True)
    camera(sc,key,w+d+.64,h+(w+d)/sqrt(3)+.64,h/2)
    sc.render.filepath='//../isometric-assets/house/'+key
    sc['fixture']=key
    return sc

def render(scene):
    target=out/scene['fixture']
    scene.render.filepath=str(target)
    bpy.ops.render.render(scene=scene.name,write_still=True)
    print('Finished',target.name,flush=True)

def save(scenes):
    bpy.data.libraries.write(str(here/'Pocket-House-Furniture.blend'),set(scenes),fake_user=True,compress=True)
    print('Exported',[(s.name,len(s.objects)) for s in scenes])

def gallery(scenes):
    # Instances use the same editable meshes as the individual sprite scenes.
    start('Game House - Rooms')
    display=bpy.context.scene
    display.cycles.samples=8
    display.cycles.max_bounces=3
    by_key={s['fixture']:s for s in scenes}
    keys=list(specs)
    rows=[keys[i:i+5] for i in range(0,len(keys),5)]
    for row,keys in enumerate(rows):
        for i,k in enumerate(keys):
            group=bpy.data.collections.new(k.title()+' assembly')
            for ob in by_key[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:group.objects.link(ob)
            inst=bpy.data.objects.new(k.title(),None)
            display.collection.objects.link(inst)
            inst.instance_type='COLLECTION'
            inst.instance_collection=group
            across=(i-2)*6.79
            depth=(row-1.5)*10.6
            x,y=(depth+across)/2,(depth-across)/2
            inst.location=pos(x,y,0)
            w,d=specs[k][:2]
            box(x,y,-.155,w+.26,d+.26,.268,walnut,.056)
            box(x,y,-.051,w+.22,d+.22,.043,'de985a',.014)
    box(0,0,-.49,48,48,.37,'202139')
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
    cam.location=pos(0,0,1.49)+axis*36
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    display.render.resolution_x,display.render.resolution_y=1800,1400
    display.render.image_settings.file_format='PNG'
    display.render.filepath='//House-Furniture.png'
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
    target=here/'Pocket-House-Furniture.blend'
    # Blender keeps an open library path reserved, even when appending.
    import shutil
    source=here.parent/'.preview-tools'/'furniture-library.blend'
    source.parent.mkdir(exist_ok=True)
    shutil.copyfile(target,source)
    with bpy.data.libraries.load(str(source),link=False) as (src,dst):
        dst.scenes=[name for name in src.scenes if name.startswith('House - ')]
    assert len(dst.scenes)==len(specs)
    sc=gallery(dst.scenes)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    sc.render.filepath=str(here/'House-Furniture.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'package' in args:
    package()
elif 'render' in args:
    for scene in list(bpy.data.scenes):
        if scene.get('fixture') in specs and (len(args)==1 or scene['fixture'] in args):render(scene)
elif 'all' in args or 'model' in args:
    scenes=[build(key) for key in specs]
    save(scenes)
    if 'all' in args:
        for scene in scenes:render(scene)
    print(json.dumps(specs))
