'use strict';
const { test, describe, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createServer } = require('../server');

const PW = 'correct horse battery';
const dirs = [], servers = [];

async function startServer(opts = {}) {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dayo-diag-'));
  dirs.push(dataDir);
  const inst = createServer({ dataDir, allowRegistration: true, loginIpLimit: 1000, updateUrl: '', ...opts });
  servers.push(inst);
  await new Promise(r => inst.server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${inst.server.address().port}`;
  return { ...inst, base, origin: base, dataDir };
}
async function call(srv, method, p, o = {}) {
  const h = {};
  if (o.origin !== false) h['Origin'] = o.origin ?? srv.origin;
  if (o.cookie) h['Cookie'] = `dayo_session=${o.cookie}`;
  if (o.csrf) h['X-CSRF-Token'] = o.csrf;
  let body;
  if (o.json !== undefined) { h['Content-Type'] = 'application/json'; body = JSON.stringify(o.json); }
  const res = await fetch(srv.base + p, { method, headers: h, body, redirect: 'manual' });
  const text = await res.text();
  let data = null; try { data = JSON.parse(text); } catch (e) { /* not json */ }
  return { status: res.status, data, headers: res.headers };
}
async function signedIn(srv, username) {
  const r = await call(srv, 'POST', '/api/auth/register', { json: { username, password: PW } });
  assert.equal(r.status, 201, JSON.stringify(r.data));
  const cookie = /dayo_session=([^;]+)/.exec(r.headers.get('set-cookie'))[1];
  return { cookie, csrf: r.data.csrf, username };
}
const as = (u) => ({ cookie: u.cookie, csrf: u.csrf });
const err = (msg, extra = {}) => ({ source: 'uncaught error', appId: null, message: msg, stack: 'at x (y.js:1)', ...extra });

after(() => {
  for (const s of servers) { clearInterval(s.updTimer); clearInterval(s.bkTimer); try { s.server.close(); s.server.closeAllConnections?.(); } catch (e) { /* closed */ } }
  for (const d of dirs) fs.rmSync(d, { recursive: true, force: true });
});

describe('diagnostics API', () => {
  test('system health comes from real process and host measurements', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    const r = await call(srv, 'GET', '/api/diagnostics', as(u));
    assert.equal(r.status, 200);
    assert.ok(r.data.server.uptimeSec >= 0);
    assert.match(r.data.server.node, /^v\d+/);
    assert.ok(r.data.memory.rssMB > 0 && r.data.memory.heapUsedMB > 0);
    assert.ok(r.data.host.cpus >= 1 && r.data.host.loadavg.length === 3);
    assert.ok(r.data.storage.dataDirBytes > 0);
    assert.equal(r.data.server.version, '1.0.0');
  });

  test('diagnostics endpoints require a signed-in session', async () => {
    const srv = await startServer();
    assert.equal((await call(srv, 'GET', '/api/diagnostics')).status, 401);
    assert.equal((await call(srv, 'GET', '/api/diagnostics/errors')).status, 401);
    assert.equal((await call(srv, 'POST', '/api/diagnostics/client-errors', { json: { errors: [err('x')] } })).status, 401);
  });

  test('client error reports need the CSRF token and a valid origin', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    const noCsrf = await call(srv, 'POST', '/api/diagnostics/client-errors', { cookie: u.cookie, json: { errors: [err('x')] } });
    assert.equal(noCsrf.status, 403);
    const badOrigin = await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), origin: 'http://evil.example', json: { errors: [err('x')] } });
    assert.equal(badOrigin.status, 403);
  });

  test('reports are validated: type, count and size', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    assert.equal((await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: 'nope' } })).status, 400);
    assert.equal((await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [] } })).status, 400);
    assert.equal((await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: ['just a string'] } })).status, 400);
    const many = Array.from({ length: 21 }, () => err('x'));
    assert.equal((await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: many } })).status, 400);
  });

  test('oversized report text is cut to a safe length and stored', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    const r = await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [err('m'.repeat(5000), { stack: 's'.repeat(9000) })] } });
    assert.equal(r.status, 200);
    const list = await call(srv, 'GET', '/api/diagnostics/errors', as(u));
    assert.equal(list.data.client[0].message.length, 500);
    assert.equal(list.data.client[0].stack.length, 1200);
  });

  test('a report is stored with the server time, and the list is newest first', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [err('first')] } });
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [err('second')] } });
    const list = await call(srv, 'GET', '/api/diagnostics/errors', as(u));
    assert.deepEqual(list.data.client.map(e => e.message), ['second', 'first']);
    assert.ok(!Number.isNaN(Date.parse(list.data.client[0].at)));
  });

  test('error reports are private to each account', async () => {
    const srv = await startServer();
    const a = await signedIn(srv, 'alice');
    const b = await signedIn(srv, 'bobby');
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(a), json: { errors: [err('alice-only')] } });
    const seenByB = await call(srv, 'GET', '/api/diagnostics/errors', as(b));
    assert.equal(seenByB.data.client.length, 0);
  });

  test('clearing removes only the caller\'s reports', async () => {
    const srv = await startServer();
    const a = await signedIn(srv, 'alice');
    const b = await signedIn(srv, 'bobby');
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(a), json: { errors: [err('a')] } });
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(b), json: { errors: [err('b')] } });
    assert.equal((await call(srv, 'POST', '/api/diagnostics/clear-client', { ...as(a), json: {} })).status, 200);
    assert.equal((await call(srv, 'GET', '/api/diagnostics/errors', as(a))).data.client.length, 0);
    assert.equal((await call(srv, 'GET', '/api/diagnostics/errors', as(b))).data.client.length, 1);
  });

  test('reports are rate limited per account', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    let limited = null;
    for (let i = 0; i < 40 && !limited; i++) {
      const r = await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [err('spam ' + i)] } });
      if (r.status === 429) limited = r;
    }
    assert.ok(limited, 'expected the rate limit to trigger');
    assert.equal(limited.data.error, 'rate_limited');
    assert.ok(limited.headers.get('retry-after'));
  });

  test('unexpected server errors are recorded without user data', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    srv.recordServerError('/api/example', Object.assign(new Error('internal detail'), { code: 'server_error' }));
    const list = await call(srv, 'GET', '/api/diagnostics/errors', as(u));
    assert.equal(list.data.server.length, 1);
    assert.equal(list.data.server[0].message, 'internal detail');
    assert.ok(!JSON.stringify(list.data.server).includes('alice'), 'server errors must not name accounts');
  });

  test('deleting an account removes its error reports', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'alice');
    await call(srv, 'POST', '/api/diagnostics/client-errors', { ...as(u), json: { errors: [err('gone soon')] } });
    const id = Object.values(srv.db.users).find(x => x.username === 'alice').id;
    assert.ok(srv.db.diag[id] && srv.db.diag[id].length === 1);
    const del = await call(srv, 'POST', '/api/account/delete', { ...as(u), json: { password: PW, confirm: 'DELETE' } });
    if (del.status === 200) assert.equal(srv.db.diag[id], undefined);
    else assert.fail('account deletion did not succeed: ' + JSON.stringify(del.data));
  });
});
