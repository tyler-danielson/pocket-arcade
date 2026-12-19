/* Walkable arcade: local samples in file previews, authorized Batocera games on the installed home. */
(async () => {
  'use strict';
  const $ = id => document.getElementById(id);
  const canvas = $('world'), ctx = canvas.getContext('2d', {alpha:true});
  const map = $('minimap'), mg = map.getContext('2d');
  const live=await window.ArcadeLive?.connect();
  const catalog = live?{...window.ARCADE_CATALOG,...live.initial.catalog}:window.ARCADE_CATALOG;
  const world = new ArcadeWorld.World(catalog,'themed');
  const follower = new ArcadeFollow.Follower(world);
  const walk = new ArcadeFollow.CabinetWalk(world);
  const previews=ArcadePreviews.create({refresh:refreshCabinet});
  const tour = new ArcadeFollow.CabinetTour(world,{hasPreview:previews.has});
  let access=live?{connected:true,locked:live.initial.locked,profile:live.initial.profile||''}:null,accessRevision=0;
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const preferences = ArcadeSettings.create({reducedMotion}), display = preferences.values;
  if(live)for(const [key,value] of Object.entries(live.initial.settings))preferences.set(key,value);
  const cabinetGeometry = ArcadeCabinetGeometry.create(window.ARCADE_SPRITES,{width:ArcadeWorld.CABINET_WIDTH});
  const sprites = {...cabinetGeometry.sprites,cabinets:{...cabinetGeometry.sprites.cabinets,...ArcadeMachines.specs}};
  function refreshCabinet(){paintedState=lastCardState='';}
  const cabinetArtwork = ArcadeCabinetLabels.createArtworkCache({limit:128,onChange:refreshCabinet});
  const cabinetLabels = ArcadeCabinetLabels.create({sprites,limit:1024,artwork:cabinetArtwork,includeMarquee:false});
  const nearbyCabinetLabels = ArcadeCabinetLabels.create({sprites,limit:64,scale:.5,artwork:cabinetArtwork,includeMarquee:false});
  const cabinetMarquees = ArcadeCabinetLabels.createMarquees({sprites,onChange:refreshCabinet});
  const SQ = 1/Math.sqrt(3), BASE = 49;
  const MAX_RENDER_PIXELS = 1920 * 1080;
  const MAX_ZOOM = 1.65;
  const camera = {x:0, y:0, zoom:display.defaultZoom, follow:true};
  let cameraArea='arcade',arcadeZoom=camera.zoom;
  const images = new Map(), cabinetCache = new Map(), cabinetViews = new Map(), keys = new Set();
  const machines=ArcadeMachines.create({images,load:imageLoad,refresh:refreshCabinet});
  let width = 0, height = 0, lastTime = 0, time = 0, frameMs = 0;
  let near = null, nearTicket = null, lastNearId = null, currentSystem = 'arcade', currentGenre = 'classics', currentGroup = 'classics', currentRoom = null;
  let drag = null, toastTimer, lastMapTime = 0, lastRoomId = null, drawnCabinets = 0, occludedCabinets = 0;
  let padPressed = false, padMenuDirection = '', padMenuRepeat = 0, modalGame = null, ready = false, interiors, architecture;
  let paintedState = '', renderedFrames = 0, geometryBuilds = 0, revealRevision = 0;
  let animatedMarquees = 0, marqueeTime = 0, lastMarqueeFrame = -1, displayRevision = 0, adminTab = 'display';
  let geometryRooms = null, wallSegments = [], cabinetsByRoom = new Map();
  let lastCardState = '', lastFollowLabel = '', lastZoomLabel = '', lastMapState = '', lastPlayer2Marker = '';
  let player2Offscreen = false;
  let profileTransition = null, profileTime = 0, lastProfileFrame = -1;
  const roomReveals = new Map();
  const reveal = id => roomReveals.get(typeof id==='string'?id:id.id)||0;
  const clamp = (v,a,b) => Math.max(a, Math.min(b,v));
  const raw = (x,y,z=0) => [(x-y)*BASE,(x+y)*BASE*SQ-z*BASE];
  function project(x,y,z=0) { const p=raw(x,y,z); return [(p[0]-camera.x)*camera.zoom+width/2,(p[1]-camera.y)*camera.zoom+height*.53]; }
  function inverse(px,py) { const a=(px-width/2)/camera.zoom+camera.x,b=(py-height*.53)/camera.zoom+camera.y;return {x:(a/BASE+b/(BASE*SQ))/2,y:(b/(BASE*SQ)-a/BASE)/2}; }
  const colorFor = id => world.systems.find(s=>s.id===id)?.color || '#82e5cc';
  const systemFor = id => world.systems.find(s=>s.id===id) || {id,name:id,color:'#82e5cc'};
  const genreFor = id => world.genres.find(g=>g.id===id) || {name:id,color:'#82e5cc'};
  const groupFor = id => world.groups.find(g=>g.id===id) || {name:id,color:'#82e5cc'};
  const layoutNames={themed:'Three floors',genre:'By genre',system:'By system',all:'All together',decade:'Time machine',players:'Solo & multiplayer'};
  const dialogs=['bus-dialog','house-dialog','activity-dialog','ticket-dialog','game-dialog','console-dialog','help-dialog'];
  const activeDialog=()=>dialogs.map($).find(dialog=>dialog.open)||(!$('library-lab').hidden?$('library-lab'):null);
  const modalOpen=()=>!!activeDialog();
  const activities=ArcadeActivities.create({close:closeModal,onStamp(){lastRoomId=null;lastMapState='';}});
  const consoles=ArcadeConsole.create({world,systemFor,gameCover,showGame,close:closeModal});
  const day=ArcadeDay.create({g:ctx,world,project,scale:()=>BASE*camera.zoom,viewport:()=>({width,height}),
    artwork:cabinetArtwork,systemFor,refresh(){refreshCabinet();lastNearId=null;}});
  const attract=ArcadeAttract.create({$,world,tour,previews,systemFor,day});
  function previewDay(){
    const date=new Date();
    const preview=new URLSearchParams(location.search);
    updateOutdoors({minute:date.getHours()*60+date.getMinutes(),daily_game:ArcadeDay.localPick(world.games,date),
      town_season:preview.get('season'),town_weather:preview.get('weather')});
  }
  const neighborhood=ArcadeNeighborhood.create({ctx,world,day,project,getScale:()=>BASE*camera.zoom,systemFor,images,drawPlayer,shadow,
    load:src=>imageLoad(src).then(()=>{paintedState='';})});
  const seasons=neighborhood.town.seasons,shovels=seasons.tools;
  walk.streets=tour.walk.streets=neighborhood.town.streets;
  const snowballs=ArcadeSnowballs.create({paths:ArcadeAttract.paths,town:ArcadeTown,world,
    tools:shovels,g:ctx,project,getScale:()=>BASE*camera.zoom,visible(x,y){
      const [u,v]=project(x,y);
      return isVisible(u,v,0,0,24);
    }});
  let winterWalks=null;
  function nearView(x,y){
    const [u,v]=project(x,y);
    return isVisible(u,v,0,0);
  }
  function useShovel(i){
    if(world.area!=='street'||townZoom!==null||tour.active||ride||modalOpen()||!shovels.toggle(i))return false;
    paintedState=lastCardState='';
    toast('P'+(i+1)+(shovels.held(i)?' · Walk to push snow · BACK / '+(i?'O':'B')+' to build':' · Shovel set down'));
    return true;
  }
  function snowAction(i){
    if(shovels.held(i))return buildSnowman(i);
    if(world.area!=='street'||townZoom!==null||tour.active||ride||modalOpen()||!seasons.covered)return false;
    if(!snowballs.toss(i))return false;
    paintedState=lastCardState='';
    return true;
  }
  function buildSnowman(i){
    if(world.area!=='street'||townZoom!==null||tour.active||ride||modalOpen()||!shovels.held(i))return false;
    const result=shovels.build(i);
    if(!result)return false;
    walk.cancel();toast('P'+(i+1)+' · '+result);
    paintedState=lastCardState='';
    return true;
  }
  function updateOutdoors(settings,locked=true){
    day.update(settings,locked);
    seasons.update(settings);
  }
  const levels=ArcadeLevels.renderer({g:ctx,world,project,images,scale:()=>BASE*camera.zoom,house:ArcadeHouse,
    load:src=>imageLoad(src).then(refreshCabinet)});
  function poly(points,fill,stroke,lineWidth=1) {ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lineWidth;ctx.stroke();}}
  function rectWorld(x,y,w,h,z,fill,stroke) {poly([project(x,y,z),project(x+w,y,z),project(x+w,y+h,z),project(x,y+h,z)],fill,stroke);}
  function line(a,b,color,lw=1) {ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.strokeStyle=color;ctx.lineWidth=lw;ctx.stroke();}
  function imageLoad(src) { if(images.has(src))return Promise.resolve(images.get(src));return new Promise(resolve=>{const im=new Image(); im.onload=()=>{images.set(src,im);resolve(im);};im.onerror=()=>{images.set(src,null);resolve(null);};im.src=src;}); }
  function gameCover(id,game){
    const image=$(id),empty=id==='detail-art'?$('detail-art-empty'):null;
    image.hidden=true;image.alt=game.name+' artwork';if(empty)empty.hidden=false;
    image.onload=()=>{image.hidden=false;if(empty)empty.hidden=true;};image.onerror=()=>{image.hidden=true;if(empty)empty.hidden=false;};
    if(game.art)image.src=game.art;else image.removeAttribute('src');
  }
  function resize() {
    width=innerWidth;height=Math.max(500,innerHeight);
    // Bound scene raster work to a 1080p pixel budget, including on ultrawide/HiDPI displays.
    // Projection, pointer input, and HTML overlays continue to use full-size CSS coordinates.
    const scale=Math.min(devicePixelRatio||1,2,Math.sqrt(MAX_RENDER_PIXELS/(width*height)));
    canvas.width=Math.max(1,Math.floor(width*scale));canvas.height=Math.max(1,Math.floor(height*scale));
    canvas.style.height=height+'px';ctx.setTransform(canvas.width/width,0,0,canvas.height/height,0,0);
    paintedState='';lastCardState='';if(world.venue)camera.zoom=venueZoom();if(!ready||world.venue)recenter(true);
  }
  function focusPoint(){return world.venue&&camera.zoom<=venueZoom()+.01?raw(0,-4,2.14):raw(world.player.x,world.player.y,1+world.heightAt(world.player));}
  function venueZoom(){return clamp(Math.min((width-24)/(19.55*BASE),(height-126)/(16.5*BASE)),.32,1.46);}
  function recenter(immediate=false) {camera.follow=true;const p=focusPoint();if(immediate){camera.x=p[0];camera.y=p[1];}updateCameraLabel();}
  function updateCameraLabel() {const follow=camera.follow?'CAMERA FOLLOWING':'LOOKING AROUND · WALK TO FOLLOW',zoom=Math.round(camera.zoom*100)+'%';if(follow!==lastFollowLabel){$('camera-state').textContent=follow;lastFollowLabel=follow;}if(zoom!==lastZoomLabel){$('zoom-level').textContent=zoom;lastZoomLabel=zoom;}}
  function zoomTo(z,anchor) {const point=anchor?inverse(anchor.x,anchor.y):null;camera.zoom=clamp(z,.025,MAX_ZOOM);if(point){const p=raw(point.x,point.y);camera.x=p[0]-(anchor.x-width/2)/camera.zoom;camera.y=p[1]-(anchor.y-height*.53)/camera.zoom;}updateCameraLabel();}
  let townZoom=null;
  function leaveTownMap(){
    if(townZoom===null)return;
    camera.zoom=townZoom;townZoom=null;recenter(true);
  }
  function overview() {
    if(world.area==='street'){
      if(townZoom!==null){leaveTownMap();return;}
      townZoom=camera.zoom;
    }
    const b=world.mapBounds, corners=[raw(b.minX,b.minY),raw(b.maxX,b.minY),raw(b.maxX,b.maxY),raw(b.minX,b.maxY)];const xs=corners.map(p=>p[0]),ys=corners.map(p=>p[1]);const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys)-(world.area==='street'?605:210),maxY=Math.max(...ys);camera.x=(minX+maxX)/2;camera.y=(minY+maxY)/2-25;camera.zoom=clamp(Math.min((width-100)/(maxX-minX),(height-245)/(maxY-minY)),.025,1);camera.follow=false;updateCameraLabel();}
  function toast(message) {$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3800);}
  function setTabState() {document.querySelectorAll('.system-tab').forEach(el=>{const active=world.place?el.id==='street-tab':el.dataset.genre===(currentRoom?currentGroup:'concourse');el.classList.toggle('active',active);el.setAttribute('aria-current',active?'location':'false');});}
  function refreshLibrary() {
    const oldSystem=$('growth-system').value,oldGenre=$('growth-genre').value;
    $('system-tabs').replaceChildren();$('growth-system').replaceChildren();$('growth-genre').replaceChildren();
    const hall=document.createElement('button');hall.className='system-tab hall-tab';hall.dataset.genre='concourse';hall.textContent='Concourse';hall.onclick=()=>visit('concourse');$('system-tabs').append(hall);
    const street=document.createElement('button');street.className='system-tab';street.id='street-tab';street.textContent='⌂  Town';street.title='Walk outside to explore town or go home';
    street.style.setProperty('--system-color','#ffd184');
    street.onclick=()=>{
      walk.cancel();
      if(world.area!=='street'){
        const fromHouse=!!world.houseFloor;
        if(fromHouse)world.area='home';
        if(!world.place&&world.area!=='arcade')world.teleportToHall();
        Object.assign(world.player,world.doors[0].interact,{moving:false});
        if(fromHouse)world.rejoinPlayer2();
        neighborhood.preload();
      }
      recenter(true);keys.clear();canvas.focus({preventScroll:true});
    };
    $('system-tabs').append(street);
    world.groups.forEach(group=>{const room=world.rooms.find(r=>r.groupId===group.id);if(!room)return;
      const b=document.createElement('button');b.className='system-tab';b.dataset.genre=group.id;b.dataset.group=group.id;b.style.setProperty('--system-color',group.color);
      const dot=document.createElement('span');dot.className='dot';const label=document.createElement('span');label.textContent=(world.themed?world.levels[room.level].code+'  ·  ':'')+group.name;const badge=document.createElement('span');badge.className='count';badge.textContent=room.gameCount;
      b.append(dot,label,badge);b.addEventListener('click',()=>visit(group.id));$('system-tabs').append(b);
    });
    for(const genre of world.genres){const option=document.createElement('option');option.value=genre.id;option.textContent=genre.name;$('growth-genre').append(option);}
    for(const s of world.systems){const option=document.createElement('option');option.value=s.id;option.textContent=s.name;$('growth-system').append(option);}
    $('growth-system').value=world.systems.some(s=>s.id===oldSystem)?oldSystem:currentSystem;
    $('growth-genre').value=world.genres.some(g=>g.id===oldGenre)?oldGenre:currentGenre;
    $('total-games').textContent=world.games.length.toLocaleString();$('total-rooms').textContent=world.rooms.length.toLocaleString();lastRoomId=null;setTabState();lastMapTime=0;updateTicketMenu();
  }
  function visit(id) {walk.cancel();const home=id==='hall'||id==='concourse';if(home)world.teleportToHall();else{world.teleportToGroup(id);currentGroup=id;if(world.layoutMode==='genre'){currentGenre=id;$('growth-genre').value=id;}if(world.layoutMode==='system'){currentSystem=id;$('growth-system').value=id;}}lastRoomId=null;currentRoom=null;recenter(true);setTabState();keys.clear();canvas.focus({preventScroll:true});}
  function cabinetView(style,facing) {
    const base=sprites.cabinets[style];if(facing!=='east')return base;
    if(cabinetViews.has(style))return cabinetViews.get(style);
    const mirror=([x,y])=>[base.width-x,y],bounds=base.bounds||[0,0,base.width,base.height];
    // Reflect the casing; front titles are composed separately in reading order.
    const view={...base,mirrored:true,anchor:mirror(base.anchor),bounds:[base.width-bounds[2],bounds[1],base.width-bounds[0],bounds[3]]};
    cabinetViews.set(style,view);return view;
  }
  function profileView(){return [width,height,camera.x,camera.y,camera.zoom,world.player.x,world.player.y,world.player.facing,world.together,world.player2.x,world.player2.y,world.player2.facing].join('|');}
  function sceneCopy(){const copy=document.createElement('canvas');copy.width=canvas.width;copy.height=canvas.height;copy.getContext('2d').drawImage(canvas,0,0);return copy;}
  function endProfileTransition(){
    if(!profileTransition)return;
    for(const image of [profileTransition.from,profileTransition.to])if(image){image.width=0;image.height=0;}
    profileTransition=null;paintedState='';
  }
  function drawProfileTransition(){
    const transition=profileTransition;if(!transition?.to)return;
    const t=clamp((profileTime-transition.start)/transition.fade,0,1);
    ctx.clearRect(0,0,width,height);ctx.drawImage(transition.to,0,0,width,height);
    ctx.save();ctx.globalAlpha=Math.pow(1-t,3);ctx.drawImage(transition.from,0,0,width,height);ctx.restore();
  }
  function cabinetSprite(cab) {
    const machine=machines.get(cab.game);
    if(machine)return machine;
    const requestedStyle=systemFor(cab.systemId).cabinetStyle||cab.systemId,style=sprites.cabinets[requestedStyle]?requestedStyle:'arcade';
    const spec=cabinetView(style,cab.facing),image=images.get(spec.src);if(!image)return null;
    const locked=cab.game.unlocked===false,key=style+'|'+cab.facing+'|'+locked;
    if(cabinetCache.has(key))return {bitmap:cabinetCache.get(key),spec,style};
    // Both directions of the three fallback casings for unrecognized titles.
    const c=document.createElement('canvas'),scale=640/spec.referenceHeight;
    c.width=Math.ceil(spec.width*scale);c.height=Math.ceil(spec.height*scale);const g=c.getContext('2d');
    if(locked)g.filter='grayscale(1) brightness(.5)';
    g.scale(c.width/spec.width,c.height/spec.height);
    if(spec.mirrored){g.translate(spec.width,0);g.scale(-1,1);}cabinetGeometry.paint(style,g,image,{facing:cab.facing});
    cabinetCache.set(key,c);return {bitmap:c,spec,style};
  }
  function isVisible(x,y,w,h,pad=200) {return x+w>=-pad&&x<=width+pad&&y+h>=100-pad&&y<=height+pad;}
  function roomVisible(room) {const a=project(room.x,room.y),b=project(room.x+room.w,room.y),c=project(room.x,room.y+room.h),d=project(room.x+room.w,room.y+room.h);return isVisible(Math.min(a[0],c[0]),a[1]-190*camera.zoom,Math.max(b[0],d[0])-Math.min(a[0],c[0]),d[1]-a[1]+190*camera.zoom);}
  function shadow(x,y,rx,ry,alpha) {ctx.fillStyle=`rgba(0,0,0,${alpha})`;ctx.beginPath();ctx.ellipse(x,y,rx,ry,0,0,Math.PI*2);ctx.fill();}
  function drawCabinet(cab) {
    const p=project(cab.x,cab.y),s=BASE*camera.zoom,dh=s*3.0;
    if(!isVisible(p[0]-130*camera.zoom,p[1]-190*camera.zoom,260*camera.zoom,240*camera.zoom))return;drawnCabinets++;
    shadow(p[0],p[1]+2*s/BASE,s*.9,s*.4,.37);
    const selected=near?.id===cab.id,locked=cab.game.unlocked===false;
    const featured=cab.id===day.id;
    if(featured)day.pedestal(p[0],p[1],s);
    if(selected){const q=project(cab.interact.x,cab.interact.y,.02);ctx.beginPath();ctx.ellipse(q[0],q[1],s*.61,s*.34,0,0,Math.PI*2);ctx.fillStyle='#83e8d31a';ctx.fill();ctx.strokeStyle='#9ef3d9aa';ctx.lineWidth=1.4;ctx.stroke();}
    if(camera.zoom<.18){rectWorld(cab.x-cab.w/2,cab.y-cab.h/2,cab.w,cab.h,.5,locked?'#657184':colorFor(cab.systemId));return;}
    const data=cabinetSprite(cab);if(!data)return;const {bitmap,spec,style}=data;const factor=dh/spec.referenceHeight;const dx=p[0]-spec.anchor[0]*factor,dy=p[1]-spec.anchor[1]*factor,dw=spec.width*factor,drawHeight=spec.height*factor;
    const bounds=spec.bounds||[0,0,spec.width,spec.height];
    const obscuring=world.visitors.some(player=>{const pp=project(player.x,player.y);return player.x+player.y<cab.x+cab.y&&pp[0]+s*.28>dx+bounds[0]*factor&&pp[0]-s*.28<dx+bounds[2]*factor&&pp[1]-s*.15>dy+bounds[1]*factor&&pp[1]-s*1.65<dy+bounds[3]*factor;});
    if(obscuring)occludedCabinets++;
    ctx.save();ctx.globalAlpha=obscuring?.3:1;
    if(spec.layout)ArcadeMachines.paint(ctx,bitmap,cab.facing,dx,dy,dw,drawHeight,locked);
    else ctx.drawImage(bitmap,dx,dy,dw,drawHeight);
    const nearby=camera.zoom>=.55&&(cab.x-world.player.x)**2+(cab.y-world.player.y)**2<=64;
    const labelCache=nearby||near?.id===cab.id?nearbyCabinetLabels:cabinetLabels;
    const front=labelCache.get(display.screenArtwork&&reveal(cab.roomId)>.5?cab.game:{...cab.game,art:null},style,cab.facing);
    ctx.drawImage(front.bitmap,dx+front.x*factor,dy+front.y*factor,front.width*factor,front.height*factor);
    previews.glass(ctx,cab,spec,dx,dy,factor);
    if(locked)ctx.globalAlpha*=.7;
    const scrolling=display.marqueeScroll&&nearby&&reveal(cab.roomId)>.96;
    if(cabinetMarquees.draw(ctx,{game:cab.game,style,facing:cab.facing,x:dx,y:dy,scale:factor,time:marqueeTime,size:display.marqueeSize,scroll:scrolling,speed:display.marqueeSpeed}))animatedMarquees++;
    if(featured)day.badge(p[0],dy+bounds[1]*factor-.28*s,s);
    ctx.restore();
    if(selected&&!featured){const topY=dy+bounds[1]*factor;ctx.save();ctx.fillStyle='#b8ffe8';ctx.shadowBlur=8;ctx.shadowColor='#82e5cc';poly([[p[0]-5,topY-8],[p[0]+5,topY-8],[p[0],topY-2]],'#b8ffe8');ctx.restore();}
  }
  function drawPlayer(pl=world.player,second=false,passerby=false) {
    const p=project(pl.x,pl.y,world.heightAt(pl)),s=BASE*camera.zoom;
    if(!isVisible(p[0]-s*.6,p[1]-s*2.1,s*1.2,s*2.4,0))return;
    if(passerby){
      // Change the outfit and stature without recoloring the normal player sprites.
      ctx.save();
      ctx.translate(...p);
      const stature=[.94,.82,1.07,.9][pl.index%4];
      ctx.scale(stature,stature);ctx.translate(-p[0],-p[1]);
      if(world.visitors.some(v=>Math.hypot(v.x-pl.x,v.y-pl.y)<.82))ctx.globalAlpha=.32;
    }
    shadow(p[0],p[1]+1,s*.27,s*.14,.55);
    const color=second?'#d6a4ff':'#ffe4b6';
    if(!tour.active&&!passerby){
      ctx.beginPath();ctx.ellipse(p[0],p[1],s*.34,s*.2,0,0,Math.PI*2);ctx.strokeStyle=color;ctx.lineWidth=1.3;ctx.stroke();
    }
    const pose=snowballs.pose(pl),lean=pose?.lean||pl.work?.lean;
    if(lean){
      ctx.save();ctx.translate(...p);ctx.rotate(lean);ctx.translate(-p[0],-p[1]);
    }
    paintSprite(pose?{...pl,facing:pose.facing,duck:pose.duck}:pl,p,s,second,passerby);
    if(lean)ctx.restore();
    if(pose?.wind)snowballs.windup(pose,p[0],p[1],s);
    if(pl.work)shovels.drawWork(pl);
    if(world.area==='street')shovels.boots(pl,p[0],p[1],s);
    if(passerby)ctx.restore();
    if(!passerby&&!tour.active&&camera.zoom>.42){ctx.textAlign='center';ctx.font='700 10px "DM Sans",sans-serif';ctx.strokeStyle='#10202d';ctx.lineWidth=3;ctx.strokeText(second?'P2':'P1',p[0],p[1]+14*camera.zoom);ctx.fillStyle=color;ctx.fillText(second?'P2':'P1',p[0],p[1]+14*camera.zoom);}
  }
  function paintSprite(pl,p,s,second,passerby=false){
    const sp=second?sprites.player2:(sprites.player||sprites.visitor),image=sp&&images.get(sp.src);
    if(image){
      const row=Math.max(0,sp.facings.findIndex(f=>f.toLowerCase()===pl.facing));
      const walk=sp.walkFrames||[0,1,2,3],phase=passerby?pl.index:0;
      const stride=tour.active&&!passerby?time*ArcadeFollow.STROLL:time;
      // Brace on the bent-knee frame when tucked behind a snowman.
      const frame=pl.moving?walk[(Math.floor(stride*(sp.fps||8))+phase)%walk.length]:
        pl.duck>.5?walk[1]:(sp.idleFrame||0);
      const sw=sp.width/sp.cols,sh=sp.height/sp.rows;
      const source=sp.rects?.[row]?.[frame]||[frame*sw,row*sh,sw,sh];
      const h=s*2.0,w=h*source[2]/source[3],anchor=sp.anchor||[.5,.91];
      const bounce=pl.moving&&!reducedMotion?Math.sin(stride*16+phase)*s*.018:0;
      const x=p[0]-w*anchor[0],y=p[1]-h*anchor[1]+bounce;
      if(passerby)ctx.drawImage(ArcadeAttract.outfit(image,pl.index,source),x,y,w,h);
      else ctx.drawImage(image,...source,x,y,w,h);
    }
  }
  function updatePlayer2Marker(){
    const door=world.player2Door;
    const point=door?project(door.x,door.y):project(world.player2.x,world.player2.y,.9+world.heightAt(world.player2));
    const marker=ArcadePlayers.edgeMarker(point,width,innerHeight,!world.together);
    const location=world.player2Area==='street'?'Outside':
      world.levels[world.player2Area]?.code||world.home.floors[world.player2Area]?.code||'Inside';
    const label=world.together?'P2':'P2 · '+(follower.mode==='returning'?'Returning':location);
    player2Offscreen=!!marker;
    const state=marker&&!modalOpen()?[label,Math.round(marker.x),Math.round(marker.y),Math.round(marker.angle*180/Math.PI)].join('|'):'';
    if(state===lastPlayer2Marker)return;lastPlayer2Marker=state;
    const element=$('player2-indicator');element.hidden=!state;
    if(state){
      element.querySelector('strong').textContent=label;
      element.style.left=marker.x+'px';element.style.top=marker.y+'px';
      $('player2-direction').style.transform='rotate('+marker.angle+'rad)';
      const names=['right','down and right','down','down and left','left','up and left','up','up and right'];
      element.setAttribute('aria-label',label+', '+names[(Math.round(marker.angle/(Math.PI/4))+8)%8]);
    }
  }
  function renderWorld() {
    ensureGeometry();
    animatedMarquees=0;
    ctx.clearRect(0,0,width,height);
    if(world.place){
      drawnCabinets=occludedCabinets=0;
      neighborhood.draw(reducedMotion?null:actors=>{
        ArcadeAttract.street(actors,time,drawPlayer);
        if(camera.zoom*BASE<8)return;
        const p=inverse(width/2,height/2),range=(width+height/SQ)/(4*camera.zoom*BASE)+3;
        ArcadeTown.village.around(p.x,p.y,Math.min(range,54),Math.min(range,54),block=>{
          if(!block.stroll)return;
          const {path,index}=block.stroll,item=ArcadeAttract.pedestrian(path,index,time);
          actors.push({item,draw:()=>drawPlayer(item,index%2===1,true)});
        });
        if(seasons.covered&&camera.zoom*BASE>=12){
          winterWalks??=ArcadeAttract.winterWalks(shovels,ArcadeTown);
          winterWalks(actors,time,nearView);
          snowballs.actors(actors,drawPlayer);
        }
      });
      return;
    }
    const visibleFloors=world.floors.filter(roomVisible),visibleRooms=world.arcadeFloor.rooms.filter(roomVisible);
    const visibleRoomIds=new Set(visibleRooms.map(room=>room.id));
    architecture.beginFrame?.();
    interiors.drawGround();
    // The translucent roof supplies the dim preview; its contents must still be drawn beneath it.
    visibleFloors.forEach(f=>interiors.drawFloor(f));
    visibleRooms.forEach(r=>{levels.carpet(r);interiors.drawRoomDetails(r);});
    for(const prop of world.props){const alpha=prop.roomId?reveal(prop.roomId):1;if(alpha>.02)interiors.drawLight(prop,alpha);}
    if(camera.zoom>.3)for(const cab of world.arcadeFloor.cabinets){
      const alpha=reveal(cab.roomId);if(alpha<.02)continue;
      const p=project(cab.x+(cab.front?.x||0)*.6,cab.y+(cab.front?.y??1)*.6);if(!isVisible(p[0]-100,p[1]-80,200,160,0))continue;
      const r=BASE*camera.zoom*.9,g=ctx.createRadialGradient(p[0],p[1],0,p[0],p[1],r);
      g.addColorStop(0,colorFor(cab.systemId)+'18');g.addColorStop(1,colorFor(cab.systemId)+'00');ctx.save();ctx.globalAlpha=alpha;ctx.fillStyle=g;ctx.fillRect(p[0]-r,p[1]-r,r*2,r*2);ctx.restore();
    }
    // Names are printed onto the floor, beneath the cabinets and the visitor.
    if(display.floorNames)for(const room of visibleRooms)for(const cab of cabinetsByRoom.get(room.id)||[])interiors.drawCabinetName(cab,reveal(room.id),display.floorOpacity);
    const actors=[];
    levels.hall(actors);
    neighborhood.exitMarkings();
    neighborhood.entrances(actors,architecture.drawDoorSign);
    if(world.area==='arcade')actors.push({depth:-7.98,draw:neighborhood.lobbyExit});
    for(const wall of wallSegments){
      if(wall.roomId&&!visibleRoomIds.has(wall.roomId)&&!visibleRoomIds.has(wall.neighborRoomId))continue;
      const p=project((wall.x1+wall.x2)/2,(wall.y1+wall.y2)/2);
      if(isVisible(p[0]-100,p[1]-180,200,200,0))actors.push({depth:wall.depth,draw:()=>architecture.drawWall(wall)});
    }
    for(const room of visibleRooms){
      if(reveal(room.id)>.02)actors.push({depth:room.x+room.w+room.y+.02,draw:()=>room.theme?levels.room(room,reveal(room.id)):architecture.drawRoomDetails(room)});
      actors.push({depth:room.x+room.y+room.w+room.h-.01,draw:()=>architecture.drawRoof(room)});
    }
    for(const prop of world.props){
      if(prop.type==='rail')continue;
      if(prop.model){actors.push({depth:prop.type==='panorama'?-7.27:prop.x+prop.y,draw:()=>levels.prop(prop)});continue;}
      const alpha=prop.roomId?reveal(prop.roomId):1;if(alpha<.02)continue;
      const p=project(prop.x,prop.y),extent=Math.max(100,(prop.w+prop.h)*BASE*camera.zoom);
      if(!isVisible(p[0]-extent,p[1]-extent-200,extent*2,extent*2+230,0))continue;
      const parts=interiors.getPropDrawParts?.(prop,alpha);
      if(parts)actors.push(...parts);else actors.push({depth:prop.x+prop.y+.04,draw:()=>interiors.drawProp(prop,alpha)});
    }
    for(const room of visibleRooms){for(const cab of cabinetsByRoom.get(room.id)||[]){const p=project(cab.x,cab.y);if(isVisible(p[0]-130*camera.zoom,p[1]-190*camera.zoom,260*camera.zoom,240*camera.zoom,0))actors.push({depth:cab.x+cab.y+.05,draw:()=>drawCabinet(cab)});}}
    levels.player(actors,world.player,false,drawPlayer);
    if(world.together)levels.player(actors,world.player2,true,drawPlayer);
    actors.sort((a,b)=>a.depth-b.depth);
    drawnCabinets=0;occludedCabinets=0;actors.forEach(a=>a.draw());
    // Hall-side wayfinding stays legible even when a foreground roof hides the door.
    if(!currentRoom)for(const room of visibleRooms){if(room.index===0&&reveal(room.id)<.9)architecture.drawEntranceMarker(room);}
  }
  function ensureGeometry() {
    if(geometryRooms===world.arcadeFloor.rooms)return;
    geometryRooms=world.arcadeFloor.rooms;geometryBuilds++;wallSegments=[];cabinetsByRoom=new Map();
    // The built-in booth supplies the wall face within its niche. Keep the physical
    // wall intact, but trim its rendered face so panels cannot paint over prizes.
    const ticket=world.ticketCounter,renderWalls=[];
    for(const wall of world.walls){
      if(world.arcadeFloor.id==='arcade'&&wall.y1===-8&&wall.y2===-8){
        const low=Math.min(wall.x1,wall.x2),high=Math.max(wall.x1,wall.x2);
        if(low<2&&high>-2){
          if(low< -2)renderWalls.push({...wall,x1:low,x2:-2});
          if(high>2)renderWalls.push({...wall,x1:2,x2:high});
          continue;
        }
      }
      if(ticket&&wall.x1===world.hall.x&&wall.x2===world.hall.x){
        const low=Math.min(wall.y1,wall.y2),high=Math.max(wall.y1,wall.y2),start=ticket.y-ticket.h/2,end=ticket.y+ticket.h/2;
        if(low<end&&high>start){
          if(low<start)renderWalls.push({...wall,y1:low,y2:start});
          if(high>end)renderWalls.push({...wall,y1:end,y2:high});
          continue;
        }
      }
      renderWalls.push(wall);
    }
    for(const wall of renderWalls){const count=Math.max(1,Math.ceil(Math.hypot(wall.x2-wall.x1,wall.y2-wall.y1)/2));
      for(let i=0;i<count;i++){const a=i/count,b=(i+1)/count,segment={...wall,x1:wall.x1+(wall.x2-wall.x1)*a,y1:wall.y1+(wall.y2-wall.y1)*a,x2:wall.x1+(wall.x2-wall.x1)*b,y2:wall.y1+(wall.y2-wall.y1)*b};segment.depth=(segment.x1+segment.y1+segment.x2+segment.y2)/2;
        if(segment.y1<=-8&&segment.y2<=-8&&Math.min(segment.x1,segment.x2)<=2.01&&Math.max(segment.y1,segment.y2)===-8)
          segment.depth=Math.min(-8.02,segment.depth);
        wallSegments.push(segment);}}
    for(const cab of world.arcadeFloor.cabinets){if(!cabinetsByRoom.has(cab.roomId))cabinetsByRoom.set(cab.roomId,[]);cabinetsByRoom.get(cab.roomId).push(cab);}
    paintedState='';
  }
  // Different floors use independent coordinate systems. Blend the last
  // doorstep view into the walk out of the matching door on the next floor.
  let crossing=null;
  function drawCrossing(){
    const t=clamp((time-crossing.start)/.72,0,1);
    if(t===1||!tour.active||reducedMotion||profileTransition){
      crossing.image.width=0;
      crossing=null;
      return;
    }
    ctx.save();
    ctx.globalAlpha=1-t*t*(3-2*t);
    ctx.drawImage(crossing.image,0,0,width,height);
    ctx.restore();
  }
  function updateRoom() {
    if(cameraArea!==world.area){
      if(tour.active&&!reducedMotion&&!profileTransition)crossing={start:time,image:sceneCopy()};
      if(world.levels[cameraArea]&&!tour.active&&!tourCamera)arcadeZoom=camera.zoom;
      cameraArea=world.area;townZoom=null;
      if(!crossing||world.venue)
        camera.zoom=world.venue?venueZoom():world.place?Math.min(arcadeZoom,clamp(height/735,.77,world.houseFloor?1.03:1.3)):arcadeZoom;
      lastCardState=lastMapState=paintedState='';lastRoomId=null;recenter(true);
    }
    currentRoom=world.getRoomAt(world.player.x,world.player.y);const district=world.area==='street'?ArcadeTown.district(world.player):null;
    const roomId=district?district+neighborhood.town.visited.size+':'+(world.townLocation||''):world.inStairHall?world.area+':stairs':world.houseRoom?.id||world.place?.id||currentRoom?.id||'concourse';
    const roomKey=district?roomId+':'+seasons.state.season+':'+seasons.state.weather:
      world.place?roomId:world.arcadeSite+':'+roomId;
    if(roomKey===lastRoomId)return;
    // A kiosk jump can change only the branch, leaving the camera and both
    // players at exactly the same coordinates. Refresh the exit mat too.
    lastRoomId=roomKey;paintedState='';
    if(currentRoom){currentGroup=currentRoom.groupId;if(currentRoom.genreId)currentGenre=currentRoom.genreId;}
    $('arcade').dataset.area=world.area;
    const mapTitle=world.houseFloor?'Console guide':district?'Town map':'Floor plan';
    const overviewButton=$('overview-button');
    overviewButton.querySelector('span').textContent=mapTitle;
    overviewButton.setAttribute('aria-label',world.houseFloor?mapTitle:district?'Show the entire town':'Show all rooms');
    document.querySelector('.map-heading span').textContent=district?'TOWN MAP':'FLOOR MAP';
    document.querySelector('.map-panel').setAttribute('aria-label',mapTitle);
    $('minimap').setAttribute('aria-label',district?'Town streets, gold stars and your position':'Rooms and your position');
    if(world.place){
      if(world.houseFloor){
        const f=world.houseFloor,r=world.houseRoom;
        const names=r?.stations.map(st=>ArcadeHouse.describe(st,systemFor)).join(' • ');
        document.documentElement.style.setProperty('--room',r?.color||f.color);
        $('room-kicker').textContent='GAME HOUSE  /  '+f.code+'  •  '+f.name.toUpperCase();
        $('room-name').textContent=world.inStairHall?f.stairHall.name:r?.name||(f.id==='home'?'Front hall':'Landing');
        $('room-subtitle').textContent=world.inStairHall?f.stairs.map(d=>d.label).join('  •  '):r?
          (names?names+' · SELECT at a TV to browse.':'This room has space for new systems.'):
          'Follow the teal runner to the stairs. Press SELECT for the console guide.';
        $('map-label').textContent=f.code+'   /   '+f.stations.length+' OF '+world.home.stations.length+' TVs';
        setTabState();return;
      }
      if(world.venue){
        const v=world.venue;
        document.documentElement.style.setProperty('--room',v.color);
        $('room-kicker').textContent=activities.stamps.has(v.id)?'★ STAMP EARNED':'AROUND TOWN';
        $('room-name').textContent=v.name;
        $('room-subtitle').textContent='Walk to PLAY and press SELECT to '+v.action.toLowerCase()+'.';
        $('map-label').textContent=activities.stamps.size+' / '+Object.keys(ArcadeTown.venues).length+' STAMPS';
        setTabState();return;
      }
      document.documentElement.style.setProperty('--room',world.place.color);
      const {season,weather}=seasons.state;
      $('room-kicker').textContent=('Harbor Town  /  '+season+'  /  '+(weather==='breeze'?'breezy':weather)).toUpperCase();
      $('room-name').textContent=district||world.place.name;
      const stop=world.destination(world.townLocation);
      const hint=world.villageBlock?'Look for gold bus signs. Press SELECT at a stop to ride to Old Town or Community Park.':
        world.player.y<0?'Find arcades on Orchard and Gold. Follow Poplar east to Willow Run Park.':
        world.player.y>=48?'Find arcades on Sunset near the fields and on Ocean by the Community Center.':
        world.player.y>=37?'Cross any pier south to Harbor Park. Press SELECT for the map.':
        district==='Maple Street'?'Follow the arrows north to Orchard Street or south across the piers to Community Park.':
        district==='The Boardwalk'?'The arcade is between the Sky Wheel and Coast Cycles.':
        neighborhood.town.visited.size===ArcadeTown.sights.length?'All stars found! Visit any arcade to choose a game.':'Walk over gold stars to collect them. Press SELECT for the map.';
      $('room-subtitle').textContent=stop?.id==='splash'&&seasons.winter?'Willow Run Ice Rink · The splash pad freezes over for winter.':
        stop&&(world.player.y<0||world.player.y>=48)?stop.name+' · '+stop.description:hint;
      $('map-label').textContent=neighborhood.town.visited.size+' / '+ArcadeTown.sights.length+' STARS';
      setTabState();return;
    }
    if(world.themed){
      const f=world.arcadeFloor;
      document.documentElement.style.setProperty('--room',currentRoom?.color||f.color);
      $('room-kicker').textContent=world.destination(world.arcadeSite).name.toUpperCase()+'   /   '+f.code+'  •  '+f.name.toUpperCase();
      $('room-name').textContent=world.inStairHall?f.stairHall.name:currentRoom?.name||f.name;
      $('room-subtitle').textContent=world.inStairHall?f.stairs.map(d=>d.label).join('  •  '):
        currentRoom?groupFor(currentRoom.groupId).summary+' · '+currentRoom.gameCount+' cabinets':
        'Stairs through the east passage. Press SELECT for the floor guide.';
      $('map-label').textContent=f.code+'   /   '+f.cabinets.length+' OF '+world.cabinets.length+' CABINETS';
      setTabState();return;
    }
    const group=groupFor(currentGroup);document.documentElement.style.setProperty('--room',currentRoom?group.color:'#75e9e0');
    $('room-kicker').textContent=world.arcadeSite!=='arcade'?world.destination(world.arcadeSite).name.toUpperCase():currentRoom?'PICK YOUR NEXT GAME':'ALL GENRES · ALL SYSTEMS';$('room-name').textContent=currentRoom?.name||'The concourse';
    $('room-subtitle').textContent=currentRoom?currentRoom.systemIds.map(id=>systemFor(id).name).join(' · ')+' / '+world.cabinets.filter(c=>c.roomId===roomId).length+' cabinets':'Visit the prize counter on the left or walk under the neon marquee to explore town.';
    $('map-label').textContent=currentRoom?group.name.toUpperCase()+' · '+currentRoom.systemIds.length+' SYSTEM'+(currentRoom.systemIds.length===1?'':'S'):layoutNames[world.layoutMode].toUpperCase();setTabState();
  }
  let previewFront=null,previewPanel=null;
  function cabinetPreview(game) {
    const machine=machines.get(game),preview=$('near-machine'),banner=$('near-marquee');
    const panel=machine&&cabinetMarquees.panel(machine.style);
    banner.hidden=!panel;
    const screen=$('near-screen'),playing=previews.paint(screen.getContext('2d'),game.id,screen.width,screen.height);
    screen.hidden=!playing;
    preview.hidden=!machine||playing;
    if(playing){
      const art=$('near-art');art.onload=null;art.hidden=true;
      if(panel&&panel!==previewPanel)banner.getContext('2d').drawImage(panel,0,0,banner.width,banner.height);
      previewFront=null;previewPanel=panel;
      return;
    }
    if(!machine){
      if(near.id!==lastNearId||!$('near-art').onload)gameCover('near-art',game);
      return;
    }
    const art=$('near-art');
    art.onload=null;art.hidden=true;
    const {bitmap,style,spec}=machine;
    const face=nearbyCabinetLabels.get(display.screenArtwork?game:{...game,art:null},style,'south');
    if(previewFront===face&&previewPanel===panel)return;
    previewFront=face;previewPanel=panel;
    if(panel)banner.getContext('2d').drawImage(panel,0,0,banner.width,banner.height);
    const g=preview.getContext('2d'),s=preview.width/spec.width;
    g.clearRect(0,0,preview.width,preview.height);
    ArcadeMachines.paint(g,bitmap,'south',0,0,preview.width,preview.height);
    g.drawImage(face.bitmap,face.x*s,face.y*s,face.width*s,face.height*s);
    cabinetMarquees.draw(g,{game,style,facing:'south',x:0,y:0,scale:s,scroll:false});
  }
  function updateCard() {
    if(tour.active){lastCardState='';return;}
    const door=world.nearbyDoor(),bus=world.nearbyBus(),station=world.nearbyStation(),activity=world.nearbyActivity();
    const leg=bus&&walk.walking&&walk.waypoint;
    const transit=bus&&walk.walking&&(leg?.shelter===bus.id?
      (walk.waited?'Waiting for the bus · '+leg.title:'Meeting at '+bus.name):
      leg?.arrival?'Arrived · '+bus.name:'Continuing on foot');
    const winter=world.area==='street'&&townZoom===null&&seasons.covered&&!door&&!bus;
    const shovel=winter&&(shovels.held(0)?'Drop shovel · BACK / B  '+shovels.buildHint(0):shovels.nearby()?'Pick up snow shovel':'');
    const tool=shovel||(winter&&snowballs.hint());
    const state=[tool,transit,previews.frame(near?.id),world.area,bus?.id,door?.destination,activity?.id,station?.systemId,near?.id||'',nearTicket?.id||'',camera.x.toFixed(2),camera.y.toFixed(2),camera.zoom,width,height,modalOpen(),accessRevision].join('|');
    if(state===lastCardState)return;lastCardState=state;
    $('place-hint').hidden=(!tool&&!bus&&!door&&!station&&!activity)||modalOpen();
    if(door){neighborhood.preload();neighborhood.prepareVenue(ArcadeTown.venues[door.destination]);neighborhood.prepareFloor(world.home.floors[door.destination]);}
    const hardware=$('place-hardware'),src=station&&!door?ArcadeNeighborhood.closeup(station.systemId):'';
    if((hardware.getAttribute('src')||'')!==src){
      hardware.hidden=true;
      if(src)hardware.src=src;
      else hardware.removeAttribute('src');
    }
    $('place-hint').onclick=tool&&!shovel?()=>snowAction(0):inspect;
    if(transit){
      $('place-hint').querySelector('.action-button').textContent='AUTO';
      $('place-action').textContent=transit;
    }else if(tool){
      $('place-hint').querySelector('.action-button').textContent=shovel?'SELECT':'BACK';
      $('place-action').textContent=tool;
    }else if(bus||door||station||activity){
      const walkThrough=door&&!door.stair;
      $('place-hint').querySelector('.action-button').textContent=walkThrough?(door.alongX===false?'WALK ↖':door.side===1?'WALK ↗':'WALK ↙'):'SELECT';
      $('place-action').textContent=door?door.label:bus?'Ride the bus · '+bus.name:activity?activity.action:'Browse '+systemFor(station.systemId).name;
    }
    const hint=$('ticket-hint');hint.hidden=!nearTicket||modalOpen();
    if(!hint.hidden){const p=project(nearTicket.x,nearTicket.y,2.4),half=hint.offsetWidth/2;hint.style.left=clamp(p[0],half+16,width-half-16)+'px';hint.style.top=clamp(p[1]-hint.offsetHeight-16,74,height-hint.offsetHeight-90)+'px';}
    const el=$('proximity');if(!near||modalOpen()||camera.zoom<.4){el.hidden=true;return;}
    cabinetPreview(near.game);
    if(near.id!==lastNearId){lastNearId=near.id;const game=near.game;$('near-title').textContent=game.shortName||game.name;$('near-title').title=game.name;$('near-system').textContent=systemFor(game.systemId).name+(day.id===game.id?' · GAME OF THE DAY':'')+(game.synthetic?' · SAMPLE':'');}
    $('near-access').hidden=!access||(access.connected&&near.game.unlocked);
    if(access){$('near-access').textContent=!access.connected?'Reconnecting…':access.profile?'Locked for '+access.profile:'Sign in to play';$('near-access').dataset.locked=String(!near.game.unlocked);}
    const p=project(near.x,near.y,2.85);if(p[0]<0||p[0]>width||p[1]>height-120){el.hidden=true;return;}el.hidden=false;const w=el.offsetWidth,h=el.offsetHeight;const x=clamp(p[0]-w/2,12,width-w-12),y=clamp(p[1]-h-16,74,height-h-80);el.style.left=x+'px';el.style.top=y+'px';el.querySelector('.card-pointer').style.left=clamp(p[0]-x-5,17,w-27)+'px';
  }
  function renderMap() {
    const b=world.mapBounds,s=Math.min(274/(b.maxX-b.minX),146/(b.maxY-b.minY));const ox=150-(b.maxX+b.minX)*s/2,oy=91-(b.maxY+b.minY)*s/2;
    if(world.place){
      mg.clearRect(0,0,300,176);
      mg.fillStyle='#44546c';mg.fillRect(ox+b.minX*s,oy+b.minY*s,(b.maxX-b.minX)*s,(b.maxY-b.minY)*s);
      if(world.area==='street')neighborhood.town.map(mg,ox,oy,s);
      if(world.houseFloor)ArcadeHouse.map(mg,world.houseFloor,ox,oy,s);
      if(world.venue){
        mg.fillStyle='#222842';
        for(const o of world.place.obstacles)mg.fillRect(ox+(o.x-o.w/2)*s,oy+(o.y-o.h/2)*s,o.w*s,o.h*s);
        mg.fillStyle=world.venue.color;mg.fillRect(ox-1.5*s,oy-5.6*s,3*s,.92*s);
      }
      for(const st of world.place.stations||[]){mg.fillStyle=colorFor(st.systemId);mg.fillRect(ox+(st.x-st.w/2)*s,oy+(st.y-.8)*s,st.w*s,1.6*s);}
    }else{
    mg.clearRect(0,0,300,176);mg.fillStyle='#44546c';for(const f of world.floors){if(f.type!=='room')mg.fillRect(ox+f.x*s,oy+f.y*s,f.w*s,f.h*s);}
    for(const r of world.arcadeFloor.rooms){const open=reveal(r.id);mg.fillStyle=r.color+(open>.5?'85':'30');mg.fillRect(ox+r.x*s,oy+r.y*s,r.w*s-1,r.h*s-1);mg.strokeStyle=r.color;mg.lineWidth=.7;mg.strokeRect(ox+r.x*s,oy+r.y*s,r.w*s-1,r.h*s-1);}
    }
    for(const d of world.doors){
      if(d.stair){
        if(world.houseFloor)continue;
        mg.fillStyle=d.up?'#82fbe5':'#ff8bcd';
        const count=d.steps,spacing=d.run/count;
        for(let i=0;i<count;i++)mg.fillRect(ox+(d.x-1)*s,oy+(d.y+(i+.5)*d.side*spacing)*s,2*s,Math.max(1,.32*s));
        continue;
      }
      if(ArcadeTown.venues[d.destination]){
        mg.fillStyle=activities.stamps.has(d.destination)?'#73ffb3':'#eef5ff';
        mg.fillRect(ox+d.x*s-2,oy+d.y*s-1.5,4,3);continue;
      }
      mg.fillStyle=d.destination==='arcade'?world.destination(d.key||'arcade').color:'#ffd184';mg.fillRect(ox+d.x*s-6,oy+d.y*s-3,12,6);}
    if(world.together){
      const p2x=ox+world.player2.x*s,p2y=oy+world.player2.y*s;mg.fillStyle='#d6a4ff';mg.beginPath();mg.moveTo(p2x,p2y-4);mg.lineTo(p2x+4,p2y);mg.lineTo(p2x,p2y+4);mg.lineTo(p2x-4,p2y);mg.closePath();mg.fill();
    }
    mg.beginPath();mg.arc(ox+world.player.x*s,oy+world.player.y*s,3,0,Math.PI*2);mg.fillStyle='#ffe4b6';mg.shadowColor='#f2cc86';mg.shadowBlur=7;mg.fill();mg.shadowBlur=0;
  }
  function openGame(){if(near&&!modalOpen())showGame(near.game);}
  function showGame(g){
    modalGame=g;
    $('detail-back').textContent=$('console-dialog').open?'Back to games':'Back to arcade';
    gameCover('detail-art',g);$('detail-system').textContent=systemFor(g.systemId).name+(g.synthetic?' · LAYOUT SAMPLE':'')+' / '+(g.genre||'GAME PREVIEW');$('detail-title').textContent=g.name;$('detail-meta').textContent=[g.year,g.players,g.playersDetail].filter(Boolean).join('  ·  ');$('detail-description').textContent=g.description||(live?'No description available.':'A sample cabinet demonstrating your growing library.');$('preview-note').textContent='Concept demo · no game will be launched.';$('preview-play').textContent='Preview selection  ▶';keys.clear();$('game-dialog').showModal();launchControls();
    $($('preview-play').disabled?'detail-back':'preview-play').focus();
  }
  function launchControls(){
    if(!live||!modalGame)return;const allowed=access.connected&&modalGame.unlocked===true,button=$('preview-play');
    button.disabled=!allowed;button.textContent=allowed?'Play game ▶':!access.connected?'Connection unavailable':access.profile?'Locked for this player':'Sign in on the Pi';
    $('preview-note').textContent=allowed?'Ready to play.':!access.connected?'Reconnecting to the arcade. Games will become available when the connection returns.':access.profile?'This game is not available to '+access.profile+'. Change players on the Pi or scan another NFC card.':'Choose ENTER PIN on the Pi or scan an NFC card. Your available games will light up.';
    if(!allowed&&document.activeElement===button)$('detail-back').focus();
  }
  function updateAccess(next){
    const before={x:world.player.x,y:world.player.y};
    const now=performance.now(),switching=access?.connected&&next.connected!==false&&
      (access.profile!==(next.profile||'')||access.locked!==next.locked)&&!next.playing&&!document.hidden&&
      !previews.stats().playing.length;
    // Only presentation is deferred: launch permissions and controls update below immediately.
    const previous=switching?sceneCopy():null;
    const rooms=world.rooms;
    access={connected:next.connected!==false,locked:next.locked,profile:next.profile||''};
    if(next.catalog){const changed=world.updateCatalog(next.catalog);if(changed){refreshLibrary();roomReveals.clear();near=world.nearby();if(before.x!==world.player.x||before.y!==world.player.y)recenter(true);}}
    day.invalidate();
    if(next.connected!==false)updateOutdoors(next.tourSettings,access.locked);
    endProfileTransition();
    if(switching&&world.rooms===rooms){
      // Two bounded scene snapshots avoid rebuilding all room geometry every frame.
      profileTransition={start:now,duration:reducedMotion?160:420,fade:reducedMotion?160:420,from:previous,to:null,view:profileView()};
    }else if(previous){previous.width=0;previous.height=0;}
    accessRevision++;paintedState='';lastCardState='';lastNearId=null;lastRoomId=null;
    const available=world.games.filter(game=>game.unlocked===true).length,el=$('player-access');el.hidden=false;
    el.textContent=!access.connected?'Reconnecting · games unavailable':access.profile?access.profile+' · '+available+' / '+world.games.length+' games available':access.locked?'Sign in on the Pi · '+world.games.length+' games to explore':available+' games available';
    if(modalGame)modalGame=world.games.find(game=>game.id===modalGame.id)||{...modalGame,unlocked:false};
    consoles.refresh();
    launchControls();
  }
  function closeModal(id) {if(id==='library-lab'){setAdmin(false);return;}$(id).close();keys.clear();if(!modalOpen())canvas.focus({preventScroll:true});}
  function adminControls(){return [...$('library-lab').querySelectorAll('button,select')].filter(el=>!el.disabled&&el.getClientRects().length);}
  function setAdmin(open){
    if(open)for(const id of dialogs)if($(id).open)$(id).close();
    $('library-lab').hidden=!open;$('lab-toggle').setAttribute('aria-expanded',String(open));keys.clear();
    document.querySelectorAll('#world,.system-bar,.view-controls,.bottom-left').forEach(el=>{el.inert=open;});
    if(open)$(adminTab==='display'?'admin-display-tab':'admin-library-tab').focus();else canvas.focus({preventScroll:true});
    lastCardState='';paintedState='';
  }
  function setAdminTab(tab){adminTab=tab;$('admin-display').hidden=tab!=='display';$('admin-library').hidden=tab!=='library';document.querySelectorAll('[data-admin-tab]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.adminTab===tab)));}
  function updateDisplayControls(){
    for(const [key,item] of Object.entries(preferences.definitions)){
      const button=$('setting-'+key),choice=item.choices.find(choice=>choice[0]===display[key]);
      button.querySelector('strong').textContent=choice[1];button.setAttribute('aria-label',item.label+': '+choice[1]+'. Select to change.');
      button.disabled=(key==='floorOpacity'&&!display.floorNames)||(key==='marqueeSpeed'&&!display.marqueeScroll);
    }
  }
  function displayChanged(previousZoom,remote=false){
    displayRevision++;refreshCabinet();marqueeTime=0;
    if(display.defaultZoom!==previousZoom){camera.zoom=arcadeZoom=display.defaultZoom;recenter(true);}
    updateDisplayControls();$('settings-status').textContent=preferences.saved?'Saved on this screen.':'Applied for this session.';
    if(live&&!remote)live.save({...display});
  }
  function cycleSetting(key,direction=1){const previousZoom=display.defaultZoom;if(preferences.cycle(key,direction))displayChanged(previousZoom);}
  function activateMenuControl(){const focused=document.activeElement;if(!activeDialog()?.contains(focused))return;if(focused.matches('button'))focused.click();else if(focused.matches('select')){focused.selectedIndex=(focused.selectedIndex+1)%focused.options.length;focused.dispatchEvent(new Event('change',{bubbles:true}));}}
  function updateTicketMenu(){
    document.querySelectorAll('[data-layout]').forEach(button=>{const active=button.dataset.layout===world.layoutMode;button.classList.toggle('active',active);button.setAttribute('aria-pressed',String(active));});
    $('ticket-status').textContent=world.games.length.toLocaleString()+' cabinets · '+world.rooms.length+' room'+(world.rooms.length===1?'':'s')+' · '+layoutNames[world.layoutMode];
  }
  function openTicket(){
    if(!world.nearbyTicket()||modalOpen())return;
    keys.clear();updateTicketMenu();$('ticket-dialog').showModal();
    $('ticket-dialog').querySelector('[data-layout="'+world.layoutMode+'"]').focus();lastCardState='';
  }
  const directory=$('house-dialog');
  const guideCopy=['house-title','house-close','p','footer'].map(key=>{
    const el=$(key)||directory.querySelector(key);return [el,el.textContent];
  });
  function houseGuide(){
    walk.cancel();keys.clear();
    const copy=['Arcade floor guide','Back to arcade','On 1F, take the left stairs to 2F or the right stairs to B1. Follow the arrows to return.','The ticket counter on 1F offers the other layouts. Walk up to a cabinet and press SELECT to browse.'];
    guideCopy.forEach(([el,text],i)=>el.textContent=world.houseFloor?text:copy[i]);
    if(world.houseFloor)ArcadeHouse.guide(world,systemFor);
    else ArcadeLevels.guide(world,$('house-list'));
    $('house-dialog').showModal();$('house-close').focus();
  }
  let ride=null;
  const canAnimateBus=()=>!reducedMotion&&ArcadeBus.assets.every(src=>images.get(src));
  walk.canRide=canAnimateBus;
  function busArrival(){
    near=nearTicket=null;lastRoomId=null;
    lastMapState=lastCardState=paintedState='';
    recenter(true);updateRoom();
  }
  function transferBus(id){
    if(!world.rideBus(id,{wander:!!ride?.guided}))return false;
    busArrival();
    return true;
  }
  function takeBus(id,manual=false){
    if(ride)return false;
    const from=world.nearbyBus(),route=world.busRoutes().find(r=>r.to.id===id);
    if(!from||!route||!world.canOccupy(route.to.landing.x,route.to.landing.y))return false;
    const order=!manual&&walk.waypoint?.shelter?walk.request:null;
    if(!canAnimateBus()){
      if(tour.active||order)return false;
      const moved=transferBus(id);
      if(manual&&moved)toast('Arrived at '+route.to.name);
      return moved;
    }
    keys.clear();drag=null;canvas.classList.remove('dragging');
    ride=new ArcadeBus.Ride(from,route,manual,tour.active,order);
    ride.before=sceneCopy();
    $('arcade').classList.add('bus-riding');
    return true;
  }
  function drawRider(rider,point,scale){
    shadow(...point,scale*.25,scale*.125,.42);
    paintSprite(rider,point,scale,!!rider.index);
  }
  function busFrame(dt){
    const {primary,secondary}=live?.readControls?live.readControls():ArcadePlayers.readPads(navigator.getGamepads?.()||[]);
    if(tour.active&&[primary,secondary].some(p=>p.x||p.y||p.anyButton)){
      tour.interrupt(performance.now());ride.skip=true;
    }
    // A stopped or replaced kiosk order must never transfer the new walk
    // to the old destination. Once the bus has arrived, resume there.
    if(ride.order&&[primary,secondary].some(p=>p.x||p.y||p.back))ride.skip=true;
    if(ride.order&&ride.order===walk.request&&ride.skip)walk.cancel();
    const interrupted=ride.wander&&(!tour.active||ride.skip)||
      !!ride.order&&(!walk.walking||ride.order!==walk.request);
    ride.advance(dt,transferBus,interrupted||ride.skip||(primary.back&&!padPressed));
    padPressed=primary.back||primary.action;
    if(ride.done){
      const {manual,transferred,stop}=ride;
      ride=null;paintedState='';keys.clear();
      $('arcade').classList.remove('bus-riding');
      if(!transferred&&!interrupted){walk.cancel();tour.stop();toast('The bus could not reach that stop.');}
      else if(manual)toast('Arrived at '+stop.name);
      return;
    }
    const {fade,t}=ride.scene;
    if(ride.transferred&&t>ArcadeBus.STOP/2&&fade>0&&!ride.after){
      renderWorld();ride.after=sceneCopy();
    }
    const shot=ArcadeBus.view(ride.stop,width,height),previous={...camera};
    const focus=raw(shot.x,shot.y);
    camera.zoom=shot.scale/BASE;camera.x=focus[0];camera.y=focus[1]-height*.045/camera.zoom;
    ctx.clearRect(0,0,width,height);
    neighborhood.tick(dt,time,false);
    // Use the street's real scenery, lighting and weather behind the curb.
    neighborhood.draw(null,{curb:shot.curb,draw(){
      ArcadeBus.paint(ctx,images,ride,shot,project(shot.x,shot.y),neighborhood.town,drawRider);
    }});
    Object.assign(camera,previous);
    ArcadeBus.caption(ctx,width,height,ride);
    if(fade){
      ctx.save();ctx.globalAlpha=fade;
      if(ride.before||ride.after)ctx.drawImage(ride.before||ride.after,0,0,width,height);
      else {ctx.fillStyle='#090f20';ctx.fillRect(0,0,width,height);}
      ctx.restore();
    }else ride.before=null;
    renderedFrames++;
  }
  function openBus(stop){
    keys.clear();
    const list=$('bus-routes');
    $('bus-origin').textContent=stop.name;
    list.replaceChildren();
    for(const route of world.busRoutes()){
      const button=document.createElement('button'),badge=document.createElement('b');
      const label=document.createElement('span'),note=document.createElement('small');
      button.style.setProperty('--route',route.color);
      badge.textContent=route.code;
      label.textContent=route.title;note.textContent=route.subtitle;
      label.append(note);button.append(badge,label);
      button.onclick=()=>{
        const boarded=takeBus(route.to.id,true);
        closeModal('bus-dialog');
        if(!boarded)toast('Move closer to the bus stop to board.');
      };
      list.append(button);
    }
    $('bus-dialog').showModal();list.firstElementChild.focus();
  }
  function inspect(){
    if(walk.walking){walk.cancel();return;}
    if(world.nearbyActivity()){keys.clear();activities.open(world.venue);return;}
    const bus=world.nearbyBus();
    if(bus&&townZoom===null&&!world.nearbyDoor()){openBus(bus);return;}
    if(world.area==='street'&&!world.nearbyDoor()&&useShovel(0))return;
    if(world.area==='street'&&(townZoom!==null||!world.nearbyDoor())){overview();return;}
    if(world.useDoor()){ 
      near=nearTicket=null;keys.clear();updateRoom();canvas.focus({preventScroll:true});return;
    }
    const station=world.nearbyStation();
    if(station){keys.clear();consoles.open(station);}
    else if(world.houseFloor)houseGuide();
    else if(world.nearbyTicket())openTicket();
    else if(!near&&world.themed&&!world.place)houseGuide();
    else openGame();
  }
  let tourCamera=false;
  function trackCamera(dt){
    if(!camera.follow){tourCamera=false;return;}
    const shot=tour.active&&!reducedMotion&&ArcadeAttract.shot(world,tour,width,height,time);
    const speed=shot?2.6:tourCamera&&!tour.active?10:6,t=reducedMotion?1:1-Math.exp(-dt*speed);
    const ease=(from,to)=>Math.abs(from-to)<.002?to:from+(to-from)*t;
    // A takeover changes only the camera. Ease out of the traveling shot
    // without moving either visitor or replacing their current branch.
    if(tourCamera&&!tour.active){
      const zoom=world.venue?venueZoom():world.place?Math.min(arcadeZoom,clamp(height/735,.77,world.houseFloor?1.03:1.3)):arcadeZoom;
      camera.zoom=ease(camera.zoom,zoom);
      tourCamera=camera.zoom!==zoom;
      updateCameraLabel();
    }
    const p=shot?raw(shot.x,shot.y,shot.z):focusPoint();
    if(shot){
      camera.zoom+=(shot.zoom-camera.zoom)*(1-Math.exp(-dt*1.6));
      if(Math.abs(camera.zoom-shot.zoom)<.0001)camera.zoom=shot.zoom;
      if(previews.frame(tour.game)!==null)p[0]+=width*shot.offset/camera.zoom;
    }
    // A long-distance bus transfer during a tablet walk skips all intervening blocks.
    if(!tour.active&&world.area==='street'&&Math.hypot(camera.x-p[0],camera.y-p[1])>BASE*38){
      camera.x=p[0];camera.y=p[1];return;
    }
    camera.x=ease(camera.x,p[0]);camera.y=ease(camera.y,p[1]);
  }
  function onTour(seconds,settings){
    if(access.connected)updateOutdoors(settings,access.locked);
    if(ride&&!tour.active)return;
    if(!access.connected||modalOpen()||walk.walking||drag)return tour.stop();
    if(tour.update(seconds,access.locked,performance.now(),settings)){
      leaveTownMap();
      if(!tourCamera&&world.levels[world.area])arcadeZoom=camera.zoom;
      tourCamera=true;
      recenter();
    }
  }
  function beginWalk(){
    if(!access.connected||!$('library-lab').hidden){walk.cancel();return;}
    for(const id of dialogs)if($(id).open)closeModal(id);
    leaveTownMap();
    recenter();
  }
  function moveMenuFocus(direction){
    const dialog=activeDialog();if(!dialog)return;
    if(dialog.id==='house-dialog'){
      dialog.scrollBy(0,['up','left'].includes(direction)?-94:94);return;
    }
    if(dialog.id==='activity-dialog'){activities.input(direction);return;}
    if(dialog.id==='console-dialog'){consoles.move(direction);return;}
    const focused=document.activeElement;
    if(dialog.id==='library-lab'&&(direction==='left'||direction==='right')){
      if(focused.dataset.setting){cycleSetting(focused.dataset.setting,direction==='left'?-1:1);return;}
      if(focused.matches('select')){focused.selectedIndex=(focused.selectedIndex+(direction==='left'?-1:1)+focused.options.length)%focused.options.length;focused.dispatchEvent(new Event('change',{bubbles:true}));return;}
    }
    const selector=dialog.id==='ticket-dialog'?'.ticket-options>button, #ticket-admin, #ticket-close':dialog.id==='game-dialog'?'#preview-play, #detail-back':'button,select';
    const buttons=[...dialog.querySelectorAll(selector)].filter(button=>!button.disabled&&button.getClientRects().length),index=Math.max(0,buttons.indexOf(focused));
    let next=index+(direction==='up'||direction==='left'?-1:1);
    if(dialog.id==='ticket-dialog'&&(direction==='up'||direction==='down')){
      const columns=matchMedia('(max-width:600px)').matches?1:2,last=buttons.length-1;
      if(index===last)next=direction==='up'?last-1:0;
      else if(direction==='up')next=index<columns?last:index-columns;
      else next=index+columns>=last?last:index+columns;
    }
    buttons[(next+buttons.length)%buttons.length]?.focus();
  }
  function changeLayout(mode){
    if(!world.setLayoutMode(mode))return;
    near=null;lastNearId=null;currentRoom=null;lastRoomId=null;currentGroup=world.groups[0]?.id||'';
    roomReveals.clear();paintedState='';lastCardState='';keys.clear();refreshLibrary();
    camera.zoom=clamp(camera.zoom,.62,MAX_ZOOM);recenter(true);closeModal('ticket-dialog');
  }
  function surpriseMe(){
    const games=world.games.filter(game=>!game.synthetic);if(!games.length)return;
    const game=games[Math.floor(Math.random()*games.length)],cab=world.cabinets.find(c=>c.id===game.id);if(!cab)return;
    closeModal('ticket-dialog');world.teleportToGroup(cab.roomId);Object.assign(world.player,cab.interact,{facing:cab.front.x?'nw':'ne',moving:false});
    world.rejoinPlayer2();nearTicket=null;near=world.nearby();recenter(true);updateRoom();openGame();
  }
  let shovelButton=false,secondBack=false;
  function gamepadInput() {
    const startedInMenu=modalOpen();
    const input=live?.readControls?live.readControls():ArcadePlayers.readPads(navigator.getGamepads?.()||[]);
    const {x,y,action,back}=input.primary;
    const second=input.secondary,now=performance.now();
    // A wake press must never select a cabinet, enter a shop or open a menu.
    // Keep the normal button latch below so holding Select also stays harmless.
    const waking=tour.active||now<tour.wakeUntil;
    if(x||y||second.x||second.y||input.primary.anyButton||second.anyButton||keys.size){
      tour.interrupt(now);
    }
    if(startedInMenu){
      const direction=Math.max(Math.abs(x),Math.abs(y))<.45?'':Math.abs(x)>Math.abs(y)?(x<0?'left':'right'):(y<0?'up':'down');
      const memoryGame=world.area==='florist'&&$('activity-dialog').open;
      if(direction&&(direction!==padMenuDirection||(!memoryGame&&now>=padMenuRepeat))){moveMenuFocus(direction);padMenuRepeat=now+(direction!==padMenuDirection?400:180);}
      padMenuDirection=direction;
    }else padMenuDirection='';
    if(second.action&&!shovelButton&&!waking&&!startedInMenu&&!action&&!back)useShovel(1);
    shovelButton=!!second.action;
    if(second.back&&!secondBack&&!waking&&!startedInMenu&&!second.action)snowAction(1);
    secondBack=!!second.back;
    if((action||back)&&!padPressed&&!waking){
      if(back){
        const navigating=walk.walking,dialog=activeDialog();
        walk.cancel();
        if(dialog)closeModal(dialog.id);
        else if(!navigating&&!snowAction(0))leaveTownMap();
      }
      else if($('activity-dialog').open)activities.input('select');
      else if(modalOpen())activateMenuControl();
      else if(!modalOpen())inspect();
    }
    padPressed=action||back;return startedInMenu?[0,0,0,0]:[x,y,input.secondary.x,input.secondary.y];
  }
  function frame(now) {
    profileTime=now;
    if(profileTransition&&(document.hidden||now-profileTransition.start>=profileTransition.duration))endProfileTransition();
    if(document.hidden){lastTime=0;requestAnimationFrame(frame);return;}
    const elapsed=lastTime?(now-lastTime)/1000:0,dt=Math.min(elapsed,.1);lastTime=now;time+=dt;frameMs=frameMs*.9+elapsed*1000*.1;
    if(ride){
      busFrame(dt);
      if(ride){requestAnimationFrame(frame);return;}
    }
    if(animatedMarquees&&!profileTransition&&!modalOpen()&&display.marqueeScroll)marqueeTime+=dt;
    const [px,py,p2x,p2y]=gamepadInput();
    if(ride){requestAnimationFrame(frame);return;}
    activities.tick(dt);
    let sx=(keys.has('d')||keys.has('arrowright')?1:0)-(keys.has('a')||keys.has('arrowleft')?1:0)+px,sy=(keys.has('s')||keys.has('arrowdown')?1:0)-(keys.has('w')||keys.has('arrowup')?1:0)+py;
    if(modalOpen())sx=sy=0;
    const mag=Math.hypot(sx,sy);if(mag>1){sx/=mag;sy/=mag;}if(sx||sy){
      leaveTownMap();
      camera.follow=true;updateCameraLabel();
    }
    let dx=(sx+sy/SQ)/2,dy=(sy/SQ-sx)/2;
    // Digital diagonals follow the sidewalk and TV rows exactly. Guide the
    // up-right diagonal between the two machines on the way out of the hall.
    if(sx&&Math.abs(sx)===Math.abs(sy)){
      if(world.place||world.themed){dx=sx+sy;dy=sy-sx;}
      else if(sy<0&&sx>0&&Math.abs(world.player.x)<1.1&&world.player.y<=0&&world.player.y>=-8)dx=0;
    }
    const len=Math.hypot(dx,dy),strength=Math.min(1,mag);
    if(tour.active&&(modalOpen()||now>=tour.expires||!document.hasFocus()))tour.stop();
    const route=tour.active?tour.walk:walk;
    const sx2=modalOpen()?0:p2x+(keys.has('l')?1:0)-(keys.has('j')?1:0),sy2=modalOpen()?0:p2y+(keys.has('k')?1:0)-(keys.has('i')?1:0);
    if(modalOpen()||(walk.crossing&&(sx2||sy2)))walk.cancel();
    const canPlay=tour.active&&!follower.rejoining&&seasons.covered&&!reducedMotion&&townZoom===null;
    tour.walk.setSnowballFight(snowballs.wander(dt,canPlay?tour.walk:null));
    route.step(len?dx/len*strength:0,len?dy/len*strength:0,dt,takeBus);
    if(ride){requestAnimationFrame(frame);return;}
    const axisY=(world.placeAt(world.player2Area)||world.themed)&&Math.abs(sx2)===Math.abs(sy2)?sy2:sy2/SQ;
    const dx2=(sx2+axisY)/2,dy2=(axisY-sx2)/2,len2=Math.hypot(dx2,dy2),strength2=Math.min(1,Math.hypot(sx2,sy2));
    follower.step(len2?dx2/len2*strength2:0,len2?dy2/len2*strength2:0,dt,{paused:modalOpen(),wander:tour.active,route});
    near=world.nearby();nearTicket=world.nearbyTicket();
    // Passing another machine en route should not replace the featured game.
    if(tour.active&&near?.id!==tour.game)near=null;
    const discovery=!tour.active&&neighborhood.town.discover();
    if(discovery){toast(discovery);lastMapState='';}
    updateRoom();
    if(!world.place)for(const room of world.arcadeFloor.rooms){if(!roomReveals.has(room.id))roomReveals.set(room.id,0);const target=Math.max(world.roomReveal(room),world.roomReveal(room,world.player2)),old=reveal(room.id),t=reducedMotion?1:1-Math.exp(-dt*8),value=Math.abs(target-old)<.002?target:old+(target-old)*t;if(value!==old){roomReveals.set(room.id,value);revealRevision++;}}
    trackCamera(dt);
    ensureGeometry();
    updatePlayer2Marker();
    const p2=world.player2,point2=project(p2.x,p2.y,world.heightAt(p2)),s2=BASE*camera.zoom;
    const secondVisible=world.together&&isVisible(point2[0]-s2*.6,point2[1]-s2*2.1,s2*1.2,s2*2.4,0);
    const animation=neighborhood.tick(dt,time,reducedMotion);
    snowballs.tick(modalOpen()?0:dt,world.area==='street'&&seasons.covered&&!reducedMotion&&
      townZoom===null&&camera.zoom*BASE>=12);
    if(!seasons.covered)winterWalks=null;
    const enabled=live&&live.permissionsCurrent&&display.screenArtwork&&access.connected&&!reducedMotion&&!world.place&&camera.zoom>=.55;
    const reels=previews.update(enabled?world.arcadeFloor.cabinets:[],world.player,near?.id,
      c=>{const [x,y]=project(c.x,c.y,1.5);return reveal(c.roomId)>.5&&isVisible(x-90,y-100,180,200,0);},
      modalOpen()||profileTransition?0:dt,access);
    attract.update();
    // With motion reduced, a waiting pair can be the only reason to
    // repaint the street. Keep the live WALK countdown moving at the curb.
    const traffic=world.area!=='street'?'':reducedMotion?(route.walking?Math.floor(time*10):''):
      Math.floor(time*(seasons.state.weather==='clear'?16:30));
    const player=world.player,state=[shovels.revision,tour.active,reels,traffic,animation,width,height,camera.x.toFixed(2),camera.y.toFixed(2),camera.zoom,player.x,player.y,player.facing,player.moving,secondVisible?[p2.x,p2.y,p2.facing,p2.moving].join(','):'offscreen',near?.id,revealRevision,geometryBuilds,displayRevision,accessRevision].join('|');
    updateCard();
    // Input wins over a decorative transition; never freeze a moving visitor/camera.
    if(profileTransition&&profileTransition.view!==profileView())endProfileTransition();
    const marqueeFrame=Math.floor(marqueeTime*30),animate=animatedMarquees>0&&!modalOpen()&&marqueeFrame!==lastMarqueeFrame;
    const profileFrame=profileTransition?Math.floor(now*.03):-1;
    const repaint=state!==paintedState||animate||!!crossing;
    if(repaint){renderWorld();renderedFrames++;paintedState=state;lastMarqueeFrame=marqueeFrame;
      if(profileTransition){const first=!profileTransition.to;if(profileTransition.to){profileTransition.to.width=0;profileTransition.to.height=0;}profileTransition.to=sceneCopy();if(first)profileTransition.start=performance.now();}}
    if(crossing)drawCrossing();
    if(profileTransition&&(repaint||profileFrame!==lastProfileFrame))drawProfileTransition();
    lastProfileFrame=profileFrame;
    const mapState=[player.x,player.y,world.together?p2.x:null,world.together?p2.y:null,geometryBuilds,revealRevision].join('|');
    if(now-lastMapTime>100&&mapState!==lastMapState){renderMap();lastMapTime=now;lastMapState=mapState;}
    requestAnimationFrame(frame);
  }
  function listen() {
    const movement=new Set(['w','a','s','d','arrowup','arrowdown','arrowleft','arrowright','i','j','k','l']);
    for(const event of ['pointerdown','wheel','blur']){
      addEventListener(event,e=>{
        if(ride&&event!=='blur'){
          e.stopImmediatePropagation();
          if(tour.active)ride.skip=true;
        }
        tour.interrupt(performance.now());
      },{capture:true,passive:true});
    }
    addEventListener('keydown',e=>{
      const now=performance.now();
      if(ride){
        if(tour.active||(ride.order&&movement.has(e.key.toLowerCase()))||e.key==='Escape'||e.key==='Backspace')ride.skip=true;
        tour.interrupt(now);e.preventDefault();e.stopImmediatePropagation();return;
      }
      if((tour.active||now<tour.wakeUntil)&&!movement.has(e.key.toLowerCase())){
        e.preventDefault();
        e.stopImmediatePropagation();
      }
      tour.interrupt(now);
    },true);
    addEventListener('keydown',e=>{const k=e.key.toLowerCase();
      if($('activity-dialog').open){
        const action=({w:'up',s:'down',a:'left',d:'right',arrowup:'up',arrowdown:'down',arrowleft:'left',arrowright:'right',e:'select',enter:'select',' ':'select',escape:'back',backspace:'back'})[k];
        if(action){
          e.preventDefault();
          if(!e.repeat||(world.area!=='florist'&&!['select','back'].includes(action)))activities.input(action);
        }
        return;
      }
      if(activeDialog()?.id==='library-lab'&&k==='tab'){const controls=adminControls(),index=controls.indexOf(document.activeElement);e.preventDefault();controls[(index+(e.shiftKey?-1:1)+controls.length)%controls.length]?.focus();return;}
      if(activeDialog()?.id==='console-dialog'&&(k==='pageup'||k==='pagedown')){e.preventDefault();consoles.move(k==='pageup'?'left':'right');return;}
      if(modalOpen()&&k.startsWith('arrow')){e.preventDefault();moveMenuFocus(k.slice(5));return;}
      if(modalOpen()&&(k==='enter'||k==='e')&&!e.repeat){e.preventDefault();activateMenuControl();return;}
      if(e.target.matches('input,select,textarea')||modalOpen())return;
      if(k==='u'&&!e.repeat&&useShovel(1)){e.preventDefault();return;}
      if((k==='b'||k==='o')&&!e.repeat&&snowAction(k==='b'?0:1)){e.preventDefault();return;}
      if(movement.has(k)){e.preventDefault();keys.add(k);}if((k==='enter'||k==='e')&&!e.repeat&&!e.target.closest('button')){e.preventDefault();inspect();}});
    addEventListener('keyup',e=>keys.delete(e.key.toLowerCase()));addEventListener('blur',()=>{walk.cancel();keys.clear();drag=null;canvas.classList.remove('dragging');});document.addEventListener('visibilitychange',()=>{if(document.hidden){walk.cancel();keys.clear();}});
    canvas.addEventListener('pointerdown',e=>{if(e.button!==0)return;canvas.focus({preventScroll:true});canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,cx:camera.x,cy:camera.y};camera.follow=false;canvas.classList.add('dragging');updateCameraLabel();});
    canvas.addEventListener('pointermove',e=>{if(!drag)return;camera.x=drag.cx-(e.clientX-drag.x)/camera.zoom;camera.y=drag.cy-(e.clientY-drag.y)/camera.zoom;});
    const endDrag=()=>{drag=null;canvas.classList.remove('dragging');};canvas.addEventListener('pointerup',endDrag);canvas.addEventListener('pointercancel',endDrag);
    canvas.addEventListener('wheel',e=>{e.preventDefault();camera.follow=false;zoomTo(camera.zoom*Math.exp(-e.deltaY*.001),{x:e.clientX,y:e.clientY});},{passive:false});
    $('zoom-in').onclick=()=>zoomTo(camera.zoom*1.18);$('zoom-out').onclick=()=>zoomTo(camera.zoom/1.18);$('recenter-button').onclick=()=>{leaveTownMap();camera.zoom=Math.max(.75,camera.zoom);recenter(true);canvas.focus({preventScroll:true});};$('overview-button').onclick=()=>{if(world.houseFloor){houseGuide();return;}overview();canvas.focus({preventScroll:true});};
    $('house-close').onclick=()=>closeModal('house-dialog');
    $('house-dialog').addEventListener('close',()=>{if(!modalOpen())canvas.focus({preventScroll:true});});
    $('place-hint').onclick=inspect;
    $('bus-stay').onclick=()=>closeModal('bus-dialog');
    $('place-hardware').onload=event=>{event.target.hidden=!event.target.naturalWidth;};
    // The close event can arrive after the first movement key of the return trip.
    $('console-dialog').addEventListener('close',()=>{if(!modalOpen())canvas.focus({preventScroll:true});});
    $('inspect-button').onclick=openGame;$('detail-close').onclick=$('detail-back').onclick=()=>closeModal('game-dialog');$('game-dialog').addEventListener('close',()=>{if($('game-dialog').open)return;modalGame=null;consoles.restore();if(!modalOpen())canvas.focus({preventScroll:true});});$('preview-play').onclick=()=>{$('preview-play').textContent='✓ Selected: '+(modalGame.shortName||modalGame.name);$('preview-note').textContent='Selection demonstrated. A connected launcher would start this game.';};
    $('help-close').onclick=$('help-done').onclick=()=>closeModal('help-dialog');
    $('ticket-close').onclick=()=>closeModal('ticket-dialog');$('ticket-open').onclick=openTicket;
    $('ticket-dialog').addEventListener('close',()=>{keys.clear();lastCardState='';if(!modalOpen())canvas.focus({preventScroll:true});});
    document.querySelectorAll('[data-layout]').forEach(button=>button.onclick=()=>changeLayout(button.dataset.layout));
    $('ticket-surprise').onclick=surpriseMe;
    $('lab-toggle').onclick=()=>setAdmin(true);$('lab-close').onclick=$('admin-back').onclick=()=>setAdmin(false);$('ticket-admin').onclick=()=>setAdmin(true);
    document.querySelectorAll('[data-admin-tab]').forEach(button=>button.onclick=()=>setAdminTab(button.dataset.adminTab));
    for(const [key,item] of Object.entries(preferences.definitions)){
      const button=document.createElement('button');button.id='setting-'+key;button.className='setting-button';button.dataset.setting=key;
      const label=document.createElement('span');label.textContent=item.label;button.append(label,document.createElement('strong'));button.onclick=()=>cycleSetting(key);$('display-settings').append(button);
    }
    updateDisplayControls();$('restore-display').onclick=()=>{const previousZoom=display.defaultZoom;preferences.reset();displayChanged(previousZoom);};
    $('add-games').onclick=()=>{const id=$('growth-system').value,genreId=$('growth-genre').value;world.addSamples(id,12,genreId);refreshLibrary();toast('12 sample games added · floor updated for '+layoutNames[world.layoutMode]);overview();};
    $('add-system').onclick=()=>{const genreId=$('growth-genre').value,s=world.addSystem(genreId);refreshLibrary();toast(s.name+' added with '+genreFor(genreId).name+' games · floor updated');overview();};
    $('stress-button').onclick=()=>{world.loadStress(1000);refreshLibrary();overview();toast('1,000 games · '+world.rooms.length+' rooms · '+layoutNames[world.layoutMode]);setAdmin(false);};
    $('reset-button').onclick=()=>{shovels.reset();world.reset();arcadeZoom=display.defaultZoom;currentSystem='arcade';currentGenre='classics';currentGroup='classics';nearTicket=null;currentRoom=null;lastRoomId=null;lastNearId=null;roomReveals.clear();cabinetCache.clear();cabinetLabels.clear();nearbyCabinetLabels.clear();refreshLibrary();camera.zoom=display.defaultZoom;recenter(true);toast('Back on the concourse.');setAdmin(false);};
    addEventListener('resize',resize);
  }
  async function init() {imageLoad('isometric-assets/town/entrance.webp').then(()=>{paintedState='';});resize();refreshLibrary();listen();interiors=ArcadeInteriors.create({ctx,project,world,images,decor:window.ARCADE_DECOR,getZoom:()=>camera.zoom,getViewport:()=>({width,height})});architecture=ArcadeArchitecture.create({ctx,project,world,getZoom:()=>camera.zoom,reveal,colorFor});const paths=[...new Set([...ArcadeBus.assets,...Object.values(cabinetGeometry.sprites.cabinets).map(s=>s.src),(sprites.player||sprites.visitor).src,sprites.player2.src])];await Promise.all(paths.map(imageLoad));if(document.fonts)await document.fonts.ready;ready=true;$('loading').hidden=true;recenter(true);requestAnimationFrame(frame);canvas.focus({preventScroll:true});}
  // Readable diagnostic surface for local and installed acceptance checks.
  window.arcadeDemo={world,camera,project,inverse,shovels,snowballs,visit,overview,recenter,openGame,images,get ready(){return ready;},get state(){return {area:world.area,busStop:world.nearbyBus()?.name||null,block:world.villageBlock?.name||null,touring:tour.active,tourStop:tour.destination,previews:previews.stats(),dailyGame:day.id,townLighting:day.light.mode,...seasons.state,arcadeLevel:world.levels[world.area]?.code||null,houseRoom:world.houseRoom?.name||null,elevation:world.heightAt(world.player),station:world.nearbyStation()?.systemId||null,door:world.nearbyDoor()?.destination||null,layoutMode:world.layoutMode,ticketNearby:nearTicket?.id||null,games:world.games.length,rooms:world.rooms.length,player:{...world.player},player2:{...world.player2},player2Area:world.player2Area,player2Site:world.player2Site,player2Offscreen,player2Mode:follower.mode,availableGames:world.games.filter(g=>g.unlocked!==false).length,access:access&&{...access},nearby:near?.id||null,currentRoom:currentRoom?.id||null,roomReveals:Object.fromEntries(roomReveals),drawnCabinets,occludedCabinets,frameMs,spriteCache:cabinetCache.size,cabinetLabels:cabinetLabels.stats(),nearbyCabinetLabels:nearbyCabinetLabels.stats(),cabinetArtwork:cabinetArtwork.stats(),marquees:cabinetMarquees.stats(),animatedMarquees,marqueeTime,displaySettings:{...display},renderedFrames,geometryBuilds,materialCache:interiors?.getCacheStats?.()};}};
  Object.defineProperty(window.arcadeDemo,'profileMotionActive',{get:()=>!!profileTransition});
  Object.defineProperty(window.arcadeDemo,'busRide',{get:()=>ride&&({from:ride.from.id,to:ride.route.to.id,elapsed:ride.elapsed,transferred:ride.transferred})});
  if(!live){previewDay();setInterval(previewDay,30000);}
  await init();
  if(live){
    updateAccess(live.initial);
    $('admin-library-tab').hidden=true;
    $('game-dialog').addEventListener('toggle',launchControls);
    const originalOpen=window.arcadeDemo.openGame;window.arcadeDemo.openGame=()=>{originalOpen();launchControls();};
    new MutationObserver(()=>{if($('game-dialog').open)launchControls();}).observe($('game-dialog'),{attributes:true,attributeFilter:['open']});
    $('preview-play').onclick=async()=>{if(!access.connected||modalGame?.unlocked!==true)return;$('preview-play').disabled=true;try{await live.launch(modalGame);closeModal('game-dialog');}catch(error){$('preview-note').textContent=error.message;}finally{$('preview-play').disabled=!access.connected||modalGame?.unlocked!==true;}};
    previews.load();
    live.start({world,near:()=>near||(modalGame&&{game:modalGame}),walk,tour,getRide:()=>ride,onTour,onWalk:beginWalk,onDownload:toast,onSettings(settings){const zoom=display.defaultZoom;for(const [key,value] of Object.entries(settings))preferences.set(key,value);displayChanged(zoom,true);},onAccess:updateAccess,onUnavailable(){walk.cancel();if(access.connected)updateAccess({connected:false,locked:true,catalog:{systems:world.systems,games:world.games.map(game=>({...game,unlocked:false}))}});}});
  }
})().catch(error=>{document.getElementById('loading').textContent='Could not connect to the arcade. Please try again.';console.error(error);});
