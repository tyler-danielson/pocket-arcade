'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readPads,edgeMarker}=require('./isometric-players.js');
const pad=(axes=[0,0],pressed=[])=>({connected:true,axes,buttons:Array.from({length:17},(_,i)=>({pressed:pressed.includes(i)}))});

test('two sticks and D-pads keep their own station, including empty controller slots',()=>{
  let input=readPads([pad([1,0],[0]),pad([0,-1],[1])]);
  assert.equal(input.primary.x,1);assert.equal(input.primary.y,0);assert.equal(input.primary.action,true);
  assert.equal(input.secondary.x,0);assert.equal(input.secondary.y,-1);assert.equal(input.secondary.back,true);
  input=readPads([null,pad([0,0],[15,0])]);
  assert.equal(input.primary.connected,false);assert.equal(input.primary.action,false);
  assert.equal(input.secondary.x,1);assert.equal(input.secondary.connected,true);
  assert.equal(readPads([pad([.04,-.09])]).primary.x,0);
  assert.equal(readPads([pad([.04,-.09])]).primary.y,0);
});

test('off-screen marker points toward all eight directions and remains within the visible inset',()=>{
  for(const [w,h] of [[1920,1080],[800,480]]){
    for(const [dx,dy] of [[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1],[0,-1],[1,-1]]){
      const cx=w/2,cy=h/2-2,point=[cx+dx*10000,cy+dy*10000],marker=edgeMarker(point,w,h);
      assert.ok(marker.x>=44-.001&&marker.x<=w-44+.001);
      assert.ok(marker.y>=90-.001&&marker.y<=h-94+.001);
      assert.ok(Math.abs(marker.angle-Math.atan2(dy,dx))<1e-9);
    }
    assert.equal(edgeMarker([w/2,h/2],w,h),null);
  }
  assert.equal(edgeMarker([NaN,10],800,480),null);
});

test('a separate floor keeps P2 at the screen edge in the direction of the door',()=>{
  assert.equal(edgeMarker([420,238],800,480),null);
  assert.deepEqual(edgeMarker([420,238],800,480,true),{x:716,y:238,angle:0});
  assert.ok(edgeMarker([400,238],800,480,true).y<238);
});
