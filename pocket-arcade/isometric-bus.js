/* Village Transit. A stop is filmed from the opposite curb, looking back at
   the real shelter and its neighborhood. Only the foreground bay is staged. */
(function(root){
  'use strict';
  const SQ=1/Math.sqrt(3),DOOR=2.32,FAR_CURB=-1.88;
  const assets=['shuttle','shuttle-rear','shuttle-front'].map(key=>'isometric-assets/town/'+key+'.webp');
  const clamp=t=>Math.max(0,Math.min(1,t));
  const ease=t=>(t=clamp(t),t*t*(3-2*t));
  // The two halves meet on black, with the entire bus out of frame.
  const STOP=5.48;
  function pose(elapsed){
    const arriving=elapsed>=STOP,t=arriving?elapsed-STOP:elapsed;
    const drive=clamp((t-3.99)/1.24)**2-clamp((1.55-t)/1.33)**2;
    const open=ease((t-1.61)/.36)-ease((t-3.55)/.36);
    const riders=[0,1].map(index=>{
      const progress=clamp((t-2-index*.56)/.97);
      const aboard=arriving?1-progress:progress;
      const walk=ease(aboard*.88)/ease(.88);
      const y=(index?3.97:3.11)*(1-walk)+.18*walk;
      return {index,aboard,visible:aboard<1,moving:aboard>0&&aboard<1,
        x:DOOR+(index?-.55:.45)*(1-ease(aboard/.55)),
        y,z:.33*ease((1.77-y)/.43)+.56*ease((1.28-y)/.91),
        facing:aboard===0?'ne':arriving?'sw':'ne'};
    });
    return {arriving,t,drive,open,riders,fade:1-Math.min(clamp(t/.22),clamp((STOP-t)/.24))};
  }

  class Ride{
    constructor(from,route,manual=false,wander=false,order=null){
      this.from=from;this.route=route;this.manual=manual;this.wander=wander;
      this.order=order;
      this.elapsed=0;this.transferred=false;this.done=false;
    }
    get guided(){return this.wander||!!this.order;}
    advance(dt,transfer,skip=false){
      if(this.done)return;
      // Waking the cabinet before departure leaves the players at the
      // original stop. A manual ride still supports skipping to its end.
      if(skip&&this.guided&&!this.transferred){this.done=true;return;}
      this.elapsed=skip?2*STOP:Math.min(2*STOP,this.elapsed+dt*(this.guided ? .76 : 1));
      if(!this.transferred&&this.elapsed>=STOP){
        this.transferred=transfer(this.route.to.id);
        if(!this.transferred)this.done=true;
      }
      if(this.elapsed>=2*STOP)this.done=true;
    }
    get stop(){return this.transferred?this.route.to:this.from;}
    // The map connects shelters while the shuttle drives away and pulls
    // back in. Hold the marker at each curb while the doors are open.
    get progress(){return Math.round(1000*ease((this.elapsed-3.99)/(STOP+1.55-3.99)))/1000;}
    get scene(){
      const frame=pose(this.elapsed);
      if(this.guided){
        // Dissolve into and out of the close-up, keeping the bus's own
        // blackout between stops while both passengers are aboard.
        if(!this.transferred&&frame.t<.56)frame.fade=1-ease(frame.t/.56);
        if(this.transferred&&frame.t>STOP-.56)frame.fade=1-ease((STOP-frame.t)/.56);
      }
      return frame;
    }
  }

  function view(stop,width,height){
    const scale=Math.min(width/13.7,height/12.45);
    // Frame the door and both waiting positions, with the stop sign behind.
    const x=stop.x-DOOR,y=stop.y+2.66;
    // Clear the full sprite along at least one axis before switching streets.
    const distance=Math.min(width/(2*scale)+6,(height*.575/scale+7.8)/SQ);
    const span=width/(4*scale)+height/(2*scale*SQ)+2;
    return {x,y,scale,distance,span,curb:y+FAR_CURB};
  }

  function drawBay(g,town,shot,origin){
    const {x,y,span,scale}=shot;
    g.save();g.translate(...origin);g.scale(scale,scale);
    g.transform(1,SQ,-1,SQ,0,0);
    const rect=(u,v,w,h,color)=>{g.fillStyle=color;g.fillRect(u,v,w,h);};
    const strip=(v,h,color)=>rect(-span,v,2*span,h,color);
    // Asphalt, gutters, painted stop line and a tactile boarding strip.
    strip(FAR_CURB,3.59,'#303b54');
    strip(FAR_CURB,.1,'#b5b9be');
    strip(-1.78,.17,'#1d293d');
    strip(-1.56,.048,'#9099a8');
    strip(1.34,.22,'#1c263c');
    strip(1.53,5,'#8394a1');
    for(let j=0;j<4;j++){
      for(let i=-Math.ceil(span/1.5);i<=span/1.5;i++){
        rect(i*1.5,1.58+j*1.5,1.476,1.476,(i+j)%2?'#b6bec1':'#bec5c6');
      }
    }
    strip(1.53,.12,'#f2e7d2');
    strip(1.72,.24,'#ffbc57');
    strip(1.97,.032,'#ab7649');
    strip(6.15,span,town.seasons.palette.ground);
    strip(6.11,.11,'#405469');
    strip(6.07,.05,'#fff0ca');
    for(let i=-Math.ceil(span);i<span;i++){
      rect(i,1.72,.024,.24,'#a97143');
      for(let n=0;n<5;n++)rect(i+.078+n*.2,1.81,.062,.06,'#ffe5a1');
      if(!(i%2))rect(i,-1.4,1.2,.078,'#fade8f');
    }
    rect(-4.6,1.16,9.2,.063,'#ffda7e');
    for(const u of [-4.6,4.55])rect(u,-.25,.059,1.43,'#ffda7e');
    g.restore();
    for(const [key,u,v,size] of [['rosebench',-2.85,3.27,.86],['planter',-.36,3.27,.86],
        ['planter',5.65,3.27,.86],['topiary',-3.92,6.86,.92],['maple',-.85,8.68,.87],['linden',4.1,8.92,1]]){
      town.sprite(key,x+u,y+v,0,size);
    }
  }

  function paint(g,images,ride,shot,origin,town,drawRider){
    const {scale:s,distance}=shot;
    const {t,drive,open,riders}=pose(ride.elapsed),offset=distance*drive;
    drawBay(g,town,shot,origin);
    g.save();
    g.translate(...origin);g.scale(s,s);
    g.save();
    g.translate(offset,offset*SQ);
    g.save();g.transform(1,SQ,-1,SQ,0,0);
    for(const [spread,color] of [[.22,'#0a12252e'],[.1,'#0a12254c'],[0,'#0a122578']]){
      g.beginPath();g.roundRect(-3.84-spread,-1.25-spread,7.71+2*spread,2.62+2*spread,.39);g.fillStyle=color;g.fill();
    }
    for(const y of [-.8,.8]){
      const beam=g.createLinearGradient(3.8,y,6.6,y);
      beam.addColorStop(0,'#fff3a44d');beam.addColorStop(1,'#fff3a400');
      g.fillStyle=beam;g.beginPath();g.moveTo(3.8,y-.18);g.lineTo(6.6,y-.93);g.lineTo(6.6,y+.93);g.lineTo(3.8,y+.18);g.fill();
    }
    g.restore();
    // All Blender layers share the ortho camera and ground pivot.
    function layer(i,slide){
      g.drawImage(images.get(assets[i]),slide-5.8,slide*SQ-7.6,11.6,11.2);
    }
    layer(0,0);
    // Spin the wheel hubs by the distance traveled, independent of frame rate.
    for(const axle of [-2.42,1.02]){
      g.save();
      g.transform(1,SQ,0,1,axle-1.36,(axle+1.36)*SQ-.63);
      g.scale(1,2*SQ);g.rotate(offset/.545);
      g.fillStyle='#354f6c';g.beginPath();g.arc(0,0,.255,0,Math.PI*2);g.fill();
      g.fillStyle='#ffe9bb';g.beginPath();g.arc(0,0,.142,0,Math.PI*2);g.fill();
      for(let i=0;i<6;i++){
        g.rotate(Math.PI/3);g.fillStyle='#b1cfda';g.beginPath();g.arc(.204,0,.031,0,Math.PI*2);g.fill();
      }
      g.restore();
    }
    layer(1,-open*.73);layer(2,open*.73);
    // The front blind faces +X, with lettering running along -Y.
    g.save();
    g.transform(1,-SQ,0,1,3.94,3.94*SQ-3.04);
    g.scale(.01,.01);
    g.fillStyle='#ffda76';g.textAlign='center';g.textBaseline='middle';g.font='900 23px monospace';
    g.fillText(ride.route.to.name.toUpperCase(),0,0,182);
    g.restore();
    if((t<1.7||t>3.7)&&t%.63<.32){
      const glow=g.createRadialGradient(2.87,1.847,.024,2.87,1.847,.45);
      glow.addColorStop(0,'#fffad1');glow.addColorStop(.32,'#ffb425a8');glow.addColorStop(1,'#ffa11400');
      g.fillStyle=glow;g.fillRect(2.42,1.397,.9,.9);
    }
    g.restore();
    g.restore();

    // Walk up the visible steps, then pass behind the near door jamb.
    for(const p of riders.filter(p=>p.visible).sort((a,b)=>a.x+a.y-b.x-b.y)){
      const u=p.x-p.y,v=(p.x+p.y)*SQ-p.z;
      g.save();
      if(p.y<1.96){
        const right=DOOR+.70-1.38;
        g.beginPath();g.rect(0,0,origin[0]+s*right,g.canvas.height*4);g.clip();
        g.globalAlpha=clamp((p.y-.21)/.54);
      }
      drawRider(p,[origin[0]+s*u,origin[1]+s*v],s);
      g.restore();
    }
  }

  function caption(g,width,height,ride){
    const {route,transferred,stop}=ride;
    const k=Math.min(1.5,width/510,height/720);
    g.save();
    g.scale(k,k);g.translate(24,24);
    g.textAlign='left';g.textBaseline='middle';
    g.font='800 23px "DM Sans",sans-serif';
    const span=Math.max(230,Math.min(336,g.measureText(stop.name).width+112));
    g.fillStyle='#0c1932ee';g.beginPath();g.roundRect(0,0,span,76,15);g.fill();
    g.fillStyle=route.color;g.beginPath();g.roundRect(14,14,48,48,10);g.fill();
    g.fillStyle='#102237';g.textAlign='center';g.font='900 22px monospace';g.fillText(route.code,38,39);
    g.textAlign='left';g.fillStyle=route.color;g.font='800 12px "DM Sans",sans-serif';
    g.fillText(transferred?'ARRIVING AT':'DEPARTING FROM',78,23);
    g.font='800 23px "DM Sans",sans-serif';g.fillStyle='#fff8e5';g.fillText(stop.name,77,49,span-92);
    g.restore();
  }
  const api={assets,pose,view,Ride,STOP,paint,caption};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeBus=api;
})(typeof window==='undefined'?globalThis:window);
