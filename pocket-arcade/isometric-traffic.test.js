'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {mainLines,outerLine,advance,create,fleet}=require('./isometric-traffic.js');
const town=require('./isometric-town.js');

function touches(p,car,obstacle){
  // Separating axes for a rotated vehicle and a rectangular town prop.
  const x=obstacle.x-p.x,y=obstacle.y-p.y,w=obstacle.w/2,h=obstacle.h/2;
  const a=Math.abs(p.dx),b=Math.abs(p.dy),l=car.half,r=car.width;
  return Math.abs(x)<w+a*l+b*r&&Math.abs(y)<h+b*l+a*r&&
    Math.abs(x*p.dx+y*p.dy)<l+w*a+h*b&&Math.abs(y*p.dx-x*p.dy)<r+w*b+h*a;
}
function assertClear(routes,obstacles){
  const hits=new Set();
  for(const line of routes){
    const largest=line.vehicles.find(c=>c.bus);
    for(let d=0;d<line.path.length;d+=.12){
      const p=line.path.at(d);
      for(const item of obstacles){
        if(Math.abs(item.x-p.x)>item.w/2+4||Math.abs(item.y-p.y)>item.h/2+4)continue;
        if(touches(p,largest,item))hits.add(line.name+' '+item.key+' '+item.x+','+item.y);
      }
    }
  }
  assert.deepEqual([...hits],[]);
}
test('the shuttle clears buildings, parked cars and shelters around the whole fixed map',()=>{
  assertClear(mainLines(),town.place.obstacles);
});
test('the traffic in outer neighborhoods clears each block and its parked cars',()=>{
  for(const [x,y] of [[4,6],[-4,-2],[0,12],[5160,-304]]){
    const line=outerLine(town.village,x,y,1),obstacles=[];
    for(let i=x;i<x+4;i++)for(let j=y;j<y+2;j++)obstacles.push(...town.village.block(i,j).obstacles);
    assertClear([line],obstacles);
  }
});
test('cars follow the shuttle through turns and stops without overtaking or bunching into it',()=>{
  for(const line of [...mainLines(),outerLine(town.village,4,6,3)]){
    const {vehicles,path}=line,travel=vehicles.map(()=>0);
    let pauses=0;
    for(let tick=0;tick<3600;tick++){
      advance(line,1/20,[]);
      for(const [i,c] of vehicles.entries()){
        const next=vehicles[(i+1)%vehicles.length];
        const space=Math.hypot(next.pos.x-c.pos.x,next.pos.y-c.pos.y);
        assert.ok(space>c.half+next.half-.15,line.name+' collision at '+tick+' '+space);
        travel[i]+=c.speed/20;
        if(c.wait>0)pauses++;
      }
    }
    assert.ok(travel.every(d=>d>path.length*2),line.name+' stalled '+travel);
    assert.equal(pauses>0,line.stops.length>0,line.name);
  }
});
test('either player can cross the road and the queue resumes after they leave',()=>{
  for(const index of [0,1]){
    const line=mainLines()[0],c=line.vehicles[0];
    const people=[{x:-18,y:0},{x:-18,y:0}];
    const p=people[index]=line.path.at(c.s+9);
    for(let i=0;i<320;i++)advance(line,.05,people);
    assert.equal(c.speed,0);
    assert.ok(p.x-c.pos.x>c.half&&p.x-c.pos.x<c.half+1);
    for(let i=0;i<60;i++)advance(line,.05,[]);
    assert.ok(c.pos.x>p.x);
  }
});
test('no animated vehicles or image loads for reduced motion, indoor play or an overview',()=>{
  const requests=[],actors=[],world={area:'street',visitors:[]};
  let scale=49;
  const traffic=create({g:{canvas:{}},world,images:new Map(),getScale:()=>scale,
    project:()=>[0,0],request:key=>requests.push(key),village:town.village});
  const scene={tiles:[],core:true,detail:true};
  traffic.tick(1,true);traffic.add(actors,scene);
  world.area='arcade';traffic.tick(2,false);traffic.add(actors,scene);
  world.area='street';scale=5;traffic.tick(3,false);traffic.add(actors,scene);
  assert.equal(requests.length,0);
  scale=49;traffic.tick(4,false);traffic.add(actors,scene);
  assert.equal(requests.length,fleet.length);assert.equal(actors.length,0);
});
