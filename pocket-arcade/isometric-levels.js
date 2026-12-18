/* Themed arcade floors. Room assignments never change a game's library metadata. */
(function(root){
  'use strict';
  const levels=[
    {id:'arcade',name:'The concourse',code:'1F',color:'#ffd184'},
    {id:'sky',name:'Sky Deck',code:'2F',color:'#7ef6ff'},
    {id:'underground',name:'Underground',code:'B1',color:'#ff81c7'}
  ];
  const themes=[
    ['tokens','Token Row','arcade','#ffd072','Coin-op classics & high scores'],
    ['puzzle','Puzzle Garden','arcade','#8af0a2','Puzzles, strategy & trivia'],
    ['race','Turbo Circuit','sky','#ff8152','Racing & time trials'],
    ['sports','Overtime','sky','#83c7ff','Sports & competition'],
    ['power','Voltage','underground','#ff69c2','Fighters, shooters & action'],
    ['caves','Crystal Caves','underground','#82f2e7','Platformers & adventures']
  ].map(([id,name,level,color,summary])=>({id,name,level,color,summary}));

  function theme(game){
    const tags=[game.genre,game.genreId].join(' ').toLowerCase();
    const title=(game.shortName||game.name||'').toLowerCase();
    if(/racing|driving|motorsport/.test(tags)||/kart|cruis.?n|wave race|f-zero|road rash|outrun/.test(title))return 'race';
    if(/sports|basketball|baseball|football|hockey|soccer/.test(tags)||/nba|nhl|nfl|world cup|tony hawk|tape to tape/.test(title))return 'sports';
    if(/puzzle|quiz|strategy|simulation/.test(tags)||/peggle|tetris|2048|puzzle bobble|bust.a.move|trivia/.test(title))return 'puzzle';
    if(/platform|adventure|role playing|rpg/.test(tags)||/crash bandicoot|super meat boy|king boo|classic kong/.test(title))return 'caves';
    if(/paperboy|breakout|pac.?man|^pong\b/.test(title))return 'tokens';
    if(/action|fight|shoot|run and gun/.test(tags)||/street fighter|power stone|broforce|ninja turtles|simpsons|doom/.test(title))return 'power';
    return 'tokens';
  }

  function groups(gamesByGroup){
    const result=themes.filter(t=>gamesByGroup.has(t.id)).map(t=>({...t}));
    if(result.length&&!result.some(g=>g.level==='arcade'))result[0].level='arcade';
    // Smaller or specialized collections can lack an entire genre. Use the
    // available rooms on otherwise empty landings without splitting a cabinet bank.
    for(const floor of levels){
      if(result.some(g=>g.level===floor.id))continue;
      const donor=result.findLast(g=>result.filter(r=>r.level===g.level).length>1);
      if(donor)donor.level=floor.id;
    }
    return result;
  }

  // Perimeter attractions. Footprints use floor units and the sprites use
  // projected units, from dimensions() in art/build_attractions.py.
  const attractions={
    roll:  {w:4.08,h:1.63,sprite:[6.5,7.5,3.25,5.49],color:'#ff9953'},
    bank:  {w:4.08,h:1.63,sprite:[6.5,7.5,3.25,5.49],color:'#3ffce1'},
    hoops: {w:2.09,h:3.77,sprite:[6.5,9,3.25,6.9],color:'#ff713e'},
    cuddle:{w:1.78,h:1.88,sprite:[4.6,7,2.3,5.5],color:'#ff4995'},
    bunny: {w:1.78,h:1.88,sprite:[4.6,7,2.3,5.5],color:'#40fcca'},
    rally: {w:3.05,h:1.8,sprite:[5.6,6.7,2.8,4.93],color:'#ff4b36'},
    turbo: {w:3.05,h:1.8,sprite:[5.6,6.7,2.8,4.93],color:'#44dbff'},
    orbit: {w:2.65,h:1.47,sprite:[5.1,6.5,2.55,4.78],color:'#ff4296'},
    nova:  {w:2.65,h:1.47,sprite:[5.1,6.5,2.55,4.78],color:'#4ffbff'},
    hockey:{w:4,h:2.18,sprite:[7,6,3.5,3.84],color:'#4fedff'}
  };
  // Leave a clear cross from the exit to the front and from the counter to
  // the stairs. The playable cabinet banks stay in the signed rooms to the north.
  const displays={
    arcade:[['roll',-5.68,5.08],['bank',-5.68,6.86],['hoops',6.43,5.59],
            ['cuddle',-6.87,-3.72],['bunny',-6.87,-5.82]],
    sky:[['rally',-5.48,4.73],['turbo',-5.48,6.72],['hoops',-1.13,-5.91],['hoops',1.13,-5.91]],
    underground:[['orbit',-5.65,4.92],['nova',-5.65,6.60],['hockey',5.24,5.93]]
  };
  function decorate(f,house,wall){
    for(const [model,x,y] of displays[f.id]){
      const {w,h,color}=attractions[model];
      f.props.push({type:'attraction',model,x,y,w,h,color});
    }
    const main=f.id==='arcade';
    if(!main){
      f.props.push({type:'panorama',model:f.id==='sky'?'skyline':'tunnels',x:-7.88,y:0,w:1.25,h:12});
      for(const y of (f.id==='sky'?[-4.3,4.3]:[-4.3])){
        f.props.push({type:'plinth',model:f.id==='sky'?'cup':'geode',x:6.53,y,w:1.64,h:1.64});
      }
    }
    const links=main?[{...levels[1],up:true},{...levels[2],up:false}]:[{...levels[0],up:f.id==='underground'}];
    const edge=f.hall.x+f.hall.w;
    const wing=f.stairHall=house.stairHall(edge+6.35,0,main,f.props,links);
    f.stairs=wing.flights;f.doors.push(...f.stairs);
    // The opening is shared with the concourse wall builder.
    const link=f.passage={id:'east-connection',type:'corridor',x:edge,y:-1.5,w:wing.x-edge,h:3};
    f.floors.push(link,wing);
    const {x,y,w,h}=wing;
    wall(edge,link.y,x,link.y,null,'north');wall(edge,link.y+link.h,x,link.y+link.h,null,'south');
    wall(x,y,x,link.y,null,'west');wall(x,link.y+link.h,x,y+h,null,'west');
    wall(x,y,x+w,y,null,'north');wall(x+w,y,x+w,y+h,null,'east');wall(x,y+h,x+w,y+h,null,'south');
  }
  function guide(world,grid){
    const item=(parent,tag,text,cls)=>{
      const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;parent.append(el);return el;
    };
    grid.replaceChildren();
    for(const id of ['sky','arcade','underground']){
      const f=world.levels[id],here=id===world.area;
      const row=item(grid,'section','',here?'here':'');
      row.style.setProperty('--level',f.color);
      const heading=item(row,'div','','house-floor');
      item(heading,'strong',f.code);item(heading,'span',f.name);
      if(here)item(heading,'small','YOU ARE HERE');
      for(const r of f.rooms){
        const col=item(row,'div','','house-wing');
        item(col,'h3',r.name);
        item(col,'div',themes.find(t=>t.id===r.theme).summary);
        item(col,'span',r.gameCount+' cabinet'+(r.gameCount===1?'':'s'));
      }
      if(!f.rooms.length)item(row,'div','Room for new games','house-wing');
    }
  }

  function renderer({g,world,images,load,project,scale,house}){
    const base='isometric-assets/levels/',pending=new Set();
    function sprite(key,x,y,z=0){
      const [w,h,ox,oy]=attractions[key]?.sprite||root.ARCADE_LEVEL_SPRITES[key],s=scale(),[px,py]=project(x,y,z);
      const a=px-ox*s,b=py-oy*s;
      if(a>g.canvas.clientWidth||b>g.canvas.clientHeight||a+w*s<0||b+h*s<0)return;
      const src=base+key+'.webp',image=images.get(src);
      if(image)g.drawImage(image,a,b,w*s,h*s);
      else if(!pending.has(src)){pending.add(src);load(src);}
    }
    function plane(x,y,draw){
      const s=scale(),v=s/Math.sqrt(3);
      g.save();g.translate(...project(x,y,.052));g.transform(s,v,-s,v,0,0);draw();g.restore();
    }
    function room(r,alpha){
      if(!r.theme||alpha<.01)return;
      g.save();g.globalAlpha*=alpha;sprite(r.theme,r.x+r.w/2,r.y+.08,3.53);g.restore();
    }
    function carpet(r){
      if(!r.theme)return;
      plane(r.x,r.y,()=>{
        const {w,h,color}=r;
        g.fillStyle=color+'20';g.fillRect(0,0,w,h);
        g.strokeStyle=color+'9c';g.lineWidth=.052;g.strokeRect(.32,.32,w-.64,h-.64);
        g.fillStyle=color+'82';
        for(let i=0;i<Math.floor((w-1.2)/.36);i++){
          for(let j=0;j<2;j++){
            if((i+j)%2)continue;
            const x=.64+i*.36,y=h-.71-j*.32;
            if(Math.abs(x-(r.entrance.x-r.x))<1.2)continue;
            if(r.theme==='race')g.fillRect(x,y,.36,.32);
            else if(r.theme==='sports')g.fillRect(x,y,.055,.31);
            else if(r.theme==='puzzle'||r.theme==='tokens'){g.beginPath();g.arc(x,y,.092,0,Math.PI*2);g.fill();}
            else{g.save();g.translate(x,y);g.rotate(Math.PI/4);g.fillRect(-.081,-.081,.162,.162);g.restore();}
          }
        }
      });
    }
    function player(actors,pl,second,draw){
      const stair=house.flightAt(world.arcadeFloor,pl);
      // At the left edge of the top step a player can sort behind the whole
      // flight. Keep both feet above the treads on the way up.
      const depth=stair?.up ? Math.max(pl.x+pl.y,stair.x+Math.min(stair.y,stair.start)+.22) : pl.x+pl.y;
      actors.push({depth:depth+(second ? .121 : .12),draw:()=>house.visitor(g,project,stair,pl,second,draw)});
    }
    function pad(p){
      const {x,y,w,h,color}=p;
      plane(x,y,()=>{
        const light=g.createRadialGradient(0,0,0,0,0,1);
        light.addColorStop(0,color+'60');light.addColorStop(.56,color+'34');light.addColorStop(1,color+'00');
        g.save();g.scale(w*.6+.96,h*.6+.96);g.fillStyle=light;g.fillRect(-1,-1,2,2);g.restore();
        g.fillStyle='#080d20c9';g.fillRect(-w/2-.058,-h/2-.058,w+.116,h+.116);
        g.strokeStyle=color+'ad';g.lineWidth=.029;g.strokeRect(-w/2-.047,-h/2-.047,w+.094,h+.094);
      });
    }
    function hall(actors){
      const f=world.arcadeFloor;
      if(!world.themed)return;
      for(const p of f.props)if(p.type==='attraction')pad(p);
      for(const r of f.rooms){
        // Lane arrows point to the playable games. The display pieces never
        // get a SELECT label, game number or kiosk destination.
        plane(r.entrance.x*.85,r.entrance.y+3.43,()=>{
          g.fillStyle='#0c152c';g.fillRect(-1.18,-.46,2.36,.92);
          g.strokeStyle=r.color;g.lineWidth=.029;g.strokeRect(-1.16,-.44,2.32,.88);
          g.fillStyle='#edf7ff';g.textAlign='center';g.textBaseline='middle';
          g.font='700 .31px sans-serif';g.fillText(r.gameCount+(r.gameCount===1?' GAME':' GAMES'),0,0,1.49);
          for(const x of [-.93,.93]){
            g.beginPath();g.moveTo(x-.137,.103);g.lineTo(x,-.118);g.lineTo(x+.137,.103);
            g.lineWidth=.075;g.stroke();
          }
        });
      }
      plane(f.passage.x-1.6,0,()=>{
        g.fillStyle='#0d1930';g.fillRect(-1.26,-.53,2.52,1.06);
        g.fillStyle='#a2f6eb';g.textAlign='center';g.textBaseline='middle';
        g.font='700 .36px sans-serif';g.fillText('STAIRS',-.21,0,1.59);
        g.strokeStyle=g.fillStyle;g.lineWidth=.09;
        g.beginPath();g.moveTo(.76,-.21);g.lineTo(.99,0);g.lineTo(.76,.21);g.stroke();
      });
      // Continue the two thin guide strips across the threshold.
      plane(f.passage.x,0,()=>{
        for(const sign of [-1,1]){
          g.fillStyle='#142136';g.fillRect(-.37,sign*.9-.08,f.passage.w+.76,.16);
          g.fillStyle='#78beba';g.fillRect(-.37,sign*.9-.025,f.passage.w+.76,.05);
        }
      });
      if(f.id!=='arcade'){
        plane(0,0,()=>{
          g.fillStyle=f.id==='sky'?'#19559540':'#80256944';g.fillRect(-8,-8,16,16);
          g.strokeStyle=f.color+'80';g.lineWidth=.045;
          g.strokeRect(-7.54,-7.54,15.08,15.08);
          g.fillStyle='#0c1530';g.fillRect(-4.9,-1.61,9.8,3.22);
          g.strokeRect(-4.83,-1.54,9.66,3.08);
          g.textAlign='center';g.textBaseline='middle';g.fillStyle=f.color;
          g.font='800 1.04px sans-serif';g.fillText(f.name.toUpperCase(),0,-.18,8.42);
          g.font='700 .38px sans-serif';g.fillText('POCKET ARCADE    /    '+f.code,0,.77);
        });
      }
      for(const d of f.stairs){
        const y=d.start;
        const color=d.up?'#82fbe5':'#ff8bcd';
        plane(d.x,y+(d.side===1 ? .83 : 1.22)*d.side,()=>{
          g.fillStyle='#0a112a';g.fillRect(-1.3,-.554,2.6,1.108);
          g.strokeStyle=color;g.lineWidth=.036;g.strokeRect(-1.3,-.554,2.6,1.108);
          g.fillStyle=color;g.font='800 .341px sans-serif';g.textAlign='center';g.textBaseline='middle';
          g.fillText((d.up?'UP  ':'DOWN  ')+d.code,0,0,1.4);
          for(const sign of [-1,1]){
            const x=sign*1.028;
            g.beginPath();g.moveTo(x-.192,d.side*.097);g.lineTo(x,-d.side*.167);g.lineTo(x+.192,d.side*.097);
            g.lineWidth=.114;g.stroke();
          }
        });
        if(d.up){
          actors.push({depth:d.x+Math.min(d.y,y)+.22,draw:()=>{
            g.save();
            if(d.side===1&&world.visitors.some(p=>p.y<d.y&&Math.abs(p.x-p.y-d.x+d.y)<1.7))g.globalAlpha=.32;
            sprite(d.side===1?'skyway':'returnup',d.x,y);
            g.restore();
          }});
        }else{
          actors.push(house.stairwell(g,project,world,d,sprite,'subway'));
        }
      }
    }
    function prop(p){
      const width=p.type==='attraction'?(p.w+p.h)/2+.25:2;
      const fade=world.visitors.some(a=>{
        const dx=p.x-a.x,dy=p.y-a.y;
        return dx+dy>0&&dx+dy<(p.type==='attraction'?8:5.6)&&Math.abs(dx-dy)<width;
      });
      g.save();if(fade&&p.type!=='panorama')g.globalAlpha=.27;
      sprite(p.model,p.x,p.y);g.restore();
    }
    return {hall,carpet,room,prop,player};
  }
  const api={renderer,guide,levels,themes,theme,groups,decorate};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeLevels=api;
})(typeof window==='undefined'?globalThis:window);
