'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../display/pi-attract.js'), 'utf8')
  .replace(/^import .*;$/m, '').replaceAll('export function ', 'function ');
const games = [
  {id:'one', name:'One', allowed:true}, {id:'two', name:'Two', allowed:false},
  {id:'three', name:'Three', allowed:true},
];
const atCabinet = tour => ({active:true, tour, target:{rom:tour + '.zip'}});

test('one pass covers the library without repeating across a shuffle boundary', () => {
  const rotation = vm.runInNewContext(source + '\nrotation;');
  for (const status of ['locked', 'ready']) {
    for (let i = 0; i < 20; i++) {
      const deck = rotation({access:{status}, games}, 'three');
      assert.notEqual(deck[0].id, 'three');
      assert.deepEqual(Array.from(deck, g => g.id).sort(), status === 'locked'
        ? ['one', 'three', 'two'] : ['one', 'three']);
    }
  }
});

function fixture(items = games, custom = {}) {
  const nodes = {}, actions = [], handlers = {};
  const delays = new Set(), images = [], callbacks = new Map(), video = { play:async () => actions.push("play"), pause:() => actions.push("pause"), removeAttribute(){}, load(){} };
  const element = () => ({
    style: {setProperty() {}}, append(image) { images.push(image); }, replaceChildren() { images.length = 0; },
    contains(image) { return images.includes(image); },
    showModal() { this.open = true; }, close() { this.open = false; },
  });
  const style = {setProperty(key,value){this[key]=value;},removeProperty(key){delete this[key];}};
  const dom = {body:{style}, createElement:type => { assert.equal(type, "video"); return video; }, getElementById: id => nodes[id] ??= element(), querySelector: () => null,
    addEventListener: (name, callback) => { handlers[name] = callback; }};
  let clock = 0, playing = false;
  const access = {version:'initial', status:'ready', collection:0};
  const state = {access, settings:{attract_seconds:120, brightness:30}, idle:120};
  const launch = vm.runInNewContext(source + '\ncreateAttractMode;', {
    document:dom, window:dom, Image:class {}, AbortController, performance:{now:() => clock},
    setTimeout: (callback, delay) => { callbacks.set(delay,callback); delays.add(delay); return delay; },
    clearTimeout: delay => delays.delete(delay), gameOverride:() => custom, shareUrl:value => value || '',
    matchMedia:() => ({matches:false}),
    fetch:async (url, opts) => {
      if (url.startsWith('/meta/')) {
        actions.push('meta');
        return {ok:true, json:async () => ({media:{video:true}})};
      }
      assert.equal(url, '/api/panel/library');
      assert.equal(opts.method, undefined);
      actions.push('read');
      return {ok:true, json:async () => ({access, games:items})};
    },
  });
  const panel = launch({blocked:() => playing, home:() => actions.push('home'),
    explore:(id,version) => actions.push([id,version]), config:() => ({})});
  return {nodes, style, actions, handlers, state, panel, delays, images, callbacks, video,
    async poll(overrides = {}, running = false) {
      playing = running;
      clock += 120000;
      panel.update({...state, ...overrides});
      await new Promise(resolve => setImmediate(resolve));
    }};
}

test('no idle slide during play, PIN entry, setup, offline, disabled or recent input', async () => {
  const f = fixture();
  await f.poll({}, true);
  for (const params of [{busy:true}, {access:{status:'starting'}}, {access:{status:'offline'}},
    {access:{status:'setup'}}, {settings:{attract_seconds:0}}, {idle:119}]) await f.poll(params);
  assert.deepEqual(f.actions, []);
});

test('an idle panel only reads the catalog and movement or a profile change dismisses it', async () => {
  const f = fixture();
  await f.poll();
  assert.deepEqual(f.actions, ['read', 'home']);
  assert.equal(f.nodes.attract.open, true);
  f.handlers['arcade-activity']();
  assert.equal(f.nodes.attract.open, false);
  await f.poll();
  await f.poll({access:{...f.state.access, version:'changed'}});
  assert.equal(f.nodes.attract.open, false);
  assert.equal(f.actions.length, 4);
});

test('only a deliberate tap requests game details and it retains the access version', async () => {
  const f = fixture();
  await f.poll();
  f.handlers.pointerdown();
  f.handlers.pointerup();
  f.nodes['featured-open'].onclick();
  assert.equal(f.nodes.attract.open, false);
  assert.equal(f.actions.length, 3);
  assert.ok(['one','three'].includes(f.actions[2][0]));
  assert.equal(f.actions[2][1], 'initial');
});

test('a linked floor controls each slide until the trip ends, with no separate shuffle', async () => {
  const f = fixture(), follow = tour => f.panel.follow(tour ? atCabinet(tour) : {active:true, tour});
  follow(null);
  await f.poll();
  assert.deepEqual(f.actions, []);
  follow('three');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(f.nodes['featured-title'].textContent, 'Three');
  await f.poll();
  follow('three');
  assert.deepEqual(f.actions, ['read','home']);
  follow('one');
  assert.equal(f.nodes['featured-title'].textContent, 'One');
  assert.deepEqual(f.actions, ['read','home']);
  follow(null);
  assert.equal(f.nodes.attract.open, false);
  await f.poll();
  assert.equal(f.nodes.attract.open, false);
});

test('town stops and cabinet approaches stay on the map until arrival, then departure restores it', async () => {
  const f = fixture();
  f.panel.follow({active:true, tour:{location:'bridge'}});
  await f.poll();
  f.panel.follow({active:true, tour:{location:'pizza'}});
  f.panel.follow({active:true, tour:'three', target:null});
  await f.poll();
  assert.deepEqual(f.actions, ['home']);
  assert.equal(f.images.length,0);
  assert.ok(Number(f.style['--map-dim'])>0);
  f.panel.follow(atCabinet('three'));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(f.nodes['featured-title'].textContent,'Three');
  assert.equal(f.nodes.attract.open,true);
  assert.equal(f.style['--map-dim'],undefined);
  f.panel.follow({active:true, tour:'one', target:null});
  assert.equal(f.nodes.attract.open,false);
  assert.equal(f.images.length,0);
  assert.deepEqual(f.actions,['home','read','home','home']);
  f.panel.follow({active:true, tour:{location:'market'}});
  await f.poll();
  assert.equal(f.nodes.attract.open,false);
  assert.equal(f.actions.length,4);
  assert.ok(Number(f.style['--map-dim'])>0);
  f.handlers.pointerdown();
  assert.equal(f.style['--map-dim'],undefined);
});

test('departure cancels late artwork and delayed previews even with rotating slides enabled', async () => {
  const f=fixture([{...games[0],system:'snes',rom:'One.zip'}],{video:'one.mp4'});
  f.state.settings.match_cabinet=false;
  const walking={active:true,tour:'one',target:null};
  f.panel.follow(walking);
  await f.poll();
  assert.deepEqual(f.actions,['home']);
  f.panel.follow(atCabinet('one'));
  f.panel.follow(walking);
  await new Promise(resolve=>setImmediate(resolve));
  assert.ok(!f.nodes.attract.open);
  assert.equal(f.images.length,0);
  f.panel.follow(atCabinet('one'));
  await f.poll();
  assert.equal(f.nodes.attract.open,true);
  const start=f.callbacks.get(4000);
  f.panel.follow({active:true,tour:{location:'bridge'}});
  start();
  assert.ok(!f.actions.includes('play'));
  assert.equal(f.images.length,0);
  assert.equal(f.nodes.attract.open,false);
});

test('a profile never sees a restricted destination or a random substitute', async () => {
  const f = fixture();
  f.panel.follow(atCabinet('two'));
  await f.poll();
  assert.deepEqual(f.actions, ['read']);
  assert.ok(!f.nodes.attract.open);
  f.panel.follow(atCabinet('one'));
  await f.poll();
  assert.equal(f.nodes.attract.open, true);
  f.nodes['featured-open'].onclick();
  assert.deepEqual(f.actions.at(-1), ['one', 'initial']);
  assert.equal(f.nodes.attract.open, false);
  f.panel.follow(atCabinet('three'));
  assert.equal(f.nodes.attract.open, false, 'A stale heartbeat cannot undo a touch');
});

test('public tour art matches locked cabinets without asking for any grant', async () => {
  const f = fixture();
  f.state.access.status = 'locked';
  f.panel.follow(atCabinet('two'));
  await f.poll();
  assert.equal(f.nodes['featured-title'].textContent, 'Two');
  f.panel.follow(null);
  assert.equal(f.nodes.attract.open, false);
  assert.deepEqual(f.actions, ['read', 'home']);
});

test('slide duration and matching cabinet visits can change during a live tour', async () => {
  const f = fixture();
  f.panel.follow(atCabinet('one'));
  await f.poll();
  assert.equal(f.nodes['featured-title'].textContent, 'One');
  assert.equal(f.delays.has(12000), false);
  const settings = {...f.state.settings, slide_seconds:20, match_cabinet:false};
  await f.poll({settings});
  assert.equal(f.delays.has(20000), true);
  assert.equal(f.delays.has(12000), false);
  const first = f.nodes['featured-title'].textContent;
  f.panel.follow(atCabinet(first === 'One' ? 'three' : 'one'));
  assert.equal(f.nodes['featured-title'].textContent,first);
  await f.poll({settings:{...settings, match_cabinet:true}});
  assert.notEqual(f.nodes['featured-title'].textContent,first);
  assert.equal(f.delays.has(20000), false);
  f.panel.follow({active:true, tour:null});
  assert.equal(f.nodes.attract.open, false);
});

test('the daily slide stays eligible, yields to a live cabinet and updates at midnight', async () => {
  const f = fixture(games.map(game => ({...game, systemName:'Arcade'})));
  const today = id => ({settings:{...f.state.settings, daily_game:id}});
  await f.poll(today('three'));
  assert.equal(f.nodes['featured-title'].textContent, 'Three');
  assert.equal(f.nodes['featured-system'].textContent, 'Game of the day · Arcade');
  f.panel.follow(atCabinet('one'));
  assert.equal(f.nodes['featured-title'].textContent,'One');
  assert.equal(f.nodes['featured-system'].textContent,'Arcade');
  await f.poll(today('one'));
  assert.equal(f.nodes['featured-system'].textContent,'Game of the day · Arcade');
  f.panel.follow({active:false});
  await f.poll(today('two'));
  assert.notEqual(f.nodes['featured-title'].textContent, 'Two');
  assert.equal(f.nodes['featured-system'].textContent,'Arcade');
});

test('marquee mode falls back to art and still images skip preview requests', async () => {
  const f = fixture([{...games[0], system:'snes', rom:'One (USA).zip'}]);
  const settings = {...f.state.settings, attract_media:'marquee'};
  await f.poll({settings});
  assert.equal(f.images[0].src,'/media/marquee/snes/One%20(USA).zip');
  f.images[0].onerror();
  assert.equal(f.images[0].src,'/art/snes/One%20(USA).zip');
  await f.poll({settings:{...settings, attract_media:'artwork'}});
  assert.equal(f.images[0].src,'/art/snes/One%20(USA).zip');
  assert.deepEqual(f.actions,['read','home','read','home']);
  assert.equal(f.delays.has(4000),false);
});

test('a missed panel heartbeat immediately clears pinned media and can recover', async () => {
  const f = fixture();
  f.panel.follow(atCabinet('one'));
  await f.poll({settings:{...f.state.settings, attract_media:'artwork', slide_seconds:15}});
  assert.equal(f.nodes.attract.open, true);
  f.panel.update(null);
  assert.equal(f.nodes.attract.open, false);
  assert.equal(f.images.length, 0);
  await f.poll();
  assert.equal(f.nodes['featured-title'].textContent,'One');
  assert.equal(f.nodes.attract.open, true);
});

test('signed-out cabinet and rotation show only art, even with a custom trailer', async () => {
  for (const pinned of [false, true]) {
    for (const custom of [{}, {video:'doom.mp4', showVideo:true}]) {
      const f = fixture([{id:'doom', system:'dos', rom:'Doom.zip', name:'Doom', allowed:false}], custom);
      f.state.access.status = 'locked';
      if (pinned) f.panel.follow(atCabinet('doom'));
      await f.poll();
      assert.equal(f.nodes['featured-title'].textContent,'Doom');
      assert.equal(f.images[0].src,'/art/dos/Doom.zip');
      assert.deepEqual(f.actions,['read','home']);
      assert.equal(f.delays.has(4000),false);
    }
  }
});

test('approved previews play and are revoked on a player change or stalled heartbeat', async () => {
  for (const custom of [{}, {video:'custom.mp4'}]) {
    const f = fixture([{id:'doom', system:'dos', rom:'Doom.zip', allowed:true}], custom);
    f.panel.follow(atCabinet('doom'));
    await f.poll();
    const start = f.callbacks.get(4000);
    start();
    assert.equal(f.actions.at(-1),'play');
    assert.equal(f.video.src, custom.video || '/media/video/dos/Doom.zip');
    if (custom.video) f.callbacks.get(5000)();
    else await f.poll({access:{...f.state.access,version:'kid'}});
    assert.equal(f.actions.at(-1),'pause');
    start();
    assert.equal(f.actions.at(-1),'pause');
    assert.equal(f.images.length,0);
  }
});

test('a library clip plays muted only on arrival for a player with access, then stops on departure', async () => {
  const item = {id:'one', system:'snes',rom:'One Two.sfc', allowed:true, previewVideo:true};
  const f = fixture([item], {video:'other.mp4'});
  f.panel.follow({active:true, tour:'one', target:null});
  await f.poll();
  assert.ok(!f.delays.has(1000));
  f.panel.follow(atCabinet('one'));
  await f.poll();
  const start = f.callbacks.get(1000);
  start();
  assert.equal(f.video.muted,true);
  assert.equal(f.video.src,'/media/video/snes/One%20Two.sfc');
  assert.equal(f.actions.at(-1),'play');
  f.panel.follow({active:true, tour:'one', target:null});
  assert.deepEqual(f.actions.slice(-2),['pause','home']);
  start();
  assert.deepEqual(f.actions.slice(-2),['pause','home']);
  assert.equal(f.images.length,0);
  for (const status of ['locked','ready']) {
    const blocked = fixture([{...item, allowed:false}]);
    blocked.state.access.status = status;
    blocked.panel.follow(atCabinet('one'));
    await blocked.poll();
    assert.ok(!blocked.delays.has(1000) && !blocked.actions.includes('play'));
  }
});
