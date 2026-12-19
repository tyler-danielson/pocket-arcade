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

test('a fighter takes cover, blocks the player, steps out to hit back and ducks in again',()=>{
  for(const fps of [10,30,60]){
    const {world,tools,game}=snowballLane(),m=buildCover(tools);
    Object.assign(world.player,{x:8.82,y:2.3});
    const f=game.pairs[0].team[1];
    let tucked,blocked=false,reply,returned=false;
    for(let i=0;i<8.7*fps;i++){
      const prev={...f.p};
      game.tick(1/fps,true);
      if(i>0)assert.ok(Math.hypot(f.p.x-prev.x,f.p.y-prev.y)<3.2/fps);
      assert.ok(world.canOccupy(f.p.x,f.p.y,.26)&&town.sidewalk(f.p.x,f.p.y));
      if(i===Math.floor(4.43*fps)){
        assert.equal(game.pose(f.p).duck,1);
        assert.ok(f.p.x>m.x&&f.p.y===m.y);
        tucked={...f.p};
        assert.ok(game.toss(0));
        assert.equal(game.players[0].target,f);
      }
      if(!tucked)continue;
      if(game.bursts.some(b=>b.cover===m&&b.x<m.x))blocked=true;
      const shot=game.shots.find(b=>b.from===f&&b.target===game.players[0]);
      if(shot){
        assert.ok(blocked);
        assert.ok(Math.hypot(shot.x-tucked.x,shot.y-tucked.y)>.9);
        reply=shot;
      }
      if(reply&&f.duck===1&&Math.hypot(f.p.x-tucked.x,f.p.y-tucked.y)<.01)returned=true;
    }
    assert.ok(reply?.hit&&returned);
    assert.equal(game.players[0].score,0);
  }
});

test('the fighter changes sides when a player flanks the snowman, then resumes walking if it melts',()=>{
  const {world,tools,game,advance}=snowballLane(),m=buildCover(tools);
  Object.assign(world.player,{x:8.82,y:2.3});
  const f=game.pairs[0].team[1];
  advance(266);
  assert.ok(game.toss(0));
  advance(36);
  Object.assign(world.player,{x:8.6,y:4.05});
  advance(64);
  assert.equal(f.duck,1);
  assert.ok(f.p.y<m.y-.5&&f.p.x>m.x);
  tools.reset();
  for(let i=0;i<150;i++){
    const prev={...f.p};
    advance(1);
    assert.ok(Math.hypot(f.p.x-prev.x,f.p.y-prev.y)<.06);
    assert.ok(town.sidewalk(f.p.x,f.p.y));
  }
  assert.ok(!f.cover&&!f.rejoining&&!f.duck);
  assert.equal(f.p.y,2.3);
  game.reset();
  assert.ok(!f.opened&&!f.cover);
});

test('two opponents can use separate snowmen without shooting into their own',()=>{
  const {tools,game,advance}=snowballLane();
  buildCover(tools);
  tools.snowmen.push({x:7,y:2.3,stage:3});
  const pair=game.pairs[0],users=new Set();
  for(let i=0;i<15*60;i++){
    advance(1);
    if(pair.team.every(f=>f.cover))assert.notEqual(pair.team[0].cover.m,pair.team[1].cover.m);
    for(const b of game.shots)if(b.from.cover){
      const {m}=b.from.cover,dx=b.tx-b.x,dy=b.ty-b.y;
      const gap=Math.abs((m.x-b.x)*dy-(m.y-b.y)*dx)/Math.hypot(dx,dy);
      assert.ok(gap>.48);
      users.add(b.from);
    }
  }
  assert.deepEqual(users,new Set(pair.team));
});

test('walkers use the curbside build and finish a turn back to the sidewalk after the exchange',()=>{
  for(const [x,y] of [[9,4.15],[4.95,3.05]]){
    const {world,game,tools}=snowballLane();
    const m={x,y,stage:2};
    tools.snowmen.push(m);
    const team=game.pairs[0].team;
    let sheltered=false,threw=false;
    for(let i=0;i<460;i++){
      if(i===110)m.stage=3;
      const before=team.map(f=>({...f.p}));
      game.tick(.05,true);
      for(const [k,f] of team.entries()){
        if(i>0)assert.ok(Math.hypot(f.p.x-before[k].x,f.p.y-before[k].y)<.16);
        assert.ok(town.sidewalk(f.p.x,f.p.y)&&world.canOccupy(f.p.x,f.p.y,.26));
        if(m.stage<3)assert.ok(!f.cover);
        if(f.duck===1)sheltered=true;
        if(f.cover&&f.wind>0)threw=true;
      }
    }
    assert.ok(sheltered&&threw);
    assert.ok(team.every(f=>!f.cover&&!f.rejoining));
  }
});
