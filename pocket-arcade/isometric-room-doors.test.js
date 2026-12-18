'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {motion}=require('./isometric-town.js');
const {CabinetWalk,Follower}=require('./isometric-follow.js');

function catalog(size=6){
  const systems=Array.from({length:size},(_,i)=>({id:'sys'+i,name:'System '+i}));
  const genres=['classics','puzzle','racing','sports','action','adventure'];
  const games=systems.map(({id},i)=>({systemId:id,id:'game'+i,name:'Game '+i,genreId:genres[i%6]}));
  return {systems,games};
}

function place(p,d,dist,across=0){
  p.x=d.x+(d.alongX?across:dist);
  p.y=d.y+(d.alongX?dist:across);
}

for(const area of ['arcade','sky','underground','home','upper','basement']){
  test(area+' has separate automatic doors that match its room openings',()=>{
    const w=new World(catalog(),'themed'),m=motion();
    assert.ok(w.jumpTo(area+':hall'));
    const floor=w.stairFloor,doors=floor.interiorDoors.filter(d=>d.room);
    const fixtures=w.floorPlans.find(f=>f.area===area).fixtures.filter(d=>d.kind==='door');
    assert.equal(doors.length,2);
    assert.equal(doors.length,floor.rooms.length);
    assert.equal(doors.length,fixtures.length);
    m.update(w,.02,false);
    for(const [i,d] of doors.entries()){
      const box=fixtures[i];
      assert.ok(w.canOccupy(d.x,d.y));
      assert.equal(d.alongX,box.w>box.h);
      assert.equal(d.half,Math.max(box.w,box.h)/2);
      assert.ok(Math.hypot(d.x-box.x-box.w/2,d.y-box.y-box.h/2)<1e-6);
      const tick=(dt=.1)=>{m.update(w,dt,false);return m.opening(d.key);};
      place(w.player,d,0,d.half+1);
      assert.equal(tick(),0,'walking beside the wall should not open the door');
      place(w.player,d,-1.6);
      const partial=tick();assert.ok(partial>0&&partial<1);
      assert.equal(m.opening('stairHall'),0);
      assert.equal(m.opening(doors[1-i].key),0);
      place(w.player,d,0,d.half-.4);
      assert.equal(tick(.01),1);
      assert.equal(w.nearbyDoor(),null);
      place(w.player,d,3);
      place(w.player2,d,.2);
      assert.equal(tick(.9),1);
      place(w.player2,d,3);
      assert.equal(tick(.3),1);
      const closing=tick();assert.ok(closing>0&&closing<1);
      place(w.player2,d,1.5);assert.ok(tick()>closing);
      place(w.player2,d,3);
      assert.equal(tick(1),0);
      place(w.player2,d,-1.75);m.update(w,.01,true);assert.equal(m.opening(d.key),1);
      w.jumpTo(area+':hall');tick(1);
    }
  });

  test(area+' kiosk walks enter and leave every game room through open doors',()=>{
    const w=new World(catalog(),'themed'),m=motion();
    assert.ok(w.jumpTo(area+':hall'));
    const walk=new CabinetWalk(w),follower=new Follower(w);
    m.update(w,.04,false);
    for(const d of w.stairFloor.interiorDoors.filter(d=>d.room)){
      for(const goal of [d.room.id,'hall']){
        let crossed=false;
        const roomId=area+':'+goal;
        assert.ok(walk.accept({id:d.key+goal,roomId,mode:'walk'}));
        for(let i=0;i<900&&walk.walking;i++){
          walk.step(0,0,.04);follower.step(0,0,.04);m.update(w,.04,false);
          for(const p of [w.player,w.player2]){
            const dx=Math.abs(p.x-d.x),dy=Math.abs(p.y-d.y);
            if((d.alongX?dy:dx)<.45&&(d.alongX?dx:dy)<d.half){
              if(p===w.player)crossed=true;
              assert.equal(m.opening(d.key),1);
            }
          }
        }
        assert.ok(crossed,roomId);
        assert.equal(walk.request.status,'arrived');
        assert.equal(w.currentRoomId,roomId);
      }
      for(let i=0;i<50;i++){follower.step(0,0,.04);m.update(w,.04,false);}
      assert.equal(m.opening(d.key),0);
    }
  });
}

test('expanded house wings and all four arcade wall orientations respond independently',()=>{
  const w=new World(catalog(24),'system'),m=motion();
  for(const area of ['arcade','home']){
    assert.ok(w.jumpTo(area+':hall'));
    const doors=w.stairFloor.interiorDoors.filter(d=>d.room);
    assert.equal(doors.length,w.stairFloor.rooms.length);
    if(w.houseFloor)assert.ok(doors.length>2);
    else assert.equal(new Set(doors.map(d=>d.room.entrance.edge)).size,4);
    for(let i=0;i<doors.length;i++){
      const a=doors[i],b=doors[(i+1)%doors.length];
      place(w.player,a,0);place(w.player2,b,0);m.update(w,.04,false);
      assert.equal(m.opening(a.key),1);
      assert.equal(m.opening(b.key),1);
    }
    assert.ok(w.jumpTo('bridge'));m.update(w,.04,false);
    assert.ok(doors.every(d=>m.opening(d.key)===0));
  }
});
