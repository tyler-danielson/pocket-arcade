'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {paths,pedestrian,winterWalks}=require('./isometric-attract.js');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const {create,sites}=require('./isometric-shovel.js');

function scene(){
  const world=new World({systems:[],games:[]});
  world.area='street';
  const tools=create({world,puff(){}});
  tools.update(true,false);
  const walk=winterWalks(tools,town);
  function frame(time,visible=()=>true){
    const p=pedestrian(paths[1],1,time);
    walk([{item:p}],time,visible);
    return p;
  }
  return {world,tools,walk,frame};
}

test('a walker pauses, pushes real snow, stacks three layers and resumes the same route',()=>{
  for(const fps of [10,60]){
    const {frame,tools,world}=scene();
    const stages=new Set(),poses=new Set();
    let previous=frame(0),cleared=false;
    for(let i=1;i<=14*fps;i++){
      const p=frame(i/fps);
      assert.ok(Math.abs(p.x-previous.x)<1.6/fps,'no jump into or out of work');
      assert.equal(p.y,3);
      if(p.work)poses.add(p.work.kind+(p.moving?' moving':' stopped'));
      if(tools.snow.at(8.25,3)<.02&&tools.snow.stats().peak>.38)cleared=true;
      if(tools.snowmen.length){
        assert.ok(cleared);
        stages.add(tools.snowmen[0].stage);
      }
      previous=p;
    }
    assert.deepEqual([...poses],['shovel stopped','shovel moving','pack stopped']);
    assert.deepEqual([...stages],[1,2,3]);
    assert.ok(previous.x>11&&previous.moving&&!previous.work);
    const {cleared:cut,piled}=tools.snow.stats();
    assert.ok(Math.abs(cut-piled-.84)<.001);
    assert.equal(tools.snowmen.length,1);
    Object.assign(world.player,{x:sites[0][0],y:sites[0][1]});
    assert.ok(tools.toggle());
    tools.update(false,false);
    assert.equal(tools.snowmen.length,0);
  }
});

test('helpers use sidewalks, including generated blocks, and leave through traffic alone',()=>{
  const {walk,tools,world}=scene();
  const {path,index}=town.village.block(6,9).stroll;
  const crossing={x:2,y:5,index:3,trailKey:{},moving:true};
  const helpers=new Set();
  for(let i=0;i<160;i++){
    const actors=paths.map((r,k)=>({item:pedestrian(r,k,i/10)}));
    actors.push({item:pedestrian(path,index,i/10)},{item:crossing},{item:world.player});
    walk(actors,i/10,()=>true);
    assert.deepEqual(actors[2].item,pedestrian(paths[2],2,i/10));
    for(const {item:p} of actors)if(p.work){
      helpers.add(p.trailKey);
      assert.ok(town.sidewalk(p.x,p.y));
      assert.ok(town.sidewalk(p.x+.81*p.work.dx,p.y+.81*p.work.dy));
    }
  }
  assert.equal(helpers.size,8);
  assert.ok(helpers.has(path));
  assert.equal(tools.snowmen.length,8);
  for(const m of tools.snowmen){
    assert.ok(m.neighbor&&m.stage===3);
    assert.ok(world.canOccupyTerrain(m.x,m.y,.62,'street')&&town.sidewalk(m.x,m.y));
    assert.equal(world.canOccupy(m.x,m.y),false);
    assert.ok(!world.nearbyDoor(m)&&!town.village.nearby(m));
  }
  assert.deepEqual(crossing,{x:2,y:5,index:3,trailKey:{},moving:true});
});

test('distant walks leave no cuts and fresh snow triggers another pass without another snowman',()=>{
  const {tools,frame}=scene();
  for(let i=0;i<200;i++)frame(i/10,()=>false);
  assert.equal(tools.snow.stats().cleared,0);
  assert.equal(tools.snowmen.length,0);
  for(let i=200;i<360;i++)frame(i/10);
  const m=tools.snowmen[0];
  assert.equal(m.stage,3);
  for(let i=360;i<900;i++)assert.equal(frame(i/10).work,undefined);
  tools.update(true,false,120);
  assert.ok(tools.snow.at(8.25,3)>.25);
  for(let i=900;i<1500;i++)frame(i/10);
  assert.ok(tools.snow.at(8.25,3)<.02);
  assert.deepEqual(tools.snowmen,[m]);
});

test('a neighbor yields the site to players and never takes over a player build',()=>{
  const {tools,world,frame}=scene();
  for(let i=0;i<63;i++)frame(i/10);
  const playerBase={x:9,y:4.15,stage:1};
  tools.snowmen.push(playerBase);
  for(let i=63;i<150;i++)frame(i/10);
  assert.deepEqual(tools.snowmen,[{x:9,y:4.15,stage:1}]);
  tools.snowmen.length=0;
  const site={x:9,y:4.15};
  Object.assign(world.player,site);
  assert.equal(tools.neighborSite(site),null);
  Object.assign(world.player,{x:7.5,y:4.15});
  const base=tools.neighborSite(site);
  assert.ok(tools.neighborLayer(base));
  assert.equal(tools.buildHint(0),'Build another');
  assert.equal(tools.neighborSite({x:sites[0][0],y:sites[0][1]}),null);
  tools.update(true,true);
  assert.equal(tools.neighborLayer(base),false);
  assert.equal(base.stage,1);
});
