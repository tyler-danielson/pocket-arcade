/* P2 hands over immediately to the stick, then follows collision-free routes after idle. */
(function(root){
  'use strict';
  const IDLE_DELAY=2,STOP_DISTANCE=1.35,START_DISTANCE=1.8,CELL=.5,NAV_RADIUS=.24;
  const {WALK_SPEED,PLAYER_RADIUS}=typeof module!=='undefined'&&module.exports?require('./isometric-world.js'):root.ArcadeWorld;
  const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  const STROLL=.62;
  function doorstep(door){
    const side=door.side*.48;
    return door.alongX===false?{x:door.x+side,y:door.y}:{x:door.x,y:door.y+side};
  }
  class Heap{
    constructor(){this.items=[];}
    push(node){const a=this.items;a.push(node);let i=a.length-1;while(i){const p=(i-1)>>1;if(a[p].f<=node.f)break;a[i]=a[p];i=p;}a[i]=node;}
    pop(){const a=this.items,first=a[0],last=a.pop();if(a.length){let i=0;while(i*2+1<a.length){let c=i*2+1;if(c+1<a.length&&a[c+1].f<a[c].f)c++;if(a[c].f>=last.f)break;a[i]=a[c];i=c;}a[i]=last;}return first;}
  }
  class Navigation{
    constructor(world,area=world.area){this.world=world;this.area=area;this.cells=new Map();this.edges=new Map();}
    canOccupy(x,y,radius){return this.world.canOccupy(x,y,radius,this.area);}
    clearLine(a,b,radius=NAV_RADIUS){const length=distance(a,b),steps=Math.max(1,Math.ceil(length/.14));for(let i=1;i<=steps;i++){const t=i/steps;if(!this.canOccupy(a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,radius))return false;}return true;}
    cell(x,y){
      const key=x+','+y;
      if(!this.cells.has(key)){
        const px=x*CELL,py=y*CELL;
        // Open corridors have floor edges without walls. Leave room for the
        // separate X and Y collision steps when rounding their corners.
        const clear=this.canOccupy(px,py,NAV_RADIUS)&&
          [[.08,0],[-.08,0],[0,.08],[0,-.08]].every(([dx,dy])=>this.canOccupy(px+dx,py+dy,PLAYER_RADIUS));
        this.cells.set(key,clear);
      }
      return this.cells.get(key);
    }
    anchor(point){
      const x=Math.round(point.x/CELL),y=Math.round(point.y/CELL),candidates=[];
      for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){const p={x:(x+dx)*CELL,y:(y+dy)*CELL};if(this.cell(x+dx,y+dy))candidates.push({...p,gx:x+dx,gy:y+dy,d:distance(p,point)});}
      candidates.sort((a,b)=>a.d-b.d);
      return candidates.find(p=>this.clearLine(point,p))||candidates.find(p=>this.clearLine(point,p,PLAYER_RADIUS));
    }
    begin(start,goal){
      const a=this.anchor(start),b=this.anchor(goal);if(!a||!b)return null;
      const key=a.gx+','+a.gy,node={x:a.gx,y:a.gy,key,g:0,f:distance(a,b),parent:null};
      const open=new Heap();open.push(node);return{open,cost:new Map([[key,0]]),goal:this.canOccupy(goal.x,goal.y,NAV_RADIUS)?{...goal}:{x:b.x,y:b.y},end:b.gx+','+b.gy,b,visited:0};
    }
    advance(search){
      // Bounded work per animation frame, including when two players are far apart.
      const now=()=>root.performance?.now?.()??Date.now(),start=now();
      for(let n=0;n<96&&now()-start<1.5;n++){
        const node=search.open.pop();if(!node||search.visited>60000)return{done:true,path:[]};
        if(node.g!==search.cost.get(node.key))continue;
        if(node.key===search.end){const path=[search.goal];for(let p=node;p;p=p.parent)path.push({x:p.x*CELL,y:p.y*CELL});return{done:true,path:path.reverse()};}
        search.visited++;
        for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]){
          const x=node.x+dx,y=node.y+dy,key=x+','+y,g=node.g+Math.hypot(dx,dy)*CELL;
          if(g>=(search.cost.get(key)??Infinity)||!this.cell(x,y))continue;
          const edge=node.key<key?node.key+'|'+key:key+'|'+node.key;
          if(!this.edges.has(edge))this.edges.set(edge,this.clearLine({x:node.x*CELL,y:node.y*CELL},{x:x*CELL,y:y*CELL}));
          if(!this.edges.get(edge))continue;
          search.cost.set(key,g);search.open.push({x,y,key,g,f:g+Math.hypot(x-search.b.gx,y-search.b.gy)*CELL,parent:node});
        }
      }
      return{done:false};
    }
  }
  // The kiosk selects an ID. The world owns all coordinates and doors.
  class CabinetWalk{
    constructor(world,{wander=false}={}){this.world=world;this.wander=wander;this.request=null;}
    get walking(){return this.request?.status==='walking';}
    get waypoint(){return this.waypoints?.[0]||null;}
    accept(order,itinerary=null){
      if(!order){this.request=null;this.waypoints=[];this.waited=0;return false;}
      if(this.request?.id===order.id)return false; // Acknowledgements can cross a manual takeover.
      this.request={id:order.id,status:'walking'};
      this.location=order.roomId?this.world.roomDestination(order.roomId):this.world.destination(order.location);
      this.site=order.location&&this.location?.area==='arcade'?order.location:null;
      this.leg=null;
      this.jump=!this.wander&&order.mode==='jump';
      // Only locally planned tours supply an itinerary. A tablet request
      // still selects a destination by ID and uses the normal return bus.
      const transfer=!this.wander&&!this.jump&&!itinerary?this.world.villageTransfer():null;
      this.waypoints=itinerary?itinerary.slice():transfer?[transfer]:[];
      this.waited=0;
      this.cabinet=order.location||order.roomId?null:this.world.cabinets.find(c=>c.id===order.game);
      this.structure=this.world.rooms;
      this.navigation=new Navigation(this.world);
      this.path=[];this.search=null;this.stuck=0;this.retries=0;
      if(!this.cabinet&&!this.location||this.jump&&!this.location)this.request.status='failed';
      return this.walking;
    }
    cancel(){if(this.walking)this.request.status='cancelled';}
    step(dx,dy,dt,takeBus){
      const world=this.world,p=world.player;
      if(dx||dy||this.structure!==world.rooms)this.cancel();
      if(!this.walking||dt<=0)return world.step(dx,dy,dt);
      if(this.jump){
        this.request.status=world.jumpTo(this.location.id)?'arrived':'failed';
        return p;
      }
      const via=this.waypoint;
      const area=via?'street':this.location?.area||this.cabinet.level;
      // Lock in the entrance once so a detour around a shop cannot
      // retarget the walk while the player is following the path.
      if(!this.site&&world.area==='street'&&world.levels[area])this.site=world.nearestArcade();
      const door=world.routeTo(area,via?null:this.site);
      if(!door&&area!==world.area){this.request.status='failed';return p;}
      const destination=door?(this.wander?doorstep(door):door.interact):
        via?.point||this.location?.goal||this.cabinet.interact;
      if(this.wander&&!this.leg&&world.area==='street'&&!this.path.length&&!this.search)
        this.leg=world.villageWalkLeg(destination);
      const goal=this.leg||destination;
      if(distance(p,goal)<.035){
        if(this.leg||door||via){
          if(this.leg)this.leg=null;
          else if(door){
            if(world.nearbyDoor()!==door||!world.useDoor(p,{onFoot:this.wander})){this.request.status='failed';return p;}
          }else{
            if(this.wander&&via.shelter){
              // Don't start the wait or board until both visitors are here.
              p.facing='sw';
              if(!world.together||world.player2.moving||world.nearbyBus(world.player2)?.id!==via.shelter){
                this.waited=0;
                return world.step(0,0,dt);
              }
              world.player2.facing='sw';
            }
            if(this.waited<via.pause){
              this.waited+=dt;
              p.facing=via.to?'sw':via.arrival?'se':'ne';
              return world.step(0,0,dt);
            }
            if(via.to){
              if(this.wander){
                // Only a visible ride may move the tour between stops. When
                // it can't run, omit the arrival pause and continue on foot.
                if(world.nearbyBus()?.id!==via.shelter||!takeBus?.(via.to)){
                  if(this.waypoints[1]?.arrival)this.waypoints.splice(1,1);
                }
              }else if(!(takeBus?takeBus(via.to):world.rideBus(via.to))){
                this.request.status='failed';return p;
              }
            }
            this.waypoints.shift();
            this.waited=0;
          }
          this.navigation=new Navigation(world);
          this.path=[];this.search=null;this.stuck=0;this.retries=0;
          return p;
        }
        p.facing=this.cabinet?.front.x?'nw':'ne';
        const arrived=this.location?.room?world.currentRoomId===this.location.id:
          this.location?world.townLocation===this.location.id:world.nearby()?.id===this.cabinet.id;
        this.request.status=arrived?'arrived':'failed';
        return world.step(0,0,dt);
      }
      if(!this.path.length&&!this.search){
        if(this.navigation.clearLine(p,goal))this.path=[goal];
        else this.search=this.navigation.begin(p,goal);
      }
      if(this.search){
        const result=this.navigation.advance(this.search);
        if(!result.done)return world.step(0,0,dt);
        this.search=null;this.path=result.path;
      }
      if(!this.path.length){
        this.request.status='failed';
        return world.step(0,0,dt);
      }
      while(this.path.length>1&&distance(p,this.path[0])<.08)this.path.shift();
      for(let i=Math.min(6,this.path.length-1);i>0;i--){
        if(this.navigation.clearLine(p,this.path[i])){this.path.splice(0,i);break;}
      }
      const target=this.path[0],length=distance(p,target);
      const divisor=Math.max(length/(this.wander?STROLL:1),WALK_SPEED*Math.min(dt,.12));
      world.step((target.x-p.x)/divisor,(target.y-p.y)/divisor,dt,true);
      this.stuck=p.moving?0:this.stuck+dt;
      if(this.stuck>.5){
        this.path=[];this.stuck=0;
        if(++this.retries>1)this.request.status='failed';
      }
      return p;
    }
  }
  // Keep idle travel separate from player-requested trips. Both use the
  // same collision checks, staircases and front doors.
  const DEFAULT_ROUTE='3:1';
  class CabinetTour{
    constructor(world,{hasPreview}={}){
      this.world=world;
      this.hasPreview=hasPreview;
      this.walk=new CabinetWalk(world,{wander:true});
      this.lastInput=this.wakeUntil=-Infinity;
      this.north=true;
      this.houseVisits=0;
      this.previousStop=null;
      this.stop();
    }
    get active(){return !!this.walk.request;}
    get game(){return this.active?this.walk.cabinet?.id||null:null;}
    get destination(){
      if(!this.active)return null;
      if(this.world.home.floors[this.walk.location?.area])return {location:'home'};
      return this.walk.location?{location:this.walk.location.id}:this.game;
    }
    stop(){
      this.walk.accept(null);
      this.places=[];
      this.cabinets=[];
      this.route=null;
      this.stopIndex=0;
      this.outdoors=true;
      this.untilVillage=1;
      this.previousGame=null;
      this.feature=null;
      this.cabinetVisits=0;
      this.failures=this.retryAt=0;
    }
    interrupt(now){
      this.lastInput=now;
      if(this.active||this.retryAt)this.stop();
    }
    nextPlace(settings={}){
      const world=this.world,here=world.townLocation;
      if(!this.places.length){
        this.places=world.townPlan.locations.filter(p=>p.id!=='arcade');
      }
      // Alternate a view outside with a visit inside. Pick among nearby
      // places to avoid repeatedly crossing the whole town between stops.
      const origin=world.area==='street'?world.player:world.destination(here).point;
      let others=this.places.filter(p=>p.id!==here);
      if(!others.length)return null;
      let itinerary=null;
      // A detour ends at a real town destination. Keep it in the normal
      // rotation and send only that destination to the companion.
      if(this.untilVillage<=0||world.villageBlock){
        const north=this.north;
        const district=others.filter(p=>north?p.entry.y< -5:p.entry.y>=48);
        if(district.length){
          itinerary=world.villageTour(origin,this.previousStop,(settings.sight_ms??4500)/1000,north?'north':'south');
          this.previousStop=itinerary.find(stop=>stop.shelter).shelter;
          this.north=!north;
          this.untilVillage=4+Math.floor(Math.random()*3);
          others=district;
        }
      }
      this.untilVillage--;
      const preferred=others.filter(p=>(world.destination(p.id).area==='street')===this.outdoors);
      const choices=preferred.length?preferred:others;
      const start=itinerary?.at(-1).point||origin;
      choices.sort((a,b)=>distance(a.entry,start)-distance(b.entry,start));
      const place=choices[Math.floor(Math.random()*Math.min(3,choices.length))];
      this.places.splice(this.places.indexOf(place),1);
      this.outdoors=world.destination(place.id).area!=='street';
      if(place.id==='home'){
        const floors=Object.values(world.home.floors),visit=this.houseVisits++;
        const floor=floors[visit%floors.length];
        const room=floor.rooms[Math.floor(visit/floors.length)%floor.rooms.length];
        return {id:'town:home',location:'home',roomId:floor.id+':'+room.id,itinerary};
      }
      return {id:'town:'+place.id,location:place.id,itinerary};
    }
    nextCabinet(publicFloor,settings={}){
      const eligible=c=>publicFloor||c.game.unlocked===true;
      const every=settings.daily_every||0;
      const pick=every&&settings.daily_game?
        this.world.cabinets.find(c=>c.id===settings.daily_game&&eligible(c)):null;
      const feature=pick?.id||null;
      if(feature!==this.feature){
        this.feature=feature;
        this.cabinetVisits=0;
        this.cabinets=[];
      }
      // Keep a separate shuffled bag for the rest of the collection. A
      // featured visit replaces a cabinet slot, never a planned town stop.
      if(!this.cabinets.length){
        this.cabinets=this.world.cabinets.filter(c=>c!==pick&&eligible(c));
      }
      let cabinet=pick;
      if(this.cabinets.length&&(!pick||this.cabinetVisits%every!==0||this.previousGame===pick.id)){
        // Lead with moving screens, but keep the full shuffle bag. A title
        // without a clip still gets its turn, including the daily feature.
        const clips=this.hasPreview&&this.cabinetVisits%3!==2?
          this.cabinets.filter(c=>c.id!==this.previousGame&&this.hasPreview(c.id)):[];
        const pool=clips.length?clips:this.cabinets;
        let index=this.cabinets.indexOf(pool[Math.floor(Math.random()*pool.length)]);
        if(this.cabinets[index].id===this.previousGame)index=(index+1)%this.cabinets.length;
        if(!pick||this.cabinets[index].id!==this.previousGame)cabinet=this.cabinets.splice(index,1)[0];
      }
      if(!cabinet)return null;
      this.cabinetVisits++;
      this.previousGame=cabinet.id;
      return {id:'game:'+cabinet.id,game:cabinet.id};
    }
    nextStop(settings,publicFloor){
      const route=settings.tour_route||DEFAULT_ROUTE;
      // Finish the current visit before applying a new mix. Keep the shuffled
      // decks so changing the mix doesn't repeat games or reset the town.
      if(route!==this.route){
        this.route=route;
        this.stopIndex=0;
      }
      const [town,games]=route.split(':').map(Number);
      const visitTown=this.stopIndex<town;
      this.stopIndex=(this.stopIndex+1)%(town+games);
      if(visitTown)return this.nextPlace(settings)||(games?this.nextCabinet(publicFloor,settings):null);
      return this.nextCabinet(publicFloor,settings)||(town?this.nextPlace(settings):null);
    }
    update(seconds,publicFloor,now,settings={}){
      // The PC can see a USB button just before the browser's next frame.
      if(!seconds&&this.active){
        this.wakeUntil=now+250;
      }
      if(!seconds||now-this.lastInput<seconds*1000)return this.stop();
      this.expires=now+3000;
      if(now<this.retryAt)return;
      if(this.active){
        if(this.walk.structure!==this.world.rooms||this.walk.request.status==='cancelled')return this.stop();
        // Travel time is unlimited. Pause timers only start after arrival.
        if(this.walk.walking)return;
        if(this.walk.request.status==='arrived'){
          this.failures=0;
          const pause=this.game?(settings.cabinet_ms??12000):
            this.world.area==='street'?(settings.sight_ms??4500):(settings.shop_ms??6000);
          this.arrivedAt??=now;
          if(now-this.arrivedAt<pause)return;
        }else if(++this.failures>=3){
          this.stop();this.retryAt=now+15000;return;
        }
      }
      const target=this.nextStop(settings,publicFloor);
      if(!target){this.stop();this.retryAt=now+15000;return;}
      this.arrivedAt=null;
      this.walk.accept(null);
      return this.walk.accept(target,target.itinerary);
    }
  }
  class Follower{
    constructor(world){this.world=world;this.idle=IDLE_DELAY;this.mode='following';this.structure=null;this.path=[];this.search=null;this.chasing=false;this.cooldown=0;this.stuck=0;}
    step(dx,dy,dt,{paused=false,wander=false}={}){
      if(![dx,dy,dt].every(Number.isFinite)||dt<=0)return;
      dt=Math.min(dt,.1);
      const world=this.world,p=world.player2,area=world.player2Area,door=world.returnDoor;
      if(this.structure!==world.rooms||this.area!==area||this.door!==door||
          (area==='street'&&!this.search&&this.navigation.cells.size>12000)){
        this.structure=world.rooms;this.area=area;this.door=door;
        this.navigation=new Navigation(world,area);
        this.path=[];this.search=null;this.cooldown=0;this.stuck=0;
      }
      if(paused){this.world.stepPlayer2(0,0,dt);return;}
      if(Math.hypot(dx,dy)>.001){
        this.idle=0;this.mode='manual';this.path=[];this.search=null;this.chasing=false;this.stuck=0;
        world.walkPlayer(p,dx,dy,dt);
        return;
      }
      this.idle+=dt;this.cooldown=Math.max(0,this.cooldown-dt);
      if(this.idle<IDLE_DELAY){this.world.stepPlayer2(0,0,dt);return;}
      // Walk one leg at a time. Each crossing (including P1 changing
      // buildings mid-return) updates the next door in the world.
      this.mode=world.together?'following':'returning';
      if(!world.together&&!door){world.stepPlayer2(0,0,dt);return;}
      const leader=door?(wander?doorstep(door):door.interact):world.player,gap=distance(p,leader);
      if(door&&gap<.035){
        if(world.nearbyDoor(p)===door)world.useDoor(p);
        if(world.together)this.mode='following';
        return;
      }
      const direct=gap<=12&&this.navigation.clearLine(p,leader,door&&gap<1?PLAYER_RADIUS:NAV_RADIUS);
      if(!door&&(gap<=STOP_DISTANCE+.01||(!this.chasing&&gap<=START_DISTANCE))&&this.navigation.clearLine(p,leader,PLAYER_RADIUS)){
        this.chasing=false;this.path=[];this.search=null;this.world.stepPlayer2(0,0,dt);return;
      }
      this.chasing=true;let target;
      if(direct){this.path=[];this.search=null;target=leader;}
      else{
        if(!this.path.length&&!this.search&&!this.cooldown){this.search=this.navigation.begin(p,leader);if(!this.search)this.cooldown=1;}
        if(this.search){const result=this.navigation.advance(this.search);if(result.done){this.path=result.path;this.search=null;if(!this.path.length)this.cooldown=1;}}
        while(this.path.length&&distance(p,this.path[0])<.12)this.path.shift();
        for(let i=Math.min(4,this.path.length-1);i>0;i--)if(this.navigation.clearLine(p,this.path[i])){this.path.splice(0,i);break;}
        target=this.path[0];
      }
      if(!target){this.world.stepPlayer2(0,0,dt);return;}
      const length=distance(p,target),speed=!wander&&gap>4?1.2:1;
      const pace=wander?Math.min(.84,STROLL+Math.max(0,gap-1.65)*.14):1;
      const strength=Math.min(pace,Math.max(0,length-(direct&&!door?STOP_DISTANCE:0))/(WALK_SPEED*speed*dt));
      const before={x:p.x,y:p.y};this.world.stepPlayer2(length?(target.x-p.x)/length*strength:0,length?(target.y-p.y)/length*strength:0,dt,speed);
      this.stuck=distance(p,before)<.001?this.stuck+dt:0;
      if(this.stuck>.6){this.path=[];this.search=null;this.cooldown=.2;this.stuck=0;}
    }
  }
  const api={Follower,CabinetWalk,CabinetTour,IDLE_DELAY,STOP_DISTANCE,STROLL};root.ArcadeFollow=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
