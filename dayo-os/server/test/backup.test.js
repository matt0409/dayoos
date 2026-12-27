'use strict';
const { test, describe, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createServer } = require('../server');
const BP = require('../lib/backup');

const PW = 'correct horse battery';
const PASS = 'backup passphrase 2026';
const dirs = [];
const servers = [];

function startServer(opts = {}, dataDir) {
  dataDir = dataDir || fs.mkdtempSync(path.join(os.tmpdir(), 'dayo-bk-'));
  dirs.push(dataDir);
  const inst = createServer({ dataDir, allowRegistration: true, loginIpLimit: 1000, ...opts });
  servers.push(inst);
  return new Promise((resolve) => inst.server.listen(0, '127.0.0.1', () => {
    const base = `http://127.0.0.1:${inst.server.address().port}`;
    resolve({ ...inst, base, origin: base, dataDir, close: () => new Promise(r => inst.server.close(r)) });
  }));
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
  let data = null;
  try { data = JSON.parse(text); } catch (e) { /* not JSON */ }
  return { status: res.status, data, text, headers: res.headers };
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
  for (const s of servers) { clearInterval(s.bkTimer); try { s.server.close(); s.server.closeAllConnections?.(); } catch (e) { /* already closed */ } }
  for (const d of dirs) fs.rmSync(d, { recursive: true, force: true });
});

// ----------------------------------------------------------- pure format checks
describe('backup payload', () => {
  const data = { dayo_settings: '{"theme":"dark"}', dayo_fs: '{"type":"folder","children":[]}' };

  test('builds a manifest whose checksums validate', () => {
    const p = BP.buildPayload(data, { kind: 'manual', label: 'test' });
    const info = BP.validatePayload(p);
    assert.equal(info.keyCount, 2);
    assert.equal(p.manifest.label, 'test');
  });

  test('detects a changed item (corruption)', () => {
    const p = BP.buildPayload(data, { kind: 'manual' });
    p.data.dayo_settings = '{"theme":"light"}';
    assert.throws(() => BP.validatePayload(p), (e) => e.code === 'corrupted');
  });

  test('detects a missing item (incomplete backup)', () => {
    const p = BP.buildPayload(data, { kind: 'manual' });
    delete p.data.dayo_fs;
    assert.throws(() => BP.validatePayload(p), (e) => e.code === 'incomplete');
  });

  test('rejects item names outside the Dayo namespace', () => {
    const p = BP.buildPayload(data, { kind: 'manual' });
    p.data['../etc/passwd'] = '{}';
    p.manifest.items['../etc/passwd'] = { bytes: 2, sha256: BP.sha256('{}') };
    assert.throws(() => BP.validatePayload(p), (e) => e.code === 'bad_key');
  });

  test('rejects an item that is not valid JSON', () => {
    const p = BP.buildPayload({ dayo_bad: 'not json' }, { kind: 'manual' });
    assert.throws(() => BP.validatePayload(p), (e) => e.code === 'bad_value' || e.code === 'corrupted');
  });

  test('rejects a payload with a damaged root checksum', () => {
    const p = BP.buildPayload(data, { kind: 'manual' });
    p.manifest.rootSha256 = '0'.repeat(64);
    assert.throws(() => BP.validatePayload(p), (e) => e.code === 'corrupted');
  });
});

describe('passphrase archives', () => {
  const payload = BP.buildPayload({ dayo_settings: '{"a":1}' }, { kind: 'manual' });

  test('round-trips with the right passphrase', async () => {
    const text = await BP.sealArchive(payload, PASS);
    assert.ok(!text.includes('"a":1'), 'plaintext must not appear in the archive');
    const back = await BP.openArchive(text, PASS);
    assert.deepEqual(back.data, payload.data);
  });

  test('refuses a short passphrase when sealing', async () => {
    await assert.rejects(BP.sealArchive(payload, 'short'), (e) => e.code === 'weak_passphrase');
  });

  test('a wrong passphrase is rejected', async () => {
    const text = await BP.sealArchive(payload, PASS);
    await assert.rejects(BP.openArchive(text, 'not the passphrase'), (e) => e.code === 'wrong_passphrase');
  });

  test('a tampered archive is rejected', async () => {
    const a = JSON.parse(await BP.sealArchive(payload, PASS));
    const ct = Buffer.from(a.data, 'base64'); ct[5] ^= 0xff; a.data = ct.toString('base64');
    await assert.rejects(BP.openArchive(JSON.stringify(a), PASS), (e) => e.code === 'wrong_passphrase');
  });

  test('a file that is not a backup gets a clear message', async () => {
    await assert.rejects(BP.openArchive('{"hello":1}', PASS), (e) => e.code === 'not_a_backup');
    await assert.rejects(BP.openArchive('<html>', PASS), (e) => e.code === 'not_a_backup');
  });

  test('a truncated archive is reported as damaged', async () => {
    const text = await BP.sealArchive(payload, PASS);
    await assert.rejects(BP.openArchive(text.slice(0, text.length - 40), PASS), (e) => e.code === 'not_a_backup' || e.code === 'corrupted');
  });

  test('refuses archives that ask for unreasonable key-derivation work', async () => {
    const a = JSON.parse(await BP.sealArchive(payload, PASS));
    a.kdf.N = 2 ** 30;
    await assert.rejects(BP.openArchive(JSON.stringify(a), PASS), (e) => e.code === 'bad_kdf');
  });
});

// ----------------------------------------------------------- HTTP flows
describe('backup and restore over the API', () => {
  let srv, alice;
  test('setup', async () => {
    srv = await startServer();
    alice = await signedIn(srv);
    await put(srv, alice, 'dayo_settings', { theme: 'dark', wallpaper: 'aurora' });
    await put(srv, alice, 'dayo_fs', { type: 'folder', name: 'Home', children: [{ type: 'file', name: 'notes.txt', content: 'v1' }] });
  });

  test('creates a manual backup and lists it as stored', async () => {
    const r = await call(srv, 'POST', '/api/backup/create', { ...as(alice), json: { label: 'before trip' } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal(r.data.kind, 'manual');
    assert.equal(r.data.keyCount, 2);
    const list = await call(srv, 'GET', '/api/backup/list', as(alice));
    assert.equal(list.data.backups[0].status, 'stored');
    alice.backupId = r.data.id;
  });

  test('preview shows what a restore would change, and marks nothing as unchanged yet', async () => {
    await put(srv, alice, 'dayo_settings', { theme: 'light', wallpaper: 'aurora' });
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/preview`, { ...as(alice), json: {} });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal(r.data.counts.changed, 1);
    assert.equal(r.data.counts.unchanged, 1);
    assert.ok(r.data.notIncluded.some(s => /password/i.test(s)));
  });

  test('restore needs the typed confirmation', async () => {
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/restore`, { ...as(alice), json: { password: PW } });
    assert.equal(r.status, 400); assert.equal(r.data.error, 'confirm_required');
    assert.equal((await get(srv, alice, 'dayo_settings')).theme, 'light', 'nothing changed');
  });

  test('restore needs the account password', async () => {
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/restore`, { ...as(alice), json: { password: 'wrong password!!', confirm: 'RESTORE' } });
    assert.equal(r.status, 401);
    assert.equal((await get(srv, alice, 'dayo_settings')).theme, 'light', 'nothing changed');
  });

  test('restore brings back the saved data and keeps a safety copy to undo', async () => {
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/restore`, { ...as(alice), json: { password: PW, confirm: 'RESTORE' } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal(r.data.undoId.length, 18);
    assert.equal((await get(srv, alice, 'dayo_settings')).theme, 'dark');
    alice.undoId = r.data.undoId;
  });

  test('undo returns to the state before the restore', async () => {
    const r = await call(srv, 'POST', '/api/backup/undo', { ...as(alice), json: { password: PW, confirm: 'RESTORE' } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal((await get(srv, alice, 'dayo_settings')).theme, 'light');
  });

  test('verify reports a healthy backup', async () => {
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/verify`, { ...as(alice), json: {} });
    assert.equal(r.data.status, 'ok');
  });

  test('a backup is private to its account (no cross-account access)', async () => {
    const bob = await signedIn(srv, 'bobby');
    const r = await call(srv, 'POST', `/api/backup/${alice.backupId}/preview`, { ...as(bob), json: {} });
    assert.equal(r.status, 404);
    const d = await call(srv, 'POST', `/api/backup/${alice.backupId}/download`, { ...as(bob), json: { passphrase: PASS } });
    assert.equal(d.status, 404);
    const l = await call(srv, 'GET', '/api/backup/list', as(bob));
    assert.equal(l.data.backups.length, 0);
  });

  test('mutating backup routes require the CSRF token', async () => {
    const r = await call(srv, 'POST', '/api/backup/create', { cookie: alice.cookie, json: {} });
    assert.equal(r.status, 403);
    assert.equal(r.data.error, 'bad_csrf');
  });

  test('download is a passphrase-sealed archive that can be imported back', async () => {
    const d = await call(srv, 'POST', `/api/backup/${alice.backupId}/download`, { ...as(alice), json: { passphrase: PASS } });
    assert.equal(d.status, 200);
    assert.match(d.headers.get('content-disposition'), /attachment; filename="dayo-backup-/);
    assert.ok(!d.text.includes('aurora'), 'archive must not contain readable data');
    const weak = await call(srv, 'POST', `/api/backup/${alice.backupId}/download`, { ...as(alice), json: { passphrase: 'short' } });
    assert.equal(weak.status, 400);
    alice.archive = d.text;
  });

  test('import rejects a wrong passphrase and a tampered file', async () => {
    let r = await call(srv, 'POST', '/api/backup/import', { ...as(alice), json: { archive: alice.archive, passphrase: 'a different passphrase' } });
    assert.equal(r.status, 401); assert.equal(r.data.error, 'wrong_passphrase');
    const bad = JSON.parse(alice.archive); bad.data = bad.data.slice(0, 40) + 'AAAA' + bad.data.slice(44);
    r = await call(srv, 'POST', '/api/backup/import', { ...as(alice), json: { archive: JSON.stringify(bad), passphrase: PASS } });
    assert.equal(r.status, 401);
    r = await call(srv, 'POST', '/api/backup/import', { ...as(alice), json: { archive: '{"x":1}', passphrase: PASS } });
    assert.equal(r.data.error, 'not_a_backup');
  });

  test('import of a valid archive adds it to the history', async () => {
    const r = await call(srv, 'POST', '/api/backup/import', { ...as(alice), json: { archive: alice.archive, passphrase: PASS } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    assert.equal(r.data.kind, 'import');
  });

  test('delete needs the password and removes the backup', async () => {
    const id = alice.backupId;
    let r = await call(srv, 'POST', `/api/backup/${id}/delete`, { ...as(alice), json: { password: 'nope nope nope' } });
    assert.equal(r.status, 401);
    r = await call(srv, 'POST', `/api/backup/${id}/delete`, { ...as(alice), json: { password: PW } });
    assert.equal(r.status, 200);
    r = await call(srv, 'POST', `/api/backup/${id}/verify`, { ...as(alice), json: {} });
    assert.equal(r.data.status, 'not_found');
  });
});

describe('recovery from damaged or missing backups', () => {
  test('a damaged backup file is detected, not restored, and reported clearly', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'carol');
    await put(srv, u, 'dayo_settings', { theme: 'dark' });
    const { data: made } = await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
    const file = path.join(srv.dataDir, 'backups', u.id, made.id + '.bak');
    const blob = fs.readFileSync(file, 'utf8');
    fs.writeFileSync(file, blob.slice(0, 60) + 'A' + blob.slice(61));
    const v = await call(srv, 'POST', `/api/backup/${made.id}/verify`, { ...as(u), json: {} });
    assert.equal(v.data.status, 'corrupted');
    await put(srv, u, 'dayo_settings', { theme: 'light' });
    const r = await call(srv, 'POST', `/api/backup/${made.id}/restore`, { ...as(u), json: { password: PW, confirm: 'RESTORE' } });
    assert.equal(r.status, 409); assert.equal(r.data.error, 'corrupted');
    assert.equal((await get(srv, u, 'dayo_settings')).theme, 'light', 'the current data was not touched');
    await srv.close();
  });

  test('a backup whose file went missing is listed as missing and cannot be restored', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'dave');
    const { data: made } = await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
    fs.rmSync(path.join(srv.dataDir, 'backups', u.id, made.id + '.bak'));
    const l = await call(srv, 'GET', '/api/backup/list', as(u));
    assert.equal(l.data.backups[0].status, 'missing');
    const r = await call(srv, 'POST', `/api/backup/${made.id}/restore`, { ...as(u), json: { password: PW, confirm: 'RESTORE' } });
    assert.equal(r.status, 409); assert.equal(r.data.error, 'missing');
    await srv.close();
  });

  test('interrupted writes and orphan files are removed when the server starts again', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'erin');
    const dir = path.join(srv.dataDir, 'backups', u.id);
    await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
    fs.writeFileSync(path.join(dir, 'aaaaaaaaaaaaaaaaaa.bak.tmp'), 'half written');
    fs.writeFileSync(path.join(dir, 'bbbbbbbbbbbbbbbbbb.bak'), 'no record points here');
    const dataDir = srv.dataDir;
    await new Promise(r => srv.server.close(r));
    clearInterval(srv.bkTimer);
    const again = await startServer({}, dataDir);
    const files = fs.readdirSync(path.join(dataDir, 'backups', u.id));
    assert.equal(files.length, 1, 'only the recorded backup remains: ' + files.join(','));
    assert.ok(files[0].endsWith('.bak') && !files[0].startsWith('aaaa') && !files[0].startsWith('bbbb'));
    await again.close();
  });
});

describe('scheduled backups', () => {
  test('daily backups run when due, not twice in one day, and old ones are pruned', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'frank');
    await put(srv, u, 'dayo_settings', { theme: 'dark' });
    let r = await call(srv, 'PUT', '/api/backup/settings', { ...as(u), json: { frequency: 'daily', keep: 2 } });
    assert.equal(r.status, 200, JSON.stringify(r.data));
    const day = 86400000;
    const t0 = Date.now();
    assert.equal(srv.runScheduledBackups(t0), 1, 'first run is due');
    assert.equal(srv.runScheduledBackups(t0 + 1000), 0, 'not due again the same day');
    assert.equal(srv.runScheduledBackups(t0 + day + 1), 1);
    assert.equal(srv.runScheduledBackups(t0 + 2 * day + 1), 1);
    const l = await call(srv, 'GET', '/api/backup/list', as(u));
    assert.equal(l.data.backups.filter(b => b.kind === 'auto').length, 2, 'keep=2 prunes the oldest');
    await srv.close();
  });

  test('"off" makes no backups', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'gina');
    await call(srv, 'PUT', '/api/backup/settings', { ...as(u), json: { frequency: 'off' } });
    assert.equal(srv.runScheduledBackups(Date.now() + 90 * 86400000), 0);
    await srv.close();
  });

  test('the schedule is validated', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'hank');
    let r = await call(srv, 'PUT', '/api/backup/settings', { ...as(u), json: { frequency: 'hourly' } });
    assert.equal(r.status, 400);
    r = await call(srv, 'PUT', '/api/backup/settings', { ...as(u), json: { frequency: 'weekly', keep: 500 } });
    assert.equal(r.status, 400);
    await srv.close();
  });

  test('manual backups are capped and the cap is explained', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'ivy');
    for (let i = 0; i < 20; i++) {
      const r = await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
      assert.equal(r.status, 200);
    }
    const r = await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
    assert.equal(r.status, 409); assert.equal(r.data.error, 'backup_limit');
    await srv.close();
  });

  test('deleting an account removes its backups from disk', async () => {
    const srv = await startServer();
    const u = await signedIn(srv, 'jack');
    await call(srv, 'POST', '/api/backup/create', { ...as(u), json: {} });
    const dir = path.join(srv.dataDir, 'backups', u.id);
    assert.ok(fs.existsSync(dir));
    const r = await call(srv, 'POST', '/api/account/delete', { ...as(u), json: { password: PW } });
    assert.equal(r.status, 200);
    assert.ok(!fs.existsSync(dir));
    await srv.close();
  });
});
