'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

// Exercise the real view changes without connecting to a cabinet.
const source = fs.readFileSync(path.join(__dirname, '../display/pi.js'), 'utf8')
  .split('const events = new EventSource')[0].replace(/^import .*;$/gm, '');

function panel() {
  const noop = () => {}, nodes = {}, events = {};
  const element = () => ({
    dataset:{}, hidden:true, classList:{toggle:noop}, setAttribute:noop,
    getAttribute:noop, querySelector:element,
    addEventListener(type, handler) { this[type] = handler; }
  });
  const context = {
    document:{getElementById:id => nodes[id] ??= element(), querySelector:element, addEventListener:noop},
    window:{addEventListener(type, handler) { events[type] = handler; }},
    navigator:{userAgent:'ArcadeCompanion/'}, matchMedia:() => ({addEventListener:noop}),
    createControls:() => ({setVisible:noop, update:noop}), createLibrary:() => ({setVisible:noop}),
    createFloorMap:() => ({follow:noop, update:noop}), createTownMap:() => ({update:noop}),
    createAttractMode:() => ({follow:noop, update:noop, dismiss:noop}),
    createGameInfo:() => ({show:noop, clear:noop}), SYSTEM_META:{},
    performance:{now:() => 1000}, setTimeout:noop, clearTimeout:noop,
    gameOverride:() => ({logo:'custom.png'}), shareUrl:file => file && '/marquee-art/' + file,
    localUrl:value => value
  };
  const api = vm.runInNewContext(source + `
    arcadeState={active:true,area:'arcade',layout:{town:{locations:[{}]},plans:[{area:'arcade'}]},
      target:{system:'nes',rom:'A game.zip',name:'A game',art:'/art/game'}};
    ({view:()=>currentView, browse:()=>onState({mode:'browse'}),
      walk:(area, target=null)=>{arcadeState={...arcadeState, area, target, tour:'game'};onState({mode:'browse'});},
      play:()=>onState({mode:'game',game:arcadeState.target,art:{kind:'file',url:'/art/running'}})})
  `, context);
  return { ...api, nodes, settings:settings => events['arcade-panel-state']({detail:{settings}}) };
}

test('approaching, playing and exiting the same ROM respect independent display choices', () => {
  const p = panel();
  p.settings({nearby:'marquee', playing:'controls', art_delay_ms:0});
  p.browse();
  assert.equal(p.nodes.art.src,'/marquee-art/custom.png');
  p.nodes.art.error();
  assert.equal(p.nodes.art.src,'/media/marquee/nes/A%20game.zip');
  p.nodes.art.error();
  assert.equal(p.nodes.art.src,'/art/game');
  p.play();
  assert.equal(p.view(),'controls');
  p.settings({nearby:'artwork', playing:'marquee', art_delay_ms:0});
  assert.equal(p.view(),'artwork');
  assert.equal(p.nodes.art.src,'/marquee-art/custom.png');
  p.browse();
  assert.equal(p.nodes.art.src,'/art/game');
  p.settings({nearby:'map', playing:'information'});
  assert.equal(p.view(),'floor');
  p.play();
  assert.equal(p.view(),'information');
});

test('a live change from artwork to logo updates the same pane and preserves manual control', () => {
  const p = panel();
  p.settings({nearby:'artwork', art_delay_ms:0});
  p.browse();
  assert.equal(p.nodes.art.src,'/art/game');
  p.settings({nearby:'marquee', art_delay_ms:0});
  assert.equal(p.nodes.art.src,'/marquee-art/custom.png');
  p.nodes['art-button'].click();
  assert.equal(p.nodes.art.src,'/art/game');
  p.settings({nearby:'information', art_delay_ms:0});
  assert.equal(p.view(),'artwork');
});

test('a tour follows the street and floor, then leaves the art as soon as walking resumes', () => {
  const p = panel();
  p.settings({nearby:'artwork', browse:'floor', art_delay_ms:0});
  p.walk('street');
  assert.equal(p.view(),'town');
  p.walk('arcade');
  assert.equal(p.view(),'floor');
  p.walk('arcade',{system:'nes',rom:'A game.zip',name:'A game',art:'/art/arrived'});
  assert.equal(p.view(),'artwork');
  assert.equal(p.nodes.art.src,'/art/arrived');
  p.walk('arcade');
  assert.equal(p.view(),'floor');
  p.walk('street');
  assert.equal(p.view(),'town');
});

test('the moving bus follows distance around turns and keeps completed bends behind it', () => {
  const script=fs.readFileSync(path.join(__dirname,'../display/pi-map.js'),'utf8')
    .replaceAll('export function ', 'function ');
  const sample=vm.runInNewContext(script+'\nbusPosition');
  const road=[[2,1],[2,9],[6,9],[6,17]];
  const position=t=>JSON.parse(JSON.stringify(sample(road,t)));
  assert.deepEqual(position(0).p,road[0]);
  assert.deepEqual(position(.4).p,road[1]);
  assert.deepEqual(position(.5),{p:[4,9],past:[[2,1],[2,9],[4,9]],ahead:[[4,9],[6,9],[6,17]]});
  assert.deepEqual(position(.9).p,[6,15]);
  assert.deepEqual(position(1).p,road.at(-1));
});

test('the tour keeps the player in the visible map district and leaves manual browsing alone', () => {
  const script = fs.readFileSync(path.join(__dirname,'../display/pi-map.js'),'utf8')
    .replaceAll('export function ', 'function ');
  const nodes = {};
  const element = () => ({
    style:{setProperty(){}}, dataset:{}, children:[], setAttribute(){}, getContext(){},
    before(wrap){nodes.tabs=wrap.children;},after(legend){nodes.legend=legend;},
    querySelector:element, append(...items){this.children.push(...items);}, replaceChildren(){this.children=[];}
  });
  const map = vm.runInNewContext(script+'\ncreateTownMap()', {
    document:{getElementById:key=>nodes[key]??=element(), createElement:element},
    ResizeObserver:class {observe(){}}
  });
  const locations=[['orchard',-60],['arcade',0],['fields',65]].map(([id,y])=>
    ({id,name:id,x:0,y,w:4,h:3,entry:{x:0,y}}));
  const sample=(y,tour)=>map.update({layout:{town:{locations}},area:'street',active:true,
    walkable:true,player:{x:0,y},tour});
  sample(0,{location:'fields'});
  assert.equal(nodes['town-title'].textContent,'arcade');
  sample(51,{location:'fields'});
  assert.equal(nodes['town-title'].textContent,'fields');
  sample(-10,'game');
  assert.equal(nodes['town-title'].textContent,'orchard');
  sample(0,null);
  assert.equal(nodes['town-title'].textContent,'orchard');

  const visit=(floors,x,y)=>map.update({layout:{town:{locations},floors},area:'street',
    active:true,walkable:true,player:{x,y},tour:null});
  const block=[{id:'village',name:'Aspen Terrace',x:-30,y:-18,w:90,h:54}];
  visit(block,10,5);
  assert.equal(nodes['town-title'].textContent,'Aspen Terrace');
  assert.ok(nodes['town-pins'].children.every(pin=>pin.hidden));
  nodes['town-next'].onclick();
  visit(block,11,5);
  assert.notEqual(nodes['town-title'].textContent,'Aspen Terrace');
  visit([{id:'bus',x:0,y:60,w:3,h:1}],2,61);
  assert.equal(nodes['town-title'].textContent,'fields');
  assert.ok(nodes['town-pins'].children.some(pin=>!pin.hidden));

  const follow=(route,status='walking')=>map.update({layout:{town:{locations},floors:[]},
    area:'street',active:true,walkable:true,player:{x:0,y:1},
    walk:{id:'trip',location:'fields',mode:'walk',status,route}});
  const bus={from:[0,3],to:[0,61],progress:.5};
  const ride={phase:'ride',path:[[0,3]],bus,after:[[0,61],[0,65]]};
  follow(ride);
  const tab=nodes.tabs[0].children.find(n=>n.dataset.region==='trip');
  assert.equal(tab.hidden,false);
  assert.equal(nodes.legend.children.map(el=>el.textContent).join(','),'Walk,Bus');
  assert.equal(nodes['town-status'].textContent,'On the bus');
  nodes['town-prev'].onclick();
  follow(ride);
  assert.notEqual(nodes['town-title'].textContent,'fields');
  tab.onclick();
  assert.equal(nodes['town-title'].textContent,'fields');
  follow({phase:'signal',path:ride.after});
  assert.equal(nodes.legend.children.length,1);
  assert.equal(nodes['town-status'].textContent,'Waiting for the walk signal');
  follow(null,'cancelled');
  assert.equal(tab.hidden,true);
  assert.equal(nodes.legend.children.length,0);

  const wander=route=>map.update({layout:{town:{locations},floors:[]},area:'street',
    active:true,walkable:true,player:{x:0,y:1},tour:{location:'fields'},tourRoute:route});
  wander({...ride,bus:{...bus,fromName:'Pine',toName:'Ballfields'}});
  assert.equal(tab.hidden,false);
  assert.equal(nodes['town-title'].textContent,'fields');
  assert.equal(nodes['town-status'].textContent,'On the bus');
  assert.equal(nodes['town-about'].textContent,'Wander · Pine → Ballfields');
  nodes['town-prev'].onclick();
  wander(ride);
  assert.notEqual(nodes['town-title'].textContent,'fields');
  tab.onclick();
  assert.equal(nodes['town-title'].textContent,'fields');
  wander({phase:'walk',path:ride.after});
  assert.equal(nodes.legend.children.length,1);
  wander(null);
  assert.equal(tab.hidden,true);
  assert.equal(nodes.legend.children.length,0);
});
