/* The village sits between Old Town and the Community Park campus.
   Coordinates are compressed in walking units, north is decreasing y. */
(function(root){
  'use strict';
  const sizes={
    tailwind:[0,0,1.1,23.2],
    timing:[2.47,0.43,2.87],
    perch:[3.91,3.71,6.7,9.2],
    solar:[1.71,1.71,2.2],
    windplay:[2.97,2.09,2.87],
    lava:[1.93,0.85,1.44],
    hubba:[4.63,3.13,1.65],
    transitions:[6.45,2.32,1.98],
    funbox:[2.89,1.26,1.18],
    grind:[0.35,2.96,0.67],
    dugout:[2.38,1.08,1.56,4.72],
    bleacher:[2.23,1.19,1.56],
    backnet:[2.54,0.38,2.34,3.81],
    scorepark:[2.86,0.42,3.51],
    evergreen:[0.78,0.78,4.81,3.57],
    reading:[3.95,2.84,3.21],
    parkstone:[3.69,0.97,1.68],
    aspenhome:[3.47,3.07,3.93],
    sagehome:[3.47,3.07,4.93],
    porchhome:[3.47,3.07,3.93],
    wingnet:[0.38,2.54,2.34,3.81],
    sidebench:[1.08,2.38,1.56,4.72],
    millhouse:[6.95,5.39,7.64],bluefin:[6.95,5.39,4.78],copperpot:[6.95,5.39,5.27],
    bellpost:[.52,.52,4.84,2.57],looprack:[2.31,.976,1.01],
    bayou:[6.95,5.39,5.42],solana:[6.95,5.39,7.703],sunup:[6.95,5.39,5.273],
    moonlit:[6.95,5.39,5.723],center:[11.51,6.36,7.4],monarch:[5.98,3.92,4.1],cottage:[6.69,4.78,5.79],
    butterfly:[3.65,1.02,3.86],cherries:[.79,.79,4.61,3.89],slide:[4.99,2.64,3.92],
    shelter:[3.65,2.72,3.61],stadium:[.44,.44,6.95,2.8],
    goal:[3.76,1.1,2.23],train:[3.59,1.72,2.59]
  };
  // The original village stays at y=0..48. Retain local coordinates in
  // the two original districts and leave room for the intervening blocks.
  const oldY=-36,parkY=10,north=-64,orchard=-5.2,cedar=19.47,diamonds=[-10,68];
  // World coordinates shared with the north-up kiosk. Each entry has a
  // street name, paved width, centerline and optional label segment.
  const corner=[25,105.45];
  function commons(u,v){
    return [corner[0]+.624*u+.782*v,corner[1]-.782*u+.624*v];
  }
  const streets=[
    ['E RIDGE RD',3.7,[[-57,-100],[-57,18],[-56,24],[-51,29],[-34,29],[-34,45],[-26.25,55],[-26.25,119]]],
    // Walkable shuttle drives link the village grid to the main roads
    // and the stops at the ends of shared access paths.
    ['',1.85,[[-5.2,-4.98],[-5.2,1.45],[-7,3.25],[-7,7.35]],'shared'],
    ['',2.8,[[-57,11.45],[-36,11.45],[-31.9,7.35],[-29,7.35]],'shared'],
    ['',2.8,[[-34,29],[-31.35,26.35],[-29,26.35]],'shared'],
    ['',2.2,[[-45,80.35],[-26.25,80.35]],'shared'],
    ['',2.2,[[48,-47],[61.5,-47]],'shared'],
    ['',1.36,[[-7,36.75],[-7,37.56],[13.1,37.56]],'shared'],
    ['GREEN ST',1.7,[[-50.3,-97],[-50.3,-87]]],
    ['PINE ST',1.86,[[-46.8,-97],[-46.8,-87]]],
    ['MAIN ST',2.57,[[-41.3,-100],[-41.3,-26.7]]],
    ['HIGH ST',2.45,[[-35.8,-100],[-35.8,-97],[-35.8,-24]],1],
    ['SPRING ST',2.17,[[-31.5,-70],[-31.5,-15],[-30.56,-14],[20,-14]]],
    ['CHESTNUT ST',2.69,[[-26.6,-97],[-26.6,-8.8]]],
    ['RIVER ST',2.72,[[-20.6,-97],[-20.6,-6.85]]],
    ['ORCHARD ST',4.09,[[-5.2,-100],[-5.2,-6.85]]],
    ['CEDAR ST',3.15,[[19.47,-100],[19.47,-6.85]]],
    ['SILVER ST',2.76,[[-57,-97],[30,-97]]],
    ['GOLD ST',3,[[-57,-87],[37.55,-87]]],
    ['POPLAR ST',3,[[-44.1,-70],[19.47,-70]]],
    ['STONE ST',3,[[-57,-44],[20.27,-44]]],
    ['BIRCH ST',2.84,[[-57,-33],[20.38,-33]]],
    ['PLAZA DR',1.9,[[-53.1,-33],[-53.1,-26],[-46.32,-26],[-46.32,-33]]],
    ['CLOUD ST',2.68,[[-31.5,-23.4],[20.51,-23.4]]],
    ['DAWN ST',2.68,[[-26.6,-8.8],[-23.2,-6.85],[23.4,-6.85],[25.46,-8.63],[25.46,-11.24]],1],
    ['S ORCHARD ST',2.31,[[-5.2,-6.85],[-5.2,-4.98]]],
    ['',1.69,[[22.15,63.24],[24.18,63.24]]],
    ['FIR LN',1.74,[[-31,50.24],[-17.42,50.24],[-17.42,59.64],[-17.97,63.47]],1],
    ['PORT LN',1.79,[[-10.02,65.3],[-9.21,61.21],[-9.21,51.8],[-8.28,50.92],[-2.94,50.92]],1],
    ['S HIGH ST',1.94,[[-2.94,50.09],[-2.94,63.14],[-2.93,66.87]]],
    ['SUNSET CIR',1.94,[[9.02,69.05],[9.68,66],[9.68,53.46]],1],
    ['FOREST WAY',1.91,[[14.61,70.16],[15.2,66.08],[15.2,57.36]],1],
    ['SUNSET AVE',2.96,[[-26.25,61.49],[-3.3,66.79],[21.21,71.51],[22.15,70.1],[22.15,61.01],[21.63,59.86],[9.68,55.87]]],
    ['S ORCHARD ST',3.09,[[24.18,49.56],[24.18,64.18],[25.06,69.01],[29.65,72.8],[37.97,73.11],commons(34,0),commons(34,13.88),commons(33.44,15),commons(32.3,15)],0],
    ['HARBOR PKWY',4.32,[[-26.25,114.07],[6.51,114.07],[11.47,112.89],[16.61,110.43],corner,commons(38,0),[51.42,73],[55.77,71.24],[61,70.41]],4],
    ['OCEAN ST',2.77,[[-9.96,114.07],[-9.96,103.31],[1.22,101.88],[9.26,102.6],[15.66,103.75],corner,commons(0,18.64)],5],
    ['HILL ST',2.18,[commons(0,5.83),commons(36.29,5.83),commons(37.91,4.29),commons(37.91,1.84)]],
    ['TIDE ST',2,[commons(7,5.83),commons(7,21)]],
    ['REEF WAY',2,[commons(27,5.83),commons(27,21)]],
    ['PORT ST',2.1,[commons(0,15),commons(33,15)]]
  ];
  const roads=[['CHESTNUT ST',-26.6],['RIVER ST',-20.6],['ORCHARD ST',orchard],['CEDAR ST',cedar]];
  const cross=[['SILVER ST',-61],['GOLD ST',-51],['POPLAR ST',-34],['STONE ST',-8]];
  const shops=[
    ['sunup',"Sunup Kitchen",-12,-56.12,'Breakfast and sandwiches near Orchard.'],
    ['solana','Solana',2.27,-40.3,'Latin and Mediterranean cooking on the east side of Orchard.'],
    ['copperpot','Copper Bistro',-12,-29.48,'Farm-to-table dining just south of Poplar.'],
    ['bayou',"Bayou Creole Cafe",-12,-23.84,'A Creole breakfast stop in Old Town.'],
    ['bluefin','Bluefin',-12,-18.2,'Tacos and ramen between Poplar and Stone.'],
    ['millhouse','The Mill',-12,-12.56,'The old mercantile by Stone.'],
    ['moonlit','Moonlit Coffee',29.36,54.77,'Coffee near the south end of Orchard.']
  ];
  // The map replaces the Community Center pin with its indoor destination.
  const stops=[
    ['orchard','Orchard Street',orchard,-34,5,4,orchard+2.65,-36,'Poplar & Orchard · Walk the historic restaurant row, then head east for Willow Run Park.'],
    ['willowrun','Willow Run Park',29.25,-41.52,12.5,13,28.4,-41.6,'The event lawn runs south from Gold Street toward the pavilion.'],
    ['meadow','Meadow Playground',32.3,-26.1,6.8,8,31.33,-24.69,'Look for the orange butterfly, climbing play area and hillside slides beside Willow Run.'],
    ['splash','Willow Run Splash Pad',25.61,-19.93,7,7.6,25.61,-19.9,'Summer jets and hanging cherries south of the shelter. The splash pad becomes an ice rink in winter.'],
    ['fields','Daybreak Fields',...diamonds,22,22,...diamonds,'Four baseball and softball diamonds arranged around a central plaza off Sunset Avenue.'],
    ['civic','Civic Green',-13.26,85,22,10,-14,85,'Multi-use sports fields south of the diamonds in Harbor Park.'],
    ['pump','Tailwind Pumptrack',11.85,66.72,12.7,9.5,11.85,66.72,'The beginner loop and the larger banked course are just off Sunset Avenue.'],
    ['skatepark','Harbor Skate Park',9.66,85.35,9,9,10.13,86.14,'Street features, quarter pipes and rails between the turf and the courts.'],
    ['energy','Discovery Playground',10.62,75.56,12.07,7.53,10.78,78.13,'Look for the Perch, the solar globe, wind tunnel and lava boulders north of the skate plaza.'],
    ['ecc','Harbor Community Center',-2.34,97.5,11.51,6.36,-2.34,101.65,'The community center at the south end of Harbor Park.']
  ];
  const creekCrossings=[-83.9,-65.65,-47,-29.15,-10.9];
  const groveCrossings=[62.1,80.35,98.6,116.85];
  function district(x,y){
    if(x< -29&&y>=48)return 'West Grove';
    if(x< -29&&y>=0)return 'East Ridge Road';
    if(y<-.01)return x>37?'Willow Run Trail':x>21.69?'Willow Run Park':Math.abs(x-orchard)<4?'Orchard Street':'Old Town Harbor';
    if(y>=48){
      if(y<58)return x>23?'South Orchard Street':'Sunset Avenue';
      if(x>28&&x*.782+(y-105.45)*.624>22)return 'Harbor Commons';
      return y<69&&x>23?'South Orchard Street':y>103?'Ocean Street':x>30?'Harbor Parkway':'Harbor Park';
    }
  }
  function setup({place,add,furnish,props,frames,frame,destinations,blocks}){
    Object.assign(place,{x:-60.5,y:north+oldY,w:122,h:219,name:'Harbor Town'});
    // The former outer walls are now park trails leading out to the village.
    // The old northern boundary becomes two arcades through the storefront row.
    for(const [l,r] of [[-29,-6.25],[-4.13,18.41],[20.42,41.57]]){
      place.obstacles.push({x:(l+r)/2,y:-2.345,w:r-l,h:5.15});
    }
    for(const [key,size] of Object.entries(sizes))frames[key]=frame(...size);
    function put(key,x,y){placeProp(key,x,y+(y<0?oldY:parkY));}
    function placeProp(key,x,y,scale=1){
      if(sizes[key]){
        const [w,h,height,span=w+h]=sizes[key];
        add(key,x,y,w*scale,h*scale,height*scale);
        Object.assign(props.at(-1),{harbor:true,span:span*scale,scale});
      }else if(key==='hoops')add(key,x,y,2.8,.96,3.2);
      else furnish(key,x,y);
    }
    function stop(id,name,x,y,w,h,gx,gy,description){
      const shift=y<0?oldY:parkY;
      destinations.push({id,name,x,y:y+shift,w,h,description,goal:{x:gx,y:gy+shift},point:{x:gx,y:gy+shift},area:'street',
        color:y>48?'#ffc477':x>21?'#8af3b6':'#ffb595'});
    }
    for(const [id,name,x,y,description] of shops){
      put(id,x,y);
      const [w,h]=sizes[id];
      const west=x<0;
      stop(id,name,x,y,w,h,west?x+4.39:x,west?y:y+3.89,description);
    }
    for(const s of stops)stop(...s);
    // A continuous, stepped bank keeps the water off the walking surface.
    for(let y=north;y< -oldY;y+=2){
      if(y===-12)continue; // Two-unit footbridge at world Y = -47.
      const left=creek(y+1)-1.38;
      place.obstacles.push({x:(left+44)/2,y:y+1+oldY,w:44-left,h:2});
    }
    for(const [k,x,y] of [
      ['bellpost',-7.85,-20.69],['bellpost',-1.92,-26.33],
      ['sedan',-3.63,-13.76],['looprack',23.67,-35.93],['bellpost',21.39,-35.95],
      ['monarch',25.33,-27.08],['cherries',24.57,-21.82],['butterfly',31.58,-26.44],
      ['slide',32.59,-21.72],['picnic',26.11,-32.14],['picnic',31.17,-32.41],
      ['bellpost',22.61,-30.43],['bellpost',29.66,-13.54],['rosebench',24.55,-14.34],
      ['linden',34.55,-47.16],['sakura',23.29,-45.52],['maple',35.63,-34.08],
      ['bike',22.92,-48.57],['linden',34.26,-12.22],['rosebench',28.32,-48.7],
      ['bellpost',-8.68,-49.05],['bellpost',-1.89,-36.22],['bellpost',-7.85,-32.38],
      ['linden',-.94,-29.47],
      ['bellpost',-1.71,-10.54],['scooter',-2.11,-18.53],
      ['terrace',3.66,-17.46],['terrace',9.39,-17.51],['rosebench',6.6,-11.97],
      ['planter',-12,-46.2],['bike',-8.76,-45.62],['planter',5.32,-36.31],
      ['sakura',1.3,-48.15],['linden',13.11,-13.4],['maple',14.31,-45.86],
      ['sedan',17.94,-41.29],['surfwagon',-3.72,-42.26],['bike',-11.5,-41.12],
      ['bellpost',-17.32,-35.66],['sakura',-17.79,-17.72],['sakura',14.84,-17.5],
      ['pickup',23.61,-55.03],['bellpost',22.9,-57.42],['linden',34.27,-57.06],
      ['bellpost',-17.48,-54.65],['linden',-24.22,-55.83],['linden',-24.08,-13.45],
      ['maple',-24.01,-30.81],['wagon',10.91,-46.53],['sakura',.61,-56.65],
      ['bellpost',-6.89,52.01],['bellpost',18.42,52.97],['bellpost',-22.61,50.03],
      ['sakura',-14.62,51.33],['bike',34.88,57.28],['maple',35.74,50.95],
      ['center',-2.34,97.5],['train',-13.69,89.19],['shelter',-5.45,79.93],
      ['shelter',-20.75,57.91],['shelter',20.98,68.99],['bike',3.16,70.81],
      ['transitions',9.46,81.74],['hubba',9.4,88.72],['funbox',8.68,84.52],['grind',12.35,84.86],
      ['tailwind',11.85,66.72],['timing',6.1,70.97],['perch',10.54,75.07],
      ['windplay',14.69,76.97],['solar',7.22,76.66],['lava',13.98,73.87],
      ['reading',24.54,84.66],['rosebench',27.48,81.49],['parkstone',-21.68,55.08],
      ['scorepark',-10.82,58.48],['bleacher',-15.64,71.87],['bleacher',-5.47,64.15],
      ['backnet',-10,66.97],['backnet',-10,69.03],['wingnet',-12.46,68],['wingnet',-7.43,68],
      ['dugout',-13.11,65.91],['dugout',-6.83,70.08],
      ['sidebench',-11.61,70.85],['sidebench',-8.41,65.19],
      ['goal',-18.87,81.64],['goal',-18.87,90.61],['goal',-3.75,82.42],['goal',-3.75,89.04],
      ['hoops',17.18,80.53],['hoops',17.18,85.66],['ballrack',20.68,85.72],['bellpost',4.9,75.31],['bellpost',21.03,81.84],['bellpost',1.74,67.13],['evergreen',-46.84,-17.48],
      ['bellpost',-11.82,101.73],['bellpost',4.97,94.36],['bellpost',30.1,60.08],
      ['coupe',-18.82,94.36],['wagon',-18.82,97.66],['pickup',-18.82,100.92],
      ['maple',-12.79,94.68],['sakura',-12.79,100.3],['linden',-23.81,90.46],
      ['linden',-22.92,73.64],['maple',-23.14,63.74],['sakura',2.29,76.53],
      ['rosebench',2.28,80.21],['linden',4.07,89.68],['bellpost',16.12,73.44],
      ['linden',21.24,75.35],['maple',30.25,70.68],['sakura',27.11,87.95],
      ['linden',17.62,91.03],['rosebench',23.79,89.75],['planter',5.02,99],
      ['linden',-11.64,51.82],['sakura',12.68,51.72],
      ['picnic',39.51,54.69],['linden',41.89,59.67],['sakura',36.63,59.74],
      ['linden',16.46,97.77],
      ['shelter',39.28,49.44],['bike',28.91,82.73],
      ['rosebench',6.53,-45.96],['planter',12.59,-37.01],['planter',8.04,-21.16],
      ['news',-18.02,-12.64],['picnic',10.47,-30.28],['maple',14.15,-30.84],
      ['bellpost',15.56,-35.94],['linden',-17.99,-45.52],['planter',11.58,-21.22]
    ])put(k,x,y);
    for(const [x,y] of [[-20.34,62.72],[-15.41,78.31],[-4.47,59.28],[.21,73.36],
      [-23.34,82.28],[3.51,85.23],[13.24,79.94],[20.92,89.58]])put('stadium',x,y);
    // The two neighborhood blocks use existing pitched-roof homes.
    put('cottage',5.26,-55.63);
    put('cottage',13.94,-24.29);
    for(const x of [-13.17,11.17])put('cottage',x,-40.83+(x<0?2.95:0));
    neighborhoods(placeProp,place.obstacles);
    // Trail junctions align with the cross streets on the next blocks.
    const trees=['maple','sakura','evergreen','linden'];
    for(const [i,y] of creekCrossings.entries()){
      placeProp(trees[i%4],46.6,y-7.92);
      placeProp(trees[(i+1)%4],58.8,y-12.42);
      placeProp(i%2?'rosebench':'picnic',56.1,y-6.72);
      placeProp('streetlight',54.21,y+1.84);
    }
    for(const [i,y] of groveCrossings.entries()){
      for(const [k,x] of [-57.76,-51.8,-41.16,-33.67].entries()){
        placeProp(trees[(i+k)%4],x,y-5.18-((k*3+i)%6));
      }
      placeProp(i%2?'picnic':'shelter',-37.41,y-11.9);
      placeProp('streetlight',-49.3,y-2.4);
      placeProp('rosebench',-53.6,y+1.43);
    }
    // A few key blocks are shared with the public north-up kiosk chart.
    const block=(x,y,w,h,color,id='district')=>blocks.push({x,y,w,h,color,id});
    block(-60.5,north+oldY,104.5,95,'#537365','oldtown');
    block(21.68,-49.21+oldY,16.3,43.45,'#357857','coalpark');
    block(38.41,north+oldY,5.59,100,'#22678f','creek');
    block(-29,48,90.5,71,'#387755','community');
  }
  // The walking grid checks thousands of nearby points. Reject distant
  // street segments by their bounds before projecting onto a centerline.
  const segments=streets.filter(r=>r[3]!=='shared').flatMap(([,width,points])=>points.slice(1).map(([x,y],i)=>{
    const [a,b]=points[i],u=x-a,v=y-b,r=width/2;
    return {a,b,u,v,r,length2:u*u+v*v,left:Math.min(a,x)-r,right:Math.max(a,x)+r,
      top:Math.min(b,y)-r,bottom:Math.max(b,y)+r};
  }));
  function roadGap(x,y,range=Infinity){
    let gap=Infinity;
    for(const s of segments){
      if(x<s.left-range||x>s.right+range||y<s.top-range||y>s.bottom+range)continue;
      const {a,b,u,v,length2,r}=s;
      const t=Math.max(0,Math.min(1,((x-a)*u+(y-b)*v)/length2));
      gap=Math.min(gap,Math.hypot(x-a-u*t,y-b-v*t)-r);
    }
    return gap;
  }
  const yards=[];
  function neighborhoods(put,obstacles){
    yards.length=0;
    // Keep the municipal road surface, entrances, pier connections and
    // crossing paths open, even when a lot is too narrow for a building.
    const free=(x,y,w,h)=>obstacles.every(o=>Math.abs(o.x-x)>(o.w+w)/2+.34||Math.abs(o.y-y)>(o.h+h)/2+.34);
    function house(x,y,i){
      const space=roadGap(x,y);
      const scale=space<1.75?.78:1;
      if(x>56.3||y>116||space<1.39||!free(x,y,3.47*scale,3.07*scale))return;
      if(y>48&&y<61&&[-19,7,34].some(u=>Math.abs(u-x)<2.23))return;
      const type=['aspenhome','sagehome','porchhome','sagehome','aspenhome'][i%5];
      put(type,x,y,scale);yards.push([x,y,i,scale]);
      const tx=x+(i%2?2.48:-2.48),ty=y+1.35;
      if(roadGap(tx,ty)>.51&&free(tx,ty,.78,.78)&&!(y>48&&y<61))put('evergreen',tx,ty);
    }
    let index=1;
    for(const [y,sites] of [
      [-92,[-44,-38.6,-30.7,-23.58]],[-56.01,[-29.08]],[-31.06,[-43]],[-82.04,[-52,-46.44,-38.55,-31.28,-23.58]],
      [-74.45,[-49.5,-38.55,-31.2]],[-65.36,[-52,-46.38,-38.55,-23.57]],
      [-59.6,[-51.15,-45.86,-38.55]],[-53.9,[-54,-48.1,-38.55,-23.58]],
      [-48.18,[-51.45,-45.76,-38.55,-23.58]],[-38.14,[-29.14,-50.41,-44.12,-38.51,-23.58,-15.7,-10.19,1.81,7.36,14.91,25.15]],
      [-28.31,[-29.14,-49.68,-38.65,-23.59,-16.4,-10.36,-.27,6.04,13.18,26.35,32.7]],
      [-18.74,[-29.14,-23.6,-16.8,-11.31,-.48,5.68,12.74,27.04,32.61]],
      [-10.37,[-15.9,-10.5,-.21,6.13,13.76]],
      [54.99,[-13.5,-5.54,2.1,12.72,18.12,30.44,39.77]],
      [60.63,[-13.42,-5.79,12.55,18.65,43.27,50.14,55.73]],
      [66.77,[43.29,49.83,55.57]]
    ])for(const x of sites)house(x,y,index++);
    for(let u=4.25;u<34;u+=5.47)house(...commons(u,10.47),index++);
    for(const u of [11.85,20.46,27.53])house(...commons(u,18.74),index++);
    for(const [x,y] of [[-51.94,-94.19],[-48.39,-92.81],[-38.24,-97.68],[-29.21,-49.28],[-33.42,-89.21],
      [-28.95,-28.45],[-28.96,-19.13],[-33.82,-28.69],[-23.73,-29.31],[-23.76,-19.2],[-38.71,-31.07],[-23.83,-11.18],
      [-54,-83],[-48,-78],[-51,-71],[-45,-64],[-52,-56],[-30,-37],[-42,-18],[-34,-20],
      [-47,-13],[-40,-9],[-37,-12],[-29,-11],[-34,-6],[-40,2],[-35,7],[-44,9],[-38,14],[-34,20],
      [-31,24],[-58,4],[-56,14],[-52,19],[-50,27],[-44,32],[-41,39],[-36,44],[-30,47],
      [29,-27],[34,-10],[29,-7],[33,-32],[31,-38],[34,52],[26.5,52.4],[36,56],[40,59],
      [48,55],[53,51],[-22.9,59.63],[-11.75,61],[4.77,65],[1.62,70.8],[3.3,76.7],
      [19,72.92],[21.84,76.87],[26.92,80.52],[28.73,87.26],[31.52,79.1],[30.73,95.63],
      [5.1,108.13],[15.17,106.92],[-8.11,109.48],[-21.83,108.35],[-22.78,74.72],
      [-21.64,85.24],[-1.7,72.3],[-1.98,85.21],[31.8,115.5],[51.03,107.5],[55.61,94.6]]){
      if(roadGap(x,y)>.63&&free(x,y,.78,.78)&&!([-19,7,34].includes(x)&&y>0))put('evergreen',x,y);
    }
    for(const [x,y] of [[-52,-35],[-31,-10],[-38,-30],[-2.15,-20],[9.34,-31],[1.85,64.14],[15.7,79.71],
      [21.88,91.65],[27.87,98.45],[35.11,85.38],[40.53,76.28],[49.66,80.45],[37.17,106.7]]){
      if(roadGap(x,y)>.32&&free(x,y,.52,.52))put('bellpost',x,y);
    }
  }
  function creek(y){return 39.55-1.84*Math.cos((y+11)*.087);}

  function create({g,rect,text,glow,arrow,project,getScale,seasons}){
    const tau=2*Math.PI,cream='#fff0c9',gold='#f6c367',asphalt='#303752',concrete='#9b9193';
    function path(points,color,w,closed=false){
      g.beginPath();
      for(const [x,y] of points)g.lineTo(x,y);
      if(closed)g.closePath();
      if(!w){g.fillStyle=color;g.fill();}
      else{g.lineCap='round';g.lineJoin='round';g.strokeStyle=color;g.lineWidth=w;g.stroke();}
    }
    function oval(x,y,a,b,c,t){
      g.beginPath();g.ellipse(x,y,a,b,0,0,tau);
      if(t){g.strokeStyle=c;g.lineWidth=t;g.stroke();}else{g.fillStyle=c;g.fill();}
    }
    function at(x,y,angle,paint){
      g.save();g.translate(x,y);g.rotate(angle);paint();g.restore();
    }
    function title(label,x,y,w,c=cream,size=.58){
      rect(x-w/2,y-.584,w,1.168,'#15253fe0');
      rect(x-w/2,y-.584,.111,1.168,c);
      text(label,x,y,size,w-.54,c);
    }
    function nameRoad(label,x,y,rad,length){
      const w=Math.min(length-.29,.445*label.length+.82);
      if(w<2.55)return;
      at(x,y,rad,()=>{rect(-w*.5,-.411,w,.822,'#182336eb');text(label,0,0,.458,w-.35,'#ffe8bb');});
    }
    function streetscape(){
      // Continuous shoulders and pavement are separate passes so the
      // sidewalks stop at every intersection, including diagonal streets.
      for(const [,w,pts] of streets)path(pts,'#b8b0a2',w+(w>3?1.31:.91));
      for(const [name,w,pts] of streets)path(pts,name==='HARBOR PKWY'?'#484a53':w<2.8?'#555969':asphalt,w);
      for(const [name,w,pts] of streets){
        if(name==='E RIDGE RD'||name==='SUNSET AVE'||name==='OCEAN ST'||name==='S ORCHARD ST'){
          g.save();g.setLineDash(w>=3.5?[]:[.93,.81]);path(pts,'#efc568',.081);g.restore();
        }
        if(name==='HARBOR PKWY'){
          path(pts,'#d8b498',.427);
          for(let i=1;i<pts.length;i++){
            const [x,y]=pts[i-1],dx=pts[i][0]-x,dy=pts[i][1]-y,len=Math.hypot(dx,dy);
            at(x,y,Math.atan2(dy,dx),()=>{
              for(const side of [-1,1]){
                rect(0,side*1.901,len,.045,'#fff6d7');
                for(let z=.2;z<len;z+=1.67)rect(z,side*1.056,.823,.052,'#fff6d7');
              }
            });
          }
        }
      }
      // White stop bars on minor approaches and joints in the public walks.
      for(const [x,start,end] of [[-41.3,-97,-33],[-35.8,-97,-33],[-31.5,-70,-14],[-26.6,-97,-14],[-20.6,-97,-14],[-5.2,-33,-14],[19.47,-33,-14]]){
        for(const y of [-87,-70,-44,-33,-23.4,-14]){
          if(y<start||y>end||x< -31.5&&y> -33)continue;
          for(const side of [-1,1]){
            rect(x+side*2.16-.05,y+(side<0?.04:-.98),.107,.94,'#e2d8c6');
            for(let j=0;j<3;j++)rect(x+side*2.38-.223,y+(j-1)*.348-.075,.446,.15,'#f5e9d4');
          }
        }
      }
      for(const u of [0,34]){
        at(...commons(u,0),-.897,()=>{
          rect(-1.73,-2.02,3.46,4.04,'#a9695d');
          for(const s of [-1,1]){
            for(let j=0;j<11;j++)rect(s*2.226-.39,-1.942+.369*j,.78,.182,'#f9ebda');
            for(let j=0;j<7;j++)rect(-1.21+j*.38,s*2.41-.36,.182,.72,'#f9ebda');
          }
        });
      }
      // Residential blocks. The approaches to all five local arcades
      // and the river crossings stay the same width.
      for(const [x,y,i,k] of yards){
        g.save();g.translate(x,y);g.scale(k,k);g.translate(-x,-y);
        rect(x-1.934,y-1.77,3.868,3.56,i%2?'#68895c':'#618758');
        rect(x-.43,y+1.4,.87,.943,'#d0c3a8');
        rect(x-1.85,y+1.77,3.714,.413,'#bfb3a2');
        for(const s of [-1,1])oval(x+1.013*s,y+1.59,.416,.207,'#3a6546');
        g.restore();
      }
      const named={
        'FOAM ST':commons(-3.65,10.83),'LEAF ST':commons(-2.15,13.31),
        'MAIN ST':[-41.3,-78],'HIGH ST':[-35.8,-56],'SPRING ST':[-31.5,-58],
        'BIRCH ST':[-13,-33],'CLOUD ST':[6.7,-23.4],'DAWN ST':[6.7,-6.85],
        'FIR LN':[-17.42,55.09],'S HIGH ST':[-2.94,57.04],
        'E RIDGE RD':[-57,-56.18],'SUNSET AVE':[-12.2,64.74],
        'HARBOR PKWY':[34.55,93.27],'OCEAN ST':[32,111.04],'HILL ST':commons(11,5.83),
        'PORT ST':commons(21.04,15),'S ORCHARD ST':[24.18,55.22]
      };
      const original=new Set([...roads,...cross].map(([n])=>n));
      for(const [name,,p,i=0] of streets){
        if(!name||original.has(name)||p.length===2&&name==='S ORCHARD ST')continue;
        const [x,y]=p[i],[u,v]=p[i+1];
        const [cx,cy]=named[name]||[(x+u)/2,(y+v)/2];
        let a=Math.atan2(v-y,u-x);
        if(a>Math.PI/2||a< -Math.PI/2)a+=Math.PI;
        if(a===Math.PI/2)a=-a;
        nameRoad(name,cx,cy,a,['FOAM ST','LEAF ST'].includes(name)?2.97:Math.hypot(u-x,v-y));
      }
      nameRoad('SPRING ST',7,-14,0,8);
      nameRoad('E RIDGE RD',-26.25,86,-Math.PI/2,12);
      nameRoad('ORCHARD ST',orchard,-28.25,-Math.PI/2,6.61);
      nameRoad('CEDAR ST',cedar,-28.25,-Math.PI/2,6.6);
      nameRoad('OCEAN ST',9.27,102.9,.165,8);
      nameRoad('S ORCHARD ST',38.39,73.41,.405,7.58);
    }
    function margins(){
      const grass=seasons.palette.ground;
      rect(-60.5,-100,122,100,grass);
      rect(-60.5,0,31.5,48,grass);
      rect(-60.5,48,122,71,grass);
      const trailLink=points=>{path(points,'#917658',1.83);path(points,'#ceba97',1.52);};
      trailLink([[52.4,-100],[52.4,0]]);
      for(const y of creekCrossings)trailLink([[46,y],[61.5,y]]);
      trailLink([[-47.5,44],[-47.5,119]]);
      for(const y of groveCrossings)trailLink([[-60.5,y],[-26.3,y]]);
      // A split-rail trail alongside the county road connects the two
      // residential areas without crossing the arcade village's houses.
      const trail=[[-55,-17],[-52,2],[-45.15,16.21],[-32.78,32.42],[-30.02,46.63],[-23.12,50.19]];
      path(trail,'#a28764',1.58);path(trail,'#c4ac80',1.236);
      for(let i=0;i<115;i++){
        const x=-60+(i*17.43)%30,y=(i*5.049)%47;
        oval(x,y,.43,.232,seasons.palette.garden);
      }
      path([[-28,1],[-33,3],[-38,8],[-42,10],[-47,12.6]],'#b4a784',1);
      path([[23.2,-7],[27,-5.3],[32.4,-6],[35,-11.5],[35,-37.54]],'#c3ab85',.961);
      // The rail corridor bends around the bottom of Old Town at Perry.
      const railLine=[[-59.9,-24.41],[-52,-18],[-34.2,-9.13],[-23,-4.36],[-12,-3.55],[19,-3.55],[29,-6.91],[34,-15]];
      path(railLine,'#7e7668',1.196);
      for(let i=1;i<railLine.length;i++){
        const [x,y]=railLine[i-1],dx=railLine[i][0]-x,dy=railLine[i][1]-y;
        at(x,y,Math.atan2(dy,dx),()=>{
          const l=Math.hypot(dx,dy);
          for(let j=.07;j<l;j+=.459)rect(j,-.441,.103,.882,'#524541');
          for(const j of [-.24,.24])rect(0,j,l,.059,'#ccd4c8');
        });
      }
      const stream=Array.from({length:43},(_,i)=>[58.82+1.36*Math.cos(.32*i),77+i]);
      path(stream,'#9b9d7a',2.47);path(stream,'#26789b',2.05);
      path(stream.map(([x,y])=>[x-1.81,y]),'#cebc9c',.89);
    }
    function parking(x,y,n){
      rect(x,y,5.82,n*2.78,asphalt);
      for(let i=0;i<=n;i++)rect(x+.22,y+i*2.78,5.34,.082,'#b2b6bf');
    }
    function arrowSign(x,y,label,dir){
      title(label,x,y,6.79,gold,.477);
      for(const s of [-1,1])arrow(x+s*3.84,y,dir*Math.PI/2,gold);
    }
    function paving(x,y,w,h){
      rect(x,y,w,h,'#cbbfb0');
      for(let i=1.12;i<w;i+=1.12)rect(x+i,y,.023,h,'#938d88');
      for(let i=1.12;i<h;i+=1.12)rect(x,y+i,w,.023,'#938d88');
    }
    function bed(x,y,count){
      rect(x,y,count*.55,.69,'#ac9076');
      for(let j=0;j<count;j++){
        const cx=x+.275+j*.55;
        oval(cx+.032,y+.388,.25,.223,'#705e4f');
        oval(cx,y+.329,.235,.212,j%2?'#7f9954':'#597447');
        oval(cx-.062,y+.259,.127,.081,j%2?'#a1b269':'#80945a');
      }
    }
    function orchardCorner(y){
      // A concrete band across Orchard, with stop lines on the side street.
      const x=orchard;
      rect(x-2.49,y-1.5,4.98,3,asphalt);
      for(const s of [-1,1]){
        rect(x+2.8*s-.07,y+(s<0?.06:-1.38),.14,1.32,'#efe8d8');
        if(y===-8&&s>0)continue;
        rect(x-2.15,y+2*s-.38,4.3,.76,'#bdb5ad');
        for(const side of [-1,1]){
          const cx=x+side*2.49,cy=y+2*s;
          oval(cx,cy,.88,.49,'#d6c9b9');
          oval(cx+side*.05,cy+s*.23,.61,.24,'#977461');
          for(let j=-1;j<=1;j++){
            const px=cx+side*.05+j*.31,py=cy+s*.23;
            oval(px+.035,py+.04,.158,.166,'#694f40');
            oval(px,py,.156,.16,j?'#61744f':'#809456');
            oval(px-.032,py-.051,.076,.075,j?'#91a967':'#b1bc74');
          }
          rect(cx-side*.674-.119,cy-.29,.238,.58,'#f6bf62');
        }
      }
    }
    function oldTown(){

      g.save();g.translate(0,oldY);
      for(const [,x] of roads)rect(x-3.27,north,6.54,58.41,concrete);
      for(const [,y] of cross)rect(-29,y-2.52,y===-51?67.13:50.76,5.01,concrete);
      paving(-17.96,-32.44,11.08,22.96);
      paving(-3.18,-32.44,4.48,22.96);
      paving(-8.59,-49.36,6.72,13.72);
      paving(-12.84,-54.12,1.68,1.55);
      rect(-17.96,-49.15,11.08,13.42,'#735e64');
      paving(-3.34,-46.64,10.85,10.74);
      rect(-2.92,-20.45,18.28,9.446,'#806f6d');
      for(const s of [-1,1])rect(orchard+s*2.31-.083,-31.55,.166,21.08,'#a56a54');
      g.restore();
      streetscape();
      g.save();g.translate(0,oldY);
      for(const side of [-1,1]){
        for(let i=1;i<cross.length;i++){
          const start=cross[i-1][1]+2.4,end=cross[i][1]-2.4;
          rect(orchard+side*.081-.032,start,.064,end-start,'#eebe53');
        }
      }
      for(const [name,y] of cross){

        for(const x of [orchard,cedar]){
          if(x===orchard){orchardCorner(y);continue;}
          rect(x-1.87,y-1.45,3.734,2.902,asphalt);
          for(const s of [-1,1])for(let j=-3;j<=3;j++){
            if(x!==cedar||s<0||y===-51)rect(x+s*2.71-.407,y+j*.37-.109,.814,.218,'#e6dfccaf');
            if(y!==-8||s<0)rect(x+j*.457-.132,y+2.082*s-.393,.263,.786,'#e6dfccaf');
          }
        }
        title(name,7.71,y,6.6);
      }
      for(const [name,x] of roads)at(x,-42.24,-Math.PI/2,()=>title(name,0,0,7.01,cream,.592));
      at(orchard,-21,-Math.PI/2,()=>title('ORCHARD STREET',0,0,5.84,gold,.494));
      at(cedar,-21,-Math.PI/2,()=>title('CEDAR ST',0,0,6.38));
      // Willow Run follows the eastern edge, with the path on its west bank.
      const bank=Array.from({length:101},(_,i)=>[creek(north+i),north+i]);
      path([...bank,[44,36],[44,north]],'#244c4b');
      path(bank,'#9c9976',3.26);path(bank,'#25648a',2.93);
      path(bank.map(([x,y])=>[x-.687,y]),'#5cb2c3',.162);
      path(bank.map(([x,y])=>[x-2.52,y]),'#c9ae82',1.13);
      for(let i=0;i<82;i++){
        const y=-63.73+(i*17.42)%63.36;
        rect(creek(y)+Math.sin(i*1.63)*1.01,y,.053,.336,'#acf1e38c');
      }
      // This drawing is in Old Town coordinates, translated by oldY.
      rect(34.94,-12,11.28,2,'#98633f');
      for(let j=0;j<24;j++)rect(35.03+j*.464,-11.91,.407,1.82,'#dbac78');
      for(const y of [-12,-10.12])rect(35,y,11.25,.12,'#684331');
      at(37.27,-39,-Math.PI/2,()=>title('WILLOW RUN TRAIL',0,0,8.34));
      rect(23.02,-48.77,11.42,14.453,seasons.palette.garden);
      path([[22.4,-50],[22.78,-37],[24.77,-35.13],[31.17,-35.19],[33.79,-39.15],[35,-46.27],[33.69,-48.98],[22.4,-50]],'#c5b596',.91,true);
      for(let i=0;i<9;i++)rect(23.53,-48.14+i*1.31,9.45,.65,'#a2d47814');
      title('WILLOW RUN PARK',28.76,-40.81,8.392,seasons.winter?'#335374':'#ddff9d',.704);
      path([[21.42,-34],[25.59,-30.25],[28.29,-28.22],[29.35,-24.59],[29.2,-18.26],[26.33,-13.84],[21.19,-13.31]],'#c3ae91',1.84);
      path([[28.6,-28.14],[32,-30.31],[34.79,-27.04],[34.59,-20.85],[30.88,-17.51],[28.79,-16.96]],'#cfb893',.832);
      paving(21.4,-36.82,4.48,3.36);
      bed(21.4,-33.46,6);
      oval(31.99,-24.83,3.486,4.866,'#c48d5d');
      oval(32.67,-21.65,2.97,2.28,'#729e50');
      title('MEADOW PLAYGROUND',31.86,-18.38,7.03,gold,.424);
      for(let i=0;i<8;i++){
        const x=28.364+Math.sin(i*.986)*.542,y=-29.55+i*1.206;
        for(const s of [-1,1])oval(x+s*.134,y,.137,.213,i%2?'#ee7f47':'#ffcf71');
      }
      oval(25.3,-20.1,3.745,4.876,'#c8d8ca');
      if(seasons.winter){
        oval(25.3,-20.1,3.44,4.55,'#285896');
        oval(25.3,-20.1,3.32,4.41,'#d1f4ff');
        oval(25.3,-20.1,3.24,4.31,'#9dd7f1');
        oval(25.3,-20.1,2.96,4.01,'#ffffffa1',.055);
        for(let j=0;j<42;j++){
          const a=tau*j/42,x=25.3+3.395*Math.sin(a),y=-20.1+4.492*Math.cos(a);
          const color=seasons.palette.lights[j%4];
          glow(x,y,.31,color);oval(x,y,.079,.079,color);
        }
        for(let i=0;i<23;i++){
          const a=i*2.41;
          g.beginPath();g.arc(25.3+1.56*Math.cos(a),-20.1+2.34*Math.sin(a),.68+i%3*.23,a,a+1.94);
          g.strokeStyle='#f2ffff92';g.lineWidth=.031;g.stroke();
        }
      }else{
        oval(25.3,-20.1,3.231,4.354,'#559dbd');
        for(const [x,y,r] of pools){
          oval(x,y,r+.162,r+.162,'#94e0d4');
          oval(x,y,r,r,'#2386ae');
          oval(x,y,r*.553,r*.553,'#58c9d7');
        }
      }
      title(seasons.winter?'ICE RINK':'SPLASH PAD',25.32,-15.09,5.303,seasons.winter?'#235075':'#b8fcff');
      g.restore();
      for(const x of [orchard,cedar]){
        rect(x-.812,-5.58,1.622,5.59,'#927f78');
        for(let j=0;j<7;j++)rect(x-.8,-5.43+j*.831,1.6,.049,'#d6b38e');
        for(const j of [-1,-3,-5])arrow(x,j,Math.PI/2,gold);
      }
      arrowSign(7.12,-4.99,'ARCADE VILLAGE',1);
    }
    const pools=[[24.33,-21.16,1.848],[26.23,-18.87,1.571]];
    function water(actors,time){
      for(let n=0;n<2;n++)for(let i=0;i<8;i++){
        const [cx,cy,r]=pools[n],a=tau*i/8,x=cx+.791*r*Math.cos(a),y=cy+.791*r*Math.sin(a)+oldY;
        const h=.912+.679*Math.sin(time*2.24+a)+n*.46;
        actors.push({item:{x,y},draw:()=>{
          const s=getScale();
          g.save();g.translate(...project(x,y,0));g.scale(s,s);
          const dx=-.324*Math.cos(a)+.26*Math.sin(a);
          g.beginPath();g.moveTo(0,0);g.quadraticCurveTo(dx*.5,-h*1.333,dx,-h*.902);
          g.strokeStyle='#aef6ffce';g.lineWidth=.069;g.stroke();
          for(let j=0;j<3;j++){
            const t=(time*1.578+i*.358+j*.333)%1;
            oval(dx*(1+t),-h*(1-t*t),.054,.082,'#efffffde');
          }
          g.restore();
        }});
      }
    }
    function ballpark(){
      const [x,y]=diamonds;
      oval(x,y,11.45,11.45,'#ccc39d');
      for(let k=0;k<4;k++)at(x,y,k*Math.PI/2,()=>{
        const fan=(r,c)=>{
          g.beginPath();g.moveTo(0,-1.42);g.arc(0,-1.42,r,-2.347,-.794);g.closePath();g.fillStyle=c;g.fill();
        };
        fan(9.478,'#bb825f');fan(9.002,seasons.winter?'#a3bdd3':'#27674c');
        for(const [r,w,c] of [[9.42,.137,'#284843'],[9.42,.052,'#efbe60']]){
          g.beginPath();g.arc(0,-1.42,r,-2.347,-.794);g.strokeStyle=c;g.lineWidth=w;g.stroke();
        }
        for(let j=0;j<=22;j++){
          const a=-2.347+j*.07058;
          oval(9.417*Math.cos(a),-1.42+9.417*Math.sin(a),.081,.081,'#213844');
        }
        for(let i=0;i<6;i++){
          g.beginPath();g.arc(0,-1.42,8.541-i*.504,-2.323,-.819);
          g.strokeStyle=seasons.winter?(i%2?'#c4dce4':'#bdd6e4'):(i%2?'#247052':'#2a7955');
          g.lineWidth=.481;g.stroke();
        }
        fan(5.33,'#dd9b72');
        path([[0,-1.443],[2.264,-3.707],[0,-5.972],[-2.264,-3.707]],'#368158');
        path([[0,-1.443],[2.264,-3.707],[0,-5.972],[-2.264,-3.707]],cream,.079,true);
        path([[0,-1.42],[-6.66,-8.08]],'#d5b693',.24);
        oval(0,-3.707,.521,.521,'#da996f');
        path([[-6.407,-7.827],[0,-1.42],[6.407,-7.827]],cream,.068);
        for(const [xx,yy] of [[0,-1.45],[2.264,-3.707],[0,-5.972],[-2.264,-3.707]])
          at(xx,yy,Math.PI/4,()=>rect(-.166,-.166,.332,.332,cream));
        rect(-.237,-3.781,.474,.126,cream);
        for(const s of [-1,1])at(1.916*s,-2.698,s*.786,()=>rect(-.216,-1.095,.432,2.19,'#50758a'));
      });
      title('DAYBREAK FIELDS',x,y+11.68,7.923);
    }
    function track(){
      const x=11.85,y=66.72;
      oval(x,y,6.81,5.09,'#d5cab0');
      oval(x,y,6.43,4.766,'#71934d');
      // The riding surface is the Blender terrain sprite. Parallel bays
      // run along its west side, with a crossing to the timing gate.
      rect(1.22,61.52,4.026,9.51,'#515968');
      for(let i=0;i<7;i++)for(const h of [1.42,4.068])rect(h,62+i*1.162,.978,.069,cream);
      for(let j=0;j<6;j++)rect(2.82+.331*j,69.41,.149,.72,cream);
      title('TAILWIND PUMPTRACK',11.75,71.43,9.34,gold,.497);
    }
    function playground(){
      path([[2.62,75.63],[7,75.7],[10.96,75.2],[16.87,77.64],[20.46,80.19]],'#ded6c2',3.68);
      for(const [x,y,r,c] of [[10.54,75.07,3.56,'#366896'],[7.22,76.66,1.63,'#ab7149'],
         [14.69,76.97,2.45,'#528c75'],[13.99,73.91,1.49,'#8c8c8a']]){
        oval(x,y,r+.207,r+.207,'#ded6c2');oval(x,y,r,r,c);
      }
      for(let i=0;i<6;i++)at(10.54,75.07,i*Math.PI/3,()=>oval(0,2.58,.85,.94,i%2?'#568f79':'#477995'));
      title('DISCOVERY PLAYGROUND',10.68,79.02,7.34,'#cfecff',.438);
      // Sled hill and switchback footpath, then the reading garden.
      const hill=seasons.winter?['#a5bfcf','#afcadb','#bfdbe6','#c8e3ed','#d3e9f3','#ddf0f9','#e6faff']:
        ['#698046','#718b48','#79904d','#7d9851','#89a457','#8fab57','#97ad5f'];
      for(let i=0;i<7;i++)oval(24.73-.2*i,72.91-i*.29,5.72-.4*i,5.47-.435*i,hill[i]);
      const climb=Array.from({length:62},(_,i)=>[24.31+Math.sin(i*.27)*(1.63-i*.011),71.32+i*.151]);
      path(climb,'#c1a77f',.61);path(climb,'#e3bf94',.35);
      title('SLEDDING HILL',25.92,75.08,5.51,gold,.379);
      for(const [x,y] of [[24.42,83.27],[27.24,87.71],[24.11,89.72]]){
        oval(x,y,3.32,2.945,'#b8bda1');oval(x,y,2.944,2.58,'#658e52');
        for(let j=0;j<21;j++){
          const a=j*2.43;
          oval(x+2.19*Math.cos(a),y+1.92*Math.sin(a),.158,.196,['#f3b955','#d98986','#99ad4b'][j%3]);
        }
      }
      title('READING GARDEN',24.68,87.04,6.13,'#cbf7a5',.413);
    }
    function skatePlaza(){
      const border=[[5.72,80.03],[13.18,80.03],[13.18,81.41],[13.76,82.47],[13.42,84.16],
        [13.81,86.08],[13.33,88.14],[13.73,90.42],[6.05,90.42],[6.42,88.53],[5.63,87.18],[6.11,84.12]];
      path(border,'#a17c66');path(border,'#eed9b5',.32,true);
      rect(6.24,80.6,6.85,9.47,'#d3ad91');
      for(const x of [6.4,8.55,10.72,12.91])rect(x,80.65,.027,9.21,'#ae8566');
      for(let j=0;j<6;j++)rect(6.31,80.72+j*1.72,6.92,.027,'#a88166');
      title('SKATE PARK',9.54,80.22,5.55);
      for(const y of [80.22,85.35]){
        rect(14.46,y,5.58,5.12,'#e0b49c');
        rect(14.58,y+.12,5.34,4.88,'#537d8b');
        rect(14.58,y+2.489,5.34,.083,cream);oval(17.21,y+2.51,.626,.626,cream,.064);
        rect(16.14,y+.12,2.108,1.534,'#bd805e');
      }
    }
    function community(){
      g.save();g.translate(0,parkY);
      for(const x of [-19,7,34]){
        rect(x-1.33,38,2.66,12.85,'#c3ae92');
        for(let j=0;j<8;j++)rect(x-1.32,38+j*1.47,2.64,.047,'#512f43');
      }
      // Sunset, E County Line, Ocean and the south bend of Harbor Parkway.
      const paths=[
        [[-19,50],[-19,56.37],[-12,56.67],[1.86,57.69],[3.06,68.89],[3.46,90.46],[-9.97,92.42],[-10,102]],
        [[7,50],[7,57],[4.05,61.1],[4.03,73.59],[6.46,75.68],[15.46,76],[21.56,74.8],[28.43,73.66]],
        [[34,50],[34,60],[30.74,68.09],[26,74.7],[21.33,77.15],[21.68,89.49],[15,93.48]],
        [[-23.11,56.16],[-22.79,78.72],[-10.22,80.12],[1.53,79.46],[6.6,77.18],[5.46,91.48],[-20,91.82]],
        [[1.48,91.65],[14.46,91.25],[21.63,90.74],[29.64,87.89],[31.15,76.53],[26.3,74.72]]
      ];
      for(const pts of paths)path(pts,'#bcab90',1.037);
      // Paved forecourts connect Moonlit and the Community Center to the paths.
      paving(25.68,56.41,8.32,2.86);
      bed(26.02,58.94,4);
      bed(30.56,58.94,5);
      paving(-10,100.23,14.56,1.92);
      bed(-8.16,100.79,6);
      bed(.18,100.79,6);
      title('HARBOR PARK',5.4,59.71,10.31,'#ffe19e',.581);
      for(let j=0;j<32;j++){
        const x=26.92+Math.sin(j*2.126)*3.801,y=65.01+Math.cos(j*3.37)*2.68;
        oval(x,y,.142,.187,j%2?'#e3ae7e':'#7cab51');
      }
      parking(-21.81,93.088,3);
      ballpark();track();
      for(const x of [-18.87,-3.75]){
        const y=x< -10?86.129:85.743,h=x< -10?8.78:6.373;
        if(x> -10)oval(x,y,6.71,5.305,'#2c614a');
        for(let i=0;i<10;i++)rect(x-4.312,y-h/2+h*i/10,8.62,h/10,i%2?'#29714e':'#327b54');
        rect(x-4.312,y-.05,8.62,.1,cream);
        oval(x,y,1.272,1.272,cream,.076);
        g.strokeStyle=cream;g.lineWidth=.071;g.strokeRect(x-4.312,y-h/2,8.62,h);
        for(const s of [-1,1])g.strokeRect(x-2.73,y+s*h/2,5.46,-s*1.585);
      }
      at(-11.68,85,-Math.PI/2,()=>title('CIVIC GREEN',0,0,6.71));
      playground();skatePlaza();
      g.restore();
    }
    function directions(){
      // Lead players out of the existing village without moving any doors.
      for(const x of [orchard,cedar]){
        for(const y of [.38,1.04,1.71])arrow(x,y,-Math.PI/2,gold);
      }
      title('N • ORCHARD ST',orchard-1.056,3.081,4.37,gold,.42);
      title('N • WILLOW RUN',cedar+1.172,2.81,4.44,gold,.417);
      for(const x of [-19,7,34]){
        title('PARK  ↓',x,40.84,3.201,gold,.482);
        arrow(x,47.42,Math.PI/2,gold);
        title('VILLAGE ↑',x,49.35,3.88,gold,.442);
      }
    }
    function visible(x,y,w,h){
      const [cx,cy]=project(x,y),r=(w+h)*getScale()/2;
      return cx+r>=0&&cx-r<=g.canvas.clientWidth&&cy+r*.59>=0&&cy-r*.59<=g.canvas.clientHeight;
    }
    return {paint(){
      margins();
      // Draw access paths first, then the connected street network.
      if(visible(16,83,91,71))community();
      oldTown();
    },directions,water,bareGround(){
      // Leave the ice rink and stream uncovered, including snow on the bridge.
      g.moveTo(25.3+3.44,-20.1+oldY);
      g.ellipse(25.3,-20.1+oldY,3.44,4.55,0,0,tau);
      for(const [from,to] of [[north,-12],[-10,-oldY]]){
        g.moveTo(creek(from)-1.46,from+oldY);
        for(let y=from;y<=to;y++)g.lineTo(creek(y)-1.46,y+oldY);
        for(let y=to;y>=from;y--)g.lineTo(creek(y)+1.46,y+oldY);
        g.closePath();
      }
    }};
  }
  const api={setup,create,district,sizes,streets,oldY,parkY,roadGap};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeHarbor=api;
})(typeof window==='undefined'?globalThis:window);
