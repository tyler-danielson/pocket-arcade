"""Pocket Arcade floor models, Blender 5.2.
blender -b --factory-startup -P art/build_cabinets.py -- all
Use one or more cabinet keys instead of all to rebuild individual pairs.
Each file contains two true views (south, east) of one editable machine.
"""
from pathlib import Path
from math import pi, cos, sin, sqrt
import json
import runpy
import sys

import bpy
from mathutils import Vector

here=Path(__file__).resolve().parent
out=here.parent/'isometric-assets'/'machines'
out.mkdir(exist_ok=True)
lib=runpy.run_path(str(here/'build_hardware.py'),init_globals={'targets':['model']})
stage=lib['stage']
start, pos, paint, box, light = (stage[k] for k in ('start','pos','paint','box','light'))
roundpart, orb, cord = (lib[k] for k in ('roundpart','orb','cord'))
dark, black, chrome, ivory, red, gold, blue='191b29','0c1019','acb5ca','fff4d6','fa3337','ffcd29','2889ff'
# key | library title (+ alternate titles) | profile, controls, side treatment | shell, edge, accent, face
# A system prefix distinguishes ports of the same title. Plain titles match any system.
recipes="""
fix|Fix It Felix Jr. 64~Fix It Felix Jr.|nintendo one2 brick|1457ae 141c35 ff6b41 2780cc
msmini|dice:MSPACMAN|mini one0 maze|328ebe f56997 ffe05e 111e34
stonehome|dreamcast:Power Stone 2|candy four3 gem|f2ede5 eb693b ffc23b 333b59
strikew|fbneo:Street Fighter III 3rd Strike|candy two6 burst|eee9da 216aba ff4238 2a3957
twins|Space Twins|mini one2 orbit|392664 84bef9 f071c6 1a1841
bubble|Puzzle Bobble~Bust-A-Move|red two4 bubbles|c32832 f7f0d4 51dbc8 171c2b
break|Breakout|pong dial brick|242127 f7a226 f5e5bc f49033
cup98|Tecmo World Cup '98|red two4 field|c82535 fdf3e5 56c798 182332
club|Club Pacman~Lambada|classic one1 maze|201852 f76a39 fcdc24 142840
turtles|Teenage Mutant Ninja Turtles~TMNT|wide four2 shell|256153 141828 b2e75b 151d29
cartoon|The Simpsons Arcade Game~The Simpsons|wide four2 sky|338ddc f3ce29 f688a4 2c4577
hockey|NHL 98|sport two3 ice|123564 bb202f f9ecdd 202532
towers|Old Towers|tower one2 castle|33335b a770dc ffb95e 19172f
mrboom|MrBoom|sport four2 burst|692899 fac826 f76f51 141530
stone|Power Stone 2|naomi four3 gem|e7ebfe 276bc0 fac740 415271
tiles|2048|mini one0 tile|bc9b75 fbf1d5 fc713a e0caa8
sea|Santatlantean|classic one2 surf|174973 34cfc3 f55962 122e4a
mirror|Reflectron|tower dial prism|1e2244 f439af 57edfa 252a58
doom|Doom|tower one3 industrial|402931 cf5127 fbd85b 17191f
quiz|Retrotrivia|wide quiz quiz|451d71 fa4094 fcbb2f 25214b
prince|SdlPop~Prince of Persia|classic one2 arch|37214e d99a46 66daee 242247
worlds|Super Mario World|nintendo two3 hills|ed3339 fdf4e4 74d858 245eab
kong|Classic Kong|nintendo one1 girder|29afda 0c1b2a ff6750 58bede
boo|King Boo|candy one2 moon|752c91 eeeaf7 61e0f5 261745
force|Broforce|wide four3 bars|232f4e fb433f fdeac5 314653
crash|Crash Bandicoot N. Sane Trilogy|classic one3 palm|e66321 104b98 f5cc3b 613526
meat|Super Meat Boy|mini one2 saw|9f1b28 eee5ce ff4944 271c26
pegs|Peggle Deluxe~Peggle|candy roller bubbles|276bc7 f39231 fce852 12316b
tape|Tape to Tape|sport two3 ice|2c8cba 3d3251 f8b22e 195679
crashs|switch:Crash Bandicoot N. Sane Trilogy|naomi one3 palm|169a96 fd6725 ffd051 192446
kart|Mario Kart 8 Deluxe|sit wheel rainbow|1d84da e6293d ffeb4c 164584
diddy|Diddy Kong Racing|sit wheel palm|1b80d2 f24544 fdcd28 123576
fzero|F-Zero X|sit yoke speed|1e44ce 222347 fdda3e 354881
blitz|NFL Blitz 2001~NFL Blitz|wide four3 field|192240 fbd643 ff673b 1b272d
paper|Paperboy|classic bike city|dfddc0 192c44 f36b2b 3074b6
rash|Road Rash 64|bike bike speed|161820 f64a30 f2c439 232438
fox|Star Fox 64|tower yoke orbit|384675 b2c2df c8e945 262c4e
tetris|Tetris 64~Tetris|classic one2 tile|162867 389dff fdd640 132249
skate|Tony Hawk's Pro Skater 3|sport one4 bars|2b303a cecfc8 f49033 202331
gretzky|Wayne Gretzky's 3D Hockey '98|wide four3 ice|142c4a 31bbee fa633e 213453
wave|Wave Race 64|bike bike surf|0a88bf f8ecbd f76c34 26648a
pac|Pac-Man|midway one0 maze|ffca0a 14132f fb4a31 eca91e
galaga|Galaga|midway one1 orbit|141628 c82733 53d495 191c29
sf2|Street Fighter II|blue two6 burst|153577 131d3a fe6544 1c62b6
slug|Metal Slug|red two4 industrial|bc2732 fff0cd ffa626 18161a
metroid|Super Metroid|classic one4 orbit|54256a fd843c 9cef61 2b2748
country|Donkey Kong Country|nintendo two3 palm|83532f 57bb56 ffce4a 3d4d39
link|A Link to the Past~The Legend of Zelda|tower one3 gem|135649 ecba4f 71d8b6 134339
hades|Hades|classic one4 industrial|321b2c e0382e ffd157 722031
hollow|Hollow Knight|tower one3 moon|152a4d b4dfef 8d86e5 25324a
cuphead|Cuphead|classic two4 arch|dda952 e13527 fbf0d4 322736
farm|Stardew Valley|mini one3 hills|3163b1 f1ac45 7bc254 824a37
pong|Pong|pong paddles veneer|8d4c2e ffb409 fff6cf f0a116
jam|NBA Jam|wide four3 ball|171521 fa6320 fbe54c 242741
strike|Street Fighter III 3rd Strike|blue two6 burst|1557b6 0e2446 f3be2c 1a4395
ms|Ms. Pac-Man|midway one0 maze|48acd9 fc4e8b ffe640 77cff0
world|Cruis'n World|sit wheel flag|ec3140 176cd3 ffea3e 1f2551
"""
designs={}
for row in recipes.strip().splitlines():
    key,aliases,shape,palette=row.split('|')
    designs[key]=(aliases.split('~'),*shape.split(),*palette.split())
built={}


def profile_mesh(name,outline,left,right,material,radius=0):
    # Extrude a side elevation across the cabinet width.
    mesh=bpy.data.meshes.new(name)
    n=len(outline)
    points=[pos(x,y,z) for x in (left,right) for y,z in outline]
    sides=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    mesh.from_pydata(points,[],[tuple(reversed(range(n))),tuple(range(n,n*2)),*sides])
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return paint(obj,material,radius)


def band(pts,c,r=.012):
    cord(pts,c,r)
    # Keep pinstriping sharp and straight around shell bends.
    curve=scene.collection.objects[-1].data
    for p in curve.splines[0].bezier_points:
        p.handle_left_type=p.handle_right_type='VECTOR'


def circle(x,y,z,r,c,front=False):
    roundpart(x,y,z,r,.017,c,front)


def side_graphic(x,sign,art,base,trim,accent,kind):
    # Side-panel transfers are original flat vector shapes in local shell coordinates.
    depth=0
    slim=kind in ("sit","bike")
    def fit(y,z):
        if slim:return (-.36+(y+.16)*.457,z*.88)
        if kind in ("candy","naomi"):return (-.198+(y+.16)*.715,.29+z*.788)
        if kind=="mini":return (-.192+(y+.16)*.89,.06+z*.896)
        return (y,z)
    def plane():
        nonlocal depth
        depth+=.00029
        return sign*(x+.001+depth)
    def decal(points,c):
        a=plane()
        profile_mesh('Side inlay',[fit(*p) for p in points],min(a,a+sign*.00024),max(a,a+sign*.00024),c)
    def line(coords,c,r=.012):
        a=plane()
        band([(a,*fit(y,z)) for y,z in coords],c,r)
    def disc(y,z,r,c,n=32):
        decal([(y+r*cos(i*2*pi/n),z+r*1.15*sin(i*2*pi/n)) for i in range(n)],c)
    def star(y,z,r,c,n=5):
        decal([(y+sin(pi*i/n)*r*(.48 if i%2 else 1),
                z+cos(pi*i/n)*r*(.48 if i%2 else 1)*1.15) for i in range(2*n)],c)
    def bars(c1,c2):
        for i,c in enumerate([c1,c2,c1]):
            y=-.49+i*.153
            decal([(y,.25),(y+.102,.36),(y+.54,1.29),(y+.43,1.19)],c)
    y,z=-.156,1.68
    if art=='veneer':
        for j in range(14):
            y=-.524+j*.061
            line([(y,.17),(y+.012,.72),(y-.017,1.27),(y+.024,1.77),(y,2.31)],'723920' if j%3 else 'b26835',.005)
        line([(-.53,2.29),(-.53,.15),(.306,.15),(.306,2.29)],'482415',.018)
    elif art in ('ice','field','bars','speed'):
        bars(trim,accent)
        for i in range(3):
            line([(-.525,1.78+.109*i),(.05,1.356+.109*i)],trim if i!=1 else accent,.036)
        if art=='ice':
            disc(y,z,.294,ivory)
            disc(y,z,.256,trim)
            disc(y,z,.217,dark)
            for s in (-1,1):
                line([(y+s*.191,z+.36),(y-s*.154,z-.19),(y-s*.291,z-.167)],ivory,.03)
            disc(y,z-.264,.055,black)
        elif art=='field':
            disc(y,z,.29,accent)
            disc(y,z,.232,'217651')
            for i in range(3):
                line([(y-.165,z-.11+i*.11),(y+.165,z-.11+i*.11)],ivory,.013)
            line([(y,z-.25),(y,z+.25)],ivory,.013)
            star(y,z,.139,trim)
        elif art=='speed':
            for i,c in enumerate([accent,trim,ivory]):
                v=1.55+i*.219
                decal([(-.484,v),(-.147,v+.256),(.091,v),(-.139,v+.093)],c)
        else:
            for i in range(4):star(-.421+i*.123,2.307-.082*i,.064,ivory)
            star(-.211,1.76,.247,accent)
    elif art in ('orbit','moon','bubbles'):
        for i in range(15):
            u=-.471+(i*43%63)/100
            v=.34+(i*73%189)/100
            if art=='bubbles':
                r=.068+(i%4)*.021
                disc(u,v,r,[trim,accent,'2ebcf3','fd7045'][i%4])
                disc(u-.022,v+.029,r*.32,ivory,12)
            else: star(u,v,.033+(i%3)*.014,accent if i%2 else ivory,4)
        if art=='moon':
            disc(y,z,.272,ivory)
            disc(y+.073,z+.082,.224,base)
            star(y+.068,z+.08,.109,accent,4)
            for i in range(4):
                u=-.511+i*.163
                line([(u,.219),(u,.77),(u+.076,1.066),(u+.147,.77),(u+.147,.219)],trim,.016)
        elif art=='orbit':
            disc(y,z,.252,trim)
            disc(y-.032,z+.036,.202,accent)
            line([(y+.369*cos(i*pi/16),z+.138*sin(i*pi/16)+.195*cos(i*pi/16)) for i in range(33)],ivory,.02)
            for i in range(3):line([(-.49+i*.12,.39),(-.25+i*.12,1.096)],trim,.019)
    elif art in ('castle','brick','tile','girder','city'):
        shades=[trim,accent,ivory,'f66038','42c6de']
        if art=='brick':
            for i in range(7):
                for j in range(4):
                    if (j,i) in [(2,2),(1,1),(0,5),(3,6)]:continue
                    u=-.513+j*.17
                    v=1.31+i*.13
                    decal([(u,v),(u+.152,v),(u+.152,v+.107),(u,v+.107)],shades[(i//2)%5])
            line([(-.14,.246),(-.368,.794),(.158,1.29)],accent,.017)
            disc(.151,1.28,.064,ivory)
        elif art=='tile':
            for i,count in enumerate([4,4,3,4,2,2,1,2,0,0,2,2]):
                for j in range(count):
                    u=-.521+j*.164
                    v=.239+i*.17
                    decal([(u,v),(u+.149,v),(u+.149,v+.15),(u,v+.15)],shades[(i+j//2)%5])
                    line([(u+.019,v+.025),(u+.019,v+.126),(u+.109,v+.126)],ivory,.008)
        elif art=='girder':
            for i in range(5):
                v=.39+i*.408
                s=(-1)**i*.133
                for j in (0,.066):
                    line([(-.495,v+j),(.121,v+s+j)],trim,.023)
                for j in range(4):
                    line([(-.326+j*.055,v+s*.5),(-.326+j*.055,v+.361+s*.5)],accent,.009)
        else:
            disc(-.18,1.88,.224,accent)
            for i,h in enumerate([1.63,1.012,1.364,1.588]):
                u=-.527+i*.173
                decal([(u,.21),(u,h),(u+.151,h),(u+.151,.21)],trim)
                for j in range(4):
                    v=h-.126-j*.191
                    decal([(u+.05,v),(u+.1,v),(u+.1,v-.086),(u+.05,v-.086)],ivory)
                if art=='castle':decal([(u,h),(u+.067,h+.211),(u+.151,h)],accent)
    elif art in ('palm','surf','hills','sky'):
        disc(-.182,1.814,.257,accent)
        for j in range(4):
            v=.44+j*.241
            line([(-.505+i*.066,v+.071*sin(i+j)) for i in range(11)],trim if j%2 else ivory,.046)
        if art=='palm':
            line([(-.365,.738),(-.151,1.291),(-.124,1.663)],'774524',.039)
            for i in range(6):
                a=i*pi/3
                decal([(-.124,1.663),(-.121+.144*cos(a),1.88+.183*sin(a)),(-.125+.317*cos(a),1.666+.283*sin(a))],'49a048')
        elif art=='sky':
            for u,v in [(-.301,1.653),(-.103,2.087)]:
                for i in range(3):disc(u+.082*i,v+.049*(i%2),.107,ivory)
        elif art=='surf':
            disc(-.196,1.552,.285,ivory)
            disc(-.128,1.487,.241,base)
            line([(-.469,1.477),(-.29,1.228),(.132,1.33)],trim,.047)
        else:
            star(y,z+.141,.182,ivory)
    elif art in ('industrial','saw','shell'):
        bars(trim,accent)
        for i in range(12):
            a=i*pi/6
            decal([(y,z),(y+.351*cos(a),z+.387*sin(a)),(y+.24*cos(a+.501),z+.275*sin(a+.501))],trim)
        for r,c in [(.24,dark),(.208,accent),(.161,black)]:disc(y,z,r,c,6 if art=='shell' else 24)
        if art=='shell':
            for i,c in enumerate(['fd693c','b877e7','4183ec','ff3c48']):
                line([(-.495,2.08+i*.085),(.059,1.984+i*.085)],c,.034)
        if art=='industrial':
            for i in range(4):line([(-.401+.12*i,2.05),(-.49+.12*i,2.27)],trim,.034)
        disc(y,z,.082,trim)
    elif art in ('gem','prism','arch','quiz'):
        for i in range(3):
            u=-.49+i*.206
            v=.922+.237*(i%2)
            line([(u,.289),(u,v),(u+.087,v+.203),(u+.179,v),(u+.179,.289)],trim,.026)
        if art=='quiz':
            line([(-.397,1.986),(-.335,2.15),(-.086,2.156),(.021,2.048),(.011,1.928),(-.154,1.758),(-.154,1.601)],accent,.061)
            disc(-.154,1.417,.071,ivory)
        elif art=='arch':
            for i in range(3):
                line([(y+.322*cos(j*pi/15),1.526+i*.103+.467*sin(j*pi/15)) for j in range(16)],trim,.027)
            star(y,1.715,.155,accent)
        else:
            decal([(-.502,1.916),(-.365,2.139),(-.056,2.139),(.078,1.916),(-.218,1.36)],accent)
            decal([(-.502,1.916),(-.249,1.916),(-.218,1.36)],trim)
            decal([(-.365,2.139),(-.056,2.139),(-.249,1.916)],ivory)
            star(-.039,2.097,.126,ivory,4)
    elif art=='ball':
        bars(trim,accent)
        for i in range(13):
            a=2*pi*i/13
            decal([(y,z),(y+.35*sin(a),z+.62*cos(a)),(y+.23*sin(a+.32),z+.4*cos(a+.32))],trim)
        disc(y,z,.318,accent)
        disc(y,z,.293,black)
        disc(y,z,.274,'fa6b22')
        line([(y-.23,z-.163),(y+.23,z+.163)],black,.017)
        line([(y-.139,z+.26),(y+.139,z-.26)],black,.016)
        for s in (-1,1):
            line([(y-.238*s,z-.105*s),(y-.16*s,z-.111*s),(y-.052*s,z-.176*s),(y+.02*s,z-.288*s)],black,.015)
        star(-.39,2.25,.085,ivory)
    elif art=='maze':
        for i,c in enumerate([trim,accent,dark]):
            line([(-.48+.077*i,.22),(-.48+.077*i,1.18),(-.35+.077*i,1.34),
                  (.05+.077*i,1.34),(.05+.077*i,.53),(.14+.077*i,.43)],c,.028)
        for i in range(7):disc(-.108,.5+i*.106,.027,ivory,10)
        disc(y,z+.132,.328,trim)
        disc(y,z+.132,.277,accent)
        disc(y,z+.132,.221,base)
        star(y,z+.132,.168,ivory)
        for u,v in [(-.41,2.29),(.109,2.18),(.186,1.529)]:star(u,v,.083,accent,4)
    elif art=='rainbow':
        for i,c in enumerate(['fb3939','ff9818','fff13d','4cca69','51eeff','b459dd']):
            line([(-.514+.05*i,.233),(-.49+.053*i,.896),(-.126+.046*i,1.379),
                  (-.095+.038*i,1.795),(-.382+.063*i,2.167)],c,.023)
        star(-.419,1.767,.143,accent)
        star(-.117,.724,.093,ivory)
    elif art=='flag':
        for i in range(4):
            for j in range(5):
                u,v=-.523+.133*i,.65+.14*j+.11*i
                decal([(u,v),(u+.134,v+.11),(u+.134,v+.251),(u,v+.141)],ivory if (i+j)%2 else black)
        for i,c in enumerate([trim,accent,trim]):
            line([(-.526,.4+i*.072),(-.015,.822+i*.072)],c,.022)
        star(-.289,1.906,.215,accent)
    else:
        bars(trim,accent)
        for i in range(12):
            a=i*pi/6
            decal([(y,z),(y+.317*sin(a),z+.623*cos(a)),(y+.281*sin(a+.18),z+.527*cos(a+.18))],accent if i%2 else ivory)
        disc(y,z,.192,trim)
        decal([(-.181,2.1),(.104,2.1),(-.115,1.765),(.061,1.765),(-.334,1.218),(-.221,1.62),(-.392,1.62)],accent)


def controls(layout,w,y,z):
    def button(u,v,c,r=.032):
        roundpart(u,v,z+.01,r+.009,.026,black)
        roundpart(u,v,z+.029,r,.029,c)
    if layout in ('paddles','dial','roller'):
        y=max(y,.509) if y>.46 else y
        for x in ([-w*.311,w*.311] if layout=='paddles' else [-.13]):
            roundpart(x,y,z+.009,.098,.024,chrome)
            roundpart(x,y,z+.059,.087,.092,black)
            if layout=='roller':orb(x,y,z+.056,.087,.169,ivory)
            else:box(x,y-.04,z+.11,.012,.055,.01,ivory)
        if layout!='paddles':button(.17,y,red,.047)
    elif layout in ('wheel','yoke','bike'):
        roundpart(0,y-.077,z+.106,.119,.139,black,True)
        if layout=='wheel':
            cord([(.17*cos(i*pi/12),y+.033-.091*sin(i*pi/12),z+.151+.164*sin(i*pi/12)) for i in range(25)],black,.032)
            for i in range(3):
                a=i*2*pi/3-pi/2
                band([(0,y+.035,z+.151),(.16*cos(a),y+.033-.084*sin(a),z+.151+.158*sin(a))],chrome,.02)
            roundpart(0,y+.052,z+.151,.061,.043,red,True)
            roundpart(.357,y,z+.071,.021,.144,chrome)
            orb(.357,y,z+.155,.051,.107,black)
        else:
            band([(-.34,y,z+.18),(-.23,y,z+.18),(-.13,y,z+.107),(.13,y,z+.107),(.23,y,z+.18),(.34,y,z+.18)],chrome,.028)
            for s in (-1,1):
                band([(s*.239,y,z+.18),(s*.391,y+.017,z+(.18 if layout=='bike' else .317))],black,.046)
                button(s*.464,y-.053,red)
    elif layout=='quiz':
        for i,c in enumerate([blue,red,gold,'48db88']):
            button((i-1.5)*.254,y,c,.089)
    else:
        players={'one':1,'two':2,'four':4}[layout[:-1]]
        count=int(layout[-1])
        span=w*.946/players
        for j in range(players):
            x=span*(j-(players-1)/2)
            c=[blue,'fa5b39','35d573','ffca24'][j] if players==4 else (red if not j else blue)
            stick=x-(.185*span if count else 0)
            v=y+(.047 if players==4 and j in (1,2) else 0)
            roundpart(stick,v,z+.007,.062,.018,black)
            roundpart(stick,v,z+.073,.016,.141,chrome)
            orb(stick,v,z+.144,.044 if players==4 else .053,.108,c)
            if count==0:
                for k in (1,2):button(x+.132*k,v-.047,ivory)
            for k in range(count):
                col=k%3 if count>4 else k
                step=.061 if players==4 else .088
                u=x+.028+col*step
                color=[red,gold,'44c470',blue][k] if count==4 else (ivory if count==6 and k%3==1 else c)
                button(u,v+(.056-k//3*.105 if count==6 else -.012*col),color,.023 if players==4 else .032)
            if players<4 and count:button(x-.021,v-.121,ivory,.022)


def machine(key):
    global scene
    aliases,kind,layout,art,base,trim,accent,face=designs[key]
    start('Floor • '+key)
    scene=bpy.context.scene
    roundpart.__globals__['scene']=scene
    scene.cycles.samples=7
    scene.cycles.max_bounces=3
    scene.render.image_settings.quality=94
    scene.render.resolution_x=960
    scene.render.resolution_y=768
    scene.render.filepath=str(out/key)
    # half width, top, deck, crown overhang, crown height, glass lip, glass rake
    a,h,t,hood,cap,lip,rake={
        'pong':(.619,2.47,1.05,.417,.337,.323,.051),
        'midway':(.603,2.81,1.18,.399,.368,.253,.151),
        'wide':(.608,2.86,1.14,.349,.413,.175,.132),
        'blue':(.639,3,1.117,.39,.507,.19,.112),
        'sit':(.616,2.67,.92,.103,.385,-.059,.141),
        'bike':(.57,2.56,.98,.122,.388,-.071,.091),
        'red':(.642,2.915,1.17,.379,.483,.243,.145),
        'candy':(.668,2.56,.997,.331,.37,.21,.219),
        'naomi':(.648,2.765,1.065,.299,.415,.175,.115),
        'nintendo':(.599,2.764,1.151,.371,.373,.226,.188),
        'mini':(.586,2.466,1.027,.301,.346,.222,.125),
        'sport':(.635,2.87,1.138,.33,.404,.141,.136),
        'tower':(.61,2.96,1.185,.392,.412,.259,.17),
        'classic':(.618,2.769,1.13,.345,.368,.212,.165)
    }[kind]
    seat=kind in ('sit','bike')
    candy=kind in ('candy','naomi')
    wide=kind in ('sport','wide','blue')
    if kind!="pong":hood=min(hood,lip+.107)
    body=.056 if seat else .365 if wide else .441
    back=-.599
    chin=t+.064
    roof=h-cap
    # Non-rectangular side cuts, stepped monitor recesses and contrasting T-molding.
    outline=[(back,.089),(body,.089),(body,t-.19)]
    if kind=='pong':
        outline.extend([(.397,t-.099),(.397,h-.065),(.325,h)])
    else:
        if not wide and not candy and not seat: outline.extend([(.57,t-.084),(.57,t+.019)])
        outline.extend([(lip+.062,chin),(lip-rake+.052,roof-.107),(hood,roof-.013),(hood,h-.056),(hood-.08,h)])
    if kind in ('blue','tower','red'):
        outline.extend([(-.379,h),(back,h-.277)])
    elif candy:
        outline.extend([(-.285,h),(-.295,roof),(-.519,roof-.12),(back,roof-.276)])
    else:outline.extend([(-.483,h),(back,h-.123)])
    if candy:
        outline.extend([(back,chin),(-.483,t-.066),(-.428,t-.29),(-.428,.277),(back,.188)])
    profile_mesh('Shell',outline,-a+.025,a-.025,dark if kind!='pong' else face,.023)
    for s in (-1,1):
        profile_mesh('Laminated side',outline,min(s*(a-.049),s*a),max(s*(a-.049),s*a),base,.013)
        band([(s*(a-.011),y,z) for y,z in outline+[outline[0]]],trim,.015)
        side_graphic(a,s,art,base,trim,accent,kind)
    box(0,-.064,.076,2*a-.04,1.045,.144,black,.024)
    box(0,body+.003,t/2,2*a-.103,.039,t-.171,face,.014)
    box(0,body+.029,.173,2*a-.137,.019,.038,trim)
    if not seat:
        slots=1 if kind=='pong' else 2
        for j in range(2 if layout.startswith('four') else 1):
            u=(j-.5)*.465 if layout.startswith('four') else 0
            if kind=='pong':u=.353
            box(u,body+.039,.581,.387,.053,.574,black,.035)
            box(u,body+.066,.586,.351,.018,.52,'323340',.021)
            box(u,body+.083,.456,.281,.023,.171,dark)
            for i in range(slots):
                x=u+(i-(slots-1)/2)*.152
                box(x,body+.084,.724,.124,.033,.159,black)
                box(x,body+.106,.751,.089,.023,.06,'ff3622:1.6')
                box(x,body+.122,.761,.054,.007,.011,dark)
                box(x,body+.101,.663,.067,.019,.033,chrome)
            circle(u,body+.1,.585,.02,chrome,True)
    deck=1.389 if wide or layout.startswith('four') else 2*a-.041
    end=.274 if seat else .63
    mid=(lip+end)/2
    box(0,mid,t-.046,deck,end-lip+.058,.185,face if kind!='pong' else black,.039)
    box(0,mid,t+.039,deck+.005,end-lip+.046,.053,trim,.018)
    box(0,mid,t+.067,deck-.042,end-lip+.015,.033,black if kind in ('pong','midway') else base,.016)
    box(0,end+.027,t-.026,deck-.114,.017,.034,accent)
    controls(layout,deck,mid+.019,t+.085)
    if seat:
        box(0,.276,.112,1.121,.745,.154,dark,.025)
        box(0,.373,.264,.467,.451,.268,black,.046)
        if kind=='sit':
            box(0,.403,.44,.54,.433,.139,base,.069)
            box(0,.572,.742,.549,.132,.772,base,.065)
            box(0,.493,.897,.381,.063,.312,black,.031)
            box(0,.644,.948,.366,.017,.069,accent)
            for s in (-1,1): box(s*.249,.451,.519,.093,.353,.159,trim,.038)
        else:
            orb(0,.39,.48,.25,.49,base,1.12)
            box(0,.452,.699,.32,.381,.139,black,.065)
            box(0,.638,.52,.207,.044,.087,'ef4531:1.5')
    if candy:
        for s in (-1,1):
            box(s*(a-.012),lip+.007,1.541,.096,.137,1.667,ivory,.045)
            box(s*(a-.009),lip+.085,1.534,.077,.033,.648,trim)
        box(0,hood-.223,h,.928,.239,.093,trim,.045)
    if key=='kart':
        for s in (-1,1):
            box(s*.435,-.211,h+.043,.298,.249,.099,dark,.028)
            for j,c in enumerate(['ff4433:1.4','ffcd39:1.1','61ff88:1.1']):
                circle(s*(.352+j*.084),-.208,h+.099,.039,c)
        box(0,.657,.851,.303,.029,.264,ivory,.014)
        for i in range(3):
            for j in range(3):
                if (i+j)%2==0:box((i-1)*.096,.675,.851+(j-1)*.085,.096,.014,.085,dark,.003)
    if kind in ('blue','wide','sport','red','tower'):
        for s in (-1,1):
            for i in range(5):
                box(s*(.404+i*.029),-.204,h+.005,.016,.293,.011,black,.004)
    # Separate planes for the live artwork and the scrolling marquee. Their corners
    # are projected by the same orthographic camera as the exported casing.
    front=hood+.034 if kind!='pong' else .437
    box(0,front-.077,h-cap/2,2*a-.064,.177,cap,base if candy else black,.023)
    box(0,front+.017,h-cap/2,2*a-.114,.025,cap-.037,trim,.01)
    def quad(w,hi,lo,top,bottom):
        return [(-w/2,top,hi),(w/2,top,hi),(w/2,bottom,lo),(-w/2,bottom,lo)]
    marquee=quad(2*a-.142,h-.043,roof+.043,front+.031,front+.031)
    top=roof-.238
    bottom=t+(.432 if seat else .219)
    def glass(z):
        if kind=="pong":return .404
        return lip-(z-chin)/(roof-.107-chin)*rake+.078
    sw=2*a-(.281 if kind=='midway' else .21)
    if kind=='pong':
        top+=.065
        bottom+=.055
        sw=.806
    screen=quad(sw,top,bottom,glass(top),glass(bottom))
    for inset,c in [(0,accent),(.021,black),(.057,'102037')]:
        high,low=top+.071-inset,bottom-.071+inset
        half=sw/2+.071-inset
        side=[(glass(low)+inset*.16,low),(glass(high)+inset*.16,high),
              (glass(high)-.044,high),(glass(low)-.044,low)]
        profile_mesh('CRT bezel',side,-half,half,c,.004)
    # A linked quarter turn renders the east view without reversing controls.
    model=bpy.data.collections.new(key+' • cabinet')
    scene.collection.children.link(model)
    for ob in list(scene.collection.objects):
        model.objects.link(ob)
        scene.collection.objects.unlink(ob)
    twin=bpy.data.objects.new('East view',None)
    scene.collection.objects.link(twin)
    twin.instance_type='COLLECTION'
    twin.instance_collection=model
    twin.rotation_euler.z=pi/2
    twin.location=(1.5,1.5,0)
    light(-2.5,3.4,6.7,407,'fff1db',4,True)
    light(4.37,-3.8,5.6,498,'c0d5ff',4,True)
    light(4.49,2.5,4.16,237,'fff7ea',4,True)
    camera=bpy.data.cameras.new(key+' • isometric')
    camera.type='ORTHO'
    camera.ortho_scale=6/sqrt(2)
    cam=bpy.data.objects.new('Paired views',camera)
    scene.collection.objects.link(cam)
    axis=Vector((1,-1,1))
    cam.location=pos(.75,-.75,1.5)+axis*14
    cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.camera=cam
    def projected(points):
        return [[round(480+(x-y)*320,2),round(1248+((x+y)/sqrt(3)-z)*320,2)] for x,y,z in points]
    built[key]=(scene,dict(names=aliases,marquee=projected(marquee),screen=projected(screen),
                         colors=[base,trim,accent,face],layout=layout))
    return scene


def render(key):
    bpy.ops.render.render(write_still=True,scene=built[key][0].name)


def manifest():
    assert set(built)==set(designs)
    entries=[json.dumps(k)+':'+json.dumps(built[k][1],separators=(',',':')) for k in designs]
    (out/'manifest.js').write_text('// Generated by art/build_cabinets.py\nwindow.ARCADE_MACHINES={\n  '+
                                   ',\n  '.join(entries)+'\n};\n',encoding='utf8')


args=globals().get('targets') or sys.argv[sys.argv.index('--')+1:]
for key in designs:
    if 'all' in args or key in args:
        machine(key)
        if 'model' not in args:render(key)
if 'all' in args:manifest()
