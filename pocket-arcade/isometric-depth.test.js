'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {create}=require('./isometric-snow.js');
const {mainLines,outerLine,roadCrew}=require('./isometric-traffic.js');
const {village}=require('./isometric-town.js');

function bank(){
  const s=create({g:{canvas:{clientWidth:960,clientHeight:720}},
    project:(x,y)=>[480+(x-y)*45,360+(x+y)*26],getScale:()=>45,
    world:{area:'street',canOccupyTerrain:()=>true}});
  for(let i=-31;i<=31;i++)s.tools.snow.plow(-1.25,i/8,0,-1,.94);
  assert.ok(s.tools.snow.at(0,0)>.75);
  return s;
}

test('the projected bank hides boots behind a tile seam but leaves the near player visible',()=>{
  // Use the real mesh and visibility pass with a recording canvas.
  const fs=require('node:fs'),vm=require('node:vm');
  const noop=()=>{},paint={clearRect:noop,fillRect:noop,beginPath:noop,moveTo:noop,
    lineTo:noop,closePath:noop,fill:noop,stroke:noop,createLinearGradient:()=>({addColorStop:noop})};
  class Path {
    points=[];
    rect(){} addPath(){} moveTo(){} closePath(){}
    lineTo(x,y){this.points.push([x,y]);}
  }
  const context={window:{},Path2D:Path,document:{createElement:()=>{
    const canvas={getContext:()=>({...paint,canvas})};return canvas;
  }}};
  vm.runInNewContext(fs.readFileSync(require.resolve('./isometric-shovel.js'),'utf8'),context);
  const field=context.window.ArcadeShovel.terrain(),D=Math.SQRT1_2;
  for(let i=-26;i<=26;i++)field.plow(D*(i*.1-1.25),D*(-i*.1-1.25),D,-D,.94);
  const records=[],g={canvas:{clientWidth:960,clientHeight:720},
    save:noop,restore:noop,clip:path=>records.push(path)};
  field.draw(g,0,0,10,noop);
  for(const scale of [22,48,83]){
    for(const f of [-.25,.59]){
      const actor={item:{x:f,y:f,moving:false},draw:noop};
      const project=(x,y)=>[480+(x-y)*scale,360+(x+y-2*f)*scale/Math.sqrt(3)];
      records.length=0;
      field.occlude(g,project,scale,[actor]);
      actor.draw();
      if(f>0){assert.equal(records.length,0);continue;}
      assert.equal(records.length,1);
      const top=records[0].points.find(([x])=>x===480)[1];
      assert.ok(top<360-.24*scale&&top>360-1.2*scale,'cover the legs, keep the face visible');
    }
  }
});

test('a player and a respawned pedestrian cut narrow paths across a raised bank',()=>{
  for(const reduced of [false,true]){
    const s=bank(),p={x:-1,y:0,moving:true},trailKey={};
    const field=s.tools.snow;
    const outer=field.at(0,-1.5);
    for(let i=0;i<=18;i++){
      p.x=-1+i/9;
      s.tick(i/30,true,true,false,reduced);
      s.follow([{item:p},{item:{x:p.x,y:1.5,moving:true,index:3,trailKey}}],[]);
    }
    assert.ok(field.at(0,0)<.2&&field.at(0,1.5)<.2);
    assert.equal(field.at(0,-1.5),outer);
    assert.ok(field.at(0,.7)>.55);
    if(reduced)assert.equal(s.particles,0);
  }
});

test('a car and a bus compress the bank between their tire ruts, leaving the rest intact',()=>{
  for(const bus of [false,true]){
    const s=bank(),field=s.tools.snow,width=bus?1.05:.78;
    const car={width,half:bus?2.48:1.6,bus};
    const outside=field.at(0,2);
    for(let i=0;i<=22;i++){
      car.pos={x:-1.5-car.half*.91+i*.13,y:0,dx:1,dy:0};
      s.tick(i*.04,true,true,false,false);
      s.follow([],[{vehicles:[car]}]);
    }
    assert.ok(field.at(0,0)<field.bed);
    assert.ok(field.at(0,.8*width)<.1&&field.at(0,-.8*width)<.1);
    assert.equal(field.at(0,2),outside);
    assert.ok(field.at(0,width+.6)>field.bed);
    const after=field.stats();
    s.tick(1,true,true,false,false);s.follow([],[{vehicles:[car]}]);
    assert.deepEqual(field.stats(),after);
  }
});

test('teleports, stale movement and indoor transitions never carve between positions',()=>{
  const s=bank(),p={x:-1,y:0,moving:true},field=s.tools.snow;
  const old=field.stats();
  for(const [t,x,outside] of [[0,-1,true],[.05,1,true],[.7,.38,true],[.74,-.4,false],[.78,-.45,true]]){
    p.x=x;s.tick(t,outside,true,false,false);
    if(outside)s.follow([{item:p}],[]);
  }
  assert.deepEqual(field.stats(),old);
});

test('clear and winter traffic use the quieter schedules, with service on every route',()=>{
  const routes=[...mainLines(),outerLine(village,4,6,0)];
  for(const covered of [false,true]){
    for(const r of routes)roadCrew(r,covered);
    assert.deepEqual(routes.map(r=>r.vehicles.length),[3,5,5,6,7]);
    assert.deepEqual(routes.map(r=>r.vehicles.filter(c=>c.bus).length),[1,1,1,1,2]);
    for(const r of routes)assert.equal(r.vehicles.filter(c=>c.plow).length,Number(covered));
  }
});
