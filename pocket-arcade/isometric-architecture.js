/* Public arcade architecture: genre wings, metal portals, and proximity cutaways. */
(function(root){
  'use strict';
  function create({ctx,project,world,getZoom,reveal}) {
    let layoutRooms,layoutProps,roomsById=new Map(),wallGeometry=new WeakMap(),roofGeometry=new WeakMap();
    let geometryBuilds=0;
    function ensureLayout(){
      if(layoutRooms===world.rooms&&layoutProps===world.props)return;
      layoutRooms=world.rooms;layoutProps=world.props;geometryBuilds++;
      roomsById=new Map(world.rooms.map(room=>[room.id,room]));
      wallGeometry=new WeakMap();roofGeometry=new WeakMap();
    }
    function beginFrame(){ensureLayout();}
    const accentFor=room=>room?.color||'#67ddec';
    function geometryForWall(wall){
      ensureLayout();let geometry=wallGeometry.get(wall);if(geometry)return geometry;
      const n=Math.max(1,Math.ceil(Math.hypot(wall.x2-wall.x1,wall.y2-wall.y1)/.85)),seams=[];
      for(let i=1;i<n;i++){const t=i/n;seams.push([wall.x1+(wall.x2-wall.x1)*t,wall.y1+(wall.y2-wall.y1)*t]);}
      geometry={seams};wallGeometry.set(wall,geometry);return geometry;
    }
    function geometryForRoof(room){
      ensureLayout();let geometry=roofGeometry.get(room);if(geometry)return geometry;
      const seams=[];for(let x=room.x+1.2;x<room.x+room.w;x+=1.2)seams.push(x);
      geometry={seams};roofGeometry.set(room,geometry);return geometry;
    }
    function poly(points,fill,stroke,width=1){ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();}}
    function line(a,b,color,width=1){ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
    function strokeSegments(segments,color,width=1){if(!segments.length)return;ctx.beginPath();for(const [a,b]of segments){ctx.moveTo(...a);ctx.lineTo(...b);}ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
    function face(x1,y1,x2,y2,bottom,top,fill,stroke){poly([project(x1,y1,bottom),project(x2,y2,bottom),project(x2,y2,top),project(x1,y1,top)],fill,stroke);}
    function wallReveal(wall){return Math.max(wall.roomId?reveal(wall.roomId):0,wall.neighborRoomId?reveal(wall.neighborRoomId):0);}
    function drawWall(wall){
      const geometry=geometryForWall(wall),room=roomsById.get(wall.roomId),accent=accentFor(room),zoom=getZoom();
      const r=wallReveal(wall),front=wall.edge==='south'||wall.edge==='east',concourse=!wall.roomId;
      const h=concourse?(front?.28:2.95):(front?3.05-2.68*r:3.05);
      const a=project(wall.x1,wall.y1),b=project(wall.x2,wall.y2),c=project(wall.x2,wall.y2,h),d=project(wall.x1,wall.y1,h);
      ctx.save();
      const p=project(world.player.x,world.player.y),depth=(wall.x1+wall.y1+wall.x2+wall.y2)/2;
      if((r>.5||concourse)&&depth>world.player.x+world.player.y&&p[0]>Math.min(a[0],b[0])-14&&p[0]<Math.max(a[0],b[0])+14&&p[1]-30>Math.min(c[1],d[1])&&p[1]-68<Math.max(a[1],b[1]))ctx.globalAlpha=.24;
      poly([a,b,c,d],front?'#171f30':'#283346','#0a101e',.8*zoom);
      // Broad acoustic panels, a tough kick plate, and aluminum capping replace domestic trim.
      const lower=Math.min(.58,h-.04);if(lower>0)face(wall.x1,wall.y1,wall.x2,wall.y2,.025,lower,'#111826');
      if(h>.7)face(wall.x1,wall.y1,wall.x2,wall.y2,.61,.67,'#404b60');
      line(project(wall.x1,wall.y1,.07),project(wall.x2,wall.y2,.07),'#080c16',3*zoom);
      line(d,c,'#63738b',2.6*zoom);
      if(zoom>.3&&h>.9)strokeSegments(geometry.seams.map(([x,y])=>[project(x,y,.76),project(x,y,h-.12)]),'#131b2c',1.4*zoom);
      const rail=Math.min(h-.07,2.75);
      if(rail>.18){line(project(wall.x1,wall.y1,rail),project(wall.x2,wall.y2,rail),accent+'25',5*zoom);line(project(wall.x1,wall.y1,rail),project(wall.x2,wall.y2,rail),accent,1.15*zoom);}
      ctx.restore();
    }
    function drawDoorSign({room,x,y,alongX}){
      const accent=accentFor(room),zoom=getZoom(),center=project(x,y,3.12);
      ctx.save();ctx.translate(...center);ctx.rotate((alongX?1:-1)*Math.atan(1/Math.sqrt(3)));
      const text=room.name.toUpperCase();ctx.font='700 '+15*zoom+'px "Barlow Condensed",sans-serif';
      const tw=Math.max(80*zoom,ctx.measureText(text).width+24*zoom);
      ctx.fillStyle='#101726';ctx.strokeStyle=accent;ctx.lineWidth=1.1*zoom;ctx.fillRect(-tw/2,-14*zoom,tw,25*zoom);ctx.strokeRect(-tw/2,-14*zoom,tw,25*zoom);
      ctx.textAlign='center';ctx.fillStyle='#eef5ff';ctx.fillText(text,0,3.5*zoom);ctx.restore();
    }
    function drawRoof(room){
      const r=reveal(room.id);if(r>.995)return;
      ctx.save();ctx.globalAlpha=.75*(1-r);const {x,y,w,h}=room,z=3.12,zoom=getZoom(),accent=accentFor(room);
      const corners=[project(x,y,z),project(x+w,y,z),project(x+w,y+h,z),project(x,y+h,z)];
      poly(corners,'#1b2333','#080e1a',1.5*zoom);
      strokeSegments(geometryForRoof(room).seams.map(xx=>[project(xx,y+.12,z+.015),project(xx,y+h-.12,z+.015)]),'#33405766',.8*zoom);
      for(const [a,b]of[[corners[0],corners[1]],[corners[1],corners[2]],[corners[2],corners[3]],[corners[3],corners[0]]])line(a,b,'#54647c',2.6*zoom);
      line(corners[0],corners[1],accent+'a0',2*zoom);
      if(zoom>.16){
        const p=project(x+w/2,y+h/2,z+.02);ctx.translate(...p);ctx.transform(.9,.52,-.8,.46,0,0);ctx.textAlign='center';ctx.fillStyle='#d8e8fa';ctx.font='700 '+32*zoom+'px "Barlow Condensed",sans-serif';ctx.fillText(room.name.toUpperCase(),0,0);
        ctx.font='500 '+10*zoom+'px "DM Sans",sans-serif';ctx.fillStyle=accent;const count=room.systemIds?.length||0;ctx.fillText(count+' SYSTEM'+(count===1?'':'S')+'  /  '+(room.banks?.reduce((sum,b)=>sum+(b.count||0),0)||0)+' CABINETS',0,22*zoom);
      }
      ctx.restore();
    }
    function drawEntranceMarker(room){
      const zoom=getZoom();if(zoom<.3||!room.entrance)return;
      const entrance=room.entrance,edge=entrance.edge||room.doors?.[0]?.edge||'west';
      const normal={west:[-1,0],east:[1,0],north:[0,-1],south:[0,1]}[edge];
      const anchor=project(entrance.x+normal[0]*1.45,entrance.y+normal[1]*1.45,.06),target=project(entrance.x,entrance.y,.06);
      const ui=Math.max(.85,Math.min(1.2,zoom)),accent=accentFor(room);
      ctx.save();line(anchor,target,accent,1.5*ui);
      const angle=Math.atan2(target[1]-anchor[1],target[0]-anchor[0]),size=6*ui;
      poly([target,[target[0]-Math.cos(angle-.55)*size,target[1]-Math.sin(angle-.55)*size],[target[0]-Math.cos(angle+.55)*size,target[1]-Math.sin(angle+.55)*size]],accent);
      ctx.font='600 '+12*ui+'px "DM Sans",sans-serif';
      const text=room.name.toUpperCase(),w=ctx.measureText(text).width+24*ui,h=25*ui;
      const x=target[0]>=anchor[0]?anchor[0]-w:anchor[0],y=anchor[1]-h/2;
      ctx.beginPath();ctx.roundRect(x,y,w,h,5*ui);ctx.fillStyle='#121d30f5';ctx.fill();ctx.strokeStyle=accent;ctx.lineWidth=ui;ctx.stroke();
      ctx.fillStyle=accent;ctx.fillRect(x+7*ui,y+7*ui,2*ui,h-14*ui);
      ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillStyle='#e5f1ff';ctx.fillText(text,x+14*ui,anchor[1]+.5*ui);ctx.restore();
    }
    function drawRoomDetails(room){
      const r=reveal(room.id);if(r<.02||getZoom()<.28)return;
      const y=room.y+.025,accent=accentFor(room),signWidth=Math.min(6.4,room.w-1),left=room.x+(room.w-signWidth)/2;
      ctx.save();ctx.globalAlpha=r;
      const origin=project(left,y,2.96),right=project(left+signWidth,y,2.96),bottom=project(left,y,1.98);
      ctx.transform((right[0]-origin[0])/400,(right[1]-origin[1])/400,(bottom[0]-origin[0])/84,(bottom[1]-origin[1])/84,origin[0],origin[1]);
      ctx.fillStyle='#101726';ctx.fillRect(0,0,400,84);ctx.strokeStyle=accent;ctx.lineWidth=2;ctx.strokeRect(3,3,394,78);
      ctx.fillStyle=accent;ctx.font='700 31px "Barlow Condensed",sans-serif';ctx.textAlign='center';ctx.fillText(room.name.toUpperCase(),200,38,370);
      ctx.fillStyle='#b7c7de';ctx.font='500 10px "DM Sans",sans-serif';ctx.fillText('PICK A SYSTEM  ·  FIND YOUR NEXT HIGH SCORE',200,63);
      ctx.restore();
    }
    beginFrame();
    return {beginFrame,drawWall,drawDoorSign,drawRoof,drawRoomDetails,drawEntranceMarker,getCacheStats:()=>({geometryBuilds,rooms:roomsById.size})};
  }
  root.ArcadeArchitecture={create};
})(window);

