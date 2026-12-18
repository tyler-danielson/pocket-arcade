'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {mainLines,outerLine,advance,fleet}=require('./isometric-traffic.js');
const {update,clearance,sideStreets}=require('./isometric-signals.js');
const {village}=require('./isometric-town.js');

function circuits(){
  return [...mainLines(),outerLine(village,4,6,0),outerLine(village,-400,7232,6)];
}
const wrap=(x,n)=>((x%n)+n)%n;

test('every driven approach has a stop bar square to the incoming lane',()=>{
  for(const route of circuits()){
    assert.ok(route.signals.length>=4);
    for(const l of route.signals){
      const p=route.path.at(l.s),x=l.x-p.x,y=l.y-p.y;
      assert.ok(Math.abs(x*l.dx+y*l.dy)<.01,route.name+' bar location');
      assert.ok(p.dx*l.dx+p.dy*l.dy>.999);
      assert.ok(Math.abs(x*l.dy-y*l.dx)<l.width/2);
    }
  }
});

test('the fleet respects red from both sides of the path wrap and resumes on green',()=>{
  const stopped=new Set(),restarted=new Set();
  for(const r of circuits()){
    const {vehicles,path}=r,waiting=new Map(),aspects=new Set();
    for(let i=0;i<2700;i++){
      const before=vehicles.map(c=>c.s);
      advance(r,[.1,.075,1/60,.05][i%4],[]);
      for(const l of r.signals){
        aspects.add(l.aspect);
        if(l.walk)assert.ok(l.aspect==='red'&&l.seconds>=1&&l.seconds<=4);
        vehicles.forEach((c,j)=>{
          const distance=wrap(l.s-before[j],path.length)-c.half;
          const moved=wrap(c.s-before[j],path.length);
          if(l.aspect==='red'&&distance>=0){
            assert.ok(moved<=distance+1e-6,r.name+' '+c.key+' drove past red');
            if(Math.abs(distance-.22)<1e-5){
              assert.ok(moved<1e-6);stopped.add(c.key);waiting.set(c,l);
            }
          }
          if(waiting.get(c)===l&&moved>.001){
            assert.equal(l.aspect,'green');
            restarted.add(c.key);waiting.delete(c);
          }
        });
      }
    }
    assert.deepEqual(aspects,new Set(['red','green','amber']));
  }
  assert.deepEqual(stopped,new Set(fleet));assert.deepEqual(restarted,stopped);
});

test('a turning shuttle holds the hand until its rear clears the crosswalk',()=>{
  const r=mainLines()[0],lamp=r.signals[0],bus=r.vehicles[0];
  r.vehicles=[bus];r.clock=9-lamp.shift;
  bus.s=lamp.s+bus.half+.5;update(r,0);
  assert.equal(lamp.aspect,'red');assert.equal(lamp.walk,false);
  bus.s+=2;update(r,0);
  assert.ok(lamp.walk);const seconds=lamp.seconds;
  update(r,1);assert.equal(lamp.seconds,seconds-1);
  update(r,2.4);assert.equal(lamp.walk,false);
  update(r,.5);assert.equal(lamp.aspect,'green');
});

test('amber stops a car with room to brake but lets a committed car clear',()=>{
  const r=mainLines()[0],light=r.signals[0],car=r.vehicles[1];
  r.clock=7-light.shift;update(r,0);assert.equal(light.aspect,'amber');
  car.s=light.s-car.half-3;car.speed=4;
  assert.ok(clearance(r,car,12,{speed:4})<3);
  car.s+=2.6;assert.ok(clearance(r,car,12,{speed:4})>3);
  car.s+=.6;update(r,1);
  assert.equal(light.aspect,'red');
  assert.ok(clearance(r,car,12,{speed:4})>3);
});

test('a queue or a pedestrian still holds traffic on green',()=>{
  const r=mainLines()[0],light=r.signals[0],bus=r.vehicles[0];
  r.clock=1-light.shift;update(r,0);
  bus.s=light.s-bus.half-.22;bus.pos=r.path.at(bus.s);bus.speed=0;
  assert.ok(clearance(r,bus,1,{speed:0})<.001);
  const pos=bus.s;
  advance(r,.05,[r.path.at(light.s+.2)]);
  assert.equal(bus.s,pos);
  advance(r,.05,[]);
  assert.ok(bus.s>pos);
});

test('side street crossings also alternate the hand and walking figure',()=>{
  const streets=sideStreets(),seen=new Set();
  for(let i=0;i<150;i++){
    update(streets,.1);
    for(const light of streets.signals)if(light.walk)seen.add(light);
  }
  assert.ok(seen.size>0);
  assert.equal(seen.size,streets.signals.length);
});
