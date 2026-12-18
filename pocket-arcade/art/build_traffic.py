"""Render the town fleet. blender -b --factory-startup -P art/build_traffic.py
Requires FFmpeg on PATH. Pass -- shuttle taxi etc. to rebuild selected vehicles.
"""
from math import pi, sin, cos, sqrt
from pathlib import Path
import bpy, runpy, subprocess, sys, tempfile
from mathutils import Vector

here = Path(__file__).resolve().parent
out = here.parent / 'isometric-assets' / 'town'
kit = runpy.run_path(str(here/'build_streets.py'), init_globals={'targets':['tools']})
fleet = ['shuttle','coupe','taxi','pickup','cabrio']
keys = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else fleet
gpu = False
prefs = bpy.context.preferences.addons['cycles'].preferences
for backend in ['OPTIX','CUDA']:
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        for device in prefs.devices:
            device.use = device.type == backend
            if device.use:
                print('Using', backend, device.name, flush=True)
                gpu = True
        if gpu: break
    except (TypeError,RuntimeError):
        continue

def shuttle():
    model = runpy.run_path(str(here/'build_bus.py'), init_globals={'model_only':True})
    box = model['box']
    # Only the boarding side is visible in the close-up. Finish the other
    # side and the rear for the rotating views without changing those layers.
    box(2.32,-1.19,1.96,1.53,.17,2.92,'0cbcb6',.042)
    box(2.32,-1.293,2.402,1.52,.054,1.613,'ffeaba',.031)
    box(2.32,-1.334,2.4,1.38,.052,1.33,'11213a',.04)
    box(2.32,-1.371,2.4,1.25,.03,1.17,'163a60',.026)
    for z,c in [(1.56,'ff823c'),(1.43,'ffeaba'),(1.31,'006587')]:
        box(2.32,-1.3,z,1.56,.065,.105,c,.01)
    box(-3.81,0,2.406,.099,2.21,1.363,'11213a',.056)
    box(-3.868,0,2.406,.043,2.04,1.192,'163a60',.039)
    box(-3.892,0,2.842,.037,1.98,.20,'346891',.023)
    box(-3.81,0,1.575,.07,2.36,.139,'ff823c',.013)
    for i in range(4):
        box(-3.811,0,.86+.132*i,.045,1.54,.071,'006587',.016)
    for y in (-.98,.98):
        box(-3.847,y,1.05,.101,.23,.47,'ff4331:4',.03)
    box(-3.969,0,.558,.037,.526,.225,'ffba51',.017)
    return model['sc']

def driver():
    # The open convertible is the one car whose seats can be seen from above.
    orb,beam,box,side = (kit[k] for k in ('orb','beam','box','side'))
    y = -.37
    skin,hair,tee = 'c8774d','39233a','ffad29'
    box(-.415,y,1.558,.386,.492,.442,tee,.09)
    orb(-.408,y,1.956,.236,.552,skin)
    orb(-.478,y,2.118,.264,.375,hair)
    orb(-.62,y,1.98,.142,.355,hair,1.59)
    orb(-.567,y,2.319,.137,.299,hair)
    side(.09,y,1.598,.214,.047,'232840')
    for s in (-1,1):
        box(-.189,y+s*.097,2.003,.059,.169,.108,'132541',.023)
        beam((-.374,y+s*.218,1.652),(-.11,y+s*.215,1.534),.076,tee)
        beam((-.11,y+s*.215,1.534),(.085,y+s*.184,1.682),.055,skin)
        orb(.085,y+s*.184,1.682,.071,.144,skin)
    box(-.18,y,2.023,.043,.089,.032,'132541')

def render(key):
    assert key in fleet
    bus = key == 'shuttle'
    sc = shuttle() if bus else kit['build'](key)
    if key=='cabrio': driver()
    sc.render.use_persistent_data = True
    sc.cycles.device = 'GPU' if gpu else 'CPU'
    sc.cycles.samples = 6 if gpu else 3
    sc.cycles.max_bounces = 2
    sc.cycles.use_denoising = True
    size,span,pivot = (448,12.8,2) if bus else (272,7.8,1.25)
    sc.camera.data.ortho_scale = span/sqrt(2)
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.compression = 8
    sc.render.film_transparent = True
    with tempfile.TemporaryDirectory(prefix='pocket-traffic-') as folder:
        # Rotate the camera around the axle plane. Frame 0 points along
        # world +X, frame 8 along +Y. All frames use the same ground anchor.
        for i in range(32):
            a = 2*pi*i/32
            axis = Vector((cos(a)+sin(a),sin(a)-cos(a),1))
            sc.camera.location = kit['pos'](0,0,pivot)+axis*36
            sc.camera.rotation_euler = (-axis).to_track_quat('-Z','Y').to_euler()
            sc.render.filepath = str(Path(folder)/f'{i:02d}')
            bpy.ops.render.render(scene=sc.name,write_still=True)
            if i%8==0: print('Traffic',key,i,flush=True)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','1','-i',str(Path(folder)/'%02d.png'),
                        '-vf','tile=8x4','-frames:v','1','-c:v','libwebp','-quality','92',
                        str(out/f'traffic-{key}.webp')],check=True)
    print('Completed traffic sprite sheet',key,flush=True)

for key in keys:
    render(key)
