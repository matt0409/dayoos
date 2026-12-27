'use strict';
// Dayo OS server: serves the OS page and the account API.
// Zero third-party dependencies (Node 20+). Run: node server.js
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const net = require('node:net');
const os = require('node:os');
const C = require('./lib/crypto');
const { Store } = require('./lib/store');
const { safeGet, NetBlocked } = require('./lib/net');
const BP = require('./lib/backup');
const UPD = require('./lib/update');
const { UpdateError } = UPD;
const { BackupError } = BP;

const PERMS = ['files', 'camera', 'microphone', 'notifications', 'clipboard', 'location', 'network', 'downloads', 'external', 'background'];
const STATES = ['ask', 'allow', 'deny'];
const PERM_DEFAULT = 'ask';
const USERNAME_RE = /^[a-z0-9_.-]{3,32}$/;
const APP_RE = /^[a-z0-9-]{1,32}$/;
const KEY_RE = /^dayo_[a-z_]{1,40}$/;
const TOKEN_RE = /^[A-Za-z0-9_-]{43}$/;
const LIMITS = { small: 16 * 1024, data: 5 * 1024 * 1024, value: 4 * 1024 * 1024, userData: 16 * 1024 * 1024 };
const LOCK_AFTER = 5;          // failed attempts before a lockout
const LOCK_MINUTES = 15;
const EVENT_KEEP_DAYS = 90;
const EVENT_MAX = 300;
const SESSIONS_MAX = 20;

function httpErr(status, code, message, extra) {
  const e = new Error(message);
  e.status = status; e.code = code; e.extra = extra;
  return e;
}

function pick(...vals) { for (const v of vals) if (v !== undefined && v !== null && v !== '') return v; return undefined; }
function bool(v) { return v === true || v === 'true' || v === '1' || v === 1; }

function createServer(opts = {}) {
  const dataDir = opts.dataDir || process.env.DAYO_DATA_DIR || path.join(__dirname, 'data');
  fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
  const indexPath = opts.indexPath || path.join(__dirname, '..', 'index.html');

  // ---- Master key: env var, or a 0600 key file created on first run. Never sent to the browser.
  const master = loadMasterKey(pick(opts.masterKey, process.env.DAYO_MASTER_KEY), dataDir);
  const keys = {
    data: C.deriveKey(master, 'data-at-rest'),
    mac: C.deriveKey(master, 'hmac'),
    totp: C.deriveKey(master, 'totp'),
  };

  const cfg = {
    idleMinutes: Number(pick(opts.idleMinutes, process.env.DAYO_IDLE_MINUTES, 240)),
    absoluteHours: Number(pick(opts.absoluteHours, process.env.DAYO_ABSOLUTE_HOURS, 12)),
    allowRegistration: bool(pick(opts.allowRegistration, process.env.DAYO_ALLOW_REGISTRATION, false)),
    loginIpLimit: Number(pick(opts.loginIpLimit, process.env.DAYO_LOGIN_IP_LIMIT, 40)),
    cookieSecure: bool(pick(opts.cookieSecure, process.env.DAYO_COOKIE_SECURE, false)),
    trustProxy: bool(pick(opts.trustProxy, process.env.DAYO_TRUST_PROXY, false)),
    allowedHosts: String(pick(opts.allowedHosts, process.env.DAYO_ALLOWED_HOSTS) || '')
      .split(',').map(s => s.trim().toLowerCase()).filter(Boolean),
  };

  const store = new Store(path.join(dataDir, 'db.json'));
  const db = store.db;
  db.backups = db.backups || {};
  const save = () => store.save();
  store.save();
  const DUMMY_HASH_PROMISE = C.hashPassword(C.randomToken(24));
  let DUMMY_HASH = null;
  DUMMY_HASH_PROMISE.then(h => { DUMMY_HASH = h; });

  // ---- Rate limiting (in memory): sliding window per key
  const limiter = new Map();
  function rateHit(key, limit, windowMs) {
    const t = Date.now();
    const arr = (limiter.get(key) || []).filter(x => t - x < windowMs);
    if (arr.length >= limit) { limiter.set(key, arr); return Math.ceil((arr[0] + windowMs - t) / 1000); }
    arr.push(t);
    limiter.set(key, arr);
    if (limiter.size > 5000) limiter.clear();
    return 0;
  }

  // ---- Request helpers
  function ipOf(req) {
    let ip = req.socket.remoteAddress || '';
    if (cfg.trustProxy && req.headers['x-forwarded-for']) ip = String(req.headers['x-forwarded-for']).split(',')[0].trim();
    return ip.replace(/^::ffff:/, '');
  }
  function ipHint(ip) {
    if (net.isIPv4(ip)) { const p = ip.split('.'); return `${p[0]}.${p[1]}.x.x`; }
    if (net.isIPv6(ip)) return ip.split(':').slice(0, 3).join(':') + '::/48';
    return 'unknown';
  }
  function deviceLabel(ua = '') {
    let browser = 'Browser';
    if (/Edg\//.test(ua)) browser = 'Edge';
    else if (/OPR\//.test(ua)) browser = 'Opera';
    else if (/Firefox\//.test(ua)) browser = 'Firefox';
    else if (/Chrome\//.test(ua)) browser = 'Chrome';
    else if (/Safari\//.test(ua)) browser = 'Safari';
    let os = 'Unknown OS';
    if (/Windows/.test(ua)) os = 'Windows';
    else if (/Android/.test(ua)) os = 'Android';
    else if (/iPhone|iPad/.test(ua)) os = 'iOS';
    else if (/Mac OS X/.test(ua)) os = 'macOS';
    else if (/Linux/.test(ua)) os = 'Linux';
    return `${browser} on ${os}`;
  }
  function secureReq(req) {
    return !!req.socket.encrypted || (cfg.trustProxy && req.headers['x-forwarded-proto'] === 'https');
  }
  function expectedOrigin(req) {
    return `${secureReq(req) ? 'https' : 'http'}://${req.headers.host}`;
  }
  function checkOrigin(req) {
    return typeof req.headers.origin === 'string' && req.headers.origin === expectedOrigin(req);
  }
  function guardCsrf(req, ctx) {
    if (!checkOrigin(req)) throw httpErr(403, 'bad_origin', 'This request came from an origin that is not allowed.');
    const t = req.headers['x-csrf-token'];
    if (!t || !C.safeEq(String(t), csrfFor(ctx.sid))) {
      throw httpErr(403, 'bad_csrf', 'Your session needs refreshing. Reload Dayo OS and try again.');
    }
  }
  function readCookie(req, name) {
    const raw = req.headers.cookie || '';
    for (const part of raw.split(';')) {
      const i = part.indexOf('=');
      if (i > 0 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
    }
    return null;
  }
  function readBody(req, limit) {
    return new Promise((resolve, reject) => {
      let size = 0; const chunks = []; let over = false;
      req.on('data', (c) => {
        size += c.length;
        if (size > limit) { over = true; return; }
        chunks.push(c);
      });
      req.on('end', () => (over ? reject(httpErr(413, 'too_large', 'That request is too large.')) : resolve(Buffer.concat(chunks))));
      req.on('error', reject);
    });
  }
  async function readJson(req, limit = LIMITS.small) {
    const ct = String(req.headers['content-type'] || '').split(';')[0].trim().toLowerCase();
    if (ct !== 'application/json') throw httpErr(415, 'unsupported_media_type', 'Send the request as JSON.');
    const buf = await readBody(req, limit);
    if (!buf.length) return {};
    let v;
    try { v = JSON.parse(buf.toString('utf8')); } catch (e) { throw httpErr(400, 'bad_json', 'The request is not valid JSON.'); }
    if (v === null || typeof v !== 'object' || Array.isArray(v)) throw httpErr(400, 'bad_json', 'The request body must be an object.');
    return v;
  }
  function send(res, status, obj, headers = {}) {
    const body = JSON.stringify(obj);
    res.writeHead(status, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'Content-Security-Policy': "default-src 'none'; frame-ancestors 'none'",
      ...headers,
    });
    res.end(body);
  }
  function fail(res, status, code, message, extra = {}) {
    const headers = {};
    if (extra.retryAfter) headers['Retry-After'] = String(extra.retryAfter);
    send(res, status, { error: code, message: message || code, ...extra }, headers);
  }
  function setSessionCookie(req, res, token) {
    const secure = cfg.cookieSecure || secureReq(req) ? '; Secure' : '';
    res.setHeader('Set-Cookie', `dayo_session=${token}; Path=/; HttpOnly; SameSite=Strict${secure}`);
  }
  function clearSessionCookie(req, res) {
    const secure = cfg.cookieSecure || secureReq(req) ? '; Secure' : '';
    res.setHeader('Set-Cookie', `dayo_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0${secure}`);
  }

  // ---- Accounts, sessions, events
  const findUser = (uname) => Object.values(db.users).find(u => u.username === uname) || null;
  const normUser = (v) => {
    if (typeof v !== 'string') return null;
    const s = v.trim().toLowerCase();
    return USERNAME_RE.test(s) ? s : null;
  };
  const publicUser = (u) => ({ username: u.username, twoFactor: !!u.totpEnabled, createdAt: u.createdAt, passwordChangedAt: u.pwChangedAt });
  const csrfFor = (sid) => C.hmac(keys.mac, 'csrf|' + sid);
  const permState = (u, app, perm) => (u.perms && u.perms[app] && u.perms[app][perm]) || PERM_DEFAULT;

  function event(userId, type, req, detail = {}) {
    if (!userId) return;
    const list = db.events[userId] || (db.events[userId] = []);
    list.push({
      id: crypto.randomUUID(), type, at: Date.now(),
      ipHint: req ? ipHint(ipOf(req)) : null,
      device: req ? deviceLabel(req.headers['user-agent']) : null,
      detail,
    });
    const cutoff = Date.now() - EVENT_KEEP_DAYS * 86400000;
    db.events[userId] = list.filter(e => e.at >= cutoff).slice(-EVENT_MAX);
    save();
  }

  function sessionOf(req) {
    const token = readCookie(req, 'dayo_session');
    if (!token || !TOKEN_RE.test(token)) return null;
    const sid = C.sha256hex(token);
    const s = db.sessions[sid];
    if (!s) return null;
    const t = Date.now();
    const idle = t - s.lastSeenAt > cfg.idleMinutes * 60000;
    const absolute = t > s.expiresAt;
    if (s.revokedAt || idle || absolute || !db.users[s.userId]) {
      if (db.users[s.userId] && !s.revokedAt) event(s.userId, 'session_expired', req, { reason: idle ? 'idle' : 'absolute' });
      delete db.sessions[sid];
      save();
      return null;
    }
    if (t - s.lastSeenAt > 60000) { s.lastSeenAt = t; save(); }
    return { sid, session: s, user: db.users[s.userId] };
  }

  function issueSession(req, user) {
    const token = C.randomToken(32);
    const sid = C.sha256hex(token);
    const t = Date.now();
    const mine = Object.values(db.sessions).filter(s => s.userId === user.id).sort((a, b) => a.lastSeenAt - b.lastSeenAt);
    while (mine.length >= SESSIONS_MAX) { const old = mine.shift(); delete db.sessions[old.id]; }
    db.sessions[sid] = {
      id: sid, userId: user.id, createdAt: t, lastSeenAt: t,
      expiresAt: t + cfg.absoluteHours * 3600000, revokedAt: null,
      device: deviceLabel(req.headers['user-agent']), ipHint: ipHint(ipOf(req)),
    };
    return { token, sid };
  }

  function failed(user, req, kind) {
    user.failCount = (user.failCount || 0) + 1;
    event(user.id, 'login_failed', req, { kind });
    if (user.failCount >= LOCK_AFTER) {
      user.lockUntil = Date.now() + LOCK_MINUTES * 60000;
      user.failCount = 0;
      event(user.id, 'account_locked', req, { minutes: LOCK_MINUTES });
    }
    save();
  }
  function lockedError(user) {
    if (user.lockUntil && user.lockUntil > Date.now()) {
      const mins = Math.ceil((user.lockUntil - Date.now()) / 60000);
      throw httpErr(429, 'locked', `This account is temporarily locked after failed attempts. Try again in ${mins} minute${mins === 1 ? '' : 's'}.`, { retryAfter: mins * 60 });
    }
  }
  function verifyUserTotp(user, code) {
    const secret = Buffer.from(C.decrypt(keys.totp, user.totpSecretEnc, 'totp|' + user.id), 'base64');
    return C.verifyTotp(secret, code, user.totpLastStep || 0);
  }
  async function checkCredentials(user, body, req, kind) {
    const pw = typeof body.password === 'string' ? body.password : '';
    if (!(await C.verifyPassword(pw, user.pwHash))) {
      failed(user, req, kind);
      return 'password';
    }
    if (user.totpEnabled) {
      const code = typeof body.code === 'string' ? body.code.replace(/\s/g, '') : (typeof body.totp === 'string' ? body.totp.replace(/\s/g, '') : '');
      if (!code) return 'totp_required';
      const step = verifyUserTotp(user, code);
      if (step == null) { failed(user, req, 'totp'); return 'totp'; }
      user.totpLastStep = step;
    }
    user.failCount = 0;
    user.lockUntil = 0;
    return 'ok';
  }

  // ---- Page rendering with CSP nonce and boot data
  let appCache = { mtime: 0, html: '' };
  function readApp() {
    const st = fs.statSync(indexPath);
    if (st.mtimeMs !== appCache.mtime) appCache = { mtime: st.mtimeMs, html: fs.readFileSync(indexPath, 'utf8') };
    return appCache.html;
  }
  function bootFor(req) {
    const accounts = Object.keys(db.users).length;
    const auth = { accounts, registration: cfg.allowRegistration || accounts === 0 };
    const ctx = sessionOf(req);
    if (!ctx) return { auth, user: null };
    const bucket = db.data[ctx.user.id] || {};
    const data = {};
    for (const k of Object.keys(bucket)) data[k] = C.decrypt(keys.data, bucket[k].enc, ctx.user.id + '|' + k);
    return {
      auth, user: publicUser(ctx.user), userId: ctx.user.id, csrf: csrfFor(ctx.sid),
      session: { idleMinutes: cfg.idleMinutes, expiresAt: ctx.session.expiresAt, lastSeenAt: ctx.session.lastSeenAt },
      perms: { apps: ctx.user.perms || {} }, data,
    };
  }
  function renderApp(bootData, nonce) {
    const html = readApp();
    const json = JSON.stringify(bootData).replace(/[<>&\u2028\u2029]/g,
      c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
    const bootTag = `<script nonce="${nonce}">window.__DAYO_BOOT=${json};</script>`;
    const withNonce = html.replace(/<script>/g, `<script nonce="${nonce}">`);
    const i = withNonce.indexOf('<script nonce=');
    if (i < 0) throw new Error('index.html has no script block');
    return withNonce.slice(0, i) + bootTag + withNonce.slice(i);
  }
  function cspFor(nonce) {
    return [
      "default-src 'none'",
      `script-src 'self' 'nonce-${nonce}'`,
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob:",
      "media-src 'self' blob: data:",
      "font-src 'self'",
      "connect-src 'self'",
      "object-src 'none'",
      "base-uri 'none'",
      "frame-src 'none'",
      "frame-ancestors 'none'",
      "form-action 'self'",
    ].join('; ');
  }
  function serveApp(req, res) {
    const nonce = crypto.randomBytes(16).toString('base64');
    const html = renderApp(bootFor(req), nonce);
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Content-Security-Policy': cspFor(nonce),
      'Cache-Control': 'no-store',
      'Vary': 'Cookie',
    });
    res.end(req.method === 'HEAD' ? undefined : html);
  }

  // ---- Route handlers: public
  async function register(req, res) {
    if (!checkOrigin(req)) throw httpErr(403, 'bad_origin', 'This request came from an origin that is not allowed.');
    const count = Object.keys(db.users).length;
    if (count > 0 && !cfg.allowRegistration) throw httpErr(403, 'registration_closed', 'New accounts can only be created by the owner of this Dayo OS server.');
    const retry = rateHit('register:' + ipOf(req), 10, 3600000);
    if (retry) throw httpErr(429, 'rate_limited', 'Too many attempts. Try again later.', { retryAfter: retry });
    const body = await readJson(req);
    const uname = normUser(body.username);
    if (!uname) throw httpErr(400, 'bad_username', 'Use 3–32 letters, numbers, dots, dashes or underscores.');
    const policy = C.passwordPolicy(body.password, uname);
    if (policy) throw httpErr(400, 'weak_password', policy);
    if (findUser(uname)) throw httpErr(409, 'username_taken', 'That username is not available.');
    const t = Date.now();
    const user = {
      id: crypto.randomUUID(), username: uname, pwHash: await C.hashPassword(body.password), createdAt: t, pwChangedAt: t,
      totpEnabled: false, totpSecretEnc: null, totpPending: null, totpLastStep: 0, failCount: 0, lockUntil: 0, perms: {},
    };
    db.users[user.id] = user;
    db.data[user.id] = {};
    db.events[user.id] = [];
    const { token, sid } = issueSession(req, user);
    setSessionCookie(req, res, token);
    event(user.id, 'account_created', req);
    send(res, 201, { ok: true, csrf: csrfFor(sid), user: publicUser(user) });
  }

  async function login(req, res) {
    if (!checkOrigin(req)) throw httpErr(403, 'bad_origin', 'This request came from an origin that is not allowed.');
    const retry = rateHit('login-ip:' + ipOf(req), cfg.loginIpLimit, 15 * 60000);
    if (retry) throw httpErr(429, 'rate_limited', `Too many sign-in attempts from this network. Try again in ${Math.ceil(retry / 60)} minutes.`, { retryAfter: retry });
    const body = await readJson(req);
    const uname = normUser(body.username);
    const user = uname ? findUser(uname) : null;
    if (!user) {
      // Spend the same time as a real check so timing does not reveal which usernames exist.
      await C.verifyPassword(String(body.password || ''), DUMMY_HASH || (await DUMMY_HASH_PROMISE));
      throw httpErr(401, 'invalid_credentials', 'Username or password is incorrect.');
    }
    lockedError(user);
    const result = await checkCredentials(user, body, req, 'login');
    if (result === 'password') throw httpErr(401, 'invalid_credentials', 'Username or password is incorrect.');
    if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
    if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid. Check your authenticator app and try again.');
    const { token, sid } = issueSession(req, user);
    setSessionCookie(req, res, token);
    event(user.id, 'login_success', req);
    send(res, 200, { ok: true, csrf: csrfFor(sid), user: publicUser(user) });
  }

  // ---- Authenticated handlers
  function sessionInfo(ctx) {
    return { createdAt: ctx.session.createdAt, lastSeenAt: ctx.session.lastSeenAt, expiresAt: ctx.session.expiresAt, idleMinutes: cfg.idleMinutes, device: ctx.session.device };
  }

  async function reauth(req, res, ctx) {
    const body = await readJson(req);
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, body, req, 'reauth');
    if (result === 'password') { event(ctx.user.id, 'reauth_failed', req); throw httpErr(401, 'invalid_credentials', 'Password is incorrect.'); }
    if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
    if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
    ctx.session.lastSeenAt = Date.now();
    event(ctx.user.id, 'reauth_success', req);
    save();
    send(res, 200, { ok: true });
  }

  async function changePassword(req, res, ctx) {
    const body = await readJson(req);
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, { password: body.current }, req, 'password_change');
    if (result !== 'ok') throw httpErr(401, 'invalid_credentials', 'Current password is incorrect.');
    const policy = C.passwordPolicy(body.next, ctx.user.username);
    if (policy) throw httpErr(400, 'weak_password', policy);
    ctx.user.pwHash = await C.hashPassword(body.next);
    ctx.user.pwChangedAt = Date.now();
    let revoked = 0;
    for (const s of Object.values(db.sessions)) {
      if (s.userId === ctx.user.id && s.id !== ctx.sid) { delete db.sessions[s.id]; revoked++; }
    }
    event(ctx.user.id, 'password_changed', req, { otherSessionsSignedOut: revoked });
    save();
    send(res, 200, { ok: true, revoked });
  }

  async function twoFactorSetup(req, res, ctx) {
    const body = await readJson(req);
    if (ctx.user.totpEnabled) throw httpErr(409, 'already_enabled', 'Two-factor authentication is already on.');
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, { password: body.password }, req, 'totp_setup');
    if (result !== 'ok') throw httpErr(401, 'invalid_credentials', 'Password is incorrect.');
    const secret = crypto.randomBytes(20);
    ctx.user.totpPending = C.encrypt(keys.totp, secret.toString('base64'), 'totp|' + ctx.user.id);
    save();
    const b32 = C.base32Encode(secret);
    send(res, 200, {
      secret: b32,
      otpauth: `otpauth://totp/Dayo%20OS:${ctx.user.username}?secret=${b32}&issuer=Dayo%20OS&algorithm=SHA1&digits=6&period=30`,
    });
  }

  async function twoFactorEnable(req, res, ctx) {
    const body = await readJson(req);
    if (!ctx.user.totpPending) throw httpErr(409, 'no_setup', 'Start the setup first.');
    const secret = Buffer.from(C.decrypt(keys.totp, ctx.user.totpPending, 'totp|' + ctx.user.id), 'base64');
    const step = C.verifyTotp(secret, typeof body.code === 'string' ? body.code.replace(/\s/g, '') : '', 0);
    if (step == null) throw httpErr(400, 'invalid_code', 'That code is not valid. Check the time on your device and try again.');
    ctx.user.totpEnabled = true;
    ctx.user.totpSecretEnc = ctx.user.totpPending;
    ctx.user.totpPending = null;
    ctx.user.totpLastStep = step;
    event(ctx.user.id, '2fa_enabled', req);
    save();
    send(res, 200, { ok: true });
  }

  async function twoFactorDisable(req, res, ctx) {
    const body = await readJson(req);
    if (!ctx.user.totpEnabled) throw httpErr(409, 'not_enabled', 'Two-factor authentication is not on.');
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, body, req, 'totp_disable');
    if (result === 'password') throw httpErr(401, 'invalid_credentials', 'Password is incorrect.');
    if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
    if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
    ctx.user.totpEnabled = false;
    ctx.user.totpSecretEnc = null;
    ctx.user.totpLastStep = 0;
    event(ctx.user.id, '2fa_disabled', req);
    save();
    send(res, 200, { ok: true });
  }

  function listSessions(req, res, ctx) {
    const list = Object.values(db.sessions)
      .filter(s => s.userId === ctx.user.id)
      .sort((a, b) => b.lastSeenAt - a.lastSeenAt)
      .map(s => ({ id: s.id, current: s.id === ctx.sid, device: s.device, ipHint: s.ipHint, createdAt: s.createdAt, lastSeenAt: s.lastSeenAt, expiresAt: s.expiresAt }));
    send(res, 200, { sessions: list, idleMinutes: cfg.idleMinutes, absoluteHours: cfg.absoluteHours });
  }

  async function revokeSession(req, res, ctx) {
    const body = await readJson(req);
    const id = typeof body.id === 'string' ? body.id : '';
    const target = db.sessions[id];
    if (!target || target.userId !== ctx.user.id) throw httpErr(404, 'not_found', 'Session not found.');
    delete db.sessions[id];
    event(ctx.user.id, 'session_revoked', req, { current: id === ctx.sid });
    save();
    send(res, 200, { ok: true, current: id === ctx.sid });
  }

  function logoutCurrent(req, res, ctx) {
    delete db.sessions[ctx.sid];
    event(ctx.user.id, 'logout', req);
    clearSessionCookie(req, res);
    send(res, 200, { ok: true });
  }

  function logoutAll(req, res, ctx) {
    let n = 0;
    for (const s of Object.values(db.sessions)) if (s.userId === ctx.user.id) { delete db.sessions[s.id]; n++; }
    event(ctx.user.id, 'logout_all', req, { sessionsEnded: n });
    clearSessionCookie(req, res);
    send(res, 200, { ok: true, sessionsEnded: n });
  }

  function permissionsFor(ctx) {
    return { apps: ctx.user.perms || {}, catalog: { perms: PERMS, states: STATES, default: PERM_DEFAULT } };
  }
  async function setPermission(req, res, ctx) {
    const body = await readJson(req);
    const app = typeof body.app === 'string' ? body.app : '';
    if (!APP_RE.test(app)) throw httpErr(400, 'bad_app', 'Unknown app.');
    if (!PERMS.includes(body.perm)) throw httpErr(400, 'bad_perm', 'Unknown permission.');
    if (!STATES.includes(body.state)) throw httpErr(400, 'bad_state', 'Unknown setting.');
    ctx.user.perms = ctx.user.perms || {};
    ctx.user.perms[app] = ctx.user.perms[app] || {};
    const before = ctx.user.perms[app][body.perm] || PERM_DEFAULT;
    ctx.user.perms[app][body.perm] = body.state;
    event(ctx.user.id, 'permission_changed', req, { app, perm: body.perm, from: before, to: body.state });
    send(res, 200, { ok: true });
  }
  function resetPermissions(req, res, ctx, app) {
    if (!APP_RE.test(app)) throw httpErr(400, 'bad_app', 'Unknown app.');
    const had = !!(ctx.user.perms && ctx.user.perms[app]);
    if (ctx.user.perms) delete ctx.user.perms[app];
    if (had) event(ctx.user.id, 'permissions_reset', req, { app });
    save();
    send(res, 200, { ok: true });
  }

  async function netFetch(req, res, ctx) {
    const body = await readJson(req);
    const app = typeof body.app === 'string' ? body.app : '';
    if (!APP_RE.test(app)) throw httpErr(400, 'bad_app', 'Unknown app.');
    const url = typeof body.url === 'string' ? body.url.slice(0, 2048) : '';
    const state = permState(ctx.user, app, 'network');
    let host = null;
    try { host = new URL(url).hostname; } catch (e) { /* invalid URL handled by safeGet */ }
    if (state !== 'allow') {
      event(ctx.user.id, 'net_blocked', req, { app, host, reason: 'permission ' + state });
      throw httpErr(403, 'permission_required', 'Network access for this app is not allowed. Change it in Security Center.', { perm: 'network', state });
    }
    try {
      const r = await safeGet(url);
      event(ctx.user.id, 'net_allowed', req, { app, host, status: r.status });
      send(res, 200, { status: r.status, contentType: r.contentType, body: r.body });
    } catch (e) {
      if (e instanceof NetBlocked) {
        event(ctx.user.id, 'net_blocked', req, { app, host, reason: 'address' });
        throw httpErr(403, 'blocked_address', e.message);
      }
      event(ctx.user.id, 'net_failed', req, { app, host });
      throw httpErr(502, 'upstream_error', 'That site could not be reached.');
    }
  }

  // ---- Backups. Snapshots are stored encrypted (same master key as account data),
  // one file per snapshot, written to a temp file and renamed so a cut-off write is never
  // mistaken for a backup. Metadata lives in db.backups; the content lives in files.
  const BK = { dir: path.join(dataDir, 'backups') };
  const BK_ID_RE = /^[a-f0-9]{18}$/;
  const BK_MANUAL_MAX = 20;
  const BK_KEEP_PRE_RESTORE = 5;
  const BK_INTERVAL = { daily: 86400000, weekly: 7 * 86400000 };
  function bkDir(userId) { return path.join(BK.dir, userId); }
  function bkFile(userId, id) { return path.join(bkDir(userId), id + '.bak'); }
  function bkSettings(user) {
    const s = user.backup || {};
    return {
      frequency: ['off', 'daily', 'weekly'].includes(s.frequency) ? s.frequency : 'off',
      keep: Number.isInteger(s.keep) && s.keep >= 1 && s.keep <= 30 ? s.keep : 7,
      lastAutoAt: s.lastAutoAt || null,
    };
  }
  function bkList(userId) { return db.backups[userId] || (db.backups[userId] = []); }
  function currentPayload(userId, kind, label) {
    const bucket = db.data[userId] || {};
    const data = {};
    for (const k of Object.keys(bucket)) data[k] = C.decrypt(keys.data, bucket[k].enc, userId + '|' + k);
    return BP.buildPayload(data, { kind, label });
  }
  function writeSnapshot(userId, payload, kind) {
    const id = crypto.randomBytes(9).toString('hex');
    const file = bkFile(userId, id);
    fs.mkdirSync(bkDir(userId), { recursive: true, mode: 0o700 });
    const blob = C.encrypt(keys.data, JSON.stringify(payload), userId + '|backup|' + id);
    const tmp = file + '.tmp';
    fs.writeFileSync(tmp, blob, { mode: 0o600 });
    fs.renameSync(tmp, file);
    const m = payload.manifest;
    const entry = { id, kind, label: m.label, createdAt: m.createdAt, keyCount: m.keyCount, totalBytes: m.totalBytes, rootSha256: m.rootSha256 };
    bkList(userId).push(entry);
    save();
    return entry;
  }
  // Load and fully check one snapshot. Throws BackupError with a clear reason.
  function readSnapshot(userId, id) {
    const entry = bkList(userId).find(e => e.id === id);
    if (!entry) throw new BackupError('not_found', 'That backup does not exist.', 404);
    let blob;
    try { blob = fs.readFileSync(bkFile(userId, id), 'utf8'); }
    catch (e) { throw new BackupError('missing', 'The backup file is missing from the server. It cannot be restored.', 409); }
    let payload;
    try { payload = JSON.parse(C.decrypt(keys.data, blob, userId + '|backup|' + id)); }
    catch (e) { throw new BackupError('corrupted', 'The backup file is damaged and cannot be read. It cannot be restored.', 409); }
    try { BP.validatePayload(payload); }
    catch (e) { throw new BackupError(e.code === 'corrupted' ? 'corrupted' : e.code, e.message, 409); }
    if (payload.manifest.rootSha256 !== entry.rootSha256) {
      throw new BackupError('corrupted', 'The backup no longer matches its record. It cannot be restored.', 409);
    }
    return payload;
  }
  function bkPrune(userId) {
    const user = db.users[userId];
    const keep = bkSettings(user).keep;
    const list = bkList(userId);
    const byNewest = (a, b) => (a.createdAt < b.createdAt ? 1 : -1);
    const drop = [
      ...list.filter(e => e.kind === 'auto').sort(byNewest).slice(keep),
      ...list.filter(e => e.kind === 'pre-restore' || e.kind === 'pre-update').sort(byNewest).slice(BK_KEEP_PRE_RESTORE),
    ];
    for (const e of drop) {
      try { fs.rmSync(bkFile(userId, e.id), { force: true }); } catch (err) { /* logged by cleanup later */ }
      db.backups[userId] = bkList(userId).filter(x => x.id !== e.id);
    }
    return drop.length;
  }
  // Run any scheduled backups that are due. Called by a timer; tests call it directly.
  function runScheduledBackups(now = Date.now()) {
    let made = 0;
    for (const user of Object.values(db.users)) {
      const s = bkSettings(user);
      if (s.frequency === 'off') continue;
      const due = !s.lastAutoAt || now - Date.parse(s.lastAutoAt) >= BK_INTERVAL[s.frequency];
      if (!due) continue;
      writeSnapshot(user.id, currentPayload(user.id, 'auto', 'Scheduled backup'), 'auto');
      user.backup = { ...s, lastAutoAt: new Date(now).toISOString() };
      bkPrune(user.id);
      made++;
    }
    if (made) save();
    return made;
  }
  // Startup recovery: drop temp files and snapshot files that no record points to
  // (left by an interrupted write or a removed record). Records whose file is gone
  // stay listed as "missing" so the user can see and delete them.
  function bkCleanup() {
    if (!fs.existsSync(BK.dir)) return;
    for (const uid of fs.readdirSync(BK.dir)) {
      const dir = path.join(BK.dir, uid);
      if (!db.users[uid]) { fs.rmSync(dir, { recursive: true, force: true }); continue; }
      const known = new Set(bkList(uid).map(e => e.id));
      for (const f of fs.readdirSync(dir)) {
        const id = f.replace(/\.bak(\.tmp)?$/, '');
        if (f.endsWith('.tmp') || !known.has(id)) fs.rmSync(path.join(dir, f), { force: true });
      }
    }
  }
  bkCleanup();
  const bkTimer = setInterval(() => { try { runScheduledBackups(); } catch (e) { /* retried next tick */ } }, 60000);
  bkTimer.unref();

  function bkListView(userId) {
    return bkList(userId).map(e => ({ ...e, status: fs.existsSync(bkFile(userId, e.id)) ? 'stored' : 'missing' }))
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
  }
  function bkDiff(userId, payload) {
    const bucket = db.data[userId] || {};
    const current = {};
    for (const k of Object.keys(bucket)) current[k] = C.decrypt(keys.data, bucket[k].enc, userId + '|' + k);
    const rows = [];
    const all = new Set([...Object.keys(payload.data), ...Object.keys(current)]);
    for (const k of [...all].sort()) {
      const inBackup = k in payload.data, inNow = k in current;
      let status;
      if (inBackup && !inNow) status = 'added';
      else if (!inBackup && inNow) status = 'removed';
      else status = current[k] === payload.data[k] ? 'unchanged' : 'changed';
      rows.push({ key: k, status, bytes: Buffer.byteLength(inBackup ? payload.data[k] : current[k], 'utf8') });
    }
    const counts = { added: 0, changed: 0, removed: 0, unchanged: 0 };
    rows.forEach(r => { counts[r.status]++; });
    return { rows, counts };
  }
  async function bkRestore(req, res, ctx, id) {
    const body = await readJson(req);
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, body, req, 'restore');
    if (result === 'password') { event(ctx.user.id, 'reauth_failed', req); throw httpErr(401, 'invalid_credentials', 'Password is incorrect.'); }
    if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
    if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
    if (body.confirm !== 'RESTORE') throw httpErr(400, 'confirm_required', 'Type RESTORE to confirm. Your current data will be replaced, and a safety copy of it is kept so you can undo.');
    const uid = ctx.user.id;
    let payload;
    try { payload = readSnapshot(uid, id); }
    catch (e) { if (e instanceof BackupError) return fail(res, e.status, e.code, e.message); throw e; }
    // Safety copy of the current data first, so the restore can be undone.
    const safety = writeSnapshot(uid, currentPayload(uid, 'pre-restore', 'Before restoring ' + payload.manifest.createdAt), 'pre-restore');
    const bucket = db.data[uid] || (db.data[uid] = {});
    let removed = 0;
    for (const k of Object.keys(bucket)) if (!(k in payload.data)) { delete bucket[k]; removed++; }
    for (const k of Object.keys(payload.data)) {
      const text = payload.data[k];
      bucket[k] = { enc: C.encrypt(keys.data, text, uid + '|' + k), bytes: Buffer.byteLength(text, 'utf8'), updatedAt: Date.now() };
    }
    bkPrune(uid);
    event(uid, 'backup_restored', req, { backupId: id });
    save();
    send(res, 200, { ok: true, restored: payload.manifest.keyCount, removed, undoId: safety.id });
  }

  function dataUsage(userId) {
    const bucket = db.data[userId] || {};
    return Object.values(bucket).reduce((a, v) => a + v.bytes, 0);
  }
  // ---- Router
  async function route(req, res) {
    const url = new URL(req.url, 'http://localhost');
    const p = url.pathname;
    const method = req.method;

    if (cfg.allowedHosts.length && !cfg.allowedHosts.includes(String(req.headers.host || '').toLowerCase())) {
      return fail(res, 421, 'misdirected', 'This host is not allowed.');
    }
    if (p === '/' || p === '/index.html') {
      if (method !== 'GET' && method !== 'HEAD') return fail(res, 405, 'method_not_allowed', 'Method not allowed.');
      return serveApp(req, res);
    }
    if (p === '/healthz') return send(res, 200, { ok: true });
    if (!p.startsWith('/api/')) return fail(res, 404, 'not_found', 'Not found.');

    const globalRetry = rateHit('api:' + ipOf(req), 600, 60000);
    if (globalRetry) return fail(res, 429, 'rate_limited', 'Too many requests. Slow down.', { retryAfter: globalRetry });

    // Public
    if (p === '/api/auth/register' && method === 'POST') return register(req, res);
    if (p === '/api/auth/login' && method === 'POST') return login(req, res);

    // Everything else needs a valid session
    const ctx = sessionOf(req);
    if (!ctx) return fail(res, 401, 'unauthenticated', 'Sign in to continue.');
    const mutating = method !== 'GET' && method !== 'HEAD';
    if (mutating) guardCsrf(req, ctx);

    if (p === '/api/auth/me' && method === 'GET') {
      return send(res, 200, { user: publicUser(ctx.user), session: sessionInfo(ctx), csrf: csrfFor(ctx.sid) });
    }
    if (p === '/api/auth/logout' && method === 'POST') return logoutCurrent(req, res, ctx);
    if (p === '/api/auth/logout-all' && method === 'POST') return logoutAll(req, res, ctx);
    if (p === '/api/auth/reauth' && method === 'POST') return reauth(req, res, ctx);
    if (p === '/api/auth/password' && method === 'POST') return changePassword(req, res, ctx);
    if (p === '/api/auth/2fa/setup' && method === 'POST') return twoFactorSetup(req, res, ctx);
    if (p === '/api/auth/2fa/enable' && method === 'POST') return twoFactorEnable(req, res, ctx);
    if (p === '/api/auth/2fa/disable' && method === 'POST') return twoFactorDisable(req, res, ctx);

    if (p === '/api/sessions' && method === 'GET') return listSessions(req, res, ctx);
    if (p === '/api/sessions/revoke' && method === 'POST') return revokeSession(req, res, ctx);

    if (p === '/api/security/events' && method === 'GET') {
      const events = (db.events[ctx.user.id] || []).slice().reverse();
      return send(res, 200, { events });
    }
    if (p === '/api/security/status' && method === 'GET') {
      return send(res, 200, {
        idleMinutes: cfg.idleMinutes, absoluteHours: cfg.absoluteHours,
        lockAfterFailures: LOCK_AFTER, lockMinutes: LOCK_MINUTES,
        eventRetentionDays: EVENT_KEEP_DAYS,
        passwordHashing: 'scrypt (N=16384, r=8, p=1)',
        encryptionAtRest: 'AES-256-GCM, per-account keys derived from the server master key',
        cookies: { httpOnly: true, sameSite: 'Strict', secure: cfg.cookieSecure },
        csrf: 'Origin check and per-session token on every change',
        registration: cfg.allowRegistration ? 'open to the owner' : 'owner-only',
        accounts: Object.keys(db.users).length,
      });
    }

    if (p === '/api/permissions' && method === 'GET') return send(res, 200, permissionsFor(ctx));
    if (p === '/api/permissions' && method === 'PUT') return setPermission(req, res, ctx);
    if (p.startsWith('/api/permissions/') && method === 'DELETE') return resetPermissions(req, res, ctx, decodeURIComponent(p.slice(17)));

    if (p === '/api/net/fetch' && method === 'POST') return netFetch(req, res, ctx);

    if (p === '/api/data/keys' && method === 'GET') {
      const bucket = db.data[ctx.user.id] || {};
      const list = Object.entries(bucket).map(([key, v]) => ({ key, bytes: v.bytes, updatedAt: v.updatedAt }));
      return send(res, 200, { keys: list, totalBytes: dataUsage(ctx.user.id), quotaBytes: LIMITS.userData });
    }
    if (p.startsWith('/api/data/') && p.length > 10) {
      const key = p.slice(10);
      if (!KEY_RE.test(key)) throw httpErr(400, 'bad_key', 'Unknown data name.');
      const bucket = db.data[ctx.user.id] || (db.data[ctx.user.id] = {});
      if (method === 'GET') {
        const item = bucket[key];
        if (!item) return fail(res, 404, 'not_found', 'Nothing saved under that name.');
        return send(res, 200, { key, value: C.decrypt(keys.data, item.enc, ctx.user.id + '|' + key), updatedAt: item.updatedAt });
      }
      if (method === 'PUT') {
        const body = await readJson(req, LIMITS.data);
        if (typeof body.value !== 'string') throw httpErr(400, 'bad_value', 'The value must be a string.');
        if (body.value.length > LIMITS.value) throw httpErr(413, 'value_too_large', 'That item is too large to save.');
        try { JSON.parse(body.value); } catch (e) { throw httpErr(400, 'bad_value', 'The value must be JSON.'); }
        const bytes = Buffer.byteLength(body.value);
        const prev = bucket[key] ? bucket[key].bytes : 0;
        if (dataUsage(ctx.user.id) - prev + bytes > LIMITS.userData) {
          throw httpErr(413, 'quota', 'Storage is full. Delete some data first.');
        }
        bucket[key] = { enc: C.encrypt(keys.data, body.value, ctx.user.id + '|' + key), bytes, updatedAt: Date.now() };
        save();
        return send(res, 200, { ok: true, bytes });
      }
      if (method === 'DELETE') {
        delete bucket[key];
        save();
        return send(res, 200, { ok: true });
      }
      return fail(res, 405, 'method_not_allowed', 'Method not allowed.');
    }

    if (p === '/api/account/export' && method === 'GET') {
      const bucket = db.data[ctx.user.id] || {};
      const data = {};
      for (const k of Object.keys(bucket)) {
        const raw = C.decrypt(keys.data, bucket[k].enc, ctx.user.id + '|' + k);
        data[k] = JSON.parse(raw);
      }
      const payload = {
        exportedAt: new Date().toISOString(),
        account: publicUser(ctx.user),
        data,
        permissions: ctx.user.perms || {},
        sessions: Object.values(db.sessions).filter(s => s.userId === ctx.user.id)
          .map(s => ({ device: s.device, ipHint: s.ipHint, createdAt: s.createdAt, lastSeenAt: s.lastSeenAt })),
        securityEvents: (db.events[ctx.user.id] || []),
      };
      event(ctx.user.id, 'data_exported', req);
      const stamp = new Date().toISOString().slice(0, 10).replace(/-/g, '');
      return send(res, 200, payload, { 'Content-Disposition': `attachment; filename="dayo-export-${stamp}.json"` });
    }

    if (p === '/api/account/delete' && method === 'POST') {
      const body = await readJson(req);
      lockedError(ctx.user);
      const result = await checkCredentials(ctx.user, body, req, 'delete_account');
      if (result === 'password') throw httpErr(401, 'invalid_credentials', 'Password is incorrect.');
      if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
      if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
      const id = ctx.user.id;
      for (const s of Object.values(db.sessions)) if (s.userId === id) delete db.sessions[s.id];
      delete db.data[id];
      delete db.events[id];
      delete db.users[id];
      delete db.backups[id];
      if (db.diag) delete db.diag[id];
      fs.rmSync(bkDir(id), { recursive: true, force: true });
      save();
      clearSessionCookie(req, res);
      return send(res, 200, { ok: true });
    }

    // ---- Backup & recovery (all routes below need a signed-in session; CSRF is checked globally)
    if (p === '/api/backup/settings' && method === 'GET') {
      const s = bkSettings(ctx.user);
      return send(res, 200, { ...s, nextAutoAt: s.frequency === 'off' ? null : new Date((s.lastAutoAt ? Date.parse(s.lastAutoAt) : Date.now()) + BK_INTERVAL[s.frequency]).toISOString() });
    }
    if (p === '/api/backup/settings' && method === 'PUT') {
      const body = await readJson(req);
      if (!['off', 'daily', 'weekly'].includes(body.frequency)) throw httpErr(400, 'bad_frequency', 'Choose off, daily or weekly.');
      const keep = body.keep === undefined ? bkSettings(ctx.user).keep : Number(body.keep);
      if (!Number.isInteger(keep) || keep < 1 || keep > 30) throw httpErr(400, 'bad_keep', 'Keep between 1 and 30 scheduled backups.');
      ctx.user.backup = { ...bkSettings(ctx.user), frequency: body.frequency, keep };
      bkPrune(ctx.user.id);
      save();
      return send(res, 200, { ok: true, ...bkSettings(ctx.user) });
    }
    if (p === '/api/backup/list' && method === 'GET') {
      return send(res, 200, { backups: bkListView(ctx.user.id), limits: { manualMax: BK_MANUAL_MAX, keys: BP.LIMITS.keys } });
    }
    if (p === '/api/backup/create' && method === 'POST') {
      const body = await readJson(req);
      if (bkList(ctx.user.id).filter(e => e.kind === 'manual').length >= BK_MANUAL_MAX) {
        throw httpErr(409, 'backup_limit', `You have ${BK_MANUAL_MAX} manual backups. Delete an old one before making another.`);
      }
      const label = typeof body.label === 'string' ? body.label.replace(/[\u0000-\u001f]/g, '').trim().slice(0, 80) : '';
      const payload = currentPayload(ctx.user.id, 'manual', label);
      const entry = writeSnapshot(ctx.user.id, payload, 'manual');
      event(ctx.user.id, 'backup_created', req, { backupId: entry.id });
      return send(res, 200, { ...entry, status: 'stored' });
    }
    if (p === '/api/backup/import' && method === 'POST') {
      const body = await readJson(req, BP.LIMITS.archive + 4096);
      if (typeof body.archive !== 'string') throw httpErr(400, 'bad_archive', 'Choose a backup file to import.');
      let payload;
      try { payload = await BP.openArchive(body.archive, typeof body.passphrase === 'string' ? body.passphrase : ''); }
      catch (e) { if (e instanceof BackupError) return fail(res, e.status, e.code, e.message); throw e; }
      const entry = writeSnapshot(ctx.user.id, payload, 'import');
      event(ctx.user.id, 'backup_imported', req, { backupId: entry.id });
      return send(res, 200, { ...entry, status: 'stored' });
    }
    if (p === '/api/backup/undo' && method === 'POST') {
      // Undo = restore the most recent safety copy. It needs the same confirmation as a restore.
      const last = bkList(ctx.user.id).filter(e => e.kind === 'pre-restore').sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1))[0];
      if (!last) return fail(res, 404, 'nothing_to_undo', 'There is no restore to undo.');
      return bkRestore(req, res, ctx, last.id);
    }
    // ---- Diagnostics (signed in; CSRF checked globally)
    if (p === '/api/diagnostics' && method === 'GET') return send(res, 200, systemInfo());
    if (p === '/api/diagnostics/errors' && method === 'GET') {
      return send(res, 200, { server: srvErrors.slice(0, 50), client: (db.diag && db.diag[ctx.user.id] || []).slice(0, 100) });
    }
    if (p === '/api/diagnostics/client-errors' && method === 'POST') {
      const body = await readJson(req, 64 * 1024);
      const retry = rateHit('diag:' + ctx.user.id, 30, 60000);
      if (retry) return fail(res, 429, 'rate_limited', 'Too many error reports. They are throttled to protect the server.', { retryAfter: retry });
      const items = validClientErrors(body.errors);
      db.diag = db.diag || {};
      const list = db.diag[ctx.user.id] || [];
      db.diag[ctx.user.id] = [...items.reverse(), ...list].slice(0, DIAG_CLIENT_MAX);
      save();
      return send(res, 200, { ok: true, stored: items.length });
    }
    if (p === '/api/diagnostics/clear-client' && method === 'POST') {
      if (db.diag) delete db.diag[ctx.user.id];
      save();
      return send(res, 200, { ok: true });
    }

    // ---- Updates (all need a signed-in session; CSRF is checked globally)
    if (p === '/api/update/status' && method === 'GET') return send(res, 200, updStatus(ctx.user));
    if (p === '/api/update/check' && method === 'POST') {
      await updCheck();
      return send(res, 200, updStatus(ctx.user));
    }
    if (p === '/api/update/import' && method === 'POST') {
      const body = await readJson(req, UPD.MAX_PACKAGE + 4096);
      if (typeof body.package !== 'string') throw httpErr(400, 'bad_format', 'Choose an update file to import.');
      const a = UPD.verifyPackage(body.package, updPublicKey());
      if (UPD.cmpVersion(a.pkg.version, updState.installed.version) <= 0) throw new UpdateError('not_newer', 'This update is not newer than the installed version, so it was not stored.', 409);
      writeAtomic(UPD_AVAIL, Buffer.from(body.package, 'utf8'));
      updState.available = { source: 'import', fetchedAt: new Date().toISOString() };
      updSave();
      event(ctx.user.id, 'update_imported', req, { version: a.pkg.version });
      return send(res, 200, updStatus(ctx.user));
    }
    if (p === '/api/update/dismiss' && method === 'POST') {
      if (fs.existsSync(UPD_AVAIL)) fs.rmSync(UPD_AVAIL, { force: true });
      updState.available = null;
      updSave();
      return send(res, 200, updStatus(ctx.user));
    }
    if (p === '/api/update/seen' && method === 'POST') {
      const body = await readJson(req);
      const a = updLoadAvailable();
      if (a && body.version === a.pkg.version) { ctx.user.updateSeen = a.pkg.version; save(); }
      return send(res, 200, { ok: true });
    }
    if (p === '/api/update/install' && method === 'POST') return updInstall(req, res, ctx);
    if (p === '/api/update/migrate' && method === 'POST') return updMigrate(req, res, ctx);
    if (p === '/api/update/rollback' && method === 'POST') return updRollback(req, res, ctx);

    const bm = /^\/api\/backup\/([a-f0-9]{18})\/(preview|verify|download|restore|delete)$/.exec(p);
    if (bm && method === 'POST') {
      const [, id, action] = bm;
      if (action === 'restore') return bkRestore(req, res, ctx, id);
      if (action === 'verify') {
        try { readSnapshot(ctx.user.id, id); return send(res, 200, { status: 'ok', message: 'The backup is complete and matches its checksums.' }); }
        catch (e) { if (e instanceof BackupError) return send(res, 200, { status: e.code, message: e.message }); throw e; }
      }
      if (action === 'preview') {
        let payload;
        try { payload = readSnapshot(ctx.user.id, id); }
        catch (e) { if (e instanceof BackupError) return fail(res, e.status, e.code, e.message); throw e; }
        const diff = bkDiff(ctx.user.id, payload);
        return send(res, 200, {
          backup: { id, createdAt: payload.manifest.createdAt, label: payload.manifest.label, keyCount: payload.manifest.keyCount, totalBytes: payload.manifest.totalBytes },
          counts: diff.counts, items: diff.rows,
          notIncluded: ['Your password and 2FA setup (never stored in backups)', 'Active sign-in sessions', 'App permissions (security settings are not restored)', 'Security event history'],
        });
      }
      if (action === 'download') {
        const body = await readJson(req);
        let payload;
        try { payload = readSnapshot(ctx.user.id, id); }
        catch (e) { if (e instanceof BackupError) return fail(res, e.status, e.code, e.message); throw e; }
        let archive;
        try { archive = await BP.sealArchive(payload, typeof body.passphrase === 'string' ? body.passphrase : ''); }
        catch (e) { if (e instanceof BackupError) return fail(res, e.status, e.code, e.message); throw e; }
        event(ctx.user.id, 'backup_downloaded', req, { backupId: id });
        const stamp = String(payload.manifest.createdAt).slice(0, 10).replace(/-/g, '');
        baseHeaders(req, res);
        res.writeHead(200, {
          'Content-Type': 'application/json; charset=utf-8',
          'Content-Disposition': `attachment; filename="dayo-backup-${stamp}-${id.slice(0, 6)}.dayo-backup.json"`,
          'Cache-Control': 'no-store',
        });
        return res.end(archive);
      }
      if (action === 'delete') {
        const body = await readJson(req);
        lockedError(ctx.user);
        const result = await checkCredentials(ctx.user, body, req, 'backup_delete');
        if (result === 'password') throw httpErr(401, 'invalid_credentials', 'Password is incorrect.');
        if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
        if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
        if (!bkList(ctx.user.id).some(e => e.id === id)) return fail(res, 404, 'not_found', 'That backup does not exist.');
        fs.rmSync(bkFile(ctx.user.id, id), { force: true });
        db.backups[ctx.user.id] = bkList(ctx.user.id).filter(e => e.id !== id);
        event(ctx.user.id, 'backup_deleted', req, { backupId: id });
        save();
        return send(res, 200, { ok: true });
      }
    }

    return fail(res, 404, 'not_found', 'Not found.');
  }


  // ---- Diagnostics. Server errors are kept without user data. Browser errors are kept per account.
  const DIAG_SERVER_MAX = 100;
  const DIAG_CLIENT_MAX = 100;
  const srvErrors = [];
  function recordServerError(route, err) {
    const e = { at: new Date().toISOString(), route: String(route || '').slice(0, 120), code: String((err && err.code) || 'server_error').slice(0, 60), message: String((err && err.message) || err || 'Unknown error').slice(0, 300) };
    srvErrors.unshift(e);
    if (srvErrors.length > DIAG_SERVER_MAX) srvErrors.pop();
    return e;
  }
  const clip = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
  function validClientErrors(list) {
    if (!Array.isArray(list) || list.length < 1 || list.length > 20) throw httpErr(400, 'bad_errors', 'Send between 1 and 20 error reports.');
    return list.map(e => {
      if (!e || typeof e !== 'object' || Array.isArray(e)) throw httpErr(400, 'bad_errors', 'Each error report must be an object.');
      return {
        at: new Date().toISOString(),
        source: clip(e.source, 60) || 'browser',
        appId: clip(e.appId, 40) || null,
        message: clip(e.message, 500) || 'Unknown error',
        stack: clip(e.stack, 1200),
      };
    });
  }
  function systemInfo() {
    const mem = process.memoryUsage();
    const mb = (n) => Math.round((n / 1048576) * 10) / 10;
    let dataBytes = 0;
    try {
      const walk = (d) => { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const fp = path.join(d, f.name); if (f.isDirectory()) walk(fp); else dataBytes += fs.statSync(fp).size; } };
      walk(dataDir);
    } catch (e) { dataBytes = null; }
    return {
      server: { version: updState.installed.version, uptimeSec: Math.round(process.uptime()), node: process.version, platform: process.platform, arch: process.arch },
      memory: { rssMB: mb(mem.rss), heapUsedMB: mb(mem.heapUsed), heapTotalMB: mb(mem.heapTotal), externalMB: mb(mem.external) },
      host: { cpus: os.cpus().length, loadavg: os.loadavg().map(x => Math.round(x * 100) / 100), totalMemMB: mb(os.totalmem()), freeMemMB: mb(os.freemem()) },
      storage: { dataDirBytes: dataBytes },
      checkedAt: new Date().toISOString(),
    };
  }

  // ---- Updates. A signed package can replace the web-app bundle (index.html) only.
  // Server code is never replaced from here. Data changes are declarative and always
  // preceded by a pre-update backup. Every step either completes or is rolled back.
  const UPD_DIR = path.join(dataDir, 'updates');
  const UPD_STATE = path.join(UPD_DIR, 'state.json');
  const UPD_AVAIL = path.join(UPD_DIR, 'available.dayo-update');
  const UPD_ROLLBACK = path.join(UPD_DIR, 'previous-index.html');
  const UPD_HISTORY_KEEP = 100;
  const versionInfo = JSON.parse(fs.readFileSync(path.join(__dirname, 'version.json'), 'utf8'));
  const updPublicKey = () => {
    const v = pick(opts.updatePublicKey, process.env.DAYO_UPDATE_PUBKEY);
    if (v) return String(v).replace(/\\n/g, '\n');
    const f = path.join(__dirname, 'update-signing.pub');
    return fs.existsSync(f) ? fs.readFileSync(f, 'utf8') : null;
  };
  const updSourceUrl = () => String(pick(opts.updateUrl, process.env.DAYO_UPDATE_URL) || '').trim();
  const userSchema = (u) => u.schema || 1;

  let updState = fs.existsSync(UPD_STATE) ? JSON.parse(fs.readFileSync(UPD_STATE, 'utf8')) : null;
  function updSave() {
    fs.mkdirSync(UPD_DIR, { recursive: true, mode: 0o700 });
    const tmp = UPD_STATE + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify(updState, null, 2), { mode: 0o600 });
    fs.renameSync(tmp, UPD_STATE);
  }
  if (!updState) {
    const bundle = fs.existsSync(indexPath) ? fs.readFileSync(indexPath) : null;
    updState = {
      installed: { version: versionInfo.version, schema: versionInfo.schema, api: versionInfo.api, sha256: bundle ? UPD.sha256hex(bundle) : null, installedAt: new Date().toISOString(), migrations: [] },
      previous: null, available: null, lastCheck: null, history: [],
    };
    updSave();
  }
  const curVersion = () => ({ version: updState.installed.version, schema: updState.installed.schema, api: updState.installed.api });
  function updHistory(entry) {
    updState.history.unshift({ id: crypto.randomBytes(6).toString('hex'), at: new Date().toISOString(), ...entry });
    updState.history = updState.history.slice(0, UPD_HISTORY_KEEP);
    updSave();
  }
  function writeAtomic(file, buf) {
    const tmp = file + '.' + process.pid + '.tmp';
    fs.writeFileSync(tmp, buf, { mode: 0o644 });
    fs.renameSync(tmp, file);
  }
  function updLoadAvailable() {
    if (!fs.existsSync(UPD_AVAIL)) return null;
    return UPD.verifyPackage(fs.readFileSync(UPD_AVAIL, 'utf8'), updPublicKey());
  }
  function updRequireAvailable() {
    const a = updLoadAvailable();
    if (!a) throw new UpdateError('nothing_available', 'There is no update ready to install. Check for updates first.', 404);
    return a;
  }
  const migrationText = (m) => m.op === 'set_default' ? `Add setting ${m.key} if it is missing`
    : m.op === 'rename' ? `Rename setting ${m.from} to ${m.to} (both are kept if ${m.to} already exists)`
    : `Remove setting ${m.key}`;
  function updStatus(user) {
    const inst = updState.installed;
    const url = updSourceUrl();
    const pem = updPublicKey();
    let available = null, availableError = null;
    try {
      const a = updLoadAvailable();
      if (a) {
        const compat = UPD.checkCompat(a.pkg, curVersion());
        available = {
          version: a.pkg.version, releasedAt: a.pkg.releasedAt, channel: a.pkg.channel,
          notes: a.pkg.notes, changelog: a.pkg.changelog, schema: a.pkg.schema, api: a.pkg.api,
          compat, migrations: a.pkg.migrations.map(migrationText),
          bytes: a.files['index.html'].length, sha256: UPD.sha256hex(a.files['index.html']),
          source: updState.available ? updState.available.source : 'unknown',
          fetchedAt: updState.available ? updState.available.fetchedAt : null,
        };
      }
    } catch (e) { availableError = { code: e.code || 'error', message: e.message }; }
    return {
      current: { version: inst.version, schema: inst.schema, api: inst.api, installedAt: inst.installedAt, bundleSha256: inst.sha256 ? inst.sha256.slice(0, 16) : null },
      source: { configured: !!(url && pem), signingKey: !!pem, host: url ? (() => { try { return new URL(url).host; } catch (e) { return null; } })() : null },
      lastCheck: updState.lastCheck,
      available, availableError,
      unseen: !!available && user.updateSeen !== available.version,
      pending: { required: userSchema(user) < inst.schema, dataSchema: userSchema(user), appSchema: inst.schema, dataAhead: userSchema(user) > inst.schema },
      rollback: { available: !!updState.previous && fs.existsSync(UPD_ROLLBACK), version: updState.previous ? updState.previous.version : null },
      history: updState.history.slice(0, 50),
    };
  }
  function plainData(uid) {
    const bucket = db.data[uid] || {};
    const d = {};
    for (const k of Object.keys(bucket)) d[k] = C.decrypt(keys.data, bucket[k].enc, uid + '|' + k);
    return d;
  }
  // Pre-update backup, then migrations. Restores the user's data if anything fails.
  function runDataMigration(user, ops, schema, label, out) {
    const uid = user.id;
    const before = JSON.parse(JSON.stringify(db.data[uid] || {}));
    const beforeSchema = user.schema;
    try {
      const snap = writeSnapshot(uid, currentPayload(uid, 'pre-update', label), 'pre-update');
      out.safetyBackupId = snap.id;
      const plan = UPD.applyMigrations(plainData(uid), ops);
      const bucket = db.data[uid] || (db.data[uid] = {});
      for (const k of Object.keys(bucket)) if (!(k in plan.data)) delete bucket[k];
      for (const k of Object.keys(plan.data)) {
        const t = plan.data[k];
        bucket[k] = { enc: C.encrypt(keys.data, t, uid + '|' + k), bytes: Buffer.byteLength(t, 'utf8'), updatedAt: Date.now() };
      }
      user.schema = schema;
      save();
      out.changes = plan.changes;
      return out;
    } catch (e) {
      db.data[uid] = before;
      user.schema = beforeSchema;
      throw e;
    }
  }
  async function updAuth(req, ctx, word) {
    const body = await readJson(req);
    lockedError(ctx.user);
    const result = await checkCredentials(ctx.user, body, req, 'update');
    if (result === 'password') { event(ctx.user.id, 'reauth_failed', req); throw httpErr(401, 'invalid_credentials', 'Password is incorrect.'); }
    if (result === 'totp_required') throw httpErr(401, 'totp_required', 'Enter the 6-digit code from your authenticator app.');
    if (result === 'totp') throw httpErr(401, 'invalid_code', 'That code is not valid.');
    if (body.confirm !== word) throw httpErr(400, 'confirm_required', `Type ${word} to confirm.`);
    return body;
  }
  async function updCheck() {
    const url = updSourceUrl();
    const pem = updPublicKey();
    if (!url || !pem) throw new UpdateError('source_not_configured', 'No update source is set up on this server, so there is nothing to check. The server owner must set DAYO_UPDATE_URL and the signing key.', 409);
    const at = new Date().toISOString();
    try {
      let r;
      try { r = await safeGet(url, { maxBytes: UPD.MAX_PACKAGE, timeoutMs: 15000 }); }
      catch (e) { throw new UpdateError(e instanceof NetBlocked ? 'source_blocked' : 'source_unreachable', e.message || 'The update server could not be reached.', 502); }
      if (r.status !== 200) throw new UpdateError('source_http', `The update server answered with status ${r.status}.`, 502);
      const a = UPD.verifyPackage(r.body, pem);
      if (UPD.cmpVersion(a.pkg.version, updState.installed.version) <= 0) {
        if (fs.existsSync(UPD_AVAIL)) fs.rmSync(UPD_AVAIL, { force: true });
        updState.available = null;
        updState.lastCheck = { at, result: 'up_to_date', error: null, version: updState.installed.version };
      } else {
        writeAtomic(UPD_AVAIL, Buffer.from(r.body, 'utf8'));
        updState.available = { source: 'manifest', fetchedAt: at };
        updState.lastCheck = { at, result: 'update_found', error: null, version: a.pkg.version };
      }
      updSave();
    } catch (e) {
      const error = { code: e.code || 'check_failed', message: e.message || 'The update check failed.' };
      updState.lastCheck = { at, result: 'failed', error, version: null };
      updHistory({ type: 'check', status: 'failed', from: updState.installed.version, error });
      throw e instanceof UpdateError ? e : new UpdateError(error.code, error.message, 502);
    }
  }
  function updFail(res, e, step, from, to, safetyBackupId) {
    const error = { code: e.code || 'update_failed', message: e.message || 'The update failed.' };
    updHistory({ type: 'install', status: 'failed', from, to, step, error, safetyBackupId: safetyBackupId || null });
    return error;
  }
  const writeBundle = (buf) => { writeAtomic(indexPath, buf); };
  async function updInstall(req, res, ctx) {
    await updAuth(req, ctx, 'UPDATE');
    const a = updRequireAvailable();
    const cur = curVersion();
    const compat = UPD.checkCompat(a.pkg, cur);
    if (!compat.ok) throw new UpdateError('incompatible', compat.problems.join(' '), 409);
    const oldBuf = fs.readFileSync(indexPath);
    const newBuf = a.files['index.html'];
    const to = a.pkg.version;
    const out = {};
    let step = 'save-previous';
    try {
      writeAtomic(UPD_ROLLBACK, oldBuf);
      step = 'swap';
      if (opts.updateFault) opts.updateFault('before-swap');
      writeBundle(newBuf);
      if (opts.updateFault) opts.updateFault('after-swap');
      step = 'verify';
      if (UPD.sha256hex(fs.readFileSync(indexPath)) !== UPD.sha256hex(newBuf)) throw new UpdateError('verify_failed', 'The new app file did not save correctly.', 500);
      step = 'data';
      runDataMigration(ctx.user, a.pkg.migrations, a.pkg.schema, `Before update to ${to}`, out);
    } catch (e) {
      let restored = true;
      try { writeBundle(oldBuf); } catch (e2) { restored = false; }
      const error = updFail(res, e, step, cur.version, to, out.safetyBackupId);
      event(ctx.user.id, 'update_failed', req, { to, code: error.code });
      const tail = restored ? `Dayo OS is still on ${cur.version}.` : 'The previous app file could not be restored. Check the server files before using Dayo OS.';
      return fail(res, e.status || 500, 'update_failed', `The update to ${to} did not finish. ${error.message} ${tail}`, { step, restored });
    }
    const newSha = UPD.sha256hex(newBuf);
    updState.previous = { version: cur.version, schema: cur.schema, api: cur.api, sha256: UPD.sha256hex(oldBuf) };
    updState.installed = { version: to, schema: a.pkg.schema, api: a.pkg.api, sha256: newSha, installedAt: new Date().toISOString(), migrations: a.pkg.migrations };
    updState.available = null;
    fs.rmSync(UPD_AVAIL, { force: true });
    updHistory({ type: 'install', status: 'success', from: cur.version, to, step: 'done', changes: out.changes.length, safetyBackupId: out.safetyBackupId, error: null });
    event(ctx.user.id, 'update_installed', req, { to });
    return send(res, 200, { ok: true, version: to, changes: out.changes, safetyBackupId: out.safetyBackupId, status: updStatus(ctx.user) });
  }
  async function updMigrate(req, res, ctx) {
    await updAuth(req, ctx, 'MIGRATE');
    const target = updState.installed.schema;
    if (userSchema(ctx.user) >= target) return fail(res, 409, 'up_to_date', 'Your data is already in the current format.');
    const out = {};
    try { runDataMigration(ctx.user, updState.installed.migrations || [], target, `Before data migration to format ${target}`, out); }
    catch (e) {
      updHistory({ type: 'migrate', status: 'failed', from: updState.installed.version, to: updState.installed.version, step: 'data', error: { code: e.code || 'migration_failed', message: e.message }, safetyBackupId: out.safetyBackupId || null });
      return fail(res, 500, 'migration_failed', 'Your data could not be migrated, so it was left unchanged. ' + (e.message || ''), { safetyBackupId: out.safetyBackupId || null });
    }
    updHistory({ type: 'migrate', status: 'success', from: updState.installed.version, to: updState.installed.version, step: 'done', changes: out.changes.length, safetyBackupId: out.safetyBackupId, error: null });
    event(ctx.user.id, 'data_migrated', req, { schema: target });
    return send(res, 200, { ok: true, changes: out.changes, safetyBackupId: out.safetyBackupId, status: updStatus(ctx.user) });
  }
  async function updRollback(req, res, ctx) {
    await updAuth(req, ctx, 'ROLLBACK');
    const prev = updState.previous;
    if (!prev || !fs.existsSync(UPD_ROLLBACK)) return fail(res, 404, 'nothing_to_roll_back', 'There is no earlier version saved to go back to.');
    const oldBuf = fs.readFileSync(UPD_ROLLBACK);
    if (UPD.sha256hex(oldBuf) !== prev.sha256) return fail(res, 500, 'rollback_damaged', 'The saved earlier version is damaged, so it was not restored. The current version is still in place.');
    const curBuf = fs.readFileSync(indexPath);
    const cur = updState.installed;
    try {
      writeBundle(oldBuf);
      if (UPD.sha256hex(fs.readFileSync(indexPath)) !== prev.sha256) throw new UpdateError('verify_failed', 'The restored app file did not save correctly.', 500);
    } catch (e) {
      try { writeBundle(curBuf); } catch (e2) { /* reported below */ }
      updHistory({ type: 'rollback', status: 'failed', from: cur.version, to: prev.version, step: 'swap', error: { code: e.code || 'rollback_failed', message: e.message } });
      return fail(res, 500, 'rollback_failed', 'Going back did not finish. The current version is still in place.');
    }
    writeAtomic(UPD_ROLLBACK, curBuf);
    updState.installed = { version: prev.version, schema: prev.schema, api: prev.api, sha256: prev.sha256, installedAt: new Date().toISOString(), migrations: [] };
    updState.previous = { version: cur.version, schema: cur.schema, api: cur.api, sha256: UPD.sha256hex(curBuf) };
    updHistory({ type: 'rollback', status: 'success', from: cur.version, to: prev.version, step: 'done', error: null });
    event(ctx.user.id, 'update_rolled_back', req, { to: prev.version });
    return send(res, 200, { ok: true, version: prev.version, status: updStatus(ctx.user) });
  }

  function baseHeaders(req, res) {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
    res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
    res.setHeader('Permissions-Policy', 'camera=(self), microphone=(self), geolocation=(self), payment=(), usb=(), serial=(), bluetooth=(), clipboard-read=(self), clipboard-write=(self)');
    if (secureReq(req)) res.setHeader('Strict-Transport-Security', 'max-age=31536000; includeSubDomains');
  }

  const server = http.createServer(async (req, res) => {
    baseHeaders(req, res);
    try {
      await route(req, res);
    } catch (err) {
      if (err && err.status) {
        if (!res.headersSent) fail(res, err.status, err.code || 'error', err.message, err.extra || {});
        return;
      }
      console.error('[dayo] unexpected error:', err && err.stack ? err.stack.split('\n')[0] : err);
      recordServerError(req.url, err);
      if (!res.headersSent) fail(res, 500, 'server_error', 'Something went wrong. Try again.');
    }
  });
  server.keepAliveTimeout = 5000;
  server.requestTimeout = 30000;
  // Check for updates once a day, only when a source and signing key are configured.
  const updTimer = setInterval(() => { if (updSourceUrl() && updPublicKey()) updCheck().catch(() => { /* recorded in state */ }); }, 86400000);
  updTimer.unref();
  return { server, cfg, keys, db, save, dataDir, runScheduledBackups, updTimer, updStateView: () => updState, recordServerError };
}

function loadMasterKey(value, dir) {
  if (Buffer.isBuffer(value)) return value;
  if (value) {
    const b = Buffer.from(String(value), 'base64');
    if (b.length !== 32) throw new Error('DAYO_MASTER_KEY must be 32 random bytes, base64 encoded.');
    return b;
  }
  const f = path.join(dir, 'master.key');
  if (fs.existsSync(f)) return Buffer.from(fs.readFileSync(f, 'utf8').trim(), 'base64');
  const k = crypto.randomBytes(32);
  fs.writeFileSync(f, k.toString('base64'), { mode: 0o600 });
  return k;
}

module.exports = { createServer, PERMS, STATES };

if (require.main === module) {
  const port = Number(process.env.PORT || 3000);
  const host = process.env.HOST || '0.0.0.0';
  const { server, cfg } = createServer();
  server.listen(port, host, () => {
    console.log(`Dayo OS listening on http://${host}:${port}`);
    console.log(`Sessions: ${cfg.idleMinutes} min idle, ${cfg.absoluteHours} h maximum. Registration: ${cfg.allowRegistration ? 'open' : 'owner only'}.`);
  });
}
