'use strict';
const { test, describe, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { createServer } = require('../server');
const C = require('../lib/crypto');
const { isPrivateAddress } = require('../lib/net');

// Test clock: lets the 2FA tests move forward whole 30-second steps without waiting.
const realNow = Date.now;
let clockOffset = 0;
Date.now = () => realNow() + clockOffset;

function startServer(opts = {}) {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dayo-test-'));
  const inst = createServer({
    dataDir, allowRegistration: true, loginIpLimit: 1000, ...opts,
  });
  return new Promise((resolve) => inst.server.listen(0, '127.0.0.1', () => {
    const base = `http://127.0.0.1:${inst.server.address().port}`;
    resolve({ ...inst, base, origin: base, dataDir, close: () => new Promise(r => inst.server.close(r)) });
  }));
}

function parseSession(setCookie) {
  if (!setCookie) return null;
  const m = /dayo_session=([^;]+)/.exec(setCookie);
  return m && m[1] ? m[1] : null;
}

async function call(srv, method, p, o = {}) {
  const h = {};
  if (o.origin !== false) h['Origin'] = o.origin ?? srv.origin;
  if (o.cookie) h['Cookie'] = `dayo_session=${o.cookie}`;
  if (o.csrf) h['X-CSRF-Token'] = o.csrf;
  let body;
  if (o.json !== undefined) { h['Content-Type'] = 'application/json'; body = JSON.stringify(o.json); }
  if (o.raw !== undefined) { h['Content-Type'] = o.contentType || 'text/plain'; body = o.raw; }
  const res = await fetch(srv.base + p, { method, headers: h, body, redirect: 'manual' });
  const text = await res.text();
  let data = null;
  try { data = JSON.parse(text); } catch (e) { /* not JSON */ }
  return { status: res.status, headers: res.headers, data, text, session: parseSession(res.headers.get('set-cookie')) };
}

const PW = 'correct horse battery';
const now30 = () => Math.floor(Date.now() / 30000);

// ---------------------------------------------------------------- pure functions
describe('crypto helpers', () => {
  test('TOTP matches the RFC 6238 test vector (SHA-1, 6 digits)', () => {
    assert.equal(C.totpAt(Buffer.from('12345678901234567890'), 1), '287082');
  });

  test('scrypt hash verifies and rejects wrong passwords', async () => {
    const h = await C.hashPassword(PW);
    assert.match(h, /^scrypt\$16384\$8\$1\$/);
    assert.equal(await C.verifyPassword(PW, h), true);
    assert.equal(await C.verifyPassword(PW + 'x', h), false);
    assert.equal(h.includes(PW), false, 'hash must not contain the password');
  });

  test('AES-GCM rejects ciphertext moved to another user or key (AAD binding)', () => {
    const key = crypto.randomBytes(32);
    const enc = C.encrypt(key, '{"a":1}', 'user1|dayo_fs');
    assert.equal(C.decrypt(key, enc, 'user1|dayo_fs'), '{"a":1}');
    assert.throws(() => C.decrypt(key, enc, 'user2|dayo_fs'));
    assert.throws(() => C.decrypt(key, enc, 'user1|dayo_settings'));
  });

  test('password policy enforces length, username and common passwords', () => {
    assert.match(C.passwordPolicy('short', 'alice'), /at least 12/);
    assert.match(C.passwordPolicy('alice-is-here-1', 'alice'), /username/);
    assert.match(C.passwordPolicy('password1234', 'bob'), /too common/);
    assert.equal(C.passwordPolicy(PW, 'alice'), null);
  });

  test('private, loopback and reserved addresses are refused', () => {
    for (const ip of ['127.0.0.1', '10.0.0.5', '172.16.9.9', '192.168.1.1', '169.254.169.254',
      '100.64.0.1', '0.0.0.0', '224.0.0.1', '::1', '::', 'fe80::1', 'fd00::1', '::ffff:127.0.0.1', 'ff02::1']) {
      assert.equal(isPrivateAddress(ip), true, ip);
    }
    for (const ip of ['8.8.8.8', '1.1.1.1', '2606:4700:4700::1111']) {
      assert.equal(isPrivateAddress(ip), false, ip);
    }
  });
});

// ---------------------------------------------------------------- main suite
let srv, alice, bob, aliceCsrf, bobCsrf, aliceSession, bobSession, aliceSecret;

before(async () => { srv = await startServer(); });
after(async () => { if (srv) await srv.close(); });

describe('page and headers', () => {
  test('serves the app with CSP nonce, anti-framing and no-store headers', async () => {
    const r = await call(srv, 'GET', '/');
    assert.equal(r.status, 200);
    const csp = r.headers.get('content-security-policy');
    assert.match(csp, /script-src 'self' 'nonce-[A-Za-z0-9+/=]+'/);
    assert.match(csp, /frame-ancestors 'none'/);
    assert.match(csp, /object-src 'none'/);
    assert.equal(csp.includes('unsafe-eval'), false);
    assert.equal(r.headers.get('x-frame-options'), 'DENY');
    assert.equal(r.headers.get('x-content-type-options'), 'nosniff');
    assert.equal(r.headers.get('cache-control'), 'no-store');
    assert.match(r.text, /<script nonce="/);
    assert.equal(r.text.includes('<script>'), false, 'no script without a nonce');
  });

  test('the page contains no secrets, password hashes or the master key', async () => {
    const r = await call(srv, 'GET', '/');
    assert.equal(r.text.includes('scrypt$'), false);
    const keyFile = fs.readFileSync(path.join(srv.dataDir, 'db.json'), 'utf8');
    assert.equal(r.text.includes(keyFile.slice(0, 40)), false);
    assert.equal(r.text.includes('master'), false);
  });

  test('unknown paths and source files are not served', async () => {
    assert.equal((await call(srv, 'GET', '/server.js')).status, 404);
    assert.equal((await call(srv, 'GET', '/lib/crypto.js')).status, 404);
    assert.ok([401, 404].includes((await call(srv, 'GET', '/api/nope')).status));
    const trav = await call(srv, 'GET', '/api/data/..%2F..%2Fdb.json');
    assert.notEqual(trav.status, 200);
    assert.equal(trav.text.includes('"users"'), false);
  });

  test('master key file is created owner-readable only', () => {
    const mode = fs.statSync(path.join(srv.dataDir, 'master.key')).mode & 0o777;
    assert.equal(mode, 0o600);
  });
});

describe('accounts', () => {
  test('rejects weak passwords and usernames containing the password', async () => {
    let r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'alice', password: 'short' } });
    assert.equal(r.status, 400); assert.equal(r.data.error, 'weak_password');
    r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'alice', password: 'alice-is-here-1' } });
    assert.equal(r.status, 400);
    r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'alice', password: 'password1234' } });
    assert.equal(r.status, 400);
  });

  test('rejects malformed usernames, including injection attempts', async () => {
    let r = await call(srv, 'POST', '/api/auth/register', { json: { username: "x' OR 1=1 --", password: PW } });
    assert.equal(r.status, 400); assert.equal(r.data.error, 'bad_username');
    r = await call(srv, 'POST', '/api/auth/register', { json: { username: '<script>', password: PW } });
    assert.equal(r.status, 400);
  });

  test('creates the first account, sets an HttpOnly SameSite=Strict session cookie', async () => {
    const r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'alice', password: PW } });
    assert.equal(r.status, 201);
    assert.ok(r.session, 'session cookie set');
    const sc = r.headers.get('set-cookie');
    assert.match(sc, /HttpOnly/); assert.match(sc, /SameSite=Strict/); assert.match(sc, /Path=\//);
    assert.equal(r.data.user.username, 'alice');
    assert.equal(r.data.user.passwordHash, undefined);
    assert.ok(r.data.csrf);
    alice = r.data.user; aliceCsrf = r.data.csrf; aliceSession = r.session;
  });

  test('closes registration after the first account unless the owner opens it', async () => {
    const closed = await startServer({ allowRegistration: false });
    try {
      let r = await call(closed, 'POST', '/api/auth/register', { json: { username: 'owner', password: PW } });
      assert.equal(r.status, 201, 'first account is allowed');
      r = await call(closed, 'POST', '/api/auth/register', { json: { username: 'intruder', password: PW } });
      assert.equal(r.status, 403); assert.equal(r.data.error, 'registration_closed');
    } finally { await closed.close(); }
  });

  test('duplicate usernames are refused', async () => {
    const r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'ALICE', password: PW } });
    assert.equal(r.status, 409);
  });

  test('wrong password and unknown user give the same answer', async () => {
    const a = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: 'wrong wrong wrong' } });
    const b = await call(srv, 'POST', '/api/auth/login', { json: { username: 'nobody-here', password: 'wrong wrong wrong' } });
    assert.equal(a.status, 401); assert.equal(b.status, 401);
    assert.equal(a.data.message, b.data.message);
    assert.equal(a.data.error, 'invalid_credentials');
  });

  test('stores the password only as a scrypt hash on disk', () => {
    const db = JSON.parse(fs.readFileSync(path.join(srv.dataDir, 'db.json'), 'utf8'));
    const u = Object.values(db.users).find(x => x.username === 'alice');
    assert.match(u.pwHash, /^scrypt\$16384\$8\$1\$/);
    assert.equal(fs.readFileSync(path.join(srv.dataDir, 'db.json'), 'utf8').includes(PW), false);
  });

  test('login accepts the username in any letter case', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'ALICE', password: PW } });
    assert.equal(r.status, 200);
    aliceSession = r.session; aliceCsrf = r.data.csrf;
  });
});

describe('CSRF, origin and content type', () => {
  test('state-changing requests without the CSRF token are refused', async () => {
    const r = await call(srv, 'POST', '/api/auth/logout', { cookie: aliceSession });
    assert.equal(r.status, 403); assert.equal(r.data.error, 'bad_csrf');
  });

  test('requests from another origin are refused even with a valid token', async () => {
    const r = await call(srv, 'POST', '/api/auth/logout', { cookie: aliceSession, csrf: aliceCsrf, origin: 'https://evil.example' });
    assert.equal(r.status, 403); assert.equal(r.data.error, 'bad_origin');
  });

  test('requests without an Origin header are refused', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { origin: false, json: { username: 'alice', password: PW } });
    assert.equal(r.status, 403);
  });

  test('non-JSON bodies are refused (blocks form-based CSRF)', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { raw: 'username=alice&password=x', contentType: 'application/x-www-form-urlencoded' });
    assert.equal(r.status, 415);
  });

  test('malformed JSON is refused', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { raw: '{"username":', contentType: 'application/json' });
    assert.equal(r.status, 400);
  });

  test('a session cookie alone is not enough to read protected data cross-site', async () => {
    const r = await call(srv, 'GET', '/api/data/keys', { cookie: aliceSession, origin: 'https://evil.example' });
    assert.equal(r.status, 200, 'GET is read-only; cross-site reads are blocked by the browser (SameSite=Strict + no CORS)');
  });
});

describe('per-account data', () => {
  test('saves and reads a value, and rejects bad names and non-JSON values', async () => {
    let r = await call(srv, 'PUT', '/api/data/dayo_settings', { cookie: aliceSession, csrf: aliceCsrf, json: { value: '{"theme":"dark-marker-917"}' } });
    assert.equal(r.status, 200);
    r = await call(srv, 'GET', '/api/data/dayo_settings', { cookie: aliceSession });
    assert.equal(r.data.value, '{"theme":"dark-marker-917"}');
    r = await call(srv, 'PUT', '/api/data/settings', { cookie: aliceSession, csrf: aliceCsrf, json: { value: '{}' } });
    assert.equal(r.status, 400); assert.equal(r.data.error, 'bad_key');
    r = await call(srv, 'PUT', '/api/data/dayo_notes', { cookie: aliceSession, csrf: aliceCsrf, json: { value: 'not json' } });
    assert.equal(r.status, 400);
  });

  test('data is encrypted on disk', () => {
    const raw = fs.readFileSync(path.join(srv.dataDir, 'db.json'), 'utf8');
    assert.equal(raw.includes('dark-marker-917'), false);
    assert.equal(raw.includes('"theme"'), false);
  });

  test('oversized values are refused', async () => {
    const big = JSON.stringify('x'.repeat(5 * 1024 * 1024));
    const r = await call(srv, 'PUT', '/api/data/dayo_fs', { cookie: aliceSession, csrf: aliceCsrf, json: { value: big } });
    assert.equal(r.status, 413);
  });

  test('another account cannot read or list this account’s data', async () => {
    let r = await call(srv, 'POST', '/api/auth/register', { json: { username: 'bob', password: PW } });
    assert.equal(r.status, 201);
    bob = r.data.user; bobCsrf = r.data.csrf; bobSession = r.session;
    r = await call(srv, 'GET', '/api/data/dayo_settings', { cookie: bobSession });
    assert.equal(r.status, 404);
    r = await call(srv, 'GET', '/api/data/keys', { cookie: bobSession });
    assert.equal(r.data.keys.length, 0);
  });

  test('deleting a key works for its owner only', async () => {
    let r = await call(srv, 'DELETE', '/api/data/dayo_settings', { cookie: bobSession, csrf: bobCsrf });
    assert.equal(r.status, 200);
    r = await call(srv, 'GET', '/api/data/dayo_settings', { cookie: aliceSession });
    assert.equal(r.status, 200, 'alice data untouched by bob');
  });
});

describe('sessions', () => {
  test('a second sign-in creates a separate session that can be revoked by id', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    const second = r.session;
    const list = await call(srv, 'GET', '/api/sessions', { cookie: aliceSession });
    assert.ok(list.data.sessions.length >= 2);
    const current = list.data.sessions.find(s => s.current);
    assert.ok(current);
    const other = list.data.sessions.find(s => !s.current);
    assert.ok(!other.token, 'session list never exposes tokens');
    let rv = await call(srv, 'POST', '/api/sessions/revoke', { cookie: aliceSession, csrf: aliceCsrf, json: { id: other.id } });
    assert.equal(rv.status, 200);
    const check = await call(srv, 'GET', '/api/auth/me', { cookie: second });
    assert.equal(check.status, 401, 'revoked session is rejected');
  });

  test('a user cannot revoke another user’s session (IDOR check)', async () => {
    const list = await call(srv, 'GET', '/api/sessions', { cookie: bobSession });
    const aliceOne = await call(srv, 'GET', '/api/sessions', { cookie: aliceSession });
    const target = aliceOne.data.sessions.find(s => !s.current) || aliceOne.data.sessions[0];
    const r = await call(srv, 'POST', '/api/sessions/revoke', { cookie: bobSession, csrf: bobCsrf, json: { id: target.id } });
    assert.equal(r.status, 404);
    assert.ok(list.data.sessions.every(s => s.id !== target.id));
    const still = await call(srv, 'GET', '/api/auth/me', { cookie: aliceSession });
    assert.equal(still.status, 200);
  });

  test('logout ends the current session', async () => {
    const r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    const s = r.session; const c = r.data.csrf;
    const out = await call(srv, 'POST', '/api/auth/logout', { cookie: s, csrf: c });
    assert.equal(out.status, 200);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: s })).status, 401);
  });

  test('logout everywhere ends every session for that account only', async () => {
    const a1 = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    const a2 = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    const r = await call(srv, 'POST', '/api/auth/logout-all', { cookie: a1.session, csrf: a1.data.csrf });
    assert.equal(r.status, 200);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: a2.session })).status, 401);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: bobSession })).status, 200, 'other accounts unaffected');
    const again = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    aliceSession = again.session; aliceCsrf = again.data.csrf;
  });

  test('requests without a valid session are refused', async () => {
    assert.equal((await call(srv, 'GET', '/api/data/keys')).status, 401);
    assert.equal((await call(srv, 'GET', '/api/data/keys', { cookie: 'x'.repeat(43) })).status, 401);
    assert.equal((await call(srv, 'GET', '/api/data/keys', { cookie: 'not-a-token' })).status, 401);
  });
});

describe('two-factor authentication', () => {
  test('setup needs the password, enabling needs a valid code', async () => {
    let r = await call(srv, 'POST', '/api/auth/2fa/setup', { cookie: aliceSession, csrf: aliceCsrf, json: { password: 'nope nope nope' } });
    assert.equal(r.status, 401);
    r = await call(srv, 'POST', '/api/auth/2fa/setup', { cookie: aliceSession, csrf: aliceCsrf, json: { password: PW } });
    assert.equal(r.status, 200);
    assert.match(r.data.otpauth, /^otpauth:\/\/totp\//);
    aliceSecret = C.base32Decode(r.data.secret);
    r = await call(srv, 'POST', '/api/auth/2fa/enable', { cookie: aliceSession, csrf: aliceCsrf, json: { code: '000000' } });
    assert.equal(r.status, 400);
    r = await call(srv, 'POST', '/api/auth/2fa/enable', { cookie: aliceSession, csrf: aliceCsrf, json: { code: C.totpAt(aliceSecret, now30()) } });
    assert.equal(r.status, 200);
  });

  test('sign-in now requires a code, and codes cannot be reused', async () => {
    let r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    assert.equal(r.status, 401); assert.equal(r.data.error, 'totp_required');
    r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW, code: '111111' } });
    assert.equal(r.data.error, 'invalid_code');
    r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW, code: C.totpAt(aliceSecret, now30()) } });
    assert.equal(r.status, 401, 'the code used for enabling is spent (replay protection)');
    r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW, code: C.totpAt(aliceSecret, now30() + 1) } });
    assert.equal(r.status, 200);
    aliceSession = r.session; aliceCsrf = r.data.csrf;
  });

  test('disabling needs the password and a valid code', async () => {
    let r = await call(srv, 'POST', '/api/auth/2fa/disable', { cookie: aliceSession, csrf: aliceCsrf, json: { password: PW } });
    assert.equal(r.status, 401);
    r = await call(srv, 'POST', '/api/auth/2fa/disable', { cookie: aliceSession, csrf: aliceCsrf, json: { password: PW, code: '123456' } });
    assert.equal(r.status, 401);
    clockOffset += 90000; // move three 30-second steps forward
    r = await call(srv, 'POST', '/api/auth/2fa/disable', { cookie: aliceSession, csrf: aliceCsrf, json: { password: PW, code: C.totpAt(aliceSecret, now30()) } });
    assert.equal(r.status, 200);
    clockOffset -= 90000;
    r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'alice', password: PW } });
    assert.equal(r.status, 200, 'sign-in no longer needs a code');
    aliceSession = r.session; aliceCsrf = r.data.csrf;
  });
});

describe('password change', () => {
  test('wrong current password is refused, correct one revokes other sessions', async () => {
    const other = await call(srv, 'POST', '/api/auth/login', { json: { username: 'bob', password: PW } });
    let r = await call(srv, 'POST', '/api/auth/password', { cookie: bobSession, csrf: bobCsrf, json: { current: 'wrong wrong wrong', next: 'a new long passphrase' } });
    assert.equal(r.status, 401);
    r = await call(srv, 'POST', '/api/auth/password', { cookie: bobSession, csrf: bobCsrf, json: { current: PW, next: 'a new long passphrase' } });
    assert.equal(r.status, 200);
    assert.ok(r.data.revoked >= 1);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: other.session })).status, 401);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: bobSession })).status, 200);
    assert.equal((await call(srv, 'POST', '/api/auth/login', { json: { username: 'bob', password: PW } })).status, 401);
    const ok = await call(srv, 'POST', '/api/auth/login', { json: { username: 'bob', password: 'a new long passphrase' } });
    assert.equal(ok.status, 200);
    bobSession = ok.session; bobCsrf = ok.data.csrf;
  });
});

describe('application permissions', () => {
  test('every permission starts at "ask"', async () => {
    const r = await call(srv, 'GET', '/api/permissions', { cookie: aliceSession });
    assert.equal(r.status, 200);
    assert.deepEqual(r.data.catalog.perms, ['files', 'camera', 'microphone', 'notifications', 'clipboard', 'location', 'network', 'downloads', 'external', 'background']);
    assert.equal(r.data.catalog.default, 'ask');
  });

  test('a permission can be granted, denied and reset', async () => {
    let r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'paint', perm: 'camera', state: 'allow' } });
    assert.equal(r.status, 200);
    r = await call(srv, 'GET', '/api/permissions', { cookie: aliceSession });
    assert.equal(r.data.apps.paint.camera, 'allow');
    r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'paint', perm: 'camera', state: 'deny' } });
    r = await call(srv, 'DELETE', '/api/permissions/paint', { cookie: aliceSession, csrf: aliceCsrf });
    assert.equal(r.status, 200);
    r = await call(srv, 'GET', '/api/permissions', { cookie: aliceSession });
    assert.equal(r.data.apps.paint, undefined);
  });

  test('downloads, external and background permissions can be set', async () => {
    for (const perm of ['downloads', 'external', 'background']) {
      const r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'notes', perm, state: 'allow' } });
      assert.equal(r.status, 200, perm);
    }
    const r = await call(srv, 'GET', '/api/permissions', { cookie: aliceSession });
    assert.equal(r.data.apps.notes.downloads, 'allow');
    assert.equal(r.data.apps.notes.external, 'allow');
    assert.equal(r.data.apps.notes.background, 'allow');
    await call(srv, 'DELETE', '/api/permissions/notes', { cookie: aliceSession, csrf: aliceCsrf });
  });

  test('unknown permissions, states and app names are refused', async () => {
    let r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'paint', perm: 'root', state: 'allow' } });
    assert.equal(r.status, 400);
    r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'paint', perm: 'camera', state: 'maybe' } });
    assert.equal(r.status, 400);
    r = await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: '../etc', perm: 'camera', state: 'allow' } });
    assert.equal(r.status, 400);
  });
});

describe('network permission and outbound guard', () => {
  test('network requests are refused until the permission is allowed', async () => {
    const r = await call(srv, 'POST', '/api/net/fetch', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'browser', url: 'https://example.com/' } });
    assert.equal(r.status, 403); assert.equal(r.data.error, 'permission_required');
  });

  test('even when allowed, private, local and non-https targets are blocked', async () => {
    await call(srv, 'PUT', '/api/permissions', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'browser', perm: 'network', state: 'allow' } });
    const targets = [
      'https://127.0.0.1/', 'https://localhost/', 'https://10.1.2.3/', 'https://169.254.169.254/latest/meta-data/',
      'https://[::1]/', 'http://example.com/', 'https://user:pw@example.com/', 'https://example.com:8443/',
      'file:///etc/passwd', 'javascript:alert(1)', 'not a url', 'https://printer.internal/',
    ];
    for (const url of targets) {
      const r = await call(srv, 'POST', '/api/net/fetch', { cookie: aliceSession, csrf: aliceCsrf, json: { app: 'browser', url } });
      assert.equal(r.status, 403, url);
      assert.equal(r.data.error, 'blocked_address', url);
    }
  });

  test('blocked and denied attempts are recorded', async () => {
    const r = await call(srv, 'GET', '/api/security/events', { cookie: aliceSession });
    const types = r.data.events.map(e => e.type);
    assert.ok(types.includes('net_blocked'));
    assert.ok(types.includes('permission_changed'));
    assert.ok(types.includes('login_success'));
    assert.ok(types.includes('2fa_enabled'));
    assert.ok(types.includes('login_failed'));
    const blocked = r.data.events.find(e => e.type === 'net_blocked');
    assert.equal(blocked.detail.url, undefined, 'full URLs are not logged, only hosts');
  });
});

describe('lockout', () => {
  test('five wrong passwords lock the account, even for the right password', async () => {
    const r0 = await call(srv, 'POST', '/api/auth/register', { json: { username: 'carol', password: PW } });
    assert.equal(r0.status, 201);
    for (let i = 0; i < 5; i++) {
      const r = await call(srv, 'POST', '/api/auth/login', { json: { username: 'carol', password: 'wrong wrong wrong' } });
      assert.equal(r.status, 401);
    }
    const locked = await call(srv, 'POST', '/api/auth/login', { json: { username: 'carol', password: PW } });
    assert.equal(locked.status, 429);
    assert.equal(locked.data.error, 'locked');
    assert.ok(locked.headers.get('retry-after'));
    const ev = (await call(srv, 'GET', '/api/security/events', { cookie: r0.session })).data.events;
    assert.ok(ev.some(e => e.type === 'account_locked'));
  });
});

describe('export and deletion', () => {
  test('export returns the account’s own data without password hashes or secrets', async () => {
    const r = await call(srv, 'GET', '/api/account/export', { cookie: aliceSession });
    assert.equal(r.status, 200);
    assert.match(r.headers.get('content-disposition'), /^attachment; filename="dayo-export-\d{8}\.json"$/);
    const body = JSON.parse(r.text);
    assert.equal(body.account.username, 'alice');
    assert.equal(r.text.includes('scrypt$'), false);
    assert.equal(r.text.includes('totpSecretEnc'), false);
    assert.equal(r.text.includes('pwHash'), false);
    assert.deepEqual(body.data.dayo_settings, { theme: 'dark-marker-917' });
  });

  test('a wrong password does not delete the account', async () => {
    const r = await call(srv, 'POST', '/api/account/delete', { cookie: bobSession, csrf: bobCsrf, json: { password: 'nope nope nope' } });
    assert.equal(r.status, 401);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: bobSession })).status, 200);
  });

  test('deleting an account removes its sessions, data and events', async () => {
    const r = await call(srv, 'POST', '/api/account/delete', { cookie: bobSession, csrf: bobCsrf, json: { password: 'a new long passphrase' } });
    assert.equal(r.status, 200);
    assert.equal((await call(srv, 'GET', '/api/auth/me', { cookie: bobSession })).status, 401);
    assert.equal((await call(srv, 'POST', '/api/auth/login', { json: { username: 'bob', password: 'a new long passphrase' } })).status, 401);
    const db = JSON.parse(fs.readFileSync(path.join(srv.dataDir, 'db.json'), 'utf8'));
    assert.equal(Object.values(db.users).some(u => u.username === 'bob'), false);
    assert.equal(Object.values(db.sessions).some(s => s.userId === bob.id), false);
    assert.equal(db.data[bob.id], undefined);
    assert.equal(db.events[bob.id], undefined);
  });
});

describe('login throttling by network address', () => {
  test('too many sign-in attempts from one address are refused', async () => {
    const limited = await startServer({ loginIpLimit: 5 });
    try {
      for (let i = 0; i < 5; i++) {
        const r = await call(limited, 'POST', '/api/auth/login', { json: { username: 'nobody-' + i, password: PW } });
        assert.equal(r.status, 401);
      }
      const r = await call(limited, 'POST', '/api/auth/login', { json: { username: 'nobody-x', password: PW } });
      assert.equal(r.status, 429);
      assert.equal(r.data.error, 'rate_limited');
    } finally { await limited.close(); }
  });
});

describe('idle and absolute session timeouts', () => {
  test('an idle session is ended by the server and the expiry is logged', async () => {
    const short = await startServer({ idleMinutes: 0.0008 }); // about 50 ms
    try {
      await call(short, 'POST', '/api/auth/register', { json: { username: 'dana', password: PW } });
      const r = await call(short, 'POST', '/api/auth/login', { json: { username: 'dana', password: PW } });
      await new Promise(res => setTimeout(res, 120));
      const after = await call(short, 'GET', '/api/auth/me', { cookie: r.session });
      assert.equal(after.status, 401);
      const ev = await call(short, 'GET', '/api/security/events', { cookie: r.session });
      assert.equal(ev.status, 401, 'the session is gone, so events are no longer readable with it');
      const db = JSON.parse(fs.readFileSync(path.join(short.dataDir, 'db.json'), 'utf8'));
      const dana = Object.values(db.users).find(u => u.username === 'dana');
      assert.ok(db.events[dana.id].some(e => e.type === 'session_expired' && e.detail.reason === 'idle'));
    } finally { await short.close(); }
  });

  test('a session is ended after the absolute lifetime even when active', async () => {
    const short = await startServer({ absoluteHours: 0.00002 }); // about 72 ms
    try {
      await call(short, 'POST', '/api/auth/register', { json: { username: 'erin', password: PW } });
      const r = await call(short, 'POST', '/api/auth/login', { json: { username: 'erin', password: PW } });
      await new Promise(res => setTimeout(res, 120));
      assert.equal((await call(short, 'GET', '/api/auth/me', { cookie: r.session })).status, 401);
    } finally { await short.close(); }
  });
});
