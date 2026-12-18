"""Furnish the eleven Pocket Arcade venues. Blender 5.2, from pocket-arcade:
blender -b --factory-startup -P art/build_town_furniture.py -- all
blender -b --factory-startup -P art/build_town_furniture.py -- package
The model origin is the center of its floor footprint.
"""
from pathlib import Path
from math import pi,sin,cos,sqrt
from mathutils import Vector,Matrix
import bpy,sys,runpy,json

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'venues'
out.mkdir(parents=True,exist_ok=True)
kit=runpy.run_path(str(here/'build_house_furniture.py'),init_globals={'targets':['tools']})
start,pos,box,light,roundpart,orb,cord,post,disk,beam,lamp,sign,camera=(
    kit[k] for k in 'start pos box light roundpart orb cord post disk beam lamp sign camera'.split())
legs,cabinet,plant,books,spines,mug,clock,litshade=(
    kit[k] for k in 'legs cabinet plant books spines mug clock litshade'.split())
ink,wood,oak,walnut,brass,sand,cream,ivory,ice,leaf,blue,green,red,rose,mustard,iron,silver,palette=(
    kit[k] for k in 'ink wood oak walnut brass sand cream ivory ice leaf blue green red rose mustard iron silver palette'.split())
pink='ff4b85:3'
gold='ffb040:3'
aqua='46d9e0'
purple='7c489a'
ocean='254067'
steel='7a849e'
dough='ec9850'
tau=2*pi

def radial(n):
    for i in range(n):yield cos(i*tau/n),sin(i*tau/n)

def ring(x,y,z,r,c,t=.024):
    cord([(x+r*cos(i*pi/18),y,z+r*1.155*sin(i*pi/18)) for i in range(37)],c,t)

def hoop(x,y,z,r,c,t=.024):
    cord([(x+r*cos(i*pi/18),y+r*sin(i*pi/18),z) for i in range(37)],c,t)

def board(x,y,z,w,c,label):
    box(x,y,z,w,.096,.427,c,.043)
    sign(label,x,y+.062,z,min(.264,1.36*w/len(label)),ivory)

def bench(w,d,h):
    legs(w-.276,d-.262,h-.096)
    box(0,0,.263,w-.195,d-.162,.094,wood)
    box(0,0,h-.097,w,d,.194,oak,.043)
    box(0,d/2,h-.161,w,.034,.043,brass)

def placemat(x,y,z,r):
    post(x,y,z+.05,r,.09,cream)
    hoop(x,y,z+.097,r*.886,red,.012)

def bottle(x,y,z,c):
    post(x,y,z+.213,.129,.426,c)
    orb(x,y,z+.406,.13,.187,c)
    post(x,y,z+.53,.061,.232,c)
    post(x,y,z+.654,.07,.054,brass)
    post(x,y,z+.203,.134,.189,sand)
    disk(x,y+.137,z+.211,.063,.014,c)

def guitar():
    # Sunburst solid body, six tuners and a woven grille amp.
    box(0,0,.083,2.45,.941,.166,walnut,.037)
    box(.523,0,.762,1.279,.807,1.207,ink,.053)
    box(.524,.412,.643,1.094,.048,.817,'a86943')
    for i in range(13):box(.054+i*.079,.447,.644,.018,.017,.766,walnut)
    for i in range(4):disk(.214+i*.207,.436,1.21,.047,.026,brass)
    box(.506,0,1.408,.463,.136,.144,iron)
    x=-.646
    post(x,-.16,.736,.063,1.242,iron)
    for h,r in [(.732,.485),(1.185,.389)]:
        disk(x,0,h,r,.296,'992533')
        disk(x,.165,h,r*.899,.071,'ff6731')
    disk(x,.208,.986,.283,.042,sand)
    box(x,.237,2.153,.164,.091,1.812,walnut)
    box(x,.233,3.109,.261,.106,.41,oak,.05)
    for i in range(10):box(x,.292,1.473+i*.16,.169,.014,.016,sand)
    for s in [-1,1]:
        for i in range(3):disk(x+s*.163,.241,2.99+i*.127,.051,.084,silver)
        box(x,.269,.951+s*.159,.23,.059,.092,ink)
    for i in range(3):beam((x+(i-1)*.047,.318,.611),(x+(i-1)*.047,.318,3.172),.006,silver)
    cord([(x+.287,.235,.639),(-.179,.491,.235),(.233,.491,.252),(.984,.463,1.206)],ink,.024)

def listen():
    bench(2.63,1.28,1.18)
    box(-.428,0,1.308,1.59,1.149,.254,ink,.037)
    for i,r in enumerate([.518,.484,.387,.174,.037]):
        post(-.553,0,1.452+i*.018,r,.019,[silver,ink,iron,rose,sand][i])
    post(.119,-.28,1.521,.085,.238,silver)
    beam((.119,-.28,1.652),(-.194,.231,1.561),.028,cream)
    post(.829,0,1.778,.049,1.189,brass)
    post(.829,0,1.235,.317,.107,ink)
    cord([(.829+.348*cos(i*pi/12),0,2.081+.477*sin(i*pi/12)) for i in range(13)],iron,.057)
    for s in [-1,1]:
        x=.829+s*.324
        box(x,0,1.996,.194,.476,.563,ink,.082)
        disk(x,.227,1.997,.097,.065,pink)
    board(0,.655,.872,1.794,ink,'STEREO')
    for i in [-1,1]:spines(.532*i,.175,.326,6)

def speakers():
    for s in [-1,1]:
        x=.484*s
        box(x,0,.821,.906,.918,1.642,ink,.06)
        for z,r in [(.602,.351),(1.337,.168)]:
            for j,color in enumerate([steel,iron,ink,pink if s<0 else ice]):
                disk(x,.466+j*.021,z,r*[1,.891,.751,.32][j],.043,color)
            ring(x,.507,z,r*.904,pink if s<0 else ice,.015)
    for j in range(3):box(.153*j-.172,0,1.693+j*.083,.939,.842,.076,palette[j],.011).rotation_euler.z=.154*j

def popcorn():
    for s in [-1,1]:
        x=.76*s
        disk(x,.392,.435,.345,.147,red)
        ring(x,.483,.435,.34,brass,.039)
        for u,v in radial(8):beam((x,.509,.435),(x+u*.318,.509,.435+v*.359),.016,sand)
        disk(x,.522,.435,.084,.05,cream)
        post(x,-.397,.334,.051,.642,brass)
    box(0,0,.944,2.165,1.16,.84,red,.074)
    board(0,.609,1,1.755,walnut,'POPCORN')
    for z in [.537,1.356,2.629]:box(0,0,z,2.22,1.202,.098,brass)
    for x in [-1,1]:
        for y in [-.496,.496]:post(x,y,2,.049,1.312,brass)
    box(0,-.48,1.976,2.021,.078,1.191,'d86a30')
    post(0,0,2.343,.391,.346,iron)
    post(0,0,2.487,.47,.053,brass)
    box(0,0,1.52,1.958,.984,.262,'f0b149',.077)
    for i in range(44):
        x=(i%11-5)*.173
        orb(x,.339-(i//11)*.222,1.719+.077*sin(i*24)+.071*cos(2*x),.147,.251,cream if i%3 else 'ffda81')
    for i in range(9):
        x=(i-4)*.266
        box(x,0,2.83,.265,1.356,.351,red if i%2==0 else cream,.023)
        disk(x,.646,2.697,.133,.114,red if i%2==0 else cream)
        disk(x,.696,2.881,.043,.027,ivory)

def projector():
    for s in [-1,1]:
        for t in [-1,1]:beam((s*.18,t*.12,1.561),(s*.689,t*.463,.048),.057,brass)
    post(0,0,1.321,.166,.672,ink)
    box(0,0,1.887,1.454,.767,.807,iron,.109)
    box(0,.393,1.88,1.271,.051,.627,ink,.035)
    for s in [-1,1]:
        x=s*.469
        disk(x,.011,2.655,.468,.406,ink)
        disk(x,.224,2.655,.453,.056,brass)
        for u,v in radial(6):disk(x+.278*u,.262,2.655+.319*v,.106,.056,ink)
        disk(x,.277,2.655,.062,.057,cream)
    for i,c in enumerate([silver,ink,brass,ivory]):
        post(.799+i*.123,0,1.88,[.212,.28,.31,.246][i],.157,c).rotation_euler.y=pi/2
    for i in range(5):box(-.43+i*.111,.436,1.882,.041,.019,.31,steel)
    disk(.337,.428,1.862,.144,.064,red)

def velvet():
    for x in [-1.129,0,1.129]:
        post(x,0,.067,.237,.134,brass)
        post(x,0,.648,.055,1.163,brass)
        post(x,0,1.086,.09,.115,walnut)
        orb(x,0,1.312,.132,.308,mustard)
    for s in [-1,1]:cord([(0,0,1.148),(s*.554,0,.769),(s*1.129,0,1.148)],'b71837',.068)

def reading():
    kit['armchair']()
    # A loose reading light with a linen shade.
    post(1.33,0,.052,.352,.104,walnut)
    post(1.33,0,1.075,.043,2.07,brass)
    litshade(1.33,0,1.918)
    books(-1.218,.167,0,4)
    mug(-1.203,.164,.463,green)

def ladder():
    box(0,-.25,1.712,2.68,.65,3.4,walnut,.036)
    for j in range(4):
        z=.166+.784*j
        box(0,.052,z,2.73,.578,.077,oak)
        spines(.012,.156,z+.041,17)
    for s in [-1,1]:
        box(1.294*s,0,1.649,.107,.864,3.224,wood)
        beam((.236+s*.401,.659,.054),(.236+s*.401,.328,3.466),.047,brass)
    for i in range(8):box(.236,.624-i*.041,.408+i*.394,.813,.106,.068,oak)
    box(0,-.058,3.412,2.818,.964,.167,oak,.022)

def letters():
    bench(2.413,1.284,1.089)
    books(.816,-.025,1.09,4)
    box(-.394,0,1.269,1.341,.972,.349,green,.078)
    box(-.394,-.279,1.518,1.32,.433,.429,'245e5b',.094)
    box(-.394,-.391,1.978,.986,.074,.868,cream,.016).rotation_euler.x=.145
    for i in range(4):box(-.397,-.338-i*.016,2.294-i*.091,.692,.022,.022,iron)
    box(-.394,-.12,1.789,1.501,.168,.143,ink,.051)
    for i in range(9):
        for j in range(3):post(-.905+i*.128,.035+.135*j,1.469,.047,.069,sand)
    box(-.39,.425,1.466,.718,.068,.067,cream)
    plant(.876,.114,.314,.749)

def takeout():
    bench(2.552,1.369,1.051)
    for i in range(2):
        for j in range([3,5][i]):
            x=(i-.5)*1.167
            z=1.149+j*.196
            box(x,0,z,1.086,1.086,.189,sand,.023)
            box(x,.546,z,1.082,.022,.066,red)
            box(x,0,z+.088,1.1,1.1,.037,cream)
            disk(x,.568,z,.073,.023,red)
            post(x,0,z+.112,.312,.019,red)
            post(x,0,z+.126,.194,.018,sand)
    for i in range(5):bottle(-.818+.413*i,.164,.318,[green,red][i%2])
    board(0,.672,.786,1.827,green,'TO GO')

def gumballs():
    post(0,0,.085,.436,.17,ink)
    post(0,0,.178,.371,.19,red)
    post(0,0,.636,.121,.855,silver)
    post(0,0,1.106,.433,.51,red)
    box(0,.426,1.1,.352,.117,.391,silver,.026)
    box(0,.491,1.16,.244,.039,.076,ink)
    disk(0,.536,1.073,.077,.06,iron)
    for i in range(6):
        r=.439+.082*sin(i*pi/5)
        for j,(u,v) in enumerate(radial(15)):
            orb(u*r,v*r,1.472+i*.153,.121,.247,[rose,aqua,red,mustard,cream,leaf,purple][(i*3+j)%7])
    for i in range(6):
        a=i*pi/3
        cord([(.679*cos(a)*sin(z*pi/14),.679*sin(a)*sin(z*pi/14),1.846+.741*cos(z*pi/14)) for z in range(3,12)],silver,.014)
    for i in [-1,1]:post(0,0,1.845+i*.51,.502,.104,silver)
    post(0,0,2.476,.427,.178,red)
    orb(0,0,2.613,.105,.171,brass)

def booth(meal='pizza'):
    c='bd2646' if meal=='pizza' else '199693'
    for s in [-1,1]:
        x=1.034*s
        box(x,.033,.452,.722,1.543,.799,walnut,.078)
        box(x,.033,.846,.751,1.569,.257,c,.077)
        box(1.314*s,0,1.222,.198,1.577,1.412,c,.094)
        box(1.322*s,0,1.77,.207,1.584,.104,sand,.031)
        for i in [-1,0,1]:box(1.193*s,.44*i,1.379,.067,.027,.734,sand)
    post(0,0,.649,.146,1.198,silver)
    box(0,0,1.241,1.285,1.751,.145,sand,.057)
    box(0,0,1.179,1.302,1.768,.052,red,.018)
    if meal=='pizza':
        placemat(0,.134,1.312,.558)
        post(0,.134,1.482,.499,.14,dough)
        post(0,.134,1.55,.433,.037,'ffcb51')
        for u,v in radial(7):post(.319*u,.14+.319*v,1.587,.084,.05,red)
        for s in [-1,1]:bottle(.328*s,-.608,1.318,green if s<0 else red)
    else:
        for s in [-1,1]:
            x=.277*s
            placemat(x,.284,1.314,.291)
            for i in range(4):post(x,.284,1.454+i*.087,.223,.079,dough)
            box(x,.284,1.795,.159,.154,.066,'ffdc60')
            mug(x,-.448,1.329,red if s==1 else aqua)

def pancakes():booth('pancakes')

def jukebox():
    box(0,0,1.224,1.698,1.107,2.414,'8e203e',.105)
    disk(0,0,2.309,.844,1.073,'8e203e')
    box(0,.524,1.223,1.368,.128,2.21,walnut,.094)
    for i,c in enumerate([brass,ink,ice,red]):
        r=.682-.103*i
        disk(0,.603+i*.024,2.231,r,.042,c)
    for i in range(13):
        a=i*pi/12
        beam((.32*cos(a),.716,2.26+.369*sin(a)),(.649*cos(a),.716,2.261+.751*sin(a)),.024,brass)
    for x in [-.723,.723]:
        post(x,.574,1.319,.096,1.916,ivory)
        for z in [.393,.69,1.979,2.236]:post(x,.572,z,.116,.096,brass)
    box(0,.612,1.018,1.04,.095,1.311,ink,.067)
    for i in range(7):box((i-3)*.136,.669,1.034,.049,.06,1.174,brass)
    for i in [-1,1]:box(0,.709,1.021,.076,.052,1.275,ice,.012,i*.707)
    box(0,.692,1.909,1.243,.127,.457,brass,.042)
    for i in range(6):box((i-2.5)*.184,.767,1.908,.124,.058,.239,cream if i%2 else pink)
    box(0,0,.153,1.884,1.311,.27,iron,.055)
    box(0,.663,.174,1.732,.057,.061,pink)

def shakes():
    cabinet(2.112,1.12,1.16)
    for i in range(8):box((i-3.5)*.239,.549,.704,.226,.041,.856,[cream,red][i%2])
    box(0,0,1.211,2.218,1.181,.117,silver,.034)
    for i,c in enumerate([rose,'b57c55','85dbc9']):
        x=(i-1)*.662
        post(x,0,1.306,.221,.077,cream)
        post(x,0,1.476,.073,.342,silver)
        post(x,0,1.815,.218,.502,c)
        for j in range(3):orb(x,0,2.071+.09*j,.217-.049*j,.183,cream)
        orb(x,0,2.343,.066,.142,red)
        beam((x+.111,0,2.037),(x+.212,.021,2.56),.023,red)
    board(0,.604,.699,1.812,ocean,'SHAKES')

def pastry():
    box(0,0,.394,2.561,1.344,.78,'c44d68',.076)
    for i in range(9):box(.269*(i-4),.678,.369,.077,.031,.467,sand)
    box(0,-.555,1.409,2.471,.153,1.369,wood)
    for i in range(2):
        z=.811+i*.638
        box(0,0,z,2.623,1.361,.078,brass)
        box(0,0,z+.043,2.49,1.23,.052,sand)
        for j in range(5):
            x=(j-2)*.461
            for y in [-.183,.321]:
                if i==0:
                    orb(x,y,z+.215,.212,.238,dough)
                    hoop(x,y,z+.301,.122,[rose,walnut,cream][j%3],.078)
                else:
                    post(x,y,z+.22,.15,.241,[rose,green,red][j%3])
                    for t in range(3):orb(x,y,z+.351+t*.076,.173-t*.038,.152,cream)
                    orb(x,y,z+.526,.054,.103,red)
    for s in [-1,1]:
        for t in [-1,1]:post(s*1.236,t*.62,1.569,.042,1.569,brass)
    box(0,-.396,2.361,2.668,.611,.168,'ff9b93',.053)
    box(0,-.104,2.273,2.529,.058,.061,ivory)
    for s in [-1,1]:
        box(s*1.241,0,2.344,.091,1.344,.083,brass)
        box(0,s*.642,2.344,2.552,.087,.082,brass)
    lamp(0,-.021,2.137,'ffbc85',16)
    board(0,.692,.406,1.717,'913553','PATISSERIE')

def baguettes():
    for j in [-1,1]:
        x=.508*j
        for i in range(7):post(x,0,.119+i*.157,.418+i*.012,.161,oak if i%2 else wood)
        for i in range(5):
            u=x+.217*sin(2.4*i)
            v=.262*cos(i*2.4)
            h=1.607+.181*sin(i*2)
            ob=orb(u,v,h,.148,1.737,dough)
            ob.rotation_euler.y=.116*sin(i)
            for k in range(3):box(u+.045*k*sin(i),v+.134,h+.198*k,.181,.042,.063,sand,.024,.418)
    board(0,.493,.74,1.253,walnut,'BREAD')

def mixer():
    bench(2.528,1.302,1.117)
    x=-.557
    box(x,0,1.241,1.184,.796,.244,green,.096)
    box(x-.384,0,1.89,.391,.662,1.349,green,.126)
    box(x+.058,0,2.428,1.287,.791,.472,aqua,.161)
    box(x+.06,.39,2.434,.949,.03,.071,silver)
    disk(x-.331,.422,2.462,.086,.048,ink)
    post(x+.274,0,2.018,.039,.491,silver)
    orb(x+.274,0,1.65,.411,.573,steel)
    post(x+.274,0,1.796,.388,.091,silver)
    post(x+.274,0,1.855,.359,.041,sand)
    for i in range(3):orb(.736,.306*i-.34,1.268,.179,.291,sand)
    for i in [-1,1]:post(.513*i,.122,.659,.382,.641,cream)
    for i in [-1,1]:post(.513*i,.122,.986,.397,.092,wood)

def flower(x,y,z,c):
    orb(x,y,z+.043,.078,.157,mustard)
    for u,v in radial(5):orb(x+.097*u,y+.097*v,z,.082,.172,c)

def cart():
    for s in [-1,1]:
        x=s*.854
        disk(x,.547,.415,.332,.083,wood)
        ring(x,.609,.415,.322,brass,.037)
        disk(x,.641,.415,.087,.053,sand)
        post(x,-.442,.369,.063,.72,green)
        for y in [-.464,.217]:post(s*1.127,y,1.793,.043,2.547,wood)
    box(0,0,.945,2.502,1.125,.626,green,.046)
    for i in range(9):
        x=(i-4)*.297
        c=cream if i%2 else '399e70'
        box(x,-.194,3.073,.296,.972,.171,c,.021).rotation_euler.x=.07
        disk(x,.322,2.93,.146,.074,c)
        box(x,.28,3.032,.296,.06,.181,c)
    for i in range(4):
        x=(i-1.5)*.521
        post(x,0,1.48,.228,.536,'cf714f')
        post(x,0,1.741,.238,.083,sand)
        for j in range(4):
            u=x+.206*sin(2.399*j)
            v=.146+.247*cos(2.399*j)
            z=1.869+.105*j
            beam((x,0,1.692),(u,v,z),.021,leaf)
            flower(u,v,z,[rose,'eee5a6','b888ed','ff8047'][i])
    board(0,.604,.973,1.39,walnut,'BLOOM')

def potting():
    bench(2.448,1.213,1.148)
    for i in range(3):
        x=.764*(i-1)
        for j in range(i+1):post(x,.017,.456+.166*j,.226,.297,'ce7049')
        post(x,0,.608+.171*i,.253,.087,wood)
    plant(-.81,0,1.156,1.224)
    plant(-.016,.181,1.156,.742)
    box(.632,.036,1.216,.587,.813,.13,walnut)
    for s in [-1,1]:
        box(.653+.109*s,.023,1.319,.11,.579,.083,red if s>0 else green,.022)
        orb(.66+.108*s,-.26,1.311,.119,.119,silver,1.44)
    box(0,-.523,1.382,2.387,.138,.394,wood)

def watering():
    post(-.376,0,.472,.398,.899,aqua)
    post(-.376,0,.894,.341,.047,ink)
    ring(-.376,0,.992,.382,green,.048)
    beam((-.237,0,.285),(.269,0,1.074),.086,aqua)
    disk(.269,0,1.074,.158,.148,brass).rotation_euler.y=.677
    for x in [.497,.873]:
        post(x,-.121,.483,.171,.958,mustard)
        post(x,-.121,.957,.188,.057,walnut)
        orb(x,.113,.197,.183,.379,mustard,1.87)
        box(x,.113,.074,.376,.686,.119,wood,.038)

def roaster():
    cabinet(2.416,1.107,1.115)
    for i in [-1,1]:
        x=.556*i
        box(x,0,1.214,.821,.847,.213,iron,.047)
        box(x,-.134,1.681,.642,.554,1.036,green if i>0 else red,.109)
        disk(x,.154,1.906,.163,.058,silver)
        disk(x,.201,1.904,.09,.036,ink)
        post(x,0,2.511,.341,.623,'653829')
        for j in range(13):
            a=j*2.398
            orb(x+.256*cos(a),.256*sin(a),2.387+j*.031,.106,.132,wood if j%2 else walnut,.72)
        post(x,0,2.865,.376,.098,iron)
        post(x,.312,1.44,.171,.241,silver)
    board(0,.604,.751,1.864,walnut,'HOUSE BLEND')

def loveseat():
    legs(2.284,1.116,.229)
    box(0,0,.511,2.634,1.354,.729,'435962',.145)
    box(0,-.522,1.157,2.565,.38,1.531,'216d6e',.156)
    for s in [-1,1]:
        box(.536*s,.023,.878,1.041,1.135,.284,green,.127)
        box(1.153*s,.023,.864,.323,1.39,.949,'216d6e',.13)
        box(.708*s,-.134,1.347,.586,.436,.594,mustard if s>0 else rose,.123,s*.298)
    books(0,.241,1.026,2)

def cafecrate():
    bench(2.283,1.129,.938)
    for i in range(3):
        x=(i-1)*.637
        box(x,-.123,1.434,.543,.543,.997,oak,.099)
        box(x,-.123,1.923,.603,.122,.164,walnut,.038)
        box(x,.153,1.477,.449,.031,.451,[red,green,blue][i])
        disk(x,.18,1.488,.132,.025,sand)
        mug(x,.348,.947,cream)
    for i in [-1,1]:books(.488*i,0,.317,4)

def tires():
    box(0,0,.083,2.455,.996,.166,iron,.077)
    for i in range(2):
        x=i*.589-.574;y=.193*i-.146
        for j,(r,c) in enumerate([(.778,ink),(.682,silver),(.644,iron)]):
            ring(x,y,1.022,r,c,[.096,.031,.02][j])
        for u,v in radial(14):beam((x,y,1.022),(x+.662*u,y,1.022+.765*v),.012,steel)
        disk(x,y,1.022,.087,.308,brass)
    post(.976,.138,.696,.088,1.209,red)
    post(.976,.138,1.496,.033,.542,silver)
    box(.976,.138,1.797,.496,.126,.117,ink,.042)
    disk(.976,.218,1.19,.121,.115,cream)
    cord([(.976,.186,.22),(.732,.496,.321),(.94,.492,1.041),(.76,.221,1.511)],ink,.028)

def helmet(x,y,z,c):
    orb(x,y,z+.209,.387,.541,c,1.118)
    box(x,y+.332,z+.18,.663,.236,.142,ink,.056)
    for s in [-1,0,1]:box(x+s*.133,y,z+.477-.044*abs(s),.056,.467,.034,iron,.017)
    cord([(x-.295,y+.046,z+.148),(x,y+.114,z-.019),(x+.295,y+.046,z+.148)],ink,.029)

def helmets():
    for i in range(3):
        z=.192+i*.862
        box(0,0,z,2.548,1.042,.092,oak)
        for j in range(3):helmet((j-1)*.787,.044,z+.087,(palette+[aqua,'ff672c'])[3*i+j])
    for s in [-1,1]:box(1.27*s,0,1.34,.113,1.065,2.661,ocean)
    board(0,0,2.747,2.708,ink,'HELMETS')

def repair():
    for s in [-1,1]:
        for t in [-1,1]:disk(.963*s,.452*t,.199,.165,.164,ink)
    box(0,0,.961,2.379,1.09,1.326,red,.056)
    for j in range(4):
        z=.526+j*.291
        box(-.328,.56,z,1.519,.06,.239,'b52136')
        box(-.328,.621,z+.047,.927,.077,.048,silver)
    box(.779,.568,.975,.573,.067,1.136,iron)
    box(0,0,1.681,2.514,1.189,.134,ink)
    box(0,-.474,2.488,2.367,.123,1.558,blue)
    for i in range(6):
        x=-.913+.297*i
        ring(x,-.34,3.004-.059*i,.099,silver,.029)
        box(x,-.34,2.522,.074,.058,.813-.119*i,silver)
        box(x,-.34,2.171+.061*i,.119,.081,.287,mustard if i%2 else red)
    helmet(-.664,.037,1.777,mustard)
    bottle(.682,.138,1.75,'459bdc')
    bottle(.937,-.082,1.75,'fe5938')

def gear(x,y,z,r,c):
    ring(x,y,z,r,c,.048)
    disk(x,y,z,r*.23,.117,c)
    for i,(u,v) in enumerate(radial(12)):
        if i%2==0:beam((x,y,z),(x+r*u,y,z+r*v*1.155),.032,c)
        box(x+(r+.033)*u,y,z+(r+.033)*1.155*v,.107,.089,.113,c,.009,i*pi/6)

def longcase():
    box(0,0,.193,1.376,1.053,.377,walnut,.074)
    box(0,0,1.808,1.177,.892,3.255,wood,.066)
    box(0,.417,1.41,.799,.086,1.935,walnut)
    for s in [-1,1]:
        post(s*.507,.434,1.425,.076,2.113,oak)
        post(s*.231,.494,1.89,.021,1.204,brass)
        post(s*.231,.493,1.601+.307*s,.083,.454,brass)
    beam((0,.594,2.587),(.097,.594,1.004),.037,brass)
    disk(.097,.62,.894,.238,.083,brass)
    box(0,0,2.998,1.418,.994,1.284,walnut,.091)
    disk(0,0,3.454,.664,.91,walnut)
    disk(0,.538,3.053,.585,.09,brass)
    disk(0,.596,3.053,.518,.05,cream)
    for u,v in radial(12):disk(.431*u,.632,3.053+.499*v,.032,.019,walnut)
    for u,v in [(-.27,.104),(.117,.409)]:beam((0,.666,3.053),(u,.666,3.053+v),.031,ink)
    for s in [-1,1]:orb(.547*s,0,3.76,.109,.282,brass)

def orrery():
    post(0,0,.153,.747,.305,walnut)
    post(0,0,.71,.396,.976,wood)
    for z in [.294,1.103,1.28]:post(0,0,z,.589,.084,brass)
    post(0,0,1.236,.953,.192,walnut)
    post(0,0,1.378,.873,.096,ocean)
    post(0,0,1.874,.052,.926,brass)
    orb(0,0,2.419,.292,.682,gold)
    for j,(r,c,a) in enumerate([(.481,aqua,1.722),(.692,rose,3.243),(.936,blue,-.348)]):
        z=2.293-.271*j
        hoop(0,0,z,r,brass)
        x,y=r*cos(a),r*sin(a)
        beam((0,0,z),(x,y,z),.023,brass)
        orb(x,y,z,.135+.026*j,.316+.058*j,c)
        if j==2:hoop(x,y,z,.269,sand)

def horology():
    bench(2.628,1.207,1.129)
    box(0,-.414,1.932,2.438,.156,1.704,walnut,.063)
    for x,z,r in [(-.596,2.163,.404),(.193,1.954,.312),(.817,2.343,.218)]:
        gear(x,-.299,z,r,brass)
    for i in range(2):clock(.184+i*.668,.189,1.545)
    litshade(-.834,.164,1.14)
    books(.66,.026,.32,4)
    books(-.426,.012,.32,3)

def telescope():
    for u,v in radial(3):
        beam((u*.076,v*.076,1.906),(u*.797,v*.797,.064),.062,wood)
        beam((0,0,1.026),(u*.428,v*.428,1.026),.027,brass)
    post(0,0,1.901,.139,.571,iron)
    for a,b,r,c in [(-1.111,-.648,.089,iron),(-.758,-.154,.138,brass),(-.157,.918,.211,oak),(.839,1.168,.266,brass),(1.136,1.238,.231,ocean)]:
        beam((a,0,2.203+.452*a),(b,0,2.203+.452*b),r,c)
    for u in [-.673,-.184,.449,.835]:
        beam((u,0,2.203+.452*u),(u+.073,0,2.236+.452*u),.239 if u>-.4 else .149,ink)
    beam((1.229,0,2.759),(1.251,0,2.769),.132,aqua)
    disk(0,.12,2.109,.147,.122,iron)

def wheel():
    box(0,0,.169,2.199,.916,.325,walnut,.061)
    box(0,-.158,.783,.414,.408,1.526,wood)
    z=1.569
    ring(0,.059,z,.812,wood,.099)
    ring(0,.145,z,.829,brass,.023)
    for u,v in radial(8):
        beam((0,.063,z),(u*1.089,.063,z+1.253*v),.052,oak)
        orb(u*1.027,.063,z+1.186*v,.097,.219,wood)
    disk(0,.078,z,.29,.248,brass)
    disk(0,.243,z,.166,.091,walnut)
    board(0,.461,.251,1.428,ocean,'NORTH')

def lifejackets():
    box(0,0,.104,2.514,1.181,.207,wood)
    for i in range(3):
        x=.792*(i-1)
        post(x,-.24,1.033,.136,1.736,wood)
        post(x,-.239,1.794,.167,.126,cream)
        for k in range(3):hoop(x,-.24,1.285+k*.079,.158,oak,.041)
    for j in range(2):
        x=(j-.5)*1.15
        ring(x,.201,.961,.456,'ed4328',.139)
        for u,v in radial(4):beam((x+.456*u-.104*v,.201,.961+.528*v+.12*u),
                                (x+.456*u+.104*v,.201,.961+.528*v-.12*u),.144,cream)
    cord([(-.796,-.24,1.489),(0,-.24,1.057),(.797,-.24,1.499)],sand,.041)

# Width, depth and height before turning the wall displays.
specs={
    'guitar':[2.46,1.08,3.36],
    'listen':[2.65,1.4,2.66],
    'speakers':[1.9,1.1,1.95],
    'popcorn':[2.4,1.49,3.05],
    'projector':[2.33,1.1,3.24],
    'velvet':[2.74,0.54,1.5],
    'ladder':[2.83,1.46,3.55],
    'reading':[3.24,1.62,3.08],
    'letters':[2.42,1.32,2.43],
    'takeout':[2.57,1.41,2.18],
    'booth':[2.85,1.77,2.03],
    'gumballs':[1.41,1.41,2.73],
    'jukebox':[1.9,1.6,3.34],
    'pancakes':[2.85,1.77,2.05],
    'shakes':[2.23,1.3,2.61],
    'pastry':[2.69,1.53,2.36],
    'baguettes':[2.06,1.07,2.7],
    'mixer':[2.55,1.33,2.74],
    'cart':[2.7,1.54,3.19],
    'watering':[2.22,1.02,1.53],
    'potting':[2.48,1.23,2.69],
    'roaster':[2.44,1.17,2.94],
    'loveseat':[2.65,1.48,1.99],
    'cafecrate':[2.3,1.16,2.04],
    'repair':[2.54,1.34,3.3],
    'tires':[2.46,1.11,2.13],
    'helmets':[2.73,1.08,3.02],
    'longcase':[1.45,1.38,4.26],
    'orrery':[2.36,2.05,2.84],
    'horology':[2.66,1.26,2.83],
    'wheel':[2.28,1.07,2.92],
    'telescope':[2.74,1.59,3.06],
    'lifejackets':[2.54,1.22,1.93],
}
east=["guitar","popcorn","ladder","takeout","jukebox","pastry","cart","roaster","repair","longcase","wheel"]

def footprint(key):
    w,d,h=specs[key]
    return (d,w,h) if key in east else (w,d,h)

def build(key):
    start('Town - '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=9
    sc.cycles.max_bounces=3
    globals()[key]()
    if key in east:
        turn=Matrix.Rotation(pi/2,4,'Z')
        for ob in sc.objects:ob.matrix_world=turn @ ob.matrix_basis
    w,d,h=footprint(key)
    light(-2,3,6,359,'ffe2c0',5,True)
    light(4,0,5,348,'d2e6ff',5,True)
    light(-4,-2,6,325,'e2c2ff',5,True)
    camera(sc,key,w+d+.64,h+(w+d)/sqrt(3)+.64,h/2)
    sc.render.filepath='//../isometric-assets/venues/'+key
    sc['fixture']=key
    return sc

def render(scene):
    target=out/scene['fixture']
    scene.render.filepath=str(target)
    bpy.ops.render.render(scene=scene.name,write_still=True)
    print('Finished',target.name,flush=True)

def save(scenes):
    bpy.data.libraries.write(str(here/'Pocket-Town-Furniture.blend'),set(scenes),fake_user=True,compress=True)
    print('Exported',[(s.name,len(s.objects)) for s in scenes])

def gallery(scenes):
    # Instances use the same editable meshes as the individual sprite scenes.
    start('Maple Street - Furnishings')
    display=bpy.context.scene
    display.cycles.samples=8
    display.cycles.max_bounces=3
    by_key={s['fixture']:s for s in scenes}
    keys=list(specs)
    rows=[keys[i:i+6] for i in range(0,len(keys),6)]
    for row,keys in enumerate(rows):
        for i,k in enumerate(keys):
            group=bpy.data.collections.new(k.title()+' assembly')
            for ob in by_key[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:group.objects.link(ob)
            inst=bpy.data.objects.new(k.title(),None)
            display.collection.objects.link(inst)
            inst.instance_type='COLLECTION'
            inst.instance_collection=group
            across=(i-(len(keys)-1)/2)*5.96
            depth=(row-2.5)*10.5
            x,y=(depth+across)/2,(depth-across)/2
            inst.location=pos(x,y,0)
            w,d,_=footprint(k)
            box(x,y,-.155,w+.26,d+.26,.268,walnut,.056)
            box(x,y,-.051,w+.22,d+.22,.043,'de985a',.014)
    box(0,0,-.49,65,65,.37,'202139')
    light(-3,5,15,3480,'ffdacf',14,True)
    light(6,-5,14,2970,'9acbff',13,True)
    light(-5,-3,8,2460,'dd9bff',11,True)
    for material in bpy.data.materials:
        if not material.node_tree:continue
        node=next((n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if node:material.diffuse_color=node.inputs['Base Color'].default_value
    data=bpy.data.cameras.new('Lineup')
    data.type='ORTHO'
    data.ortho_scale=40/sqrt(2)
    cam=display.camera=bpy.data.objects.new('Lineup',data)
    display.collection.objects.link(cam)
    axis=Vector((1,-1,1))
    cam.location=pos(0,0,1.58)+axis*36
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    display.render.resolution_x,display.render.resolution_y=1900,1900
    display.render.image_settings.file_format='PNG'
    display.render.filepath='//Town-Furniture.png'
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
    target=here/'Pocket-Town-Furniture.blend'
    # Blender keeps an open library path reserved, even when appending.
    import shutil
    source=here.parent/'.preview-tools'/'town-furniture-library.blend'
    source.parent.mkdir(exist_ok=True)
    shutil.copyfile(target,source)
    with bpy.data.libraries.load(str(source),link=False) as (src,dst):
        dst.scenes=[name for name in src.scenes if name.startswith('Town - ')]
    assert len(dst.scenes)==len(specs)
    sc=gallery(dst.scenes)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    sc.render.filepath=str(here/'Town-Furniture.png')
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
    print(json.dumps({k:footprint(k) for k in specs}))
