/* Local daylight and the daily feature. All distances are world units.
   The Pi owns the clock and the eligible game. This renderer cannot grant access. */
(function(root) {
  'use strict';
  const clamp = t => Math.max(0, Math.min(1, t));
  function smooth(a,b,t) {
    const u = clamp((t-a)/(b-a));
    return u*u*(3-2*u);
  }
  function lightAt(settings={}, date=new Date()) {
    const mode = settings.town_light || 'clock';
    const hour = Number.isFinite(settings.minute) ? settings.minute/60 : date.getHours()+date.getMinutes()/60;
    const rise = settings.sunrise ?? 7, set = settings.sunset ?? 18;
    const fixed = {morning:rise+.65, day:rise+(set-rise)*.58, sunset:set-.15, night:0};
    const h = fixed[mode] ?? hour;
    const dawn = smooth(rise-1,rise+.04,h)*(1-smooth(rise+.15,rise+2.65,h));
    const dusk = smooth(set-2.1,set-.12,h)*(1-smooth(set,set+1.15,h));
    const night = 1-smooth(rise-1.1,rise+.7,h)*(1-smooth(set-.55,set+1.08,h));
    // The morning sun is to the right of Maple Street. Shadows shorten at
    // noon, then swing to the other side of the trees and buildings.
    const angle = clamp((h-rise)/(set-rise))*Math.PI;
    return {mode,hour:h,dawn,dusk,night, lamps:smooth(.08,.81,night+.25*dusk),
      sun:1-smooth(.06,.75,night),dx:-Math.cos(angle)*.89,dy:.22+.12*Math.sin(angle)};
  }
  function localPick(games,date) {
    const choices = games.filter(g=>!g.synthetic && g.unlocked!==false);
    const day = Math.floor(Date.UTC(date.getFullYear(),date.getMonth(),date.getDate())/86400000);
    return choices.length ? choices[day%choices.length].id : null;
  }

  function create({g,world,project,scale,viewport,artwork,systemFor,refresh}) {
    let light=lightAt(), game=null, poster=true, lastKey='', previousGames=null;
    const shadeCache=new WeakMap();
    let sign, signKey;
    function update(settings={}, publicFloor=true) {
      const id=settings.daily_game;
      const key=[settings.town_light,settings.minute,settings.sunrise,settings.sunset,id,settings.daily_poster,publicFloor].join('/');
      if(previousGames===world.games&&key===lastKey)return;
      previousGames=world.games;
      lastKey=key;
      const next=id?world.games.find(item=>item.id===id&&(publicFloor||item.unlocked===true)):null;
      if(game!==(next||null) || poster!==(settings.daily_poster!==false) || world.area==='street')refresh();
      game=next||null;
      poster=settings.daily_poster!==false;
      light=lightAt(settings);
    }
    function invalidate(){
      lastKey=''; game=null; signKey=null;
    }
    function visible(x,y,r) {
      const {width,height}=viewport();
      return x+r>=0&&y+r>=0&&x-r<=width&&y-r<=height;
    }
    function wash(x,y,rx,ry,color,opacity) {
      if(opacity<.002 || !visible(x,y,rx))return;
      g.save();g.translate(x,y);g.scale(rx,ry);
      g.globalAlpha*=opacity;
      const v=g.createRadialGradient(0,0,0,0,0,1);
      v.addColorStop(0,color);v.addColorStop(.42,color+'8a');v.addColorStop(1,color+'00');
      g.fillStyle=v;g.fillRect(-1,-1,2,2);g.restore();
    }
    function lamp(x,y,z,r,color,strength=1) {
      const p=project(x,y,z),s=scale()*r;
      wash(...p,s,s,color,strength*light.lamps);
    }
    function ground(shops,props,branches) {
      if(light.mode==='original')return;
      const s=scale(),{width,height}=viewport();
      if(light.night>.002){
        g.save();g.globalAlpha=.62*light.night;g.fillStyle='#040f30';g.fillRect(0,0,width,height);g.restore();
      }
      if(s<7)return;
      // Cast shadows under the scenery, avoiding work outside the camera.
      function shadow(x,y,w,h,z,tree=false){
        if(light.sun<.01)return;
        const [u,v]=project(x,y),a=(light.dx-light.dy)*z*s,b=(light.dx+light.dy)*z*s/Math.sqrt(3);
        if(!visible(u,v,s*(w+h+z)))return;
        const half=(w+h)*s*.5, thick=half/Math.sqrt(3);
        g.fillStyle=tree?'#16102a':'#231634';
        g.beginPath();
        if(tree){
          g.ellipse(u+a*.77,v+b*.77,half,thick,0,0,2*Math.PI);
          g.fill();
          g.beginPath();g.moveTo(u-.11*s,v);g.lineTo(u+a,v+b);g.lineTo(u+.11*s,v);
        }else{
          g.moveTo(u-half,v);g.lineTo(u,v+thick);g.lineTo(u+half,v);
          g.lineTo(u+a+half,v+b);g.lineTo(u+a,v+b+thick);g.lineTo(u+a-half,v+b);
          g.closePath();
        }
        g.fill();
      }
      g.save();g.globalAlpha=light.sun*(.23+.13*(light.dawn+light.dusk));
      for(const p of props) {
        if(!p.w||!p.height||p.w>11)continue;
        const tree=['tree','maple','linden','sakura','evergreen'].includes(p.key);
        shadow(p.x,p.y,tree?3.35:p.w,p.h,p.height,tree);
      }
      for(const {x,y} of shops)shadow(x,y-2,6.2,4,5.7);
      for(const {x,y,w,h} of branches)shadow(x,y,w,h,5.7);
      for(const p of world.visitors)shadow(p.x,p.y,.4,.3,1.65);
      g.restore();
      if(!light.lamps)return;
      for(const p of props){
        if(p.key==='stadium'){
          wash(...project(p.x,p.y),6.4*s,3.68*s,'#c8e4ff',.38*light.lamps);
          continue;
        }
        if(p.key!=='lantern'&&p.key!=='streetlight'&&p.key!=='bellpost')continue;
        const r=(p.key==='lantern'?2.45:3.7)*s;
        wash(...project(p.x+(p.key==='bellpost'?.805:0),p.y),r,r*.58,'#ffac4e',.62*light.lamps);
      }
      for(const door of world.doors){
        const [x,y]=project(door.x,door.y);
        wash(x,y,3.4*s,1.95*s,door.destination==='arcade'?'#34ead9':'#ff9456',.46*light.lamps);
      }
    }

    // Make one small alpha mask per visible sprite. Keep luminous windows,
    // neon and lamps bright. Never read the scene canvas or filter a frame.
    function nightMask(image) {
      if(shadeCache.has(image))return shadeCache.get(image);
      const c=document.createElement('canvas');
      const k=Math.min(1,320/Math.max(image.width,image.height));
      c.width=Math.max(1,Math.round(image.width*k));c.height=Math.max(1,Math.round(image.height*k));
      const ctx=c.getContext('2d',{willReadFrequently:true});
      ctx.drawImage(image,0,0,c.width,c.height);
      try{
        const pixels=ctx.getImageData(0,0,c.width,c.height),d=pixels.data;
        for(let i=0;i<d.length;i+=4){
          if(!d[i+3])continue;
          const lit=Math.max(d[i],d[i+1],d[i+2]*.85);
          d[i+3]*=1-smooth(158,235,lit);
          d[i]=4;d[i+1]=12;d[i+2]=43;
        }
        ctx.putImageData(pixels,0,0);
      }catch{
        // Sandboxed file previews may allow drawing but forbid pixel reads.
        ctx.globalCompositeOperation='source-in';ctx.fillStyle='#040c2b';ctx.fillRect(0,0,c.width,c.height);
      }
      shadeCache.set(image,c);
      return c;
    }
    function sprite(image,key,x,y,left,top,w,h,k){
      if(world.area!=='street'||light.mode==='original'||light.night<.01||scale()<7)return;
      g.save();g.globalAlpha*=.59*light.night;g.drawImage(nightMask(image),left,top,w,h);g.restore();
      if(!light.lamps)return;
      if(key==='lantern'){
        lamp(x,y,3.86,1.32,'#ffc04b',.7);
        lamp(x,y,3.86,.44,'#fff3bd');
        for(const side of [-1,1])lamp(x+side*.597,y,2.9,.54,'#ff546a',.58);
      }else if(key==='stadium'){
        lamp(x,y,6.39,2.63,'#d2efff',.58);
        lamp(x,y,6.39,1.25,'#fffbda',.65);
      }else if(key==='bellpost'){
        lamp(x+.805,y,3.73,1.31,'#ffcf7f',.74);
        lamp(x+.805,y,3.73,.38,'#fff3bd');
      }else if(key==='streetlight'){
        lamp(x,y,4.81,1.42,'#ffc977',.58);
        for(const side of [-1,1])lamp(x+side*.824,y,3.675,.97,'#ffb14a',.57);
      }else if(key==='arcade'){
        lamp(x,y+.81*k,3.3*k,2.35*k,'#46eeeb',.22);
        lamp(x+2.44*k,y,4.75*k,1.42*k,'#ffb458',.43);
      }else if(key==='beacon')lamp(x,y,7.53,2.1,'#ffde94',.59);
      else if(key==='fountain')lamp(x,y,1.34,2.65,'#42dbff',.44);
      else if(key==='home'||key==='pizza'||root.ArcadeTown.venues[key]){
        lamp(x,y,2.35,2.73,'#ffad68',.23);
      }
    }

    function finish(){
      if(light.mode==='original')return;
      const {width,height}=viewport(), {dawn,dusk,night}=light;
      // Cool the far end of the street while sunlight warms the opposite side.
      g.save();
      const sky=g.createLinearGradient(0,0,width,height*.6);
      if(dusk>dawn){
        sky.addColorStop(0,'#ff9949');sky.addColorStop(.61,'#ff7264');sky.addColorStop(1,'#7238a7');
      }else{
        sky.addColorStop(0,'#78bcff');sky.addColorStop(.55,'#ffe4a7');sky.addColorStop(1,'#ffb053');
      }
      g.globalAlpha=(1-night)*.047+dawn*.155+dusk*.22;
      g.fillStyle=sky;g.fillRect(0,0,width,height);
      if(night>.01){
        const lens=g.createRadialGradient(width*.5,height*.53,0,width*.5,height*.53,Math.hypot(width,height)*.56);
        lens.addColorStop(0,'#06163100');lens.addColorStop(.56,'#10102a0a');lens.addColorStop(1,'#01092687');
        g.globalAlpha=night;g.fillStyle=lens;g.fillRect(0,0,width,height);
      }
      g.restore();
    }

    function star(ctx,x,y,r,color) {
      ctx.beginPath();
      for(let i=0;i<10;i++){
        const a=i*Math.PI/5-Math.PI/2, d=r*(i%2 ? .46 : 1);
        ctx.lineTo(x+Math.cos(a)*d,y+Math.sin(a)*d);
      }
      ctx.closePath();ctx.fillStyle=color;ctx.fill();
    }
    function posterImage(){
      const art=artwork.get(game.art), bitmap=art?.bitmap;
      const key=[game.id,game.art,game.name,art?.revision].join('/');
      if(sign&&signKey===key)return sign;
      const c=document.createElement('canvas');
      c.width=512;c.height=384;
      const ctx=c.getContext('2d');
      const panel=ctx.createLinearGradient(0,0,0,384);
      panel.addColorStop(0,'#552a45');panel.addColorStop(1,'#17142d');
      ctx.fillStyle=panel;ctx.fillRect(0,0,512,384);
      ctx.strokeStyle='#ffb044';ctx.lineWidth=10;ctx.strokeRect(7,7,498,370);
      ctx.fillStyle='#ffd571';ctx.fillRect(11,10,490,85);
      ctx.textBaseline='middle';ctx.textAlign='center';
      ctx.fillStyle='#2c1425';ctx.font='900 53px "DM Sans",sans-serif';
      ctx.fillText('GAME OF THE DAY',256,56,400);
      for(const x of [33,479])star(ctx,x,52,18,'#9e3522');
      if(bitmap){
        const k=Math.min(181/bitmap.width,246/bitmap.height);
        ctx.drawImage(bitmap,117-bitmap.width*k/2,233-bitmap.height*k/2,bitmap.width*k,bitmap.height*k);
      }else{
        for(const r of [86,67,48])star(ctx,117,234,r,r===86?'#ff7652':r===67?'#ffd25a':'#fff5bf');
      }
      ctx.fillStyle='#fff6dd';ctx.font='900 65px "DM Sans",sans-serif';
      const name=game.shortName||game.name;
      const words=name.split(/\s+/);
      if(ctx.measureText(name).width>293 && words.length>1){
        let at=1;
        while(at<words.length-1&&words.slice(0,at).join(' ').length<name.length/2-2)at++;
        ctx.fillText(words.slice(0,at).join(' '),352,171,266);
        ctx.fillText(words.slice(at).join(' '),352,241,266);
      }else{
        ctx.fillText(name,352,209,266);
      }
      ctx.fillStyle='#ffcf70';ctx.font='750 41px "DM Sans",sans-serif';
      ctx.fillText(systemFor(game.systemId).name.toUpperCase(),352,315,260);
      signKey=key;sign=c;return c;
    }
    function marquee(x,y,k=1){
      if(!poster||!game||scale()<14)return;
      const s=scale()*k,p=project(x+2.43*k,y+.49*k,2.4*k);
      if(!visible(...p,4*s))return;
      // Mount the backlit poster in the right window, beneath the original
      // arcade sign. It inherits the storefront's depth and cutaway opacity.
      wash(p[0],p[1]+s,1.95*s,1.73*s,'#ff9944',.19+light.lamps*.25);
      g.save();g.translate(...p);g.transform(s,s/Math.sqrt(3),0,s,0,0);
      g.fillStyle='#1e101e';g.fillRect(-1.09,-.03,2.23,1.7);
      g.drawImage(posterImage(),-1.08,0,2.16,1.62);
      g.restore();
    }
    function pedestal(x,y,s){
      wash(x,y-s*.48,s*1.88,s*1.6,'#ff9a37',.55);
      g.save();g.translate(x,y);g.scale(s,s*.55);
      g.lineWidth=.04;g.strokeStyle='#ffca52';g.fillStyle='#ffb23545';
      g.beginPath();g.arc(0,0,1.08,0,Math.PI*2);g.fill();g.stroke();g.restore();
    }
    function badge(x,y,s){
      if(s<19)return;
      const r=.265*s;
      wash(x,y,r*2.8,r*2.8,'#ffc249',.55);
      g.save();g.beginPath();g.arc(x,y,r,0,Math.PI*2);
      g.fillStyle='#4c2025';g.fill();g.lineWidth=Math.max(1,r*.125);
      g.strokeStyle='#ffdd7d';g.stroke();
      star(g,x,y,r*.84,'#ffe284');g.restore();
    }
    return {update,invalidate,ground,sprite,finish,marquee,pedestal,badge,
      get id(){return game?.id||null;}, get light(){return light;}};
  }
  const api={lightAt,localPick,create};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeDay=api;
})(typeof window==='undefined'?globalThis:window);
