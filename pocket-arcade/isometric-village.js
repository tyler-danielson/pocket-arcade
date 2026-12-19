/* Arcade Village. Each block can be rebuilt from its address alone. */
(function(root){
  'use strict';
  // Four columns by twelve rows exactly enclose the original Harbor map.
  // The road along the west and south edges continues through every block.
  const X=-60.5,Y=-100,W=30.5,H=18.25,ROAD=16.1,LIMIT=96;
  const column=x=>Math.floor((x-X)/W),row=y=>Math.floor((y-Y)/H);
  const outside=(i,j)=>i<0||i>=4||j<0||j>=12;
  const colors=['#67ebd3','#ffd175','#ff94af','#9bbaff','#b8e78a','#e8a7ff'];
  const names=['Aspen','Pine','Cherry','Juniper','Sunset','Cottonwood','Meadow','Clover',
    'Silver','Maple','Willow','Moon','Golden','Linden','Spruce','Bluebird','Elm','Marigold'];
  const suffix=['Terrace','Market','Gardens','Plaza','Commons','Green'];
  const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  function random(i,j){
    let n=(Math.imul(i,0x632be5ab)^Math.imul(j,0x85157af5)^0x456e6964)>>>0;
    return ()=>{
      n=(n+0x6d2b79f5)>>>0;
      let v=Math.imul(n^(n>>>15),1|n);
      v^=v+Math.imul(v^(v>>>7),61|v);
      return ((v^(v>>>14))>>>0)/4294967296;
    };
  }
  function stop(id,name,x,y,route='village'){
    return {key:'bus',id,name,x,y,w:2.88,h:.92,height:3.15,route,landing:{x:x+1.24,y:y-1.42}};
  }
  const center=stop('center','Maple Street',3.38,4.12);
  const north=stop('north','Orchard Street',0,-56,'north');
  const south=stop('south','Ballfields',-5.25,72,'south');
  const stops=[center,north,south,stop('west','County Line',-41,8),stop('pier','Boardwalk',15,37),
    stop('east','East Market',51,4.12),stop('square','Clock Square',10,24.93),
    stop('creek','Creek Crossing',49,-49.52),stop('grove','West Grove',-44,78.17)];
  const busRect=s=>({id:'bus',name:s.name,x:s.x-s.w/2,y:s.y-s.h/2,w:s.w,h:s.h,color:'#ffd375'});
  // Split the street centerlines at intersections and at the boarding
  // bays. Search only for the chosen ride, never for every candidate stop.
  function roadPath(lines,from,to){
    const segments=[],nodes=new Map();
    function vertex(x,y){
      const key=Math.round(x*1e5)+','+Math.round(y*1e5);
      if(!nodes.has(key))nodes.set(key,{x,y,edges:[],cost:Infinity});
      return nodes.get(key);
    }
    function split(s,t){
      const p=vertex(s.x+t*s.dx,s.y+t*s.dy);
      s.cuts.set(p,t);
      return p;
    }
    for(const points of lines)for(let i=1;i<points.length;i++){
      const [x,y]=points[i-1],dx=points[i][0]-x,dy=points[i][1]-y;
      if(!dx&&!dy)continue;
      const s={x,y,dx,dy,cuts:new Map()};
      split(s,0);split(s,1);
      for(const b of segments){
        const det=dx*b.dy-dy*b.dx;
        if(Math.abs(det)<1e-8)continue;
        const u=b.x-x,v=b.y-y;
        const t=(u*b.dy-v*b.dx)/det,r=(u*dy-v*dx)/det;
        if(t< -1e-8||t>1+1e-8||r< -1e-8||r>1+1e-8)continue;
        split(s,t);split(b,r);
      }
      segments.push(s);
    }
    function curb(p){
      let best,gap=Infinity,at;
      for(const s of segments){
        const u=p.x-s.x,v=p.y-s.y;
        const t=Math.max(0,Math.min(1,(u*s.dx+v*s.dy)/(s.dx*s.dx+s.dy*s.dy)));
        const d=Math.hypot(u-t*s.dx,v-t*s.dy);
        if(d<gap){gap=d;best=s;at=t;}
      }
      return split(best,at);
    }
    const start=curb(from),goal=curb(to);
    for(const s of segments){
      const row=[...s.cuts.keys()].sort((a,b)=>s.cuts.get(a)-s.cuts.get(b));
      for(let i=1;i<row.length;i++){
        row[i].edges.push(row[i-1]);row[i-1].edges.push(row[i]);
      }
    }
    const open=new Set([start]);
    start.cost=0;
    while(open.size){
      let p;
      for(const n of open)if(!p||n.cost<p.cost)p=n;
      if(p===goal){
        const path=[];
        for(;p;p=p.prev)path.push({x:p.x,y:p.y});
        return path.reverse();
      }
      open.delete(p);
      for(const q of p.edges){
        const cost=p.cost+distance(p,q);
        if(cost>=q.cost)continue;
        q.cost=cost;q.prev=p;open.add(q);
      }
    }
    return [];
  }
  // The edge avenue connects the creek shelter to the two village
  // streets. Extend only the necessary grid lines for an outlying stop,
  // even when it is thousands of blocks away.
  function shuttlePath(roads,from,to){
    const east=X+4*W+2.48,west=X-W+2.48;
    const avenue=j=>Y+j*H+ROAD;
    const lines=[...roads,[[61.5,-47],[east,-47],[east,avenue(5)],[61.5,avenue(5)]]];
    const i=column(from.x),j=row(from.y);
    if(outside(i,j)){
      const side=i<0?west:east;
      const y=avenue(j),join=i<0?avenue(9):avenue(5);
      lines.push([[from.x,y],[side,y]],[[side,y],[side,join]]);
      if(i<0)lines.push([[west,join],[-45,join]]);
    }
    return roadPath(lines,from,to);
  }
  function create(sizes,roads=[]){
    const cache=new Map();
    function generate(i,j){
      const rng=random(i,j),pick=a=>a[Math.floor(rng()*a.length)];
      const x=X+i*W,y=Y+j*H,kind=Math.floor(rng()*suffix.length),color=colors[kind];
      const name=pick(names)+' '+suffix[kind];
      const props=[],lots=[];
      function put(key,u,v,scale=1){
        const [w,h,height,span=w+h]=sizes[key];
        props.push({key,x:x+u,y:y+v,w:w*scale,h:h*scale,height:height*scale,span:span*scale,scale});
      }
      const tree=()=>pick(['sakura','maple','linden','evergreen']);
      // Three mixed-use parcels. Leave a continuous cross street, sidewalk
      // and an open passage between parcels, independent of their contents.
      for(let k=0;k<3;k++){
        const cx=9.6+k*8.12;
        const style=k===1||rng()<.48?kind:Math.floor(rng()*suffix.length);
        const lot={style,x:x+cx,y:y+5.9,tint:colors[style],detail:rng()};
        lots.push(lot);
        switch(style){
          case 0:
            put(pick(['aspenhome','sagehome','porchhome']),cx,4.62,.91+rng()*.14);
            put(tree(),cx-2.92,5.28,.78);
            put(pick(['mailbox','planter','topiary']),cx+2.13,8.25,.86);
            break;
          case 1:
            put(pick(['soda','fruit','icecream']),cx,4.31);
            put(pick(['news','bike','blooms','bookcart']),cx-1.86,8.55,.88);
            put('lantern',cx+2.76,5.16,.82);
            break;
          case 2:
            put(tree(),cx-2.12,3.56);put(tree(),cx+2.15,3.85,.85);
            put(pick(['picnic','rosebench','reading']),cx,7.47,.86);
            break;
          case 3:
            put(pick(['fountain','cottage','monarch']),cx,5.06,.86);
            put('planter',cx-1.94,9.05);put('planter',cx+1.94,9.05);
            break;
          case 4:
            put(pick(['slide','train','shelter','windplay']),cx,4.68);
            put(pick(['scooter','ballrack','rocket']),cx+1.9,8.55,.86);
            put('evergreen',cx-2.87,8.26);
            break;
          case 5:
            put(pick(['funbox','transitions','goal']),cx,4.06,.9);
            put(pick(['bleacher','looprack','bike']),cx-1.57,8.4);
            break;
        }
      }
      // Shelter positions vary. Every pair of adjacent blocks has a stop.
      const bay=Math.floor(rng()*3);
      const bus=(i+j)%2===0?stop('block/'+i+'/'+j,name,x+9.6+8.12*bay,y+12.48):null;
      for(let k=0;k<3;k++){
        const u=9.6+k*8.12;
        if(k!==bay||!bus){
          if(rng()<.42)put(pick(['rosebench','bike','planter','scooter']),u,12.38);
          else if(rng()<.64)put(pick(['pickup','coupe','taxi','wagon','cabrio']),u,14.97,.84);
        }
      }
      put('streetlight',5.96,12.48);
      put(pick(['hydrant','streetname','binbox']),29.03,12.47);
      const obstacles=bus?[...props,bus]:props;
      // Keep passing pedestrians on the continuous sidewalk behind the bays.
      const stroll=rng()<.8?{path:[x+6,y+10.62,x+29,y+10.62],index:Math.floor(rng()*96)}:null;
      return {i,j,x,y,name,color,kind,lots,props,bus,obstacles,stroll};
    }
    function block(i,j){
      if(!outside(i,j))return null;
      const id=i+','+j;
      let b=cache.get(id);
      if(!b){
        b=generate(i,j);
        if(cache.size>=LIMIT)cache.delete(cache.keys().next().value);
        cache.set(id,b);
      }
      return b;
    }
    function at(x,y){return block(column(x),row(y));}
    function around(x,y,rx,ry,visit){
      const lastI=column(x+rx),lastJ=row(y+ry);
      for(let j=row(y-ry);j<=lastJ;j++)for(let i=column(x-rx);i<=lastI;i++){
        const b=block(i,j);
        if(b)visit(b);
      }
    }
    function closest(p){
      let best=center,d=distance(p,center);
      const check=s=>{const gap=distance(p,s);if(gap<d){best=s;d=gap;}};
      for(const s of stops)check(s);
      if(at(p.x,p.y))around(p.x,p.y,W,H,b=>{if(b.bus)check(b.bus);});
      return best;
    }
    function nearby(p){
      const s=closest(p);
      return distance(p,s)<2.38?s:null;
    }
    function explore(from){
      // A short ride from the entrance gives a first look at a new block.
      // Hopping again always travels to another stop.
      const i=Math.max(4,column(from.x)+2);
      const j=5+(i%2?0:1);
      return block(i,j).bus;
    }
    function routes(from,back,exploring=true){
      const list=[];
      function add(to,title,subtitle,code,color){
        if(from.id!==to.id)list.push({to,title,subtitle,code,color});
      }
      add(north,'Old Town','Orchard Street','#01','#ffb18f');
      add(south,'Community Park','Ballfields','#02','#a7ea96');
      add(center,'Arcade Village','Maple Street · Main arcade','#03','#6de6dc');
      if(from.route!=='village'&&back&&back.id!==center.id)
        add(back,'Return to '+back.name,'Arcade Village · Previous stop','↩','#ffd375');
      else if(exploring&&from.route==='village')
        add(explore(from),'Explore the village','Ride to a new neighborhood','+','#ffd375');
      return list;
    }
    function rideLegs(stop,route,point){
      let path;
      return [
        {point,shelter:stop.id,to:route.to.id,name:stop.name,title:route.title,pause:3},
        {point:route.to.landing,arrival:true,name:route.to.name,title:route.title,pause:1.6,
          pickup:point,fromName:stop.name,roadPath:()=>path??=shuttlePath(roads,stop,route.to)}
      ];
    }
    // Only offer scheduled routes. The open-ended exploration ride cannot
    // guarantee a stop near the selected building.
    function kioskRides(origin,back){
      const pickups=at(origin.x,origin.y)?[closest(origin)]:stops;
      const rides=[];
      for(const stop of pickups){
        const point={x:stop.x+.45,y:stop.landing.y};
        for(const route of routes(stop,back,false)){
          if(!stops.includes(route.to))continue;
          const legs=rideLegs(stop,route,point);
          legs[0].companion={x:stop.x-.55,y:point.y};
          rides.push(legs);
        }
      }
      return rides;
    }
    // Plan from block addresses, so choosing a walk never fills the cache
    // with distant scenery. A block without a stop borders one with a stop.
    function tourRoute(origin,previous,pause,line='north'){
      const i0=column(origin.x),j0=row(origin.y),starts=[];
      for(let i=i0-3;i<=i0+3;i++)for(let j=j0-4;j<=j0+4;j++){
        if(!outside(i,j)||(i+j)%2===0)continue;
        const gap=distance(origin,{x:X+i*W+17.72,y:Y+j*H+10.62});
        starts.push({i,j,gap});
      }
      starts.sort((a,b)=>a.gap-b.gap);
      const choose=items=>items[Math.floor(Math.random()*items.length)];
      const {i,j}=choose(starts.slice(0,3).filter(p=>p.gap<=starts[0].gap+15));
      const first=block(i,j);
      const neighbors=[[1,0],[-1,0],[0,1],[0,-1]].map(([dx,dy])=>block(i+dx,j+dy))
        .filter(b=>b?.bus&&b.bus.id!==previous);
      const last=choose(neighbors),stop=last.bus;
      const route=routes(stop).find(r=>r.to.id===line);
      // Walk to the far side of the boarding pad, leaving room at the
      // shelter for the second visitor approaching from the same shop.
      const fromRight=stop.x<last.x+17;
      const point={x:stop.x+(fromRight?-.84:.84),y:stop.landing.y};
      // Both viewpoints are on the clear sidewalk used by local pedestrians.
      // Approach the shelter from another storefront, then use its boarding pad.
      const look=(b,k)=>({point:{x:b.lots[k].x,y:b.y+10.62},name:b.name,pause});
      return [
        look(first,1),look(last,fromRight?2:0),
        ...rideLegs(stop,route,point)
      ];
    }
    // A tour can start arbitrarily far out in the generated village. Give the
    // pathfinder one nearby sidewalk at a time until it reaches the main map.
    function walkLeg(origin,goal){
      const b=at(origin.x,origin.y);
      if(!b||distance(origin,goal)<80)return null;
      const i=b.i+Math.sign(column(goal.x)-b.i),j=b.j+Math.sign(row(goal.y)-b.j);
      if(!outside(i,j))return null;
      return {x:X+i*W+17.72,y:Y+j*H+10.62};
    }
    // The tablet receives just the surrounding nine blocks in local
    // coordinates, so the size of a map update never grows with distance.
    const baseChart={x:0,y:0,floors:stops.map(busRect)};
    function chart(b){
      if(!b)return baseChart;
      if(b.chart)return b.chart;
      const x=b.x,y=b.y,floors=[{id:'village',name:b.name,x:-W,y:-H,w:W*3,h:H*3,color:'#315063'}];
      for(let i=b.i-1;i<=b.i+1;i++)for(let j=b.j-1;j<=b.j+1;j++){
        if(outside(i,j))continue;
        const left=X+i*W,top=Y+j*H;
        const name=top+H/2< -5?'Old Town':top+H/2>48?'Community Park':'Village center';
        floors.push({id:'center',name,x:left-x,y:top-y,w:W,h:H,color:'#355c66'});
        for(const s of stops)if(column(s.x)===i&&row(s.y)===j)
          floors.push(busRect({...s,x:s.x-x,y:s.y-y}));
      }
      around(x+W/2,y+H/2,W,H,t=>{
        const u=t.x-x,v=t.y-y;
        floors.push({id:'avenue',x:u,y:v,w:W,h:H,color:'#253545'});
        for(const lot of t.lots){
          floors.push({id:'parcel',x:lot.x-x-3.8,y:v+1.6,w:7.6,h:8.3,
            color:['#616783','#85596a','#447767','#627e84','#4c795e','#477392'][lot.style]});
        }
        for(const p of t.props)if(p.w>=2.6)floors.push({id:'building',x:p.x-x-p.w/2,y:p.y-y-p.h/2,w:p.w,h:p.h,color:t.color});
        if(t.bus)floors.push(busRect({...t.bus,x:t.bus.x-x,y:t.bus.y-y}));
      });
      b.chart={x,y,floors};
      return b.chart;
    }
    return {at,block,around,closest,nearby,routes,kioskRides,tourRoute,walkLeg,chart,get size(){return cache.size;}};
  }

  // Draw only blocks in the camera's isometric footprint. At overview
  // scale the streets and stop signs replace individual models.
  function renderer({g,project,getScale,plane,rect,text,glow,seasons,world,village}){
    // One small overview image covers distant streets. Panning normally
    // uses only the detailed blocks, without loading faraway scenery.
    let overview=null;
    function distant(x,y,r){
      const size=Math.ceil((r+46)/64)*128;
      const left=Math.round(x/64)*64-size/2,top=Math.round(y/64)*64-size/2;
      if(overview&&overview.left===left&&overview.top===top&&overview.size===size)return overview;
      const image=document.createElement('canvas');
      image.width=image.height=Math.min(1536,2*size);
      const c=image.getContext('2d');
      c.scale(image.width/size,image.height/size);
      for(let i=column(left);i<=column(left+size);i++)for(let j=row(top);j<=row(top+size);j++){
        if(!outside(i,j))continue;
        const u=X+i*W-left,v=Y+j*H-top,kind=Math.floor(random(i,j)()*suffix.length);
        c.fillStyle='#282e48';c.fillRect(u-.12,v-.12,W+.24,H+.24);
        c.fillStyle='#646b84';c.fillRect(u+4.96,v,W-4.96,H-4.3);
        c.fillStyle=['#688878','#956060','#507e67','#737693','#497a77','#3c7a89'][kind];
        for(let k=0;k<3;k++)c.fillRect(u+5.8+k*8.12,v+1.8,7.6,8.2);
      }
      return overview={left,top,size,image};
    }
    function view(){
      const scale=getScale(),width=g.canvas.clientWidth,height=g.canvas.clientHeight;
      const [ox,oy]=project(0,0);
      const a=(width/2-ox)/scale,b=(height/2-oy)*Math.sqrt(3)/scale;
      const x=(a+b)/2,y=(b-a)/2,r=(width+height*Math.sqrt(3))/(4*scale)+9;
      const core=x+r>X&&x-r<X+4*W&&y+r>Y&&y-r<Y+12*H;
      const tiles=[],props=[],buses=[];
      const visible=(u,v,w,h,z)=>{
        const [px,py]=project(u,v),half=(w+h)*scale/2;
        return px+half>=0&&px-half<width&&py+half/Math.sqrt(3)>=0&&py-half/Math.sqrt(3)-z*scale<height;
      };
      if(core)for(const s of stops)if(visible(s.x,s.y,6,6,4))buses.push(s);
      const detail=scale>=8;
      const limit=Math.min(74,r);
      const backdrop=r>limit?distant(x,y,r):null;
      village.around(x,y,limit,limit,t=>{
        if(!visible(t.x+W/2,t.y+H/2,W+6,H+6,8))return;
        tiles.push(t);
        if(t.bus)buses.push(t.bus);
        if(detail)for(const p of t.props)if(visible(p.x,p.y,p.span+2,0,p.height+1))props.push(p);
      });
      return {tiles,props,buses,backdrop,core,detail};
    }
    function paving({x,y,lots,color,name,bus},detail){
      const {ground,garden}=seasons.palette;
      rect(x-.015,y-.015,W+.03,H+.03,'#656883');
      rect(x,y,4.96,H,'#282e48');
      rect(x,y+ROAD-2.15,W,4.3,'#282e48');
      if(detail){
        for(const edge of [0,4.89])rect(x+edge,y,.07,ROAD-2.15,'#b0a4a8');
        rect(x+4.96,y+ROAD-2.23,W-4.96,.08,'#c3b1aa');
        rect(x+4.96,y+.02,W-4.96,.08,'#c3b1aa');
        for(let i=7.5;i<W;i+=2.36)rect(x+i,y+ROAD-.045,1.03,.09,'#ffd16fbb');
        for(let j=2.2;j<13;j+=2.33)rect(x+2.44,y+j,.08,1.11,'#ffd16fbb');
        for(let n=0;n<7;n++){
          rect(x+.46+n*.62,y+12.27,.32,1.08,'#efedefa3');
          rect(x+5.43,y+14.23+n*.56,1.09,.31,'#efedefa3');
        }
        for(let n=6;n<W;n+=1.53)rect(x+n,y,.021,13.92,'#3f405b8f');
        for(let n=1.5;n<14;n+=1.5)rect(x+4.96,y+n,W-4.96,.018,'#38385988');
        rect(x+5.32,y+11.97,1.48,.16,color);
        rect(x+5.32,y+12.41,1.15,.16,color);
        rect(x+5.32,y+12.85,.82,.16,color);
        text(name.toUpperCase(),bus&&Math.abs(bus.x-x-18)<4?x+9.6:x+18,y+10.98,.45,7.42,'#ede6cf');
      }
      for(const p of lots){
        const u=p.x-3.8,v=p.y-4.1;
        const c=[ground,'#956060',garden,'#737693','#497a77','#3c7a89'][p.style];
        rect(u-.09,v-.09,7.78,8.38,'#b6a9a3');rect(u,v,7.6,8.2,c);
        if(!detail)continue;
        if(p.style===0||p.style===2){
          rect(p.x-.62,v+2.92,1.24,5.29,'#c2a780');
          for(let n=0;n<7;n++)rect(p.x-.62,v+3.51+n*.71,1.24,.04,'#887366');
          for(const side of [-1,1])rect(p.x+side*3.46-.17,v+.24,.34,7.7,garden);
        }else if(p.style===1||p.style===3){
          for(let n=1;n<10;n++)rect(u+.76*n,v,.022,8.2,'#40385355');
          for(let n=1;n<11;n++)rect(u,v+.74*n,7.6,.026,'#40385366');
          for(const side of [0,7.39])rect(u+side,v,.21,8.2,p.tint+'aa');
          if(p.style===1)glow(p.x,v+3.4,2.24,'#ffab64');
        }else{
          g.strokeStyle=p.style===5?'#f8ebbf':'#83d5b7';g.lineWidth=.075;
          g.strokeRect(u+.32,v+.32,6.96,7.56);
          g.beginPath();g.arc(p.x,p.y,1.32,0,Math.PI*2);g.stroke();
          rect(u+.34,p.y-.036,6.91,.072,'#e3e3b2');
        }
        if(p.detail<.53)rect(u+.22,v+.23,7.16,.17,p.tint);
      }
    }
    function ground(scene){
      if(scene.backdrop){
        const {image,left,top,size}=scene.backdrop;
        g.drawImage(image,left,top,size,size);
      }
      if(scene.core){
        // A continuation of the two village roads past the former creek bank.
        rect(44,0,17.5,48,seasons.palette.ground);
        for(const y of [7.35,26.35]){
          rect(44,y-4.86,17.5,9.72,'#656883');rect(44,y-2.6,17.5,5.2,'#252b48');
          for(let x=44.3;x<61;x+=2.4)rect(x,y-.05,1.13,.1,'#ffc871ab');
          for(const side of [-1,1])rect(44,y+2.6*side,17.5,.08,'#bfaeb2');
        }
        rect(52,9.95,2.32,13.8,'#baa78d');
        if(scene.detail){
          text('VILLAGE  ›',46.74,3.88,.53,4.34,'#ffdf9a');
          text('VILLAGE  ›',46.74,22.85,.53,4.34,'#ffdf9a');
        }
      }
      for(const tile of scene.tiles)paving(tile,scene.detail);
      for(const p of scene.props){
        g.fillStyle='#15173057';g.beginPath();g.ellipse(p.x,p.y,p.w*.65,p.h*.64,0,0,Math.PI*2);g.fill();
        if(p.key==='lantern'||p.key==='streetlight')glow(p.x,p.y,2.75,'#ffb56d');
      }
      for(const s of scene.buses){
        glow(s.x,s.y-.77,2.05,'#ffc454');
        rect(s.x-1.52,s.y-.57,3.04,1.14,'#2c3347');
        if(!scene.detail)continue;
        rect(s.x-1.39,s.y-1.98,2.78,1.33,'#273043');
        for(const side of [-1,1])rect(s.x+side*1.34-.035,s.y-1.95,.07,1.25,'#ffd574');
        text('BUS',s.x,s.y-1.35,.59,1.85,'#ffe7aa');
      }
    }
    function shelter(s){
      const {x,y}=s;
      const behind=world.visitors.some(p=>p.x+p.y<x+y&&x+y-p.x-p.y<5.1&&Math.abs(x-y-p.x+p.y)<2.06);
      const ink='#14253b',gold='#ffd271',light='#fff2c9',teal='#42cab7';
      g.save();
      if(behind)g.globalAlpha=.35;
      // Glass back, enamel posts and a cedar bench under a ribbed canopy.
      plane(x,y-.36,0,'front',()=>{
        rect(-1.39,-2.21,2.78,2.17,'#14586f99');
        for(const k of [-1.34,-.27,1.34]){
          rect(k-.064,-2.32,.128,2.32,ink);rect(k-.046,-2.32,.045,2.32,'#658f9a');
        }
        rect(-1.26,-1.78,.88,1.04,light);
        for(let i=0;i<5;i++)rect(-1.16,-1.67+i*.17,i===0?.64:.46,.071,[ink,'#d37652',teal,ink,ink][i]);
        for(let i=0;i<3;i++)rect(-.19,-1.09+i*.18,1.45,.143,'#c47443');
        rect(-1.32,-2.04,2.64,.09,light);
      });
      plane(x+.53,y+.28,.61,'front',()=>{
        rect(-.82,0,1.64,.12,'#71442f');
        for(const k of [-.65,.58])rect(k,.12,.09,.49,ink);
      });
      plane(x+.53,y+.28,.61,'floor',()=>rect(-.82,-.48,1.64,.48,'#ecaa6f'));
      plane(x,y,2.48,'floor',()=>{
        rect(-1.5,-.58,3,1.16,'#337e83');
        for(let n=0;n<10;n++)rect(-1.44+n*.293,-.55,.051,1.09,'#5ab6b0');
      });
      plane(x+1.5,y+.58,2.48,'left',()=>{rect(0,0,1.16,.36,ink);rect(0,0,1.16,.087,teal);});
      plane(x,y+.58,2.48,'front',()=>{
        rect(-1.5,0,3,.36,ink);rect(-1.5,0,3,.07,teal);
        rect(-1.38,.31,2.76,.049,light);
        text(s.name.toUpperCase(),.12,.19,.195,2.34,light);
      });
      g.restore();
      // Two readable sign faces, including when a visitor is under the roof.
      const px=x+(s===center?1.24:-1.24),py=y+.44;
      plane(px,py,0,'front',()=>{rect(-.08,-3.08,.16,3.08,ink);rect(-.047,-3.08,.05,3.08,gold);});
      plane(px,py,3.15,'front',()=>{
        rect(-.55,-.055,1.1,1.02,ink);rect(-.5,0,1,.92,gold);
        rect(-.27,.1,.54,.37,ink);rect(-.21,.15,.42,.16,light);
        for(const k of [-.204,.12])rect(k,.45,.084,.09,ink);
        text('BUS',0,.73,.354,.89,ink);
      });
      plane(px+.55,py,3.15,'left',()=>{rect(0,-.055,.58,1.02,ink);rect(0,0,.55,.92,'#dc923a');text('B',.28,.48,.49,.42,ink);});
      plane(px-.55,py,3.205,'floor',()=>rect(0,-.58,1.1,.58,light));
    }
    function signs(actors,scene){
      for(const s of scene.buses)actors.push({item:s,draw:()=>shelter(s)});
    }
    return {view,ground,signs};
  }
  const api={create,renderer,stops,center,north,south,W,H,LIMIT};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeVillage=api;
})(typeof window==='undefined'?globalThis:window);
