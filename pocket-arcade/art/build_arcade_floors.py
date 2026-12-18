"""Editable arcade dioramas. blender -b --factory-startup -P art/build_arcade_floors.py -- all"""
from math import pi, sin, cos, sqrt
from pathlib import Path
import sys, runpy, json, bpy
from mathutils import Vector, Matrix
here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'levels'
out.mkdir(exist_ok=True)
lib=runpy.run_path(str(here/'build_venues.py'),init_globals={'targets':['model']})
start,pos,box,sign,light,roundpart,orb,cord,post,disk,beam,lamp,ring=(
    lib[k] for k in 'start pos box sign light roundpart orb cord post disk beam lamp ring'.split())
ink,blue,steel,cream,mint,pink,gold,ice,red,bulb=(
    lib[k] for k in 'ink blue steel cream mint pink gold ice red bulb'.split())
night='0f1230'
violet='a675ff:3'
orange='ff5b21:3'
green='80ffa9:3'
murals={
 'tokens':('TOKEN  ROW',gold,'602746','ff9046'),
 'puzzle':('PUZZLE  GARDEN',green,'14444a','40ffb0'),
 'race':('TURBO  CIRCUIT',orange,'541d35','ff5444'),
 'sports':('OVERTIME',ice,'16316a','74bcff'),
 'power':('VOLTAGE',pink,'421952','ff39b7'),
 'caves':('CRYSTAL  CAVES',mint,'20356a','43fff5')
}

def mural(key):
    title,c,wall,glow=murals[key]
    box(0,0,0,8.52,.29,2.39,night,.12)
    box(0,.143,.0,8.37,.128,2.22,wall,.071)
    for s in (-1,1):
        x=3.172*s
        box(0,.235,s*1.076,8.225,.119,.036,c)
        for i in range(7):
            box(s*(.684+i*.414),.232,.711,.286,.088,.351,wall,.019,.43)
            box(s*(.684+i*.414),.277,-.738,.284,.078,.058,c)
        if key=='tokens':
            for j in range(10):
                beam((x,.289,0),(x+1.033*cos(j*pi/5),.297,1.066*sin(j*pi/5)),.042,'cb6736')
            disk(x,.357,0,.757,.226,'ba5521')
            disk(x,.479,0,.668,.098,'ffb83a')
            ring(x,.538,0,.568,gold,.049)
            sign('1',x,.561,.003,1.174,'b95b16')
        if key=='puzzle':
            for j in range(8):
                a=j*pi/4
                orb(x+.547*cos(a),.369,.61*sin(a),.312,.59,[pink,'ff9063:1.7'][j%2] if s==1 else ['2c9c90',green][j%2])
            disk(x,.622,0,.449,.212,'f39b40')
            disk(x,.743,0,.375,.071,bulb)
            for i in range(3):box(x+(i-1)*.199,.808,.148*sin(i*1.5),.113,.071,.112,'ab652b')
        if key=='race':
            for i in range(6):
                for j in range(5):
                    box(x+(i-2.5)*.305,.272,(j-2)*.318,.309,.134,.321,cream if (i+j)%2==1 else ink,0)
            for i in range(2):
                dx=x+(i-.5)*.605
                cord([(dx-.205,.515,-.589),(dx+.23,.515,0),(dx-.205,.515,.589)],orange,.127)
        if key=='sports':
            disk(x,.437,0,.782,.29,'d55318')
            disk(x,.604,0,.711,.088,'ff8130')
            ring(x,.663,0,.727,night,.043)
            for direction in (-1,1):
                cord([(x+direction*(.312+.212*(j/6)**2),.674,j*.091) for j in range(-6,7)],night,.043)
            box(x,.691,0,1.4,.056,.078,night)
            box(x,.691,0,.071,.055,1.625,night)
            ring(x,.527,0,.863,ice,.037)
        if key=='power':
            for j in range(5):box(x+(j-2)*.35,.294,0,.142,.09,1.86-.39*abs(j-2),'82217b')
            for dx,r,k in [(0,.184,pink),(.041,.068,bulb)]:
                cord([(x+.322+dx,.5+dx,.932),(x-.24+dx,.5+dx,-.014),(x+.282+dx,.5+dx,.083),(x-.33+dx,.5+dx,-.921)],k,r)
        if key=='caves':
            for j in range(3):
                xx=x+(j-1)*.441
                jewel(xx,.4,-.906, .364,1.822 if j==1 else 1.117, [violet,mint,'3487fe:1.6'][j])
            for j in range(5):
                disk(x+.817*cos(j*.68),.498,.865*sin(j*.68),.036,.03,bulb)
        lamp(x,.99,.03,glow,26)
    box(0,.304,0,4.592,.219,1.262,ink,.153)
    box(0,.427,0,4.451,.084,1.113,night,.09)
    for s in (-1,1):
        box(0,.491,s*.474,4.205,.022,.028,c)
        for i in range(8):
            disk(s*(.226+i*.248),.28,.901,.034,.044,bulb)
    sign(title,0,.504,0,min(.606,6.9/len(title)),c)

def jewel(x,y,z,r,h,c):
    sides=6
    pts=[pos(x+r*cos(j*pi/3),y+r*sin(j*pi/3),z+k*h) for k in [0,.697] for j in range(sides)]
    pts.append(pos(x,y,z+h))
    faces=[(j,j+6,(j+1)%6+6,(j+1)%6) for j in range(6)]+[(j+6,12,(j+1)%6+6) for j in range(6)]
    mesh=bpy.data.meshes.new('Quartz')
    mesh.from_pydata(pts,[],faces)
    ob=bpy.data.objects.new('Quartz',mesh)
    bpy.context.scene.collection.objects.link(ob)
    lib['lib']['paint'](ob,c,.023)
    for j in range(0,6,2):
        cord([(x+r*cos(j*pi/3),y+r*sin(j*pi/3),z),(x+r*cos(j*pi/3),y+r*sin(j*pi/3),z+h*.697),(x,y,z+h)],ice,.019)

# Each end has a distinct mesh. Up is built on the landing, while down is
# inside a shaft with its threshold at z=0. Keep in sync with isometric-levels.js.
steps, tread, riser = 6, .48, .24
run, rise = steps*tread, steps*riser
lip = run+.42

def flight():
    for i in range(steps):
        y,z=-(i+.5)*tread,riser*(i+1)
        box(0,y,(z-.055)/2,2.46,tread-.005,z-.055,ink,.017)
        box(0,y,z-.034,2.474,tread+.026,.068,'445476',.018)
        box(0,y,z+.003,1.938,tread-.017,.03,'211c42')
        box(0,y+tread/2,z-.105,1.88,.047,.103,'272b4a')
        for s in (-1,1):
            box(s*.878,y,z+.022,.058,tread-.011,.012,mint)
            box(s*.78,y+tread/2+.027,z-.106,.292,.032,.056,mint)
            for j in range(2):box(s*(.346+j*.153),y+tread/2+.033,z-.103,.11,.021,.04,ice)
    for s in (-1,1):
        x=s*1.193
        for z,r,mat in [(.398,.103,night),(.448,.034,mint),(.94,.092,ink),(1.027,.044,mint)]:
            beam((x,-.116,z+.204),(x,-run+.116,z+rise+.05),r,mat)
        for i in range(steps):
            y,z=-.131-i*(run-.262)/(steps-1),riser*(i+1)
            if i in (0,steps-1):
                box(x,y,z+.436,.221,.24,1.206,'242046',.04)
                box(x,y,z+1.037,.262,.274,.121,mint,.017)
                box(x,y,z+1.127,.258,.26,.072,ink,.017)
                box(x+s*.113,y,z+.492,.037,.07,.822,ice)
            else:box(x,y,z+.453,.065,.058,1.049,steel)
    lamp(0,-run/2,2.84,'3dffff',56)

def stairwell():
    # The canvas cuts this underground scene at the rim of the surrounding
    # floor. No above-ground plinth or exposed outer face on this side.
    box(0,lip/2,-rise-.42,2.62,lip+.3,.14,'08091d')
    box(0,-.043,-.83,2.5,.105,1.69,'151532')
    for i in range(steps):
        y,z=(i+.5)*tread,-riser*(i+1)
        col=['595479','4b456d','35325b','28214a','161938','0c102b'][i]
        box(0,y,z-.154,2.25,tread+.002,.306,'13122c',.004)
        box(0,y,z-.028,2.24,tread,.056,col,.012)
        box(0,y+tread/2-.034,z+.005,2.19,.057,.022,'948aba' if i<3 else '544169',.005)
        for s in (-1,1):
            box(s*.851,y+tread/2-.04,z+.021,.36,.059,.025,
                'ff5caa:'+str(3.4*.53**i),.006)
        for k in (-1,0,1):
            box(0,y+.076*k-.033,z+.003,1.42,.02,.01,'14132e',.002)
    for s in (-1,1):
        x=1.155*s
        box(x,lip/2,-1.018,.111,lip+.04,2.052,'171431',.002)
        for j in range(4):
            y=(j+.5)*lip/4
            box(x-.061*s,y,-.9,.023,lip/4-.038,1.791,'392751' if j%2 else '2e2554',.008)
            box(x-.079*s,y,-.138,.012,lip/4-.027,.039,'8573b0')
            box(x-.083*s,y,-.23-j*.079,.033,.451,.054,'ff3886:2')
        # Rail sinks into the well, with vertical mounts fixed to the inner wall.
        beam((s*.98,.057,.31),(s*.98,run,-rise+.31),.058,night)
        beam((s*.98,.057,.368),(s*.98,run,-rise+.368),.026,pink)
        for i in range(3):
            y=.135+1.206*i
            beam((x,y,.272-y*.5),(s*.98,y,.272-y*.5),.031,steel)
    lamp(-.62,.514,.15,'e652c4',15)

def guard(near,paired=False):
    # A flat, continuous coping around three sides reads as a floor cutout
    # from the isometric camera. The opening faces the DOWN floor marker.
    x=1.193 if near else -1.193
    box(x,lip/2,.06,.205,lip+.18,.132,'31314f',.018)
    box(x,lip/2,.137,.172,lip+.1,.035,'716799',.008)
    box(x,lip/2,.159,.056,lip+.09,.018,pink,.004)
    for y in (.021,lip/2,lip-.014):
        box(x,y,.461,.132,.144,.796,ink,.023)
        box(x,y,.214,.176,.208,.162,'6b6699',.012)
        box(x,y,.851,.188,.207,.078,pink,.011)
        box(x,y,.932,.206,.218,.092,'252142',.012)
    for z,r,c in [(.808,.071,night),(.891,.03,pink),(.471,.036,'7e73ac')]:
        beam((x,.03,z),(x,lip-.03,z),r,c)
    if not near:
        box(0,-.036,.02,2.204,.131,.042,'685a92',.005)
        for i in range(11):box((i-5)*.191,-.036,.049,.103,.078,.013,'ff7eb4:2',.004)
    if near==paired:return
    box(0,lip,.059,2.362,.208,.135,'2f2e51',.016)
    box(0,lip,.137,2.33,.181,.032,'685a9a',.006)
    box(0,lip,.161,2.37,.044,.021,pink,.004)
    beam((-1.18,lip,.809),(1.18,lip,.809),.067,night)
    beam((-1.18,lip,.883),(1.18,lip,.883),.026,violet)

# Main-floor descents and basement climbs point the opposite way from
# their upper-floor counterparts. Reverse the geometry before lighting it
# and keep the fixed isometric camera, including the true below-floor depth.
def reverse_run(sc):
    for obj in sc.objects:
        obj.location.y*=-1
        obj.scale.y*=-1

def pairedwell():
    stairwell()
    box(0,lip+.024,-.9,2.351,.092,1.829,night)
    for i in range(-2,3):
        box(i*.415,lip-.031,-.85,.384,.04,1.534,'2b1a45')
        for j in range(2):
            box(i*.415,lip-.057,-.201-.11*j,.36,.023,.032,pink if j else violet)
    lamp(0,lip-.314,-.618,'db496e',11)

def lookout(key):
    sky=key=='skyline'
    c=ice if sky else violet
    box(0,0,1.844,11.926,.433,3.694,ink,.055)
    for j in range(12):
        x=j*.951-5.23
        box(x,.227,1.91,.926,.037,3.146,'3c3267' if sky else '2b1d44')
        if sky:
            for i in range(10):
                box(x,.266,3.414-.212*i,.932,.033,.215,['312466','453679','654696','9550a9','c0549e','e9708a','fc8b71','ffab76','ffb877','ffce86'][i]+':.39')
            for i in range(2):
                dx=x+(i-.5)*.454
                n=3+(i*7+j*3)%8
                box(dx,.329,.272+n*.115,.435,.094,n*.23,night)
                for l in range(n-1):
                    box(dx,.389,.516+l*.219,.232,.035,.061,cream if l%3!=0 else ice)
        else:
            for z in [.793,2.816]:
                beam((x-.477,.337,z),(x+.475,.337,z),.078,'85435d')
            for i in range(4):box(x,.323,1.481+i*.189,.608,.137,.091,night)
            if j%2==0:
                post(x,.489,1.91,.22,3.379,'435376')
                for h in [.673,.939,2.484,2.758]:post(x,.489,h,.257,.093,pink)
        box(x-.483,.461,1.897,.064,.231,3.336,'162442')
    for s in [-1,1]:
        box(0,.519,1.87+1.531*s,11.93,.351,.222,blue,.05)
        box(0,.703,1.87+1.531*s,11.91,.041,.044,c)
        lamp(s*3,.929,2.417,'788aff' if sky else 'ff408b',98)
    label='2F   /   SKY DECK' if sky else 'B1   /   UNDERGROUND'
    box(0,.686,2.23,4.985,.243,1.068,night,.11)
    sign(label,0,.846,2.232,.39,c)
    # This panorama faces the short side of the isometric hall.
    for ob in list(bpy.context.scene.objects):
        ob.matrix_world=Matrix.Rotation(pi/2,4,'Z') @ Matrix.Translation(ob.location) @ ob.rotation_euler.to_matrix().to_4x4() @ Matrix.Diagonal((*ob.scale,1))

def plinth(key):
    podium=key=='cup'
    accent=gold if podium else pink
    for z,r,h,col in [(.12,.821,.24,ink),(.274,.778,.11,accent),(.763,.714,.869,blue),(1.181,.754,.164,night),(1.293,.776,.087,accent)]:
        post(0,0,z,r,h,col)
    if podium:
        for i,r in enumerate([.39,.24,.19,.2,.29,.41,.521,.601,.635,.646]):
            post(0,0,1.416+i*.147,r,.152,'ec9231' if i not in (0,7,9) else gold)
        for s in (-1,1):
            cord([(s*.573,0,2.539),(s*.862,0,2.608),(s*.843,0,2.29),(s*.443,0,1.951)],'ffbd3b',.079)
        sign('1',0,.646,2.49,.537,ink)
        lamp(0,0,3.283,'ffe561',88)
    else:
        jewel(0,0,1.362,.448,1.914,'743cbb')
        for j in range(6):
            a=j*pi/3
            jewel(.491*cos(a),.491*sin(a),1.347,.208,1.035+.391*sin(a*2),'29bcd8')
        lamp(0,0,3.379,'36faff',73)

models={k:(10,8.4,(0,0,0),91) for k in murals}
models['returnup']=(6.6,7.2,(0,run/2,1.28),100)
models['pairedwell']=(7,7,(0,-lip/2,-.85),100)
models['pairedguard']=models['pairedsill']=(7,6,(0,-lip/2,.45),100)
models['skyway']=(6.6,7.2,(0,-run/2,1.28),100)
models['subway']=(7,7,(0,lip/2,-.85),100)
models['guard']=models['sill']=(7,6,(0,lip/2,.45),100)
for k in ('skyline','tunnels'):models[k]=(14,12.4,(0,0,1.889),78)
for k in ('cup','geode'):models[k]=(4,5,(0,0,1.63),99)
built={}
def build(key):
    start('Arcade • '+key)
    sc=bpy.context.scene
    roundpart.__globals__['scene']=sc
    sc.cycles.samples=9
    sc.cycles.max_bounces=3
    w,h,center,density=models[key]
    if key in murals:mural(key)
    elif key in ('skyway','returnup'):flight()
    elif key=='pairedwell':pairedwell()
    elif key in ('pairedguard','pairedsill'):guard(key=='pairedguard',True)
    elif key=='subway':stairwell()
    elif key in ('guard','sill'):guard(key=='guard')
    elif key in ('skyline','tunnels'):lookout(key)
    else:plinth(key)
    if key=='returnup':
        for i in range(steps):
            y,z=-(i+1)*tread+.047,riser*(i+1)+.026
            box(0,y,z,1.718,.048,.013,'6684b2',.004)
            for s in (-1,1):box(s*.741,y,z+.008,.203,.039,.012,ice,.003)
    if key.startswith('paired') or key=='returnup':reverse_run(sc)
    light(1,-5,9,762,'b4afff',8,True)
    light(6,4,6,674,'a6d4ff',8,True)
    light(-6,-3,6,495,'ff8dbc',6,True)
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
    data={k:[w,h,round(w/2-x+y,4),round(h/2-(x+y)/sqrt(3)+z,4)]
          for k,(w,h,(x,y,z),d) in models.items()}
    (out/'manifest.js').write_text('window.ARCADE_LEVEL_SPRITES='+json.dumps(data,indent=1)+';\n',encoding='utf8')

args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
for key in models:
    if 'all' in args or key in args:
        build(key)
        if 'model' not in args:render(key)
if 'all' in args or 'manifest' in args:manifest()
