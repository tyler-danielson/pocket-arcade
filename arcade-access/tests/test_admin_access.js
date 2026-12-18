'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../public/admin.js'), 'utf8');
const apiSource = source.slice(source.indexOf('async function api('), source.indexOf('function formValues('));

function client(replies, passwordRequired=false) {
  const calls = [];
  const context = vm.createContext({passwordRequired, csrf:'old-token', fetch:async (url, options) => {
    calls.push({url, options});
    assert.ok(replies.length, 'Unexpected extra request');
    const [status, body] = replies.shift();
    return {status, ok:status >= 200 && status < 300, json:async () => body};
  }});
  vm.runInContext(apiSource, context);
  return {api:context.api, calls};
}

test('expired local admin session renews and retries a rejected mutation once', async () => {
  const {api, calls} = client([
    [403,{ok:false,message:'Sign in again to continue.'}],
    [200,{ok:true,authenticated:true,csrf:'new-token'}],
    [200,{ok:true}]
  ]);
  assert.equal((await api('/api/admin/settings',{idle_seconds:600})).ok,true);
  assert.deepEqual(calls.map(c=>c.url), ['/api/admin/settings','/api/public','/api/admin/settings']);
  assert.equal(calls[0].options.body,calls[2].options.body);
  assert.equal(calls[2].options.headers['X-CSRF-Token'],'new-token');
});

test('an expired read session also renews automatically', async () => {
  const {api,calls} = client([
    [401,{ok:false,message:'Sign in to manage the arcade.'}],
    [200,{ok:true,authenticated:true,csrf:'new-token'}],
    [200,{ok:true,profiles:[]}]
  ]);
  assert.equal((await api('/api/admin')).ok,true);
  assert.equal(calls.length,3);
  assert.equal(calls[2].options.method,undefined);
});

test('failed renewal cannot loop or bypass password mode', async () => {
  const failure = {ok:false,message:'Sign in again to continue.'};
  const {api,calls} = client([[403,failure],[200,{ok:true,authenticated:true,csrf:'new'}],[403,failure]]);
  await assert.rejects(api('/api/admin/settings',{}), /Sign in again/);
  assert.equal(calls.length,3);
  const protectedClient = client([[403,failure]],true);
  await assert.rejects(protectedClient.api('/api/admin/settings',{}), /Sign in again/);
  assert.equal(protectedClient.calls.length,1);
});

test('other failures never replay an admin mutation', async () => {
  for (const [status,message] of [[400,'Invalid profile'],[403,'Open this page directly on the Pi.'],[503,'Unavailable']]) {
    const {api,calls} = client([[status,{ok:false,message}]]);
    await assert.rejects(api('/api/admin/profiles',{}), error=>error.message===message);
    assert.equal(calls.length,1);
  }
});
