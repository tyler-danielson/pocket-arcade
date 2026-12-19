'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {Ride,pose,view,STOP}=require('./isometric-bus.js');
const {World}=require('./isometric-world.js');
const {CabinetWalk}=require('./isometric-follow.js');
const {center,stops}=require('./isometric-village.js');
const {village}=require('./isometric-town.js');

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
