"""Original scale-compressed Harbor models. Blender 5.2 -- all or -- package."""
import bpy,runpy,sys,shutil
from math import pi,sin,cos,sqrt
from mathutils import Vector,Matrix
from pathlib import Path
here=Path(__file__).resolve().parent
kit=runpy.run_path(str(here/'build_streets.py'),init_globals={'targets':['tools']})
start,pos,box,light,roundpart,orb,cord,post,disk,beam,sign,camera,hoop,ring,radial,paint=(
    kit[k] for k in 'start pos box light roundpart orb cord post disk beam sign camera hoop ring radial paint'.split())
ink,wood,oak,walnut,brass,sand,cream,ivory,ice,leaf,blue,green,red,rose,mustard,iron,silver=(
    kit[k] for k in 'ink wood oak walnut brass sand cream ivory ice leaf blue green red rose mustard iron silver'.split())
navy,teal,coral,gold,pink,white,glass=(kit[k] for k in 'navy teal coral gold pink white glass'.split())
out=here.parent/'isometric-assets'/'town'
library=here/'Pocket-Harbor.blend'
def mesh(points,faces,c):
    data=bpy.data.meshes.new('Surface')
    data.from_pydata([pos(*v) for v in points],[],faces)
    ob=bpy.data.objects.new('Surface',data)
    bpy.context.scene.collection.objects.link(ob)
    return paint(ob,c)

# April 2026 street elevations. Local +Y faces the sidewalk. On the west
# side of Market the whole model rotates to +X, keeping the step at +3.375.
shops={'millhouse':7.64,'bluefin':4.78,'copperpot':5.27,'bayou':5.42,
       'solana':7.703,'sunup':5.273,'moonlit':5.723,'center':7.4}
black='242930'
chalk='faf0d8'
steel='435263'
shale='68727a'
linen='edd9b3'
brick='a75c46'
cider='7b3e33'
water='35586c'
bottle='274946'

west_row={'millhouse','bluefin','bayou','copperpot'}

def masonry(w,d,h,front,color,wall=1):
    # Running bond on both visible walls, batched into three meshes.
    from random import Random
    rng=Random(50)
    tones=[bytes(max(0,min(255,v+t)) for v in bytes.fromhex(color)).hex() for t in [-12,0,12]]
    sheets=[[] for _ in tones]
    for j in range(int(h/.147)):
        z=.147*j+.005
        for side,total in [(False,w),(True,d)]:
            x=-.18*(j%2)
            while x<total:
                a=max(x,0)+.006
                b=min(total,x+.36)-.006
                if b>a:
                    def point(u,v):
                        return (wall*(w/2+.003),front-d+u,v) if side else (u-w/2,front+.003,v)
                    sheets[rng.choice([0,1,1,1,2])].append([point(a,z),point(b,z),point(b,z+.137),point(a,z+.137)])
                x+=.36
    for tiles,tone in zip(sheets,tones):
        mesh([p for tile in tiles for p in tile],[(i,i+1,i+2,i+3) for i in range(0,len(tiles)*4,4)],tone)

def shell(w,d,h,front,color,trim,brickwork=True):
    mid=front-d/2
    box(0,mid,h/2,w,d,h,'c79879' if brickwork else color,.019)
    wall=-1 if bpy.context.scene['harbor'] in west_row else 1
    if brickwork:masonry(w,d,h,front,color,wall)
    box(0,mid,h+.017,w-.12,d-.14,.066,'535968')
    for s in [-1,1]:
        box(0,mid+s*(d/2-.048),h+.12,w,.12,.28,color)
        box(s*(w/2-.042),mid,h+.12,.11,d,.28,color)
        box(s*(w/2-.05),mid,h+.29,.155,d+.02,.067,trim)
        box(0,mid+s*(d/2-.048),h+.299,w+.04,.157,.067,trim)
    # Tar seams, roof vents, flue.
    for j in range(1,6):
        box(0,front-d*j/6,h+.051,w-.25,.027,.01,steel,0)
    vent,offset={'millhouse':(.14,-1.34),'bayou':(-.24,.63),'bluefin':(.22,.58)}.get(bpy.context.scene['harbor'],(-.21,-.42))
    vent*=w
    box(vent,mid+offset,h+.224,1.12,.9,.36,shale,.04)
    post(vent,mid+offset,h+.418,.35,.04,black)
    for j in range(6):box(vent,mid+offset-.25+j*.10,h+.456,.59,.025,.026,silver)
    flue=-w*.23 if vent>0 else w*.23
    post(flue,mid-.74,h+.27,.124,.47,steel)
    post(flue,mid-.74,h+.52,.181,.081,iron)
    box(0,front+.034,.127,w,.084,.254,trim)
    box(wall*(w/2+.03),mid,.127,.078,d,.254,trim)
    for j in range(3):
        y=front-d*(.25+j*.255)
        box(wall*(w/2+.032),y,1.59,.092,.94,1.756,trim)
        box(wall*(w/2+.093),y,1.59,.046,.797,1.596,water)
        box(wall*(w/2+.127),y,1.977,.045,.872,.068,trim)
        box(wall*(w/2+.127),y,.721,.195,1.002,.106,linen)

def pane(x,y,bottom,w,h,trim=black,cols=2,glaze=water):
    z=bottom+h/2
    box(x,y+.045,z,w,.087,h,trim)
    box(x,y+.1,z,w-.119,.039,h-.13,glaze)
    box(x,y+.129,z+h*.304,w-.133,.03,h*.31,'486f88')
    box(x,y+.159,z+h*.17,w,.045,.063,trim)
    for j in range(1,cols):
        box(x+w*(j/cols-.5),y+.155,z,.05,.061,h,trim)
    box(x,y+.122,bottom,w+.081,.244,.087,linen)
    for j in range(cols):
        box(x+w*((j+.5)/cols-.5),y+.134,bottom+.143,w/cols-.121,.02,.075,'ffba68:1.08')

def entry(y,trim=black):
    # Sidelights on the three projecting vestibules, behind the sliding leaves.
    front={'sunup':1.113,'bayou':2.232,'copperpot':2.477}.get(bpy.context.scene['harbor'])
    if front:
        mid=(front+y)/2
        for sign_x in [-1,1]:
            box(sign_x*.766,mid,1.495,.062,y-front-.04,2.196,trim)
            box(sign_x*.801,mid,1.495,.028,y-front-.156,2.029,water)
            box(sign_x*.817,mid,1.875,.041,y-front-.063,.061,trim)
        box(0,mid,2.803,1.716,y-front+.202,.116,trim)
    # The canvas supplies the sliding leaves.
    box(0,y-.043,1.32,1.42,.106,2.64,black)
    box(0,y+.009,2.662,1.56,.146,.145,trim)
    for s in [-1,1]:box(s*.7,y+.021,1.332,.102,.122,2.664,trim)
    box(0,y+.031,.042,1.6,.184,.084,shale)

def arch(x,y,z,r,color):
    pts=[(x+r*cos(i*pi/24),y,z+r*1.155*sin(i*pi/24)) for i in range(25)]
    mesh(pts,[tuple(range(25))],color)
    cord(pts,linen,.048)

def patio(x,y,color=None):
    post(x,y,.372,.055,.73,black)
    post(x,y,.753,.391,.074,wood)
    post(x,y,.047,.229,.09,black)
    for s in [-1,1]:
        a=x+.536*s
        box(a,y,.464,.349,.41,.084,black)
        for b in [-.13,.13]:
            beam((a+.122*s,y+b,.02),(a+.122*s,y+b,.96),.023,black)
            beam((a-.122*s,y+b,.02),(a-.122*s,y+b,.45),.023,black)
        box(a+.122*s,y,.864,.047,.342,.164,color or black)
    if color:
        post(x,y,1.55,.024,1.57,iron)
        rim=[(x+.797*c,y+.797*s,2.093) for c,s in radial(10)]
        mesh([(x,y,2.408)]+rim,[(0,i+1,1+(i+1)%10) for i in range(10)],color)
        for a,b in zip(rim,rim[1:]+rim[:1]):
            beam((x,y,2.403),a,.011,linen)
            mesh([a,b,(b[0],b[1],1.994),(a[0],a[1],1.994)],[(0,1,2,3)],color)

def millhouse():
    y=3.22
    shell(5.16,6.44,6.93,y,brick,'c4b68e')
    # Six arched upper lights with the two central recesses bricked in.
    for n in range(6):
        x=(n-2.5)*.804
        pane(x,y,4.07,.607,1.694,black,1,cider if n in [2,3] else '223d52')
        arch(x,y+.18,5.767,.324,cider if n in [2,3] else '1c374b')
        box(x,y+.184,6.166,.13,.126,.19,linen)
        if n in [2,3]:box(x,y+.193,4.932,.566,.026,1.726,'8d4b3a')
    for i in range(26):box((i-12.5)*.197,y+.091,6.685,.101,.194,.217,linen)
    for z,t,d,c in [(6.414,.19,.23,'969575'),(6.91,.176,.38,linen),(7.109,.156,.47,'b9c296')]:
        box(0,y+.049,z,5.251,d,t,c)
    box(0,y+.137,6.38,1.19,.094,.457,bottle)
    sign('1900',0,y+.196,6.38,.326,linen)
    box(0,y+.03,1.524,5.17,.131,3.05,'414943')
    for s in [-1,1]:
        pane(s*1.626,y+.047,.443,1.463,2.281,chalk)
        for x in [.787,2.436]:box(s*x,y+.148,1.503,.127,.193,3,chalk)
        post(s*2.106,3.384,.423,.243,.816,wood)
        for z in [.122,.699]:hoop(s*2.106,3.384,z,.244,black,.028)
    box(0,y+.094,3,5.21,.267,.14,chalk)
    sign('THE MILL',0,y+.075,3.521,.481,'fff2cf:1')
    entry(3.36,chalk)

def bayou():
    y=2.18
    shell(5.02,5.28,3.96,y,'f5d48d',bottle,False)
    for i in range(23):box(0,y+.011,.173*i+.098,4.98,.031,.014,'c29059',0)
    for s in [-1,1]:
        pane(s*1.594,y,.813,1.381,1.97,chalk)
        box(s*2.406,y+.048,1.984,.191,.144,4.018,chalk)
        patio(s*1.636,3.013,'d93249')
        for x in [.63,1.89]:box(x*s,y+.086,3.861,.147,.226,.276,'774135')
    box(0,y+.076,4.166,5.099,.206,.165,bottle)
    arch(0,y+.142,4.198,.847,'793c34')
    for j in range(9):
        a=(j+.5)*pi/9
        beam((0,y+.151,4.197),(.78*cos(a),y+.151,4.197+.91*sin(a)),.045,cream)
    sign("Bayou",0,y+.079,3.403,.677,'502c25')
    box(0,2.721,1.387,1.48,1.108,2.774,'f2cb7e')
    entry(3.36,bottle)

def copperpot():
    y=2.43
    shell(5.13,5.57,4.426,y,'955443',linen)
    for s in [-1,1]:
        pane(s*1.674,y,.54,1.603,2.387,black)
        box(s*2.432,y+.076,.413,.221,.221,.826,linen)
        patio(s*1.688,3.087,chalk)
    box(0,y+.077,3.249,4.912,.176,.573,black)
    sign('COPPER BISTRO',0,y+.185,3.249,.389,'ffe8b1:1.02')
    for x in [-1.71,-.91,.91,1.71]:disk(x,y+.152,2.812,.061,.084,brass)
    box(0,2.92,1.408,1.463,.867,2.816,black)
    entry(3.36,black)
    # A small copperpot medallion inset high in the brick parapet.
    mesh([(-.132,y+.048,4.19),(.132,y+.048,4.19),(0,y+.048,3.695)],[(0,1,2)],'f88334')
    for s in [-1,1]:beam((0,y+.044,4.18),(s*.135,y+.044,4.373),.041,leaf)

def bluefin():
    y=3.214
    shell(5.242,6.452,4.059,y,'9a5943',linen)
    for i in range(3):
        x=(i-1)*1.669
        box(x,y+.029,3.624,1.609,.058,.691,'754033')
        box(x,y+.073,3.616,1.486,.052,.539,'ab6750')
        box(x,y+.083,4.271,.207,.157,.141,linen)
    pane(-1.619,y,.502,1.46,2.452,black,2,'294750')
    # The green roll-up window looks onto the courtyard.
    pane(1.641,y,.213,1.585,2.752,'2e796a',3,'294750')
    for i in range(1,5):box(1.641,y+.171,.226+.545*i,1.552,.068,.057,'498370')
    entry(3.361)
    box(0,y+.166,3.174,2.977,.106,.557,black)
    sign('BLUEFIN',0,y+.238,3.17,.393,ivory)
    disk(-1.618,y+.216,2.253,.433,.095,black)
    ring(-1.618,y+.278,2.253,.365,linen)
    sign('BF',-1.618,y+.303,2.249,.302,chalk)

def solana():
    y=2.435
    shell(6.648,4.951,3.4,y,'844534','bb6741')
    box(0,0,5.314,3.26,4.88,3.706,'7c4135')
    masonry(3.26,4.88,7.165,2.448,'804336')
    box(0,0,7.19,3.36,4.98,.168,'ac7655')
    for s in [-1,1]:
        x=s*2.469
        pane(x,y,.21,1.498,2.637,black)
        pane(s*1.093,y+.054,.186,.531,2.698,black,1)
        pane(s*1.109,y+.021,4.097,.463,1.676,black,1)
        box(x,y+.084,3.239,1.708,.168,.328,linen)
        for i in range(6):disk(x+(i-2.5)*.263,y+.195,3.227,.086,.035,cider)
        box(x,y+.014,3.578,1.725,.288,.161,'b54832')
        for i in range(9):post(x+(i-4)*.18,y,4.008,.026,.888,black)
        box(x,y,4.442,1.744,.065,.076,black)
        for dx in [-.756,.756]:
            box(x+dx,y,4.102,.204,.204,1.008,brick)
            box(x+dx,y,5.263,.105,.106,1.351,black)
            beam((x+dx,y,5.319),(x+dx*.374,y,5.927),.055,black)
        box(x,.294,6.004,1.736,4.543,.201,black)
        box(x,.312,5.887,1.488,4.18,.117,'c49462')
        patio(x,1.53)
    pane(0,y+.036,3.898,1.137,1.58,black,1)
    arch(0,y+.21,5.478,.573,water)
    box(1.388,y+.214,5.077,.41,.18,3.03,'683629')
    for j,ch in enumerate('SOLANA'):sign(ch,1.388,y+.316,6.138-.426*j,.346,linen)
    box(0,y+.06,3.128,1.291,.156,.628,'713528')
    sign('SUN',0,y+.153,3.146,.406,linen)
    entry(2.573)

def sunup():
    y=1.017
    shell(6.309,3.503,3.183,y,'ececdf',chalk,False)
    for j in range(14):box(0,y+.031,.149+j*.216,6.293,.035,.054,'c6d4cf')
    box(0,0,3.474,6.607,3.959,.193,'606e78')
    for s in [-1,1]:
        pane(s*1.851,y,.959,1.635,1.327,shale,2)
        box(s*1.911,2.573,.53,2.253,.072,.136,chalk)
        box(s*1.911,2.573,.225,2.253,.072,.099,chalk)
        for j in range(12):
            x=s*(.818+j*.198)
            box(x,2.573,.43,.112,.109,.856,chalk)
            box(x,2.573,.857,.082,.086,.098,chalk,.022)
        box(s*3.03,1.844,.377,.142,1.38,.75,chalk)
        patio(s*1.949,1.854)
        box(s*1.943,2.311,.061,2.017,.262,.109,green)
    box(0,1.687,1.394,1.52,1.577,2.787,'e9ede5')
    box(0,1.672,2.85,1.768,1.878,.173,shale)
    entry(2.587,bottle)
    box(0,1.946,3.788,4.919,.238,.688,'f8f4df')
    sign("SUNUP KITCHEN",0,2.089,3.791,.436,'235f59')

def moonlit():
    y=1.787
    shell(6.641,4.229,4.226,y,brick,linen)
    for s in [-1,1]:
        pane(s*1.648,y,.796,1.272,1.803,black)
        box(s*2.722,2.113,1.653,.854,.771,3.306,'b95c39')
        box(s*2.722,2.123,.133,.923,.832,.229,linen)
        patio(s*1.613,2.472)
    box(0,1.125,3.884,6.194,2.882,1.879,'e8c79f')
    for z in [3.064,4.547,4.841]:box(0,1.122,z,6.326,3.022,.121,linen)
    box(0,2.568,3.909,2.847,.144,1.607,'292827',.042)
    sign('Moonlit',0,2.661,4.176,.585,chalk)
    sign('Coffee',0,2.661,3.641,.501,chalk)
    box(0,2.109,1.413,1.531,.874,2.846,'8f4c36')
    entry(2.59)

def center():
    y=2.859
    shell(10.157,5.883,5.928,y,'ac6948','854f3d')
    for s in [-1,1]:
        for j in range(2):
            x=s*(1.865+1.952*j)
            pane(x,y,.302,1.752,2.403,black,3,'35566a')
            pane(x,y,3.776,1.752,1.728,black,3,'42647d')
    # Rounded brick corner and continuous bands of reflected sky.
    x,b=4.461,1.844
    post(x,b,3.348,1.21,6.696,'aa674a')
    for z,h in [(.42,.27),(1.872,2.04),(4.297,1.742),(5.998,.771)]:
        post(x,b,z,1.226,h,'325a73' if h>.5 else '754431')
    for j in range(8):
        a=j*pi/12
        post(x+1.215*cos(a),b+1.215*sin(a),3.442,.079,6.179,'99583e' if j%3==0 else black)
    post(x,b,6.688,1.25,.129,linen)
    box(-.44,2.891,3.213,8.893,.487,.725,'473b36')
    sign('HARBOR COMMUNITY CENTER',-.461,3.148,3.237,.547,'f6dfb3:1.18')
    box(-.452,3.017,2.873,8.733,.38,.129,steel)
    entry(3.061,black)
    for i in range(3):
        box(-2.947+2.44*i,-.356,6.429,2.163,3.71,.174,'244261')
        for j in range(5):box(-2.947+2.44*i,j*.7-1.756,6.538,2.166,.049,.043,silver)

def building(k):
    before=set(bpy.context.scene.objects)
    globals()[k]()
    if k in west_row:
        for ob in set(bpy.context.scene.objects)-before:
            ob.matrix_world=Matrix.Rotation(pi/2,4,'Z') @ ob.matrix_basis

def bellpost():
    post(0,0,2.368,.067,4.736,black)
    for z,r,h in [(.119,.262,.238),(.351,.142,.47),(.644,.116,.103),(4.733,.086,.083)]:
        post(0,0,z,r,h,black)
    beam((0,0,4.278),(.805,0,4.278),.047,black)
    beam((0,0,4.712),(.805,0,4.278),.026,black)
    post(.805,0,4.151,.052,.254,black)
    for z,r,h in [(4.003,.136,.19),(3.886,.214,.122),(3.81,.291,.086),(3.769,.368,.054)]:
        post(.805,0,z,r,h,black)
    orb(.805,0,3.739,.292,.126,'ffdb89:3.7')

def junction():
    post(0,0,1.683,.044,3.366,steel)
    for y,r,c in [(.021,.542,chalk),(.032,.493,'bb2f31')]:
        mesh([(r*cos(pi/8+i*pi/4),y,2.084+1.155*r*sin(pi/8+i*pi/4)) for i in range(8)],[tuple(range(8))],c)
    sign('STOP',0,.046,2.077,.294,'fff0dd:1')
    box(0,0,2.978,1.736,.061,.358,'0f7250')
    sign('ORCHARD ST',0,.05,2.988,.225,ivory)
    before=set(bpy.context.scene.objects)
    box(0,0,3.374,1.836,.061,.358,'0f7250')
    sign('STONE ST',0,.05,3.384,.225,ivory)
    for ob in set(bpy.context.scene.objects)-before:
        ob.matrix_world=Matrix.Rotation(pi/2,4,'Z') @ ob.matrix_basis

def looprack():
    for j in range(7):
        x=(j-3)*.337
        pts=[(x,.436*cos(i*pi/14),.46+.504*sin(i*pi/14)) for i in range(15)]
        cord([(x,.436,.024)]+pts+[(x,-.436,.024)],black,.042)
    for s in [-1,1]:box(0,s*.436,.049,2.291,.117,.098,steel)

def monarch():
    for x in [-2.22,2.22]:
        for y in [-1,1]:box(x,y,1.612,.213,.21,3.224,wood)
    box(-.917,-.06,1.431,2.54,2.378,2.852,'b78c60')
    box(-.919,1.164,1.58,1.894,.136,1.164,glass)
    box(-.914,1.361,1.054,2.201,.493,.152,oak)
    for x in [-1.46,-.916,-.37]:box(x,1.266,1.62,.056,.119,1.2,sand)
    for s in [-1,1]:
        box(s*1.419,0,3.373,3.013,3.941,.277,'3b4c50',.045,.252*s)
        box(s*1.419,0,3.209,3.01,3.733,.123,oak,.02,.252*s)
    box(0,1.86,2.828,4.476,.11,.562,navy)
    sign('WILLOW RUN PARK',0,1.942,2.829,.353,ivory)
    box(1.23,0,.877,1.49,.866,.115,oak)
    for x in [.787,1.666]:post(x,0,.441,.084,.881,iron)

def butterfly():
    post(0,0,.854,.157,1.653,walnut)
    for s in [-1,1]:
        for z,x,r,h,a in [(2.576,.831,.689,2.486,.751),(1.582,.668,.545,1.313,-.744)]:
            for i,c in enumerate([ink,'fc7a24',mustard]):
                ob=orb(s*x,.081*i,z,r-i*.113,h-i*.294,c,.24)
                ob.rotation_euler.y=s*a
            for j in [-1,1]:beam((0,.261,2.053),(s*(x+.38),.263,z+j*.326),.039,ink)
            for i in range(3):disk(s*(x+.334),.201,z+(i-1)*.156,.046,.055,sand)
        cord([(0,.068,2.384),(.128*s,.137,2.963),(.34*s,.148,3.17)],ink,.037)
    orb(0,.262,2.086,.172,1.511,navy)
    for s in [-1,1]:
        box(s*1.375,0,.193,.761,.817,.383,wood,.078)
        kit['flowers'](1.375*s,0,.399,rose)

def cherries():
    post(0,0,.139,.373,.263,teal)
    post(0,0,1.93,.116,3.786,green)
    for s in [-1,1]:
        cord([(0,0,3.729),(.419*s,0,4.293),(.981*s,0,3.437)],leaf,.077)
        ob=orb(.349*s,0,4.112,.397,.154,'a4d546',.436)
        ob.rotation_euler.y=s*.383
        orb(.981*s,0,3.235,.41,.877,'ef334b')
        post(.981*s,0,3.059,.386,.108,'ac2139')
        orb(.98*s,.361,3.386,.081,.171,cream)

def slide():
    box(-.597,0,1.689,1.671,2.158,.185,oak)
    box(-.617,0,3.411,1.948,2.61,.256,teal,.051)
    box(-.623,0,3.629,1.439,2.029,.214,green,.044)
    for j in range(6):beam((-2.018+j*.135,.653,.102+j*.299),(-2.018+j*.135,-.653,.102+j*.299),.061,oak)
    for s in [-1,1]:
        for x in [-1.296,.048]:
            post(x,.889*s,1.684,.091,3.373,wood)
        box(1.074,.446*s,1.014,2.425,.729,.213,'ffb730',.06,-.599)
        for i in [-1,1]:box(1.066,.443*s+i*.362,1.136,2.438,.094,.322,coral,.042,-.599)
        box(2.215,.446*s,.224,.62,.796,.142,mustard,.051)
        for x in [-1.29,.044]:box(x,.897*s,2.156,.126,.147,1.24,wood)
        box(-.615,.897*s,2.518,1.542,.181,.153,oak)

def nets():
    post(0,0,3.92,.144,7.84,teal)
    for i,(u,v) in enumerate(radial(12)):
        beam((0,0,7.77),(2.22*u,2.22*v,.14),.042,navy)
        for j in range(5):
            r=2.22-j*.361
            a=i*pi/6+.524
            beam((r*u,r*v,.14+1.238*j),((r-.361)*cos(a),(r-.361)*sin(a),1.378+1.238*j),.022,coral)
    for i in range(6):
        r=2.22-i*.361
        hoop(0,0,.14+1.238*i,r,orange if i%2 else teal,.057)
    orb(0,0,7.888,.19,.427,brass)

def shelter():
    for s in [-1,1]:
        for x in [-1.492,1.492]:post(x,s*.818,1.391,.081,2.781,navy)
        box(s*.883,0,3.06,1.892,2.68,.216,'2b7e96',.047,-s*.286)
    kit['picnic']()

def stadium():
    post(0,0,3.3,.096,6.6,iron)
    post(0,0,.534,.183,1.062,navy)
    box(0,0,6.39,1.866,.312,.925,navy)
    for i in range(4):
        for j in [-1,1]:disk((i-1.5)*.431,.164,6.385+j*.232,.157,.077,white)

def goal():
    for s in [-1,1]:
        post(1.828*s,.441,1.053,.047,2.106,white)
        beam((1.828*s,.441,2.106),(1.828*s,-.511,0),.044,cream)
    beam((-1.828,.441,2.106),(1.828,.441,2.106),.051,white)
    for i in range(16):beam((-1.8+i*.24,.441,2.106),(-1.8+i*.24,-.511,0),.011,silver)
    for i in range(9):beam((-1.82,.44-.118*i,2.1-.262*i),(1.82,.44-.118*i,2.1-.262*i),.012,silver)

def skate():
    # Quarter pipes flank a low street ledge. Curved decks use true Z geometry.
    for j in range(14):
        a,b=j*pi/28,(j+1)*pi/28
        def p(t,y):return (-1.94+2.08*(1-cos(t)),y,1.953-1.848*sin(t))
        mesh([p(a,-1.69),p(b,-1.69),p(b,1.69),p(a,1.69)],[(3,2,1,0)],'99afc1')
        for y in [-1.69,1.69]:
            v,w=p(a,y),p(b,y)
            mesh([v,w,(w[0],y,0),(v[0],y,0)],[(0,1,2,3)],'428899')
    beam((-1.94,-1.69,1.967),(-1.94,1.69,1.967),.068,iron)
    box(-2.162,0,.974,.448,3.394,1.95,'7893a6')
    box(.995,.12,.185,2.23,2.85,.361,'9fa9b3')
    for j in range(3):box(1.17-j*.218,.053,.37+j*.127,1.96,.863,.142,'c2cbce')
    for x in [.263,1.783]:post(x,.633,.764,.047,.81,iron)
    beam((.126,.633,1.198),(1.917,.633,1.198),.059,'f78a40')

def train():
    box(0,0,.663,3.55,1.44,.436,coral,.084)
    box(-1.085,0,1.543,1.24,1.29,1.483,teal,.042)
    box(-1.085,0,2.378,1.545,1.721,.228,navy,.078)
    for s in [-1,1]:
        box(-1.077,s*.654,1.783,.896,.062,.644,glass)
        for x in [-1.2,-.21,.715,1.375]:
            disk(x,s*.734,.387,.316,.168,navy)
            disk(x,s*.829,.387,.133,.062,mustard)
    kit['side'](.549,0,1.332,.573,2.032,blue)
    kit['side'](1.597,0,1.332,.456,.114,brass)
    post(1.037,0,1.972,.199,.765,navy)
    post(1.037,0,2.356,.301,.148,coral)
def cottage():
    box(0,0,1.668,6.1,3.71,3.32,'b77855',.054)
    for j in range(12):box(0,1.862,.16+j*.272,6.14,.044,.053,'efbe92')
    for s in [-1,1]:
        box(s*1.97,1.931,1.741,1.287,.152,1.754,cream)
        box(s*1.97,2.035,1.741,1.122,.051,1.581,ivory)
        box(s*1.97,2.072,1.741,1.122,.052,.083,wood)
        box(s*1.97,2.074,1.741,.053,.054,1.611,wood)
        box(s*1.579,0,4.078,3.714,4.404,.229,'385571',.032,-s*.427)
        mesh([(-3.041,s*1.843,3.286),(3.041,s*1.843,3.286),(0,s*1.843,4.968)],[(0,1,2)],'9c503e')
        box(s*1.579,2.197,4.078,3.725,.112,.203,cream,.018,-s*.427)
    box(0,1.961,1.211,1.23,.21,2.399,teal,.041)
    box(0,2.08,1.686,.912,.046,.935,glass)
    box(0,2.123,.114,1.682,.736,.216,silver)
    box(1.971,-.993,4.39,.716,.811,2.49,'943f32')
    box(1.971,-.993,5.616,.817,.914,.174,cream)
    disk(0,1.882,3.846,.31,.132,sand)
orange='ed742e'


specs={**{k:[6.95,5.39,h] for k,h in shops.items()},'center':[11.51,6.36,7.4],'cottage':[6.69,4.78,5.79],
    'bellpost':[.52,.52,4.84,2.57],'junction':[.36,.36,3.63,2.09],'looprack':[2.31,.976,1.01],
    'monarch':[5.98,3.92,4.1],'butterfly':[3.65,1.02,3.86],'cherries':[.79,.79,4.61,3.89],
    'slide':[4.99,2.64,3.92],'nets':[4.5,4.5,8.27],'shelter':[3.65,2.72,3.61],
    'stadium':[.44,.44,6.95,2.8],'goal':[3.76,1.1,2.23],'skate':[4.83,3.45,2.12],'train':[3.59,1.72,2.59]}
def build(k):
    start('Harbor - '+k)
    sc=bpy.context.scene
    sc['harbor']=k
    roundpart.__globals__['scene']=sc
    if k in shops:building(k)
    else:globals()[k]()
    light(-3,4,8,732,'ffe4c1',7,True)
    light(6,1,7,633,'cbdfff',7,True)
    light(-4,-4,7,549,'dbbcff',7,True)
    sc.cycles.samples=7
    sc.cycles.max_bounces=3
    w,d,z,*extra=specs[k]
    span=extra[0] if extra else w+d
    W,H=span+.64,z+span/sqrt(3)+.64
    camera(sc,k,W,H,z/2)
    sc.render.resolution_x=round(W*60)
    sc.render.resolution_y=round(H*60)
    sc.render.filepath='//../isometric-assets/town/'+k
    return sc

def render(sc):
    sc.render.filepath=str(out/sc['harbor'])
    bpy.ops.render.render(scene=sc.name,write_still=True)
    print('Rendered',sc['harbor'],flush=True)

def package():
    tmp=here.parent/'.preview-tools'/'harbor-library.blend'
    tmp.parent.mkdir(exist_ok=True)
    shutil.copyfile(library,tmp)
    with bpy.data.libraries.load(str(tmp),link=False) as (src,dst):
        dst.scenes=[name for name in src.scenes if name.startswith('Harbor - ')]
    by_key={s['harbor']:s for s in dst.scenes}
    assert by_key.keys()==specs.keys()
    start('Downtown Harbor')
    sc=bpy.context.scene
    rows=['sunup solana moonlit center','copperpot bayou bluefin millhouse',
          'monarch bellpost butterfly junction slide looprack shelter cherries','nets train stadium goal skate cottage']
    for j,row in enumerate(rows):
        keys=row.split()
        for i,k in enumerate(keys):
            group=bpy.data.collections.new(k.title())
            for ob in by_key[k].objects:
                if ob.type not in {'LIGHT','CAMERA'}:group.objects.link(ob)
            inst=bpy.data.objects.new(k.title(),None)
            sc.collection.objects.link(inst)
            inst.instance_type='COLLECTION'
            inst.instance_collection=group
            across=(i-(len(keys)-1)/2)*64/len(keys)
            depth=[-34,-9,16,34][j]
            x,y=(depth+across)/2,(depth-across)/2
            inst.location=pos(x,y,0)
            w,d=specs[k][:2]
            box(x,y,-.166,w+.86,d+.86,.287,green,.083)
    box(0,0,-.584,81,81,.531,'212344')
    light(-5,5,21,8300,'ffdbbb',19,True)
    light(6,-4,21,7700,'91cfff',19,True)
    for mat in bpy.data.materials:
        if mat.node_tree:
            node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if node:mat.diffuse_color=node.inputs['Base Color'].default_value
    camera(sc,'Harbor',68,53,2.53)
    sc.render.resolution_x,sc.render.resolution_y=1700,1325
    sc.cycles.samples=6
    sc.render.image_settings.file_format='PNG'
    sc.render.filepath='//Harbor.png'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True)
    sc.render.filepath=str(here/'Harbor.png')
    bpy.ops.render.render(scene=sc.name,write_still=True)

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
if 'package' in args:package()
elif 'render' in args:
    for sc in list(bpy.data.scenes):
        if sc.get('harbor') in specs and (len(args)==1 or sc['harbor'] in args):render(sc)
elif 'all' in args or 'model' in args:
    scenes=[build(k) for k in specs]
    bpy.data.libraries.write(str(library),set(scenes),fake_user=True,compress=True)
    print('Built',len(scenes),sum(len(s.objects) for s in scenes))
    if 'all' in args:
        for sc in scenes:render(sc)
