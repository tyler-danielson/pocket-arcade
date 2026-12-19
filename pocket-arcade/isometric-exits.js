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

  // Fixed floor stencils, in world units. The lobby, flight and street
  // door already have their own mats. Only mark the route between them.
  function markings(world){
    const f=world.stairFloor;
    if(!f)return [];
    const home=world.houseFloor,marks=[],next=target(world);
    function stamp(x,y,dx,dy,active){
      marks.push({x,y,angle:dx?-Math.PI/2:0,side:dx||dy,active});
    }
    for(const r of f.rooms){
      const {x,y,edge}=home?{x:r.partition,y:f.y+f.h/2}:r.entrance;
      const dx=home?-Math.sign(r.x):edge==='east'?1:edge==='west'?-1:0;
      const dy=dx?0:edge==='south'?1:-1;
      stamp(x-.78*dx,y-.78*dy,dx,dy,next?.kind==='room'&&x===next.x&&y===next.y);
    }
    if(f.stairHall){
      const {x,cy}=f.stairHall;
      const ground=f.doors.some(d=>d.destination==='street');
      if(ground)stamp(x-1.14,cy,-1,0,next?.kind==='hall');
      if(home)stamp(f.passage.x+f.passage.w/2,cy,ground?0:1,ground?-1:0,next?.kind==='turn');
    }
    return marks;
  }
  function draw(g,world,plane){
    for(const mark of markings(world)){
      plane(mark.x,mark.y,.06,'floor',()=>{
        g.rotate(mark.angle);
        g.globalAlpha*=mark.active ? .94 : .72;
        g.fillStyle='#161827bd';g.fillRect(-.75,-.32,1.5,.64);
        g.fillStyle='#ffebc1';g.textAlign='center';g.textBaseline='middle';
        g.scale(.01,.01);g.font='bold 31px sans-serif';g.fillText('EXIT',0,0,78);
        g.strokeStyle=g.fillStyle;g.lineWidth=6;
        for(const x of [-55,55]){
          g.beginPath();g.moveTo(x-10,-5*mark.side);g.lineTo(x,6*mark.side);
          g.lineTo(x+10,-5*mark.side);g.stroke();
        }
      });
    }
  }
  const api={target,markings,draw};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeExits=api;
})(typeof window==='undefined'?globalThis:window);
