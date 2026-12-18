'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../public/touch-display.js'), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));

async function harness(options = {}) {
  let now = 100000, fail = false, deferOff = false, deferred = null;
  const handlers = new Map(), timers = [], requests = [], elements = [];
  const focused = {id: 'existing-pin-or-modal'};
  const document = {documentElement: {dataset: {}}, activeElement: focused,
    body: {append: element => elements.push(element)},
    createElement: () => ({hidden: false, dataset: {}, attributes: {},
      setAttribute(name, value) {this.attributes[name] = value;},
      showPopover() {this.popoverOpen = true;}, hidePopover() {this.popoverOpen = false;}})};
  const fetch = async (url, request) => {
    const entry = {url, ...request, awake: JSON.parse(request.body).awake,
      shielded: elements[0] && !elements[0].hidden, asleep: document.documentElement.dataset.touchDisplayAsleep};
    requests.push(entry);
    if (fail) throw new Error('Unavailable');
    if (deferOff && !entry.awake) {
      await new Promise(resolve => {deferred = resolve;});
    }
    return {ok: true, json: async () => ({ok: true, available: options.available !== false, awake: entry.awake})};
  };
  class Clock extends Date {static now() {return now;}}
  const context = vm.createContext({document, fetch, location: {hostname: options.hostname || '127.0.0.1'},
    Date: Clock, AbortSignal: {timeout: () => ({})}, console,
    PointerEvent: function(){},
    setInterval: callback => timers.push(callback),
    addEventListener(type, callback, settings) {
      if (!handlers.has(type)) handlers.set(type, []);
      handlers.get(type).push({callback, settings});
    }});
  vm.runInContext('window=globalThis;', context);
  vm.runInContext(source, context, {filename: 'touch-display.js'});
  await settle();
  function dispatch(type, fields = {}) {
    const event = {type, pointerId: 1, pointerType: 'touch', cancelable: true, prevented: false, stopped: false,
      preventDefault() {this.prevented = true;}, stopImmediatePropagation() {this.stopped = true;}, ...fields};
    for (const {callback} of handlers.get(type) || []) {
      callback(event);
      if (event.stopped) break;
    }
    return {event, reachesUnderlyingButton: !event.stopped};
  }
  return {document, focused, requests, dispatch, get shield() {return elements[0];},
    async advance(ms) {now += ms; for (const timer of timers) timer(); await settle();},
    async fail(value) {fail = value; await settle();},
    deferOff(value) {deferOff = value;},
    async finishOff() {deferred(); await settle();},
  };
}

test('LAN admin previews neither create a wake shield nor control physical brightness', async () => {
  const h = await harness({hostname: 'arcadecompanion.local'});
  await h.advance(60000);
  assert.equal(h.requests.length, 0);
  assert.equal(h.shield, undefined);
});

test('unsupported backlight stays visible and probes only at a bounded interval', async () => {
  const h = await harness({available: false});
  await h.advance(10000);
  assert.equal(h.requests.length, 1);
  await h.advance(30000);
  assert.equal(h.requests.length, 2);
  assert.equal(h.shield.hidden, true);
  assert(h.requests.every(r => r.awake));
});

test('30 seconds of no touch installs a black shield before requesting backlight off', async () => {
  const h = await harness();
  await h.advance(29900);
  assert.equal(h.shield.hidden, true);
  await h.advance(100);
  assert.equal(h.shield.hidden, false);
  assert.equal(h.shield.popoverOpen, true);
  const off = h.requests.at(-1);
  assert.equal(off.awake, false);
  assert.equal(off.shielded, true);
  assert.equal(off.asleep, 'true');
  assert(h.requests.every(r => r.url === '/api/panel/display'));
  assert.equal(h.document.activeElement, h.focused);
});

test('first waking gesture and compatibility click are consumed, next tap works', async () => {
  const h = await harness();
  await h.advance(30000);
  const down = h.dispatch('pointerdown');
  assert.equal(down.reachesUnderlyingButton, false);
  assert.equal(down.event.prevented, true);
  await settle();
  assert.equal(h.requests.at(-1).awake, true);
  assert.equal(h.shield.dataset.waking, 'true');
  assert.equal(h.dispatch('pointerup').reachesUnderlyingButton, false);
  assert.equal(h.dispatch('click').reachesUnderlyingButton, false);
  await h.advance(249);
  assert.equal(h.dispatch('click').reachesUnderlyingButton, false);
  await h.advance(51);
  assert.equal(h.shield.hidden, true);
  assert.equal(h.dispatch('pointerdown').reachesUnderlyingButton, true);
  assert.equal(h.dispatch('pointerup').reachesUnderlyingButton, true);
  assert.equal(h.dispatch('click').reachesUnderlyingButton, true);
  assert.equal(h.document.activeElement, h.focused);
});

test('held contacts prevent sleep and every waking finger must release', async () => {
  const h = await harness();
  h.dispatch('pointerdown');
  await h.advance(60000);
  assert.equal(h.shield.hidden, true);
  h.dispatch('pointerup');
  await h.advance(30000);
  h.dispatch('pointerdown', {pointerId: 1});
  h.dispatch('pointerdown', {pointerId: 2});
  h.dispatch('pointerup', {pointerId: 1});
  await h.advance(2000);
  assert.equal(h.shield.hidden, false);
  h.dispatch('pointerup', {pointerId: 2});
  await h.advance(300);
  assert.equal(h.shield.hidden, true);
});

test('mouse hover and keys cannot wake or operate the sleeping panel', async () => {
  const h = await harness();
  await h.advance(30000);
  h.dispatch('pointermove', {pointerType: 'mouse'});
  assert.equal(h.dispatch('keydown', {key: 'Enter'}).reachesUnderlyingButton, false);
  assert.equal(h.document.documentElement.dataset.touchDisplayAsleep, 'true');
  assert.equal(h.requests.at(-1).awake, false);
});

test('a delayed off response cannot override a new wake and requests stay serialized', async () => {
  const h = await harness();
  h.deferOff(true);
  await h.advance(30000);
  assert.equal(h.requests.length, 2);
  h.dispatch('pointerdown');
  await settle();
  assert.equal(h.requests.length, 2);
  await h.finishOff();
  assert.equal(h.requests.length, 3);
  assert.equal(h.requests.at(-1).awake, true);
  assert.equal(h.document.documentElement.dataset.touchDisplayAsleep, 'false');
});

test('failed off requests fail awake, clear the black mask and try an explicit wake', async () => {
  const h = await harness();
  await h.fail(true);
  await h.advance(30000);
  assert.equal(h.shield.hidden, true);
  assert.equal(h.document.documentElement.dataset.touchDisplayAsleep, 'false');
  assert.equal(h.requests.at(-1).awake, true);
  const count = h.requests.length;
  await h.advance(100);
  assert.equal(h.requests.length, count);
  await h.fail(false);
  await h.advance(1000);
  assert.equal(h.requests.at(-1).awake, true);
});

test('leaving the page sends a best-effort wake without touching profile activity', async () => {
  const h = await harness();
  await h.advance(30000);
  h.dispatch('pagehide');
  await settle();
  assert.equal(h.requests.at(-1).awake, true);
  assert.equal(h.requests.at(-1).keepalive, true);
  const count = h.requests.length;
  await h.advance(30000);
  assert.equal(h.requests.length, count);
});
