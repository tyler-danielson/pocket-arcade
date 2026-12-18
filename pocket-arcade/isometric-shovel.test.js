'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {terrain,create,sites,BASE}=require('./isometric-shovel.js');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const outside=()=>{
  const w=new World({systems:[],games:[]});w.area='street';return w;
};
const conserved=s=>{
  const {cleared,piled}=s.stats();
  assert.ok(Math.abs(cleared-piled)<.0001,`moved ${cleared} but found ${piled}`);
};

test('the blade exposes paving, builds banks, and moves the same mound again',()=>{
  const s=terrain();
  for(let j=0;j<32;j++)s.push(j/8,0,1,0);
  conserved(s);
  assert.equal(s.at(2,.1),0);
  assert.ok(s.at(4.12,0)>BASE);
  assert.ok(s.stats().peak>BASE*2);
  const old=s.stats();
  assert.equal(s.push(2,0,1,0),0);
  assert.deepEqual(s.stats(),old);
  for(let j=32;j<48;j++)s.push(j/8,0,1,0);
  assert.equal(s.at(4.12,0),0);
  assert.ok(s.at(6.12,0)>BASE);
  conserved(s);
});
test('diagonal passes conserve snow across negative coordinates, corners and neighboring tiles',()=>{
  const s=terrain(),d=Math.SQRT1_2;
  for(let i=-45;i<62;i++)s.push(i*.08,i*.08,d,d);
  for(let j=62;j>10;j--)s.push(j*.08,4.9,-1,0);
  assert.equal(s.at(-.51,-.51),0);assert.equal(s.at(2.84,2.84),0);
  assert.ok(s.stats().patches>4);conserved(s);
});
test('solid destinations block displacement and contain the edge of a pile',()=>{
  const s=terrain((x,y)=>x<.3);
  assert.equal(s.push(.4,0,1,0),0);
  for(let j=-25;j<4;j++)s.push(j*.09,0,1,0);
  conserved(s);assert.ok(s.at(.5,0)<=BASE+.001);
});
test('a deep bank squeezed into a narrow dead end stays visible and retains its volume',()=>{
  const s=terrain((x,y)=>x<.65&&Math.abs(y)<.78);
  for(let i=-60;i<9;i++)s.push(i/8,0,1,0);
  assert.ok(s.stats().piled>1);
  assert.ok(s.stats().peak<=1.8);
  conserved(s);
});
test('the shovels sit in accessible spaces away from doors and transit stops',()=>{
  const w=outside();
  for(const [x,y] of sites){
    Object.assign(w.player,{x,y});
    assert.ok(w.canOccupy(x,y,.4,'street'),[x,y].join());
    assert.ok(!w.nearbyDoor()&&!w.nearbyBus(),[x,y].join());
  }
  for(let i=5;i<14;i++){
    const b=town.village.block(i,-5);
    assert.ok(w.canOccupy(b.x+16.15,b.y+10.62,.35,'street'));
  }
});
test('players can share a street but never the same shovel, drop, and pick up again',()=>{
  const world=outside(),a=create({world,puff:()=>{}});
  const [x,y]=sites[0];
  for(const p of world.visitors)Object.assign(p,{x,y,moving:false});
  a.update(true,false);assert.ok(a.toggle(0));assert.ok(!a.toggle(1));
  assert.ok(a.toggle(0));assert.ok(a.toggle(1));
  for(let i=1;i<16;i++){
    Object.assign(world.player2,{x:x+.1*i,moving:true});a.update(true,true);
  }
  assert.ok(a.snow.stats().cleared>.1);
  const prev=a.snow.stats();a.update(true,true);assert.deepEqual(a.snow.stats(),prev);
  world.player2.x+=10;a.update(true,false);assert.deepEqual(a.snow.stats(),prev);
  world.area='arcade';a.update(true,false);assert.ok(!a.held(1)&&!a.nearby());
  world.area='street';a.update(true,false);assert.ok(a.nearby(0));
  a.update(false,false);assert.equal(a.snow.stats().patches,0);assert.equal(a.toggle(),false);
});
test('long walks bound the material cache',()=>{
  const s=terrain();
  for(let i=0;i<90;i++)s.push(i*8,0,1,0);
  assert.ok(s.stats().patches<=96);
});
