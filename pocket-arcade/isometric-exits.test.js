'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {target,markings}=require('./isometric-exits.js');
const town=require('./isometric-town.js');

function game(){
  const systems=[{id:'arcade',name:'Arcade'}];
  const games=['classics','racing','action','sports','adventure','simulation'].map((genreId,i)=>
    ({id:String(i),name:'Test '+i,systemId:'arcade',genreId}));
  return new World({systems,games},'themed');
}
test('every room points out through its own doorway and names the way back to ground level',()=>{
  const w=game();
  const labels={arcade:'TO STREET',home:'TO STREET',underground:'STAIRS UP TO 1F',
    basement:'STAIRS UP TO 1F',upper:'STAIRS DOWN TO 1F',sky:'STAIRS DOWN TO 1F'};
  for(const f of w.floorPlans){
    for(const r of f.rooms){
      assert.ok(w.jumpTo(r.id),r.id);
      const next=target(w),room=w.houseRoom||w.getRoomAt(w.player.x,w.player.y);
      assert.equal(next.label,labels[f.area],r.id);
      if(room){
        assert.equal(next.kind,'room');
        assert.equal(next.x,room.partition??room.entrance.x);
        assert.equal(next.y,room.entrance?.y??-5.25);
      }
    }
  }
});
test('the route through a basement turns at the passage, landing and flight',()=>{
  const w=game();
  for(const area of ['basement','underground','sky','upper']){
    assert.ok(w.jumpTo(area+':hall'));
    const stairs=w.routeTo('street'),hall=w.stairFloor.stairHall;
    function follow(kind){
      const goal=target(w);
      assert.equal(goal.kind,kind);
      Object.assign(w.player,{x:goal.x,y:goal.y});
    }
    if(w.houseFloor){follow('passage');follow('turn');}
    follow('hall');
    assert.equal(w.player.x,hall.x);
    follow('landing');
    follow('stairs');
    assert.equal(w.player.x,stairs.x);
    assert.equal(w.player.y,stairs.y);
    assert.ok(w.useDoor());
    assert.equal(target(w).label,'TO STREET');
    assert.ok(w.jumpTo(w.area+':hall'));
    const exit=w.routeTo('street');
    assert.deepEqual(target(w),{kind:'street',label:'TO STREET',x:exit.x,y:exit.y});
  }
});
test('walking in the indicated direction clears the stair rails and foyer on the way outside',()=>{
  const w=game();
  for(const f of w.floorPlans)for(const r of f.rooms){
    assert.ok(w.jumpTo(r.id));
    for(let i=0;i<900&&w.area!=='street';i++){
      const goal=target(w),dx=goal.x-w.player.x,dy=goal.y-w.player.y;
      const d=Math.hypot(dx,dy);
      w.step(dx/d,dy/d,.027);
    }
    assert.equal(w.area,'street',r.id);
  }
});
test('all venues mark the real front door, with no interior signs outdoors',()=>{
  const w=game();
  for(const id of Object.keys(town.venues)){
    assert.ok(w.jumpTo(id),id);
    assert.deepEqual(target(w),{kind:'street',label:'TO STREET',x:0,y:0});
  }
  w.area='street';
  assert.equal(target(w),null);
});
test('exit stencils are fixed to the floor just inside each doorway',()=>{
  const w=game();
  for(const f of w.floorPlans){
    assert.ok(w.jumpTo(f.area+':hall'));
    const positions=()=>markings(w).map(({x,y,angle,side})=>({x,y,angle,side}));
    const floor=positions();
    for(const r of f.rooms){
      assert.ok(w.jumpTo(r.id));
      assert.deepEqual(positions(),floor);
      const goal=target(w);
      if(goal.kind!=='room')continue;
      const mark=markings(w).find(m=>m.active);
      assert.ok(Math.abs(mark.x-Math.sin(mark.angle)*mark.side*.78-goal.x)<.001);
      assert.ok(Math.abs(mark.y+Math.cos(mark.angle)*mark.side*.78-goal.y)<.001);
    }
  }
  w.area='street';
  assert.deepEqual(markings(w),[]);
});
