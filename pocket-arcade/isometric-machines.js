/* Resolve cabinet art by title. A port can override its family's default model. */
(function(root){
  'use strict';
  const definitions=root.ARCADE_MACHINES||{};
  const titles=new Map(),specs={};
  const motifs={
    ms:'maze',msmini:'maze',club:'maze',jam:'court',hockey:'court',gretzky:'court',tape:'court',blitz:'court',cup98:'court',
    pong:'rally',break:'tiles',fix:'tiles',tetris:'tiles',tiles:'tiles',kong:'tiles',towers:'tiles',paper:'tiles',
    bubble:'rings',pegs:'rings',mirror:'rings',kart:'road',diddy:'road',world:'road',rash:'road',fzero:'road',wave:'road',
    stonehome:'crest',stone:'crest',boo:'arches',prince:'arches',fox:'stars',twins:'stars',cartoon:'hills',sea:'hills',
    strike:'burst',strikew:'burst',meat:'burst',turtles:'bands',force:'bands',doom:'bands',skate:'bands'
  };
  function normalize(value){
    return String(value||'').toLowerCase().replace(/[^a-z0-9]/g,'');
  }
  for(const [id,{names,marquee,screen,colors,layout}] of Object.entries(definitions)){
    const style='machine-'+id;
    for(const name of names){
      const split=name.indexOf(':')+1;
      titles.set(name.slice(0,split)+normalize(name.slice(split)),style);
    }
    // The Blender atlas is 960x768 with two 480x768 views. Overlay coordinates
    // are double resolution, so the nearby half-scale label cache stays sharp.
    const [,trim,accent,face]=colors.map(c=>'#'+c);
    const luminance=parseInt(colors[1].slice(0,2),16)*.299+parseInt(colors[1].slice(2,4),16)*.587+parseInt(colors[1].slice(4),16)*.114;
    specs[style]={src:'isometric-assets/machines/'+id+'.webp',width:960,height:1536,
      marqueeSrc:'isometric-assets/marquees/'+id+'.webp',
      referenceHeight:960,anchor:[480,1248],bounds:[52,marquee[0][1]-172,908,1440],
      marquee,screen,layout,title:names[0].split(':').pop(),
      palette:[trim,face,accent,luminance>146?'#101832':'#fff6d7'],motif:motifs[id]};
  }
  function styleFor(game){
    const system=String(game.systemId||'').toLowerCase()+':';
    for(const label of [game.name,game.shortName]){
      // Batocera can append region, board, duplicate and alternate-title metadata.
      const title=normalize(String(label||'').split(/\s+(?:\(|\[|~|\/|·|- )/)[0]);
      const match=titles.get(system+title)||titles.get(title);
      if(match)return match;
    }
    return null;
  }
  function create({images,load,refresh}){
    const styles=new WeakMap(),pending=new Set();
    function get(game){
      if(!styles.has(game))styles.set(game,styleFor(game));
      const style=styles.get(game);
      if(!style)return null;
      const spec=specs[style],src=spec.src;
      if(!images.has(src)&&!pending.has(src)){
        pending.add(src);
        load(src).then(()=>{pending.delete(src);refresh();});
      }
      const bitmap=images.get(src);
      return bitmap?{bitmap,spec,style}:null;
    }
    return {get};
  }
  // Unlike the fallback cabinets both views were rendered from geometry.
  const dimmed=new WeakMap();
  function paint(g,bitmap,facing,x,y,w,h,locked=false){
    if(locked){
      // Keep inaccessible machines opaque. Build the smaller dim pair once.
      if(!dimmed.has(bitmap)){
        const pair=document.createElement('canvas');
        pair.width=480;pair.height=384;
        const context=pair.getContext('2d');
        context.filter='grayscale(.6) brightness(.62)';
        context.drawImage(bitmap,0,0,pair.width,pair.height);
        dimmed.set(bitmap,pair);
      }
      bitmap=dimmed.get(bitmap);
    }
    const half=bitmap.width/2;
    g.drawImage(bitmap,facing==='east'?half:0,0,half,bitmap.height,x,y,w,h);
  }
  root.ArcadeMachines={specs,styleFor,create,paint};
})(window);
