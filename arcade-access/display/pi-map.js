export function drawMap(canvas,state){
  const g=canvas.getContext('2d'),w=canvas.width,h=canvas.height,layout=state.layout;
  const floors=[...layout.floors,...layout.rooms];if(!floors.length)return;
  const minX=Math.min(...floors.map(r=>r.x)),maxX=Math.max(...floors.map(r=>r.x+r.w));
  const minY=Math.min(...floors.map(r=>r.y)),maxY=Math.max(...floors.map(r=>r.y+r.h));
  const scale=Math.min((w-50)/(maxX-minX),(h-38)/(maxY-minY));
  const ox=w/2-(minX+maxX)*scale/2,oy=h/2-(minY+maxY)*scale/2;
  g.clearRect(0,0,w,h);g.fillStyle='#101d29';g.fillRect(0,0,w,h);
  for(const room of floors){g.fillStyle=room.color+'38';g.fillRect(ox+room.x*scale,oy+room.y*scale,room.w*scale,room.h*scale);g.strokeStyle=room.color;g.lineWidth=1.2;g.strokeRect(ox+room.x*scale,oy+room.y*scale,room.w*scale,room.h*scale);}
  g.fillStyle='#b8c6d77a';for(const c of layout.cabinets||[])g.fillRect(ox+c.x*scale-1,oy+c.y*scale-1,2,2);
  g.textAlign='center';g.textBaseline='middle';g.font='600 13px sans-serif';
  for(const r of layout.rooms){if(r.w*scale<55||r.h*scale<28)continue;const x=ox+(r.x+r.w/2)*scale,y=oy+(r.y+r.h/2)*scale,width=Math.min(g.measureText(r.name).width+14,r.w*scale-4);g.fillStyle='#101d29e8';g.fillRect(x-width/2,y-11,width,22);g.fillStyle='#ecf3ff';g.fillText(r.name,x,y,Math.max(20,width-8));}
  const x=ox+state.player.x*scale,y=oy+state.player.y*scale;
  if(state.player2){const x2=ox+state.player2.x*scale,y2=oy+state.player2.y*scale;g.fillStyle='#d6a4ff';g.strokeStyle='#10212c';g.lineWidth=2;g.beginPath();g.moveTo(x2,y2-6);g.lineTo(x2+6,y2);g.lineTo(x2,y2+6);g.lineTo(x2-6,y2);g.closePath();g.fill();g.stroke();g.font='700 10px sans-serif';g.fillText('P2',x2+10,y2-10);}
  g.beginPath();g.arc(x,y,10,0,Math.PI*2);g.fillStyle='#75e9e035';g.fill();g.beginPath();g.arc(x,y,4.5,0,Math.PI*2);g.fillStyle='#fff0bc';g.fill();g.strokeStyle='#10212c';g.lineWidth=2;g.stroke();
  if(state.player2){g.font='700 10px sans-serif';g.fillText('P1',x-9,y+12);}
}

// Town geometry comes from the same world that moves the players. Draw in a
// fixed coordinate space and position real, focusable buttons over the sites.
const shortLabels = {
  sunup:'Sunup',copperpot:'24 Copperpot',bayou:'Bayou',millhouse:'Mill',moonlit:'Moonlit',
  orchard:'Orchard',willowrun:'Willow Run Park',splash:'Splash pad',meadow:'Meadow',
  pump:'Pumptrack',skatepark:'Skate park',energy:'Playground',fields:'Ballfields',civic:'Civic Green',ecc:'Center',
  vinyl:'Records', cinema:'Cinema', books:'Books', arcade:'Arcade', pizza:'Pizza',
  'arcade-gold':'Arcade', 'arcade-orchard':'Arcade', 'arcade-boardwalk':'Arcade',
  'arcade-sunset':'Arcade', 'arcade-ocean':'Arcade',
  home:'Home', diner:'Diner', bakery:'Bakery', florist:'Florist', cafe:'Coffee',
  bikes:'Bikes', clock:'Tower', beacon:'Lighthouse', bridge:'Bridge', fountain:'Fountain',
  market:'Market', wheel:'Sky Wheel', court:'Court', fishing:'Fishing', sunset:'Sunset', eastpier:'East Pier'
};
const pinY = { clock:16.7, fountain:20, market:17, bridge:17, beacon:35.7, wheel:33.2,
  court:33, bikes:32.6, cafe:31.4, fishing:44, sunset:44, eastpier:44 };
// Spread touch targets along leader lines while leaving footprints and
// walking endpoints at the actual entrances.
const callouts={
  copperpot:[-26,-69.4],bayou:[-26,-60.1],bluefin:[-26,-50.8],millhouse:[-26,-41.5],
  orchard:[-7,-71],solana:[6.2,-78.3],splash:[23.4,-52.05],meadow:[35.64,-62.68],
  pump:[16.4,76],energy:[16.4,86.1],skatepark:[16.4,96.2],'arcade-ocean':[15.8,107.1],
  ecc:[-3.46,107.5]
};
const regions=[
  {id:'north',label:'Old Town',first:'orchard',top:-101,height:96,left:-60.5,width:104.5},
  {id:'village',label:'Arcade Village',first:'arcade',top:-6,height:54,left:-29,width:73},
  {id:'south',label:'Community Park',first:'fields',top:48,height:72,left:-36.5,width:98}
];
const regionOf=y=>regions[y< -5?0:y>=48?2:1];
const xOf=(x,region)=>(x-region.left)/region.width;
const yOf=(y,region)=>(y-region.top)/region.height;
const center=site=>({x:site.x+site.w/2+(site.id==='beacon'?1.5:0),
  y:pinY[site.id]??(site.y+site.h/2)});
// Generated from isometric-harbor.js by art/sync_erie_roads.cjs.
const erieRoads=[
  ["E RIDGE RD",3.7,[[-57,-100],[-57,18],[-56,24],[-51,29],[-34,29],[-34,45],[-26.25,55],[-26.25,119]]],
  ["",1.85,[[-5.2,-4.98],[-5.2,1.45],[-7,3.25],[-7,7.35]]],
  ["",2.8,[[-57,11.45],[-36,11.45],[-31.9,7.35],[-29,7.35]]],
  ["",2.8,[[-34,29],[-31.35,26.35],[-29,26.35]]],
  ["",2.2,[[-45,80.35],[-26.25,80.35]]],
  ["",2.2,[[48,-47],[61.5,-47]]],
  ["",1.36,[[-7,36.75],[-7,37.56],[13.1,37.56]]],
  ["GREEN ST",1.7,[[-50.3,-97],[-50.3,-87]]],
  ["PINE ST",1.86,[[-46.8,-97],[-46.8,-87]]],
  ["MAIN ST",2.57,[[-41.3,-100],[-41.3,-26.7]]],
  ["HIGH ST",2.45,[[-35.8,-100],[-35.8,-97],[-35.8,-24]]],
  ["SPRING ST",2.17,[[-31.5,-70],[-31.5,-15],[-30.56,-14],[20,-14]]],
  ["CHESTNUT ST",2.69,[[-26.6,-97],[-26.6,-8.8]]],
  ["RIVER ST",2.72,[[-20.6,-97],[-20.6,-6.85]]],
  ["ORCHARD ST",4.09,[[-5.2,-100],[-5.2,-6.85]]],
  ["CEDAR ST",3.15,[[19.47,-100],[19.47,-6.85]]],
  ["SILVER ST",2.76,[[-57,-97],[30,-97]]],
  ["GOLD ST",3,[[-57,-87],[37.55,-87]]],
  ["POPLAR ST",3,[[-44.1,-70],[19.47,-70]]],
  ["STONE ST",3,[[-57,-44],[20.27,-44]]],
  ["BIRCH ST",2.84,[[-57,-33],[20.38,-33]]],
  ["PLAZA DR",1.9,[[-53.1,-33],[-53.1,-26],[-46.32,-26],[-46.32,-33]]],
  ["CLOUD ST",2.68,[[-31.5,-23.4],[20.51,-23.4]]],
  ["DAWN ST",2.68,[[-26.6,-8.8],[-23.2,-6.85],[23.4,-6.85],[25.46,-8.63],[25.46,-11.24]]],
  ["S ORCHARD ST",2.31,[[-5.2,-6.85],[-5.2,-4.98]]],
  ["",1.69,[[22.15,63.24],[24.18,63.24]]],
  ["FIR LN",1.74,[[-31,50.24],[-17.42,50.24],[-17.42,59.64],[-17.97,63.47]]],
  ["PORT LN",1.79,[[-10.02,65.3],[-9.21,61.21],[-9.21,51.8],[-8.28,50.92],[-2.94,50.92]]],
  ["S HIGH ST",1.94,[[-2.94,50.09],[-2.94,63.14],[-2.93,66.87]]],
  ["SUNSET CIR",1.94,[[9.02,69.05],[9.68,66],[9.68,53.46]]],
  ["FOREST WAY",1.91,[[14.61,70.16],[15.2,66.08],[15.2,57.36]]],
  ["SUNSET AVE",2.96,[[-26.25,61.49],[-3.3,66.79],[21.21,71.51],[22.15,70.1],[22.15,61.01],[21.63,59.86],[9.68,55.87]]],
  ["S ORCHARD ST",3.09,[[24.18,49.56],[24.18,64.18],[25.06,69.01],[29.65,72.8],[37.97,73.11],[46.216,78.862],[57.07,87.523],[57.597,88.66],[56.885,89.551]]],
  ["HARBOR PKWY",4.32,[[-26.25,114.07],[6.51,114.07],[11.47,112.89],[16.61,110.43],[25,105.45],[48.712,75.734],[51.42,73],[55.77,71.24],[61,70.41]]],
  ["OCEAN ST",2.77,[[-9.96,114.07],[-9.96,103.31],[1.22,101.88],[9.26,102.6],[15.66,103.75],[25,105.45],[39.576,117.081]]],
  ["HILL ST",2.18,[[29.559,109.088],[52.204,80.709],[52.011,78.481],[50.095,76.953]]],
  ["TIDE ST",2,[[33.927,103.614],[45.79,113.08]]],
  ["REEF WAY",2,[[46.407,87.974],[58.27,97.44]]],
  ["PORT ST",2.1,[[36.73,114.81],[57.322,89.004]]]
];
function regionalMap(plan,region,rect,dot,stroke,g){
  const north=region===regions[0];
  rect(region.left,region.top,region.width,region.height,'#426953');
  for(const b of plan.blocks){
    if(b.id==='road'||b.id==='block'||regionOf(b.y)!==region)continue;
    rect(b.x,b.y,b.w,b.h,b.color);
  }
  function label(s,x,y,angle=0){
    g.save();g.translate(x,y);g.rotate(angle);g.fillStyle='#fff0ca';g.font='bold 1.94px sans-serif';
    g.textAlign='center';g.textBaseline='middle';g.fillText(s,0,0);g.restore();
  }
  const routes=erieRoads.filter(([,w,p])=>p.some(([,y])=>regionOf(y)===region));
  for(const [name,w,p] of routes)for(let i=1;i<p.length;i++)stroke(...p[i-1],...p[i],'#243245',w);
  for(const [name,w,p] of routes){
    if(w<2.9)continue;
    for(let i=1;i<p.length;i++)stroke(...p[i-1],...p[i],'#e0ad66',.134);
  }
  if(north){
    label('GOLD',6,-87);label('POPLAR',7,-70);label('STONE',7,-44);
    label('CEDAR',19.47,-75,-Math.PI/2);label('ORCHARD',-5.2,-54,-Math.PI/2);
    label('BIRCH',-15,-33);label('CLOUD',6,-23.4);label('PERRY',7,-6.85);
    label('MAIN',-41.3,-68,-Math.PI/2);label('COUNTY LINE',-57,-65,-Math.PI/2);
    label('SPRING',-12,-14);label('RIVER',-20.6,-58,-Math.PI/2);
    label('SILVER',6,-97);label('WILLOW RUN',41,-72,-Math.PI/2);
    for(const [x,y] of [[22,-47],[36,-43],[35,-33],[34,-14],[14,-17],[-17,-18],[-16,-43],[1,-48],[17,-56]]){
      dot(x,y-36,1.45,'#225536');dot(x-.33,y-36.37,1.04,'#8fc777');
    }
    rect(22.32,-64.6,5.98,3.92,'#ce965a');
  }else{
    label('SUNSET AVE',-10,65.24,.22);label('HARBOR PARKWAY',34,93.6,-.91);
    label('COUNTY LINE',-26.28,86,-Math.PI/2);label('OCEAN',32.8,111.77,.66);
    label('AMBROSE',38.6,98.1,-.9);label('S ORCHARD',24.18,56.4,-Math.PI/2);
    rect(14.46,90.22,5.58,10.25,'#df9954');
    for(const y of [92.7,97.7])dot(17.21,y,1.38,'#4f8fa6');
    for(const x of [-13,6,22,30])for(const y of [74,86,100])dot(x,y,.99,'#8eca7b');
    dot(24.8,82.9,5.06,'#84994c');dot(25.08,95.2,4.11,'#76a356');
  }
}
function districtTabs(chart,choose){
  const wrap=document.createElement('div'),bar=document.createElement('div');
  wrap.style.cssText='display:flex;flex-direction:column;min-width:0;min-height:0;gap:6px';
  bar.style.cssText='display:flex;gap:5px';
  chart.before(wrap);wrap.append(bar,chart);chart.style.flex='1';
  bar.role='group';bar.ariaLabel='Harbor districts';
  const tabs=[...regions,{id:'nearby',label:'Near me',first:'nearby'},{id:'trip',label:'Route',first:'trip'}].map(region=>{
    const el=document.createElement('button');
    el.type='button';el.textContent=region.label;el.dataset.region=region.id;
    el.style.cssText='flex:1;min-width:0;min-height:36px;padding:5px 1px;font-size:clamp(11px,1.69vw,18px);border-radius:9px';
    el.onclick=()=>choose(region.first);bar.append(el);return el;
  });
  return (region,expanded,away,local,available,tracking)=>{
    bar.hidden=!expanded;bar.style.display=expanded?'flex':'none';
    tabs.forEach((tab,i)=>{
      tab.hidden=(i===3&&!away)||(i===4&&!available);
      const selected=tracking?i===4:local?i===3:region===regions[i];
      tab.setAttribute('aria-pressed',String(selected));
      tab.style.background=selected?'#ffe397':'#173549';
      tab.style.color=selected?'#101b25':'#e1fbff';
    });
  };
}

// Walking and driving share map coordinates. Measure distance before
// projecting to pixels so resizing the panel never moves a bus to a turn.
const footColor='#62ffdc',busColor='#ffb347',ink='#0a1927';
function activeRoute(state){
  if(!state?.active)return null;
  const w=state.walk;
  if(w?.status==='pending'||w?.status==='walking')return w.status==='walking'&&w.mode==='walk'?w.route:null;
  return state.tour?state.tourRoute:null;
}
// A passive trip has a map focus, but never owns a travel command.
function townTrip(state){
  const w=state?.walk;
  if(w?.status==='pending'||w?.status==='walking')return w.mode==='walk'&&w.location?w:null;
  if(!state?.active||!state.tour||!state.tourRoute||state.area!=='street')return null;
  const location=state.tour.location||state.tourRoute.site||'arcade';
  return {id:'wander:'+location,location,passive:true};
}
function routeLine(g,points,x,y,walking=true){
  if(!points||points.length<2)return;
  g.save();g.lineJoin='round';g.lineCap='round';g.beginPath();
  points.forEach(([a,b],i)=>i?g.lineTo(x(a),y(b)):g.moveTo(x(a),y(b)));
  g.strokeStyle=ink;g.lineWidth=walking?8:9;g.stroke();
  if(walking)g.setLineDash([.1,9]);
  g.strokeStyle=walking?footColor:busColor;g.lineWidth=5;g.stroke();g.restore();
}
function routeDot(g,x,y,c,r){
  g.beginPath();g.arc(x,y,r,0,2*Math.PI);g.fillStyle=c;g.fill();
  g.strokeStyle=ink;g.lineWidth=2.5;g.stroke();
}
function busPosition(points,progress){
  const spans=points.slice(1).map(([x,y],i)=>Math.hypot(x-points[i][0],y-points[i][1]));
  let remaining=progress*spans.reduce((sum,n)=>sum+n,0);
  for(let i=0;i<spans.length;i++){
    if(remaining<=spans[i]||i===spans.length-1){
      const t=spans[i]?Math.min(1,remaining/spans[i]):0;
      const p=points[i].map((v,k)=>v+(points[i+1][k]-v)*t);
      return {p,past:[...points.slice(0,i+1),p],ahead:[p,...points.slice(i+1)]};
    }
    remaining-=spans[i];
  }
  return {p:points[0],past:[],ahead:[]};
}
function routeOverlay(g,route,x,y,overview=false){
  if(!route)return;
  const {path,bus,after,phase}=route;
  g.save();
  routeLine(g,path,x,y);
  routeLine(g,after,x,y);
  if(bus){
    const {from,to,progress,roads}=bus;
    const {p,past,ahead}=busPosition(roads||[from,to],progress);
    const px=x(p[0]),py=y(p[1]);
    if(progress>0){
      g.save();g.globalAlpha=.45;routeLine(g,past,x,y,false);g.restore();
    }
    routeLine(g,ahead,x,y,false);
    // Connect the sidewalk boarding pads to the curb. Keep the moving
    // symbol on the road, including while the doors open at either stop.
    for(const [pad,curb] of [[from,roads?.[0]||from],[to,roads?.at(-1)||to]]){
      const a=x(pad[0]),b=y(pad[1]),u=x(curb[0]),v=y(curb[1]);
      g.beginPath();g.moveTo(a,b);g.lineTo(u,v);
      g.strokeStyle=ink;g.lineWidth=5;g.stroke();
      g.strokeStyle=busColor;g.lineWidth=2;g.stroke();
      routeDot(g,a,b,busColor,6);
    }
    if(phase==='ride'){
      routeDot(g,px,py,busColor,14);
      g.fillStyle=ink;g.beginPath();g.roundRect(px-7,py-8,14,15,3);g.fill();
      g.fillStyle=busColor;g.fillRect(px-5,py-5,10,6);
      for(const dx of [-5,3])g.fillRect(px+dx,py+3,2,2);
    }
  }
  const end=routeEnd(route);
  if(end){
    const a=x(end[0]),b=y(end[1]);
    routeDot(g,a,b,'#fff5d8',overview?8:5);
    if(overview)routeDot(g,a,b,ink,3);
  }
  g.restore();
}
function routeEnd({bus,after,path}){
  const leg=after||(!bus&&path);
  return leg?.length>1?leg.at(-1):null;
}
function routeStatus(route){
  if(!route)return '';
  if(route.phase==='pause')return 'Looking around';
  if(route.phase==='signal')return 'Waiting for the walk signal';
  if(route.phase==='wait')return 'Waiting at the bus stop';
  if(route.phase==='ride')return route.bus?.progress===1?'Getting off the bus':route.bus?.progress?'On the bus':'Boarding the bus';
  if(route.phase==='arrive')return 'Leaving the bus stop';
  return route.bus?'Walking to the bus stop':'Walking to your destination';
}
function routeKey(node,route){
  const key=route?(route.bus?'bus':'walk'):'';
  if(node.dataset.route===key)return;
  node.dataset.route=key;
  node.replaceChildren();
  if(!route)return;
  for(const name of (route.bus?['Walk','Bus']:['Walk'])){
    const part=document.createElement('span');
    part.textContent=name;node.append(part);
  }
}

function tripView(route,canvas){
  const points=[...route.path,...(route.after||[])];
  if(route.bus)points.push(route.bus.from,route.bus.to,...(route.bus.roads||[]));
  const [ox,oy]=route.origin||[0,0];
  const xs=points.map(p=>p[0]+ox),ys=points.map(p=>p[1]+oy);
  const left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...ys),bottom=Math.max(...ys);
  const ratio=canvas.clientWidth/Math.max(1,canvas.clientHeight);
  if(left< -60.5||right>61.5||top< -100||bottom>119){
    // Keep a single frame through the transfer, even after the game
    // switches from a nine-block local chart to the central town chart.
    const height=Math.max(32,bottom-top+22,(right-left+25)/Math.max(.8,ratio));
    const width=Math.max(right-left+25,Math.min(height*ratio,Math.max(130,right-left+50)));
    return {all:true,outer:true,width,height,left:(left+right-width)/2,top:(top+bottom-height)/2};
  }
  const height=Math.min(220,Math.max(28,bottom-top+16,(right-left+19)/Math.max(.8,ratio)));
  const width=Math.min(130,Math.max(40,right-left+19,height*ratio));
  return {all:true,width,height,left:Math.max(-62,Math.min(68-width,(left+right-width)/2)),
    top:Math.max(-101,Math.min(119-height,(top+bottom-height)/2))};
}
function stopName(state,[x,y]){
  return state.layout.floors?.find(f=>f.id==='bus'&&Math.hypot(x-f.x-f.w/2,y-f.y-f.h/2)<2.5)?.name;
}
// Continue the generated neighborhood grid beyond the fixed town.
// Draw only visible blocks and cap work for very distant return rides.
function neighborhoodGrid(g,view){
  const w=30.5,h=18.25;
  const startX=Math.floor((view.left+60.5)/w),startY=Math.floor((view.top+100)/h);
  const cols=Math.ceil(view.width/w)+1,rows=Math.ceil(view.height/h)+1;
  g.fillStyle='#142536';g.fillRect(view.left,view.top,view.width,view.height);
  if(cols*rows>800)return;
  for(let i=startX;i<startX+cols;i++)for(let j=startY;j<startY+rows;j++){
    if(i>=0&&i<4&&j>=0&&j<12)continue;
    const u=-60.5+i*w,v=-100+j*h;
    g.fillStyle='#4c6779';g.fillRect(u+5,v,w-5,h-4.3);
    g.fillStyle='#2e4759';g.fillRect(u+5.42,v+.57,w-5.85,h-5.52);
    g.fillStyle='#b69f74';
    for(let t=1;t<14;t+=2.6)g.fillRect(u+2.4,v+t,.15,1.16);
    for(let t=6;t<30;t+=2.6)g.fillRect(u+t,v+h-2.21,1.18,.15);
  }
}
function tripScene(canvas,state,site,view){
  const g=canvas.getContext('2d'),w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const dpr=Math.min(2,devicePixelRatio||1),route=activeRoute(state);
  const [ox,oy]=route.origin||[0,0];
  const x=a=>xOf(a+ox,view)*w,y=b=>yOf(b+oy,view)*h;
  if(view.outer){
    if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
      canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    }
    const sx=dpr*w/view.width,sy=dpr*h/view.height;
    g.setTransform(sx,0,0,sy,-view.left*sx,-view.top*sy);
    neighborhoodGrid(g,view);
  }
  for(const zone of regions){
    if(zone.top+zone.height<view.top||zone.top>view.top+view.height)continue;
    townScene(canvas,state,site.id,zone,view);
  }
  g.setTransform(dpr,0,0,dpr,0,0);
  g.fillStyle='#06142642';g.fillRect(0,0,w,h);
  routeOverlay(g,route,x,y,true);
  // Give the destination first choice of space, then fit stop names
  // beside their markers without covering the last walk or each other.
  const labels=[],end=routeEnd(route);
  const occupied=[];
  for(const line of [route.path,route.after,route.bus?.roads]){
    if(!line)continue;
    let prev;
    for(const [u,v] of line){
      const a=x(u),b=y(v);
      if(prev){
        const n=Math.min(160,Math.ceil(Math.hypot(a-prev.x,b-prev.y)/8));
        for(let j=1;j<n;j++)occupied.push({x:prev.x+(a-prev.x)*j/n,y:prev.y+(b-prev.y)*j/n});
      }
      prev={x:a,y:b};occupied.push(prev);
    }
  }
  if(route.bus)for(const [u,v] of [route.bus.from,route.bus.to])occupied.push({x:x(u),y:y(v)});
  function label(text,at,away,stop=false){
    if(!text)return;
    const a=x(at[0]),b=y(at[1]);
    g.font=stop?'bold 12px system-ui':'bold 14px system-ui';
    g.textAlign='center';g.textBaseline='middle';
    const span=Math.min(w*.45,g.measureText(text).width+18);
    const left=away&&away[0]>at[0],dx=(left?-1:1)*(span/2+(stop?24:16));
    const centered=Math.max(span/2+7,Math.min(w-span/2-7,a));
    const dy=b<h/2?31:-31;
    for(const [cx,cy] of [[a+dx,b],[a-dx,b],[centered,b+dy],[centered,b-dy]]){
      if(cx-span/2<6||cx+span/2>w-6||cy<17||cy>h-17)continue;
      if(occupied.some(p=>Math.abs(p.x-cx)<span/2+12&&Math.abs(p.y-cy)<24))continue;
      if(labels.some(p=>Math.abs(p.x-cx)<(p.span+span)/2+5&&Math.abs(p.y-cy)<28))continue;
      labels.push({x:cx,y:cy,span});
      g.fillStyle=ink;g.beginPath();g.roundRect(cx-span/2,cy-12,span,24,7);g.fill();
      g.fillStyle=stop?busColor:'#fff4d5';g.fillText(text,cx,cy,span-12);
      break;
    }
  }
  if(end)label(route.via||site.name,end,(route.after||route.path)[0]);
  if(route.bus){
    const {from,to}=route.bus;
    label(route.bus.toName||stopName(state,to),to,end,true);
    label(route.bus.fromName||stopName(state,from),from,route.path.length>1?route.path[0]:to,true);
  }
  for(const [id,p,color] of [['1',state.player,'#fff1ac'],['2',state.player2,'#d8bbff']]){
    const el=document.getElementById('town-p'+id);
    el.hidden=!p||route.phase==='ride';
    if(el.hidden)continue;
    let a=x(p.x),b=y(p.y);
    if(id==='2'&&Math.hypot(a-x(state.player.x),b-y(state.player.y))<20)a=x(state.player.x)+(a<x(state.player.x)?-20:20);
    el.style.background=color;el.style.left=Math.max(11,Math.min(w-11,a))+'px';
    el.style.top=Math.max(11,Math.min(h-11,b))+'px';
  }
}

function busMarker(g,x,y,r=11){
  g.beginPath();g.arc(x,y,r,0,2*Math.PI);g.fillStyle='#ffd375';g.fill();
  g.strokeStyle='#142537';g.lineWidth=2;g.stroke();
  g.fillStyle='#132337';g.textAlign='center';g.textBaseline='middle';
  g.font='900 '+Math.round(r*1.27)+'px system-ui';g.fillText('B',x,y+.5);
}

function villageScene(canvas,state){
  const g=canvas.getContext('2d'),w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const dpr=Math.min(2,devicePixelRatio||1);
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  }
  g.setTransform(dpr,0,0,dpr,0,0);
  const [bounds,...tiles]=state.layout.floors;
  const sx=w/bounds.w,sy=h/bounds.h,x=u=>(u-bounds.x)*sx,y=v=>(v-bounds.y)*sy;
  const fill=(u,v,a,b,color)=>{g.fillStyle=color;g.fillRect(x(u),y(v),a*sx,b*sy);};
  g.fillStyle='#142536';g.fillRect(0,0,w,h);
  for(const t of tiles){
    const {x:u,y:v,w:a,h:b,color}=t;
    if(t.id==='avenue'){
      fill(u+5,v,a-5,b-4.3,'#4c6779');
      fill(u+5.42,v+.57,a-5.85,b-5.52,'#2e4759');
      for(let i=1;i<14;i+=2.6)fill(u+2.4,v+i,.15,1.16,'#b69f74');
      for(let i=6;i<30;i+=2.6)fill(u+i,v+b-2.21,1.18,.15,'#b69f74');
      for(let i=0;i<6;i++)fill(u+.52+i*.66,v+12.35,.31,1.15,'#a2b5bd');
    }else if(t.id==='building'){
      fill(u,v+.38,a,b,'#152c3e');fill(u,v,a,b,color);
      fill(u+.22,v+.22,a-.44,b-.44,'#203a50aa');
    }else if(t.id==='parcel'){
      fill(u,v,a,b,color);
    }else if(t.id==='center'){
      fill(u,v,a+.05,b+.05,color);
      const district=tiles.filter(p=>p.id==='center'&&p.name===t.name);
      if(t===district.at(-1)){
        const cx=district.reduce((sum,p)=>sum+p.x+a/2,0)/district.length;
        const cy=district.reduce((sum,p)=>sum+p.y+b/2,0)/district.length;
        g.textAlign='center';g.textBaseline='middle';g.font='700 15px system-ui';
        g.fillStyle='#a7e6dc';g.fillText(t.name,x(cx),y(cy),a*sx-26);
      }
    }
  }
  for(const t of tiles)if(t.id==='bus'){
    const px=x(t.x+t.w/2),py=y(t.y+t.h/2);
    // Place names on the road below each shelter, clear of player markers.
    busMarker(g,px,py);
    g.font='700 13px system-ui';
    const span=Math.min(142,sx*16,g.measureText(t.name).width);
    const cx=Math.max(span/2+9,Math.min(w-span/2-9,px)),cy=Math.min(h-12,py+Math.max(24,sy*3.4));
    g.fillStyle='#142536';g.fillRect(cx-span/2-6,cy-10,span+12,20);
    g.fillStyle='#ffeab6';g.fillText(t.name,cx,cy,span);
  }
  routeOverlay(g,activeRoute(state),x,y);
  for(const [id,p,color] of [['2',state.player2,'#d8bbff'],['1',state.player,'#fff1ac']]){
    const el=document.getElementById('town-p'+id);
    el.hidden=!p||activeRoute(state)?.phase==='ride'||x(p.x)<0||y(p.y)<0||x(p.x)>w||y(p.y)>h;
    if(el.hidden)continue;
    el.style.background=color;el.style.left=x(p.x)+'px';el.style.top=y(p.y)+'px';
  }
}

function townScene(canvas, state, selected, region, view=region) {
  const g=canvas.getContext('2d'),plan=state.layout.town;
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if (!w || !h) return;
  const dpr=Math.min(2,devicePixelRatio||1);
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  }
  const ux=w/view.width,uy=h/view.height;
  g.setTransform(dpr*ux,0,0,dpr*uy,-dpr*ux*view.left,-dpr*uy*view.top);
  if(view.all){
    g.save();g.beginPath();
    // Clip each district to its own rows on the continuous trip map.
    const top=region===regions[1]?-5:region.top;
    if(view.outer)g.rect(-60.5,Math.max(-100,top),122,Math.min(119,region.top+region.height)-Math.max(-100,top));
    else g.rect(view.left,top,view.width,region.top+region.height-top);
    g.clip();
  }
  const rect=(x,y,a,b,c)=>{g.fillStyle=c;g.fillRect(x,y,a,b);};
  const dot=(x,y,r,c)=>{g.fillStyle=c;g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill();};
  const stroke=(x,y,u,v,c,t)=>{g.strokeStyle=c;g.lineWidth=t;g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.stroke();};
  rect(view.left,region.top,view.width,region.height,'#244453');
  if(region!==regions[1]){
    regionalMap(plan,region,rect,dot,stroke,g);
    if((state.layout.floors||[]).some(t=>t.id==='bus')){
      if(region===regions[0]){
        rect(44,-100,17.5,100,'#386555');
        stroke(52.4,-100,52.4,0,'#baad86',.8);
        for(const v of [-83.9,-65.65,-47,-29.15,-10.9])stroke(v===-47?35:46,v,61.5,v,'#baad86',.8);
      }else{
        rect(-60.5,48,31.5,71,'#386555');
        stroke(-47.5,48,-47.5,119,'#baad86',.8);
        for(const v of [62.1,80.35,98.6,116.85])stroke(-60.5,v,-26.3,v,'#baad86',.8);
      }
    }
  }
  else{
    rect(-29,-6,73,54,'#244453');
    if(view!==region){
      for(const road of [7.35,26.35])rect(44,road-2.6,17.5,5.2,'#142536');
      const county=erieRoads[0][2];
      for(let i=1;i<county.length;i++)stroke(...county[i-1],...county[i],'#142536',3.7);
    }
    rect(-29,38,73,10,'#175076');
    for(let j=0;j<4;j++)for(let i=0;i<15;i++){
      const x=-29+i*5+(j%2)*2;
      stroke(x,40+j*2.1,x+1.7,40+j*2.1,'#3583a0',.14);
    }
    const tints={'#555c7c':'#587082','#252b48':'#142536','#245551':'#217259',
      '#206f90':'#186a98','#ad664c':'#a47958','#77617a':'#406073','#71495f':'#5b5168',
      '#366062':'#236562','#945547':'#735453','#27586a':'#267063','#995a47':'#92644f'};
    for(const b of plan.blocks){
      if(!['road','block'].includes(b.id))continue;
      rect(b.x,b.y,b.w,b.h,tints[b.color]||b.color);
      if(b.id==='road'){
        const horiz=b.w>b.h;
        for(let k=0;k<(horiz?b.w:b.h)-1;k+=2.2){
          rect(b.x+(horiz?k:b.w/2),b.y+(horiz?b.h/2:k),horiz?1.16:.12,horiz?.12:1.16,'#f3c977');
        }
      }
    }
    // Mark both axes of every intersection and stripe the pedestrian crossings.
    const ns=plan.blocks.filter(b=>b.id==='road'&&b.h>b.w),ew=plan.blocks.filter(b=>b.id==='road'&&b.w>b.h);
    for(const a of ns)for(const b of ew){
      rect(a.x,b.y,a.w,b.h,'#142536');
      for(let j=0;j<5;j++)for(const side of [-1,1]){
        rect(a.x+.41+.94*j,b.y+2.1+side*3.12,.49,.94,'#a8bec7');
        rect(a.x+2.1+side*3.12,b.y+.41+.94*j,.94,.49,'#a8bec7');
      }
    }
    for(const [x,y] of [[-27,11.5],[-11.4,11.5],[-27,22],[-11.4,22],[-2.5,11.9],[17.5,11.9],[17.5,22],[26.2,22],[42,22],[-11.8,30.5],[26.2,30.5],[42,30.5]]){
      dot(x+.2,y+.35,1.03,'#133544');dot(x,y,.97,'#328c68');dot(x-.18,y-.32,.62,'#60bb78');
    }
  }
  // Shared drives cross district boundaries and must stay visible on
  // top of both the village blocks and the outlying park backgrounds.
  for(const [name,width,points] of erieRoads){
    if(name)continue;
    for(let i=1;i<points.length;i++)stroke(...points[i-1],...points[i],'#243245',width);
  }
  if(view.all&&view.left+view.width>61.5){
    stroke(63.98,-100,63.98,119,'#142536',5);
    for(const y of [-47,7.35])stroke(61.5,y,63.98,y,'#142536',4.3);
  }
  for(const loc of plan.locations){
    if(regionOf(loc.entry.y)!==region)continue;
    const {x,y,w:wide,h:tall,color,id}=loc;
    const a=x+wide/2,b=y+tall/2,active=id===selected;
    if(id==='fields'){
      dot(a,b,11.1,'#ddbc8e');
      for(let i=0;i<4;i++){
        g.save();g.translate(a,b);g.rotate(i*Math.PI/2);
        for(const [r,c] of [[9.31,'#296645'],[4.56,'#e19766']]){
          g.fillStyle=c;g.beginPath();g.moveTo(0,-1.37);
          g.arc(0,-1.37,r,-2.34,-.8);g.fill();
        }
        g.restore();
      }
    }else if(id==='pump'){
      for(const [u,v,r] of [[a-1.55,b+.145,4.176],[a+3.72,b-1.081,2.115]]){
        dot(u,v,r,'#222338');dot(u,v,r-.54,'#ec684d');dot(u,v,r-1,'#31674d');
      }
    }else if(['civic','willowrun','splash','skatepark','energy','meadow'].includes(id)){
      rect(x,y,wide,tall,id==='splash'?'#45b6d1':id==='skatepark'?'#8092a3':id==='meadow'||id==='energy'?'#b07b50':'#4a995f');
      g.strokeStyle='#ffe4c8';g.lineWidth=.121;g.strokeRect(x+.3,y+.3,wide-.6,tall-.6);
    }else if(id==='orchard'){
      dot(a,b,1.77,'#f2c171');
    }else if(id==='orchard'){
      for(let i=0;i<3;i++)for(const dy of [-2.62,2.62]){
        rect(x+.24+i*4.92,b+dy-1,3.73,2.26,'#142839');
        for(let j=0;j<6;j++)rect(x+.27+i*4.92+j*.61,b+dy-1.23,.61,1.84,j%2?'#ffde96':i%2?'#e55765':'#309bb8');
      }
    }else if(id==='wheel'){
      for(let j=0;j<12;j++){
        const dx=a+3.9*Math.cos(j*Math.PI/6),dy=b+.25+3.9*Math.sin(j*Math.PI/6);
        stroke(a,b,dx,dy,'#ffe599',.093);dot(dx,dy,.38,j%2?'#ef82b6':'#7fefff');
      }
    }else if(id==='fountain'){
      dot(a,b,2.37,'#a6d6dd');dot(a,b,2,'#168cac');dot(a,b,.94,'#85f5fa');
    }else if(id==='court'){
      rect(x,y,wide,tall,'#f3bc7e');rect(x+.2,y+.2,wide-.4,tall-.4,'#347783');
      dot(a,b,1.62,'#f3bc7e');dot(a,b,1.48,'#347783');rect(a-.07,y,.14,tall,'#f3bc7e');
    }else if(id==='bridge'||id.endsWith('pier')||id==='fishing'||id==='sunset'){
      for(let j=0;j<tall;j+=.6)rect(x,y+j,wide,.08,'#654033');
    }else if(id==='beacon'){
      rect(a-1.05,b-2.85,2.1,4.4,'#ebe2c4');
      for(const y of [-2.6,-1.32,.04])rect(a-1.05,b+y,2.1,.56,'#eb505f');
      rect(a-1.39,b-3.23,2.78,.6,'#ee4854');dot(a,b-2.54,.54,'#ffe997');
    }else if(id==='clock'){
      rect(a-1.55,b-1.5,3.1,3.4,'#101e33');rect(a-1.36,b-2.72,2.72,4.06,id==='clock'?'#d08c58':'#f37965');
      dot(a,b-1.5,1.13,'#ffe7b4');stroke(a,b-1.5,a+.5,b-1.35,'#142839',.19);stroke(a,b-1.5,a,b-2.27,'#142839',.19);
    }else{
      rect(x,y+.25,wide,tall+.76,'#0f2032');
      if(id==='home'){
        g.fillStyle='#ca594f';g.beginPath();g.moveTo(x,y+.13);g.lineTo(a,y-1.67);g.lineTo(x+wide,y+.13);g.fill();
      }else if(y<0){
        rect(x+.42,y-.53,wide-.84,.7,'#152130');
        rect(x+.66,y-.44,wide-1.32,.23,color);
      }
      rect(x+.18,y,wide-.36,tall,color);
      rect(x+.39,y+.26,wide-.78,tall-.84,'#1c3648');
      for(let k=0;k<5;k++)rect(x+.31+k*(wide-.62)/5,y+tall-.42,(wide-.62)/5,.76,k%2?'#f4e9c8':color);
      for(const offset of [-1.05,1.05])rect(a+offset-.486,y+tall+.39,.961,.43,'#ffc879');
      rect(loc.entry.x-.53,loc.entry.y-.34,1.06,.96,'#15212f');
    }
    if(callouts[id]){
      const [cx,cy]=callouts[id];
      stroke(a,b,cx,cy,'#15212f',.68);stroke(a,b,cx,cy,color,.234);dot(a,b,.581,color);
    }
    if(active){
      g.strokeStyle='#ffdf87';g.lineWidth=.24;
      g.strokeRect(x-.24,y-.39,wide+.48,tall+.94);
    }
  }
  if(view.all){g.restore();return;}
  function marker(x,y,c,label){
    if(regionOf(y)!==region)return;
    const el=document.getElementById('town-p'+label);
    el.hidden=false;el.style.background=c;
    let px=xOf(x,view)*w,py=yOf(y,region)*h;
    const nearby=plan.locations.map(center).find(p=>Math.abs(p.x-x)<3.42&&Math.abs(p.y-y)<2.62);
    if(nearby){
      const edge=nearby.y<2?nearby.y+3.73:nearby.y-3.73;
      stroke(x,y,x,edge,c,.22);
      py=yOf(edge,region)*h;
    }
    el.style.left=Math.max(11,Math.min(w-11,px))+'px';
    el.style.top=Math.max(11,Math.min(h-11,py))+'px';
  }
  for(const id of ['town-p1','town-p2'])document.getElementById(id).hidden=true;
  if(state.area==='street'&&state.layout.floors?.[0]?.id==='village')return;
  if(state.area==='street'){
    g.setTransform(dpr,0,0,dpr,0,0);
    routeOverlay(g,activeRoute(state),a=>xOf(a,view)*w,b=>yOf(b,region)*h);
    for(const stop of state.layout.floors||[]){
      if(stop.id!=='bus'||regionOf(stop.y+stop.h/2)!==region)continue;
      busMarker(g,xOf(stop.x+stop.w/2,view)*w,yOf(stop.y+stop.h/2,region)*h,10);
    }
    g.setTransform(dpr*ux,0,0,dpr*uy,-dpr*ux*view.left,-dpr*uy*region.top);
    if(activeRoute(state)?.phase==='ride')return;
    if(state.player2)marker(state.player2.x,state.player2.y,'#d8bbff','2');
    marker(state.player.x,state.player.y,'#fff1ac','1');
  }else{
    const here=plan.locations.find(o=>o.id===state.location);
    if(here)marker(here.entry.x,here.entry.y+2.37,'#fff1ac','1');
  }
}

async function requestTravel(order){
  const res=await fetch('/api/panel/library/walk',{method:'POST',headers:{'Content-Type':'application/json','X-Arcade-Control':'1'},
    body:JSON.stringify(order),signal:AbortSignal.timeout(4500)});
  const data=await res.json();
  if(!res.ok||!data.ok)throw new Error(data.message||'Trip unavailable.');
  return data;
}

export function createTownMap(){
  const $=id=>document.getElementById(id);
  const pins=$('town-pins'),canvas=$('town-canvas'),walk=$('town-walk'),jump=$('town-jump');
  let selected=null,sites=[],state=null,notice='',busy=false,signature='',painted='';
  const setTabs=districtTabs($('town-chart'),choose);
  let region=regions[1],view=region,manual=false,lastZone='',showLocal=false;
  let following=false,lastTrip=null,frame=null;
  const legend=document.createElement('div');
  legend.className='route-key';$('town-about').after(legend);
  const neighborhood=()=>state?.area==='street'&&state.layout?.floors?.[0]?.id==='village'?state.layout.floors[0]:null;
  function choose(id){
    following=id==='trip';
    manual=!following&&id!=='nearby';
    selected=following?townTrip(state)?.location:manual?id:'arcade';notice='';draw();
  }
  function draw(){
    if(!sites.length)return;
    const nearby=neighborhood();
    const route=activeRoute(state),order=state?.walk,trip=townTrip(state);
    const available=!!(route&&trip&&state.area==='street');
    const tracking=following&&available;
    const wander=tracking&&trip.passive;
    showLocal=!!nearby&&!manual&&(!wander||!route.bus);
    if(tracking)selected=trip.location;
    else if(showLocal)selected='arcade';
    const site=sites.find(o=>o.id===selected)||sites[0];selected=site.id;
    region=regionOf(site.entry.y);
    setTabs(region,sites.some(o=>o.id==='orchard'),!!nearby,showLocal,available,tracking);
    const edge=!nearby&&state?.area==='street'&&region===regionOf(state.player.y)&&
      (state.player.x<region.left||state.player.x>region.left+region.width);
    view=edge?{...region,left:-60.5,width:122}:region;
    const active=state?.active&&state.walkable&&state.layout?.town;
    if(tracking&&!showLocal){
      const key=[trip.id,route.via,!!route.bus,route.after?.length>1,canvas.clientWidth,canvas.clientHeight].join('/');
      // Keep the camera steady while the remaining walk gets shorter.
      if(frame?.key!==key&&(route.path.length>1||route.bus||route.after?.length>1)){
        frame={key,view:tripView(route,canvas)};
      }
      if(frame?.key===key)view=frame.view;
    }
    const traveling=order?.location===site.id&&['pending','walking'].includes(order.status);
    const here=state?.location===site.id;
    for(const [index,pin] of Array.from(pins.children).entries()){
      pin.hidden=showLocal||view.all||pin.dataset.zone!==region.id;
      if(!pin.hidden){
        const s=sites[index];
        pin.style.left=(xOf(callouts[s.id]?.[0]??center(s).x,view)*100)+'%';
      }
      pin.setAttribute('aria-pressed',String(pin.dataset.site===site.id));
    }
    $('town-title').textContent=showLocal&&!tracking?nearby.name:site.name;
    $('town-district').textContent=showLocal&&!tracking?'Arcade Village':site.district;
    $('town-about').textContent=showLocal?'Look for gold B stops. Press SELECT at a shelter to ride to Old Town, Community Park or the main arcade.':site.description;
    routeKey(legend,tracking?route:null);
    if(tracking){
      const bus=route.bus;
      const stops=bus?[bus.fromName||stopName(state,bus.from),bus.toName||stopName(state,bus.to)].filter(Boolean).join(' → '):'';
      $('town-about').textContent=wander?['Wander',stops||route.via].filter(Boolean).join(' · '):stops;
    }
    $('town-detail').style.setProperty('--site',showLocal?'#ffd375':site.color);
    $('town-status').textContent= !active?'Waiting for the arcade…':notice||
      (wander?(route.phase==='walk'&&!route.bus?'Walking to '+(route.via||site.name):routeStatus(route)):
      traveling?(routeStatus(route)||'Planning the route…'):
      order?.location===site.id&&order.status==='failed'?'Route unavailable. Try Jump to.':
      order?.location===site.id&&order.status==='cancelled'?'Walk stopped.':
      showLocal?'Return to the main arcade':here?'You’re here.':state.area==='street'?'Select a route for Player 1.':'Travel from '+(sites.find(s=>s.id===state.location)?.name||'your location')+'.');
    walk.querySelector('span').textContent=traveling?'Stop walking':showLocal&&!tracking?'Walk to arcade':'Walk to';
    if(jump.lastChild?.nodeType===3)jump.lastChild.nodeValue=showLocal&&!tracking?'Jump to arcade':'Jump to';
    walk.disabled=jump.disabled=!!busy||!active;
    const key=JSON.stringify([showLocal,nearby?.name,view,route,state?.layout?.floors,selected,state?.area,state?.location,state?.player,state?.player2,canvas.clientWidth,canvas.clientHeight,signature]);
    if(!active&&painted){
      canvas.width=canvas.width;
      $('town-p1').hidden=$('town-p2').hidden=true;
      painted='';
    }else if(active&&key!==painted){
      if(showLocal)villageScene(canvas,state);
      else if(view.all)tripScene(canvas,state,site,view);
      else townScene(canvas,state,selected,region,view);
      painted=key;
    }
  }
  function update(next){
    // A fresh idle session resumes following. Tapping a district during
    // that session keeps browsing until the user chooses Route again.
    if(next?.tour&&!state?.tour){manual=false;lastTrip=null;}
    state=next;
    const plan=next?.layout?.town;
    if(plan?.locations?.length){
      sites=plan.locations;
      const key=JSON.stringify(plan);
      if(signature!==key){
        signature=key;pins.replaceChildren();
        for(const site of sites){
          const pin=document.createElement('button'),pos=center(site);
          pin.type='button';pin.dataset.site=site.id;pin.textContent=shortLabels[site.id]||site.name;
          pin.setAttribute('aria-label',site.name);pin.title=site.name;
          const zone=regionOf(site.entry.y);
          if(callouts[site.id])[pos.x,pos.y]=callouts[site.id];
          pin.dataset.zone=zone.id;
          pin.style.left=(xOf(pos.x,zone)*100)+'%';pin.style.top=(yOf(pos.y,zone)*100)+'%';
          pin.style.setProperty('--site',site.color);pin.onclick=()=>choose(site.id);pins.append(pin);
        }
        selected=next.location||'arcade';
      }
      // In attract mode, follow P1 into the next district instead of
      // leaving the marker outside the map's selected district.
      const nearby=neighborhood();
      const zone=nearby?'nearby':next.area==='street'?regionOf(next.player.y).id:'';
      const atStop=next.area==='street'&&next.layout.floors?.some(t=>t.id==='bus'&&
        Math.hypot(next.player.x-t.x-t.w/2,next.player.y-t.y-t.h/2)<2.4);
      const trip=townTrip(next);
      if(trip?.id!==lastTrip){
        if(trip&&(!trip.passive||!manual)){following=true;selected=trip.location;manual=false;notice='';}
        else following=false;
        lastTrip=trip?.id;frame=null;
      }
      if(!next.tour&&!trip&&zone!==lastZone&&(nearby||lastZone==='nearby'||atStop)){
        manual=false;
        // A ride can switch districts even when no kiosk order is active.
        if(zone&&!nearby&&!next.tour)selected=regions.find(r=>r.id===zone).first;
      }
      lastZone=zone;
      if(next.tour&&!trip&&!nearby&&!manual){
        const here=sites.find(site=>site.id===next.location);
        const zone=next.area==='street'?regionOf(next.player.y):here&&regionOf(here.entry.y);
        const local=id=>sites.find(site=>site.id===id&&regionOf(site.entry.y)===zone);
        const focus=local(next.tour.location)||local(next.location)||local(selected)||
          sites.find(site=>regionOf(site.entry.y)===zone);
        if(focus)selected=focus.id;
      }
    }
    draw();
  }
  function cycle(amount){
    if(!sites.length)return;
    choose(sites[(sites.findIndex(o=>o.id===selected)+sites.length+amount)%sites.length].id);
  }
  $('town-prev').onclick=()=>cycle(-1);$('town-next').onclick=()=>cycle(1);
  canvas.onclick=e=>{
    if(showLocal||view.all)return;
    const bounds=canvas.getBoundingClientRect(),x=(e.clientX-bounds.left)*view.width/bounds.width+view.left,y=(e.clientY-bounds.top)*region.height/bounds.height+region.top;
    const hit=sites.find(o=>regionOf(o.entry.y)===region&&x>=o.x&&x<=o.x+o.w&&y>=o.y&&y<=o.y+o.h);
    if(hit)choose(hit.id);
  };
  async function travel(mode){
    if(busy||!selected||!state?.active||!state.walkable)return;
    const current=state.walk,id=selected;
    const stop=mode==='walk'&&current?.location===id&&['pending','walking'].includes(current.status);
    busy=true;notice='';draw();
    try{
      const data=await requestTravel(stop?{cancel:current.id}:{location:id,mode});
      if(state)state={...state,walk:data.walk||null};
    }catch(err){if(id===selected)notice=err.name==='Error'?err.message:'Check the arcade connection.';}
    finally{busy=false;draw();}
  }
  walk.onclick=()=>travel('walk');jump.onclick=()=>travel('jump');
  new ResizeObserver(()=>{painted='';if(!$('town').hidden)draw();}).observe(canvas);
  return {update};
}

// Fit the same top-down room footprints used by the walking simulation.
// Keep the full footprint touchable, including gaps between cabinets.
function floorScene(canvas,pins,plan,selected,state){
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const g=canvas.getContext('2d'),dpr=Math.min(2,devicePixelRatio||1);
  canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  g.scale(dpr,dpr);
  const {rooms,fixtures,stairs}=plan,home=plan.building==='home',main=plan.code==='1F';
  const wing=rooms.find(r=>r.id.endsWith(':stairs'));
  const left=Math.min(...rooms.map(r=>r.x)),top=Math.min(...rooms.map(r=>r.y));
  const right=Math.max(...rooms.map(r=>r.x+r.w)),bottom=Math.max(...rooms.map(r=>r.y+r.h));
  const scale=Math.min((w-(home?28:128))/(right-left),(h-(home&&!wing?62:24))/(bottom-top));
  const x=v=>w/2+(v-(right+left)/2)*scale,y=v=>h/2+(v-(top+bottom)/2)*scale;
  const rect=(r,fill,line,width=1)=>{
    const a=x(r.x),b=y(r.y),c=r.w*scale,d=r.h*scale;
    if(fill){g.fillStyle=fill;g.fillRect(a,b,c,d);}
    if(line){g.strokeStyle=line;g.lineWidth=width;g.strokeRect(a,b,c,d);}
  };
  const line=(u,v,a,b,color,t=1.3)=>{
    g.beginPath();g.strokeStyle=color;g.lineWidth=t;g.moveTo(u,v);g.lineTo(a,b);g.stroke();
  };
  const tag=(text,u,v,color)=>{
    g.font='bold '+Math.max(11,Math.min(16,w/42))+'px sans-serif';
    g.textAlign='center';g.textBaseline='middle';g.fillStyle=color;g.fillText(text,u,v);
  };
  for(const r of rooms){
    const active=r.id===selected;
    rect(r,'#1a2639');
    rect(r,r.color+(active?'2e':'16'),r.color+(active?'ff':'99'),active?2.8:1.5);
  }
  for(const r of fixtures){
    const u=x(r.x),v=y(r.y),a=r.w*scale,b=r.h*scale;
    if(r.kind==='door'||r.kind==='exit'){
      if(a>b)line(u,v+b/2,u+a,v+b/2,'#152d3d',5);
      else line(u+a/2,v,u+a/2,v+b,'#152d3d',5);
      if(r.kind==='exit')tag('EXIT',u+a/2,v+b/2+(home?12:10),'#c3deef');
    }else if(r.kind==='corridor'){
      rect(r,'#314f60');
      if(wing){
        if(home){
          line(u+1,v,u+a-1,v,'#314f60',4);
          line(u+a,y(wing.y+wing.h/2)-a/2+1,u+a,y(wing.y+wing.h/2)+a/2-1,'#314f60',4);
          line(u,v,u,v+b,'#76b1b2');line(u,v+b,u+a,v+b,'#76b1b2');
          line(u+a,v,u+a,v+b-a,'#76b1b2');
        }else{
          for(const edge of [u,u+a])line(edge,v+1,edge,v+b-1,'#314f60',4);
          for(const edge of [v,v+b])line(u,edge,u+a,edge,'#76b1b2');
        }
      }
    }
    else if(r.kind==='furniture')rect(r,'#09182899','#8aa7be7a');
    else{
      // Keep a simple, high-contrast screen at small scales. Add the deck
      // and paired controls only where the plan has enough room for them.
      const tv=r.kind==='tv';
      g.fillStyle='#0b1626';g.fillRect(u+.6,v+.6,a-1.2,b-1.2);
      g.fillStyle=tv?'#84dce2':'#9fdddf';
      g.fillRect(u+a*.16,v+b*.19,a*.68,b*(tv ? .45 : .28));
      if(tv)g.fillRect(u+a*.33,v+b*.75,a*.34,b*.09);
      else if(Math.min(a,b)>10){
        g.fillStyle='#38516a';g.fillRect(u+a*.12,v+b*.59,a*.76,b*.26);
        g.fillStyle='#ffd585';g.fillRect(u+a*.23,v+b*.65,a*.13,b*.13);
        g.fillStyle='#cbadff';g.fillRect(u+a*.63,v+b*.65,a*.13,b*.13);
      }
    }
  }
  for(const [i,d] of stairs.entries()){
    const u=x(d.x+d.w/2),v=y(d.y+d.h/2),c=d.up?'#6ff8d3':'#ff94ca';
    rect(d,'#0b1726',c);
    for(let j=1;j<d.steps;j++){
      const b=y(d.y+d.h*j/d.steps);
      line(x(d.x)+2,b,x(d.x+d.w)-2,b,c);
    }
    // Label the actual destination, independently of which end touches the landing.
    const text=(d.up?'↑ ':'↓ ')+d.code;
    if(home&&!wing){
      const a=u+(stairs.length>1?(i?1:-1)*9:0),b=y(main?top:bottom)+(main?-15:15);
      line(u,y(main?d.y:d.y+d.h),a,b+(main?9:-9),c);
      tag(text,a,b,c);
    }else{
      const hall=wing||rooms[0],a=Math.min(w-27,x(hall.x+hall.w)+39);
      const b=v+(stairs.length>1?(i?14:-14):0);
      const edge=v+(stairs.length>1?(i?1:-1)*(d.h*scale/2+3):0);
      if(stairs.length>1)line(u,v+(i?1:-1)*d.h*scale/2,u,edge,c);
      line(stairs.length>1?u:x(d.x+d.w),edge,a-21,b,c);tag(text,a,b,c);
    }
  }
  const players=state?.active&&state.area===plan.area?[state.player,state.player2]:[];
  const route=players.length&&activeRoute(state);
  if(route)routeOverlay(g,route,x,y);
  for(const [i,pin] of [...pins.children].entries()){
    const r=rooms[i],width=r.w*scale,height=r.h*scale;
    Object.assign(pin.style,{left:x(r.x)+'px',top:y(r.y)+'px',width:width+'px',height:height+'px'});
    pin.setAttribute('aria-pressed',String(r.id===selected));
    const label=pin.firstChild;
    label.hidden=width<46||height<32;
    const center=x(r.x+r.w/2);
    let pos=i===0?(main ? .73 : .28):home ? .5 : .65;
    // The two arcade wings have empty space on their outside edges. Use
    // that space for tap targets so every cabinet remains visible.
    const west=r.x<0,edge=x(west?r.x:r.x+r.w),margin=west?edge:w-edge;
    const landing=r===wing;
    const outside=!landing&&!home&&i>0&&rooms.length<=(wing?4:3)&&margin>=96;
    label.className=outside?(west?'label-west':'label-east'):'';
    label.style.maxWidth=outside?(margin-24)+'px':'';
    if(landing){
      pos=main ? .78 : .22;
    }else if(outside){
      pos=.5;
      line(edge,y(r.y+r.h/2),edge+(west?-16:16),y(r.y+r.h/2),r.color);
    }else if(i&&players.some(p=>p&&Math.abs(x(p.x)-center)<width/2+6&&Math.abs(y(p.y)-y(r.y)-height*pos)<22)){
      pos=home ? .345 : .29;
    }
    if(route&&!outside&&!landing&&height>55){
      // Keep the room name off the dotted path through the concourse.
      const clear=t=>!route.path.some(([a,b],j)=>{
        const [u,v]=route.path[j-1]||[a,b];
        const f=b===v ? .5 : Math.max(0,Math.min(1,(r.y+r.h*t-v)/(b-v)));
        return Math.abs(x(u+f*(a-u))-center)<Math.min(65,width/2)&&Math.abs((v+f*(b-v)-r.y)*scale-height*t)<17;
      });
      pos=[pos,.74,.25,.5].find(clear)??pos;
    }
    label.style.top=(pos*100)+'%';
  }
  for(const [i,id] of ['floor-p1','floor-p2'].entries()){
    const el=document.getElementById(id),p=players[i];el.hidden=!p;
    if(!p)continue;
    let a=x(p.x),b=y(p.y);
    if(i){
      const dx=a-x(players[0].x),dy=b-y(players[0].y),distance=Math.hypot(dx,dy);
      if(distance<19){
        const theta=Math.atan2(dy,dx);
        a=x(players[0].x)+19*Math.cos(theta);b=y(players[0].y)+19*Math.sin(theta);
      }
    }
    el.style.left=a+'px';el.style.top=b+'px';
  }
}


function wanderFloorStatus(plan,route){
  const end=routeEnd(route);
  if(end){
    const [x,y]=end;
    const at=r=>x>=r.x&&x<=r.x+r.w&&y>=r.y&&y<=r.y+r.h;
    const stairs=plan.stairs.find(at);
    if(stairs)return 'Wander · Stairs to '+stairs.code;
    const room=plan.rooms.find(at);
    if(room)return 'Wander · '+room.name;
  }
  return 'Wander · '+plan.code;
}
export function createFloorMap(){
  const $=id=>document.getElementById(id);
  const canvas=$('plan-canvas'),pins=$('floor-rooms'),walk=$('floor-walk'),jump=$('floor-jump');
  const buildings=[...document.querySelectorAll('#floor-tabs [data-building]')];
  const floors=[...document.querySelectorAll('#floor-tabs [data-floor]')];
  let state,plans=[],area,selected,browsing=false,busy=false,notice='',signature='',painted='';
  let followRoom=false,lastOrder=null;
  const targetPlan=()=>plans.find(f=>f.area===area);
  const current=()=>(followRoom&&activeRoute(state)&&plans.find(f=>f.area===state.area))||targetPlan();
  const findRoom=id=>plans.find(f=>f.rooms.some(r=>r.id===id));
  function pick(plan,id){
    area=plan.area;
    selected=plan.rooms.find(r=>r.id===id)?.id||plan.rooms[0].id;
    notice='';
  }
  function choose(plan,id){
    if(!plan)return;
    followRoom=false;browsing=true;pick(plan,id||state?.roomId);draw();
  }
  function cycle(delta){
    const f=current(),idx=f.rooms.findIndex(r=>r.id===selected);
    choose(f,f.rooms[(idx+delta+f.rooms.length)%f.rooms.length].id);
  }
  function draw(){
    const plan=current();if(!plan)return;
    // Follow the visitors through the stair halls while the side panel
    // and Stop walking control stay bound to the requested room.
    const target=targetPlan(),room=target.rooms.find(r=>r.id===selected);
    const active=!!(state?.active&&state.walkable&&state.layout?.plans?.length);
    const here=state?.roomId===selected,order=state?.walk;
    const status=order?.roomId===selected?order.status:null,traveling=['pending','walking'].includes(status);
    const live=plans.find(f=>f.area===state?.area);
    const key=JSON.stringify(plan);
    if(signature!==key){
      signature=key;pins.replaceChildren();
      for(const r of plan.rooms){
        const pin=document.createElement('button'),label=document.createElement('span');
        pin.type='button';pin.dataset.room=r.id;pin.setAttribute('aria-label',r.name);
        pin.style.setProperty('--site',r.color);label.textContent=r.name;pin.append(label);
        pin.onclick=()=>choose(current(),r.id);pins.append(pin);
      }
    }
    for(const b of buildings){
      b.setAttribute('aria-pressed',String(plan.building===b.dataset.building));
      b.hidden=!plans.some(f=>f.building===b.dataset.building);
    }
    for(const b of floors){
      b.setAttribute('aria-pressed',String(plan.code===b.dataset.floor));
      b.hidden=!plans.some(f=>f.building===plan.building&&f.code===b.dataset.floor);
    }
    const icon = room.id.endsWith(':stairs') ? 'stairs' : target.building==='home' ? 'tv' : 'cab';
    if ($('room-icon').getAttribute('href')!=='#tp-'+icon) $('room-icon').setAttribute('href','#tp-'+icon);
    $('floor-index').textContent='Room '+(target.rooms.indexOf(room)+1)+' / '+target.rooms.length;
    $('floor-level').textContent=(target.building==='home'?'Console house':'Arcade')+' · '+target.code;
    $('floor-title').textContent=room.name;
    $('floor-detail').style.setProperty('--site',room.color);
    $('floor-count').textContent=room.count==null?'':room.count+(target.building==='home'?' console':' cabinet')+(room.count===1?'':'s');
    $('floor-about').textContent=room.detail;
    const origin=live?live.code+' · '+(live.rooms.find(r=>r.id===state.roomId)?.name||live.name):state?.room;
    $('floor-status').textContent=!active?'Waiting for the arcade…':notice||
      (traveling?'Walking from '+(origin||'town')+'…':
       !browsing&&state.tour&&state.tourRoute&&live===plan?wanderFloorStatus(plan,state.tourRoute):
       status==='failed'?'Route unavailable. Try Jump to.':status==='cancelled'?'Walk stopped.':
       here?'You’re here.':origin?'P1 · '+origin:'Choose a room for Player 1.');
    $('floor-find').disabled=!active||!live;
    walk.querySelector('span').textContent=traveling?'Stop walking':'Walk to';
    walk.disabled=jump.disabled=busy||!active;
    const frame=JSON.stringify([signature,selected,state?.active,state?.area,state?.player,state?.player2,activeRoute(state),canvas.clientWidth,canvas.clientHeight]);
    if(frame!==painted){floorScene(canvas,pins,plan,selected,state);painted=frame;}
  }
  function update(next){
    state=next;
    if(next?.layout?.plans?.length){
      plans=next.layout.plans;
      const trip=next.walk?.roomId&&next.walk.mode==='walk'&&['pending','walking'].includes(next.walk.status)?next.walk:null;
      if(lastOrder!==trip?.id){
        lastOrder=trip?.id;followRoom=!!trip;
      }
      if(followRoom&&findRoom(trip.roomId)){
        pick(findRoom(trip.roomId),trip.roomId);
      }else if(!browsing||!findRoom(selected)){
        const plan=plans.find(f=>f.area===next.area)||plans[0];
        pick(plan,next.roomId);
      }
    }
    draw();
  }
  async function travel(mode){
    if(busy||!selected||!state?.active||!state.walkable)return;
    const id=selected,order=state.walk;
    const stop=mode==='walk'&&order?.roomId===id&&['pending','walking'].includes(order.status);
    busy=true;browsing=true;notice='';draw();
    try{
      const data=await requestTravel(stop?{cancel:order.id}:{roomId:id,mode});
      if(state)state={...state,walk:data.walk||null};
      if(stop&&selected===id)notice='Walk stopped.';
    }catch(err){if(id===selected)notice=err.name==='Error'?err.message:'Check the arcade connection.';}
    finally{busy=false;draw();}
  }
  for(const b of buildings)b.onclick=()=>choose(plans.find(f=>f.building===b.dataset.building&&f.code===current().code)
    ||plans.find(f=>f.building===b.dataset.building));
  for(const b of floors)b.onclick=()=>choose(plans.find(f=>f.building===current().building&&f.code===b.dataset.floor));
  $('floor-prev').onclick=()=>cycle(-1);$('floor-next').onclick=()=>cycle(1);
  $('floor-find').onclick=()=>{browsing=false;lastOrder=null;update(state);};
  walk.onclick=()=>travel('walk');jump.onclick=()=>travel('jump');
  new ResizeObserver(()=>{painted='';if(!$('floor').hidden)draw();}).observe(canvas);
  return {update,get browsing(){return browsing;},follow(){browsing=false;},open(next){
    browsing=true;lastOrder=null;
    const target=next?.walk?.roomId||next?.roomId,all=next?.layout?.plans;
    if(all?.length)pick(all.find(f=>f.rooms.some(r=>r.id===target))||all[0],target);
  }};
}
