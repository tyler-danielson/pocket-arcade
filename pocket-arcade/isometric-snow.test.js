'use strict';
const assert=require('node:assert/strict'),test=require('node:test');
const snow=require('./isometric-snow.js');

function scene(){
  return snow.create({g:{canvas:{clientWidth:1280,clientHeight:720}},
    project:(x,y)=>[600+(x-y)*45,340+(x+y)*26],getScale:()=>45});
}
test('a sole displaces powder into a rim on both sides of a tile seam',()=>{
  const a=snow.field();
  a.tick(0,true);
  const fresh=a.press(0,0,1,0);
  assert.ok(fresh>10);
  for(const side of [-1,1]){
    assert.ok(a.at(.06,side*.02)<0);
    assert.ok(a.at(.06,side*.12)>0);
    assert.equal(a.at(.06,side*.29),0);
  }
  assert.ok(a.press(0,0,1,0)<.01,'no second spray from compressed snow');
  assert.ok(a.at(-.11,0)<0);
  a.tick(25,true);
  assert.equal(a.size,0);
});

test('players and recreated pedestrians leave alternating steps, never a teleport line',()=>{
  const a=scene(),p={x:0,y:0,moving:true},trailKey=[];
  function advance(t,x){
    a.tick(t,true,true,true,false);
    p.x=x;
    a.follow([{item:p},{item:{x,y:2,index:4,trailKey,moving:true}}],[]);
  }
  advance(0,0);advance(.14,.48);advance(.28,.96);
  assert.ok(a.particles>0);
  for(const y of [0,2]){
    assert.ok(a.map.at(.06,y+.115)<0);
    assert.ok(a.map.at(.48,y-.115)<0);
    assert.equal(a.map.at(.06,y-.115),0);
  }
  const size=a.map.size;
  advance(.36,5.1);advance(1,5.1);
  assert.equal(a.map.size,size);
  assert.equal(a.particles,0);
  assert.equal(a.map.at(3,0),0);
});

test('a turning car cuts two continuous paths and throws no more powder at a red light',()=>{
  const a=scene(),car={width:1,half:1};
  function drive(t,x,y=0,h=0){
    const dx=Math.cos(h),dy=Math.sin(h);
    car.pos={x:x+dx*.59,y:y+dy*.59,dx,dy};
    a.tick(t,true,true,true,false);
    a.follow([],[{vehicles:[car]}]);
  }
  for(let i=0;i<=6;i++)drive(i*.1,i*.45);
  for(let x=.05;x<2.7;x+=.05){
    assert.ok(a.map.at(x,-.8)<0);
    assert.ok(a.map.at(x,.8)<0);
    assert.equal(a.map.at(x,0),0);
  }
  for(let i=1;i<=12;i++){
    const h=i*Math.PI/24;
    drive(.6+i*.1,2.7+2*Math.sin(h),2-2*Math.cos(h),h);
  }
  for(const x of [3.9,5.5])assert.ok(a.map.at(x,2)<0);
  for(let i=0;i<10;i++)drive(1.9+i*.1,4.7,2,Math.PI/2);
  assert.equal(a.particles,0);
});

test('snow stays outdoors, fills in faster during flurries and has a bounded memory budget',()=>{
  const a=scene();
  a.tick(0,true,true,false,false);
  for(let i=0;i<300;i++)a.map.press(i*4+.5,1,1,0);
  assert.ok(a.map.size<=56);
  assert.equal(a.map.at(.56,1),0);
  a.tick(26,false,true,false,false);
  assert.ok(a.map.size>0);
  a.tick(27,true,true,false,true);
  assert.equal(a.map.size,0);
  a.follow([{item:{x:0,y:0,moving:true}}],[]);
  assert.equal(a.particles,0);
  a.tick(28,true,true,true,false);
  a.map.press(1,1,1,0);
  a.tick(29,true,false,false,false);
  assert.equal(a.map.size,0);
});
