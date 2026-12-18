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
    let visible=[];
    function tile(i,j,write){
      const u=floor(i/SIDE),v=floor(j/SIDE),id=key(u,v);
      let b=tiles.get(id);
      if(!b&&write){
        if(tiles.size===CAP)tiles.delete(tiles.keys().next().value);
        b={u,v,x:u*SPAN,y:v*SPAN,dirty:true,depth:new Float32Array(SIDE*SIDE).fill(BASE),
          open:new Int8Array(SIDE*SIDE)};
        tiles.set(id,b);
      }
      return b;
    }
    const index=(i,j)=>(i&31)+(j&31)*SIDE;
    function read(i,j){return tile(i,j)?.depth[index(i,j)]??BASE;}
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
          if(n)n.dirty=true;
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
          if(!free[k]||a[k]<=BASE+.005||k%33===0||k%33===32)continue;
          let lowest=k,biggest=0;
          for(let d=0;d<8;d++){
            const j=k+offsets[d];
            if(!free[j])continue;
            const rise=a[k]-a[j]-(d<4?.118:.167);
            if(rise>biggest){biggest=rise;lowest=j;}
          }
          if(biggest>.001){
            const move=min(a[k]-BASE,biggest*.47);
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

    // Cache a short mesh for each touched patch. Raising a ground point in
    // isometric projection shifts both of its floor coordinates equally.
    function rebuild(b){
      const px=PIXELS,pad=PADDING,size=px*SIDE;
      if(!b.art){
        const canvas=document.createElement('canvas');
        canvas.width=canvas.height=size+pad+16;
        b.art=canvas.getContext('2d');
      }
      const c=b.art;c.clearRect(0,0,c.canvas.width,c.canvas.height);
      const ox=b.u*SIDE,oy=b.v*SIDE,holes=new Path2D();
      const grid=new Float32Array(35*35);
      for(let j=-1;j<=33;j++)for(let i=-1;i<=33;i++)
        grid[(j+1)*35+i+1]=read(ox+i,oy+j);
      const corners=new Float32Array(33*33);
      for(let y=0;y<=SIDE;y++)for(let x=0;x<=SIDE;x++){
        const k=y*35+x;
        const h=(grid[k]+grid[k+1]+grid[k+35]+grid[k+36])*.25;
        const ripple=sin((x+ox)*1.1+(y+oy)*.27)+cos((y+oy)*.63-(x+ox)*.35);
        const rough=min(1,abs(h-BASE)*9)*ripple;
        corners[y*33+x]=min(pad-2,(h-BASE)*R*px*.87+rough);
      }
      for(let y=0;y<SIDE;y++){
        let start=-1;
        for(let x=0;x<=SIDE;x++){
          const k=(y+1)*35+x+1;
          if(x<SIDE&&grid[k]<.075){if(start<0)start=x;}
          else if(start>=0){
            holes.rect(b.x+start/R,b.y+y/R,(x-start)/R,1/R);
            start=-1;
          }
        }
      }
      for(let d=0;d<SIDE*2-1;d++)for(let x=max(0,d-SIDE+1);x<=min(d,SIDE-1);x++){
        const y=d-x,k=(y+1)*35+x+1,n=y*33+x;
        const h=grid[k],l=corners[n],r=corners[n+1],p=corners[n+33],q=corners[n+34];
        if(h<.075||max(abs(l),abs(r),abs(p),abs(q))<.05)continue;
        const X=pad+x*px,Y=pad+y*px;
        const light=(q-l)*.034+(p-r)*.029;
        const grain=((x*131+y*79+x*y*11)%31)/530;
        const color=levels[min(63,max(13,Math.round((.77+light+grain+min(0,l+r+p+q)*.004)*63)))];
        c.beginPath();c.moveTo(X-l,Y-l);c.lineTo(X+px-r,Y-r);
        c.lineTo(X+px-q,Y+px-q);c.lineTo(X-p,Y+px-p);c.closePath();
        c.fillStyle=c.strokeStyle=color;c.lineWidth=1.12;c.fill();c.stroke();
        if(h>BASE+.04&&grain>.015){
          // Small clumps break the regular cell edges of the bank.
          const cx=X+px*.5-(l+r+p+q)*.25+2.8*sin(y*5+x*46),cy=Y+px*.5-(l+r+p+q)*.25+3*cos(y*19-x*16);
          const rad=2.6+grain*65;
          c.beginPath();c.arc(cx,cy,rad,0,2*Math.PI);
          c.fillStyle=color;c.fill();
          c.beginPath();c.arc(cx-1,cy-1,rad*.84,0,2*Math.PI);
          c.fillStyle='#ffffff1c';c.fill();
        }
      }
      b.holes=holes;b.dirty=false;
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
      let cleared=0,piled=0,peak=BASE;
      for(const b of tiles.values())for(const h of b.depth){
        cleared+=max(0,BASE-h);piled+=max(0,h-BASE);peak=max(peak,h);
      }
      return {cleared:cleared/R/R,piled:piled/R/R,peak,patches:tiles.size};
    }
    return {push,draw,banks,stats,at:(x,y)=>read(floor(x*R),floor(y*R)),clear(){tiles.clear();visible=[];}};
  }

  const sites=[
    [1.56,2.25],[12.7,2.3],[-10.8,2.46],[-23,2.4],[26,2.4],[36,2.3],
    [-17.1,11.45],[-21,21.75],[12.1,14.2],[5,20.6],[31.4,16.3],[-17,36],
    [9.94,36.1],[37.5,35.4],[0,-52.8],[28,-39],[29.7,-56],[-16,-81],
    [-13,-29],[15.12,-18],[-42,-32],[-37,10],[-8.8,71.7],[12,80],
    [9,101],[-19,90],[34,86],[50,1],[-43,74]
  ];
  function create({g,world,project,getScale,puff}){
    // Use the same obstacle query as walking. Ice, water and solid scenery
    // cannot supply powder or accept deposits.
    const allowed=(x,y)=>world.canOccupy(x,y,.055,'street')&&
      ((x-25.3)/3.53)**2+((y+56.1)/4.63)**2>1;
    const snow=terrain(allowed),tools=sites.map(([x,y],id)=>({id,x,y}));
    const changes=new Map(),carried=[null,null];
    let enabled=false,outside=false,still=false,outer=[],revision=0;
    function reset(){
      carried.fill(null);changes.clear();snow.clear();outer=[];enabled=outside=false;revision++;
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
    function update(covered,reduced){
      if(!covered){if(enabled)reset();return;}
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
        const dx=u/d,dy=v/d,n=ceil(d/.11);
        for(let step=1;step<=n;step++){
          const x=a.x+dx*(REACH+d*step/n),y=a.y+dy*(REACH+d*step/n);
          const volume=snow.push(x,y,dx,dy);
          if(!still&&volume>.003&&step===n){
            for(const s of [-1,1])puff(x-dy*s*.52,y+dx*s*.52,-dx,-dy,4,-s);
          }
        }
        Object.assign(a,{x:p.x,y:p.y,dx,dy});revision++;
      }
    }

    // Project the D-grip, ferrule, metal lip and ribs with the blade so they
    // turn with each player. Red stands out against both ice and shaded snow.
    function draw(x,y,held,dx,dy){
      const s=getScale();
      g.save();g.lineJoin=g.lineCap='round';
      const point=(f,w,h)=>project(x+dx*f-dy*w,y+dy*f+dx*w,h);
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
      const [u,v]=point(0,0,0);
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
      line(.049,'#fa5031',arms[0],hand,arms[1],arms[0]);
      line(.018,'#ffe4ae',...arms);
      const p=point(.065,-span,.025),q=point(.065,span,.025);
      const m=point(-.075,-span*.94,.46),n=point(-.075,span*.94,.46);
      poly('#a41e30',p,q,n,m);
      line(.046,'#53243b',p,q,n,m,p);
      const enamel=g.createLinearGradient(m[0],m[1],p[0],p[1]);
      enamel.addColorStop(0,'#ff9950');enamel.addColorStop(.32,'#ff5423');
      enamel.addColorStop(.82,'#d52a17');enamel.addColorStop(1,'#982044');
      poly(enamel,point(.043,-span*.975,.067),point(.043,span*.975,.067),n,m);
      line(.032,'#ffa047',m,n);
      for(const t of [-.68,-.34,0,.34,.68]){
        line(.033,'#ac211e',point(.043,span*t,.09),point(-.052,span*t*.94,.411));
        line(.014,'#ff9663',point(.043,span*t-.014,.09),point(-.052,span*t*.94-.014,.411));
      }
      line(.058,'#324260',p,q);line(.029,'#cdf5ff',p,q);
      line(.114,'#36506e',point(-.13,0,.31),point(-.18,0,.49));
      line(.047,'#96b3ca',point(-.13,0,.31),point(-.18,0,.49));
      g.restore();
    }
    function actors(list,scene,depth){
      if(!outside||getScale()<12)return;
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
    return {snow,nearby,actors,toggle,reset,update,boots,held:i=>!!carried[i],get revision(){return revision;}};
  }
  const api={create,terrain,sites,BASE};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeShovel=api;
})(typeof window==='undefined'?globalThis:window);
