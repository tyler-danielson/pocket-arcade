/* World-space snow for the street renderer. Heights are fractions of loose
   powder depth. A negative height is packed snow, a positive one is a ridge. */
(function(root){
  'use strict';
  const shovelKit=typeof module==='object'&&module.exports?require('./isometric-shovel.js'):root.ArcadeShovel;
  const RES=36,SPAN=4,N=RES*SPAN,LIMIT=56;
  const {min,max,floor,abs,sin,cos}=Math;
  const clamp=x=>min(1,max(0,x));
  const wrap=(v,w)=>v-w*floor(v/w);

  // Keep a sparse height field. Only touched pixels and their neighbours need
  // new lighting. Even an endless drive can use at most LIMIT patches.
  function field(){
    const tiles=new Map();
    const key=(i,j)=>i+','+j;
    let now=0,life=26;
    function tick(t,snowing){
      if(t<now)tiles.clear();
      now=t;life=snowing?24:65;
      for(const [id,b] of tiles)if(now-b.last>=life)tiles.delete(id);
    }
    function fade(age){return (1-clamp(age/life))**1.6;}
    function patch(i,j){
      const id=key(i,j);
      let b=tiles.get(id);
      if(!b){
        if(tiles.size>=LIMIT)tiles.delete(tiles.keys().next().value);
        b={i,j,heights:new Float32Array(N*N),left:N,top:N,right:0,bottom:0,epoch:now,bounds:[N,N,0,0]};
      }else if(b.last===now)return b;
      else{
        tiles.delete(id);
        // Bake in the age of existing prints before a fresh pass so old
        // tracks never pop back to full strength when a car returns.
        if(now-b.epoch>.75){
          const weight=fade(now-b.epoch),h=b.heights;
          for(let k=0;k<h.length;k++)h[k]*=weight;
          b.epoch=now;
          [b.left,b.top,b.right,b.bottom]=b.bounds;
        }
      }
      b.last=now;tiles.set(id,b);
      return b;
    }
    function height(x,y){
      const i=floor(x/N),j=floor(y/N);
      return tiles.get(key(i,j))?.heights[(y-j*N)*N+x-i*N]||0;
    }
    // A brush cuts a sole or tire into the surface. Repeated passes compact
    // the same rut, and only freshly displaced powder gets kicked into the air.
    function press(x,y,dx,dy,tire=0,phase=0){
      const cx=x*RES,cy=y*RES,r=tire?.24:.32;
      const l=floor(cx-r*RES),u=floor(cy-r*RES),h=floor(cx+r*RES),v=floor(cy+r*RES);
      let moved=0;
      for(let j=floor(u/N);j<=floor(v/N);j++)for(let i=floor(l/N);i<=floor(h/N);i++){
        const b=patch(i,j),a=b.heights;
        const x0=max(0,l-i*N),y0=max(0,u-j*N),x1=min(N-1,h-i*N),y1=min(N-1,v-j*N);
        b.left=min(b.left,max(0,x0-1));b.top=min(b.top,max(0,y0-1));
        b.right=max(b.right,min(N,x1+2));b.bottom=max(b.bottom,min(N,y1+2));
        b.bounds[0]=min(b.bounds[0],b.left);b.bounds[1]=min(b.bounds[1],b.top);
        b.bounds[2]=max(b.bounds[2],b.right);b.bounds[3]=max(b.bounds[3],b.bottom);
        for(let py=y0;py<=y1;py++)for(let px=x0;px<=x1;px++){
          const ax=(px+i*N+.5-cx)/RES,ay=(py+j*N+.5-cy)/RES;
          const f=ax*dx+ay*dy,w=ay*dx-ax*dy,k=py*N+px;
          // Rounded toe, narrower heel and a gap through the arch.
          const q=tire?(f/.112)**2+(w/tire)**2:
            min(((f-.064)/.116)**2+(w/.089)**2,((f+.112)/.06)**2+(w/.074)**2);
          if(q>=3.05)continue;
          const grit=((px*1717+py*7919+px*py*977)&255)/255;
          if(q<1){
            const ridges=tire?abs(w)<.012?.57:wrap((f+phase+abs(w)*.71)*7,1)<.28?.6:1:
              (f>.018&&wrap(f*19.5,1)<.32)?.67:1;
            const cut=-clamp((1-q)*3.6)*ridges*(.89+grit*.11);
            const displaced=max(0,a[k]-cut);
            moved+=displaced;
            a[k]-=displaced;
          }else{
            const edge=1-abs(q-1.88)*.94;
            if(edge>0&&a[k]>=0){
              const rim=edge*(.29+.32*grit)*(tire?abs(w)/tire*.7:1);
              a[k]=max(a[k],rim);
            }
          }
        }
      }
      return moved;
    }
    function shade(b){
      const a=b.heights;
      if(!b.ctx){
        const canvas=document.createElement('canvas');
        canvas.width=canvas.height=N;
        b.ctx=canvas.getContext('2d');b.image=b.ctx.createImageData(N,N);
      }
      const data=b.image.data;
      for(let y=b.top;y<b.bottom;y++)for(let x=b.left;x<b.right;x++){
        const k=y*N+x,z=a[k],p=k*4;
        const left=x?a[k-1]:height(b.i*N-1,b.j*N+y);
        const right=x<N-1?a[k+1]:height((b.i+1)*N,b.j*N+y);
        const up=y?a[k-N]:height(b.i*N+x,b.j*N-1);
        const down=y<N-1?a[k+N]:height(b.i*N+x,(b.j+1)*N);
        // Cool occlusion in the print and a bright lip facing the sky.
        const light=(down-up)*.57+(right-left)*.27+z*(z<0?.62:1.4);
        data[p]=light>0?252:24;data[p+1]=light>0?254:57;data[p+2]=light>0?255:94;
        data[p+3]=abs(light)*234;
      }
      b.ctx.putImageData(b.image,0,0,b.left,b.top,b.right-b.left,b.bottom-b.top);
      b.left=b.top=N;b.right=b.bottom=0;
    }
    function draw(g,visible){
      g.save();
      for(const b of tiles.values()){
        const x=b.i*SPAN,y=b.j*SPAN;
        if(!visible(x+SPAN/2,y+SPAN/2,SPAN))continue;
        if(b.right>b.left)shade(b);
        g.globalAlpha=fade(now-b.epoch);
        const [l,t,r,d]=b.bounds;
        g.drawImage(b.ctx.canvas,l,t,r-l,d-t,x+l/RES,y+t/RES,(r-l)/RES,(d-t)/RES);
      }
      g.restore();
    }
    return {press,tick,draw,clear:()=>tiles.clear(),get size(){return tiles.size;},
      at:(x,y)=>height(floor(x*RES),floor(y*RES))};
  }

  // A seamless, seeded bed of wind-scoured powder, fixed to map coordinates.
  function blanket(g){
    const canvas=document.createElement('canvas'),edge=384;
    canvas.width=canvas.height=edge;
    const c=canvas.getContext('2d'),image=c.createImageData(edge,edge),pixels=image.data;
    let seed=53;
    const noise=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)-.5;
    const lattice=Float32Array.from({length:128*128},noise);
    function sample(x,y,period){
      const u=floor(x),v=floor(y),a=x-u,b=y-v;
      const i=u%period,j=v%period,l=(u+1)%period,m=(v+1)%period;
      return (lattice[i+j*128]*(1-a)+lattice[l+j*128]*a)*(1-b)+
        (lattice[i+m*128]*(1-a)+lattice[l+m*128]*a)*b;
    }
    for(let y=0;y<edge;y++)for(let x=0;x<edge;x++){
      const k=(x+y*edge)*4;
      const drift=sample(x/64,y/64,6)+.56*sample(x/16,y/16,24)+.29*sample(x/4,y/4,96);
      const grain=noise(),c=drift*23+grain*15;
      pixels[k]=218+c;pixels[k+1]=237+c;pixels[k+2]=251+c;
      pixels[k+3]=214+drift*69+grain*19;
    }
    c.putImageData(image,0,0);
    return g.createPattern(canvas,'repeat');
  }

  function create({g,project,getScale,world={}}){
    const tools=shovelKit.create({g,project,getScale,world,puff});
    let blades=new WeakMap(),paths=new WeakMap(),onSnow=false;
    const map=field(),powder=[];
    let history=new WeakMap(),time=0,active=false,falling=false,pattern,flakes;
    function visible(x,y,pad){
      const [u,v]=project(x,y),r=getScale()*pad;
      return u>=-r&&v>=-r&&u<=g.canvas.clientWidth+r&&v<=g.canvas.clientHeight+r;
    }
    function reset(){
      history=new WeakMap();powder.length=0;map.clear();tools.reset();active=false;
      paths=new WeakMap();blades=new WeakMap();onSnow=falling=false;
    }
    function tick(now,outdoors,covered,snowing,reduced){
      const dt=covered&&snowing&&falling?max(0,now-time):0;
      tools.update(covered,reduced,dt);
      falling=covered&&snowing;
      if(!covered){if(active||map.size||onSnow)reset();return;}
      if(!outdoors&&onSnow){paths=new WeakMap();blades=new WeakMap();}
      onSnow=outdoors;
      time=now;
      const moving=outdoors&&!reduced&&getScale()>=14;
      if(!moving&&active){history=new WeakMap();powder.length=0;}
      active=moving;
      map.tick(now,falling);
      if(reduced)map.clear();
      while(powder.length&&time-powder[0].t>.55)powder.shift();
    }
    function puff(x,y,dx,dy,count,side){
      if(getScale()<22||tools.snow.at(x,y)<.06)return;
      for(let j=0;j<count&&powder.length<116;j++){
        const seed=x*7.75+y*2.324+time*3.917+j*2.39;
        const sideways=(side||((j&1)?1:-1))*(.49+.42*sin(seed));
        const back=.46+.42*cos(seed*4);
        powder.push({x,y,t:time,vx:-dx*back-dy*sideways,vy:-dy*back+dx*sideways,
          vz:1.2+.87*sin(seed*2.45),r:.036+.018*cos(seed)});
      }
    }
    // Use actual movement, independent of the decorative footprint cadence.
    // A stopped pedestrian, player warp or new vehicle has no swept path.
    function contact(id,x,y,half,vehicle=false){
      const a=paths.get(id);
      if(a&&time-a.t<.28){
        const d=Math.hypot(x-a.x,y-a.y);
        if(d<.075)return;
        if(d<(vehicle?2.4:1.12)){
          const moved=tools.snow.cross(a.x,a.y,x,y,half,vehicle);
          if(active&&moved>.001){
            const dx=(x-a.x)/d,dy=(y-a.y)/d;
            for(const side of [-1,1])puff(x-side*dy*half,y+side*dx*half,dx,dy,vehicle?4:3,side);
          }
        }
      }
      paths.set(id,{x,y,t:time});
    }
    function step(p){
      if(!visible(p.x,p.y,1))return;
      // Procedural pedestrians are recreated every frame, their route is stable.
      const id=p.trailKey||p;
      if(p.moving)contact(id,p.x,p.y,.295);
      else paths.set(id,{x:p.x,y:p.y,t:time});
      if(!active)return;
      let a=history.get(id);
      if(!a||time-a.t>.28||!p.moving){
        if(!a)a={side:1};
        a.x=p.x;a.y=p.y;a.t=time;history.set(id,a);return;
      }
      a.t=time;
      const u=p.x-a.x,v=p.y-a.y,d=Math.hypot(u,v);
      if(d<.43)return;
      if(d<1.12){
        const dx=u/d,dy=v/d;
        for(let offset=0;offset<=d-.43;offset+=.43){
          const stance=a.side*(.111+.015*sin(a.x*4.12+a.y*2.54));
          const x=a.x-dy*stance,y=a.y+dx*stance;
          const yaw=.093*a.side+.049*sin(x*6+y*2);
          const fresh=map.press(x,y,dx*cos(yaw)-dy*sin(yaw),dy*cos(yaw)+dx*sin(yaw));
          if(fresh>12)puff(x,y,dx,dy,p.index===undefined?10:4,0);
          a.x+=dx*.43;a.y+=dy*.43;a.side*=-1;
        }
      }else{a.x=p.x;a.y=p.y;}
    }
    // Sweep at the moldboard, including the outside tip on bends. A fresh
    // sample after teleporting or returning from indoors never cuts a chord.
    function plow(car){
      const {dx,dy}=car.pos,reach=2.95*car.size,half=1.71*car.size;
      const x=car.pos.x+dx*reach,y=car.pos.y+dy*reach;
      if(!visible(x,y,half+2))return;
      const a=blades.get(car),d=a?Math.hypot(x-a.x,y-a.y):0;
      if(a&&time-a.t<.3&&d<2.4){
        if(d<.1)return;
        const n=Math.ceil((d+half*Math.hypot(dx-a.dx,dy-a.dy))/.14);
        let moved=0;
        for(let k=1;k<=n;k++){
          const f=k/n,u=a.dx+(dx-a.dx)*f,v=a.dy+(dy-a.dy)*f,r=Math.hypot(u,v);
          if(r>.5)moved+=tools.snow.plow(a.x+(x-a.x)*f,a.y+(y-a.y)*f,u/r,v/r,half);
        }
        if(moved>.006){
          for(const side of [-1,1]){
            puff(x-side*half*dy,y+side*half*dx,-dx,-dy,side>0?7:3,-side);
          }
        }
      }
      blades.set(car,{x,y,dx,dy,t:time});
    }
    function wheels(car){
      const {x,y,dx,dy}=car.pos;
      if(!visible(x,y,car.half+car.width+1))return;
      if(!car.plow)contact(car,x+car.half*.91*dx,y+car.half*.91*dy,car.width,true);
      // Twin contact paths at the rear axle. Interpolate by distance, including
      // bends and slow starts, so low frame rates cannot leave dotted ruts.
      const offset=car.half*.59,ax=x-dx*offset,ay=y-dy*offset;
      const a=history.get(car);
      if(!a||time-a.t>.28||Math.hypot(ax-a.x,ay-a.y)>1.4){
        history.set(car,{x:ax,y:ay,dx,dy,t:time,phase:0});return;
      }
      a.t=time;
      const u=ax-a.x,v=ay-a.y,d=Math.hypot(u,v);
      if(d<.058)return;
      const steps=Math.ceil(d/.082),width=car.width*.8;
      for(let n=1;n<=steps;n++){
        const f=n/steps,hx=a.dx+(dx-a.dx)*f,hy=a.dy+(dy-a.dy)*f;
        for(const side of [-1,1]){
          const px=a.x+u*f-side*hy*width,py=a.y+v*f+side*hx*width;
          const cut=map.press(px,py,hx,hy,car.bus?.132:.105,a.phase+d*f);
          if(cut>7&&n===steps&&sin(a.phase*19)>.15)puff(px,py,hx,hy,2,side);
        }
      }
      a.x=ax;a.y=ay;a.dx=dx;a.dy=dy;a.phase+=d;
    }
    function follow(actors,lines){
      if(!onSnow)return;
      // Use the same foot positions for tracks and for reserving build sites.
      tools.pedestrians.length=0;
      for(const {item} of actors)if(item&&typeof item.moving==='boolean'){
        if(item.trailKey||item.stops)tools.pedestrians.push(item);
        step(item);
      }
      if(!active)return;
      for(const route of lines)for(const car of route.vehicles){
        if(car.plow)plow(car);
        wheels(car);
      }
    }
    function ground(mask,drifts){
      const s=getScale();
      if(s<8||typeof document==='undefined')return;
      const [ox,oy]=project(0,0),w=g.canvas.clientWidth,h=g.canvas.clientHeight;
      const u=(w/2-ox)/s,v=(h/2-oy)*Math.sqrt(3)/s;
      const x=(u+v)/2,y=(v-u)/2,r=(w+h*Math.sqrt(3))/(4*s)+1;
      pattern??=blanket(g);
      g.save();
      if(mask)mask(x,y,r);
      tools.snow.draw(g,x,y,r,()=>{
        g.save();g.scale(1/32,1/32);g.fillStyle=pattern;
        g.globalAlpha=clamp((s-8)/12)*(.87+.13*clamp((tools.snow.bed-.32)/.18));
        g.fillRect((x-r)*32,(y-r)*32,64*r,64*r);g.restore();
        drifts();
        if(active)map.draw(g,visible);
      });
      g.restore();
    }
    function spray(){
      if(!active||!powder.length)return;
      const s=getScale();
      g.save();g.fillStyle='#f6fcff';
      for(const p of powder){
        const t=time-p.t,z=t*(p.vz-4.9*t);
        if(z<=0)continue;
        const [x,y]=project(p.x+p.vx*t,p.y+p.vy*t,z);
        g.globalAlpha=.88*clamp(1-2.35*t);
        g.beginPath();g.arc(x,y,p.r*s*(1-.75*t),0,Math.PI*2);g.fill();
      }
      g.restore();
    }

    // Three depths of snow with shared gusts, individual flutter and soft
    // out-of-focus flakes close to the camera. No change to game lighting.
    function snowfall(){
      const w=g.canvas.clientWidth,h=g.canvas.clientHeight,s=getScale();
      const [ox,oy]=project(0,0),scale=min(s,72);
      if(!flakes&&typeof document!=='undefined'){
        flakes=[.57,.42,.16].map(core=>{
          const canvas=document.createElement('canvas');
          canvas.width=canvas.height=32;
          const ctx=canvas.getContext('2d'),gradient=ctx.createRadialGradient(16,16,0,16,16,16);
          gradient.addColorStop(0,'#ffffff');gradient.addColorStop(core,'#f8fdffeb');
          gradient.addColorStop(.8,'#def3ff40');gradient.addColorStop(1,'#cae7ff00');
          ctx.fillStyle=gradient;ctx.fillRect(0,0,32,32);
          return canvas;
        });
      }
      const n=min(390,Math.ceil(w*h/4020)),gust=1.17*sin(time*.81)+.26*sin(time*2.12);
      for(let i=0;i<n;i++){
        const layer=i%13===0?2:i%3===0?1:0;
        const seed=i*1.618034,depth=.66+layer*.31+.16*sin(seed*11);
        const drift=time*.61+gust+.35*cos(time*1.57+seed)+.25*sin(time*.81+seed*3);
        const fall=time*(1.26+.54*sin(seed*8))+.15*sin(time*1.86+seed);
        const x=wrap(ox*depth+seed*143.815+drift*scale*depth,w+48)-24;
        const y=wrap(oy*depth+seed*81.239+fall*scale*depth,h+48)-24;
        const r=max(1.2,scale*(layer===0?.042:layer===1?.074:.145)*(.86+.32*cos(seed*7)));
        g.globalAlpha=(layer===0?.67:layer===1?.94:.55)*(.88+.12*sin(time*2+seed));
        if(flakes)g.drawImage(flakes[layer],x-r,y-r,r*2,r*2);
        else{g.beginPath();g.ellipse(x,y,r,r,0,0,Math.PI*2);g.fill();}
      }
    }
    return {tick,reset,follow,ground,spray,snowfall,map,tools,get particles(){return powder.length;}};
  }
  const api={create,field};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeSnow=api;
})(typeof window==='undefined'?globalThis:window);
