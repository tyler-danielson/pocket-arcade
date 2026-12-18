'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {World}=require('./isometric-world');
const {CabinetWalk}=require('./isometric-follow');
const {venues}=require('./isometric-town');
const {createGame,info}=require('./isometric-activities');

function outside(){
  const w=new World({systems:[{id:'sys',name:'Test'}],games:[{id:'first',systemId:'sys',genreId:'test',name:'One'}]});
  Object.assign(w.player,w.doors[0].interact);
  assert.ok(w.useDoor());
  return w;
}

test('Every storefront has its own enterable room, reachable activity and two-way door',()=>{
  const w=outside();
  assert.equal(Object.keys(venues).length,19);
  assert.deepEqual(Object.keys(venues).sort(),Object.keys(info).sort());
  for(const v of Object.values(venues)){
    const door=w.doors.find(d=>d.destination===v.id);
    assert.ok(w.canOccupy(door.interact.x,door.interact.y),v.id);
    Object.assign(w.player,door.interact);
    w.step(0,0,1/30); // release the stick from the previous trip
    const east=door.alongX===false;
    for(let i=0;i<18&&w.area==='street';i++)w.step(east?-1:0,east?0:-1,1/30);
    assert.equal(w.venue,v);
    assert.equal(w.nearbyActivity(),null);
    assert.equal(w.nearbyDoor(),null);
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
    for(const o of v.obstacles){
      assert.equal(w.canOccupy(o.x,o.y),false);
      const bytes=readFileSync(join(__dirname,'isometric-assets','venues',(o.key||v.id)+'.webp'));
      assert.equal(bytes.toString('ascii',8,12),'WEBP');
    }
    for(let i=0;i<36;i++)w.step(0,-1,1/30);
    assert.equal(w.nearbyActivity(),v);
    for(let i=0;i<68&&w.area!== 'street';i++)w.step(0,1,1/30);
    assert.equal(w.area,'street');
    assert.equal(w.player.x,door.x+(east?2.18:0));
    assert.equal(w.player.y,door.y+(east?0:2.18));
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y),v.id);
  }
});

test('Every interior has three unique displays, mapped footprints and a clear two-player aisle',()=>{
  const w=outside(),models=new Set();
  for(const v of Object.values(venues)){
    const props=v.obstacles.filter(p=>p.key);
    assert.equal(props.filter(p=>p.frame).length,3,v.name);
    for(const p of props){
      assert.ok(Math.abs(p.x)+p.w/2<=5&&p.y+p.h/2<=0,p.key);
      assert.ok(Math.abs(p.x)-p.w/2>=1.67,p.key+' near the carpet');
      for(const o of v.obstacles){
        if(o===p)continue;
        assert.ok(Math.abs(p.x-o.x)>=(p.w+o.w)/2||Math.abs(p.y-o.y)>=(p.h+o.h)/2,p.key+' overlaps '+(o.key||'counter'));
      }
      if(!p.frame)continue;
      assert.ok(!models.has(p.key),p.key);
      models.add(p.key);
      const image=readFileSync(join(__dirname,'isometric-assets','venues',p.key+'.webp'));
      assert.equal(image.toString('ascii',12,16),'VP8X');
      for(let j=0;j<2;j++)assert.equal(image.readUIntLE(24+3*j,3)+1,Math.round(p.frame[j]*92),p.key);
    }
    assert.ok(w.jumpTo(v.id));
    assert.equal(w.venue,v);
    for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y,.24));
    for(let y=-.26;y>=-5.6;y-=.1){
      for(const x of [-1.34,0,1.34])assert.ok(w.canOccupy(x,y,.24),v.name+' at '+x+','+y);
    }
  }
  assert.equal(models.size,57);
});

test('Kiosk walks reach every furnished venue and return to the arcade',()=>{
  const w=outside();
  const {Follower}=require('./isometric-follow');
  for(const v of Object.values(venues)){
    assert.ok(w.jumpTo('arcade'));
    const walk=new CabinetWalk(w),follow=new Follower(w);
    for(const location of [v.id,'arcade']){
      assert.ok(walk.accept({id:v.id+'-'+location,location,mode:'walk'}));
      for(let i=0;i<2700&&walk.walking;i++){
        walk.step(0,0,.04);follow.step(0,0,.04);
        if(w.venue)for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
      }
      assert.equal(walk.request.status,'arrived',v.name+' to '+location);
      assert.equal(w.townLocation,location);
    }
  }
});

test('A tablet cabinet request walks out of the lighthouse, crosses town and enters the arcade',()=>{
  const w=outside();
  Object.assign(w.player,w.doors.find(d=>d.destination==='beacon').interact);w.useDoor();
  Object.assign(w.player,{x:0,y:-5.43});
  const walk=new CabinetWalk(w);
  assert.ok(walk.accept({id:'test',game:'first'}));
  for(let i=0;walk.walking&&i<2800;i++)walk.step(0,0,1/30);
  assert.equal(w.area,'arcade');assert.equal(walk.request.status,'arrived');
});

// Win through controls and the simulation clock, without writing internal state.
for(const id of Object.keys(venues))test('Earn a stamp at '+id,()=>{
  let seed=257;
  const stamps=[];
  const {s,input,tick}=createGame(id,{stamp:k=>stamps.push(k),random:()=>((seed=seed*16807%2147483647)/2147483647)});
  function until(test){
    for(let i=0;i<600&&!test();i++)tick(1/60);
    assert.ok(test(),id);
  }
  const go=target=>{
    for(let i=0;i<12&&s.index!==target;i++)input(s.index<target?'right':'left');
    assert.equal(s.index,target);
  };
  const select=()=>input('select');
  const arrows=['up','right','down','left'];
  switch(id){
    case 'sunup':
      for(const n of s.recipe){go(n);select();}
      break;
    case 'solana':
      for(let n=0;n<4;n++){go(s.tiles.indexOf(n));select();go(s.tiles.lastIndexOf(n));select();}
      break;
    case 'copperpot':
      for(let j=0;j<3;j++){go(j);for(let n=0;n<s.stock[j];n++)input('up');}
      select();break;
    case 'bayou':case 'ecc':
      for(const n of s.seq||s.route)input(arrows[n]);
      break;
    case 'bluefin':
      for(let j=0;j<5;j++){until(()=>s.index===s.target);select();}
      break;
    case 'millhouse':
      for(let j=0;j<6;j++){input('left');input('right');}
      break;
    case 'moonlit':
      select();input('right');
      for(const target of s.targets){until(()=>s.heat>=target);select();}
      break;
    case 'vinyl':
      for(let j=0;j<4;j++){select();input('down');}
      assert.ok(s.grid.filter(Boolean).length===4);break;
    case 'cinema':select();input('right');select();select();break;
    case 'books':
      for(let j=0;j<3;j++){
        for(let k=0;k<s.word.length&&s.round===j;k++){
          if(s.tiles[k]===s.word[k])continue;
          go(k);select();go(s.tiles.indexOf(s.word[k],k+1));select();
        }
        assert.equal(s.round,j+1);
      }
      break;
    case 'pizza':
      input('up');assert.equal(s.round,0);select();input('down');
      for(let j=0;j<3;j++){for(const k of s.recipe){go(k);select();}input('up');}
      break;
    case 'bikes':case 'diner':
      select();
      for(let j=0;j<18&&!s.done;j++){
        go(id==='bikes'||s.hot?(s.lane+1)%3:s.lane);
        until(()=>s.done||s.round>j);
      }
      break;
    case 'bakery':
      for(let j=0;j<3;j++){until(()=>Math.abs(s.pointer-s.target)<.04);select();}
      break;
    case 'cafe':
      for(let j=0;j<3;j++){select();until(()=>s.fill>=s.targets[s.round]);select();}
      break;
    case 'clock':
      for(let j=0;j<3;j++){
        for(let k=0;k<Math.floor(s.target/12);k++)input('right');
        for(let k=0;k<s.target%12;k++)input('up');
        select();
      }
      break;
    case 'florist':
      select();
      for(let j=0;j<3;j++){
        until(()=>s.show>s.seq.length*.73+.31);
        for(const k of [...s.seq])input(['up','right','down','left'][k]);
      }
      break;
    case 'beacon':
      for(let j=0;j<9;j++)input('left');
      for(let j=0;j<20;j++){select();input('right');}
      break;
  }
  assert.equal(s.won,true);
  assert.deepEqual(stamps,[id]);
});

test('Harbor venues have distinct front doors and address-free kiosk directions',()=>{
  const w=outside();
  const keys=['sunup','solana','copperpot','bayou','bluefin','millhouse','moonlit','ecc'];
  for(const id of keys){
    const site=w.townPlan.locations.find(d=>d.id===id);
    assert.doesNotMatch(site.description,/^\d+ /);
    assert.ok(site.description.includes(venues[id].game));
    const d=w.doors.find(d=>d.destination===id);
    assert.equal(d.alongX,!['copperpot','bluefin','bayou','millhouse'].includes(id));
    assert.deepEqual(site.entry,{x:d.x,y:d.y});
    assert.equal(w.destination(id).area,id);
  }
});

test('Incorrect tapas pairs hide again and the player can recover',()=>{
  const {s,input,tick}=createGame('solana',{random:()=>.999});
  input('select');input('right');input('select');
  assert.equal(s.peek,1);
  assert.equal(s.found.size,0);
  tick(1);
  assert.equal(s.peek,-1);
  input('select');input('down');input('select');
  assert.equal(s.found.size,2);
});

test('Crashing in the bike race ends play without a stamp',()=>{
  const {s,tick,input}=createGame('bikes',{random:()=>.45});
  input('select');
  for(let i=0;i<200;i++)tick(.05);
  assert.equal(s.done,true);assert.equal(s.won,false);assert.equal(s.errors,3);
});
