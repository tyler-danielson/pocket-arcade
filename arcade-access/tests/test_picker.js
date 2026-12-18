'use strict';

// Run with: node --test tests/test_picker.js
// Exercise the shipped admin script and its event handlers with a small DOM stub.
// No browser, network, packages, or live arcade configuration are required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../public/admin.js'), 'utf8');
const bootstrap = source.lastIndexOf('\ninitialize().catch(');
assert(bootstrap > 0, 'Locate the automatic network/polling bootstrap before evaluating admin.js');

function game(id, changes = {}) {
  return {id, name:`Game ${id}`, system:'nes', system_name:'NES', present:true,
    relative:`${id}.rom`, age_min:null, age_label:'Unrated', cover_url:'', ...changes};
}

function harness(games, selected = []) {
  let document;
  class Element {
    constructor(tag = 'div') {
      this.tagName = tag.toUpperCase(); this.children = []; this.dataset = {};
      this.attributes = {}; this.value = ''; this.defaultValue = ''; this.textContent = '';
      this.hidden = false; this.checked = false; this.defaultChecked = false;
      this.scrollTop = 0; this.className = ''; this.classList = {toggle(){}};
    }
    append(...children) { for (const child of children) {child.parentNode = this; this.children.push(child);} }
    replaceChildren(...children) { this.children = []; this.append(...children); }
    setAttribute(name, value) { this.attributes[name] = value; }
    getAttribute(name) { return this.attributes[name]; }
    contains(target) { return this === target || this.children.some(child => child.contains(target)); }
    querySelectorAll(selector) {
      const descendants = this.children.flatMap(child => [child, ...child.querySelectorAll('*')]);
      if (selector === '*') return descendants;
      return descendants.filter(child => child.tagName === 'INPUT' &&
        (selector === 'input' || (selector === 'input[type=checkbox]' && child.type === 'checkbox')));
    }
    focus() { document.activeElement = this; }
    scrollIntoView() {}
    remove() { if(this.parentNode)this.parentNode.children = this.parentNode.children.filter(child => child !== this); }
    reset() { for(const child of this.querySelectorAll('*')) {child.value = child.defaultValue; child.checked = child.defaultChecked;} }
  }
  const elements = new Map();
  const get = id => {
    if (!elements.has(id)) {
      const element = new Element();
      element.elements = new Proxy({}, {get(fields, name) {
        if(!fields[name]) {fields[name] = new Element('input'); fields[name].name = name;}
        return fields[name];
      }});
      elements.set(id, element);
    }
    return elements.get(id);
  };
  document = {activeElement:null, hidden:false, getElementById:get,
    createElement:tag => new Element(tag), createElementNS:(_,tag) => new Element(tag), querySelectorAll:() => []};
  const form = get('profile-form');
  form.append(...['id','name','pin','enabled','all_games','login_destination'].map(name => form.elements[name]));
  form.elements.enabled.type = form.elements.all_games.type = 'checkbox';
  form.elements.enabled.defaultChecked = true;
  form.elements.login_destination.defaultValue = 'all_games';
  for (const id of ['profile-search','profile-system','profile-age','profile-selection','profile-sort']) form.append(get(id));
  get('profile-sort').defaultValue = 'title';
  form.append(get('profile-games'));
  const profile = {id:'child', name:'Child', games:selected, enabled:true, all_games:false};
  const server = {games, profiles:[profile], cards:[], history:[], connected:true,
    enabled:false, context:null, playing:null, settings:{idle_seconds:60},
    reader:{message:'Reader ready'}, agent:{preflight:{ready:true}}};
  const requests = [];
  class FormDataStub {
    constructor(target) {this.values = Object.values(target.elements).filter(input => input.name && !input.disabled && (input.type !== 'checkbox' || input.checked)).map(input => [input.name,input.value]);}
    [Symbol.iterator]() {return this.values[Symbol.iterator]();}
  }
  const window = {createGameLibrary:()=>({setVisible(){}}),addEventListener(){}};
  const context = vm.createContext({document, window, console, __server:server, __profile:profile,
    __requests:requests, __saveError:null, FormData:FormDataStub, setTimeout:() => 0, clearTimeout(){}});
  vm.runInContext(source.slice(0, bootstrap), context, {filename:'admin.js'});
  vm.runInContext(`api=async(path,data)=>{
    if(data!==undefined){
      __requests.push({path,data});if(__saveError)throw new Error(__saveError);
      if(path==='/api/admin/settings')Object.assign(__server.settings,data);
      if(path==='/api/admin/profiles'){const saved={...data,id:data.id||'new-profile'},index=__server.profiles.findIndex(profile=>profile.id===saved.id);if(index<0)__server.profiles.push(saved);else __server.profiles[index]=saved;}
      return {ok:true};
    }
    return __server;
  }; snapshot=__server; editProfile(__profile);`, context);
  const evaluate = expression => vm.runInContext(expression, context);
  const selectedIds = () => Array.from(evaluate('[...editingGames]')).sort();
  const checkboxes = () => get('profile-games').querySelectorAll('input');
  const shownIds = () => checkboxes().map(input => input.dataset.gameId);
  const filter = (id, value) => {
    const element = get(id); element.value = value;
    (id === 'profile-search' ? element.oninput : element.onchange)();
  };
  return {get, form, server, context, evaluate, selectedIds, checkboxes, shownIds, filter, document, requests};
}

test('missing selected games remain named, visible, and selected; full titles remain accessible', () => {
  const title = 'A very long game title that will be visually truncated in a compact card';
  const h = harness([game('long', {name:title, cover_url:'/api/admin/cover/long'})], ['long','removed']);
  assert.deepEqual(h.shownIds(), ['long','removed']);
  const [long, missing] = h.checkboxes();
  assert(long.getAttribute('aria-label').includes(title));
  assert(long.parentNode.title.includes(title));
  const image = long.parentNode.querySelectorAll('*').find(el => el.tagName === 'IMG');
  assert.equal(image.src, '/api/admin/cover/long');
  image.onerror();
  assert(!long.parentNode.querySelectorAll('*').some(el => el.tagName === 'IMG'));
  assert(long.parentNode.querySelectorAll('*').some(el => el.textContent === 'No cover'));
  assert(missing.checked);
  assert(missing.getAttribute('aria-label').includes('Missing game'));
  assert(missing.parentNode.title.includes('removed'));
  h.filter('profile-age', '3');
  assert.deepEqual(h.shownIds(), []);
  assert.deepEqual(h.selectedIds(), ['long','removed']);
});

test('age limits include only known minimum ages; unrated and invalid ages stay separate', () => {
  const ages = [0,3,7,10,12,13,16,17,18,null,undefined,-1,'7'];
  const h = harness(ages.map((age, i) => game(String(i), {age_min:age})), ['8','9']);
  for(const limit of [3,7,10,12,13,16,17,18]) {
    h.filter('profile-age', String(limit));
    const expected = ages.flatMap((age,i) => Number.isInteger(age) && age >= 0 && age <= limit ? [String(i)] : []);
    assert.deepEqual(h.shownIds(), expected, `maximum age ${limit}`);
    assert.deepEqual(h.selectedIds(), ['8','9'], 'filtering never changes permissions');
  }
  h.filter('profile-age', 'unrated');
  assert.deepEqual(h.shownIds(), ['9','10','11','12']);
  h.filter('profile-age', '');
  assert.equal(h.shownIds().length, ages.length);
});

test('title, system, age, and selected-first sorts produce predictable visible order', () => {
  const h = harness([
    game('ten', {name:'Game 10', system:'steam', system_name:'Steam', age_min:7}),
    game('two', {name:'Game 2', age_min:3}),
    game('one', {name:'Game 1', system:'steam', system_name:'Steam'}),
  ], ['ten']);
  assert.deepEqual(h.shownIds(), ['one','two','ten']);
  h.filter('profile-sort', 'system'); assert.deepEqual(h.shownIds(), ['two','one','ten']);
  h.filter('profile-sort', 'age'); assert.deepEqual(h.shownIds(), ['two','ten','one']);
  h.filter('profile-sort', 'selected'); assert.deepEqual(h.shownIds(), ['ten','one','two']);
  h.filter('profile-selection', 'selected'); assert.deepEqual(h.shownIds(), ['ten']);
  h.filter('profile-selection', 'unselected'); assert.deepEqual(h.shownIds(), ['one','two']);
});

test('search and system filters combine; editing visible games preserves hidden selections', () => {
  const h = harness([
    game('nes', {name:'Mario NES'}),
    game('steam', {name:'Mario Steam', system:'steam', system_name:'Steam'}),
    game('other', {name:'Other NES'}),
  ], ['nes','steam','other']);
  h.filter('profile-search', '  MARIO  ');
  h.filter('profile-system', 'nes');
  assert.deepEqual(h.shownIds(), ['nes']);
  const input = h.checkboxes()[0]; input.checked = false; input.onchange();
  assert.deepEqual(h.selectedIds(), ['other','steam']);
  h.get('reset-picker').onclick();
  assert.equal(h.shownIds().length, 3);
  assert.deepEqual(h.selectedIds(), ['other','steam']);
  h.form.elements.all_games.checked = true; h.form.elements.all_games.onchange();
  assert(h.get('allowlist').hidden);
  h.form.elements.all_games.checked = false; h.form.elements.all_games.onchange();
  assert(!h.get('allowlist').hidden);
  assert.deepEqual(h.selectedIds(), ['other','steam']);
});

test('bulk actions affect all matches beyond the display limit and preserve unmatched games', () => {
  const games = Array.from({length:305}, (_,i) => game(String(i), i%2 ? {} : {system:'steam',system_name:'Steam'}));
  const h = harness(games, ['0','removed']);
  assert.equal(h.checkboxes().length, 120);
  assert.equal(h.get('profile-more').hidden, false);
  h.filter('profile-system', 'nes');
  assert.equal(h.checkboxes().length, 120);
  h.get('select-matching').onclick();
  const matches = games.filter(g => g.system === 'nes').map(g => g.id);
  assert.deepEqual(h.selectedIds(), ['0','removed',...matches].sort());
  assert(h.get('select-matching').disabled);
  h.get('clear-matching').onclick();
  assert.deepEqual(h.selectedIds(), ['0','removed']);
  h.get('reset-picker').onclick(); h.get('select-matching').onclick();
  assert.equal(h.selectedIds().length, 306);
  assert.equal(h.checkboxes().length, 120);
  h.get('profile-more').onclick(); assert.equal(h.checkboxes().length, 240);
  h.get('profile-more').onclick(); assert.equal(h.checkboxes().length, 306);
  assert(h.get('profile-more').hidden);
  h.get('clear-matching').onclick();
  assert.deepEqual(h.selectedIds(), []);
  assert(h.get('clear-matching').disabled);
});

test('polling preserves unsaved fields, filters, selections, scroll, and checkbox focus', async () => {
  const h = harness([game('a'),game('b'),game('c')], ['a']);
  h.form.elements.name.value = 'Unsaved profile name'; h.form.elements.pin.value = '123456';
  h.form.elements.enabled.checked = false;
  const extra = h.checkboxes().find(input => input.dataset.gameId === 'b');
  extra.checked = true; extra.onchange();
  h.filter('profile-system', 'nes'); h.filter('profile-selection', 'selected');
  h.get('profile-games').scrollTop = 97;
  const original = h.checkboxes()[0]; original.focus();
  await h.evaluate('refresh()');
  assert.equal(h.checkboxes()[0], original, 'unchanged catalog leaves existing cards in place');
  h.server.games = [game('a', {name:'Updated artwork title'}),game('d')];
  await h.evaluate('refresh()');
  assert.equal(h.form.elements.name.value, 'Unsaved profile name');
  assert.equal(h.form.elements.pin.value, '123456');
  assert.equal(h.form.elements.enabled.checked, false);
  assert.equal(h.get('profile-system').value, 'nes');
  assert.equal(h.get('profile-selection').value, 'selected');
  assert.deepEqual(h.selectedIds(), ['a','b']);
  assert.deepEqual(h.shownIds(), ['a']);
  assert.equal(h.get('profile-games').scrollTop, 97);
  assert.equal(h.document.activeElement.dataset.gameId, 'a');
  h.server.games = [game('d')]; await h.evaluate('refresh()');
  h.get('reset-picker').onclick();
  assert(h.shownIds().includes('a'), 'a removed selected game remains available to review');
  assert.deepEqual(h.selectedIds(), ['a','b']);
});

test('After login loads independently for each profile and new or older profiles default to All Games', () => {
  const h = harness([]), input = h.form.elements.login_destination;
  assert.equal(input.value, 'all_games');
  h.server.profiles.push({id:'systems-player',name:'Systems player',games:[],enabled:true,all_games:true,login_destination:'systems'});
  h.evaluate('editProfile(snapshot.profiles[1])'); assert.equal(input.value, 'systems');
  h.evaluate('editProfile(snapshot.profiles[0])'); assert.equal(input.value, 'all_games');
  h.evaluate('editProfile(snapshot.profiles[1])'); assert.equal(input.value, 'systems');
  h.get('new-profile').onclick(); assert.equal(input.value, 'all_games');
});

test('profile destination survives polling after blur and is included in the profile save', async () => {
  const h = harness([game('a')], ['a']), input = h.form.elements.login_destination;
  input.value = 'systems'; h.form.elements.name.focus();
  await h.evaluate('refresh()'); assert.equal(input.value, 'systems');
  assert.equal(h.server.profiles[0].login_destination, undefined, 'editing does not save immediately');
  await h.form.onsubmit({target:h.form,preventDefault(){}});
  const request = JSON.parse(JSON.stringify(h.requests[0]));
  assert.equal(request.path, '/api/admin/profiles');
  assert.equal(request.data.id, 'child'); assert.equal(request.data.login_destination, 'systems');
  assert.deepEqual(request.data.games, ['a']);
  assert.equal(h.server.settings.login_destination, undefined, 'profile saves do not change global settings');
  assert(h.form.hidden);
  h.evaluate('editProfile(snapshot.profiles[0])'); assert.equal(input.value, 'systems');
});

test('a failed profile save keeps the destination draft through later polling', async () => {
  const h = harness([]), input = h.form.elements.login_destination;
  input.value = 'systems'; h.context.__saveError = 'Could not save profile';
  await h.form.onsubmit({target:h.form,preventDefault(){}});
  assert.equal(h.get('notice').textContent, 'Could not save profile');
  await h.evaluate('refresh()'); assert.equal(input.value, 'systems');
  assert(!h.form.hidden); assert.equal(h.server.profiles[0].login_destination, undefined);
});
