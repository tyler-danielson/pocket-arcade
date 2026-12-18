/*
 * Lightweight cabinet fronts with lazy shared artwork thumbnails; no side artwork.
 * ArcadeCabinetLabels.create({sprites, limit:128, scale:.25, artwork}) exposes:
 *   get(game, style, facing) -> {bitmap, x, y, width, height}
 *     Bounds stay in native sprite coordinates. Cropped bitmap scale is clamped to
 *     .25–.5; use a separate small scale:.5 cache for nearby cabinet fronts.
 *   stats() -> {entries, builds, limit}; clear() empties the LRU, preserving builds.
 * createArtworkCache({limit:128,onChange}) exposes get(src), stats(), and clear().
 * get returns null for empty sources, otherwise {bitmap,revision,state}; bitmap is
 * null until ready. Four coalesced loads run at once, with at most 128 records and
 * 384px thumbnails. onChange({src,revision,state}) invalidates the caller's frame.
 * Text, backgrounds and perspective mapping are rendered only on cache misses.
 */
(function(root){
  'use strict';
  const PALETTES={
    'pac-man':['#ffda42','#102853','#41daea','#172844','maze'],
    'galaga':['#6be2ef','#17244c','#ef7a9b','#163344','stars'],
    'street fighter ii':['#ffbe48','#562039','#ff6574','#43243a','burst'],
    'metal slug':['#d9ca83','#263e38','#ed976e','#29372e','bands'],
    'super mario world':['#ee6563','#174d8b','#99e39a','#fff5dc','hills'],
    'super metroid':['#f0a34f','#243737','#afe285','#342633','orbit'],
    'donkey kong country':['#e9bb66','#23493c','#a5d580','#392b26','jungle'],
    'a link to the past':['#e4ca79','#255348','#a7ddb6','#263c37','crest'],
    'hades':['#e85f66','#311e38','#ffd799','#fff0d8','burst'],
    'hollow knight':['#d6eaf2','#1b304d','#90b8d6','#233a51','arches'],
    'cuphead':['#f1ce8f','#78433c','#f4e7bb','#58342f','rings'],
    'stardew valley':['#ffcf70','#255b60','#9fe0a0','#294438','hills']
  };
  const FALLBACKS=[PALETTES.galaga,PALETTES.hades,PALETTES['stardew valley'],PALETTES['super metroid'],PALETTES['hollow knight'],PALETTES.cuphead];
  const FONT='"Barlow Condensed","Arial Narrow",Impact,sans-serif';
  const SCREEN_FONT='"DM Sans",Arial,sans-serif';
  function canvas(width,height){
    const result=typeof OffscreenCanvas!=='undefined'?new OffscreenCanvas(width,height):root.document.createElement('canvas');
    result.width=width;result.height=height;return result;
  }
  function createArtworkCache({limit=128,onChange}={}){
    const capacity=Math.min(128,Math.max(1,Number.isFinite(Number(limit))?Math.floor(Number(limit)):128)),cache=new Map(),failedSources=new Set(),queue=[];
    const failure={bitmap:null,revision:0,state:'error'},concurrency=4,maxSize=384;
    let active=0,loads=0,revision=0,generation=0;
    function release(entry){if(entry.bitmap){entry.bitmap.width=0;entry.bitmap.height=0;entry.bitmap=null;}}
    function changed(entry){if(typeof onChange==='function')onChange({src:entry.src,revision:entry.revision,state:entry.state});}
    function pump(){
      while(active<concurrency&&queue.length){
        const entry=queue.shift();if(cache.get(entry.src)!==entry)continue;
        entry.state='loading';active++;loads++;
        const image=new root.Image(),started=generation;entry.image=image;image.decoding='async';let finished=false;
        const finish=failed=>{
          if(finished||started!==generation)return;finished=true;active--;
          image.onload=image.onerror=null;image.removeAttribute('src');entry.image=null;
          if(failed){entry.state='error';failedSources.add(entry.src);cache.delete(entry.src);release(entry);}
          else{entry.state='ready';entry.revision=++revision;}
          pump();changed(entry);
        };
        image.onload=async()=>{
          try{
            if(image.decode)await image.decode();
            if(started!==generation||cache.get(entry.src)!==entry)return;
            const width=image.naturalWidth||image.width,height=image.naturalHeight||image.height;if(!width||!height)throw new Error('Empty artwork');
            const ratio=Math.min(1,maxSize/Math.max(width,height)),bitmap=canvas(Math.max(1,Math.round(width*ratio)),Math.max(1,Math.round(height*ratio))),g=bitmap.getContext('2d');
            g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';g.drawImage(image,0,0,bitmap.width,bitmap.height);entry.bitmap=bitmap;finish(false);
          }catch{finish(true);}
        };
        image.onerror=()=>finish(true);image.src=entry.src;
      }
    }
    function get(src){
      if(!src)return null;src=String(src);if(failedSources.has(src))return failure;
      if(cache.has(src)){const entry=cache.get(src);cache.delete(src);cache.set(src,entry);return entry;}
      if(cache.size>=capacity){
        const discard=[...cache.values()].find(entry=>entry.state!=='loading');
        if(!discard)return null;
        cache.delete(discard.src);release(discard);const queued=queue.indexOf(discard);if(queued>=0)queue.splice(queued,1);
      }
      const entry={src,bitmap:null,revision:0,state:'queued',image:null};cache.set(src,entry);queue.push(entry);pump();return entry;
    }
    function clear(){
      generation++;for(const entry of cache.values()){if(entry.image){entry.image.onload=entry.image.onerror=null;entry.image.removeAttribute('src');entry.image=null;}release(entry);}
      cache.clear();failedSources.clear();queue.length=0;active=0;
    }
    return{get,clear,stats:()=>({entries:cache.size,ready:[...cache.values()].filter(entry=>entry.state==='ready').length,pending:active+queue.length,loads,failures:failedSources.size,limit:capacity,active,queued:queue.length})};
  }
  function paletteFor(title){
    const name=title.toLowerCase();if(Object.prototype.hasOwnProperty.call(PALETTES,name))return PALETTES[name];
    let hash=2166136261;for(let i=0;i<name.length;i++){hash^=name.charCodeAt(i);hash=Math.imul(hash,16777619);}
    return FALLBACKS[(hash>>>0)%FALLBACKS.length];
  }
  function titleLines(g,title,maxWidth,maxFont,twoLines,font=FONT,forceWrap=false){
    const words=title.split(' ');g.font='800 100px '+font;
    if(!twoLines||words.length<2||(!forceWrap&&g.measureText(title).width*maxFont/100<=maxWidth))return[title];
    let best=[title],score=Infinity;
    for(let i=1;i<words.length;i++){
      const lines=[words.slice(0,i).join(' '),words.slice(i).join(' ')],widths=lines.map(line=>g.measureText(line).width);
      const cost=Math.max(...widths)+Math.abs(widths[0]-widths[1])*.2;
      if(cost<score){score=cost;best=lines;}
    }
    return best;
  }
  function drawTitle(g,title,width,y,maxWidth,maxFont,twoLines,color,font=FONT,forceWrap=false){
    const lines=titleLines(g,title,maxWidth,maxFont,twoLines,font,forceWrap),measured=Math.max(...lines.map(line=>g.measureText(line).width));
    const size=Math.min(maxFont,100*maxWidth/Math.max(1,measured));
    g.font='800 '+size+'px '+font;g.textAlign='center';g.textBaseline='middle';g.fillStyle=color;
    lines.forEach((line,i)=>g.fillText(line,width/2,y+(i-(lines.length-1)/2)*size*.98));
  }
  function marquee(title,palette){
    const image=canvas(512,112),g=image.getContext('2d'),[color,,accent,ink]=palette;
    g.fillStyle=color;g.fillRect(0,0,512,112);g.fillStyle=ink;g.fillRect(0,0,512,5);g.fillRect(0,107,512,5);
    g.fillStyle='#ffffff40';g.fillRect(7,6,498,5);g.fillStyle=accent;g.fillRect(7,100,498,6);
    // Preserve the available letter height on the shallow marquee.
    drawTitle(g,title,512,57,480,82,false,ink);return image;
  }
  function outOfOrder(g,title){
    // A physical notice taped over the glass. Its small lean is stable per game,
    // and it is baked into the existing front cache rather than drawn each frame.
    let hash=0;for(const character of title)hash=(hash*31+character.charCodeAt(0))|0;
    const lean=[-.045,.035,-.025,.05][(hash>>>0)%4];
    g.fillStyle='#0b1119';g.fillRect(0,0,384,188);
    g.save();g.translate(192,98);g.rotate(lean);g.translate(-192,-98);
    g.beginPath();g.moveTo(31,25);g.lineTo(352,23);g.lineTo(350,171);g.lineTo(33,169);g.closePath();
    g.shadowColor='#0009';g.shadowBlur=7;g.shadowOffsetX=2;g.shadowOffsetY=5;
    g.fillStyle='#fff1cb';g.fill();g.shadowColor='transparent';
    g.strokeStyle='#c8b98f';g.lineWidth=1.5;g.stroke();
    // A quiet fold and turned corner keep the sheet distinct from a screen badge.
    g.strokeStyle='#bfa67a30';g.lineWidth=1;g.beginPath();g.moveTo(191,27);g.lineTo(194,168);g.stroke();
    g.fillStyle='#d9c69d';g.beginPath();g.moveTo(334,155);g.lineTo(350,154);g.lineTo(350,171);g.closePath();g.fill();
    g.fillStyle='#fff8e1';g.beginPath();g.moveTo(334,155);g.lineTo(350,171);g.lineTo(332,169);g.closePath();g.fill();
    drawTitle(g,'OUT OF',384,71,280,56,false,'#252019');
    drawTitle(g,'ORDER',384,129,280,65,false,'#252019');
    for(const [x,angle]of[[68,-.16],[316,.12]]){
      g.save();g.translate(x,28);g.rotate(angle);g.fillStyle='#e1c181ce';
      g.beginPath();g.moveTo(-33,-12);g.lineTo(31,-11);g.lineTo(34,-5);g.lineTo(31,0);g.lineTo(34,6);g.lineTo(31,12);g.lineTo(-34,11);g.lineTo(-31,5);g.lineTo(-34,0);g.closePath();g.fill();
      g.strokeStyle='#fff5d356';g.lineWidth=1;g.beginPath();g.moveTo(-27,-6);g.lineTo(25,-5);g.stroke();g.restore();
    }
    g.restore();
  }
  function screen(title,palette,artwork,locked=false){
    const image=canvas(384,288),g=image.getContext('2d'),[color,dark,accent,,motif]=palette;
    const gradient=g.createLinearGradient(0,0,0,288);gradient.addColorStop(0,dark);gradient.addColorStop(1,'#0a1424');g.fillStyle=gradient;g.fillRect(0,0,384,288);
    g.save();g.strokeStyle=accent;g.fillStyle=color;g.lineWidth=8;g.globalAlpha=.56;
    if(motif==='rally'){
      g.fillStyle='#101628';g.fillRect(0,0,384,188);g.fillStyle='#fffbea';g.globalAlpha=1;
      for(let y=0;y<188;y+=25)g.fillRect(189,y,6,14);
      g.fillRect(28,62,10,60);g.fillRect(346,108,10,60);g.fillRect(244,38,13,13);
    }else if(motif==='road'){
      g.fillStyle=accent;g.beginPath();g.arc(210,94,60,Math.PI,2*Math.PI);g.fill();
      g.fillStyle='#111730';g.fillRect(0,94,384,96);g.strokeStyle=accent;
      for(const x of [-1,1]){
        g.beginPath();g.moveTo(210+20*x,94);g.lineTo(210+157*x,188);g.stroke();
      }
      g.fillStyle='#ffffff';g.fillRect(207,97,6,13);g.fillRect(204,129,12,41);
    }else if(motif==='tiles'){
      for(let i=0;i<8;i++)for(let j=0;j<4;j++){
        if((i+j*3)%7===0)continue;
        g.fillStyle=[accent,'#ff6437','#8df6e4','#ffc43b'][j];g.fillRect(14+i*45,17+j*32,40,26);
      }
    }else if(motif==='court'){
      g.strokeRect(16,15,352,156);g.strokeRect(16,61,62,67);g.strokeRect(306,61,62,67);
      g.beginPath();g.arc(192,94,51,0,2*Math.PI);g.stroke();g.fillStyle=accent;g.fillRect(188,15,8,156);
    }else if(motif==='maze'){
      for(let i=0;i<3;i++){g.strokeRect(18+i*34,20+i*23,348-i*68,248-i*46);}
      g.fillStyle=color;for(let x=43;x<384;x+=49){g.beginPath();g.arc(x,44,5,0,Math.PI*2);g.fill();}
    }else if(motif==='stars'){
      for(let i=0;i<15;i++){const x=18+(i*83)%347,y=18+(i*61)%253;g.fillStyle=i%3?accent:color;g.fillRect(x,y,i%3?3:6,i%3?3:6);}
      g.beginPath();g.moveTo(192,26);g.lineTo(218,66);g.lineTo(192,54);g.lineTo(166,66);g.closePath();g.fill();
    }else if(motif==='hills'||motif==='jungle'){
      g.beginPath();g.moveTo(0,191);g.bezierCurveTo(48,45,96,65,143,195);g.bezierCurveTo(205,59,272,42,384,177);g.lineTo(384,288);g.lineTo(0,288);g.closePath();g.fill();
      g.fillStyle=accent;g.globalAlpha=.4;g.beginPath();g.moveTo(0,245);g.bezierCurveTo(110,156,246,176,384,238);g.lineTo(384,288);g.lineTo(0,288);g.fill();
      if(motif==='jungle'){g.lineWidth=17;for(let x=24;x<384;x+=83){g.beginPath();g.moveTo(x,0);g.quadraticCurveTo(x+65,83,x+25,130);g.stroke();}}
    }else if(motif==='crest'){
      for(const [x,y]of[[192,22],[145,95],[239,95]]){g.beginPath();g.moveTo(x,y);g.lineTo(x+42,y+70);g.lineTo(x-42,y+70);g.closePath();g.fill();}
      g.strokeStyle=accent;g.lineWidth=3;g.strokeRect(15,15,354,258);
    }else if(motif==='orbit'||motif==='rings'){
      for(let i=0;i<3;i++){g.beginPath();g.ellipse(192,137,67+i*54,54+i*32,motif==='orbit'?-.3:0,0,Math.PI*2);g.stroke();}
      g.beginPath();g.arc(287,50,22,0,Math.PI*2);g.fill();
    }else if(motif==='arches'){
      for(let x=30;x<384;x+=81){g.beginPath();g.moveTo(x,288);g.lineTo(x,98);g.quadraticCurveTo(x+30,4,x+60,98);g.lineTo(x+60,288);g.stroke();}
    }else if(motif==='bands'){
      g.fillStyle=accent;
      for(let x=-120;x<384;x+=105){g.beginPath();g.moveTo(x,0);g.lineTo(x+53,0);g.lineTo(x+189,288);g.lineTo(x+136,288);g.closePath();g.fill();}
    }else{
      for(let i=0;i<10;i++){const angle=i*Math.PI/5;g.beginPath();g.moveTo(192,144);g.lineTo(192+Math.cos(angle)*340,144+Math.sin(angle)*260);g.lineTo(192+Math.cos(angle+.19)*340,144+Math.sin(angle+.19)*260);g.closePath();g.fill();}
    }
    g.restore();
    if(artwork){
      // Fit the actual picture area above the title. Portrait covers usually put
      // their logo at the top, so favor the illustrated middle/lower portion.
      const pictureHeight=188;
      let sw=artwork.width,sh=artwork.height;const aspect=384/pictureHeight;
      if(sw/sh>aspect)sw=sh*aspect;else sh=sw/aspect;
      g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';
      g.drawImage(artwork,(artwork.width-sw)/2,(artwork.height-sh)*.6,sw,sh,0,0,384,pictureHeight);
    }
    if(locked)outOfOrder(g,title);
    // Keep the game identifiable even when it is unavailable to the current player.
    g.fillStyle='#07101bf2';g.fillRect(0,188,384,100);g.fillStyle=accent;g.fillRect(10,188,364,2);
    drawTitle(g,title,384,238,356,title.length<18?54:50,true,'#fff5dc',SCREEN_FONT);
    g.strokeStyle=accent;g.lineWidth=5;g.strokeRect(3,3,378,282);g.fillStyle='#ffffff23';g.fillRect(8,8,368,6);return image;
  }
  function mirroredQuad(quad,width){return[quad[1],quad[0],quad[3],quad[2]].map(([x,y])=>[width-x,y]);}
  function quadProjection(q){
    const dx1=q[1][0]-q[2][0],dx2=q[3][0]-q[2][0],dx3=q[0][0]-q[1][0]+q[2][0]-q[3][0];
    const dy1=q[1][1]-q[2][1],dy2=q[3][1]-q[2][1],dy3=q[0][1]-q[1][1]+q[2][1]-q[3][1],det=dx1*dy2-dx2*dy1;
    const p=Math.abs(det)>1e-8?(dx3*dy2-dx2*dy3)/det:0,r=Math.abs(det)>1e-8?(dx1*dy3-dx3*dy1)/det:0;
    const a=q[1][0]-q[0][0]+p*q[1][0],b=q[3][0]-q[0][0]+r*q[3][0],c=q[1][1]-q[0][1]+p*q[1][1],d=q[3][1]-q[0][1]+r*q[3][1];
    return(u,v)=>{const scale=1/(p*u+r*v+1);return[(a*u+b*v+q[0][0])*scale,(c*u+d*v+q[0][1])*scale];};
  }
  function triangle(g,image,source,target){
    const sx1=source[1][0]-source[0][0],sy1=source[1][1]-source[0][1],sx2=source[2][0]-source[0][0],sy2=source[2][1]-source[0][1],det=sx1*sy2-sx2*sy1;
    const dx1=target[1][0]-target[0][0],dy1=target[1][1]-target[0][1],dx2=target[2][0]-target[0][0],dy2=target[2][1]-target[0][1];
    const a=(dx1*sy2-dx2*sy1)/det,b=(dy1*sy2-dy2*sy1)/det,c=(dx2*sx1-dx1*sx2)/det,d=(dy2*sx1-dy1*sx2)/det;
    const cx=(target[0][0]+target[1][0]+target[2][0])/3,cy=(target[0][1]+target[1][1]+target[2][1])/3;
    g.save();g.beginPath();target.forEach(([x,y],i)=>{const length=Math.hypot(x-cx,y-cy)||1,px=x+(x-cx)/length,py=y+(y-cy)/length;i?g.lineTo(px,py):g.moveTo(px,py);});g.closePath();g.clip();
    g.transform(a,b,c,d,target[0][0]-a*source[0][0]-c*source[0][1],target[0][1]-b*source[0][0]-d*source[0][1]);g.drawImage(image,0,0);g.restore();
  }
  function mapQuad(g,image,quad){
    const point=quadProjection(quad),steps=3;g.save();g.beginPath();quad.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.closePath();g.clip();
    for(let row=0;row<steps;row++)for(let col=0;col<steps;col++){
      const u=col/steps,v=row/steps,uu=(col+1)/steps,vv=(row+1)/steps;
      const source=[[u*image.width,v*image.height],[uu*image.width,v*image.height],[uu*image.width,vv*image.height],[u*image.width,vv*image.height]],target=[point(u,v),point(uu,v),point(uu,vv),point(u,vv)];
      triangle(g,image,[source[0],source[1],source[2]],[target[0],target[1],target[2]]);triangle(g,image,[source[0],source[2],source[3]],[target[0],target[2],target[3]]);
    }
    g.restore();
  }
  function create({sprites,limit=128,scale=.25,artwork,includeMarquee=true}){
    const specs=sprites.cabinets||sprites,cache=new Map(),capacity=Math.min(1024,Math.max(1,Number.isFinite(Number(limit))?Math.floor(Number(limit)):128));
    const resolution=Math.min(.5,Math.max(.25,Number.isFinite(Number(scale))?Number(scale):.25));let builds=0;
    function get(game,style,facing){
      style=specs[style]?style:(specs.arcade?'arcade':Object.keys(specs)[0]);const spec=specs[style];if(!spec?.marquee||!spec?.screen)return null;
      const title=String(spec.title||game.shortName||game.name||'PLAY').trim().replace(/\s+/g,' ').toUpperCase(),palette=paletteFor(title),direction=facing==='east'?'east':'south';
      const colors=spec.palette?[...spec.palette,spec.motif||palette[4]]:palette;
      const locked=game.unlocked===false,artSource=!locked&&game.art?String(game.art):'',key=JSON.stringify([title,palette,style,direction,artSource,locked]),cached=cache.get(key);
      const reuse=()=>{cache.delete(key);cache.set(key,cached);return cached;};
      // A compiled front already owns its tiny painted copy. Thumbnail eviction must
      // not trigger another image decode just because that front is drawn again.
      if(cached&&(cached.artReady||!artSource||!artwork))return reuse();
      const art=artSource&&artwork?artwork.get(artSource):null;
      if(cached&&!art?.bitmap)return reuse();
      const marqueeQuad=direction==='east'?mirroredQuad(spec.marquee,spec.width):spec.marquee,screenQuad=direction==='east'?mirroredQuad(spec.screen,spec.width):spec.screen;
      const points=[...marqueeQuad,...screenQuad],x=Math.floor(Math.min(...points.map(p=>p[0]))-4),y=Math.floor(Math.min(...points.map(p=>p[1]))-4);
      const width=Math.ceil(Math.max(...points.map(p=>p[0]))+4)-x,height=Math.ceil(Math.max(...points.map(p=>p[1]))+4)-y,bitmap=canvas(Math.ceil(width*resolution),Math.ceil(height*resolution)),g=bitmap.getContext('2d');
      g.setTransform(bitmap.width/width,0,0,bitmap.height/height,-x*bitmap.width/width,-y*bitmap.height/height);
      if(includeMarquee)mapQuad(g,marquee(title,colors),marqueeQuad);mapQuad(g,screen(title,colors,art?.bitmap,game.unlocked===false),screenQuad);
      const item={bitmap,x,y,width,height,artReady:!!art?.bitmap,artRevision:art?.revision||0};cache.delete(key);cache.set(key,item);builds++;if(cache.size>capacity)cache.delete(cache.keys().next().value);return item;
    }
    return{get,stats:()=>({entries:cache.size,builds,limit:capacity}),clear:()=>cache.clear()};
  }
  // Scrolling uses a reusable text strip and one clipped affine draw. Neither
  // the artwork nor a perspective-mapped bitmap is rebuilt as the title moves.
  function createMarquees({sprites,limit=512,onChange}){
    const cache=new Map(),views=new Map(),capacity=Math.min(512,Math.max(1,limit));let builds=0;
    // Both directions share one bitmap, independent of cover art and access.
    const panels=createArtworkCache({limit:64,onChange});
    const miniatures=new WeakMap();
    function panel(style){
      return panels.get(sprites.cabinets[style]?.marqueeSrc)?.bitmap||null;
    }
    // A filtered thumbnail keeps fine logo edges from shimmering on the angled
    // glass. Keep the full artwork in the approach card.
    function miniature(art){
      if(!miniatures.has(art)){
        const small=canvas(128,32),g=small.getContext('2d');
        g.imageSmoothingQuality='high';g.drawImage(art,0,0,128,32);
        miniatures.set(art,small);
      }
      return miniatures.get(art);
    }
    function get(game,size,spec){
      const title=String(spec.title||game.shortName||game.name||'PLAY').trim().replace(/\s+/g,' ').toUpperCase(),fontSize={large:80,larger:96,maximum:112}[size]||112;
      const key=title+'|'+fontSize+'|'+(spec.palette?.[0]||'');
      if(cache.has(key)){const value=cache.get(key);cache.delete(key);cache.set(key,value);return value;}
      const probe=canvas(1,1).getContext('2d');probe.font='800 '+fontSize+'px '+FONT;
      let text=title.slice(0,160);if(text.length<title.length)text+='…';
      while(text.length>1&&probe.measureText(text).width>4080)text=text.slice(0,-2)+'…';
      const textWidth=Math.ceil(probe.measureText(text).width),strip=canvas(Math.max(1,Math.ceil((textWidth+8)/2)),64),g=strip.getContext('2d'),palette=spec.palette||paletteFor(title);
      g.scale(.5,.5);g.font=probe.font;g.textBaseline='middle';g.fillStyle=palette[3];g.fillText(text,4,65);
      const value={strip,textWidth:textWidth+8,palette};cache.set(key,value);builds++;if(cache.size>capacity)cache.delete(cache.keys().next().value);return value;
    }
    function draw(ctx,{game,style,facing,x,y,scale,time=0,size='maximum',scroll=true,speed='normal'}){
      const spec=sprites.cabinets[style]||sprites.cabinets.arcade,key=style+'|'+facing;
      if(!views.has(key))views.set(key,facing==='east'?mirroredQuad(spec.marquee,spec.width):spec.marquee);
      const q=views.get(key),art=panel(style);
      ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);
      ctx.beginPath();q.forEach(([px,py],i)=>i?ctx.lineTo(px,py):ctx.moveTo(px,py));ctx.closePath();ctx.clip();
      ctx.transform((q[1][0]-q[0][0])/512,(q[1][1]-q[0][1])/512,(q[3][0]-q[0][0])/128,(q[3][1]-q[0][1])/128,q[0][0],q[0][1]);
      if(art){
        ctx.drawImage((q[1][0]-q[0][0])*scale<=132?miniature(art):art,0,0,512,128);
        ctx.restore();
        return false;
      }
      const entry=get(game,size,spec),[color,,accent]=entry.palette,windowWidth=488,overflow=entry.textWidth>windowWidth;
      ctx.fillStyle=color;ctx.fillRect(0,0,512,128);
      ctx.fillStyle=entry.palette[3];ctx.fillRect(0,0,512,4);ctx.fillRect(0,124,512,4);ctx.fillStyle=accent;ctx.fillRect(6,119,500,4);
      ctx.beginPath();ctx.rect(12,5,windowWidth,114);ctx.clip();
      if(scroll&&overflow){
        const rate={slow:40,normal:70,fast:110}[speed]||70,period=entry.textWidth+96,duration=period/rate+1.2;
        const offset=Math.max(0,time%duration-1.2)*rate;
        ctx.drawImage(entry.strip,12-offset,0,entry.textWidth,128);
        if(offset+windowWidth>period)ctx.drawImage(entry.strip,12-offset+period,0,entry.textWidth,128);
      }else{
        const w=Math.min(windowWidth,entry.textWidth);ctx.drawImage(entry.strip,(512-w)/2,0,w,128);
      }
      ctx.restore();return scroll&&overflow;
    }
    return{draw,panel,stats:()=>({entries:cache.size,builds,limit:capacity,art:panels.stats()}),
      clear:()=>{cache.clear();views.clear();panels.clear();}};
  }
  root.ArcadeCabinetLabels={create,createArtworkCache,createMarquees};
})(typeof window!=='undefined'?window:globalThis);
