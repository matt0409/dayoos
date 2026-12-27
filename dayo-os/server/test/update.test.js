'use strict';
const { test, describe, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { createServer } = require('../server');
const UPD = require('../lib/update');

const PW = 'correct horse battery';
const dirs = [], servers = [];
const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
const PUB = publicKey.export({ type: 'spki', format: 'pem' });
const PRIV = privateKey.export({ type: 'pkcs8', format: 'pem' });
const other = crypto.generateKeyPairSync('ed25519');
const OTHER_PUB = other.publicKey.export({ type: 'spki', format: 'pem' });
const OLD_HTML = '<html><!-- dayo 1.0.0 --></html>';
const NEW_HTML = '<html><!-- dayo 1.1.0 --></html>';

function pkgText(over = {}, priv = PRIV) {
  return UPD.signPackage({
    version: '1.1.0', releasedAt: '2026-12-27T00:00:00Z', notes: 'Notes', changelog: ['Change'],
    files: { 'index.html': Buffer.from(NEW_HTML) }, ...over,
  }, priv);
}

async function startServer(opts = {}) {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dayo-upd-'));
  dirs.push(dataDir);
  const indexPath = path.join(dataDir, 'index.html');
  fs.writeFileSync(indexPath, OLD_HTML);
  const inst = createServer({ dataDir, indexPath, allowRegistration: true, loginIpLimit: 1000,
    updatePublicKey: PUB, updateUrl: '', ...opts });
  servers.push(inst);
  await new Promise(r => inst.server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${inst.server.address().port}`;
  return { ...inst, base, origin: base, dataDir, indexPath };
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
async function signedIn(srv, username = 'alice') {
  const r = await call(srv, 'POST', '/api/auth/register', { json: { username, password: PW } });
  assert.equal(r.status, 201, JSON.stringify(r.data));
  const cookie = /dayo_session=([^;]+)/.exec(r.headers.get('set-cookie'))[1];
  const id = Object.values(srv.db.users).find(x => x.username === username).id;
  return { cookie, csrf: r.data.csrf, id, username };
}
const as = (u) => ({ cookie: u.cookie, csrf: u.csrf });
async function put(srv, u, key, value) {
  const r = await call(srv, 'PUT', '/api/data/' + key, { ...as(u), json: { value: JSON.stringify(value) } });
  assert.equal(r.status, 200, JSON.stringify(r.data));
}
async function get(srv, u, key) {
  const r = await call(srv, 'GET', '/api/data/' + key, as(u));
  return r.status === 200 ? JSON.parse(r.data.value) : undefined;
}

after(() => {
  for (const s of servers) { clearInterval(s.updTimer); clearInterval(s.bkTimer); try { s.server.close(); s.server.closeAllConnections?.(); } catch (e) { /* closed */ } }
  for (const d of dirs) fs.rmSync(d, { recursive: true, force: true });
});

describe('update package verification', () => {
  test('a correctly signed package is accepted', () => {
    const v = UPD.verifyPackage(pkgText(), PUB);
    assert.equal(v.pkg.version, '1.1.0');
    assert.equal(v.files['index.html'].toString(), NEW_HTML);
  });
  test('no configured key means nothing is accepted', () => {
    assert.throws(() => UPD.verifyPackage(pkgText(), null), e => e.code === 'no_signing_key');
  });
  test('a package signed by another key is rejected', () => {
    assert.throws(() => UPD.verifyPackage(pkgText({}, other.privateKey.export({ type: 'pkcs8', format: 'pem' })), PUB), e => e.code === 'bad_signature');
  });
  test('edited release notes break the signature', () => {
    const t = pkgText().replace('"Notes"', '"Evil notes"');
    assert.throws(() => UPD.verifyPackage(t, PUB), e => e.code === 'bad_signature');
  });
  test('an unsigned package is rejected with a clear message', () => {
    const o = JSON.parse(pkgText()); delete o.signature;
    assert.throws(() => UPD.verifyPackage(JSON.stringify(o), PUB), e => e.code === 'unsigned');
  });
  test('a file whose content does not match its signed hash is rejected', () => {
    // Signed correctly, but the file data was swapped after the hash was computed.
    const body = JSON.parse(pkgText()); delete body.signature;
    body.files['index.html'].data = Buffer.from('<html>other</html>').toString('base64');
    const sig = crypto.sign(null, Buffer.from(UPD.canonical(body)), PRIV).toString('base64');
    assert.throws(() => UPD.verifyPackage(JSON.stringify({ ...body, signature: sig }), PUB), e => e.code === 'integrity_failed');
  });
  test('packages may only replace the web-app bundle', () => {
    const body = JSON.parse(pkgText()); delete body.signature;
    body.files['server.js'] = { sha256: UPD.sha256hex(Buffer.from('x')), bytes: 1, data: Buffer.from('x').toString('base64') };
    const sig = crypto.sign(null, Buffer.from(UPD.canonical(body)), PRIV).toString('base64');
    assert.throws(() => UPD.verifyPackage(JSON.stringify({ ...body, signature: sig }), PUB), e => e.code === 'bad_file');
  });
  test('a package without the app file is rejected', () => {
    assert.throws(() => UPD.verifyPackage(pkgText({ files: {} }), PUB), e => e.code === 'bad_format');
  });
  test('wrong format and oversize input are rejected', () => {
    assert.throws(() => UPD.verifyPackage('{"hello":1}', PUB), e => e.code === 'bad_format');
    assert.throws(() => UPD.verifyPackage('x'.repeat(UPD.MAX_PACKAGE + 1), PUB), e => e.code === 'too_large');
    assert.throws(() => UPD.verifyPackage('not json', PUB), e => e.code === 'bad_format');
  });
  test('invalid migrations are rejected even when signed', () => {
    assert.throws(() => UPD.verifyPackage(pkgText({ migrations: [{ op: 'run_code', key: 'dayo_x' }] }), PUB), e => e.code === 'bad_migration');
    assert.throws(() => UPD.verifyPackage(pkgText({ migrations: [{ op: 'remove', key: '../etc' }] }), PUB), e => e.code === 'bad_migration');
    assert.throws(() => UPD.verifyPackage(pkgText({ migrations: [{ op: 'set_default', key: 'dayo_a', value: '{bad' }] }), PUB), e => e.code === 'bad_migration');
  });
});

describe('compatibility and migrations', () => {
  const cur = { version: '1.0.0', schema: 1, api: 1 };
  test('a newer compatible version passes', () => {
    assert.equal(UPD.checkCompat({ version: '1.1.0', schema: 1, api: 1, compat: {} }, cur).ok, true);
  });
  test('the same or an older version is refused', () => {
    assert.match(UPD.checkCompat({ version: '1.0.0', schema: 1, api: 1 }, cur).problems[0], /already installed/);
    assert.match(UPD.checkCompat({ version: '0.9.0', schema: 1, api: 1 }, cur).problems[0], /older/);
  });
  test('version ranges and API level are checked', () => {
    assert.equal(UPD.checkCompat({ version: '2.0.0', schema: 1, api: 1, compat: { minFrom: '1.5.0' } }, cur).ok, false);
    assert.equal(UPD.checkCompat({ version: '2.0.0', schema: 1, api: 1, compat: { maxFrom: '0.9.0' } }, cur).ok, false);
    assert.equal(UPD.checkCompat({ version: '1.1.0', schema: 1, api: 99 }, cur).ok, false);
  });
  test('a package that would use an older data format is refused', () => {
    assert.equal(UPD.checkCompat({ version: '1.1.0', schema: 1, api: 1 }, { ...cur, schema: 2 }).ok, false);
  });
  test('set_default never overwrites a value the user has', () => {
    const r = UPD.applyMigrations({ dayo_theme: '"dark"' }, [{ op: 'set_default', key: 'dayo_theme', value: '"light"' }, { op: 'set_default', key: 'dayo_font', value: '"sans"' }]);
    assert.equal(r.data.dayo_theme, '"dark"');
    assert.equal(r.data.dayo_font, '"sans"');
  });
  test('rename keeps both values when the target already exists', () => {
    const kept = UPD.applyMigrations({ dayo_old: '1', dayo_new: '2' }, [{ op: 'rename', from: 'dayo_old', to: 'dayo_new' }]);
    assert.deepEqual(kept.data, { dayo_old: '1', dayo_new: '2' });
    const moved = UPD.applyMigrations({ dayo_old: '1' }, [{ op: 'rename', from: 'dayo_old', to: 'dayo_new' }]);
    assert.deepEqual(moved.data, { dayo_new: '1' });
  });
  test('remove only deletes the named key and reports it', () => {
    const r = UPD.applyMigrations({ dayo_a: '1', dayo_b: '2' }, [{ op: 'remove', key: 'dayo_a' }]);
    assert.deepEqual(r.data, { dayo_b: '2' });
    assert.deepEqual(r.changes, [{ op: 'removed', key: 'dayo_a' }]);
  });
  test('canonical JSON is stable regardless of key order', () => {
    assert.equal(UPD.canonical({ b: 1, a: [2, { d: 1, c: 2 }] }), UPD.canonical({ a: [2, { c: 2, d: 1 }], b: 1 }));
  });
});

describe('update API', () => {
  test('status reports that no source is configured instead of inventing updates', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    const r = await call(srv, 'GET', '/api/update/status', as(u));
    assert.equal(r.status, 200);
    assert.equal(r.data.source.configured, false);
    assert.equal(r.data.available, null);
    assert.equal(r.data.current.version, '1.0.0');
    const c = await call(srv, 'POST', '/api/update/check', { ...as(u), json: {} });
    assert.equal(c.status, 409);
    assert.equal(c.data.error, 'source_not_configured');
  });

  test('unauthenticated access is refused', async () => {
    const srv = await startServer();
    const r = await call(srv, 'GET', '/api/update/status');
    assert.equal(r.status, 401);
  });

  test('an unsigned or altered import is refused and nothing is stored', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    const o = JSON.parse(pkgText()); delete o.signature;
    const r = await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: JSON.stringify(o) } });
    assert.equal(r.status, 400);
    assert.equal(r.data.error, 'unsigned');
    assert.equal(fs.existsSync(path.join(srv.dataDir, 'updates', 'available.dayo-update')), false);
  });

  test('a signed import is stored, shown as unseen, and an equal version is refused', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    const ok = await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText() } });
    assert.equal(ok.status, 200);
    assert.equal(ok.data.available.version, '1.1.0');
    assert.equal(ok.data.available.source, 'import');
    assert.equal(ok.data.unseen, true);
    assert.deepEqual(ok.data.available.changelog, ['Change']);
    const same = await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText({ version: '1.0.0' }) } });
    assert.equal(same.status, 409);
    const seen = await call(srv, 'POST', '/api/update/seen', { ...as(u), json: { version: '1.1.0' } });
    assert.equal(seen.status, 200);
    const st = await call(srv, 'GET', '/api/update/status', as(u));
    assert.equal(st.data.unseen, false);
  });

  test('installing needs the password and the typed word, and the bundle is only replaced after both', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText() } });
    const noPw = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'UPDATE', password: 'wrong wrong wrong' } });
    assert.equal(noPw.status, 401);
    const noWord = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'yes', password: PW } });
    assert.equal(noWord.status, 400);
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), OLD_HTML);
  });

  test('a successful install swaps the bundle, migrates data safely, backs up first, and can be rolled back', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    await put(srv, u, 'dayo_theme', 'dark');
    await put(srv, u, 'dayo_old_font', 'serif');
    const pkg = pkgText({ migrations: [
      { op: 'set_default', key: 'dayo_theme', value: '"light"' },
      { op: 'set_default', key: 'dayo_density', value: '"compact"' },
      { op: 'rename', from: 'dayo_old_font', to: 'dayo_font' },
      { op: 'remove', key: 'dayo_nothing_here' },
    ] });
    await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkg } });
    const r = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'UPDATE', password: PW } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal(r.data.version, '1.1.0');
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), NEW_HTML);
    // user data: existing value kept, default added, rename applied
    assert.equal(await get(srv, u, 'dayo_theme'), 'dark');
    assert.equal(await get(srv, u, 'dayo_density'), 'compact');
    assert.equal(await get(srv, u, 'dayo_font'), 'serif');
    assert.equal(await get(srv, u, 'dayo_old_font'), undefined);
    // a pre-update backup exists and is the safety copy named in the response
    const list = await call(srv, 'GET', '/api/backup/list', as(u));
    const safety = list.data.backups.find(b => b.id === r.data.safetyBackupId);
    assert.ok(safety && safety.kind === 'pre-update');
    // history records the success
    const st = await call(srv, 'GET', '/api/update/status', as(u));
    assert.equal(st.data.current.version, '1.1.0');
    assert.equal(st.data.history[0].status, 'success');
    assert.equal(st.data.rollback.available, true);
    // rollback restores the old bundle, and the data stays as it is (the backup can undo data)
    const rb = await call(srv, 'POST', '/api/update/rollback', { ...as(u), json: { confirm: 'ROLLBACK', password: PW } });
    assert.equal(rb.status, 200, JSON.stringify(rb.data));
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), OLD_HTML);
    assert.equal(rb.data.version, '1.0.0');
  });

  test('a failed swap leaves the old bundle in place and records the error', async () => {
    const srv = await startServer({ updateFault: (step) => { if (step === 'after-swap') throw new Error('disk full (simulated)'); } });
    const u = await signedIn(srv);
    await put(srv, u, 'dayo_theme', 'dark');
    await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText({ migrations: [{ op: 'set_default', key: 'dayo_theme', value: '"light"' }] }) } });
    const r = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'UPDATE', password: PW } });
    assert.equal(r.status, 500);
    assert.equal(r.data.error, 'update_failed');
    assert.equal(r.data.restored, true);
    assert.match(r.data.message, /still on 1\.0\.0/);
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), OLD_HTML);
    assert.equal(await get(srv, u, 'dayo_theme'), 'dark');
    const st = await call(srv, 'GET', '/api/update/status', as(u));
    assert.equal(st.data.current.version, '1.0.0');
    assert.equal(st.data.history[0].status, 'failed');
    assert.equal(st.data.history[0].step, 'swap');
    assert.ok(st.data.history[0].error.message.includes('disk full'));
  });

  test('a package that is not compatible is refused at install time', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText({ version: '1.2.0', compat: { minFrom: '1.5.0' } }) } });
    const r = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'UPDATE', password: PW } });
    assert.equal(r.status, 409);
    assert.equal(r.data.error, 'incompatible');
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), OLD_HTML);
  });

  test('a stored package that was edited on disk is re-verified and refused', async () => {
    const srv = await startServer();
    const u = await signedIn(srv);
    await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText() } });
    const f = path.join(srv.dataDir, 'updates', 'available.dayo-update');
    fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace('"Notes"', '"Changed"'));
    const r = await call(srv, 'POST', '/api/update/install', { ...as(u), json: { confirm: 'UPDATE', password: PW } });
    assert.equal(r.status, 400);
    assert.equal(r.data.error, 'bad_signature');
    assert.equal(fs.readFileSync(srv.indexPath, 'utf8'), OLD_HTML);
  });

  test('users whose data is in an older format can migrate their own data', async () => {
    const srv = await startServer();
    const a = await signedIn(srv, 'alice');
    const b = await signedIn(srv, 'bobby');
    await put(srv, b, 'dayo_theme', 'dark');
    const pkg = pkgText({ schema: 2, migrations: [{ op: 'set_default', key: 'dayo_density', value: '"compact"' }] });
    await call(srv, 'POST', '/api/update/import', { ...as(a), json: { package: pkg } });
    await call(srv, 'POST', '/api/update/install', { ...as(a), json: { confirm: 'UPDATE', password: PW } });
    const stB = await call(srv, 'GET', '/api/update/status', as(b));
    assert.equal(stB.data.pending.required, true);
    assert.equal(await get(srv, b, 'dayo_density'), undefined);
    const m = await call(srv, 'POST', '/api/update/migrate', { ...as(b), json: { confirm: 'MIGRATE', password: PW } });
    assert.equal(m.status, 200, JSON.stringify(m.data));
    assert.equal(await get(srv, b, 'dayo_density'), 'compact');
    assert.equal(await get(srv, b, 'dayo_theme'), 'dark');
    const stB2 = await call(srv, 'GET', '/api/update/status', as(b));
    assert.equal(stB2.data.pending.required, false);
  });

  test('the signing key from a different owner is never accepted by the server', async () => {
    const srv = await startServer({ updatePublicKey: OTHER_PUB });
    const u = await signedIn(srv);
    const r = await call(srv, 'POST', '/api/update/import', { ...as(u), json: { package: pkgText() } });
    assert.equal(r.status, 400);
    assert.equal(r.data.error, 'bad_signature');
  });
});
