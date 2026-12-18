'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {CabinetWalk,CabinetTour}=require('./isometric-follow.js');
const {village}=require('./isometric-town.js');
const {center,stops,W,H,LIMIT}=require('./isometric-village.js');

function outside(){
  const w=new World({systems:[{id:'arcade',name:'Arcade'}],
    games:[{id:'g1',name:'Test cabinet',systemId:'arcade',genreId:'classics',unlocked:true}]},'themed');
  w.area='street';Object.assign(w.player,{x:0,y:2.18});w.rejoinPlayer2();
  return w;
}

test('blocks and stops survive cache eviction with bounded memory in every quadrant',()=>{
  const look=b=>JSON.stringify([b.name,b.lots,b.props,b.bus]);
  const first=look(village.block(-5,7)),themes=new Set();
  for(let i=-1200;i<=1200;i++){
    const j=i%2?111:-524;
    const b=village.block(i,j);
    themes.add(b.kind);
    assert.equal(village.at(b.x+1,b.y+1),b);
    assert.equal(!!b.bus,(i+j)%2===0);
    for(const o of b.obstacles){
      assert.ok(o.x-o.w/2>b.x+.3&&o.x+o.w/2<b.x+W-.3);
      assert.ok(o.y-o.h/2>b.y+.3&&o.y+o.h/2<b.y+H-.3);
    }
    assert.ok(village.size<=LIMIT);
  }
  assert.equal(themes.size,6);
  assert.equal(look(village.block(-5,7)),first);
});

test('local pedestrians have an unobstructed sidewalk past the shelters',()=>{
  const w=outside();
  for(let i=4;i<240;i++){
    const {stroll}=village.block(i,3);
    if(!stroll)continue;
    const [from,y,to]=stroll.path;
    for(let x=from;x<=to;x+=.18)assert.ok(w.canOccupy(x,y,.26),'sidewalk at '+i);
  }
});

test('the original arcade sidewalk leads out to a connected grid with no invisible walls',()=>{
  const w=outside();
  for(let i=0;i<280;i++)w.step(1,0,.1);
  assert.ok(w.villageBlock&&w.player.x>87);
  for(let x=35;x<64;x+=.1)assert.ok(w.canOccupy(x,-47,.24),'Willow Run bridge at '+x);
  assert.equal(w.canOccupy(40,-49),false,'the surrounding water is still blocked');
  for(let x=-61;x< -29;x+=.1)assert.ok(w.canOccupy(x,80.35,.24),'West Grove at '+x);
  for(const [i,j] of [[-770,-7],[18013,841]]){
    const b=village.block(i,j);
    for(let d=-200;d<=200;d+=.15){
      assert.ok(w.canOccupy(b.x+2.48,b.y+d,.24),'through street');
      assert.ok(w.canOccupy(b.x+d,b.y+17.25,.24),'cross street');
    }
  }
});

test('only P1 boards nearby, both riders land safely, and the original stop remains available',()=>{
  const w=outside();
  Object.assign(w.player2,center.landing);
  assert.equal(w.nearbyBus(),null);
  assert.equal(w.rideBus('north'),false);
  Object.assign(w.player,center.landing);
  assert.equal(w.rideBus('invalid'),false);
  for(const s of stops){
    Object.assign(w.player,s.landing);
    assert.equal(w.nearbyBus()?.id,s.id);
    assert.ok(!w.nearbyDoor()&&w.canOccupy(w.player.x,w.player.y));
    assert.equal(w.canOccupy(s.x,s.y),false);
  }
  for(const s of [center,village.block(400000,-56).bus,village.block(-3021,127).bus]){
    Object.assign(w.player,s.landing);
    assert.equal(w.rideBus('north'),true);
    assert.equal(w.nearbyBus().id,'north');
    assert.equal(w.rideBus('south'),true);
    assert.equal(w.nearbyBus().id,'south');
    assert.equal(w.rideBus(s.id),true);
    assert.equal(w.nearbyBus().id,s.id);
    assert.ok(w.together&&w.canOccupy(w.player2.x,w.player2.y));
    assert.ok(Math.hypot(w.player.x-w.player2.x,w.player.y-w.player2.y)<2);
    const next=w.busRoutes().find(route=>route.code==='+');
    assert.ok(w.rideBus(next.to.id));
    assert.notEqual(w.nearbyBus().id,s.id);
    assert.ok(w.villageBlock);
  }
  w.area='arcade';
  assert.equal(w.nearbyBus(),null);
  assert.equal(w.rideBus('south'),false);
});

test('walk to game takes a bus back from distant streets and honors manual takeover',()=>{
  for(const [i,j] of [[4,6],[120,-3],[80210,398],[-50221,11889]]){
    const w=outside(),b=village.block(i,j);
    Object.assign(w.player,{x:b.x+2.4,y:b.y+4.2});w.rejoinPlayer2();
    const walk=new CabinetWalk(w);
    walk.accept({id:'cancel',game:'g1'});walk.step(1,0,.04);
    assert.equal(walk.request.status,'cancelled');
    assert.equal(w.villageBlock,b);
    walk.accept({id:'trip',game:'g1'});
    for(let n=0;n<3600&&walk.walking;n++)walk.step(0,0,.06);
    assert.equal(walk.request.status,'arrived');
    assert.equal(w.nearby().id,'g1');
  }
});

test('the live map sends local coordinates and updates its nine blocks only at boundaries',async()=>{
  const fs=require('node:fs'),vm=require('node:vm');
  const world=outside(),walk=new CabinetWalk(world),tour=new CabinetTour(world);
  let tick,report;
  const api=vm.runInNewContext(fs.readFileSync(require.resolve('./isometric-live.js'),'utf8')+'\nwindow.ArcadeLive',{
    window:{},location:{protocol:'http:',port:'8100'},document:{hasFocus:()=>true},AbortSignal,
    setInterval(fn,ms){if(ms===250)tick=fn;},
    async fetch(path,options){
      if(path==='/api/state')report=JSON.parse(options.body);
      return {ok:true,json:async()=>({ok:true,signature:'session',settings:{}})};
    }
  });
  const live=await api.connect();
  live.start({world,walk,tour,near:()=>world.nearby(),onTour(){}});
  await tick();
  assert.equal(report.layout.floors.filter(t=>t.id==='bus').length,stops.length);
  for(const i of [-88800,-88798]){
    const b=village.block(i,42424);
    Object.assign(world.player,b.bus.landing);world.rejoinPlayer2();
    await tick();
    const {floors}=report.layout;
    assert.ok(floors.length<512&&floors[0].id==='village');
    assert.equal(floors.filter(t=>t.id==='avenue').length,9);
    assert.ok(floors.some(t=>t.id==='bus'&&t.name===b.name));
    for(const p of [report.player,report.player2])assert.ok(Math.abs(p.x)<W&&Math.abs(p.y)<H);
    assert.equal(report.room,b.name);
    world.step(.1,0,.06);await tick();
    assert.equal(report.layout,undefined);
  }
  assert.ok(world.rideBus('north'));await tick();
  assert.equal(report.layout.floors[0].id,'bus');
  assert.ok(report.player.y< -50);
});
