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
  function pedestrian(route,index,time){
    const [x,y,u,v]=route,dist=Math.hypot(u-x,v-y);
    const speed=1.1+(index%4)*.16,walk=dist/speed,leg=walk+1.7;
    const t=(time+index*7.73)%(leg*2),back=t>=leg,along=Math.min(1,(t%leg)/walk);
    const f=back?1-along:along;
    return {x:x+(u-x)*f,y:y+(v-y)*f,moving:along<1,trailKey:route,
      facing:x===u?(back?'ne':'sw'):(back?'nw':'se'),index};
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
      const name=featured?(featured.shortName||featured.name):
        transit?(leg.arrival?'Arrived in ':'Bus to ')+transit:place;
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
  const api={create,street,paths,pedestrian,shot,outfit};
  root.ArcadeAttract=api;
  if(typeof module==='object'&&module.exports)module.exports=api;
})(typeof window==='undefined'?globalThis:window);
