/* Outdoor calendar and simulated weather. Keep effects out of collision and navigation. */
(function(root){
  'use strict';
  const tau=Math.PI*2;
  const models={"frostpine":[0.78,0.78,4.88,3.68],
    "festivefir":[1.8,1.8,5.77,4.65],
    "snowpal":[1.61,1.21,2.33,2.94],
    "harvest":[1.62,1.01,1.26],
    "tulips":[1.61,0.89,1.48],
    "sunflowers":[1.62,0.89,2.04],
    "snowmaple":[1.8,1.8,5.83,5.37],
    "wreath":[1.02,0.25,1.21,1.6]};
  const palettes={
    winter:{ground:'#abc5d2',garden:'#c2dbe6',accent:'#f4fbff',box:'snowpal',lights:['#ff6861','#ffe782','#53ffd2','#9fbeff']},
    spring:{ground:'#669965',garden:'#78ad67',accent:'#ffd9e3',box:'tulips',lights:['#ffa4cc','#fff5ad','#bda2ff','#87efcb']},
    summer:{ground:'#527756',garden:'#427c56',accent:'#b0d05f',box:'sunflowers',lights:['#ff6659','#ffda53','#50e0e5','#fff5c5']},
    fall:{ground:'#937048',garden:'#b0854d',accent:'#ffc54e',box:'harvest',lights:['#ffad36','#ff723f','#c893ff','#ffe56f']}
  };
  const cycles={
    winter:['snow','clear','breeze','snow','clear','snow'],
    spring:['clear','rain','breeze','clear','breeze','rain'],
    summer:['clear','breeze','clear','rain','clear','clear'],
    fall:['breeze','clear','rain','breeze','clear','breeze']
  };
  function conditions(settings={},date=new Date()){
    const calendar=settings.local_date?.match?.(/^(\d{4})-(0[1-9]|1[012])-([0-2]\d|3[01])$/);
    const [year,month,day]=calendar?calendar.slice(1).map(Number):[date.getFullYear(),date.getMonth()+1,date.getDate()];
    const minute=Number.isFinite(settings.minute)?settings.minute:date.getHours()*60+date.getMinutes();
    const season=Object.hasOwn(palettes,settings.town_season)?settings.town_season:
      ['winter','spring','summer','fall'][Math.floor(month%12/3)];
    // A shared schedule survives reloads, works offline and never controls game access.
    const index=Math.floor(Date.UTC(year,month-1,day)/86400000)*5+Math.floor(minute/15);
    const weather=['breeze','clear','rain','snow'].includes(settings.town_weather)?settings.town_weather:
      cycles[season][(index%6+6)%6];
    return {season,weather};
  }
  function tree(key,x,y,season){
    const n=Math.abs(Math.round(11*x+17*y));
    if(key==='evergreen')return season==='winter'?(n%8?'frostpine':'festivefir'):key;
    if(!['sakura','tree','maple','linden'].includes(key))return key;
    if(season==='winter')return ['festivefir','snowmaple','frostpine'][n%3];
    if(season==='spring')return n%3===1?'linden':'sakura';
    if(season==='fall')return n%5?'maple':'linden';
    return key==='tree'?key:'linden';
  }
  function create({g,world,day,project,getScale,plane,glow}){
    let state=conditions(),palette=palettes[state.season],time=0,still=false;
    const tracks=[],feet=[null,null];
    const {cos,sin}=Math;
    const width=()=>g.canvas.clientWidth,height=()=>g.canvas.clientHeight;
    const wrap=(x,m)=>x-m*Math.floor(x/m);
    const visible=(x,y,r)=>x>=-r&&y>=-r&&x<=width()+r&&y<=height()+r;
    function update(settings){
      const next=conditions(settings);
      if(state.season===next.season&&state.weather===next.weather)return;
      state=next;palette=palettes[state.season];tracks.length=0;feet.fill(null);
    }
    function tick(now,reduced){
      still=reduced;time=reduced?0:now;
      if(world.area!=='street'||reduced||state.season!=='winter'){
        if(tracks.length||feet[0]){tracks.length=0;feet.fill(null);}
        return;
      }
      while(tracks.length&&now-tracks[0].t>8)tracks.shift();
      if(!world.together) feet[1]=null;
      for(const [i,p] of world.visitors.entries()){
        const a=feet[i];
        if(!a){feet[i]={x:p.x,y:p.y,side:1};continue;}
        const u=p.x-a.x,v=p.y-a.y,d=Math.hypot(u,v);
        if(d<.41)continue;
        if(d<1.4&&p.moving){
          tracks.push({x:p.x-u-v/d*a.side*.108,y:p.y-v+u/d*a.side*.108,angle:Math.atan2(v,u),t:now});
        }
        feet[i]={x:p.x,y:p.y,side:-a.side};
      }
    }
    function oval(x,y,a,b,c,angle=0){
      g.beginPath();g.ellipse(x,y,a,b,angle,0,tau);g.fillStyle=c;g.fill();
    }
    function model(key,x,y){
      if(key==='planter')return palette.box;
      if(key==='cherries'&&state.season==='winter')return 'festivefir';
      if(key==='topiary'&&state.season==='winter')return 'festivefir';
      return tree(key,x,y,state.season);
    }
    // Small clusters sit within existing scenery footprints. Let the original
    // item determine occlusion, even if the seasonal silhouette is different.
    function floor(props){
      const s=getScale();
      if(s<8)return;
      const cold=state.season==='winter', wet=state.weather==='rain';
      g.save();
      for(const {x,y,key,w,h} of props){
        const woody=['sakura','tree','linden','maple','evergreen'].includes(key);
        if(!woody&&!['bellpost','lantern','streetlight','planter','rosebench','stadium','sagehome','porchhome','aspenhome','picnic'].includes(key))continue;
        if(!visible(...project(x,y),s*4))continue;
        if(cold){
          const r=woody?1.29:.51;
          oval(x,y,Math.max(w*.56,r),Math.max(h*.54,r*.78),'#e2f2ffaa');
          for(let i=0;i<7;i++){
            const u=cos(i*2.2+x),v=sin(i*2.2+x);
            oval(x+u*Math.max(w*.43,r),y+v*Math.max(h*.42,r*.74),r*.47,r*.29,'#e3f4ffbf',i);
          }
        }else if(woody&&key!=='evergreen'&&state.season!=='summer'){
          for(let i=0;i<24;i++){
            const a=2.404*i+x,r=.91+(i*1.642%1.713);
            oval(x+r*cos(a),y+r*sin(a),.107,.054,
              i%3?palette.accent:state.season==='fall'?'#d56826':'#ff9dca',a*1.4);
          }
        }
        if(wet&&['bellpost','lantern','streetlight'].includes(key)){
          oval(x+.23,y+.42,.98,.51,'#6588b75e');
          for(let i=-2;i<=2;i++)oval(x+.26+i*.12,y+.51-i*.16,.36,.024,'#d8f3ff66',.67);
        }
      }
      for(const p of tracks){
        g.globalAlpha=Math.max(0,.46*(1-(time-p.t)/8));
        oval(p.x,p.y,.129,.069,'#20364c',p.angle);
      }
      g.restore();
    }
    // Place the lights in a vertical world plane so they foreshorten and
    // inherit the facade's opacity when a player walks behind it.
    function swag(x,y,z,length,scale=1,side='front'){
      const lamps=day?.light.lamps||0;
      plane(x,y,z,side,()=>{
        g.scale(scale,scale);
        const count=Math.round(length/.32),bunting=state.season!=='winter';
        g.beginPath();g.moveTo(-length/2,0);
        g.quadraticCurveTo(0,.71,length/2,0);
        g.strokeStyle=bunting?'#eddaab':'#194a3b';g.lineWidth=bunting?.038:.087;g.stroke();
        for(let j=1;j<count;j++){
          const t=j/count,u=(t-.5)*length,v=1.42*t*(1-t);
          const c=palette.lights[j%4];
          if(bunting){
            g.beginPath();g.moveTo(u-.126,v);g.lineTo(u+.126,v);g.lineTo(u+.029*sin(2*time+j*.21),v+.256);
            g.closePath();g.fillStyle=c;g.fill();
          }else{
            if(lamps>.05)glow(u,v+.064,.35,c);
            oval(u,v+.067,.058,.088,c);
          }
        }
      });
    }
    function decorate(key,x,y,k,sprite){
      if(getScale()<10)return;
      if(['lantern','streetlight','bellpost'].includes(key)){
        if(state.season==='winter'){
          sprite('wreath',x+.059,y+.127,key==='bellpost'?1.89:2.02,key==='bellpost'?.77:1);
        }else if(key==='bellpost'||key==='lantern'){
          // A swallowtail banner on the side of the lamp, below its globe.
          plane(x,y+.084,2.97,'front',()=>{
            g.fillStyle='#372844';g.fillRect(-.86,0,.91,.054);
            g.fillStyle=palette.lights[1];
            g.beginPath();g.moveTo(-.79,.055);g.lineTo(-.165,.055);g.lineTo(-.165,1.024);
            g.lineTo(-.477,.867);g.lineTo(-.79,1.024);g.fill();
            g.translate(-.48,.46);g.fillStyle=palette.lights[0];
            if(state.season==='fall'){
              g.beginPath();g.moveTo(0,-.275);g.lineTo(.086,-.102);g.lineTo(.217,-.14);
              g.lineTo(.175,.11);g.lineTo(0,.221);g.lineTo(-.175,.11);g.lineTo(-.217,-.14);g.lineTo(-.086,-.102);g.fill();
            }else{
              for(let j=0;j<8;j++)oval(.137*cos(j*tau/8),.137*sin(j*tau/8),.101,.053,palette.lights[0],j*tau/8);
              oval(0,0,.093,.093,'#fff8d0');
            }
          });
        }
      }
      if(key==='arcade'||key==='pizza'){
        const w=key==='arcade'?8.4:6.44;
        if(state.season==='winter'){
          const snow=(day?.light.night||0)>.52?'#93afd0':'#effaff';
          // The roof has a ventilation unit on the west half. Keep it visible.
          plane(x,y,5.96*k,'floor',()=>{
            g.scale(k,k);g.fillStyle=snow;g.globalAlpha*=.72;
            g.beginPath();g.rect(-w/2,-4.64,w,4.67);
            g.rect(-2.32,-3.09,2.02,1.42);g.fill('evenodd');
            g.globalAlpha*=.76;
            for(let j=0;j<20;j++)oval((j/20-.48)*w,.025,.28,.085+.065*sin(j*8),snow);
          });
          plane(x,y,3.97*k,'floor',()=>{
            g.scale(k,k);g.globalAlpha*=.89;g.fillStyle=snow;
            g.fillRect(-w/2,.11,w,.71);
          });
        }
        for(const sign of [-1,1])swag(x+sign*w*.25*k,y+.12*k,5.84*k,w/2,k);
      }
      if(key==='home')swag(x,y+.13,4.47,7.95);
      if(key==='festivefir'&&day?.light.lamps){
        const [u,v]=project(x,y,5.14*k);
        glow(u,v,getScale()*k*1.12,'#ffd66a');
      }
    }
    function displays(actors,sprite,branches,venues){
      if(getScale()<9)return;
      function set(x,y,k){
        if(!visible(...project(x,y),4*getScale()))return;
        actors.push({item:{x,y},draw:()=>{
          g.save();
          if(world.visitors.some(p=>x+y>p.x+p.y&&x+y-p.x-p.y<3.6&&Math.abs(x-y-p.x+p.y)<1.36))g.globalAlpha=.36;
          sprite(palette.box,x,y,0,k);g.restore();
        }});
      }
      for(const {scale,point} of branches)set(point.x-2.62*scale,point.y+.49,.93*scale);
      for(const venue of Object.values(venues)){
        if(!venue.harbor)continue;
        const {x,y}=venue.step;
        if(venue.alongX===false)set(x+.33,y+2.17,.73);
        else set(x-2.15,y+.42,.8);
      }
    }
    // Ripples are painted before actors. Unlike the falling drops, these
    // follow the ground when the camera moves.
    function precipitation(){
      const w=width(),h=height(),s=getScale();
      if(s<9||state.weather!=='rain')return;
      const [ox,oy]=project(0,0);
      g.save();g.strokeStyle='#bce8ff';g.lineWidth=Math.max(.83,.026*s);
      for(let i=0;i<Math.min(114,w*h/13500);i++){
        const t=time*(1.37+(i%7)*.082)+i*.853,cycle=Math.floor(t),phase=t-cycle;
        if(phase>.6)continue;
        const x=wrap(ox+(i*137.531+cycle*4.79)*s,w),y=wrap(oy+(i*39.113+cycle*5.43)*s,h);
        g.globalAlpha=(.6-phase)*.82;
        g.beginPath();g.ellipse(x,y,s*phase*.63,s*phase*.31,0,0,tau);g.stroke();
      }
      g.restore();
    }
    function finish(){
      const w=width(),h=height(),s=getScale();
      if(s<9)return;
      const {weather,season}=state,night=day?.light.night||0;
      const rain=weather==='rain',snow=weather==='snow',wind=weather==='breeze';
      const bugs=season==='summer'&&night>.23&&!snow&&!rain;
      g.save();
      if(rain||snow){
        const shade=g.createLinearGradient(0,0,0,h);
        shade.addColorStop(0,rain?'#20346152':'#bae5fe35');
        shade.addColorStop(1,rain?'#37507b21':'#d5e9ff09');
        g.fillStyle=shade;g.fillRect(0,0,w,h);
      }
      if(still){g.restore();return;}
      const [ox,oy]=project(0,0);
      const area=Math.min(1.7,w*h/1350000);
      const count=area*(rain?217:snow?144:wind?48:bugs?17:season==='spring'||season==='fall'?9:0);
      const colors=season==='fall'?['#ffd34d','#ed7534','#ffaf46','#cf4825']:
        season==='spring'?['#ffb9d4','#fff2e4','#ffddea']:['#add673','#78b858','#e4dc8f'];
      for(let i=0;i<count;i++){
        const seed=i*1.314716+2,depth=.51+wrap(seed,1)*.67,t=time*(.78+wrap(i*2.634,1)*.41);
        const drift=wind?3.37:rain?-3.8:.62;
        const speed=bugs?-.39:rain?17.9:snow?1.16:.71;
        const dx=rain?0:.42*sin(t*1.35+seed),dy=rain||snow?0:.45*cos(t*2.37+seed);
        const x=wrap(ox*depth+(seed*9.17+t*drift+dx)*s*depth,w+48)-24;
        const y=wrap(oy*depth+(seed*5.155+t*speed+dy)*s*depth,h+60)-30;
        const size=Math.min(60,s)*depth;
        g.globalAlpha=Math.min(1,(rain?.39:.85)*depth);
        if(rain){
          g.strokeStyle='#caeaff';g.lineWidth=Math.max(.85,size*.026);
          g.beginPath();g.moveTo(x,y);g.lineTo(x-.104*size,y+.48*size);g.stroke();
        }else if(snow||season==='winter'){
          const r=Math.max(.76,size*.05);
          oval(x,y,r,r,'#f9fdff');
        }else if(bugs){
          g.globalAlpha*=.5+.5*sin(1.57*t+seed);
          glow(x,y,size*.35,'#fff46a');oval(x,y,size*.042,size*.042,'#fffdb5');
        }else{
          oval(x,y,size*.105,size*(.024+.033*Math.abs(sin(2*t+seed))),colors[i%colors.length],t*1.6+seed);
        }
      }
      g.restore();
    }
    return {update,tick,floor,model,decorate,displays,precipitation,finish,
      get state(){return state;},get palette(){return palette;},get winter(){return state.season==='winter';}};
  }
  const api={create,conditions,tree,models};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeSeasons=api;
})(typeof window==='undefined'?globalThis:window);
