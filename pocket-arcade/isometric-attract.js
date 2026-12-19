/* Ambient foot traffic and the idle camera, separate from navigable players. */
(function(root){
  'use strict';
  // A short pause at each end makes the turn a stop at a shop or overlook.
  // The complete paths are clearance-tested against the town's obstacle index.
  const paths=[
    [-26,2.35,1,2.35],[-7,3,19,3],[5,2.3,35,2.3],[22,3,42,3],
    [-19,10.7,-19,22.4],[34,14.8,34,17],[7,35.9,7,49],[-19,36.5,-19,47],[34,35,34,51],
    // Short sidewalk and park strolls only. Cross-street trips follow the
    // live signals, rather than sampling an unconditional path through traffic.
    [-7.7,-79,-7.7,-72],[-7.7,-67,-7.7,-58],[-7.7,-55,-7.7,-46],
    [-2.65,-67,-2.65,-57],[-2.65,-95,-2.65,-89],
    [21.96,-83,21.96,-53],[34,-80,34,-62],
    [-2.71,70,-2.71,88],[6.33,73,6.33,79],[17,74,17,86],
    [-7,111,7,111]
  ];
  const pace=index=>1.1+(index%4)*.16;
  const walkClock=(index,time)=>time+index*7.73;
  function pedestrian(route,index,time){
    return walkAt(route,index,walkClock(index,time));
  }
  function walkAt(route,index,clock){
    const [x,y,u,v]=route,dist=Math.hypot(u-x,v-y);
    const walk=dist/pace(index),leg=walk+1.7;
    const t=clock%(leg*2),back=t>=leg,along=Math.min(1,(t%leg)/walk);
    const f=back?1-along:along;
    return {x:x+(u-x)*f,y:y+(v-y)*f,moving:along<1,trailKey:route,
      facing:x===u?(back?'ne':'sw'):(back?'nw':'se'),index};
  }
  // Distance along the outward walk and the side of the path facing the verge.
  // Signal-controlled walkers never enter this list.
  const stops=new Map([[paths[0],[20,1]],[paths[1],[16,1]],[paths[3],[9,1]],
    [paths[12],[7,-1]],[paths[14],[8,-1]],[paths[16],[10,-1]],[paths[18],[6,-1]]]);
  function winterWalks(tools,town){
    const walkers=new WeakMap();
    // Seconds on each outward leg pause during the three shovel strokes and assembly.
    const run=2.4,stroke=1.15,ready=.65,turn=ready+3*stroke,stack=turn+.6,layerTime=1.45;
    function plan(route,index,end,side){
      const [x,y,u,v]=route,length=Math.hypot(u-x,v-y),dx=(u-x)/length,dy=(v-y)/length;
      const nx=-dy*side,ny=dx*side;
      const site={x:x+dx*end+nx*1.15,y:y+dy*end+ny*1.15};
      if(!town.sidewalk(site.x,site.y)||town.village.nearby(site))return null;
      const speed=pace(index),start=(end-run)/speed;
      const lead=route===paths[1]?.9:route===paths[0]?4:1+index%4;
      return {dx,dy,nx,ny,site,speed,start,cycle:2*(length/speed+1.7),
        clock:Math.max(0,start-lead),last:null,job:null};
    }
    function work(w,p,dt){
      const {dx,dy,nx,ny,site,job}=w;
      job.elapsed+=dt;
      const t=job.elapsed;
      const strokeTime=Math.max(0,(t-ready)/stroke),i=Math.min(2,Math.floor(strokeTime));
      const phase=Math.min(1,strokeTime-i),a=Math.min(1,phase/.76);
      const distance=run*(i+a*a*(3-2*a))/3;
      // Sample blade travel in world space, including at low frame rates.
      if(distance-job.cut>=.08||distance>job.cut&&a===1){
        tools.sweep(p.x+dx*job.cut,p.y+dy*job.cut,dx,dy,distance-job.cut);
        job.cut=distance;
      }
      p.x+=dx*distance;p.y+=dy*distance;
      p.moving=t>ready&&t<turn&&phase<.76;
      if(t<stack){
        const arc=Math.max(0,(t-turn)/(stack-turn))*Math.PI/2;
        const c=Math.cos(arc),s=Math.sin(arc);
        const lift=phase>.76?Math.sin((phase-.76)*Math.PI/.24):0;
        p.work={kind:'shovel',dx:c*dx+s*nx,dy:c*dy+s*ny,
          lift:.28*(t<ready?1-t/ready:t<turn?lift:s),
          lean:p.moving?.16*Math.sin(a*Math.PI):0};
        return;
      }
      p.facing=nx>0?'se':nx<0?'nw':ny>0?'sw':'ne';
      job.snowman??=tools.neighborSite(site);
      const m=job.snowman;
      if(!m)return finish();
      const progress=(t-stack)/layerTime-job.layers;
      if(m.stage===3){
        if(progress*layerTime>1.1)finish();
      }else if(progress>=1){
        if(!tools.neighborLayer(m))return finish();
        job.layers++;
      }else{
        p.work={kind:'pack',dx:nx,dy:ny,stage:m.stage,progress,lean:(nx-ny)*.2*(1-progress)};
      }
      function finish(){
        w.job=null;
        w.clock+=run/w.speed;
      }
    }
    return function update(actors,time,visible){
      for(const {item:p} of actors){
        const route=p?.trailKey;
        if(!Array.isArray(route))continue;
        if(!walkers.has(route)){
          let stop=stops.get(route);
          if(!stop&&p.index%3===0&&!paths.includes(route)&&
            town.village.at(route[0],route[1])?.stroll?.path===route)stop=[7,1];
          walkers.set(route,stop?plan(route,p.index,...stop):null);
        }
        const w=walkers.get(route);
        if(!w)continue;
        // If the walker comes into view before the work site, preserve their
        // existing phase so approaching the corner won't move them abruptly.
        if(w.last===null&&!visible(w.site.x,w.site.y)){
          if(!visible(p.x,p.y))continue;
          w.clock=walkClock(p.index,time)%w.cycle;
        }
        const dt=w.last===null?0:Math.min(.1,Math.max(0,time-w.last));
        w.last=time;
        if(!w.job){
          const next=w.clock+dt;
          if(w.clock<=w.start&&next>=w.start&&visible(w.site.x,w.site.y)){
            const [x,y]=route;
            const powder=offset=>{
              const d=w.start*w.speed+offset;
              return tools.snow.at(x+d*w.dx,y+d*w.dy)>.08;
            };
            if(powder(.9)||powder(1.7)||powder(2.5))
              w.job={elapsed:0,cut:0,layers:0};
          }
          w.clock=w.job?w.start:next%w.cycle;
        }
        Object.assign(p,walkAt(route,p.index,w.clock));
        if(w.job)work(w,p,dt);
      }
      // Include passersby without chores, after any new bases were packed.
      for(const {item:p} of actors)if(Array.isArray(p?.trailKey))
        tools.detour(p,p.trailKey,town.sidewalk);
    };
  }
  const outfits=new Map();
  const colors=[[.24,.9,.84],[1,.43,.35],[.38,.65,1],[.4,.88,.46],[.98,.42,.5],[.35,.8,1]];
  function outfit(image,index,source){
    const style=index%colors.length,key=style+'|'+source.join();
    if(outfits.has(key))return outfits.get(key);
    const tile=document.createElement('canvas');
    tile.height=160;tile.width=Math.round(tile.height*source[2]/source[3]);
    const g=tile.getContext('2d',{willReadFrequently:true});
    g.drawImage(image,...source,0,0,tile.width,tile.height);
    // Remap the yellow and violet jacket colors only. Cache each walking pose.
    try{
      const pixels=g.getImageData(0,0,tile.width,tile.height),data=pixels.data;
      for(let i=0;i<data.length;i+=4){
        const r=data[i],green=data[i+1],b=data[i+2];
        if(style%2?b>green*1.32&&r>green*1.2&&b>r*.92:r>green*1.17&&green>b*2.25&&r>72){
          const light=style%2?b*1.2:r;
          for(let c=0;c<3;c++)data[i+c]=colors[style][c]*light;
        }
      }
      g.putImageData(pixels,0,0);
    }catch{/* Local file URLs may allow drawing but block reading pixels. */}
    outfits.set(key,tile);
    return tile;
  }
  function street(actors,time,draw){
    for(let i=0;i<paths.length;i++){
      const item=pedestrian(paths[i],i,time);
      actors.push({item,draw:()=>draw(item,i%2===1,true)});
    }
  }
  function shot(world,tour,width,height,time){
    const cab=tour.game&&tour.walk.request.status==='arrived'&&tour.walk.cabinet;
    const p=world.player;
    if(cab){
      return {x:cab.x,y:cab.y,z:.38,zoom:Math.min(2.7,height/365,width/510),offset:.17};
    }
    if(world.venue)return null;
    if(tour.walk.snowballFight){
      // Frame the whole exchange instead of looking down the walking route.
      const group=tour.walk.snowballFight;
      const x=group.reduce((sum,q)=>sum+q.x,0)/group.length;
      const y=group.reduce((sum,q)=>sum+q.y,0)/group.length;
      return {x,y,z:1.55,zoom:Math.max(.52,Math.min(1.42,height/720,width/970)),offset:0};
    }
    const outdoors=world.area==='street',paused=!tour.walk.walking||tour.walk.waited>0;
    const next=tour.walk.path[0],lead=next?Math.min(1,1.22/Math.max(.01,Math.hypot(next.x-p.x,next.y-p.y))):0;
    const pan=paused?Math.sin(time*.4)*.65:0;
    return {x:p.x+(next?next.x-p.x:0)*lead+pan,y:p.y+(next?next.y-p.y:0)*lead-pan,
      z:world.heightAt(p)+(outdoors?1.9:1.3),
      zoom:outdoors?Math.max(.52,Math.min(1.03,height/(paused?1280:1050))):Math.min(1.52,height/720),offset:0};
  }
  function create({$,world,tour,previews,systemFor,day}){
    const shell=$('arcade'),monitor=$('tour-screen'),ctx=monitor.getContext('2d');
    let active=false,last='',lastFrame=null;
    function update(){
      if(active!==tour.active){
        active=tour.active;
        shell.classList.toggle('touring',active);
        $('tour').hidden=!active;
        last='';lastFrame=null;
      }
      if(!active)return;
      const featured=tour.game&&tour.walk.request.status==='arrived'?tour.walk.cabinet.game:null;
      const frame=featured?previews.frame(featured.id):null;
      const street=world.area==='street',site=world.destination(world.arcadeSite);
      const place=street?(world.destination(world.townLocation)?.name||root.ArcadeTown.district(world.player)):
        world.venue?.name||world.houseFloor?.name||site.name;
      const leg=street&&tour.walk.waited>0?tour.walk.waypoint:null;
      const transit=leg?.title;
      const name=tour.walk.snowballFight?'Snowball fight':featured?(featured.shortName||featured.name):
        transit?(leg.arrival?'Arrived in ':'Waiting for the bus to ')+transit:place;
      const category=featured?[featured.id===day.id?'Game of the day':'Now showing',systemFor(featured.systemId).name,featured.year].filter(Boolean).join('   /   '):
        transit?'Village Transit   /   '+leg.name:world.villageBlock?'Arcade Village':
        street?'Harbor Town':world.venue?'Around Harbor':world.houseFloor?'Console house':$('room-name').textContent;
      const key=[name,category,!!featured,frame!==null].join('|');
      if(key!==last){
        last=key;lastFrame=null;
        $('tour-place').textContent=name;
        $('tour-category').textContent=category;
        monitor.hidden=frame===null;
        $('tour').classList.toggle('showcase',frame!==null);
      }
      if(frame!==null&&frame!==lastFrame){
        previews.paint(ctx,featured.id,monitor.width,monitor.height);
        lastFrame=frame;
      }
    }
    return {update};
  }
  const api={create,street,winterWalks,paths,pedestrian,shot,outfit};
  root.ArcadeAttract=api;
  if(typeof module==='object'&&module.exports)module.exports=api;
})(typeof window==='undefined'?globalThis:window);
