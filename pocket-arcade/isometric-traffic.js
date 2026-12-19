/* Moving street traffic. Distances are in the same map units as pedestrians.
   Each circuit has its own lane, so cars never need to teleport or cross a
   conflicting stream. They are scenery and never enter the obstacle index. */
(function(root){
  'use strict';
  const signals=typeof module==='object'&&module.exports?require('./isometric-signals.js'):root.ArcadeSignals;
  const PI=Math.PI,TAU=PI*2,SQ=1/Math.sqrt(3);
  const fleet=['shuttle','coupe','taxi','pickup','cabrio'];
  const src=key=>'isometric-assets/town/traffic-'+key+'.webp';
  const wrap=(v,n)=>((v%n)+n)%n;
  const rectangle=(x,y,u,v)=>[[x,y],[u,y],[u,v],[x,v]];

  // Replace each sharp street corner with a tangent arc. Distance along
  // the path controls both position and the heading of the Blender frame.
  function circuit(points,radius){
    const n=points.length,parts=[];
    let length=0;
    const bends=points.map(([x,y],i)=>{
      const [a,b]=points[(i+n-1)%n],[c,d]=points[(i+1)%n];
      const before=Math.atan2(y-b,x-a),after=Math.atan2(d-y,c-x);
      const turn=wrap(after-before+PI,TAU)-PI;
      const tangent=Math.tan(Math.abs(turn)/2);
      const cut=Math.min(radius*tangent,.48*Math.hypot(x-a,y-b),.48*Math.hypot(c-x,d-y));
      const r=tangent?cut/tangent:0;
      return {before,turn,r,entry:[x-cut*Math.cos(before),y-cut*Math.sin(before)],
        exit:[x+cut*Math.cos(after),y+cut*Math.sin(after)]};
    });
    function add(x,y,angle,span,k){
      if(span<1e-6)return;
      parts.push({x,y,angle,start:length,k});length+=span;
    }
    for(let i=0;i<n;i++){
      const [x,y]=bends[i].exit;
      const {entry:[a,b],before,turn,r}=bends[(i+1)%n];
      add(x,y,before,Math.hypot(a-x,b-y),0);
      add(a,b,before,Math.abs(turn)*r,Math.sign(turn)/r);
    }
    function at(s){
      s=wrap(s,length);
      let i=parts.length-1;
      while(i>0&&parts[i].start>s)i--;
      const {x,y,angle,start,k}=parts[i],t=s-start,h=angle+k*t;
      const dx=Math.cos(h),dy=Math.sin(h);
      return {x:x+(k?(dy-Math.sin(angle))/k:t*dx),
        y:y+(k?(Math.cos(angle)-dx)/k:t*dy),dx,dy,angle:h,bend:Math.abs(k)};
    }
    // Project a shelter onto its nearest stretch of straight curb.
    function nearest([x,y]){
      let best=Infinity,result;
      parts.forEach((p,i)=>{
        if(p.k)return;
        const end=parts[i+1]?.start??length;
        const t=(x-p.x)*Math.cos(p.angle)+(y-p.y)*Math.sin(p.angle);
        const s=Math.min(end,Math.max(p.start,p.start+t));
        const pos=at(s),gap=Math.hypot(pos.x-x,pos.y-y);
        if(gap<best){result=s;best=gap;}
      });
      return result;
    }
    return {length,at,nearest};
  }

  function line(name,points,radius,scale,speed,keys,stops,phase=0){
    const path=circuit(points,radius);
    const vehicles=keys.map((key,i)=>{
      const bus=key==='shuttle',size=scale*(bus ? .93 : 1);
      const s=wrap(phase+i*path.length/keys.length,path.length);
      const destination=bus?(name==='Community Park'?'PARK':name.includes(',')?'VILLAGE':name.toUpperCase()):null;
      return {key,bus,destination,s,size,half:(bus?3.96:key==='pickup'?2.32:2.16)*size,
        width:(bus?1.38:1.12)*size,speed,wait:0,served:null,pos:path.at(s)};
    });
    const door=2.32*.93*scale;
    return {name,path,vehicles,speed,stops:stops.map(p=>wrap(path.nearest(p)-door,path.length))};
  }

  function mainLines(){
    const local=['shuttle','coupe','taxi'];
    const mixed=['pickup','shuttle','coupe','cabrio','taxi'];
    return [
      line('Maple',rectangle(-5.84,8.60,20.84,27.10),2.6,.75,4.8,local,[[3.38,4.12],[10,24.93]],2),
      line('Old Town',rectangle(-5.85,-87.12,19.95,-44).reverse(),2.05,.62,5.1,mixed,[[0,-56]],8),
      line('West',rectangle(-57,-97,-20.6,-33),2,.60,5.6,mixed,[],13),
      line('Community Park',[
        [-26.25,61.49],[-3.3,66.79],[21.21,71.51],[22.15,70.1],[22.15,69.25],
        [25.06,69.01],[29.65,72.8],[37.97,73.11],
        [46.216,78.862],[25,105.45],[16.61,110.43],[11.47,112.89],[6.51,114.07],[-26.25,114.07]
      ],2.5,.57,5.2,mixed.concat(['coupe']),[[-5.25,72]],6)
    ].map(route=>signals.bind(route));
  }

  // Group outer blocks in aligned neighborhoods. The original map occupies
  // exactly four columns and twelve rows, so no loop straddles that boundary.
  function outerLine(village,i,j,clock){
    const block=village.block(i,j),next=village.block(i+3,j+1);
    const x=block.x+2.48,y=block.y+16.94;
    const stops=[];
    for(let a=i;a<i+4;a++)for(let b=j;b<j+2;b++){
      const stop=village.block(a,b).bus;
      if(stop&&stop.x>x+4&&stop.x<next.x-2)stops.push([stop.x,stop.y]);
    }
    const mix=['shuttle','coupe','taxi','pickup','cabrio','shuttle','coupe'];
    const route=line(i+','+j,rectangle(x,y,next.x+2.48,next.y+16.94),2.14,.63,5,mix,stops,
      clock*5+wrap(i*29+j*13,103));
    return signals.outer(route,village,i,j,clock);
  }

  function clearance(path,car,walkers){
    let free=Infinity;
    for(const p of walkers){
      const x=p.x-car.pos.x,y=p.y-car.pos.y;
      if(x*x+y*y>(car.half+6)**2)continue;
      // Test the path ahead rather than projecting a straight ray through
      // the sidewalk at a bend. Always leave room to cross on foot.
      for(let d=0;d<=4.5&&d<free;d+=.25){
        const a=d?path.at(car.s+d):car.pos;
        const u=p.x-a.x,v=p.y-a.y;
        const along=u*a.dx+v*a.dy;
        if(along>=-.12&&along<car.half+.72&&Math.abs(u*a.dy-v*a.dx)<car.width+.42){
          free=d;break;
        }
      }
    }
    return free;
  }
  function advance(route,dt,walkers){
    const {vehicles,path,stops,speed}=route;
    signals.update(route,dt);
    if(route.people?.length){
      for(const p of route.people)signals.stepWalker(p,dt);
      // The wide swept area of a turning shuttle can reach a curb.
      // Only reserve the lane while an ambient walker is actually in it.
      walkers=walkers.concat(route.people.filter(p=>p.crossing));
    }
    for(let i=0;i<vehicles.length;i++){
      const c=vehicles[i],leader=vehicles[(i+1)%vehicles.length];
      const gap=wrap(leader.s-c.s,path.length)-leader.half-c.half-1.05;
      let free=Math.min(gap,clearance(path,c,walkers),signals.clearance(route,c,gap,leader));
      if(c.bus){
        if(c.served!==null&&wrap(c.s-c.served+.1,path.length)>4)c.served=null;
        for(const stop of stops){
          if(stop===c.served)continue;
          const dist=wrap(stop-c.s,path.length);
          if(dist<.025){
            c.wait=1.85;c.served=stop;
          }else free=Math.min(free,dist);
        }
      }
      c.wait=Math.max(0,c.wait-dt);
      if(c.wait>0)free=0;
      free=Math.max(0,free);
      const curve=Math.max(c.pos.bend,path.at(c.s+1.2).bend);
      const limit=Math.min(speed,curve?Math.sqrt(3.65/curve):speed,Math.sqrt(10*free));
      const v=Math.max(c.speed-6*dt,Math.min(limit,c.speed+2.9*dt));
      const move=Math.min(free,dt*v);
      c.braking=v<c.speed-.001||move<.001;
      c.speed=move/dt;
      if(move>0){
        c.s=wrap(c.s+move,path.length);
        c.pos=path.at(c.s);
      }
    }
  }
  // One municipal truck takes an existing car slot per circuit. Keeping its
  // path distance and queue position lets a storm start mid-turn or at a red.
  function roadCrew(route,covered){
    const c=route.vehicles.find(v=>v.key==='coupe'||v.key==='plow');
    if(!c||!!c.plow===covered)return;
    const scale=c.roadScale??=c.size;
    c.plow=covered;
    c.key=covered?'plow':'coupe';
    c.size=covered?scale*.73:scale;
    c.half=c.size*(covered?3.38:2.16);
    c.width=c.size*(covered?1.75:1.12);
  }
  // A route can be planned beyond the camera. Store the strip coordinates,
  // then resolve its live light at the curb, even if that block was reloaded.
  function streets(core,grid,village,sidewalk,outer){
    function links(start,goal,visit){
      const add=(route,current)=>route.signals.forEach((light,i)=>{
        const [a,b]=signals.curbs(light);
        if(sidewalk(a.x,a.y)&&sidewalk(b.x,b.y))
          visit(a,b,()=>current()?.signals[i]);
      });
      for(const r of [...core,grid])add(r,()=>r);
      const groups=new Set();
      village.around((start.x+goal.x)/2,(start.y+goal.y)/2,
        Math.abs(start.x-goal.x)/2+33,Math.abs(start.y-goal.y)/2+24,b=>{
          const i=Math.floor(b.i/4)*4,j=Math.floor(b.j/2)*2,id=i+','+j;
          if(groups.has(id))return;
          groups.add(id);
          const r=outer.get(id)||outerLine(village,i,j,0);
          add(r,()=>outer.get(id));
          add(r.local,()=>outer.get(id)?.local);
        });
    }
    return {links,sidewalk,canCross:signals.canCross};
  }
  function create({g,world,sidewalk,project,getScale,day,images,request,village,tools}){
    const core=mainLines(),outer=new Map(),grid=signals.sideStreets();
    let last=null,clock=0,elapsed=0,enabled=false,covered=false;
    let nowForSignals=0;
    function tick(now,reduced,winter=false){
      nowForSignals=now;
      covered=winter;
      enabled=!reduced&&world.area==='street'&&getScale()>=8;
      elapsed=enabled&&last!==null?Math.max(0,Math.min(.1,elapsed+now-last)):0;
      last=enabled?now:null;
      return enabled?Math.floor(now*60):0;
    }
    function draw(car,image,s,u,v,fade){
      const {angle}=car.pos;
      const index=wrap(Math.round(angle*32/TAU),32),heading=index*TAU/32;
      const unit=s*car.size,tile=image.naturalWidth/8;
      const span=car.bus?12.8:car.plow?11:7.8,pivot=car.bus?2:car.plow?1.53:1.25;
      const len=car.half/car.size,wide=car.width/car.size;
      const lamp=day?.light.lamps||0;
      g.save();g.translate(u,v);g.scale(unit,unit);
      if(fade)g.globalAlpha=.27;
      // Ground-plane shadow and headlight spill follow the turn with the body.
      g.save();g.transform(1,SQ,-1,SQ,0,0);g.rotate(heading);
      g.fillStyle='#0a142d73';g.beginPath();
      g.roundRect(-len-.03,-wide+.03,len*2+.16,wide*2+.09,.43);g.fill();
      if(lamp>.05){
        const beam=g.createLinearGradient(len,0,len+3.8,0);
        beam.addColorStop(0,'rgba(255,235,157,'+(.53*lamp)+')');
        beam.addColorStop(1,'rgba(255,239,172,0)');
        g.fillStyle=beam;
        g.beginPath();g.moveTo(len,-.73);g.lineTo(len+3.8,-1.72);
        g.lineTo(len+3.8,1.72);g.lineTo(len,.73);g.fill();
      }
      g.restore();
      g.drawImage(image,index%8*tile,Math.floor(index/8)*tile,tile,tile,-span/2,-span/2-pivot,span,span);
      const a=Math.cos(heading),b=Math.sin(heading);
      const front=a+b>0;
      if(car.plow){
        // Alternate the two amber beacons over the cab, including on turns.
        const side=Math.sin(clock*12)>0?.54:-.54;
        const x=.43*a-side*b,y=.43*b+side*a,px=x-y,py=(x+y)*SQ-3.15;
        const halo=g.createRadialGradient(px,py,0,px,py,.81);
        halo.addColorStop(0,'#fff9ad');halo.addColorStop(.27,'#ffa70ae8');halo.addColorStop(1,'#ff950000');
        g.fillStyle=halo;g.fillRect(px-.82,py-.82,1.64,1.64);
      }
      if(car.bus&&a+b>.2){
        // Orient the destination blind on the plane of the windshield.
        g.save();g.transform(a+b,(b-a)*SQ,0,1,3.94*(a-b),3.94*(a+b)*SQ-3.04);
        g.scale(.01,.01);g.fillStyle='#ffdf84';g.font='900 24px monospace';
        g.textAlign='center';g.textBaseline='middle';g.fillText(car.destination,0,0,184);
        g.restore();
      }
      if(front?lamp>.05:car.braking||lamp>.05){
        for(const side of [-1,1]){
          const along=(len-.1)*(front?1:-1),across=side*(car.bus?(front ? .77 : .98):.63);
          const x=along*a-across*b,y=along*b+across*a;
          const px=x-y,py=(x+y)*SQ-1.04;
          const glow=g.createRadialGradient(px,py,.03,px,py,.42);
          glow.addColorStop(0,front?'#fffbda':'#ff7550');
          glow.addColorStop(.32,front?'#ffda7d94':'#ff332299');
          glow.addColorStop(1,front?'#ffda7d00':'#ff332200');
          g.fillStyle=glow;g.fillRect(px-.43,py-.43,.86,.86);
        }
      }
      g.restore();
    }
    function add(actors,scene,person){
      if(!scene.detail)return [];
      if(enabled)for(const key of fleet)request(src(key));
      if(enabled&&covered)request(src('plow'));
      // The camera supplies the visible tiles. Keep no per-block simulation
      // history or growing list of vehicles on an unbounded village walk.
      const active=new Set();
      for(const block of scene.tiles){
        const i=Math.floor(block.i/4)*4,j=Math.floor(block.j/2)*2,id=i+','+j;
        active.add(id);
        if(!outer.has(id))outer.set(id,outerLine(village,i,j,clock));
      }
      for(const id of outer.keys())if(!active.has(id))outer.delete(id);
      const walkers=actors.map(a=>a.item);
      const s=getScale(),width=g.canvas.clientWidth,height=g.canvas.clientHeight;
      const lines=scene.core?core.slice():[];
      for(const r of outer.values())lines.push(r,r.local);
      if(scene.core){
        if(!enabled)signals.update(grid,0);
        lines.push(grid);
      }
      if(!enabled){
        // Reduced motion hides vehicles. Keep the crossing clock running.
        for(const r of lines){
          r.clock=nowForSignals;
          signals.update({...r,vehicles:[]},0);
        }
        return lines;
      }
      for(const route of lines){
        roadCrew(route,covered);
        if(person)route.people??=signals.crossings(route,(x,y)=>world.canOccupyTerrain(x,y,.28,'street'),sidewalk,tools?.detour);
        if(elapsed>0)advance(route,elapsed,walkers);
        if(person)for(const p of route.people)person(p);
        for(const c of route.vehicles){
          const {x,y,dx,dy}=c.pos;
          const [u,v]=project(x,y),pad=(c.half+c.width+.5)*s;
          if(u+pad<0||u-pad>width||v+pad*SQ<0||v-pad*SQ-(c.bus?4:2.6)*c.size*s>height)continue;
          const image=images.get(src(c.key));
          if(!image)continue;
          // If a player walks behind or directly through a stopped vehicle,
          // keep both the sprite and player indicator readable.
          const fade=world.visitors.some(p=>{
            const a=x-p.x,b=y-p.y;
            const span=c.half*Math.abs(dx-dy)+c.width*Math.abs(dx+dy);
            return Math.abs(a-b)<span+.32&&a+b>-.42&&a+b<(c.bus?7.2:4.6)*c.size;
          });
          actors.push({item:c.pos,vehicle:c,draw:()=>draw(c,image,s,u,v,fade)});
        }
      }
      clock+=elapsed;elapsed=0;
      return lines;
    }
    function signs(actors,lines){
      signals.draw(g,project,getScale(),world.visitors,actors,lines);
    }
    return {tick,add,signs,streets:streets(core,grid,village,sidewalk,outer)};
  }
  const api={create,mainLines,outerLine,advance,fleet,roadCrew,streets};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeTraffic=api;
})(typeof window==='undefined'?globalThis:window);
