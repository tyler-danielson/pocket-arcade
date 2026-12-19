/* Short, friendly snowball matches along existing pedestrian routes. */
(function(root){
  'use strict';
  const {abs,hypot,min,max,sin,cos,PI}=Math;
  // Path index, distance of each thrower from the start of that sidewalk.
  // Use routes separate from shovel crews and signal-controlled crossings.
  const courts=[[2,.7,6.1],[4,3,8.6],[6,3.4,9.5],[15,5,11.5],[19,7.1,12.35]];
  const distance=(p,q)=>hypot(p.x-q.x,p.y-q.y);
  // Radius and top of each packed layer, including the snowball's edge.
  const layers=[{radius:.61,top:1.16},{radius:.51,top:1.67},{radius:.48,top:2.32}];
  const height=(b,t)=>1.48-.44*t+b.rise*4*t*(1-t);
  const arc=(p,q,d)=>({x:p.x,y:p.y,tx:q.x,ty:q.y,duration:.35+d*.069,rise:.36+d*.055});
  function facing(x,y){
    return abs(x)>abs(y)?(x>0?'se':'nw'):(y>0?'sw':'ne');
  }
  function fighter(p,player=-1){
    return {p,player,cooldown:0,hit:0,wind:0,follow:0,joined:0,score:0,
      cover:null,opened:false,check:0,rejoining:false,bend:null,duck:0};
  }
  function create({paths,world,tools,town,visible,g,project,getScale}){
    const players=[fighter(world.player,0),fighter(world.player2,1)];
    const pairs=courts.map(([index,a,b])=>{
      const route=paths[index],[x,y,u,v]=route,length=hypot(u-x,v-y);
      const dx=(u-x)/length,dy=(v-y)/length;
      const at=d=>({x:x+dx*d,y:y+dy*d});
      const team=[a,b].map((start,i)=>{
        const p={...at(start),index:index+i*3,moving:false,trailKey:i?{}:route};
        return {...fighter(p),start,sign:i?-1:1,room:i?length-b:a};
      });
      return {index,team,at,dx,dy,clock:-1.6,next:.15,turn:0,reply:0,active:false};
    });
    const people=new Map([...players,...pairs.flatMap(c=>c.team)].map(f=>[f.p,f]));
    const shots=[],bursts=[];
    let enabled=false;
    function reset(){
      for(const c of pairs)Object.assign(c,{clock:-1.6,next:.15,turn:0,reply:0,active:false});
      for(const f of people.values())Object.assign(f,fighter(f.p,f.player),{target:null,match:null});
      shots.length=bursts.length=0;
      enabled=false;
    }
    function eligible(f){
      return world.visitors.includes(f.p)&&!tools.held(f.player)&&visible(f.p.x,f.p.y);
    }
    // Keep throws on the same sidewalk. A short range also keeps both ends of
    // the exchange in view on the cabinet.
    function reachable(p,q,d){
      if(d<.85||d>8||!visible(q.x,q.y))return false;
      for(let i=0;i<d;i+=.45){
        const x=p.x+(q.x-p.x)*i/d,y=p.y+(q.y-p.y)*i/d;
        // A snowman can intercept a throw without hiding the opponent from aim.
        if(!town.sidewalk(x,y)||!world.canOccupyTerrain(x,y,.09,'street'))return false;
      }
      return true;
    }
    function nearest(i){
      const f=players[i];
      if(!enabled||!eligible(f))return null;
      let best=null,range=8.01;
      for(const c of pairs)if(c.active)for(const rival of c.team){
        const d=distance(f.p,rival.p);
        if(d<range&&reachable(f.p,rival.p,d)){best=rival;range=d;}
      }
      return best;
    }
    function aim(f,target,wind){
      const dx=target.p.x-f.p.x,dy=target.p.y-f.p.y;
      f.target=target;f.wind=f.duration=wind;
      f.facing=facing(dx,dy);f.side=dx>=dy?1:-1;
    }
    function toss(i){
      const f=players[i],target=nearest(i);
      if(!target||f.cooldown>0)return false;
      f.joined=8;f.cooldown=.72;f.match=target.match;
      aim(f,target,.17);
      return true;
    }
    function release(f){
      const target=f.target;
      f.target=null;f.follow=.23;
      const d=distance(f.p,target.p);
      if(d<.45||d>9||(target.player>=0&&!target.joined))return;
      if(f.cover&&!clearThrow(f.p,target.p,f.cover.m))return;
      if(f.player<0)f.opened=true;
      // Lock the landing point at release. Running sideways can dodge the shot.
      // Keep even a long throw below a finished snowman's hat.
      shots.push({...arc(f.p,target.p,d),from:f,target,age:0});
    }
    // The fighters preview the same arc and solid layers as live throws.
    function obstruction(b,start=0,end=1,only=null){
      if(!tools.snowmen.length||start>=end)return false;
      const dx=b.tx-b.x,dy=b.ty-b.y,lengthSq=dx*dx+dy*dy;
      let cover,first=Infinity;
      // Sweep the entire frame, including the last one before a player hit.
      // Use live layers so building or clearing cover mid-flight works too.
      for(const m of tools.snowmen){
        if(only&&m!==only)continue;
        const x=m.x-b.x,y=m.y-b.y;
        const center=(x*dx+y*dy)/lengthSq,sideSq=(x*dy-y*dx)**2/lengthSq;
        for(let i=0;i<m.stage;i++){
          const {radius,top}=layers[i];
          if(sideSq>radius*radius)break;
          const span=Math.sqrt((radius*radius-sideSq)/lengthSq);
          let enter=max(start,center-span);
          const exit=min(end,center+span);
          if(enter>exit||enter>=first)continue;
          if(height(b,enter)>top){
            // The arc bends down. Only a descending shot can clip the top
            // after entering above it. Solve height(b,t) = top on that leg.
            if(height(b,exit)>top)continue;
            const a=4*b.rise,v=a-.44;
            enter=(v+Math.sqrt(max(0,v*v+4*a*(1.48-top))))/(2*a);
          }
          if(enter<first){first=enter;cover=m;}
        }
      }
      return cover&&{cover,x:b.x+dx*first,y:b.y+dy*first,z:height(b,first)};
    }
    function intercept(b,start,end){
      const hit=obstruction(b,start,end);
      if(!hit)return false;
      b.hit=false;
      bursts.push({...hit,age:0,point:-1});
      return true;
    }
    function impact(ball){
      const {from,target,tx:x,ty:y}=ball;
      if(ball.hit===undefined)ball.hit=distance(target.p,{x,y})<.65&&(target.player<0||target.joined>0);
      const hit=ball.hit;
      if(!hit&&ball.age<ball.duration+.12)return false;
      if(hit){
        target.hit=.35;target.push=x-y>=ball.x-ball.y?1:-1;
        if(from.player>=0)from.score++;
      }
      bursts.push({x,y,z:hit?1.04:.13,age:0,point:hit?from.player:-1});
      return true;
    }
    function shields(m,p,q){
      // Check this particular snowman even if the rival has cover too.
      return !!obstruction(arc(q,p,distance(q,p)),0,1,m);
    }
    function clearThrow(p,q,m){
      const d=distance(p,q);
      return reachable(p,q,d)&&!obstruction(arc(p,q,d),0,1,m);
    }
    function walkable(a,b){
      const n=max(1,Math.ceil(distance(a,b)/.09));
      for(let i=1;i<=n;i++){
        const x=a.x+(b.x-a.x)*i/n,y=a.y+(b.y-a.y)*i/n;
        if(!town.sidewalk(x,y,.035)||!world.canOccupy(x,y,.26,'street'))return false;
      }
      return true;
    }
    // These are short trips within one sidewalk. A single bend lets a
    // fighter round a snowman without cutting through its base or the road.
    function approach(a,b){
      if(walkable(a,b))return b;
      const d=distance(a,b);
      if(!d)return null;
      for(const side of [1,-1,1.5,-1.5,2,-2]){
        const bend={x:(a.x+b.x)/2-(b.y-a.y)*side/d,y:(a.y+b.y)/2+(b.x-a.x)*side/d};
        if(walkable(a,bend)&&walkable(bend,b))return bend;
      }
      return null;
    }
    function move(p,q,dt,speed){
      const d=distance(p,q),t=d?min(1,speed*dt/d):1;
      p.moving=d>.001&&dt>0;
      if(p.moving)p.facing=facing(q.x-p.x,q.y-p.y);
      p.x+=(q.x-p.x)*t;p.y+=(q.y-p.y)*t;
      return t===1;
    }
    function firingSpot(hide,m,target,prefer=1){
      const dx=hide.x-m.x,dy=hide.y-m.y;
      let fallback;
      for(const offset of [1.14,-1.14,1.55,-1.55]){
        const side=offset*prefer;
        const peek={x:m.x+.73*dx-side*dy,y:m.y+.73*dy+side*dx};
        if(!walkable(hide,peek)||!clearThrow(peek,target.p,m))continue;
        if(!obstruction(arc(peek,target.p,distance(peek,target.p))))return peek;
        fallback??=peek; // Their shield can take the hit, never fire into our own.
      }
      return fallback;
    }
    function findCover(f,rival,target){
      let best,limit=3.45;
      for(const m of tools.snowmen){
        if(m.stage!==3||m===rival.cover?.m||distance(f.p,m)>3.4)continue;
        const q=target.p,d=distance(q,m);
        if(d<.8||d>7)continue;
        // Stand on the far side relative to the thrower. Allow a small
        // angle at the curb, but only if a return shot really hits cover.
        const angle=Math.atan2(m.y-q.y,m.x-q.x);
        for(const offset of [0,.25,-.25,.42,-.42]){
          const hide={x:m.x+.96*cos(angle+offset),y:m.y+.96*sin(angle+offset)};
          const gap=distance(f.p,hide);
          if(gap>=limit||!shields(m,hide,q))continue;
          const via=approach(f.p,hide);
          if(!via||!firingSpot(hide,m,target))continue;
          best={m,hide,via,rest:0,peek:null,throwAt:null,prefer:1,revision:world.snowRevision};
          limit=gap;
          break;
        }
      }
      return best;
    }
    function opponent(c,rival,f){
      const guests=players.filter(p=>p.match===c&&p.joined&&reachable(p.p,f.p,distance(f.p,p.p)));
      return guests.length?guests[c.reply%guests.length]:rival;
    }
    function leaveCover(f){
      f.cover=null;f.rejoining=true;f.bend=null;f.check=.45;
    }
    function rejoin(f,pos,dt){
      const {p}=f;
      // Finish a chosen turn before chasing the moving sidewalk position.
      if(f.bend&&!walkable(p,f.bend))f.bend=null;
      const next=f.bend||approach(p,pos);
      if(!next){p.moving=false;return;}
      if(next!==pos)f.bend=next;
      if(move(p,next,dt,2.2)){
        f.bend=null;
        f.rejoining=next!==pos;
      }
    }
    function useCover(c,f,rival,dt){
      f.check=max(0,f.check-dt);
      if(!c.active)f.opened=false;
      if(f.cover&&(!c.active||!tools.snowmen.includes(f.cover.m)||f.cover.m.stage!==3))leaveCover(f);
      // Open with a regular volley, then look for shelter between throws.
      if(!f.cover&&f.opened&&!f.rejoining&&!f.wind&&!f.follow&&!f.check&&tools.snowmen.length){
        f.check=.45;
        f.cover=findCover(f,rival,opponent(c,rival,f));
      }
      const plan=f.cover;
      if(!plan)return false;
      const {p}=f;
      if(plan.revision!==world.snowRevision){
        const next=plan.peek||plan.via;
        if(!walkable(p,next)||!walkable(next,plan.hide)){leaveCover(f);return false;}
        plan.revision=world.snowRevision;
      }
      if(plan.peek){
        if(plan.throwAt){
          if(move(p,plan.peek,dt,2.65)){
            aim(f,plan.throwAt,.34);
            plan.throwAt=null;
          }
          return true;
        }
        if(f.wind||f.follow>.12){p.moving=false;return true;}
        plan.peek=null;
        plan.via=plan.hide;
        plan.rest=0;
      }
      if(!move(p,plan.via,dt,2.25))return true;
      if(plan.via!==plan.hide){plan.via=plan.hide;return true;}
      p.moving=false;
      plan.rest+=dt;
      const target=opponent(c,rival,f),q=target.p;
      p.facing=facing(q.x-p.x,q.y-p.y);
      // A player can flank the snowman while the fighter is waiting.
      if(!f.check){
        f.check=.45;
        if(!shields(plan.m,p,q)){
          const next=findCover(f,rival,target);
          if(next)f.cover=next;
          else leaveCover(f);
        }
      }
      return true;
    }
    function stroll(c,dt){
      const watching=c.team.some(f=>visible(f.p.x,f.p.y));
      if(!watching){c.active=false;return;}
      const playing=players.some(f=>f.joined&&f.match===c);
      c.clock+=dt;
      if(c.clock>=28){c.clock-=28;c.next=.15;}
      c.active=c.clock>=0&&(c.clock<17||playing);
      // Extend the volley while a player is throwing. Twelve seconds is
      // four complete sidestep cycles, so nobody jumps at the repeat.
      if(playing&&c.clock>=16){c.clock-=12;c.next-=12;}
      for(const [i,f] of c.team.entries()){
        const {p,sign}=f;
        f.match=c;
        if(useCover(c,f,c.team[1-i],dt))continue;
        // Approach, exchange volleys, then stroll apart and turn around.
        const away=c.clock<0?-c.clock:max(0,min(c.clock-17,28-c.clock));
        const offset=min(f.room,away*1.22);
        const stride=max(0,sin((c.clock+sign*.93)*2*PI/3));
        const dodge=c.active?.85*min(1,c.clock,17-c.clock)*stride**3:0;
        const pos=c.at(f.start+sign*(dodge-offset));
        tools.detour(pos,paths[c.index],town.sidewalk);
        if(f.rejoining){rejoin(f,pos,dt);continue;}
        const step=(pos.x-p.x)*c.dx+(pos.y-p.y)*c.dy;
        p.moving=abs(step)>.001;
        const dir=c.active||!p.moving?sign:Math.sign(step);
        Object.assign(p,pos,{facing:facing(dir*c.dx,dir*c.dy)});
      }
      if(!c.active||c.clock<c.next||c.clock>15.2&&!playing)return;
      const i=c.turn%2,f=c.team[i],target=opponent(c,c.team[1-i],f);
      if(f.cover){
        const plan=f.cover;
        if(plan.rest<.38)return;
        plan.peek=firingSpot(plan.hide,plan.m,target,plan.prefer);
        plan.prefer*=-1;
        if(plan.peek)plan.throwAt=target;
        else leaveCover(f);
      }else aim(f,target,.44);
      c.turn++;
      if(target.player>=0)c.reply++;
      c.next=c.clock+1.42+(i?.24:0);
    }
    function tick(dt,on){
      if(!on){if(enabled)reset();return;}
      enabled=true;
      for(const f of players){
        f.joined=eligible(f)?max(0,f.joined-dt):0;
        if(!f.joined){f.target=null;f.wind=f.follow=0;}
      }
      for(const c of pairs)stroll(c,dt);
      for(const f of people.values()){
        const tucked=f.cover?.rest&&!f.cover.peek;
        f.duck=tucked?min(1,f.duck+dt*5):max(0,f.duck-dt*7);
        f.hit=max(0,f.hit-dt);f.follow=max(0,f.follow-dt);
        f.cooldown=max(0,f.cooldown-dt);
        if(f.wind>0){
          f.wind=max(0,f.wind-dt);
          if(!f.wind)release(f);
        }
      }
      for(let i=bursts.length-1;i>=0;i--)if((bursts[i].age+=dt)>.64)bursts.splice(i,1);
      for(let i=shots.length-1;i>=0;i--){
        const b=shots[i],start=b.age/b.duration;
        b.age+=dt;
        if(intercept(b,start,min(1,b.age/b.duration))||
          (b.age>=b.duration&&impact(b)))shots.splice(i,1);
      }
    }
    function ball(u,v,r){
      const fill=g.createRadialGradient(u-r*.3,v-r*.4,0,u,v,r);
      fill.addColorStop(0,'white');fill.addColorStop(.61,'#f0ffff');fill.addColorStop(1,'#92bcf0');
      g.beginPath();g.arc(u,v,r,0,2*PI);g.fillStyle=fill;g.fill();
      g.strokeStyle='#457ab6';g.lineWidth=max(1,.1*r);g.stroke();
    }
    function pose(p){
      if(!enabled)return null;
      const f=people.get(p);
      if(!f||!(f.wind||f.follow||f.hit||f.duck))return null;
      if(f.duck&&!f.wind&&!f.follow&&!f.hit){
        const side=p.facing==='nw'||p.facing==='sw'?-1:1;
        return {lean:side*.14*f.duck,facing:p.facing,duck:f.duck};
      }
      const throwing=f.wind||f.follow;
      const load=f.wind?f.wind/f.duration:0;
      const lean=f.hit?f.push*.2*f.hit/.35:f.side*(f.follow?.24*f.follow/.23:-.15*sin(load*PI));
      return {lean,facing:throwing?f.facing:p.facing,wind:f.wind,load,side:f.side};
    }
    function windup(pose,u,v,s){
      const t=1-pose.load;
      ball(u+pose.side*s*(.22-.53*sin(PI*t)+.15*t),v-s*(.62+.84*t),s*.15);
    }
    function flight(b){
      const t=min(1,b.age/b.duration);
      const x=b.x+(b.tx-b.x)*t,y=b.y+(b.ty-b.y)*t;
      const z=height(b,t)-max(0,b.age-b.duration)*7.6;
      return {item:{x,y},draw(){
        const s=getScale(),[u,v]=project(x,y,z),[a,h]=project(x,y);
        g.save();
        g.fillStyle='#25476f55';g.beginPath();g.ellipse(a,h,s*.16,s*.08,0,0,PI*2);g.fill();
        for(let i=1;i<=3;i++){
          const k=max(0,t-i*.034);
          const [tx,ty]=project(b.x+(b.tx-b.x)*k,b.y+(b.ty-b.y)*k,height(b,k));
          g.fillStyle='#e2fbff99';g.beginPath();g.arc(tx,ty,s*(.12-.025*i),0,2*PI);g.fill();
        }
        ball(u,v,s*.16);
        g.restore();
      }};
    }
    function splash(b){
      const [u,v]=project(b.x,b.y,b.z),s=getScale(),t=b.age/.64;
      g.save();g.globalAlpha=1-t*t;
      for(let i=0;i<15;i++){
        const a=i*2.4,d=s*(.12+t*(.52+(i%5)*.15));
        g.fillStyle=i%3?'#ffffff':'#a4dbff';g.beginPath();
        g.arc(u+cos(a)*d,v+sin(a)*d*.68+s*(t*t-.57*t),s*(1-t)*(.057+i%4*.021),0,2*PI);g.fill();
      }
      if(b.point>=0){
        const y=v-s*(1.1+t*.75);
        g.textAlign='center';g.font='900 '+max(12,s*.32)+'px sans-serif';
        g.lineWidth=3;g.strokeStyle='#183659';g.fillStyle=b.point?'#efb9ff':'#ffe072';
        const label='P'+(b.point+1)+' +1';
        g.strokeText(label,u,y);g.fillText(label,u,y);
      }
      g.restore();
    }
    function actors(list,drawPlayer){
      if(!enabled)return;
      for(const c of pairs){
        const slot=list.findIndex(a=>a.item?.trailKey===paths[c.index]);
        if(slot<0)continue;
        const [a,b]=c.team.map(({p})=>({item:p,draw:()=>drawPlayer(p,p.index%2===1,true)}));
        list[slot]=a;list.push(b);
      }
      for(const b of shots)list.push(flight(b));
      for(const b of bursts){
        // Keep the spray visible even when the far side takes the hit.
        const item=b.cover?{x:b.cover.x+.02,y:b.cover.y+.02}:{x:b.x+.35,y:b.y+.35};
        list.push({item,draw:()=>splash(b)});
      }
    }
    function hint(){
      if(!nearest(0))return '';
      const [a,b]=players;
      return a.joined||b.joined?'Throw snowball · P1 '+a.score+'  /  P2 '+b.score:'Snowball fight · P1 B  /  P2 O';
    }
    return {tick,reset,toss,pose,windup,actors,hint,players,pairs,shots,bursts};
  }
  const api={create};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeSnowballs=api;
})(typeof window==='undefined'?globalThis:window);
