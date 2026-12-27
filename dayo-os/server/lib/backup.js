'use strict';
// Backup format and integrity checks for Dayo OS.
//
// A backup payload is { manifest, data }:
//   data      : { "dayo_key": "<JSON text>", ... }   one entry per saved item
//   manifest  : version, createdAt, kind, label, keyCount, totalBytes,
//               items: { key: { bytes, sha256 } }, rootSha256
// rootSha256 is a hash over the sorted item hashes, so a changed, missing or
// extra item is detected. Passwords, sessions, 2FA secrets and permissions are
// never part of a payload.
//
// A downloadable archive is the payload sealed with a passphrase:
//   scrypt (per-archive salt) -> AES-256-GCM. Without the passphrase the
//   archive cannot be read or altered undetected.
const crypto = require('node:crypto');

const FORMAT = 'dayo-backup';
const VERSION = 1;
const AAD = 'dayo-backup-v1';
const KEY_RE = /^dayo_[a-z_]{1,40}$/;
const MIN_PASSPHRASE = 12;
const LIMITS = { keys: 200, item: 4 * 1024 * 1024, total: 16 * 1024 * 1024, archive: 32 * 1024 * 1024 };
// Upper bounds stop a hostile archive from forcing huge scrypt work.
const KDF_MAX = { N: 2 ** 17, r: 16, p: 4 };
const KDF_DEFAULT = { N: 16384, r: 8, p: 1 };

class BackupError extends Error {
  constructor(code, message, status = 400) { super(message); this.code = code; this.status = status; }
}

const sha256 = (s) => crypto.createHash('sha256').update(s, 'utf8').digest('hex');

function rootOf(items) {
  const keys = Object.keys(items).sort();
  return sha256(keys.map(k => `${k}:${items[k].bytes}:${items[k].sha256}`).join('\n'));
}

// Build a payload from plain { key: jsonText } data.
function buildPayload(data, meta) {
  const items = {};
  let total = 0;
  for (const key of Object.keys(data).sort()) {
    const text = data[key];
    const bytes = Buffer.byteLength(text, 'utf8');
    items[key] = { bytes, sha256: sha256(text) };
    total += bytes;
  }
  const manifest = {
    version: VERSION,
    createdAt: meta.createdAt || new Date().toISOString(),
    kind: meta.kind || 'manual',
    label: String(meta.label || '').slice(0, 80),
    keyCount: Object.keys(items).length,
    totalBytes: total,
    items,
    rootSha256: rootOf(items),
  };
  return { manifest, data: Object.fromEntries(Object.keys(items).map(k => [k, data[k]])) };
}

// Check a payload from any source. Throws BackupError with a plain-language message.
function validatePayload(payload) {
  if (!payload || typeof payload !== 'object' || !payload.manifest || typeof payload.data !== 'object' || !payload.data) {
    throw new BackupError('bad_structure', 'This file is not a complete Dayo OS backup.');
  }
  const m = payload.manifest;
  if (m.version !== VERSION) throw new BackupError('bad_version', `This backup uses format version ${m.version}, which this Dayo OS cannot read.`);
  const keys = Object.keys(payload.data);
  if (keys.length > LIMITS.keys) throw new BackupError('too_many_items', 'This backup holds more items than Dayo OS allows.');
  for (const k of keys) {
    if (!KEY_RE.test(k)) throw new BackupError('bad_key', `The backup contains an item with an unknown name ("${k.slice(0, 40)}").`);
  }
  if (!m.items || typeof m.items !== 'object') throw new BackupError('bad_manifest', 'The backup manifest is damaged.');
  const listed = Object.keys(m.items).sort();
  const present = keys.slice().sort();
  const missing = listed.filter(k => !(k in payload.data));
  const extra = present.filter(k => !(k in m.items));
  if (missing.length || extra.length) {
    throw new BackupError('incomplete', `The backup is incomplete: ${missing.length} item(s) missing, ${extra.length} unexpected. It was probably cut off while being saved.`);
  }
  let total = 0;
  for (const k of keys) {
    const text = payload.data[k];
    if (typeof text !== 'string') throw new BackupError('bad_value', `The item "${k}" is not stored as text.`);
    const bytes = Buffer.byteLength(text, 'utf8');
    if (bytes > LIMITS.item) throw new BackupError('item_too_large', `The item "${k}" is larger than Dayo OS allows.`);
    try { JSON.parse(text); } catch (e) { throw new BackupError('bad_value', `The item "${k}" is damaged (not valid data).`); }
    if (bytes !== m.items[k].bytes || sha256(text) !== m.items[k].sha256) {
      throw new BackupError('corrupted', `The item "${k}" does not match its checksum. The backup is corrupted.`);
    }
    total += bytes;
  }
  if (total > LIMITS.total) throw new BackupError('too_large', 'The backup is larger than the storage limit.');
  if (rootOf(m.items) !== m.rootSha256) throw new BackupError('corrupted', 'The backup checksum does not match. The backup is corrupted.');
  return { keyCount: keys.length, totalBytes: total, rootSha256: m.rootSha256, createdAt: m.createdAt, kind: m.kind, label: m.label };
}

// ---- Passphrase sealing for downloadable archives
function deriveArchiveKey(passphrase, salt, kdf) {
  return new Promise((resolve, reject) => {
    crypto.scrypt(passphrase, salt, 32, { N: kdf.N, r: kdf.r, p: kdf.p, maxmem: 128 * 1024 * 1024 },
      (err, key) => (err ? reject(err) : resolve(key)));
  });
}

async function sealArchive(payload, passphrase) {
  if (typeof passphrase !== 'string' || passphrase.length < MIN_PASSPHRASE) {
    throw new BackupError('weak_passphrase', `Use a passphrase of at least ${MIN_PASSPHRASE} characters. It is needed to open the backup later.`);
  }
  const salt = crypto.randomBytes(16);
  const iv = crypto.randomBytes(12);
  const key = await deriveArchiveKey(passphrase, salt, KDF_DEFAULT);
  const c = crypto.createCipheriv('aes-256-gcm', key, iv);
  c.setAAD(Buffer.from(AAD, 'utf8'));
  const ct = Buffer.concat([c.update(JSON.stringify(payload), 'utf8'), c.final()]);
  return JSON.stringify({
    format: FORMAT,
    version: VERSION,
    createdAt: payload.manifest.createdAt,
    keyCount: payload.manifest.keyCount,
    kdf: { name: 'scrypt', ...KDF_DEFAULT, salt: salt.toString('base64') },
    cipher: 'aes-256-gcm',
    iv: iv.toString('base64'),
    tag: c.getAuthTag().toString('base64'),
    data: ct.toString('base64'),
  }, null, 1);
}

// Open an archive file's text. Returns the validated payload.
async function openArchive(text, passphrase) {
  if (typeof text !== 'string' || text.length > LIMITS.archive) {
    throw new BackupError('too_large', 'That file is too large or is not a backup archive.');
  }
  let a;
  try { a = JSON.parse(text); } catch (e) { throw new BackupError('not_a_backup', 'That file is not a Dayo OS backup (it is not valid JSON).'); }
  if (!a || a.format !== FORMAT) throw new BackupError('not_a_backup', 'That file is not a Dayo OS backup.');
  if (a.version !== VERSION) throw new BackupError('bad_version', `This backup uses format version ${a.version}, which this Dayo OS cannot read.`);
  if (typeof passphrase !== 'string' || !passphrase) throw new BackupError('passphrase_required', 'Enter the passphrase this backup was created with.');
  const kdf = a.kdf || {};
  if (kdf.name !== 'scrypt' || !Number.isInteger(kdf.N) || kdf.N < 1024 || kdf.N > KDF_MAX.N || (kdf.N & (kdf.N - 1))
      || !Number.isInteger(kdf.r) || kdf.r < 1 || kdf.r > KDF_MAX.r || !Number.isInteger(kdf.p) || kdf.p < 1 || kdf.p > KDF_MAX.p) {
    throw new BackupError('bad_kdf', 'The backup uses unsupported encryption settings.');
  }
  const salt = Buffer.from(String(kdf.salt || ''), 'base64');
  const iv = Buffer.from(String(a.iv || ''), 'base64');
  const tag = Buffer.from(String(a.tag || ''), 'base64');
  const ct = Buffer.from(String(a.data || ''), 'base64');
  if (salt.length !== 16 || iv.length !== 12 || tag.length !== 16 || !ct.length) {
    throw new BackupError('corrupted', 'The backup is incomplete or damaged.');
  }
  const key = await deriveArchiveKey(passphrase, salt, kdf);
  let plain;
  try {
    const d = crypto.createDecipheriv('aes-256-gcm', key, iv);
    d.setAAD(Buffer.from(AAD, 'utf8'));
    d.setAuthTag(tag);
    plain = Buffer.concat([d.update(ct), d.final()]).toString('utf8');
  } catch (e) {
    throw new BackupError('wrong_passphrase', 'The passphrase is wrong, or the backup file is corrupted.', 401);
  }
  let payload;
  try { payload = JSON.parse(plain); } catch (e) { throw new BackupError('corrupted', 'The backup is damaged.'); }
  validatePayload(payload);
  return payload;
}

module.exports = {
  BackupError, buildPayload, validatePayload, sealArchive, openArchive, sha256,
  FORMAT, VERSION, KEY_RE, MIN_PASSPHRASE, LIMITS,
};
