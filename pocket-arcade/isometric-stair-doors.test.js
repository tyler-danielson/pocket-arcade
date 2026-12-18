'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {motion}=require('./isometric-town.js');
const {CabinetWalk,Follower}=require('./isometric-follow.js');

const floors=['arcade','sky','underground','home','upper','basement'];
function setup(area){
  const w=new World(null,'themed'),m=motion();
  assert.ok(w.jumpTo(area+':stairs'));
  const {x,cy:y}=w.stairFloor.stairHall;
  const tick=(n=1)=>{for(let i=0;i<n;i++)m.update(w,1/60,false);return m.opening('stairHall');};
  assert.equal(tick(),0);
  return {w,m,x,y,tick};
}

for(const area of floors){
  test(area+' stair hall opens from either side and waits for both players',()=>{
    const {w,m,x,y,tick}=setup(area);
    assert.equal(m.stairDoor.x,x);
    assert.equal(m.stairDoor.y,y);
    assert.equal(m.stairDoor.half,w.houseFloor?1.3:1.5);
    Object.assign(w.player,{x:x-1.34,y});
    const first=tick(10);assert.ok(first>0&&first<1);
    assert.equal(tick(20),1);
    assert.equal(w.nearbyDoor(),null);
    Object.assign(w.player2,{x,y});
    Object.assign(w.player,{x:x+3.4,y});
    assert.equal(tick(120),1);
    Object.assign(w.player2,{x:x+3,y});
    assert.equal(tick(14),1);
    const closing=tick(19);assert.ok(closing<1&&closing>0);
    w.player2.x=x+1.4;
    assert.ok(tick(5)>closing);
    assert.equal(tick(20),1);
    w.player2.x=x+3;
    assert.equal(tick(60),0);
    Object.assign(w.player,{x,y:y+.9});
    assert.equal(tick(),1,'immediately clears a player already on the threshold');
    assert.equal(w.area,area);
  });
  test(area+' automatic walking keeps the stair door fully open in both directions',()=>{
    const {w,m,x,y}=setup(area);
    const walk=new CabinetWalk(w),p2=new Follower(w);
    for(const room of ['hall','stairs']){
      let crossed=false;
      assert.ok(walk.accept({id:room,roomId:area+':'+room,mode:'walk'}));
      for(let i=0;i<1200;i++){
        walk.step(0,0,.04);p2.step(0,0,.04);m.update(w,.04,false);
        if(Math.abs(w.player.x-x)<.44&&Math.abs(w.player.y-y)<m.stairDoor.half){
          crossed=true;assert.equal(m.opening('stairHall'),1);
        }
        if(!walk.walking&&m.opening('stairHall')===0)break;
      }
      assert.ok(crossed);assert.equal(walk.request.status,'arrived');
      assert.equal(w.currentRoomId,area+':'+room);
      assert.equal(m.opening('stairHall'),0);
    }
  });
}

test('indoor doors respect reduced motion and do not carry over to another area',()=>{
  const {w,m,x,y}=setup('arcade');
  Object.assign(w.player,{x:x-1.6,y});
  m.update(w,.02,true);assert.equal(m.opening('stairHall'),1);
  assert.ok(w.jumpTo('home:hall'));
  m.update(w,.02,false);assert.equal(m.opening('stairHall'),0);
  w.jumpTo('arcade:stairs');w.setLayoutMode('genre');
  m.update(w,.02,false);assert.ok(!m.stairDoor);
});
