'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {create,sites}=require('./isometric-shovel.js');
const town=require('./isometric-town.js');
const traffic=require('./isometric-traffic.js');
const signals=require('./isometric-signals.js');
const {CabinetTour,CabinetWalk,Follower}=require('./isometric-follow.js');
const {paths,pedestrian,winterWalks}=require('./isometric-attract.js');

function scene(){
  const world=new World();
  world.area='street';
  const tools=create({world,puff(){}});
  tools.update(true,false);
  const roads=traffic.mainLines();
  tools.streets=traffic.streets(roads,signals.sideStreets(),town.village,town.sidewalk,new Map());
  return {world,tools,roads};
}

function pack(tools,x,y){
  const base=tools.neighborSite({x,y});
  assert.ok(base&&tools.neighborLayer(base));
  return base;
}
const gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);

test('from the first scoop, a base stops both sticks until the thaw',()=>{
  const {world:w,tools}=scene();
  const [x,y]=sites[0];
  Object.assign(w.player,{x,y,facing:'se'});
  assert.ok(tools.toggle());
  Object.assign(w.player,{x:7.68,y:2.3});
  Object.assign(w.player2,{x:10.32,y:2.3});
  const separate=scene().world;
  for(let stage=1;stage<=3;stage++){
    tools.build();
    const [m]=tools.snowmen;
    assert.equal(m.stage,stage);
    assert.equal(w.snowRevision,1);
    assert.ok(Math.abs(m.x-9)<.001&&m.y===2.3);
    assert.ok(w.canOccupyTerrain(m.x,m.y)&&separate.canOccupy(m.x,m.y));
    assert.equal(w.canOccupy(m.x,m.y),false);
    for(let frame=0;frame<12;frame++){
      w.step(1,0,.12);w.stepPlayer2(-1,0,.12);
      assert.ok(w.player.x<m.x&&w.player2.x>m.x);
      for(const p of w.visitors)assert.ok(gap(p,m)>=.73);
    }
    for(const p of w.visitors)assert.ok(gap(p,m)<.82);
  }
  tools.update(false,false);
  assert.ok(w.canOccupy(9,2.3));
  assert.equal(w.snowRevision,2);
  for(let frame=0;frame<5;frame++)w.step(1,0,.12);
  assert.ok(w.player.x>9);
});

test('a builder avoids the other player, door arrivals, bus pads and signal stripes',()=>{
  const {world:w,tools,roads}=scene();
  const [x,y]=sites[0];
  Object.assign(w.player,{x,y,facing:'se'});
  assert.ok(tools.toggle());
  Object.assign(w.player,{x:7.68,y:2.3});
  Object.assign(w.player2,{x:9,y:2.3});
  tools.build();
  assert.ok(gap(w.player2,tools.snowmen[0])>1);
  tools.pedestrians.push({x:6,y:2.3});
  assert.equal(tools.neighborSite({x:6,y:2.3}),null);
  const block=town.village.block(6,9);
  assert.ok(w.streetLanding(block.lots[0].x,block.y+10.62));
  assert.equal(tools.neighborSite({x:15,y:2.18}),null);
  assert.equal(tools.neighborSite(w.nearbyBus({x:3.38,y:4.12}).landing),null);
  const [a,b]=signals.curbs(roads[0].signals[0]);
  for(const p of [a,b,{x:(a.x+b.x)/2,y:(a.y+b.y)/2}])assert.equal(tools.neighborSite(p),null);
});

for(const wander of [true,false])test((wander?'Wander':'Walk To')+' replans both visitors when a neighbor builds mid-trip',()=>{
  const {world:w,tools}=scene(),follower=new Follower(w);
  const walk=wander?new CabinetTour(w).walk:new CabinetWalk(w);
  walk.streets=tools.streets;
  Object.assign(w.player,{x:5.1,y:2.3});
  Object.assign(w.player2,{x:4.3,y:2.3});
  walk.accept({id:'via',location:'home',mode:'walk'},[{point:{x:12,y:2.3},pause:1}]);
  const around=new Set(),past=new Set();
  let m;
  for(let i=0;i<280&&walk.walking;i++){
    if(i===8)m=pack(tools,9,2.3);
    walk.step(0,0,.05);follower.step(0,0,.05,{wander,route:walk});
    if(!m||w.area!=='street')continue;
    for(const p of w.visitors){
      assert.ok(gap(p,m)>=.73&&town.sidewalk(p.x,p.y));
      if(Math.abs(p.x-m.x)<.1)around.add(p);
      if(p.x>m.x+1)past.add(p);
    }
  }
  assert.equal(around.size,2);
  assert.equal(past.size,2);
  assert.equal(walk.request.status,'arrived');
});

test('sidewalk walkers detour in both directions, then use the straight trail after thaw',()=>{
  const {world:w,tools}=scene(),walk=winterWalks(tools,town);
  const route=paths[2],m=pack(tools,9,2.3);
  const passes=new Set();
  let last;
  for(let i=0;i<1600;i++){
    const p=pedestrian(route,2,i/30);
    walk([{item:p}],i/30,()=>true);
    assert.ok(gap(p,m)>.8&&town.sidewalk(p.x,p.y)&&w.canOccupy(p.x,p.y));
    if(last)assert.ok(gap(p,last)<.08);
    if(Math.abs(p.x-m.x)<.1)passes.add(p.facing);
    last=p;
  }
  assert.equal(passes.size,2);
  tools.reset();
  const p={x:m.x,y:m.y};
  tools.detour(p,route,town.sidewalk);
  assert.equal(p.y,2.3);
});

test('a detour on a signal approach still waits for WALK and crosses on the stripe',()=>{
  const {world:w,tools,roads}=scene(),r=roads[0];
  const [p]=signals.crossings(r,(x,y)=>w.canOccupyTerrain(x,y,.28),town.sidewalk,tools.detour);
  const [x,y]=p.approaches[0],m=pack(tools,x,y-1.7);
  let diverted=false,waited=false,crossed=false;
  for(let i=0;i<210;i++){
    const old={x:p.x,y:p.y};
    Object.assign(p.light,{walk:i>90,remaining:5});
    signals.stepWalker(p,.05);
    if(i)assert.ok(gap(p,old)<.15,'no jump onto the curb');
    assert.ok(gap(p,m)>.8&&w.canOccupy(p.x,p.y));
    if(p.crossing){
      assert.ok(p.light.walk&&Math.abs(p.x-x)<.001);
      crossed=true;
    }else{
      assert.ok(town.sidewalk(p.x,p.y));
      if(Math.abs(p.x-x)>.5)diverted=true;
      if(p.waiting)waited=true;
    }
  }
  assert.ok(diverted&&waited&&crossed);
});

test('a generated sidewalk can bend around several bases and return to its route',()=>{
  const {world:w,tools}=scene(),block=town.village.block(6,9);
  const route=block.stroll.path,[x,y,u]=route;
  const bases=[7,10].map(d=>pack(tools,x+d,y));
  for(let i=0;i<=300;i++){
    const p={x:x+(u-x)*i/300,y};
    tools.detour(p,route,town.sidewalk);
    assert.ok(w.canOccupy(p.x,p.y)&&town.sidewalk(p.x,p.y));
    assert.ok(bases.every(m=>gap(p,m)>.8));
    if(i===300)assert.ok(Math.abs(p.x-u)<.001&&p.y===y);
  }
});

test('snowball players use their detoured positions during volleys',()=>{
  const {world,tools}=scene(),m=pack(tools,11,2.3);
  const game=require('./isometric-snowballs.js').create({world,tools,town,paths,visible:()=>true});
  let passed=false;
  for(let i=0;i<900;i++){
    game.tick(1/30,true);
    const p=game.pairs[0].team[1].p;
    assert.ok(gap(p,m)>.8&&town.sidewalk(p.x,p.y));
    if(Math.abs(p.x-m.x)<.1)passed=true;
  }
  assert.ok(passed);
});
