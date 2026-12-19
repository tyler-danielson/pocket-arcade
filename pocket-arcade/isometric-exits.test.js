'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {target,layout}=require('./isometric-exits.js');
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
test('distant signs stay in view and point in projected screen coordinates',()=>{
  for(const [width,height] of [[640,360],[1280,720],[1920,1080]]){
    const project=(x,y,z=0)=>[width/2+(x-y)*49,height/2+(x+y)*28-z*49];
    for(const x of [-50,50])for(const y of [-11,11]){
      const p=layout({x,y},{x:0,y:0},project,width,height);
      assert.ok(Math.min(p.x,width-p.x)>89*p.scale);
      assert.ok(Math.min(p.y,height-p.y)>34*p.scale);
      assert.equal(Math.sign(Math.cos(p.angle)),Math.sign(x-y));
      assert.equal(Math.sign(Math.sin(p.angle)),Math.sign(x+y));
    }
  }
});
