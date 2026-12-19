'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {BASE,terrain,sites,create}=require('./isometric-shovel.js');
const snow=require('./isometric-snow.js');
const traffic=require('./isometric-traffic.js');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');

test('a storm deepens untouched ground, covers a cut and softens old banks',()=>{
  const s=terrain();
  for(let i=-12;i<12;i++)s.push(i/8,0,1,0);
  assert.equal(s.at(0,0),0);
  s.accumulate(12);
  assert.ok(s.at(0,0)>0&&s.at(0,0)<s.bed);
  assert.ok(s.at(200,120)>BASE);
  s.accumulate(120);
  assert.equal(s.at(0,0),s.bed);
  assert.equal(s.bed,.5);
  const peak=s.stats().peak;
  s.accumulate(600);
  assert.ok(s.stats().peak<peak);
  assert.equal(s.bed,.5);
  s.clear();assert.equal(s.bed,BASE);
});

test('clear skies pause refill and reduced motion still accumulates powder',()=>{
  const s=snow.create({world:{area:'street'},getScale:()=>40});
  s.tick(1,true,true,true,true);
  s.tick(7,true,true,true,true);
  const field=s.tools.snow,first=field.bed;
  assert.ok(first>BASE);
  s.tick(9,true,true,false,true);
  s.tick(190,true,true,false,true);
  s.tick(194,true,true,true,true);
  assert.equal(field.bed,first);
  s.tick(197,true,true,true,true);
  assert.ok(field.bed>first);
  s.tick(198,true,false,false,true);assert.equal(field.bed,BASE);
});

test('plow deposits on both shoulders without losing volume or cutting through a wall',()=>{
  const s=terrain();
  for(let i=-32;i<=32;i++)s.plow(i/8,.05,1,0,.96);
  assert.ok(s.at(.03,.1)<.03);
  assert.ok(s.at(.03,1.2)>BASE&&s.at(.03,-1.2)>BASE);
  assert.ok(s.at(.03,1.2)>s.at(.03,-1.2));
  const {cleared,piled}=s.stats();
  assert.ok(cleared>3&&Math.abs(cleared-piled)<.0001);
  const wall=terrain((x,y)=>Math.abs(y)<.8);
  assert.equal(wall.plow(0,0,1,0,.96),0);
  assert.equal(wall.stats().cleared,0);
});

test('snowplows follow circuit spacing, stop for people and return to regular traffic',()=>{
  const routes=[...traffic.mainLines(),traffic.outerLine(town.village,4,6,2)];
  for(const r of routes){
    const before=r.vehicles.map(c=>[c.key,c.s,c.size,c.half,c.width]);
    traffic.roadCrew(r,true);traffic.roadCrew(r,true);
    assert.equal(r.vehicles.filter(c=>c.plow).length,1);
    const plow=r.vehicles.find(c=>c.plow);
    assert.equal(plow.key,'plow');
    const person=r.path.at(plow.s+7);
    for(let t=0;t<240;t++)traffic.advance(r,.05,[person]);
    assert.equal(plow.speed,0);
    const stopped=plow.s;
    for(let t=0;t<1800;t++){
      traffic.advance(r,.05,[]);
      for(const [i,v] of r.vehicles.entries()){
        const next=r.vehicles[(i+1)%r.vehicles.length];
        assert.ok(Math.hypot(next.pos.x-v.pos.x,next.pos.y-v.pos.y)>v.half+next.half-.15);
      }
    }
    assert.notEqual(plow.s,stopped);
    const positions=r.vehicles.map(c=>c.s);
    traffic.roadCrew(r,false);
    assert.deepEqual(r.vehicles.map(c=>[c.key,c.size,c.half,c.width]),before.map(([k,s,...dims])=>[k,...dims]));
    assert.deepEqual(r.vehicles.map(c=>c.s),positions);
  }
});

test('build stages consume snow once each, persist indoors and clear with the season',()=>{
  const w=new World({systems:[],games:[]});w.area='street';
  const a=create({world:w,puff:()=>{}});
  a.update(true,true);
  const [x,y]=sites[0];
  Object.assign(w.player,{x,y,moving:false,facing:'se'});
  assert.equal(a.build(),null);assert.ok(a.toggle());
  assert.equal(a.buildHint(0),'Start snowman');
  a.build();assert.equal(a.snowmen[0].stage,1);
  assert.equal(a.buildHint(0),'Add body');
  Object.assign(w.player2,{x:sites[1][0],y:sites[1][1]});
  assert.ok(a.toggle(1));
  Object.assign(w.player2,{x,y});
  a.build(1);assert.equal(a.buildHint(0),'Add head');
  a.build();assert.equal(a.snowmen.length,1);
  assert.equal(a.snowmen[0].stage,3);
  assert.ok(Math.abs(a.snow.stats().cleared-.84)<.0001);
  w.area='arcade';a.update(true,false,9);
  assert.equal(a.snowmen.length,1);assert.equal(a.held(0),false);
  a.update(false,false);assert.equal(a.snowmen.length,0);
});

test('all snowman stages stay opaque when either player walks behind them',()=>{
  const world=new World({systems:[],games:[]});world.area='street';
  const g={
    canvas:{clientWidth:800,clientHeight:480},globalAlpha:1,
    save(){this.saved=this.globalAlpha;},restore(){this.globalAlpha=this.saved;},
    beginPath(){},ellipse(){},fill(){},drawImage(){this.opacity=this.globalAlpha;}
  };
  const tools=create({g,world,project:()=>[0,0],getScale:()=>32,puff(){}});
  tools.update(true,true);
  const m={x:0,y:0};tools.snowmen.push(m);
  for(const p of world.visitors)for(const stage of [1,2,3]){
    m.stage=stage;
    Object.assign(p,{x:-.2,y:-.2});
    const actors=[],images=new Map([['isometric-assets/town/snowman-'+stage+'.webp',{}]]);
    tools.actors(actors,{tiles:[]},o=>o===m?1:0,images,()=>{});
    g.opacity=null;
    actors.find(a=>a.depth===1).draw();
    assert.equal(g.opacity,1);
    Object.assign(p,{x:10,y:10});
  }
});

test('an incomplete scoop leaves the remaining powder undisturbed',()=>{
  const s=terrain((x,y)=>Math.abs(y)<.14);
  assert.equal(s.pack(0,0,.45),false);
  assert.equal(s.stats().cleared,0);
});
