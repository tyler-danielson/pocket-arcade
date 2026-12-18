'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {CabinetWalk,Follower}=require('./isometric-follow.js');
const {RUN,RISE}=require('./isometric-house.js');
const ids='c64 dice dreamcast fbneo gba mame megadrive mrboom naomi nes pcengine prboom pygame sdlpop snes steam switch n64'.split(' ');
function house(){
  const systems=ids.map(id=>({id,name:id}));
  const games=ids.map(id=>({id:'game-'+id,name:id,systemId:id,genreId:'classics',unlocked:true}));
  const w=new World({systems,games});
  for(const dest of ['street','home']){
    Object.assign(w.player,w.doors.find(d=>d.destination===dest).interact);
    assert.ok(w.useDoor());
  }
  w.step(0,0,1/30);
  return w;
}

test('each system has a single TV and a clear route from the central landing',()=>{
  const w=house();
  assert.deepEqual(w.home.stations.map(st=>st.systemId).sort(),[...ids].sort());
  for(const f of Object.values(w.home.floors)){
    w.area=f.id;
    assert.equal(f.rooms.length,2);
    for(const r of f.rooms){
      assert.equal(r.stations.length,3);
      assert.ok(w.canOccupy(r.partition,-5.25));
      assert.ok(!w.canOccupy(r.partition,-7.5));
      for(const tv of r.stations){
        Object.assign(w.player,tv.interact);
        assert.equal(w.houseRoom,r);
        assert.equal(w.nearbyStation(),tv);
      }
    }
    for(let x=-15;x<=15;x+=.1)assert.ok(w.canOccupy(x,-5.25));
  }
});

test('the house and arcade share a side-by-side landing and open approaches',()=>{
  const w=house();
  w.setLayoutMode('themed');
  for(const f of [w.home.floors.home,w.levels.arcade]){
    w.area=f.id;
    const [a,b]=f.stairs;
    assert.ok(a.up&&!b.up);
    assert.equal(a.start,b.start);
    assert.equal(a.side,b.side);
    assert.ok(Math.abs(b.x-a.x-2.7)<1e-6);
    for(let x=a.x;x<=b.x;x+=.08)assert.ok(w.canOccupy(x,a.start+.55));
    for(const d of f.stairs){
      assert.equal(d.steps,6);
      assert.ok(!w.canOccupy(d.x,d.y-.16));
      assert.ok(w.canOccupy(d.x,d.start));
      assert.equal(w.doorsFor(d.destination).find(s=>s.destination===f.id).x,d.x);
    }
  }
});
for(const target of ['upper','basement']){
  test('walk to '+target+', turn around on the stairs and return with P2',()=>{
    const w=house(),follow=new Follower(w);
    for(const dest of [target,'home']){
      const d=w.doors.find(d=>d.destination===dest),start=w.area,mid=d.y+d.side*RUN/2;
      Object.assign(w.player,{x:d.x,y:mid});w.rejoinPlayer2();
      for(const p of [w.player,w.player2])assert.ok(Math.abs(w.heightAt(p)-(d.up?1:-1)*RISE/2)<1e-6);
      assert.ok(!w.canOccupy(d.x+1.2,mid));
      function step(direction){
        w.step(0,direction,1/30);follow.step(0,0,1/30);
        for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y),w.area+' '+JSON.stringify(p));
      }
      for(let i=0;i<40&&w.heightAt(w.player)!==0;i++)step(d.side);
      assert.equal(w.area,start);assert.equal(w.heightAt(w.player),0);
      let crossed=false;
      for(let i=0;i<145;i++){
        step(-d.side);
        if(w.area===dest){
          if(!crossed)assert.ok(w.heightAt(w.player)*(d.up?1:-1)<0);
          crossed=true;
          if(w.heightAt(w.player)===0)break;
        }else assert.ok(!crossed);
      }
      assert.equal(w.area,dest);
      assert.equal(w.heightAt(w.player),0);
    }
  });
  test('companion walks from the '+target+' floor back to the requested arcade cabinet',()=>{
    const w=house();
    w.area=target;
    Object.assign(w.player,w.houseFloor.stations.at(-1).interact);w.rejoinPlayer2();
    const walk=new CabinetWalk(w),follow=new Follower(w);
    assert.ok(walk.accept({id:'guide',game:w.games[0].id}));
    const visited=new Set();
    for(let i=0;i<3500&&walk.walking;i++){
      visited.add(w.area);walk.step(0,0,1/30);follow.step(0,0,1/30);
      for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
    }
    assert.deepEqual([...visited],[target,'home','street','arcade']);
    assert.equal(walk.request.status,'arrived');
    assert.equal(w.nearby().id,w.games[0].id);
  });
}

test('furniture matches the map and leaves the TV rows, doors and stair runners clear',()=>{
  const {sprites}=require('./isometric-house');
  const {readFileSync}=require('node:fs'),path=require('node:path');
  const w=house(),seen=new Set();
  for(const f of Object.values(w.home.floors)){
    w.area=f.id;
    const fixtures=w.floorPlans.find(plan=>plan.area===f.id).fixtures;
    assert.equal(fixtures.filter(x=>x.kind==='tv').length,f.stations.length);
    assert.equal(fixtures.filter(x=>x.kind==='furniture').length,f.furniture.length);
    for(const item of f.furniture){
      const {x,y,w:width,h,type}=item;
      seen.add(type);
      const bounds=y>0?f.stairHall:f;
      assert.ok(x-width/2>=bounds.x&&x+width/2<=bounds.x+bounds.w&&y-h/2>=bounds.y&&y+h/2<=bounds.y+bounds.h,type);
      assert.ok(!w.canOccupy(x,y));
      assert.ok(fixtures.some(q=>q.kind==='furniture'&&q.x===x-width/2&&q.y===y-h/2&&q.w===width&&q.h===h));
      for(const other of f.obstacles){
        if(other===item)continue;
        assert.ok(Math.abs(x-other.x)>=(width+other.w)/2||Math.abs(y-other.y)>=(h+other.h)/2,type+' overlaps '+(other.type||other.model||other.systemId));
      }
    }
    for(const room of f.rooms){
      for(let x=room.x-5.5;x<=room.x+5.5;x+=.1){
        for(const y of [-7.1,-6.3,-5.25,-4.35])assert.ok(w.canOccupy(x,y,.26),room.id+' at '+x+','+y);
      }
      assert.ok(f.furniture.some(p=>p.y<0&&Math.abs(p.x-room.x)<6.3));
    }
    for(let y=-5.25;y<=6.5;y+=.1)assert.ok(w.canOccupy(2.95,y,.26));
    for(let x=2.95;x<=10;x+=.1)assert.ok(w.canOccupy(x,6.5,.26));
  }
  for(const [key,frame] of Object.entries(sprites)){
    assert.ok(seen.has(key),key);
    const data=readFileSync(path.join(__dirname,'isometric-assets','house',key+'.webp'));
    assert.equal(data.toString('ascii',8,12),'WEBP');
    assert.equal(data.toString('ascii',12,16),'VP8X');
    for(let i=0;i<2;i++)assert.equal(data.readUIntLE(24+3*i,3)+1,Math.round(frame[i]*92),key);
  }
});

test('walk from the front hall to each furnished wing and select every TV with P2 following',()=>{
  const w=house();
  for(const f of Object.values(w.home.floors)){
    for(const room of f.rooms){
      assert.ok(w.jumpTo('home:hall'));
      const trip=new CabinetWalk(w),follow=new Follower(w),roomId=f.id+':'+room.id;
      assert.ok(trip.accept({id:roomId,roomId,mode:'walk'}));
      for(let i=0;i<1800&&trip.walking;i++){
        trip.step(0,0,.04);follow.step(0,0,.04);
        for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
      }
      assert.equal(trip.request.status,'arrived',roomId);
      for(const tv of room.stations){
        // Move along the open aisle and then straight up to the TV.
        for(const [axis,goal] of [['y',-5.25],['x',tv.x],['y',tv.interact.y]]){
          for(let i=0;i<200&&Math.abs(w.player[axis]-goal)>.07;i++){
            const step=Math.sign(goal-w.player[axis]);
            w.step(axis==='x'?step:0,axis==='y'?step:0,.025);
            follow.step(0,0,.025);
            for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
          }
          assert.ok(Math.abs(w.player[axis]-goal)<=.07,tv.systemId);
        }
        assert.equal(w.nearbyStation(),tv);
      }
    }
  }
});
