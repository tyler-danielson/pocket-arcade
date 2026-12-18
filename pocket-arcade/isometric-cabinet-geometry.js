/*
 * Widen the generated cabinet fronts without scaling their height or side depth.
 * ArcadeCabinetGeometry.create(originalSprites, {width:1.4}) returns:
 *   sprites: derived metadata, with player unchanged and native referenceHeight.
 *   paint(style, ctx, sourceImage, {facing}): paint a SOUTH casing into its bounds.
 * The caller caches the painted casing and mirrors the completed image for east.
 * Use 3 * BASE / spec.referenceHeight as the drawing scale, not spec.height.
 * Original PNGs stay intact. Meshes and affine matrices are prepared once here;
 * paint is intended only for the shared casing cache, never the animation loop.
 * Control decks are cleaned once per style; two-player controls are painted after
 * widening so ball tops remain round. Facing adjusts handedness before mirroring.
 * A larger screen opening replaces the inner bezel, with artwork quads matching it.
 */
(function(root){
  'use strict';
  // Front-left/front-right contour pairs, measured in the original 1254px sprites.
  // In oblique coordinates v = y - .5*x, these become corresponding width edges.
  const PROFILE=[
    [[544,25],[938,228]],
    [[311,140],[702,335]],
    [[320,275],[700,457]],
    [[370,324],[726,492]],
    [[282,616],[646,785]],
    [[207,712],[550,875]],
    [[213,775],[553,928]],
    [[247,801],[582,962]],
    [[250,1060],[580,1225]]
  ];
  const clamp=(value,low,high)=>Math.max(low,Math.min(high,value));
  const sourcePoint=(x,v)=>[x,v+.5*x];
  const CONTROL_DECK=[[319,614],[626,752],[535,862],[226,719]];
  // Use the full front header, keeping its colored casing rim visible.
  const MARQUEE_OPENING=[[339,163],[687,336],[687,435],[339,265]];
  // Leave the outer colored shell and a gap above the two-player control deck intact.
  const SCREEN_OPENING=[[414,346],[699,486],[625,731],[342,593]];
  const SCREEN_SURROUND=SCREEN_OPENING.map(([x,y])=>[520+(x-520)*1.025,539+(y-539)*1.025]);
  const CONTROL_COLORS={
    arcade:{panel:['#36536a','#20263e'],players:['#f653bd','#4dd8e9'],rim:'#56d7e0'},
    snes:{panel:['#55546c','#292c43'],players:['#a38af0','#efb25d'],rim:'#a89adf'},
    steam:{panel:['#31525d','#172c3c'],players:['#56dfc5','#f19473'],rim:'#80d5d0'}
  };
  function fillPolygon(ctx,points,fill){ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=fill;ctx.fill();}
  function ellipse(ctx,x,y,rx,ry,angle,fill){ctx.beginPath();ctx.ellipse(x,y,rx,ry,angle,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();}
  function cleanedSource(entry,image,colors){
    if(entry.cleanedSource)return entry.cleanedSource;
    const result=typeof OffscreenCanvas!=='undefined'?new OffscreenCanvas(entry.sourceWidth,entry.sourceHeight):root.document.createElement('canvas');
    result.width=entry.sourceWidth;result.height=entry.sourceHeight;const g=result.getContext('2d');g.drawImage(image,0,0,entry.sourceWidth,entry.sourceHeight);
    fillPolygon(g,MARQUEE_OPENING,'#080f1b');
    fillPolygon(g,SCREEN_SURROUND,'#03070d');
    const glass=g.createLinearGradient(414,346,625,731);glass.addColorStop(0,'#111e2b');glass.addColorStop(1,'#030910');fillPolygon(g,SCREEN_OPENING,glass);
    const metal=g.createLinearGradient(295,620,570,850);metal.addColorStop(0,colors.panel[0]);metal.addColorStop(.5,colors.panel[1]);metal.addColorStop(1,'#182333');
    // The old ball protrudes slightly above the deck plane; remove its upper cap too.
    ellipse(g,356,655,32,32,0,metal);fillPolygon(g,CONTROL_DECK,metal);
    entry.cleanedSource=result;return result;
  }
  function drawTwoPlayerControls(ctx,quad,colors,facing){
    const point=(u,v)=>{if(facing==='east')u=1-u;return[
      quad[0][0]*(1-u)*(1-v)+quad[1][0]*u*(1-v)+quad[2][0]*u*v+quad[3][0]*(1-u)*v,
      quad[0][1]*(1-u)*(1-v)+quad[1][1]*u*(1-v)+quad[2][1]*u*v+quad[3][1]*(1-u)*v
    ];};
    const angle=Math.atan2(quad[1][1]-quad[0][1],quad[1][0]-quad[0][0]);
    const dividerA=point(.5,.10),dividerB=point(.5,.90);ctx.save();ctx.strokeStyle='#9ec3d33d';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(...dividerA);ctx.lineTo(...dividerB);ctx.stroke();
    const controls=[];
    for(let player=0;player<2;player++){
      const offset=player*.5;
      controls.push({kind:'stick',p:point(offset+.09,.61),color:colors.players[player]});
      for(let row=0;row<2;row++)for(let col=0;col<3;col++)controls.push({kind:'button',p:point(offset+.225+col*.077,.34+row*.32),color:colors.players[player]});
      controls.push({kind:'start',p:point(offset+.155,.12),color:'#e6eadd'});
    }
    controls.sort((a,b)=>a.p[1]-b.p[1]);
    for(const control of controls){
      const[x,y]=control.p;
      if(control.kind==='stick'){
        ellipse(ctx,x+5,y+7,28,14,angle,'#0309127a');ellipse(ctx,x,y,25,13,angle,'#0a1522');ellipse(ctx,x,y-3,22,11,angle,'#6c8c97');ellipse(ctx,x,y-5,18,9,angle,'#152332');
        const shaft=ctx.createLinearGradient(x-5,y,x+5,y);shaft.addColorStop(0,'#7f9fa5');shaft.addColorStop(.4,'#e4e5d5');shaft.addColorStop(1,'#4d6b78');ctx.strokeStyle=shaft;ctx.lineWidth=8;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(x,y-5);ctx.lineTo(x,y-36);ctx.stroke();
        const ball=ctx.createRadialGradient(x-7,y-46,2,x,y-39,23);ball.addColorStop(0,'#fff4e9');ball.addColorStop(.22,control.color);ball.addColorStop(.72,control.color);ball.addColorStop(1,'#243148');ellipse(ctx,x,y-39,22,22,0,ball);ellipse(ctx,x-7,y-47,6,4,-.4,'#ffffff4a');
      }else{
        const r=control.kind==='start'?8:15;
        ellipse(ctx,x+3,y+6,r+3,(r+3)*.61,angle,'#03091286');ellipse(ctx,x,y+2,r+2,(r+2)*.62,angle,'#0b1524');ellipse(ctx,x,y-1,r+1,(r+1)*.60,angle,colors.rim);
        const face=ctx.createLinearGradient(x-9,y-13,x+9,y+8);face.addColorStop(0,'#ffffff');face.addColorStop(.24,control.color);face.addColorStop(1,control.kind==='start'?'#97a7aa':'#314156');ellipse(ctx,x,y-5,r,r*.59,angle,face);ellipse(ctx,x-3,y-8,r*.45,r*.15,angle,'#ffffff45');
      }
    }
    ctx.restore();
  }
  function affineTriangle(source,target){
    const sx1=source[1][0]-source[0][0],sy1=source[1][1]-source[0][1],sx2=source[2][0]-source[0][0],sy2=source[2][1]-source[0][1],det=sx1*sy2-sx2*sy1;
    const dx1=target[1][0]-target[0][0],dy1=target[1][1]-target[0][1],dx2=target[2][0]-target[0][0],dy2=target[2][1]-target[0][1];
    const a=(dx1*sy2-dx2*sy1)/det,b=(dy1*sy2-dy2*sy1)/det,c=(dx2*sx1-dx1*sx2)/det,d=(dy2*sx1-dy1*sx2)/det;
    // Offset each edge by two native pixels, rather than moving vertices radially.
    // Radial expansion barely separates the long edges of skinny triangles and
    // leaves antialiased hairlines. Acute corners use a bevel instead of a long miter.
    const winding=Math.sign((target[1][0]-target[0][0])*(target[2][1]-target[0][1])-(target[1][1]-target[0][1])*(target[2][0]-target[0][0]))||1;
    const normals=target.map(([x,y],i)=>{const next=target[(i+1)%3],dx=next[0]-x,dy=next[1]-y,length=Math.hypot(dx,dy)||1;return[winding*dy/length,-winding*dx/length];});
    const clip=[];
    target.forEach(([x,y],i)=>{
      const before=normals[(i+2)%3],after=normals[i],denominator=1+before[0]*after[0]+before[1]*after[1];
      const mx=(before[0]+after[0])*2/Math.max(denominator,1e-10),my=(before[1]+after[1])*2/Math.max(denominator,1e-10);
      if(Math.hypot(mx,my)<=12)clip.push([x+mx,y+my]);
      else clip.push([x+before[0]*2,y+before[1]*2],[x+after[0]*2,y+after[1]*2]);
    });
    return{clip,matrix:[a,b,c,d,target[0][0]-a*source[0][0]-c*source[0][1],target[0][1]-b*source[0][0]-d*source[0][1]]};
  }
  function build(spec,worldWidth){
    const referenceHeight=spec.referenceHeight||spec.height;
    const baseEdge=spec.footprint?[spec.footprint[1][0]-spec.footprint[0][0],spec.footprint[1][1]-spec.footprint[0][1]]:[330,165];
    // The widened floor edge exactly follows a world row: +X in the SOUTH view.
    // For 1.4 world units this adds (255.2,172.87) native pixels to the front.
    const delta=[worldWidth*referenceHeight/3-baseEdge[0],worldWidth*referenceHeight/(3*Math.sqrt(3))-baseEdge[1]];
    const knots=PROFILE.map(([left,right])=>({v:(left[1]-.5*left[0]+right[1]-.5*right[0])/2,left:left[0],right:right[0]}));
    knots.unshift({...knots[0],v:-.5*spec.width-2});knots.push({...knots[knots.length-1],v:spec.height+2});
    function deform([x,y]){
      const v=y-.5*x;let index=0;
      while(index<knots.length-2&&v>knots[index+1].v)index++;
      const a=knots[index],b=knots[index+1],s=clamp((v-a.v)/(b.v-a.v),0,1),left=a.left+(b.left-a.left)*s,right=a.right+(b.right-a.right)*s;
      let t;
      if(x<=left)t=0;else if(x>=right)t=1;else{
        // Use the same diagonal and barycentric widths as the two painted triangles.
        // Thus source landmarks and the cached casing share one piecewise affine warp.
        const diagonal=a.left+(b.right-a.left)*s;
        t=x>=diagonal?s+(x-diagonal)/(a.right-a.left):(x-left)/(b.right-b.left);
      }
      return[x+delta[0]*(t-.5),y+delta[1]*(t-.5)];
    }
    const oldBounds=spec.bounds||[0,0,spec.width,spec.height],halfX=Math.abs(delta[0])/2,halfY=Math.abs(delta[1])/2;
    const nativeBounds=[Math.floor(oldBounds[0]-halfX),Math.floor(oldBounds[1]-halfY),Math.ceil(oldBounds[2]+halfX),Math.ceil(oldBounds[3]+halfY)];
    const origin=[nativeBounds[0]-3,nativeBounds[1]-3],width=nativeBounds[2]-origin[0]+3,height=nativeBounds[3]-origin[1]+3;
    const local=point=>{const p=deform(point);return[p[0]-origin[0],p[1]-origin[1]];};
    const derived={...spec,width,height,referenceHeight,
      // The original anchor represents the hidden floor center, not a visible surface.
      // Only subtract the crop origin; warping this point would move the whole row.
      anchor:[spec.anchor[0]-origin[0],spec.anchor[1]-origin[1]],
      bounds:[nativeBounds[0]-origin[0],nativeBounds[1]-origin[1],nativeBounds[2]-origin[0],nativeBounds[3]-origin[1]]};
    for(const face of['marquee','side'])if(spec[face])derived[face]=spec[face].map(local);
    derived.screen=SCREEN_OPENING.map(local);
    derived.marquee=MARQUEE_OPENING.map(local);
    derived.controlDeck=CONTROL_DECK.map(local);
    if(spec.footprint)derived.footprint=spec.footprint.map(([x,y],i)=>{
      // The hidden back-left floor corner shares the left edge's rigid translation.
      const side=i===0||i===3?-.5:.5;return[x+delta[0]*side-origin[0],y+delta[1]*side-origin[1]];
    });
    const triangles=[];
    for(let i=0;i<knots.length-1;i++){
      const a=knots[i],b=knots[i+1],top=[0,a.left,a.right,spec.width],bottom=[0,b.left,b.right,spec.width];
      for(let band=0;band<3;band++){
        const quad=[sourcePoint(top[band],a.v),sourcePoint(top[band+1],a.v),sourcePoint(bottom[band+1],b.v),sourcePoint(bottom[band],b.v)];
        for(const indices of[[0,1,2],[0,2,3]]){const source=indices.map(index=>quad[index]);triangles.push(affineTriangle(source,source.map(local)));}
      }
    }
    return{spec:derived,triangles,sourceWidth:spec.width,sourceHeight:spec.height};
  }
  function create(originalSprites,{width=1.4}={}){
    const requested=Number(width),worldWidth=Number.isFinite(requested)&&requested>0?requested:1.4;
    const entries=new Map(),cabinets={};
    for(const[style,spec]of Object.entries(originalSprites.cabinets)){const entry=build(spec,worldWidth);entries.set(style,entry);cabinets[style]=entry.spec;}
    function paint(style,ctx,sourceImage,{facing='south'}={}){
      const entry=entries.get(style);if(!entry||!sourceImage)return;
      const colors=CONTROL_COLORS[style]||CONTROL_COLORS.arcade,source=cleanedSource(entry,sourceImage,colors);
      ctx.save();
      for(const{clip,matrix}of entry.triangles){
        ctx.save();ctx.beginPath();clip.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.clip();
        ctx.transform(...matrix);ctx.drawImage(source,0,0,entry.sourceWidth,entry.sourceHeight);ctx.restore();
      }
      drawTwoPlayerControls(ctx,entry.spec.controlDeck,colors,facing);
      ctx.restore();
    }
    return{sprites:{...originalSprites,cabinets},paint};
  }
  root.ArcadeCabinetGeometry={create};
})(typeof window!=='undefined'?window:globalThis);
