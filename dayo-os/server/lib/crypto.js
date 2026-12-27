'use strict';
// Cryptographic helpers. Only Node's built-in crypto module is used.
const crypto = require('node:crypto');
const { promisify } = require('node:util');

const scryptAsync = promisify(crypto.scrypt);

// ---- Password hashing: scrypt (memory-hard, built into Node) ----
// Parameters follow OWASP's minimum guidance for scrypt. Argon2id would need a
// native package, which this server avoids so it has zero dependencies.
const SCRYPT = { N: 16384, r: 8, p: 1, keylen: 64, maxmem: 64 * 1024 * 1024 };

async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const hash = await scryptAsync(password, salt, SCRYPT.keylen, SCRYPT);
  return `scrypt$${SCRYPT.N}$${SCRYPT.r}$${SCRYPT.p}$${salt.toString('base64')}$${hash.toString('base64')}`;
}

async function verifyPassword(password, stored) {
  const parts = String(stored || '').split('$');
  if (parts.length !== 6 || parts[0] !== 'scrypt') return false;
  const [, N, r, p, saltB64, hashB64] = parts;
  const expected = Buffer.from(hashB64, 'base64');
  const actual = await scryptAsync(String(password), Buffer.from(saltB64, 'base64'), expected.length,
    { N: +N, r: +r, p: +p, maxmem: SCRYPT.maxmem });
  return crypto.timingSafeEqual(actual, expected);
}

const COMMON = new Set([
  'password', 'password1', 'password123', 'password1234', 'password12345', 'password123456',
  'qwertyuiop', 'qwerty123456', 'letmein123', 'iloveyou1234', 'welcome1234', 'administrator',
  ' 123456789012', '111111111111', '000000000000', 'abc123abc123', 'changeme1234', 'dayoos123456',
]);

function passwordPolicy(pw, username) {
  if (typeof pw !== 'string' || pw.length === 0) return 'Enter a password.';
  if (pw.length < 12) return 'Use at least 12 characters.';
  if (pw.length > 256) return 'Use at most 256 characters.';
  if (username && pw.toLowerCase().includes(username.toLowerCase())) return 'The password must not contain your username.';
  if (COMMON.has(pw.toLowerCase())) return 'That password is too common. Choose another.';
  return null;
}

// ---- Keys derived from one master secret (HKDF-SHA256) ----
function deriveKey(master, label) {
  return Buffer.from(crypto.hkdfSync('sha256', master, Buffer.alloc(0), 'dayo-os/' + label, 32));
}

// ---- AES-256-GCM with associated data (binds ciphertext to user + key) ----
function encrypt(key, plaintext, aad) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', key, iv);
  if (aad) c.setAAD(Buffer.from(aad, 'utf8'));
  const ct = Buffer.concat([c.update(plaintext, 'utf8'), c.final()]);
  return Buffer.concat([iv, c.getAuthTag(), ct]).toString('base64');
}

function decrypt(key, b64, aad) {
  const buf = Buffer.from(b64, 'base64');
  const d = crypto.createDecipheriv('aes-256-gcm', key, buf.subarray(0, 12));
  if (aad) d.setAAD(Buffer.from(aad, 'utf8'));
  d.setAuthTag(buf.subarray(12, 28));
  return Buffer.concat([d.update(buf.subarray(28)), d.final()]).toString('utf8');
}

function hmac(key, message) {
  return crypto.createHmac('sha256', key).update(message).digest('base64url');
}

function sha256hex(s) {
  return crypto.createHash('sha256').update(s).digest('hex');
}

function randomToken(bytes = 32) {
  return crypto.randomBytes(bytes).toString('base64url');
}

function safeEq(a, b) {
  const A = Buffer.from(String(a));
  const B = Buffer.from(String(b));
  return A.length === B.length && crypto.timingSafeEqual(A, B);
}

// ---- TOTP (RFC 6238): HMAC-SHA1, 30 s step, 6 digits ----
const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

function base32Encode(buf) {
  let bits = 0, value = 0, out = '';
  for (const b of buf) {
    value = ((value << 8) | b) & 0xffffff;
    bits += 8;
    while (bits >= 5) { out += B32[(value >>> (bits - 5)) & 31]; bits -= 5; }
  }
  if (bits > 0) out += B32[(value << (5 - bits)) & 31];
  return out;
}

function base32Decode(str) {
  const s = String(str).replace(/=+$/, '').toUpperCase();
  let bits = 0, value = 0;
  const out = [];
  for (const ch of s) {
    const idx = B32.indexOf(ch);
    if (idx < 0) throw new Error('Invalid base32 character');
    value = ((value << 5) | idx) & 0xffffff;
    bits += 5;
    if (bits >= 8) { out.push((value >>> (bits - 8)) & 255); bits -= 8; }
  }
  return Buffer.from(out);
}

function totpAt(secret, step) {
  const msg = Buffer.alloc(8);
  msg.writeBigUInt64BE(BigInt(step));
  const h = crypto.createHmac('sha1', secret).update(msg).digest();
  const off = h[h.length - 1] & 0x0f;
  const code = ((h[off] & 0x7f) << 24 | h[off + 1] << 16 | h[off + 2] << 8 | h[off + 3]) % 1000000;
  return String(code).padStart(6, '0');
}

// Returns the matched time step, or null. Steps at or before lastStep are rejected (replay protection).
function verifyTotp(secret, code, lastStep = 0, now = Date.now()) {
  if (!/^\d{6}$/.test(String(code))) return null;
  const step = Math.floor(now / 30000);
  for (const d of [-1, 0, 1]) {
    const s = step + d;
    if (s <= lastStep) continue;
    if (safeEq(totpAt(secret, s), code)) return s;
  }
  return null;
}

module.exports = {
  hashPassword, verifyPassword, passwordPolicy, deriveKey, encrypt, decrypt, hmac, sha256hex,
  randomToken, safeEq, base32Encode, base32Decode, totpAt, verifyTotp, SCRYPT,
};
