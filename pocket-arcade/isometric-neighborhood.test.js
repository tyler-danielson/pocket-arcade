'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World,LAYOUT_MODES}=require('./isometric-world.js');
const {CabinetWalk,Follower}=require('./isometric-follow.js');

function library(count){
  const systems=Array.from({length:count},(_,i)=>({id:'sys'+i,name:'Console '+i}));
  const games=systems.flatMap(({id},i)=>[0,1].map(n=>({
    id:id+'-'+n,systemId:id,genreId:'genre'+(i%8),name:'Game '+n,unlocked:n===0
  })));
  systems.push({id:'empty',name:'No games'});
  return {systems,games};
}
function atDoor(w,destination){
  const door=w.doors.find(d=>d.destination===destination);
  Object.assign(w.player,door.interact);
  assert.ok(w.canOccupy(w.player.x,w.player.y));
  assert.ok(w.useDoor());
  assert.equal(w.area,destination);
  assert.equal(w.nearbyDoor(),null);
  for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
}
function reachable(w){
  const cells=new Set(),q=[[0,-4]];
  for(const [x,y] of q){
    for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]){
      const a=x+dx,b=y+dy,key=a+','+b;
      if(!cells.has(key)&&w.canOccupy(a/2,b/2)){cells.add(key);q.push([a,b]);}
    }
  }
  return ({x,y})=>cells.has(Math.round(2*x)+','+Math.round(2*y));
}
test('all arcade layouts have a clear exit, no instant reentry and the same cabinet arrangement on return',()=>{
  const w=new World(library(9));
  for(const mode of LAYOUT_MODES){
    w.setLayoutMode(mode);
    const rooms=w.rooms;
    assert.equal(w.useDoor(),false);
    for(let i=0;i<115;i++)w.step(0,-1,1/24);
    assert.equal(w.area,'street');
    assert.equal(w.nearby(),null);
    assert.equal(w.nearbyTicket(),null);
    assert.ok(!w.canOccupy(4.2,.7));
    assert.ok(!w.canOccupy(7.5,-.1));
    assert.ok(w.canOccupy(7.5,7.5));
    atDoor(w,'home');atDoor(w,'street');atDoor(w,'arcade');
    assert.equal(w.layoutMode,mode);assert.equal(w.rooms,rooms);
    w.teleportToHall();
  }
});
test('each populated system has a reachable TV with a physical footprint and front-only selection',()=>{
  for(const count of [0,1,2,3,4,7,13,30,76]){
    const w=new World(library(count));
    atDoor(w,'street');atDoor(w,'home');
    assert.equal(w.home.stations.length,count);
    assert.equal(new Set(w.home.stations.map(s=>s.systemId)).size,count);
    for(const floor of Object.values(w.home.floors)){
      w.area=floor.id;
      const canReach=reachable(w);
      for(const door of w.doors)assert.ok(canReach(door.interact));
      for(const s of floor.stations){
        assert.equal(s.level,w.area);
        assert.ok(canReach(s.interact));
        assert.ok(!w.canOccupy(s.x,s.y));
        Object.assign(w.player,s.interact);
        assert.equal(w.nearbyStation(),s);
        assert.equal(w.nearby(),null);
        assert.equal(w.nearbyTicket(),null);
        w.player.y=s.y-1.08;
        assert.equal(w.nearbyStation(),null);
      }
      for(const item of floor.furniture)assert.ok(!w.canOccupy(item.x,item.y));
    }
  }
});
test('new systems, removed systems and changing permissions keep both visitors on a valid floor',()=>{
  const w=new World(library(2));atDoor(w,'street');atDoor(w,'home');
  const home=w.home,changed=library(2);changed.games[0].unlocked=false;
  assert.equal(w.updateCatalog(changed),false);assert.equal(w.home,home);
  w.updateCatalog(library(16));
  Object.assign(w.player,w.houseFloor.stations.at(-1).interact);
  w.rejoinPlayer2();
  w.updateCatalog(library(0));
  assert.equal(w.area,'home');assert.equal(w.nearbyStation(),null);
  for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
  w.reset();assert.equal(w.area,'arcade');assert.equal(w.player.x,0);assert.equal(w.player.y,0);
});
test('a companion request from a back-row TV takes both doorways, then stops at the right cabinet',()=>{
  const w=new World(library(16)),walk=new CabinetWalk(w),follow=new Follower(w);
  atDoor(w,'street');atDoor(w,'home');
  Object.assign(w.player,w.houseFloor.stations.at(-1).interact);w.rejoinPlayer2();
  assert.ok(walk.accept({id:'walk',game:w.games[5].id}));
  const visited=new Set();
  for(let i=0;i<3500&&walk.walking;i++){
    visited.add(w.area);walk.step(0,0,1/30);follow.step(0,0,1/30);
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
  }
  assert.deepEqual([...visited],['home','street','arcade']);
  assert.equal(walk.request.status,'arrived');
  assert.equal(w.nearby().id,w.games[5].id);
  for(let i=0;i<200;i++)follow.step(0,0,1/30);
  assert.ok(Math.hypot(w.player.x-w.player2.x,w.player.y-w.player2.y)<2);
});
