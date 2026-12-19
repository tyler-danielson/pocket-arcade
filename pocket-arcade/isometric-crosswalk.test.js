'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const {mainLines,outerLine,advance}=require('./isometric-traffic.js');
const signals=require('./isometric-signals.js');
const {paths}=require('./isometric-attract.js');
function street(){
  const world=new World({systems:[],games:[]},'themed');
  world.area='street';
  return world;
}
test('ambient strolls never use traffic lanes as shortcuts',()=>{
  const w=street();
  for(const [x,y,u,v] of paths)for(let i=0;i<=240;i++){
    const a=x+(u-x)*i/240,b=y+(v-y)*i/240;
    assert.ok(w.canOccupy(a,b,.26)&&town.sidewalk(a,b),'sidewalk at '+a+','+b);
  }
});
test('walkers wait at both curbs and cross only on the live walk signal',()=>{
  const w=street();
  for(const r of [...mainLines(),signals.sideStreets(),outerLine(town.village,4,6,0),outerLine(town.village,-4,-4,0)]){
    r.people=signals.crossings(r,(x,y)=>w.canOccupy(x,y,.28),town.sidewalk);
    assert.ok(r.people.length>=4,r.name);
    const seen=new Map(r.people.map(p=>[p,new Set()]));
    for(let i=0;i<950;i++){
      const prev=r.people.map(p=>({...p}));
      advance(r,[.1,.05,.075,1/60][i%4],[]);
      for(const [j,p] of r.people.entries()){
        const l=p.light,before=prev[j];
        assert.ok(w.canOccupy(p.x,p.y,.26),r.name);
        if(p.crossing){
          assert.ok(l.walk&&l.aspect==='red');
          assert.ok(Math.abs((p.x-l.x)*l.dx+(p.y-l.y)*l.dy-.85)<.001);
          seen.get(p).add(p.dir);
        }else if(p.waiting){
          assert.ok(!p.moving&&p.x===before.x&&p.y===before.y);
          assert.ok(town.sidewalk(p.x,p.y));
          seen.get(p).add('wait');
        }
      }
    }
    for(const steps of seen.values())assert.deepEqual(steps,new Set([-1,1,'wait']),r.name);
  }
});
test('a late arrival stays put for the next full crossing window',()=>{
  const r=mainLines()[0],p=signals.crossings(r,()=>true,town.sidewalk)[0];
  Object.assign(p,p.stops[1],{next:2,dir:1});
  Object.assign(p.light,{walk:true,remaining:.8});
  signals.stepWalker(p,.05);
  assert.ok(p.waiting&&!p.moving&&!p.crossing);
  p.light.remaining=3.6;
  signals.stepWalker(p,.05);
  assert.ok(!p.waiting&&p.moving&&p.crossing);
});

const {CabinetTour,CabinetWalk,Follower}=require('./isometric-follow.js');
function trip({split=false,kiosk=false}={}){
  const world=street(),walk=kiosk?new CabinetWalk(world):new CabinetTour(world).walk,follower=new Follower(world);
  const roads=mainLines(),grid=signals.sideStreets(),light=roads[0].signals[0];
  walk.streets=require('./isometric-traffic.js').streets(roads,grid,town.village,town.sidewalk,new Map());
  Object.assign(world.player,{x:15,y:2.6});
  world.rejoinPlayer2();
  if(split)Object.assign(world.player2,{x:18.71,y:11.5});
  assert.ok(walk.accept({id:'town:clock',location:'clock',mode:'walk'}));
  const step=()=>{
    walk.step(0,0,.05);
    follower.step(0,0,.05,{wander:!kiosk,route:walk});
  };
  return {world,walk,light,step,follower,roads};
}
for(const kiosk of [false,true])test((kiosk?'Map Walk To':'Wander')+' waits through STOP and a short WALK, then stays inside the stripes',()=>{
  const {world,walk,light,step,roads}=trip({kiosk});
  for(let i=0;i<180;i++){
    step();
    for(const p of world.visitors)assert.ok(town.sidewalk(p.x,p.y));
  }
  assert.equal(walk.path[0].signal(),light);
  const preview=walk.mapRoute(world.streetChart);
  if(kiosk){
    assert.equal(preview.phase,'signal');
    assert.equal(preview.bus,undefined);
    assert.ok(preview.path.some(([x,y])=>x===18.71&&y===10.33));
    assert.deepEqual(JSON.parse(JSON.stringify(preview)),preview);
  }else assert.equal(preview,undefined);
  const hold=world.visitors.map(({x,y})=>[x,y]);
  assert.ok(hold.every(([x,y])=>Math.abs(x-18.71)<.4&&Math.abs(y-4.37)<.04));
  Object.assign(light,{walk:true,remaining:.7});
  for(let i=0;i<20;i++)step();
  assert.deepEqual(world.visitors.map(({x,y})=>[x,y]),hold);
  let frames=0;
  for(let i=0;i<700&&walk.walking;i++){
    for(const route of roads)advance(route,.05,world.visitors);
    step();
    if(walk.crossing&&!walk.crossing.waiting){
      if(kiosk){
        const route=walk.mapRoute(world.streetChart);
        assert.equal(route.phase,'walk');
        assert.equal(route.path[0][1],Math.round(world.player.y*100)/100);
        assert.ok(route.path.slice(1).every(([,y])=>y>=10.3));
      }
      assert.ok(light.walk&&light.aspect==='red');
      frames++;
      for(const p of world.visitors)assert.ok(Math.abs(p.x-18.71)<.4);
    }else for(const p of world.visitors)assert.ok(town.sidewalk(p.x,p.y));
  }
  assert.ok(frames>(kiosk?30:50));
  assert.equal(walk.request.status,'arrived');
});
test('stopping a kiosk trip releases both visitors and Jump To stays immediate',()=>{
  const {world,walk,step}=trip({kiosk:true});
  for(let i=0;i<120;i++)step();
  assert.ok(walk.crossing?.waiting);
  const before=world.player.y;
  walk.step(0,1,.05);
  assert.equal(walk.request.status,'cancelled');
  assert.equal(walk.crossing,null);
  assert.equal(walk.mapRoute(),undefined);
  assert.ok(world.player.y>before);
  assert.ok(walk.accept({id:'jump',location:'clock',mode:'jump'}));
  step();
  assert.equal(walk.request.status,'arrived');
  assert.equal(world.townLocation,'clock');
});
test('visitors left on opposite curbs regroup on WALK before resuming their tour',()=>{
  const {world,walk,light,step,follower}=trip({split:true});
  for(let i=0;i<180;i++)step();
  assert.ok(walk.crossing?.waiting&&world.player2.y>10);
  Object.assign(light,{walk:true,remaining:3.6});
  step();
  assert.ok(follower.rejoining);
  light.walk=false;
  for(let i=0;i<100;i++)step();
  assert.ok(walk.crossing?.waiting&&world.player2.y<4.5);
  walk.step(1,0,.05);
  assert.equal(walk.request.status,'cancelled');
});
