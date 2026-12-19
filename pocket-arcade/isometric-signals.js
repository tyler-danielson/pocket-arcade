/* Signalized crossings. The pavement, lamps and vehicle brakes all use
   the same stop bar, measured along the actual inbound lane. */
(function(root){
  'use strict';
  const SQ=1/Math.sqrt(3),PI=Math.PI;
  const GREEN=6.7,AMBER=1.2,RED=4.8,PERIOD=GREEN+AMBER+RED;
  const wrap=(n,len)=>((n%len)+len)%len;
  const E=0,S=PI/2,W=PI,N=-PI/2;
  // [junction x,y, approach bearing, road width, setback to bar,
  //  pole side, existing zebra width]. Narrow side streets share crossings.
  const junctions={
    Maple:[
      [22,7.35,E,5.2,4.14,-1,1.12],[22,26.35,S,5.2,4.14,-1,1.12],
      [-7,26.35,W,5.2,4.14,-1,1.12],[-7,7.35,N,5.2,4.14,-1,1.12]
    ],
    'Old Town':[
      [19.47,-44,E,3,3.43,1,.81],[19.47,-70,N,3.15,2.86,1,.79],
      [19.47,-87,N,3.15,2.86,1,.79],[-5.2,-87,W,3,3.54,-1],
      [-5.2,-70,S,4.09,2.74,-1],[-5.2,-44,S,4.09,2.74,-1],
      [-5.2,-60,S,4.09,2.85,-1],[9,-87,W,3,3,-1]
    ],
    West:[
      ...[-50.3,-46.8,-41.3,-35.8,-26.6,-20.6].map(x=>[x,-97,E,2.76,2.55,1]),
      ...[-87,-70,-44,-33].map(y=>[-20.6,y,S,2.72,2.88,-1]),
      ...[-26.6,-31.5,-35.8,-41.3,-46.32,-53.1].map(x=>[x,-33,W,2.84,2.94,1]),
      [-57,-33,W,2.84,2.98,-1],
      ...[-44,-87,-97].map(y=>[-57,y,N,3.7,2.82,-1])
    ],
    'Community Park':[
      [-26.25,61.49,N,3.7,3.2,-1],[-17.42,63.53,.227,2.96,2.46,-1],
      [-3.3,66.79,.227,2.96,2.54,-1],[21.21,71.51,.19,2.96,2.65,-1],
      [46.216,78.862,.608,3.09,3.12,-1],
      [25,105.45,2.244,4.32,2.94,1,.78],[-9.96,114.07,W,4.32,2.75,1],
      [-26.25,114.07,W,4.32,3.23,-1]
    ]
  };
  function bind(route,layout=junctions[route.name],time=0){
    route.clock=time;
    route.signals=layout.map(([x,y,heading,width,offset,side=-1,stripes=0],index)=>{
      const bx=x-offset*Math.cos(heading),by=y-offset*Math.sin(heading);
      const s=route.path.nearest([bx,by]),p=route.path.at(s);
      // A small coordinated offset gives a green wave between close lights.
      const shift=route.name==='Maple'?[3,9,2,7][index]:3.5-s/(route.speed*.97);
      return {x:bx,y:by,dx:p.dx,dy:p.dy,s,width,side,stripes,shift};
    });
    update(route,0);
    return route;
  }
  function outer(route,village,i,j,time){
    const layout=[];
    for(let a=0;a<4;a++)for(let b=0;b<2;b++){
      const block=village.block(i+a,j+b),x=block.x+2.48,y=block.y+16.1;
      if(!a&&!b)layout.push([x,y,N,4.96,3.76,-1]);
      else if(a===3&&b)layout.push([x,y,S,4.96,3.82,-1,1.08]);
      else if(!b)layout.push([x,y,E,4.3,3.75,-1]);
      else layout.push([x,y,W,4.3,4.13,1,1.09]);
    }
    // The remaining side streets connect neighboring blocks but carry no
    // vehicle circuit. Give each one a timed way across as well.
    const lights=[];
    for(let a=0;a<4;a++)for(let b=0;b<2;b++){
      const block=village.block(i+a,j+b),x=block.x,y=block.y;
      if(!b||a===1||a===2)lights.push({x:x+2.48,y:y+11.47,dx:0,dy:-1,width:4.96,side:1,shift:wrap(x-y,PERIOD)});
      if(a===3)lights.push({x:x+16,y:y+16.1,dx:1,dy:0,width:4.3,side:1,shift:wrap(y-x,PERIOD)});
    }
    route.local={signals:lights,vehicles:[],clock:time};
    update(route.local,0);
    return bind(route,layout,time);
  }
  // The downtown grid continues beyond the driven loops. These crossings
  // use the same walk cycle, but have no simulated vehicle lane to reserve.
  function sideStreets(){
    const lights=[];
    function along(x,width,rows){
      for(const y of rows){
        lights.push({x,y:y+2.88,dx:0,dy:-1,width,side:-1,stripes:y===-97,
          shift:wrap(x-y,PERIOD)});
      }
    }
    along(-41.3,2.57,[-87,-70,-44]);
    along(-35.8,2.45,[-87,-70,-44]);
    along(-31.5,2.17,[-70,-44,-23.4]);
    along(-26.6,2.69,[-87,-70,-44,-23.4,-14]);
    along(-20.6,2.72,[-23.4,-14]);
    along(-5.2,4.09,[-97,-33,-23.4,-14]);
    along(19.47,3.15,[-97,-33,-23.4,-14]);
    lights.push({x:6,y:-70,dx:1,dy:0,width:3,side:1,shift:3});
    return {signals:lights,vehicles:[],clock:0};
  }
  function update(route,dt){
    route.clock+=dt;
    for(const light of route.signals){
      const t=wrap(route.clock+light.shift,PERIOD);
      light.aspect=t<GREEN?'green':t<GREEN+AMBER?'amber':'red';
      // Leave time for a turning vehicle to clear both stripes. Never
      // invite pedestrians onto a crossing still occupied by a rear bumper.
      const interval=t-GREEN-AMBER;
      light.walk=interval>.48&&interval<RED-.55&&!route.vehicles.some(c=>{
        const progress=wrap(c.s-light.s+c.half,route.path.length);
        return progress<2*c.half+1.72;
      });
      light.remaining=light.walk?RED-.55-interval:0;
      light.seconds=Math.ceil(light.remaining);
    }
  }
  function curbs(light){
    const {x,y,dx,dy,width}=light,h=width/2+.38;
    return [-h,h].map(b=>({x:x+dx*.85-dy*b,y:y+dy*.85+dx*b}));
  }
  const canCross=(light,seconds)=>!!light?.walk&&light.remaining>=seconds+.1;
  // Build a short sidewalk -> curb -> opposite curb -> sidewalk trip.
  // Keep the walker's state on the same route as its light, so off-screen
  // blocks can be evicted and the walk cannot drift from the traffic clock.
  function crossings(route,clear,sidewalk,detour){
    const people=[];
    for(const light of route.signals){
      const {x,y,dx,dy,width}=light;
      const index=Math.abs(Math.round(x*37+y*13))%96;
      const half=width/2+.38;
      const at=(a,b)=>({x:x+dx*(.85+a)-dy*b,y:y+dy*(.85+a)+dx*b});
      let ok=true;
      for(let k=0;k<=32;k++){
        const p=at(0,half*(k/16-1));
        if(!clear(p.x,p.y)){ok=false;break;}
      }
      if(!ok)continue;
      function approach(side){
        const curb=at(0,side*half);
        if(!sidewalk(curb.x,curb.y))return null;
        let end=curb,longest=0;
        // Prefer continuing straight. If a storefront, parked vehicle or
        // side street is in the way, follow the sidewalk along the block.
        for(const [a,b] of [[0,side],[-1,0],[1,0]]){
          for(let k=1;k<=30;k++){
            const d=k*.16,p=at(a*d,side*half+b*d);
            if(!clear(p.x,p.y)||!sidewalk(p.x,p.y))break;
            if(d>longest){end=p;longest=d;}
          }
        }
        return {curb,end};
      }
      const a=approach(-1),b=approach(1);
      if(!a||!b)continue;
      const stops=[a.end,a.curb,b.curb,b.end];
      const approaches=[a,b].map(({curb,end})=>[curb.x,curb.y,end.x,end.y]);
      const dir=index%2?1:-1,start=dir>0?0:3;
      const speed=1.42+(index%5)*.095;
      people.push({...stops[start],index,light,stops,dir,next:start+dir,
        approaches,sidewalk,detour,
        speed,crossSpeed:Math.max(speed,2*half/3.14),moving:false,
        facing:'sw',pause:0,crossing:false,waiting:false});
    }
    return people;
  }
  function stepWalker(p,dt){
    // Keep distance along the sidewalk separate from lateral movement.
    // Only the two approaches can bend. Never drift out of a crossing.
    if(p.track){p.x=p.track.x;p.y=p.track.y;}
    advanceWalker(p,dt);
    if(!p.detour)return;
    const leg=p.next-(p.dir>0?1:0);
    if(leg===1){p.track=null;return;}
    p.track??={};
    p.track.x=p.x;p.track.y=p.y;
    p.detour(p,p.approaches[leg/2],p.sidewalk,true);
  }
  function advanceWalker(p,dt){
    p.moving=false;
    if(p.pause>0){p.pause=Math.max(0,p.pause-dt);return;}
    const target=p.stops[p.next],x=target.x-p.x,y=target.y-p.y,d=Math.hypot(x,y);
    const entering=p.next===(p.dir>0?2:1);
    if(d>0)p.facing=Math.abs(x)>Math.abs(y)?(x>0?'se':'nw'):(y>0?'sw':'ne');
    if(entering&&!p.crossing){
      // A countdown may already be nearly over when we reach the curb.
      p.waiting=!canCross(p.light,d/p.crossSpeed);
      if(p.waiting)return;
      p.crossing=true;
    }
    const step=(p.crossing?p.crossSpeed:p.speed)*dt;
    p.moving=d>0;
    if(d>step){p.x+=x*step/d;p.y+=y*step/d;return;}
    p.x=target.x;p.y=target.y;p.crossing=false;
    if(p.next===0||p.next===3){
      p.dir=-p.dir;p.pause=2+p.index%4;p.moving=false;
    }
    p.next+=p.dir;
  }
  function clearance(route,c,gap,leader){
    let free=Infinity;
    for(const light of route.signals){
      const nose=wrap(light.s-c.s,route.path.length)-c.half;
      // Even on green, wait outside the stripes when a stationary queue
      // on the far side leaves no space for the entire vehicle.
      const blocked=leader.speed<.2&&gap>=nose&&gap<nose+2*c.half+1.8;
      if(!blocked&&light.aspect==='green')continue;
      // A vehicle already over the bar must finish its turn. On amber,
      // avoid emergency stops if there is no longer room to brake.
      if(nose<0||!blocked&&light.aspect==='amber'&&nose<c.speed*c.speed/10)continue;
      free=Math.min(free,Math.max(0,nose-.22));
    }
    return free;
  }

  // Draw the pole, lamps and pedestrian displays as separate pieces in
  // the street's isometric projection. Measurements are in world units.
  function draw(g,project,scale,visitors,actors,lines){
    const ink='#102139',steel='#405470',edge='#91acbb',gold='#ffc04b';
    const width=g.canvas.clientWidth,height=g.canvas.clientHeight;
    function stroke(points,color,size){
      g.strokeStyle=color;g.lineWidth=size;g.beginPath();g.moveTo(...points[0]);
      for(let i=1;i<points.length;i++)g.lineTo(...points[i]);
      g.stroke();
    }
    function panel(x,y,w,h,r,color){
      g.fillStyle=color;g.beginPath();g.roundRect(x,y,w,h,r);g.fill();
    }
    function dot(x,y,r,color){
      g.fillStyle=color;g.beginPath();g.arc(x,y,r,0,2*PI);g.fill();
    }
    function figure(color){
      dot(.045,-.29,.085,color);
      stroke([[.035,-.173],[-.025,.036]],color,.133);
      stroke([[-.215,.023],[-.15,-.115],[.025,-.176],[.145,-.04],[.226,-.018]],color,.072);
      stroke([[-.217,.317],[-.087,.135],[-.025,.008],[.136,.144],[.187,.32]],color,.091);
    }
    function hand(){
      const color='#ff673d';
      panel(-.146,-.051,.339,.324,.081,color);
      for(let i=0;i<4;i++){
        const y=[-.235,-.316,-.277,-.177][i];
        panel(-.149+i*.092,y,.067,.09-y,.031,color);
      }
      stroke([[-.092,.142],[-.246,-.043]],color,.09);
    }
    function post(h){
      panel(-.094,-h,.188,h,.06,ink);
      panel(-.066,-h,.089,h,.038,steel);
      panel(-.049,-h,.027,h,.012,edge);
      panel(-.17,-.42,.34,.484,.068,ink);
      panel(-.145,-.39,.096,.41,.032,steel);
      panel(-.151,-.403,.303,.059,.02,'#879dab');
      panel(-.195,-.106,.39,.153,.051,ink);
      for(const z of [.74,.88])panel(-.095,-z,.19,.067,.012,gold);
    }
    function warning(){
      post(2.36);
      g.translate(0,-2.33);g.transform(1,-.12,0,1,0,0);
      g.save();g.rotate(PI/4);
      panel(-.431,-.392,.88,.88,.095,ink);
      panel(-.431,-.431,.862,.862,.087,gold);
      panel(-.393,-.393,.786,.786,.069,ink);
      panel(-.356,-.356,.712,.712,.045,'#ffda54');
      g.restore();g.scale(.84,.84);figure(ink);
    }
    function mast(light,u,v){
      const sign=Math.sign(u)||1;
      // Looking straight along the mast at the parkway makes the two
      // displays coincide. Offset the arm along the curb for that view.
      if(Math.abs(u)<1.68)u=sign*1.68;
      const arm=[[0,-5.11],[0,-5.29],[sign*.23,-5.37+v*.23/Math.abs(u||1)],[u,v-5.37],[u,v-5.08]];
      post(5.25);
      stroke(arm,ink,.167);stroke(arm,steel,.112);
      stroke(arm.map(([x,y])=>[x,y-.042]),edge,.026);
      for(const y of [-5.16,-4.93])panel(-.13,y,.26,.093,.021,'#8197a9');
      g.save();g.translate(u,v-4.3);g.transform(1,-sign*.14,0,1,0,0);
      // Recessed lenses, an amber safety border and projecting sun hoods.
      panel(-.372,-.887,.818,1.88,.136,ink);
      panel(-.401,-.941,.802,1.868,.105,gold);
      panel(-.34,-.883,.68,1.748,.072,'#222f43');
      for(const [i,name] of ['red','amber','green'].entries()){
        const y=(i-1)*.551,on=light.aspect===name;
        const color=['#ff392e','#ffbd20','#21ff9c'][i];
        dot(0,y,.241,'#09152a');
        dot(0,y,.188,on?color:['#552f3a','#4e4033','#1f4846'][i]);
        stroke([[-.236,y-.096],[-.188,y-.206],[0,y-.267],[.19,y-.188],[.222,y-.087]],ink,.057);
        if(on){
          const halo=g.createRadialGradient(0,y,.092,0,y,.59);
          halo.addColorStop(0,color+'d0');halo.addColorStop(.45,color+'44');halo.addColorStop(1,color+'00');
          dot(0,y,.59,halo);dot(-.048,y-.059,.067,'#fffbe2bc');
        }
      }
      g.restore();
      g.translate(0,-2.48);g.transform(1,sign*.14,0,1,0,0);
      panel(-.515,-.431,1.13,1.014,.103,ink);
      panel(-.559,-.506,1.118,.997,.092,'#eb9a2f');
      panel(-.553,-.5,1.082,.923,.089,gold);
      panel(-.482,-.426,.946,.787,.049,'#09172b');
      g.translate(-.01,-.035);
      if(light.walk){
        g.save();g.translate(-.184,0);g.scale(.84,.84);figure('#a2ffea');g.restore();
        g.scale(.01,.01);g.textAlign='center';g.textBaseline='middle';
        g.font='900 55px monospace';g.fillStyle='#eafff2';g.fillText(String(light.seconds),24,3);
      }else hand();
    }
    function marking(light){
      const {x,y,dx,dy,width:w,stripes}=light;
      const [bx,by]=project(x,y);
      g.save();g.translate(bx,by);g.scale(scale,scale);
      g.transform(dx-dy,(dx+dy)*SQ,-dy-dx,(dx-dy)*SQ,0,0);
      g.fillStyle='#e9e8d9';g.fillRect(-.067,-w*.45,.134,w*.9);
      if(!stripes){
        const count=Math.round(w/.5),spacing=(w-.4)/count;
        g.fillStyle='#f4f0dcbb';
        for(let k=0;k<count;k++)g.fillRect(.45,-w/2+.2+(k+.2)*spacing,.81,spacing*.55);
      }
      g.restore();
    }
    function fixture(light,main){
      const {x,y,dx,dy,width:w,side}=light;
      const offset=(w/2+.23)*side*(main?1:-1);
      // Set the poles beside the pedestrian path.
      const inset=w>=4.9 ? 1.6 : .21;
      const px=x+dx*inset-dy*offset,py=y+dy*inset+dx*offset;
      const [u,v]=project(px,py),size=w>4 ? .93 : .79;
      const armX=(dx+dy)*offset,armY=(dy-dx)*offset*SQ;
      // Keep the crossing readable from either side of a waiting bus.
      g.save();g.fillStyle='#10182f5e';g.beginPath();
      g.ellipse(u,v,.28*scale,.13*scale,0,0,2*PI);g.fill();g.restore();
      actors.push({depth:px+py+Math.max(0,main?(dy-dx)*offset:0),draw(){
        g.save();g.translate(u,v);g.scale(scale*size,scale*size);
        g.lineCap=g.lineJoin='round';
        if(visitors.some(p=>Math.abs(px-p.x-py+p.y)<.94&&px+py>p.x+p.y&&px+py-p.x-p.y<6))g.globalAlpha=.36;
        if(main)mast(light,armX/size,armY/size);
        else warning();
        g.restore();
      }});
    }
    for(const route of lines)for(const light of route.signals){
      const [x,y]=project(light.x,light.y);
      if(x< -6*scale||x>width+6*scale||y< -4*scale||y>height+9*scale)continue;
      marking(light);
      fixture(light,true);
      if(scale>14)fixture(light,false);
    }
  }
  const api={bind,outer,sideStreets,update,curbs,canCross,crossings,stepWalker,clearance,draw};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeSignals=api;
})(typeof window==='undefined'?globalThis:window);
