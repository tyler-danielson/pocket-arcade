'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const {paths,street}=require('./isometric-attract.js');
const shovel=require('./isometric-shovel.js');
const {create}=require('./isometric-snowballs.js');

function scene(visible=()=>true,random=Math.random,shovelRandom=()=>1){
  const world=new World({systems:[],games:[]});
  world.area='street';
  Object.assign(world.player,{x:8.1,y:4.05});
  world.rejoinPlayer2();
  Object.assign(world.player2,{x:7.12,y:4.34});
  const tools=shovel.create({world,random:shovelRandom,puff(){}});
  tools.update(true,false);
  const game=create({world,tools,town,paths,visible,random});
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

const {CabinetTour,CabinetWalk,Follower}=require('./isometric-follow.js');
const traffic=require('./isometric-traffic.js'),signals=require('./isometric-signals.js');
function wanderScene(random=()=>0,kiosk=false,shovelRandom){
  const s=scene(()=>true,random,shovelRandom),{game,world:w,tools}=s;
  const roads=traffic.mainLines(),grid=signals.sideStreets();
  tools.streets=traffic.streets(roads,grid,town.village,town.sidewalk,new Map());
  const tour=new CabinetTour(w),route=kiosk?new CabinetWalk(w):tour.walk,follower=new Follower(w);
  route.streets=tools.streets;
  Object.assign(w.player,{x:1.75,y:2.3});Object.assign(w.player2,{x:.5,y:2.3});
  route.accept({id:'home',location:'home',mode:'walk'},[{point:{x:12,y:2.3},pause:.5,name:'Pizza'}]);
  function frame(dt=1/30){
    route.stepWinter(dt,!follower.rejoining,tools,game);
    route.step(0,0,dt);
    follower.step(0,0,dt,{route,wander:!kiosk});
    tools.update(true,false);
    game.tick(dt,w.area==='street');
  }
  return {...s,tour,route,follower,frame};
}

test('Wander pauses for both players to throw from cover, then finishes the original trip',()=>{
  for(const fps of [10,30,60]){
    const {route,world:w,tools,game,frame}=wanderScene();
    tools.snowmen.push({x:6.5,y:2.3,stage:3},{x:9,y:4.15,stage:3});
    w.snowRevision++;
    const order=route.request,stop=route.waypoint;
    const tucked=new Set(),throws=new Set(),replies=new Set();
    game.players[0].score=4;
    let frames=0,resumed=false;
    for(let i=0;i<35*fps&&route.walking;i++){
      const before=w.visitors.map(p=>({...p}));
      frame(1/fps);
      assert.equal(route.request,order);
      if(!route.winterActivity){
        if(frames&&w.area==='street'){
          resumed=true;
          assert.ok(game.players.every(f=>!f.joined&&!f.cover&&!f.duck));
        }
        continue;
      }
      frames++;
      const map=route.mapRoute(w.streetChart);
      assert.equal(map.phase,'pause');
      assert.equal(map.via,'Pizza');
      assert.equal(route.waypoint,stop);
      assert.equal(game.players[0].score,4);
      assert.equal(game.players[1].score,0);
      for(const {p,player,duck} of game.players){
        assert.ok(Math.hypot(p.x-before[player].x,p.y-before[player].y)<2.7/fps);
        assert.ok(w.canOccupy(p.x,p.y)&&town.sidewalk(p.x,p.y));
        if(duck===1)tucked.add(player);
      }
      for(const b of game.shots){
        if(b.automatic&&b.from.cover)throws.add(b.from.player);
        if(b.target.player>=0)replies.add(b.target.player);
      }
    }
    for(const seen of [tucked,throws,replies])assert.deepEqual(seen,new Set([0,1]));
    assert.ok(Math.abs(frames/fps-10.5)<.11&&resumed);
    assert.equal(order.status,'arrived');
    assert.equal(w.area,'home');
  }
});

test('Wander makes one decision per encounter and Walk To never joins',()=>{
  for(const kiosk of [false,true]){
    let rolls=0;
    const {route,frame,game}=wanderScene(()=>{rolls++;return .9;},kiosk);
    for(let i=0;i<500&&route.walking;i++){
      frame();
      assert.ok(!route.winterActivity&&game.players.every(f=>!f.joined));
    }
    assert.equal(rolls,kiosk?0:1);
    assert.equal(route.request.status,'arrived');
  }
});

test('a crossing, transit wait or shovel keeps the pair out of play and takeover ends it immediately',()=>{
  const {tour,route,world:w,game,tools,advance}=wanderScene();
  const dt=1/30;
  const [x,y]=shovel.sites[0];
  Object.assign(w.player,{x,y});
  assert.ok(tools.toggle());
  Object.assign(w.player,{x:8.05,y:2.3});Object.assign(w.player2,{x:7.1,y:2.3});
  advance(130);
  assert.equal(game.wander(dt,route),null);
  tools.toggle();
  route.crossing={waiting:true};
  assert.equal(game.wander(dt,route),null);
  route.crossing=null;
  route.waited=.4;
  assert.equal(game.wander(dt,route),null);
  route.waited=0;
  route.stepWinter(dt,true,tools,game);
  assert.ok(route.winterActivity);
  for(let i=0;i<12;i++){game.wander(dt,route);game.tick(dt,true);}
  const before=w.visitors.map(p=>[p.x,p.y]);
  tour.interrupt(1000);
  assert.equal(game.wander(dt,null),null);
  assert.ok(!route.winterActivity&&game.players.every(f=>!f.joined&&!f.wind&&!f.cover));
  assert.deepEqual(w.visitors.map(p=>[p.x,p.y]),before);
  assert.ok(game.toss(0),'manual throws available');
});

test('Wander borrows a shovel, clears snow, stacks a solid snowman and resumes the same trip',()=>{
  for(const fps of [10,30,60]){
    const {route,tools,game,world:w,frame}=wanderScene(()=>1,false,()=>0);
    const stop=route.waypoint,order=route.request,stand=tools.nearby(),stages=new Set();
    let borrowed=false,returned=false,cleared=0;
    for(let i=0;i<32*fps&&route.walking;i++){
      const before=w.visitors.map(p=>({...p}));
      frame(1/fps);
      const activity=route.winterActivity;
      if(!activity){
        if(borrowed&&!returned){
          assert.equal(tools.nearby(),stand);
          assert.ok(!tools.held(0)&&!w.visitors.some(p=>p.work));
          returned=true;
        }
        continue;
      }
      assert.equal(route.request,order);
      assert.equal(route.waypoint,stop);
      assert.equal(route.mapRoute(w.streetChart).phase,'pause');
      assert.ok(!game.players.some(f=>f.joined));
      for(const [i,p] of w.visitors.entries()){
        assert.ok(w.canOccupy(p.x,p.y)&&town.sidewalk(p.x,p.y));
        assert.ok(Math.hypot(p.x-before[i].x,p.y-before[i].y)<2.1/fps);
      }
      if(tools.held(0)){
        borrowed=true;
        assert.equal(tools.nearby(1),null);
        assert.equal(w.player.work.kind,'shovel');
      }
      if(w.player2.work?.kind==='pack')cleared=tools.snow.stats().cleared;
      if(tools.snowmen.length){
        const m=tools.snowmen[0];
        assert.ok(m.wander&&!w.canOccupy(m.x,m.y)&&!w.streetLanding(m.x,m.y));
        stages.add(m.stage);
      }
    }
    assert.ok(borrowed&&returned&&cleared>1);
    assert.deepEqual([...stages],[1,2,3]);
    const {cleared:cut,piled}=tools.snow.stats();
    assert.ok(Math.abs(cut-piled-.84)<.001);
    assert.equal(w.area,'home');
    assert.equal(order.status,'arrived');
  }
});

test('Wander alternates the shovel and leaves a manual shovel and unfinished builds alone',()=>{
  const {world:w,tools,route,frame}=wanderScene(()=>1,false,()=>0);
  assert.ok(tools.toggle(1));
  assert.equal(tools.wander(.1,route),null);
  assert.ok(tools.held(1));
  tools.toggle(1);
  const stand=tools.nearby(1),original={...stand};
  for(let i=0;i<160;i++){
    frame(.1);
    if(!route.winterActivity)break;
  }
  assert.equal(tools.nearby(),stand);
  assert.deepEqual(stand,original);
  assert.equal(tools.snowmen[0].stage,3);
  Object.assign(w.player,{x:12.7,y:2.3});Object.assign(w.player2,{x:11.5,y:2.3});
  assert.equal(tools.wander(.1,route),null);
  for(let i=0;i<900;i++)tools.wander(.1,null);
  for(let i=0;i<100&&tools.snowmen.length===1;i++)frame(.1);
  assert.ok(tools.held(1)&&!tools.held(0));
  assert.equal(tools.snowmen[1].stage,1);
  const before=w.visitors.map(p=>[p.x,p.y]);
  route.cancel();
  tools.wander(.1,null);
  assert.deepEqual(w.visitors.map(p=>[p.x,p.y]),before);
  assert.ok(!tools.held(1)&&w.visitors.every(p=>!p.work));
  assert.equal(tools.buildHint(1),'Add body');
});

test('shoveling skips Walk To, transit, crossings, reduced motion and previously declined shovels',()=>{
  let rolls=0;
  const decline=()=>{rolls++;return .9;};
  for(const kiosk of [true,false]){
    const {tools,route}=wanderScene(()=>1,kiosk,decline);
    const skip=()=>assert.equal(tools.wander(.1,route),null);
    route.crossing={waiting:true};skip();route.crossing=null;
    route.waited=1;skip();route.waited=0;
    route.waypoints.unshift({shelter:true,point:{x:2,y:2.3}});skip();
    route.waypoints[0]={arrival:true};skip();route.waypoints.shift();
    tools.update(true,true);skip();tools.update(true,false);
    assert.equal(rolls,0);
    for(let i=0;i<60;i++)skip();
    assert.equal(rolls,kiosk?0:1);
  }
});

test('a new obstacle, thaw or manual takeover immediately releases both players and the borrowed tool',()=>{
  for(const reason of ['obstacle','thaw','input']){
    const {tools,game,world:w,route,tour,frame}=wanderScene(()=>0,false,()=>0);
    for(let i=0;i<25;i++)frame(.1);
    assert.ok(tools.held(0));
    const before=w.visitors.map(p=>[p.x,p.y]);
    if(reason==='thaw')tools.update(false,false);
    else if(reason==='input')tour.interrupt(1234);
    else{tools.snowmen.push({...route.winterActivity.end,stage:1});w.snowRevision++;}
    route.stepWinter(.1,tour.active,tools,game);
    assert.ok(!route.winterActivity&&!tools.held(0)&&!w.visitors.some(p=>p.work));
    assert.deepEqual(w.visitors.map(p=>[p.x,p.y]),before);
  }
});
