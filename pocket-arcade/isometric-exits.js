/* Interior wayfinding. The same doorway graph drives automatic travel. */
(function(root){
  'use strict';
  function target(world){
    if(world.area==='street')return null;
    const door=world.routeTo('street');
    if(!door)return null;
    const p=world.player,f=world.stairFloor,home=world.houseFloor;
    const label=door.stair?'STAIRS '+(door.up?'UP':'DOWN')+' TO '+door.code:'TO STREET';
    const at=({x,y},kind)=>({x,y,kind,label});
    const room=world.houseRoom||world.getRoomAt(p.x,p.y);
    if(room)return at(home?{x:room.partition,y:f.y+f.h/2}:room.entrance,'room');
    const hall=f?.stairHall;
    if(hall){
      const passage=f.passage,gate={x:hall.x,y:hall.cy};
      const bend=home?{x:passage.x+passage.w/2,y:hall.cy}:null;
      const inHall=world.inStairHall;
      if(door.stair){
        if(!inHall){
          if(home){
            if(p.y<-.6)return at({x:bend.x,y:0},'passage');
            if(p.y<hall.cy-passage.w/2+.25)return at(bend,'turn');
          }
          return at(gate,'hall');
        }
        // Aim at the open end of the flight before pointing up its run.
        if(Math.abs(p.x-door.x)>1)return at({x:door.x,y:hall.cy},'landing');
        return at(door,'stairs');
      }
      if(inHall){
        const flight=f.stairs.find(d=>Math.abs(d.x-p.x)<1.2&&(p.y-d.start)*d.side<0);
        if(flight)return at({x:flight.x,y:hall.cy},'landing');
        return at(gate,'hall');
      }
      if(home&&p.y>-.9&&p.x>passage.x){
        if(p.y>hall.cy-passage.w/2&&p.x>bend.x+.65)return at(bend,'turn');
        return at({x:bend.x,y:-1.25},'passage');
      }
      if(!home&&p.x>passage.x)return at({x:passage.x,y:hall.cy},'passage');
    }
    // Clear the door jambs and the vending machines before turning
    // along the front wall. Approach the outside door from the inside.
    if(!home&&f&&Math.abs(p.x)>1&&p.y<door.y+2)
      return at({x:door.x,y:door.y+3},'foyer');
    if(home&&Math.abs(p.x)>1&&p.y>-1.25)return at({x:0,y:-1.6},'foyer');
    return at(door,'street');
  }

  // Keep the sign readable on a TV even when its door is across a large
  // gallery. The arrow uses the projected floor direction, not world axes.
  function layout(goal,player,project,width,height,visitors=[player]){
    const [x,y]=project(goal.x,goal.y),[px,py]=project(player.x,player.y);
    const scale=Math.min(width/215,height/155,Math.max(.72,Math.min(1.45,width/1280,height/720)));
    const padX=100*scale;
    const sx=Math.max(padX,Math.min(width-padX,x));
    // Leave room for the floating floor map, title strip and action bar.
    const top=Math.min(height*.4,(sx<width*.34||sx>width*.72?274:109)*scale);
    const bottom=height-Math.min(height*.24,124*scale);
    let sy=Math.max(top,Math.min(bottom,y-101*scale));
    const unit=Math.abs(project(0,0)[1]-project(0,0,1)[1]);
    for(const p of visitors){
      const [u,v]=project(p.x,p.y,p.height||0);
      const near=99*scale+unit*.54;
      if(Math.abs(sx-u)>near||sy>v+56*scale)continue;
      sy=Math.max(top,Math.min(sy,v-unit*1.94-43*scale));
    }
    const angle=Math.atan2(y-py,x-px);
    return {x:sx,y:sy,angle,scale};
  }

  function draw(g,world,project,width,height){
    const goal=target(world);
    if(!goal)return;
    const visitors=world.visitors.map(p=>({x:p.x,y:p.y,height:world.heightAt(p)}));
    const {x,y,scale,angle}=layout(goal,world.player,project,width,height,visitors);
    g.save();g.translate(x,y);g.scale(scale,scale);
    g.shadowColor='rgba(0,12,22,.66)';g.shadowBlur=10*scale;g.shadowOffsetY=4*scale;
    g.fillStyle='#05242a';g.fillRect(-89,-34,178,68);
    g.shadowOffsetY=0;g.shadowColor='#32ffb991';g.shadowBlur=9*scale;
    g.fillStyle='#a2ffda';g.fillRect(-86,-31,172,62);
    g.shadowBlur=0;
    g.fillStyle='#006044';g.fillRect(-84,-29,168,58);
    g.fillStyle='#f5fff9';g.fillRect(-78,-23,31,32);
    // Running figure, lettering and arrow use high contrast at every zoom.
    g.save();g.translate(-63,-6);
    g.fillStyle=g.strokeStyle='#006044';g.lineWidth=3.4;g.lineCap='round';
    g.beginPath();g.arc(4,-10,3.1,0,Math.PI*2);g.fill();
    g.beginPath();g.moveTo(-10,-2);g.lineTo(-6,-7);g.lineTo(1,-5);
    g.lineTo(7,0);g.lineTo(11,-1);g.moveTo(1,-5);g.lineTo(-3,2);
    g.lineTo(4,5);g.lineTo(8,11);g.moveTo(-3,2);g.lineTo(-7,9);g.lineTo(-12,9);g.stroke();
    g.restore();
    g.textAlign='center';g.textBaseline='middle';g.font='900 35px Arial, sans-serif';g.fillText('EXIT',1,-5,82);
    g.font='bold 13px Arial, sans-serif';g.fillText(goal.label,0,20,150);
    g.translate(62,-6);g.rotate(angle);
    g.beginPath();g.moveTo(-15,-3);g.lineTo(2,-3);g.lineTo(-4,-10);g.lineTo(0,-14);
    g.lineTo(15,0);g.lineTo(0,14);g.lineTo(-4,10);g.lineTo(2,3);g.lineTo(-15,3);g.fill();
    g.restore();
  }
  const api={target,layout,draw};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeExits=api;
})(typeof window==='undefined'?globalThis:window);
