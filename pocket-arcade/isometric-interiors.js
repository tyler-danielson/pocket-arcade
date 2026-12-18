/* Commercial arcade materials and fixtures. Repeated textures are cached locally. */
(function(root){
  'use strict';
  function create(options){
    const {ctx,project,world}=options,getZoom=options.getZoom||(()=>1);
    const getViewport=options.getViewport||(()=>({width:ctx.canvas.width/Math.abs(ctx.getTransform().a||1),height:ctx.canvas.height/Math.abs(ctx.getTransform().d||1)}));
    const textiles=new Map(),labels=new Map(),fixtures=new Map(),floorNames=new Map();
    let concourseMaterial,brandBitmap,shadowBitmap,lightBitmap;
    const builds={concourse:0,brand:0,light:0,shadow:0,fixtures:0,floorNames:0};
    const noise=(x,y,salt=0)=>{let n=Math.imul(Math.round(x*213)+salt*157,374761393)^Math.imul(Math.round(y*197),668265263);n=Math.imul(n^(n>>>13),1274126177);return((n^(n>>>16))>>>0)/4294967295;};
    const systemFor=id=>world.systems.find(system=>system.id===id)||{id,name:id||'Games',color:'#84d8ed'};
    function bitmap(width,height,draw){const tile=typeof OffscreenCanvas!=='undefined'?new OffscreenCanvas(width,height):ctx.canvas.ownerDocument.createElement('canvas');tile.width=width;tile.height=height;draw(tile.getContext('2d'));return tile;}
    function pattern(tile,resolution,fallback){const result=ctx.createPattern(tile,'repeat');if(result)result.setTransform({a:1/resolution,b:0,c:0,d:1/resolution,e:0,f:0});return result||fallback;}
    function polygon(points,fill,stroke,width=1){ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();}}
    function plane(z,draw){const p=project(0,0,z),x=project(1,0,z),y=project(0,1,z);ctx.save();ctx.transform(x[0]-p[0],x[1]-p[1],y[0]-p[0],y[1]-p[1],p[0],p[1]);draw();ctx.restore();}
    function visibleBounds(padding=0){const p=project(0,0),ex=project(1,0),ey=project(0,1),ax=ex[0]-p[0],ay=ex[1]-p[1],bx=ey[0]-p[0],by=ey[1]-p[1],det=ax*by-ay*bx;const{width,height}=getViewport();const corners=[[-80,-80],[width+80,-80],[width+80,height+80],[-80,height+80]].map(([x,y])=>{x-=p[0];y-=p[1];return[(x*by-y*bx)/det,(y*ax-x*ay)/det];});return{minX:Math.min(...corners.map(p=>p[0]))-padding,maxX:Math.max(...corners.map(p=>p[0]))+padding,minY:Math.min(...corners.map(p=>p[1]))-padding,maxY:Math.max(...corners.map(p=>p[1]))+padding};}
    function intersectsView(rect,padding=0){const b=visibleBounds(padding);return rect.x+rect.w>b.minX&&rect.x<b.maxX&&rect.y+rect.h>b.minY&&rect.y<b.maxY;}
    function concoursePattern(){
      if(concourseMaterial)return concourseMaterial;
      const tile=bitmap(512,512,g=>{
        g.fillStyle='#202838';g.fillRect(0,0,512,512);
        // Terrazzo speckles and rubber-tile seams are baked once, not per frame.
        for(let y=0;y<512;y+=5)for(let x=0;x<512;x+=5){const n=noise(x,y,7);g.fillStyle=n>.82?'#63728638':n>.5?'#8894a116':'#090e193b';g.fillRect(x+n*4,y+noise(y,x)*3,n>.82?2.5:1.5,1.2);}
        for(let y=0;y<512;y+=128)for(let x=0;x<512;x+=128){g.strokeStyle='#080e1a88';g.lineWidth=2;g.strokeRect(x+1,y+1,126,126);g.strokeStyle='#64758b24';g.lineWidth=1;g.strokeRect(x+3,y+3,122,122);}
      });
      builds.concourse++;concourseMaterial=pattern(tile,80,'#202838');return concourseMaterial;
    }
    function textilePattern(accent){
      if(textiles.has(accent))return textiles.get(accent);
      const tile=bitmap(256,256,g=>{
        g.fillStyle='#151b2c';g.fillRect(0,0,256,256);g.fillStyle=accent+'0c';g.fillRect(0,0,256,256);
        for(let x=0;x<256;x+=3)for(let y=0;y<256;y+=3){const n=noise(x,y,3);g.fillStyle=n>.5?'#bac3c610':'#02091c35';g.fillRect(x+n*1.3,y+noise(y,x,8),1.3,.65);}
        const colors=[accent+'90','#cf6dbd7a','#7f8fe687','#5cbfc68c'];
        for(let row=0;row<6;row++)for(let column=0;column<6;column++){
          const n=noise(column,row,31),px=column*42.66+12+n*17,py=row*42.66+13+noise(row,column,12)*16;
          g.save();g.translate(px,py);g.rotate(n*Math.PI*2);g.strokeStyle=colors[(column+row*3)%colors.length];g.fillStyle=g.strokeStyle;g.lineWidth=1.6;g.beginPath();
          if((row+column)%3===0){g.moveTo(-7,-3);g.lineTo(-2,4);g.lineTo(3,-3);g.lineTo(8,4);}else if((row+column)%3===1){g.moveTo(-5,4);g.lineTo(0,-5);g.lineTo(5,4);g.closePath();}else g.arc(0,0,4.5,.2,Math.PI*1.6);
          g.stroke();g.fillRect(9,-9,2,2);g.restore();
        }
      });
      const result=pattern(tile,64,'#151b2c');textiles.set(accent,result);return result;
    }
    function brand(){
      if(brandBitmap)return brandBitmap;
      brandBitmap=bitmap(1024,320,g=>{
        g.fillStyle='#101827';g.fillRect(0,0,1024,320);g.strokeStyle='#6bdef280';g.lineWidth=4;g.strokeRect(8,8,1008,304);g.strokeStyle='#e476cd70';g.strokeRect(20,20,984,280);
        g.textAlign='center';g.fillStyle='#e8eef4';g.font='800 100px "Barlow Condensed",sans-serif';g.fillText('POCKET ARCADE',512,156);g.fillStyle='#78dfea';g.font='600 25px "DM Sans",sans-serif';g.fillText('PLAY YOUR WAY',512,222);g.fillStyle='#e578c9';g.fillRect(340,254,344,4);
      });builds.brand++;return brandBitmap;
    }
    function bankLabel(bank){
      const system=systemFor(bank.systemId),name=bank.label||system.name,color=bank.color||system.color,key=name+'|'+color+'|'+bank.count;
      if(labels.has(key))return labels.get(key);
      const result=bitmap(768,96,g=>{g.fillStyle='#080f1ee6';g.fillRect(0,0,768,96);g.fillStyle=color;g.fillRect(0,0,768,4);g.fillRect(0,4,8,92);g.textAlign='left';g.font='700 38px "Barlow Condensed",sans-serif';g.fillStyle='#e3ebf5';g.fillText(name.toUpperCase(),26,58,490);g.textAlign='right';g.font='600 22px "DM Sans",sans-serif';g.fillStyle=color;g.fillText((bank.count||0)+' CABINETS',738,57);});
      labels.set(key,result);if(labels.size>64)labels.delete(labels.keys().next().value);return result;
    }
    function cabinetFloorName(cab){
      const title=String(cab.game.shortName||cab.game.name||'PLAY').trim().replace(/\s+/g,' ').toUpperCase(),color=systemFor(cab.systemId).color,key=title+'|'+color;
      if(floorNames.has(key)){const value=floorNames.get(key);floorNames.delete(key);floorNames.set(key,value);return value;}
      const result=bitmap(256,112,g=>{
        // Printed floor decals: a quiet dark field keeps carpet motifs out of the letters.
        g.fillStyle='#080f1dde';g.fillRect(0,0,256,112);g.fillStyle=color;g.fillRect(12,105,232,3);
        g.font='800 100px "DM Sans",sans-serif';const words=title.split(' ');let lines=[title];
        if(g.measureText(title).width*.52>232&&words.length>1){let best=Infinity;for(let i=1;i<words.length;i++){
          const pair=[words.slice(0,i).join(' '),words.slice(i).join(' ')],widths=pair.map(line=>g.measureText(line).width),score=Math.max(...widths)+Math.abs(widths[0]-widths[1])*.15;
          if(score<best){best=score;lines=pair;}
        }}
        const size=Math.min(lines.length===1?62:50,23200/Math.max(...lines.map(line=>g.measureText(line).width),1));
        g.font='800 '+size+'px "DM Sans",sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillStyle='#eef6f4';
        lines.forEach((line,i)=>g.fillText(line,128,53+(i-(lines.length-1)/2)*size*.98));
      });
      floorNames.set(key,result);builds.floorNames++;if(floorNames.size>512)floorNames.delete(floorNames.keys().next().value);return result;
    }
    function drawCabinetName(cab,alpha=1,opacity=.6){
      if(alpha<=.02||getZoom()<.45)return;
      const east=cab.facing==='east',w=1.3,h=.55,start=(east?cab.w:cab.h)/2+.15;
      const x=east?cab.x+start:cab.x-w/2,y=east?cab.y+w/2:cab.y+start;
      const p=project(x,y,.03),right=project(x+(east?0:w),y-(east?w:0),.03),bottom=project(x+(east?h:0),y+(east?0:h),.03),{width,height}=getViewport();
      if(Math.max(p[0],right[0],bottom[0])+80<0||Math.min(p[0],right[0],bottom[0])-80>width||p[1]+100<0||p[1]-100>height)return;
      const label=cabinetFloorName(cab);ctx.save();ctx.globalAlpha*=alpha*Math.max(0,Math.min(1,opacity));
      ctx.transform((right[0]-p[0])/256,(right[1]-p[1])/256,(bottom[0]-p[0])/112,(bottom[1]-p[1])/112,p[0],p[1]);ctx.drawImage(label,0,0);ctx.restore();
    }
    function drawGround(){
      const b=world.bounds,view=visibleBounds(2),bounds={minX:Math.max(b.minX-2.4,view.minX),maxX:Math.min(b.maxX+2.4,view.maxX),minY:Math.max(b.minY-2.4,view.minY),maxY:Math.min(b.maxY+2.4,view.maxY)};
      if(bounds.maxX<=bounds.minX||bounds.maxY<=bounds.minY)return;
      plane(-.28,()=>{ctx.fillStyle='#0b1120';ctx.fillRect(bounds.minX,bounds.minY,bounds.maxX-bounds.minX,bounds.maxY-bounds.minY);});
      for(const floor of world.floors){if(!intersectsView(floor,1))continue;const{x,y,w,h}=floor;polygon([project(x,y+h,-.24),project(x+w,y+h,-.24),project(x+w,y+h,0),project(x,y+h,0)],'#222c41','#090f1a',.65);polygon([project(x+w,y,-.24),project(x+w,y+h,-.24),project(x+w,y+h,0),project(x+w,y,0)],'#172236','#090f1a',.65);}
    }
    function drawFloor(floor){
      const{x,y,w,h}=floor,concourse=floor.type==='hall'||floor.type==='corridor',accent=floor.color||'#7bcee5';
      plane(.005,()=>{
        ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip();ctx.fillStyle=concourse?concoursePattern():(getZoom()>.27?textilePattern(accent):'#151b2c');ctx.fillRect(x,y,w,h);
        ctx.strokeStyle=concourse?'#94abc048':accent+'70';ctx.lineWidth=.045;ctx.strokeRect(x+.19,y+.19,w-.38,h-.38);ctx.strokeStyle='#070b1877';ctx.lineWidth=.035;ctx.strokeRect(x+.31,y+.31,w-.62,h-.62);
        if(concourse){ctx.strokeStyle='#7bd7ec88';ctx.lineWidth=.06;ctx.beginPath();ctx.moveTo(x+.4,y+Math.min(1.5,h/3));ctx.lineTo(x+.4,y+.4);ctx.lineTo(x+Math.min(1.5,w/3),y+.4);ctx.moveTo(x+w-Math.min(1.5,w/3),y+h-.4);ctx.lineTo(x+w-.4,y+h-.4);ctx.lineTo(x+w-.4,y+h-Math.min(1.5,h/3));ctx.stroke();}
      });
      if(floor.type==='hall'){const logoW=Math.min(9.6,w*.66),logoH=logoW*320/1024;plane(.022,()=>ctx.drawImage(brand(),x+(w-logoW)/2,y+(h-logoH)/2+(floor.logoOffset||0),logoW,logoH));}
    }
    function drawRoomDetails(room,alpha=1){
      if(alpha<=.01)return;ctx.save();ctx.globalAlpha*=alpha;
      for(const bank of room.banks||[]){
        if(!intersectsView(bank,.3))continue;const accent=bank.color||systemFor(bank.systemId).color;
        plane(.018,()=>{
          ctx.fillStyle='#080d178c';ctx.strokeStyle=accent+'65';ctx.lineWidth=.035;ctx.beginPath();
          for(const run of bank.runs){ctx.fillRect(run.x,run.y,run.w,run.h);if(run.facing==='east'){ctx.moveTo(run.x+run.w,run.y);ctx.lineTo(run.x+run.w,run.y+run.h);}else{ctx.moveTo(run.x,run.y+run.h);ctx.lineTo(run.x+run.w,run.y+run.h);}}ctx.stroke();
          if(getZoom()>.28)ctx.drawImage(bankLabel(bank),bank.x+.1,bank.y+bank.h-.7,bank.w-.2,.6);
        });
      }
      plane(.025,()=>{for(const door of room.doors||[]){ctx.fillStyle='#a3b5c2';if(door.edge==='west'||door.edge==='east'){const dx=door.edge==='west'?room.x:room.x+room.w;ctx.fillRect(dx-.1,room.y+door.start,.2,door.length);}else{const dy=door.edge==='north'?room.y:room.y+room.h;ctx.fillRect(room.x+door.start,dy-.1,door.length,.2);}}});ctx.restore();
    }
    function shadow(){if(!shadowBitmap){shadowBitmap=bitmap(128,128,g=>{const gradient=g.createRadialGradient(64,64,3,64,64,64);gradient.addColorStop(0,'#0207108a');gradient.addColorStop(.48,'#030a1165');gradient.addColorStop(1,'#030a1100');g.fillStyle=gradient;g.fillRect(0,0,128,128);});builds.shadow++;}return shadowBitmap;}
    function floorLight(){if(!lightBitmap){lightBitmap=bitmap(256,256,g=>{const gradient=g.createRadialGradient(128,128,8,128,128,128);gradient.addColorStop(0,'#7adffb35');gradient.addColorStop(.4,'#548adb19');gradient.addColorStop(1,'#548adb00');g.fillStyle=gradient;g.fillRect(0,0,256,256);});builds.light++;}return lightBitmap;}
    function drawLight(prop,alpha=1){if(!['token','vending','ticket'].includes(prop.type)||alpha<=.01)return;ctx.save();ctx.globalAlpha*=alpha;plane(.03,()=>{if(prop.type==='ticket')ctx.drawImage(floorLight(),prop.x-.5,prop.y-3.1,3.6,6.2);else ctx.drawImage(floorLight(),prop.x-1.8,prop.y-1.2,3.6,3.6);});ctx.restore();}
    function ticketPanel(part){
      const key='ticket-'+part;if(fixtures.has(key))return fixtures.get(key);
      const header=part==='header',monitor=part==='monitor',shelves=part==='shelves',w=monitor?240:1080,h=monitor?180:shelves?480:header?130:200;
      const result=bitmap(w,h,g=>{
        g.fillStyle=monitor?'#0a1726':shelves?'#142a38':'#142d3e';g.fillRect(0,0,w,h);
        if(shelves){
          // Two lit display shelves, baked once with plush toys, balls and boxed prizes.
          for(let x=12;x<w;x+=24){g.fillStyle='#8cbbb20a';g.fillRect(x,0,1,h);}
          const ellipse=(x,y,rx,ry,color)=>{g.fillStyle=color;g.beginPath();g.ellipse(x,y,rx,ry,0,0,Math.PI*2);g.fill();};
          const plush=(x,y,color,bunny=false)=>{
            ellipse(x+4,y+8,51,10,'#050e1c70');ellipse(x,y-47,36,45,color);ellipse(x-30,y-7,20,13,color);ellipse(x+30,y-7,20,13,color);
            ellipse(x-39,y-54,13,25,color);ellipse(x+39,y-54,13,25,color);ellipse(x-23,y-117,bunny?12:19,bunny?38:20,color);ellipse(x+23,y-117,bunny?12:19,bunny?38:20,color);
            ellipse(x,y-93,39,33,color);ellipse(x+8,y-87,21,15,'#f5dcc4');ellipse(x,y-45,21,27,'#f7e2c66b');ellipse(x-13,y-100,3.8,4.8,'#1e2331');ellipse(x+15,y-99,3.8,4.8,'#1e2331');ellipse(x+6,y-91,5,3.4,'#684c52');
            g.fillStyle='#e96ca4';g.beginPath();g.moveTo(x,y-63);g.lineTo(x-15,y-71);g.lineTo(x-15,y-56);g.closePath();g.fill();g.beginPath();g.moveTo(x,y-63);g.lineTo(x+15,y-71);g.lineTo(x+15,y-56);g.closePath();g.fill();
          };
          const ball=(x,y,color)=>{
            ellipse(x+3,y+8,45,10,'#050e1c70');const shade=g.createRadialGradient(x-15,y-60,3,x,y-38,48);shade.addColorStop(0,'#fff0cb');shade.addColorStop(.26,color);shade.addColorStop(1,'#374f66');ellipse(x,y-38,44,44,shade);
            g.save();g.beginPath();g.arc(x,y-38,44,0,Math.PI*2);g.clip();g.strokeStyle='#2a3e4d';g.lineWidth=4;g.beginPath();g.moveTo(x-50,y-39);g.lineTo(x+50,y-39);g.moveTo(x,y-90);g.lineTo(x,y+12);g.ellipse(x,y-38,19,45,.3,0,Math.PI*2);g.stroke();g.restore();
          };
          const prizeBox=(x,y,color,kind)=>{
            g.fillStyle='#050e1c70';g.fillRect(x-49,y-3,108,13);g.fillStyle=color;g.fillRect(x-47,y-125,94,126);g.fillStyle='#ffffff35';g.fillRect(x-47,y-125,94,15);g.fillStyle='#0a2138bd';g.fillRect(x-35,y-98,70,62);
            g.strokeStyle='#ddf6ef';g.fillStyle='#ddf6ef';g.lineWidth=6;g.beginPath();if(kind===0){g.arc(x,y-65,19,Math.PI,0);g.stroke();g.fillRect(x-23,y-68,10,23);g.fillRect(x+13,y-68,10,23);}else{g.moveTo(x-24,y-77);g.lineTo(x+24,y-77);g.lineTo(x+30,y-48);g.lineTo(x+16,y-43);g.lineTo(x+7,y-53);g.lineTo(x-7,y-53);g.lineTo(x-16,y-43);g.lineTo(x-30,y-48);g.closePath();g.fill();g.fillStyle=color;g.fillRect(x-17,y-69,14,4);g.fillRect(x-12,y-74,4,14);ellipse(x+14,y-67,3,3,color);}
            g.fillStyle='#eff5e8';g.fillRect(x-26,y-21,52,5);g.fillRect(x-19,y-12,38,3);
          };
          const colors=['#d1a77a','#b99adb','#78bbba','#ebad79','#e190ae','#c0cb81'];
          for(let row=0;row<2;row++){
            const base=211+row*232;g.fillStyle='#090f1c';g.fillRect(0,base+6,w,18);g.fillStyle='#6a8d91';g.fillRect(0,base+6,w,5);g.fillStyle='#a5e6db';g.fillRect(0,base+11,w,3);
            for(let col=0;col<6;col++){const x=90+col*180,index=col+row*6;if((index+row)%3===0)prizeBox(x,base-5,['#617db1','#b16588','#bb9054'][col%3],col%2);else if((index+row)%4===0)ball(x,base-5,'#e6a553');else plush(x,base-5,colors[(col+row*2)%colors.length],col===2||col===5);
              g.fillStyle='#f3e6c9';g.fillRect(x-41,base+20,82,21);g.fillStyle='#314554';g.textAlign='center';g.font='700 15px sans-serif';g.fillText([250,500,750,1000,1500,2000][col]+' TIX',x,base+35);
            }
          }
          g.fillStyle='#7c9caa';g.fillRect(0,0,10,h);g.fillRect(w-10,0,10,h);g.fillStyle='#c5eee1';g.fillRect(12,0,w-24,4);return;
        }
        g.strokeStyle=header?'#73efe1':'#6499b3';g.lineWidth=6;g.strokeRect(4,4,w-8,h-8);
        if(monitor){for(let i=0;i<4;i++){g.fillStyle=['#f5b4dd','#85e8de','#c3b4f5','#e5ce8d'][i];g.fillRect(20,22+i*37,17,17);g.fillStyle='#87b3cc';g.fillRect(51,25+i*37,153-i*13,8);}return;}
        g.textAlign='center';
        if(header){g.fillStyle='#ff83c9';g.fillRect(16,h-18,w-32,6);g.font='800 84px "Barlow Condensed",sans-serif';g.fillStyle='#effbff';g.fillText('PRIZES & TICKETS',w/2,91,w-75);}
        else{
          for(const x of[120,w-120]){g.save();g.translate(x,95);g.rotate(-.15);g.fillStyle='#ffd59b';g.fillRect(-59,-39,118,78);g.strokeStyle='#bd6fa4';g.lineWidth=3;g.strokeRect(-51,-31,102,62);g.setLineDash([5,5]);g.beginPath();g.moveTo(20,-32);g.lineTo(20,32);g.stroke();g.restore();}
          g.fillStyle='#e9f5f5';g.font='700 65px "Barlow Condensed",sans-serif';g.fillText('PRIZE COUNTER',w/2,96);g.fillStyle='#8ce6df';g.font='600 25px "DM Sans",sans-serif';g.fillText('REDEEM TICKETS  ·  FLOOR GUIDE',w/2,141);g.fillStyle='#ec7bc2';g.fillRect(22,h-25,w-44,5);
        }
      });fixtures.set(key,result);builds.fixtures++;return result;
    }
    function box(x0,y0,x1,y1,z0,z1,front='#22354b',side='#142236',top='#536b81'){
      polygon([project(x1,y0,z0),project(x1,y1,z0),project(x1,y1,z1),project(x1,y0,z1)],side,'#0a1524',.65*getZoom());
      polygon([project(x0,y1,z0),project(x1,y1,z0),project(x1,y1,z1),project(x0,y1,z1)],front,'#0a1524',.65*getZoom());
      polygon([project(x0,y0,z1),project(x1,y0,z1),project(x1,y1,z1),project(x0,y1,z1)],top,'#718ba0',.6*getZoom());
    }
    function eastPanel(x,y0,y1,z0,z1,image,from=0,to=1){
      // +X faces run from high Y to low Y in screen reading order.
      const p=project(x,y1,z1),right=project(x,y0,z1),bottom=project(x,y1,z0),sourceX=from*image.width,sourceW=(to-from)*image.width;
      ctx.save();ctx.transform((right[0]-p[0])/sourceW,(right[1]-p[1])/sourceW,(bottom[0]-p[0])/image.height,(bottom[1]-p[1])/image.height,p[0],p[1]);ctx.drawImage(image,sourceX,0,sourceW,image.height,0,0,sourceW,image.height);ctx.restore();
    }
    function ticketAttendant(){
      const key='ticket-attendant';if(fixtures.has(key))return fixtures.get(key);
      const result=bitmap(160,310,g=>{
        const shape=(points,color)=>{g.fillStyle=color;g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.closePath();g.fill();};
        const ellipse=(x,y,rx,ry,color)=>{g.fillStyle=color;g.beginPath();g.ellipse(x,y,rx,ry,0,0,Math.PI*2);g.fill();};
        const cloth=g.createLinearGradient(41,0,115,0);cloth.addColorStop(0,'#244d60');cloth.addColorStop(.43,'#62a9ac');cloth.addColorStop(1,'#347685');
        // Full stationary figure: trouser legs, polo, warm skin, short hair and a name badge.
        shape([[54,174],[83,180],[76,282],[52,282]],'#263144');shape([[83,180],[108,175],[113,282],[86,282]],'#17283c');ellipse(61,288,17,8,'#101927');ellipse(103,288,18,8,'#101927');
        shape([[57,84],[97,81],[116,100],[110,184],[51,184],[46,103]],cloth);shape([[44,101],[58,109],[47,147],[65,166],[57,178],[29,153]],'#ac785f');shape([[112,99],[126,116],[121,146],[104,161],[94,152],[107,136]],'#d19c79');
        shape([[47,93],[63,103],[55,126],[33,120]],'#39798a');shape([[100,88],[116,96],[129,116],[108,127]],'#51999f');ellipse(62,170,10,7,'#daa887');ellipse(99,158,10,7,'#e2b592');
        shape([[67,65],[91,65],[94,88],[80,99],[65,87]],'#bc8668');shape([[63,82],[80,95],[73,106],[56,87]],'#b1d6cf');shape([[95,82],[80,95],[86,105],[105,91]],'#76b7b2');
        const skin=g.createLinearGradient(57,30,99,58);skin.addColorStop(0,'#a66f57');skin.addColorStop(.55,'#deb08b');skin.addColorStop(1,'#f1c5a1');ellipse(80,46,25,33,skin);ellipse(56,49,5,8,'#ba8365');
        shape([[55,45],[55,26],[62,15],[78,10],[96,17],[104,30],[101,45],[93,36],[87,25],[71,31],[62,45]],'#332b31');shape([[60,23],[76,14],[95,21],[99,29],[83,23],[71,31],[59,38]],'#574038');
        ellipse(78,46,2.2,2.1,'#3d3335');ellipse(96,46,2,2,'#3d3335');shape([[89,49],[96,57],[88,59]],'#b57c63');g.strokeStyle='#855846';g.lineWidth=2;g.beginPath();g.moveTo(80,65);g.quadraticCurveTo(87,69,94,64);g.stroke();
        g.strokeStyle='#e486b7';g.lineWidth=3;g.beginPath();g.moveTo(74,99);g.lineTo(80,131);g.lineTo(93,99);g.stroke();g.fillStyle='#f6e5bd';g.fillRect(76,125,15,12);g.fillStyle='#e5f1e5';g.fillRect(96,109,15,7);g.fillStyle='#507383';g.fillRect(99,111,9,2);
      });fixtures.set(key,result);builds.fixtures++;return result;
    }
    function ticketGeometry(prop){const w=prop.w||1.9,h=prop.h||6;return{w,h,x0:prop.x-w/2,x1:prop.x+w/2,y0:prop.y-h/2,y1:prop.y+h/2};}
    function drawTicketBack(prop,alpha,a,b){
      const{x0,y0,y1,h}=ticketGeometry(prop),from=(y1-b)/h,to=(y1-a)/h;ctx.save();ctx.globalAlpha*=alpha;
      box(x0+.015,a,x0+.34,b,.06,2.72,'#273c4c','#344d59','#739399');
      eastPanel(x0+.345,a,b,.48,2.67,ticketPanel('shelves'),from,to);
      for(const z of[.48,1.55,2.67])box(x0+.31,a,x0+.46,b,z,z+.055,'#486574','#587d88','#9bb9ba');
      box(x0+.005,a,x0+.44,b,2.73,3.24,'#1b3046','#1d3b4c','#6b8994');
      eastPanel(x0+.445,a,b,2.77,3.19,ticketPanel('header'),from,to);
      if(a===y0)box(x0+.31,a,x0+.45,a+.075,.48,2.72,'#2a4355','#607f8d','#9ab3b5');
      if(b===y1)box(x0+.31,b-.075,x0+.45,b,.48,2.72,'#2a4355','#607f8d','#9ab3b5');
      ctx.restore();
    }
    function drawTicketAttendant(prop,alpha){
      const{x0}=ticketGeometry(prop),p=project(x0+.88,prop.y+.2),top=project(x0+.88,prop.y+.2,2.08),height=p[1]-top[1],width=height*160/310;
      ctx.save();ctx.globalAlpha*=alpha;ctx.drawImage(ticketAttendant(),p[0]-width*.5,p[1]-height,width,height);ctx.restore();
    }
    function drawTicketFront(prop,alpha,a,b){
      const{x0,x1,y0,y1,h}=ticketGeometry(prop),from=(y1-b)/h,to=(y1-a)/h;ctx.save();ctx.globalAlpha*=alpha;
      plane(.026,()=>ctx.drawImage(shadow(),x1-.8,a-.1,1.5,b-a+.2));
      box(x1-.60,a,x1-.045,b,.045,1.0,'#203143','#254958','#67838e');
      eastPanel(x1-.04,a,b,.14,.92,ticketPanel('front'),from,to);
      box(x1-.70,a,x1+.045,b,1.0,1.105,'#3c5264','#5a7d8b','#b8c7bc');
      box(x1-.02,a,x1+.035,b,.94,.985,'#a56d9e','#ec8ac3','#e2abc9');
      // End returns visually tie the desk to its wall display, leaving a staff aisle behind it.
      if(a===y0)box(x0+.35,a,x1-.6,a+.10,.05,1.105,'#263c4b','#375563','#8ba8aa');
      if(b===y1)box(x0+.35,b-.10,x1-.6,b,.05,1.105,'#263c4b','#375563','#8ba8aa');
      const registerY=prop.y-1.25;
      if(registerY>=a&&registerY<b){
        box(x1-.57,registerY-.34,x1-.12,registerY+.34,1.105,1.19,'#253b4d','#234052','#678b98');
        box(x1-.45,registerY-.26,x1-.30,registerY+.26,1.19,1.68,'#1c3349','#162d40','#7498a6');
        eastPanel(x1-.295,registerY-.23,registerY+.23,1.27,1.63,ticketPanel('monitor'));
      }
      if(prop.y+.8>=a&&prop.y+.8<b)plane(1.111,()=>{ctx.fillStyle='#f3ce91';ctx.fillRect(x1-.49,prop.y+.55,.30,.70);ctx.fillStyle='#d67da6';ctx.fillRect(x1-.47,prop.y+.55,.035,.70);ctx.strokeStyle='#997e59';ctx.lineWidth=.012;ctx.setLineDash([.025,.02]);for(let y=prop.y+.69;y<prop.y+1.25;y+=.14){ctx.beginPath();ctx.moveTo(x1-.49,y);ctx.lineTo(x1-.19,y);ctx.stroke();}});
      ctx.restore();
    }
    function getPropDrawParts(prop,alpha=1){
      if(prop.type!=='ticket')return null;if(alpha<=.01)return[];
      const{x0,x1,y0,y1,h}=ticketGeometry(prop),parts=[],count=Math.ceil(h/1.5);
      // Narrow sections interleave with wall segments and the visitor in the shared depth pass.
      for(let i=0;i<count;i++){const a=y0+h*i/count,b=y0+h*(i+1)/count;parts.push({depth:x0+.34+(a+b)/2+.025,draw:()=>drawTicketBack(prop,alpha,a,b)});parts.push({depth:x1+(a+b)/2+.04,draw:()=>drawTicketFront(prop,alpha,a,b)});}
      parts.push({depth:x0+.88+prop.y+.2,draw:()=>drawTicketAttendant(prop,alpha)});return parts;
    }
    function drawTicketCounter(prop,alpha){
      const parts=getPropDrawParts(prop,alpha);parts.sort((a,b)=>a.depth-b.depth);for(const part of parts)part.draw();
    }
    function fixtureFace(type){
      if(fixtures.has(type))return fixtures.get(type);
      const result=bitmap(400,700,g=>{
        const vending=type==='vending';g.fillStyle='#23344d';g.fillRect(0,0,400,700);g.fillStyle=vending?'#ab74df':'#e7bc6f';g.fillRect(13,13,374,97);g.textAlign='center';g.font='800 49px "Barlow Condensed",sans-serif';g.fillStyle='#101624';g.fillText(vending?'SNACKS':'TOKENS',200,77);g.fillStyle='#0b1425';g.fillRect(28,135,344,vending?382:225);g.strokeStyle='#75c9de';g.lineWidth=5;g.strokeRect(31,138,338,vending?376:219);
        if(vending){const colors=['#ee8c76','#e6c96c','#79c9c6','#ad85db','#94b8e2','#df81ad'];for(let row=0;row<3;row++)for(let col=0;col<3;col++){g.fillStyle=colors[(row*3+col)%colors.length];g.fillRect(59+col*101,172+row*102,68,75);g.fillStyle='#ffffff77';g.fillRect(69+col*101,190+row*102,46,8);}g.fillStyle='#050a13';g.fillRect(49,554,250,78);g.fillStyle='#7dd8e9';g.fillRect(322,548,25,47);}
        else{g.font='600 31px "DM Sans",sans-serif';g.fillStyle='#99e4eb';g.fillText('CHANGE',200,206);g.font='700 66px "Barlow Condensed",sans-serif';g.fillStyle='#e8d19c';g.fillText('25¢',200,293);g.fillStyle='#111a29';g.fillRect(61,405,278,133);g.fillStyle='#d1b56b';g.beginPath();g.arc(128,470,32,0,Math.PI*2);g.fill();g.fillStyle='#050a12';g.fillRect(202,448,107,13);g.fillStyle='#080e19';g.fillRect(74,579,252,64);}
        g.fillStyle='#101a2d';g.fillRect(0,660,400,40);g.fillStyle='#91e3ed';g.fillRect(15,660,370,7);
      });fixtures.set(type,result);builds.fixtures++;return result;
    }
    function drawProp(prop,alpha=1){
      if(prop.type==='ticket'){if(alpha>.01)drawTicketCounter(prop,alpha);return;}
      if(alpha<=.01||!['token','vending'].includes(prop.type))return;
      const w=prop.w||1.2,h=prop.h||.8,x0=prop.x-w/2,x1=prop.x+w/2,y0=prop.y-h/2,y1=prop.y+h/2,z=prop.type==='vending'?2.65:1.85;
      ctx.save();ctx.globalAlpha*=alpha;plane(.026,()=>ctx.drawImage(shadow(),prop.x-w*.95,prop.y-h*.95,w*1.9,h*1.9));
      polygon([project(x1,y0),project(x1,y1),project(x1,y1,z),project(x1,y0,z)],'#152139','#0a1020',.6*getZoom());
      polygon([project(x0,y0,z),project(x1,y0,z),project(x1,y1,z),project(x0,y1,z)],'#43516b','#93a9ba',.6*getZoom());
      const p=project(x0,y1,z),right=project(x1,y1,z),bottom=project(x0,y1);
      ctx.transform((right[0]-p[0])/400,(right[1]-p[1])/400,(bottom[0]-p[0])/700,(bottom[1]-p[1])/700,p[0],p[1]);ctx.drawImage(fixtureFace(prop.type),0,0);ctx.restore();
    }
    return{drawGround,drawFloor,drawProp,drawLight,drawRoomDetails,drawCabinetName,getPropDrawParts,drawRug:()=>{},getCacheStats:()=>({...builds,wood:0,grass:0,rugs:0,rugEntries:0,textileEntries:textiles.size,bankLabelEntries:labels.size,floorNameEntries:floorNames.size})};
  }
  root.ArcadeInteriors={create};
})(typeof window!=='undefined'?window:globalThis);

