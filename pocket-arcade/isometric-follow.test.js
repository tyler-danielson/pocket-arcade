'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World,LAYOUT_MODES,WALK_SPEED}=require('./isometric-world.js'),{CabinetWalk,Follower,IDLE_DELAY}=require('./isometric-follow.js');
const catalog=()=>({systems:[{id:'arcade',name:'Arcade'}],games:['classics','action','platformers','adventure','simulation','extra'].flatMap(genreId=>Array.from({length:12},(_,i)=>({id:genreId+i,name:genreId+i,genreId,systemId:'arcade'})))});
const gap=w=>Math.hypot(w.player.x-w.player2.x,w.player.y-w.player2.y);
test('walk to every cabinet through both side wings, crowded banks and all groupings',()=>{
  const systems=Array.from({length:11},(_,i)=>({id:'sys'+i,name:'System '+i}));
  const games=Array.from({length:85},(_,i)=>({id:'game'+i,name:'Game '+i,systemId:systems[i%11].id,
    genreId:['platformers','action','adventure','simulation','classics'][i%5],year:1980+i%41,players:1+i%4,unlocked:false}));
  const w=new World({systems,games}),walk=new CabinetWalk(w),dt=1/24;
  for(const mode of LAYOUT_MODES){
    w.setLayoutMode(mode);
    for(const c of w.cabinets){
      const order={id:mode+c.id,game:c.id};
      assert.ok(walk.accept(order));
      for(let frames=0;walk.walking&&frames<5000;frames++){
        const {x,y}=w.player;
        walk.step(0,0,dt);w.nearby();
        assert.ok(w.canOccupy(w.player.x,w.player.y));
        assert.ok(Math.hypot(w.player.x-x,w.player.y-y)<=WALK_SPEED*dt+.00001,'No teleporting');
      }
      assert.equal(walk.request.status,'arrived',mode+' '+c.id);
      assert.equal(w.nearby().id,c.id);
      assert.equal(w.player.facing,c.front.x?'nw':'ne');
      assert.equal(w.player.moving,false);
      assert.equal(c.game.unlocked,false);
      assert.equal(walk.accept(order),false,'Duplicate state replies cannot restart an arrived trip');
    }
  }
});

test('P1 can interrupt a walk. Old, unknown and rearranged targets cannot take over again',()=>{
  const w=new World(catalog()),walk=new CabinetWalk(w);
  const order={id:'first',game:w.cabinets.at(-1).id};
  assert.ok(walk.accept(order));
  for(let i=0;i<12;i++)walk.step(0,0,1/60);
  const x=w.player.x;
  walk.step(1,0,1/60);
  assert.ok(w.player.x>x);
  assert.equal(walk.request.status,'cancelled');
  assert.equal(walk.accept(order),false);
  assert.ok(walk.accept({...order,id:'again'}));
  w.setLayoutMode('all');walk.step(0,0,1/60);
  assert.equal(walk.request.status,'cancelled');
  assert.equal(walk.accept({id:'missing',game:'unknown'}),false);
  assert.equal(walk.request.status,'failed');
  walk.accept(null);
  assert.equal(walk.request,null);
});
function advance(follower,frames,dx=0,dy=0,paused=false){for(let i=0;i<frames;i++){follower.step(dx,dy,1/60,{paused});assert.ok(follower.world.canOccupy(follower.world.player2.x,follower.world.player2.y),'P2 remains on collision-free floor');}}

test('P2 follows at a trailing distance, yields to movement immediately, then resumes after idle',()=>{
  const w=new World(catalog()),f=new Follower(w);Object.assign(w.player,{x:4,y:1});
  advance(f,120);assert.ok(gap(w)<1.9);assert.equal(f.mode,'following');
  const x=w.player2.x;f.step(-1,0,1/60);assert.ok(w.player2.x<x);assert.equal(f.mode,'manual');
  const manual={...w.player2};Object.assign(w.player,{x:0,y:0});advance(f,Math.floor((IDLE_DELAY-.2)*60));
  assert.equal(w.player2.x,manual.x);assert.equal(w.player2.y,manual.y);
  advance(f,180);assert.equal(f.mode,'following');assert.ok(gap(w)<1.9);
  const rested={...w.player2};advance(f,120);assert.deepEqual(w.player2,rested,'Resting beside P1 does not jitter');
});

test('P2 routes through doors and around cabinets instead of crossing their collision geometry',()=>{
  const w=new World(catalog()),f=new Follower(w);
  for(const room of w.rooms){
    const cabinet=w.cabinets.filter(c=>c.roomId===room.id).at(-1);Object.assign(w.player,cabinet.interact);
    let frames=0;while(gap(w)>1.9&&frames++<6000)advance(f,1);
    assert.ok(gap(w)<1.9,'P2 reaches '+room.name+' through its door');
  }
});

test('menus pause both following and the manual grace period; layout changes discard old routes',()=>{
  const w=new World(catalog()),f=new Follower(w);f.step(-1,0,1/60);const p={...w.player2};
  Object.assign(w.player,w.cabinets[0].interact);advance(f,180,0,0,true);assert.deepEqual(w.player2,{...p,moving:false});assert.equal(f.mode,'manual');
  advance(f,60);assert.equal(f.mode,'manual');
  w.setLayoutMode('all');Object.assign(w.player,w.cabinets.at(-1).interact);
  let frames=0;while(gap(w)>1.9&&frames++<6000)advance(f,1);
  assert.ok(gap(w)<1.9);assert.equal(f.structure,w.rooms);
});

test('following still settles nearby when P1 is pressing against a cabinet or outer wall',()=>{
  for(const obstacle of ['cabinet','wall']){
    const w=new World(catalog()),f=new Follower(w),cab=w.cabinets[0];
    if(obstacle==='cabinet'){Object.assign(w.player,cab.interact);for(let i=0;i<120;i++)w.step(-cab.front.x,-cab.front.y,1/60);}
    else{Object.assign(w.player,{x:7.7,y:5});for(let i=0;i<60;i++)w.step(1,0,1/60);}
    let frames=0;while(gap(w)>1.9&&frames++<6000)advance(f,1);
    assert.ok(gap(w)<1.9,obstacle+' contact remains reachable');advance(f,90);assert.equal(w.player2.moving,false);
  }
});
