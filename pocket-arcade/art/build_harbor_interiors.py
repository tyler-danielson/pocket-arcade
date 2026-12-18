"""Walk-in Harbor locations. Build in Blender with -- model, then -- render or -- all for both."""
import bpy, sys, runpy
from pathlib import Path
from mathutils import Matrix, Vector
from math import sin,cos,sqrt,pi
from random import Random
here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'venues'
library=here/'Pocket-Harbor-Interiors.blend'
kit=runpy.run_path(str(here/'build_town_furniture.py'),init_globals={'targets':['tools']})
for key in 'start pos box light roundpart orb cord post disk beam lamp sign camera hoop ring bottle board mug plant legs bench placemat flower'.split():
    globals()[key]=kit[key]
dark='2b2430'; oak='bd7545'; walnut='62352c'; gold='df9f44'; white='fff0cd'; teal='156369'
mint='65c7b9'; brick='a34937'; navy='233857'; olive='52774a'; red='ce393a'; glass='80c7e3'
bulb='ffdc83:4'; leaf='589954'; lemon='f4b626'; blue='287ab0'; pink='eb677e'
rooms={
 'sunup':("SUNUP  KITCHEN",'f6d9b1','348981','d79e6e','f59672','DELI   /   BAKERY'),
 'solana':('S O L A N A','c28661',navy,walnut,'bf8037','TAPAS   /   PAELLA'),
 'copperpot':('COPPER BISTRO','8b4331','374937','a96336','755034','FARM   /   TABLE'),
 'bayou':("Bayou",'ffda7a','598877','ce925f','b23c38','CREOLE  CAFE'),
 'bluefin':('BLUEFIN','24374a','127172','ad7243','b7464f','TACOS   /   RAMEN'),
 'millhouse':('THE  MILL','803c2c','243c32','764333','422926','MERCANTILE     1900'),
 'moonlit':('MOONLIT   COFFEE','efe6d5','364852','94949a','486c64','ROASTERY   /   CAFE'),
 'ecc':('HARBOR  COMMUNITY  CENTER','d2e5e6','15567b','d8c899','208fab','GUEST  SERVICE')
}
def blossoms(x,y,z,col):
    post(x,y,z+.14,.094,.28,teal)
    for i in range(5):
        a=i*2.4;xx=x+.145*cos(a); yy=y+.145*sin(a); h=z+.49+.071*(i%3)
        beam((x,y,z+.2),(xx,yy,h),.016,olive)
        orb(xx,yy,h,.084,.185,col if i%2 else white)
        orb(xx,yy+.057,h+.042,.041,.083,lemon)

def landscape(x,y,z,w):
    box(x,y,z,w,.097,1.47,'6096b6')
    disk(x+w*.26,y+.06,z+.32,.235,.032,'ffbf73:1')
    for i in range(17):
        t=i/16
        for row,c in enumerate(['5c6290',navy,teal]):
            h=.82+.234*sin(t*12+row*2)+.122*cos(i*1.49)-row*.20
            box(x+w*(t-.5)*.936,y+.09+.052*row,z-.72+h/2,w*.061,.061,h,c)
    for s in (-1,1):
        box(x+s*w*.5,y+.18,z,.077,.096,1.6,oak)
        box(x,y+.18,z+s*.77,w+.052,.096,.081,oak)

def wallart(k):
    # Different sight lines through the long wall of each cutaway.
    if k in ('bluefin','moonlit'):
        # Relief mural, drawn in the plane of the left wall.
        if k=='bluefin':
            for i in range(11):
                a=i*2.4;y=-4.1+2.97*cos(a);z=3+.82*sin(a)
                for j in range(6):
                    t=j*pi/3
                    orb(-4.84,y+.33*cos(t),z+.38*sin(t),.211,.49,[pink,'e66b42','54ae9d'][i%3],1.09)
                orb(-4.72,y,z,.16,.36,lemon)
        else:
            orb(-4.89,-3.22,3.73,.56,1.24,'e69145',1)
            for i in range(33):
                y=-7.74+.236*i
                for j,c in enumerate(['507d9a',navy,'256364']):
                    h=1.1+.8*abs(sin((i+3*j)*.197))+.165*sin(i*.83+j)-.41*j
                    box(-4.89+j*.06,y,1.39+h/2,.082,.25,h,c)
                    if j==0 and h>1.76:box(-4.84,y,1.39+h,.071,.247,.167,white)
        return
    for i,y in enumerate([-6.61,-4,-1.39]):
        if k in ('millhouse','copperpot') and i!=2:
            if k=='millhouse':
                for a in range(10):
                    beam((-4.72,y,3.07),(-4.72,y+.84*cos(a*pi/5),3.07+.97*sin(a*pi/5)),.046,oak)
                cord([(-4.72,y+.86*cos(a*pi/16),3.07+.99*sin(a*pi/16)) for a in range(33)],gold,.074)
                orb(-4.72,y,3.07,.19,.42,walnut)
            else:
                for j in (-1,0,1):
                    u=y+j*.63
                    beam((-4.74,u,2.17),(-4.74,u+.19,4.1),.05,oak)
                    box(-4.74,u,2.26,.09,.42,.43,'69655a',.065)
                    box(-4.74,u+.19,4.07,.09,.42,.087,walnut)
            continue
        frame=white if k in ('bayou','sunup','ecc') else dark
        box(-4.88,y,2.99,.132,2.31,2.83,frame)
        for j,c in enumerate(['567d60','85a698','ffd39e','a0cee8']):
            box(-4.783,y,2.08+j*.623,.045,2.108,.626,c+':.68')
        for j in [-1,0,1]:box(-4.7,y+.964*j,3.04,.073,.058,2.65,frame)
        box(-4.695,y,3.47,.082,2.16,.078,frame)
        box(-4.753,y,1.68,.36,2.329,.142,frame)
        if k=='bayou':
            for j in range(11):box(-4.58,y+(j-5)*.196,4.024,.38,.197,.492,red if j%2 else white,.04)
        if k=='solana':
            for j in range(8):box(-4.597,y+(j-3.5)*.28,2.17,.054,.038,.942,dark)
            box(-4.59,y,2.666,.082,2.139,.069,dark)
        if k=='ecc':beam((-4.665,y-1.04,1.79),(-4.665,y+1.04,4.17),.044,white)
def room(k):
    label,wall,trim,floor,rug,sub=rooms[k]
    tiles=k in ('sunup','ecc','moonlit')
    box(0,-4,-.166,10.44,8.44,.297,trim,.075)
    box(0,-4,-.053,10,8,.1,floor)
    for i in range(1,8 if tiles else 16):
        y=-i*(1 if tiles else .5)
        box(0,y,0,10,.018,.01,'776963' if tiles else walnut,0)
        if not tiles:
            for j in range(3):box(-4.41+3.12*j+.69*(i%4),y+.25,0,.021,.5,.012,walnut,0)
    if tiles:
        for j in range(-4,5):box(j,-4,0,.017,8,.01,'776963',0)
    if k=='sunup':
        for i in range(8):
            for j in range(10):
                if (i+j)%2:box(j-4.5,-i-.5,.007,.988,.988,.011,'ffe9bd',0)
    for y,d in [(-8.08,.23),(-4,8.19)]:
        back=d<1
        for z,h,c in [(2.49,5,wall),(.68,1.36,trim),(.16,.28,dark),(1.37,.108,oak),(4.93,.25,oak if k=='ecc' else walnut)]:
            dx=.25 if c==wall else .36
            box(0 if back else -5.08,y,z,10.38 if back else dx,dx if back else d,h,c)
    if k in ('copperpot','millhouse','solana'):
        for j in range(10):
            for i in range(12):
                x=-4.6+i*.809+.36*(j%2)
                box(x,-7.93,1.593+.334*j,.776,.077,.304,[brick,'87422e','bc6448','91402d'][(i*7+j*3+i*j)%4],.012)
    if k in ('millhouse','copperpot'):
        for j in range(10):box(-4.94,-4,1.593+j*.334,.102,7.7,.03,'73372c')
    for i in (-1,1):
        box(i*4.58,-7.67,2.59,.241,.39,4.85,oak if k=='ecc' else walnut,.034)
    wallart(k)
    for i in range(3):
        x=[-3.5,0,3.5][i]
        if k=='ecc':
            box(x,-7.58,2.25,2.811,.166,3.8,'5e9fb6')
            for s in (-1,0,1):box(x+s*1.28,-7.4,2.28,.095,.1,3.88,white)
            box(x,-7.4,2.86,2.65,.147,.095,white)
        elif k in ('solana','bayou','moonlit') and i!=1:landscape(x,-7.753,2.72,1.83)
        elif k=='bluefin':
            for j in range(3):
                u=x+(j-1)*.52
                box(u,-7.63,2.55,.463,.46,.74,[mint,red,gold][j])
                disk(u,-7.381,2.61,.123,.054,dark)
                for s in [-1,1]:box(u+s*.139,-7.627,2.996,.389,.55,.093,oak,.015,-s*.54)
        elif k in ('sunup','copperpot','moonlit','bayou'):
            box(x,-7.733,2.57,2.29,.11,1.555,walnut)
            box(x,-7.652,2.57,2.16,.061,1.414,'263632')
            for j,line in enumerate({'sunup':['SANDWICHES','SOUP   /   SALAD','CUPCAKES'],'copperpot':['HARVEST','LOCAL GREENS','TODAY’S SOUP'],'moonlit':['POUR OVER','ESPRESSO','COLD BREW'],'bayou':['BEIGNETS','EGGS SARDOU','BISCUITS']}[k]):
                sign(line,x,-7.61,3-j*.398,.181,white if j else 'ffba55:1.2')
        else:
            for z in (1.64,2.53):
                box(x,-7.541,z,2.282,.51,.121,walnut)
                for j in range(6):bottle(x+(j-2.5)*.344,-7.47,z+.07,[teal,brick,'698052',gold][(j+i)%4])
    # Branded lintel and pendant lighting.
    width=6.1 if k=='ecc' else 5.44
    box(0,-7.218,4.21,width,.261,1.144,trim,.093)
    for s in (-1,1):box(0,-7.075,4.21+s*.531,width-.127,.044,.05,gold)
    sign(label,0,-7.06,4.373,min(.57,1.44*width/len(label)),'fff1c3:1.24')
    sign(sub,0,-7.06,3.926,.202,'ffd078:1.14')
    for i in (-1,1):
        x=i*2.91
        beam((x,-7.98,4.97),(x,-5.92,4.97),.115,oak if k=='ecc' else walnut)
        post(x,-6.24,4.51,.029,.944,dark)
        orb(x,-6.24,3.752,.226,.51,bulb)
        if k!='ecc':
            for j in range(5):post(x,-6.24,3.89+j*.074,.389-.053*j,.089,gold if not j else trim)
        lamp(x,-6.24,3.55,'ffc475',55)
    if k in ('solana','millhouse','bluefin'):
        for i in range(19):
            x=-4.5+i*.5;z=4.94-.52*abs(sin(i*pi/9))
            if i:beam((x-.5,-5.28,last),(x,-5.28,z),.014,dark)
            orb(x,-5.28,z-.084,.058,.161,bulb);last=z
    box(0,-6.68,.678,5.37,1.381,1.296,trim,.082)
    for i in range(23):
        box((i-11)*.228,-5.982,.669,.092,.055,1.204,oak if k in ('moonlit','copperpot','millhouse') else trim)
    box(0,-6.66,1.38,5.63,1.563,.186,white if k in ('ecc','bayou','copperpot') else oak,.052)
    for z in [.167,1.192]:box(0,-5.942,z,5.29,.061,.057,gold)
    if k=='ecc':
        for i in (-1,1):
            x=i*1.52
            box(x,-6.61,1.79,.13,.12,.68,dark)
            box(x,-6.587,1.99,.92,.098,.623,dark,.039)
            box(x,-6.521,1.99,.82,.061,.524,'2e7dad:1')
        sign('CHECK IN',0,-5.904,.682,.363,white)
    elif k in ('moonlit','sunup','bayou'):
        box(-1.33,-6.641,1.887,1.52,.817,.806,trim,.086)
        box(-1.33,-6.199,1.829,1.3,.041,.46,dark)
        for i in range(4):
            x=-1.852+i*.346
            post(x,-6.666,2.39,.131,.238,white)
            post(x,-6.666,2.517,.11,.031,walnut)
            disk(x,-6.149,1.933,.079,.055,gold)
        blossoms(1.821,-6.42,1.481,pink)
    elif k=='millhouse':
        for i in range(5):
            x=(i-2)*.577
            post(x,-6.498,1.91,.071,.87,gold)
            box(x,-6.333,2.21,.109,.46,.112,white)
            post(x,-6.11,2.379,.057,.41,[brick,teal,olive][i%3])
    else:
        for j in (-1,1):
            blossoms(j*2.1,-6.46,1.475,pink if k!='solana' else white)
            placemat(j*1.06,-6.401,1.479,.315)
            orb(j*1.06,-6.42,1.629,.21,.22,lemon)
    for s in (-1,1):
        box(s*1.491,-3.26,.008,.052,4.47,.017,rug)
        for i in range(10):box(s*1.376,-1.239-.458*i,.013,.128,.069,.017,rug)

sets={"sunup":["cupcakes","sandwiches","sunupTable"],"solana":["terraceVines","paella","tapas"],"copperpot":["harvest","farmTable","herbs"],"bayou":["jazz","brunch","beignets"],"bluefin":["cottonwood","noodles","tacos"],"millhouse":["casks","barrelTable","press"],"moonlit":["coffeeBags","filterBar","laptop"],"ecc":["flume","pinnacle","spin"]}
tall={'cottonwood':4.9,'pinnacle':4.51,'flume':4.21,'terraceVines':3.89,'casks':3.48,'coffeeBags':3.55,'jazz':3.64,'harvest':3.38,'press':3.32}
specs={k:(2.8,2.32,tall.get(k,2.72)) for group in sets.values() for k in group}
def chair(x,y,col):
    for i in (-1,1):
        for j in (-1,1):post(x+.253*i,y+.228*j,.362,.042,.716,walnut)
    box(x,y,.723,.686,.688,.186,col,.063)
    side=1 if x>0 else -1
    box(x+side*.303,y,1.17,.126,.726,.94,col,.054)
def table(k):
    col={'sunupTable':teal,'brunch':olive,'beignets':olive,'laptop':'a96437','tapas':navy,'paella':navy}.get(k,walnut)
    if k in ('noodles','tacos'):
        box(0,-.698,.455,2.56,.749,.888,'cd892f',.122)
        box(0,-.959,1.085,2.58,.239,1.85,'e5a12e',.11)
        for i in range(10):box((i-4.5)*.244,-.843,1.45,.137,.067,.797,'efa839',.035)
        box(0,.372,1.023,2.324,1.132,.168,oak,.061)
        for x in [-.893,.893]:post(x,.38,.484,.077,.974,walnut)
        for x in [-.563,.563]:
            if k=='noodles':
                orb(x,.33,1.242,.399,.359,navy)
                post(x,.33,1.399,.373,.044,'e89447')
                for i in range(4):hoop(x,.33,1.436,.068*(i+1),white,.02)
                orb(x-.169,.277,1.47,.124,.059,white)
                orb(x-.169,.277,1.502,.072,.033,lemon)
                for dy in [-.05,.05]:beam((x+.04,.31+dy,1.49),(x+.37,.64+dy,1.91),.023,walnut)
            else:
                placemat(x,.32,1.111,.408)
                for i in [-1,0,1]:
                    u=x+i*.216
                    orb(u,.326,1.354,.106,.392,lemon,2.48)
                    for j,c in enumerate([olive,brick,teal]):orb(u,.19+j*.139,1.534,.079,.082,c)
        return
    if k=='barrelTable':
        barrel(0,0,0,.614,1.247)
    else:
        post(0,0,.089,.477,.105,dark)
        post(0,0,.63,.099,1.171,dark)
    chair(-.992,0,col);chair(.992,0,col)
    cloth=red if k in ('beignets','brunch') else oak
    if k in ('laptop','barrelTable','sunupTable'):post(0,0,1.235,.796,.157,oak)
    else:box(0,0,1.235,1.37,1.827,.177,cloth,.049)
    if k in ('paella','tapas','farmTable'):
        for s in [-1,1]:
            box(.465*s,-.46,1.346,.187,.586,.049,navy if k!='farmTable' else olive)
            post(.485*s,.613,1.45,.073,.265,glass)
    if k=='paella':
        post(0,0,1.434,.495,.189,dark)
        post(0,0,1.534,.467,.044,lemon)
        for i in range(17):orb(.362*cos(2.4*i),.346*sin(i*2.78),1.58,.061,.114,[red,olive,white][i%3])
    elif k=='laptop':
        box(0,.127,1.358,.757,.481,.073,navy)
        box(0,-.127,1.637,.757,.072,.558,dark)
        box(0,-.077,1.643,.682,.039,.462,'589bbf:1')
        for i in range(3):box(.15,.143*i,1.406,.31,.047,.017,white)
        post(-.473,-.292,1.499,.119,.351,teal)
    elif k=='barrelTable':
        for i in range(4):
            x=(i-1.5)*.266
            post(x,.064,1.526,.117,.412,[brick,gold,lemon,red][i])
            post(x,.064,1.73,.12,.054,white)
    elif k=='sunupTable':
        blossoms(0,0,1.325,pink)
        for i in [-1,1]:post(.459*i,0,1.47,.137,.29,teal)
    else:
        for i in [-1,1]:
            y=.465*i
            placemat(0,y,1.335,.34)
            if k=='beignets':
                for j in [-1,1]:
                    box(j*.138,y,1.508,.24,.411,.181,'bc6524',.054)
                    box(j*.138,y,1.608,.224,.381,.039,white)
            elif k=='brunch':
                for j in [-1,1]:
                    orb(.144*j,y,1.488,.148,.122,white)
                    orb(.144*j,y,1.564,.093,.063,lemon)
            else:
                for j in range(6):orb(.165*cos(j),y+.165*sin(j),1.499,.092,.16,[red,olive,lemon][j%3])
        if k in ('farmTable','tapas'):blossoms(0,0,1.323,white if k=='tapas' else pink)
def barrel(x,y,z,r,h):
    post(x,y,z+h*.5,r*.91,h,'964b2c')
    post(x,y,z+h*.5,r,h*.674,oak)
    for i in (.118,.278,.725,.887):post(x,y,z+h*i,r*(.94 if i<.2 or i>.8 else 1.02),.085,dark)
def fixture(k):
    if k in ('brunch','beignets','sunupTable','paella','tapas','noodles','tacos','laptop','barrelTable','farmTable'):
        table(k)
    elif k in ('cupcakes','sandwiches','filterBar'):
        bench(2.575,1.419,1.031)
        for i in [-1,1]:post(i*1.134,-.57,1.79,.042,1.52,gold)
        if k=='filterBar':
            for j in [-1,0,1]:
                x=j*.684
                orb(x,0,1.297,.234,.425,walnut)
                post(x,0,1.548,.114,.246,glass)
                hoop(x,0,1.66,.157,gold)
                for i in range(6):post(x,0,1.687+i*.078,.1+i*.034,.077,white)
                post(x,0,2.124,.244,.068,walnut)
            board(0,-.605,2.404,2.4,teal,'POUR OVER')
        else:
            for z in [1.056,1.608]:
                box(0,0,z,2.44,1.272,.068,white)
                for i in range(5):
                    x=(i-2)*.464
                    if k=='cupcakes':
                        post(x,0,z+.149,.181,.224,'b55c33')
                        for j in range(3):orb(x,0,z+.28+j*.08,.207-j*.056,.171,[white,pink,mint][(i+int(z*2))%3])
                    else:
                        for j,c in enumerate([gold,olive,red,white,oak]):box(x,0,z+.064+j*.079,.398,.699,.08,c,.029)
            for s in (-1,1):post(s*1.192,.568,1.67,.036,1.259,gold)
            box(0,0,2.277,2.57,1.372,.098,teal)
            board(0,.56,2.39,2.39,teal,'SWEETS' if k=='cupcakes' else 'DELI')
    elif k=='terraceVines':
        for s in [-1,1]:
            post(1.1*s,0,1.787,.096,3.543,walnut)
            post(1.1*s,0,.342,.267,.684,'ba592f')
        for i in range(6):box((i-2.5)*.399,0,3.499,.147,1.243,.111,oak)
        for j in range(13):
            x=(j-6)*.188
            for i in range(3+int(4*cos(j*.531)**2)):
                orb(x+.085*sin(i),.399,3.594-i*.183,.144,.343,olive if (i+j)%2 else leaf)
        box(0,0,.729,2.212,.673,.194,oak)
    elif k in ('harvest','coffeeBags','herbs'):
        for j in range(3 if k!='herbs' else 2):
            z=.293+j*.981
            box(0,0,z,2.516,1.221,.141,walnut)
            for i in range(4):
                x=(i-1.5)*.586
                if k=='coffeeBags':
                    box(x,0,z+.413,.459,.564,.669,'dab078',.057)
                    box(x,0,z+.791,.445,.113,.102,walnut)
                    box(x,.29,z+.449,.351,.043,.334,[teal,red,navy][j])
                    disk(x,.337,z+.447,.087,.02,white)
                elif k=='harvest':
                    box(x,0,z+.294,.536,1.008,.431,oak)
                    for t in range(3):orb(x,t*.302-.314,z+.557,.163,.331,[red,olive,'e87539'][j])
                else:
                    post(x,0,z+.287,.239,.446,brick)
                    for t in range(7):orb(x+.143*cos(t),.16*sin(t),z+.614+.065*(t%4),.087,.384,olive if t%2 else leaf)
        h=z+.939
        for s in [-1,1]:box(1.239*s,0,h/2,.095,.891,h,dark)
        board(0,0,h,2.386,teal if k=='coffeeBags' else olive,{'harvest':'MARKET','herbs':'HERBS','coffeeBags':'FRESH ROAST'}[k])
    elif k=='jazz':
        box(0,-.612,1.81,2.4,.211,3.481,olive,.088)
        box(0,-.492,1.83,2.122,.131,3.182,'712f44')
        sign('J A Z Z',0,-.407,3.074,.413,lemon)
        for x,z in [(-.61,1.253),(.35,1.647)]:
            disk(x,-.328,z,.263,.107,gold)
            box(x+.222,-.297,z+.542,.075,.097,1.08,gold)
        box(.092,-.281,2.527,1.086,.119,.212,gold,0,.339)
        for i in range(10):box((i-4.5)*.206,.07,.686,.173,.764,.091,white)
        for i in [0,1,3,4,5,7,8]:box((i-4)*.206,-.083,.793,.107,.49,.144,dark)
        box(0,.067,.289,2.197,.816,.596,walnut)
    elif k=='cottonwood':
        post(0,0,.248,1.03,.469,walnut)
        post(0,0,.494,.946,.062,olive)
        for i in range(8):
            a=2.4*i; x=.72*cos(a);y=.62*sin(a)
            cord([(x,y,.514),(.155*x,.23*y,1.363),(.218*x,.271*y,2.782),(x,y,3.492)],oak if i%3==2 else walnut,.156)
            orb(x,y,3.74+.31*sin(i*3),.606,1.426,olive if i%2 else '83aa56',.825)
            orb(x,y,3.133,.085,.177,bulb)
        orb(0,0,4.32,.69,1.04,leaf)
    elif k=='casks':
        for x,z in [(-.664,.767),(.664,.767),(0,2.102)]:
            disk(x,0,z,.637,1.37,oak)
            for y in [-.534,.481]:disk(x,y,z,.663,.116,dark)
            ring(x,.698,z,.526,walnut,.035)
            sign('OM',x,.702,z+.138,.258,walnut)
            disk(x,.764,z-.28,.083,.169,gold)
        box(0,0,.092,2.723,1.498,.172,walnut)
    elif k=='press':
        barrel(0,0,.418,.766,1.42)
        for s in [-1,1]:box(s*1.017,0,1.443,.193,.597,2.883,walnut)
        for z in [.32,2.714]:box(0,0,z,2.356,1.072,.208,oak)
        post(0,0,2.522,.1,1.499,dark)
        box(0,0,3.158,1.258,.124,.108,gold)
        for j in range(8):orb(.515*sin(j),.515*cos(j),1.856,.151,.342,red if j%2 else leaf)
    elif k=='flume':
        box(0,0,.142,2.723,2.18,.258,white,.093)
        box(0,0,.264,2.558,1.999,.065,'28aece',.053)
        for x in (-.694,.694):post(x,0,1.37,.069,2.64,white)
        def tube(t):return (1.003*sin(t),.744*sin(2*t),3.611-3.02*t/(2*pi))
        cord([tube(j*pi/52) for j in range(105)],'ee6c27',.249)
        for j in range(11):orb(*tube(j*pi/5),.267,.597,lemon)
        for u in (-1,1):post(u*.386,-.593,1.93,.037,3.796,white)
        for j in range(10):box(0,-.594,.371+j*.337,.824,.074,.071,navy)
    elif k=='pinnacle':
        box(0,0,.118,2.68,2.19,.221,blue,.074)
        for i in range(6):
            x=.719*sin(i*2.34);h=4.14-i*.384
            box(x,-.135,h/2,.931,.99,h,'a07765' if i%2 else 'be9168',.163,.085*(-1)**i)
            for j in range(int(h/.469)):
                orb(x+.167*cos(j*5+i),.397,.47+.464*j,.122,.216,[mint,red,lemon,navy][(j+i)%4])
        for x in [-.431,.433]:beam((x,.476,3.911),(x,.877,.218),.016,white)
    elif k=='spin':
        for x in (-.69,.69):
            box(x,0,.136,.85,1.87,.159,dark)
            disk(x,.39,.76,.466,.182,teal).rotation_euler.z=pi/2
            for s in (-1,1):beam((x,.39*s,.19),(x,-.54*s,1.64),.087,navy)
            box(x,-.521,1.651,.422,.562,.133,dark,.063)
            box(x,.496,1.694,.826,.138,.115,dark)
            box(x,.491,1.862,.482,.129,.259,glass)

def build(k):
    start('Harbor interior - '+k)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=7 if k in rooms else 6
    sc.cycles.max_bounces=3
    if k in rooms:
        room(k)
        light(-1,-3,8,735,'ffe8c4',6,True)
        light(5,4,5,1110,'dce3ff',9,True)
        light(-2,-1,6,311,'fff2de',5,True)
        camera(sc,k,20,17,2.15)
        sc.camera.location.y+=4
        sc.render.resolution_x,sc.render.resolution_y=1560,1326
    else:
        fixture(k)
        w,d,h=specs[k]
        light(-2,3,6,359,'ffe2c0',5,True)
        light(4,0,5,348,'d2e6ff',5,True)
        light(-4,-2,6,325,'e2c2ff',5,True)
        camera(sc,k,w+d+.64,h+(w+d)/sqrt(3)+.64,h/2)
    sc['harbor_interior']=k
    sc.render.filepath='//../isometric-assets/venues/'+k
    return sc
def render(scenes):
    for sc in scenes:
        k=sc['harbor_interior']
        sc.render.filepath=str(out/k)
        bpy.ops.render.render(scene=sc.name,write_still=True)
        print('Finished',k,flush=True)
def package():
    # Use a clean background session so only the generated collections get saved.
    assert bpy.app.background and not bpy.data.filepath
    from shutil import copyfile
    source=here.parent/'.preview-tools'/'harbor-interior-library.blend'
    source.parent.mkdir(exist_ok=True)
    copyfile(library,source)
    with bpy.data.libraries.load(str(source),link=False) as (data,target):
        target.scenes=list(data.scenes)
    scenes={s['harbor_interior']:s for s in target.scenes}
    assert len(scenes)==32
    for k,group in sets.items():
        sc=scenes[k]
        preview=sc.copy()
        preview.name='Visit - '+rooms[k][0]
        preview.pop('harbor_interior',None)
        preview.render.filepath='//'+k+'-preview.webp'
        for key,(x,y) in zip(group,[(-3.425,-4.39),(3.425,-4.39),(3.425,-1.447)]):
            coll=bpy.data.collections.new(key)
            preview.collection.children.link(coll)
            for ob in scenes[key].objects:
                if ob.type in ('LIGHT','CAMERA'):continue
                copy=ob.copy()
                coll.objects.link(copy)
                copy.location+=pos(x,y,0)
        preview.use_fake_user=True
        if k=='bluefin':bpy.context.window.scene=preview
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.region_3d.view_perspective='CAMERA'
            view.overlay.show_overlays=False
            view.shading.color_type='MATERIAL'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'package' in args:package()
elif 'render' in args:
    render([sc for sc in bpy.data.scenes if sc.get('harbor_interior') and (len(args)==1 or sc['harbor_interior'] in args)])
else:
    keys=list(rooms)+list(specs)
    scenes=[build(k) for k in keys if k in args or 'model' in args or 'all' in args]
    if scenes:
        for mat in bpy.data.materials:
            if mat.node_tree:
                node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                if node:mat.diffuse_color=node.inputs['Base Color'].default_value
        bpy.data.libraries.write(str(library),set(scenes),fake_user=True,compress=True)
        print('Saved Harbor scenes',len(scenes),sum(len(s.objects) for s in scenes))
        if 'all' in args:render(scenes)

