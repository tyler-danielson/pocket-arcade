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
