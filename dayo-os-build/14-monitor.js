
/* ================================================================
   Dayo OS — System Monitor. Shows values the browser, the server
   and the window manager actually report. Anything they do not expose
   is labelled Unavailable, and estimates are labelled Estimate.
   Sampling runs only while the monitor window is open and visible.
   ================================================================ */

GLYPH.activity = '<path d="M3 12h4l3-7 4 14 3-7h4" fill="none"/>';
APP_ICONS.monitor = appIconSvg('#22c55e', '#15803d', GLYPH.activity, 'g_monitor');

const monStyle = document.createElement('style');
monStyle.textContent = `
.mon-tabs { display:flex; gap:6px; margin-bottom:12px; flex-wrap:wrap; }
.mon-tab { padding:6px 12px; border-radius:999px; border:1px solid var(--border, rgba(0,0,0,.12)); background:transparent; cursor:pointer; font:inherit; font-size:12.5px; }
.mon-tab.active { background:#2563eb; color:#fff; border-color:#2563eb; }
.mon-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; }
.mon-tile { border:1px solid var(--border, rgba(0,0,0,.1)); border-radius:12px; padding:10px 12px; background:var(--surface, rgba(255,255,255,.6)); min-width:0; }
.mon-tile .mon-k { font-size:11.5px; opacity:.75; }
.mon-tile b { display:block; font-size:18px; font-variant-numeric:tabular-nums; margin:3px 0 2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.mon-tile small { display:block; font-size:10.5px; opacity:.7; line-height:1.35; }
.mon-badge { display:inline-block; font-size:10px; padding:1px 6px; border-radius:999px; margin-left:4px; vertical-align:middle; font-weight:600; }
.mon-badge.m { background:#dcfce7; color:#166534; }
.mon-badge.e { background:#fef9c3; color:#854d0e; }
.mon-badge.u { background:#e5e7eb; color:#374151; }
.mon-charts { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:12px; }
.mon-chart { border:1px solid var(--border, rgba(0,0,0,.1)); border-radius:12px; padding:10px 12px; min-width:0; }
.mon-chart h4 { margin:0 0 4px; font-size:12.5px; display:flex; justify-content:space-between; gap:8px; }
.mon-chart h4 span { font-weight:500; opacity:.7; font-variant-numeric:tabular-nums; }
.mon-chart canvas { width:100%; height:110px; display:block; }
.mon-table { width:100%; border-collapse:collapse; font-size:12.5px; }
.mon-table th, .mon-table td { text-align:left; padding:6px; border-bottom:1px solid var(--border, rgba(0,0,0,.08)); vertical-align:middle; }
.mon-table th { font-size:11.5px; opacity:.7; font-weight:600; }
.mon-btn { padding:4px 9px; border-radius:7px; border:1px solid var(--border, rgba(0,0,0,.15)); background:transparent; cursor:pointer; font:inherit; font-size:12px; }
.mon-btn.danger { background:#dc2626; color:#fff; border-color:#dc2626; }
.mon-btn:disabled { opacity:.4; cursor:default; }
.mon-card { border:1px solid var(--border, rgba(0,0,0,.1)); border-radius:12px; padding:12px 14px; margin-bottom:10px; }
.mon-card h3 { margin:0 0 6px; font-size:13.5px; }
.mon-muted { opacity:.72; font-size:12px; line-height:1.5; }
.mon-crash { border:1px solid #fca5a5; background:#fef2f2; color:#7f1d1d; border-radius:12px; padding:16px; margin:16px; }
.mon-crash button { margin-top:10px; }
@media (max-width:820px) { .mon-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } .mon-charts { grid-template-columns:1fr; } }
`;
document.head.appendChild(monStyle);

const MON = {
  win: null, main: null, tab: 'overview', sig: '',
  samples: [], frames: 0, stutters: 0, longMs: 0, netBytes: 0, netCount: 0, netTotal: 0,
  lastTick: 0, lastFrame: 0, obs: [], tickTimer: 0, rafId: 0, storageTimer: 0,
  crashes: [], storage: null, persisted: null, server: null, backup: null, bgSettings: null, storageAt: 0,
};
const MON_TABS = [['overview', 'Overview'], ['processes', 'Processes'], ['background', 'Background tasks'], ['crashes', 'Crashes'], ['storage', 'Storage & network']];

function monBadge(kind) {
  const map = { m: ['m', 'Measured'], e: ['e', 'Estimate'], u: ['u', 'Unavailable'] };
  const [cls, label] = map[kind];
  return `<span class="mon-badge ${cls}">${label}</span>`;
}
function monDuration(sec) {
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return (h ? h + 'h ' : '') + (h || m ? m + 'm ' : '') + s + 's';
}
function monMB(bytes) { return bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB'; }

// ---- Observers and sampling (only while the monitor is open)
function monFrame(ts) {
  if (!MON.win) return;
  MON.frames++;
  if (MON.lastFrame && ts - MON.lastFrame > 50) MON.stutters++;
  MON.lastFrame = ts;
  MON.rafId = requestAnimationFrame(monFrame);
}
function monTick() {
  if (!MON.win) return;
  const now = performance.now();
  if (document.hidden || MON.win.minimized) {
    MON.frames = 0; MON.longMs = 0; MON.netBytes = 0; MON.netCount = 0; MON.stutters = 0; MON.lastTick = now;
    return;
  }
  const dt = Math.max(0.2, (now - MON.lastTick) / 1000);
  MON.lastTick = now;
  const s = {
    t: Date.now(),
    fps: MON.frames / dt,
    busy: Math.min(100, (MON.longMs / (dt * 1000)) * 100),
    stutters: MON.stutters,
    heap: performance.memory ? performance.memory.usedJSHeapSize / 1048576 : null,
    netKBs: MON.netBytes / 1024 / dt,
    reqs: MON.netCount,
  };
  MON.frames = 0; MON.longMs = 0; MON.stutters = 0; MON.netBytes = 0; MON.netCount = 0;
  MON.samples.push(s);
  if (MON.samples.length > 300) MON.samples.shift();
  monRenderTab(false);
}
async function monRefreshStorage() {
  try { if (navigator.storage && navigator.storage.estimate) MON.storage = await navigator.storage.estimate(); } catch (e) { MON.storage = null; }
  try { MON.persisted = navigator.storage && navigator.storage.persisted ? await navigator.storage.persisted() : null; } catch (e) { MON.persisted = null; }
  if (DAYO.signedIn) {
    try { MON.server = await DAYO.api('GET', '/api/data/keys'); } catch (e) { MON.server = null; }
    try {
      MON.backup = await DAYO.api('GET', '/api/backup/list');
      MON.bgSettings = await DAYO.api('GET', '/api/backup/settings');
    } catch (e) { MON.backup = null; MON.bgSettings = null; }
  }
  MON.storageAt = Date.now();
  monRenderTab(true);
}
function monStart(win) {
  MON.win = win;
  MON.lastTick = performance.now(); MON.lastFrame = 0;
  MON.frames = 0; MON.longMs = 0; MON.netBytes = 0; MON.netCount = 0; MON.stutters = 0;
  if (!MON.obs.length && 'PerformanceObserver' in window) {
    try {
      const lt = new PerformanceObserver(list => { for (const e of list.getEntries()) MON.longMs += e.duration; });
      lt.observe({ entryTypes: ['longtask'] }); MON.obs.push(lt);
    } catch (e) { /* longtask not supported in this browser */ }
    try {
      const rs = new PerformanceObserver(list => {
        for (const e of list.getEntries()) { const b = e.transferSize || 0; MON.netBytes += b; MON.netTotal += b; MON.netCount++; }
      });
      rs.observe({ entryTypes: ['resource'] }); MON.obs.push(rs);
    } catch (e) { /* resource timing not supported */ }
  }
  MON.rafId = requestAnimationFrame(monFrame);
  MON.tickTimer = setInterval(monTick, 2000);
  MON.storageTimer = setInterval(monRefreshStorage, 60000);
  monRefreshStorage();
}
function monStop() {
  clearInterval(MON.tickTimer); clearInterval(MON.storageTimer);
  if (MON.rafId) cancelAnimationFrame(MON.rafId);
  MON.obs.forEach(o => o.disconnect()); MON.obs = [];
  MON.win = null; MON.main = null; MON.rafId = 0; MON.tickTimer = 0; MON.storageTimer = 0;
}

// ---- Crash monitoring: app render errors are caught per app; other page errors are logged as page errors
function monRecordCrash(appId, err, where) {
  MON.crashes.unshift({
    t: Date.now(), app: appId || 'Dayo OS page', where,
    message: String((err && err.message) || err || 'Unknown error').slice(0, 300),
  });
  if (MON.crashes.length > 100) MON.crashes.pop();
  if (MON.win) { MON.sig = ''; monRenderTab(true); }
}
window.addEventListener('error', e => monRecordCrash(null, e.error || e.message, 'Uncaught page error'));
window.addEventListener('unhandledrejection', e => monRecordCrash(null, e.reason, 'Unhandled promise rejection'));

function monWrapApp(id, def) {
  if (!def || typeof def.render !== 'function' || def._monWrapped) return;
  const orig = def.render;
  def._monWrapped = true;
  def.render = function (body, win, opts) {
    try { return orig.call(this, body, win, opts); }
    catch (err) {
      monRecordCrash(id, err, 'Opening a window');
      body.innerHTML = `<div class="mon-crash"><b>${esc(def.name || id)} stopped unexpectedly.</b><div class="mon-muted" style="margin-top:6px">${esc(String((err && err.message) || err))}</div><button class="mon-btn" data-mon-restart="${esc(id)}">Restart app</button></div>`;
      return undefined;
    }
  };
}
Object.keys(APPS).forEach(k => monWrapApp(k, APPS[k]));
const _monRegister = registerApp;
registerApp = function (id, def) { _monRegister(id, def); monWrapApp(id, APPS[id]); };

// Remember when each window opened (used by the process list)
const _monOpen = WM.open;
WM.open = function (appId, opts) {
  const w = _monOpen.call(this, appId, opts);
  if (w && !w.openedAt) w.openedAt = Date.now();
  return w;
};

// ---- Views
function monOverviewHTML() {
  const sec = (Date.now() - performance.timeOrigin) / 1000;
  return `
  <div class="mon-grid">
    <div class="mon-tile"><div class="mon-k">Session uptime</div><b id="mon-uptime"></b><small>${monBadge('m')} since this page opened</small></div>
    <div class="mon-tile"><div class="mon-k">Frame rate</div><b id="mon-fps">—</b><small>${monBadge('m')} frames drawn by this tab</small></div>
    <div class="mon-tile"><div class="mon-k">Main-thread busy</div><b id="mon-busy">—</b><small>${monBadge('e')} time in tasks over 50 ms</small></div>
    <div class="mon-tile"><div class="mon-k">JS memory (this tab)</div><b id="mon-heap">—</b><small id="mon-heap-note"></small></div>
    <div class="mon-tile"><div class="mon-k">Page network</div><b id="mon-net">—</b><small>${monBadge('m')} bytes received, browser timing</small></div>
    <div class="mon-tile"><div class="mon-k">Open windows</div><b id="mon-wins">—</b><small id="mon-wins-note"></small></div>
    <div class="mon-tile"><div class="mon-k">Crashes this session</div><b id="mon-crashes">0</b><small>${monBadge('m')} app and page errors</small></div>
    <div class="mon-tile"><div class="mon-k">Device memory</div><b id="mon-devmem"></b><small>${monBadge('e')} reported by the browser</small></div>
  </div>
  <div class="mon-grid" style="margin-top:10px">
    <div class="mon-tile"><div class="mon-k">CPU usage</div><b>Unavailable</b><small>Web pages cannot read CPU use.</small></div>
    <div class="mon-tile"><div class="mon-k">GPU usage</div><b>Unavailable</b><small>Not exposed to web pages.</small></div>
    <div class="mon-tile"><div class="mon-k">Per-app CPU and memory</div><b>Unavailable</b><small>All apps share one browser tab.</small></div>
    <div class="mon-tile"><div class="mon-k">Device disk usage</div><b>Unavailable</b><small>Only this site's storage is shown.</small></div>
  </div>
  <div class="mon-charts">
    <div class="mon-chart"><h4>Frame rate <span id="mon-c-fps-v"></span></h4><canvas id="mon-c-fps"></canvas></div>
    <div class="mon-chart"><h4>Main-thread busy <span id="mon-c-busy-v"></span></h4><canvas id="mon-c-busy"></canvas></div>
    <div class="mon-chart"><h4>JS memory <span id="mon-c-heap-v"></span></h4><canvas id="mon-c-heap"></canvas></div>
    <div class="mon-chart"><h4>Page network <span id="mon-c-net-v"></span></h4><canvas id="mon-c-net"></canvas></div>
  </div>
  <div class="mon-card mon-muted" style="margin-top:12px">
    <b>How to read this.</b> Frame rate is counted from this tab's animation frames. Main-thread busy is the share of time spent in JavaScript tasks longer than 50 ms. It indicates how busy this page is, and it is not CPU use. JS memory comes from Chromium's reporting and is unavailable in other browsers. Page network counts bytes received from browser timing, and cached responses count as 0. Sampling runs every 2 seconds only while this window is open and visible.
  </div>`;
}
function monUpdateOverview() {
  const last = MON.samples[MON.samples.length - 1];
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  set('mon-uptime', monDuration((Date.now() - performance.timeOrigin) / 1000));
  if (last) {
    set('mon-fps', Math.round(last.fps) + ' fps');
    set('mon-busy', last.busy.toFixed(1) + '%');
    set('mon-net', last.netKBs.toFixed(1) + ' kB/s');
    set('mon-c-fps-v', Math.round(last.fps) + ' fps');
    set('mon-c-busy-v', last.busy.toFixed(1) + '%');
    set('mon-c-net-v', last.netKBs.toFixed(1) + ' kB/s');
  }
  if (last && last.heap != null) { set('mon-heap', last.heap.toFixed(1) + ' MB'); set('mon-c-heap-v', last.heap.toFixed(1) + ' MB'); set('mon-heap-note', 'Chromium-reported JS heap in use'); }
  else { set('mon-heap', 'Unavailable'); set('mon-c-heap-v', ''); set('mon-heap-note', 'Not reported by this browser'); }
  const wins = [...WM.wins.values()];
  set('mon-wins', wins.length);
  set('mon-wins-note', `${wins.filter(w => w.minimized).length} minimized`);
  set('mon-crashes', MON.crashes.length);
  set('mon-devmem', navigator.deviceMemory ? '≈ ' + navigator.deviceMemory + ' GB' : 'Unavailable');
  monChart('mon-c-fps', MON.samples.map(s => s.fps), { max: 62, color: '#2563eb', fmt: v => Math.round(v) + ' fps' });
  monChart('mon-c-busy', MON.samples.map(s => s.busy), { max: 100, color: '#f59e0b', fmt: v => v.toFixed(1) + '%' });
  monChart('mon-c-heap', MON.samples.map(s => s.heap), { color: '#7c3aed', fmt: v => v.toFixed(1) + ' MB' });
  monChart('mon-c-net', MON.samples.map(s => s.netKBs), { color: '#16a34a', fmt: v => v.toFixed(1) + ' kB/s' });
}
function monChart(id, series, opts) {
  const c = document.getElementById(id);
  if (!c || !c.clientWidth) return;
  const dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth, h = c.clientHeight;
  c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  g.strokeStyle = 'rgba(128,128,128,.22)'; g.lineWidth = 1;
  for (let i = 1; i < 4; i++) { const y = Math.round((h * i) / 4) + 0.5; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
  const vals = series.filter(v => v != null);
  if (!vals.length) { g.fillStyle = 'rgba(128,128,128,.8)'; g.font = '12px sans-serif'; g.fillText(series.length ? 'Not available in this browser' : 'Collecting samples…', 8, h / 2); return; }
  const top = opts.max != null ? opts.max : Math.max(1e-9, ...vals) * 1.15;
  const n = series.length;
  g.strokeStyle = opts.color; g.lineWidth = 2; g.lineJoin = 'round';
  g.beginPath();
  let started = false;
  series.forEach((v, i) => {
    if (v == null) { started = false; return; }
    const x = n > 1 ? (i / (n - 1)) * (w - 2) + 1 : w / 2;
    const y = h - 4 - (Math.min(v, top) / top) * (h - 8);
    if (!started) { g.moveTo(x, y); started = true; } else g.lineTo(x, y);
  });
  g.stroke();
  g.fillStyle = 'rgba(128,128,128,.9)'; g.font = '11px sans-serif';
  g.fillText('top ' + opts.fmt(opts.max != null ? opts.max : top / 1.15), 6, 12);
}

function monProcessesHTML() {
  const wins = [...WM.wins.values()];
  const rows = wins.map(w => {
    const app = APPS[w.appId];
    const self = w.appId === 'monitor';
    const state = w.minimized ? 'Minimized' : (WM.active === w.id ? 'Focused' : 'Background') + (w.maximized ? ' · maximized' : '');
    const timers = w.data && (w.data.timer || w.data.iv) ? 'Yes' : 'No';
    const opened = w.openedAt ? new Date(w.openedAt).toLocaleTimeString() : '—';
    return `<tr>
      <td>${esc(app ? app.name : w.appId)}</td>
      <td>${esc(w.title)}</td>
      <td>${esc(state)}</td>
      <td>${esc(opened)}</td>
      <td>${timers}</td>
      <td><span class="mon-badge u" title="All apps run in one browser tab. Per-app CPU and memory cannot be measured.">Unavailable</span></td>
      <td style="white-space:nowrap">
        ${w.minimized ? '' : `<button class="mon-btn" data-mon-act="focus" data-win="${esc(w.id)}">Focus</button> `}
        <button class="mon-btn" data-mon-act="restart" data-win="${esc(w.id)}"${self ? ' disabled' : ''}>Restart</button>
        <button class="mon-btn danger" data-mon-act="force" data-win="${esc(w.id)}"${self ? ' disabled' : ''}>Force close</button>
      </td></tr>`;
  }).join('');
  return `
    <div class="mon-card mon-muted">
      <b>Running applications.</b> ${wins.length} window${wins.length === 1 ? '' : 's'}. Each app is a window in this browser tab, so CPU and memory per app are ${monBadge('u')}. Restart closes the window and opens the app again. Unsaved changes in that window are lost. Force close does the same without a restart.
    </div>
    ${wins.length ? `<table class="mon-table"><thead><tr><th>App</th><th>Window</th><th>State</th><th>Opened</th><th>Timers</th><th>CPU / memory</th><th></th></tr></thead><tbody>${rows}</tbody></table>`
      : '<div class="mon-muted">No windows are open.</div>'}`;
}

function monBackgroundHTML() {
  const timers = [...WM.wins.values()].filter(w => w.data && (w.data.timer || w.data.iv)).map(w => (APPS[w.appId] ? APPS[w.appId].name : w.appId));
  const waiting = Object.keys(_dirty).length;
  const s = MON.bgSettings;
  const next = s && s.frequency !== 'off' && s.nextAutoAt ? new Date(s.nextAutoAt).toLocaleString() : null;
  const rows = [
    ['Clock and tray', 'Every 1 s', 'Running', 'Always on'],
    ['Menu bar refresh', 'Every 1 s', settings.look === 'macos' ? 'Running' : 'Off', 'Only with the macOS look'],
    ['Idle sign-out check', 'Every 15 s', DAYO.signedIn ? 'Running' : 'Off', 'Only while signed in'],
    ['Widgets refresh', 'Every 15 s', typeof wgTimer !== 'undefined' && wgTimer ? 'Running' : 'Stopped', 'Only while the Widgets panel is open'],
    ['Saves waiting for the server', 'Debounced 350 ms', waiting ? `${waiting} waiting` : 'Idle', 'Items queued for the server'],
    ['Scheduled server backups', s ? (s.frequency === 'off' ? 'Off' : s.frequency) : 'Unknown', next ? 'Next: ' + next : (s && s.frequency !== 'off' ? 'Due' : 'Off'), 'Runs on the server'],
    ['Timers inside open apps', String(timers.length), timers.length ? timers.map(esc).join(', ') : 'None', 'Clock, Music and similar apps'],
    ['Monitor sampling', 'Every 2 s', MON.win ? 'Running' : 'Stopped', 'Only while this window is visible'],
  ];
  return `<div class="mon-card mon-muted"><b>Background tasks</b> are timers and queues that run while Dayo OS is open. They are read from the running system and each one shows its current status.</div>
    <table class="mon-table"><thead><tr><th>Task</th><th>Interval</th><th>Status</th><th>Notes</th></tr></thead><tbody>
    ${rows.map(r => `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td><td>${esc(r[2])}</td><td class="mon-muted">${esc(r[3])}</td></tr>`).join('')}
    </tbody></table>`;
}

function monCrashesHTML() {
  const rows = MON.crashes.map(c => `<tr>
      <td>${esc(new Date(c.t).toLocaleTimeString())}</td>
      <td>${esc(c.app === 'Dayo OS page' ? c.app : (APPS[c.app] ? APPS[c.app].name : c.app))}</td>
      <td>${esc(c.where)}</td>
      <td>${esc(c.message)}</td>
      <td>${APPS[c.app] ? `<button class="mon-btn" data-mon-restart="${esc(c.app)}">Restart app</button>` : ''}</td></tr>`).join('');
  return `<div class="mon-card mon-muted"><b>Crash monitoring.</b> Errors thrown while an app opens are caught, and that app shows a stopped message with a restart button. Other errors on the page are logged as page errors and can't always be linked to one app. The log lasts for this session. Nothing is sent anywhere.</div>
    ${MON.crashes.length ? `<div style="margin-bottom:8px"><button class="mon-btn" data-mon-act="clear-crashes">Clear log</button></div>
    <table class="mon-table"><thead><tr><th>Time</th><th>App</th><th>Where</th><th>Message</th><th></th></tr></thead><tbody>${rows}</tbody></table>`
      : '<div class="mon-muted">No crashes recorded in this session.</div>'}`;
}

function monStorageHTML() {
  const st = MON.storage;
  const c = navigator.connection;
  const srvKeys = MON.server;
  const backups = MON.backup ? MON.backup.backups : null;
  const backupBytes = backups ? backups.reduce((a, b) => a + (b.totalBytes || 0), 0) : null;
  return `
  <div class="mon-grid">
    <div class="mon-tile"><div class="mon-k">Browser storage for this site</div>
      <b>${st && st.quota ? monMB(st.usage || 0) : 'Unavailable'}</b>
      <small>${monBadge('m')} ${st && st.quota ? 'of ' + monMB(st.quota) + ' quota' : 'Not reported by this browser'}</small></div>
    <div class="mon-tile"><div class="mon-k">Account data on server</div>
      <b>${srvKeys ? monMB(srvKeys.totalBytes) : (DAYO.signedIn ? '…' : 'Guest mode')}</b>
      <small>${srvKeys ? monBadge('m') + ' of ' + monMB(srvKeys.quotaBytes) + ' · ' + srvKeys.keys.length + ' items' : 'Sign in to see server data'}</small></div>
    <div class="mon-tile"><div class="mon-k">Server backups (content size)</div>
      <b>${backupBytes != null ? monMB(backupBytes) : (DAYO.signedIn ? '…' : 'Guest mode')}</b>
      <small>${backups ? monBadge('m') + ' ' + backups.length + ' backups · uncompressed size' : 'Sign in to see backups'}</small></div>
    <div class="mon-tile"><div class="mon-k">Storage persistence</div>
      <b>${MON.persisted == null ? 'Unavailable' : MON.persisted ? 'Persistent' : 'Best effort'}</b>
      <small>${monBadge(MON.persisted == null ? 'u' : 'm')} browser decides when to clear</small></div>
  </div>
  <div class="mon-grid" style="margin-top:10px">
    <div class="mon-tile"><div class="mon-k">Connection type</div><b>${c && c.effectiveType ? esc(c.effectiveType) : 'Unavailable'}</b><small>${monBadge('e')} browser estimate</small></div>
    <div class="mon-tile"><div class="mon-k">Downlink</div><b>${c && c.downlink != null ? c.downlink + ' Mb/s' : 'Unavailable'}</b><small>${monBadge('e')} browser estimate</small></div>
    <div class="mon-tile"><div class="mon-k">Round-trip time</div><b>${c && c.rtt != null ? c.rtt + ' ms' : 'Unavailable'}</b><small>${monBadge('e')} browser estimate</small></div>
    <div class="mon-tile"><div class="mon-k">Received since monitor opened</div><b>${monMB(MON.netTotal)}</b><small>${monBadge('m')} from browser timing</small></div>
  </div>
  <div class="mon-card mon-muted" style="margin-top:12px"><b>Notes.</b> Browser storage and server figures are read on open and then every 60 seconds. Network figures come from the browser's timing data. Cached responses count as 0 bytes. The browser's storage quota is an estimate, and the browser may refuse writes before it is reached. Device disk space is ${monBadge('u')} to web pages.</div>`;
}

// Renders the active tab. Rebuilds the DOM only when the content changed, to keep the page light.
function monRenderTab(force) {
  if (!MON.main || !MON.main.isConnected) return;
  if (MON.tab === 'overview') {
    if (force || MON.sig !== 'overview') { MON.main.innerHTML = monOverviewHTML(); MON.sig = 'overview'; }
    monUpdateOverview();
    return;
  }
  const html = { processes: monProcessesHTML, background: monBackgroundHTML, crashes: monCrashesHTML, storage: monStorageHTML }[MON.tab]();
  if (force || html !== MON.sig) { MON.main.innerHTML = html; MON.sig = html; }
}

function monSetTabs(body) {
  body.querySelectorAll('.mon-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === MON.tab));
}

registerApp('monitor', {
  name: 'System Monitor', width: 940, height: 640, single: true,
  render(body, win) {
    body.innerHTML = `<div class="mon-tabs">${MON_TABS.map(([id, label]) => `<button class="mon-tab" data-tab="${id}">${label}</button>`).join('')}</div>
      <div class="mon-main" style="overflow:auto;max-height:calc(100% - 46px);padding-right:4px"></div>`;
    MON.main = body.querySelector('.mon-main');
    MON.tab = 'overview'; MON.sig = '';
    monSetTabs(body);
    body.addEventListener('click', async (ev) => {
      const tab = ev.target.closest('.mon-tab');
      if (tab) { MON.tab = tab.dataset.tab; MON.sig = ''; monSetTabs(body); monRenderTab(true); return; }
      const restartBtn = ev.target.closest('[data-mon-restart]');
      if (restartBtn) { const id = restartBtn.dataset.monRestart; if (APPS[id]) { WM.close(id === 'monitor' ? win.id : [...WM.wins.values()].find(w => w.appId === id)?.id); openApp(id); } return; }
      const btn = ev.target.closest('[data-mon-act]');
      if (!btn) return;
      const act = btn.dataset.monAct, wid = btn.dataset.win;
      const target = WM.wins.get(wid);
      if (act === 'clear-crashes') { MON.crashes = []; MON.sig = ''; monRenderTab(true); return; }
      if (!target) return;
      if (act === 'focus') { WM.focus(wid); return; }
      if (act === 'restart') {
        const v = await bkDialog({ title: 'Restart this app?', message: 'The window closes and opens again. Unsaved changes in it are lost.', confirmLabel: 'Restart', danger: true });
        if (!v) return;
        const appId = target.appId; WM.close(wid); openApp(appId); MON.sig = ''; monRenderTab(true); return;
      }
      if (act === 'force') {
        const v = await bkDialog({ title: 'Force close this window?', message: 'Unsaved changes in it are lost. The app itself stays installed.', confirmLabel: 'Force close', danger: true });
        if (!v) return;
        WM.close(wid); MON.sig = ''; monRenderTab(true);
      }
    });
    win.data.onClose = () => { if (MON.win === win) monStop(); };
    monStart(win);
    monRenderTab(true);
  },
});
