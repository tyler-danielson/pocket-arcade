'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {World,WALK_SPEED,LAYOUT_MODES,CABINET_WIDTH,CABINET_DEPTH}=require('./isometric-world.js');
const catalog=()=>({
  genres:[{id:'classics',name:'Classics',color:'#ffd06b'},{id:'action',name:'Action',color:'#ff70be'},{id:'platformers',name:'Platformers',color:'#ae91ff'},{id:'adventure',name:'Adventure',color:'#67e5d8'},{id:'simulation',name:'Simulation',color:'#78d493'}],
  systems:[{id:'arcade',name:'Arcade'},{id:'snes',name:'SNES'},{id:'steam',name:'Steam'}],
  games:[['arcade','classics'],['arcade','action'],['snes','platformers'],['snes','adventure'],['steam','action'],['steam','adventure'],['steam','simulation']].flatMap(([systemId,genreId])=>Array.from({length:4},(_,i)=>({id:systemId+'-'+genreId+'-'+i,name:genreId+' '+i,systemId,genreId,year:[1984,1994,2004,null][i],players:['1','1–2','1-8',null][i],art:'test.png'})))
});
const move=(world,dx,dy,seconds)=>{for(let i=0;i<Math.round(seconds*60);i++)world.step(dx,dy,1/60);};
const move2=(world,dx,dy,seconds)=>{for(let i=0;i<Math.round(seconds*60);i++)world.stepPlayer2(dx,dy,1/60);};
const noOverlap=world=>{
  for(let i=0;i<world.rooms.length;i++)for(let j=i+1;j<world.rooms.length;j++){const a=world.rooms[i],b=world.rooms[j];assert.ok(a.x+a.w<=b.x||b.x+b.w<=a.x||a.y+a.h<=b.y||b.y+b.h<=a.y,a.id+' overlaps '+b.id);}
};
const reachable=world=>{
  const cell=.25,queue=[[Math.round(world.spawn.x/cell),Math.round(world.spawn.y/cell)]],visited=new Set([queue[0].join(',')]);
  for(let cursor=0;cursor<queue.length;cursor++){const [x,y]=queue[cursor];for(const[dx,dy]of[[1,0],[-1,0],[0,1],[0,-1]]){const nx=x+dx,ny=y+dy,key=nx+','+ny;if(!visited.has(key)&&world.canOccupy(nx*cell,ny*cell)){visited.add(key);queue.push([nx,ny]);}}}
  return(x,y)=>visited.has(Math.round(x/cell)+','+Math.round(y/cell));
};

test('genre rooms share compact banks across systems around a fixed concourse',()=>{
  const world=new World(catalog());
  assert.equal(world.rooms.length,5);assert.deepEqual([world.hall.w,world.hall.h],[16,16]);
  assert.equal(world.getRoomAt(world.spawn.x,world.spawn.y),null);
  assert.equal(world.rooms.find(r=>r.genreId==='action').banks.length,1);
  assert.deepEqual(world.rooms.find(r=>r.genreId==='action').systemIds,['arcade','steam']);
  for(const cabinet of world.cabinets){const room=world.getRoomAt(cabinet.x,cabinet.y);assert.equal(room.genreId,cabinet.game.genreId);assert.ok(room.banks.some(b=>b.id===cabinet.bankId&&b.systemIds.includes(cabinet.systemId)));}
  assert.deepEqual(new Set(world.cabinets.map(c=>c.facing)),new Set(['south','east']));
  assert.deepEqual(new Set(world.props.map(p=>p.type)),new Set(['token','vending','ticket']));
  assert.equal(world.rooms.find(r=>r.genreId==='simulation').entrance.x,8,'Small east room directly adjoins the concourse');
  noOverlap(world);
});

test('all genre doors and both cabinet angles remain reachable through the concourse and bank aisles',()=>{
  const world=new World(catalog());world.addSamples('arcade',21,'action');world.addSystem('simulation');
  const reaches=reachable(world);
  for(const room of world.rooms){assert.ok(reaches(room.entrance.x,room.entrance.y),room.id+' entrance');world.teleportToGenre(room.genreId);assert.ok(world.canOccupy(world.player.x,world.player.y));assert.equal(world.getRoomAt(world.player.x,world.player.y),null);}
  for(const cabinet of world.cabinets)assert.ok(reaches(cabinet.interact.x,cabinet.interact.y),cabinet.id+' controls');
  noOverlap(world);
});

test('one to five games use compact rooms regardless of how many systems supply them',()=>{
  for(const count of [1,2,3,4,5]){
    const make=separate=>new World({systems:Array.from({length:separate?count:1},(_,i)=>({id:'system'+i,name:'System '+i})),games:Array.from({length:count},(_,i)=>({id:'game'+i,name:'Game '+i,systemId:'system'+(separate?i:0),genreId:'classics'}))});
    const single=make(false),mixed=make(true),a=single.rooms[0],b=mixed.rooms[0];
    assert.deepEqual([a.w,a.h],[b.w,b.h],'System count does not reserve empty cabinet bays');
    assert.ok(b.w*b.h<80,'A small collection fits a small room');assert.equal(mixed.cabinets.length,count);assert.equal(b.banks.length,1);
    const reaches=reachable(mixed);for(const c of mixed.cabinets){assert.ok(reaches(c.interact.x,c.interact.y));assert.ok(Math.hypot(c.interact.x-b.entrance.x,c.interact.y-b.entrance.y)<10,'Games stay near the door');}
  }
  const world=new World(catalog());let area=world.rooms.find(r=>r.groupId==='classics').w*world.rooms.find(r=>r.groupId==='classics').h;
  for(let i=0;i<28;i++){world.addSamples('arcade',1,'classics');const room=world.rooms.find(r=>r.groupId==='classics');assert.ok(room.w*room.h>=area-1e-8);area=room.w*room.h;}
});

test('profile changes keep every cabinet and its position, while new collection entries resize the layout',()=>{
  const data=catalog(),world=new World(data),rooms=world.rooms,positions=world.cabinets.map(c=>[c.id,c.x,c.y]);
  const changed=world.updateCatalog({...data,games:data.games.map((g,i)=>({...g,unlocked:i%2===0}))});
  assert.equal(changed,false);assert.equal(world.rooms,rooms);assert.deepEqual(world.cabinets.map(c=>[c.id,c.x,c.y]),positions);
  assert.equal(world.games.filter(g=>!g.unlocked).length,14);assert.equal(world.cabinets.length,28);
  const grown={...data,games:[...data.games,{id:'added',name:'Added game',genreId:'classics',systemId:'arcade',unlocked:false}]};
  assert.equal(world.updateCatalog(grown),true);assert.equal(world.cabinets.length,29);assert.ok(world.cabinets.some(c=>c.id==='added'));
});

test('compact room growth retains edge-to-edge rows, cabinet depth and clear parallel aisles',()=>{
  const world=new World(catalog());
  world.addSamples('arcade',8,'classics');
  const bank=world.rooms.find(r=>r.groupId==='classics').banks[0],cabinets=world.cabinets.filter(c=>c.bankId===bank.id),rows=new Map();
  assert.equal(cabinets.length,12);assert.equal(CABINET_WIDTH,1.4);assert.equal(CABINET_DEPTH,1.25);
  for(const c of cabinets){
    const east=c.facing==='east',rowKey=c.facing+':'+(east?c.x:c.y);
    assert.equal(east?c.h:c.w,1.4);assert.equal(east?c.w:c.h,1.25);
    if(!rows.has(rowKey))rows.set(rowKey,[]);rows.get(rowKey).push(c);
  }
  assert.equal(rows.size,3);
  for(const row of rows.values()){
    const east=row[0].facing==='east';row.sort((a,b)=>east?a.y-b.y:a.x-b.x);assert.equal(row.length,4);
    for(let i=1;i<row.length;i++){
      const previous=row[i-1],current=row[i],pitch=east?current.y-previous.y:current.x-previous.x;
      const previousEdge=east?previous.y+previous.h/2:previous.x+previous.w/2,currentEdge=east?current.y-current.h/2:current.x-current.w/2;
      assert.ok(Math.abs(pitch-1.4)<1e-9,'Cabinet centers retain their original pitch');
      assert.ok(Math.abs(currentEdge-previousEdge)<1e-9,'Adjacent edges meet with no gap or overlap');
    }
  }
  for(let i=0;i<cabinets.length;i++)for(let j=i+1;j<cabinets.length;j++){
    const a=cabinets[i],b=cabinets[j],overlapX=(a.w+b.w)/2-Math.abs(a.x-b.x),overlapY=(a.h+b.h)/2-Math.abs(a.y-b.y);
    assert.ok(overlapX<=1e-9||overlapY<=1e-9,'Cabinet footprints do not overlap');
  }
  const southRows=[...rows.values()].filter(row=>row[0].facing==='south').sort((a,b)=>a[0].y-b[0].y),front=southRows[0][0],back=southRows[1][0];
  assert.ok(Math.abs((back.y-back.h/2)-(front.y+front.h/2)-1.75)<1e-9,'Parallel rows preserve the 1.75-unit aisle');
  const reaches=reachable(world),aisleY=(front.y+back.y)/2;
  for(let x=front.x;x<=front.x+4.2;x+=.25)assert.ok(reaches(x,aisleY),'The full inter-row aisle remains walkable');
  for(const c of world.cabinets)assert.ok(reaches(c.interact.x,c.interact.y),c.id+' controls remain reachable');
});

test('adding systems and games enlarges an existing genre room without creating overflow rooms',()=>{
  const world=new World(catalog()),room=world.rooms.find(r=>r.genreId==='simulation'),beforeArea=room.w*room.h;
  world.teleportToGenre('simulation');
  const newSystem=world.addSystem('simulation'),grown=world.rooms.find(r=>r.genreId==='simulation');
  assert.equal(world.rooms.length,5);assert.ok(grown.systemIds.includes(newSystem.id));assert.ok(grown.w*grown.h>beforeArea);
  assert.ok(world.games.filter(g=>g.systemId===newSystem.id).every(g=>g.genreId==='simulation'));
  const cab=world.cabinets.find(c=>c.genreId==='simulation');Object.assign(world.player,cab.interact);
  const area=grown.w*grown.h;world.addSamples('steam',30,'simulation');const expanded=world.rooms.find(r=>r.genreId==='simulation');
  assert.equal(world.rooms.length,5);assert.ok(expanded.w*expanded.h>area);assert.ok(world.canOccupy(world.player.x,world.player.y),'Repacking keeps the player on a safe floor');
  assert.ok(expanded.banks.filter(b=>b.systemId==='steam').length>1);
  assert.equal(world.games.filter(g=>g.genreId==='classics').length,4,'Selected genre growth leaves other genres unchanged');
  assert.deepEqual([world.hall.w,world.hall.h],[16,16]);noOverlap(world);
  const reaches=reachable(world);for(const c of world.cabinets)assert.ok(reaches(c.interact.x,c.interact.y),c.id);
});

test('walking stays normalized and physical walls, props, and either cabinet front block movement',()=>{
  const straight=new World(catalog()),diagonal=new World(catalog()),start={...straight.player};
  move(straight,1,0,.25);move(diagonal,1,-1,.25);
  for(const w of[straight,diagonal])assert.ok(Math.abs(Math.hypot(w.player.x-start.x,w.player.y-start.y)-WALK_SPEED*.25)<1e-8);
  for(const facing of['south','east']){const c=straight.cabinets.find(c=>c.facing===facing);Object.assign(straight.player,c.interact);move(straight,-c.front.x,-c.front.y,3);assert.ok(straight.canOccupy(straight.player.x,straight.player.y));assert.ok((straight.player.x-c.x)*c.front.x+(straight.player.y-c.y)*c.front.y>=(c.front.x?c.w:c.h)/2+.17);}
  for(const prop of straight.props)assert.equal(straight.canOccupy(prop.x,prop.y),false);
  Object.assign(straight.player,{x:-7.5,y:0});straight.step(-1,0,100);move(straight,-1,0,3);assert.ok(straight.player.x>=-7.82,'Concourse wall blocks leaving the floor');
});

test('P2 moves independently with the same cabinet, counter and wall collisions as P1',()=>{
  const world=new World(catalog()),start={...world.player},second={...world.player2};
  move2(world,1,-1,.25);
  assert.deepEqual(world.player,start);
  assert.ok(Math.abs(Math.hypot(world.player2.x-second.x,world.player2.y-second.y)-WALK_SPEED*.25)<1e-8);
  for(const facing of ['south','east']){
    const cab=world.cabinets.find(c=>c.facing===facing);Object.assign(world.player2,cab.interact);
    assert.equal(world.nearby(),null,'P2 does not select a cabinet for P1');
    assert.equal(world.roomReveal(cab.roomId,world.player2),1,'P2 reveals the room she enters');
    move2(world,-cab.front.x,-cab.front.y,3);
    assert.ok(world.canOccupy(world.player2.x,world.player2.y));
    assert.ok((world.player2.x-cab.x)*cab.front.x+(world.player2.y-cab.y)*cab.front.y>=(cab.front.x?cab.w:cab.h)/2+.17);
  }
  Object.assign(world.player2,world.ticketCounter.interact);move2(world,-1,0,3);
  assert.ok(world.player2.x>=world.ticketCounter.x+world.ticketCounter.w/2+.17);
  Object.assign(world.player2,{x:-7.5,y:0});move2(world,-1,0,3);assert.ok(world.player2.x>=-7.82);
  const stopped={...world.player2};move(world,1,0,.25);assert.deepEqual(world.player2,stopped,'P2 stays behind when P1 walks away');
});

test('layout growth preserves P2 room position, and regrouping or reset leaves both visitors on safe floor',()=>{
  const world=new World(catalog()),cab=world.cabinets.find(c=>c.genreId==='simulation');
  Object.assign(world.player2,cab.interact);
  const room=world.getRoomAt(world.player2.x,world.player2.y),offset={x:world.player2.x-room.x,y:world.player2.y-room.y};
  world.addSamples('steam',12,'simulation');
  const grown=world.rooms.find(r=>r.id===room.id);
  assert.ok(Math.abs(world.player2.x-grown.x-offset.x)<1e-8);assert.ok(Math.abs(world.player2.y-grown.y-offset.y)<1e-8);
  for(const mode of LAYOUT_MODES){world.setLayoutMode(mode);assert.ok(world.canOccupy(world.player2.x,world.player2.y));assert.ok(world.canOccupy(world.player.x,world.player.y));}
  world.reset();assert.deepEqual([world.player2.x,world.player2.y],[1.1,.8]);assert.deepEqual([world.player.x,world.player.y],[0,0]);
});

test('nearby whole-room walls and corners reveal early while distant rooms close',()=>{
  const world=new World(catalog());assert.ok(world.rooms.every(r=>world.roomReveal(r)===0),'Concourse center leaves pavilions enclosed');
  for(const room of world.rooms){
    world.teleportToGenre(room.genreId);assert.equal(world.roomReveal(room),1,'Genre shortcut opens the nearby room');
    const n=world._outward(room.entrance.edge);
    Object.assign(world.player,{x:room.entrance.x+n.x*5.5,y:room.entrance.y+n.y*5.5});
    assert.ok(world.roomReveal(room)>0&&world.roomReveal(room)<1,'Far approach reveals gradually');
    if(room.entrance.edge==='south')Object.assign(world.player,{x:room.entrance.x+(room.entrance.x<0?2:-2),y:-4});
    else if(room.entrance.edge==='north')Object.assign(world.player,{x:room.entrance.x+(room.entrance.x<0?2:-2),y:4});
    else Object.assign(world.player,{x:4,y:room.y+2});
    if(world._onFloor(world.player.x,world.player.y))assert.equal(world.roomReveal(room),1,'Near side or corner is visible without reaching its door');
    Object.assign(world.player,{x:room.x+1,y:room.y+1});assert.equal(world.roomReveal(room),1);
    world.teleportToHall();assert.equal(world.roomReveal(room),0);
  }
  Object.assign(world.player,{x:world.bounds.maxX+10,y:world.bounds.maxY+10});assert.ok(world.rooms.every(r=>world.roomReveal(r)===0),'Off-floor positions cannot reveal rooms');
});

test('each orientation inspects only its front controls and room reveal cannot trigger through walls',()=>{
  const world=new World(catalog());
  for(const facing of['south','east']){
    const c=world.cabinets.find(c=>c.facing===facing),f=c.front;
    Object.assign(world.player,c.interact);assert.equal(world.nearby().id,c.id);
    Object.assign(world.player,{x:c.x-f.x*.9,y:c.y-f.y*.9});assert.notEqual(world.nearby()?.id,c.id,'Back is not interactive');
    Object.assign(world.player,{x:c.x+f.y*.85,y:c.y+f.x*.85});assert.notEqual(world.nearby()?.id,c.id,'Side is not interactive');
    Object.assign(world.player,{x:c.interact.x+f.x*1.5,y:c.interact.y+f.y*1.5});assert.notEqual(world.nearby()?.id,c.id,'Out of reach');
  }
  world.teleportToGenre('classics');assert.equal(world.nearby(),null);
});

test('1,000 games expand five rooms with unique reachable controls and safe reset',()=>{
  const world=new World(catalog());assert.equal(world.loadStress(1000),1000);assert.equal(world.rooms.length,5);assert.equal(world.cabinets.length,1000);
  assert.equal(new Set(world.cabinets.map(c=>c.id)).size,1000);assert.equal(new Set(world.cabinets.map(c=>c.x+','+c.y)).size,1000);
  for(const c of world.cabinets)assert.ok(world.canOccupy(c.interact.x,c.interact.y),c.id);
  for(const r of world.rooms){assert.ok(r.banks.every(b=>b.count<=12));assert.ok(world.teleportToGenre(r.genreId));assert.ok(world.canOccupy(world.player.x,world.player.y));assert.ok(world.canOccupy(r.entrance.x,r.entrance.y));}
  noOverlap(world);assert.deepEqual([world.hall.w,world.hall.h],[16,16]);
  world.reset();assert.equal(world.games.length,28);assert.equal(world.rooms.length,5);assert.deepEqual([world.player.x,world.player.y],[0,0]);
});

test('new genre wings connect without overlapping existing genre rooms',()=>{
  const data=catalog();for(let i=0;i<4;i++)data.games.push({id:'extra-'+i,name:'Extra '+i,systemId:'steam',genreId:'extra-'+i});
  const world=new World(data);assert.equal(world.rooms.length,9);noOverlap(world);
  const reaches=reachable(world);for(const room of world.rooms)assert.ok(reaches(room.entrance.x,room.entrance.y),room.id);for(const c of world.cabinets)assert.ok(reaches(c.interact.x,c.interact.y),c.id);
});

test('every layout keeps each game once, with reachable rooms and cabinet controls',()=>{
  const world=new World(catalog()),originalGames=JSON.stringify(world.games),counts={genre:5,system:3,all:1,decade:4,players:3};
  for(const mode of LAYOUT_MODES){
    assert.equal(world.setLayoutMode(mode),true);assert.equal(world.layoutMode,mode);assert.equal(world.rooms.length,counts[mode]);
    assert.equal(world.cabinets.length,world.games.length);assert.equal(new Set(world.cabinets.map(c=>c.id)).size,world.games.length);
    assert.equal(world.groups.reduce((total,group)=>total+group.count,0),world.games.length);
    assert.deepEqual(world.groups.map(g=>g.id),world.rooms.map(r=>r.groupId));
    const reaches=reachable(world);
    for(const room of world.rooms){
      assert.equal(room.groupType,mode);assert.equal(room.genreId,mode==='genre'?room.groupId:null);
      assert.ok(reaches(room.entrance.x,room.entrance.y),mode+' '+room.id+' entrance');
      assert.ok(world.teleportToGroup(room.groupId));assert.ok(world.canOccupy(world.player.x,world.player.y));
    }
    for(const c of world.cabinets){assert.equal(c.genreId,c.game.genreId);assert.ok(reaches(c.interact.x,c.interact.y),mode+' '+c.id+' controls');}
    noOverlap(world);assert.equal(JSON.stringify(world.games),originalGames,'Sorting leaves game metadata unchanged');
  }
  assert.equal(world.setLayoutMode('invalid'),false);assert.equal(world.layoutMode,'players');
  assert.equal(world.teleportToGroup('missing'),false);
});

test('system rooms retain genre labels in shared banks, and era/player grouping remains accurate',()=>{
  const world=new World(catalog());world.setLayoutMode('system');
  const steam=world.rooms.find(r=>r.groupId==='steam');
  assert.deepEqual(steam.banks.map(b=>b.label),['Action · Adventure · Simulation']);
  assert.ok(steam.banks.every(b=>b.systemId==='steam'));
  assert.ok(world.teleportToSystem('steam'));assert.ok(world.roomReveal(steam)>0);
  world.setLayoutMode('decade');assert.deepEqual(world.groups.map(g=>[g.name,g.count]),[['1980s',7],['1990s',7],['2000s',7],['Unknown era',7]]);
  world.setLayoutMode('players');assert.deepEqual(world.groups.map(g=>[g.id,g.count]),[['solo',7],['multiplayer',14],['unknown',7]]);
});

test('the west-wall ticket booth blocks the staff area and keeps its front reachable in every layout',()=>{
  const world=new World(catalog()),ticket=world.ticketCounter,position={x:ticket.x,y:ticket.y};
  assert.ok(Math.abs(ticket.x-ticket.w/2-world.hall.x)<=.05+1e-9,'Booth back sits flush with the west wall');
  assert.deepEqual(ticket.front,{x:1,y:0});assert.deepEqual(ticket.interact,{x:-5.45,y:1});
  assert.equal(world.nearbyTicket(),null);assert.ok(reachable(world)(ticket.interact.x,ticket.interact.y));
  Object.assign(world.player,ticket.interact);assert.equal(world.nearbyTicket()?.id,'ticket-desk');
  for(const y of [ticket.y-ticket.h/2+.1,ticket.y,ticket.y+ticket.h/2-.1])assert.equal(world.canOccupy(ticket.x,y),false,'Entire staff area is blocked');
  move(world,-1,0,3);assert.ok(world.player.x>=ticket.x+ticket.w/2+.17,'Walking into the counter stops at its front');
  Object.assign(world.player,{x:ticket.x-ticket.w/2-.3,y:ticket.y});assert.equal(world.nearbyTicket(),null,'No interaction from behind');
  Object.assign(world.player,{x:ticket.x,y:ticket.y+ticket.h/2+.3});assert.equal(world.nearbyTicket(),null,'No interaction at its side');
  Object.assign(world.player,{x:ticket.interact.x+1.5,y:ticket.interact.y});assert.equal(world.nearbyTicket(),null,'No interaction out of reach');
  Object.assign(world.player,ticket.interact);
  for(const mode of LAYOUT_MODES){
    world.setLayoutMode(mode);assert.deepEqual({x:world.ticketCounter.x,y:world.ticketCounter.y},position);
    assert.deepEqual({x:world.player.x,y:world.player.y},ticket.interact);assert.ok(world.canOccupy(world.player.x,world.player.y));assert.equal(world.nearbyTicket()?.id,'ticket-desk');
    assert.ok(reachable(world)(ticket.interact.x,ticket.interact.y),mode+' counter approach');
  }
});

test('west expansion passages stay above the booth and connect both small and growing wings',()=>{
  const data=catalog();data.games.push({id:'west-game',name:'West game',systemId:'steam',genreId:'west'});
  const world=new World(data);
  for(const amount of [0,30]){
    if(amount)world.addSamples('steam',amount,'west');
    const wing=world.rooms.find(r=>r.groupId==='west'),connection=world.floors.find(f=>f.id==='west-connection'),ticket=world.ticketCounter;
    assert.ok(connection.y+connection.h<ticket.y-ticket.h/2,'West passage clears the booth');
    const reaches=reachable(world);assert.ok(reaches(wing.entrance.x,wing.entrance.y));
    assert.ok(reaches(ticket.interact.x,ticket.interact.y));
    for(const c of world.cabinets)assert.ok(reaches(c.interact.x,c.interact.y),c.id+' remains reachable');
    noOverlap(world);
  }
});

test('selected-genre growth works in other layouts and reset restores genre rooms',()=>{
  const world=new World(catalog());world.setLayoutMode('system');
  const steam=world.rooms.find(r=>r.groupId==='steam'),area=steam.w*steam.h;
  Object.assign(world.player,world.cabinets.find(c=>c.systemId==='steam').interact);
  const samples=world.addSamples('steam',30,'simulation');
  assert.equal(world.layoutMode,'system');assert.equal(world.rooms.length,3);assert.ok(samples.every(g=>g.genreId==='simulation'));
  const grown=world.rooms.find(r=>r.groupId==='steam');assert.ok(grown.w*grown.h>area);assert.ok(world.canOccupy(world.player.x,world.player.y));
  world.setLayoutMode('all');const newSystem=world.addSystem('action');
  assert.equal(world.rooms.length,1);assert.ok(world.rooms[0].systemIds.includes(newSystem.id));assert.ok(world.games.filter(g=>g.systemId===newSystem.id).every(g=>g.genreId==='action'));
  world.reset();assert.equal(world.layoutMode,'genre');assert.equal(world.games.length,28);assert.equal(world.rooms.length,5);assert.deepEqual([world.player.x,world.player.y],[0,0]);
});
