'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { World } = require('./isometric-world.js');
const { CabinetTour, CabinetWalk, Follower } = require('./isometric-follow.js');
const {Ride}=require('./isometric-bus.js');

function arcade() {
  const systems = [{id:'arcade',name:'Arcade'}];
  const games = ['classics','racing','action','sports','adventure','simulation'].map((genreId,i) =>
    ({genreId, id:'g'+i, systemId:'arcade', name:'Game '+i, unlocked:i%2===0}));
  return new World({systems, games}, 'themed');
}

test('wander the whole town between cabinet visits, using real doors and stairs with P2 following', () => {
  const world = arcade(), tour = new CabinetTour(world), follower = new Follower(world);
  const games = [], places = [], areas = new Set(), street = new Set();
  const destinations = world.townPlan.locations.filter(p=>p.id!=='arcade');
  let arrived = null, pause = 0, townCount = 0;
  const shelters=new Set(),scenic=new Set(),rides=[];
  let ride=null;
  world.jumpTo=()=>assert.fail('Wander never jumps to a destination');
  function board(id){
    const leg=tour.walk.waypoint;
    assert.equal(world.nearbyBus()?.id,leg.shelter);
    assert.equal(world.nearbyBus(world.player2)?.id,leg.shelter);
    assert.ok(world.together&&!world.player.moving&&!world.player2.moving);
    assert.ok(tour.walk.waited>=3);
    const route=world.busRoutes().find(r=>r.to.id===id);
    ride=new Ride(world.nearbyBus(),route,false,true);
    rides.push(id);
    return true;
  }
  const cycles=Math.ceil(destinations.length/3);
  for (let i=0; i<180000 && games.length<cycles; i++) {
    const now = i * 1000 / 24;
    if (i%6 === 0 && tour.update(120,true,now)) {
      if (arrived !== null) assert.ok(now-arrived >= pause);
      arrived = null;
    }
    assert.ok(tour.active);
    if(ride){
      ride.advance(1/24,id=>{
        assert.ok(ride.scene.fade>.75&&ride.scene.riders.every(p=>!p.visible));
        return world.rideBus(id,{wander:true});
      });
      if(ride.done){
        assert.ok(ride.transferred&&tour.walk.waypoint.arrival);
        assert.equal(world.nearbyBus()?.id,ride.stop.id);
        assert.equal(world.nearbyBus(world.player2)?.id,ride.stop.id);
        ride=null;
      }
      continue;
    }
    const before = world.area, {x,y} = world.player;
    const via=tour.walk.waypoint;
    const before2=world.player2Area,p2={...world.player2};
    tour.walk.step(0,0,1/24,board);
    follower.step(0,0,1/24,{wander:true});
    if(before===world.area)assert.ok(Math.hypot(world.player.x-x,world.player.y-y)<=.082,'P1 strolls');
    else assert.ok(world.arrivalDoor&&world.nearbyDoor(),'P1 enters at the threshold');
    if(before2===world.player2Area)assert.ok(Math.hypot(world.player2.x-p2.x,world.player2.y-p2.y)<=.111,'P2 strolls');
    else assert.ok(world.nearbyDoor(world.player2),'P2 walks through a door');
    if(tour.walk.waited>0&&world.villageBlock){
      assert.ok(tour.destination.location&&!tour.game);
      if(via.shelter){
        assert.equal(world.nearbyBus()?.id,via.shelter);
        shelters.add(via);
      }else{
        assert.equal(world.villageBlock.name,via.name);
        scenic.add(via);
      }
    }
    if (world.area==='street') street.add(Math.round(world.player.y));
    const near = world.nearby();
    assert.notEqual(tour.walk.request.status, 'failed', 'reaches '+JSON.stringify(tour.destination));
    if (tour.walk.walking || arrived !== null) continue;
    arrived = now;
    if (tour.game) {
      assert.equal(townCount,3);
      townCount=0;
      assert.equal(near?.id, tour.destination);
      games.push(tour.game);
      areas.add(world.area);
      pause=12000;
    } else {
      assert.equal(world.townLocation,tour.destination.location);
      places.push(world.townLocation);
      townCount++;
      pause=world.area==='street'?4500:6000;
    }
  }
  assert.ok(street.size>37);
  assert.ok(shelters.size>=2);
  assert.equal(shelters.size,rides.length);
  assert.deepEqual(rides.slice(0,2),['north','south']);
  assert.equal(scenic.size,shelters.size*2);
  assert.deepEqual(new Set(places.slice(0,destinations.length)),new Set(destinations.map(d=>d.id)));
  assert.equal(games.length,cycles);
  assert.equal(new Set(games.slice(0,6)).size,6);
  assert.notEqual(games[5],games[6]);
  assert.equal(areas.size,3);
  assert.equal(world.games.filter(g => g.unlocked).length,3);
});

test('Wander keeps the same road bends through the chart switch and clears the ride on takeover',()=>{
  const world=arcade(),tour=new CabinetTour(world);
  world.jumpTo('eastpier');
  const legs=world.villageTour(world.player,null,1.5,'south').slice(-2);
  Object.assign(world.player,legs[0].point);world.rejoinPlayer2();
  const walk=tour.walk;
  walk.accept({id:'town:fields',location:'fields'},legs);
  let ride;
  const board=id=>{
    ride=new Ride(world.nearbyBus(),world.busRoutes().find(r=>r.to.id===id),false,true);
    return true;
  };
  const report=()=>walk.mapRoute(world.streetChart,ride);
  function roads(r){
    const [x,y]=r.origin||[0,0];
    return r.bus.roads.map(([a,b])=>[Math.round(100*(a+x)),Math.round(100*(b+y))]);
  }
  const first=report();
  assert.ok(first.origin&&first.bus.roads.length>2);
  assert.equal(first.bus.fromName,world.nearbyBus().name);
  for(let i=0;i<60&&!ride;i++){
    walk.step(0,0,.1,board);
    const r=report();
    if(!ride)assert.equal(r.phase,'wait');
  }
  assert.ok(ride?.wander);
  let progress=0,mid=false;
  while(!ride.done){
    const r=report();
    assert.equal(r.phase,'ride');
    assert.equal(!!r.origin,!ride.transferred);
    assert.deepEqual(roads(r),roads(first));
    assert.ok(r.after.length>1&&r.bus.progress>=progress);
    progress=r.bus.progress;
    if(progress>0&&progress<1)mid=true;
    ride.advance(.1,id=>world.rideBus(id,{wander:true}));
  }
  assert.ok(mid&&ride.transferred);
  ride=null;
  assert.equal(report().phase,'arrive');
  assert.equal(report().bus,undefined);
  for(let i=0;i<30;i++)walk.step(0,0,.1,board);
  assert.equal(report().phase,'walk');
  tour.interrupt(500);
  assert.equal(report(),undefined);
});

test('marquee gets the route during a walk and the game only on a completed cabinet stop', async () => {
  const fs=require('node:fs'),vm=require('node:vm');
  const world=arcade(),tour=new CabinetTour(world),walk=new CabinetWalk(world);
  let send,report;
  const api=vm.runInNewContext(fs.readFileSync(require.resolve('./isometric-live.js'),'utf8')+'\nwindow.ArcadeLive',{
    window:{},location:{protocol:'http:',port:'8100'},document:{hasFocus:()=>true},AbortSignal,
    setInterval(fn,ms){if(ms===250)send=fn;},
    async fetch(path,options){
      if(path==='/api/state')report=JSON.parse(options.body);
      return {ok:true,json:async()=>({ok:true,signature:'session',settings:{}})};
    }
  });
  const live=await api.connect();
  live.start({world,walk,tour,near:()=>world.nearby(),onTour(){}});
  tour.walk.accept({id:'first',game:'g0'});
  const cabinet=tour.walk.cabinet;
  world.area=cabinet.level;
  Object.assign(world.player,cabinet.interact);
  assert.equal(world.nearby().id,cabinet.id);
  await send();
  assert.equal(report.tour,cabinet.id);
  assert.equal(report.tourRoute.phase,'walk');
  assert.equal(report.route,undefined);
  assert.equal(report.walk,null);
  assert.equal(report.nearby,null,'proximity alone cannot reveal the artwork');
  tour.walk.step(0,0,.04);
  await send();
  assert.equal(report.nearby,cabinet.id);
  assert.equal(report.tourRoute,undefined);
  tour.walk.accept({id:'next',game:'g1'});
  await send();
  assert.equal(report.tour,'g1');
  assert.equal(report.nearby,null,'leave the previous cabinet immediately');
  tour.walk.accept({id:'place',location:'bridge'});
  await send();
  assert.equal(report.tour.location,'bridge');
  assert.equal(report.tourRoute.phase,'walk');
  assert.equal(report.nearby,null);
  tour.stop();
  await send();
  assert.equal(report.tour,null);
  assert.equal(report.tourRoute,undefined);
  assert.equal(report.nearby,cabinet.id,'manual browsing still uses normal proximity');
});

test('public town routes survive limited and empty profiles, cabinets honor permissions', () => {
  for (const count of [0,1,3]) {
    const world=arcade(),tour=new CabinetTour(world);
    world.games.forEach((game,i)=>game.unlocked=i<count);
    for (let i=0; i<16; i++) {
      assert.ok(tour.update(120,false,i*1000));
      if (!count || (i+1)%4) assert.ok(tour.destination.location);
      else assert.equal(tour.walk.cabinet.game.unlocked,true);
      tour.walk.request.status='arrived';
      tour.arrivedAt=-12000;
    }
    tour.update(0,true,16000);
    assert.equal(tour.active,false);
    const manual=new CabinetWalk(world);
    manual.accept({id:'manual', game:'g1'});
    tour.interrupt(16001);
    assert.equal(manual.walking,true);
  }
});

test('configured mix repeats in order and keeps cabinet visits within the profile', () => {
  for (const [route,pattern] of [['1:0','T'],['0:1','C'],['1:1','TC'],['5:1','TTTTTC'],['1:3','TCCC']]) {
    const world=arcade(), tour=new CabinetTour(world);
    for (const [i,kind] of Array.from(pattern.repeat(3)).entries()) {
      assert.ok(tour.update(30,false,i*20000,{tour_route:route}));
      assert.equal(tour.game?'C':'T',kind);
      if (tour.game) assert.equal(tour.walk.cabinet.game.unlocked,true);
      tour.walk.request.status='arrived';
      tour.arrivedAt=i*20000;
    }
  }
  const world=arcade(), tour=new CabinetTour(world);
  world.games.forEach(game=>game.unlocked=false);
  tour.update(30,false,0,{tour_route:'0:1'});
  assert.equal(tour.active,false);
});

test('configured pauses count from arrival and a new mix starts after the current visit', () => {
  const world=arcade(), tour=new CabinetTour(world);
  const settings={tour_route:'2:1',sight_ms:3000,shop_ms:8000,cabinet_ms:15000};
  let now=0;
  assert.ok(tour.update(30,true,now,settings));
  for(const [i,ms] of [3000,8000,15000].entries()){
    assert.equal(!!tour.game,i===2);
    const destination=tour.destination;
    now+=18000;
    if (!tour.game) world.area=tour.walk.location.area;
    assert.equal(world.area==='street',i===0);
    tour.walk.request.status='arrived';
    tour.update(30,true,now,settings);
    if (tour.game) settings.tour_route='1:0';
    tour.update(30,true,now+ms-1,settings);
    assert.deepEqual(tour.destination,destination);
    now+=ms;
    assert.ok(tour.update(30,true,now,settings));
    assert.notDeepEqual(tour.destination,destination);
  }
  assert.ok(tour.destination.location);
});

test('a long walk keeps its destination past 90 seconds and never takes a return bus',()=>{
  const world=arcade(),tour=new CabinetTour(world);
  const {village}=require('./isometric-town.js');
  world.area='street';
  Object.assign(world.player,village.block(16,6).bus.landing);
  world.rejoinPlayer2();
  world.rideBus=world.jumpTo=()=>assert.fail('unexpected fast travel');
  assert.ok(tour.walk.accept({id:'walk-home',location:'home'}));
  const request=tour.walk.request;
  assert.equal(tour.walk.waypoint,null);
  let elapsed=0;
  while(tour.walk.walking&&elapsed<600000){
    tour.update(60,true,elapsed);
    assert.equal(tour.walk.request,request);
    const {x,y}=world.player,area=world.area;
    tour.walk.step(0,0,.1);
    if(area===world.area)assert.ok(Math.hypot(world.player.x-x,world.player.y-y)<.196);
    elapsed+=100;
  }
  assert.ok(elapsed>180000);
  assert.equal(request.status,'arrived');
  assert.equal(world.area,'home');
});

test('house visits rotate through actual rooms on each floor and keep the companion destination',()=>{
  const world=arcade(),tour=new CabinetTour(world),follower=new Follower(world);
  const visited=new Set();
  const rooms=Object.values(world.home.floors).flatMap(f=>f.rooms.map(r=>f.id+':'+r.id));
  for(const id of rooms){
    tour.places=[world.townPlan.locations.find(p=>p.id==='home')];
    tour.untilVillage=3;
    const stop=tour.nextPlace();
    assert.ok(tour.walk.accept(stop));
    assert.deepEqual(tour.destination,{location:'home'});
    for(let i=0;i<1600&&tour.walk.walking;i++){
      tour.walk.step(0,0,.1);
      follower.step(0,0,.1,{wander:true});
    }
    assert.equal(tour.walk.request.status,'arrived');
    visited.add(world.currentRoomId);
    assert.ok(tour.walk.accept({id:'leave',location:'pizza'}));
    for(let i=0;i<1600&&tour.walk.walking;i++){
      tour.walk.step(0,0,.1);
      follower.step(0,0,.1,{wander:true});
    }
    assert.equal(tour.walk.request.status,'arrived');
  }
  assert.deepEqual(visited,new Set(rooms));
});

test('failed routes skip the destination, back off and respect layout changes', () => {
  const world=arcade(),tour=new CabinetTour(world);
  for (let i=0;i<3;i++) {
    assert.ok(tour.update(120,true,i*250));
    tour.walk.request.status='failed';
  }
  tour.update(120,true,750);
  tour.update(120,true,1000);
  assert.equal(tour.destination,null);
  assert.ok(tour.update(120,true,15750));
  world.setLayoutMode('all');
  tour.update(120,true,16000);
  assert.equal(tour.active,false);
});

function controls(live=null,holding=()=>true) {
  const fs=require('node:fs'), vm=require('node:vm');
  const source=fs.readFileSync(require.resolve('./isometric-prototype.js'), 'utf8');
  const actual=source.slice(source.indexOf('function snowAction(i)'),source.indexOf('function buildSnowman(i)'))+
    source.slice(source.indexOf('function gamepadInput()'),source.indexOf('function frame(now)'));
  const pads=[0,1].map(()=>({axes:[0,0,.98],buttons:Array.from({length:20},()=>({pressed:false}))}));
  const tour=new CabinetTour(arcade()), actions=[];
  const read=vm.runInNewContext(actual+'\ngamepadInput', {
    live,ArcadePlayers:require('./isometric-players.js'),navigator:{getGamepads:()=>pads},
    modalOpen:()=>false,keys:new Set(),tour,performance:{now:()=>451},
    padPressed:false,shovelButton:false,secondBack:false,useShovel:i=>actions.push('shovel '+i),
    buildSnowman:i=>{actions.push('build '+i);return false;},
    world:tour.world,ride:null,townZoom:null,seasons:{covered:true},shovels:{held:holding},
    snowballs:{toss:i=>{actions.push('throw '+i);return true;}},paintedState:'',lastCardState:'',
    padMenuDirection:'', $:()=>({open:false}),inspect:()=>actions.push('select'),
    walk:{cancel:()=>actions.push('cancel')},activeDialog:()=>null,leaveTownMap:()=>actions.push('back')
  });
  return {tour,read,pads,actions};
}

test('taking over at a village shelter stops the stroll in place without opening the menu',()=>{
  for(const input of ['p1','p2','backend']){
    const {tour,read,pads,actions}=controls(),world=tour.world;
    const {village}=require('./isometric-town.js');
    world.area='street';
    Object.assign(world.player,village.block(-28001,419).bus.landing);
    world.rejoinPlayer2();
    const follower=new Follower(world),settings={tour_route:'1:0',sight_ms:1400};
    const looks=new Map();
    let now=0;
    for(;now<75000;now+=100){
      if(now%300===0)tour.update(60,true,now,settings);
      const leg=tour.walk.waypoint;
      assert.ok(leg&&!tour.game);
      if(leg.shelter&&tour.walk.waited>1)break;
      tour.walk.step(0,0,.1);
      follower.step(0,0,.1);
      if(!leg.shelter&&tour.walk.waited>0)looks.set(leg,tour.walk.waited);
    }
    assert.ok(now<75000);
    assert.equal(looks.size,2);
    for(const duration of looks.values())assert.ok(duration>=1.4);
    const positions=()=>[world.player.x,world.player.y,world.player2.x,world.player2.y];
    const before=positions(),stop=world.nearbyBus().id;
    if(input==='backend')tour.update(0,true,now);
    else{
      pads[input==='p1'?0:1].buttons[0].pressed=true;
      read();read();
    }
    assert.ok(!tour.active&&!tour.walk.waypoint);
    for(let i=0;i<60;i++)tour.walk.step(0,0,.1);
    assert.equal(world.nearbyBus().id,stop);
    assert.deepEqual(positions(),before);
    assert.deepEqual(actions,[]);
  }
});

test('a held second-player action toggles the shovel just once per press',()=>{
  const {read,pads,actions}=controls();
  pads[1].buttons[0].pressed=true;
  read();read();
  assert.deepEqual(actions,['shovel 1']);
  pads[1].buttons[0].pressed=false;
  read();
  pads[1].buttons[0].pressed=true;
  read();read();
  assert.deepEqual(actions,['shovel 1','shovel 1']);
});

test('either stick takes over immediately while noise and stale replies are ignored', () => {
  for (const station of [0,1]) {
    const {tour,read,pads}=controls();
    tour.update(120,true,0);
    read();
    assert.ok(tour.active,'unused third-axis chatter leaves the tour running');
    pads[station].axes[0]=1;
    assert.equal(read()[station*2],1,'movement is delivered on the same frame');
    assert.equal(tour.active,false);
    tour.update(120,true,120450);
    assert.equal(tour.active,false);
    assert.ok(tour.update(120,true,120451));
  }
});

test('all buttons on either pad wake without selecting, including when held', () => {
  for (const station of [0,1]) {
    for (let b=0;b<20;b++) {
      const {tour,read,pads,actions}=controls();
      tour.update(120,true,0,{tour_route:b%2?'0:1':'3:1'});
      assert.ok(tour.active);
      pads[station].buttons[b].pressed=true;
      read();read();
      assert.equal(tour.active,false,'station '+station+' button '+b);
      assert.deepEqual(actions,[]);
      tour.update(120,true,500);
      assert.equal(tour.active,false);
      pads[station].buttons[b].pressed=false;
      read();
      pads[0].buttons[0].pressed=true;
      read();
      assert.deepEqual(actions,['select']);
    }
  }
});

test('a controller event seen by the PC before the gamepad frame is still wake-only', () => {
  const {tour,read,pads,actions}=controls();
  tour.update(120,true,0);
  tour.update(0,true,400);
  pads[0].buttons[0].pressed=true;
  read();read();
  assert.deepEqual(actions,[]);
});

test('the daily cabinet uses the scheduled slots and leaves the other games shuffled', () => {
  const settings={daily_game:'g1',daily_every:3,tour_route:'1:1'};
  const world=arcade(), tour=new CabinetTour(world);
  const order=[];
  for(let i=0;i<16;i++){
    assert.ok(tour.update(30,true,i*20000,settings));
    if(i%2)order.push(tour.game);
    else assert.ok(tour.destination.location);
    tour.walk.request.status='arrived';
    tour.arrivedAt=i*20000;
  }
  assert.deepEqual(order.map(g=>g==='g1'),[true,false,false,true,false,false,true,false]);
  assert.equal(new Set(order).size,6);
  tour.stop();
  for(let i=0;i<12;i++){
    assert.notEqual(tour.nextCabinet(false,settings).game,'g1');
    assert.ok(tour.nextStop({...settings,tour_route:'1:0'},false).location);
  }
  for(const game of world.games)game.unlocked=game.id==='g1';
  tour.stop();
  assert.equal(tour.nextCabinet(false,settings).game,'g1');
  assert.equal(tour.nextCabinet(false,settings).game,'g1');
  for(const game of world.games)game.unlocked=['g1','g2'].includes(game.id);
  tour.stop();
  assert.deepEqual(Array.from({length:6},()=>tour.nextCabinet(false,settings).game),
    ['g1','g2','g1','g2','g1','g2']);
});

test('Sunset overnight reconnect: ignore stuck js0 down and preserve both physical stations',()=>{
  const players=require('./isometric-players.js');
  let physical=[null,null];
  const {tour,pads,read,actions}=controls({readControls:()=>players.readPads(physical)});
  const world=tour.world;
  world.area='underground';world.arcadeSite='arcade-sunset';
  Object.assign(world.player,{x:7.813,y:7.792}); Object.assign(world.player2,{x:7.487,y:6.49});
  pads[0].axes[1]=1; // js0 stayed full down while evdev reported neutral on both sticks.
  assert.ok(tour.update(120,true,0));
  assert.deepEqual([...read()],[0,0,0,0],'phantom down must not take over');
  assert.ok(tour.active);
  for(let i=0;i<120;i++)tour.walk.step(0,0,1/60);
  assert.ok(Math.hypot(world.player.x-7.813,world.player.y-7.792)>1,'walk out of the corner');
  pads[1].axes[0]=-1; // the physical P1 encoder came back as js1
  physical=[pads[1],null];
  assert.deepEqual([...read()],[-1,0,0,0]);
  assert.equal(tour.active,false);
  physical=[null,{axes:[1,0],buttons:[]}];
  assert.deepEqual([...read()],[0,0,1,0]);
  assert.deepEqual(actions,[]);
});

test('simultaneous Back presses throw or build once according to each player’s shovel',()=>{
  for(const builder of [0,1]){
    const {tour,pads,read,actions}=controls(null,i=>i===builder);
    tour.world.area='street';
    for(const pad of pads)pad.buttons[1].pressed=true;
    read();read();read();
    assert.deepEqual(actions.filter(x=>/^(throw|build)/.test(x)).sort(),['build '+builder,'throw '+(1-builder)]);
  }
});

test('both players get one build action per Back press, including a held button',()=>{
  const {pads,read,actions}=controls();
  for(const pad of pads)pad.buttons[1].pressed=true;
  read();read();read();
  assert.deepEqual(actions.filter(x=>x.startsWith('build')),['build 1','build 0']);
  for(const pad of pads)pad.buttons[1].pressed=false;
  read();pads[1].buttons[1].pressed=true;read();
  assert.equal(actions.at(-1),'build 1');
});

test('a disconnected or stalled physical feed cannot leave a stick or button held',()=>{
  const events={};let t=0;
  const read=require('./isometric-players.js').cabinetInput(events,()=>t);
  const send=pads=>events.onmessage({data:JSON.stringify(pads)});
  send([[0,1,1],[-1,0,2]]);
  assert.equal(read().primary.y,1);
  assert.ok(read().primary.action&&read().secondary.back);
  assert.equal(read().secondary.x,-1);
  events.onerror();
  assert.equal(read().primary.y,0);
  assert.equal(read().primary.action,false);
  send([null,[1,0,1024]]);
  assert.equal(read().primary.connected,false);
  assert.ok(read().secondary.anyButton);
  t=1500;
  assert.equal(read().secondary.x,0);
  assert.equal(read().secondary.anyButton,false);
});
