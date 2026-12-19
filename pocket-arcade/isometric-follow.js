/* P2 hands over immediately to the stick, then follows collision-free routes after idle. */
(function(root){
  'use strict';
  const IDLE_DELAY=2,STOP_DISTANCE=1.35,START_DISTANCE=1.8,CELL=.5,NAV_RADIUS=.24;
  const {WALK_SPEED,PLAYER_RADIUS}=typeof module!=='undefined'&&module.exports?require('./isometric-world.js'):root.ArcadeWorld;
  const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  const STROLL=.62;
  // Express both thresholds in walking distance so stairs, corners and
  // marked crossings count toward the route, without predicting red lights.
  const MIN_TRIP=15*WALK_SPEED,MIN_SAVING=8*WALK_SPEED;
  const crossingSpeed=(a,b,wander)=>Math.max((wander?STROLL:1)*WALK_SPEED,distance(a,b)/3);
  function crossStep(world,p,to,speed,dt){
    const k=Math.max(distance(p,to)*WALK_SPEED/speed,WALK_SPEED*dt);
    const x=(to.x-p.x)/k,y=(to.y-p.y)/k;
    if(p===world.player)world.step(x,y,dt,true);
    else world.stepPlayer2(x,y,dt);
  }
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
    constructor(world,area=world.area,streets=null){
      this.world=world;this.area=area;this.cells=new Map();this.edges=new Map();
      this.snowRevision=world.snowRevision;
      this.streets=area==='street'?streets:null;
    }
    canOccupy(x,y,radius){return this.world.canOccupy(x,y,radius,this.area);}
    clearLine(a,b,radius=NAV_RADIUS,cross=false,pad=0){
      const steps=Math.max(1,Math.ceil(distance(a,b)/.14));
      for(let i=1;i<=steps;i++){
        const t=i/steps,x=a.x+(b.x-a.x)*t,y=a.y+(b.y-a.y)*t;
        if(!this.canOccupy(x,y,radius)||(!cross&&this.streets&&!this.streets.sidewalk(x,y,pad)))return false;
      }
      return true;
    }
    // Half the sample interval protects corners between two line samples.
    shortcut(a,b,radius){
      return this.clearLine(a,b,radius,false,.071);
    }
    // A curb pair is a single graph edge with exact world coordinates at
    // both ends. It survives path smoothing and is gated at traversal time.
    crossingEdges(start,goal){
      const edges=new Map();
      function add(a,b,entry,exit,signal){
        const key=a.gx+','+a.gy;
        if(!edges.has(key))edges.set(key,[]);
        edges.get(key).push({x:b.gx,y:b.gy,via:{...entry,exit,signal},
          length:distance(a,entry)+distance(entry,exit)+distance(exit,b)});
      }
      this.streets.links(start,goal,(entry,exit,signal)=>{
        if(!this.clearLine(entry,exit,NAV_RADIUS,true))return;
        const a=this.anchor(entry),b=this.anchor(exit);
        if(!a||!b)return;
        add(a,b,entry,exit,signal);add(b,a,exit,entry,signal);
      });
      return edges;
    }
    cell(x,y){
      const key=x+','+y;
      if(!this.cells.has(key)){
        const px=x*CELL,py=y*CELL;
        // Open corridors have floor edges without walls. Leave room for the
        // separate X and Y collision steps when rounding their corners.
          const clear=(!this.streets||this.streets.sidewalk(px,py,.071))&&this.canOccupy(px,py,NAV_RADIUS)&&
          [[.08,0],[-.08,0],[0,.08],[0,-.08]].every(([dx,dy])=>this.canOccupy(px+dx,py+dy,PLAYER_RADIUS));
        this.cells.set(key,clear);
      }
      return this.cells.get(key);
    }
    anchor(point,recover=false){
      const x=Math.round(point.x/CELL),y=Math.round(point.y/CELL),candidates=[];
      // A manual player may have left the stick in the road. Only the
      // initial step back to the nearest curb can start off the sidewalk.
      const stranded=recover&&this.streets&&!this.streets.sidewalk(point.x,point.y);
      const range=stranded?10:1;
      for(let dx=-range;dx<=range;dx++)for(let dy=-range;dy<=range;dy++){
        const p={x:(x+dx)*CELL,y:(y+dy)*CELL};
        if(this.cell(x+dx,y+dy))candidates.push({...p,gx:x+dx,gy:y+dy,d:distance(p,point)});
      }
      candidates.sort((a,b)=>a.d-b.d);
      return candidates.find(p=>this.clearLine(point,p,NAV_RADIUS,stranded))||candidates.find(p=>this.clearLine(point,p,PLAYER_RADIUS,stranded));
    }
    begin(start,goal,rides=[]){
      const a=this.anchor(start,true),b=this.anchor(goal);if(!a||!b)return null;
      const links=this.streets?this.crossingEdges(start,goal):new Map();
      // A bus connects two real sidewalk nodes. Price the walks on either
      // side with the same graph, even when a nearer stop is across a road.
      const stops=new Map();
      for(const trip of rides){
        const from=trip[0].point,to=trip[1].point;
        const u=this.anchor(from),v=this.anchor(to);
        if(!u||!v)continue;
        const key=u.gx+','+u.gy;
        const length=distance(u,from)+MIN_SAVING+distance(to,v);
        if(!links.has(key))links.set(key,[]);
        links.get(key).push({x:v.gx,y:v.gy,length,trip});
        const cost=length+distance(v,b);
        if(cost<(stops.get(key)?.cost??Infinity))stops.set(key,{x:u.gx,y:u.gy,cost});
      }
      // Before boarding, the best remaining distance can include one ride.
      const estimate=(x,y,aboard)=>{
        let d=Math.hypot(x-b.gx,y-b.gy)*CELL;
        if(!aboard)for(const s of stops.values()){
          if(s.cost<d)d=Math.min(d,Math.hypot(x-s.x,y-s.y)*CELL+s.cost);
        }
        return d;
      };
      const key=a.gx+','+a.gy,node={x:a.gx,y:a.gy,key,g:0,f:distance(a,b),parent:null};
      const open=new Heap();open.push(node);
      return {open,cost:new Map([[key,0]]),goal:this.canOccupy(goal.x,goal.y,NAV_RADIUS)?{...goal}:{x:b.x,y:b.y},
        end:b.gx+','+b.gy,visited:0,estimate,links:links.size?links:null,transit:stops.size>0};
    }
    advance(search){
      // Bounded work per animation frame, including when two players are far apart.
      const now=()=>root.performance?.now?.()??Date.now(),start=now();
      const weight=search.links&&!search.transit?1.24:1;
      for(let n=0;n<150&&now()-start<2;n++){
        const node=search.open.pop();if(!node||search.visited>(search.links?125000:60000))return{done:true,path:[]};
        if(node.g!==search.cost.get(node.key))continue;
        if(node.key===search.end){
          const path=[search.goal];
          let itinerary=null;
          for(let p=node;p;p=p.parent){
            if(p.trip){
              // Walk only to the pickup. The animated ride owns the transfer,
              // and the last walk is planned from the actual landing.
              itinerary=p.trip;
              // Retain the planned last walk for the map until we replan
              // at the actual arrival curb. Never execute this preview.
              itinerary[1].preview=[{x:p.x*CELL,y:p.y*CELL},...path.reverse()];
              path.length=0;path.push(itinerary[0].point);
              continue;
            }
            path.push({x:p.x*CELL,y:p.y*CELL});
            if(p.via)path.push(p.via);
          }
          return {done:true,path:path.reverse(),itinerary};
        }
        for(const {x,y,length,via,trip} of search.links?.get(node.key)||[]){
          if(node.rode&&trip)continue;
          const key=x+','+y,rode=node.rode||!!trip;
          const tail=search.estimate(x,y,rode);
          const g=trip?Math.max(node.g+length,MIN_TRIP-tail):node.g+length;
          if(g>=(search.cost.get(key)??Infinity))continue;
          search.cost.set(key,g);
          search.open.push({x,y,key,g,via,trip,rode,f:g+tail*weight,parent:node});
        }
        search.visited++;
        for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]){
          const x=node.x+dx,y=node.y+dy,key=x+','+y,g=node.g+Math.hypot(dx,dy)*CELL;
          if(g>=(search.cost.get(key)??Infinity)||!this.cell(x,y))continue;
          const edge=node.key<key?node.key+'|'+key:key+'|'+node.key;
          if(!this.edges.has(edge))this.edges.set(edge,this.shortcut({x:node.x*CELL,y:node.y*CELL},{x:x*CELL,y:y*CELL}));
          if(!this.edges.get(edge))continue;
          search.cost.set(key,g);search.open.push({x,y,key,g,rode:node.rode,f:g+search.estimate(x,y,node.rode)*weight,parent:node});
        }
      }
      return{done:false};
    }
  }
  // Send bends and the exact curbs, not hundreds of half-tile grid points
  // or navigation objects with live signal callbacks.
  function mapLine(start,path,point,crossing=false){
    const line=[];
    function add(p){
      const c=point(p),b=line.at(-1),a=line.at(-2);
      if(b&&c[0]===b[0]&&c[1]===b[1])return;
      if(a){
        const x=b[0]-a[0],y=b[1]-a[1],u=c[0]-b[0],v=c[1]-b[1];
        if(Math.abs(x*v-y*u)<.0001&&x*u+y*v>0)line.pop();
      }
      line.push(c);
    }
    add(start);
    for(const p of path){
      if(!crossing)add(p);
      if(p.exit)add(p.exit);
      crossing=false;
    }
    if(line.length<=384)return line;
    return Array.from({length:384},(_,i)=>line[Math.round(i*(line.length-1)/383)]);
  }
  // The kiosk selects an ID. The world owns all coordinates and doors.
  class CabinetWalk{
    constructor(world,{wander=false}={}){this.world=world;this.wander=wander;this.request=null;}
    get walking(){return this.request?.status==='walking';}
    get waypoint(){return this.waypoints?.[0]||null;}
    stepWinter(dt,enabled,tools,snowballs){
      const route=enabled?this:null;
      const work=tools.wander(dt,snowballs.players.some(f=>f.joined)?null:route);
      const fight=snowballs.wander(dt,work?null:route);
      if(this.winterActivity&&!fight&&!work){
        // Keep the itinerary and plan the next stretch from the players'
        // actual feet after they finish playing or return the shovel.
        this.path=[];this.search=null;this.stuck=0;this.retries=0;
      }
      this.winterActivity=fight?{name:'Snowball fight',group:fight}:work;
    }
    // The tour chooses its destination after it chooses the shelter.
    // Preview the last sidewalk leg in bounded slices, separately from
    // the live walk. Disembarking always replans from the real curb.
    previewArrival(arrival){
      if(arrival.preview||!this.location||this.world.area!=='street')return;
      if(!arrival.planner){
        const door=this.world.routeTo(this.location.area,this.site);
        const goal=door?doorstep(door):this.location.goal;
        if(!goal||(!door&&this.location.area!=='street'))return;
        const nav=new Navigation(this.world,'street',this.streets);
        const search=nav.begin(arrival.point,goal);
        if(!search){arrival.preview=[];return;}
        arrival.planner={nav,search};
      }
      const {nav,search}=arrival.planner,result=nav.advance(search);
      if(result.done){arrival.preview=result.path;delete arrival.planner;}
    }
    mapRoute(chart,ride){
      if(!this.walking||this.jump||(!this.location&&!this.wander))return;
      const coord=v=>Math.max(-99999,Math.min(99999,Math.round(v*100)/100));
      const point=p=>[coord(p.x-(chart?.x||0)),coord(p.y-(chart?.y||0))];
      const via=this.waypoint;
      const aboard=this.wander?!!(ride?.wander&&via?.arrival):ride?.order===this.request;
      const arrival=via?.shelter?this.waypoints[1]:via?.arrival?via:null;
      const phase=this.winterActivity?'pause':aboard?'ride':via?.arrival?'arrive':via?.shelter&&this.waited?'wait':
        this.crossing?.waiting?'signal':this.wander&&via&&this.waited?'pause':'walk';
      const route={phase,path:mapLine(this.world.player,this.path,point,!!this.crossing&&!this.crossing.waiting)};
      if(this.wander){
        if(chart?.x||chart?.y)route.origin=[coord(chart.x),coord(chart.y)];
        if(this.cabinet&&this.site)route.site=this.site;
        if(via&&!via.shelter&&!via.arrival)route.via=via.name;
      }
      if(arrival){
        if(this.wander)this.previewArrival(arrival);
        route.after=mapLine(arrival.point,arrival.preview||[],point);
        if(aboard||via.shelter){
          const from=arrival.pickup||(aboard?{x:ride.from.x+.45,y:ride.from.landing.y}:via.point);
          route.bus={from:point(from),to:point(arrival.point),progress:aboard?ride.progress:0};
          if(this.wander){
            route.bus.fromName=arrival.fromName;
            route.bus.toName=arrival.name;
          }
          const roads=arrival.roadPath?.();
          if(roads?.length)route.bus.roads=mapLine(roads[0],roads.slice(1),point);
        }
      }
      return route;
    }
    accept(order,itinerary=null){
      if(!order||this.request?.id!==order.id){this.crossing=null;this.winterActivity=null;}
      if(!order){this.request=null;this.waypoints=[];this.waited=0;return false;}
      if(this.request?.id===order.id)return false; // Acknowledgements can cross a manual takeover.
      this.request={id:order.id,status:'walking'};
      this.location=order.roomId?this.world.roomDestination(order.roomId):this.world.destination(order.location);
      this.site=order.location&&this.location?.area==='arcade'?order.location:null;
      this.leg=null;
      this.jump=!this.wander&&order.mode==='jump';
      // Map trips are planned on the street, after any stairs and doors.
      // Never compare an indoor room's coordinates with a street address.
      const kiosk=!this.wander&&!this.jump&&!itinerary;
      this.planRide=kiosk&&!!this.location;
      const transfer=kiosk&&!this.location?this.world.villageTransfer():null;
      this.waypoints=itinerary?itinerary.slice():transfer?[transfer]:[];
      this.waited=0;
      this.cabinet=order.location||order.roomId?null:this.world.cabinets.find(c=>c.id===order.game);
      this.structure=this.world.rooms;
      this.navigation=new Navigation(this.world,this.world.area,this.streets);
      this.path=[];this.search=null;this.stuck=0;this.retries=0;
      if(!this.cabinet&&!this.location||this.jump&&!this.location)this.request.status='failed';
      return this.walking;
    }
    cancel(){
      if(this.walking)this.request.status='cancelled';
      this.winterActivity=null;
      this.crossing=null;
    }
    waitOrCross(dt){
      const w=this.world,p=w.player,q=w.player2,nav=this.navigation;
      const entry=this.path[0],{exit}=entry;
      if(!this.crossing){
        const dx=exit.x-entry.x,dy=exit.y-entry.y,d=Math.hypot(dx,dy);
        // Stand shoulder to shoulder within the stripe. Keep both tracks
        // clear of curbs, parked vehicles and the corners of storefronts.
        let queue=entry,far=exit;
        for(const offset of [.36,-.36,.2,-.2]){
          const shift=a=>({x:a.x-dy*offset/d,y:a.y+dx*offset/d});
          const a=shift(entry),b=shift(exit);
          if(!this.streets.sidewalk(a.x,a.y)||!this.streets.sidewalk(b.x,b.y)||
            !nav.clearLine(entry,a)||!nav.clearLine(exit,b)||!nav.clearLine(a,b,NAV_RADIUS,true))continue;
          queue=a;far=b;break;
        }
        this.crossing={queue,far,waiting:true,speed:crossingSpeed(entry,exit,this.wander)};
      }
      const c=this.crossing;
      if(c.waiting){
        p.moving=false;
        if(!w.together||distance(q,c.queue)>.04)return p;
        p.facing=q.facing=Math.abs(exit.x-p.x)>Math.abs(exit.y-p.y)?
          (exit.x>p.x?'se':'nw'):(exit.y>p.y?'sw':'ne');
        const seconds=Math.max(distance(p,exit),distance(q,c.far))/c.speed;
        if(!this.streets.canCross(entry.signal(),seconds+.1))return p;
        c.waiting=false;
      }
      // Finish an admitted crossing even if a vehicle changes the countdown.
      crossStep(w,p,exit,c.speed,dt);
      crossStep(w,q,c.far,c.speed,dt);
      if(distance(p,exit)<.001&&distance(q,c.far)<.001){
        this.path.shift();
        this.crossing=null;
      }
      return p;
    }
    step(dx,dy,dt,takeBus){
      const world=this.world,p=world.player;
      if(dx||dy||this.structure!==world.rooms)this.cancel();
      if(!this.walking||dt<=0)return world.step(dx,dy,dt);
      if(this.winterActivity)return p;
      if(this.crossing)return this.waitOrCross(dt);
      if(world.area==='street'&&this.navigation.snowRevision!==world.snowRevision){
        // Discard both the route and cached grid clearance, keeping the trip and bus stops.
        this.navigation=new Navigation(world,world.area,this.streets);
        this.path=[];this.search=null;this.stuck=0;this.retries=0;
      }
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
      // Some narrow sidewalks end before a shop's usual interaction point.
      // Approach its actual threshold and step out onto the same pavement.
      const destination=door?(this.wander||this.navigation.streets?doorstep(door):door.interact):
        via?.point||this.location?.goal||this.cabinet.interact;
      let rides;
      if(this.planRide&&world.area==='street'){
        this.planRide=false;
        if(takeBus&&(!this.canRide||this.canRide())){
          rides=world.kioskRides();
          // Generated neighborhoods can be millions of blocks from town.
          // Keep the search local and compare the return lines by landing.
          if(world.villageBlock&&distance(p,destination)>80){
            const total=r=>distance(p,r[0].point)+distance(r[1].point,destination);
            const best=rides.sort((a,b)=>total(a)-total(b))[0];
            if(best&&total(best)+MIN_SAVING<=distance(p,destination)){
              this.waypoints=best;return world.step(0,0,dt);
            }
            rides=null;
          }
        }
      }
      if((this.wander||this.location)&&!this.leg&&world.area==='street'&&!this.path.length&&!this.search)
        this.leg=world.villageWalkLeg(destination);
      const goal=this.leg||destination;
      if(distance(p,goal)<.035){
        if(this.leg||door||via){
          if(this.leg)this.leg=null;
          else if(door){
            const onFoot=this.wander||!!(this.streets&&door.destination==='street');
            if(world.nearbyDoor()!==door||!world.useDoor(p,{onFoot})){this.request.status='failed';return p;}
          }else{
            if(via.shelter){
              // Don't start the wait or board until both visitors are here.
              p.facing='sw';
              if(!world.together||world.player2.moving||world.nearbyBus(world.player2)?.id!==via.shelter||
                  (via.companion&&distance(world.player2,via.companion)>.05)){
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
              if(via.shelter){
                // Only a visible ride may move the pair between stops. When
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
          this.navigation=new Navigation(world,world.area,this.streets);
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
        if((!rides?.length||distance(p,goal)<MIN_TRIP)&&this.navigation.shortcut(p,goal))this.path=[goal];
        else this.search=this.navigation.begin(p,goal,rides||[]);
      }
      if(this.search){
        const result=this.navigation.advance(this.search);
        if(!result.done)return world.step(0,0,dt);
        this.search=null;this.path=result.path;
        if(result.itinerary)this.waypoints=result.itinerary;
      }
      if(!this.path.length){
        this.request.status='failed';
        return world.step(0,0,dt);
      }
      const tolerance=this.navigation.streets ? .002 : .08;
      while(this.path.length>1&&!this.path[0].exit&&distance(p,this.path[0])<tolerance)this.path.shift();
      let through=0;
      while(through<6&&through+1<this.path.length&&!this.path[through].exit)through++;
      for(let i=through;i>0;i--){
        if(this.navigation.shortcut(p,this.path[i])){this.path.splice(0,i);break;}
      }
      const target=this.path[0],length=distance(p,target);
      if(target.exit&&length<.012)return this.waitOrCross(dt);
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
    step(dx,dy,dt,{paused=false,wander=false,route=null}={}){
      if(![dx,dy,dt].every(Number.isFinite)||dt<=0)return;
      dt=Math.min(dt,.1);
      const world=this.world,p=world.player2,area=world.player2Area,door=world.returnDoor;
      if(wander&&route?.winterActivity&&!dx&&!dy){this.structure=null;return;}
      const streets=area==='street'&&(wander||route?.walking&&!route.jump)?route?.streets:null;
      const cross=streets&&route.crossing;
      if(cross&&!cross.waiting)return;
      if(this.structure!==world.rooms||this.area!==area||this.door!==door||this.streets!==streets||
          (area==='street'&&(this.navigation.snowRevision!==world.snowRevision||
            !this.search&&this.navigation.cells.size>12000))){
        this.structure=world.rooms;this.area=area;this.door=door;
        this.streets=streets;
        this.rejoining=null;
        this.navigation=new Navigation(world,area,streets);
        this.path=[];this.search=null;this.cooldown=0;this.stuck=0;
      }
      if(paused){this.world.stepPlayer2(0,0,dt);return;}
      if(Math.hypot(dx,dy)>.001){
        this.rejoining=null;
        this.idle=0;this.mode='manual';this.path=[];this.search=null;this.chasing=false;this.stuck=0;
        world.walkPlayer(p,dx,dy,dt);
        return;
      }
      this.idle+=dt;this.cooldown=Math.max(0,this.cooldown-dt);
      if(this.idle<IDLE_DELAY){this.world.stepPlayer2(0,0,dt);return;}
      if(this.rejoining){
        const {exit,speed}=this.rejoining;
        crossStep(world,p,exit,speed,dt);
        if(distance(p,exit)<.001)this.rejoining=null;
        return;
      }
      // Walk one leg at a time. Each crossing (including P1 changing
      // buildings mid-return) updates the next door in the world.
      this.mode=world.together?'following':'returning';
      if(!world.together&&!door){world.stepPlayer2(0,0,dt);return;}
      const via=route?.walking&&route.waypoint;
      const shelter=via?.companion&&world.together&&distance(world.player,via.point)<1.8?via.companion:null;
      const queue=cross?.queue||shelter;
      const leader=door?(wander||streets?doorstep(door):door.interact):queue||world.player,gap=distance(p,leader);
      if(door&&gap<.035){
        if(world.nearbyDoor(p)===door)world.useDoor(p);
        if(world.together)this.mode='following';
        return;
      }
      const direct=gap<=12&&this.navigation.shortcut(p,leader,door&&gap<1?PLAYER_RADIUS:NAV_RADIUS);
      if(!door&&(queue?gap<.025:gap<=STOP_DISTANCE+.01||(!this.chasing&&gap<=START_DISTANCE))&&this.navigation.clearLine(p,leader,PLAYER_RADIUS)){
        this.chasing=false;this.path=[];this.search=null;this.world.stepPlayer2(0,0,dt);return;
      }
      this.chasing=true;let target;
      if(direct){this.path=[];this.search=null;target=leader;}
      else{
        // Manual play can leave the two visitors on different sidewalks.
        // Rejoin using the same signaled edges before crossing as a pair.
        if(!this.path.length&&!this.search&&!this.cooldown){
          this.search=this.navigation.begin(p,leader);
          if(!this.search)this.cooldown=1;
        }
        if(this.search){const result=this.navigation.advance(this.search);if(result.done){this.path=result.path;this.search=null;if(!this.path.length)this.cooldown=1;}}
        const tolerance=streets ? .002 : .12;
        while(this.path.length&&!this.path[0].exit&&distance(p,this.path[0])<tolerance)this.path.shift();
        let through=0;
        while(through<4&&through+1<this.path.length&&!this.path[through].exit)through++;
        for(let i=through;i>0;i--)if(this.navigation.shortcut(p,this.path[i])){this.path.splice(0,i);break;}
        target=this.path[0];
        if(target?.exit&&distance(p,target)<.012){
          const {exit}=target,speed=crossingSpeed(p,exit,wander);
          if(streets.canCross(target.signal(),distance(p,exit)/speed+.1)){
            this.rejoining={exit,speed};
            this.path=[];
          }
          world.stepPlayer2(0,0,dt);return;
        }
      }
      if(!target){this.world.stepPlayer2(0,0,dt);return;}
      const length=distance(p,target),speed=!wander&&gap>4?1.2:1;
      const pace=wander?Math.min(.84,STROLL+Math.max(0,gap-1.65)*.14):1;
      const strength=Math.min(pace,Math.max(0,length-(direct&&!door&&!queue?STOP_DISTANCE:0))/(WALK_SPEED*speed*dt));
      const before={x:p.x,y:p.y};this.world.stepPlayer2(length?(target.x-p.x)/length*strength:0,length?(target.y-p.y)/length*strength:0,dt,speed);
      this.stuck=distance(p,before)<.001?this.stuck+dt:0;
      if(this.stuck>.6){this.path=[];this.search=null;this.cooldown=.2;this.stuck=0;}
    }
  }
  const api={Follower,CabinetWalk,CabinetTour,IDLE_DELAY,STOP_DISTANCE,STROLL};root.ArcadeFollow=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
