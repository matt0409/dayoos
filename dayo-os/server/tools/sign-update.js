#!/usr/bin/env node
'use strict';
// Maintainer tool for Dayo OS update packages.
//
//   node tools/sign-update.js keygen <dir>
//       Creates update-signing.key (PRIVATE: keep it offline, never deploy it) and
//       update-signing.pub (PUBLIC: deploy it as server/update-signing.pub or DAYO_UPDATE_PUBKEY).
//
//   node tools/sign-update.js sign --key <private.pem> --bundle <index.html> \
//        --version 1.1.0 --released 2026-12-27 --notes <notes.md> \
//        [--changelog "Fix x" --changelog "Add y"] [--schema 1] [--api 1] \
//        [--min-from 1.0.0] [--max-from 1.9.9] [--migrations <m.json>] --out <file.dayo-update>
//
// The tool never modifies the server. Migrations are a JSON array of operations, e.g.
//   [{"op":"set_default","key":"dayo_theme","value":"\"light\""}]
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const UPD = require('../lib/update');

function args(list) {
  const out = { changelog: [] };
  for (let i = 0; i < list.length; i++) {
    const a = list[i];
    if (!a.startsWith('--')) { out._.push(a); continue; }
    const k = a.slice(2);
    const v = list[i + 1];
    if (k === 'changelog') out.changelog.push(v);
    else out[k] = v;
    i++;
  }
  return out;
}

function keygen(dir) {
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  fs.writeFileSync(path.join(dir, 'update-signing.key'), privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
  fs.writeFileSync(path.join(dir, 'update-signing.pub'), publicKey.export({ type: 'spki', format: 'pem' }));
  console.log(`Wrote ${dir}/update-signing.key (private, keep offline) and ${dir}/update-signing.pub (public).`);
}

function sign(a) {
  const need = ['key', 'bundle', 'version', 'released', 'out'];
  for (const n of need) if (!a[n]) throw new Error(`Missing --${n}`);
  const notes = a.notes ? fs.readFileSync(a.notes, 'utf8') : '';
  const migrations = a.migrations ? JSON.parse(fs.readFileSync(a.migrations, 'utf8')) : [];
  const compat = {};
  if (a['min-from']) compat.minFrom = a['min-from'];
  if (a['max-from']) compat.maxFrom = a['max-from'];
  const text = UPD.signPackage({
    version: a.version,
    releasedAt: new Date(a.released).toISOString(),
    channel: a.channel || 'stable',
    notes,
    changelog: a.changelog,
    api: a.api ? Number(a.api) : UPD.API_VERSION,
    schema: a.schema ? Number(a.schema) : 1,
    compat,
    migrations,
    files: { 'index.html': fs.readFileSync(a.bundle) },
  }, fs.readFileSync(a.key, 'utf8'));
  // Check the result with the public half before handing it out.
  const pubPem = a.pub ? fs.readFileSync(a.pub, 'utf8') : null;
  if (pubPem) UPD.verifyPackage(text, pubPem);
  fs.writeFileSync(a.out, text);
  console.log(`Signed ${a.out} (version ${a.version}, ${fs.statSync(a.out).size} bytes).`);
}

const argv = process.argv.slice(2);
const cmd = argv[0];
if (cmd === 'keygen') keygen(argv[1] || '.');
else if (cmd === 'sign') sign(args(argv.slice(1)));
else console.log('Usage: sign-update.js keygen <dir> | sign --key ... --bundle ... --version ... --released ... --out ...');
