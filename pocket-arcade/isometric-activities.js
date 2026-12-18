/* Standalone activities for walk-in venues. These games have no library,
   network or account dependencies. A stamp lasts for the current visit to town
   and survives travel between buildings until the page reloads. */
(function(root){
  'use strict';
  const tau=Math.PI*2,wrap=(n,size)=>(n+size)%size;
  const notes=[196,247,294,392];
  const words=[['VINYL','Spins at Side A'],['WHEEL','Turns on the boardwalk'],['LIGHT','Guides ships home'],
    ['CLOCK','Keeps time in the square'],['STARS','Fifteen around town'],['MAPLE','The street you live on'],['PIANO','It has keys but no locks']];
  const film=[
    ['A lost signal drifts past the last moon.', 'Follow the signal','Scan the rings',1,2],
    ['A tiny ship is running out of fuel.', 'Share your fuel','Tow it to port',3,4],
    ['Ice shimmers around a humming crystal.', 'Tune the radio','Turn on the lights',5,6],
    ['Two engines fire up together.', 'Head for home','Follow a comet',7,8],
    ['The port lights flicker in the distance.', 'Dock at dawn','Call the fleet',7,9],
    ['A choir of stars answers your transmission.', 'Sing along','Record a message',10,9],
    ['A hidden gate opens in the starlight.', 'Fly through','Leave a beacon',8,10]
  ];
  const endings=['Home before sunrise','Beyond the comet','A hundred ships answer','The first song in space'];
  const ingredients=['Basil','Olives','Peppers','Tomato'];
  const colors=['#ff779f','#65e7fc','#ffd37e','#a9ef91'];
  const layers=['Espresso','Milk','Foam'];
  const info={
    sunup:['Move left or right and SELECT each layer in the order shown.','Stack'],
    solana:['Find four matching pairs of tapas. Move in any direction and SELECT a plate.','Reveal'],
    copperpot:['Use left or right to pick a crop. Up adds one, down removes one. SELECT packs the order.','Pack'],
    bayou:['Play the notes with the four directions. SELECT lets you hear the next note.','Listen'],
    bluefin:['Press SELECT as the moving frame reaches the topping named above the bowl.','Add'],
    millhouse:['Alternate left and right to press cider. SELECT shows the next direction.','Hint'],
    moonlit:['SELECT starts the roast. Move right to heat, left to cool. Hold steady or SELECT in the green band.','Roast'],
    ecc:['Follow the gold handholds with the four directions. A miss drops you one hold.','Hint'],
    vinyl:['Move through the grid. SELECT switches a beat on or off. Use all four tracks.','Toggle'],
    cinema:['Move left or right to choose your route. SELECT directs the next scene.','Choose'],
    books:['Select two letters to swap them. Solve three words using the clues.','Swap'],
    pizza:['Left or right picks a topping. SELECT adds one. Down undoes. Up serves.','Add'],
    diner:['Move the tray left and right. Catch six burgers and avoid the hot peppers.','Start'],
    bakery:['Press SELECT when the pointer is in the green zone. Bake three treats.','Bake'],
    florist:['Watch the flowers light up. Repeat the sequence using the four directions.','Watch'],
    cafe:['SELECT starts each pour. Press again at the gold line to stop the flow.','Pour'],
    bikes:['Change lanes with left and right. Pass twelve cones before three crashes.','Start'],
    clock:['Left or right moves the hour hand. Up or down adjusts minutes. Match the time.','Check'],
    beacon:['Sweep the beam left or right. Press SELECT when it lights up a boat.','Signal']
  };
  const lanes=[175,380,585];
  const dropX=[100,240,380,520,660];
  const flowers=['up','right','down','left'];
  const beamAngle=(s,i)=>s.boats[i]+Math.sin(s.time*.71+i)*.16;
  function createGame(id,{sound=()=>{},random=Math.random,stamp=()=>{}}={}){
    const rand=n=>Math.floor(random()*n);
    const s={id,time:0,index:0,round:0,hits:0,errors:0,flash:0,message:'',done:false,won:false,running:false};
    function hint(msg,bad=false){s.message=msg;s.flash=1.13;sound(bad?119:659,.09);}
    function finish(win=true){
      s.done=true;s.won=win;s.running=false;s.flash=0;
      if(win)stamp(id);
      sound(win?784:123,.24);
    }
    function nextWord(){
      const [word,clue]=words[(s.first+s.round)%words.length];
      s.word=word;s.clue=clue;s.tiles=word.split('');s.held=-1;s.index=0;
      for(let i=word.length-1;i>0;i--){
        const j=rand(i+1);
        [s.tiles[i],s.tiles[j]]=[s.tiles[j],s.tiles[i]];
      }
      if(s.tiles.join('')===word)s.tiles.push(s.tiles.shift());
    }
    function order(){
      s.toppings=[];s.index=0;
      s.recipe=Array.from({length:3+s.round},()=>rand(4)).sort();
    }
    function clock(){
      s.target=1+rand(143);s.hours=0;s.minutes=0;
    }
    function watch(){
      s.seq.push(rand(4));s.follow=0;s.show=0;s.lit=-1;s.light=0;s.running=true;
    }
    function drop(){
      s.fall=0;s.lane=rand(id==='diner'?5:3);
      s.hot=id==='diner'&&s.round%4===2;
    }
    switch(id){
      case 'sunup':
        s.recipe=Array.from({length:5},()=>rand(4));break;
      case 'solana':
        s.tiles=[0,1,2,3,0,1,2,3];s.found=new Set();s.held=-1;s.peek=-1;
        for(let i=7;i>0;i--){
          const j=rand(i+1);[s.tiles[i],s.tiles[j]]=[s.tiles[j],s.tiles[i]];
        }
        break;
      case 'copperpot':
        s.stock=[1+rand(3),1+rand(3),1+rand(3)];s.basket=[0,0,0];break;
      case 'bayou':
        s.seq=Array.from({length:7},()=>rand(4));break;
      case 'bluefin':
        s.target=rand(4);break;
      case 'millhouse':
        s.power=0;break;
      case 'moonlit':
        s.heat=0;s.index=1;s.targets=[.36,.59,.81];break;
      case 'ecc':
        s.route=Array.from({length:9},()=>rand(4));break;
      case 'books':s.first=rand(words.length);nextWord();break;
      case 'cinema':s.scene=0;break;
      case 'vinyl':s.grid=Array(32).fill(false);s.step=-1;s.timer=0;break;
      case 'pizza':order();break;
      case 'diner':case 'bikes':s.index=id==='diner'?2:1;drop();break;
      case 'cafe':s.fill=0;s.targets=[.23+rand(12)/100,.58+rand(13)/100,.91];s.poured=[];break;
      case 'bakery':s.target=.28+random()*.44;break;
      case 'florist':s.seq=[rand(4),rand(4)];s.lit=-1;s.light=0;break;
      case 'clock':clock();break;
      case 'beacon':s.beam=0;s.boats=[-1.08,-.535,.39,1].map(a=>a+random()*.12);s.safe=new Set();break;
      default:throw Error('Unknown activity '+id);
    }
    function input(dir){
      if(s.done)return;
      const dx=dir==='left'?-1:dir==='right'?1:0,dy=dir==='up'?-1:dir==='down'?1:0,ok=dir==='select';
      switch(id){
        case 'sunup':
          s.index=wrap(s.index+dx,4);
          if(ok){
            if(s.index!==s.recipe[s.hits])hint('Check the order',true);
            else if(++s.hits===5)finish();
            else sound(294+s.hits*45,.1);
          }
          break;
        case 'solana':
          if(s.peek>=0)break;
          s.index=wrap(s.index+dx+4*dy,8);
          if(ok&&!s.found.has(s.index)&&s.held!==s.index){
            if(s.held===-1){s.held=s.index;sound(330,.1);}
            else if(s.tiles[s.index]===s.tiles[s.held]){
              s.found.add(s.index);s.found.add(s.held);s.held=-1;
              if(s.found.size===8)finish();else hint('A pair!');
            }else{s.peek=s.index;s.hideAt=s.time+.92;sound(174,.09);}
          }
          break;
        case 'copperpot':
          s.index=wrap(s.index+dx,3);
          s.basket[s.index]=Math.min(5,Math.max(0,s.basket[s.index]-dy));
          if(ok){
            if(s.stock.every((n,i)=>s.basket[i]===n))finish();
            else hint('Check the quantities',true);
          }
          break;
        case 'bayou':
          if(dx||dy){
            const key=flowers.indexOf(dir);
            sound(notes[key],.32);
            if(key===s.seq[s.hits]){
              if(++s.hits===s.seq.length)finish();
            }else hint('Try that note again',true);
          }
          if(ok)sound(notes[s.seq[s.hits]],.39);
          break;
        case 'bluefin':
          if(ok){
            if(s.index!==s.target)hint('Wait for the topping',true);
            else if(++s.hits===5)finish();
            else{s.target=wrap(s.index+1+rand(3),4);sound(490,.15);}
          }
          break;
        case 'millhouse':
          if(ok)hint(s.hits%2?'Push right':'Push left');
          if(dx===(s.hits%2?1:-1)){
            s.hits++;s.power=1;sound(s.hits%2?220:330,.09);
            if(s.hits===12)finish();
          }else if(dx)hint('Other direction',true);
          break;
        case 'moonlit':
          s.index=Math.max(0,Math.min(2,s.index+dx));
          if(ok){
            if(!s.running){s.running=true;break;}
            if(Math.abs(s.heat-s.targets[s.round])<.06){
              if(++s.round===3)finish();else hint('Roast saved!');
            }else hint(s.heat>s.targets[s.round]?'Cool the beans':'Raise the heat',true);
          }
          break;
        case 'ecc':
          if(ok)hint('Move '+flowers[s.route[s.hits]]);
          if(dx||dy){
            if(flowers.indexOf(dir)===s.route[s.hits]){
              if(++s.hits===s.route.length)finish();else sound(260+s.hits*49,.08);
            }else{s.hits=Math.max(0,s.hits-1);hint('Slipped one hold',true);}
          }
          break;
        case 'vinyl':
          s.index=wrap(Math.floor(s.index/8)+dy,4)*8+wrap(s.index%8+dx,8);
          if(ok){
            s.grid[s.index]=!s.grid[s.index];
            if(s.grid[s.index])sound(notes[Math.floor(s.index/8)],.132);
            if(!s.won&&notes.every((_,i)=>s.grid.slice(i*8,i*8+8).some(Boolean))){
              s.won=true;stamp(id);hint('All tracks live!');
            }
          }
          break;
        case 'cinema':
          if(dx||dy)s.index=1-s.index;
          if(ok){
            s.scene=film[s.scene][3+s.index];s.round++;s.index=0;sound(294+s.round*66,.17);
            if(s.scene>=film.length)finish();
          }
          break;
        case 'books':
          s.index=wrap(s.index+dx+dy,s.tiles.length);
          if(!ok)break;
          if(s.held<0){s.held=s.index;break;}
          [s.tiles[s.held],s.tiles[s.index]]=[s.tiles[s.index],s.tiles[s.held]];s.held=-1;
          if(s.tiles.join('')===s.word){
            if(++s.round===3)finish();
            else{hint(s.word+' solved!');nextWord();}
          }
          break;
        case 'pizza':
          s.index=wrap(s.index+dx,4);
          if(ok&&s.toppings.length<8){s.toppings.push(s.index);sound(notes[s.index],.065);}
          if(dy===1)s.toppings.pop();
          if(dy===-1){
            if([...s.toppings].sort().join()!==s.recipe.join())hint('Check the order',true);
            else if(++s.round===3)finish();
            else{hint('Order served!');order();}
          }
          break;
        case 'diner':case 'bikes':
          if(ok)s.running=true;
          s.index=Math.max(0,Math.min(id==='bikes'?2:4,s.index+dx));
          break;
        case 'bakery':
          if(ok){
            if(Math.abs(s.pointer-s.target)<.119){
              if(++s.hits===3)finish();
              else{hint('Golden brown!');s.target=s.target>.5?.235:.763;}
            }else hint(s.pointer<s.target?'Too early':'A little late',true);
          }
          break;
        case 'florist':{
          if(ok&&!s.running){watch();break;}
          if(!s.running||s.show<s.seq.length*.73+.28)return;
          const i=flowers.indexOf(dir);
          if(i<0)break;
          s.lit=i;s.light=.235;sound(notes[i],.15);
          if(i!==s.seq[s.follow]){
            hint('Watch once more',true);s.show=-1.05;s.follow=0;
          }else if(++s.follow===s.seq.length){
            if(++s.round===3)finish();
            else{hint('Bouquet matched!');watch();s.show=-1.06;}
          }
          break;
        }
        case 'cafe':
          if(ok){
            if(!s.running){s.running=true;sound(392,.083);break;}
            s.running=false;
            if(Math.abs(s.fill-s.targets[s.round])<=.055){
              s.poured.push(s.fill);
              if(++s.round===3)finish();else hint('Just right!');
            }else{hint('Try this layer again',true);s.fill=s.poured.at(-1)||0;}
          }
          break;
        case 'clock':
          s.hours=wrap(s.hours+dx,12);s.minutes=wrap(s.minutes-dy,12);
          if(ok){
            if(s.hours*12+s.minutes!==s.target)hint('Check both hands',true);
            else if(++s.round===3)finish();
            else{hint('Right on time!');clock();}
          }
          break;
        case 'beacon':
          s.beam=Math.max(-1.45,Math.min(1.45,s.beam+dx*.168));
          if(ok){
            const k=s.boats.findIndex((a,i)=>!s.safe.has(i)&&Math.abs(beamAngle(s,i)-s.beam)<.152);
            if(k<0)hint('No boat in the beam',true);
            else{s.safe.add(k);if(s.safe.size===s.boats.length)finish();else hint('Safe passage!');}
          }
          break;
      }
    }
    function tick(dt){
      if(s.done)return;
      s.time+=dt;s.flash=Math.max(0,s.flash-dt);
      if(id==='solana'&&s.peek>=0&&s.time>=s.hideAt)s.peek=s.held=-1;
      if(id==='millhouse')s.power=Math.max(0,s.power-dt*4);
      if(id==='bluefin')s.index=Math.floor(s.time/.74)%4;
      if(id==='moonlit'&&s.running)s.heat=Math.max(0,Math.min(1,s.heat+(s.index-1)*dt*.19));
      if(id==='bakery')s.pointer=.5-.477*Math.cos(s.time*(1.94+s.hits*.37));
      if(id==='vinyl'){
        s.timer-=dt;
        if(s.timer<=0){
          s.timer+=.245;s.step=(s.step+1)%8;
          notes.forEach((n,i)=>{if(s.grid[i*8+s.step])sound(n,.144,i);});
        }
      }
      if(!s.running)return;
      if(id==='florist'){
        const old=s.show;s.show+=dt;
        s.light=Math.max(0,s.light-dt);
        const j=Math.floor(s.show/.73);
        if(j>=0&&j<s.seq.length&&(old<=0||Math.floor(old/.73)!==j)){
          s.lit=s.seq[j];s.light=.47;sound(notes[s.lit],.31);
        }
      }else if(id==='cafe'){
        s.fill+=dt*(.183+s.round*.028);
        if(s.fill>1){
          hint('Cup full! Try again',true);s.fill=s.poured.at(-1)||0;s.running=false;
        }
      }else{
        const bike=id==='bikes';
        s.fall+=dt*(bike?.574+.042*s.round:.63+.034*Math.min(10,s.round));
        if(s.fall>=1){
          const caught=s.lane===s.index;
          if((bike&&caught)||(!bike&&caught===s.hot)){
            s.errors++;hint(bike?'Cone hit':s.hot?'Hot pepper!':'Missed it',true);
          }else if(!s.hot){s.hits++;sound(523,.099);}
          if(s.errors>=3)finish(false);
          else if(s.hits===(bike?12:6))finish();
          else{s.round++;drop();}
        }
      }
    }
    tick(0);
    return {s,input,tick};
  }
  const white='#f4f5ff',navy='#161a35',shade='#282e50',grey='#96a6ce',mint='#75f6cf',gold='#ffd37e',red='#ff718f';
  function paint(g,s,accent){
    const {id,index:i,time:t}=s;
    const box=(x,y,w,h,c,r=0)=>{
      g.fillStyle=c;g.beginPath();g.roundRect(x,y,w,h,r);g.fill();
    };
    const ellipse=(x,y,w,h,c)=>{
      g.beginPath();g.ellipse(x,y,w,h,0,0,tau);g.fillStyle=c;g.fill();
    };
    const dot=(x,y,r,c)=>ellipse(x,y,r,r,c);
    const line=(x,y,a,b,w,c)=>{
      g.beginPath();g.moveTo(x,y);g.lineTo(a,b);g.lineWidth=w;g.strokeStyle=c;g.lineCap='round';g.stroke();
    };
    function label(str,x,y,n=20,c=white){
      g.fillStyle=c;g.font='bold '+n+'px "DM Sans", sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(str,x,y);
    }
    function card(x,y,w,h,selected){
      box(x,y,w,h,selected?accent:shade,10);
      box(x+3,y+3,w-6,h-6,selected?'#323458':navy,8);
    }
    function triangle(a,b,c,color){
      g.beginPath();g.moveTo(...a);g.lineTo(...b);g.lineTo(...c);g.closePath();g.fillStyle=color;g.fill();
    }
    function stars(){
      for(let j=0;j<74;j++)dot(756-(j*137.7+t*(j%4+1)*8)%756,j*29.47%340,1+j%3*.47,j%4?grey:white);
    }
    function wave(y,c){
      for(let j=0;j<12;j++){const x=(j*72+13*Math.sin(y)+t*8)%788-31;line(x,y,x+19,y,2,c);}
    }
    const sky=g.createLinearGradient(0,0,0,346);
    sky.addColorStop(0,'#10142e');sky.addColorStop(1,id==='cinema'?'#632c68':'#1d2744');
    box(0,0,760,346,sky);
    const arrows=['↑','→','↓','←'];
    if(id==='sunup'){
      const names=['Cheddar','Tomato','Turkey','Lettuce'],fills=[gold,red,'#e8b596',mint];
      label('ORDER   •   BOTTOM TO TOP',380,30,17,grey);
      s.recipe.forEach((k,j)=>label((j<s.hits?'✓ ':'')+names[k],94+143*j,67,21,j===s.hits?gold:j<s.hits?mint:grey));
      box(252,203,256,23,'#d58747',10);
      for(let j=0;j<s.hits;j++)box(258,187-j*18,244,16,fills[s.recipe[j]],8);
      box(252,154-s.hits*18,256,32,'#f5bd70',15);
      names.forEach((name,j)=>{card(36+175*j,244,160,51,i===j);label(name,116+175*j,270,21,fills[j]);});
    }else if(id==='solana'){
      label('TAPAS   •   '+s.found.size/2+' / 4 PAIRS',380,29,20,accent);
      s.tiles.forEach((dish,j)=>{
        const x=129+j%4*167,y=110+Math.floor(j/4)*126;
        card(x-76,y-55,152,109,i===j);
        if(s.found.has(j)||j===s.held||j===s.peek){
          dot(x,y-10,29,white);dot(x,y-10,22,colors[dish]);
          for(let k=0;k<=dish;k++)dot(x+10*Math.cos(k*2),y-10+10*Math.sin(k*2),4,navy);
          label(['Olives','Gambas','Patatas','Croquetas'][dish],x,y+31,17,s.found.has(j)?mint:white);
        }else label('?',x,y,35,grey);
      });
    }else if(id==='copperpot'){
      label('PACK THE FARM ORDER',380,35,20,accent);
      s.basket.forEach((n,j)=>{
        const x=153+j*227;
        card(x-103,74,206,210,i===j);
        label(['Carrots','Tomatoes','Peas'][j],x,107,22);
        label('Need '+s.stock[j],x,142,18,grey);
        for(let a=0;a<n;a++){
          const u=x+(a-(n-1)/2)*32,c=['#ff982b',red,mint][j];
          if(!j)triangle([u-13,180],[u+13,180],[u,221],c);else dot(u,197,14,c);
          line(u,182,u+5,172,4,mint);
        }
        label('−     '+n+'     +',x,255,24,n===s.stock[j]?mint:gold);
      });
    }else if(id==='bayou'){
      label('NEW ORLEANS   •   PIANO',380,33,18,gold);
      s.seq.forEach((n,j)=>{
        card(98+j*82,69,70,66,j===s.hits);
        label(arrows[n],133+j*82,101,35,j<s.hits?mint:white);
      });
      arrows.forEach((a,j)=>{
        box(146+j*118,165,114,122,j===s.seq[s.hits]?gold:white,7);
        if(j)box(127+j*118,165,34,61,navy,5);
        label(a,202+j*118,250,31,navy);
      });
    }else if(id==='bluefin'){
      const names=['Egg','Scallions','Nori','Chili'],c=[gold,mint,'#598591',red];
      label('ADD '+names[s.target].toUpperCase()+'     •     '+s.hits+' / 5',380,32,22,accent);
      names.forEach((name,j)=>{
        const x=135+j*164;
        card(x-72,68,144,74,i===j);label(name,x,104,19,c[j]);
      });
      ellipse(380,225,139,61,white);ellipse(380,224,127,52,'#d87f36');
      for(let j=0;j<11;j++)ellipse(380+82*Math.cos(j*2.4),224+27*Math.sin(j*2.4),23,9,j%2?'#ffa751':'#ffe29e');
      ellipse(380,217,36,26,white);dot(380,217,16,gold);
      for(let j=0;j<s.hits;j++)dot(320+j*30,281,8,mint);
    }else if(id==='millhouse'){
      label('APPLE PRESS   •   '+s.hits+' / 12',380,36,20,gold);
      for(const x of [262,498])box(x-13,77,26,194,'#b26d47',4);
      box(288,166,184,106,'#995032',8);
      box(288,272-s.hits*8,184,s.hits*8,gold,4);
      for(let j=0;j<6;j++)dot(309+28*j,159,15,j%2?red:mint);
      box(300,101+s.power*34,160,17,'#ecad6c',3);
      for(const j of [0,1]){
        card(65+502*j,124,128,94,j===s.hits%2);
        label(j?'→':'←',129+502*j,171,46,j===s.hits%2?mint:grey);
      }
    }else if(id==='moonlit'){
      label(['LIGHT','MEDIUM','DARK'][s.round]+' ROAST   •   '+(s.round+1)+' / 3',380,42,23,gold);
      for(let j=0;j<9;j++){
        const x=204+j*44;
        ellipse(x,105,17,24,['#e7be79','#b66b3e','#743627'][Math.min(2,Math.floor(s.heat*3))]);
        line(x-2,90,x+2,119,3,navy);
      }
      box(80,164,600,32,shade,11);
      box(80+(s.targets[s.round]-.06)*600,164,72,32,mint,4);
      box(75+s.heat*600,153,10,54,white,5);
      ['Cool','Hold','Heat'].forEach((msg,j)=>{card(106+j*187,233,174,52,j===i);label(msg,193+j*187,259,20);});
      if(!s.running)label('SELECT to start',380,314,18,gold);
    }else if(id==='ecc'){
      label('CLIMB THE PINNACLE    •    '+s.hits+' / 9',380,28,19,accent);
      const holds=[0,1,2,5,4,3,6,7,8].map(n=>[190+n%3*190,258-83*Math.floor(n/3)]);
      for(let j=1;j<9;j++)line(...holds[j-1],...holds[j],6,j<=s.hits?mint:shade);
      holds.forEach(([x,y],j)=>{
        dot(x,y,33,j<s.hits?mint:j===s.hits?gold:shade);
        label(j<s.hits?'✓':arrows[s.route[j]],x,y-1,32,j<=s.hits?navy:grey);
      });
    }else if(id==='vinyl'){
      ['Kick','Bass','Keys','Bell'].forEach((name,row)=>{
        label(name,67,77+row*64,20,colors[row]);
        for(let col=0;col<8;col++){
          const k=row*8+col,x=125+col*77,y=51+row*64;
          const lit=s.grid[k];
          box(x,y,66,52,i===k?white:s.step===col?grey:shade,9);
          box(x+4,y+4,58,44,lit?colors[row]:i===k?'#49597c':navy,6);
          if(lit)dot(x+33,y+26,s.step===col?11:5,navy);
          if(!row)label(col+1,x+33,27,17,col===s.step?white:grey);
        }
      });
      if(!s.flash)label(s.won?'★   Stamp earned   •   Keep mixing':'8 STEPS     /     4 TRACKS',380,317,17,s.won?mint:grey);
    }else if(id==='cinema'){
      stars();
      const scene=s.done?null:film[s.scene];
      const color=[gold,red,mint,'#a190ff'][s.scene%4];
      dot(584,123,72,color);dot(605,109,59,'#483061');
      for(let j=0;j<4;j++)line(482+j*8,160+j*4,683-j*7,86+j*4,3,color);
      g.save();g.translate(281+18*Math.sin(t*.92),130+15*Math.sin(t*1.98));g.rotate(-.19);
      triangle([-38,-12],[-90-Math.sin(t*21)*16,0],[-38,12],gold);
      triangle([-6,0],[-60,-39],[-32,1],red);triangle([-6,0],[-60,39],[-32,-1],red);
      ellipse(0,0,56,17,white);ellipse(15,-11,21,12,'#6ee4ff');line(-32,2,11,2,5,red);
      g.restore();
      label('O R B I T    /    '+(s.done?'FIN':'SCENE  0'+(s.round+1)),380,32,15,gold);
      if(scene){
        box(28,207,704,51,'#14122ac9',9);label(scene[0],380,232,22);
        for(let j=0;j<2;j++){
          card(28+j*359,269,345,58,i===j);label(scene[1+j],200+j*359,298,20,i===j?accent:white);
        }
      }
    }else if(id==='books'){
      box(67,47,626,266,'#95543f',17);
      box(75,37,610,260,'#f5ddb0',14);box(379,38,3,259,'#c8a681');
      for(let j=0;j<7;j++)box(96,74+j*32,567,2,'#8f6c4e33');
      label('CLUE   '+Math.min(3,s.round+1)+'   /   3',380,75,16,'#7f4936');
      label(s.clue,380,113,27,'#392e41');
      s.tiles.forEach((tile,j)=>{
        const x=380+(j-(s.tiles.length-1)/2)*85,y=200-(s.held===j?15:0);
        box(x-37,y-39,74,87,i===j?'#287c73':'#bd8861',10);
        box(x-32,y-34,64,73,s.held===j?gold:i===j?mint:white,7);label(tile,x,y,36,navy);
      });
      label(s.held<0?'Pick the first letter':'Pick its partner',380,271,16,'#765039');
    }else if(id==='pizza'){
      function topping(k,x,y){
        if(k===0){ellipse(x,y,10,15,'#489d5b');line(x,y+10,x,y-7,2,'#99d28a');}
        if(k===1){dot(x,y,13,'#32223b');dot(x,y,5,'#ffce87');}
        if(k===2){line(x-10,y-8,x+11,y+4,9,'#e45328');line(x+11,y+4,x+9,y+11,8,'#e45328');}
        if(k===3){dot(x,y,14,'#ce3039');dot(x-4,y-5,3,'#ff9d80');dot(x+5,y+3,3,'#ff9d80');}
      }
      dot(199,172,150,'#673837');dot(199,167,146,'#dc853f');dot(199,167,128,'#dc4c31');dot(199,167,120,'#ffcf77');
      for(let j=0;j<21;j++)dot(199+Math.cos(j*7.9)*(j*29%113),167+Math.sin(j*7.9)*(j*29%113),5,'#e9a24e');
      s.toppings.forEach((k,j)=>topping(k,199+Math.cos(j*2.37)*Math.sqrt(j+1)*36,167+Math.sin(j*2.37)*Math.sqrt(j+1)*36));
      box(380,24,352,125,'#f8e9ce',10);
      label('ORDER  '+Math.min(s.round+1,3)+'  /  3',556,57,19,'#7a3b39');
      s.recipe.forEach((k,j)=>{const x=556+(j-(s.recipe.length-1)/2)*62;topping(k,x,94);label(ingredients[k],x,124,13,navy);});
      for(let j=0;j<4;j++){
        const x=381+j%2*179,y=169+Math.floor(j/2)*75;
        card(x,y,169,67,j===i);topping(j,x+29,y+34);label(ingredients[j],x+102,y+34,19);
      }
    }else if(id==='clock'){
      dot(215,171,148,'#ae643a');dot(215,171,139,gold);dot(215,171,130,'#fbefd1');
      for(let j=0;j<12;j++){
        const a=tau*j/12;
        label(j||12,215+Math.sin(a)*109,171-Math.cos(a)*109,21,navy);
      }
      const hand=(v,r,w,c)=>line(215,171,215+Math.sin(v*tau/12)*r,171-Math.cos(v*tau/12)*r,w,c);
      hand(s.hours+s.minutes/12,60,11,navy);hand(s.minutes,91,6,'#b03d39');dot(215,171,11,'#713443');
      label('SET THE CLOCK TO',542,73,17,grey);
      label((Math.floor(s.target/12)||12)+':'+String(s.target%12*5).padStart(2,'0'),542,142,63,gold);
      label('←   Hour   →',542,213,21);label('↑   Minutes   ↓',542,251,21,red);
      label(s.round+'  /  3   CLOCKS',542,301,16,grey);
    }else if(id==='bakery'){
      for(let j=0;j<3;j++){
        const x=183+197*j,lit=j<s.hits;
        card(x-88,32,176,154,lit);
        ellipse(x,144,67,11,'#0b1025');
        ellipse(x,102,59,48,lit?'#c27337':'#be9976');
        ellipse(x,96,59,45,lit?'#ffbc62':'#f1dcb7');
        for(let k=0;k<8;k++)dot(x+Math.cos(2.43*k)*(k+1)*5,yAt(k),6,lit?'#6f372f':'#a88164');
        function yAt(k){return 94+Math.sin(2.43*k)*(k+1)*4;}
      }
      box(69,235,622,42,shade,13);box(69+(s.target-.119)*622,235,148,42,mint,10);
      box(63+s.pointer*622,218,12,75,white,6);
      label(s.hits+'  /  3   BAKED',380,316,17,gold);
    }else if(id==='cafe'){
      const fillColors=['#995338','#efc391','#fff7df'];
      ellipse(216,304,141,17,'#637198');ellipse(216,301,141,11,white);
      dot(323,173,63,white);dot(323,173,47,navy);
      box(104,46,227,254,white,28);box(114,56,207,231,'#354267',19);
      g.save();g.beginPath();g.roundRect(114,56,207,231,19);g.clip();
      if(s.running)box(201,32,27,255,fillColors[s.round]);
      [...s.poured,s.fill].forEach((v,k)=>{
        if(k>2)return;
        box(114,287-v*231,207,(v-(s.poured[k-1]||0))*231,fillColors[k]);
      });
      g.restore();
      if(!s.done){
        const y=287-s.targets[s.round]*231;
        box(96,y-13,243,26,'#ffc43a50',4);line(91,y,345,y,4,'#ffb031');
      }
      label('HARBOR LATTE',554,61,18,grey);
      layers.forEach((name,j)=>{
        card(424,93+67*j,263,55,s.round===j);
        label((s.round>j?'✓   ':'')+name,556,121+j*67,21,s.round>j?mint:white);
      });
    }else if(id==='florist'){
      for(let j=0;j<4;j++){
        const x=380+Math.sin(j*Math.PI/2)*182,y=173-Math.cos(j*Math.PI/2)*96;
        const lit=j===s.lit&&s.light>0;
        if(lit)dot(x,y,71,'#ffffff50');
        for(let k=0;k<8;k++){
          const a=k*Math.PI/4;
          dot(x+Math.cos(a)*34,y+Math.sin(a)*34,lit?26:21,lit?white:colors[j]);
        }
        dot(x,y,28,lit?colors[j]:navy);
        label(['↑','→','↓','←'][j],x,y-2,31,lit?navy:white);
      }
      const watching=s.show<s.seq.length*.73+.28;
      label(!s.running?'Ready?':watching?'Watch':'Your turn',380,169,22,white);
      for(let j=0;j<s.seq.length;j++)dot(380+(j-(s.seq.length-1)/2)*17,194,5,j<s.follow?mint:grey);
      label(s.round+' / 3',60,38,18,grey);
    }else if(id==='beacon'){
      for(let j=0;j<11;j++)wave(25+j*31,'#2b4267');
      const p=(a,r)=>[380+Math.sin(a)*r,319-Math.cos(a)*r];
      triangle([380,319],p(s.beam-.152,391),p(s.beam+.152,391),'#fbdb7966');
      s.boats.forEach((_,j)=>{
        const a=beamAngle(s,j),[x,y]=p(a,237+22*(j%2));
        const lit=Math.abs(a-s.beam)<.152;
        if(lit||s.safe.has(j))dot(x,y,39,s.safe.has(j)?'#4ac59877':'#ffd47899');
        box(x-27,y+8,54,14,s.safe.has(j)?mint:red,6);line(x,y+8,x,y-32,4,white);
        triangle([x+4,y-29],[x+23,y+2],[x+4,y+2],gold);
        triangle([x-5,y-22],[x-22,y+3],[x-5,y+3],white);
        if(s.safe.has(j))label('✓',x,y+42,22,mint);
      });
      dot(380,319,37,red);dot(380,319,26,white);dot(380,319,17,gold);
      label(s.safe.size+'  /  4   SAFE',103,38,17,white);
    }else if(id==='diner'){
      for(const x of dropX)line(x,68,x,276,2,shade);
      const x=dropX[s.lane],y=67+s.fall*192;
      if(s.hot){
        line(x-13,y-12,x,y+8,23,'#ed4050');line(x,y+8,x+23,y+10,14,'#ed4050');
        line(x-13,y-18,x-10,y-31,7,mint);
      }else{
        box(x-32,y-13,64,24,'#f6ad54',12);box(x-30,y+2,60,8,'#6c3424',3);
        box(x-32,y+11,64,11,'#ee9547',5);
        for(let j=-1;j<=1;j++)dot(x+j*13,y-6,2,white);
      }
      box(dropX[i]-61,264,122,13,mint,6);box(dropX[i]-38,278,76,7,white,3);
      label(s.hits+' / 6   BURGERS',111,27,17,gold);label((3-s.errors)+'   LIVES',650,27,17,red);
    }else if(id==='bikes'){
      box(0,0,760,346,'#24495b');box(72,0,616,346,'#262a43');
      for(const x of [72,688])line(x,0,x,346,7,accent);
      for(const x of [277,483])for(let j=0;j<7;j++)box(x-3,j*68-68+(s.running?t*187%68:0),6,34,grey,2);
      const x=lanes[s.lane],y=37+s.fall*227;
      triangle([x-27,y+22],[x,y-34],[x+27,y+22],'#ff723c');
      box(x-15,y-3,30,7,white);box(x-31,y+20,62,8,'#ffb466',3);
      const u=lanes[i];
      for(const j of [-1,1]){dot(u+j*33,274,22,mint);dot(u+j*33,274,17,navy);}
      for(const [a,b,c,d] of [[-33,0,-12,-28],[-12,-28,2,0],[2,0,-33,0],[2,0,23,-28],[23,-28,-12,-28],[33,0,21,-39]])
        line(u+a,274+b,u+c,274+d,4,gold);
      line(u-25,235,u-9,235,6,white);line(u+13,235,u+27,235,5,white);
      box(30,8,167,37,navy,8);box(561,8,157,37,navy,8);
      label(s.hits+' / 12   PASSED',114,28,17,mint);label((3-s.errors)+'   LIVES',639,28,17,red);
    }
    if(s.done){
      box(0,0,760,346,'#080d22b8');
      card(112,92,536,163,true);
      label(s.won?'★    STAMP EARNED':'TRY AGAIN',380,129,17,accent);
      label(id==='cinema'?endings[s.scene-film.length]:s.won?'Nicely done!':s.hits+' points',380,175,30);
      label('SELECT to replay    •    BACK to leave',380,222,17,grey);
    }else if((id==='diner'||id==='bikes')&&!s.running){
      box(196,130,368,74,'#0e1228ed',13);label('Press SELECT to start',380,168,24,accent);
    }else if(s.flash>0){
      box(241,300,278,42,'#0b1128',10);label(s.message,380,322,18,white);
    }
  }
  function create({close,onStamp}){
    const $=id=>document.getElementById(id),dialog=$('activity-dialog'),g=$('activity-stage').getContext('2d');
    const stamps=new Set();
    let venue,game,audio,beat,lastDraw=0;
    // Short, locally synthesized notes. Audio is enabled on interaction only.
    function unlock(){
      if(!root.AudioContext)return;
      try{
        audio??=new AudioContext();
        if(audio.state==='suspended')audio.resume().catch(()=>{});
      }catch{}
    }
    function sound(hz,duration,track=2){
      if(audio?.state!=='running'||document.hidden)return;
      const wave=audio.createOscillator(),gain=audio.createGain(),t=audio.currentTime;
      wave.type=['sine','triangle','sine','triangle'][track];
      wave.frequency.value=track===1?hz/2:track===3?hz*2:hz;
      if(track===0)wave.frequency.exponentialRampToValueAtTime(44,t+duration*.87);
      gain.gain.setValueAtTime(.001,t);gain.gain.exponentialRampToValueAtTime(.11,t+.008);
      gain.gain.exponentialRampToValueAtTime(.001,t+duration);
      wave.connect(gain);gain.connect(audio.destination);wave.start(t);wave.stop(t+duration+.012);
    }
    function stamp(id){
      if(!stamps.has(id)){
        stamps.add(id);onStamp();
      }
    }
    function draw(){
      const s=game.s;
      const action=s.done?'Replay':s.id==='cafe'&&s.running?'Stop':s.id==='moonlit'&&s.running?'Save':info[s.id][1];
      const badge=stamps.size+' / '+Object.keys(root.ArcadeTown.venues).length+' STAMPS';
      if($('activity-select').textContent!==action)$('activity-select').textContent=action;
      if($('activity-count').textContent!==badge)$('activity-count').textContent=badge;
      paint(g,s,venue.color);
    }
    function restart(){
      game=createGame(venue.id,{sound,stamp});
      if(venue.id==='vinyl'&&beat){
        game.s.grid=beat;
        game.s.won=stamps.has('vinyl');
      }
      lastDraw=0;draw();
    }
    function open(v){
      venue=v;
      $('activity-place').textContent=v.name;
      $('activity-title').textContent=v.game;
      $('activity-guide').textContent=info[v.id][0];
      dialog.style.setProperty('--accent',v.color);
      restart();dialog.showModal();$('activity-select').focus();
    }
    function input(action){
      if(!dialog.open)return;
      if(action==='back'){close(dialog.id);return;}
      unlock();
      if(game.s.done&&action==='select')restart();
      else{game.input(action);draw();}
    }
    function tick(dt){
      if(!dialog.open||!game||game.s.done)return;
      game.tick(dt);lastDraw+=dt;
      if(lastDraw>=1/30||game.s.done){draw();lastDraw=0;}
    }
    for(const button of dialog.querySelectorAll('[data-command]'))button.onclick=()=>input(button.dataset.command);
    dialog.addEventListener('close',()=>{
      if(dialog.open)return;
      if(game?.s.id==='vinyl')beat=game.s.grid;
      game=null;
      if(!document.querySelector('dialog[open]'))$('world').focus({preventScroll:true});
    });
    return {input,open,tick,stamps};
  }
  const api={create,createGame,paint,info};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ArcadeActivities=api;
})(typeof window==='undefined'?globalThis:window);
