/* The street and TV renders share the world camera. The room grows around the TVs. */
(function(root){
  'use strict';
  const base='isometric-assets/neighborhood/';
  const gold='#ffd184',mint='#7affdf',sq=1/Math.sqrt(3);
  // Small TV faces use familiar abbreviations. The prompt and menu keep the catalog name.
  const screenNames=new Map([['nes','NES'],['snes','SNES'],['gba','GBA'],['fbneo','FBNeo'],['c64','C64'],['n64','N64']]);
  // Match the off-center screens in build_hardware.py and build_neighborhood.py.
  const hardwareScreen={x:-.749,y:.538,z:1.949,scale:.8};
  const fallbackScreen={x:-.38,y:.557,z:2.035,scale:1};
  const hardware=new Set([
    'c64','dice','dreamcast','fbneo','gba','mame','megadrive','mrboom','naomi','nes',
    'pcengine','prboom','pygame','sdlpop','snes','steam','switch','n64','psx'
  ]);
  const aliases=new Map([['arcade','mame'],['genesis','megadrive'],['playstation','psx']]);
  function hardwareFor(id){
    const key=aliases.get(id)||id;
    return hardware.has(key)?key:null;
  }
  function closeup(id){
    const key=hardwareFor(id);
    return key?base+'hardware/'+key+'-close.webp':'';
  }
  function model(system){
    const key=hardwareFor(system.id);
    if(key)return 'hardware/'+key;
    // Keep a usable station for newly imported systems with no dedicated artwork.
    const id=system.id+' '+system.name;
    if(/arcade|mame|fbneo|neogeo|coin.op|naomi|dice/i.test(id))return 'stick';
    if(/pcengine|nes|n64|nintendo 64|genesis|mega.?drive|game.?boy|gba|gbc|atari|master.?system|game.?gear|switch/i.test(id))return 'cartridge';
    if(/steam|windows|dos|computer|ports|xbox|pc\b|c64|pygame|prboom|sdlpop|mrboom/i.test(id))return 'tower';
    return 'disc';
  }
  function create({ctx:g,world,project,getScale,systemFor,images,load,drawPlayer,shadow,day}){
    let loadedHome;
    const requested=new Set();
    function request(src){
      if(requested.has(src))return;
      requested.add(src);
      load(src);
    }
    function preload(){
      if(loadedHome===world.home)return;
      loadedHome=world.home;
      for(const key of ['arcade','pizza','home','lantern','rosebench','planter','maple','linden','topiary'])request('isometric-assets/town/'+key+'.webp');
      for(const st of world.home.stations)request(base+model(systemFor(st.systemId))+'.webp');
    }
    // Work in world units within a floor, front or side plane.
    function plane(x,y,z,side,paint){
      const s=getScale();
      g.save();g.translate(...project(x,y,z));
      if(side==='floor')g.transform(s,s*sq,-s,s*sq,0,0);
      else g.transform(s,side==='left'?-s*sq:s*sq,0,s,0,0);
      paint();g.restore();
    }
    function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h);}
    function text(label,x,y,size,width,color){
      g.textAlign='center';g.textBaseline='middle';g.fillStyle=color;
      g.save();g.translate(x,y);g.scale(.01,.01);
      g.font='bold '+Math.round(size*100)+'px "DM Sans", sans-serif';
      g.fillText(label,0,0,width*100);g.restore();
    }
    function glow(x,y,r,color){
      const light=g.createRadialGradient(x,y,0,x,y,r);
      light.addColorStop(0,color+'85');light.addColorStop(1,color+'00');
      rect(x-r,y-r,2*r,2*r,light);
    }
    function arrow(x,y,theta,color){
      g.save();g.translate(x,y);g.rotate(theta);g.fillStyle=color;
      g.beginPath();g.moveTo(-.18,-.27);g.lineTo(0,-.27);g.lineTo(.24,0);g.lineTo(0,.27);
      g.lineTo(-.18,.27);g.lineTo(.06,0);g.closePath();g.fill();g.restore();
    }
    const motion=root.ArcadeTown.motion();
    const town=root.ArcadeTown.create({g,world,day,project,getScale,images,request,plane,rect,text,glow,arrow,doors:{sliding,house,storefront}});
    function tick(dt,time,reduced){
      return motion.update(world,dt,reduced)+'/'+town.tick(time,reduced);
    }
    function viewThrough(inside,w,h){
      const sky=g.createLinearGradient(0,-h,0,0);
      sky.addColorStop(0,inside?'#294592':'#190e35');
      sky.addColorStop(.65,inside?'#ff8d79':'#54255a');
      sky.addColorStop(1,'#181735');
      rect(-w,-h,2*w,h,sky);
      if(inside){
        g.beginPath();g.arc(.45,-1.89,.208,0,Math.PI*2);g.fillStyle='#ffe69d';g.fill();
        for(let i=0;i<9;i++){
          const x=-w+i*2*w/9,b=.7+(i*3%7)*.135;
          rect(x,-b,2*w/9+.01,b,'#272449');
          rect(x+.087,-b+.11,.069,.118,gold);
        }
        rect(-w,-.46,w*2,.46,'#424670');
        for(let i=-2;i<=2;i++)rect(.43*i,-.34,.21,.046,gold);
      }else{
        for(const i of [-1,1]){
          rect(i*.606-.26,-1.81,.52,1.81,'#190e30');
          rect(i*.606-.227,-1.71,.454,.183,i===1?mint:'#ff659b');
          rect(i*.606-.17,-1.38,.34,.312,'#b0adff');
          rect(i*.606-.28,-.93,.56,.13,'#ff5587');
        }
        glow(0,-.28,.87,'#a74aff');
      }
    }
    function sliding(x,y,inside,venue,w=inside?1.14:.91,h=inside?2.78:1.84,key='arcade'){
      const open=motion.opening(inside?'street':venue?.id||key);
      plane(x,y,0,!inside&&venue?.alongX===false?'left':'front',()=>{
        g.beginPath();g.rect(-w,-h,w*2,h);g.clip();
        if(venue&&!inside){
          rect(-w,-h,2*w,h,'#291939');
          const src=rooms+venue.id+'.webp';
          if(open>0)request(src);
          const preview=images.get(src);
          if(open>0&&preview){
            const crop=2*w*785/h;
            g.drawImage(preview,858-crop/2,271,crop,785,-w,-h,2*w,h);
            rect(-w,-h,2*w,h,'#150c2055');
          }else glow(0,-1.3,1.6,venue.color);
        }else viewThrough(inside,w,h);
        // The two panes retract behind the pillars, keeping their full width.
        for(const side of [-1,1]){
          const u=(side<0?-w:0)+side*w*open;
          const pane=g.createLinearGradient(u,-h,u+w,0);
          pane.addColorStop(0,'#3d8fbce8');pane.addColorStop(1,'#152444d6');
          rect(u,-h,w,h,pane);
          for(const v of [u,u+w-.055])rect(v,-h,.055,h,'#8ccee5');
          for(const v of [-h,-1.08,-.14])rect(u,v,w,.085,'#5e91ad');
          for(const offset of [.12,.28]){
            g.beginPath();g.moveTo(u+w*offset,-1.33);g.lineTo(u+w*(offset+.44),-h+.17);
            g.lineWidth=offset===.12?.08:.035;g.strokeStyle='#e4ffff55';g.stroke();
          }
          const accent=venue?.color||mint,grip=side<0?u+w-.12:u+.12;
          rect(u+.077,-h*.55,w-.154,.074,accent);
          rect(u+.07,-.23,w-.14,.053,accent);
          rect(grip-.043,-h*.69,.086,h*.37,'#152441');
          rect(grip-.022,-h*.66,.044,h*.31,'#c7faff');
        }
      });
    }
    function entrances(actors,drawSign){
      for(const door of world.stairFloor.interiorDoors)slidingEntrance(actors,door,drawSign);
    }
    function slidingEntrance(actors,door,drawSign){
      const {x,y,half,alongX,room}=door,home=!!world.houseFloor,open=motion.opening(door.key);
      // A closed near door projects across the end TV in the west rooms.
      const cutaway=home&&room&&room.x<x&&world.visitors.some(p=>p.x<x&&p.x>x-root.ArcadeHouse.WIDTH&&p.y<0);
      const face=alongX?'front':'left';
      // On the floor the tracks run across the gap. On the wall the local
      // horizontal coordinate points along +X for a front wall and -Y for a side.
      function track(z,paint){
        plane(x,y,z,'floor',()=>{
          if(alongX)g.transform(0,1,1,0,0,0);
          paint();
        });
      }
      const [cx,cy]=project(x,y),s=getScale();
      if(cx+2*s<0||cx-2*s>g.canvas.clientWidth||cy+1.3*s<0||cy-4.2*s>g.canvas.clientHeight)return;
      const h=2.72,frame=home?'#573138':'#152441',edge=home?'#bc7656':'#456685';
      const trim=home?'#ffdaa1':'#8cc5ed',light=home?'#ffe2ab':room?.color||'#64f7e8';
      const leaf=home?'#984f3c':'#203c60';
      track(.032,()=>{
        rect(-.14,-half,.28,2*half,frame);
        for(const i of [-1,1])rect(i*.089,-half,.021,2*half,trim);
      });
      // The far jamb, moving panels and near jamb have different depths.
      // A player in the doorway must always draw in front of the far jamb.
      for(const side of [-1,1]){
        const u=side*(half+.055);
        const jx=alongX?x+u:x,jy=alongX?y:y-u;
        actors.push({depth:jx+jy,draw:()=>plane(x,y,0,face,()=>{
          const behind=world.visitors.some(p=>{
            const dx=jx-p.x,dy=jy-p.y;
            return dx+dy>0&&dx+dy<5.2&&Math.abs(dx-dy)<.55;
          });
          if(behind||cutaway)g.globalAlpha=.24;
          rect(u-.103,-h-.15,.206,h+.15,frame);
          rect(u-.067,-h,.119,h,edge);
          rect(u-.079,-h,.03,h,trim);
          rect(u-.124,-.34,.248,.34,frame);
          rect(u-.124,-.35,.248,.042,trim);
          rect(u-.029,-h+.15,.058,home ? .27 : 1.89,light);
        })});
      }
      actors.push({depth:x+y,draw:()=>plane(x,y,0,face,()=>{
        if(open>=1)return;
        if(cutaway)g.globalAlpha=.17;
        g.beginPath();g.rect(-half,-h,2*half,h);g.clip();
        for(const side of [-1,1]){
          const a=(side<0?-half:0)+side*half*open;
          const grip=side<0?a+half-.131:a+.131;
          rect(a,-h,half,h,frame);
          rect(a+.043,-h+.054,half-.086,h-.106,leaf);
          const top=-h+.19,sill=home?-1.17:-.52;
          rect(a+.13,top,half-.26,sill-top,frame);
          const glass=g.createLinearGradient(a,top,a+half,sill);
          glass.addColorStop(0,home?'#ffe7ae':'#4e9abd');
          glass.addColorStop(.54,home?'#cf9567':'#24486e');
          glass.addColorStop(1,home?'#996555':'#192b51');
          rect(a+.18,top+.05,half-.36,sill-top-.1,glass);
          if(home){
            rect(a+half/2-.021,top,.042,sill-top,frame);
            rect(a+.13,top+.59,half-.26,.042,frame);
            rect(a+.14,-.91,half-.28,.7,'#693632');
            rect(a+.19,-.86,half-.38,.61,'#b4684b');
          }else{
            for(const offset of [.23,.39]){
              g.beginPath();g.moveTo(a+offset,-1.47);g.lineTo(a+offset+.62,-h+.32);
              g.strokeStyle='#cdffff55';g.lineWidth=offset===.23 ? .072 : .03;g.stroke();
            }
            rect(a+.07,-1.29,half-.14,.12,frame);
            rect(a+.09,-.32,half-.18,.045,light);
          }
          rect(grip-.048,-1.52,.096,.67,frame);
          rect(grip-.027,-1.47,.054,.57,home?gold:light);
          rect(a+(side<0?half-.04:.013),-h+.04,.027,h-.08,trim);
        }
      })});
      actors.push({depth:x+y+half+.21,draw:()=>{
        // At this camera angle the header passes in front of a face about
        // one step before the threshold, or across the end TV in a west room.
        const obscures=world.visitors.some(p=>{
          const behind=alongX?y-p.y:x-p.x,across=p.x-x-(p.y-y);
          return behind>.26&&behind<2.75&&Math.abs(across)<half+.56;
        });
        g.save();
        if(obscures||cutaway)g.globalAlpha=.14;
        track(h+.19,()=>rect(-.12,-half-.2,.27,2*half+.4,edge));
        plane(alongX?x:x+.15,alongX?y+.15:y,0,face,()=>{
          rect(-half-.2,-h-.19,2*half+.4,.28,frame);
          rect(-half-.2,-h-.19,2*half+.4,.036,trim);
          rect(-half-.13,-h+.02,2*half+.26,.035,light);
          rect(-.25,-h-.205,.5,.251,frame);
          rect(-.152,-h-.104,.304,.057,open>0?mint:gold);
        });
        if(room&&drawSign)drawSign(door);
        g.restore();
      }});
    }

    function storefront(venue){
      const {step:{x,y},id,color}=venue;
      if(venue.harbor){
        // Match the glazed opening on each elevation of build_harbor.py.
        const inset=id==='ecc'?.12:.10;
        const side=venue.alongX?'front':'left';
        const u=x-(venue.alongX?0:inset),v=y-(venue.alongX?inset:0);
        plane(u,v,0,side,()=>{
          rect(-.648,-2.58,1.296,2.58,'#322531');
          rect(-.622,-2.54,1.244,.056,color);
        });
        sliding(u,v,false,venue,.57,2.45);
        return;
      }
      const tower=id==='clock'||id==='beacon',pizza=id==='pizza';
      const h=tower?2.12:pizza?2.06:id==='cinema'?1.54:id==='diner'?1.88:1.93;
      const line=y+(tower?-.014:pizza?.2:.311),w=tower?.59:pizza?.89:.635;
      if(tower){
        const d=id==='beacon'?.74:.39;
        plane(x+w+.12,line,0,'left',()=>rect(0,-h-.25,d,h+.22,'#302139'));
        plane(x,line,h+.25,'floor',()=>rect(-w-.12,-d,2*w+.24,d,'#644459'));
        plane(x,line,0,'front',()=>{
          rect(-w-.12,-h-.25,w*2+.24,h+.26,'#19213b');
          for(const side of [-1,1])rect(side*(w+.065)-.023,-h,.046,h,color);
          rect(-w-.06,-h-.17,w*2+.12,.064,color);
        });
        plane(x,line,.038,'floor',()=>{
          rect(-w-.19,0,w*2+.38,.31,'#726170');
          rect(-w-.17,.27,w*2+.34,.046,color);
        });
      }
      sliding(x,line,false,venue,w,h);
    }
    const rooms='isometric-assets/venues/';
    function prepareVenue(venue){
      if(!venue)return;
      request(rooms+venue.id+'.webp');
      for(const {key} of venue.obstacles)if(key)request(rooms+key+'.webp');
    }
    function interior(v,actors){
      prepareVenue(v);
      const im=images.get(rooms+v.id+'.webp'),s=getScale();
      // Match the orthographic camera in build_venues.py.
      const [cx,cy]=project(0,-4,2.15);
      if(im)g.drawImage(im,cx-10*s,cy-8.5*s,20*s,17*s);
      else plane(0,0,0,'floor',()=>rect(-5,-8,10,8,'#353555'));
      plane(0,0,.06,'floor',()=>{
        // Keep shadows in the plane of the floor. None reach into the runner.
        for(const {x,y,w,h,key} of v.obstacles){
          if(!key)continue;
          g.fillStyle='#160d2838';g.beginPath();
          g.roundRect(x-w/2-.035,y-h/2+.053,w+.07,h+.102,Math.min(.31,h/2));g.fill();
        }
        glow(0,-5.29,1.85,v.color);
        rect(-1.48,-5.71,2.96,1.249,v.color);
        rect(-1.433,-5.659,2.866,1.143,'#15152c');
        text('PLAY',0,-5.309,.439,1.45,v.color);
        text(v.game.toUpperCase(),0,-4.807,.293,2.4,'#fff7df');
        for(const x of [-1.09,1.09])arrow(x,-5.298,-Math.PI/2,v.color);
        rect(-1.34,-.93,2.68,.896,'#10162f');
        text('EXIT',0,-.5,.318,1.1,gold);
        for(const x of [-.974,.974])arrow(x,-.5,Math.PI/2,gold);
      });
      for(const item of v.obstacles){
        if(!item.key)continue;
        const {x,y,w,h,key}=item;
        const [width,depth,ox,oy]=item.frame||[5,5,2.5,3.5];
        const [px,py]=project(x,y);
        actors.push({item,draw:()=>{
          const spr=images.get(rooms+key+'.webp');
          if(!spr)return;
          const behind=world.visitors.some(p=>{
            const dx=x-p.x,dy=y-p.y;
            // Only fade the display when it reaches the visitor's body.
            const cutoff=item.height?item.height-.51:2.26;
            return dx+dy>0&&(dx+dy)*sq<cutoff&&Math.abs(dx-dy)<(w+h)/2+.13;
          });
          g.save();if(behind)g.globalAlpha=.34;
          g.drawImage(spr,px-ox*s,py-oy*s,width*s,depth*s);
          g.restore();
        }});
      }
      actors.push({item:{x:0,y:0},draw:()=>{
        const behind=world.visitors.some(p=>p.y> -3.6&&Math.abs(p.x-p.y)<1.46);
        g.save();if(behind)g.globalAlpha=.26;
        plane(1.066,0,0,'left',()=>rect(0,-3,.187,3,'#3f445c'));
        plane(0,0,3,'floor',()=>rect(-1.066,-.187,2.132,.187,'#656780'));
        plane(0,0,0,'front',()=>{
          rect(-1.066,-3,2.132,3.04,'#181934');
          rect(-1.057,-3,2.114,.051,v.color);
          text('E X I T',0,-2.768,.224,1.12,mint);
        });
        sliding(0,0,true,v,.94,2.62);g.restore();
      }});
    }
    function house(x,y,inside){
      const open=motion.opening(inside?'street':'home');
      plane(x,y,0,'front',()=>{
        if(inside){
          rect(-1.04,-3.14,2.08,3.14,'#70382b');
          rect(-.964,-3.071,1.928,3.071,'#e0a372');
        }
        g.beginPath();g.rect(-.88,-2.97,1.76,2.97);g.clip();
        if(inside)viewThrough(true,.88,2.97);
        else{
          rect(-.88,-2.97,1.76,2.97,'#e9ad73');
          rect(-.88,-1.11,1.76,1.11,'#995639');
          rect(-.88,-.6,1.76,.6,'#80383f');
          glow(.35,-2,1.44,'#fff5a4');
          rect(.14,-2.62,.42,1.21,'#704436');rect(.2,-2.55,.3,1.05,'#fff3b7');
        }
        // Keep the red house trim and window panes as both leaves retract.
        for(const side of [-1,1]){
          const u=(side<0?-.88:0)+side*.88*open;
          rect(u,-2.97,.88,2.97,'#742b32');
          rect(u+.024,-2.93,.832,2.91,'#b63f36');
          rect(u+.067,-2.73,.746,1.29,'#672936');
          for(const dx of [.114,.467])for(const v of [-2.66,-2.08])rect(u+dx,v,.30,.514,'#ffdaa9');
          rect(u+.11,-1.26,.66,1.08,'#d5523d');
          rect(u+.16,-1.21,.56,.97,'#94263a');
          const grip=u+(side<0 ? .789 : .091);
          rect(grip-.055,-1.58,.11,.56,'#672936');
          rect(grip-.026,-1.53,.052,.46,gold);
        }
      });
    }
    function lobbyExit(){
      plane(0,-8,.027,'floor',()=>{
        glow(0,1.02,3.3,'#cb4673');
        rect(-1.64,0,3.28,2.36,'#f95385');rect(-1.59,0,3.18,2.3,'#211635');
        for(let j=0;j<10;j++)for(const side of [-1,1])for(let k=0;k<2;k++){
          if((j+k)%2)rect(side*(1.37-.21*k)-.103,.091+j*.212,.211,.212,'#ffe2ad');
        }
        text('EXIT',0,1.66,.56,1.73,gold);
        const site=world.destination(world.arcadeSite);
        if(site?.label)text(site.label.toUpperCase(),0,2.11,.228,2.08,site.color);
        for(const y of [.48,.92])arrow(0,y,-Math.PI/2,mint);
      });
      sliding(0,-7.78,true);
      town.sprite('entrance',0,-7.98);
    }
    function foyer(){
      const players=world.visitors;
      const visitor=players.some(p=>p.y> -3.3&&p.y<=0&&Math.abs(p.x-p.y)<1.56);
      g.save();if(visitor)g.globalAlpha=.36;
      house(0,0,true);
      g.restore();
    }
    const housePath='isometric-assets/house/';
    function houseSprite(key,x,y,z=0){
      const spec=root.HOUSE_SPRITES[key]||root.ArcadeHouse.sprites[key];
      if(!spec)return;
      const [w,h,ox,oy]=spec,s=getScale(),[px,py]=project(x,y,z);
      const left=px-ox*s,top=py-oy*s;
      if(left>g.canvas.clientWidth||left+w*s<0||top>g.canvas.clientHeight||top+h*s<0)return;
      const src=housePath+key+'.webp',image=images.get(src);
      if(image)g.drawImage(image,left,top,w*s,h*s);
      else request(src);
    }
    function prepareFloor(f){
      if(!f)return;
      const flights=f.id==='home'?['stairs','pairedwell','pairedguard','pairedsill']:
        f.id==='upper'?['well','guard','sill']:['returnup'];
      for(const name of [f.id,'stairhall',...flights,'backwall','lowwall',...f.rooms.map(r=>r.model),
          ...f.furniture.map(o=>o.type)])request(housePath+name+'.webp');
    }
    function partition(item){
      const {x,y,model}=item;
      const behind=world.visitors.some(p=>{
        const dx=x-p.x,dy=y-p.y;
        return dx>=-.2&&dx+dy> -1.9&&(dx+dy)*sq<(model==='lowwall'?1.63:4.66)&&Math.abs(dx-dy)<2.66;
      });
      g.save();
      if(behind)g.globalAlpha=.22;
      houseSprite(model,x,y);
      g.restore();
    }
    function landing(f){
      const nearby=world.nearbyStation();
      plane(0,0,.145,'floor',()=>{
        g.save();
        g.beginPath();
        for(const a of [f,f.stairHall])g.rect(a.x,a.y,a.w,a.h);
        g.clip();
        for(const item of f.furniture){
          const {x,y,w,h,light}=item;
          if(light)glow(x,y+.38,Math.max(1.62,w*.71),light);
          // Project the shadow on the floor, including the long edges of a sofa.
          g.fillStyle='#1c0c213d';g.beginPath();
          g.roundRect(x-w/2-.04,y-h/2+.06,w+.08,h+.1,Math.min(.32,w/3,h/3));g.fill();
        }
        g.restore();
        for(const st of f.stations){
          const color=systemFor(st.systemId).color||mint;
          glow(st.x,st.y+.96,1.74,color);
          rect(st.x-1.52,st.y-.91,3.04,1.795,'#170e25a8');
          // Matching nameplates mark the only playable fixtures in the house.
          const besideDoor=f.interiorDoors.some(d=>d.room&&d.x>st.x&&d.x-st.x<3);
          const x=st.x-(besideDoor?1.24:.74),y=st.y+1.49,active=nearby===st;
          rect(x-1.128,y-.397,2.256,.794,color);
          rect(x-1.084,y-.353,2.168,.706,active?'#273852':'#141627');
          const name=root.ArcadeHouse.describe(st,systemFor);
          text(name.toUpperCase(),x,y,.328,besideDoor?1.76:1.974,active?'#ffffff':color);
          if(active)arrow(st.x+.98,y,-Math.PI/2,color);
        }
        for(const room of f.rooms){
          const dir=Math.sign(room.x),x=room.partition+dir*3.05;
          rect(room.partition-.17,-6.516,.34,2.538,'#9f5e49');
          for(const dx of [-.132,.11])rect(room.partition+dx,-6.516,.022,2.538,gold);
          rect(x-1.803,-5.699,3.606,.882,'#10142ddd');
          arrow(x+dir*1.437,-5.25,dir<0?Math.PI:0,room.color);
          text(room.name.toUpperCase(),x-dir*.221,-5.25,.314,2.571,room.color);
        }
        if(f.id==='home'){
          rect(-.96,-.87,1.92,.88,'#203444');
          text('EXIT',0,-.622,.281,1.408,gold);arrow(0,-.247,Math.PI/2,gold);
        }
        const turn=f.passage.x+f.passage.w/2;
        rect(turn-1.16,-1.76,1.96,1.1,'#162536');
        text('STAIRS',turn-.18,-1.44,.301,1.51,mint);
        arrow(turn-.18,-.96,Math.PI/2,mint);
        for(const d of f.stairs){
          const color=d.up?mint:gold,cy=d.start+(d.side===1 ? .91 : 1.18)*d.side;
          glow(d.x,cy,1.42,color);
          rect(d.x-1.25,cy-.44,2.5,.88,'#111532');
          text((d.up?'UP  ':'DOWN  ')+d.code,d.x,cy,.302,1.22,color);
          for(const offset of [-.94,.94])arrow(d.x+offset,cy,-d.side*Math.PI/2,color);
        }
      });
    }
    function exitMarkings(){root.ArcadeExits.draw(g,world,plane);}
    function gameHouse(f,actors){
      prepareFloor(f);
      const p=world.player;
      houseSprite(f.id,0,0);
      for(const r of f.rooms)houseSprite(r.model,r.x,0);
      houseSprite('stairhall',f.stairHall.cx,f.stairHall.cy);
      // Paint the far partition before the furnishings.
      const west=f.rooms.find(r=>r.x<0).partition;
      for(const wall of f.walls)if(wall.x===west)partition(wall);
      for(const d of f.stairs){
        if(d.up)houseSprite(d.side===1?'stairs':'returnup',d.x,d.start);
        else actors.push(root.ArcadeHouse.stairwell(g,project,world,d,houseSprite,'well'));
        if(Math.hypot(p.x-d.x,p.y-d.y)<4.7)prepareFloor(world.home.floors[d.destination]);
      }
      landing(f);
      exitMarkings();
      entrances(actors);
      if(f.id==='home')actors.push({item:{x:0,y:0},draw:foyer});
      // Cutaway side walls. The far left wall is tall, the near edge stays low.
      for(const x of [f.x,f.x+f.w]){
        for(const y of [-8.5,-4.5]){
          const item={x,y,model:x===f.x?'backwall':'lowwall'};
          actors.push({item,draw:()=>partition(item)});
        }
      }
      for(const item of f.obstacles){
        if(item.rail)continue;
        if(item.model){
          if(item.x!==west)actors.push({item,draw:()=>partition(item)});
          continue;
        }
        actors.push({item,draw:()=>{
          const behind=world.visitors.some(a=>{
            const dx=item.x-a.x,dy=item.y-a.y;
            return dx+dy>0&&(dx+dy)*sq<(item.type?item.height-.45:3.18)&&Math.abs(dx-dy)<(item.w+item.h)/2+.25;
          });
          g.save();if(behind)g.globalAlpha=.32;
          if(item.systemId)station(item);
          else houseSprite(item.type,item.x,item.y);
          g.restore();
        }});
      }
    }
    function station(st){
      const {x,y,systemId}=st,s=getScale(),sys=systemFor(systemId),color=sys.color||mint;
      const [cx,cy]=project(x,y,1.5);
      if(cx< -3*s||cx>g.canvas.clientWidth+3*s||cy< -3*s||cy>g.canvas.clientHeight+3*s)return;
      const im=images.get(base+model(sys)+'.webp');
      if(im)g.drawImage(im,cx-3*s,cy-3*s,6*s,6*s);
      else plane(x,y+.56,0,'front',()=>{rect(-1.5,-1,3,1,'#935d48');rect(-1.39,-2.8,2,1.85,'#14142c');});
      const screen=hardwareFor(systemId)?hardwareScreen:fallbackScreen;
      plane(x+screen.x,y+screen.y,screen.z,'front',()=>{
        g.scale(screen.scale,screen.scale);
        const title=screenNames.get(systemId)||sys.name.toUpperCase(),words=title.split(' ');
        const lines=title.length>10&&words.length>1?[words.slice(0,-1).join(' '),words.at(-1)]:[title];
        glow(0,0,.75,color);
        for(let i=0;i<3;i++)rect(-.35+i*.25,-.44,.2,.056,[gold,mint,'#ff778a'][i]);
        lines.forEach((line,i)=>text(line,0,(i-(lines.length-1)/2)*.31,lines.length===1?.37:.29,1.54,'#ffffff'));
        rect(-.52,.4,1.04,.024,color);
      });
    }
    function draw(crowd,foreground){
      preload();
      const actors=foreground?[]:world.visitors.map((pl,index)=>{
        const stair=root.ArcadeHouse.flightAt(world.houseFloor,pl);
        return {item:pl,draw:()=>root.ArcadeHouse.visitor(g,project,stair,pl,index===1,drawPlayer)};
      });
      if(world.area==='street'){
        crowd?.(actors);
        town.draw(actors,foreground?.curb,drawPlayer);
      }
      else if(world.venue)interior(world.venue,actors);
      else gameHouse(world.houseFloor,actors);
      const depth=a=>a.depth??(a.item.x+a.item.y);
      actors.sort((a,b)=>depth(a)-depth(b));
      actors.forEach(actor=>actor.draw());
      if(world.area==='street'){
        foreground?.draw();
        day?.finish();
        town.seasons.finish();
      }
    }
    return {draw,lobbyExit,exitMarkings,entrances,preload,town,tick,prepareVenue,prepareFloor};
  }
  root.ArcadeNeighborhood={create,model,closeup};
})(window);
