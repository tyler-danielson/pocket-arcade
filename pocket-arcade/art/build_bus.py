"""Blender background build for the Pocket Shuttle and its two sliding doors.
Run with blender --background --factory-startup --python art/build_bus.py
"""
from pathlib import Path
import runpy
from math import pi, sin, cos, sqrt
import bpy

here = Path(__file__).resolve().parent
out = here.parent / 'isometric-assets' / 'town'
kit = runpy.run_path(str(here / 'build_streets.py'), init_globals={'targets': ['tools']})
start, box, light, disk, side, beam, post, sign, camera = (
    kit[k] for k in 'start box light disk side beam post sign camera'.split())
start('Pocket Shuttle')
sc = bpy.context.scene
kit['roundpart'].__globals__['scene'] = sc
sc.cycles.samples = 12
sc.cycles.max_bounces = 3
ink, rubber, steel, silver = '11213a', '10132a', '365571', '9fc6cf'
aqua, marine, ivory, orange = '0cbcb6', '006587', 'ffeaba', 'ff823c'
glass, sky, gold, bulb = '163a60', '346891', 'ffb836:2.2', 'ffe9ac:5'
red = 'ff4331:3'
door = 2.32
# Axles, deep wheel poplar and pinstriped hubs.
box(0,0,.62,7.35,2.12,.48,ink,.14)
for x in (-2.42,1.02):
    for s in (-1,1):
        disk(x,s*1.08,.63,.625,.21,ink)
        disk(x,s*1.14,.63,.545,.32,rubber)
        disk(x,s*1.296,.63,.36,.055,silver)
        disk(x,s*1.33,.63,.27,.04,steel)
        disk(x,s*1.36,.63,.149,.05,ivory)
        for i in range(6):
            a = i*pi/3
            disk(x+.204*cos(a),s*1.36,.63+.235*sin(a),.032,.03,silver)
# Split the passenger body either side of a real recessed entry.
for left,right in [(-3.8,door-.75),(door+.75,3.8)]:
    x,w = (left+right)/2,right-left
    box(x,0,1.98,w,2.45,2.98,aqua,.105)
    box(x,0,2.38,w,2.47,1.58,ivory,.077)
    for s in (-1,1):
        for z,h,c in [(1.56,.13,orange),(1.43,.085,ivory),(1.31,.085,marine)]:
            box(x,s*1.24,z,w-.015,.037,h,c,.012)
        for a,b in [(-3.78,-3.03),(-1.83,.42),(3.09,3.76)]:
            if left<=a and b<=right:
                box((a+b)/2,s*1.227,.57,b-a,.055,.18,marine,.022)
box(door,-.555,1.97,1.57,1.34,2.98,ink,.042)
box(door,.119,2.02,1.48,.05,2.22,steel,.02)
for i in range(3):
    y,z = 1.18-.32*i,.31+.252*i
    box(door,y,z,1.5,.39,.25,ink,.02)
    box(door,y+.19,z+.09,1.49,.045,.056,gold,.008)
    box(door,y,z+.13,1.46,.34,.024,steel)
for x in (door-.69,door+.69):
    post(x,.88,1.65,.038,2.18,orange)
    beam((x,.88,1.43),(x,1.238,.98),.039,gold)
    box(x,1.222,1.89,.093,.091,2.51,ink,.016)
box(door,1.18,3.04,1.56,.18,.13,bulb,.025)
light(door,.63,2.81,17,'ffbc55',.48)
# Panoramic passenger windows, upholstered seat backs and glints.
for s in (-1,1):
    for i in range(4):
        x = -3.025+i*1.284
        box(x,s*1.246,2.405,1.253,.077,1.334,ink,.065)
        box(x,s*1.287,2.407,1.12,.027,1.185,glass,.045)
        box(x,s*1.304,2.843,1.094,.028,.205,sky,.021)
        box(x,s*1.321,2.718,1.127,.034,.051,ink,.011)
        box(x-.24,s*1.308,1.99,.493,.039,.32,'245075',.042)
        for a in (-.32,-.19):
            beam((x+a,s*1.332,2.17),(x+a+.33,s*1.332,2.623),.027 if a<-.2 else .013,sky)
    box(3.42,s*1.24,2.43,.54,.071,1.33,ink,.039)
    box(3.42,s*1.277,2.43,.435,.043,1.15,glass,.03)
    box(-.715,s*1.253,.987,1.92,.07,.506,marine,.045)
    for z in (.78,.89,1,1.11):
        box(-3.389,s*1.25,z,.465,.045,.052,ink,.007)
    for x in (-3.7,-1.72,.321,3.57):
        box(x,s*1.27,.654,.13,.04,.076,gold,.017)
sign('POCKET',-.714,1.301,.992,.355,ivory)
# Wraparound windshield, double wipers, headlamps and a destination blind.
box(3.796,0,2.374,.16,2.327,1.735,ink,.069)
for s in (-1,1):
    box(3.883,.548*s,2.233,.033,1.034,1.247,glass,.034)
    box(3.905,.548*s,2.661,.034,1.015,.292,sky,.027)
    beam((3.931,.23*s,1.65),(3.941,.711*s,1.944),.023,ink)
    beam((3.942,.395*s,1.924),(3.942,.938*s,1.971),.028,ink)
    beam((3.54,1.21*s,2.879),(3.94,1.525*s,2.89),.045,steel)
    box(3.936,1.519*s,2.66,.164,.264,.448,ink,.052)
    box(4.023,1.519*s,2.657,.022,.196,.349,marine,.015)
    box(3.819,.839*s,1.021,.15,.584,.495,marine,.057)
    side(3.914,.77*s,1.029,.183,.043,ivory)
    side(3.944,.77*s,1.029,.137,.045,bulb)
    box(3.919,1.052*s,1.024,.057,.118,.307,gold,.022)
    for z,c in [(1.08,red),(1.325,gold)]:
        box(-3.806,1.052*s,z,.102,.219,.177,c,.028)
box(3.899,0,3.044,.064,2.02,.317,'08152b',.023)
for z in (.857,.979,1.101):
    box(3.825,0,z,.071,.92,.063,ink,.01)
box(3.806,0,1.403,.056,2.321,.091,ivory,.017)
for s in (-1,1):
    box(3.771*s,0,.541,.35,2.54,.281,steel,.076)
    box(3.933*s,0,.569,.067,2.396,.096,silver,.017)
box(3.979,0,.562,.025,.457,.213,orange,.012)
# Crown, marker lights and twin roof fans.
box(0,0,3.306,7.663,2.577,.344,marine,.086)
box(0,0,3.531,7.76,2.643,.368,ivory,.137)
for s in (-1,1):
    for x in (-3.53,-3.24,3.24,3.53):
        box(x,s*1.307,3.49,.16,.055,.092,gold,.019)
    for y in (-.991,-.707,0,.707,.991):
        box(s*3.876,y,3.493,.048,.146,.105,gold if s==1 else red,.021)
box(-1.18,0,3.798,3.084,1.754,.249,silver,.079)
for x in (-1.862,-.488):
    post(x,0,3.938,.563,.096,ivory)
    post(x,0,3.986,.456,.039,steel)
    for i in range(-3,4):
        q = sqrt(.205-(.113*i)**2)
        box(x+.113*i,0,4.016,.041,2*q,.043,silver,.008)
box(1.942,0,3.747,1.18,1.464,.12,silver,.044)
box(1.942,0,3.81,1.054,1.349,.08,sky,.038)
light(-2,3,6,338,'ffdead',5,True)
light(4,0,5,317,'bfd8ff',5,True)
light(-4,-2,6,377,'debcff',5,True)
camera(sc,'Shuttle',11.6,11.2,2)
# Separate leaves, registered to the body camera, slide along the curb axis.
layers = {'shuttle':set(sc.objects)}
for s,label in [(-1,'rear'),(1,'front')]:
    before = set(sc.objects)
    x = door+s*.375
    box(x,1.389,1.705,.746,.073,2.705,ink,.021)
    box(x,1.431,1.784,.641,.037,2.366,aqua,.017)
    box(x,1.454,1.852,.523,.018,2.032,glass,.022)
    box(x,1.47,1.528,.587,.03,.094,orange,.011)
    beam((x-.19,1.478,2.105),(x+.18,1.478,2.698),.034,sky)
    box(x-s*.313,1.472,1.72,.045,.021,2.493,ivory,.009)
    layers['shuttle-'+label] = set(sc.objects)-before
    for ob in layers['shuttle-'+label]:
        ob.name = 'Sliding '+label+' door'
if not globals().get('model_only'):
    sc.render.filepath = '//../isometric-assets/town/shuttle'
    bpy.data.libraries.write(str(here/'Pocket-Shuttle.blend'), {sc}, fake_user=True, compress=True)
    for name,objects in layers.items():
        for ob in sc.objects:
            if ob.type not in {'CAMERA','LIGHT'}:
                ob.hide_render = ob not in objects
        sc.render.filepath = str(out/name)
        bpy.ops.render.render(scene=sc.name,write_still=True)
