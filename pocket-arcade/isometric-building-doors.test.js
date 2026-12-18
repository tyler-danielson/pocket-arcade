'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world');
const {motion,venues}=require('./isometric-town');
const {Follower,CabinetWalk}=require('./isometric-follow');

function sidewalk(){
  const w=new World(null,'themed');
  assert.ok(w.jumpTo('bridge'));
  return w;
}
const buildings=['arcade','home',...Object.keys(venues)];
for(const id of buildings){
  test(id+' lets P2 visit alone, return on idle and follow P1 through doors',()=>{
    const w=sidewalk(),follower=new Follower(w),m=motion();
    const outside=w.doors.find(d=>d.destination===id);
    for(const dest of [id,'street']){
      const d=w.doors.find(d=>d.destination===dest),east=d.alongX===false;
      const dx=east?-1:0,dy=east?0:-d.side;
      const origin=w.area,primary={...w.player};
      Object.assign(w.player2,d.interact);
      follower.step(0,0,.04);
      for(let i=0;i<32;i++)follower.step(dx,dy,.04);
      assert.equal(w.area,origin,'P2 cannot pull both players through');
      assert.deepEqual(w.player,primary);
      assert.equal(w.player2Area,dest,'P2 crossed independently');
      assert.deepEqual(w.visitors,[w.player]);
      assert.equal(w.player2Door,d);
      assert.equal(w.returnDoor.destination,origin);
      assert.ok(w.canOccupy(w.player2.x,w.player2.y,undefined,w.player2Area));
      const parked={...w.player2};
      for(let i=0;i<49;i++)follower.step(0,0,.04);
      assert.equal(w.player2Area,dest);
      assert.equal(w.player2.x,parked.x);
      assert.equal(w.player2.y,parked.y);
      for(let i=0;i<600&&!w.together;i++)follower.step(0,0,.04);
      assert.equal(w.player2Area,origin,'P2 walked back');
      assert.deepEqual(w.player,primary);
      assert.deepEqual(w.visitors,[w.player,w.player2]);

      Object.assign(w.player,east?{x:d.x+1.84,y:d.y+.39}:{x:d.x+.39,y:d.y+d.side*1.84});
      w.rejoinPlayer2(d.side);
      w.step(0,0,.04);
      assert.equal(w.nearbyDoor(),d);
      for(let i=0;i<10&&w.area!==dest;i++){w.step(dx,dy,.04);m.update(w,.04,false);}
      assert.equal(w.area,dest,'P1 walks through the arrows without a button');
      assert.equal(m.opening(dest===id?'street':id),1,'far side already open');
      if(dest==='street')assert.equal(w.player.x,outside.x+(outside.alongX===false?2.18:0));
      for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
      for(let i=0;i<26;i++){w.step(0,0,.04);follower.step(0,0,.04);m.update(w,.04,false);}
      assert.equal(m.opening(dest===id?'street':id),0,'closes behind both players');
    }
  });
}

test('each visitor can cross every arcade entrance independently and reunite in place',()=>{
  const w=sidewalk(),m=motion();
  const arcades=w.doors.filter(d=>d.destination==='arcade');
  assert.equal(arcades.length,6);
  for(const d of arcades){
    const id=d.key||'arcade';
    Object.assign(w.player,{x:d.x,y:d.y+3.3});
    Object.assign(w.player2,d.interact);
    m.update(w,.45,false);
    for(const other of arcades)assert.equal(m.opening(other.key||'arcade'),other===d?1:0);
    w.walkPlayer(w.player2,0,0,.04);
    w.walkPlayer(w.player2,0,-1,.08);
    assert.equal(w.area,'street');
    assert.equal(w.player2Area,'arcade');
    assert.equal(w.player2Site,id);
    assert.equal(w.player2Door,d);
    const waiting={...w.player2};
    Object.assign(w.player,d.interact);
    w.step(0,0,.04);w.step(0,-1,.08);
    assert.equal(w.townLocation,id);
    assert.equal(w.together,true);
    assert.deepEqual(w.player2,waiting);
    m.update(w,.04,false);
    assert.equal(m.opening('street'),1);
    Object.assign(w.player2,w.doors[0].interact);
    w.walkPlayer(w.player2,0,0,.04);
    w.walkPlayer(w.player2,0,-1,.08);
    assert.equal(w.area,'arcade');
    assert.equal(w.player2Area,'street');
    assert.equal(w.player2.x,d.x);
    assert.equal(w.player2.y,d.y+2.18);
    Object.assign(w.player,w.doors[0].interact);
    w.step(0,0,.04);w.step(0,-1,.08);
    assert.equal(w.arrivalDoor,d);
    assert.equal(w.player.x,d.x);assert.equal(w.player.y,d.y+2.18);
    m.update(w,.04,false);assert.equal(m.opening(id),1);
    for(let i=0;i<24;i++)m.update(w,.05,false);
    assert.equal(m.opening(id),0);
  }
});

test('idle players, passing pedestrians and kiosk path segments do not enter shops',()=>{
  const w=sidewalk(),follow=new Follower(w);
  for(const d of w.doors){
    const east=d.alongX===false;
    const pos=east?{x:d.x+.88,y:d.y}:{x:d.x,y:d.y+.88};
    for(const [dx,dy,automatic] of [[0,0,false],[1,0,false],[1,-.18,false],[0,1,false],[0,-1,true]]){
      Object.assign(w.player,pos);w.step(east?dy:dx,east?dx:dy,.08,automatic);
      assert.equal(w.area,'street',d.destination);
    }
    w.rejoinPlayer2();
    Object.assign(w.player2,pos);
    follow.step(east?0:1,east?1:0,.04);
    assert.equal(w.player2Area,'street');
    assert.equal(w.area,'street');
  }
});

test('holding an angled direction through the arcade cannot cause a return trip',()=>{
  const w=sidewalk(),d=w.doors.find(d=>d.destination==='arcade');
  Object.assign(w.player,d.interact);
  for(let i=0;i<80;i++)w.step(.42,-.82,.04);
  assert.equal(w.area,'arcade');assert.equal(w.player.y,-8+2.18);
  w.step(0,0,.04);
  for(let i=0;i<80;i++)w.step(0,-1,.04);
  assert.equal(w.area,'street');assert.equal(w.player.y,2.18);
});

test('two held controllers cannot take turns pulling each other back through the arcade door',()=>{
  const w=new World(null,'themed'),follower=new Follower(w);
  let changes=0;
  for(let frame=0;frame<165;frame++){
    const area=w.area;
    w.step(0,-1,.04);
    follower.step(0,-1,.04);
    if(w.area!==area)changes++;
  }
  assert.equal(changes,1);
  assert.equal(w.area,'street');
  follower.step(0,0,.04);
  for(let frame=0;frame<22;frame++)follower.step(0,-1,.04);
  assert.equal(w.area,'street','P1 stays outside when P2 goes back inside');
  assert.equal(w.player2Area,'arcade');
});

test('a second visitor holds an entrance, then reversing the close animation opens it',()=>{
  const w=sidewalk(),m=motion();
  const d=w.doors.find(d=>d.destination==='pizza');
  const tick=(dt,reduced=false)=>{m.update(w,dt,reduced);return m.opening('pizza');};
  assert.equal(tick(.04),0);
  Object.assign(w.player,d.interact);
  const partially=tick(.15);assert.ok(partially>0&&partially<1);
  Object.assign(w.player2,d.interact);w.player.x+=4;
  assert.equal(tick(.38),1);
  w.player2.y+=2;assert.equal(tick(.29),1);
  const closing=tick(.15);assert.ok(closing>0&&closing<1);
  Object.assign(w.player2,d.interact);assert.ok(tick(.06)>closing);
  assert.equal(tick(.01,true),1);
  w.player2.y+=2;assert.equal(tick(.01,true),0);
});

test('kiosk walks still reach every building',()=>{
  for(const id of buildings){
    const w=sidewalk(),walk=new CabinetWalk(w);
    const d=w.doors.find(d=>d.destination===id);
    Object.assign(w.player,d.alongX===false?{x:d.x+2.18,y:d.y}:{x:d.x,y:d.y+2.18});w.rejoinPlayer2();
    assert.ok(walk.accept({id:'walk-'+id,location:id,mode:'walk'}));
    for(let i=0;i<220&&walk.walking;i++)walk.step(0,0,.04);
    assert.equal(walk.request.status,'arrived',id);
    assert.equal(w.area,id);
  }
});

test('P2 can use stairs alone and walk back to the original floor',()=>{
  const w=new World(null,'themed'), f=new Follower(w);
  for(const area of ['arcade','underground','home']){
    assert.ok(w.jumpTo(area+':stairs'));
    const door=w.doors.find(d=>d.stair);
    assert.ok(door,area);
    Object.assign(w.player2,door.interact);
    const start={...w.player};
    for(let i=0;i<10&&w.together;i++)f.step(0,-door.side,.04);
    assert.equal(w.player2Area,door.destination);
    assert.equal(w.area,area);
    assert.deepEqual(w.player,start);
    for(let i=0;i<150&&!w.together;i++)f.step(0,0,.04);
    assert.equal(w.player2Area,area);
    assert.equal(w.together,true);
    assert.deepEqual(w.player,start);
  }
});

test('a solo exit leaves the primary cabinet and camera anchor in place, then walks back in',()=>{
  const w=new World(null,'themed'),f=new Follower(w);
  Object.assign(w.player,{x:-.98,y:1.71});
  Object.assign(w.player2,{x:-2.15,y:2.38});
  const origin={...w.player},areas=[w.player2Area];
  // Recorded P2 directions at the arcade, in screen coordinates.
  for(const [x,y,seconds] of [[0,-1,.43],[1,-1,1.64],[1,0,.74],[1,1,.42],[1,0,.29],[1,-1,.88],[1,0,.01],[0,0,6]]){
    const v=Math.abs(x)===Math.abs(y)?y:y*Math.sqrt(3);
    const dx=x+v,dy=v-x,len=Math.hypot(dx,dy)||1;
    for(let t=0;t<seconds;t+=1/60){
      const before={...w.player2};
      f.step(dx/len,dy/len,Math.min(seconds-t,1/60));
      if(areas.at(-1)!==w.player2Area)areas.push(w.player2Area);
      else assert.ok(Math.hypot(w.player2.x-before.x,w.player2.y-before.y)<.064,'no teleport on idle');
      assert.equal(w.area,'arcade');
      assert.deepEqual(w.player,origin);
    }
  }
  assert.deepEqual(areas,['arcade','street','arcade']);
  assert.equal(f.mode,'following');
  assert.ok(Math.hypot(w.player.x-w.player2.x,w.player.y-w.player2.y)<1.8);
});

test('P2 can interrupt a return, move on the street and follow P1 to a new floor',()=>{
  const w=new World(null,'themed'),f=new Follower(w);
  Object.assign(w.player2,w.doors[0].interact);
  f.step(0,-1,.06);
  for(let i=0;i<25;i++)f.step(0,1,.06);
  assert.equal(w.player2Area,'street');
  const far=w.player2.y;
  for(let i=0;i<38;i++)f.step(0,0,.06);
  assert.equal(f.mode,'returning');
  assert.ok(w.player2.y<far);
  const midway=w.player2.y;
  f.step(0,1,.06);
  assert.equal(f.mode,'manual');
  assert.ok(w.player2.y>midway);
  const stair=w.doors.find(d=>d.stair);
  Object.assign(w.player,stair.interact);
  assert.ok(w.useDoor());
  const leader={...w.player},waiting={...w.player2};
  for(let i=0;i<30;i++)f.step(0,0,.06);
  assert.equal(w.player2Area,'street');
  assert.equal(w.player2.y,waiting.y);
  const floors=['street'];
  for(let i=0;i<1200&&!w.together;i++){
    f.step(0,0,.04);
    if(w.player2Area!==floors.at(-1))floors.push(w.player2Area);
  }
  assert.deepEqual(floors,['street','arcade',stair.destination]);
  assert.deepEqual(w.player,leader);
});

test('matching floor plans at different branches stay separate until P2 crosses town',()=>{
  const w=sidewalk(),f=new Follower(w);
  const [first,second]=w.doors.filter(d=>d.destination==='arcade');
  Object.assign(w.player2,second.interact);
  assert.ok(w.useDoor(w.player2));
  Object.assign(w.player,first.interact);
  assert.ok(w.useDoor());
  assert.equal(w.area,w.player2Area);
  assert.notEqual(w.arcadeSite,w.player2Site);
  assert.equal(w.together,false);
  assert.equal(w.visitors.length,1);
  const leader={...w.player};
  for(let i=0;i<300&&w.player2Area!=='street';i++)f.step(0,0,.04);
  assert.equal(w.player2Area,'street');
  assert.equal(w.returnDoor,first);
  assert.equal(w.player2.x,second.x);
  for(let i=0;i<4000&&!w.together;i++)f.step(0,0,.04);
  assert.equal(w.together,true);
  assert.equal(w.player2Site,w.arcadeSite);
  assert.deepEqual(w.player,leader);
});
