'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const {paths,street}=require('./isometric-attract.js');
const shovel=require('./isometric-shovel.js');
const {create}=require('./isometric-snowballs.js');

function scene(visible=()=>true){
  const world=new World({systems:[],games:[]});
  world.area='street';
  Object.assign(world.player,{x:8.1,y:4.05});
  world.rejoinPlayer2();
  Object.assign(world.player2,{x:7.12,y:4.34});
  const tools=shovel.create({world,puff(){}});
  tools.update(true,false);
  const game=create({world,tools,town,paths,visible});
  const advance=frames=>{for(let i=0;i<frames;i++)game.tick(1/60,true);};
  return {world,tools,game,advance};
}

test('pairs meet and exchange shots on the sidewalk, then disperse without involving bystanders',()=>{
  const {game,advance,world}=scene();
  const thrown=new Set(),walking=new Set();
  let fights=false;
  for(let i=0;i<900;i++){
    advance(2);
    for(const c of game.pairs)for(const {p} of c.team){
      assert.ok(world.canOccupy(p.x,p.y,.26));
      assert.ok(town.sidewalk(p.x,p.y));
      if(i>560&&!c.active&&p.moving)walking.add(p);
    }
    for(const b of game.shots){
      thrown.add(b.from.p);
      assert.equal(b.target.player,-1);
      assert.notEqual(b.target,b.from);
      fights=true;
    }
  }
  assert.ok(fights);
  assert.equal(thrown.size,10);
  assert.deepEqual(walking,thrown);
  const actors=[];
  street(actors,30,()=>{});
  const helper=actors[1];
  game.actors(actors,()=>{});
  assert.equal(actors[1],helper);
  assert.equal(actors.filter(a=>a.item.trailKey===paths[2]).length,1);
});

test('two players can join independently, score, dodge and leave the exchange',()=>{
  const {game,advance}=scene();
  assert.equal(game.toss(0),false);
  advance(140);
  assert.match(game.hint(),/Snowball fight/);
  const replies=new Set();
  const attempts=[0,0];
  for(let i=0;i<1300;i++){
    for(let k=0;k<2;k++)if(i%92===k*34){
      assert.ok(game.toss(k));
      assert.equal(game.toss(k),false);
      attempts[k]++;
    }
    advance(1);
    for(const b of game.shots)if(b.target.player>=0)replies.add(b.target.player);
  }
  assert.deepEqual(replies,new Set([0,1]));
  for(const f of game.players)assert.ok(f.score>0&&f.score<attempts[f.player]);
  advance(610);
  assert.ok(game.players.every(p=>!p.joined));
  assert.ok(game.shots.every(b=>b.target.player<0));
});

test('return throws aim at the release position and miss when a player moves away',()=>{
  const {game,advance,world}=scene();
  advance(110);
  assert.ok(game.toss(0));
  let shot;
  for(let n=0;n<160&&!shot;n++){
    advance(1);
    shot=game.shots.find(b=>b.target.player===0);
  }
  assert.ok(shot);
  assert.equal(shot.tx,world.player.x);
  world.player.x+=1.25;
  advance(60);
  assert.equal(shot.hit,false);
  assert.ok(game.bursts.some(b=>b.z<.2&&b.x===shot.tx));
  assert.equal(game.players[0].hit,0);
  assert.equal(game.players[1].joined,0);
});

test('shovels, out-of-view players, road barriers and clearing the weather stop play',()=>{
  const {world,tools,game,advance}=scene();
  advance(155);
  const [x,y]=shovel.sites[1];
  Object.assign(world.player,{x,y});
  assert.ok(tools.toggle());
  assert.equal(game.toss(0),false);
  assert.equal(game.hint(),'');
  assert.ok(tools.toggle());
  Object.assign(world.player,{x:8,y:6});
  assert.equal(game.toss(0),false);
  assert.ok(game.toss(1));
  advance(14);
  assert.ok(game.shots.length);
  game.tick(.1,false);
  assert.equal(game.hint(),'');
  assert.equal(game.shots.length+game.bursts.length,0);
  assert.ok(game.players.every(f=>!f.joined&&!f.wind));
  const distant=scene(()=>false);
  distant.advance(900);
  assert.equal(distant.game.toss(0),false);
  assert.equal(distant.game.shots.length,0);
});

function snowballLane(){
  return scene((x,y)=>Math.abs(x-8)<7&&y>1&&y<5);
}
function buildCover(tools){
  const m=tools.neighborSite({x:9.8,y:2.3});
  assert.ok(m);
  for(let i=0;i<3;i++)assert.ok(tools.neighborLayer(m));
  return m;
}

for(const player of [0,1])test('snowman blocks P'+(player+1)+' throws, return fire and neighbor volleys without points',()=>{
  const {world,tools,game,advance}=snowballLane();
  Object.assign(world.visitors[player],{x:8.62,y:2.3});
  const m=buildCover(tools);
  advance(108);
  assert.ok(game.toss(player));
  const shots=new Set(),splashes=[];
  for(let i=0;i<145;i++){
    advance(1);
    for(const b of game.shots)shots.add(b);
    for(const b of game.bursts)if(!b.age)splashes.push(b);
    assert.equal(game.players[player].hit,0);
    assert.ok(game.pairs[0].team.every(f=>!f.hit));
  }
  assert.deepEqual([...shots].map(b=>[b.from.player,b.target.player]),[[player,-1],[-1,-1],[-1,player]]);
  assert.ok([...shots].every(b=>b.hit===false&&b.age<b.duration));
  assert.equal(splashes.length,3);
  assert.ok(splashes.every(b=>b.cover===m&&b.point===-1&&b.z>1&&Math.hypot(b.x-m.x,b.y-m.y)<.62));
  assert.ok(splashes[0].x<m.x&&splashes[2].x>m.x);
  assert.equal(game.players[player].score,0);
  assert.equal(m.stage,3);
});

test('stepping out past the edge of the same cover opens a scoring shot',()=>{
  const {game,advance,world,tools}=snowballLane();
  buildCover(tools);
  Object.assign(world.player,{x:8.62,y:3.4});
  advance(108);
  assert.ok(game.toss(0));
  advance(45);
  assert.equal(game.players[0].score,1);
  assert.ok(game.bursts.some(b=>b.point===0&&!b.cover));
});

test('a shot crossing multiple fresh layers in one frame hits the first one tall enough',()=>{
  for(const stage of [1,2,3]){
    const {game,advance,tools}=snowballLane();
    advance(134);
    const [shot]=game.shots;
    assert.ok(shot&&shot.age<.1);
    // Add the farthest first, after release. The arc passes above the
    // bases and the first torso, then descends onto the second torso.
    const near={x:7.55,y:2.3,stage},far={x:9.8,y:2.3,stage};
    tools.snowmen.push(far,near);
    game.tick(.8,true);
    assert.equal(game.shots.length,0);
    const [splash]=game.bursts;
    if(stage===1){
      assert.equal(splash.cover,undefined);
      assert.equal(splash.x,shot.tx);
    }else if(stage===2){
      assert.equal(splash.cover,far);
      assert.ok(Math.abs(splash.z-1.67)<.001);
    }else{
      assert.equal(splash.cover,near);
      assert.ok(splash.x<near.x);
    }
  }
});

test('removing a snowman during flight leaves the rest of the throw clear',()=>{
  const {game,advance,world,tools}=snowballLane();
  buildCover(tools);
  Object.assign(world.player,{x:8.62,y:2.3});
  advance(108);
  assert.ok(game.toss(0));
  advance(12);
  assert.equal(game.shots.length,1);
  tools.reset();
  advance(33);
  assert.equal(game.players[0].score,1);
});
