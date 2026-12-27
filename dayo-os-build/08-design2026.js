
/* ================================================================
   Dayo OS — 2026 design pass: refined surfaces, floating dock with
   macOS-style menu bar (switchable with the Windows-style taskbar),
   window open/close/minimize motion, Mission Control overview,
   extra wallpapers, custom wallpaper upload, reduced motion.
   ================================================================ */

const designStyle = document.createElement('style');
designStyle.textContent = `
/* ---- Surfaces ---- */
.window { box-shadow: 0 30px 70px -22px rgba(15,23,42,.38), 0 2px 10px rgba(15,23,42,.10); }
html[data-theme="dark"] .window { box-shadow: 0 30px 70px -18px rgba(0,0,0,.75), 0 0 0 1px rgba(255,255,255,.04); }
.window.closing { pointer-events:none; }

/* ---- Wallpapers ---- */
.wallpaper-aurora { background: radial-gradient(60% 55% at 15% 20%, #5eead4 0%, transparent 62%), radial-gradient(55% 60% at 85% 25%, #818cf8 0%, transparent 62%), radial-gradient(80% 70% at 50% 110%, #0b1020 0%, #020617 70%); }
.wallpaper-dune { background: linear-gradient(180deg, #fde9d2 0%, #f7bf96 42%, #c1694a 72%, #3a1f1b 100%); }
.wallpaper-graphite { background: linear-gradient(135deg, #30343d 0%, #14161b 58%, #1d2026 100%); }

/* ---- Floating dock (macOS-style) ---- */
#dock { position:fixed; left:50%; bottom:10px; transform:translateX(-50%); display:none; align-items:flex-end; gap:4px; padding:7px 10px 8px; border-radius:22px; background:var(--panel-bg); backdrop-filter:blur(28px) saturate(1.6); -webkit-backdrop-filter:blur(28px) saturate(1.6); border:1px solid var(--border); box-shadow:0 18px 44px -14px rgba(15,23,42,.35); z-index:5100; max-width:calc(100vw - 16px); }
body.nav-dock #dock { display:flex; }
body.nav-dock #taskbar { display:none; }
.dock-item { position:relative; width:52px; height:52px; border-radius:14px; display:flex; align-items:center; justify-content:center; flex:none; transition: transform .2s cubic-bezier(.2,.8,.2,1); transform-origin:50% 100%; }
.dock-item > svg { width:46px; height:46px; display:block; }
.dock-item:active { transform: translateY(-2px) scale(1.06); }
.dock-item:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
.dock-start { width:46px; height:46px; }
.dock-start > svg { width:40px; height:40px; }
.dock-dot { position:absolute; bottom:-7px; left:50%; width:4px; height:4px; border-radius:50%; background:var(--text-dim); transform:translateX(-50%) scale(0); transition: transform .2s cubic-bezier(.2,.8,.2,1); }
.dock-item.running .dock-dot { transform:translateX(-50%) scale(1); }
.dock-item.active .dock-dot { background:var(--accent); }
.dock-sep { width:1px; height:40px; background:var(--border); margin:0 4px 6px; flex:none; }
.dock-item::after { content: attr(data-tip); position:absolute; bottom:calc(100% + 12px); left:50%; transform:translate(-50%,4px); white-space:nowrap; padding:5px 9px; border-radius:8px; background:var(--panel-bg); border:1px solid var(--border); box-shadow:var(--shadow); font-size:12px; color:var(--text); opacity:0; pointer-events:none; transition: opacity .15s, transform .15s; }
.dock-item:hover::after, .dock-item:focus-visible::after { opacity:1; transform:translate(-50%,0); }

/* ---- Menu bar (macOS-style, shown with the dock) ---- */
#menubar { position:fixed; top:0; left:0; right:0; height:28px; display:none; align-items:center; justify-content:space-between; padding:0 8px; background:var(--taskbar-bg); backdrop-filter:blur(24px) saturate(1.6); -webkit-backdrop-filter:blur(24px) saturate(1.6); border-bottom:1px solid var(--border); z-index:5100; font-size:13px; user-select:none; }
body.nav-dock #menubar { display:flex; }
body.nav-dock #windows { top:28px; }
body.nav-dock .window.maximized { top:0 !important; height:calc(100% - var(--tb-h)) !important; }
.mb-left, .mb-right { display:flex; align-items:center; gap:2px; min-width:0; }
.mb-btn { height:22px; min-width:22px; padding:0 6px; border-radius:6px; display:flex; align-items:center; justify-content:center; gap:5px; color:var(--text); }
.mb-btn:hover { background:var(--hover); }
.mb-btn svg { width:15px; height:15px; }
.mb-logo > svg { width:16px; height:16px; }
.mb-app { font-weight:600; padding:0 8px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:380px; }
.mb-time { font-variant-numeric:tabular-nums; font-weight:500; }

/* ---- Mission Control ---- */
#mission { position:fixed; inset:0; z-index:9300; background:rgba(8,12,22,.5); backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px); display:none; flex-direction:column; align-items:center; padding:64px 40px 40px; gap:22px; overflow:auto; }
#mission.open { display:flex; animation: mcFade .2s ease; }
@keyframes mcFade { from { opacity:0; } to { opacity:1; } }
.mc-title { color:#fff; font-size:15px; font-weight:600; }
.mc-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(230px, 1fr)); gap:18px; width:100%; max-width:1100px; }
.mc-card { position:relative; border-radius:16px; background:var(--panel-bg); border:1px solid var(--border); padding:12px; cursor:pointer; box-shadow:var(--shadow); transition: transform .18s cubic-bezier(.2,.8,.2,1); }
.mc-card:hover, .mc-card:focus-visible { transform: translateY(-3px); outline:none; }
.mc-card.active { box-shadow: 0 0 0 2px var(--accent), var(--shadow); }
.mc-thumb { height:130px; border-radius:10px; background:var(--input-bg); display:flex; align-items:center; justify-content:center; }
.mc-thumb > svg { width:60px; height:60px; }
.mc-name { margin-top:9px; font-size:13px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; padding:0 2px; }
.mc-close { position:absolute; top:8px; right:8px; width:26px; height:26px; border-radius:50%; background:rgba(0,0,0,.5); color:#fff; display:flex; align-items:center; justify-content:center; opacity:0; transition:opacity .15s; }
.mc-card:hover .mc-close, .mc-card:focus-within .mc-close { opacity:1; }
.mc-close > svg { width:12px; height:12px; }

/* ---- Reduced motion ---- */
body.motion-reduced *, body.motion-reduced *::before, body.motion-reduced *::after { animation-duration:.01ms !important; animation-iteration-count:1 !important; transition-duration:.01ms !important; }
@media (prefers-reduced-motion: reduce) {
  body[data-motion="system"] *, body[data-motion="system"] *::before, body[data-motion="system"] *::after { animation-duration:.01ms !important; transition-duration:.01ms !important; }
}
`;
document.head.appendChild(designStyle);

// More wallpapers (appear in Settings → Wallpaper)
WALLPAPERS.push({ id:'aurora', name:'Aurora' }, { id:'dune', name:'Dune' }, { id:'graphite', name:'Graphite' });

// ---------- Motion + custom wallpaper ----------
let customWP = null;
function motionReduced() {
  if (settings.motion === 'reduced') return true;
  if (settings.motion === 'full') return false;
  return !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
}
try { const w = store.get('dayo_wallpaper'); if (w) customWP = JSON.parse(w); } catch (e) { /* damaged copy: use fallback */ }
IDB.get('custom_wp').then(v => { if (v && !customWP) { customWP = v; applySettings(); } }).catch(() => {});
document.addEventListener('click', e => {
  if (!e.target.closest || !e.target.closest('[data-wp-upload]')) return;
  const input = document.createElement('input');
  input.type = 'file'; input.accept = 'image/*';
  input.onchange = () => {
    const f = input.files[0]; if (!f) return;
    safeImageDataURL(f, 8 * 1024 * 1024).then(url => {
      customWP = url;
      IDB.set('custom_wp', customWP).catch(() => {});
      store.set('dayo_wallpaper', JSON.stringify(customWP));
      settings.wallpaper = 'custom';
      applySettings();
      notify('Settings', 'Wallpaper updated.', 'settings');
    }).catch(err => notify('Settings', err.message, 'settings'));
  };
  input.click();
});

// ---------- Navigation style: dock or taskbar ----------
if (!settings.navStyle) settings.navStyle = 'taskbar';
const _applyBase = applySettings;
applySettings = function () {
  const dock = (settings.look || 'wildos') === 'macos';
  // The dock sits at the bottom only, so taskbar position is held while docked.
  if (dock && settings.taskbarPos !== 'bottom') { settings.lastTaskbarPos = settings.taskbarPos; settings.taskbarPos = 'bottom'; }
  if (!dock && settings.lastTaskbarPos) { settings.taskbarPos = settings.lastTaskbarPos; delete settings.lastTaskbarPos; }
  _applyBase();
  document.body.classList.toggle('nav-dock', dock);
  document.body.classList.toggle('look-macos', dock);
  document.body.classList.toggle('look-wildos', !dock);
  if (dock) document.documentElement.style.setProperty('--tb-h', '84px');
  document.body.classList.toggle('motion-reduced', motionReduced());
  document.body.dataset.motion = settings.motion || 'system';
  const wp = $('#wallpaper');
  if (settings.wallpaper === 'custom' && customWP) {
    wp.className = '';
    wp.style.backgroundImage = `url("${customWP}")`;
    wp.style.backgroundSize = 'cover';
    wp.style.backgroundPosition = 'center';
  } else {
    wp.style.backgroundImage = '';
  }
  renderMenubar();
  renderDock();
};

// ---------- Dock + menu bar DOM ----------
const dockEl = document.createElement('nav');
dockEl.id = 'dock'; dockEl.setAttribute('aria-label', 'Dock');
document.body.appendChild(dockEl);

const menubarEl = document.createElement('div');
menubarEl.id = 'menubar';
menubarEl.innerHTML = `<div class="mb-left">
    <button class="mb-btn mb-logo" data-mb="start" aria-label="Start">${logoSvg()}</button>
    <span class="mb-app" data-mb-app>Desktop</span></div>
  <div class="mb-right">
    <button class="mb-btn" data-mb="qs" title="Control Center" aria-label="Control Center">${I.wifi}${I.volume}</button>
    <button class="mb-btn" data-mb="qs" title="Battery status" aria-label="Battery status">${I.battery}</button>
    <button class="mb-btn mb-time" data-mb="notif" data-mb-time aria-label="Notifications and calendar">--:--</button></div>`;
document.body.appendChild(menubarEl);
menubarEl.addEventListener('click', e => {
  const b = e.target.closest('[data-mb]'); if (!b) return;
  const k = b.dataset.mb;
  if (k === 'start') togglePanel('start-menu');
  else if (k === 'qs') togglePanel('quick-settings');
  else if (k === 'notif') togglePanel('notif-panel');
});

function renderDock() {
  if (!dockEl) return;
  const wins = [...WM.wins.values()];
  const activeWin = WM.active ? WM.wins.get(WM.active) : null;
  const activeApp = activeWin ? activeWin.appId : null;
  const runningIds = new Set(wins.map(w => w.appId));
  const pinned = PINNED.filter(id => APPS[id]);
  const extra = [...runningIds].filter(id => APPS[id] && !pinned.includes(id));
  const item = id => `<button class="dock-item ${runningIds.has(id) ? 'running' : ''} ${activeApp === id ? 'active' : ''}" data-app="${id}" data-tip="${esc(APPS[id].name)}" aria-label="${esc(APPS[id].name)}">${appIcon(id)}<span class="dock-dot"></span></button>`;
  dockEl.innerHTML = `<button class="dock-item dock-start" data-start data-tip="Start" aria-label="Start">${logoSvg()}</button>
    <span class="dock-sep"></span>${pinned.map(item).join('')}${extra.length ? '<span class="dock-sep"></span>' + extra.map(item).join('') : ''}`;
  scopeIds(dockEl, 'dk-');
}
// macOS-style magnification: icons near the pointer grow smoothly and rise above the dock.
const DOCK_MAG = { max: 1.7, range: 140 };
function dockMagnify(e) {
  if (!dockEl || (settings.look || 'wildos') !== 'macos') return;
  const vertical = innerWidth > 700 && (settings.dockPos === 'left' || settings.dockPos === 'right');
  for (const it of dockEl.querySelectorAll('.dock-item')) {
    const r = it.getBoundingClientRect();
    const d = vertical ? Math.abs(e.clientY - (r.top + r.height / 2)) : Math.abs(e.clientX - (r.left + r.width / 2));
    const t = Math.max(0, 1 - d / DOCK_MAG.range);
    const s = 1 + (DOCK_MAG.max - 1) * (t * t * (3 - 2 * t));
    it.style.transform = s > 1.001 ? `translateY(${-(s - 1) * 14}px) scale(${s.toFixed(3)})` : '';
  }
}
function dockReset() { if (dockEl) dockEl.querySelectorAll('.dock-item').forEach(it => { it.style.transform = ''; }); }
dockEl.addEventListener('pointermove', dockMagnify);
dockEl.addEventListener('pointerleave', dockReset);

function pulse(el) {
  if (motionReduced() || !el.animate) return;
  el.animate([{ transform:'scale(1)' }, { transform:'scale(.92)' }, { transform:'scale(1)' }], { duration:300, easing:'ease-out' });
}
dockEl.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-start')) { togglePanel('start-menu'); return; }
  const id = b.dataset.app; if (!id) return;
  pulse(b);
  const wins = [...WM.wins.values()].filter(w => w.appId === id);
  if (!wins.length) { openApp(id); return; }
  const focused = wins.find(w => w.id === WM.active && !w.minimized);
  if (focused) WM.minimize(focused.id);
  else WM.focus((wins.find(w => !w.minimized) || wins[wins.length - 1]).id);
});
dockEl.addEventListener('contextmenu', e => {
  const b = e.target.closest('[data-app]'); if (!b) return;
  e.preventDefault();
  const id = b.dataset.app;
  const wins = [...WM.wins.values()].filter(w => w.appId === id);
  const items = [
    { label:'Open', icon:I.play, action:() => openApp(id) },
    { label: PINNED.includes(id) ? 'Remove from Dock' : 'Keep in Dock', icon:I.pin, action:() => togglePin(id) },
  ];
  if (wins.length) items.push({ sep:true }, { label:'Close windows', icon:I.x, danger:true, action:() => wins.forEach(w => WM.close(w.id)) });
  showContextMenu(e.clientX, e.clientY, items);
});
function renderMenubar() {
  const w = WM.active ? WM.wins.get(WM.active) : null;
  const appEl = menubarEl.querySelector('[data-mb-app]');
  if (appEl) appEl.textContent = w ? w.title : 'Desktop';
  const tEl = menubarEl.querySelector('[data-mb-time]');
  if (tEl) tEl.textContent = fmtTime(new Date());
}
setInterval(() => { if (document.body.classList.contains('nav-dock')) renderMenubar(); }, 1000);

// ---------- Window motion (never blocks input) ----------
const _wmClose = WM.close;
WM.close = function (id) {
  const w = this.wins.get(id);
  if (!w || w.closing) return;
  if (motionReduced() || !w.el.animate) return _wmClose.call(this, id);
  w.closing = true;
  w.el.classList.add('closing');
  const a = w.el.animate([{ opacity:1, transform:'scale(1)' }, { opacity:0, transform:'scale(.96) translateY(6px)' }], { duration:150, easing:'ease-in', fill:'forwards' });
  a.onfinish = () => _wmClose.call(WM, id);
};
const _wmMin = WM.minimize;
WM.minimize = function (id) {
  const w = this.wins.get(id);
  if (!w || w.minimized || w.minimizing) return;
  if (motionReduced() || !w.el.animate) return _wmMin.call(this, id);
  w.minimizing = true;
  const a = w.el.animate([{ opacity:1, transform:'scale(1)' }, { opacity:0, transform:'scale(.9) translateY(40px)' }], { duration:200, easing:'cubic-bezier(.4,0,.2,1)' });
  a.onfinish = () => { w.minimizing = false; _wmMin.call(WM, id); };
};
const _wmRender = WM.renderTaskbar;
// Each container gets its own SVG id prefix. Hidden copies (taskbar in the macOS look, dock in the Wild OS look)
// otherwise steal the gradient lookups of the visible copy, and the icons lose their colour.
function scopeIds(root, prefix) {
  // Edits attributes in place, so click handlers attached to the buttons are kept.
  if (!root) return;
  const els = [...root.querySelectorAll('[id]')];
  if (!els.length) return;
  const ids = els.map(e => e.id);
  els.forEach(e => { e.id = prefix + e.id; });
  root.querySelectorAll('*').forEach(el => {
    for (const attr of [...el.attributes]) {
      if (!attr.value.includes('url(#')) continue;
      let v = attr.value;
      for (const id of ids) v = v.split(`url(#${id})`).join(`url(#${prefix}${id})`);
      if (v !== attr.value) el.setAttribute(attr.name, v);
    }
  });
}
WM.renderTaskbar = function () {
  _wmRender.call(this);
  scopeIds($('#taskbar-apps'), 'tb-');
  renderDock();
  renderMenubar();
};

// ---------- Mission Control ----------
const missionEl = document.createElement('div');
missionEl.id = 'mission';
missionEl.setAttribute('role', 'dialog');
missionEl.setAttribute('aria-label', 'Mission Control');
document.body.appendChild(missionEl);
function renderMission() {
  const wins = [...WM.wins.values()];
  missionEl.innerHTML = `<div class="mc-title">${wins.length ? 'Open windows' : 'No open windows'}</div>
    <div class="mc-grid">${wins.map(w => `<div class="mc-card ${w.id === WM.active ? 'active' : ''}" data-w="${w.id}" tabindex="0">
      <button class="mc-close" data-close="${w.id}" aria-label="Close ${esc(w.title)}">${I.x}</button>
      <div class="mc-thumb">${appIcon(w.appId)}</div>
      <div class="mc-name">${esc(w.title)}${w.minimized ? ' · minimized' : ''}</div></div>`).join('')}</div>`;
  missionEl.querySelectorAll('.mc-card').forEach(card => {
    card.onclick = e => { if (e.target.closest('[data-close]')) return; WM.focus(card.dataset.w); closeMission(); };
    card.onkeydown = e => { if (e.key === 'Enter') card.click(); };
  });
  missionEl.querySelectorAll('[data-close]').forEach(b => b.onclick = e => {
    e.stopPropagation();
    WM.close(b.dataset.close);
    setTimeout(() => { if (WM.wins.size) renderMission(); else closeMission(); }, 170);
  });
}
function openMission() { renderMission(); missionEl.classList.add('open'); }
function closeMission() { missionEl.classList.remove('open'); }
missionEl.addEventListener('click', e => { if (e.target === missionEl) closeMission(); });
document.addEventListener('keydown', e => {
  if ($('#desktop').classList.contains('hidden')) return;
  if (e.key === 'F3' || (e.ctrlKey && e.key === 'ArrowUp')) {
    e.preventDefault();
    if (missionEl.classList.contains('open')) closeMission(); else openMission();
    return;
  }
  if (e.key === 'Escape' && missionEl.classList.contains('open')) closeMission();
});
