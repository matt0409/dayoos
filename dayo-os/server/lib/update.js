'use strict';
// Update packages for Dayo OS.
//
// A package is one JSON document:
//   { format: 'dayo-update', formatVersion: 1, version, releasedAt, channel,
//     notes, changelog: [...], api, schema, compat: { minFrom?, maxFrom? },
//     migrations: [ { op: 'set_default'|'rename'|'remove', ... } ],
//     files: { 'index.html': { sha256, bytes, data: <base64> } },
//     signature: <base64 Ed25519 signature over the canonical JSON of everything else> }
//
// Rules that are enforced here, not in the UI:
//  - the signature must verify against the configured public key; without a key nothing is accepted
//  - every file hash and size must match the signed content
//  - only the web-app bundle (index.html) can be replaced; server code is never touched
//  - migrations are data operations from a closed list. Nothing in a package is executed.
const crypto = require('node:crypto');

const FORMAT = 'dayo-update';
const FORMAT_VERSION = 1;
const API_VERSION = 1;               // the server API level this code understands
const MAX_PACKAGE = 8 * 1024 * 1024;
const ALLOWED_FILES = ['index.html'];
const KEY_RE = /^dayo_[a-z_]{1,40}$/;
const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;
const MIG_OPS = ['set_default', 'rename', 'remove'];
const MAX_MIGRATIONS = 100;

class UpdateError extends Error {
  constructor(code, message, status = 400) { super(message); this.code = code; this.status = status; }
}

const sha256hex = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

function semverParts(v) {
  if (typeof v !== 'string' || !SEMVER_RE.test(v)) return null;
  return v.split('.').map(Number);
}
function cmpVersion(a, b) {
  const x = semverParts(a), y = semverParts(b);
  if (!x || !y) throw new UpdateError('bad_version', 'Version numbers must look like 1.2.3.');
  for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}

// Deterministic JSON: sorted keys, no undefined values. Signatures are made over this.
function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (v && typeof v === 'object') {
    return '{' + Object.keys(v).sort().filter(k => v[k] !== undefined)
      .map(k => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  }
  return JSON.stringify(v);
}

function loadPublicKey(pem) {
  if (!pem) throw new UpdateError('no_signing_key', 'The update signing key is not configured. Updates cannot be verified, so none can be installed.', 409);
  try { return crypto.createPublicKey(pem); }
  catch (e) { throw new UpdateError('bad_signing_key', 'The configured update signing key is not a valid Ed25519 public key.', 500); }
}

function validMigration(m) {
  if (!m || typeof m !== 'object' || Array.isArray(m)) return 'A migration is not an object.';
  if (!MIG_OPS.includes(m.op)) return `Unknown migration operation "${String(m.op).slice(0, 20)}".`;
  if (m.op === 'set_default') {
    if (!KEY_RE.test(m.key)) return 'A migration names an invalid setting key.';
    if (typeof m.value !== 'string' || m.value.length > 1024 * 1024) return 'A default value is missing or too large.';
    try { JSON.parse(m.value); } catch (e) { return 'A default value is not valid JSON.'; }
  } else if (m.op === 'rename') {
    if (!KEY_RE.test(m.from) || !KEY_RE.test(m.to) || m.from === m.to) return 'A rename names an invalid setting key.';
  } else if (m.op === 'remove') {
    if (!KEY_RE.test(m.key)) return 'A removal names an invalid setting key.';
  }
  return null;
}

// Full check of a package text. Returns { pkg, body, files } where files maps name -> Buffer.
function verifyPackage(text, publicKeyPem) {
  const key = loadPublicKey(publicKeyPem);
  if (typeof text !== 'string' || Buffer.byteLength(text, 'utf8') > MAX_PACKAGE) {
    throw new UpdateError('too_large', 'The update file is too large or empty.', 413);
  }
  let pkg;
  try { pkg = JSON.parse(text); }
  catch (e) { throw new UpdateError('bad_format', 'This file is not a Dayo OS update package.'); }
  if (!pkg || typeof pkg !== 'object' || Array.isArray(pkg) || pkg.format !== FORMAT || pkg.formatVersion !== FORMAT_VERSION) {
    throw new UpdateError('bad_format', 'This file is not a Dayo OS update package.');
  }
  const { signature, ...body } = pkg;
  if (typeof signature !== 'string' || !signature) throw new UpdateError('unsigned', 'This update is not signed. It was not installed.', 400);
  let sigOk = false;
  try { sigOk = crypto.verify(null, Buffer.from(canonical(body), 'utf8'), key, Buffer.from(signature, 'base64')); } catch (e) { sigOk = false; }
  if (!sigOk) throw new UpdateError('bad_signature', 'The update signature does not match. The file may be damaged or altered, so it was not installed.', 400);

  // Structure checks on signed content.
  if (!semverParts(body.version)) throw new UpdateError('bad_version', 'The update has an invalid version number.');
  if (typeof body.releasedAt !== 'string' || isNaN(Date.parse(body.releasedAt))) throw new UpdateError('bad_format', 'The update has an invalid release date.');
  if (typeof body.channel !== 'string' || body.channel.length > 20) throw new UpdateError('bad_format', 'The update has an invalid channel.');
  if (typeof body.notes !== 'string' || body.notes.length > 20000) throw new UpdateError('bad_format', 'The release notes are missing or too long.');
  if (!Array.isArray(body.changelog) || body.changelog.length > 200 || body.changelog.some(c => typeof c !== 'string' || c.length > 500)) {
    throw new UpdateError('bad_format', 'The changelog is invalid.');
  }
  if (!Number.isInteger(body.api) || body.api < 1) throw new UpdateError('bad_format', 'The update does not state its API level.');
  if (!Number.isInteger(body.schema) || body.schema < 1 || body.schema > 1000) throw new UpdateError('bad_format', 'The update does not state its data schema.');
  const compat = body.compat || {};
  if (typeof compat !== 'object' || (compat.minFrom !== undefined && !semverParts(compat.minFrom)) || (compat.maxFrom !== undefined && !semverParts(compat.maxFrom))) {
    throw new UpdateError('bad_format', 'The compatibility range is invalid.');
  }
  if (!Array.isArray(body.migrations) || body.migrations.length > MAX_MIGRATIONS) throw new UpdateError('bad_format', 'The migration list is invalid.');
  for (const m of body.migrations) {
    const problem = validMigration(m);
    if (problem) throw new UpdateError('bad_migration', problem);
  }

  // File integrity: every file listed must be allowed, and its hash and size must match.
  if (!body.files || typeof body.files !== 'object') throw new UpdateError('bad_format', 'The update contains no files.');
  const names = Object.keys(body.files);
  for (const n of names) if (!ALLOWED_FILES.includes(n)) throw new UpdateError('bad_file', `The update tries to replace "${n.slice(0, 40)}", which updates are not allowed to change.`);
  if (!names.includes('index.html')) throw new UpdateError('bad_format', 'The update does not include the Dayo OS app file.');
  const files = {};
  for (const n of names) {
    const f = body.files[n];
    if (!f || typeof f.data !== 'string' || typeof f.sha256 !== 'string' || !Number.isInteger(f.bytes)) {
      throw new UpdateError('bad_format', `The file entry for ${n} is invalid.`);
    }
    const buf = Buffer.from(f.data, 'base64');
    if (buf.length !== f.bytes || sha256hex(buf) !== f.sha256) {
      throw new UpdateError('integrity_failed', `The file ${n} does not match its checksum. It was not installed.`);
    }
    files[n] = buf;
  }
  return { pkg: body, files, bodyCanonical: canonical(body) };
}

// Is this package allowed to install on the current installation?
function checkCompat(pkg, current) {
  const problems = [];
  if (cmpVersion(pkg.version, current.version) <= 0) {
    problems.push(cmpVersion(pkg.version, current.version) === 0
      ? 'This version is already installed.'
      : 'This is older than the installed version. Downgrades are not installed.');
  }
  if (pkg.compat && pkg.compat.minFrom && cmpVersion(current.version, pkg.compat.minFrom) < 0) {
    problems.push(`This update needs Dayo OS ${pkg.compat.minFrom} or newer. You have ${current.version}.`);
  }
  if (pkg.compat && pkg.compat.maxFrom && cmpVersion(current.version, pkg.compat.maxFrom) > 0) {
    problems.push(`This update supports Dayo OS up to ${pkg.compat.maxFrom}. You have ${current.version}.`);
  }
  if (pkg.api > API_VERSION) problems.push(`This update needs API level ${pkg.api}. This server supports ${API_VERSION}.`);
  if (pkg.schema < current.schema) problems.push('This update would use an older data format than your data already has.');
  return { ok: problems.length === 0, problems };
}

// Apply declarative migrations to plain { key: jsonText } data. Never overwrites a value
// the user already has. Returns a new object and a list of human-readable changes.
function applyMigrations(data, ops) {
  const out = { ...data };
  const changes = [];
  for (const m of ops || []) {
    if (m.op === 'set_default') {
      if (!(m.key in out)) { out[m.key] = m.value; changes.push({ op: 'added', key: m.key }); }
    } else if (m.op === 'rename') {
      if (!(m.from in out)) continue;
      if (m.to in out) { changes.push({ op: 'kept', key: m.from, note: `kept both; ${m.to} already exists` }); continue; }
      out[m.to] = out[m.from]; delete out[m.from];
      changes.push({ op: 'renamed', key: m.from, to: m.to });
    } else if (m.op === 'remove') {
      if (m.key in out) { delete out[m.key]; changes.push({ op: 'removed', key: m.key }); }
    }
  }
  return { data: out, changes };
}

// Build and sign a package. Used by tools/sign-update.js and the tests.
function signPackage(fields, privateKeyPem) {
  const key = crypto.createPrivateKey(privateKeyPem);
  const body = {
    format: FORMAT,
    formatVersion: FORMAT_VERSION,
    version: fields.version,
    releasedAt: fields.releasedAt,
    channel: fields.channel || 'stable',
    notes: fields.notes || '',
    changelog: fields.changelog || [],
    api: fields.api || API_VERSION,
    schema: fields.schema || 1,
    compat: fields.compat || {},
    migrations: fields.migrations || [],
    files: {},
  };
  for (const [name, buf] of Object.entries(fields.files || {})) {
    body.files[name] = { sha256: sha256hex(buf), bytes: buf.length, data: buf.toString('base64') };
  }
  const signature = crypto.sign(null, Buffer.from(canonical(body), 'utf8'), key).toString('base64');
  return JSON.stringify({ ...body, signature }, null, 2);
}

module.exports = {
  FORMAT, FORMAT_VERSION, API_VERSION, MAX_PACKAGE, ALLOWED_FILES, KEY_RE,
  UpdateError, sha256hex, cmpVersion, canonical, verifyPackage, checkCompat, applyMigrations, signPackage,
};
