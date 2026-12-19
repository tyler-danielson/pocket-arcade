/* The walkable plan, minimap and street scene use the same world coordinates. */
(function(root){
  'use strict';
  const harbor=typeof module==='object'&&module.exports?require('./isometric-harbor.js'):root.ArcadeHarbor;
  const seasonal=typeof module==='object'&&module.exports?require('./isometric-seasons.js'):root.ArcadeSeasons;
  const villageKit=typeof module==='object'&&module.exports?require('./isometric-village.js'):root.ArcadeVillage;
  const trafficKit=typeof module==='object'&&module.exports?require('./isometric-traffic.js'):root.ArcadeTraffic;
  const base='isometric-assets/town/',mint='#7affdf',gold='#ffd184',pink='#ff77a7';
  const pi=Math.PI,roadX=[-7,22],roadY=[7.35,26.35],piers=[-19,7,34];
  const place={id:'street',name:'Maple Street',x:-29,y:.23,w:73,h:47.77,color:mint,obstacles:[]};
  const props=[],shops=[];
  function add(key,x,y,w,h,height){
    const item={key,x,y,w,h,height};
    props.push(item);
    if(w&&h)place.obstacles.push(item);
  }
  // Original village storefronts face south onto Maple Street.
  for(const [key,x] of [['vinyl',-25],['cinema',-17],['books',-9.5],['arcade',0],
    ['pizza',7.46],['home',15],['diner',24],['bakery',31.2],['florist',38.2]])shops.push({key,x,y:0});
  for(const x of [-27.6,-21.3,-12.93,-3.8,4.2,10.6,18.59,27.7,34.7,41.9])add('lantern',x,.59,1.18,1.29,4.5);
  // Ground dimensions and height from art/build_streets.py. Some canopies
  // extend beyond their base. Use their full span for framing and fading.
  const streets={
    coupe:[4.28,2.23,2.13],wagon:[4.6,2.23,2.75],pickup:[4.6,2.23,2.35],
    taxi:[4.28,2.23,2.56],cabrio:[4.28,2.23,2.07],
    scooter:[2.25,1.16,2.19],bike:[2.54,.74,1.63],
    sakura:[1.8,1.8,5.88,5.37],maple:[1.8,1.8,5.88,5.37],linden:[1.8,1.8,5.88,5.37],
    topiary:[.91,.91,2.81,1.94],planter:[2.23,.82,1.01],rosebench:[4.14,.92,1.4],
    picnic:[2.76,2.53,1.73],streetlight:[.72,.72,5.45,2.84],
    hydrant:[.77,.77,1.44],news:[1.05,.84,1.84],mailbox:[.81,.98,2.18],
    binbox:[.97,.97,1.71],streetname:[.48,.48,4.07,2.4],
    poster:[1.25,.8,2.36],records:[1.25,.8,1.74],pizzaoffer:[1.25,.8,1.74],
    fresh:[1.25,.8,1.74],bookcart:[1.7,.74,1.81],rocket:[2.16,.98,1.92],
    dinerpatio:[2.75,1.16,1.84],terrace:[2.75,1.58,4.04,5.75],blooms:[2.2,1.04,1.94],
    mooring:[3.35,.76,1.43],tackle:[1.94,.86,3.03],ducks:[1.99,1.05,.88],
    rushes:[1.33,1.06,1.74],icecream:[2.48,1.41,3.55],ballrack:[1.84,.84,1.66],
    sedan:[2.23,4.28,2.13],surfwagon:[2.23,4.6,2.75]
  };
  const frames={};
  function frame(w,d,z,span=w+d){
    const width=span+.64,height=z+span/Math.sqrt(3)+.64;
    return [width,height,width/2,(height+z)/2];
  }
  for(const [key,size] of Object.entries(streets))frames[key]=frame(...size);
  for(const [key,size] of Object.entries(seasonal.models))frames[key]=frame(...size);
  function furnish(key,x,y){
    const [w,h,height,span=w+h]=streets[key];
    // Pond props are already inside a water obstacle.
    const wet=key==='ducks'||key==='rushes';
    add(key,x,y,wet?0:w,wet?0:h,height);
    props.at(-1).span=span;
  }
  const trees=new Set(['tree','sakura','maple','linden']);
  // Keep the strip from y=1.75 to y=3.25 free along the entire shop row.
  for(const [key,x,y] of [
    ['records',-24.88,.87],['planter',-23.02,.79],['poster',-19.32,.91],['poster',-14.72,.91],
    ['bookcart',-8.6,.91],['topiary',-6.93,.77],['rocket',-2.09,.9],['planter',2.47,.86],
    ['pizzaoffer',5.64,.9],['topiary',9.44,.82],['mailbox',12.59,.91],['topiary',17.49,.82],
    ['dinerpatio',21.52,.89],['topiary',26.38,.84],['fresh',31.15,.92],['planter',32.94,.81],
    ['blooms',39.04,.9],['topiary',40.74,.82],
    ['bike',-27.11,4.08],['news',-22.93,4.02],['rosebench',-18.7,4.11],['binbox',-14.58,4.06],
    ['hydrant',-11.86,4.04],['streetname',-9.07,4.16],['streetlight',-4.99,4.07],
    ['scooter',-1.68,4.08],['hydrant',5.46,4.09],['bike',17.05,4.08],
    ['streetname',20.95,4.06],['news',23.93,4.05],['rosebench',27.78,4.1],
    ['binbox',32.68,4.08],['streetlight',35.41,4.08],['scooter',38.95,4.02],['hydrant',42.51,4.1]
  ])furnish(key,x,y);
  // Leave the crossings and the middle of each road unoccupied.
  const parking=[
    ['wagon',-25.42,5.97],['taxi',-15.68,5.97],
    ['pickup',30.29,5.97],['cabrio',40.72,8.73],['sedan',-8.38,16.75],['surfwagon',23.38,17.06],
    ['van',-25.62,24.97],['cabrio',1.7,24.97],
    ['taxi',14.65,24.97],['pickup',40.55,27.73]
  ];
  for(const [key,x,y] of parking){
    if(key==='van')add(key,x,y,4.4,2.1,2.5);
    else furnish(key,x,y);
  }
  // Different planting and seating for the park, square, market and seafront.
  const rows=[['linden','sakura','maple',null,'tree','maple'],
    ['sakura','tree','linden','sakura','maple','linden'],
    ['tree','maple','sakura',null,'linden','tree']];
  for(const [i,x] of [-27.6,-11.2,-2.6,17.5,26.2,42.5].entries()){
    for(const [j,y] of [11.4,22.1,30.5].entries()){
      const key=rows[j][i];
      if(!key)continue; // Keep the Boardwalk marquee and Maple crossing visible.
      if(key==='tree')add(key,x,y,1.94,1.94,5.2);
      else furnish(key,x,y);
    }
  }
  for(const [x,y] of [[-24,11.5],[-2,18],[13,11.5],[-12,33],[12,36.8],[27,36.7],[41.7,36.7]])
    add('bench',x,y,2.45,.86,1.3);
  for(const [key,x,y] of [
    ['streetlight',-21.57,11.27],['streetlight',-17.12,21.67],['streetlight',-11.17,16.18],
    ['rosebench',-14.43,21.93],['picnic',-23.67,21.9],['binbox',-25.71,21.49],
    ['ducks',-22.49,15.06],['ducks',-15.36,18.48],['rushes',-24.27,18.86],['rushes',-13.95,13.74],
    ['streetlight',3.71,11.22],['streetlight',16.19,16.76],['streetlight',3.81,22.34],
    ['rosebench',12.32,22.24],['planter',.97,22.21],['planter',.78,11.06],
    ['planter',17.39,19.61],['linden',15.55,11.4],['binbox',17.3,11.46],['news',-2.66,14.9],
    ['planter',30.44,22.13],['bike',28.78,10.96],['binbox',41.37,16.08],
    ['streetlight',35.54,22.06],['picnic',38.85,21.58],
    ['terrace',-23.49,35.53],['streetlight',-14.49,35.3],['planter',-16.27,32.18],
    ['mooring',-15.38,38.42],['mooring',-25.82,38.43],['tackle',-21.82,38.42],
    ['streetlight',-3.22,36.57],['icecream',-1,34.8],['binbox',1.67,35.27],
    ['mooring',1.48,38.38],['mooring',15.55,38.36],['streetlight',10.52,30.5],
    ['bike',23.21,35.46],['streetlight',27.09,32.24],['ballrack',27.06,33.63],
    ['mooring',28.96,38.4],['mooring',39.14,38.4],['streetlight',42.67,34.2]
  ])furnish(key,x,y);
  // Pond with a timber footbridge running north to south.
  for(const x of [-22.75,-15.25])place.obstacles.push({x,y:16.5,w:4.5,h:7});
  add('clock',1,14,3.45,3.45,9.5);
  add('fountain',8,17,4.22,4.22,3);
  for(const [i,x] of [28.8,33.8,38.8].entries()){
    add(i===1?'soda':'fruit',x,13.25,3.55,1.87,3.1);
    add(i===1?'fruit':'soda',x,18.5,3.55,1.87,3.1);
  }
  for(const x of [26,41.7])for(const y of [13,18.5])add('lantern',x,y,.66,.66,4.5);
  add('beacon',-20,33.6,3.8,3.8,9.4);
  add('wheel',7,33.5,6.5,3.1,9.7);
  add('soda',.51,31.19,3.55,1.87,3.1);
  add('hoops',34.5,30.35,2.8,.96,3.2);
  for(const [key,x] of [['cafe',-26],['bikes',22]]){
    // The sprite is anchored at the front. The footprint extends backwards.
    add(key,x,32.5,6.35,4,6.5);
    props.at(-1).front=34.5;
  }
  for(const x of [-26,-12.4,-.2,15.2,26.7,41.6])add('boat',x,43.5,0,0,5.2);
  let shore=place.x;
  for(const x of [...piers,place.x+place.w+2]){
    const w=x-2-shore;
    place.obstacles.push({x:shore+w/2,y:43.5,w,h:9});
    shore=x+2;
  }
  for(const x of piers)for(const side of [-1,1])for(const y of [39.35,46.9])add('lantern',x+side*1.76,y,.57,.57,4.5);

  // Storefront offsets follow the local front steps in art/build_town.py.
  const venues={};
  // Ground width, depth and height after rotating the wall pieces. Match
  // art/build_town_furniture.py and retain the original framing for the older set.
  const displays={
    guitar:[1.08,2.46,3.36],listen:[2.65,1.4,2.66],speakers:[1.9,1.1,1.95],
    popcorn:[1.49,2.4,3.05],projector:[2.33,1.1,3.24],velvet:[2.74,0.54,1.5],
    ladder:[1.46,2.83,3.55],reading:[3.24,1.62,3.08],letters:[2.42,1.32,2.43],
    takeout:[1.41,2.57,2.18],booth:[2.85,1.77,2.03],gumballs:[1.41,1.41,2.73],
    jukebox:[1.6,1.9,3.34],pancakes:[2.85,1.77,2.05],shakes:[2.23,1.3,2.61],
    pastry:[1.53,2.69,2.36],baguettes:[2.06,1.07,2.7],mixer:[2.55,1.33,2.74],
    cart:[1.54,2.7,3.19],watering:[2.22,1.02,1.53],potting:[2.48,1.23,2.69],
    roaster:[1.17,2.44,2.94],loveseat:[2.65,1.48,1.99],cafecrate:[2.3,1.16,2.04],
    repair:[1.34,2.54,3.3],tires:[2.46,1.11,2.13],helmets:[2.73,1.08,3.02],
    longcase:[1.38,1.45,4.26],orrery:[2.36,2.05,2.84],horology:[2.66,1.26,2.83],
    wheel:[1.07,2.28,2.92],telescope:[2.74,1.59,3.06],lifejackets:[2.54,1.22,1.93]
  };
  for(const [key,size] of Object.entries(displays))frames[key]=frame(...size);
  const furnishings={seats:[2.54,1.25],bistro:[2.68,1.75],binrack:[2.34,1.19],
    bookstack:[2.42,1.28],garden:[1.97,1.03],roadster:[3.14,.93],chest:[2.07,1.15],...displays};
  function venue(id,name,game,action,color,items){
    const facade=shops.find(o=>o.key===id)||props.find(o=>o.key===id);
    const offset=['vinyl','books','bakery','florist','bikes','cafe'].includes(id)?-1.357:0;
    const front=facade.front??facade.y+((facade.h||0)/2);
    const step={x:facade.x+offset,y:front};
    const obstacles=[{x:0,y:-6.925,w:10,h:2.15}];
    for(const [key,x,y] of items){
      const [w,h,height]=furnishings[key];
      obstacles.push({key,x,y,w,h,height,frame:frames[key]});
    }
    venues[id]={id,name,game,action,color,step,x:-5,y:-8,w:10,h:8,obstacles};
  }
  venue('vinyl','Side A Records','Beat lab','Mix a beat',pink,[
    ['guitar',-4.14,-4.13],['listen',-3.28,-1.14],['binrack',3.56,-4.92],['binrack',3.56,-2.93],['speakers',3.54,-0.92]]);
  venue('cinema','Rialto Cinema','Orbit','Choose the ending',gold,[
    ['popcorn',-4.03,-4.32],['projector',-3.41,-1.47],['seats',3.52,-4.99],['seats',3.37,-2.88],['velvet',3.37,-1.16]]);
  venue('books','Night Owl Books','Lost letters','Solve a word puzzle','#ffc887',[
    ['ladder',-4.08,-4.18],['reading',-3.33,-1.26],['bookstack',3.59,-4.95],['letters',3.4,-1.34]]);
  venue('pizza','Moon Pizza','Pizza rush','Make an order','#ff967d',[
    ['takeout',-4.04,-4.23],['gumballs',-3.72,-1.22],['bistro',3.52,-4.77],['booth',3.39,-1.39]]);
  venue('diner','Star Diner','Short stack','Catch the order',mint,[
    ['jukebox',-3.91,-4.37],['shakes',-3.51,-1.37],['bistro',3.52,-4.77],['pancakes',3.38,-1.36]]);
  venue('bakery','Sugar & Sun','Oven timer','Bake a batch',pink,[
    ['pastry',-4.03,-4.18],['baguettes',-3.53,-1.19],['bistro',3.52,-4.77],['mixer',3.53,-1.04]]);
  venue('florist','Bloom','Petal patterns','Repeat the bouquet','#95ffb9',[
    ['cart',-4.02,-4.18],['watering',-3.45,-1.23],['garden',3.49,-4.77],['garden',3.49,-3.08],['potting',3.51,-1.01]]);
  venue('cafe','Harbor Coffee','Perfect pour','Pour a latte',gold,[
    ['roaster',-4.12,-4.12],['loveseat',-3.33,-1.35],['bistro',3.52,-4.77],['cafecrate',3.4,-1.19]]);
  venue('bikes','Coast Cycles','Seaside sprint','Race the coast','#68eafe',[
    ['repair',-4.06,-4.24],['tires',-3.34,-1.22],['roadster',3.36,-5.08],['helmets',3.53,-0.85]]);
  venue('clock','Clock Tower','Time keeper','Set the clock',gold,[
    ['longcase',-3.92,-4.6],['horology',-3.28,-1.37],['chest',3.71,-4.84],['orrery',3.49,-1.59]]);
  venue('beacon','Lookout Light','Safe passage','Guide the boats','#a5e0ff',[
    ['wheel',-4.16,-4.25],['telescope',-3.32,-1.32],['chest',3.71,-4.84],['lifejackets',3.44,-1.28]]);

  const sights=[
    ['Rialto Cinema',-17,2],['Side A Records',-25,2],['Moon Pizza',7.5,2.2],['Star Diner',24,2.5],
    ['Bloom',38,2],['Willow Bridge',-19,16.5],['Clock Tower',1,17],['Fountain Square',8,20.6],
    ['Lantern Market',34,16],['Lookout Light',-19.9,36.7],['Sky Wheel',7,36.8],
    ['Beach Court',34.5,34.6],['Fishing Pier',-19,46],['Sunset Pier',7,46],['East Pier',34,46]
  ].map(([name,x,y])=>({name,x,y}));
  function district({x,y}){
    const block=village.at(x,y);
    if(block)return block.name;
    if(x>=44&&y>=0&&y<48)return 'East Market';
    const outer=harbor.district(x,y);
    if(outer)return outer;
    if(y<9.95)return x<-7?'Cinema Row':x>22?'East End':'Maple Street';
    if(y<28.95)return x<-7?'Willow Park':x>22?'Lantern Market':'Clock Square';
    if(y>=39)return x<-7?'Fishing Pier':x>22?'East Pier':'Sunset Pier';
    return x<-7?'Lighthouse Point':x>22?'Beach Court':'The Boardwalk';
  }
  // Draw only the large color blocks on the overhead map.
  function blocks(fill){
    fill(-29,0,73,39,'#555c7c');
    for(const x of roadX)fill(x-2.6,4.75,5.2,32,'#252b48');
    for(const y of roadY)fill(-29,y-2.6,73,5.2,'#252b48');
    fill(-28.7,10.25,18.8,13.2,'#245551');
    fill(-25,13,12,7,'#206f90');
    fill(-20.5,12.65,3,7.7,'#ad664c');
    fill(-4,10.35,23,13,'#77617a');
    fill(25,10.35,18.65,13,'#71495f');
    fill(-29,29,19.4,10,'#366062');
    fill(-4.4,29,23.8,10,'#945547');
    fill(24.6,29,19.4,10,'#27586a');
    fill(-29,37.75,73,1.25,'#995a47');
    for(const x of piers)fill(x-2,39,4,9,'#995a47');
  }
  const buildings=[...shops,...props.filter(o=>venues[o.key])];
  const widths={cinema:7.8,diner:7.29,home:6.6,pizza:6.5,arcade:7.25};
  const destinations=buildings.map(({key:id,x,y,w,h,front})=>{
    const v=venues[id],description=v?v.action+' in '+v.game+'.':id==='home'?'Find a console and browse games in the three-storey house.':'Explore the themed rooms, browse cabinets or visit the prize counter.';
    return {id,name:v?.name||(id==='home'?'Game Console House':'Pocket Arcade'),description,
      color:v?.color||(id==='home'?gold:mint),x,y:front?y:(h?y:-2),w:w||widths[id]||6.34,h:h||4,
      point:v?.step||{x,y:0},area:id,goal:{x:0,y:id==='arcade'?0:-3.33}};
  });
  for(const [id,name,description,w,h,x,y] of [
    ['bridge','Willow Bridge','Cross the pond on the footbridge in Willow Park.',3,7.7,-19,16.5],
    ['fountain','Fountain Square','Visit the fountain in the heart of Clock Square.',4.22,4.22,8,17],
    ['market','Lantern Market','Browse the fruit and soda stalls in the open-air market.',14,7.4,33.8,15.875],
    ['wheel','Sky Wheel','Watch the lights on the waterfront Ferris wheel.',6.5,3.1,7,33.5],
    ['court','Beach Court','Visit the basketball court beside the boardwalk.',8,7.5,34.5,33.65],
    ...piers.map((x,i)=>[['fishing','sunset','eastpier'][i],['Fishing Pier','Sunset Pier','East Pier'][i],'Walk to the end of the pier for a view across the water.',4,9,x,43.5])
  ]){
    const {x:gx,y:gy}=sights.find(s=>s.name===name);
    destinations.push({id,name,description,w,h,x,y,color:gold,point:{x:gx,y:gy},area:'street',goal:{x:gx,y:gy}});
  }
  const townBlocks=[];
  blocks((x,y,w,h,color)=>townBlocks.push({x,y,w,h,color,id:color==='#252b48'?'road':'block'}));
  harbor.setup({place,add,furnish,props,frames,frame,destinations,blocks:townBlocks});
  const busRoads=[
    ...harbor.streets.map(([,width,points])=>points),
    ...roadX.map(x=>[[x,roadY[0]],[x,36.75]]),
    ...roadY.map(y=>[[-29,y],[61.5,y]])
  ];
  const village=villageKit.create({...streets,...harbor.sizes,
    soda:[3.55,1.87,3.1],fruit:[3.55,1.87,3.1],lantern:[.66,.66,4.5],fountain:[4.22,4.22,3]},busRoads);
  place.obstacles.push(...villageKit.stops);
  for(const [key,x,y] of [['streetlight',56,4],['sakura',46.6,12.1],['picnic',49,16],
    ['linden',46.6,20.3],['rosebench',57,12.4],['maple',59,18],['streetlight',50,22.8],
    ['linden',49,33.4],['terrace',55,34],['sakura',59,38],['picnic',49,40],['maple',53,45]])furnish(key,x,y);
  // Storefronts share the original Blender facade and the same live game
  // floors. Only the street footprint, doorway and district sign are local.
  const branches=[
    ['arcade-gold','Gold',13.04,-56.58+harbor.oldY,.94,'#8ee7ff','On Gold, east of Sunup Kitchen'],
    ['arcade-orchard','Orchard',3.66,-24.37+harbor.oldY,.95,'#ffc177','Across Orchard from Bayou'],
    ['arcade-boardwalk','Boardwalk',14.53,31.88,.82,'#ff9ed4','Between the Sky Wheel and Coast Cycles'],
    ['arcade-sunset','Sunset',2.39,50.6+harbor.parkY,.94,'#9bffb0','North of the ballfields on Sunset Avenue'],
    ['arcade-ocean','Ocean',9.74,97+harbor.parkY,.8,'#c3afff','By the skate park and Community Center']
  ].map(([id,label,x,y,scale,color,where])=>{
    const w=8.4*scale,h=4.6*scale,point={x,y:y+h/2};
    const site={id,name:label+' Arcade',label,scale,x,y,w,h,color,point,area:'arcade',goal:{x:0,y:0},
      description:where+'. Browse the full Pocket Arcade collection. Exit here when you’re done.'};
    place.obstacles.push({key:id,x,y,w,h});
    destinations.push(site);
    return site;
  });
  // These storefronts share their public IDs with the existing kiosk pins.
  // The second elevation on the west side of Orchard faces east.
  const dining=[
    ['sunup','Deli stack','Build a sandwich','#8aefdb','cupcakes','sandwiches','sunupTable','seats'],
    ['solana','Tapas pairs','Match the tapas','#ffcf85','terraceVines','paella','tapas','garden'],
    ['copperpot','Market basket','Harvest the order','#aff288','harvest','farmTable','herbs','garden'],
    ['bayou','Creole keys','Play a piano riff','#ffb287','jazz','brunch','beignets','seats'],
    ['bluefin','Ramen rush','Top the ramen','#ffad94','cottonwood','noodles','tacos','garden'],
    ['millhouse','Apple press','Press cider','#ffce79','casks','barrelTable','press','chest'],
    ['moonlit','Roast master','Roast the beans','#98ebdd','coffeeBags','filterBar','laptop','seats'],
    ['ecc','Climb Harbor','Scale the wall','#70dffe','flume','pinnacle','spin','seats']
  ];
  const heights={cottonwood:4.9,pinnacle:4.51,flume:4.21,terraceVines:3.89,casks:3.48,coffeeBags:3.55,jazz:3.64,harvest:3.38,press:3.32};
  for(const [id,game,action,color,a,b,c,extra] of dining){
    const site=destinations.find(d=>d.id===id);
    const alongX=!['copperpot','bayou','bluefin','millhouse'].includes(id);
    const step={x:site.x+(alongX?0:site.w/2),y:site.y+(alongX?site.h/2:0)};
    const obstacles=[{x:0,y:-6.925,w:10,h:2.15}];
    for(const [key,x,y] of [[a,-3.425,-4.39],[b,3.425,-4.39],[c,3.425,-1.447],[extra,-3.42,-1.38]]){
      if(key===extra){
        const [w,h]=furnishings[key];
        obstacles.push({key,x,y,w,h});
      }else{
        const w=2.8,h=2.32,height=heights[key]||2.72;
        obstacles.push({key,x,y,w,h,height,frame:frame(w,h,height)});
      }
    }
    venues[id]={id,name:site.name,game,action,color,step,alongX,harbor:true,x:-5,y:-8,w:10,h:8,obstacles};
    const facade=props.find(p=>p.key===(id==='ecc'?'center':id));
    facade.venueId=id;
    Object.assign(site,{area:id,goal:{x:0,y:-3.33},point:step,color,
      description:site.description+' '+action+' in '+game+'.'});
  }
  // A wide facade spans several depth values. Keep a walker on the correct
  // side of it even at corners where sorting by x+y alone flips the order.
  const exteriors=props.filter(p=>p.harbor&&p.venueId);
  function inFront(p,b){
    return p.x>=b.x+b.w/2||p.y>=b.y+b.h/2;
  }
  function streetDepth(p){
    let depth=p.x+p.y;
    for(const b of exteriors){
      if(Math.abs((p.x-b.x)-(p.y-b.y))>(b.w+b.h)/2+.25)continue;
      const center=b.x+b.y;
      depth=inFront(p,b)?Math.max(depth,center+.01):Math.min(depth,center-.01);
    }
    return depth;
  }
  // A walking route samples many short segments. Limit those checks to
  // obstacles in the current four-unit cell, including a half-unit margin.
  const cells=new Map();
  for(const o of place.obstacles){
    for(let i=Math.floor((o.x-o.w/2-.5)/4);i<=(o.x+o.w/2+.5)/4;i++){
      for(let j=Math.floor((o.y-o.h/2-.5)/4);j<=(o.y+o.h/2+.5)/4;j++){
        const key=i+64*j;
        if(!cells.has(key))cells.set(key,[]);
        cells.get(key).push(o);
      }
    }
  }
  const empty=[];
  place.near=(x,y,r)=>{
    const block=village.at(x,y);
    if(block)return block.obstacles;
    return r>.5?place.obstacles:cells.get(Math.floor(x/4)+64*Math.floor(y/4))||empty;
  };
  const byId=new Map(destinations.map(o=>[o.id,o]));
  const plan={blocks:townBlocks,locations:destinations.map(d=>({
    id:d.id,name:d.name,description:d.description,color:d.color,x:d.x-d.w/2,y:d.y-d.h/2,w:d.w,h:d.h,
    entry:d.point,district:district(d.point)
  }))};
  function sidewalk(x,y,pad=0){
    // Repeated substeps along a grid boundary can drift to the next
    // block by a few floating point bits. Match the grid used to plan it.
    const block=village.at(Math.round(x*1e8)/1e8,Math.round(y*1e8)/1e8);
    if(block)return x-block.x>=5.14+pad&&y-block.y<13.77-pad&&y-block.y>.17+pad;
    if(x>=-29-pad&&x<=44+pad&&y>=4.6-pad&&y<=36.9+pad){
      if((y<34.5+pad&&roadX.some(u=>Math.abs(x-u)<2.76+pad))||roadY.some(v=>Math.abs(y-v)<2.76+pad))return false;
    }
    return harbor.roadGap(x,y,.14+pad)>.14+pad;
  }
  function create({g,world,day,project,getScale,images,request,plane,rect,text,glow,arrow,doors}){
    let time=0;
    const seasons=seasonal.create({g,world,day,project,getScale,plane,glow});
    const outside=harbor.create({g,rect,text,glow,arrow,project,getScale,seasons});
    const expansion=villageKit.renderer({g,world,project,getScale,plane,rect,text,glow,seasons,village});
    const traffic=trafficKit.create({g,world,day,sidewalk,project,getScale,images,request,village,tools:seasons.tools});
    seasons.tools.streets=traffic.streets;
    const visited=new Set();
    function discover(){
      if(world.area!=='street')return;
      const p=world.player;
      const spot=sights.find(o=>!visited.has(o)&&Math.hypot(p.x-o.x,p.y-o.y)<1.04);
      if(spot){
        visited.add(spot);
        return visited.size===sights.length?'Town tour complete! All '+sights.length+' stars found.':spot.name+'   ★   '+visited.size+' / '+sights.length;
      }
    }
    function sprite(key,x,y,z=0,scale=1){
      if(world.area==='street'){
        if(key==='topiary'&&seasons.winter)scale*=.54;
        if(key==='cherries'&&seasons.winter)scale*=.85;
        // Preserve the front window and Game of the Day poster.
        if(key==='planter'&&x===2.47&&y<1){scale*=.61;y+=.38;}
        key=seasons.model(key,x,y);
      }
      const [w,h,ox,oy]=root.TOWN_SPRITES[key]||frames[key],s=getScale()*scale,p=project(x,y,z);
      const left=p[0]-ox*s,top=p[1]-oy*s;
      if(left>g.canvas.clientWidth||left+w*s<0||top>g.canvas.clientHeight||top+h*s<0)return;
      const src=base+key+'.webp',image=images.get(src);
      if(image){
        g.drawImage(image,left,top,w*s,h*s);
        day?.sprite(image,key,x,y,left,top,w*s,h*s,scale);
        if(world.area==='street')seasons.decorate(key,x,y,scale,sprite);
      }
      else request(src);
    }
    function circle(x,y,r,color,width){
      g.beginPath();g.arc(x,y,r,0,2*pi);
      if(width){g.strokeStyle=color;g.lineWidth=width;g.stroke();}
      else{g.fillStyle=color;g.fill();}
    }
    function line(x,y,u,v,color,width){
      g.strokeStyle=color;g.lineWidth=width;g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.stroke();
    }
    function map(m,ox,oy,s){
      m.save();m.translate(ox,oy);m.scale(s,s);
      m.fillStyle='#14385b';m.fillRect(-29,0,73,48);
      for(const b of townBlocks){m.fillStyle=b.color;m.fillRect(b.x,b.y,b.w,b.h);}
      for(const [,w,points] of harbor.streets){
        m.beginPath();for(const [x,y] of points)m.lineTo(x,y);
        m.lineWidth=w;m.strokeStyle='#252b48';m.stroke();
      }
      for(const d of plan.locations){
        if(d.entry.y>=0&&d.entry.y<48)continue;
        m.fillStyle=d.color;m.fillRect(d.x,d.y,d.w,d.h);
      }
      for(const o of props){
        if(!o.w||Math.min(o.w,o.h)<1.2)continue;
        m.fillStyle=trees.has(o.key)?'#60b293':'#372e50';
        m.fillRect(o.x-o.w/2,o.y-o.h/2,o.w,o.h);
      }
      for(const o of sights)if(!visited.has(o)){
        m.fillStyle=gold;m.beginPath();m.arc(o.x,o.y,.8,0,2*pi);m.fill();
      }
      const p=world.player;
      village.around(p.x,p.y,66,55,b=>{
        m.fillStyle='#516384';m.fillRect(b.x,b.y,villageKit.W,villageKit.H);
        m.fillStyle='#243047';m.fillRect(b.x,b.y,5,villageKit.H);m.fillRect(b.x,b.y+13.95,villageKit.W,4.3);
        for(const o of b.props)if(o.w>1.8){m.fillStyle=b.color;m.fillRect(o.x-o.w/2,o.y-o.h/2,o.w,o.h);}
        if(b.bus){m.fillStyle=gold;m.fillRect(b.bus.x-1,b.bus.y-1,2,2);}
      });
      for(const s of villageKit.stops){m.fillStyle=gold;m.fillRect(s.x-1,s.y-1,2,2);}
      m.restore();
    }
    function road(length,y,junctions){
      for(const sign of [-1,1]){
        rect(0,y+sign*2.59-.055,length,.11,'#a498a3');
        rect(0,y+sign*2.35,length,.045,'#f8d5a295');
      }
      for(let x=.5;x<length-.8;x+=2.4){
        if(junctions.some(v=>Math.abs(x+.59-v)<3.28))continue;
        rect(x,y-.044,1.18,.088,'#ffc871ab');
      }
      for(const v of junctions){
        rect(v-2.71,y-2.7,5.42,5.4,'#252b48');
        for(const sign of [-1,1])for(let i=-4;i<=4;i++){
          if(v+sign*3.29<0)continue; // no zebra stripes up onto the storefront sidewalk
          rect(v+sign*3.29-.56,y+i*.523-.14,1.12,.28,'#e5d9d6ac');
        }
      }
    }
    function planks(x,y,w,h){
      for(let j=0;j<h-.01;j+=.365){
        rect(x,y+j,w,Math.min(.34,h-j),['#a26154','#95534b','#97574c'][Math.round(j/.365)%3]);
        for(let i=x+(j*3.1%2.4);i<x+w;i+=2.4)rect(i,y+j,.028,.34,'#502f41');
      }
      for(const xx of [x,x+w-.08])rect(xx,y,.08,h,'#e39469');
    }
    function curbDetails(){
      // Paint each bay in its road's local coordinates. The end ticks stay
      // inside the lane, leaving the dashed center line uninterrupted.
      for(const [key,x,y] of parking){
        const vertical=key==='sedan'||key==='surfwagon';
        g.save();g.translate(x,y);
        if(vertical)g.transform(0,1,1,0,0,0);
        const axis=vertical?x:y;
        const side=Math.sign(axis-(vertical?roadX:roadY).find(v=>Math.abs(v-axis)<2));
        for(const end of [-1,1]){
          rect(end*2.62-.035,-1.123,.07,2.246,'#dfdec488');
          rect(end*2.31-.31,-side*1.123-.034,.62,.068,'#dfdec488');
        }
        rect(-2.13,-.94,4.26,1.966,'#080d2399');
        g.restore();
      }
      for(const y of roadY){
        for(const x of [-20.79,-.72,17.26,27.41,37.97]){
          rect(x-.49,y-2.44,.98,.41,'#525471');
          for(let i=-3;i<=3;i++)rect(x+.126*i-.04,y-2.4,.08,.325,'#141a31');
        }
        for(const x of [-12.18,3.97,32.68]){
          circle(x,y+.49,.388,'#171e35');
          circle(x,y+.49,.311,'#55516a',.049);
          for(let i=-1;i<=1;i++)rect(x-.176,y+.468+.112*i,.352,.041,'#55516a');
        }
      }
      // Curb stones and red no-parking paint beside the hydrants.
      for(let i=-29;i<44;i+=1.25)rect(i,4.524,Math.min(1.217,44-i),.15,'#a096ab');
      for(const o of props)if(o.key==='hydrant')rect(o.x-1.09,4.525,2.18,.157,'#db6166');
    }
    function pavement(){
      const sea=g.createLinearGradient(0,37,0,54);
      sea.addColorStop(0,'#296597');sea.addColorStop(.44,'#174978');sea.addColorStop(1,'#101c3a');
      rect(-29,35,73,13,sea);
      blocks((x,y,w,h,c)=>rect(x,y,w,h,['#245551','#366062'].includes(c)?seasons.palette.ground:c));
      for(let i=0;i<284;i++){
        const x=-29+i*29.11%72,y=39+i*6.385%9;
        rect(x,y,.24+i%5*.174,.038+i%3*.011,i%3?'#68c7ef50':'#98e9ffab');
      }
      rect(-29,0,73,4.73,'#676589');
      for(let i=-29;i<44;i+=1.25)rect(i,0,.018,4.7,'#302b554d');
      for(let j=0;j<4.73;j+=1.2)rect(-29,j,73,.018,'#302b554d');
      outside.paint();
      g.save();g.translate(-29,0);
      for(const y of roadY)road(73,y,roadX.map(x=>x+29));
      g.restore();
      g.save();g.translate(0,4.75);g.transform(0,1,1,0,0,0);
      for(const x of roadX)road(32,x,roadY.map(y=>y-4.75));
      g.restore();
      curbDetails();
      // Pond, stepping stones and reflections.
      rect(-20.5,10.25,3,13.2,'#b18372');
      rect(-25.15,12.85,12.3,7.3,'#83aea0');rect(-25,13,12,7,'#156484');
      for(let i=0;i<58;i++)rect(-25+i*1.319%11.47,13+i*2.394%6.9,.45,.062,'#76dff880');
      for(const x of [-23,-14.5])for(let j=0;j<6;j++){
        const a=x+Math.sin(j*7.43),b=14+.88*j;
        circle(a,b,.31,'#429b81');if(j%2)circle(a,b,.11,'#ffadc4');
      }
      planks(-20.5,12.7,3,7.6);
      for(let i=0;i<43;i++)for(const side of [-1,1]){
        const x=-19+side*(1.9+i*.799%7.46),y=i%2?10.62+i*.284%1.95:20.69+i*.217%2.36;
        circle(x,y,.103,seasons.winter?'#e6f6ff':i%3?pink:gold);
        circle(x+.14,y+.12,.082,seasons.winter?'#d8ecf8':'#71b991');
      }
      for(let i=0;i<23;i++)rect(-4+i,10.35,.019,13,'#402d4945');
      for(let i=0;i<14;i++)rect(-4,10.35+i,23,.019,'#402d4945');
      for(const r of [5,4.75,3.4,3])circle(8,17,r,'#edaa8180',.073);
      for(let i=0;i<16;i++){
        const a=i*pi/8;
        arrow(8+4.12*Math.cos(a),17+4.12*Math.sin(a),a+pi/2,'#ffd49191');
      }
      glow(8,17,4.18,'#38d6ff');
      for(const x of [26,31.3,36.3,41.7])rect(x,10.35,.072,13,'#ffb47686');
      for(const y of [11.1,16.55,22.75])rect(25,y,18.65,.072,'#ffb47686');
      for(let j=0;j<11;j++)circle(-20,33.6,j*.41,'#d7a26c88',.045);
      planks(-4.4,29,23.8,8.75);planks(-29,37.75,73,1.25);
      for(const x of piers){
        planks(x-2,39,4,9);
        for(const end of [-1,1])for(let i=0;i<9;i++){
          rect(x+end*2.35-.5,39.5+i,.91,.106,'#ffb4727d');
        }
      }
      rect(28.3,30.1,12.4,7.3,'#f9cca4');rect(28.4,30.2,12.2,7.1,'#32787e');
      rect(32.64,30.2,3.72,3.8,'#efb58c');rect(32.75,30.2,3.5,3.69,'#b55656');
      circle(34.5,33.92,1.34,'#f9cca4',.09);
    }
    function markings(){
      for(const {x} of shops)glow(x,.7,3.6,'#ff9661');
      for(const {x,destination,alongX=true,key} of world.doors){
        if(key&&destination==='arcade')continue; // Draw branch mats over the boardwalk planks below.
        const venue=venues[destination];
        if(venue){
          const y=venue.step.y;
          if(!alongX){
            glow(x+.68,y,1.25,venue.color);
            rect(x+.62,y-.93,.82,1.86,'#14152cbb');
            for(const v of [-.41,.41])arrow(x+1.022,y+v,pi,venue.color);
            continue;
          }
          glow(x,y+.68,1.25,venue.color);
          rect(x-.93,y+.62,1.86,.82,'#14152cbb');
          for(const v of [-.41,.41])arrow(x+v,y+1.022,-pi/2,venue.color);
          continue;
        }
        const home=destination==='home',color=home?gold:mint;
        glow(x,.5,2.7,color);
        rect(x-1.35,.88,2.7,1.95,'#171b3baf');
        for(const y of [1.26,1.71])arrow(x,y,-pi/2,color);
        text(home?'HOME':'ARCADE',x,2.38,.42,2.4,color);
      }
      if(seasons.covered){
        for(const x of [3.2,7.5,11.8])rect(x-1.13,3.62,2.27,.62,'#293858bb');
        rect(6,5.24,2.79,.62,'#293858bb');
      }
      for(const x of [3.2,7.5,11.8]){
        arrow(x+.74,3.93,0,gold);text('HOME',x-.32,3.93,.35,1.5,'#fff1cf');
      }
      arrow(6.5,5.55,pi,mint);text('ARCADE',7.8,5.55,.36,1.75,mint);
      for(const [x,label] of [[-19,'WILLOW PARK'],[7.5,'CLOCK SQUARE'],[34,'LANTERN MARKET']]){
        for(const [y,title] of [[9.18,label],[28.1,x<0?'LIGHTHOUSE':x===34?'BEACH COURT':'BOARDWALK']]){
          if(seasons.covered)rect(x-3.64,y-.4,7.28,.8,'#293858bb');
          text(title,x,y,.54,5.3,'#b5c6e1');
          for(const side of [-1,1])arrow(x+side*3.15,y,pi/2,'#b5c6e1');
        }
      }
      outside.directions();
      for(const {point:{x,y},color,w,id} of branches){
        if(id!=='arcade-boardwalk'){
          // Follow the angled curbs at the south campus.
          const slope=id==='arcade-sunset'?.22:id==='arcade-ocean'?-.4:0;
          g.save();g.beginPath();
          g.moveTo(x-5,y-2);g.lineTo(x+5,y-2);
          g.lineTo(x+5,y+2.55+5*slope);g.lineTo(x-5,y+2.55-5*slope);g.clip();
          rect(x-w/2-.18,y-1.03,w+.36,3.84,'#908989');
          for(let col=-3;col<=3;col++)rect(x+col*1.06,y,.025,2.81,'#766f75');
          g.restore();
        }
        glow(x,y+.66,2.46,color);
        rect(x-1.39,y+.54,2.78,1.94,'#161731');
        for(const s of [-1,1]){
          rect(x+s*1.32-.024,y+.57,.048,1.86,color);
          arrow(x+s*.48,y+1.18,-pi/2,color);
        }
        text('ARCADE',x,y+1.99,.41,2.27,color);
      }
      g.beginPath();g.arc(34.5,30.3,5.55,0,pi);g.strokeStyle='#f9cca4';g.lineWidth=.09;g.stroke();
      for(const o of props){
        if(o.key==='lantern')glow(o.x,o.y,2.48,'#ffa662');
        if(o.key==='streetlight')glow(o.x,o.y,3.21,'#ffc581');
        if(o.key==='fruit'||o.key==='soda')glow(o.x,o.y+1,2.7,'#ff9352');
        if(o.key==='ducks')circle(o.x,o.y,.93,'#92eff77a',.033);
        if(!o.w)continue;
        g.fillStyle='#110e325e';g.beginPath();g.ellipse(o.x,o.y,o.w*.64,o.h*.64,0,0,pi*2);g.fill();
      }
    }
    function wheel(x,y){
      const angle=time*.224,r=3.78;
      plane(x,y+.7,5.221,'front',()=>{
        for(const size of [r,r-.43,.96]){
          circle(0,0,size,'#8c3056',.18);
          circle(0,0,size,size===r?pink:gold,.064);
        }
        for(let i=0;i<12;i++){
          g.save();g.rotate(angle+i*pi/6);
          line(0,0,r,0,'#f6ad8f',.084);
          line(.86,0,r-.43,0,i%2?mint:gold,.045);
          line(r,0,(r-.43)*Math.cos(pi/12),(r-.43)*Math.sin(pi/12),'#ff94a1',.067);
          line(r,0,(r-.43)*Math.cos(pi/12),-(r-.43)*Math.sin(pi/12),'#ff94a1',.067);
          for(let j=0;j<5;j++)circle(r*Math.cos(j*pi/30),r*Math.sin(j*pi/30),.083,j%2?'#fffada':mint);
          g.restore();
        }
        circle(0,0,.82,'#353966');circle(0,0,.68,mint,.065);
        text('★',0,0,.85,.93,gold);
      });
      for(let i=0;i<12;i++){
        const a=angle+i*pi/6;
        sprite('pod',x+r*Math.cos(a),y+.86,4.93-r*Math.sin(a));
      }
    }
    function marketLights(y){
      plane(26,y,3.95,'front',()=>{
        g.beginPath();g.moveTo(0,0);g.quadraticCurveTo(7.85,1.35,15.7,0);
        g.strokeStyle='#231c3a';g.lineWidth=.041;g.stroke();
        for(let j=1;j<24;j++){
          const t=j/24,x=15.7*t,v=2.7*t*(1-t);
          line(x,v,x,v+.13,'#211e36',.041);
          const color=[mint,gold,pink][j%3];
          glow(x,v+.16,.44,color);circle(x,v+.16,.101,color);
        }
      });
    }
    function star(o){
      const s=getScale();
      g.save();g.translate(...project(o.x,o.y,.68));g.scale(s,s);
      glow(0,0,.88,'#ffad27');
      circle(0,0,.387,'#713b30');circle(0,-.04,.36,'#ffcc52');
      circle(0,-.04,.287,'#ad5435');text('★',0,-.033,.424,.48,'#ffffa7');g.restore();
    }
    function snowMask(x,y,r){
      // Water stays open. Leave the pond bridge and all three piers walkable.
      const pond=x-r<-13&&x+r>-25&&y+r>13&&y-r<20;
      const sea=y+r>39&&y-r<48&&x-r<44&&x+r>-29;
      const creek=x+r>21&&x-r<44&&y-r<0&&y+r>-100;
      if(!pond&&!sea&&!creek)return;
      g.beginPath();g.rect(x-r,y-r,2*r,2*r);
      if(pond){g.rect(-25,13,4.5,7);g.rect(-17.5,13,4.5,7);}
      if(sea){
        let left=-29;
        for(const pier of piers){g.rect(left,39,pier-2-left,9);left=pier+2;}
        g.rect(left,39,44-left,9);
      }
      if(creek)outside.bareGround();
      g.clip('evenodd');
    }
    function draw(actors,curb,drawPlayer){
      for(const person of actors)person.depth=streetDepth(person.item);
      const scene=expansion.view();
      const visible=scene.core?(scene.props.length?props.concat(scene.props):props):scene.props;
      // Parked vehicles and street furniture in the foreground would poke
      // through the shuttle lane when filming from the opposite curb.
      const scenery=curb===undefined?visible:visible.filter(item=>item.y+item.h/2<=curb);
      // Sample the same traffic positions that will be painted this frame.
      // The boarding close-up owns its lane, including the arriving shuttle.
      let lines;
      if(curb===undefined){
        lines=traffic.add(actors,scene,item=>{
          actors.push({item,depth:streetDepth(item),draw:()=>drawPlayer(item,item.index%2===1,true)});
        });
        seasons.follow(actors,lines);
      }
      plane(0,0,0,'floor',()=>{
        if(scene.core)pavement();
        expansion.ground(scene);
        seasons.cover(scene.core?snowMask:null,scenery);
        if(scene.core)markings();
        if(!seasons.covered)seasons.floor(scenery);
      });
      day?.ground(scene.core?shops:[],scenery,scene.core?branches:[]);
      // Illuminate displaced powder separately from flat chalk and door mats.
      if(seasons.covered&&getScale()>=8)plane(0,0,0,'floor',()=>{
        if(scene.core){
          const s=getScale(),[ox,oy]=project(0,0),w=g.canvas.clientWidth,h=g.canvas.clientHeight;
          const u=(w/2-ox)/s,v=(h/2-oy)*Math.sqrt(3)/s;
          snowMask((u+v)/2,(v-u)/2,(w+h*Math.sqrt(3))/(4*s)+1);
        }
        g.globalAlpha=1-.24*(day?.light.night||0);
        seasons.tools.snow.banks(g);
      });
      seasons.precipitation();
      if(lines){
        if(seasons.covered&&getScale()>=8)seasons.tools.snow.occlude(g,project,getScale(),actors);
        seasons.tools.actors(actors,scene,streetDepth,images,request);
        traffic.signs(actors,lines);
      }
      expansion.signs(actors,scene);
      if(scene.core){
      seasons.displays(actors,sprite,branches,venues);
      if(!seasons.winter)outside.water(actors,time);
      for(const {id,label,scale:s,color,point:{x,y},w,h} of branches){
        actors.push({depth:x+y-w/2,draw:()=>{
          const hidden=world.visitors.some(p=>p.y<y&&p.y>y-h-10&&
            p.x+p.y<x+y-.6&&Math.abs(x-p.x+p.y-y+h/2)<(w+h)/2);
          g.save();
          if(curb===undefined&&hidden)g.globalAlpha=.23;
          sprite('arcade',x,y,0,s);
          doors.sliding(x,y+.205*s,false,null,.91*s,1.84*s,id);
          day?.marquee(x,y,s);
          plane(x,y+.08*s,4.88*s,'front',()=>{
            g.scale(s,s);
            rect(-1.63,-.43,3.26,.86,'#11142d');
            for(const side of [-1,1])rect(-1.56,side*.35-.024,3.12,.048,color);
            text(label.toUpperCase(),0,0,.39,2.98,color);
          });
          g.restore();
        }});
      }
      for(const {key,x,y} of shops){
        // Keep the front step behind visitors and the roof over the block
        // beyond it. Cut away only the roof in a visitor's line of sight.
        actors.push({depth:x-3.66,draw:()=>{
          const hidden=world.visitors.some(p=>p.y<0&&p.y>-14&&
            p.x+p.y<x-.88&&Math.abs(x+1.8-p.x+p.y)<6.62);
          g.save();
          if(curb===undefined&&hidden)g.globalAlpha=.24;
          sprite(key,x,y);
          if(venues[key])doors.storefront(venues[key]);
          if(key==='arcade'){
            doors.sliding(x,y+.205,false);
            day?.marquee(x,y);
          }
          if(key==='home')doors.house(x,y+.22,false);
          g.restore();
        }});
      }
      for(const y of [13,18.5])actors.push({item:{x:34,y},draw:()=>marketLights(y)});
      for(const o of sights)if(!visited.has(o))actors.push({item:o,draw:()=>star(o)});
      }
      for(const item of scenery){
        const {key,x,y,w,h,height}=item,front=item.front??y;
        const venue=venues[item.venueId||key];
        // Project the storefront behind visitors at the front step, including
        // the doors on the left edge of the bike shop and coffee house.
        if(key==='tailwind'){sprite(key,x,y);continue;}
        const sortAt=venue&&!venue.harbor?{x:x-w/2,y:front}:item;
        actors.push({item:sortAt,draw:()=>{
          // Fade tall scenery only when a visitor is behind its silhouette.
          const behind=world.visitors.some(p=>{
            const dx=x-p.x,dy=y-p.y,extent=key==='wheel'?5:(item.span??w+h)/2;
            if(venue?.harbor)return !inFront(p,item)&&dx+dy<height*Math.sqrt(3)&&Math.abs(dx-dy)<extent+.25;
            if(venue&&(venue.alongX===false?p.x>=venue.step.x:p.y>=venue.step.y))return false;
            return dx+dy>0&&(dx+dy)/Math.sqrt(3)<height&&Math.abs(dx-dy)<extent+.25;
          });
          g.save();
          if(curb===undefined&&behind)g.globalAlpha=item.height<2?.68:.31;
          sprite(key,x,front,0,item.scale);
          if(venue)doors.storefront(venue);
          if(key==='wheel')wheel(x,y);
          g.restore();
        }});
      }
    }
    function tick(now,reduced){
      seasons.tick(now,reduced);
      const vehicles=traffic.tick(now,reduced,seasons.covered);
      if(reduced||world.area!=='street')return 0;
      const r=7*getScale();
      if(![project(7,34,5),project(25,-20+harbor.oldY,1)].some(([x,y])=>x>=-r&&x<=g.canvas.clientWidth+r&&y>=-r&&y<=g.canvas.clientHeight+r))return vehicles;
      const frame=Math.floor(now*24);
      time=frame/24;
      return vehicles||frame;
    }
    return {draw,map,tick,discover,sprite,visited,seasons,streets:traffic.streets};
  }

  // Each side has its own leaves. Ease on a timer so the doors finish opening
  // even if the player stops, or reverses direction halfway through a swing.
  function motion(){
    const levels=new Map();
    const holds=new Map();
    let area,revision=0,floor;
    function update(world,dt,reduced){
      const players=world.visitors;
      function advance(key,near,clear=false){
        const last=levels.get(key)||0;
        const target=near?1:0;
        const level=clear||reduced||area!==world.area?target:Math.max(0,Math.min(1,last+(near?2.6:-2.05)*dt));
        if(last!==level)revision++;
        levels.set(key,level);
      }
      // Catalog changes can rebuild the entrances without changing area.
      const entered=area!==world.area;
      if(entered||floor!==world.stairFloor){
        for(const d of floor?.interiorDoors||[])levels.delete(d.key);
        holds.clear();
        floor=world.stairFloor;
      }
      function slide(door){
        const {x,y,half,alongX=true,threshold=.48,key=door.destination}=door;
        let near=false,crossing=false;
        for(const p of players){
          const distance=Math.abs(alongX?p.y-y:p.x-x);
          const offset=Math.abs(alongX?p.x-x:p.y-y);
          if(distance<2.1&&offset<half+.8)near=true;
          if(distance<=threshold&&offset<half+.1)crossing=true;
        }
        // On arrival show the far side already open, then close it behind
        // the players. Both players can hold or reverse any pair of panels.
        const hold=near ? .32 : reduced ? 0 : Math.max(0,(holds.get(key)||0)-dt);
        holds.set(key,hold);
        const arriving=entered&&world.arrivalDoor===door;
        advance(key,hold>0||arriving,crossing);
      }
      for(const d of world.doors)if(!d.stair)slide(d);
      for(const d of floor?.interiorDoors||[])slide(d);
      area=world.area;
      return revision;
    }
    function opening(destination){
      const t=levels.get(destination)||0;
      return t*t*(3-2*t);
    }
    return {update,opening,get stairDoor(){return floor?.interiorDoors.find(d=>d.key==='stairHall');}};
  }
  const api={plan,sidewalk,village,byId,place,props,sights,district,create,motion,venues,branches,streetDepth};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeTown=api;
})(typeof window==='undefined'?globalThis:window);
