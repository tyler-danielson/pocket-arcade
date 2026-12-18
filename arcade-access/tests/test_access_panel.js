'use strict';

// Run with: node --test tests/test_access_panel.js
// The real panel script runs against a minimal DOM and an in-memory API. These
// tests never contact the Pi, Batocera, or a physical controller.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../public/access-panel.js'), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));

function selection(changes = {}) {
  return {token:'selection-1',profile_name:'Child',is_admin:false,
    profiles:[{id:'child',name:'Child',game_count:2}],
    games:[{id:'ten',name:'Game 10',system:'steam',system_name:'Steam',cover_url:'/api/panel/cover/ten'},
      {id:'two',name:'Game 2',system:'nes',system_name:'NES',cover_url:''}], ...changes};
}

async function harness(changes = {}, options = {}) {
  const elements = new Map(), requests = [], intervals = [], failures = new Map();
  let document, failRead = !!options.failRead, clock = 100000;
  class Element {
    constructor(tag) {this.tagName = tag.toUpperCase(); this.children = []; this.dataset = {}; this.attributes = {}; this.hidden = false; this.disabled = false; this.open = false; this.value = ''; this.textContent = ''; this.scrollTop = 0;}
    set id(value) {this._id = value; elements.set(value, this);}
    get id() {return this._id;}
    set innerHTML(html) {
      this.children = [];
      for(const match of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"[^>]*>/g)) {
        const child = new Element(match[1]); child.id = match[2];
        child.hidden = /\bhidden\b/.test(match[0]); this.append(child);
      }
    }
    append(...children) {for(const child of children) {child.parentNode = this; this.children.push(child);}}
    replaceChildren(...children) {this.children = []; this.append(...children);}
    remove() {if(this.parentNode)this.parentNode.children = this.parentNode.children.filter(child => child !== this);}
    setAttribute(name, value) {this.attributes[name] = value;}
    getAttribute(name) {return this.attributes[name];}
    querySelectorAll(selector) {return this.children.flatMap(child => [child, ...child.querySelectorAll('*')]).filter(child => selector === '*' || child.tagName === selector.toUpperCase());}
    showModal() {this.open = true; document.activeElement = this;}
    close() {this.open = false;}
    focus() {if(!this.disabled){document.activeElement = this;if(this.onfocus)this.onfocus();}}
    setSelectionRange(start, end) {this.selectionStart = start; this.selectionEnd = end;}
  }
  const body = new Element('body'), header = new Element('header'); body.append(header);
  document = {body, activeElement:null, createElement:tag => new Element(tag),
    getElementById:id => elements.get(id), querySelector:selector => selector === 'header' ? header : null,
    addEventListener(){}};
  const server = {setup:false, enabled:true, connected:true, context:{id:'child',name:'A profile with a long name'},
    playing:null, pending:null, selection:null, closing:false, profiles:[{id:'child',name:'Child'}], message:'', ...changes};
  const response = (data, ok = true) => ({ok, json:async() => JSON.parse(JSON.stringify(data))});
  let tokenSequence = 0;
  const fetch = async (url, request = {}) => {
    if(request.method !== 'POST') {
      if(url === '/api/public') return response({csrf:'test-csrf'});
      if(url === '/api/panel') {if(failRead)throw new Error('Network unavailable'); return response(server);}
      throw new Error(`Unexpected read: ${url}`);
    }
    const data = JSON.parse(request.body); requests.push({url,data,headers:request.headers});
    if(failures.has(url)) return response({ok:false,message:failures.get(url)}, false);
    if(url === '/api/panel/pin') {
      assert.deepEqual(Object.keys(data), ['pin']);
      server.selection = JSON.parse(JSON.stringify(options.selectionAfterPin || selection()));
    } else if(url === '/api/panel/selection-cancel') {
      assert.equal(data.token, server.selection?.token); server.selection = null;
    } else if(url === '/api/panel/select') {
      assert.equal(data.token, server.selection?.token);
      const items = data.kind === 'profile' ? server.selection.profiles : server.selection.games;
      const target = items.find(item => item.id === data.target); assert(target, 'only a server-authorized target can be selected');
      server.context = {id:target.id,name:target.name};
      if(data.kind === 'game')server.playing = target;
      server.selection = null;
    } else if(url === '/api/panel/lock') {
      server.pending = {token:`token-${++tokenSequence}`,name:'Lock arcade',action:'lock',
        game_name:server.playing?.name || null,playing:!!server.playing};
    } else if(url === '/api/panel/cancel') {
      assert.equal(data.token, server.pending?.token); server.pending = null;
    } else if(url === '/api/panel/confirm') {
      assert.equal(data.token, server.pending?.token); server.pending = null;
      if(server.playing)server.closing = true; else server.context = null;
    } else if(url !== '/api/panel/activity') throw new Error(`Unexpected write: ${url}`);
    return response({ok:true});
  };
  class Clock extends Date {static now() {return clock;}}
  const context = vm.createContext({document, fetch, URL, location:{origin:'http://arcade.test'}, Date:Clock,
    setInterval:callback => intervals.push(callback), console});
  vm.runInContext('window=globalThis;', context);
  vm.runInContext(source, context, {filename:'access-panel.js'});
  await settle();
  const get = id => elements.get(id);
  const poll = async () => {await intervals[0](); await settle();};
  return {get, header, body, document, server, requests, failures, poll,
    failRead:value => {failRead = value;}, advance:milliseconds => {clock += milliseconds;}};
}

test('menu End session requests a token and waits for explicit confirmation', async () => {
  const h = await harness(), lock = h.get('access-lock');
  assert.equal(lock.textContent, 'End session'); assert(!lock.hidden); assert(!lock.disabled);
  assert.equal(lock.parentNode, h.header);
  await lock.onclick();
  assert.deepEqual(h.requests.map(r => r.url), ['/api/panel/lock']);
  assert.equal(h.requests[0].headers['X-CSRF-Token'], 'test-csrf');
  assert.equal(h.server.context.id, 'child', 'request alone does not lock the arcade');
  assert(h.get('access-confirm').open);
  assert.equal(h.get('access-confirm-title').textContent, 'Lock arcade?');
  assert.match(h.get('access-confirm-description').textContent, /PIN or card/);
  assert.doesNotMatch(h.get('access-confirm-description').textContent, /Unsaved/);
  assert.equal(h.get('access-go').textContent, 'Lock Arcade');
  assert.equal(h.document.activeElement, h.get('access-cancel'));
  assert(lock.disabled);
  await h.get('access-go').onclick();
  assert.deepEqual(h.requests.at(-1).data, {token:'token-1'});
  assert.equal(h.requests.at(-1).url, '/api/panel/confirm');
  assert(!h.get('access-confirm').open);
  assert(lock.hidden); assert(lock.disabled);
  assert.equal(h.get('access-badge').textContent, 'ENTER PIN');
});

test('Cancel clears the server token and leaves the menu unlocked', async () => {
  const h = await harness(); await h.get('access-lock').onclick();
  await h.get('access-cancel').onclick();
  assert.deepEqual(h.requests.map(r => [r.url,r.data]), [
    ['/api/panel/lock',{}], ['/api/panel/cancel',{token:'token-1'}],
  ]);
  assert.equal(h.server.context.id, 'child'); assert.equal(h.server.pending, null);
  assert(!h.get('access-confirm').open); assert(!h.get('access-lock').disabled);
});

test('Cancel receives focus after the lock request finishes without stealing later focus', async () => {
  const h = await harness();
  await h.get('access-lock').onclick();
  assert.equal(h.get('access-cancel').disabled, false);
  assert.equal(h.document.activeElement.id, 'access-cancel');
  h.get('access-go').focus(); await h.poll();
  assert.equal(h.document.activeElement.id, 'access-go', 'polling does not reset a deliberate focus change');
});

test('a running-game confirmation names the game, warns about unsaved progress, and Escape cancels', async () => {
  const h = await harness({playing:{name:'King Boo'}}); await h.get('access-lock').onclick();
  assert.equal(h.get('access-confirm-title').textContent, 'Close game and lock arcade?');
  assert.match(h.get('access-confirm-description').textContent, /King Boo/);
  assert.match(h.get('access-confirm-description').textContent, /Unsaved progress/);
  assert.equal(h.get('access-go').textContent, 'Close game and lock');
  let prevented = false;
  await h.get('access-confirm').oncancel({preventDefault(){prevented = true;}});
  assert(prevented); assert.equal(h.requests.at(-1).url, '/api/panel/cancel');
  assert.equal(h.server.playing.name, 'King Boo');
  assert(!h.requests.some(r => r.url === '/api/panel/confirm'));
});

test('confirming a running-game lock sends the token and disables actions while closing', async () => {
  const h = await harness({playing:{name:'Broforce'}}); await h.get('access-lock').onclick();
  await h.get('access-go').onclick();
  assert.equal(h.requests.at(-1).url, '/api/panel/confirm');
  assert.deepEqual(h.requests.at(-1).data, {token:'token-1'});
  assert(h.get('access-lock').disabled);
  assert.equal(h.get('access-lock').textContent, 'End session', 'do not claim locked before closure completes');
  assert(!h.get('access-confirm').open);
});

test('setup and disabled access show an informational dialog without requesting a lock', async () => {
  for(const setup of [true,false]) {
    const h = await harness({setup,enabled:false,context:null});
    assert(!h.get('access-lock').hidden); assert(!h.get('access-lock').disabled);
    await h.get('access-lock').onclick();
    assert(h.get('access-confirm').open);
    assert.equal(h.get('access-confirm-title').textContent, 'Locking is off');
    assert.match(h.get('access-confirm-description').textContent, /access control is turned off/);
    assert.match(h.get('access-confirm-description').textContent, /:8088\/admin/);
    assert(h.get('access-go').hidden);
    assert.equal(h.document.activeElement, h.get('access-cancel'));
    await h.get('access-confirm').oncancel({preventDefault(){}});
    assert(!h.get('access-confirm').open);
    assert.equal(h.requests.length, 0);
    assert.equal(h.get('access-lock').textContent, 'End session');
  }
});

test('already locked, offline, and closing states prevent another lock request', async () => {
  for(const changes of [{context:null},{connected:false},{closing:true}]) {
    const h = await harness(changes);
    assert(h.get('access-lock').disabled); assert.equal(h.get('access-lock').hidden, changes.context === null);
    await h.get('access-lock').onclick(); assert.equal(h.requests.length, 0);
    if(changes.context === null)assert.equal(h.get('access-badge').textContent, 'ENTER PIN');
  }
});

test('request errors are visible outside the unlock overlay and inside an open confirmation', async () => {
  const h = await harness(); h.failures.set('/api/panel/lock', 'Arcade went offline');
  await h.get('access-lock').onclick();
  assert(h.get('access-overlay').hidden);
  assert(!h.get('access-notice').hidden);
  assert.equal(h.get('access-notice').parentNode, h.body);
  assert.equal(h.get('access-notice').textContent, 'Arcade went offline');
  h.failures.clear(); await h.get('access-lock').onclick();
  h.failures.set('/api/panel/confirm', 'Confirmation expired'); await h.get('access-go').onclick();
  assert(!h.get('access-confirm-message').hidden);
  assert.equal(h.get('access-confirm-message').textContent, 'Confirmation expired');
  h.server.pending = null; await h.poll();
  assert(!h.get('access-confirm').open);
  const count = h.requests.length; await h.get('access-go').onclick();
  assert.equal(h.requests.length, count, 'expired tokens cannot be sent again');
  h.advance(6000); await h.poll(); assert(h.get('access-notice').hidden);
});

test('unavailable service disables controls and recovers on the next successful poll', async () => {
  const h = await harness({}, {failRead:true});
  assert(h.get('access-lock').disabled); assert(!h.get('access-notice').hidden);
  await h.get('access-lock').onclick(); assert.equal(h.requests.length, 0);
  h.failRead(false); await h.poll(); assert(!h.get('access-lock').disabled);
  h.failRead(true); await h.poll(); assert(h.get('access-lock').disabled);
});

test('controller status follows USB state rather than artwork or arcade connectivity', async () => {
  const h = await harness({controllers:{state:'connecting',connected:1,total:2}});
  const status = h.get('access-controller-status');
  assert.equal(status.dataset.state, 'connecting');
  assert.equal(status.textContent, 'Connecting controls (1/2)…');
  assert.equal(status.getAttribute('role'), 'status');
  assert.equal(status.getAttribute('aria-live'), 'polite');
  assert.equal(status.parentNode, h.header);
  h.server.controllers = {state:'connected',connected:2,total:2}; await h.poll();
  assert.equal(status.dataset.state, 'connected'); assert.equal(status.textContent, 'Controls connected');
  h.server.controllers = {state:'connecting',connected:0,total:2}; await h.poll();
  assert.equal(status.dataset.state, 'connecting'); assert.match(status.textContent, /0\/2/);
  assert.equal(h.server.connected, true, 'arcade availability alone cannot make USB controllers green');
  assert.equal(h.requests.length, 0, 'status rendering never changes USB ownership or locks the arcade');
});

test('controller status never retains a green result after missing, invalid, or failed checks', async () => {
  const h = await harness({controllers:{state:'connected',connected:2,total:2}});
  const status = h.get('access-controller-status');
  h.failRead(true); await h.poll();
  assert.equal(status.dataset.state, 'unavailable'); assert.equal(status.textContent, 'Checking controls…');
  h.failRead(false); await h.poll(); assert.equal(status.dataset.state, 'connected');
  for(const controllers of [undefined,{state:'unavailable',connected:0,total:2},
    {state:'connected',connected:1,total:2},{state:'connected',connected:0,total:0},
    {state:'connected',connected:'2',total:2}]) {
    h.server.controllers = controllers; await h.poll();
    assert.equal(status.dataset.state, 'unavailable');
    assert.equal(status.textContent, 'Checking controls…');
  }
});

test('controller indicator remains visible on PIN entry without changing keypad focus', async () => {
  const h = await harness({context:null,controllers:{state:'connecting',connected:0,total:2}});
  const header = h.get('access-controller-status'), pin = h.get('access-pin-controller-status');
  assert(!header.hidden); assert(pin.hidden);
  h.get('access-badge').onclick();
  assert(header.hidden); assert(!pin.hidden);
  assert.equal(pin.parentNode, h.get('access-unlock'));
  assert.equal(h.document.activeElement.id, 'access-heading');
  assert.equal(pin.textContent, 'Connecting controls (0/2)…');
  h.server.controllers = {state:'connected',connected:2,total:2}; await h.poll();
  assert.equal(pin.textContent, 'Controls connected');
  assert.equal(h.document.activeElement.id, 'access-heading');
  h.server.context = {id:'child',name:'Child'}; await h.poll();
  assert(!header.hidden); assert(pin.hidden);
  assert.equal(header.textContent, 'Controls connected');
});

test('first play shows download progress and errors until the cabinet clears them', async () => {
  const h = await harness({download:{message:'Downloading Race Night · 42%'}});
  const notice = h.get('access-notice');
  assert(!notice.hidden);
  assert.match(notice.textContent, /42%/);
  h.server.download = {error:'NAS unavailable.'}; await h.poll();
  assert.equal(notice.dataset.kind, 'error');
  assert.equal(notice.textContent, 'NAS unavailable.');
  h.server.download = null; await h.poll();
  assert(notice.hidden);
});

test('neutral-input guidance persists until ready while preserving connected controller status', async () => {
  const message = 'Release the sticks and buttons to continue.';
  const h = await harness({updating:true,input_message:message,controllers:{state:'connected',connected:2,total:2}});
  const notice = h.get('access-notice');
  assert(!notice.hidden); assert.equal(notice.textContent, message);
  assert.equal(notice.dataset.kind, 'readiness');
  assert.equal(h.get('access-controller-status').dataset.state, 'connected');
  h.advance(10000); await h.poll();
  assert(!notice.hidden); assert.equal(notice.textContent, message, 'guidance does not expire while controls are held');
  h.server.updating = false; h.server.input_message = ''; await h.poll();
  assert(notice.hidden); assert.equal(h.get('access-controller-status').dataset.state, 'connected');
});

test('neutral guidance cannot show raw errors and yields to action failures', async () => {
  const message = 'Release the sticks and buttons to continue.';
  const h = await harness({updating:true,input_message:message});
  const notice = h.get('access-notice');
  h.failures.set('/api/panel/lock', 'Could not lock the arcade'); await h.get('access-lock').onclick();
  assert.equal(notice.textContent, 'Could not lock the arcade'); assert.equal(notice.dataset.kind, 'error');
  h.advance(6000); await h.poll(); assert.equal(notice.textContent, message);
  for(const changes of [{input_message:'PRIVATE ERROR DETAIL'},{input_message:message,updating:false},
    {updating:true,enabled:false},{enabled:true,connected:false}]) {
    Object.assign(h.server, changes); await h.poll(); assert(notice.hidden);
  }
});

test('a close request ending with the game still running shows one failure notice', async () => {
  const h = await harness({playing:{name:'Broforce'},closing:true});
  assert(h.get('access-notice').hidden);
  h.server.message = 'Waiting for the game to close'; await h.poll();
  assert(h.get('access-notice').hidden, 'ordinary progress messages do not create notices');
  h.server.closing = false; h.server.message = 'The game is still running. Try closing it again.';
  await h.poll();
  assert(h.get('access-overlay').hidden);
  assert(!h.get('access-notice').hidden);
  assert.equal(h.get('access-notice').textContent, h.server.message);
  assert.equal(h.get('access-lock').textContent, 'End session');
  h.advance(6000); await h.poll();
  assert(h.get('access-notice').hidden, 'an unchanged failure message does not restart the notice');
  h.server.closing = true; await h.poll();
  h.server.closing = false; h.server.playing = null; h.server.message = 'Arcade locked';
  await h.poll();
  assert(h.get('access-notice').hidden, 'a successful close does not create a failure notice');
});

test('existing profile-switch confirmations keep their own description and cancel token', async () => {
  const h = await harness({playing:{name:'NHL 97'}, pending:{token:'switch-token',action:'switch',
    name:'Admin',playing:true,game_name:'NHL 97'}});
  assert.equal(h.get('access-confirm-title').textContent, 'Close game and switch to Admin?');
  assert.match(h.get('access-confirm-description').textContent, /NHL 97/);
  assert.equal(h.get('access-go').textContent, 'Close and continue');
  await h.get('access-cancel').onclick();
  assert.deepEqual(h.requests.map(r => [r.url,r.data]), [['/api/panel/cancel',{token:'switch-token'}]]);
});

test('PIN-only entry leads to two choices while the main arcade remains locked', async () => {
  const h = await harness({context:null});
  assert(h.get('access-overlay').hidden);
  h.get('access-badge').onclick();
  assert(!h.get('access-unlock').hidden);
  assert.equal(h.get('access-profile'), undefined, 'there is no pre-PIN profile dropdown');
  assert.equal(h.get('access-pin-continue').textContent, 'Continue');
  assert(h.get('access-pin-continue').disabled);
  for(const digit of ['1','2','3','4'])await h.get('access-keypad').querySelectorAll('button').find(button => button.textContent === digit).onclick();
  assert.equal(h.get('access-pin').value, '1234');
  await h.get('access-pin-continue').onclick();
  assert.deepEqual(h.requests.map(r => [r.url,r.data]), [['/api/panel/pin',{pin:'1234'}]]);
  assert.equal(h.server.context, null); assert.equal(h.server.playing, null);
  assert(h.get('access-unlock').hidden); assert(!h.get('access-selection').hidden);
  assert(!h.get('access-selection-options').hidden);
  assert.equal(h.get('access-pin').value, '');
  assert.equal(h.document.activeElement.id, 'access-selection-title');
  assert(h.get('access-lock').hidden);
  assert.equal(h.get('access-badge').textContent, 'Choose player or game');
});

test('a restricted PIN shows only its supplied player and games', async () => {
  const h = await harness({context:null,selection:selection(),profiles:[{id:'admin',name:'Admin'},{id:'child',name:'Child'}]});
  h.get('access-choose-profile').onclick();
  const profiles = h.get('access-profile-list').querySelectorAll('button');
  assert.deepEqual(profiles.map(button => button.dataset.choiceId), ['child']);
  assert.match(profiles[0].getAttribute('aria-label'), /Child · 2 games/);
  h.get('access-selection-back').onclick(); h.get('access-choose-game').onclick();
  assert.deepEqual(h.get('access-game-list').querySelectorAll('button').map(button => button.dataset.choiceId), ['two','ten']);
  assert.equal(h.requests.length, 0, 'browsing the chooser does not unlock the arcade');
});

test('an admin can choose any supplied enabled profile, including profiles without a PIN', async () => {
  const h = await harness({context:null,selection:selection({is_admin:true,profile_name:'Admin',profiles:[
    {id:'demo-profile',name:'Demo',game_count:3,has_pin:false},{id:'admin',name:'Admin',game_count:15,has_pin:true},
  ]})});
  h.get('access-choose-profile').onclick();
  const profiles = h.get('access-profile-list').querySelectorAll('button');
  assert.deepEqual(profiles.map(button => button.dataset.choiceId), ['admin','demo-profile']);
  await profiles[1].onclick();
  assert.deepEqual(h.requests.map(r => [r.url,r.data]), [['/api/panel/select',{token:'selection-1',kind:'profile',target:'demo-profile'}]]);
  assert(h.get('access-overlay').hidden);
  assert.equal(h.server.context.name, 'Demo'); assert.equal(h.server.playing, null);
});

test('game search and natural title sorting survive polling and Back without changing permissions', async () => {
  const h = await harness({context:null,selection:selection()});
  h.get('access-choose-game').onclick();
  assert.deepEqual(h.get('access-game-list').querySelectorAll('button').map(button => button.dataset.choiceId), ['two','ten']);
  h.get('access-game-search').value = '  STEAM  '; h.get('access-game-search').oninput();
  const cards = h.get('access-game-list').querySelectorAll('button');
  assert.deepEqual(cards.map(button => button.dataset.choiceId), ['ten']);
  h.get('access-game-list').scrollTop = 55; h.get('access-game-search').focus(); await h.poll();
  assert.equal(h.get('access-game-list').querySelectorAll('button')[0], cards[0]);
  assert.equal(h.get('access-game-list').scrollTop, 55);
  assert.equal(h.document.activeElement.id, 'access-game-search');
  assert.equal(h.get('access-game-search').value, '  STEAM  ');
  h.get('access-selection-back').onclick(); assert(!h.get('access-selection-options').hidden);
  h.get('access-choose-game').onclick();
  assert.deepEqual(h.get('access-game-list').querySelectorAll('button').map(button => button.dataset.choiceId), ['ten']);
  assert.equal(h.server.context, null); assert.equal(h.requests.length, 0);
});

test('game cards retain full accessible titles, load only panel covers, and launch the chosen game', async () => {
  const title = 'A particularly long game title that needs truncation on the touchscreen';
  const h = await harness({context:null,selection:selection({games:[
    {id:'game',name:title,system:'steam',system_name:'Steam',cover_url:'/api/panel/cover/game'},
    {id:'external',name:'External cover',system:'nes',system_name:'NES',cover_url:'https://invalid.example/cover.png'},
  ]})});
  h.get('access-choose-game').onclick();
  const cards = h.get('access-game-list').querySelectorAll('button');
  assert(cards[0].title.includes(title)); assert(cards[0].getAttribute('aria-label').includes(title));
  const image = cards[0].querySelectorAll('img')[0]; assert.equal(image.src, '/api/panel/cover/game');
  image.onerror(); assert.equal(cards[0].querySelectorAll('img').length, 0);
  assert.equal(cards[1].querySelectorAll('img').length, 0);
  await cards[0].onclick();
  assert.deepEqual(h.requests.at(-1).data, {token:'selection-1',kind:'game',target:'game'});
  assert(h.get('access-overlay').hidden);
  h.server.playing = null; h.server.context = null; await h.poll();
  assert(h.get('access-overlay').hidden, 'the public panel returns when the one-game session ends locked');
  assert.equal(h.get('access-badge').textContent, 'ENTER PIN');
});

test('Cancel returns to public browsing and expiry removes stale choices and searches', async () => {
  const h = await harness({context:null,selection:selection()});
  h.get('access-choose-game').onclick();
  const stale = h.get('access-game-list').querySelectorAll('button')[0];
  h.get('access-game-search').value = 'Game'; h.get('access-game-search').oninput();
  await h.get('access-selection-cancel').onclick();
  assert.deepEqual(h.requests.at(-1).data, {token:'selection-1'});
  assert.equal(h.requests.at(-1).url, '/api/panel/selection-cancel');
  assert(h.get('access-overlay').hidden); assert(h.get('access-selection').hidden);
  assert.equal(h.get('access-game-search').value, '');
  const count = h.requests.length; await stale.onclick(); assert.equal(h.requests.length, count);
  h.server.selection = selection({token:'selection-2'}); await h.poll();
  assert(!h.get('access-selection-options').hidden);
  h.get('access-choose-game').onclick(); h.get('access-game-search').value = 'Game 2'; h.get('access-game-search').oninput();
  h.server.selection = null; await h.poll();
  assert(h.get('access-overlay').hidden); assert.equal(h.get('access-game-search').value, '');
  assert.equal(h.get('access-game-list').querySelectorAll('button').length, 0);
});

test('new tokens reset the chooser and stale or removed choices cannot submit', async () => {
  const h = await harness({context:null,selection:selection()});
  h.get('access-choose-game').onclick();
  const stale = h.get('access-game-list').querySelectorAll('button')[0];
  h.get('access-game-search').value = 'Game'; h.get('access-game-search').oninput();
  h.server.selection = selection({token:'different-token'}); await h.poll();
  assert(!h.get('access-selection-options').hidden); assert.equal(h.get('access-game-search').value, '');
  await stale.onclick(); assert.equal(h.requests.length, 0);
  h.get('access-choose-game').onclick();
  const removed = h.get('access-game-list').querySelectorAll('button')[0];
  h.server.selection.games = h.server.selection.games.filter(game => game.id !== removed.dataset.choiceId); await h.poll();
  await removed.onclick(); assert.equal(h.requests.length, 0);
  h.server.enabled = false; await h.poll();
  await removed.onclick(); assert.equal(h.requests.length, 0);
});

test('large game lists can show every match and offline choices cannot submit', async () => {
  const games = Array.from({length:125}, (_,i) => ({id:String(i),name:`Game ${i}`,system:'nes',system_name:'NES',cover_url:''}));
  const h = await harness({context:null,selection:selection({games})});
  h.get('access-choose-game').onclick();
  assert.equal(h.get('access-game-list').querySelectorAll('button').length, 60);
  h.get('access-games-more').onclick(); assert.equal(h.get('access-game-list').querySelectorAll('button').length, 120);
  h.get('access-games-more').onclick(); assert.equal(h.get('access-game-list').querySelectorAll('button').length, 125);
  assert(h.get('access-games-more').hidden);
  h.server.connected = false; await h.poll();
  const card = h.get('access-game-list').querySelectorAll('button')[0]; assert(card.disabled);
  await card.onclick(); assert.equal(h.requests.length, 0);
  await h.get('access-selection-cancel').onclick();
  assert.equal(h.requests.at(-1).url, '/api/panel/selection-cancel', 'local cancellation remains possible with the arcade offline');
});

test('touch search keyboard filters with letters, numbers, and spaces without unlocking', async () => {
  const h = await harness({context:null,selection:selection()});
  h.get('access-choose-game').onclick();
  const input = h.get('access-game-search'), keyboard = h.get('access-search-keyboard');
  const press = key => keyboard.querySelectorAll('button').find(button => button.dataset.key === key).onclick();
  assert(keyboard.hidden); input.onclick(); assert(!keyboard.hidden);
  assert.equal(input.inputMode, 'none', 'the panel does not depend on a native virtual keyboard');
  assert.equal(input.getAttribute('aria-expanded'), 'true');
  assert.equal(h.get('access-selection').dataset.keyboard, 'open');
  for(const key of ['g','a','m','e','Space','1','0'])press(key);
  assert.equal(input.value, 'game 10');
  assert.deepEqual(h.get('access-game-list').querySelectorAll('button').map(button => button.dataset.choiceId), ['ten']);
  assert.equal(h.requests.length, 0); assert.equal(h.server.context, null);
  press('Done'); assert(keyboard.hidden);
  assert.equal(input.value, 'game 10'); assert.equal(input.getAttribute('aria-expanded'), 'false');
  assert.equal(h.document.activeElement.id, 'access-game-list');
  assert.equal(h.get('access-selection').dataset.keyboard, 'closed');
  await h.get('access-game-list').querySelectorAll('button')[0].onclick();
  assert.deepEqual(h.requests.at(-1).data, {token:'selection-1',kind:'game',target:'ten'});
});

test('touch keys replace selected text, edit at the caret, backspace, and clear', async () => {
  const h = await harness({context:null,selection:selection()}); h.get('access-choose-game').onclick();
  const input = h.get('access-game-search'),keyboard = h.get('access-search-keyboard');
  const press = key => keyboard.querySelectorAll('button').find(button => button.dataset.key === key).onclick();
  input.focus(); input.value = 'Game 20'; input.setSelectionRange(5,7);
  press('1'); press('0'); assert.equal(input.value, 'Game 10');
  assert.equal(input.selectionStart, 7); assert.equal(input.selectionEnd, 7);
  input.setSelectionRange(6,6); press('Backspace'); assert.equal(input.value, 'Game 0');
  input.setSelectionRange(0,5); press('Backspace'); assert.equal(input.value, '0');
  input.setSelectionRange(0,0); press('Backspace'); assert.equal(input.value, '0');
  press('Clear'); assert.equal(input.value, ''); assert.equal(input.selectionStart, 0);
  assert.equal(h.get('access-game-list').querySelectorAll('button').length, 2);
  let prevented = false;
  keyboard.querySelectorAll('button')[0].onpointerdown({preventDefault(){prevented = true;}});
  assert(prevented, 'touch keys preserve the input caret instead of moving focus');
});

test('hardware typing and keyboard dismissal work without changing the search on polls', async () => {
  const h = await harness({context:null,selection:selection()}); h.get('access-choose-game').onclick();
  const input = h.get('access-game-search'),keyboard = h.get('access-search-keyboard');
  input.focus(); assert(!keyboard.hidden); assert.notEqual(input.readOnly, true);
  let prevented = false;
  input.onkeydown({key:'G',preventDefault(){prevented = true;}}); assert(!prevented);
  input.value = 'Game 2'; input.setSelectionRange(6,6); input.oninput();
  const card = h.get('access-game-list').querySelectorAll('button')[0]; await h.poll();
  assert.equal(input.value, 'Game 2'); assert(!keyboard.hidden);
  assert.equal(h.get('access-game-list').querySelectorAll('button')[0], card);
  assert.equal(h.document.activeElement.id, 'access-game-search');
  input.onkeydown({key:'Enter',preventDefault(){prevented = true;}});
  assert(prevented); assert(keyboard.hidden); assert.equal(input.value, 'Game 2');
  input.onclick(); assert(!keyboard.hidden);
  input.onkeydown({key:'Escape',preventDefault(){}}); assert(keyboard.hidden);
  assert.equal(h.requests.length, 0);
});

test('Back hides the keyboard; cancellation and expired or replaced selections reset it', async () => {
  const h = await harness({context:null,selection:selection()});
  const input = h.get('access-game-search'),keyboard = h.get('access-search-keyboard');
  const open = () => {h.get('access-choose-game').onclick(); input.onclick();};
  open(); input.value = 'Game'; input.oninput();
  h.get('access-selection-back').onclick(); assert(keyboard.hidden); assert.equal(input.value, 'Game');
  open(); assert(!keyboard.hidden);
  await h.get('access-selection-cancel').onclick(); assert(keyboard.hidden); assert.equal(input.value, '');
  h.server.selection = selection({token:'selection-2'}); await h.poll(); open();
  input.value = 'Game 2'; input.oninput();
  h.server.selection = selection({token:'selection-3'}); await h.poll();
  assert(keyboard.hidden); assert.equal(input.value, '');
  open(); h.server.selection = null; await h.poll();
  assert(keyboard.hidden); assert.equal(input.value, '');
  const key = keyboard.querySelectorAll('button').find(button => button.dataset.key === 'a');
  key.onclick(); assert.equal(input.value, '', 'keys from an expired chooser cannot modify the next screen');
});
