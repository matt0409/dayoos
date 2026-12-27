
/* ================================================================
   Dayo OS — Launchpad with folders, Widgets, grouped notifications,
   desktop icon pictures, dock auto-hide and zoom, Mission Control
   previews, Control Center tiles, responsive shell.
   ================================================================ */

const expStyle = document.createElement('style');
expStyle.textContent = `
/* ---- Launchpad ---- */
#launchpad { position:fixed; inset:0; z-index:9500; display:flex; flex-direction:column; align-items:center; padding:56px 24px 28px; overflow:auto;
  background:rgba(8,12,24,.56); backdrop-filter:blur(26px) saturate(1.2); -webkit-backdrop-filter:blur(26px) saturate(1.2);
  opacity:0; pointer-events:none; transition:opacity .2s ease; }
#launchpad.open { opacity:1; pointer-events:auto; }
.lp-search { width:min(420px,90vw); padding:10px 18px; border-radius:999px; border:1px solid rgba(255,255,255,.2); background:rgba(255,255,255,.14); color:#fff; font-size:15px; outline:none; text-align:center; }
.lp-search::placeholder { color:rgba(255,255,255,.72); }
.lp-search:focus-visible { box-shadow:0 0 0 3px rgba(255,255,255,.35); }
.lp-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(112px,1fr)); gap:14px 10px; width:min(920px,100%); margin-top:36px; }
.lp-item { display:flex; flex-direction:column; align-items:center; gap:8px; padding:10px 4px; border-radius:18px; color:#fff; background:none; border:0; cursor:pointer; font:inherit; min-width:0; }
.lp-item:hover, .lp-item:focus-visible { background:rgba(255,255,255,.12); }
.lp-item.drop { background:rgba(255,255,255,.22); outline:2px dashed rgba(255,255,255,.65); }
.lp-ic svg { width:64px; height:64px; display:block; }
.lp-name { font-size:13px; text-shadow:0 1px 4px rgba(0,0,0,.45); max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.lp-folder-box { width:64px; height:64px; border-radius:16px; background:rgba(255,255,255,.22); display:grid; grid-template-columns:repeat(3,1fr); gap:3px; padding:6px; box-sizing:border-box; }
.lp-folder-box span { display:block; }
.lp-folder-box svg { width:100%; height:100%; display:block; }
.lp-hint { margin-top:auto; padding-top:24px; color:rgba(255,255,255,.7); font-size:12px; cursor:default; }
.lp-pop { position:fixed; inset:0; z-index:9600; display:flex; align-items:center; justify-content:center; background:rgba(0,0,0,.28); }
.lp-pop-box { background:rgba(30,36,52,.93); color:#fff; border-radius:20px; padding:18px; width:min(420px,92vw); box-shadow:0 20px 60px rgba(0,0,0,.4); box-sizing:border-box; }
.lp-folder-name { width:100%; background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.2); border-radius:10px; color:#fff; padding:8px 10px; font-size:15px; text-align:center; box-sizing:border-box; }
.lp-pop-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin:14px 0; }
.lp-pop-app { position:relative; border-radius:14px; background:rgba(255,255,255,.08); }
.lp-pop-open { display:flex; flex-direction:column; align-items:center; gap:6px; width:100%; padding:8px 4px; background:none; border:0; color:#fff; cursor:pointer; font:inherit; border-radius:14px; }
.lp-pop-open:hover { background:rgba(255,255,255,.1); }
.lp-pop-open .lp-ic svg { width:44px; height:44px; }
.lp-pop-remove { position:absolute; top:3px; right:3px; width:22px; height:22px; border-radius:50%; background:rgba(0,0,0,.55); color:#fff; border:0; cursor:pointer; display:flex; align-items:center; justify-content:center; }
.lp-pop-remove svg { width:12px; height:12px; }
.lp-pop-foot { display:flex; justify-content:space-between; align-items:center; font-size:13px; color:rgba(255,255,255,.78); }
.lp-pop-foot button { color:#fca5a5; background:none; border:0; cursor:pointer; font:inherit; padding:6px 8px; border-radius:8px; }
.lp-pop-foot button:hover { background:rgba(255,255,255,.08); }

/* ---- Widgets ---- */
#widgets { position:fixed; top:12px; right:12px; bottom:calc(var(--tb-h,48px) + 12px); width:320px; z-index:8800; display:flex; flex-direction:column; gap:10px; overflow:auto; padding:2px; animation:wgIn .24s cubic-bezier(.2,.8,.2,1); }
body.look-macos #widgets { top:40px; }
#widgets.hidden { display:none; }
@keyframes wgIn { from { opacity:0; transform:translateX(16px); } to { opacity:1; transform:none; } }
.wg-card { background:var(--panel-bg, #fff); border:1px solid var(--border, rgba(0,0,0,.1)); border-radius:16px; padding:14px; box-shadow:var(--shadow, 0 10px 30px rgba(0,0,0,.2)); color:var(--text, #111); }
.wg-time { font-size:44px; font-weight:300; letter-spacing:-.02em; line-height:1.05; }
.wg-date { font-size:13px; color:var(--text-dim, #666); margin-top:4px; }
.wg-title { font-size:12px; font-weight:600; color:var(--text-dim, #666); margin-bottom:8px; }
.wg-row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.wg-big { font-size:20px; font-weight:600; }
.wg-sub { font-size:12px; color:var(--text-dim, #666); margin-top:2px; }
.wg-cal { display:grid; grid-template-columns:repeat(7,1fr); gap:2px; text-align:center; font-size:12px; }
.wg-cal > span { padding:5px 0; border-radius:8px; }
.wg-cal > span.dow { color:var(--text-dim, #666); font-size:11px; }
.wg-cal > span.today { background:var(--accent); color:#fff; font-weight:700; }
.wg-links { display:grid; grid-template-columns:repeat(2,1fr); gap:6px; }
.wg-links button { padding:9px 10px; border-radius:10px; background:var(--input-bg, rgba(0,0,0,.05)); text-align:left; font-size:13px; }
.wg-links button:hover { background:var(--hover, rgba(0,0,0,.08)); }

/* ---- Grouped notifications ---- */
.ng { border-bottom:1px solid var(--border, rgba(0,0,0,.08)); padding:6px 0 8px; }
.ng-head { display:flex; align-items:center; justify-content:space-between; gap:8px; padding:0 4px; }
.ng-title { display:flex; align-items:center; gap:8px; font-weight:600; font-size:13px; padding:4px; border-radius:8px; }
.ng-title svg { width:20px; height:20px; }
.ng-title:hover { background:var(--hover, rgba(0,0,0,.06)); }
.ng-count { min-width:20px; padding:1px 7px; border-radius:999px; background:var(--accent); color:#fff; font-size:11px; text-align:center; }
.ng-clear, .ng-more { font-size:12px; color:var(--accent); padding:4px 8px; border-radius:8px; }
.ng-more { display:block; margin:2px 0 0 36px; }
.ng-clear:hover, .ng-more:hover { background:var(--hover, rgba(0,0,0,.06)); }
.ng-item { padding-left:36px !important; }

/* ---- Mission Control previews ---- */
.mc-thumb { position:relative; overflow:hidden; width:220px; height:138px; border-radius:12px; background:var(--input-bg, rgba(0,0,0,.06)); border:1px solid var(--border, rgba(0,0,0,.1)); margin:0 auto; }
.mc-thumb > svg, .mc-thumb > img { position:absolute; left:50%; top:50%; transform:translate(-50%,-50%); width:48px; height:48px; }
.mc-stage { position:absolute; inset:0; pointer-events:none; overflow:hidden; }
.mc-clone { position:absolute !important; pointer-events:none !important; transition:none !important; animation:none !important; box-shadow:0 4px 14px rgba(0,0,0,.2) !important; }

/* ---- Dock and taskbar auto-hide, dock zoom ---- */
body.dock-auto #dock, body.dock-auto #taskbar { translate:0 calc(100% + 18px); transition:translate .26s cubic-bezier(.2,.8,.2,1); }
body.dock-auto[data-taskbar-pos="top"] #taskbar { translate:0 calc(-100% - 18px); }
body.dock-auto #dock.reveal, body.dock-auto #taskbar.reveal { translate:0 0; }
body.dock-mag .dock-item { transform-origin:50% 100%; transition:transform .12s ease-out; }

/* ---- Focus and polish ---- */
button:focus-visible, [tabindex]:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
#start-menu { backdrop-filter:blur(24px) saturate(1.3); -webkit-backdrop-filter:blur(24px) saturate(1.3); }

/* ---- Responsive shell ---- */
@media (max-width: 900px) {
  #start-menu { width:min(520px, calc(100vw - 16px)); }
  #widgets { width:min(320px, calc(100vw - 24px)); }
  .lp-grid { grid-template-columns:repeat(auto-fill,minmax(96px,1fr)); }
}
@media (max-width: 700px) {
  .window { left:0 !important; top:0 !important; width:100vw !important; max-width:100vw !important; height:calc(100vh - var(--tb-h,48px)) !important; border-radius:0 !important; }
  body[data-taskbar-pos="top"] .window { top:var(--tb-h,48px) !important; height:calc(100vh - var(--tb-h,48px)) !important; }
  .window .rh { display:none !important; }
  body.dock-pos-left #dock, body.dock-pos-right #dock { top:auto; bottom:calc(var(--tb-h,48px) + 8px); transform:translateX(-50%); left:50%; right:auto; flex-direction:row; max-height:none; overflow-x:auto; overflow-y:hidden; }
  #dock { max-width:calc(100vw - 16px); overflow-x:auto; overflow-y:hidden; padding:5px 7px 6px; border-radius:18px; }
  .dock-item { width:44px; height:44px; }
  .dock-item > svg { width:38px; height:38px; }
  #menubar .mb-app { display:none; }
  #start-menu { left:8px !important; right:8px !important; width:auto !important; }
  #widgets { left:8px; right:8px; width:auto; top:8px; }
  .lp-grid { grid-template-columns:repeat(4,1fr); gap:10px 4px; }
  .lp-ic svg { width:52px; height:52px; }
  .lp-folder-box { width:52px; height:52px; }
  .lp-pop-grid { grid-template-columns:repeat(2,1fr); }
  .wg-row { grid-template-columns:1fr 1fr; }
}
@media (max-width: 420px) {
  .lp-grid { grid-template-columns:repeat(3,1fr); }
  .wg-time { font-size:36px; }
}
`;
document.head.appendChild(expStyle);

// ---------- Settings sync (dock auto-hide and zoom) ----------
function expSync() {
  document.body.classList.toggle('dock-auto', settings.dockAuto === 'on');
  document.body.classList.toggle('dock-mag', settings.dockMag === 'on');
  document.body.classList.toggle('dock-pos-bottom', !settings.dockPos || settings.dockPos === 'bottom');
  document.body.classList.toggle('dock-pos-left', settings.dockPos === 'left');
  document.body.classList.toggle('dock-pos-right', settings.dockPos === 'right');
  document.body.classList.toggle('dock-size-compact', settings.dockSize === 'compact');
  document.body.classList.toggle('dock-size-large', settings.dockSize === 'large');
  document.body.classList.toggle('dock-size-standard', !settings.dockSize || settings.dockSize === 'standard');
  document.body.classList.toggle('dock-align-left', settings.dockAlign === 'left');
  document.body.classList.toggle('dock-align-right', settings.dockAlign === 'right');
  document.body.classList.toggle('dock-align-center', !settings.dockAlign || settings.dockAlign === 'center');
  document.body.classList.toggle('dock-spacing-compact', settings.dockSpacing === 'compact');
  document.body.classList.toggle('dock-spacing-airy', settings.dockSpacing === 'airy');
  document.body.classList.toggle('dock-material-solid', settings.dockMaterial === 'solid');
  document.body.classList.toggle('dock-material-minimal', settings.dockMaterial === 'minimal');
}
const _applyExp = applySettings;
applySettings = function () { _applyExp(); expSync(); };

let revealTimer = null;
function setBarsReveal(v) {
  dockEl.classList.toggle('reveal', v);
  $('#taskbar').classList.toggle('reveal', v);
}
document.addEventListener('pointermove', e => {
  if (!document.body.classList.contains('dock-auto')) return;
  const hovering = dockEl.matches(':hover') || $('#taskbar').matches(':hover');
  if (e.clientY > innerHeight - 6 || hovering) {
    clearTimeout(revealTimer); setBarsReveal(true);
  } else if (!revealTimer) {
    revealTimer = setTimeout(() => { revealTimer = null; setBarsReveal(false); }, 600);
  }
});
dockEl.addEventListener('pointermove', e => {
  if (!document.body.classList.contains('dock-mag') || motionReduced()) return;
  const vertical = innerWidth > 700 && (document.body.classList.contains('dock-pos-left') || document.body.classList.contains('dock-pos-right'));
  dockEl.querySelectorAll('.dock-item').forEach(it => {
    const r = it.getBoundingClientRect();
    const d = vertical ? Math.abs(e.clientY - (r.top + r.height / 2)) : Math.abs(e.clientX - (r.left + r.width / 2));
    it.style.transform = `scale(${(1 + 0.42 * Math.max(0, 1 - d / 110)).toFixed(3)})`;
  });
});
dockEl.addEventListener('pointerleave', () => dockEl.querySelectorAll('.dock-item').forEach(it => { it.style.transform = ''; }));

// ---------- Launchpad ----------
let lpFolders = loadJSON('dayo_lp_folders', []);
const saveLp = () => saveJSON('dayo_lp_folders', lpFolders);
let lpFolderOpen = null, lpDrag = null;
const lpEl = document.createElement('div');
lpEl.id = 'launchpad';
lpEl.setAttribute('role', 'dialog');
lpEl.setAttribute('aria-label', 'Launchpad');
document.body.appendChild(lpEl);

function lpRemoveFromFolders(id) {
  lpFolders.forEach(f => { f.apps = f.apps.filter(a => a !== id); });
  lpFolders = lpFolders.filter(f => f.apps.length > 0);
  saveLp();
}
function lpLaunch(id) { closeLaunchpad(); openApp(id); }
function lpGrid() {
  const grid = lpEl.querySelector('.lp-grid');
  if (!grid) return;
  const search = lpEl.querySelector('.lp-search');
  const q = search ? search.value.trim().toLowerCase() : '';
  const name = id => (APPS[id] ? APPS[id].name : id);
  const match = id => !q || name(id).toLowerCase().includes(q);
  const inFolder = new Set(lpFolders.flatMap(f => f.apps));
  const folders = lpFolders.filter(f => !q || f.apps.some(match) || f.name.toLowerCase().includes(q));
  const apps = Object.keys(APPS).filter(id => !inFolder.has(id) && match(id));
  grid.innerHTML =
    folders.map(f => `<button class="lp-item" data-folder="${esc(f.id)}" aria-label="Folder ${esc(f.name)}">
        <span class="lp-folder-box">${f.apps.slice(0, 9).map(a => `<span>${appIcon(a)}</span>`).join('')}</span>
        <span class="lp-name">${esc(f.name)}</span></button>`).join('') +
    apps.map(id => `<button class="lp-item" data-app="${esc(id)}" draggable="true" aria-label="${esc(name(id))}">
        <span class="lp-ic">${appIcon(id)}</span><span class="lp-name">${esc(name(id))}</span></button>`).join('') ||
    `<div class="lp-name" style="color:#fff;grid-column:1/-1;text-align:center;padding:24px">No apps match "${esc(q)}"</div>`;
}
function renderFolderPop() {
  const f = lpFolders.find(x => x.id === lpFolderOpen);
  if (!f) { closeFolderPop(); return; }
  let p = lpEl.querySelector('.lp-pop');
  if (!p) { p = document.createElement('div'); p.className = 'lp-pop'; lpEl.appendChild(p); }
  p.innerHTML = `<div class="lp-pop-box" role="dialog" aria-label="Folder">
    <input class="lp-folder-name" value="${esc(f.name)}" aria-label="Folder name" maxlength="24">
    <div class="lp-pop-grid">${f.apps.map(id => `<div class="lp-pop-app">
      <button class="lp-pop-open" data-app="${esc(id)}" aria-label="Open ${esc(APPS[id] ? APPS[id].name : id)}"><span class="lp-ic">${appIcon(id)}</span><span class="lp-name">${esc(APPS[id] ? APPS[id].name : id)}</span></button>
      <button class="lp-pop-remove" data-remove="${esc(id)}" aria-label="Remove from folder">${I.x}</button></div>`).join('')}</div>
    <div class="lp-pop-foot"><span>${f.apps.length} app${f.apps.length === 1 ? '' : 's'}</span><button data-del-folder>Delete folder</button></div></div>`;
}
function closeFolderPop() {
  lpFolderOpen = null;
  const p = lpEl.querySelector('.lp-pop'); if (p) p.remove();
  lpGrid();
}
function openLaunchpad() {
  closePanels();
  lpFolderOpen = null;
  lpEl.innerHTML = `<input class="lp-search" type="search" placeholder="Search apps" aria-label="Search apps" autocomplete="off">
    <div class="lp-grid"></div>
    <div class="lp-hint">Drag an app onto another to make a folder · F4 or Esc closes</div>`;
  lpEl.querySelector('.lp-search').addEventListener('input', lpGrid);
  lpGrid();
  lpEl.classList.add('open');
  setTimeout(() => { const s = lpEl.querySelector('.lp-search'); if (s) s.focus(); }, 60);
}
function closeLaunchpad() {
  lpEl.classList.remove('open');
  lpFolderOpen = null;
}
lpEl.addEventListener('click', e => {
  const app = e.target.closest('[data-app]');
  if (app) { lpLaunch(app.dataset.app); return; }
  const rm = e.target.closest('[data-remove]');
  if (rm) { lpRemoveFromFolders(rm.dataset.remove); if (lpFolders.some(f => f.id === lpFolderOpen)) renderFolderPop(); else closeFolderPop(); lpGrid(); return; }
  if (e.target.closest('[data-del-folder]')) { lpFolders = lpFolders.filter(f => f.id !== lpFolderOpen); saveLp(); closeFolderPop(); return; }
  const fd = e.target.closest('[data-folder]');
  if (fd) { lpFolderOpen = fd.dataset.folder; renderFolderPop(); return; }
  if (e.target.classList.contains('lp-pop')) { closeFolderPop(); return; }
  if (e.target === lpEl || e.target.classList.contains('lp-hint')) closeLaunchpad();
});
lpEl.addEventListener('change', e => {
  if (!e.target.classList.contains('lp-folder-name')) return;
  const f = lpFolders.find(x => x.id === lpFolderOpen);
  if (f) { f.name = e.target.value.trim().slice(0, 24) || 'Folder'; saveLp(); lpGrid(); }
});
lpEl.addEventListener('dragstart', e => {
  const t = e.target.closest('[data-app]');
  if (!t || t.closest('.lp-pop')) return;
  lpDrag = t.dataset.app;
  e.dataTransfer.setData('text/plain', lpDrag);
  e.dataTransfer.effectAllowed = 'move';
});
lpEl.addEventListener('dragend', () => { lpDrag = null; lpEl.querySelectorAll('.drop').forEach(x => x.classList.remove('drop')); });
lpEl.addEventListener('dragover', e => {
  const t = e.target.closest('[data-app],[data-folder]');
  if (!t || !lpDrag || t.dataset.app === lpDrag) return;
  e.preventDefault(); t.classList.add('drop');
});
lpEl.addEventListener('dragleave', e => {
  const t = e.target.closest && e.target.closest('.drop');
  if (t && !t.contains(e.relatedTarget)) t.classList.remove('drop');
});
lpEl.addEventListener('drop', e => {
  const t = e.target.closest('[data-app],[data-folder]');
  if (!t || !lpDrag) return;
  e.preventDefault(); t.classList.remove('drop');
  const d = lpDrag; lpDrag = null;
  if (t.dataset.folder) {
    const f = lpFolders.find(x => x.id === t.dataset.folder);
    if (!f || f.apps.includes(d)) return;
    lpRemoveFromFolders(d);
    f.apps.push(d);
  } else {
    const target = t.dataset.app;
    if (target === d) return;
    lpRemoveFromFolders(d); lpRemoveFromFolders(target);
    lpFolders.push({ id: uid(), name: 'Folder', apps: [target, d] });
  }
  saveLp(); lpGrid();
});

// ---------- Widgets ----------
const widgetsEl = document.createElement('aside');
widgetsEl.id = 'widgets';
widgetsEl.className = 'hidden';
widgetsEl.setAttribute('aria-label', 'Widgets');
document.body.appendChild(widgetsEl);
let wgTimer = null;
const WG_LINKS = [['notes','Notes'],['calendar','Calendar'],['files','Files'],['music','Music'],['calculator','Calculator'],['settings','Settings']];
function renderWidgets() {
  const now = new Date();
  const first = new Date(now.getFullYear(), now.getMonth(), 1).getDay();
  const days = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const dows = ['Su','Mo','Tu','We','Th','Fr','Sa'].map(d => `<span class="dow">${d}</span>`).join('');
  let cells = '';
  for (let i = 0; i < first; i++) cells += '<span></span>';
  for (let d = 1; d <= days; d++) cells += `<span class="${d === now.getDate() ? 'today' : ''}">${d}</span>`;
  const used = fmtSize(fsSize(FS));
  widgetsEl.innerHTML = `
    <div class="wg-card"><div class="wg-time">${esc(fmtTime(now))}</div><div class="wg-date">${esc(fmtDateLong(now))}</div></div>
    <div class="wg-card"><div class="wg-title">${esc(now.toLocaleDateString(undefined, { month:'long', year:'numeric' }))}</div>
      <div class="wg-cal">${dows}${cells}</div></div>
    <div class="wg-row">
      <div class="wg-card"><div class="wg-title">Storage</div><div class="wg-big">${esc(used)}</div><div class="wg-sub">Files on Dayo Drive</div></div>
      <div class="wg-card"><div class="wg-title">Notifications</div><div class="wg-big">${notifications.length}</div><div class="wg-sub">${notifications.length ? 'Waiting for you' : 'All clear'}</div></div>
    </div>
    <div class="wg-card"><div class="wg-title">Quick open</div><div class="wg-links">
      ${WG_LINKS.filter(([id]) => APPS[id]).map(([id, n]) => `<button data-open="${id}">${esc(n)}</button>`).join('')}</div></div>`;
  widgetsEl.querySelectorAll('[data-open]').forEach(b => b.onclick = () => { openApp(b.dataset.open); });
}
function toggleWidgets(force) {
  const show = force == null ? widgetsEl.classList.contains('hidden') : force;
  widgetsEl.classList.toggle('hidden', !show);
  clearInterval(wgTimer);
  if (show) { closePanels(); renderWidgets(); wgTimer = setInterval(renderWidgets, 15000); }
}

// ---------- Grouped notifications ----------
const expandedNotif = new Set();
renderNotifs = function () {
  saveNotifications();
  syncNotifDnd();
  const list = $('#notif-list');
  if (!notifications.length) { list.innerHTML = '<div class="notif-empty">No notifications</div>'; return; }
  const groups = new Map();
  notifications.forEach(n => { const k = n.appId || 'system'; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(n); });
  list.innerHTML = [...groups.entries()].map(([id, items]) => {
    const name = APPS[id] ? APPS[id].name : 'System';
    const open = expandedNotif.has(id);
    const shown = open ? items : items.slice(0, 2);
    return `<section class="ng" data-group="${esc(id)}">
      <header class="ng-head">
        <button class="ng-title" data-open-app="${esc(id)}" aria-label="Open ${esc(name)}">${appIcon(id)}<span>${esc(name)}</span><span class="ng-count">${items.length}</span></button>
        <button class="ng-clear" data-clear-group="${esc(id)}">Clear</button></header>
      ${shown.map(n => `<div class="notif-item ng-item ${n.read ? 'read' : 'unread'}" data-nid="${esc(n.id)}" title="Click to mark as read"><div><div class="n-title">${esc(n.title)}</div><div class="n-body">${esc(n.body)}</div>
        <div class="n-time">${new Date(n.time).toLocaleTimeString([], { hour:'numeric', minute:'2-digit' })}</div></div></div>`).join('')}
      ${items.length > 2 ? `<button class="ng-more" data-more="${esc(id)}">${open ? 'Show less' : 'Show ' + (items.length - 2) + ' more'}</button>` : ''}
    </section>`;
  }).join('');
  list.querySelectorAll('[data-open-app]').forEach(b => b.onclick = () => { closePanels(); openApp(b.dataset.openApp); });
  list.querySelectorAll('[data-clear-group]').forEach(b => b.onclick = () => {
    const id = b.dataset.clearGroup;
    notifications = notifications.filter(n => (n.appId || 'system') !== id);
    renderNotifs();
  });
  list.querySelectorAll('.ng-item').forEach(el => el.onclick = () => {
    const n = notifications.find(x => x.id === el.dataset.nid);
    if (n && !n.read) { n.read = true; saveNotifications(); renderNotifs(); }
  });
  list.querySelectorAll('[data-more]').forEach(b => b.onclick = () => {
    const id = b.dataset.more;
    expandedNotif.has(id) ? expandedNotif.delete(id) : expandedNotif.add(id);
    renderNotifs();
  });
};

// ---------- Desktop icon pictures ----------
function pickIconPicture(def) {
  const inp = document.createElement('input');
  inp.type = 'file'; inp.accept = 'image/png,image/jpeg,image/gif,image/webp';
  inp.onchange = () => {
    const f = inp.files && inp.files[0];
    if (!f) return;
    safeImageDataURL(f, 5 * 1048576).then(url => {
      const small = document.createElement('canvas'); // square 96 px icon
      const img = new Image();
      img.onload = () => {
        small.width = small.height = 96;
        const g = small.getContext('2d');
        const sc = Math.max(96 / img.width, 96 / img.height);
        const w = img.width * sc, h = img.height * sc;
        g.drawImage(img, (96 - w) / 2, (96 - h) / 2, w, h);
        const m = loadJSON('dayo_iconimg', {});
        m[def.id] = small.toDataURL('image/png');
        try { saveJSON('dayo_iconimg', m); } catch (e) { notify('Desktop', 'Storage is full. Remove some data first.', 'settings'); return; }
        renderDesktopIcons();
        notify('Desktop', `Picture changed for ${def.label}.`, 'settings');
      };
      img.src = url;
    }).catch(err => notify('Desktop', err.message, 'settings'));
  };
  inp.click();
}
const _rdi = renderDesktopIcons;
renderDesktopIcons = function () {
  _rdi();
  const m = loadJSON('dayo_iconimg', {});
  $$('.dicon').forEach(el => {
    const u = m[el.dataset.id];
    if (u) el.querySelector('.dicon-ic').innerHTML = `<img class="dicon-img" alt="" src="${u}" style="width:48px;height:48px;border-radius:12px;object-fit:cover">`;
  });
};
renderDesktopIcons();

// ---------- Mission Control with window previews ----------
function mcPreview(w) {
  const TW = 220, TH = 138;
  const r = w.el.getBoundingClientRect();
  const W = r.width || parseFloat(w.el.style.width) || 800;
  const H = r.height || parseFloat(w.el.style.height) || 520;
  const stage = document.createElement('div');
  stage.className = 'mc-stage';
  const clone = w.el.cloneNode(true);
  clone.removeAttribute('data-id');
  clone.querySelectorAll('[id]').forEach(n => n.removeAttribute('id'));
  clone.classList.remove('off-desk', 'minimized', 'maximized', 'hidden');
  clone.classList.add('mc-clone');
  clone.style.cssText = `left:0;top:0;width:${W}px;height:${H}px;z-index:1;transform:scale(${Math.min(TW / W, TH / H).toFixed(4)});transform-origin:0 0;`;
  stage.appendChild(clone);
  return stage;
}
renderMission = function () {
  const wins = [...WM.wins.values()].filter(w => !w.closing);
  const byDesk = new Map();
  wins.forEach(w => {
    const d = typeof deskOf === 'function' ? deskOf(w) : 0;
    if (!byDesk.has(d)) byDesk.set(d, []);
    byDesk.get(d).push(w);
  });
  const cardHtml = w => `<div class="mc-card ${w.id === WM.active ? 'active' : ''}" data-w="${w.id}" tabindex="0" aria-label="${esc(w.title)}${w.minimized ? ', minimized' : ''}">
      <button class="mc-close" data-close="${w.id}" aria-label="Close ${esc(w.title)}">${I.x}</button>
      <div class="mc-thumb" data-thumb="${w.id}"></div>
      <div class="mc-name">${esc(w.title)}${w.minimized ? ' · minimized' : ''}</div></div>`;
  missionEl.innerHTML = `<div class="mc-title">${wins.length ? 'Open windows' : 'No open windows'}</div>` +
    (wins.length ? [...byDesk.entries()].sort((a, b) => a[0] - b[0]).map(([d, ws]) =>
      `<section class="mc-group" aria-label="${esc(desks[d] ? desks[d].name : 'Desktop ' + (d + 1))}"><h3>${esc(desks[d] ? desks[d].name : 'Desktop ' + (d + 1))} <span>· ${ws.length} window${ws.length === 1 ? '' : 's'}</span></h3><div class="mc-grid">${ws.map(cardHtml).join('')}</div></section>`).join('')
      : '<div class="mc-grid"></div>');
  wins.forEach(w => {
    const holder = missionEl.querySelector(`[data-thumb="${w.id}"]`);
    if (!holder) return;
    if (w.minimized) { holder.innerHTML = appIcon(w.appId); }
    else holder.appendChild(mcPreview(w));
  });
  const cards = [...missionEl.querySelectorAll('.mc-card')];
  cards.forEach(card => {
    card.onclick = e => {
      if (e.target.closest('[data-close]')) return;
      const w = WM.wins.get(card.dataset.w);
      if (w && typeof deskOf === 'function' && deskOf(w) !== curDesk) switchDesk(deskOf(w));
      WM.focus(card.dataset.w); closeMission();
    };
    card.onkeydown = e => {
      const idx = cards.indexOf(card);
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); card.click(); }
      else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); cards[(idx + 1) % cards.length]?.focus(); }
      else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); cards[(idx - 1 + cards.length) % cards.length]?.focus(); }
      else if (e.key === 'Home') { e.preventDefault(); cards[0]?.focus(); }
      else if (e.key === 'End') { e.preventDefault(); cards[cards.length - 1]?.focus(); }
    };
  });
  missionEl.querySelectorAll('[data-close]').forEach(b => b.onclick = e => {
    e.stopPropagation();
    WM.close(b.dataset.close);
    setTimeout(() => { if (WM.wins.size) renderMission(); else closeMission(); }, 170);
  });
  const activeCard = missionEl.querySelector('.mc-card.active') || cards[0];
  if (activeCard) setTimeout(() => activeCard.focus({ preventScroll: true }), 30);
};

// ---------- Control Center tiles ----------
const _rqs = renderQuickSettings;
renderQuickSettings = function () {
  _rqs();
  const host = $('#qs-toggles');
  const tiles = [
    { id:'dock', name:'Dock auto-hide', state: settings.dockAuto === 'on' ? 'On' : 'Off', icon: I.monitor, on: settings.dockAuto === 'on',
      act: () => { settings.dockAuto = settings.dockAuto === 'on' ? 'off' : 'on'; applySettings(); } },
    { id:'launchpad', name:'Launchpad', state:'All apps', icon: I.grid, on:false, act: () => { closePanels(); openLaunchpad(); } },
    { id:'widgets', name:'Widgets', state: widgetsEl.classList.contains('hidden') ? 'Hidden' : 'Shown', icon: I.grid, on: !widgetsEl.classList.contains('hidden'), act: () => { closePanels(); toggleWidgets(); } },
  ];
  host.insertAdjacentHTML('beforeend', tiles.map(t => `<button class="qs-toggle ${t.on ? 'on' : ''}" data-x="${t.id}"><span class="qs-ic">${t.icon}</span><span><div class="qs-name">${t.name}</div><div class="qs-state">${t.state}</div></span></button>`).join(''));
  host.querySelectorAll('[data-x]').forEach(b => b.onclick = () => {
    const t = tiles.find(x => x.id === b.dataset.x);
    t.act();
    renderQuickSettings(); renderTray();
  });
};

// ---------- Keyboard ----------
document.addEventListener('keydown', e => {
  if ($('#desktop').classList.contains('hidden')) return;
  if (settings.shortcutsEnabled !== 'off' && matchesCombo(e, settings.launchpadKey || 'f4')) { e.preventDefault(); lpEl.classList.contains('open') ? closeLaunchpad() : openLaunchpad(); return; }
  if (settings.shortcutsEnabled !== 'off' && matchesCombo(e, settings.widgetsKey || 'ctrl+alt+w')) { e.preventDefault(); toggleWidgets(); return; }
  if (e.key === 'Escape') {
    if (lpEl.classList.contains('open')) { e.preventDefault(); if (lpFolderOpen) closeFolderPop(); else closeLaunchpad(); return; }
    if (!widgetsEl.classList.contains('hidden')) { toggleWidgets(false); return; }
  }
  if (e.key === 'Enter' && lpEl.classList.contains('open') && e.target.classList.contains('lp-search')) {
    const first = lpEl.querySelector('[data-app]'); if (first) first.click();
  }
}, true);

// Menu bar and Start shortcuts for the new surfaces
menubarEl.addEventListener('click', e => {
  if (e.target.closest('[data-mb="lp"]')) openLaunchpad();
  else if (e.target.closest('[data-mb="wg"]')) toggleWidgets();
}, true);
{
  const mbLeft = menubarEl.querySelector('.mb-left');
  mbLeft.insertAdjacentHTML('beforeend', `<button class="mb-btn mb-desk" data-mb="lp" title="Launchpad (F4)" aria-label="Launchpad">Apps</button>`);
  menubarEl.querySelector('.mb-right').insertAdjacentHTML('afterbegin', `<button class="mb-btn mb-desk" data-mb="wg" title="Widgets (Ctrl+Alt+W)" aria-label="Widgets">Widgets</button>`);
}

expSync();
