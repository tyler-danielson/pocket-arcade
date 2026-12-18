'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),{readFileSync}=require('node:fs');
const {World}=require('./isometric-world');
const {CabinetWalk,Follower}=require('./isometric-follow');
function arcade(){
  const genres=['classics','puzzle','racing','sports','action','adventure'];
  const games=Array.from({length:48},(_,i)=>({name:'Game '+i,id:'id-'+i,genreId:genres[i%6],systemId:'mame'}));
  return new World({systems:[{id:'mame',name:'Arcade'}],games},'themed');
}
test('every display has an asset and its own solid floor space, with no false game destinations',()=>{
  const w=arcade(),models=new Set();
  for(const f of Object.values(w.levels)){
    assert.ok(w.jumpTo(f.id+':hall'));
    const fixtures=w.floorPlans.find(p=>p.area===f.id).fixtures;
    const props=w.props.filter(p=>p.type==='attraction');
    assert.ok(props.length>=3);
    for(const p of props){
      models.add(p.model);
      const bytes=readFileSync(path.join(__dirname,'isometric-assets','levels',p.model+'.webp'));
      assert.equal(bytes.toString('ascii',8,12),'WEBP');
      assert.ok(Math.abs(p.x)+p.w/2<8&&Math.abs(p.y)+p.h/2<8);
      assert.ok(!w.canOccupy(p.x,p.y));
      assert.ok(fixtures.some(q=>q.kind==='furniture'&&q.x===p.x-p.w/2&&q.y===p.y-p.h/2));
      for(const q of w.props){
        if(q===p)continue;
        assert.ok(Math.abs(q.x-p.x)>=(p.w+q.w)/2||Math.abs(q.y-p.y)>=(p.h+q.h)/2,p.model+' vs '+q.type);
      }
    }
    for(let i=-5.32;i<7.7;i+=.05){
      assert.ok(w.canOccupy(i,0),'stair aisle '+f.id);
      if(f.id==='arcade'||i<3.8)assert.ok(w.canOccupy(0,-i),'central aisle '+f.id);
    }
    for(const room of f.rooms){
      for(let y=-7.98;y<=0;y+=.06)assert.ok(w.canOccupy(room.entrance.x,y),'doorway '+room.id);
    }
    assert.equal(fixtures.filter(item=>item.kind==='cabinet').length,f.cabinets.length);
  }
  assert.equal(models.size,10);
  assert.equal(w.cabinets.length,w.games.length);
});
test('all playable cabinets can be reached from their floor without stepping through the displays',()=>{
  const w=arcade();
  for(const c of w.cabinets){
    assert.ok(w.jumpTo(c.level+':hall'));
    const trip=new CabinetWalk(w),friend=new Follower(w);
    assert.ok(trip.accept({id:c.id,game:c.id,mode:'walk'}));
    for(let i=0;i<900&&trip.walking;i++){
      trip.step(0,0,.04);friend.step(0,0,.04);
      for(const p of [w.player,w.player2])assert.ok(w.canOccupy(p.x,p.y));
    }
    assert.equal(trip.request.status,'arrived',c.id);
    assert.equal(w.nearby()?.id,c.id);
  }
});
