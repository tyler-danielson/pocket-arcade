"""Blender 5.2. Run with -b --factory-startup -P art/build_neighborhood.py -- street stations.
Use 'draft' after the targets for half-size previews under .preview-tools.
Coordinates match the canvas projection (x - y, (x + y) / sqrt(3) - z).
"""
from math import pi, atan2, sqrt, cos, sin
from pathlib import Path
from random import Random
import sys
import bpy
from mathutils import Vector

args = globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
draft = 'draft' in args
out = Path(__file__).resolve().parents[1] / ('.preview-tools' if draft else 'isometric-assets/neighborhood')
out.mkdir(exist_ok=True, parents=True)
rng = Random(812)
Z = sqrt(3)/2
materials = {}
scenes = []


def start(name):
    global scene
    scene = bpy.data.scenes.new(name)
    scenes.append(scene)
    bpy.context.window.scene = scene
    try:
        scene.render.engine = 'CYCLES'
    except TypeError as error:
        raise RuntimeError('Enable Cycles before building the neighborhood') from error
    scene.cycles.samples = 4 if draft else 18
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format = 'PNG' if draft else 'WEBP'
    scene.render.image_settings.quality = 94
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.resolution_percentage = 50 if draft else 100
    scene.world = bpy.data.worlds.new(name + ' skylight')
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.19,.24,.56,1)


def pos(x,y,z):
    return Vector((x,-y,z*Z))


def rgb(code):
    return tuple((i/255)**2.2 for i in bytes.fromhex(code))


def paint(obj, color, bevel=0):
    if color not in materials:
        code, _, energy = color.partition(':')
        mat = bpy.data.materials.new(color)
        mat.use_nodes = True
        shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (*rgb(code),1)
        shader.inputs['Roughness'].default_value = .32 if code in ('14233f','101833','27304b') else .56
        if energy:
            shader.inputs['Emission Color'].default_value = (*rgb(code),1)
            shader.inputs['Emission Strength'].default_value = float(energy)
        materials[color] = mat
    obj.data.materials.append(materials[color])
    if bevel:
        mod = obj.modifiers.new('Rounded edge','BEVEL')
        mod.width = bevel
        mod.segments = 3
    return obj


def box(x,y,z,w,d,h,color,b=.012,angle=0):
    verts = [(u*w/2,v*d/2,t*h*Z/2) for t in (-1,1) for v in (-1,1) for u in (-1,1)]
    mesh = bpy.data.meshes.new('Block')
    mesh.from_pydata(verts,[],[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)])
    obj = bpy.data.objects.new('Block',mesh)
    scene.collection.objects.link(obj)
    obj.location = pos(x,y,z)
    obj.rotation_euler.y = -angle
    return paint(obj,color,b)


def cylinder(x,y,z,r,h,color,front=False):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=h*(1 if front else Z),
        location=pos(x,y,z),rotation=(pi/2 if front else 0,0,0))
    return paint(bpy.context.object,color,min(.018,h*.13))


def ball(x,y,z,r,color):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=r,location=pos(x,y,z))
    return paint(bpy.context.object,color)


def light(x,y,z,energy,color,size=1,sun=False):
    data = bpy.data.lights.new('Light','AREA' if sun else 'POINT')
    data.energy, data.color = energy, rgb(color)
    if sun:
        data.shape = 'DISK'
        data.size = size
    else:
        data.shadow_soft_size = size
    lamp = bpy.data.objects.new('Light',data)
    scene.collection.objects.link(lamp)
    lamp.location = pos(x,y,z)
    if sun:
        lamp.rotation_euler = (pos(0,0,0)-lamp.location).to_track_quat('-Z','Y').to_euler()


def sign(text,x,y,z,size,color):
    font = bpy.data.curves.new('Sign','FONT')
    font.body, font.align_x, font.align_y = text, 'CENTER', 'CENTER'
    font.size, font.extrude, font.bevel_depth = size, .016, .009
    obj = bpy.data.objects.new(text,font)
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler.x = pos(x,y,z), pi/2
    paint(obj,color)


def render(name,center,w,h,density):
    camera = bpy.data.cameras.new('Isometric')
    camera.type, camera.ortho_scale = 'ORTHO', w/sqrt(2)
    scene.camera = bpy.data.objects.new('Camera',camera)
    scene.collection.objects.link(scene.camera)
    axis = Vector((1,-1,1))
    scene.camera.location = pos(*center)+axis*38
    scene.camera.rotation_euler = (-axis).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = int(w*density),int(h*density)
    scene.render.filepath = str(out/name)
    if 'model' not in args:
        bpy.ops.render.render(write_still=True)


ink, steel, cream = '18203a','566680','f4d6ab'
gold, pink, mint = 'ffb458:4','ff398d:5','42ffec:4'


def window(x,y,z,w,h,glow,frame=ink):
    box(x,y,z,w+.16,.13,h+.16,frame)
    box(x,y+.065,z,w,.048,h,glow)
    for o in (-.24,.24):
        box(x+o*w,y+.11,z,.055,.06,h,frame)
    box(x,y+.11,z+h*.18,w,.06,.055,frame)
    box(x,y+.1,z-h*.5-.09,w+.3,.32,.12,frame)


def lantern(x):
    box(x,.15,2.14,.15,.33,.1,ink)
    cylinder(x,.28,2.39,.12,.48,'ffcc86:6')
    cylinder(x,.28,2.66,.155,.1,ink)
    light(x,.56,2.42,46,'ffaa5b',.35)


def greenery(x,y,r,tree=False):
    if tree:
        cylinder(x,y,1.6,.17,3.25,'583441')
    for k in range(14 if tree else 7):
        a = k*2.4
        t = rng.uniform(.18,.75)*r
        q = ball(x+t*cos(a),y+t*sin(a),(.47 if not tree else 3.75)+rng.uniform(-.19,.36)*r,
                 r*rng.uniform(.44,.72),rng.choice(['166058','286f59','368669','254d53','54864f']))
        q.scale.z = 1 if tree else .88


def shop(x,w,color,arcade=False):
    box(x,-2.3,2.85,w,4.5,5.7,color,.06)
    box(x,-2.3,5.75,w+.15,4.7,.22,ink,.045)
    box(x,-2.3,5.9,w+.23,4.76,.1,steel)
    box(x-1.3,-2.4,6.2,1.8,1.15,.58,steel,.055)
    for k in (-1.75,-.88):
        cylinder(x+k,-2.4,6.5,.34,.06,ink)
    for k in range(22):
        box(x,-.04,.15+k*.248,w,.028,.017,ink,0)
    for side in (-1,1):
        xx = x+side*w*.29
        window(xx,0,4.75,1.42,1.15,'ff9b5b:1.5' if side==1 else '27304b')
        window(xx,0,1.67,1.82,2.15,'14233f' if arcade else 'ff9d70:1.4')
        for dz in (.94,2.48):
            box(xx,.14,dz,1.67,.05,.042,mint if arcade else gold)
        if arcade:
            for j in (-.56,0,.56):
                box(xx+j,.13,1.48,.44,.07,.93,'1b2545')
                box(xx+j,.18,1.79,.32,.03,.26,pink if j else mint)
                box(xx+j,.18,1.37,.36,.04,.055,mint)
        else:
            for j in range(6):
                cylinder(xx+j*.23-.6,.16,1.25,.09,.4,'643346' if j%2 else '283547')
    box(x,-.01,1.4,1.93,.28,2.8,ink)
    for side in (-1,1):
        box(x+side*.445,.15,1.49,.77,.075,2.35,'27304b')
        box(x+side*.12,.24,1.3,.06,.09,.48,cream)
        box(x+side*.94,.12,1.45,.046,.07,2.9,mint if arcade else gold)
    box(x,.06,.024,1.98,.66,.045,mint if arcade else gold)
    box(x,.33,3.36,w+.18,.98,1.16,ink,.06)
    if arcade:
        for z in (2.86,3.86):
            box(x,.83,z,w-.03,.06,.055,pink)
        sign('A R C A D E',x,.86,3.38,.85,mint)
        for j in (-3.5,3.5):
            for i in range(3):
                box(x+j,.87,3.22+i*.17,.7,.065,.06,pink)
        light(x,1.3,3.2,170,'49fff6',1.2)
    else:
        sign('MOON   PIZZA',x,.86,3.49,.6,'ffcb6b:4')
        for j in range(17):
            box(x+(j-8)*w/17,.76,2.94,w/17,1.03,.18,cream if j%2 else 'b63e52',.04)
        light(x,.95,2.33,110,'ff8641',1.1)
    for j in (-w*.42,w*.42):
        light(x+j,.91,2.43,110,'ff348c' if arcade else 'fd8546',.82)


def house(x):
    box(x,-2.36,2.12,8.4,4.6,4.24,'547790')
    for i in range(18):
        box(x,-.05,.12+i*.235,8.46,.095,.211,'79a9ae')
    for side in (-1,1):
        xx = x+side*2.55
        window(xx,0,2.04,1.88,1.95,'ffb964:2.6',cream)
        for s in (-1,1):
            box(xx+s*1.18,.06,2.04,.32,.14,2.12,'294065')
        box(xx,.19,.92,2.26,.41,.34,'79483e',.04)
        for j in range(9):
            ball(xx+j*.23-.92,.22,1.12,.16,'2d7553')
            ball(xx+j*.23-.97,.35,1.2,.089,'ff7660' if j%2 else 'ffe565')
        light(xx,.64,1.56,58,'ffb45b',.76)
        box(x+side*4.17,-.06,2.1,.16,.2,4.2,cream)
        lantern(x+side*1.18)
    box(x,.03,1.54,1.92,.16,3.07,cream)
    box(x,.135,1.47,1.69,.09,2.95,'b94939')
    window(x,.21,2.11,1.16,.86,'ffac59:3','673539')
    for j in (-.33,.33):
        box(x+j,.215,.84,.54,.06,1.02,'973238')
    ball(x+.71,.285,1.34,.094,'ffbe65')
    box(x,.16,3.51,2.35,.19,.64,'15434e')
    sign('H O M E',x,.28,3.52,.41,'ffe189:3')
    box(x,.52,.023,1.85,.82,.046,'b77845',.03)
    # Stepped clapboards fill the gable under the pitched slate roof.
    for j in range(16):
        box(x,-2.38,4.26+j*.17,8.4*(1-j/16),4.65,.18,'638e99')
    slope = atan2(2.92*Z,4.6)
    for s in (-1,1):
        for j in range(14):
            t = (j+.5)/14
            box(x+s*t*4.6,-2.34,7-t*2.92,.43,5.67,.21,'354267' if j%2 else '3c4c73',.025,-s*slope)
        box(x+s*2.3,.49,5.55,sqrt(4.6**2+(2.92*Z)**2),.18,.24,cream,.025,-s*slope)
    cylinder(x,0,5.24,.53,.18,cream,True)
    cylinder(x,.1,5.24,.43,.1,'ffb35d:2',True)
    box(x,.19,5.24,.062,.06,.99,cream)
    box(x,.19,5.24,.86,.06,.062,cream)
    box(x+2.64,-3.7,5.99,.8,.86,2.37,'a35a58')
    box(x+2.64,-3.7,7.21,.96,1.02,.16,cream)


def street():
    start('Maple Street')
    light(-4,5,15,2100,'b5c8ff',12,True)
    light(18,-5,10,1800,'b484ff',9,True)
    box(7.5,2,-.45,26,16,.68,'25334e',.12)
    box(7.5,7.04,-.13,26,5.92,.21,'27304b',.025)
    for i in range(13):
        for row in range(3):
            box(i*2-4.5,row*1.53+.765,-.05,1.987,1.518,.1,rng.choice(['707b90','69798d','788699']),.017)
        box(i*2-4.5,4.66,-.06,1.99,.18,.14,'a8adba')
    for y in (7.31,7.44):
        box(7.5,y,-.018,25.91,.075,.01,'ffb350',0)
    for k in (0,15):
        for j in range(8):
            box(k,5.14+.625*j,-.015,1.81,.32,.01,'c1c9ce',0)
    for k in (-2,3,8,11,17):
        box(k,4.96,-.013,.86,.32,.02,ink)
        for j in range(7):
            box(k-.36+j*.12,4.96,.003,.03,.31,.02,steel)
    for k in (-3,5,12,18):
        cylinder(k,6.25,-.02,.41,.02,ink)
        cylinder(k,6.25,-.009,.34,.013,'424c5d')
        for j in range(5):
            box(k,6.11+j*.07,.002,.45,.022,.01,ink)
    shop(0,8.4,'563656',True)
    shop(7.46,6.44,'a05451')
    house(15)
    for x in (-4.77,19.82):
        greenery(x,-.13,1.66,True)
        greenery(x,.52,.78)
    for x in (-3.6,4.17,10.67,18.73):
        box(x,.37,.32,.91,.76,.62,'864f4e',.055)
        greenery(x,.36,.62)
    for x in (-3.89,4.26,10.55,19.06):
        cylinder(x,.87,1.91,.065,3.82,ink)
        cylinder(x,.87,.39,.14,.78,ink)
        cylinder(x,.87,3.84,.29,.15,ink)
        cylinder(x,.87,4.14,.22,.51,'ffdb94:6')
        cylinder(x,.87,4.45,.34,.14,ink)
        ball(x,.87,4.59,.119,'b37946')
        light(x,1,4,175,'ffd488',.55)
    for x in (-4.94,20.05):
        for i in range(7):
            box(x,1.36+i*.44,.57,.12,.24,1.15,cream,.05)
        box(x,2.66,.63,.1,3.1,.18,cream)
    render('street',(7.5,1,2.3),46,34,80)


def station(kind, shell, accent):
    start('TV - ' + kind)
    light(-3,3,6,470,'ffdfa8',4,True)
    light(2,-3,5,390,'87aaff',3,True)
    light(3,3,3,155,'fff1de',3,True)
    wood, edge = '955337','efac69'
    for side in (-1,1):
        box(side*1.41,0,.5,.12,1.63,.91,wood,.035)
        for j in (-.63,.63):
            cylinder(1.32*side,j,.12,.086,.24,ink)
    for z in (.25,.92):
        box(0,0,z,3.07,1.69,.14,wood,.046)
        box(0,.84,z,3,.027,.085,edge)
    box(0,-.77,.55,2.8,.1,.65,'4c292a')
    box(-.29,0,.57,.085,1.64,.62,wood)
    for j in range(7):
        x = -1.24+j*.13
        box(x,.41,.565,.117,.7,.49,[cream,accent,steel,'d65c52'][j%4])
        box(x,.765,.67,.09,.01,.07,ink)
    box(.53,.25,.54,1.31,1.01,.39,'282338',.043)
    box(.33,.76,.58,.69,.015,.043,steel)
    for x in (.87,1.02):
        cylinder(x,.77,.55,.033,.03,mint,True)
    # A common front plane lets the client put a live title on either screen.
    modern = kind == 'tower'
    if modern:
        box(-.38,-.07,1.1,1.49,.69,.19,ink,.06)
        box(-.38,.24,2,2.1,.19,1.74,ink,.05)
    else:
        box(-.38,-.16,1.91,2.08,1.16,1.84,shell,.114)
        box(-.38,-.18,2.81,1.88,.86,.06,shell,.024)
        for j in range(9):
            box(.659,-.56+j*.067,2.24,.014,.03,.62,ink)
        for j in range(4):
            cylinder(.06+j*.123,.428,1.18,.041,.05,ink,True)
        cylinder(-1.18,.43,1.18,.032,.04,mint,True)
    box(-.38,.4,2.035,1.98,.19,1.5,'111529',.089)
    box(-.38,.484,2.035,1.8,.142,1.32,'112c43:0.55',.068)
    light(-.41,.85,2,7,'6ddaff',.6)
    if kind == 'tower':
        box(1.09,0,1.72,.59,1.05,1.46,'1d2336',.066)
        for z in (1.41,2.03):
            cylinder(1.08,.53,z,.22,.05,mint,True)
            cylinder(1.08,.56,z,.181,.04,ink,True)
        box(1.389,.02,1.72,.012,.82,1.11,'183046')
        for j in range(3):
            box(1.395,-.24+j*.1,1.88,.016,.035,.52,mint)
    elif kind == 'stick':
        box(1.074,.11,1.21,.81,1.06,.44,ink,.08)
        box(1.074,.11,1.45,.83,1.08,.089,accent,.03)
        cylinder(.94,.28,1.57,.089,.14,ink)
        cylinder(.94,.28,1.76,.031,.35,steel)
        ball(.94,.28,1.96,.136,'ec285f')
        for j in range(4):
            cylinder(1.05+j%2*.19,-.24+j//2*.18,1.52,.066,.078,cream)
    else:
        box(1.073,.065,1.14,.819,1.06,.31,shell,.055)
        box(1.073,.59,1.16,.64,.035,.11,ink)
        cylinder(1.31,.615,1.17,.024,.028,mint,True)
        if kind == 'cartridge':
            box(1.073,.065,1.32,.66,.81,.13,'85849e',.044)
            box(1.073,-.06,1.54,.51,.14,.36,'bcb9cf',.025)
            box(1.073,.012,1.57,.43,.01,.22,'5742ac')
            for x in (.87,1.26):
                box(x,.34,1.4,.14,.19,.06,accent)
        else:
            cylinder(1.073,.04,1.323,.361,.08,accent)
            cylinder(1.073,.04,1.37,.319,.055,shell)
            cylinder(1.073,.04,1.4,.064,.02,ink)
    # Controller and buttons on the cabinet lip.
    box(-.35,.688,1.07,.79,.32,.13,shell,.06)
    for x in (-.635,-.065):
        cylinder(x,.697,1.066,.18,.14,shell)
    for w,d in ((.068,.2),(.2,.068)):
        box(-.617,.693,1.15,w,d,.04,'0a1020')
    for i in range(4):
        cylinder(-.079+.098*cos(i*pi/2),.687+.098*sin(i*pi/2),1.156,.043,.038,
                 ['df3b69','4f8adb','ffb329','2b9a79'][i])
    render(kind,(0,0,1.5),6,6,100)


if 'street' in args:
    street()
if 'stations' in args:
    station('stick','4b365e','ff5685')
    station('cartridge','dfd6ca','7950b4')
    station('disc','8aa8bb','233759')
    station('tower','2e3246','38dfca')
print([(s.name,len(s.objects)) for s in scenes])
