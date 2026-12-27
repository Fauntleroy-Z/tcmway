// Exercise the real worker in isolation using no network or browser dependencies.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const origin = 'https://example.test';
const directory = origin + '/podcast/';
const story = directory + 'three-days-four-stories.html';
const hooks = {};
let client = directory, calls, reply;
const self = {
  location: new URL('ep26-range.js', directory),
  registration: {scope: directory},
  clients: {get: async () => client && {url: client}},
  addEventListener: (name, callback) => { hooks[name] = callback; }
};
function headers(fields) {
  const entries = new Map(Object.entries(fields));
  return {get: name => entries.get(name) ?? null, has: name => entries.has(name)};
}
function fetch(input, init) {
  const h = init?.headers || input.headers;
  const range = h.get ? h.get('Range') : h.Range;
  calls.push([input.url || input, range]);
  if (calls.length === 1 && reply?.fail) throw Error('network');
  return Promise.resolve({status: reply?.status ?? 206, headers: headers({
    'Content-Range': 'bytes ' + range?.slice(6) + '/18000000',
    'Content-Length': '65536', 'Content-Type': 'audio/mp3', ...reply?.fields
  })});
}
vm.runInNewContext(fs.readFileSync('podcast/ep26-range.js', 'utf8'), {URL, self, fetch});
async function request(range, options = {}) {
  calls = [];
  reply = options.reply;
  let result;
  hooks.fetch({clientId: options.id ?? 'tab', request: {
    method: 'GET', destination: 'audio', url: directory + 'ep28.mp3',
    headers: headers({Range: range, ...options.headers}), signal: {aborted: false}, ...options.request
  }, respondWith: promise => { result = promise; }});
  await result;
  return calls;
}
async function test() {
  const mp3 = directory + 'ep28.mp3';
  const first = [[mp3, 'bytes=0-65535']];
  for (const end of ['', '17999999']) {
    assert.deepEqual(await request('bytes=0-' + end), first);
    assert.deepEqual(await request('bytes=65536-' + end), [[mp3, 'bytes=65536-131071']]);
  }
  for (const value of [null, 'bytes=0-1', 'bytes=0-16383', 'bytes=65536-70000', 'bytes=131072-',
    'bytes=983040-17999999', 'bytes=-100', 'bytes=0-1,10-11', 'invalid']) {
    assert.deepEqual(await request(value), []);
  }
  for (const args of [{id: ''}, {headers: {'If-Range': 'value'}}, {headers: {Authorization: 'value'}},
    {request: {method: 'HEAD'}}, {request: {destination: 'document'}}, {request: {url: mp3 + '?other'}},
    {request: {url: 'https://other.test/podcast/ep28.mp3'}}, {request: {url: directory + 'feed.xml'}}]) {
    assert.deepEqual(await request('bytes=0-', args), []);
  }
  const versioned = directory + 'ep19.mp3?v=5';
  assert.deepEqual(await request('bytes=0-', {request: {url: versioned}}), [[versioned, 'bytes=0-65535']]);
  for (const url of [null, origin + '/library/', origin + '/posts/test.html', story, 'https://other.test/podcast/']) {
    client = url;
    assert.deepEqual(await request('bytes=0-'), [[mp3, 'bytes=0-']]);
  }
  client = directory + 'index.html#ep28';
  for (const state of [{status: 200}, {status: 403}, {status: 503},
    {fields: {'Content-Type': 'audio/mpeg', 'Content-Length': null}}]) {
    assert.deepEqual(await request('bytes=0-', {reply: state}), first);
  }
  for (const state of [{fields: {'Content-Range': 'bytes 1-65536/9000000'}},
    {fields: {'Content-Type': 'text/html'}}, {fields: {'Content-Length': '81'}},
    {fields: {'Content-Range': 'bytes 0-65535/42'}}, {fail: true}]) {
    assert.deepEqual(await request('bytes=0-', {reply: state}), [...first, [mp3, 'bytes=0-']]);
  }
  await assert.rejects(request('bytes=0-', {reply: {fail: true}, request: {signal: {aborted: true}}}));
  assert.deepEqual(calls, first);

  const ep = directory + 'ep26.mp3';
  client = story;
  for (const scope of [directory, story]) {
    self.registration.scope = scope;
    const marker = {request: {url: ep + '?seek'}};
    assert.deepEqual(await request('bytes=0-1', marker), [[ep, 'bytes=0-1']]);
    assert.deepEqual(await request('bytes=0-', marker), [[ep, 'bytes=0-65535']]);
    // After the probe WebKit uses the unmarked response URL.
    assert.deepEqual(await request('bytes=0-17393323', {request: {url: ep}}), [[ep, 'bytes=0-65535']]);
    assert.deepEqual(await request('bytes=8323072-', marker), [[ep, 'bytes=8323072-']]);
  }
  console.log('PASS catalog worker ranges, isolation, failures and episode 26');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
