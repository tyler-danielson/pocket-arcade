/* Standalone visual prototype: world geometry and walking, with no launcher side effects. */
(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.ArcadeWorld = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const ROOM_WIDTH = 12, ROOM_HEIGHT = 11, ROW_PITCH = 14;
  const CAPACITY = 12, PLAYER_RADIUS = 0.18, WALK_SPEED = 3.15;
  const DOOR_LANDING = 2.18;
  const CABINET_WIDTH = 1.4, CABINET_DEPTH = 1.25;
  const CELL_SIZE = 2, HALL_HALF_WIDTH = 8;
  const REVEAL_START = 6.5, REVEAL_FULL = 4.5;
  const LAYOUT_MODES = ['genre','system','all','decade','players'];
  const decadeId = game => Number.isFinite(Number(game.year)) && Number(game.year)>=1900 ? String(Math.floor(Number(game.year)/10)*10) : 'unknown';
  const playersId = game => {
    const text=String(game.players||'')+' '+String(game.playersDetail||'');
    const maximum=Math.max(0,...(text.match(/\d+/g)||[]).map(Number));
    if(maximum>1||/co.?op|multiplayer|head.to.head/i.test(text))return 'multiplayer';
    if(maximum===1||/single.player|solo/i.test(text))return 'solo';
    return 'unknown';
  };
  // Two compact parallel runs and a perpendicular bank, with clear aisles between them.
  // Fill neighboring cabinets first; larger collections add parallel rows.
  const CABINET_SLOTS = [
    [4.75, 2.1, 'south'], [1.6, 2, 'east'], [6.15, 2.1, 'south'], [1.6, 3.4, 'east'],
    [4.75, 5.1, 'south'], [6.15, 5.1, 'south'], [1.6, 4.8, 'east'], [7.55, 2.1, 'south'],
    [7.55, 5.1, 'south'], [1.6, 6.2, 'east'], [8.95, 2.1, 'south'], [8.95, 5.1, 'south']
  ];
  const clone = value => JSON.parse(JSON.stringify(value));
  const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
  // The arcade can expand indefinitely. Give the block and the house their own
  // coordinates so a growing pavilion can never cover a sidewalk or front door.
  function doorway(x,y,destination,label,side=1,alongX=true){
    const interact=alongX?{x,y:y+side*1.15}:{x:x+side*1.15,y};
    return {x,y,destination,label,side,alongX,half:1.13,threshold:1.06,interact};
  }
  const doors={
    arcade:[doorway(0,-8,'street','Go outside')],
    street:[doorway(0,0,'arcade','Enter arcade'),doorway(15,0,'home','Go home')],
    home:[doorway(0,0,'street','Go outside',-1)]
  };
  const town=typeof module==='object'&&module.exports?require('./isometric-town.js'):window.ArcadeTown;
  const street=town.place;
  const arcadeDoors=new Map([['arcade',doors.street[0]]]);
  for(const {point,id,name} of town.branches){
    const door={...doorway(point.x,point.y,'arcade','Enter '+name),key:id};
    arcadeDoors.set(id,door);
    doors.street.push(door);
  }
  for(const {id,name,step,alongX} of Object.values(town.venues)){
    doors.street.push(doorway(step.x,step.y,id,'Enter '+name,1,alongX));
    doors[id]=[doorway(0,0,'street','Go outside',-1)];
  }
  const house=typeof module==='object'&&module.exports?require('./isometric-house.js'):window.ArcadeHouse;
  const levels=typeof module==='object'&&module.exports?require('./isometric-levels.js'):window.ArcadeLevels;
  function cabinetBank(count){
    const slots=CABINET_SLOTS.slice(0,count).map(([x,y,facing])=>({x,y,facing,w:facing==='east'?CABINET_DEPTH:CABINET_WIDTH,h:facing==='east'?CABINET_WIDTH:CABINET_DEPTH}));
    const minX=Math.min(...slots.map(c=>c.x-c.w/2)),minY=Math.min(...slots.map(c=>c.y-c.h/2));
    const maxX=Math.max(...slots.map(c=>c.x+c.w/2)),maxY=Math.max(...slots.map(c=>c.y+c.h/2));
    return{w:maxX-minX+1.2,h:maxY-minY+2.2,slots:slots.map(c=>({...c,x:c.x-minX+.6,y:c.y-minY+.6}))};
  }
  const pointSegmentDistanceSq = (x, y, line) => {
    const dx = line.x2 - line.x1, dy = line.y2 - line.y1;
    const lengthSq = dx * dx + dy * dy;
    const t = lengthSq ? clamp(((x - line.x1) * dx + (y - line.y1) * dy) / lengthSq, 0, 1) : 0;
    return (x - line.x1 - t * dx) ** 2 + (y - line.y1 - t * dy) ** 2;
  };

  class SpatialIndex {
    constructor() { this.cells = new Map(); }
    insert(item, x1, y1, x2, y2) {
      for (let x = Math.floor(x1 / CELL_SIZE); x <= Math.floor(x2 / CELL_SIZE); x++) {
        for (let y = Math.floor(y1 / CELL_SIZE); y <= Math.floor(y2 / CELL_SIZE); y++) {
          const key = x + ',' + y;
          if (!this.cells.has(key)) this.cells.set(key, []);
          this.cells.get(key).push(item);
        }
      }
    }
    near(x, y, radius) {
      const items = new Set();
      for (let cx = Math.floor((x - radius) / CELL_SIZE); cx <= Math.floor((x + radius) / CELL_SIZE); cx++) {
        for (let cy = Math.floor((y - radius) / CELL_SIZE); cy <= Math.floor((y + radius) / CELL_SIZE); cy++) {
          for (const item of this.cells.get(cx + ',' + cy) || []) items.add(item);
        }
      }
      return items;
    }
  }

  class World {
    constructor(catalog,initialLayout='genre') {
      this.initialLayout=initialLayout;
      // Temporary street obstacles belong to this world, never the shared town index.
      this.snowmen=[];
      this.snowRevision=0;
      this._initial = clone(catalog || { systems: [], games: [] });
      this._sampleSerial = 0;
      this._nearbyId = null;
      this.layoutMode = this.initialLayout;
      this.rowPitch = ROW_PITCH;
      this.systems = clone(this._initial.systems || []);
      this.games = clone(this._initial.games || []);
      this.spawn = { x: 0, y: 0 };
      this.area = 'arcade';
      this.arcadeSite = 'arcade';
      this.player = { ...this.spawn, facing: 'nw', moving: false };
      this.player2 = { x: 1.1, y: .8, facing: 'nw', moving: false };
      this._pair=[this.player,this.player2];
      this._solo=[this.player];
      this._away=null;
      this.returnStop=null;
      this._arrival2=null;
      this._build();
    }


    _build() {
      const previous=this.levels?.[this.area]?.rooms.find(room=>this.player.x>=room.x&&this.player.x<=room.x+room.w&&this.player.y>=room.y&&this.player.y<=room.y+room.h);
      const oldPosition=previous?{id:previous.id,x:this.player.x-previous.x,y:this.player.y-previous.y}:null;
      const previous2=this.levels?.[this.player2Area]?.rooms.find(room=>this.player2.x>=room.x&&this.player2.x<=room.x+room.w&&this.player2.y>=room.y&&this.player2.y<=room.y+room.h);
      const oldPosition2=previous2?{id:previous2.id,x:this.player2.x-previous2.x,y:this.player2.y-previous2.y}:null;
      this.rooms=[];this.cabinets=[];this.levels={};
      this._cabinetById=new Map();this._roomsBySystem=new Map();this._roomById=new Map();
      const systemIds=new Set(this.systems.map(s=>s.id));
      for(const game of this.games){
        if(!systemIds.has(game.systemId)){this.systems.push({id:game.systemId,name:game.systemId,color:'#66d8cb'});systemIds.add(game.systemId);}
        if(!game.genreId)game.genreId='classics';
      }
      this.home=house.build(this.systems,this.games);
      for(const floor of Object.values(this.home.floors)){
        floor.doors=[...(doors[floor.id]||[]),...floor.stairs];
      }
      const defaults=[{id:'classics',name:'Classics',color:'#ffd06b'},{id:'action',name:'Action',color:'#ff70be'},{id:'platformers',name:'Platformers',color:'#ae91ff'},{id:'adventure',name:'Adventure',color:'#67e5d8'},{id:'simulation',name:'Simulation',color:'#78d493'}];
      const definitions=clone(this._initial.genres||defaults),defined=new Set(definitions.map(g=>g.id));
      for(const game of this.games)if(!defined.has(game.genreId)){definitions.push({id:game.genreId,name:game.genre||game.genreId,color:'#83b9e3'});defined.add(game.genreId);}
      this.genres=definitions.filter(genre=>this.games.some(game=>game.genreId===genre.id));
      const groupId=game=>this.themed?levels.theme(game):this.layoutMode==='genre'?game.genreId:this.layoutMode==='system'?game.systemId:this.layoutMode==='decade'?decadeId(game):this.layoutMode==='players'?playersId(game):'all';
      const gamesByGroup=new Map();
      for(const game of this.games){const id=groupId(game);if(!gamesByGroup.has(id))gamesByGroup.set(id,[]);gamesByGroup.get(id).push(game);}
      let groupDefinitions;
      if(this.themed)groupDefinitions=levels.groups(gamesByGroup);
      else if(this.layoutMode==='genre')groupDefinitions=this.genres;
      else if(this.layoutMode==='system')groupDefinitions=this.systems;
      else if(this.layoutMode==='all')groupDefinitions=[{id:'all',name:'All games',color:'#75e9e0'}];
      else if(this.layoutMode==='decade')groupDefinitions=[...gamesByGroup.keys()].sort((a,b)=>a==='unknown'?1:b==='unknown'?-1:Number(a)-Number(b)).map((id,index)=>({id,name:id==='unknown'?'Unknown era':id+'s',color:['#ffd06b','#ff70be','#ae91ff','#67e5d8','#78d493'][index%5]}));
      else groupDefinitions=[{id:'solo',name:'Solo adventures',color:'#ae91ff'},{id:'multiplayer',name:'Better together',color:'#ffb96b'},{id:'unknown',name:'Players unknown',color:'#83b9e3'}];
      this.groups=groupDefinitions.filter(group=>gamesByGroup.has(group.id)).map(group=>({level:group.level||'arcade',summary:group.summary,id:group.id,name:group.name,color:group.color||'#75e9e0',count:gamesByGroup.get(group.id).length}));
      // A layout groups every game once; banks expand within rooms instead of making room chains.
      for(const group of this.groups){
        const games=gamesByGroup.get(group.id),bankSpecs=[],ordered=[];
        const systemIds=this.systems.filter(system=>games.some(game=>game.systemId===system.id)).map(system=>system.id);
        const sections=this.layoutMode==='system'?this.genres:this.systems;
        for(const section of sections){
          const entries=games.filter(game=>this.layoutMode==='system'?game.genreId===section.id:game.systemId===section.id);
          ordered.push(...entries);
        }
        // A partial system shares a bay with its neighbors; it never reserves twelve empty slots.
        for(let offset=0;offset<ordered.length;offset+=CAPACITY){
          const entries=ordered.slice(offset,offset+CAPACITY),ids=[...new Set(entries.map(game=>this.layoutMode==='system'?game.genreId:game.systemId))];
          const labels=ids.map(id=>sections.find(section=>section.id===id)).filter(Boolean);
          bankSpecs.push({systemId:entries[0].systemId,sectionId:'bay',label:labels.map(s=>s.name).join(' · '),color:labels.length===1?labels[0].color||group.color:group.color,index:offset/CAPACITY,games:entries,...cabinetBank(entries.length)});
        }
        const columns=Math.ceil(Math.sqrt(bankSpecs.length)),rows=Math.ceil(bankSpecs.length/columns);
        const widths=Array.from({length:columns},(_,c)=>Math.max(...bankSpecs.filter((_,i)=>i%columns===c).map(b=>b.w)));
        const heights=Array.from({length:rows},(_,r)=>Math.max(...bankSpecs.slice(r*columns,(r+1)*columns).map(b=>b.h)));
        bankSpecs.forEach((bank,i)=>{bank.x=1+widths.slice(0,i%columns).reduce((a,b)=>a+b+1.2,0);bank.y=1+heights.slice(0,Math.floor(i/columns)).reduce((a,b)=>a+b+1.2,0);});
        const room={level:group.level,theme:this.themed?group.id:null,id:this.layoutMode+'-'+group.id,groupId:group.id,groupType:this.layoutMode,genreId:this.layoutMode==='genre'?group.id:null,name:group.name,color:group.color,index:0,systemIds,banks:[],bankColumns:columns,bankRows:rows,gameCount:games.length,w:Math.max(this.themed?9.15:7,widths.reduce((a,b)=>a+b,0)+(columns-1)*1.2+2),h:Math.max(this.themed?8.6:6,heights.reduce((a,b)=>a+b,0)+(rows-1)*1.2+2),_bankSpecs:bankSpecs};
        this.rooms.push(room);this._roomById.set(room.id,room);
      }
      for(const info of this.themed?levels.levels:levels.levels.slice(0,1))this._buildFloor(info);
      this._buildDirectory();
      if(!this.place&&!this.levels[this.area])this.teleportToHall();
      if(oldPosition){const room=this._roomById.get(oldPosition.id);if(room?.level===this.area)Object.assign(this.player,{x:room.x+oldPosition.x,y:room.y+oldPosition.y});}
      if(!this.canOccupy(this.player.x,this.player.y)){
        const room=oldPosition&&this._roomById.get(oldPosition.id),n=room&&this._outward(room.entrance.edge);
        const safe=room?.level===this.area?{x:room.entrance.x-n.x*.8,y:room.entrance.y-n.y*.8}:this.spawn;
        Object.assign(this.player,this.place?this.doors[0].interact:this.canOccupy(safe.x,safe.y)?safe:this.spawn);
      }
      if(oldPosition2){const room=this._roomById.get(oldPosition2.id);if(room?.level===this.player2Area)Object.assign(this.player2,{x:room.x+oldPosition2.x,y:room.y+oldPosition2.y});}
      if(!this.canOccupy(this.player2.x,this.player2.y,PLAYER_RADIUS,this.player2Area))this.rejoinPlayer2();
      else if(this._away)this._locatePlayer2(this.player2Area,this.player2Site);
      this._nearbyId=null;
    }

    _buildFloor(info){
      const hall={id:'concourse',type:'hall',name:info.name,x:-8,y:-8,w:16,h:16};
      const deck=this.levels[info.id]={...info,hall,floors:[hall],rooms:this.rooms.filter(r=>r.level===info.id),
        cabinets:[],walls:[],props:[],stairs:[],doors:[...(doors[info.id]||[])],
        wallIndex:new SpatialIndex(),cabinetIndex:new SpatialIndex(),propIndex:new SpatialIndex()};
      // Corner pavilions grow away from a fixed square concourse.
      deck.rooms.slice(0,4).forEach((room,index)=>{
        const west=index%2===0,north=index<2;room.x=west?-1-room.w:1;room.y=north?-8-room.h:8;room.side=north?'north':'south';
        const edge=north?'south':'north',doorX=(west?-1:1)*(this.themed?5.46:5);
        room.doors=[{edge,start:doorX-room.x-1.2,length:2.4}];room.entrance={x:doorX,y:north?-8:8,edge};
      });
      const cornerRight=Math.max(8,...deck.rooms.slice(0,4).map(r=>r.x+r.w)),cornerLeft=Math.min(-8,...deck.rooms.slice(0,4).map(r=>r.x));
      // Extra genres have separate east/west pavilions off shared side aisles.
      for(const side of ['east','west']){
        const wings=deck.rooms.slice(4).filter((_,i)=>i%2===(side==='east'?0:1));if(!wings.length)continue;
        // Keep the west passage above the staffed ticket booth's full footprint.
        const connectionY=side==='west'?-4.5:0;
        if(wings.length===1&&wings[0].h<=16){
          const room=wings[0],edge=side==='east'?'west':'east';
          room.x=side==='east'?8:-8-room.w;room.y=clamp(connectionY,-8+room.h/2,8-room.h/2)-room.h/2;room.side=side;
          room.doors=[{edge,start:connectionY-room.y-1.2,length:2.4}];room.entrance={x:side==='east'?8:-8,y:connectionY,edge};
          deck.floors.push({id:side+'-connection',type:'corridor',x:side==='east'?7.5:-8.5,y:connectionY-1.5,w:1,h:3});
          continue;
        }
        const axis=side==='east'?cornerRight+3.5:cornerLeft-3.5;let lastBottom;
        wings.forEach((room,index)=>{const centerY=index?lastBottom+3+room.h/2:0;room.x=side==='east'?axis+1.5:axis-1.5-room.w;room.y=centerY-room.h/2;room.side=side;
          const edge=side==='east'?'west':'east';room.doors=[{edge,start:room.h/2-1.2,length:2.4}];room.entrance={x:side==='east'?room.x:room.x+room.w,y:centerY,edge};lastBottom=room.y+room.h;});
        deck.floors.push({id:side+'-spine',type:'corridor',x:axis-1.5,y:connectionY-1.5,w:3,h:wings[wings.length-1].entrance.y-connectionY+3});
        deck.floors.push({id:side+'-connection',type:'corridor',x:side==='east'?8:axis-1.5,y:connectionY-1.5,w:Math.abs(axis-(side==='east'?8:-8))+1.5,h:3});
      }
      const wall=(x1,y1,x2,y2,room,edge)=>{
        if(Math.abs(x1-x2)+Math.abs(y1-y2)<.0001)return;
        const segment={x1,y1,x2,y2,roomId:room?.id||null,genreId:room?.genreId||null,color:room?.color||'#78b9ce',systemId:null,edge};
        deck.walls.push(segment);deck.wallIndex.insert(segment,Math.min(x1,x2),Math.min(y1,y2),Math.max(x1,x2),Math.max(y1,y2));
      };
      for(const room of deck.rooms){
        const {_bankSpecs,...floor}=room;deck.floors.push({...floor,type:'room'});
        for(const edge of ['north','south','west','east']){
          const horizontal=edge==='north'||edge==='south',length=horizontal?room.w:room.h;
          const point=t=>horizontal?[room.x+t,room.y+(edge==='south'?room.h:0)]:[room.x+(edge==='east'?room.w:0),room.y+t];
          let cursor=0;
          for(const door of room.doors.filter(d=>d.edge===edge).sort((a,b)=>a.start-b.start)){wall(...point(cursor),...point(door.start),room,edge);cursor=door.start+door.length;}
          wall(...point(cursor),...point(length),room,edge);
        }
        room._bankSpecs.forEach((spec,index)=>{
          const bank={id:room.id+'-'+spec.sectionId+'-'+spec.index,systemId:spec.systemId,systemIds:[...new Set(spec.games.map(g=>g.systemId))],label:spec.label,color:spec.color,index:spec.index,x:room.x+spec.x,y:room.y+spec.y,w:spec.w,h:spec.h,count:spec.games.length,runs:[]};
          room.banks.push(bank);
          spec.games.forEach((game,slot)=>{
            const {x:localX,y:localY,facing}=spec.slots[slot],east=facing==='east',front=east?{x:1,y:0}:{x:0,y:1};
            const cabinet={level:deck.id,id:game.id,game,systemId:game.systemId,genreId:game.genreId,groupId:room.groupId,roomId:room.id,bankId:bank.id,x:bank.x+localX,y:bank.y+localY,facing,front,w:east?CABINET_DEPTH:CABINET_WIDTH,h:east?CABINET_WIDTH:CABINET_DEPTH};
            cabinet.interact={x:cabinet.x+front.x*.95,y:cabinet.y+front.y*.95};
            deck.cabinets.push(cabinet);this.cabinets.push(cabinet);this._cabinetById.set(cabinet.id,cabinet);
            deck.cabinetIndex.insert(cabinet,cabinet.x-cabinet.w/2,cabinet.y-cabinet.h/2,cabinet.x+cabinet.w/2,cabinet.y+cabinet.h/2);
            const key=facing+':'+(east?localX:localY),run=bank.runs.find(r=>r.key===key);
            const x=cabinet.x-cabinet.w/2-.08,y=cabinet.y-cabinet.h/2-.08,w=cabinet.w+.16,h=cabinet.h+.16;
            if(run){const right=Math.max(run.x+run.w,x+w),bottom=Math.max(run.y+run.h,y+h);run.x=Math.min(run.x,x);run.y=Math.min(run.y,y);run.w=right-run.x;run.h=bottom-run.y;}
            else bank.runs.push({key,x,y,w,h,facing});
          });
        });
        delete room._bankSpecs;
        for(const systemId of room.systemIds){if(!this._roomsBySystem.has(systemId))this._roomsBySystem.set(systemId,[]);this._roomsBySystem.get(systemId).push(room);}
      }
      if(this.themed)levels.decorate(deck,house,wall);
      // Room walls own the shared boundaries; close only uncovered concourse edges.
      for(const edge of ['north','south','west','east']){
        const horizontal=edge==='north'||edge==='south',intervals=[];
        if(horizontal){for(const room of deck.rooms.slice(0,4))if(room.side===edge)intervals.push([Math.max(-8,room.x),Math.min(8,room.x+room.w)]);}
        else{const connection=deck.floors.find(f=>f.id===edge+'-connection');if(connection)intervals.push([connection.y,connection.y+connection.h]);}
        const point=t=>horizontal?[t,edge==='north'?-8:8]:[edge==='west'?-8:8,t];let cursor=-8;
        for(const [start,end]of intervals.sort((a,b)=>a[0]-b[0])){if(start>cursor)wall(...point(cursor),...point(start),null,edge);cursor=Math.max(cursor,end);}
        if(cursor<8)wall(...point(cursor),...point(8),null,edge);
      }
      if(deck.id==='arcade'){
        deck.ticketCounter={id:'ticket-desk',type:'ticket',x:-7,y:1,w:1.9,h:6,interact:{x:-5.45,y:1},front:{x:1,y:0}};
        deck.props.push({id:'token-counter',type:'token',x:-2.6,y:-7.15,w:1.1,h:.8},{id:'vending-machine',type:'vending',x:this.themed?3.15:2.98,y:-7.15,w:1.4,h:.9},deck.ticketCounter);
      }
      for(const prop of deck.props){
        deck.propIndex.insert(prop,prop.x-prop.w/2,prop.y-prop.h/2,prop.x+prop.w/2,prop.y+prop.h/2);
      }
      deck.bounds={minX:Math.min(...deck.floors.map(f=>f.x)),minY:Math.min(...deck.floors.map(f=>f.y)),maxX:Math.max(...deck.floors.map(f=>f.x+f.w)),maxY:Math.max(...deck.floors.map(f=>f.y+f.h))};
    }

    // Map rectangles share a top-left origin. Keep walking goals on the game
    // side so a touch selection can only refer to a room in this layout.
    _buildDirectory(){
      this._roomGoals=new Map();
      const systems=new Map(this.systems.map(s=>[s.id,s]));
      this.floorPlans=[...Object.values(this.levels),...Object.values(this.home.floors)].map(f=>{
        const home=!!this.home.floors[f.id],rooms=[],fixtures=[];
        const add=(r,goal,detail,count=null)=>{
          const id=f.id+':'+r.id;
          this._roomGoals.set(id,{id,area:f.id,goal,room:true});
          rooms.push({id,name:r.name,color:r.color,x:r.x,y:r.y,w:r.w,h:r.h,detail,count});
        };
        const fixture=(kind,{x,y,w,h})=>fixtures.push({kind,x:x-w/2,y:y-h/2,w,h});
        // Use the same openings for the kiosk and the sliding panels. These
        // stay on the current floor, outside the travel graph in f.doors.
        f.interiorDoors=[];
        const entrance=(room,opening)=>{
          const {x,y,w,h}=opening;
          fixture('door',opening);
          f.interiorDoors.push({key:'room:'+room.id,room,x,y,alongX:w>h,half:Math.max(w,h)/2});
        };
        const links=[];
        if(f.stairHall)links.push(home?'Follow the teal runner to the stairs':'Stairs through the east passage');
        for(const d of f.doors)if(!d.stair){
          fixture('exit',{x:d.x,y:d.y,w:2.25,h:.32});
          links.push('Street exit');
        }
        if(home){
          const y=f.y+f.h/2,left=f.rooms.find(r=>r.partition<0).partition,right=f.rooms.find(r=>r.partition>0).partition;
          add({id:'hall',name:f.id==='home'?'Front hall':'Landing',color:f.color,x:left,y:f.y,w:right-left,h:f.h},
            {x:0,y},links.join(' · '));
          for(const r of f.rooms){
            const labels=r.stations.map(s=>house.describe(s,id=>systems.get(id)));
            add({...r,x:r.x-house.WIDTH/2,y:f.y,w:house.WIDTH,h:f.h},{x:r.x,y},
              labels.join(' · ')||'No systems yet',labels.length);
            const [back,front]=f.walls.filter(w=>!w.rail&&w.x===r.partition);
            const a=back.y+back.h/2,b=front.y-front.h/2;
            entrance(r,{x:r.partition,y:(a+b)/2,w:back.w,h:b-a});
          }
          for(const tv of f.stations)fixture('tv',tv);
          for(const obj of f.furniture)fixture('furniture',obj);
        }else{
          add({...f.hall,id:'hall',color:f.color},{x:0,y:0},links.join(' · ')||'Main hall');
          for(const r of f.rooms){
            const {x,y,edge}=r.entrance,n=this._outward(edge),width=r.doors[0].length;
            add(r,{x:x-n.x*.85,y:y-n.y*.85},levels.themes.find(t=>t.id===r.theme)?.summary||'Arcade games',r.gameCount);
            entrance(r,{x,y,w:n.x ? .24 : width,h:n.y ? .24 : width});
          }
          for(const r of f.floors)if(r.type==='corridor'&&r!==f.stairHall){
            fixtures.push({kind:r.type,x:r.x,y:r.y,w:r.w,h:r.h});
          }
          for(const c of f.cabinets)fixture('cabinet',c);
          for(const p of f.props)if(!p.rail)fixture('furniture',p);
        }
        if(f.stairHall){
          const a=f.stairHall;
          f.interiorDoors.push({key:'stairHall',x:a.x,y:a.cy,alongX:false,half:(home?f.passage.w:f.passage.h)/2});
          if(home)fixtures.push(f.passage);
          add(a,{x:a.cx,y:a.cy},f.stairs.map(d=>(d.up?'Up to ':'Down to ')+d.code).join(' · '));
        }
        const stairs=f.stairs.map(d=>({x:d.x-1.28,y:Math.min(d.start,d.y),w:2.56,h:d.run,
          steps:d.steps,up:d.up,code:d.code}));
        return {area:f.id,building:home?'home':'arcade',code:f.code,name:f.name,rooms,fixtures,stairs};
      });
    }
    get currentRoomId(){
      if(!this.stairFloor)return null;
      if(this.inStairHall)return this.area+':stairs';
      const room=this.houseRoom||this.getRoomAt(this.player.x,this.player.y);
      return this.area+':'+(room?.id||'hall');
    }
    roomDestination(id){return this._roomGoals.get(id);}

    get themed(){return this.layoutMode==='themed';}
    get arcadeFloor(){return this.levels[this.area]||this.levels.arcade;}
    get hall(){return this.arcadeFloor.hall;}
    get bounds(){return this.arcadeFloor.bounds;}
    get floors(){return this.arcadeFloor.floors;}
    get walls(){return this.arcadeFloor.walls;}
    get props(){return this.arcadeFloor.props;}
    get ticketCounter(){return this.arcadeFloor.ticketCounter;}
    get stairFloor(){return this.houseFloor||this.levels[this.area];}
    get inStairHall(){
      const a=this.stairFloor?.stairHall,p=this.player;
      return !!a&&p.x>=a.x&&p.x<=a.x+a.w&&p.y>=a.y&&p.y<=a.y+a.h;
    }
    get venue(){return town.venues[this.area]||null;}
    get houseFloor(){return this.home.floors[this.area]||null;}
    get houseRoom(){return this.houseFloor&&this.player.y<=0?house.roomAt(this.houseFloor,this.player.x):null;}
    placeAt(area){return area==='street'?street:this.home.floors[area]||town.venues[area]||null;}
    get place(){return this.placeAt(this.area);}
    // The camera, cabinet selection and map always use P1's scene. P2
    // needs separate coordinates and routing only while on another floor.
    get together(){return !this._away;}
    get visitors(){return this.together?this._pair:this._solo;}
    get player2Area(){return this._away?.area??this.area;}
    get player2Site(){return this._away?.site??this.arcadeSite;}
    get player2Door(){return this._away?.outbound;}
    get returnDoor(){return this._away?.inbound;}
    _sameScene(area,site){return area===this.area&&(!this.levels[area]||site===this.arcadeSite);}
    _locatePlayer2(area,site){
      this._away=this._sameScene(area,site)?null:{
        area,site,
        outbound:this.routeTo(area,this.levels[area]?site:null),
        inbound:this.routeTo(this.area,this.levels[this.area]?this.arcadeSite:null,area,site)
      };
    }
    heightAt(player){return house.elevation(this.stairFloor,player);}
    nearbyActivity(){
      return this.venue&&Math.abs(this.player.x)<=2.29&&this.player.y<=-4.04?this.venue:null;
    }
    get villageBlock(){
      return this.area==='street'?town.village.at(this.player.x,this.player.y):null;
    }
    get streetChart(){return town.village.chart(this.villageBlock);}
    nearbyBus(player=this.player){
      return this.area==='street'?town.village.nearby(player):null;
    }
    // Routes can bend around obstacles, but arrivals need their exact spot.
    streetLanding(x,y){
      const bus=town.village.closest({x,y});
      if(Math.abs(bus.landing.y-y)<.95&&Math.abs(bus.x-x)<2.14)return true;
      const block=town.village.at(x,y);
      if(block)return Math.abs(y-block.y-10.62)<.9&&
        (Math.abs(x-block.x-17.72)<.9||block.lots.some(l=>Math.abs(l.x-x)<.9));
      if(town.plan.locations.some(o=>Math.hypot(o.entry.x-x,o.entry.y-y)<1))return true;
      return this.doorsFor('street').some(d=>{
        const east=d.alongX===false;
        return Math.hypot(x-d.x-(east?DOOR_LANDING:0),y-d.y-(east?0:DOOR_LANDING*d.side))<.94;
      });
    }
    busRoutes(){
      const stop=this.nearbyBus();
      return stop?town.village.routes(stop,this.returnStop):[];
    }
    rideBus(id,{wander=false}={}){
      const from=this.nearbyBus();
      const to=this.busRoutes().find(route=>route.to.id===id)?.to;
      if(!from||!to||!this.canOccupy(to.landing.x,to.landing.y))return false;
      if(from.route==='village')this.returnStop=from;
      this._arrival=null;this._nearbyId=null;
      Object.assign(this.player,to.landing,{moving:false,facing:'se'});
      this.rejoinPlayer2();
      if(wander&&this.canOccupy(to.x,to.landing.y)){
        Object.assign(this.player2,{x:to.x,y:to.landing.y,moving:false,facing:'se'});
      }
      return true;
    }
    kioskRides(){
      return town.village.kioskRides(this.player,this.returnStop);
    }
    // Route long cabinet walks back through a local bus stop
    // before asking the short-range pathfinder to cross the historic map.
    villageTransfer(){
      if(!this.villageBlock)return null;
      const s=town.village.closest(this.player);
      return {point:s.landing,to:'center'};
    }
    villageTour(origin,previous,pause,line){
      return town.village.tourRoute(origin,previous,pause,line);
    }
    villageWalkLeg(goal){
      return town.village.walkLeg(this.player,goal);
    }
    get townPlan(){return town.plan;}
    destination(id){return town.byId.get(id);}
    get townLocation(){
      if(this.area==='street'){
        return town.plan.locations.find(o=>town.byId.get(o.id).area==='street'&&
          Math.hypot(o.entry.x-this.player.x,o.entry.y-this.player.y)<1.05)?.id||null;
      }
      return this.houseFloor?'home':this.venue?.id||this.arcadeSite;
    }
    // Cabinet and room requests share one floor plan. Keep the current
    // branch indoors or choose the closest front step from elsewhere.
    nearestArcade(){
      if(this.levels[this.area])return this.arcadeSite;
      const origin=this.area==='street'?this.player:this.destination(this.townLocation).point;
      let best='arcade',distance=Infinity;
      for(const [id,{interact:p}] of arcadeDoors){
        const d=(p.x-origin.x)**2+(p.y-origin.y)**2;
        if(d<distance){distance=d;best=id;}
      }
      return best;
    }
    doorsFor(area){return this.home.floors[area]?.doors||this.levels[area]?.doors||doors[area];}
    get doors(){return this.doorsFor(this.area);}

    // Use the same doors and stairs as manual movement. Return the first
    // crossing between the current floor and the destination.
    routeTo(area,site,origin=this.area,originSite=this.arcadeSite){
      // An explicit walk to another arcade must cross town even if
      // the player is already on the same floor at a different branch.
      if(site&&this.levels[origin]&&site!==originSite)area='street';
      if(origin==='street'&&this.levels[area])return arcadeDoors.get(site||this.nearestArcade());
      if(origin===area)return null;
      const seen=new Set([origin]),queue=[{from:origin,first:null}];
      for(const {from,first} of queue){
        for(const d of this.doorsFor(from)){
          if(d.destination===area)return first||d;
          if(seen.has(d.destination))continue;
          seen.add(d.destination);queue.push({from:d.destination,first:first||d});
        }
      }
      return null;
    }
    jumpTo(id){
      const spot=this.destination(id)||this.roomDestination(id);if(!spot)return false;
      const before=this.area;
      const site=this.levels[spot.area]?(spot.room?this.nearestArcade():spot.id):null;
      this.area=spot.area;
      if(!this.canOccupy(spot.goal.x,spot.goal.y)){this.area=before;return false;}
      if(site)this.arcadeSite=site;
      this._arrival=null;this._nearbyId=null;
      Object.assign(this.player,spot.goal,{moving:false,facing:'ne'});
      this.rejoinPlayer2();return true;
    }
    get mapBounds(){
      if(this.villageBlock){
        const {x,y}=this.player;
        return {minX:x-46,maxX:x+46,minY:y-29,maxY:y+29};
      }
      const f=this.place;
      return f?{minX:f.x,minY:f.y,maxX:f.x+f.w,maxY:f.stairHall?f.stairHall.y+f.stairHall.h:f.y+f.h}:this.bounds;
    }

    nearbyDoor(player=this.player){
      const {x,y}=player;
      const area=player===this.player2?this.player2Area:this.area;
      return this.doorsFor(area).find(d=>{
        const across=d.alongX===false?y-d.y:x-d.x;
        const depth=(d.alongX===false?x-d.x:y-d.y)*d.side;
        return Math.abs(across)<=(d.stair?1:d.half)&&depth>=0&&depth<=(d.stair?1.08:1.85);
      })||null;
    }

    useDoor(player=this.player,{onFoot=false}={}){
      const second=player===this.player2;
      if(!second&&player!==this.player)return false;
      const door=this.nearbyDoor(player);
      if(!door)return false;
      const from=second?this.player2Area:this.area;
      const area=door.destination;
      let site=second?this.player2Site:this.arcadeSite;
      if(from==='street'&&area==='arcade')site=door.key||'arcade';
      const arrival=from==='arcade'&&area==='street'
        ?arcadeDoors.get(site):this.doorsFor(area).find(d=>d.destination===from);
      if(!arrival)return false;
      // When P2 comes back, start at the threshold so the walk in is visible.
      const offset=door.stair ? .32 : onFoot||second&&this._sameScene(area,site) ? .48 : DOOR_LANDING;
      const east=arrival.alongX===false;
      Object.assign(player,{x:door.stair?player.x:arrival.x+(east?offset:0),
        y:arrival.y+(east?0:arrival.side*offset),facing:east?'se':arrival.side>0?'sw':'ne',moving:false});
      if(second){
        this._arrival2={door:arrival,held:true};
        this._locatePlayer2(area,site);
        return true;
      }
      const previousSite=this.arcadeSite;
      this.area=area;
      this.arcadeSite=site;
      this._nearbyId=null;
      this._arrival={door:arrival,held:true};
      if(this._away)this._locatePlayer2(this._away.area,this._away.site);
      else if(onFoot)this._locatePlayer2(from,previousSite);
      else{
        this.rejoinPlayer2(arrival.side);
        this._arrival2={door:arrival,held:true};
      }
      return true;
    }

    nearbyStation(){
      if(!this.houseFloor)return null;
      const {x,y}=this.player;
      return this.houseFloor.stations.find(s=>y>=s.y+s.h/2&&Math.abs(x-s.x)<=1.68&&y<=s.y+2.63)||null;
    }

    rejoinPlayer2(side=1){
      this._away=null;
      this._arrival2=null;
      const stair=house.flightAt(this.stairFloor,this.player);
      if(stair){
        const dx=this.player.x>stair.x?-.78:.78;
        Object.assign(this.player2,this.player,{x:this.player.x+dx,moving:false});
        return;
      }
      // Keep the second visitor clear of the displays in the foreground.
      const offset=this.venue?-1.1:1.1;
      for(const [dx,dy] of [[offset,.8],[-offset,.8],[offset,-.8],[-offset,-.8],[0,0]]){
        const x=this.player.x+dx,y=this.player.y+dy*side;
        if(this.canOccupy(x,y)){Object.assign(this.player2,{x,y,facing:this.player.facing,moving:false});return;}
      }
      Object.assign(this.player2,{...this.spawn,moving:false});
    }

    _outward(edge){return edge==='north'?{x:0,y:-1}:edge==='south'?{x:0,y:1}:edge==='west'?{x:-1,y:0}:{x:1,y:0};}

    setLayoutMode(mode){
      if(mode!=='themed'&&!LAYOUT_MODES.includes(mode))return false;
      if(mode!==this.layoutMode){this.layoutMode=mode;this._build();}
      return true;
    }

    updateCatalog(catalog){
      const incoming=new Map(catalog.games.map(game=>[game.id,game]));
      const changed=incoming.size!==this.games.length||this.games.some(game=>{const next=incoming.get(game.id);return !next||['genreId','systemId','year','players','playersDetail',...(this.themed?['genre','name','shortName']:[])].some(key=>game[key]!==next[key]);});
      this._initial=clone({...this._initial,...catalog});this.systems=clone(catalog.systems);
      if(changed){this.games=clone(catalog.games);this._build();}
      else for(const game of this.games)Object.assign(game,incoming.get(game.id));
      return changed;
    }

    nearbyTicket(){
      if(this.place)return null;
      const ticket=this.ticketCounter,p=this.player;
      if(!ticket||this.getRoomAt(p.x,p.y)||!this._onFloor(p.x,p.y))return null;
      const {front}=ticket,frontDepth=front.x?ticket.w:ticket.h;
      return (p.x-ticket.x)*front.x+(p.y-ticket.y)*front.y>=frontDepth/2+.08&&Math.hypot(p.x-ticket.interact.x,p.y-ticket.interact.y)<=1.35?ticket:null;
    }

    getRoomAt(x,y){return this.place?null:this.arcadeFloor.rooms.find(r=>x>=r.x&&x<=r.x+r.w&&y>=r.y&&y<=r.y+r.h)||null;}

    _onFloor(x,y,floor=this.arcadeFloor){return floor.floors.some(f=>x>=f.x&&x<=f.x+f.w&&y>=f.y&&y<=f.y+f.h);}

    roomReveal(roomOrId, player = this.player) {
      if(this.place||(player===this.player2&&!this.together))return 0;
      const room = typeof roomOrId === 'string' ? this._roomById.get(roomOrId) : roomOrId;
      if (!room||room.level!==this.area) return 0;
      const p = player;
      if (this.getRoomAt(p.x,p.y)?.id === room.id) return 1;
      if (!this._onFloor(p.x,p.y)) return 0;
      // Reveal by proximity to the whole room, including its walls and corners.
      // This affects visibility only; entering still requires a collision-free doorway.
      const dx=Math.max(room.x-p.x,0,p.x-(room.x+room.w));
      const dy=Math.max(room.y-p.y,0,p.y-(room.y+room.h));
      const t=clamp((REVEAL_START-Math.hypot(dx,dy))/(REVEAL_START-REVEAL_FULL),0,1);
      return t*t*(3-2*t);
    }

    canOccupy(x, y, radius = PLAYER_RADIUS, area = this.area) {
      if(area==='street'&&this.snowmen.length){
        const reach=.55+radius;
        for(const m of this.snowmen){
          if(Math.abs(x-m.x)<reach&&(x-m.x)**2+(y-m.y)**2<reach*reach)return false;
        }
      }
      return this.canOccupyTerrain(x,y,radius,area);
    }
    canOccupyTerrain(x, y, radius = PLAYER_RADIUS, area = this.area) {
      if (!Number.isFinite(x) || !Number.isFinite(y)) return false;
      const f=this.placeAt(area);
      if(f){
        if(f.stairHall){
          if(!house.onFloor(f,x,y,radius))return false;
        }else if(f!==street&&(x<f.x+radius||x>f.x+f.w-radius||y<f.y+radius||y>f.y+f.h-radius))return false;
        const obstacles=f===street?street.near(x,y,radius):f.obstacles;
        return !obstacles.some(o=>Math.max(0,Math.abs(x-o.x)-o.w/2)**2+Math.max(0,Math.abs(y-o.y)-o.h/2)**2<radius**2-1e-9);
      }
      const floor=this.levels[area];
      if(!floor||!this._onFloor(x,y,floor))return false;
      const radiusSq = radius * radius;
      for (const segment of floor.wallIndex.near(x, y, radius)) {
        if (pointSegmentDistanceSq(x, y, segment) < radiusSq - 1e-9) return false;
      }
      for (const cabinet of floor.cabinetIndex.near(x, y, radius + 0.5)) {
        const nearestX = clamp(x, cabinet.x - cabinet.w / 2, cabinet.x + cabinet.w / 2);
        const nearestY = clamp(y, cabinet.y - cabinet.h / 2, cabinet.y + cabinet.h / 2);
        if ((x - nearestX) ** 2 + (y - nearestY) ** 2 < radiusSq - 1e-9) return false;
      }
      for (const prop of floor.propIndex.near(x, y, radius + 1)) {
        const nearestX=clamp(x,prop.x-prop.w/2,prop.x+prop.w/2);
        const nearestY=clamp(y,prop.y-prop.h/2,prop.y+prop.h/2);
        if ((x-nearestX)**2+(y-nearestY)**2 < radiusSq-1e-9) return false;
      }
      return true;
    }

    step(dx, dy, dt, automatic=false) {
      if(automatic)return this._stepPlayer(this.player,dx,dy,dt);
      return this.walkPlayer(this.player,dx,dy,dt);
    }

    // Manual movement crosses the marked doorstep. Pathfinding uses its own
    // selected destination, so passing a different shop cannot change areas.
    get arrivalDoor(){return this._arrival?.door;}

    walkPlayer(player,dx,dy,dt){
      if(![dx,dy,dt].every(Number.isFinite)||dt<=0)return this._stepPlayer(player,dx,dy,dt);
      const arrival=player===this.player2?this._arrival2:this._arrival;
      if(arrival?.held){
        // The two arcade entrances face the same way. Don't bounce straight
        // back through them if the player holds the stick, even at an angle.
        const east=arrival.door.alongX===false;
        if((east?dx:dy)*arrival.door.side<0&&Math.abs(east?dy:dx)<=Math.abs(east?dx:dy)*1.2)
          return this._stepPlayer(player,0,0,dt);
        arrival.held=false;
      }
      const p=this._stepPlayer(player,dx,dy,dt);
      const door=this.nearbyDoor(p);
      if(!door)return p;
      const east=door.alongX===false;
      const toward=-(east?dx:dy)*door.side;
      if(door.stair){
        if(toward>.1&&Math.abs(p.y-door.y)<.53&&Math.abs(p.x-door.x)<.94)this.useDoor(p);
      }else if(toward>.1&&toward>=Math.abs(east?dy:dx)*.85&&Math.abs(east?p.x-door.x:p.y-door.y)<=door.threshold){
        this.useDoor(p);
      }
      return p;
    }

    stepPlayer2(dx, dy, dt, speedScale=1) {
      if(this._arrival2)this._arrival2.held=false;
      return this._stepPlayer(this.player2,dx,dy,dt,speedScale);
    }

    _stepPlayer(player, dx, dy, dt, speedScale=1) {
      player.moving = false;
      if (![dx, dy, dt].every(Number.isFinite) || dt <= 0) return player;
      const magnitude = Math.hypot(dx, dy);
      if (magnitude < 0.001) return player;
      if (magnitude > 1) { dx /= magnitude; dy /= magnitude; }
      player.facing = Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? 'se' : 'nw') : (dy >= 0 ? 'sw' : 'ne');
      const elapsed = Math.min(dt, 0.12);
      const speed=WALK_SPEED*clamp(Number.isFinite(speedScale)?speedScale:1,1,1.2);
      const substeps = Math.max(1, Math.ceil(elapsed * speed / (PLAYER_RADIUS * 0.45)));
      const moveX = dx * speed * elapsed / substeps, moveY = dy * speed * elapsed / substeps;
      const oldX = player.x, oldY = player.y;
      const area=player===this.player2?this.player2Area:this.area;
      for (let i = 0; i < substeps; i++) {
        if (this.canOccupy(player.x + moveX, player.y, PLAYER_RADIUS, area)) player.x += moveX;
        if (this.canOccupy(player.x, player.y + moveY, PLAYER_RADIUS, area)) player.y += moveY;
      }
      player.moving = Math.hypot(player.x - oldX, player.y - oldY) > 0.00001;
      return player;
    }

    nearby() {
      const player = this.player, room = this.getRoomAt(player.x, player.y);
      if (!room) { this._nearbyId = null; return null; }
      const eligible = (cabinet, radius) => {
        if (!cabinet || cabinet.roomId !== room.id) return false;
        const { front } = cabinet, frontDepth = front.x ? cabinet.w : cabinet.h;
        return (player.x-cabinet.x)*front.x + (player.y-cabinet.y)*front.y >= frontDepth/2 + .08 &&
          Math.hypot(player.x-cabinet.interact.x,player.y-cabinet.interact.y) <= radius;
      };
      let chosen = null, distance = Infinity;
      for (const cabinet of this.arcadeFloor.cabinetIndex.near(player.x, player.y, 2)) {
        if (!eligible(cabinet, 1.05)) continue;
        const currentDistance = Math.hypot(player.x - cabinet.interact.x, player.y - cabinet.interact.y);
        if (currentDistance < distance) { chosen = cabinet; distance = currentDistance; }
      }
      const previous = this._cabinetById.get(this._nearbyId);
      if (eligible(previous, 1.28)) {
        const previousDistance = Math.hypot(player.x - previous.interact.x, player.y - previous.interact.y);
        if (!chosen || previousDistance < distance + 0.22) chosen = previous;
      }
      this._nearbyId = chosen ? chosen.id : null;
      return chosen;
    }

    addSamples(systemId, count = 12, genreId) {
      const system = this.systems.find(item => item.id === systemId);
      if (!system) return [];
      const amount = Math.max(0, Math.min(10000, Math.floor(Number(count) || 0)));
      const originals=this.games.filter(game=>!game.synthetic);
      const templates=originals.filter(game=>game.systemId===systemId&&(!genreId||game.genreId===genreId));
      const genreTemplates=genreId?originals.filter(game=>game.genreId===genreId):[];
      const fallbacks=templates.length?templates:genreTemplates.length?genreTemplates:originals.length?originals:this.games;
      const newGames = [];
      for (let i = 0; i < amount; i++) {
        const source = fallbacks[i % Math.max(1, fallbacks.length)] || {};
        const serial = ++this._sampleSerial;
        const game = { ...source, id: 'demo-' + systemId + '-' + serial, systemId,
          genreId:genreId||source.genreId||this.genres[0]?.id||'classics',
          name: (source.shortName||source.name || system.name + ' Game') + ' · Demo ' + serial,
          shortName:source.shortName||source.name||system.name+' Game',
          synthetic: true, demoLabel: 'Layout sample', description: 'Synthetic entry used to demonstrate genre-room growth. ' + (source.description || '') };
        newGames.push(game); this.games.push(game);
      }
      this._build();
      return newGames;
    }

    addSystem(genreId) {
      const choices = [
        { id: 'genesis', name: 'Genesis', color: '#ffbd69', cabinetStyle: 'arcade' },
        { id: 'n64', name: 'Nintendo 64', color: '#73ddae', cabinetStyle: 'snes' },
        { id: 'playstation', name: 'PlayStation', color: '#81aaff', cabinetStyle: 'steam' }
      ];
      const existing = new Set(this.systems.map(system => system.id));
      let system = choices.find(candidate => !existing.has(candidate.id));
      if (!system) {
        let serial = this.systems.length + 1;
        while (existing.has('system-' + serial)) serial++;
        system = { id: 'system-' + serial, name: 'System ' + serial, color: '#c19bff', cabinetStyle: 'arcade' };
      }
      this.systems.push({ ...system });
      this.addSamples(system.id, 4, genreId||this.genres[0]?.id||'classics');
      return this.systems[this.systems.length - 1];
    }

    loadStress(total = 1000) {
      const target = Math.max(0, Math.min(10000, Math.floor(Number(total) || 0)));
      if (!this.systems.length) this.addSystem();
      const remaining = Math.max(0, target - this.games.length);
      const quotient = Math.floor(remaining / this.systems.length), extra = remaining % this.systems.length;
      this.systems.forEach((system, index) => this.addSamples(system.id, quotient + (index < extra ? 1 : 0)));
      return this.games.length;
    }

    teleportToGroup(groupId) {
      const room=this._roomById.get(this.layoutMode+'-'+groupId)||this._roomById.get(groupId);if(!room)return false;
      const returning=this.area!==room.level;
      this.arcadeSite=this.nearestArcade();
      this.area=room.level;this._arrival=null;
      const n=this._outward(room.entrance.edge),facing=n.x<0?'se':n.x>0?'nw':n.y<0?'sw':'ne';
      Object.assign(this.player,{x:room.entrance.x+n.x*1.5,y:room.entrance.y+n.y*1.5,facing,moving:false});
      if(returning)this.rejoinPlayer2();
      this._nearbyId=null;return true;
    }

    teleportToGenre(genreId) {
      const room=this._roomById.get('genre-'+genreId)||this._roomById.get(genreId)||this._roomById.get(this.cabinets.find(c=>c.genreId===genreId)?.roomId);
      return room?this.teleportToGroup(room.id):false;
    }

    teleportToSystem(systemId) {
      const room=this._roomsBySystem.get(systemId)?.[0];return room?this.teleportToGroup(room.id):false;
    }

    teleportToHall() {
      const returning=this.area!=='arcade';
      this.arcadeSite=this.nearestArcade();
      this.area='arcade';this._arrival=null;
      Object.assign(this.player,{...this.spawn,facing:'nw',moving:false});
      if(returning)this.rejoinPlayer2();
      this._nearbyId=null;
      return true;
    }

    reset() {
      this.systems = clone(this._initial.systems || []);
      this.games = clone(this._initial.games || []);
      this._sampleSerial = 0; this._nearbyId = null;
      this.layoutMode = this.initialLayout;
      this.teleportToHall();
      this.arcadeSite='arcade';
      this._away=null;this._arrival2=null;this.returnStop=null;
      Object.assign(this.player2,{x:1.1,y:.8,facing:'nw',moving:false});
      this._build();
      return this;
    }
  }

  return { World, ROOM_WIDTH, ROOM_HEIGHT, ROW_PITCH, CAPACITY, CABINET_WIDTH, CABINET_DEPTH, PLAYER_RADIUS, WALK_SPEED, HALL_HALF_WIDTH, BANK_WIDTH:12, BANK_HEIGHT:9, LAYOUT_MODES };
});
