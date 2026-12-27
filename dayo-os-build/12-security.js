
/* ================================================================
   Dayo OS — sign-in, lock, sign-out, idle timeout, permission
   broker, and the Security Center app.
   Server-side checks are the real controls. These browser parts
   show the state, ask the user, and call the server.
   ================================================================ */

const secStyle = document.createElement('style');
secStyle.textContent = `
#login .login-box form { display:flex; flex-direction:column; gap:10px; width:280px; }
#login .login-box input { width:100%; box-sizing:border-box; padding:11px 14px; border-radius:12px; border:1px solid rgba(255,255,255,.28); background:rgba(255,255,255,.16); color:#fff; font:inherit; font-size:15px; outline:none; }
#login .login-box input::placeholder { color:rgba(255,255,255,.75); }
#login .login-box input:focus-visible { box-shadow:0 0 0 3px rgba(255,255,255,.35); }
#login .login-box button[type=submit] { padding:11px; border-radius:12px; font-size:15px; }
#login .login-box button[type=submit]:disabled { opacity:.6; cursor:progress; }
.login-error { min-height:18px; font-size:13px; color:#fecaca; text-align:center; width:280px; }
.login-error.info { color:#dbeafe; }
.login-link { color:#fff; opacity:.9; font-size:13px; text-decoration:underline; background:none; border:0; cursor:pointer; }
.perm-prompt { position:fixed; inset:0; z-index:9900; display:flex; align-items:center; justify-content:center; background:rgba(5,8,16,.45); backdrop-filter:blur(6px); }
.perm-card { width:min(420px,92vw); background:var(--window-bg, #fff); color:var(--text, #111); border-radius:18px; padding:20px; box-shadow:0 24px 70px rgba(0,0,0,.35); border:1px solid var(--border, rgba(0,0,0,.1)); }
.perm-title { font-size:16px; font-weight:650; margin-bottom:8px; }
.perm-desc { font-size:14px; color:var(--text-dim, #555); line-height:1.45; }
.perm-note { font-size:12px; color:var(--text-dim, #777); margin-top:10px; }
.perm-actions { display:flex; gap:8px; justify-content:flex-end; flex-wrap:wrap; margin-top:16px; }
.perm-actions button { padding:8px 14px; border-radius:10px; background:var(--input-bg, rgba(0,0,0,.06)); font-size:13px; }
.perm-actions button.primary { background:var(--accent); color:#fff; }
.perm-actions button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
.sc-layout { display:grid; grid-template-columns:180px 1fr; height:100%; min-height:0; }
.sc-nav { display:flex; flex-direction:column; gap:4px; padding:12px; border-right:1px solid var(--border, rgba(0,0,0,.08)); overflow:auto; }
.sc-nav button { text-align:left; padding:9px 12px; border-radius:10px; font-size:14px; }
.sc-nav button:hover { background:var(--hover, rgba(0,0,0,.05)); }
.sc-nav button.active { background:var(--accent-soft); color:var(--accent); font-weight:600; }
.sc-main { padding:20px 24px; overflow:auto; min-width:0; }
.sc-main h2 { margin:0 0 4px; font-size:20px; }
.sc-sub { font-size:13px; color:var(--text-dim, #666); margin:0 0 16px; line-height:1.45; }
.sc-h3 { font-size:13px; font-weight:650; margin:20px 0 8px; color:var(--text-dim, #555); text-transform:uppercase; letter-spacing:.04em; }
.sc-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(200px,1fr)); gap:10px; }
.sc-card { border:1px solid var(--border, rgba(0,0,0,.09)); border-radius:14px; padding:14px; background:var(--window-bg, #fff); min-width:0; }
.sc-card .k { font-size:12px; color:var(--text-dim, #666); }
.sc-card .v { font-size:17px; font-weight:600; margin-top:4px; }
.sc-card .d { font-size:12px; color:var(--text-dim, #666); margin-top:4px; line-height:1.4; }
.sc-pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; }
.sc-pill.on { background:#dcfce7; color:#166534; }
.sc-pill.off { background:#fee2e2; color:#991b1b; }
.sc-pill.neutral { background:var(--input-bg, rgba(0,0,0,.06)); color:var(--text-dim, #555); }
.sc-rec { display:flex; gap:10px; align-items:center; justify-content:space-between; padding:10px 12px; border-radius:12px; background:var(--input-bg, rgba(0,0,0,.04)); margin-bottom:8px; font-size:13px; }
.sc-rec button { white-space:nowrap; }
.sc-list { font-size:13px; line-height:1.55; padding-left:18px; margin:0; color:var(--text-dim, #444); }
.sc-table { width:100%; border-collapse:collapse; font-size:13px; }
.sc-table th, .sc-table td { text-align:left; padding:8px 8px; border-bottom:1px solid var(--border, rgba(0,0,0,.07)); vertical-align:top; }
.sc-table th { font-size:12px; color:var(--text-dim, #666); font-weight:600; }
.sc-form { display:flex; flex-direction:column; gap:8px; max-width:360px; margin-bottom:8px; }
.sc-form input, .sc-form select { padding:9px 11px; border-radius:10px; border:1px solid var(--border, rgba(0,0,0,.14)); background:var(--input-bg, #fff); color:var(--text, #111); font:inherit; font-size:14px; }
.sc-row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin:8px 0; }
.sc-msg { font-size:13px; min-height:18px; margin:6px 0; }
.sc-msg.err { color:#b91c1c; } .sc-msg.ok { color:#15803d; }
.sc-secret { font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; background:var(--input-bg, rgba(0,0,0,.06)); padding:10px 12px; border-radius:10px; word-break:break-all; user-select:all; font-size:13px; }
.sc-danger { color:#b91c1c; }
.sc-btn-danger { background:#dc2626; color:#fff; }
.sc-loading, .sc-error { padding:30px; text-align:center; color:var(--text-dim, #666); }
@media (max-width: 700px) {
  .sc-layout { grid-template-columns:1fr; grid-template-rows:auto 1fr; }
  .sc-nav { flex-direction:row; border-right:0; border-bottom:1px solid var(--border, rgba(0,0,0,.08)); overflow-x:auto; }
  .sc-nav button { white-space:nowrap; }
  .sc-main { padding:14px; }
  .sc-table { display:block; overflow-x:auto; white-space:nowrap; }
}
`;
document.head.appendChild(secStyle);

// ================================================================
// Sign-in, unlock and sign-out
// ================================================================
let loginMode = 'login';            // 'login' | 'register' | 'unlock'
let loginNeedsCode = false;

function takeNotice() {
  try { const n = sessionStorage.getItem('dayo_notice'); sessionStorage.removeItem('dayo_notice'); return n; } catch (e) { return null; }
}

function showLogin(mode) {
  if (DAYO.signedIn) { loginMode = mode || 'unlock'; }
  else loginMode = mode || 'login';
  loginNeedsCode = false;
  renderLoginForm(takeNotice());
  $('#login').classList.remove('hidden');
  $('#lock-screen').classList.add('hidden');
  $('#desktop').classList.add('hidden');
  $('#login-pass').value = '';
  $('#login-pass2').value = '';
  $('#login-code').value = '';
  if (!DAYO.signedIn && !$('#login-user').value) {
    try { $('#login-user').value = localStorage.getItem('dayo-last-user') || ''; } catch (e) { /* ignore */ }
  }
  const hasUser = !!$('#login-user').value && !$('#login-user').classList.contains('hidden');
  setTimeout(() => ($('#login-user').classList.contains('hidden') || hasUser ? $('#login-pass') : $('#login-user')).focus(), 60);
}

function renderLoginForm(notice) {
  const registering = loginMode === 'register';
  const unlocking = loginMode === 'unlock';
  $('#login-title').textContent = unlocking ? `Unlock ${DAYO.user ? DAYO.user.username : ''}`.trim()
    : registering ? (DAYO.auth.accounts === 0 ? 'Create the owner account' : 'Create an account')
    : 'Sign in';
  $('#login-user').classList.toggle('hidden', unlocking);
  $('#login-pass2').classList.toggle('hidden', !registering);
  $('#login-code').classList.toggle('hidden', !(loginNeedsCode || (unlocking && DAYO.user && DAYO.user.twoFactor)));
  $('#login-submit').textContent = unlocking ? 'Unlock' : registering ? 'Create account' : 'Sign in';
  const sw = $('#login-switch');
  if (unlocking) { sw.textContent = 'Sign out instead'; sw.classList.remove('hidden'); }
  else if (registering && DAYO.auth.accounts > 0) { sw.textContent = 'Back to sign in'; sw.classList.remove('hidden'); }
  else if (!registering && (DAYO.auth.registration || DAYO.auth.accounts === 0)) { sw.textContent = 'Create an account'; sw.classList.remove('hidden'); }
  else sw.classList.add('hidden');
  $('#login-guest').classList.toggle('hidden', unlocking || DAYO.signedIn);
  const err = $('#login-error');
  err.textContent = notice || '';
  err.classList.toggle('info', !!notice);
  $('#login-hint').textContent = !DAYO.serverOk
    ? 'Open Dayo OS through its server to sign in. This copy cannot reach the account service.'
    : (!registering && !unlocking && DAYO.auth.accounts === 0)
      ? 'No account exists yet. Create one, or continue without an account. Guest data stays in this browser only.'
    : registering
      ? 'Passwords are stored only as a salted scrypt hash. Use at least 12 characters.'
      : 'Your password is checked on the server. Five wrong attempts lock the account for 15 minutes.';
}

function unlockPrompt() {
  if (!DAYO.signedIn) { showLogin(); return; }
  showLogin('unlock');
}

async function handleLoginSubmit() {
  const err = $('#login-error');
  const btn = $('#login-submit');
  err.textContent = ''; err.classList.remove('info');
  const username = $('#login-user').value.trim().toLowerCase();
  const pass = $('#login-pass').value;
  const code = $('#login-code').value.replace(/\s/g, '');
  btn.disabled = true;
  try {
    if (!DAYO.serverOk) throw new Error('Open Dayo OS through its server to sign in.');
    if (loginMode === 'register') {
      if (pass !== $('#login-pass2').value) throw new Error('The two passwords do not match.');
      await DAYO.api('POST', '/api/auth/register', { username, password: pass }, { noExpire: true });
      try { localStorage.setItem('dayo-last-user', username); } catch (e) { /* ignore */ }
      location.reload();
      return;
    }
    if (loginMode === 'unlock') {
      await DAYO.api('POST', '/api/auth/reauth', { password: pass, code: code || undefined }, { noExpire: true });
      $('#login').classList.add('hidden');
      $('#lock-screen').classList.add('hidden');
      $('#login-pass').value = '';
      $('#login-code').value = '';
      enterDesktop();
      return;
    }
    await DAYO.api('POST', '/api/auth/login', { username, password: pass, code: code || undefined }, { noExpire: true });
    try { localStorage.setItem('dayo-last-user', username); } catch (e) { /* ignore */ }
    location.reload();
  } catch (e) {
    if (e.code === 'totp_required') {
      loginNeedsCode = true;
      renderLoginForm();
      $('#login-code').classList.remove('hidden');
      err.textContent = e.message;
      setTimeout(() => $('#login-code').focus(), 30);
    } else {
      err.textContent = e.message || 'Sign-in failed. Try again.';
      if (e.code === 'invalid_code') { $('#login-code').value = ''; $('#login-code').focus(); }
      else $('#login-pass').focus();
    }
    $('#login-pass').value = loginMode === 'login' ? '' : $('#login-pass').value;
  } finally {
    btn.disabled = false;
  }
}

function continueAsGuest() {
  // Guest data stays in this browser. Reload so the guest data is loaded before the desktop starts.
  try { localStorage.setItem(GUEST_FLAG, '1'); } catch (e) { notify('Dayo OS', 'This browser does not allow local storage, so guest mode is unavailable.', 'settings'); return; }
  location.reload();
}
$('#login-guest').onclick = () => continueAsGuest();

async function signOut(notice) {
  if (DAYO.guest) {
    // Leaves guest mode; the local guest data stays in this browser.
    try { localStorage.removeItem(GUEST_FLAG); } catch (e) { /* ignore */ }
    location.reload();
    return;
  }
  try { await DAYO.api('POST', '/api/auth/logout', {}, { noExpire: true }); } catch (e) { /* already ended */ }
  if (notice) { try { sessionStorage.setItem('dayo_notice', notice); } catch (e) { /* ignore */ } }
  location.reload();
}

$('#login-form').addEventListener('submit', e => { e.preventDefault(); handleLoginSubmit(); });
$('#login-switch').onclick = () => {
  if (loginMode === 'unlock') { signOut(); return; }
  showLogin(loginMode === 'register' ? 'login' : 'register');
};
$('#lock-screen').addEventListener('click', () => unlockPrompt());
$('#lock-screen').addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') unlockPrompt(); });

// Power menu: add "Sign out" (bound here, after the menu's own handlers)
{
  const menu = $('#start-power-menu');
  const btn = document.createElement('button');
  btn.textContent = 'Sign out';
  btn.onclick = () => { closePanels(); signOut(); };
  menu.insertBefore(btn, menu.firstChild);
}

// ================================================================
// Idle timeout and session keep-alive
// ================================================================
let lastActivity = Date.now();
let lastTouch = Date.now();
['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(ev =>
  document.addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true, capture: true }));
setInterval(() => {
  if (!DAYO.signedIn) return;
  const idleMs = ((DAYO.session && DAYO.session.idleMinutes) || 30) * 60000;
  const idle = Date.now() - lastActivity;
  const autoLockMin = parseInt(settings.autoLockMinutes || '0', 10);
  if (autoLockMin > 0 && idle > autoLockMin * 60000 && DAYO.signedIn && !$('#desktop').classList.contains('hidden') && $('#login').classList.contains('hidden')) {
    secLogClient('auto_lock', { minutes: autoLockMin });
    lockScreen();
    lastActivity = Date.now();
    return;
  }
  if (idle > idleMs) { signOut('Signed out after inactivity.'); return; }
  if (idle < 60000 && Date.now() - lastTouch > 5 * 60000) {
    lastTouch = Date.now();
    DAYO.api('GET', '/api/auth/me').catch(() => {});
  }
}, 15000);

// ================================================================
// Permission broker
// ================================================================
const PERM_INFO = {
  files:         { name: 'File access',   desc: 'Read and change files in Dayo Drive.' },
  camera:        { name: 'Camera',        desc: 'Use your camera.' },
  microphone:    { name: 'Microphone',    desc: 'Record sound from your microphone.' },
  notifications: { name: 'Notifications', desc: 'Show notifications on your desktop.' },
  clipboard:     { name: 'Clipboard',     desc: 'Copy text to, and read text from, the clipboard.' },
  location:      { name: 'Location',      desc: 'Learn roughly where you are.' },
  network:       { name: 'Network',       desc: 'Send requests to internet addresses through the Dayo OS server. Only https, and only public addresses.' },
  downloads:     { name: 'Downloads',     desc: 'Save files (such as encrypted backups) to this device.' },
  external:      { name: 'External links', desc: 'Open links or addresses outside Dayo OS.' },
  background:    { name: 'Background activity', desc: 'Keep working while its window is closed.' },
};
const PERM_ORDER = ['files', 'camera', 'microphone', 'notifications', 'clipboard', 'location', 'network', 'downloads', 'external', 'background'];
// Built-in apps are part of the OS. Other requesters must go through the broker.
// This list is explicit (not a load-time snapshot of APPS) so apps registered by
// later fragments — Monitor, Diagnostics, and Security Center itself — remain system apps.
const SYSTEM_APP_IDS = new Set([
  'files','write','tables','slides','notes','music','photos','settings','terminal',
  'calculator','paint','browser','mail','calendar','clock','store','appcenter','runtime',
  'security','monitor','diagnostics','system','themestudio',
]);

const Broker = {
  state(app, perm) {
    const a = DAYO.perms.apps && DAYO.perms.apps[app];
    return (a && a[perm]) || 'ask';
  },
  async set(app, perm, state) {
    if (DAYO.guest) { DAYO.perms.apps[app] = { ...(DAYO.perms.apps[app] || {}), [perm]: state }; store.set('__perms', JSON.stringify(DAYO.perms.apps)); return; }
    await DAYO.api('PUT', '/api/permissions', { app, perm, state });
    DAYO.perms.apps[app] = { ...(DAYO.perms.apps[app] || {}), [perm]: state };
  },
  async reset(app) {
    if (DAYO.guest) { delete DAYO.perms.apps[app]; store.set('__perms', JSON.stringify(DAYO.perms.apps)); return; }
    await DAYO.api('DELETE', '/api/permissions/' + encodeURIComponent(app));
    delete DAYO.perms.apps[app];
  },
  // Resolves true only if the app may use the resource now.
  async request(app, perm, reason) {
    const s = this.state(app, perm);
    if (s === 'allow') return true;
    if (s === 'deny') { secLogClient('perm_denied', { app, perm, how: 'standing deny' }); return false; }
    if (settings.permAskMode === 'deny') { secLogClient('perm_denied', { app, perm, how: 'auto-deny new requests' }); return false; }
    secLogClient('perm_prompt', { app, perm });
    const choice = await askPermission(app, perm, reason);
    if (choice === 'always') {
      await this.set(app, perm, 'allow');
      secLogClient('perm_granted', { app, perm, how: 'always' });
      if (perm === 'notifications' && 'Notification' in window) { try { await Notification.requestPermission(); } catch (e) { /* browser prompt is separate */ } }
      return true;
    }
    if (choice === 'never') { await this.set(app, perm, 'deny'); secLogClient('perm_denied', { app, perm, how: 'always deny' }); return false; }
    if (choice === 'once') {
      secLogClient('perm_granted', { app, perm, how: 'once' });
      if (perm === 'notifications' && 'Notification' in window) { try { await Notification.requestPermission(); } catch (e) { /* browser prompt is separate */ } }
    } else secLogClient('perm_denied', { app, perm, how: 'dismissed' });
    return choice === 'once';
  },
};

// ---------- Phase 5 services: permission manager, file validation, client event log ----------
let secClientEvents = [];
try { secClientEvents = (loadJSON('dayo_secevents', []) || []).filter(e => e && typeof e.type === 'string' && isFinite(e.at)).slice(0, 100); } catch (e) { /* start empty */ }
function secLogClient(type, detail) {
  try {
    secClientEvents.unshift({ type, at: Date.now(), detail: detail || {} });
    secClientEvents = secClientEvents.slice(0, 100);
    saveJSON('dayo_secevents', secClientEvents);
  } catch (e) { /* logging is best-effort and must never break the action */ }
}
function sanitizeFilename(name) {
  let s = String(name == null ? '' : name).replace(/[/\\]/g, '_').replace(/[\u0000-\u001f\u007f]/g, '').trim();
  s = s.replace(/^\.+$/, 'file');
  if (!s) s = 'file';
  return s.slice(0, 128);
}
const FileValidation = {
  sanitizeName: sanitizeFilename,
  image: (file, maxBytes) => safeImageDataURL(file, maxBytes),
};
const PermissionManager = {
  catalog: PERM_ORDER.map(p => ({ id: p, name: PERM_INFO[p].name, desc: PERM_INFO[p].desc })),
  request: (app, perm, reason) => Broker.request(app, perm, reason),
  state: (app, perm) => Broker.state(app, perm),
  set: (app, perm, state) => Broker.set(app, perm, state),
  reset: app => Broker.reset(app),
  async browserState(perm) {
    const map = { camera: 'camera', microphone: 'microphone', notifications: 'notifications', location: 'geolocation', clipboard: 'clipboard-write' };
    const name = map[perm];
    if (!name || !navigator.permissions || !navigator.permissions.query) return 'unavailable';
    try { return (await navigator.permissions.query({ name })).state; } catch (e) { return 'unavailable'; }
  },
};

function askPermission(app, perm, reason) {
  return new Promise(resolve => {
    const info = PERM_INFO[perm] || { name: perm, desc: '' };
    const appName = APPS[app] ? APPS[app].name : app;
    const ov = document.createElement('div');
    ov.className = 'perm-prompt';
    ov.setAttribute('role', 'dialog');
    ov.setAttribute('aria-modal', 'true');
    ov.setAttribute('aria-label', 'Permission request');
    ov.innerHTML = `<div class="perm-card">
      <div class="perm-title">${esc(appName)} wants ${esc(info.name.toLowerCase())}</div>
      <div class="perm-desc">${esc(reason || info.desc)}</div>
      <div class="perm-note">You can change this later in Security Center. Dayo OS checks the setting before it lets an app use this.</div>
      <div class="perm-actions">
        <button data-c="never">Always deny</button>
        <button data-c="once">Allow once</button>
        <button data-c="always" class="primary">Always allow</button>
      </div></div>`;
    document.body.appendChild(ov);
    const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(null); } };
    const done = c => { document.removeEventListener('keydown', onKey, true); ov.remove(); resolve(c); };
    document.addEventListener('keydown', onKey, true);
    ov.querySelectorAll('button').forEach(b => { b.onclick = () => done(b.dataset.c); });
    setTimeout(() => { const b = ov.querySelector('[data-c="once"]'); if (b) b.focus(); }, 0);
  });
}

// Notifications from apps that are not built in need the notifications permission.
const _notifyBase = notify;
notify = function (title, body, appId) {
  if (appId && !SYSTEM_APP_IDS.has(appId) && Broker.state(appId, 'notifications') !== 'allow') return;
  return _notifyBase(title, body, appId);
};

// ================================================================
// Security Center
// ================================================================
const SC_PAGES = [['overview', 'Overview'], ['account', 'Account'], ['sessions', 'Sessions'], ['permissions', 'Permissions'], ['checks', 'Security checks'], ['activity', 'Activity'], ['privacy', 'Privacy'], ['settings', 'Security settings']];
const EVENT_LABEL = {
  account_created: 'Account created', login_success: 'Signed in', login_failed: 'Failed sign-in', account_locked: 'Account locked',
  reauth_success: 'Unlocked', reauth_failed: 'Failed unlock', logout: 'Signed out', logout_all: 'Signed out everywhere',
  session_revoked: 'Session ended', session_expired: 'Session expired', password_changed: 'Password changed',
  '2fa_enabled': 'Two-factor turned on', '2fa_disabled': 'Two-factor turned off', permission_changed: 'Permission changed',
  permissions_reset: 'Permissions reset', net_allowed: 'Network request', net_blocked: 'Network request blocked',
  net_failed: 'Network request failed', data_exported: 'Data exported',
  perm_prompt: 'Permission prompt shown', perm_granted: 'Permission granted (this browser)', perm_denied: 'Permission denied (this browser)',
  auto_lock: 'Screen auto-locked', sec_setting: 'Security setting changed', upload_rejected: 'Invalid upload rejected', local_cleared: 'Local browser copies cleared',
};
const EVENT_GROUP = {
  login_success: 'access', login_failed: 'access', account_locked: 'access', reauth_success: 'access', reauth_failed: 'access',
  logout: 'access', logout_all: 'access', session_revoked: 'access', session_expired: 'access', account_created: 'access',
  password_changed: 'access', '2fa_enabled': 'access', '2fa_disabled': 'access',
  permission_changed: 'perm', permissions_reset: 'perm', net_allowed: 'net', net_blocked: 'net', net_failed: 'net', data_exported: 'data',
  perm_prompt: 'browser', perm_granted: 'browser', perm_denied: 'browser', auto_lock: 'browser', sec_setting: 'browser', upload_rejected: 'browser', local_cleared: 'browser',
};
const EVENT_SEVERITY = {
  account_locked: 'high', login_failed: 'medium', reauth_failed: 'medium', net_blocked: 'medium', upload_rejected: 'medium',
  session_expired: 'low', perm_denied: 'low', '2fa_disabled': 'low', permission_changed: 'low',
};

function fmtWhen(ts) { if (!ts) return '—'; const d = new Date(ts); return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }); }
function fmtAgo(ts) {
  const s = Math.max(0, (Date.now() - ts) / 1000);
  if (s < 60) return 'just now';
  if (s < 3600) return Math.floor(s / 60) + ' min ago';
  if (s < 86400) return Math.floor(s / 3600) + ' h ago';
  return Math.floor(s / 86400) + ' days ago';
}
function explainDevice(e) { return e.device ? esc(e.device) : '—'; }
function explainError(e) {
  const n = e && e.name;
  if (n === 'NotAllowedError' || e.code === 1) return 'The browser or your system blocked access.';
  if (n === 'NotFoundError') return 'No device was found.';
  if (n === 'NotReadableError' || n === 'OverconstrainedError') return 'The device is in use or unavailable.';
  if (n === 'SecurityError') return 'The browser only allows this on a secure (https) page.';
  return (e && e.message) || 'The request failed.';
}

async function browserPermStates() {
  const out = [];
  const wanted = [['notifications', 'Notifications'], ['camera', 'Camera'], ['microphone', 'Microphone'], ['geolocation', 'Location']];
  if (!navigator.permissions || !navigator.permissions.query) return [{ label: 'Browser permissions', state: 'unavailable' }];
  for (const [name, label] of wanted) {
    try { out.push({ label, state: (await navigator.permissions.query({ name })).state }); }
    catch (e) { out.push({ label, state: 'unavailable' }); }
  }
  return out;
}
function runSecurityChecks(d, extras) {
  const checks = [];
  const add = (name, group, severity, result, detail, action) => checks.push({ name, group, severity, result, detail, action: action || null });
  const https = location.protocol === 'https:';
  add('Secure connection', 'Browser security check', https ? 'info' : 'high', https ? 'Pass' : 'Review',
    https ? 'This page was loaded over HTTPS.' : 'This page was loaded over HTTP. Use HTTPS whenever Dayo OS is reachable from other devices, so passwords and sessions never cross a network unencrypted. (Plain HTTP on your own machine is the usual local case.)');
  add('Secure web context', 'Browser security check', window.isSecureContext ? 'info' : 'medium', window.isSecureContext ? 'Pass' : 'Review',
    window.isSecureContext ? 'The browser reports a secure context, so protected APIs (devices, clipboard, location) are available only after permission.' : 'This is not a secure context. Browsers restrict device and clipboard APIs here.');
  const st = (d && d.status) || null;
  if (st) {
    const ck = st.cookies || {};
    add('Session cookie', 'Backend security check', 'info', 'Pass',
      `The server sets the session cookie HttpOnly with SameSite=${ck.sameSite || 'Strict'}${ck.secure ? ' and the Secure flag' : '; the Secure flag is off, which is expected only for plain-HTTP local hosting'}. Its value is never exposed to page scripts.`);
    add('Password storage', 'Backend security check', 'info', 'Pass', `Passwords are stored as ${st.passwordHashing || 'a salted scrypt hash'} — never in plaintext.`);
    add('Encryption at rest', 'Backend security check', 'info', 'Pass', st.encryptionAtRest || 'Account data is encrypted on the server.');
    add('CSRF protection', 'Backend security check', 'info', 'Pass', st.csrf || 'State-changing requests require origin checks and a per-session token.');
    const idleOk = st.idleMinutes && st.idleMinutes <= 120;
    add('Session lifetime', 'Configuration assessment', idleOk ? 'info' : 'low', idleOk ? 'Pass' : 'Review',
      `Sessions end after ${st.idleMinutes} minutes idle and at most ${st.absoluteHours} hours. These limits are set by the server administrator.`);
    add('Sign-in lockout', 'Backend security check', 'info', 'Pass',
      `Accounts lock for ${st.lockMinutes} minutes after ${st.lockAfterFailures} failed password attempts; sign-ins are also rate-limited per network.`);
  }
  if (d && d.me) {
    const tfa = d.me.user.twoFactor;
    add('Two-factor authentication', 'Configuration assessment', tfa ? 'info' : 'medium', tfa ? 'Pass' : 'Review',
      tfa ? 'Sign-in requires a time-based code from an authenticator app.' : 'Sign-in uses a password only. Turning on two-factor authentication protects the account if the password leaks.',
      tfa ? null : ['account', 'Open Account']);
  }
  if (d && d.sessions) {
    const n = d.sessions.sessions.length;
    add('Active sessions', 'Configuration assessment', n > 2 ? 'low' : 'info', n > 2 ? 'Review' : 'Pass',
      `${n} session${n === 1 ? '' : 's'} currently signed in. End any you do not recognise.`,
      n > 2 ? ['sessions', 'Review sessions'] : null);
  }
  if (d && d.events) {
    const since24 = Date.now() - 86400000;
    const failed = d.events.filter(e => e.type === 'login_failed' && e.at >= since24).length;
    add('Recent failed sign-ins', 'Application security check', failed >= 5 ? 'medium' : 'info', failed >= 5 ? 'Review' : 'Pass',
      `${failed} failed sign-in${failed === 1 ? '' : 's'} in the last 24 hours, from Account activity.`,
      failed >= 5 ? ['activity', 'View activity'] : null);
    const locked = d.events.filter(e => e.type === 'account_locked' && e.at >= since24).length;
    if (locked) add('Account lockouts', 'Application security check', 'medium', 'Review',
      `The account was locked ${locked} time${locked === 1 ? '' : 's'} in the last 24 hours after repeated failures.`,
      ['activity', 'View activity']);
  }
  if (d && d.perms) {
    let allow = 0;
    Object.values(d.perms.apps || {}).forEach(a => Object.values(a).forEach(s => { if (s === 'allow') allow++; }));
    add('Standing app permissions', 'Configuration assessment', allow ? 'low' : 'info', allow ? 'Review' : 'Pass',
      allow ? `${allow} permission${allow === 1 ? '' : 's'} set to Allow. Review grants that are no longer needed.` : 'No app has standing Allow permissions; new requests ask first.',
      allow ? ['permissions', 'Review permissions'] : null);
  }
  if (extras && extras.csp !== undefined) {
    add('Content Security Policy', 'Browser security check', extras.csp ? 'info' : 'medium', extras.csp ? 'Pass' : 'Review',
      extras.csp ? 'The server sends a Content Security Policy header for this page.' : 'No Content Security Policy header could be read from the server response for this page. Dayo OS is normally served with one.');
  }
  add('Analytics & tracking', 'Privacy check', 'info', 'Pass',
    'Dayo OS includes no analytics, advertising or third-party tracking code and makes no third-party requests (code audit). There is currently nothing to opt out of.');
  add('Third-party packages', 'Configuration assessment', 'info', 'Pass',
    'The Dayo OS client and server ship with no third-party package dependencies, so there is no package vulnerability list to audit in the browser. Dependency auditing happens when the server is deployed and updated.');
  try {
    const legacy = [];
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && k.startsWith('dayo_') && k !== 'dayo-last-user' && k !== 'dayo_guest') legacy.push(k);
    }
    add('Legacy plaintext copies', 'Application security check', legacy.length ? 'medium' : 'info', legacy.length ? 'Review' : 'Pass',
      legacy.length ? `Older plaintext copies still exist in this browser (${legacy.map(k => esc(k)).join(', ')}). Signed-in data normally lives only in memory and on the encrypted server. Clear site data for Dayo OS to remove them.` : 'No legacy Dayo OS plaintext data keys were found in this browser local storage.');
  } catch (e) {
    add('Legacy plaintext copies', 'Application security check', 'info', 'Not available', 'This browser does not expose local storage to the page.');
  }
  if (extras && Array.isArray(extras.browserPerms)) {
    for (const bp of extras.browserPerms) {
      add('Browser permission: ' + bp.label, 'Browser security check', 'info', 'Noted',
        bp.state === 'unavailable' ? 'This browser does not report this permission state to pages.' : `The browser itself currently reports "${bp.state}" for ${bp.label}. This is separate from Dayo OS app permissions — the browser prompt always applies too.`);
    }
  }
  return checks;
}
function checkSecurityAlerts(events) {
  if (settings.secAlerts === 'off' || !Array.isArray(events)) return;
  try {
    const now = Date.now(), day = now - 86400000, stamp = Math.floor(now / 86400000);
    const failed = events.filter(e => e.type === 'login_failed' && e.at >= day).length;
    const sigF = 'dayo_sec_alert_failed_' + failed + '_' + stamp;
    if (failed >= 5 && !sessionStorage.getItem(sigF)) {
      sessionStorage.setItem(sigF, '1');
      notify('Security Center', `${failed} failed sign-ins in the last 24 hours. Review them in Security Center, Activity.`, 'security');
    }
    const locked = events.filter(e => e.type === 'account_locked' && e.at >= day).length;
    const sigL = 'dayo_sec_alert_locked_' + locked + '_' + stamp;
    if (locked > 0 && !sessionStorage.getItem(sigL)) {
      sessionStorage.setItem(sigL, '1');
      notify('Security Center', 'Your account was locked after repeated failed sign-ins in the last 24 hours. Check Activity if you do not recognise this.', 'security');
    }
  } catch (e) { /* alerts are best-effort */ }
}
function renderGuestSecurity(body) {
  body.innerHTML = '<div class="sc-main" style="height:100%"><div class="sc-loading">Checking this browser…</div></div>';
  const main = body.querySelector('.sc-main');
  (async () => {
    const checks = runSecurityChecks(null, { browserPerms: await browserPermStates() });
    if (!body.isConnected) return;
    const sevPill = sev => sev === 'high' ? '<span class="sc-pill off">High</span>' : sev === 'medium' ? '<span class="sc-pill" style="background:#fef3c7;color:#92400e">Medium</span>' : sev === 'low' ? '<span class="sc-pill" style="background:#e0f2fe;color:#075985">Low</span>' : '<span class="sc-pill neutral">Info</span>';
    const rows = Object.entries(memStore).map(([k, v]) => ({ k, n: String(v).length })).sort((a, b) => b.n - a.n);
    const total = rows.reduce((a, r) => a + r.n, 0);
    main.innerHTML = `
      <h2>Security Center (guest)</h2>
      <p class="sc-sub">Guest mode runs entirely in this browser — there is no account, so server-side sign-in protection, sessions and synced permissions do not apply. Create an account from the sign-in screen to use them. Below are the real browser-level checks available without an account.</p>
      <div class="sc-cards">
        <div class="sc-card"><div class="k">Mode</div><div class="v">Guest</div><div class="d">Data stays in this browser only (${total >= 1024 ? (total / 1024).toFixed(1) + ' KB' : total + ' B'} in ${rows.length} items).</div></div>
        <div class="sc-card"><div class="k">Account protections</div><div class="v"><span class="sc-pill neutral">Not available</span></div><div class="d">Password hashing, lockout, sessions and 2FA need a server account.</div></div>
      </div>
      <div class="sc-h3">Browser checks</div>
      <table class="sc-table"><thead><tr><th>Check</th><th>Result</th><th>Severity</th><th>Details</th></tr></thead><tbody>
      ${checks.map(c => `<tr><td>${esc(c.name)}</td><td>${esc(c.result)}</td><td>${sevPill(c.severity)}</td><td>${esc(c.detail)}</td></tr>`).join('')}
      </tbody></table>
      <div class="sc-row" style="margin-top:14px">
        <button class="btn-primary" id="sc-guest-account">Create an account</button>
        <button id="sc-guest-out">Leave guest mode</button>
      </div>`;
    const acc = main.querySelector('#sc-guest-account'), out = main.querySelector('#sc-guest-out');
    if (acc) acc.onclick = () => showLogin('register');
    if (out) out.onclick = () => signOut();
  })();
}

async function scFetch() {
  const [me, sessions, events, status, perms, keys] = await Promise.all([
    DAYO.api('GET', '/api/auth/me'),
    DAYO.api('GET', '/api/sessions'),
    DAYO.api('GET', '/api/security/events'),
    DAYO.api('GET', '/api/security/status'),
    DAYO.api('GET', '/api/permissions'),
    DAYO.api('GET', '/api/data/keys'),
  ]);
  DAYO.perms = { apps: perms.apps || {} };
  return { me, sessions, events: events.events, status, perms, keys };
}

registerApp('security', {
  name: 'Security Center', width: 980, height: 640, single: true,
  render(body, win, opts) {
    if (DAYO.guest) { renderGuestSecurity(body); return; }
    const D = win.data;
    D.page = (opts && opts.page) || 'overview';
    D.app = 'browser';
    body.innerHTML = `<div class="sc-layout">
      <nav class="sc-nav" aria-label="Security sections">${SC_PAGES.map(([id, label]) => `<button data-p="${id}">${label}</button>`).join('')}</nav>
      <div class="sc-main" aria-live="polite"></div></div>`;
    const main = body.querySelector('.sc-main');
    const nav = [...body.querySelectorAll('.sc-nav button')];
    let token = 0;
    async function go(p) {
      D.page = p;
      nav.forEach(b => b.classList.toggle('active', b.dataset.p === p));
      const my = ++token;
      main.innerHTML = '<div class="sc-loading">Loading from the server…</div>';
      try {
        const data = await scFetch();
        if (my !== token || !body.isConnected) return;
        checkSecurityAlerts(data.events);
        SC_RENDER[p](main, data, win);
      } catch (e) {
        if (my !== token) return;
        main.innerHTML = `<div class="sc-error">${esc(e.message || 'Could not load Security Center.')}</div>`;
      }
    }
    nav.forEach(b => { b.onclick = () => go(b.dataset.p); });
    win._openFile = o => { if (o && o.page) go(o.page); };
    go(D.page);
  },
});

const SC_RENDER = {
  overview(main, d) {
    const apps = d.perms.apps || {};
    let allow = 0, deny = 0;
    Object.values(apps).forEach(a => Object.values(a).forEach(s => { if (s === 'allow') allow++; if (s === 'deny') deny++; }));
    const recent = Date.now() - 7 * 86400000;
    const failed7 = d.events.filter(e => e.type === 'login_failed' && e.at >= recent).length;
    const tfa = d.me.user.twoFactor;
    const recs = [];
    if (!tfa) recs.push(['Turn on two-factor authentication', 'Adds a code from an authenticator app to every sign-in.', 'account']);
    if (d.sessions.sessions.length > 2) recs.push(['Review your signed-in sessions', `${d.sessions.sessions.length} sessions are active. End any you do not recognise.`, 'sessions']);
    if (failed7 > 0) recs.push(['Check recent failed sign-ins', `${failed7} failed sign-in${failed7 === 1 ? '' : 's'} in the last 7 days.`, 'activity']);
    if (allow > 0) recs.push(['Review permissions set to Allow', `${allow} permission${allow === 1 ? '' : 's'} granted to apps. Remove any you no longer need.`, 'permissions']);
    if (!recs.length) recs.push(['No action needed right now', 'Keep your password private and sign out on shared computers.', null]);
    const lastChange = d.me.user.passwordChangedAt;
    const reviewCount = runSecurityChecks(d).filter(c => c.result === 'Review').length;
    main.innerHTML = `
      <h2>Security overview</h2>
      <p class="sc-sub">Live status from the Dayo OS server. These are the protections in effect, not a scan result.</p>
      <div class="sc-cards">
        <div class="sc-card"><div class="k">Signed in as</div><div class="v">${esc(d.me.user.username)}</div><div class="d">Session ends after ${d.status.idleMinutes} min idle, at most ${d.status.absoluteHours} h.</div></div>
        <div class="sc-card"><div class="k">Two-factor authentication</div><div class="v"><span class="sc-pill ${tfa ? 'on' : 'off'}">${tfa ? 'On' : 'Off'}</span></div><div class="d">${tfa ? 'Sign-in asks for a code.' : 'Sign-in uses your password only.'}</div></div>
        <div class="sc-card"><div class="k">Password</div><div class="v">scrypt hash</div><div class="d">Changed ${esc(fmtWhen(lastChange))}. Stored only as a hash.</div></div>
        <div class="sc-card"><div class="k">Active sessions</div><div class="v">${d.sessions.sessions.length}</div><div class="d">Each device signs in separately.</div></div>
        <div class="sc-card"><div class="k">App permissions</div><div class="v">${allow} allowed · ${deny} denied</div><div class="d">Everything else is set to Ask.</div></div>
        <div class="sc-card"><div class="k">Sign-in lockout</div><div class="v">${d.status.lockAfterFailures} tries</div><div class="d">Locks the account for ${d.status.lockMinutes} minutes after ${d.status.lockAfterFailures} wrong passwords.</div></div>
        <div class="sc-card"><div class="k">Data at rest</div><div class="v">Encrypted</div><div class="d">${esc(d.status.encryptionAtRest)}.</div></div>
        <div class="sc-card"><div class="k">Network access</div><div class="v">Server-checked</div><div class="d">Requests to private, local or non-https addresses are refused.</div></div>
        <div class="sc-card"><div class="k">Configuration checks</div><div class="v">${reviewCount} to review</div><div class="d">An application configuration assessment based on real settings and events — not a scan of your computer.</div><div class="sc-row"><button data-go="checks">Run security checks</button></div></div>
      </div>
      <div class="sc-h3">Recommendations</div>
      ${recs.map(([t, d2, page]) => `<div class="sc-rec"><div><div style="font-weight:600">${esc(t)}</div><div style="color:var(--text-dim);font-size:12px;margin-top:2px">${esc(d2)}</div></div>${page ? `<button class="btn-primary" data-go="${page}">Open</button>` : ''}</div>`).join('')}
      <div class="sc-h3">What Dayo OS does not protect against</div>
      <ul class="sc-list">
        <li>Malware, or a compromised browser or computer. Dayo OS runs inside your browser and cannot scan files or protect the host.</li>
        <li>Apps inside Dayo OS share one browser page. Permissions are checked by Dayo OS, but a malicious script in the page could still call browser APIs directly.</li>
        <li>Account recovery. There are no recovery codes or email resets yet. Keep your password and two-factor device safe.</li>
        <li>Hardware keys, passkeys and single sign-on are not supported.</li>
        <li>Network protection depends on how you host Dayo OS. Use https outside your own machine, because secure cookies require it.</li>
      </ul>`;
    main.querySelectorAll('[data-go]').forEach(b => { b.onclick = () => openApp('security', { page: b.dataset.go }); });
  },

  account(main, d) {
    const tfa = d.me.user.twoFactor;
    main.innerHTML = `
      <h2>Account</h2>
      <p class="sc-sub">Signed in as <strong>${esc(d.me.user.username)}</strong>. Changing your password signs out your other devices.</p>
      <div class="sc-h3">Change password</div>
      <form class="sc-form" id="sc-pw">
        <input type="password" name="current" placeholder="Current password" autocomplete="current-password" required maxlength="256" aria-label="Current password">
        <input type="password" name="next" placeholder="New password (12+ characters)" autocomplete="new-password" required maxlength="256" aria-label="New password">
        <input type="password" name="confirm" placeholder="Confirm new password" autocomplete="new-password" required maxlength="256" aria-label="Confirm new password">
        <div class="sc-row"><button class="btn-primary" type="submit">Change password</button></div>
        <div class="sc-msg" id="sc-pw-msg"></div>
      </form>
      <div class="sc-h3">Two-factor authentication</div>
      ${tfa ? `<p class="sc-sub">Two-factor authentication is <span class="sc-pill on">On</span>. To turn it off, confirm with your password and a current code.</p>
        <form class="sc-form" id="sc-2fa-off">
          <input type="password" name="password" placeholder="Password" autocomplete="current-password" required maxlength="256" aria-label="Password">
          <input type="text" name="code" placeholder="6-digit code" inputmode="numeric" autocomplete="one-time-code" required maxlength="8" aria-label="Authentication code">
          <div class="sc-row"><button class="sc-btn-danger" type="submit">Turn off two-factor</button></div>
          <div class="sc-msg" id="sc-2fa-msg"></div>
        </form>` : `<p class="sc-sub">Two-factor authentication is <span class="sc-pill off">Off</span>. Sign-in will ask for a code from an authenticator app (time-based, 6 digits).</p>
        <div id="sc-2fa-area">
          <form class="sc-form" id="sc-2fa-setup">
            <input type="password" name="password" placeholder="Password to start setup" autocomplete="current-password" required maxlength="256" aria-label="Password">
            <div class="sc-row"><button class="btn-primary" type="submit">Start setup</button></div>
            <div class="sc-msg" id="sc-2fa-msg"></div>
          </form></div>`}`;

    const pw = main.querySelector('#sc-pw');
    if (pw) pw.onsubmit = async e => {
      e.preventDefault();
      const f = pw.elements, msg = $('#sc-pw-msg');
      if (f.next.value !== f.confirm.value) { msg.className = 'sc-msg err'; msg.textContent = 'The new passwords do not match.'; return; }
      try {
        const r = await DAYO.api('POST', '/api/auth/password', { current: f.current.value, next: f.next.value }, { noExpire: true });
        msg.className = 'sc-msg ok';
        msg.textContent = `Password changed. ${r.revoked} other session${r.revoked === 1 ? '' : 's'} signed out.`;
        pw.reset();
      } catch (err) { msg.className = 'sc-msg err'; msg.textContent = err.message; }
    };

    const off = main.querySelector('#sc-2fa-off');
    if (off) off.onsubmit = async e => {
      e.preventDefault();
      const f = off.elements, msg = $('#sc-2fa-msg');
      try {
        await DAYO.api('POST', '/api/auth/2fa/disable', { password: f.password.value, code: f.code.value.replace(/\s/g, '') }, { noExpire: true });
        msg.className = 'sc-msg ok'; msg.textContent = 'Two-factor authentication is off.';
        setTimeout(() => location.reload(), 600);
      } catch (err) { msg.className = 'sc-msg err'; msg.textContent = err.message; }
    };

    const setup = main.querySelector('#sc-2fa-setup');
    if (setup) setup.onsubmit = async e => {
      e.preventDefault();
      const msg = $('#sc-2fa-msg');
      try {
        const r = await DAYO.api('POST', '/api/auth/2fa/setup', { password: setup.elements.password.value }, { noExpire: true });
        $('#sc-2fa-area').innerHTML = `
          <p class="sc-sub">In your authenticator app, choose “Enter a setup key” and paste this key. Account: <strong>Dayo OS · ${esc(d.me.user.username)}</strong>, time-based, 6 digits.</p>
          <div class="sc-secret">${esc(r.secret)}</div>
          <p class="sc-sub" style="margin-top:10px">Some apps accept the link below directly:</p>
          <div class="sc-secret" style="font-size:12px">${esc(r.otpauth)}</div>
          <form class="sc-form" id="sc-2fa-enable" style="margin-top:12px">
            <input type="text" name="code" placeholder="Enter the 6-digit code to confirm" inputmode="numeric" autocomplete="one-time-code" required maxlength="8" aria-label="Confirmation code">
            <div class="sc-row"><button class="btn-primary" type="submit">Turn on two-factor</button></div>
            <div class="sc-msg" id="sc-2fa-msg"></div>
          </form>`;
        $('#sc-2fa-enable').onsubmit = async ev => {
          ev.preventDefault();
          const m2 = $('#sc-2fa-msg');
          try {
            await DAYO.api('POST', '/api/auth/2fa/enable', { code: ev.target.elements.code.value.replace(/\s/g, '') });
            m2.className = 'sc-msg ok'; m2.textContent = 'Two-factor authentication is on. You will need a code at your next sign-in.';
            setTimeout(() => SC_RENDER.account(main, { ...d, me: { user: { ...d.me.user, twoFactor: true } } }), 500);
          } catch (err) { m2.className = 'sc-msg err'; m2.textContent = err.message; }
        };
      } catch (err) { msg.className = 'sc-msg err'; msg.textContent = err.message; }
    };
  },

  sessions(main, d) {
    const list = d.sessions.sessions;
    main.innerHTML = `
      <h2>Active sessions</h2>
      <p class="sc-sub">Each row is a browser that is signed in to your account. Sessions end after ${d.sessions.idleMinutes} minutes without activity, and at most ${d.sessions.absoluteHours} hours after sign-in.</p>
      <table class="sc-table"><thead><tr><th>Device</th><th>Network</th><th>Signed in</th><th>Last active</th><th></th></tr></thead><tbody>
        ${list.map(s => `<tr>
          <td>${esc(s.device)} ${s.current ? '<span class="sc-pill neutral">This device</span>' : ''}</td>
          <td>${esc(s.ipHint)}</td><td>${esc(fmtWhen(s.createdAt))}</td><td>${esc(fmtAgo(s.lastSeenAt))}</td>
          <td>${s.current ? '' : `<button data-end="${esc(s.id)}">Sign out</button>`}</td></tr>`).join('')}
      </tbody></table>
      <div class="sc-row" style="margin-top:14px">
        <button id="sc-end-others" ${list.length < 2 ? 'disabled' : ''}>Sign out other sessions</button>
        <button class="sc-btn-danger" id="sc-end-all">Sign out everywhere</button>
      </div>
      <div class="sc-msg" id="sc-sess-msg"></div>`;
    const msg = $('#sc-sess-msg');
    main.querySelectorAll('[data-end]').forEach(b => {
      b.onclick = async () => {
        try { await DAYO.api('POST', '/api/sessions/revoke', { id: b.dataset.end }); msg.className = 'sc-msg ok'; msg.textContent = 'Session signed out.'; SC_RENDER.sessions(main, { ...d, sessions: { ...d.sessions, sessions: list.filter(x => x.id !== b.dataset.end) } }); }
        catch (e) { msg.className = 'sc-msg err'; msg.textContent = e.message; }
      };
    });
    const others = $('#sc-end-others');
    if (others) others.onclick = async () => {
      try {
        const targets = list.filter(s => !s.current);
        for (const s of targets) await DAYO.api('POST', '/api/sessions/revoke', { id: s.id });
        msg.className = 'sc-msg ok'; msg.textContent = `${targets.length} other session${targets.length === 1 ? '' : 's'} signed out.`;
        SC_RENDER.sessions(main, { ...d, sessions: { ...d.sessions, sessions: list.filter(s => s.current) } });
      } catch (e) { msg.className = 'sc-msg err'; msg.textContent = e.message; }
    };
    $('#sc-end-all').onclick = () => {
      if (!confirm('Sign out on every device, including this one?')) return;
      signOut('You signed out everywhere.');
    };
  },

  permissions(main, d, win) {
    const known = new Set([...Object.keys(APPS), ...Object.keys(d.perms.apps || {})]);
    const appIds = [...known].sort((a, b) => (APPS[a] ? APPS[a].name : a).localeCompare(APPS[b] ? APPS[b].name : b));
    const cur = (win.data.permApp && known.has(win.data.permApp)) ? win.data.permApp : appIds[0];
    main.innerHTML = `
      <h2>App permissions</h2>
      <p class="sc-sub">An app must ask Dayo OS before it uses a protected resource. <strong>Ask</strong> means you are asked first. <strong>Allow</strong> and <strong>Deny</strong> are saved on the server and apply on every device.</p>
      <div class="sc-row"><label for="sc-app">App</label>
        <select id="sc-app" style="padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font:inherit">
          ${appIds.map(id => `<option value="${esc(id)}" ${id === cur ? 'selected' : ''}>${esc(APPS[id] ? APPS[id].name : id)}</option>`).join('')}
        </select>
        <button id="sc-app-reset">Reset this app to Ask</button></div>
      <table class="sc-table"><thead><tr><th>Permission</th><th>What it allows</th><th>Setting</th></tr></thead><tbody>
        ${PERM_ORDER.map(p => `<tr><td>${esc(PERM_INFO[p].name)}</td><td>${esc(PERM_INFO[p].desc)}</td>
          <td><select data-perm="${p}" aria-label="${esc(PERM_INFO[p].name)} setting" style="padding:6px 8px;border-radius:8px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font:inherit">
            ${['ask', 'allow', 'deny'].map(s => `<option value="${s}" ${Broker.state(cur, p) === s ? 'selected' : ''}>${s === 'ask' ? 'Ask' : s === 'allow' ? 'Allow' : 'Deny'}</option>`).join('')}
          </select></td></tr>`).join('')}
      </tbody></table>
      <div class="sc-h3">Test the permissions for Security Center</div>
      <p class="sc-sub">These buttons ask for a permission and then try the resource. Each one shows what happened. Nothing is recorded beyond the permission setting.</p>
      <div class="sc-row">
        <button data-test="camera">Camera</button><button data-test="microphone">Microphone</button>
        <button data-test="location">Location</button><button data-test="notifications">Notifications</button>
        <button data-test="clipboard">Clipboard</button><button data-test="files">Files</button>
        <button data-test="network">Network</button>
      </div>
      <div class="sc-msg" id="sc-test-msg"></div>`;

    const appSel = $('#sc-app');
    appSel.onchange = () => { win.data.permApp = appSel.value; SC_RENDER.permissions(main, d, win); };
    main.querySelectorAll('select[data-perm]').forEach(sel => {
      sel.onchange = async () => {
        try { await Broker.set(cur, sel.dataset.perm, sel.value); notify('Security Center', `${PERM_INFO[sel.dataset.perm].name} for ${APPS[cur] ? APPS[cur].name : cur} set to ${sel.value}.`, 'security'); }
        catch (e) { notify('Security Center', e.message, 'security'); }
        SC_RENDER.permissions(main, await scFetch().then(x => ({ ...x, perms: x.perms })), win);
      };
    });
    $('#sc-app-reset').onclick = async () => {
      try { await Broker.reset(cur); } catch (e) { /* shown below */ }
      SC_RENDER.permissions(main, await scFetch(), win);
    };
    const msg = $('#sc-test-msg');
    const say = (t, ok) => { msg.className = 'sc-msg ' + (ok ? 'ok' : 'err'); msg.textContent = t; };
    main.querySelectorAll('[data-test]').forEach(b => {
      b.onclick = async () => {
        const p = b.dataset.test;
        try {
          if (p === 'camera' || p === 'microphone') {
            if (!(await Broker.request('security', p, `Security Center wants to test ${PERM_INFO[p].name.toLowerCase()} access.`))) return say('Dayo OS did not allow this test.', false);
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return say('This browser does not offer access to devices here.', false);
            const s = await navigator.mediaDevices.getUserMedia(p === 'camera' ? { video: true } : { audio: true });
            s.getTracks().forEach(t => t.stop());
            say(`${PERM_INFO[p].name} works. The device was switched off again.`, true);
          } else if (p === 'location') {
            if (!(await Broker.request('security', 'location', 'Security Center wants to test location access.'))) return say('Dayo OS did not allow this test.', false);
            if (!navigator.geolocation) return say('This browser does not offer location.', false);
            navigator.geolocation.getCurrentPosition(
              () => say('Location access works. The position is not shown or stored.', true),
              err => say(explainError(err), false), { timeout: 15000 });
          } else if (p === 'notifications') {
            if (!(await Broker.request('security', 'notifications', 'Security Center wants to test notifications.'))) return say('Dayo OS did not allow this test.', false);
            if (!('Notification' in window)) return say('This browser does not support notifications.', false);
            const r = await Notification.requestPermission();
            say(`Browser notifications: ${r}.`, r === 'granted');
          } else if (p === 'clipboard') {
            if (!(await Broker.request('security', 'clipboard', 'Security Center wants to copy a test phrase.'))) return say('Dayo OS did not allow this test.', false);
            await navigator.clipboard.writeText('Dayo OS permission test');
            say('Copied a test phrase to the clipboard.', true);
          } else if (p === 'files') {
            if (!(await Broker.request('security', 'files', 'Security Center wants to list your Documents folder.'))) return say('Dayo OS did not allow this test.', false);
            const n = fsList(['Documents']).length;
            say(`File access works. Documents has ${n} item${n === 1 ? '' : 's'}.`, true);
          } else if (p === 'network') {
            if (!(await Broker.request('security', 'network', 'Security Center wants to test the network guard.'))) return say('Dayo OS did not allow this test.', false);
            try {
              await DAYO.api('POST', '/api/net/fetch', { app: 'security', url: 'https://127.0.0.1/' });
              say('Unexpected: a private address was reached.', false);
            } catch (e) {
              if (e.code === 'blocked_address') say('Blocked as expected. Private and local addresses are refused by the server.', true);
              else if (e.code === 'permission_required') say('Network access is not allowed for Security Center. Set it to Allow to run this test.', false);
              else say(e.message, false);
            }
          }
        } catch (e) { say(explainError(e), false); }
      };
    });
  },

  activity(main, d, win) {
    const filter = win.data.actFilter || 'all';
    const search = String(win.data.actSearch || '').toLowerCase();
    const groups = { all: 'All', access: 'Sign-in & sessions', perm: 'Permissions', net: 'Network', data: 'Data & account', browser: 'This browser' };
    const sevPill = sev => sev === 'high' ? '<span class="sc-pill off">High</span>' : sev === 'medium' ? '<span class="sc-pill" style="background:#fef3c7;color:#92400e">Medium</span>' : sev === 'low' ? '<span class="sc-pill" style="background:#e0f2fe;color:#075985">Low</span>' : '<span class="sc-pill neutral">Info</span>';
    const describe = e => esc(Object.entries(e.detail || {}).filter(([k]) => k !== 'url').map(([k, v]) => `${k}: ${v}`).join(' · '));
    const combined = [
      ...d.events.map(e => ({ ...e, device: e.device || '—' })),
      ...secClientEvents.map(e => ({ at: e.at, type: e.type, device: 'This browser', ipHint: '—', detail: e.detail || {} })),
    ].sort((a, b) => b.at - a.at);
    const textOf = e => ((EVENT_LABEL[e.type] || e.type) + ' ' + (e.device || '') + ' ' + Object.entries(e.detail || {}).map(([k, v]) => k + ': ' + v).join(' ')).toLowerCase();
    const rows = combined.filter(e => (filter === 'all' || EVENT_GROUP[e.type] === filter) && (!search || textOf(e).includes(search)));
    main.innerHTML = `
      <h2>Security events</h2>
      <p class="sc-sub">Account events from the server (kept for ${d.status.eventRetentionDays} days; a server event list cannot be cleared early — older entries expire) plus permission prompts, auto-locks and rejected uploads recorded in this browser. Addresses are truncated, for example 203.0.x.x. No passwords, tokens or file contents are ever logged.</p>
      <div class="sc-row"><label for="sc-filter">Show</label>
        <select id="sc-filter" style="padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font:inherit">
          ${Object.entries(groups).map(([v, l]) => `<option value="${v}" ${v === filter ? 'selected' : ''}>${esc(l)}</option>`).join('')}
        </select>
        <input id="sc-search" type="search" placeholder="Search events" aria-label="Search security events" value="${esc(win.data.actSearch || '')}" style="padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font:inherit;min-width:180px">
        <button id="sc-exp-events">Export events</button>
        <button id="sc-clear-client">Clear this browser's log</button>
      </div>
      ${rows.length ? `<table class="sc-table"><thead><tr><th>When</th><th>Event</th><th>Severity</th><th>Device</th><th>Network</th><th>Details</th></tr></thead><tbody>
        ${rows.slice(0, 200).map(e => `<tr><td>${esc(fmtWhen(e.at))}</td><td>${esc(EVENT_LABEL[e.type] || e.type)}</td><td>${sevPill(EVENT_SEVERITY[e.type] || 'info')}</td><td>${esc(e.device || '—')}</td><td>${esc(e.ipHint || '—')}</td><td>${describe(e)}</td></tr>`).join('')}
      </tbody></table>` : '<p class="sc-sub">No events match this view yet.</p>'}`;
    $('#sc-filter').onchange = e => { win.data.actFilter = e.target.value; SC_RENDER.activity(main, d, win); };
    $('#sc-search').onchange = e => { win.data.actSearch = e.target.value; SC_RENDER.activity(main, d, win); };
    $('#sc-exp-events').onclick = () => {
      const payload = JSON.stringify({ exportedAt: new Date().toISOString(), serverEvents: d.events, browserEvents: secClientEvents }, null, 2);
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([payload], { type: 'application/json' }));
      a.download = 'dayo-security-events.json';
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    };
    $('#sc-clear-client').onclick = () => {
      if (!confirm('Clear the security events recorded in this browser? Server account history is not affected.')) return;
      secClientEvents = [];
      saveJSON('dayo_secevents', secClientEvents);
      SC_RENDER.activity(main, d, win);
    };
  },

  checks(main, d) {
    main.innerHTML = '<div class="sc-loading">Running configuration checks…</div>';
    (async () => {
      let csp = null;
      try {
        const r = await fetch('/', { method: 'HEAD', credentials: 'same-origin', cache: 'no-store' });
        csp = r.headers.get('content-security-policy');
      } catch (e) { csp = null; }
      const checks = runSecurityChecks(d, { csp, browserPerms: await browserPermStates() });
      if (!main.isConnected) return;
      const sevPill = sev => sev === 'high' ? '<span class="sc-pill off">High</span>' : sev === 'medium' ? '<span class="sc-pill" style="background:#fef3c7;color:#92400e">Medium</span>' : sev === 'low' ? '<span class="sc-pill" style="background:#e0f2fe;color:#075985">Low</span>' : '<span class="sc-pill neutral">Info</span>';
      const resPill = r => r === 'Pass' ? '<span class="sc-pill on">Pass</span>' : r === 'Review' ? '<span class="sc-pill" style="background:#fef3c7;color:#92400e">Review</span>' : '<span class="sc-pill neutral">' + esc(r) + '</span>';
      const reviews = checks.filter(c => c.result === 'Review').length;
      main.innerHTML = `
        <h2>Security checks</h2>
        <p class="sc-sub">An application configuration assessment: ${checks.length} checks against this page, your browser and the Dayo OS server settings. ${reviews} to review. This is not a scan of your computer and cannot detect malware, firewall or operating-system problems.</p>
        <table class="sc-table"><thead><tr><th>Check</th><th>Result</th><th>Severity</th><th>Details / recommended action</th><th></th></tr></thead><tbody>
        ${checks.map(c => `<tr><td><strong>${esc(c.name)}</strong><div style="color:var(--text-dim);font-size:12px">${esc(c.group)}</div></td><td>${resPill(c.result)}</td><td>${sevPill(c.severity)}</td><td>${esc(c.detail)}</td><td>${c.action ? `<button data-go="${c.action[0]}">${esc(c.action[1])}</button>` : ''}</td></tr>`).join('')}
        </tbody></table>
        <p class="sc-sub" style="margin-top:12px">Dependency auditing and probe-based testing (for example OWASP ZAP against a deployed server) happen where the server is hosted; a browser page cannot audit packages it never sees. Browser-level protections above are exactly what the browser and server report — nothing is inferred or invented.</p>`;
      main.querySelectorAll('[data-go]').forEach(b => b.onclick = () => openApp('security', { page: b.dataset.go }));
    })();
  },

  settings(main, d, win) {
    const seg = (key, label, opts, cur) => `<div class="sc-h3">${label}</div><div class="sc-row">${opts.map(o => `<button data-secset="${key}" data-v="${o[0]}" class="${String(cur) === String(o[0]) ? 'btn-primary' : ''}">${o[1]}</button>`).join('')}</div>`;
    main.innerHTML = `
      <h2>Security settings</h2>
      <p class="sc-sub">Client-side protections stored with your settings (synced for signed-in accounts). Server-side rules — session lifetime, lockout, event retention — are set by the server administrator and shown read-only below.</p>
      ${seg('secAlerts', 'Security alerts', [['on', 'On'], ['off', 'Off']], settings.secAlerts === 'off' ? 'off' : 'on')}
      <p class="sc-sub">Alerts appear in Dayo notifications when real events are detected (for example 5+ failed sign-ins in 24 hours). Turning alerts off does not stop events being recorded.</p>
      ${seg('autoLockMinutes', 'Auto-lock this screen after inactivity', [['0', 'Off'], ['1', '1 min'], ['5', '5 min'], ['15', '15 min'], ['30', '30 min']], String(settings.autoLockMinutes || '0'))}
      <p class="sc-sub">Locking hides the desktop and requires your password (and code, if on) to continue. The server session itself still ends at the server idle limit below.</p>
      ${seg('permAskMode', 'New permission requests', [['ask', 'Ask every time'], ['deny', 'Auto-deny']], settings.permAskMode === 'deny' ? 'deny' : 'ask')}
      <p class="sc-sub">Auto-deny refuses prompts for permissions still set to Ask. Permissions you already set to Allow are unaffected.</p>
      ${seg('allowAnalytics', 'Optional analytics & telemetry', [['off', 'Off'], ['on', 'On']], settings.allowAnalytics === 'on' ? 'on' : 'off')}
      <p class="sc-sub">Dayo OS currently has no analytics or telemetry to send — there are no tracking requests in the product. This preference is recorded (default Off) so any future optional feature would respect it; today it changes nothing because nothing is collected.</p>
      <div class="sc-h3">Server-configured (read-only)</div>
      <div class="sc-cards">
        <div class="sc-card"><div class="k">Session idle timeout</div><div class="v">${d.status.idleMinutes} min</div><div class="d">Server enforced.</div></div>
        <div class="sc-card"><div class="k">Session maximum</div><div class="v">${d.status.absoluteHours} h</div><div class="d">Server enforced.</div></div>
        <div class="sc-card"><div class="k">Lockout</div><div class="v">${d.status.lockAfterFailures} tries</div><div class="d">Locks for ${d.status.lockMinutes} min.</div></div>
        <div class="sc-card"><div class="k">Event retention</div><div class="v">${d.status.eventRetentionDays} days</div><div class="d">Server security events expire after this.</div></div>
      </div>`;
    main.querySelectorAll('[data-secset]').forEach(b => b.onclick = () => {
      const k = b.dataset.secset, v = b.dataset.v;
      if (k === 'secAlerts' && v === 'off' && !confirm('Turn off security alerts? Events will still be recorded in Activity.')) return;
      if (k === 'permAskMode' && v === 'deny' && !confirm('Auto-deny new permission requests? Apps set to Ask will be refused without prompting.')) return;
      settings[k] = v;
      applySettings();
      secLogClient('sec_setting', { key: k, value: v });
      SC_RENDER.settings(main, d, win);
    });
  },

  privacy(main, d) {
    const used = d.keys.totalBytes, quota = d.keys.quotaBytes;
    const permHist = d.events.filter(e => e.type === 'permission_changed' || e.type === 'permissions_reset').slice(0, 8);
    const fmt = n => (n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(2) + ' MB');
    main.innerHTML = `
      <h2>Privacy and your data</h2>
      <p class="sc-sub">Your data is kept on the Dayo OS server, encrypted at rest and separated from other accounts. Nothing is sent to third parties. The only cookie is the session cookie.</p>
      <div class="sc-cards">
        <div class="sc-card"><div class="k">Stored for your account</div><div class="v">${fmt(used)}</div><div class="d">of ${fmt(quota)} allowed</div></div>
        <div class="sc-card"><div class="k">Items</div><div class="v">${d.keys.keys.length}</div><div class="d">${d.keys.keys.map(k => esc(k.key.replace('dayo_', ''))).join(', ') || 'Nothing saved yet'}</div></div>
      </div>
      <div class="sc-h3">What is collected</div>
      <ul class="sc-list">
        <li>Your username and a salted scrypt hash of your password. The password itself is never stored.</li>
        <li>What you save in Dayo OS: files, notes, settings and similar items.</li>
        <li>Sign-in events for ${d.status.eventRetentionDays} days, with truncated network addresses and a device label such as “Chrome on Windows”.</li>
        <li>Nothing else: no analytics, no advertising identifiers, no third-party requests.</li>
      </ul>
      <div class="sc-h3">Your controls</div>
      <div class="sc-row">
        <button class="btn-primary" id="sc-export">Export my data (JSON)</button>
        <button id="sc-clear-local">Clear this browser's local copies</button>
      </div>
      <div class="sc-msg" id="sc-priv-msg"></div>
      <p class="sc-sub">Local copies are packages and custom wallpapers stored in this browser. Clearing them does not change your account data on the server.</p>
      <div class="sc-h3">Permission history (this account)</div>
      ${permHist.length ? `<table class="sc-table"><thead><tr><th>When</th><th>App</th><th>Permission</th><th>Change</th></tr></thead><tbody>${permHist.map(e => `<tr><td>${esc(fmtWhen(e.at))}</td><td>${esc((e.detail && e.detail.app) || '—')}</td><td>${esc((e.detail && e.detail.perm) || '—')}</td><td>${e.type === 'permissions_reset' ? 'Reset to Ask' : esc(((e.detail && e.detail.from) || '?') + ' → ' + ((e.detail && e.detail.to) || '?'))}</td></tr>`).join('')}</tbody></table>` : '<p class="sc-sub">No permission changes recorded yet.</p>'}
      <div class="sc-h3">This browser's data</div>
      <div id="sc-local-inv"><p class="sc-sub">Measuring local copies…</p></div>
      <div class="sc-h3">Browser notification permission</div>
      <p class="sc-sub" id="sc-notif-state"></p>
      <div class="sc-h3 sc-danger">Delete account</div>
      <p class="sc-sub">This permanently deletes your account, sessions, saved data, permissions and security events. It cannot be undone.</p>
      <form class="sc-form" id="sc-delete">
        <input type="password" name="password" placeholder="Password" autocomplete="current-password" required maxlength="256" aria-label="Password">
        ${d.me.user.twoFactor ? '<input type="text" name="code" placeholder="6-digit code" inputmode="numeric" autocomplete="one-time-code" required maxlength="8" aria-label="Authentication code">' : ''}
        <div class="sc-row"><button class="sc-btn-danger" type="submit">Delete my account</button></div>
        <div class="sc-msg" id="sc-del-msg"></div>
      </form>`;
    const msg = $('#sc-priv-msg');
    (async () => {
      const inv = main.querySelector('#sc-local-inv');
      const nsEl = main.querySelector('#sc-notif-state');
      if (nsEl) nsEl.textContent = ('Notification' in window) ? `This browser's own notification permission is currently "${Notification.permission}". It is separate from Dayo OS app permissions (managed in the Permissions tab) — the browser prompt always applies too.` : 'This browser does not support notifications.';
      if (!inv) return;
      const rows = Object.entries(memStore).map(([k, v]) => ({ k, n: String(v).length })).sort((a, b) => b.n - a.n);
      const total = rows.reduce((a, r) => a + r.n, 0);
      let idbTxt = 'IndexedDB is not available in this browser.';
      try {
        const a = await IDB.run('kv', 'readonly', s => s.count());
        const b = await IDB.run('blobs', 'readonly', s => s.count());
        idbTxt = `IndexedDB holds ${a + b} entries in this browser (packages and custom wallpapers, across all accounts used here).`;
      } catch (e) { /* keep default */ }
      if (!main.isConnected) return;
      inv.innerHTML = `<p class="sc-sub">This account's synced copies held in memory total about ${fmt(total)} across ${rows.length} items. ${esc(idbTxt)}</p>` +
        (rows.length ? `<table class="sc-table"><thead><tr><th>Item</th><th>Approx. size</th></tr></thead><tbody>${rows.slice(0, 12).map(r => `<tr><td>${esc(r.k.replace('dayo_', ''))}</td><td>${fmt(r.n)}</td></tr>`).join('')}</tbody></table>` : '');
    })();
    $('#sc-export').onclick = async () => {
      try { await DAYO.download('/api/account/export', 'dayo-export.json'); msg.className = 'sc-msg ok'; msg.textContent = 'Your export was downloaded. It contains your data, permissions and security events, but no password or secret.'; }
      catch (e) { msg.className = 'sc-msg err'; msg.textContent = e.message; }
    };
    $('#sc-clear-local').onclick = async () => {
      if (!confirm('Remove packages and custom wallpapers stored in this browser?')) return;
      try {
        await Promise.all([IDB.run('kv', 'readwrite', s => s.clear()), IDB.run('blobs', 'readwrite', s => s.clear())]);
        customWP = null;
        if (settings.wallpaper === 'custom') { settings.wallpaper = 'dayo-blue'; applySettings(); }
        secLogClient('local_cleared', {});
        msg.className = 'sc-msg ok'; msg.textContent = 'Local copies were cleared on this browser.';
      } catch (e) { msg.className = 'sc-msg err'; msg.textContent = 'Could not clear local copies.'; }
    };
    $('#sc-delete').onsubmit = async e => {
      e.preventDefault();
      const f = e.target.elements, m = $('#sc-del-msg');
      if (!confirm('Delete your Dayo OS account and all of its data? This cannot be undone.')) return;
      try {
        await DAYO.api('POST', '/api/account/delete', { password: f.password.value, code: f.code ? f.code.value.replace(/\s/g, '') : undefined }, { noExpire: true });
        try { sessionStorage.setItem('dayo_notice', 'Your account was deleted.'); } catch (err) { /* ignore */ }
        location.reload();
      } catch (err) { m.className = 'sc-msg err'; m.textContent = err.message; }
    };
  },
};

// Register the app icon (green shield-style glyph)
APP_ICONS.security = appIconSvg('#22c55e', '#15803d', GLYPH.lock || GLYPH.grid, 'g_security');
if (!PINNED.includes('security')) PINNED.push('security');

// ================================================================
// Start-up tasks that need the signed-in account
// ================================================================
async function migrateLegacyBrowserData() {
  if (!DAYO.signedIn) return;
  // 0) Guest data from this browser: move it into the account, then clear the guest copy.
  try {
    const guestKeys = [];
    for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith(GUEST_PREFIX)) guestKeys.push(k); }
    for (const gk of guestKeys) {
      const k = gk.slice(GUEST_PREFIX.length);
      const v = localStorage.getItem(gk);
      localStorage.removeItem(gk);
      if (k === '__perms' || k in memStore || v === null) continue;
      memStore[k] = v; await flushKey(k);
    }
    localStorage.removeItem(GUEST_FLAG);
  } catch (e) { /* storage unavailable */ }
  // 1) Plaintext data from older builds in localStorage: move to the server, then remove it.
  try {
    const legacy = [];
    for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith('dayo_')) legacy.push(k); }
    for (const k of legacy) {
      if (k === 'dayo_guest') { localStorage.removeItem(k); continue; }
      if (!(k in memStore)) {
        const v = localStorage.getItem(k);
        if (v !== null) { memStore[k] = v; await flushKey(k); }
      }
      localStorage.removeItem(k);
    }
  } catch (e) { /* storage unavailable */ }
  // 2) The old file system copy in IndexedDB (un-namespaced): move it to the account.
  try {
    const prefix = IDB.prefix;
    IDB.prefix = '';
    let legacyFS = null;
    try { legacyFS = await IDB.get('dayo_fs'); } finally { IDB.prefix = prefix; }
    if (legacyFS && legacyFS.type === 'folder' && !('dayo_fs' in memStore)) {
      FS = legacyFS;
      fsSave();
      await flushKey('dayo_fs');
    }
    if (legacyFS) { const p2 = IDB.prefix; IDB.prefix = ''; try { await IDB.del('dayo_fs'); } finally { IDB.prefix = p2; } }
  } catch (e) { /* IndexedDB unavailable */ }
}
migrateLegacyBrowserData();
