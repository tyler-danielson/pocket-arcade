'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {Ride,pose,view,STOP}=require('./isometric-bus.js');
const {World}=require('./isometric-world.js');
const {CabinetWalk,Follower}=require('./isometric-follow.js');
const {center,stops}=require('./isometric-village.js');
const {village}=require('./isometric-town.js');
const traffic=require('./isometric-traffic.js');

function at(stop){
  const w=new World({systems:[{id:'arcade',name:'Arcade'}],
    games:[{id:'one',name:'Test',systemId:'arcade',genreId:'classics',unlocked:true}]},'themed');
  w.area='street';Object.assign(w.player,stop.landing);w.rejoinPlayer2();
  return w;
}

test('passengers board in order only through fully open doors, and climb down on arrival',()=>{
  for(const offset of [0,STOP]){
    const occupied=[0,0];
    for(let i=0;i<STOP*120;i++){
      const {riders,drive,open}=pose(offset+i/120);
      if(open>0)assert.equal(drive,0);
      for(const p of riders)if(p.moving){
        assert.equal(open,1);assert.equal(drive,0);
        if(p.z>.2)occupied[p.index]++;
        if(p.y<1.43)assert.ok(Math.abs(p.x-2.32)<.1);
        assert.equal(p.facing,offset?'sw':'ne');
      }
    }
    assert.ok(occupied.every(n=>n>15));
    const count=t=>pose(offset+t).riders.filter(p=>p.visible).length;
    assert.deepEqual([count(.5),count(offset?2.5:3.04),count(4.5)],offset?[0,1,2]:[2,1,0]);
  }
});

test('bus enters and exits fully off screen at both stops even with narrow and ultrawide views',()=>{
  for(const stop of stops)for(const [w,h] of [[390,850],[1280,720],[5120,1440]]){
    const {scale,distance}=view(stop,w,h);
    for(const t of [0,STOP-.02,STOP,2*STOP-.02]){
      const {drive,fade}=pose(t);
      assert.equal(Math.abs(drive),1);assert.ok(fade>.9);
      assert.ok((distance-5.8)*scale>w/2||(distance/Math.sqrt(3)-7.6)*scale>h*.575);
    }
  }
});

test('change stops exactly once at blackout, including skip before and after transfer',()=>{
  for(const skipAt of [2,8,Infinity]){
    const w=at(center),route=w.busRoutes()[0],ride=new Ride(center,route);
    let transfers=0;
    const move=id=>{transfers++;return w.rideBus(id);};
    for(let frame=0;frame<720;frame++){
      ride.advance(1/60,move,ride.elapsed>=skipAt);
      assert.equal(w.nearbyBus().id,ride.elapsed<STOP?center.id:route.to.id);
    }
    assert.equal(transfers,1);assert.ok(ride.done&&ride.transferred);
    assert.equal(w.nearbyBus().id,route.to.id);
    assert.ok(w.together&&w.canOccupy(w.player2.x,w.player2.y));
  }
  const failed=new Ride(center,at(center).busRoutes()[0]);
  failed.advance(STOP,()=>false);
  assert.ok(failed.done&&!failed.transferred);
});

test('Wander waits for the second visitor and walks on if the shuttle cannot animate',()=>{
  const origin=village.block(4,6).bus,w=at(origin);
  const walk=new CabinetWalk(w,{wander:true}),route=w.busRoutes()[0];
  const dest={...w.player};
  walk.accept({id:'scenic',location:'pizza'},[
    {point:dest,shelter:origin.id,to:route.to.id,pause:3},
    {point:route.to.landing,arrival:true,pause:1.6}
  ]);
  let attempts=0;
  const unavailable=()=>{attempts++;return false;};
  w.rideBus=()=>assert.fail('a missing animation must never cause an instant ride');
  w.player2.x-=6;
  for(let i=0;i<100;i++)walk.step(0,0,.1,unavailable);
  assert.equal(attempts,0);assert.equal(walk.waited,0);
  Object.assign(w.player2,{x:origin.x,y:origin.landing.y});
  for(let i=0;i<29;i++)walk.step(0,0,.1,unavailable);
  assert.equal(attempts,0);
  for(let i=0;i<3;i++)walk.step(0,0,.1,unavailable);
  assert.equal(attempts,1);
  assert.equal(w.nearbyBus(),origin);
  assert.equal(walk.waypoint,null);
  assert.ok(walk.walking);
});

test('taking over a Wander ride stays on the current side of the transfer',()=>{
  for(const arrived of [false,true]){
    const w=at(center),route=w.busRoutes()[0],ride=new Ride(center,route,false,true);
    let moves=0;
    const transfer=id=>{moves++;return w.rideBus(id,{wander:true});};
    while(ride.elapsed<(arrived?STOP+2:2))ride.advance(1/60,transfer);
    ride.advance(1/60,transfer,true);
    assert.ok(ride.done);
    assert.equal(moves,arrived?1:0);
    assert.equal(w.nearbyBus()?.id,arrived?route.to.id:center.id);
  }
});

test('a guided walk waits for the shuttle before resuming from the destination',()=>{
  const origin=village.block(4,6).bus,w=at(origin),walk=new CabinetWalk(w);
  walk.accept({id:'from-stop',game:'one'});
  let ride,starts=0;
  const take=id=>{
    starts++;ride=new Ride(w.nearbyBus(),w.busRoutes().find(r=>r.to.id===id));return true;
  };
  for(let n=0;n<3000&&walk.walking;n++){
    if(ride&&!ride.done)ride.advance(.06,id=>w.rideBus(id));
    else walk.step(0,0,.06,take);
  }
  assert.equal(starts,1);assert.ok(ride.done&&ride.transferred);
  assert.equal(walk.request.status,'arrived');
  assert.equal(w.nearby().id,'one');
});

function mapWalk(w){
  const walk=new CabinetWalk(w),town=require('./isometric-town.js');
  const roads=traffic.mainLines(),grid=require('./isometric-signals.js').sideStreets();
  walk.streets=traffic.streets(roads,grid,village,town.sidewalk,new Map());
  return {walk,roads,grid};
}
test('every scheduled bus route follows connected streets from curb to curb',()=>{
  const rides=village.kioskRides(center);
  assert.equal(rides.length,24);
  for(const [pickup,arrival] of rides){
    const name=pickup.shelter+' to '+pickup.to;
    const path=arrival.roadPath();
    assert.ok(path.length>=2,name);
    assert.equal(path,arrival.roadPath(),'reuse geometry on each update');
    const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
    assert.ok(gap(path[0],pickup.point)<7&&gap(path.at(-1),arrival.point)<7,name);
    if(pickup.shelter==='center'&&pickup.to==='south'){
      assert.ok(path.some(p=>p.x===-7&&p.y===26.35));
      assert.ok(path.some(p=>p.x===-26.25&&p.y===61.49));
      assert.ok(path.every(p=>p.y<38||p.y>48||p.x< -29),'stay off the water');
    }
    const reverse=rides.find(([a])=>a.shelter===pickup.to&&a.to===pickup.shelter);
    if(reverse)assert.deepEqual(path,[...reverse[1].roadPath()].reverse(),name);
  }
  for(const [i,j] of [[4,6],[-3,9],[1,-1],[3,13],[15,101],[-20,-88]]){
    const stop=village.block(i,j).bus;
    for(const [,arrival] of village.kioskRides(stop)){
      const path=arrival.roadPath();
      assert.ok(path.length>=2&&path.length<64);
      assert.ok(Math.hypot(path[0].x-stop.x,path[0].y-stop.y)<5);
    }
  }
});
test('map routes compare the walks to and from the bus, including sidewalk detours',()=>{
  const w=at(center),{walk}=mapWalk(w);
  function plan(location){
    walk.accept({id:'route-'+location,mode:'walk',location});
    for(let n=0;n<1200;n++){
      walk.step(0,0,.05,()=>assert.fail('still planning'));
      if(!walk.search)break;
    }
    assert.ok(!walk.search&&walk.walking);
    return walk.waypoint;
  }
  for(const id of ['home','pizza','clock','court'])assert.equal(plan(id),null,id);
  const park=plan('fields');
  assert.equal(park.shelter,center.id);
  assert.equal(park.to,'south');
  assert.equal(plan('splash').to,'north');
  // Near the park the closest shelter is on the other side of a long
  // road. Boarding at the boardwalk avoids the long walk around it.
  Object.assign(w.player,{x:2.39,y:63.24});w.rejoinPlayer2();
  assert.equal(village.closest(w.player).id,'south');
  const detour=plan('fields');
  assert.equal(detour.shelter,'pier');
  assert.equal(detour.to,'south');
});

test('Walk To leaves the arcade, meets at the shelter, rides once and finishes on foot',()=>{
  const w=at(center),{walk,roads,grid}=mapWalk(w),follower=new Follower(w);
  assert.ok(w.jumpTo('underground:hall'));
  const order={id:'map-fields',mode:'walk',location:'fields'};
  assert.ok(walk.accept(order));
  const request=walk.request,dt=.05;
  let ride=null,wait=0,rides=0,transfers=0,lastWalk=0;
  let stops,progress=0,inTransit=false;
  function board(id){
    assert.equal(w.nearbyBus().id,'center');
    assert.equal(w.nearbyBus(w.player2).id,'center');
    assert.ok(w.together&&w.visitors.every(p=>!p.moving));
    assert.ok(wait>=2.99);
    assert.equal(id,'south');
    ride=new Ride(w.nearbyBus(),w.busRoutes().find(r=>r.to.id===id),false,false,request);
    rides++;
    return true;
  }
  for(let i=0;i<2600&&walk.walking;i++){
    assert.equal(walk.request,request);
    assert.equal(walk.accept(order),false);
    if(ride){
      const route=walk.mapRoute(w.streetChart,ride);
      assert.equal(route.phase,'ride');
      assert.deepEqual(route.bus,{...stops,progress:route.bus.progress});
      assert.ok(route.bus.progress>=progress&&route.bus.progress<=1);
      progress=route.bus.progress;
      if(progress>0&&progress<1)inTransit=true;
      ride.advance(dt,id=>{
        assert.ok(ride.scene.riders.every(p=>!p.visible));
        transfers++;
        return w.rideBus(id,{wander:ride.guided});
      });
      if(ride.done){
        assert.ok(ride.transferred&&walk.waypoint.arrival);
        assert.ok(w.visitors.every(p=>w.nearbyBus(p)?.id==='south'));
        ride=null;
      }
      continue;
    }
    const before={...w.player};
    walk.step(0,0,dt,board);
    if(ride)continue;
    follower.step(0,0,dt,{route:walk});
    if(walk.waypoint?.shelter&&walk.waited>0){
      const route=walk.mapRoute(w.streetChart);
      const goal=w.destination('fields').goal;
      assert.equal(route.phase,'wait');
      assert.equal(route.bus.progress,0);
      assert.ok(route.bus.roads.length>=5);
      assert.ok(route.bus.roads.some(([x,y])=>x===-7&&y===26.35));
      assert.deepEqual(route.after[0],route.bus.to);
      assert.deepEqual(route.after.at(-1),[goal.x,goal.y]);
      stops=route.bus;
      assert.ok(w.together&&w.visitors.every(p=>!p.moving&&w.nearbyBus(p)?.id==='center'));
      wait+=dt;
    }
    if(transfers)lastWalk+=Math.hypot(w.player.x-before.x,w.player.y-before.y);
    for(const r of [...roads,grid])traffic.advance(r,dt,w.visitors);
  }
  assert.equal(rides,1);assert.equal(transfers,1);
  assert.ok(lastWalk>5);
  assert.ok(inTransit);assert.equal(progress,1);
  assert.equal(walk.mapRoute(w.streetChart),undefined);
  assert.equal(request.status,'arrived');
  assert.equal(w.townLocation,'fields');
});

test('map trips keep walking without an animated shuttle, and Jump To bypasses planning',()=>{
  const w=at(center),walk=new CabinetWalk(w),noBus=()=>assert.fail('unexpected ride');
  walk.canRide=()=>false;
  walk.accept({id:'walk',mode:'walk',location:'fields'});
  for(let i=0;i<2400&&walk.walking;i++)walk.step(0,0,.05,noBus);
  assert.equal(walk.request.status,'arrived');
  assert.equal(w.townLocation,'fields');
  w.kioskRides=()=>assert.fail('unexpected bus plan');
  walk.accept({id:'jump',mode:'jump',location:'arcade'});
  walk.step(0,0,.05,noBus);
  assert.equal(walk.request.status,'arrived');assert.equal(w.area,'arcade');
});

test('stopping an automated kiosk ride never transfers the visitors a second time',()=>{
  for(const arrived of [false,true]){
    const w=at(center),ride=new Ride(center,w.busRoutes()[0],false,false,{id:'map'});
    let transfers=0;
    const move=id=>{transfers++;return w.rideBus(id,{wander:true});};
    while(ride.elapsed<(arrived?STOP+1:1))ride.advance(.05,move);
    ride.advance(.05,move,true);
    assert.ok(ride.done);assert.equal(transfers,arrived?1:0);
    assert.equal(w.nearbyBus().id,arrived?ride.route.to.id:center.id);
  }
});
