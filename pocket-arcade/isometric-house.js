/* House dimensions and stair runs match the Blender models in art/build_house.py.
   Each room opens into a continuous cross aisle. New systems extend the wings. */
(function(root){
  'use strict';
  const DEPTH=10.5,HALF_HALL=4.5,WIDTH=12.6,STEPS=6,RUN=STEPS*.48,RISE=STEPS*.24;
  const themes=[
    ['family','Cartridge Club','#ffbc78',['nes','snes','n64']],
    ['import','Import Lounge','#97dafd',['megadrive','genesis','pcengine','dreamcast']],
    ['loft','The Loft','#ffb4bd',['gba','switch','steam']],
    ['study','Computer Study','#99efc1',['c64','pygame','sdlpop']],
    ['coin','Coin-op Den','#ff90bf',['mame','arcade','fbneo','naomi']],
    ['lab','Retro Lab','#6ffff0',['dice','prboom','mrboom']]
  ];
  const levels=[
    ['home','Main floor','1F','#ffd184'],
    ['upper','Second floor','2F','#ffb6bc'],
    ['basement','Basement','B1','#7affdf']
  ];
  // Model footprints and heights from art/build_house_furniture.py, plus the
  // optional light cast onto the floor. The TV wall and cross aisle stay clear.
  const pieces={
    bed:[4.15,2.57,1.8],pool:[4.19,2.16,1.7],
    tree:[1.46,1.46,3.56],
    nightstand:[1.31,1.06,2.12,'#ffaf59'],
    sofa:[4.2,1.86,1.7],
    snacks:[2.36,1.02,1.21],
    dog:[1.75,1.35,1.25],
    teatable:[4.62,1.71,1.56],
    paperlantern:[1.04,1.04,2.68,'#ffb24d'],
    vinyl:[3.18,1.24,2.31],
    dresser:[2.96,1.14,2.66],
    armchair:[1.76,1.62,2.04],
    library:[3.23,1.05,3.54],
    writing:[3.35,2.26,2.66,'#ffbb62'],
    fridge:[1.56,1.56,3.31],
    bar:[2.94,1.81,1.82],
    workbench:[3.7,1.53,3.54,'#66dfbe'],
    storage:[2.92,1.19,3.98],
    mantel:[3.48,1.39,3.18,'#ff8340'],
    entryrack:[2.65,1.06,3.46],
    laundry:[3.26,1.65,2.94],
    basket:[1.31,1.31,1.58]
  };
  const sprites={};
  for(const [type,[w,h,height]] of Object.entries(pieces)){
    if(type==='bed'||type==='pool')continue; // Original house manifest.
    const width=w+h+.64,depth=height+(w+h)/Math.sqrt(3)+.64;
    sprites[type]=[width,depth,width/2,(depth+height)/2];
  }
  // Room x positions are relative to the TV row, including expansion wings.
  const arrangements={
    family:[['tree',-5.22,-1.44],['nightstand',-3.44,-1.33],['sofa',-.37,-1.22],
      ['snacks',-.45,-3.03],['dog',3.07,-1.93]],
    import:[['paperlantern',-5.25,-1.28],['teatable',-1.74,-1.94],['vinyl',2.78,-1.18],['tree',5.35,-1.42]],
    loft:[['bed',-3.46,-1.65],['nightstand',-.44,-1.03],['basket',.96,-2.58],
      ['dresser',3.09,-1.07],['tree',5.46,-1.91]],
    study:[['library',-4.21,-1.06],['armchair',-1.21,-1.83],['writing',2.37,-1.64],['tree',5.15,-1.15]],
    coin:[['fridge',-5.21,-1.21],['bar',-2.56,-1.65],['pool',1.49,-1.84],['paperlantern',5.03,-1.1]],
    lab:[['storage',-4.37,-1.05],['workbench',-.49,-1.19],['armchair',3.08,-1.72],['nightstand',5.09,-1.06]],
    home:[['armchair',-2.91,-8.46],['mantel',-.198,-9.21],['entryrack',2.98,-9.2],
      ['tree',-3.32,-1.65]],
    upper:[['library',-2.41,-9.22],['nightstand',.27,-8.67],['armchair',2.29,-8.69],
      ['vinyl',-2.55,-1.32]],
    basement:[['laundry',-2.48,-9.25],['basket',-.02,-8.58],['storage',2.54,-9.31],
      ['tree',-3.07,-1.78]]
  };
  function furnish(list,group,x){
    for(const [type,dx,y] of group){
      const [w,h,height,light]=pieces[type];
      list.push({type,x:x+dx,y,w,h,height,light});
    }
  }
  function landingFurniture(list,wing,id){
    const y=wing.cy+(id==='home'?3.91:-3.91);
    const pair=id==='home'?['tree','armchair']:id==='upper'?['tree','basket']:['armchair','paperlantern'];
    furnish(list,[[pair[0],-1.78,y],[pair[1],1.73,y]],wing.cx);
  }

  // The two main-floor flights face the same way. Side controls which end
  // touches the landing, independently of whether the steps rise or fall.
  function flight(x,y,up,destination,code,name,barriers,edge){
    const side=edge<y?1:-1;
    for(const sign of [-1,1]){
      barriers.push({type:'rail',rail:true,x:x+sign*1.198,y:y+side*RUN/2,w:.164,h:RUN});
    }
    barriers.push({type:'rail',rail:true,x,y:(edge+y)/2,w:2.56,h:Math.abs(edge-y)});
    return {x,y,side,up,start:y+side*RUN,steps:STEPS,run:RUN,rise:RISE,stair:true,destination,code,name,
      label:(up?'Up to ':'Down to ')+name,interact:{x,y:y+.76*side}};
  }

  // A three-way landing. Enter from the west and turn toward the back
  // on 1F, or toward the front on the return floors.
  function stairHall(cx,cy,main,barriers,links){
    const hall={id:'stairs',type:'corridor',name:'Stair hall',color:'#82e7da',
      x:cx-3.75,y:cy-DEPTH/2,w:7.5,h:DEPTH,cx,cy};
    const edge=main?hall.y:hall.y+hall.h;
    hall.flights=links.map(({id,code,name,up})=>{
      const x=cx+(main===up?-1.35:1.35);
      return flight(x,edge+(main ? .84 : -.84),up,id,code,name,barriers,edge);
    });
    return hall;
  }

  // The L-shaped entry starts beside the front door. Overlap the two
  // thresholds by the visitor radius so the seams are traversable.
  function onFloor(f,x,y,r){
    const a=f.stairHall,c=f.passage;
    return (x>=f.x+r&&x<=f.x+f.w-r&&y>=f.y+r&&y<=-r)
      || (x>=c.x+r&&x<=c.x+c.w-r&&y>=-r&&y<=c.y+c.h-r)
      || (x>=c.x+r&&x<=a.x+r&&y>=a.cy-1.3+r&&y<=a.cy+1.3-r)
      || (x>=a.x+r&&x<=a.x+a.w-r&&y>=a.y+r&&y<=a.y+a.h-r);
  }

  // The stairwell and a visitor in it share the two foreground edges of the
  // opening. Extend the back of the mask above the floor for heads and torsos.
  function opening(g,project,d,visitor){
    const end=d.y-d.side*.42,left=d.x-1.13,right=d.x+1.13;
    const y=Math.min(d.start,end),front=Math.max(d.start,end);
    g.beginPath();
    g.moveTo(...project(left,front));
    g.lineTo(...project(right,front));
    g.lineTo(...project(right,y));
    if(visitor){
      g.lineTo(...project(right,y-1,4));
      g.lineTo(...project(left-1,front,4));
    }else g.lineTo(...project(left,y));
    g.closePath();g.clip();
  }
  function stairwell(g,project,world,d,sprite,model){
    const y=d.start,paired=d.side===1;
    g.save();opening(g,project,d,false);
    g.fillStyle='#070a1d';g.fill();
    sprite(paired?'pairedwell':model,d.x,y);
    g.restore();
    sprite(paired?'pairedsill':'sill',d.x,y);
    // The near rail belongs in front of both players. Return its draw call
    // for the renderer to insert in the scene's depth order.
    return {depth:d.x+Math.max(y,d.y+.42)+1.2,draw:()=>{
      g.save();
      if(world.visitors.some(p=>flightAt(world.stairFloor,p)===d))g.globalAlpha=.48;
      sprite(paired?'pairedguard':'guard',d.x,y);
      g.restore();
    }};
  }
  function visitor(g,project,stair,pl,second,draw){
    if(!stair||stair.up){draw(pl,second);return;}
    g.save();opening(g,project,stair,true);draw(pl,second);g.restore();
  }

  function build(systems,games){
    const populated=new Set(games.map(game=>game.systemId));
    const bins=themes.map(()=>[]),other=[];
    for(const sys of systems){
      if(!populated.has(sys.id))continue;
      const i=themes.findIndex(t=>t[3].includes(sys.id));
      if(i<0)other.push(sys.id);else bins[i].push(sys.id);
    }
    for(const id of other){
      const shortest=bins.reduce((a,b)=>a.length<=b.length?a:b);
      shortest.push(id);
    }
    const floors={},stations=[];
    for(const [level,[id,name,code,color]] of levels.entries()){
      const rooms=[],furniture=[],walls=[],tvs=[];
      let left=-HALF_HALL,right=HALF_HALL;
      for(let side=0;side<2;side++){
        const sign=side?1:-1,group=level*2+side,ids=bins[group];
        const [model,title,accent]=themes[group];
        for(let wing=0;wing<Math.max(1,Math.ceil(ids.length/3));wing++){
          const partition=sign*(HALF_HALL+wing*WIDTH);
          const x=partition+sign*WIDTH/2;
          if(side)right=partition+WIDTH;else left=partition-WIDTH;
          walls.push({x:partition,y:-8.5,w:.22,h:4.02,model:'backwall'},
            {x:partition,y:-2,w:.22,h:4.02,model:'lowwall'});
          const room={id:model+'-'+wing,model,name:title+(wing?' '+(wing+1):''),color:accent,x,partition,stations:[]};
          rooms.push(room);
          const row=ids.slice(wing*3,wing*3+3);
          for(const [j,systemId] of row.entries()){
            const tx=x+(j-(row.length-1)/2)*4.02,y=-8.74;
            const st={systemId,x:tx,y,w:3.07,h:1.72,level:id,room:room.id,interact:{x:tx,y:y+1.64}};
            room.stations.push(st);tvs.push(st);stations.push(st);
          }
          furnish(furniture,arrangements[model],x);
        }
      }
      const links=[];
      function addStairs(up,destination){
        const [,name,code]=levels.find(row=>row[0]===destination);
        links.push({id:destination,code,name,up});
      }
      if(id!=='upper')addStairs(true,id==='home'?'upper':'home');
      if(id!=='basement')addStairs(false,id==='home'?'basement':'home');
      const wing=stairHall(8,6.5,id==='home',walls,links);
      const passage={kind:'corridor',x:wing.x-2.6,y:0,w:2.6,h:wing.cy+1.3};
      furnish(furniture,arrangements[id],0);
      landingFurniture(furniture,wing,id);
      floors[id]={id,name,code,color,x:left,y:-DEPTH,w:right-left,h:DEPTH,rooms,stairs:wing.flights,walls,
        stairHall:wing,passage,
        stations:tvs,furniture,obstacles:[...tvs,...furniture,...walls]};
    }
    return {floors,stations};
  }
  function roomAt(floor,x){
    return floor.rooms.find(room=>Math.abs(x-room.x)<WIDTH/2)||null;
  }
  function flightAt(floor,p){
    return floor?.stairs.find(d=>{
      const distance=(p.y-d.y)*d.side;
      return Math.abs(d.x-p.x)<1.195&&distance>=0&&distance<=d.run;
    });
  }
  function elevation(floor,p){
    const d=flightAt(floor,p);
    if(!d)return 0;
    // Interpolate between successive tread heights so feet stay on the steps.
    const distance=(p.y-d.y)*d.side;
    return (d.up?1:-1)*d.rise*Math.max(0,Math.min(1,1-distance/d.run));
  }
  const shortNames={nes:'NES',snes:'SNES',n64:'Nintendo 64',gba:'Game Boy Advance',c64:'Commodore 64',
    sdlpop:'SDLPoP',prboom:'PrBoom',mrboom:'MrBoom',mame:'MAME',fbneo:'Final Burn Neo'};
  function describe(st,systemFor){return shortNames[st.systemId]||systemFor(st.systemId).name;}
  function guide(world,systemFor){
    const grid=document.getElementById('house-list');
    const counts=new Map();
    for(const game of world.games)counts.set(game.systemId,(counts.get(game.systemId)||0)+1);
    grid.replaceChildren();
    function add(parent,tag,label,cls){
      const el=document.createElement(tag);el.textContent=label;if(cls)el.className=cls;
      parent.append(el);return el;
    }
    for(const key of ['upper','home','basement']){
      const f=world.home.floors[key],here=world.houseFloor===f;
      const row=add(grid,'section','',here?'here':'');
      row.style.setProperty('--level',f.color);
      const heading=add(row,'div','','house-floor');
      add(heading,'strong',f.code);
      add(heading,'span',f.name);if(here)add(heading,'small','YOU ARE HERE');
      for(const r of f.rooms){
        const col=add(row,'div','','house-wing');
        add(col,'h3',(r.x<0?'↖  ':'↘  ')+r.name);
        if(!r.stations.length)add(col,'span','No systems yet');
        for(const st of r.stations){
          const line=add(col,'div',describe(st,systemFor));
          add(line,'span',String(counts.get(st.systemId)));
        }
      }
    }
  }
  function map(m,f,ox,oy,s){
    m.save();m.translate(ox,oy);m.scale(s,s);
    m.fillStyle='#44546c';
    for(const r of [f.passage,f.stairHall])m.fillRect(r.x,r.y,r.w,r.h);
    for(const r of f.rooms){
      m.fillStyle=r.color+'3e';m.fillRect(r.x-WIDTH/2,-DEPTH,WIDTH,DEPTH);
    }
    m.fillStyle='#141b31';
    for(const o of [...f.walls,...f.furniture])m.fillRect(o.x-o.w/2,o.y-o.h/2,o.w,o.h);
    for(const d of f.stairs){
      m.fillStyle=d.up?'#76ffcf':'#ffcc78';
      for(let i=0;i<d.steps;i++)m.fillRect(d.x-.98,d.y+(i+.5)*d.side*d.run/d.steps-.126,1.96,.253);
    }
    m.restore();
  }
  const api={build,sprites,roomAt,flight,stairHall,onFloor,stairwell,visitor,flightAt,elevation,describe,guide,map,WIDTH,RUN,RISE};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeHouse=api;
})(typeof window==='undefined'?globalThis:window);
