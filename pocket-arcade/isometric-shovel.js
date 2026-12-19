/* Snow shovels. The blade moves volume between columns of snow in town
   coordinates. The finer footprint texture is independent of this material. */
(function(root){
  'use strict';
  const {min,max,abs,floor,ceil,hypot,sin,cos}=Math;
  const BASE=.32,R=8,SIDE=32,SPAN=SIDE/R,CAP=96,REACH=.81,HALF=.675;
  const PIXELS=6,PADDING=78,DENSITY=PIXELS*R;
  const key=(x,y)=>x*1048576+y;
  const offsets=[1,-1,33,-33,32,-32,34,-34];
  const levels=Array.from({length:64},(_,i)=>{
    const t=i/63;
    return 'rgb('+[76+t*179,121+t*134,171+t*84].map(Math.round).join(',')+')';
  });

  function terrain(allowed=()=>true){
    const tiles=new Map();
    let visible=[],bed=BASE,pending=0;
    function tile(i,j,write){
      const u=floor(i/SIDE),v=floor(j/SIDE),id=key(u,v);
      let b=tiles.get(id);
      if(!b&&write){
        if(tiles.size===CAP)tiles.delete(tiles.keys().next().value);
        b={u,v,x:u*SPAN,y:v*SPAN,dirty:true,depth:new Float32Array(SIDE*SIDE).fill(bed),
          open:new Int8Array(SIDE*SIDE)};
        tiles.set(id,b);
      }
      return b;
    }
    const index=(i,j)=>(i&31)+(j&31)*SIDE;
    function read(i,j){return tile(i,j)?.depth[index(i,j)]??bed;}
    function open(i,j){
      const b=tile(i,j,true),k=index(i,j);
      if(!b.open[k])b.open[k]=allowed((i+.5)/R,(j+.5)/R)?1:-1;
      return b.open[k]===1;
    }
    function set(i,j,h){
      const b=tile(i,j,true);
      b.depth[index(i,j)]=h;b.dirty=b.changed=true;
      if((i&31)<=1||(i&31)>=30||(j&31)<=1||(j&31)>=30){
        for(const dx of [-2,0,2])for(const dy of [-2,0,2]){
          const n=tile(i+dx,j+dy);
          if(n)n.dirty=n.changed=true;
        }
      }
    }

    // A local working set follows the blade. The rear face holds the cut
    // open. Ahead of it, steep slopes relax into the lowest open neighbors.
    const a=new Float32Array(33*33),before=new Float32Array(a.length);
    const free=new Uint8Array(a.length),edge=new Float32Array(a.length);
    function push(x,y,dx,dy){
      const left=floor(x*R)-16,top=floor(y*R)-16;
      let load=0,area=0;
      for(let row=0,k=0;row<33;row++)for(let col=0;col<33;col++,k++){
        const i=left+col,j=top+row,ox=(i+.5)/R-x,oy=(j+.5)/R-y;
        const along=ox*dx+oy*dy,across=abs(oy*dx-ox*dy);
        const cut=across<HALF&&along>-.22&&along<=.04;
        const lip=across<HALF+.02&&along>.04&&along<.35;
        const valid=open(i,j);
        before[k]=a[k]=read(i,j);
        free[k]=valid&&(along>.04||across>HALF+.03)?1:0;
        if(valid&&cut){load+=a[k];a[k]=0;}
        edge[k]=valid&&lip?(1-across*.54)*(.42+along):0;
        area+=edge[k];
      }
      // No outlet at a wall means no excavation. Never delete trapped snow.
      if(!area||!load)return 0;
      for(let k=0;k<a.length;k++)a[k]+=edge[k]*load/area;
      // A narrow outlet can concentrate the whole load in a few cells.
      // Give high banks time to spill sideways. If the blade is wedged
      // against a solid corner, leave the original snow in place.
      for(let pass=0;pass<32;pass++){
        const reverse=pass%2;
        for(let n=34;n<a.length-34;n++){
          const k=reverse?a.length-n-1:n;
          if(!free[k]||a[k]<=bed+.005||k%33===0||k%33===32)continue;
          let lowest=k,biggest=0;
          for(let d=0;d<8;d++){
            const j=k+offsets[d];
            if(!free[j])continue;
            const rise=a[k]-a[j]-(d<4?.118:.167);
            if(rise>biggest){biggest=rise;lowest=j;}
          }
          if(biggest>.001){
            const move=min(a[k]-bed,biggest*.47);
            a[k]-=move;a[lowest]+=move;
          }
        }
        if(pass%8===7){
          let peak=0;
          for(let k=0;k<a.length;k++)peak=max(peak,a[k]);
          if(peak<=1.8)break;
          if(pass===31)return 0;
        }
      }
      for(let k=0;k<a.length;k++)if(a[k]!==before[k])set(left+k%33,top+floor(k/33),a[k]);
      return load/(R*R);
    }

    // Fresh flakes raise the undisturbed bed as well as filling low spots.
    // Work in thin layers so an idle street can reuse its cached meshes.
    function accumulate(seconds){
      if(!(seconds>0&&Number.isFinite(seconds)))return false;
      pending+=seconds;
      const layers=floor(pending/3);
      if(!layers)return false;
      pending-=3*layers;
      const fresh=layers*.015,previous=bed;
      bed=min(.5,bed+fresh);
      for(const b of tiles.values()){
        let changed=false;
        for(let k=0;k<b.depth.length;k++){
          const h=b.depth[k];
          // Wind gradually softens older banks once the ground is full.
          const next=h<=previous+.0001?min(bed,h+fresh):max(bed,min(1.79,h+bed-previous-(fresh-bed+previous)*.35));
          b.depth[k]=next;
          if(abs(next-bed)>.0001)changed=true;
        }
        b.changed=changed;b.dirty=true;
      }
      return true;
    }

    // One short strip at the truck's cutting edge. A tilted blade sends
    // most material to the right. A full shoulder leaves slush on the road.
    const cuts=[],shoulders=[];
    function plow(x,y,dx,dy,half){
      const reach=ceil((half+.94)*R),u=floor(x*R),v=floor(y*R);
      cuts.length=shoulders.length=0;
      let load=0,room=0;
      for(let j=v-reach;j<=v+reach;j++)for(let i=u-reach;i<=u+reach;i++){
        const a=(i+.5)/R-x,b=(j+.5)/R-y,side=b*dx-a*dy;
        const along=a*dx+b*dy+.16*side;
        if(along>.04||along<-.21||abs(side)>half+.9||!open(i,j))continue;
        const h=read(i,j);
        if(abs(side)<=half){
          if(h>.012){cuts.push(i,j,h-.012);load+=h-.012;}
        }else{
          const t=(abs(side)-half)/.9;
          const cap=max(0,bed+(side>0?1.18:.84)*(1-t*t)-h);
          if(cap){shoulders.push(i,j,cap);room+=cap;}
        }
      }
      const moved=min(room,load);
      if(!moved)return 0;
      for(let k=0;k<cuts.length;k+=3){
        const i=cuts[k],j=cuts[k+1];
        set(i,j,read(i,j)-cuts[k+2]*moved/load);
      }
      for(let k=0;k<shoulders.length;k+=3){
        const i=shoulders[k],j=shoulders[k+1];
        set(i,j,read(i,j)+shoulders[k+2]*moved/room);
      }
      return moved/R/R;
    }

    // Compact only raised snow under a swept footprint. Ordinary flat snow
    // keeps its fine print texture and costs no terrain patches. The pressure
    // packs most of the powder, rolling the loose fraction to either side.
    function cross(x0,y0,x1,y1,half,vehicle=false){
      if(!tiles.size)return 0;
      const u=x1-x0,v=y1-y0,d=hypot(u,v);
      if(d<.001||d>2.4)return 0;
      const dx=u/d,dy=v/d,lip=vehicle?.34:.19,r=half+lip;
      const left=floor((min(x0,x1)-r)*R),right=floor((max(x0,x1)+r)*R);
      const top=floor((min(y0,y1)-r)*R),bottom=floor((max(y0,y1)+r)*R);
      let moved=0;
      shoulders.length=0;
      for(let j=top;j<=bottom;j++)for(let i=left;i<=right;i++){
        const a=(i+.5)/R-x0,b=(j+.5)/R-y0;
        const along=a*dx+b*dy;
        if(along<-.105||along>d+.105)continue;
        const side=abs(b*dx-a*dy);
        if(side>r)continue;
        const h=read(i,j);
        if(side>half){
          if(h<bed+.23)shoulders.push(i,j);
          continue;
        }
        if(h<=bed+.008)continue;
        // Tires dig two deeper ruts. The bumper flattens the ridge between.
        const tread=vehicle&&abs(side-half*.8)<.146;
        const height=bed*(vehicle?(tread?.14:.84):.42);
        const t=max(0,1-(half-side)/.105);
        const packed=height+(h-height)*t*t;
        if(h-packed<.005)continue;
        set(i,j,packed);
        moved+=h-packed;
      }
      if(!moved)return 0;
      const spill=min(.14,moved*.36/max(2,shoulders.length));
      if(spill>.006)for(let k=0;k<shoulders.length;k+=2){
        const i=shoulders[k],j=shoulders[k+1],h=read(i,j);
        if(h>=bed*.9&&open(i,j))set(i,j,min(bed+.23,h+spill));
      }
      return moved/R/R;
    }

    // Gather loose snow around the build spot, favoring raised banks.
    // An incomplete scoop costs nothing.
    function pack(x,y,volume){
      const cells=[],u=floor(x*R),v=floor(y*R);
      let available=0;
      for(let j=v-10;j<=v+10;j++)for(let i=u-10;i<=u+10;i++){
        const r=hypot((i+.5)/R-x,(j+.5)/R-y);
        if(r>1.21||!open(i,j))continue;
        const h=read(i,j);
        if(h<=.001)continue;
        cells.push({i,j,h,score:h-r*.36});available+=h;
      }
      let need=volume*R*R;
      if(available<need)return false;
      cells.sort((a,b)=>b.score-a.score);
      for(const {i,j,h} of cells){
        const amount=min(h,need);
        set(i,j,h-amount);
        need-=amount;
        if(need<1e-6)break;
      }
      return true;
    }

    // A unit of height projects straight up by one scale unit. In the
    // floor canvas that is sqrt(3)/2 along each axis, independent of zoom.
    const lift=DENSITY*Math.sqrt(3)/2;
    function rebuild(b){
      const px=PIXELS,pad=PADDING,size=px*SIDE;
      if(!b.art){
        const canvas=document.createElement('canvas');
        canvas.width=canvas.height=size+pad+16;
        b.art=canvas.getContext('2d');
        b.rise=new Float32Array(33*33);
      }
      const c=b.art;c.clearRect(0,0,c.canvas.width,c.canvas.height);
      const ox=b.u*SIDE,oy=b.v*SIDE,holes=new Path2D();
      // Separable smoothing across the tile border rounds a diagonal cut.
      // Only raised material contributes, so a bare cell can't pull the
      // surface below the pavement and produce a jagged, hanging edge.
      const grid=new Float32Array(36*36),smooth=new Float32Array(36*33);
      for(let j=0;j<36;j++){
        for(let i=0;i<36;i++)grid[j*36+i]=read(ox+i-2,oy+j-2);
        for(let i=0;i<=SIDE;i++){
          const k=j*36+i;
          smooth[j*33+i]=(max(0,grid[k]-bed)+5*max(0,grid[k+1]-bed)+
            5*max(0,grid[k+2]-bed)+max(0,grid[k+3]-bed))/12;
        }
      }
      b.peak=0;
      for(let y=0;y<=SIDE;y++)for(let x=0;x<=SIDE;x++){
        const k=y*33+x;
        const rise=(smooth[k]+5*smooth[k+33]+5*smooth[k+66]+smooth[k+99])/12;
        const ripple=sin((x+ox)*1.1+(y+oy)*.27)+cos((y+oy)*.63-(x+ox)*.35);
        const z=rise+min(.012,rise*.17)*ripple;
        b.rise[k]=z;
        b.peak=max(b.peak,z);
      }
      for(let y=0;y<SIDE;y++){
        let start=-1;
        for(let x=0;x<=SIDE;x++){
          const k=(y+2)*36+x+2;
          if(x<SIDE&&grid[k]<bed*.8){if(start<0)start=x;}
          else if(start>=0){
            holes.rect(b.x+start/R,b.y+y/R,(x-start)/R,1/R);
            start=-1;
          }
        }
      }
      // Shade shared vertices so a long windrow reads as a continuous
      // curved slope instead of alternating light and dark grid squares.
      const light=new Float32Array(33*33);
      for(let j=0;j<=SIDE;j++)for(let i=0;i<=SIDE;i++){
        const k=j*33+i;
        const dx=(b.rise[k+(i<SIDE)]-b.rise[k-(i>0)])*R*(i&&i<SIDE?.5:1);
        const dy=(b.rise[k+33*(j<SIDE)]-b.rise[k-33*(j>0)])*R*(j&&j<SIDE?.5:1);
        const diffuse=(.76+.58*dx+.22*dy)/Math.sqrt(1+dx*dx+dy*dy);
        const grain=sin((i+ox)*113.4+(j+oy)*79.1)*.021;
        light[k]=max(.19,min(1,.42+diffuse*.61+grain));
      }
      for(let d=0;d<SIDE*2-1;d++)for(let x=max(0,d-SIDE+1);x<=min(d,SIDE-1);x++){
        const y=d-x,k=(y+2)*36+x+2,n=y*33+x;
        const h=grid[k],l=b.rise[n],r=b.rise[n+1],p=b.rise[n+33],q=b.rise[n+34];
        const X=pad+x*px,Y=pad+y*px;
        if(max(l,r,p,q)<.001){
          if(h<bed*.8&&h>.015){
            c.fillStyle='rgba(222,239,251,'+min(.96,h/bed*1.15)+')';
            c.fillRect(X,Y,px,px);
          }
          continue;
        }
        const L=l*lift,Rt=r*lift,P=p*lift,Q=q*lift;
        const a=light[n],b1=light[n+1],b2=light[n+33],z=light[n+34];
        const mid=(a+b1+b2+z)*.25;
        let color=levels[Math.round(mid*63)];
        if(abs(a-z)>.07&&abs(px+L-Q)>.5){
          const ramp=c.createLinearGradient(X-L,Y-L,X+px-Q,Y+px-Q);
          ramp.addColorStop(0,levels[Math.round(a*63)]);
          ramp.addColorStop(.5,color);
          ramp.addColorStop(1,levels[Math.round(z*63)]);
          color=ramp;
        }
        c.globalAlpha=min(1,max(l,r,p,q)*15);
        c.beginPath();c.moveTo(X-L,Y-L);c.lineTo(X+px-Rt,Y-Rt);
        c.lineTo(X+px-Q,Y+px-Q);c.lineTo(X-P,Y+px-P);c.closePath();
        c.fillStyle=c.strokeStyle=color;c.lineWidth=1.06;c.fill();c.stroke();c.globalAlpha=1;
      }
      b.holes=holes;b.dirty=false;
    }

    // The camera looks down rays of constant x-y. For each column across
    // a sprite, find the highest projected point between it and the camera.
    // The same vertices drive the lit surface and the visibility boundary.
    function horizon(q,depth){
      let top=Infinity;
      for(const b of visible){
        if(!b.peak)continue;
        const col=q-(b.u-b.v)*SIDE;
        if(abs(col)>SIDE)continue;
        const start=(b.u+b.v)*SIDE+abs(col),end=start+2*(SIDE-abs(col));
        if(end<depth||start-depth>R*(b.peak+.25)*Math.sqrt(3))continue;
        const first=max(0,ceil((depth-start)*.5));
        let k=max(col,0)+33*max(-col,0)+first*34;
        for(let d=start+2*first;d<=end;d+=2,k+=34){
          const offset=(d-depth)/(R*Math.sqrt(3));
          if(offset-b.peak>=min(top,.25))break;
          const h=b.rise[k];
          if(h>.006)top=min(top,offset-h);
          // Clip the triangle crossing the foot plane instead of snapping
          // the entire ridge behind the sprite on the next grid step.
          if(d>start&&d>depth&&d-depth<2){
            const edge=h+(b.rise[k-34]-h)*(d-depth)*.5;
            if(edge>.006)top=min(top,-edge);
          }
        }
      }
      return top;
    }

    // Front edge of a rotated chassis along the same camera ray. Its nose
    // can be in front of a drift while the far wheel is still behind it.
    function bumper(car,q){
      const {dx,dy}=car.pos,a=dx+dy,b=dx-dy;
      const length=abs(a)<.0001?Infinity:(2*car.half*Math.sign(a)-q*b)/a;
      const width=abs(b)<.0001?Infinity:(2*car.width*Math.sign(b)+q*a)/b;
      return min(length,width);
    }

    function occlude(g,project,s,actors){
      if(!visible.some(b=>b.peak>.01))return;
      for(const actor of actors){
        const p=actor.item,car=actor.vehicle;
        if(!p||(!car&&typeof p.moving!=='boolean'))continue;
        const [u,v]=project(p.x,p.y);
        const span=car?car.half*abs(p.dx-p.dy)+car.width*abs(p.dx+p.dy):.73;
        if(u+s*span<0||u-s*span>g.canvas.clientWidth||v+s*(span+1)<0||v-s*(span+3)>g.canvas.clientHeight)continue;
        const center=(p.x-p.y)*R,depth=(p.x+p.y)*R;
        const left=floor(center-span*R),right=ceil(center+span*R);
        const edge=[];
        let hidden=false;
        for(let q=left;q<=right;q++){
          const offset=car?bumper(car,max(-span,min(span,(q-center)/R))):.04;
          const h=horizon(q,depth+offset*R);
          if(h<.15)hidden=true;
          edge.push(offset/Math.sqrt(3)+min(h,.32));
        }
        if(!hidden)continue;
        const clip=new Path2D(),y=v-s*(span+6);
        clip.moveTo(u-s*(span+2),y);
        clip.lineTo(u-s*(span+2),v+s*(span+2));
        for(let q=left;q<=right;q++)clip.lineTo(u+(q-center)*s/R,v+edge[q-left]*s);
        clip.lineTo(u+s*(span+2),v+s*(span+2));
        clip.lineTo(u+s*(span+2),y);
        clip.closePath();
        const draw=actor.draw;
        actor.draw=()=>{g.save();g.clip(clip);draw();g.restore();};
      }
    }
    function draw(g,x,y,r,paint){
      visible=[];
      for(const b of tiles.values()){
        if(!b.changed||abs(b.x+SPAN/2-x)>r+4||abs(b.y+SPAN/2-y)>r+4)continue;
        if(b.dirty)rebuild(b);
        visible.push(b);
      }
      if(!visible.length){paint();return;}
      visible.sort((a,b)=>a.u+a.v-b.u-b.v);
      const mask=new Path2D();
      mask.rect(x-r,y-r,2*r,2*r);
      for(const b of visible)mask.addPath(b.holes);
      g.save();g.clip(mask,'evenodd');paint();g.restore();
    }
    function banks(g){
      for(const b of visible){
        const canvas=b.art.canvas;
        g.drawImage(canvas,b.x-PADDING/DENSITY,b.y-PADDING/DENSITY,canvas.width/DENSITY,canvas.height/DENSITY);
      }
    }
    function stats(){
      const level=Math.fround(bed);
      let cleared=0,piled=0,peak=bed;
      for(const b of tiles.values())for(const h of b.depth){
        cleared+=max(0,level-h);piled+=max(0,h-level);peak=max(peak,h);
      }
      return {cleared:cleared/R/R,piled:piled/R/R,peak,patches:tiles.size};
    }
    return {push,plow,cross,pack,accumulate,draw,banks,occlude,stats,get bed(){return bed;},at:(x,y)=>read(floor(x*R),floor(y*R)),clear(){tiles.clear();visible=[];bed=BASE;pending=0;}};
  }

  const sites=[
    [1.56,2.25],[12.7,2.3],[-10.8,2.46],[-23,2.4],[26,2.4],[36,2.3],
    [-17.1,11.45],[-21,21.75],[12.1,14.2],[5,20.6],[31.4,16.3],[-17,36],
    [9.94,36.1],[37.5,35.4],[0,-52.8],[28,-39],[29.7,-56],[-16,-81],
    [-13,-29],[15.12,-18],[-42,-32],[-37,10],[-8.8,71.7],[12,80],
    [9,101],[-19,90],[34,86],[50,1],[-43,74]
  ];
  function create({g,world,project,getScale,puff}){
    // Powder is cached by terrain cell. Packing a base should block feet,
    // but leave the surrounding snow available for the body and head.
    const allowed=(x,y)=>world.canOccupyTerrain(x,y,.055,'street')&&
      ((x-25.3)/3.53)**2+((y+56.1)/4.63)**2>1;
    const snow=terrain(allowed),tools=sites.map(([x,y],id)=>({id,x,y}));
    const changes=new Map(),carried=[null,null];
    let enabled=false,outside=false,still=false,outer=[],revision=0;
    function reset(){
      if(snowmen.length)world.snowRevision++;
      pedestrians.length=0;
      carried.fill(null);changes.clear();snow.clear();snowmen.length=0;outer=[];enabled=outside=false;revision++;
    }
    function candidates(visit){
      for(const list of [tools,outer])for(const s of list)if(!changes.has(s.id))visit(s);
      for(const s of changes.values())if(s)visit(s);
    }
    function nearby(i=0){
      const p=world.visitors?.[i];
      if(!outside||!p||carried[i])return null;
      let found=null,r=1.14;
      candidates(s=>{
        const d=hypot(s.x-p.x,s.y-p.y);
        if(d<r){found=s;r=d;}
      });
      return found;
    }
    function putDown(i){
      const a=carried[i];
      if(!a)return;
      const p=world.visitors?.[i];
      let dropped=false;
      if(outside&&p){
        for(const [x,y] of [[p.x+a.dx*.72,p.y+a.dy*.72],[p.x,p.y]]){
          if(!allowed(x,y)||!world.canOccupy(x,y,.22,'street'))continue;
          changes.set(a.id,{id:a.id,x,y});dropped=true;break;
        }
      }
      if(!dropped)changes.delete(a.id);
      carried[i]=null;
      if(changes.size>60)for(const [id,s] of changes)if(s){changes.delete(id);break;}
      revision++;
    }
    function toggle(i=0){
      if(!outside||!world.visitors?.[i])return false;
      if(carried[i]){putDown(i);return true;}
      const tool=nearby(i);
      if(!tool)return false;
      const p=world.visitors[i];
      const [dx,dy]=({ne:[0,-1],nw:[-1,0],sw:[0,1],se:[1,0]})[p.facing]||[1,0];
      carried[i]={id:tool.id,x:p.x,y:p.y,dx,dy};
      changes.set(tool.id,null);revision++;
      return true;
    }
    function sweep(x0,y0,dx,dy,d){
      const n=ceil(d/.11);
      for(let step=1;step<=n;step++){
        const x=x0+dx*(REACH+d*step/n),y=y0+dy*(REACH+d*step/n);
        const volume=snow.push(x,y,dx,dy);
        if(!still&&volume>.003&&step===n){
          for(const s of [-1,1])puff(x-dy*s*.52,y+dx*s*.52,-dx,-dy,4,-s);
        }
      }
      revision++;
    }
    function update(covered,reduced,fallSeconds=0){
      if(!covered){if(enabled)reset();return;}
      if(snow.accumulate(fallSeconds))revision++;
      still=reduced;enabled=true;outside=world.area==='street';
      for(let i=0;i<2;i++){
        const a=carried[i];if(!a)continue;
        const p=world.visitors?.[i];
        if(!outside||!p){
          changes.delete(a.id);carried[i]=null;revision++;continue;
        }
        const u=p.x-a.x,v=p.y-a.y,d=hypot(u,v);
        if(!p.moving||d>.85){a.x=p.x;a.y=p.y;continue;}
        if(d<.063)continue;
        const dx=u/d,dy=v/d;
        sweep(a.x,a.y,dx,dy,d);
        Object.assign(a,{x:p.x,y:p.y,dx,dy});
      }
    }

    // Project the D-grip, ferrule, metal lip and ribs with the blade so they
    // turn with each player. Red stands out against both ice and shaded snow.
    function draw(x,y,held,dx,dy,work){
      const s=getScale();
      g.save();g.lineJoin=g.lineCap='round';
      const point=(f,w,h)=>project(x+dx*f-dy*w,y+dy*f+dx*w,h+(work?.lift||0)*max(0,1+f/.72));
      function poly(color,...pts){
        g.beginPath();g.moveTo(...pts[0]);for(let j=1;j<pts.length;j++)g.lineTo(...pts[j]);
        g.closePath();g.fillStyle=color;g.fill();
      }
      function line(width,color,...pts){
        g.beginPath();g.moveTo(...pts[0]);for(let j=1;j<pts.length;j++)g.lineTo(...pts[j]);
        g.lineWidth=s*width;g.strokeStyle=color;g.stroke();
      }
      const span=held?HALF:.386,grip=held?-.72:-.19,z=held?.99:1.54;
      const w=held?.19:0;
      const foot=point(-.13,0,.17),hand=point(grip,w,z-.24);
      const [u,v]=project(x,y,0);
      g.beginPath();g.ellipse(u,v,s*span*.95,.105*s,0,0,Math.PI*2);
      g.fillStyle='#1d396278';g.fill();
      if(!held){
        g.strokeStyle='#ffcf58';g.lineWidth=s*.042;g.stroke();
        const tip=point(grip,0,z+.19);
        const a=[tip[0]-.122*s,tip[1]-.10*s],b=[tip[0]+.122*s,tip[1]-.10*s];
        line(.103,'#65331c',a,tip,b);line(.062,'#ffe37a',a,tip,b);
      }
      const arms=[-1,1].map(k=>point(grip-.044,w+.122*k,z));
      line(.107,'#223353',foot,hand);
      line(.068,'#ffb347',foot,hand);
      line(.021,'#ffeba0',[foot[0]-s*.021,foot[1]],[hand[0]-s*.021,hand[1]]);
      line(.084,'#1d314f',arms[0],hand,arms[1],arms[0]);
      line(.049,work?'#14aaa8':'#fa5031',arms[0],hand,arms[1],arms[0]);
      line(.018,'#ffe4ae',...arms);
      const p=point(.065,-span,.025),q=point(.065,span,.025);
      const m=point(-.075,-span*.94,.46),n=point(-.075,span*.94,.46);
      poly(work?'#13697a':'#a41e30',p,q,n,m);
      line(.046,work?'#102f52':'#53243b',p,q,n,m,p);
      const enamel=g.createLinearGradient(m[0],m[1],p[0],p[1]);
      enamel.addColorStop(0,work?'#69fff2':'#ff9950');enamel.addColorStop(.32,work?'#18c2c0':'#ff5423');
      enamel.addColorStop(.82,work?'#027297':'#d52a17');enamel.addColorStop(1,work?'#144665':'#982044');
      poly(enamel,point(.043,-span*.975,.067),point(.043,span*.975,.067),n,m);
      line(.032,work?'#9cfff6':'#ffa047',m,n);
      for(const t of [-.68,-.34,0,.34,.68]){
        line(.033,work?'#0a5375':'#ac211e',point(.043,span*t,.09),point(-.052,span*t*.94,.411));
        line(.014,work?'#55ede6':'#ff9663',point(.043,span*t-.014,.09),point(-.052,span*t*.94-.014,.411));
      }
      line(.058,'#324260',p,q);line(.029,'#cdf5ff',p,q);
      line(.114,'#36506e',point(-.13,0,.31),point(-.18,0,.49));
      line(.047,'#96b3ca',point(-.13,0,.31),point(-.18,0,.49));
      g.restore();
    }
    function drawWork(p){
      const {work}=p,{dx,dy}=work;
      if(work.kind==='shovel'){
        draw(p.x+dx*REACH,p.y+dy*REACH,true,dx,dy,work);
        return;
      }
      const {progress:t,stage}=work;
      const f=t*t*(3-2*t),reach=.43+.72*f,h=.27+[.16,.81,1.39][stage]*f+.49*sin(t*Math.PI);
      const [u,v]=project(p.x+dx*reach,p.y+dy*reach,h);
      const r=getScale()*(.31-stage*.044)*min(1,.3+t*2.5);
      const shade=g.createRadialGradient(u-r*.3,v-r*.54,0,u,v,r);
      shade.addColorStop(0,'white');shade.addColorStop(.56,'#ebfaff');shade.addColorStop(1,'#88b5de');
      g.beginPath();g.arc(u,v,r,0,2*Math.PI);g.fillStyle=shade;g.fill();
      g.lineWidth=max(1,r*.06);g.strokeStyle='#567baf';g.stroke();
    }
    const snowmen=world.snowmen??[],pedestrians=[];
    // Leave both boarding positions, door landings and the entire signal
    // crossing free. Once a pair steps off a curb they must finish together.
    function reserved(x,y){
      const p={x,y};
      const close=q=>hypot(q.x-x,q.y-y)<1.1;
      if(world.visitors.some(close)||pedestrians.some(close)||world.nearbyDoor(p)||world.streetLanding(x,y))return true;
      let blocked=false;
      api.streets?.links(p,p,(a,b)=>{
        const dx=b.x-a.x,dy=b.y-a.y;
        const t=max(0,min(1,((x-a.x)*dx+(y-a.y)*dy)/(dx*dx+dy*dy)));
        if(hypot(x-a.x-dx*t,y-a.y-dy*t)<1.2)blocked=true;
      });
      return blocked;
    }
    // A pedestrian's clock (or traffic light) still controls progress along
    // the block. Compute a short sideways step around bases once per trail,
    // shared by both directions, footprints and snowball players.
    const trails=new WeakMap();
    function planTrail([x,y,u,v],sidewalk,fromCurb){
      const length=hypot(u-x,v-y);
      if(!length)return null;
      const dx=(u-x)/length,dy=(v-y)/length;
      const nearby=[];
      for(const m of snowmen){
        const along=(m.x-x)*dx+(m.y-y)*dy;
        const side=(m.y-y)*dx-(m.x-x)*dy;
        if(hypot(side,max(0,-along,along-length))<.85)nearby.push(along);
      }
      if(!nearby.length)return null;
      // At each sample, stay in the same lane or shift by one. Prefer
      // short detours close to the original path, on either side of a base.
      const n=ceil(length/.15),step=length/n;
      let last=new Map(),best;
      for(let i=0;i<=n;i++){
        const s=i*step,limit=nearby.some(d=>abs(d-s)<2.5)?11:0;
        const next=new Map();
        const lanes=fromCurb&&i===0?0:limit;
        for(let k=-lanes;k<=lanes;k++){
          const side=k*.15,px=x+dx*s-dy*side,py=y+dy*s+dx*side;
          if(limit&&(!sidewalk(px,py)||!world.canOccupy(px,py,.265,'street')))continue;
          let cost=last.size?Infinity:0,prev;
          for(let j=k-1;j<=k+1;j++){
            const from=last.get(j);
            if(!from)continue;
            const score=from.cost+(j===k?0:1);
            if(score<cost){cost=score;prev=from;}
          }
          if(cost<Infinity)next.set(k,{i,side,cost:cost+abs(side),prev});
        }
        if(!next.size&&last.size)break; // A completely blocked sidewalk ends here.
        last=next;
      }
      for(const node of last.values())if(!best||node.cost<best.cost)best=node;
      if(!best)return null;
      const sides=[],end=best.i;
      let start;
      for(let a=best;a;a=a.prev){sides[a.i]=a.side;start=a.i;}
      return {x,y,dx,dy,step,start,end,sides};
    }
    function detour(p,route,sidewalk,fromCurb=false){
      if(!snowmen.length)return;
      let entry=trails.get(route);
      if(!entry||entry.revision!==world.snowRevision){
        entry={revision:world.snowRevision,path:planTrail(route,sidewalk,fromCurb)};
        trails.set(route,entry);
      }
      if(!entry.path)return;
      const {x,y,dx,dy,step,start,end,sides}=entry.path;
      const s=(p.x-x)*dx+(p.y-y)*dy,t=max(start,min(end,s/step));
      const i=floor(t),side=sides[i]+(t-i)*(sides[min(i+1,end)]-sides[i]);
      const shift=t*step-s;
      if(abs(shift)>.001)p.moving=false;
      p.x+=dx*shift-dy*side;p.y+=dy*shift+dx*side;
    }
    const costs=[.45,.263,.127];
    function unfinished(p){
      let best=null,r=2.05;
      for(const m of snowmen)if(!m.neighbor&&m.stage<3){
        const d=hypot(m.x-p.x,m.y-p.y);
        if(d<r){r=d;best=m;}
      }
      return best;
    }
    function buildHint(i){
      const p=world.visitors[i],m=unfinished(p);
      if(m)return m.stage===1?'Add body':'Add head';
      return snowmen.some(m=>hypot(m.x-p.x,m.y-p.y)<1.6)?'Build another':'Start snowman';
    }
    function build(i=0){
      const tool=carried[i],p=world.visitors?.[i];
      if(!outside||!tool||!p)return null;
      let m=unfinished(p);
      if(!m){
        // Try the blade first, then either shoulder when beside a wall.
        for(const angle of [0,.72,-.72,1.48,-1.48,2.2,-2.2,Math.PI]){
          const x=p.x+1.32*(tool.dx*cos(angle)-tool.dy*sin(angle));
          const y=p.y+1.32*(tool.dy*cos(angle)+tool.dx*sin(angle));
          if(!allowed(x,y)||!world.canOccupy(x,y,.59,'street')||
            reserved(x,y)||snowmen.some(other=>hypot(x-other.x,y-other.y)<1.45))continue;
          m={x,y,stage:0};break;
        }
        if(!m)return 'Find an open spot in the snow';
      }
      if(!placeLayer(m))return 'Push more snow here with your shovel';
      return ['Snowman base packed','Twig arms in place','Snowman complete!'][m.stage-1];
    }
    function placeLayer(m){
      // Reserve all three scoops for a neighbor when starting the base.
      // A player or plow may clear the rest before the head goes on.
      const cost=m.neighbor?(m.stage?0:costs[0]+costs[1]+costs[2]):costs[m.stage];
      if(cost&&!snow.pack(m.x,m.y,cost))return false;
      if(!m.stage){
        if(snowmen.length>=32){
          const oldest=snowmen.findIndex(o=>o.neighbor);
          snowmen.splice(max(0,oldest),1);
        }
        snowmen.push(m);
        world.snowRevision++;
      }
      m.stage++;
      if(!still)puff(m.x+.56,m.y,0,1,14,0);
      revision++;
      return true;
    }
    function neighborSite({x,y}){
      if(!outside||still||!allowed(x,y)||!world.canOccupyTerrain(x,y,.62,'street')||reserved(x,y))return null;
      let clear=true;
      candidates(s=>{if(hypot(x-s.x,y-s.y)<1.25)clear=false;});
      if(!clear)return null;
      const existing=snowmen.find(o=>hypot(x-o.x,y-o.y)<2);
      if(existing)return existing.neighbor&&existing.x===x&&existing.y===y&&existing.stage<3?existing:null;
      if(snowmen.length>=32||snowmen.filter(o=>o.neighbor).length>=10)return null;
      return {x,y,stage:0,neighbor:true};
    }
    function neighborLayer(m){
      // Check again at placement in case a player built here during the animation.
      if(!outside||still||!m.neighbor||m.stage>=3)return false;
      if(m.stage===0&&neighborSite(m)?.stage!==0)return false;
      if(m.stage>0&&!snowmen.includes(m))return false;
      return placeLayer(m);
    }
    function drawSnowman(m,image){
      const s=getScale()*.78,[u,v]=project(m.x,m.y);
      g.save();
      g.globalAlpha=1;
      g.fillStyle='#32558c61';g.beginPath();
      g.ellipse(u,v,s*.99,s*.43,0,0,Math.PI*2);g.fill();
      g.drawImage(image,u-2.05*s,v-3.45*s,4.1*s,4.1*s);
      g.restore();
    }
    function actors(list,scene,depth,images,request){
      if(!outside||getScale()<12)return;
      if(images&&request){
        for(let i=1;i<=3;i++)request('isometric-assets/town/snowman-'+i+'.webp');
        for(const m of snowmen){
          const image=images.get('isometric-assets/town/snowman-'+m.stage+'.webp');
          if(image)list.push({depth:depth(m),draw:()=>drawSnowman(m,image)});
        }
      }
      outer=scene.tiles.map(b=>({id:b.i+','+b.j,x:b.x+16.15,y:b.y+10.62}));
      const s=getScale();
      candidates(o=>{
        const [x,y]=project(o.x,o.y);
        if(x<-s||y<-s||x>g.canvas.clientWidth+s||y>g.canvas.clientHeight+2.2*s)return;
        list.push({depth:depth(o),draw:()=>draw(o.x,o.y,false,.707,.707)});
      });
      for(let i=0;i<2;i++){
        const a=carried[i],p=world.visitors[i];if(!a||!p)continue;
        const x=p.x+REACH*a.dx,y=p.y+REACH*a.dy;
        list.push({depth:depth(p)+(a.dx+a.dy>=0?.035:-.035),draw:()=>draw(x,y,true,a.dx,a.dy)});
      }
    }
    function boots(p,u,v,s){
      if(!outside||s<22||snow.at(p.x,p.y)<.09||((p.x-25.3)/3.5)**2+((p.y+56.1)/4.6)**2<=1)return;
      g.save();
      for(let j=-2;j<=2;j++){
        const x=u+j*s*.088,y=v+s*(.014+.023*cos(j*3+p.y));
        g.beginPath();g.ellipse(x,y,s*.099,s*.054,0,0,Math.PI*2);
        g.fillStyle='#bfdcf9da';g.fill();
        g.beginPath();g.ellipse(x,y-s*.023,s*.087,s*.041,0,0,Math.PI*2);
        g.fillStyle='#f3fbffea';g.fill();
      }
      g.restore();
    }
    const api={snow,snowmen,pedestrians,detour,build,buildHint,nearby,actors,toggle,reset,update,boots,
      sweep,neighborSite,neighborLayer,drawWork,held:i=>!!carried[i],get revision(){return revision;}};
    return api;
  }
  const api={create,terrain,sites,BASE};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeShovel=api;
})(typeof window==='undefined'?globalThis:window);
