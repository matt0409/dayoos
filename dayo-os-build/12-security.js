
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
};
const PERM_ORDER = ['files', 'camera', 'microphone', 'notifications', 'clipboard', 'location', 'network'];
// Built-in apps are part of the OS. Other requesters must go through the broker.
// This list is explicit (not a load-time snapshot of APPS) so apps registered by
// later fragments — Monitor, Diagnostics, and Security Center itself — remain system apps.
const SYSTEM_APP_IDS = new Set([
  'files','write','tables','slides','notes','music','photos','settings','terminal',
  'calculator','paint','browser','mail','calendar','clock','store','appcenter','runtime',
  'security','monitor','diagnostics','system',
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
    if (s === 'deny') return false;
    const choice = await askPermission(app, perm, reason);
    if (choice === 'always') { await this.set(app, perm, 'allow'); return true; }
    if (choice === 'never') { await this.set(app, perm, 'deny'); return false; }
    return choice === 'once';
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
const SC_PAGES = [['overview', 'Overview'], ['account', 'Account'], ['sessions', 'Sessions'], ['permissions', 'Permissions'], ['activity', 'Activity'], ['privacy', 'Privacy']];
const EVENT_LABEL = {
  account_created: 'Account created', login_success: 'Signed in', login_failed: 'Failed sign-in', account_locked: 'Account locked',
  reauth_success: 'Unlocked', reauth_failed: 'Failed unlock', logout: 'Signed out', logout_all: 'Signed out everywhere',
  session_revoked: 'Session ended', session_expired: 'Session expired', password_changed: 'Password changed',
  '2fa_enabled': 'Two-factor turned on', '2fa_disabled': 'Two-factor turned off', permission_changed: 'Permission changed',
  permissions_reset: 'Permissions reset', net_allowed: 'Network request', net_blocked: 'Network request blocked',
  net_failed: 'Network request failed', data_exported: 'Data exported',
};
const EVENT_GROUP = {
  login_success: 'access', login_failed: 'access', account_locked: 'access', reauth_success: 'access', reauth_failed: 'access',
  logout: 'access', logout_all: 'access', session_revoked: 'access', session_expired: 'access', account_created: 'access',
  password_changed: 'access', '2fa_enabled': 'access', '2fa_disabled': 'access',
  permission_changed: 'perm', permissions_reset: 'perm', net_allowed: 'net', net_blocked: 'net', net_failed: 'net', data_exported: 'data',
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
    if (DAYO.guest) {
      body.innerHTML = '<div class="sc-loading">Security Center needs an account. Create one from the sign-in screen to use account protection, sessions and server-side permissions.</div>';
      return;
    }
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
    const groups = { all: 'All', access: 'Sign-in & sessions', perm: 'Permissions', net: 'Network', data: 'Data & account' };
    const rows = d.events.filter(e => filter === 'all' || EVENT_GROUP[e.type] === filter);
    const describe = e => {
      const x = Object.entries(e.detail || {}).filter(([k]) => k !== 'url').map(([k, v]) => `${k}: ${v}`).join(' · ');
      return esc(x);
    };
    main.innerHTML = `
      <h2>Recent security events</h2>
      <p class="sc-sub">Sign-ins, failed attempts, permission changes and network requests for this account. Kept for ${d.status.eventRetentionDays} days. Addresses are truncated, for example 203.0.x.x.</p>
      <div class="sc-row"><label for="sc-filter">Show</label>
        <select id="sc-filter" style="padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--input-bg);color:var(--text);font:inherit">
          ${Object.entries(groups).map(([v, l]) => `<option value="${v}" ${v === filter ? 'selected' : ''}>${esc(l)}</option>`).join('')}
        </select></div>
      ${rows.length ? `<table class="sc-table"><thead><tr><th>When</th><th>Event</th><th>Device</th><th>Network</th><th>Details</th></tr></thead><tbody>
        ${rows.slice(0, 200).map(e => `<tr><td>${esc(fmtWhen(e.at))}</td><td>${esc(EVENT_LABEL[e.type] || e.type)}</td><td>${explainDevice(e)}</td><td>${esc(e.ipHint || '—')}</td><td>${describe(e)}</td></tr>`).join('')}
      </tbody></table>` : '<p class="sc-sub">No events in this view yet.</p>'}`;
    $('#sc-filter').onchange = e => { win.data.actFilter = e.target.value; SC_RENDER.activity(main, d, win); };
  },

  privacy(main, d) {
    const used = d.keys.totalBytes, quota = d.keys.quotaBytes;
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
      <div class="sc-h3 sc-danger">Delete account</div>
      <p class="sc-sub">This permanently deletes your account, sessions, saved data, permissions and security events. It cannot be undone.</p>
      <form class="sc-form" id="sc-delete">
        <input type="password" name="password" placeholder="Password" autocomplete="current-password" required maxlength="256" aria-label="Password">
        ${d.me.user.twoFactor ? '<input type="text" name="code" placeholder="6-digit code" inputmode="numeric" autocomplete="one-time-code" required maxlength="8" aria-label="Authentication code">' : ''}
        <div class="sc-row"><button class="sc-btn-danger" type="submit">Delete my account</button></div>
        <div class="sc-msg" id="sc-del-msg"></div>
      </form>`;
    const msg = $('#sc-priv-msg');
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
