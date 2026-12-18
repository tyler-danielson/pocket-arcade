'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const town=require('./isometric-town.js');
const {World}=require('./isometric-world.js');
const {Follower}=require('./isometric-follow.js');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');

function outside(){
  const w=new World();
  Object.assign(w.player,w.doors[0].interact);
  assert.ok(w.useDoor());
  return w;
}

test('All stars and entrances connect to Maple Street without crossing water or scenery',()=>{
  const w=outside(),queue=[[0,4]],visited=new Set(['0,4']);
  for(const [x,y] of queue){
    for(const [i,j] of [[x+1,y],[x-1,y],[x,y+1],[x,y-1]]){
      const key=i+','+j;
      // Flood only the historic map and its perimeter. Village streets
      // outside this rectangle now continue without an outer wall.
      if(i< -125||i>127||j< -204||j>242)continue;
      if(!visited.has(key)&&w.canOccupy(i/2,j/2,.24)&&w.canOccupy((x+i)/4,(y+j)/4,.24)){
        visited.add(key);queue.push([i,j]);
      }
    }
  }
  for(const point of [...town.sights,...w.doors.map(d=>d.interact)]){
    assert.ok(w.canOccupy(point.x,point.y),point.name);
    assert.ok(visited.has(Math.round(2*point.x)+','+Math.round(2*point.y)),point.name);
  }
  for(const [x,y] of [[-22,14],[10,43],[7,33],[1,14],[8,17],[34,18.5]])assert.equal(w.canOccupy(x,y),false);
  for(const x of [-19,7,34])assert.ok(w.canOccupy(x,47.6));
  for(let x=0;x<15;x+=.1)assert.ok(w.canOccupy(x,2.18));
});

test('Outdoor Blender props have matching transparent renders and clear ground footprints',()=>{
  const models=new Set();
  for(const p of town.props.filter(p=>p.span&&!p.harbor)){
    if(!models.has(p.key)){
      models.add(p.key);
      const b=readFileSync(join(__dirname,'isometric-assets','town',p.key+'.webp'));
      assert.equal(b.toString('ascii',8,16),'WEBPVP8X',p.key);
      assert.ok(b[20]&16,p.key+' needs transparency');
      assert.equal(b.readUIntLE(24,3)+1,Math.round((p.span+.64)*92),p.key);
      assert.equal(b.readUIntLE(27,3)+1,Math.round((p.height+p.span/Math.sqrt(3)+.64)*92),p.key);
    }
    if(!p.w){
      assert.ok(['rushes','ducks'].includes(p.key));
      assert.ok(town.place.obstacles.some(o=>!o.key&&Math.abs(p.x-o.x)<o.w/2&&Math.abs(p.y-o.y)<o.h/2));
      continue;
    }
    assert.ok(town.place.obstacles.includes(p));
    for(const o of town.place.obstacles){
      if(o===p)continue;
      assert.ok(Math.abs(p.x-o.x)>=(p.w+o.w)/2||Math.abs(p.y-o.y)>=(p.h+o.h)/2,
        p.key+' at '+p.x+','+p.y+' overlaps '+(o.key||'water'));
    }
  }
  assert.equal(models.size,37);
});

test('Two sidewalk lanes, both road centers and the crossings stay open past parked cars',()=>{
  const w=outside();
  for(let x=-28.7;x<43.7;x+=.1){
    for(const y of [1.82,2.18,3.15,7.35,26.35])assert.ok(w.canOccupy(x,y,.24),'Blocked at '+x+','+y);
  }
  for(const axis of [-7,22]){
    for(let y=4.75;y<28.95;y+=.1)assert.ok(w.canOccupy(axis,y,.24));
    for(const row of [7.35,26.35])for(const s of [-1,1]){
      for(let offset=-2.6;offset<=2.6;offset+=.1){
        assert.ok(w.canOccupy(axis+3.29*s,row+offset,.24));
        if(row>8||s>0)assert.ok(w.canOccupy(axis+offset,row+3.29*s,.24));
      }
    }
  }
});

test('The second player can route around the wheel and onto Sunset Pier',()=>{
  const w=outside(),follower=new Follower(w);
  Object.assign(w.player2,{x:7,y:30});
  Object.assign(w.player,{x:7,y:46});
  for(let j=0;j<700;j++){
    follower.step(0,0,1/30);
    assert.ok(w.canOccupy(w.player2.x,w.player2.y));
  }
  assert.ok(Math.hypot(w.player2.x-7,w.player2.y-46)<1.65);
});

test('Harbor connects the existing village, Old Town and the sports campus on foot',()=>{
  const w=outside();
  for(const x of [-5.2,19.47]){
    for(let y=2.2;y>=-97;y-=.125)assert.ok(w.canOccupy(x,y,.24),'North passage '+x+','+y);
  }
  for(const x of [-19,7,34]){
    for(let y=38;y<51;y+=.125)assert.ok(w.canOccupy(x,y,.24),'Southern crossing '+x+','+y);
  }
  const site=id=>town.byId.get(id);
  assert.ok(site('willowrun').x>site('orchard').x&&site('willowrun').y<site('meadow').y);
  assert.ok(site('meadow').y<site('splash').y&&site('meadow').x>site('splash').x);
  assert.ok(site('pump').x>site('fields').x&&site('pump').y<site('skatepark').y);
  assert.ok(site('civic').y>site('fields').y&&site('ecc').y>site('civic').y);
  assert.ok(town.plan.blocks.length<=48);
  const harbor=require('./isometric-harbor.js');
  for(const [key,[w,h,z,span=w+h]] of Object.entries(harbor.sizes)){
    assert.ok(town.props.some(p=>p.key===key),key);
    const b=readFileSync(join(__dirname,'isometric-assets','town',key+'.webp'));
    assert.equal(b.toString('ascii',8,16),'WEBPVP8X',key);
    assert.equal(b.readUIntLE(24,3)+1,Math.round((span+.64)*60),key);
    assert.equal(b.readUIntLE(27,3)+1,Math.round((z+span/Math.sqrt(3)+.64)*60),key);
  }
});

test('The mapped Harbor streets stay open through their turns and crossings',()=>{
  const {streets}=require('./isometric-harbor.js'),w=outside();
  const names=new Set(streets.map(([name])=>name));
  for(const road of ['E RIDGE RD','GREEN ST','PINE ST','MAIN ST','HIGH ST','SPRING ST',
    'CHESTNUT ST','RIVER ST','ORCHARD ST','CEDAR ST','SILVER ST','GOLD ST','POPLAR ST',
    'STONE ST','BIRCH ST','PLAZA DR','CLOUD ST','DAWN ST','FIR LN','PORT LN','S HIGH ST',
    'SUNSET CIR','FOREST WAY','SUNSET AVE','S ORCHARD ST','HARBOR PKWY','OCEAN ST','HILL ST',
    'PORT ST','TIDE ST','REEF WAY'])assert.ok(names.has(road),road);
  const f=town.place;
  for(const [name,width,points] of streets){
    assert.ok(width>1&&points.length>=2,name);
    for(let i=1;i<points.length;i++){
      const [a,b]=points[i-1],dx=points[i][0]-a,dy=points[i][1]-b;
      const steps=Math.ceil(Math.hypot(dx,dy)/.13);
      for(let j=0;j<=steps;j++){
        const x=a+dx*j/steps,y=b+dy*j/steps;
        if(x<f.x+.24||x>f.x+f.w-.24||y<f.y+.24||y>f.y+f.h-.24)continue;
        assert.ok(w.canOccupy(x,y,.24),name+' at '+x+','+y);
      }
    }
  }
});

test('Community Park plaza, courses and play pods have separate walkable landings',()=>{
  const w=outside(),site=id=>town.byId.get(id);
  assert.ok(site('pump').y<site('energy').y&&site('energy').y<site('skatepark').y);
  assert.ok(site('fields').x<site('pump').x&&site('civic').x<site('skatepark').x);
  for(const id of ['fields','pump','energy','skatepark','civic']){
    const {x,y}=site(id).goal;
    assert.ok(w.canOccupy(x,y,.24),id);
    Object.assign(w.player,{x,y});assert.equal(w.townLocation,id);
  }
  for(const p of town.props.filter(p=>p.harbor&&p.w))for(const o of town.place.obstacles){
    if(p!==o)assert.ok(Math.abs(p.x-o.x)>=(p.w+o.w)/2||Math.abs(p.y-o.y)>=(p.h+o.h)/2,
      p.key+' at '+p.x+','+p.y+' overlaps '+(o.key||'boundary'));
  }
});

test('Harbor exteriors cover walkers behind them and leave both sidewalk faces visible',()=>{
  const center=town.byId.get('ecc');
  // The east end of the pedestrian route along Ocean passes behind the roof.
  assert.ok(town.streetDepth({x:2,y:center.y-6.5})<center.x+center.y);
  for(const b of town.props.filter(p=>p.harbor&&p.venueId)){
    const z=b.x+b.y;
    for(const t of [-.48,0,.48]){
      const x=b.x+b.w*t,y=b.y+b.h*t;
      assert.ok(town.streetDepth({x,y:b.y+b.h/2+.2})>z,b.key+' south');
      assert.ok(town.streetDepth({x:b.x+b.w/2+.2,y})>z,b.key+' east');
      assert.ok(town.streetDepth({x,y:b.y-b.h/2-.2})<z,b.key+' north');
      assert.ok(town.streetDepth({x:b.x-b.w/2-.2,y})<z,b.key+' west');
    }
  }
});

test('arcade footprints have clear thresholds and do not cover other scenery',()=>{
  const w=outside();
  for(const b of town.branches){
    for(const o of town.place.obstacles){
      if(o.key!==b.id)assert.ok(Math.abs(b.x-o.x)>=(b.w+o.w)/2||Math.abs(b.y-o.y)>=(b.h+o.h)/2,b.id+' overlaps '+o.key);
    }
    for(const dx of [-1.1,0,1.1])for(let y=.3;y<=2.5;y+=.1){
      assert.ok(w.canOccupy(b.point.x+dx,b.point.y+y,.24),b.id+' blocked approach');
    }
  }
});

test('Street collision cells agree with full obstacle checks throughout Harbor',()=>{
  const w=outside();
  const f=town.place;
  for(let y=f.y+.5;y<f.y+f.h-.25;y+=.61)for(let x=f.x+.5;x<f.x+f.w-.25;x+=.57){
    const blocked=town.place.obstacles.some(p=>
      Math.hypot(Math.max(0,Math.abs(x-p.x)-p.w/2),Math.max(0,Math.abs(y-p.y)-p.h/2))<.24-1e-8);
    assert.equal(w.canOccupy(x,y,.24),!blocked,'At '+x+','+y);
  }
});

test('Door panels finish, reverse partway, respond to P2 and respect reduced motion',()=>{
  const w=outside(),m=town.motion();
  m.update(w,0,false);
  assert.equal(m.opening('arcade'),1);
  assert.equal(m.opening('home'),0);
  Object.assign(w.player,{x:10,y:3});w.rejoinPlayer2();
  m.update(w,.15,false);
  const partial=m.opening('arcade');
  assert.ok(partial>0&&partial<1);
  Object.assign(w.player2,{x:0,y:1});
  m.update(w,.05,false);
  assert.ok(m.opening('arcade')>partial);
  Object.assign(w.player2,{x:15,y:1.7});
  m.update(w,.14,false);
  assert.ok(m.opening('home')>0&&m.opening('home')<1);
  for(let j=0;j<10;j++)m.update(w,.1,false);
  assert.equal(m.opening('home'),1);assert.equal(m.opening('arcade'),0);
  w.rejoinPlayer2();m.update(w,.01,true);
  assert.equal(m.opening('home'),0);
});

test('Collect each town star only once, preserving progress through a return home',()=>{
  const world=outside(),scene=town.create({world});
  for(const sight of town.sights){
    Object.assign(world.player,sight);
    assert.ok(scene.discover());
    assert.equal(scene.discover(),undefined);
  }
  Object.assign(world.player,world.doors[1].interact);world.useDoor();
  assert.equal(scene.discover(),undefined);
  assert.equal(scene.visited.size,15);
});
