'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const {CabinetTour}=require('./isometric-follow.js');
const {create}=require('./isometric-previews.js');
const {paths,pedestrian,shot}=require('./isometric-attract.js');

function town(){
  return new World({systems:[{id:'arcade',name:'Arcade'}],
    games:Array.from({length:6},(_,i)=>({id:'c'+i,name:'Demo '+i,systemId:'arcade',
      genreId:'classics',unlocked:i%2===0}))},'themed');
}
test('pedestrians stay clear of buildings, parked cars and water on both legs',()=>{
  const w=town();w.area='street';
  for(const [i,path] of paths.entries()){
    const headings=new Set();
    for(let j=0;j<1500;j++){
      const p=pedestrian(path,i,j*.05);
      assert.ok(w.canOccupy(p.x,p.y,.26),'route '+i);
      headings.add(p.facing);
    }
    assert.equal(headings.size,2);
  }
});
test('a stick, backend wake, or kiosk stop leaves both players exactly where the tour was',()=>{
  const fs=require('node:fs'),vm=require('node:vm');
  const source=fs.readFileSync(require.resolve('./isometric-prototype.js'),'utf8');
  const init=source.match(/const tour = new ArcadeFollow\.CabinetTour\(.*\);/)[0];
  const handoff=source.slice(source.indexOf('let tourCamera='),source.indexOf('function trackCamera('));
  for(const place of ['orchard','arcade-sunset','pizza']){
    for(const type of ['stick','backend','kiosk']){
      const w=town();assert.ok(w.jumpTo(place));
      const tour=vm.runInNewContext(handoff+'\n'+init+'\ntour',{
        ArcadeFollow:{CabinetTour},world:w,previews:{has:()=>false},recenter(){},camera:{},arcadeZoom:1.65
      });
      assert.ok(tour.update(120,true,1000));
      for(let i=0;i<12;i++)tour.walk.step(0,0,1/60);
      const positions=()=>[w.area,w.arcadeSite,w.player.x,w.player.y,w.player2.x,w.player2.y];
      const before=positions();
      if(type==='stick')tour.interrupt(1250);
      if(type==='backend')tour.update(0,true,1250);
      if(type==='kiosk')tour.stop();
      assert.equal(tour.active,false);
      assert.deepEqual(positions(),before,place+' '+type);
    }
  }
});
test('the tour opens on footage without losing the rest of the bag or violating permissions',()=>{
  const w=town(),tour=new CabinetTour(w,{hasPreview:id=>['c2','c1'].includes(id)});
  const visits=Array.from({length:3},()=>tour.nextCabinet(false).game);
  assert.equal(visits[0],'c2');
  assert.deepEqual(visits.sort(),['c0','c2','c4']);
  tour.stop();
  assert.equal(tour.nextCabinet(false,{daily_game:'c4',daily_every:3}).game,'c4');
  tour.update(10,true,0,{tour_route:'0:1'});
  tour.walk.request.status='arrived';
  const view=shot(w,tour,1920,1080,1);
  assert.ok(view.zoom>1.65);
  assert.equal(view.x,tour.walk.cabinet.x);
});
function fixture(){
  const images=[],p=create({makeImage(){
    const img={naturalWidth:3072,naturalHeight:1920,removeAttribute(){}};
    images.push(img);return img;
  }});
  p.configure({...Object.fromEntries(Array.from({length:7},(_,i)=>['c'+i,String(i).repeat(20)])),bad:'../x'});
  const cabinets=Array.from({length:7},(_,i)=>({id:'c'+i,game:{id:'c'+i,unlocked:true},x:i,y:0}));
  const ready={connected:true,locked:false};
  const tick=(x=0,dt=0,access=ready,selected)=>p.update(cabinets,{x,y:0},selected,()=>true,dt,access);
  return {images,p,tick,cabinets};
}
test('public, restricted and disconnected players never load a reel, even when pinned',()=>{
  const {images,p,tick,cabinets}=fixture();
  tick(0,0,{connected:true,locked:true},'c0');
  tick(0,0,{connected:false,locked:false},'c0');
  tick(0,0,{},'c0');
  assert.equal(images.length,0);
  for(const c of cabinets)c.game.unlocked=false;
  delete cabinets[1].game.unlocked;
  tick(0,0,undefined,'c0');
  assert.equal(images.length,0);
  cabinets[2].game.unlocked=true;
  tick(0,0,undefined,'c0');
  assert.equal(images.length,1);
  images[0].onload();
  assert.equal(p.frame('c2'),0);
  assert.equal(p.frame('c0'),null);
});
test('an admin reel and pending downloads disappear on lock or loss of permission',()=>{
  const {images,p,tick,cabinets}=fixture();
  tick();images[0].onload();
  const pending=images[1].onload;
  assert.equal(p.frame('c0'),0);
  for(const c of cabinets)c.game.unlocked=false;
  tick();pending();
  assert.equal(p.paint({},'c0',10,10),false);
  assert.equal(p.frame('c1'),null);
  assert.deepEqual(p.stats().playing,[]);
  assert.equal(p.stats().resident,0);
});
test('only three nearby screens animate, selected game wins, playback loops and eviction stays bounded',()=>{
  const {images,p,tick}=fixture();
  tick(0,0,undefined,'c5');assert.equal(images.length,3);assert.equal(p.frame('c5'),null);
  images.forEach(img=>img.onload());
  assert.equal(p.frame('c5'),0);
  tick(0,.25);assert.equal(p.frame('c0'),3);
  tick(0,10);assert.equal(p.frame('c0'),3);
  tick(6);assert.ok(p.stats().resident<=4);
  assert.equal(p.frame('c0'),null);
  tick(6,.25,{connected:true,locked:true});assert.equal(p.stats().resident,0);
  assert.equal(p.has('bad'),false);
});
test('failed or wrong-sized clips leave the artwork unobstructed and are not requested every frame',()=>{
  const {p,tick,images}=fixture();
  tick();images[0].naturalWidth=0;images[0].onerror();images[1].naturalWidth=1;images[1].onload();
  assert.equal(p.paint({},'c0',10,10),false);
  assert.equal(p.has('c1'),false);tick();tick();
  assert.equal(images.length,5);
  assert.equal(p.stats().failed,2);
});
test('east and south machines keep the same upright, forward-reading frame',()=>{
  const {p,tick,images}=fixture();
  tick();images[0].onload();tick(0,1.25);
  const seen=[];
  const ctx={save(){},restore(){},translate(){},scale(){},strokeRect(){},
    transform(a,b,c,d){assert.ok(a>0&&d>0);seen.push(Math.sign(b));},
    drawImage(img,x,y,w,h){assert.deepEqual([x,y,w,h],[768,192,256,192]);}};
  for(const facing of ['south','east'])p.glass(ctx,{id:'c0',facing},{width:50,screen:[[10,0],[30,10],[30,25],[10,15]]},0,0,1);
  assert.deepEqual(seen,[1,-1]);
});
