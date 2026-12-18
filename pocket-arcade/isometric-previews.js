/* Local ten-second loops. A single frame source feeds both the cabinet glass
 * and the larger preview. The browser never needs a codec or a ROM path. */
(function(root){
  'use strict';
  const WIDTH=256,HEIGHT=192,COLS=12,ROWS=10,FPS=12;
  const folder='isometric-assets/previews/';
  function create({makeImage=()=>new Image(),refresh=()=>{}}={}){
    const catalog=new Map(),pool=new Map(),failed=new Set();
    let active=[],clock=0;
    function configure(manifest){
      catalog.clear();failed.clear();active=[];pool.clear();
      for(const [id,key] of Object.entries(manifest||{})){
        if(typeof key==='string'&&/^[0-9a-f]{20}$/.test(key))catalog.set(id,key);
      }
      refresh();
    }
    async function load(){
      try{
        const res=await fetch(folder+'index.json',{cache:'no-store'});
        if(res.ok)configure(await res.json());
      }catch{/* The original artwork remains usable without the optional reel pack. */}
    }
    const has=id=>catalog.has(id)&&!failed.has(catalog.get(id));
    function request(key){
      if(pool.has(key)){
        const existing=pool.get(key);
        pool.delete(key);pool.set(key,existing);
        return existing;
      }
      const image=makeImage(),slot={image,ready:false,start:clock};
      pool.set(key,slot);
      image.decoding='async';
      image.onload=image.onerror=()=>{
        if(pool.get(key)!==slot)return;
        slot.ready=image.naturalWidth===WIDTH*COLS&&image.naturalHeight===HEIGHT*ROWS;
        if(!slot.ready)failed.add(key);
        slot.start=clock;refresh();
      };
      image.src=folder+key+'.webp';
      return slot;
    }
    function update(cabinets,player,selected,visible,dt,access){
      clock+=dt;
      const choices=[];
      // Public browsing can show static art, never a reel. Recheck every
      // frame so changing profiles also revokes decoded and pending clips.
      const permitted=access?.connected===true&&access.locked===false;
      for(const c of permitted?cabinets:[]){
        if(c.game?.unlocked!==true||!has(c.id))continue;
        const d=(c.x-player.x)**2+(c.y-player.y)**2;
        if(d<=36&&visible(c))choices.push({id:c.id,rank:c.id===selected?-1:d});
      }
      choices.sort((a,b)=>a.rank-b.rank);
      active=choices.slice(0,3).map(({id})=>id);
      for(const id of active)request(catalog.get(id));
      // Keep one recently passed machine warm when changing direction.
      while(pool.size>(active.length?4:0)){
        const key=pool.keys().next().value,slot=pool.get(key);
        pool.delete(key);
        slot.image.onload=slot.image.onerror=null;
        if(!slot.ready)slot.image.removeAttribute('src');
      }
      return active.length?active.join(',')+'@'+Math.floor(clock*FPS):'';
    }
    function frame(id){
      if(!active.includes(id))return null;
      const slot=pool.get(catalog.get(id));
      return slot?.ready?Math.floor((clock-slot.start)*FPS)%(COLS*ROWS):null;
    }
    function paint(ctx,id,w,h){
      const n=frame(id);
      if(n===null)return false;
      ctx.drawImage(pool.get(catalog.get(id)).image,(n%COLS)*WIDTH,Math.floor(n/COLS)*HEIGHT,WIDTH,HEIGHT,0,0,w,h);
      return true;
    }
    function glass(ctx,cab,spec,x,y,scale){
      if(!spec.screen||frame(cab.id)===null)return;
      // The cabinet sprites have parallel sides in isometric projection.
      // Reverse the east corners so the game itself still reads left to right.
      const q=spec.screen;
      const [a,b,,d]=cab.facing==='east'?[q[1],q[0],q[3],q[2]].map(([u,v])=>[spec.width-u,v]):q;
      ctx.save();
      ctx.translate(x,y);ctx.scale(scale,scale);
      ctx.transform((b[0]-a[0])/WIDTH,(b[1]-a[1])/WIDTH,(d[0]-a[0])/HEIGHT,(d[1]-a[1])/HEIGHT,...a);
      paint(ctx,cab.id,WIDTH,HEIGHT);
      ctx.strokeStyle='#99f5ff77';ctx.lineWidth=3;ctx.strokeRect(1,1,WIDTH-2,HEIGHT-2);
      ctx.restore();
    }
    return {configure,load,has,update,frame,paint,glass,
      stats:()=>({catalog:catalog.size,resident:pool.size,failed:failed.size,playing:active.filter(id=>frame(id)!==null).map(id=>[id,frame(id)])})};
  }
  const api={create};
  root.ArcadePreviews=api;
  if(typeof module==='object'&&module.exports)module.exports=api;
})(typeof window==='undefined'?globalThis:window);
