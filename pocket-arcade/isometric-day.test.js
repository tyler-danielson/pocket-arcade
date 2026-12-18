'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {lightAt,localPick,create}=require('./isometric-day.js');

test('clock lighting interpolates through dawn, shortened midday shadows, sunset and midnight',()=>{
  const clock=hour=>lightAt({minute:hour*60,sunrise:6,sunset:20});
  assert.ok(clock(6).dawn>.95);
  assert.ok(clock(20).dusk>.95);
  assert.equal(clock(13).night,0);
  assert.equal(clock(13).lamps,0);
  assert.ok(clock(7).dx<0&&clock(19).dx>0&&Math.abs(clock(13).dx)<.001);
  assert.equal(clock(0).lamps,1);
  assert.equal(clock(23.99).night,clock(0).night);
  for(let m=1;m<1440;m++){
    const a=clock((m-1)/60),b=clock(m/60);
    for(const k of ['dawn','dusk','night','lamps','sun','dx','dy']){
      assert.ok(Math.abs(a[k]-b[k])<.05,k+' at '+m);
    }
  }
});
test('fixed scenes are independent of clock and offline sample choices skip locked and synthetic copies',()=>{
  for(const mode of ['morning','day','sunset','night']){
    assert.deepEqual(lightAt({town_light:mode,minute:14}),lightAt({town_light:mode,minute:960}));
  }
  const games=[{id:'no',unlocked:false},{id:'copy',synthetic:true},{id:'yes'}];
  assert.equal(localPick(games,new Date()),'yes');
  assert.equal(localPick([],new Date()),null);
});
test('the PC rechecks locks before drawing a feature and keeps stationary indoor scenes cached',()=>{
  let paints=0;
  const world={area:'arcade',games:[{id:'a',unlocked:false},{id:'b',unlocked:true}]};
  const day=create({world,refresh:()=>paints++});
  day.update({daily_game:'a'},false);
  assert.equal(day.id,null);
  day.update({daily_game:'b',minute:900},false);
  assert.equal(day.id,'b');
  assert.equal(paints,1);
  day.update({daily_game:'b',minute:901},false);
  assert.equal(paints,1);
  world.area='street';
  day.update({daily_game:'b',minute:902},false);
  day.update({daily_game:'b',minute:902},false);
  assert.equal(paints,2);
  day.invalidate();
  assert.equal(day.id,null);
  day.update({daily_game:'a',minute:913},true);
  assert.equal(day.id,'a');
  day.update({});
  assert.equal(day.id,null);
});
