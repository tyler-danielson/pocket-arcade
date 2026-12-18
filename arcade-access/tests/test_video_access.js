'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../display/pi-game-info.js'), 'utf8')
  .replace(/^import .*;$/m, '').replaceAll('export function ', 'function ');
const target = {system:'dos', rom:'Doom.zip', name:'Doom'};
const config = {games:{doom:{video:'custom.mp4', showVideo:true}}};
const flush = () => new Promise(resolve => setImmediate(resolve));

function fixture() {
  const requests = [], played = [];
  let heartbeat, expire;
  const node = {dataset:{}, append(){}, replaceChildren(){}, removeAttribute(){}, querySelector(){return node;}};
  const create = vm.runInNewContext(source + '\ncreateGameInfo;', {
    window:{addEventListener(name, fn) {assert.equal(name,'arcade-library-access');heartbeat=fn;}},
    marquee:{SYSTEM_META:{}}, URL, AbortController, location:{origin:'http://localhost'},
    setTimeout(fn) {expire=fn;}, clearTimeout(){},
    fetch:() => new Promise(resolve => requests.push((detail, games) =>
      resolve({ok:true, json:async () => ({access:detail, games})}))),
    document:{
      getElementById:() => ({content:{cloneNode(){}}}),
      createElement(type) {
        assert.equal(type,'video');
        return {play:async function(){played.push(this.src);}, pause(){played.push('pause');},
          removeAttribute(){}, remove(){}, load(){}};
      }
    }
  });
  const info = create(node, () => {}, {setHotkeys(){}});
  return {requests, played, info, expire:() => expire(), send(detail){heartbeat({detail});}};
}

test('Game Info requires a matching live game grant for both cabinet and library previews', async () => {
  for (const game of [target, {...target, id:'doom'}]) {
    const f = fixture();
    const admin = {status:'ready', version:'admin'}, kid = {status:'ready', version:'kid'};
    f.send({status:'locked',version:'locked'});
    f.info.show(game, {}, config);
    assert.equal(f.requests.length,0);
    f.send(kid);
    f.requests.shift()(kid, [{...target,system:'other',allowed:true},{...target,id:'doom',allowed:false}]);
    await flush();
    assert.deepEqual(f.played,[]);
    f.send(admin);
    f.requests.shift()(admin,[{...target,id:'doom',allowed:true}]);
    await flush();
    assert.deepEqual(f.played,['/marquee-art/custom.mp4']);
    f.send(kid);
    assert.equal(f.played.at(-1),'pause');
    f.requests.shift()(admin,[{...target,id:'doom',allowed:true}]);
    await flush();
    assert.equal(f.played.length,2);
  }
});

test('late admin responses, missing heartbeats and leaving the running game stop video', async () => {
  const f = fixture(), admin = {status:'ready',version:'admin'};
  f.send(admin);
  f.info.show(target, {}, config);
  f.send(null);
  f.requests.shift()(admin,[{...target,allowed:true}]);
  await flush();
  assert.deepEqual(f.played,[]);
  f.send({status:'playing',version:'game'});
  assert.deepEqual(f.played,[]);
  f.info.show(target, {}, config, {playing:true});
  assert.equal(f.played.length,1);
  f.expire();
  assert.equal(f.played.at(-1),'pause');
  f.send({status:'playing',version:'game'});
  f.info.show(target, {}, config);
  assert.equal(f.played.at(-1),'pause');
  assert.equal(f.played.length,4);
});
