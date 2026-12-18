'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {Follower,CabinetWalk}=require('./isometric-follow.js');
const {themes}=require('./isometric-levels.js');
function create(){
  const names=['Pong','Puzzle Bobble','Mario Kart 8 Deluxe','nbajam','Street Fighter III','Super Meat Boy'];
  const games=names.flatMap((name,i)=>Array.from({length:6+i%4},(_,j)=>({id:i+'-'+j,name,genreId:'classics',systemId:'mame',unlocked:false})));
  return new World({systems:[{id:'mame',name:'MAME'}],games},'themed');
}
function travel(w,order){
  const walk=new CabinetWalk(w),p2=new Follower(w),visited=new Set();
  assert.ok(walk.accept({id:'trip',...order}));
  for(let i=0;i<4200&&walk.walking;i++){
    visited.add(w.area);
    walk.step(0,0,1/24);p2.step(0,0,1/24);
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y),w.area+' '+JSON.stringify(p));
  }
  assert.equal(walk.request.status,'arrived',JSON.stringify([order,w.area,w.player]));
  return [...visited];
}
test('all 3 arcade floors have real entrances, solid rails and reversible stair elevation',()=>{
  const w=create();
  assert.equal(w.cabinets.length,w.games.length);assert.equal(new Set(w.cabinets.map(c=>c.id)).size,w.games.length);
  assert.deepEqual(w.rooms.map(r=>r.theme),themes.map(t=>t.id));
  for(const f of Object.values(w.levels)){
    assert.equal(f.rooms.length,2);
    w.area=f.id;assert.equal(w.hall,f.hall);
    for(const d of f.stairs){
      assert.equal(d.steps,6);
      assert.ok(Math.abs(d.run-2.88)<1e-6);
      const y=d.y+d.run/2*d.side;
      assert.ok(!w.canOccupy(d.x+1.2,y));
      assert.ok(!w.canOccupy(d.x,d.y-.2*d.side));
      assert.equal(w.heightAt({x:d.x,y:d.y+(d.run+.02)*d.side}),0);
      for(let i=0;i<d.steps;i++){
        const p={x:d.x,y:d.y+(d.steps-i-.5)*.48*d.side};
        assert.ok(w.canOccupy(p.x,p.y));
        assert.ok(Math.abs(w.heightAt(p)-.24*(i+.5)*(d.up?1:-1))<1e-6);
      }
      Object.assign(w.player,{x:d.x,y});
      w.step(0,0,.04);
      assert.ok(Math.abs(w.heightAt(w.player)-.72*(d.up?1:-1))<1e-6);
      for(let j=0;j<20;j++)w.step(0,d.side,.04);
      assert.equal(w.heightAt(w.player),0);
      for(let j=0;j<80;j++)w.step(0,-d.side,.04);
      assert.equal(w.area,d.destination);assert.equal(w.heightAt(w.player),0);
      assert.ok(w.canOccupy(w.player2.x,w.player2.y));w.area=f.id;
    }
  }
});
test('the companion can reach every cabinet across levels and return to the town without a launch',()=>{
  const w=create();w.jumpTo('home');w.area='upper';w.rejoinPlayer2();
  for(const c of w.cabinets){
    travel(w,{game:c.id});
    assert.equal(w.area,c.level);assert.equal(w.nearby(),c);assert.equal(c.game.unlocked,false);
  }
  assert.deepEqual(travel(w,{location:'pizza',mode:'walk'}),['underground','arcade','street','pizza']);
});
test('each place on the map accepts both forms of travel from the arcade and has safe arrival space',()=>{
  const w=create();assert.equal(w.townPlan.locations.length,43);
  assert.equal(w.townPlan.blocks.filter(o=>o.id==='road').length,4);
  for(const {id} of w.townPlan.locations){
    w.teleportToHall();travel(w,{location:id,mode:'walk'});assert.equal(w.townLocation,id);
    w.teleportToHall();travel(w,{location:id,mode:'jump'});assert.equal(w.townLocation,id);
    assert.equal(w.nearby(),null);
  }
});
test('all six arcades share cabinets on every floor and keep their own street exits',()=>{
  const w=create(),{levels,cabinets,floorPlans}=w;
  const sites=w.townPlan.locations.filter(o=>w.destination(o.id).area==='arcade');
  assert.equal(sites.length,6);
  for(const {id,entry} of sites){
    assert.ok(w.jumpTo('bridge'));
    Object.assign(w.player,{x:entry.x,y:entry.y+2.4});
    w.rejoinPlayer2();
    for(const f of Object.values(levels)){
      const cab=f.cabinets[0];
      travel(w,{game:cab.id});
      assert.equal(w.townLocation,id);
      assert.equal(w.nearby().id,cab.id);
      assert.equal(w.arcadeFloor,f);
      assert.equal(w.cabinets,cabinets);
      assert.equal(w.floorPlans,floorPlans);
    }
    travel(w,{roomId:'sky:hall',mode:'jump'});
    assert.equal(w.townLocation,id);
    travel(w,{roomId:'arcade:hall',mode:'walk'});
    Object.assign(w.player,w.doors.find(d=>d.destination==='street').interact);
    assert.ok(w.useDoor());
    assert.equal(w.area,'street');
    assert.equal(w.player.x,entry.x);assert.equal(w.player.y,entry.y+2.18);
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
  }
});

test('a named branch takes priority over nearby doors even from a different arcade floor',()=>{
  const w=create();
  assert.ok(w.jumpTo('arcade-ocean'));
  assert.ok(w.jumpTo('underground:hall'));
  const route=travel(w,{location:'arcade-gold',mode:'walk'});
  assert.ok(route.includes('street'));
  assert.equal(w.townLocation,'arcade-gold');
  assert.ok(travel(w,{location:'arcade',mode:'walk'}).includes('street'));
  assert.equal(w.townLocation,'arcade');
  assert.ok(w.jumpTo('ecc'));
  travel(w,{roomId:'sky:hall',mode:'jump'});
  assert.equal(w.townLocation,'arcade-ocean');
  w.reset();assert.equal(w.townLocation,'arcade');
});

test('an unrecognized place fails closed and manual input cancels a jump before movement',()=>{
  const w=create(),walk=new CabinetWalk(w);
  assert.equal(walk.accept({id:'bad',mode:'jump',location:'invalid'}),false);
  assert.ok(walk.accept({id:'valid',mode:'jump',location:'market'}));
  walk.step(1,0,.04);assert.equal(w.area,'arcade');assert.equal(walk.request.status,'cancelled');
});
test('kiosk floor plans match room boundaries, flights, televisions and cabinets',()=>{
  const w=create();
  assert.equal(w.floorPlans.length,6);
  for(const plan of w.floorPlans){
    const f=w.levels[plan.area]||w.home.floors[plan.area];
    assert.equal(plan.rooms.length,f.rooms.length+2);
    assert.equal(plan.fixtures.filter(i=>i.kind==='door').length,f.rooms.length);
    assert.equal(plan.fixtures.filter(i=>['cabinet','tv'].includes(i.kind)).length,(f.cabinets||f.stations).length);
    assert.deepEqual(plan.stairs.map(d=>[d.x+d.w/2,d.y,d.h,d.steps,d.up,d.code]),
      f.stairs.map(d=>[d.x,Math.min(d.start,d.y),d.run,d.steps,d.up,d.code]));
    for(const r of plan.rooms){
      const {goal}=w.roomDestination(r.id);
      assert.ok(goal.x>r.x&&goal.x<r.x+r.w&&goal.y>r.y&&goal.y<r.y+r.h);
    }
  }
});
test('both players can walk or jump to every room and hall across buildings',()=>{
  const w=create();
  for(const f of w.floorPlans)for(const r of f.rooms){
    for(const mode of ['walk','jump']){
      w.jumpTo(f.building==='arcade'?'upper:study-0':'underground:themed-power');
      const path=travel(w,{roomId:r.id,mode});
      if(mode==='walk')assert.ok(path.includes('street')&&path.includes(f.area));
      assert.equal(w.currentRoomId,r.id);assert.equal(w.nearby(),null);
      assert.equal(w.heightAt(w.player),0);
    }
  }
});
test('all stair flights are in connected side halls outside the main rooms',()=>{
  const w=create();
  for(const f of [...Object.values(w.levels),...Object.values(w.home.floors)]){
    w.area=f.id;
    const wing=f.stairHall;
    const plan=w.floorPlans.find(p=>p.area===f.id);
    assert.equal(w.roomDestination(f.id+':stairs').goal.x,wing.cx);
    for(const r of plan.rooms.filter(r=>!r.id.endsWith(':stairs'))){
      assert.ok(wing.x>=r.x+r.w||wing.y>=r.y+r.h||wing.x+wing.w<=r.x||wing.y+wing.h<=r.y);
    }
    for(const s of plan.stairs){
      assert.ok(s.x>wing.x&&s.y>wing.y&&s.x+s.w<wing.x+wing.w&&s.y+s.h<wing.y+wing.h);
    }
    const x=f.passage.x+f.passage.w/2;
    if(w.houseFloor){
      assert.ok(!w.canOccupy(0,1));assert.ok(!w.canOccupy(wing.cx,.7));
      assert.ok(!w.canOccupy(wing.x,wing.cy-2));
      for(let y=-5.25;y<=wing.cy;y+=.05)assert.ok(w.canOccupy(x,y));
    }else{
      assert.ok(!w.canOccupy(x,2));assert.ok(!w.canOccupy(wing.x,wing.cy+2));
      for(let i=0;i<x;i+=.05)assert.ok(w.canOccupy(i,0));
    }
    for(let i=x;i<wing.cx;i+=.05)assert.ok(w.canOccupy(i,wing.cy));
    assert.ok(w.jumpTo(f.id+':stairs'));
    assert.equal(w.currentRoomId,f.id+':stairs');assert.equal(w.houseRoom,null);
    assert.equal(w.nearbyDoor(),null);assert.equal(w.nearbyStation(),null);
  }
});
test('old room selections expire on a layout change and the stick overrides room travel',()=>{
  const w=create(),walk=new CabinetWalk(w),roomId='sky:themed-race';
  assert.equal(walk.accept({id:'bad',roomId:'sky:not-a-room',mode:'walk'}),false);
  assert.ok(walk.accept({id:'first',roomId,mode:'jump'}));
  walk.step(1,0,1/24);assert.equal(walk.request.status,'cancelled');
  assert.ok(walk.accept({id:'second',roomId,mode:'walk'}));
  w.setLayoutMode('system');walk.step(0,0,1/24);
  assert.equal(walk.request.status,'cancelled');assert.equal(w.jumpTo(roomId),false);
  assert.equal(w.floorPlans.length,4);assert.deepEqual(w.floorPlans[0].stairs,[]);
  assert.ok(w.jumpTo('arcade:system-mame'));assert.equal(w.currentRoomId,'arcade:system-mame');
});

