/* Stable controller roles and screen-edge geometry for the two visitors. */
(function(root){
  'use strict';
  function station(pad){
    if(!pad||pad.connected===false)return{x:0,y:0,action:false,back:false,anyButton:false,connected:false};
    const button=i=>!!pad.buttons[i]?.pressed;
    let x=pad.axes[0]||0,y=pad.axes[1]||0;
    if(Math.hypot(x,y)<.2)x=y=0;else{x=Math.abs(x)<.15?0:x;y=Math.abs(y)<.15?0:y;}
    x+=(button(15)?1:0)-(button(14)?1:0);y+=(button(13)?1:0)-(button(12)?1:0);
    const anyButton=pad.buttons.some(b=>b?.pressed);
    return{x,y,action:button(0)||button(9),back:button(1)||button(8),anyButton,connected:true};
  }
  function readPads(pads=[]){return{primary:station(pads[0]),secondary:station(pads[1])};}
  // Identical DragonRise encoders can trade browser indexes on reconnect.
  // The cabinet service reads current X/Y and buttons by physical USB port.
  function cabinetInput(events,now=()=>performance.now()){
    const neutral=readPads();
    let current=neutral,expires=0;
    function clear(){current=neutral;expires=0;}
    function pad(value){
      if(!Array.isArray(value)||value.length!==3)return null;
      const [x,y,mask]=value;
      if(!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(x)>1||Math.abs(y)>1||
         !Number.isInteger(mask)||mask<0||mask>4095)return null;
      return {axes:[x,y],buttons:Array.from({length:12},(_,i)=>({pressed:!!(mask&(1<<i))}))};
    }
    events.onmessage=event=>{
      try{
        const pair=JSON.parse(event.data);
        if(!Array.isArray(pair)||pair.length!==2)return clear();
        current=readPads(pair.map(pad));
        expires=now()+900;
      }catch{clear();}
    };
    events.onerror=clear;
    return ()=>now()<expires?current:neutral;
  }
  function edgeMarker(point,width,height,away=false){
    const [x,y]=point;
    if(![x,y,width,height].every(Number.isFinite))return null;
    if(!away&&x>=20&&x<=width-20&&y>=20&&y<=height-20)return null;
    const cx=width/2,cy=(90+height-94)/2,dx=x-cx,dy=y-cy||(!dx?-1:0);
    const hw=Math.max(8,width/2-(away?84:44)),hh=Math.max(8,(height-184)/2);
    // A different floor always gets an edge marker, even if its door is visible.
    const t=1/Math.max(Math.abs(dx)/hw,Math.abs(dy)/hh,away?0:1);
    return{x:cx+dx*t,y:cy+dy*t,angle:Math.atan2(dy,dx)};
  }
  const api={readPads,cabinetInput,edgeMarker};root.ArcadePlayers=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
