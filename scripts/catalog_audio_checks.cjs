// Exercise the real worker in isolation using no network or browser dependencies.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const origin = 'https://example.test';
const directory = origin + '/podcast/';
const story = directory + 'three-days-four-stories.html';
const hooks = {};
let now = 1000;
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
  const [, low, high] = /^bytes=(\d+)-(\d*)$/.exec(range || '') || [];
  const total = reply?.total ?? 18000000;
  const end = Math.min(Number(high || total - 1), total - 1);
  return Promise.resolve({status: reply?.status ?? 206, headers: headers({
    'Content-Range': 'bytes ' + low + '-' + end + '/' + total,
    'Content-Length': String(end - Number(low) + 1), 'Content-Type': 'audio/mp3', ...reply?.fields
  })});
}
const worker = {URL, self, fetch, setTimeout, clearTimeout, Date: {now: () => now}};
const api = vm.runInNewContext(
  fs.readFileSync('podcast/ep26-range.js', 'utf8') + '\n({startStream, transferTime})',
  worker
);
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
  const first = [[mp3, 'bytes=0-32767']];
  for (const end of ['', '17999999']) {
    assert.deepEqual(await request('bytes=0-' + end), first);
    assert.deepEqual(await request('bytes=65536-' + end), [[mp3, 'bytes=65536-131071']]);
  }
  for (const value of [null, 'bytes=0-1', 'bytes=0-16383', 'bytes=65536-70000', 'bytes=131072-131073',
    'bytes=983040-999999', 'bytes=-100', 'bytes=0-1,10-11', 'invalid']) {
    assert.deepEqual(await request(value), []);
  }
  for (const args of [{id: ''}, {headers: {'If-Range': 'value'}}, {headers: {Authorization: 'value'}},
    {request: {method: 'HEAD'}}, {request: {destination: 'document'}}, {request: {url: mp3 + '?other'}},
    {request: {url: 'https://other.test/podcast/ep28.mp3'}}, {request: {url: directory + 'feed.xml'}}]) {
    assert.deepEqual(await request('bytes=0-', args), []);
  }
  const versioned = directory + 'ep19.mp3?v=5';
  assert.deepEqual(await request('bytes=0-', {request: {url: versioned}}), [[versioned, 'bytes=0-32767']]);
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

  // Start small after a seek, increase only for adjacent reads of the same
  // resource in the same tab, then back off when the next request is late.
  async function seek(start, length, options = {}, end = '') {
    const url = options.request?.url ?? mp3;
    assert.deepEqual(await request('bytes=' + start + '-' + end, options),
      [[url, 'bytes=' + start + '-' + (start + length - 1)]]);
  }
  const k = 1024;
  let at = 983040;
  await seek(at, 128*k, {}, '17999999');
  await seek(at + 128*k, 128*k, {id: 'other'});
  await seek(at += 128*k, 256*k);
  await seek(at += 256*k, 512*k);
  await seek(at += 512*k, 768*k);
  await seek(at += 768*k, 768*k);
  now += 4100;
  await seek(at += 768*k, 384*k);
  now += 1600;
  await seek(at += 384*k, 384*k);
  now += 31000;
  await seek(at += 384*k, 128*k);
  await seek(at += 128*k, 128*k, {request: {url: versioned}});
  await seek(at += 128*k, 128*k, {request: {url: directory + 'ep19.mp3?v=6'}});
  await seek(983040, 128*k);
  await seek(983040, 128*k); // retry
  await seek(16384000, 128*k);
  await seek(17500000, 128*k, {}, '17999999');
  assert.deepEqual(await request('bytes=17999900-17999999'), []);
  await seek(17999900, 128*k); // valid shorter EOF
  for (const args of [{id: ''}, {headers: {'If-Range': 'tag'}}, {headers: {Authorization: 'value'}},
    {request: {url: mp3 + '?private'}}, {request: {destination: 'video'}}]) {
    assert.deepEqual(await request('bytes=983040-', args), []);
  }
  for (const state of [{status: 403}, {status: 416}, {status: 503}, {status: 200},
    {fields: {'Content-Length': null}}]) await seek(983040, 128*k, {reply: state});
  for (const state of [{fields: {'Content-Range': 'bytes 983040-1099999/18000000'}},
    {fields: {'Content-Type': 'image/png'}}, {fields: {'Content-Length': '65536'}}, {fail: true}]) {
    assert.deepEqual(await request('bytes=983040-', {reply: state}),
      [[mp3, 'bytes=983040-1114111'], [mp3, 'bytes=983040-']]);
  }
  await assert.rejects(request('bytes=983040-', {reply: {fail: true}, request: {signal: {aborted: true}}}));
  assert.equal(calls.length, 1);
  console.log('PASS dynamic reads, bounded growth, EOF, version and tab isolation, delayed reads and retries');

  const prev = {url: mp3, fetchStart: 240, length: 128 * k};
  const timing = {startTime: 241, encodedBodySize: prev.length, duration: 602};
  self.performance = {getEntriesByName: () => [timing]};
  assert.equal(api.transferTime(prev, 8240), 602);
  timing.startTime = 120;
  assert.equal(api.transferTime(prev, 8240), 8240);
  delete self.performance;
  const fresh = {freshSeek: true};
  for (const n of [100, 128 * k]) {
    const data = Buffer.alloc(n, 31);
    const response = new Response(data, {status: 206});
    assert.equal(await api.startStream(response, fresh), response);
    assert.deepEqual(Buffer.from(await response.arrayBuffer()), data);
  }
  const unsupported = {body: {}, clone() { throw Error('unavailable'); }};
  assert.equal(await api.startStream(unsupported, fresh), unsupported);
  let source;
  const partial = new Response(new ReadableStream({start(c) { source = c; c.enqueue(Uint8Array.of(12)); }}));
  const before = Date.now();
  assert.equal(await api.startStream(partial, fresh), partial);
  assert.ok(Date.now() - before < 2500);
  source.close();
  assert.equal((await partial.arrayBuffer()).byteLength, 1);
  console.log('PASS original response, EOF, bounded pre-read and media idle time');

  // Use a virtual timer to test the slow-start decision without sleeping.
  for (const [received, grace] of [[0, false], [4095, false], [4096, true],
    [24558, true], [32767, true], [32768, false], [40942, false]]) {
    const timeouts = [];
    worker.setTimeout = (run, ms) => { timeouts.push({run, ms}); return timeouts.length; };
    worker.clearTimeout = id => { timeouts[id - 1].cleared = true; };
    let stream;
    const sample = new Response(new ReadableStream({start(c) {
      stream = c;
      if (received) c.enqueue(new Uint8Array(received));
    }}), {status: 206});
    const result = api.startStream(sample, fresh);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(timeouts[0].ms, 850);
    timeouts[0].run();
    assert.equal(timeouts.length, grace ? 2 : 1);
    if (grace) {
      assert.equal(timeouts[1].ms, 800);
      if (received === 24558) stream.enqueue(new Uint8Array(48 * k - received));
      else timeouts[1].run();
    }
    await new Promise(resolve => setImmediate(resolve));
    assert.ok(timeouts.at(-1).cleared);
    assert.equal(await result, sample);
    stream.close();
    assert.equal((await sample.arrayBuffer()).byteLength, received === 24558 ? 48 * k : received);
  }
  Object.assign(worker, {setTimeout, clearTimeout});
  console.log('PASS bounded grace only for a partial seek block, early release and byte preservation');

  const ep = directory + 'ep26.mp3';
  client = story;
  for (const scope of [directory, story]) {
    self.registration.scope = scope;
    const marker = {request: {url: ep + '?seek'}};
    assert.deepEqual(await request('bytes=0-1', marker), [[ep, 'bytes=0-1']]);
    assert.deepEqual(await request('bytes=0-', marker), [[ep, 'bytes=0-32767']]);
    // After the probe WebKit uses the unmarked response URL.
    assert.deepEqual(await request('bytes=0-17393323', {request: {url: ep}}), [[ep, 'bytes=0-32767']]);
    assert.deepEqual(await request('bytes=8323072-', marker), [[ep, 'bytes=8323072-8454143']]);
  }
  console.log('PASS catalog worker ranges, isolation, failures and episode 26');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
