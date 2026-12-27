
/* ================================================================
   Dayo OS — App Center, Runtime Manager, IndexedDB storage.
   Packages are stored and checked, never installed or executed
   in the browser.
   ================================================================ */

const platStyle = document.createElement('style');
platStyle.textContent = `
.chip { font-size:11px; padding:3px 9px; border-radius:999px; background:var(--input-bg); white-space:nowrap; display:inline-block; }
.chip.ok { background:rgba(34,197,94,.18); color:#16a34a; }
.chip.warn { background:rgba(245,158,11,.18); color:#b45309; }
html[data-theme="dark"] .chip.ok { color:#4ade80; }
html[data-theme="dark"] .chip.warn { color:#fbbf24; }
.dropzone { border:2px dashed var(--border); border-radius:14px; padding:26px; text-align:center; color:var(--text-dim); cursor:pointer; display:flex; flex-direction:column; align-items:center; gap:8px; margin-bottom:18px; font-size:13px; }
.dropzone:hover, .dropzone.over { border-color:var(--accent); background:var(--accent-soft); color:var(--text); }
.dropzone svg { width:30px; height:30px; }
.rt-err { background:rgba(220,38,38,.1); color:#dc2626; border-radius:10px; padding:10px 12px; font-size:13px; }
.rt-setup { font-size:13px; line-height:1.7; color:var(--text-dim); }
.rt-setup code, .panel code { font-family:Consolas,Menlo,monospace; font-size:12px; background:var(--input-bg); padding:1px 5px; border-radius:5px; }
`;
document.head.appendChild(platStyle);

// ---------- IndexedDB (large data: files and packages) ----------
const IDB = {
  db: null,
  open() {
    if (this.db) return Promise.resolve(this.db);
    return new Promise((resolve, reject) => {
      if (!window.indexedDB) return reject(new Error('IndexedDB unavailable'));
      const req = indexedDB.open('dayo-os', 1);
      req.onupgradeneeded = () => { const db = req.result; ['kv', 'blobs'].forEach(s => { if (!db.objectStoreNames.contains(s)) db.createObjectStore(s); }); };
      req.onsuccess = () => { this.db = req.result; resolve(this.db); };
      req.onerror = () => reject(req.error);
    });
  },
  async run(store, mode, fn) {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(store, mode);
      const req = fn(tx.objectStore(store));
      tx.oncomplete = () => resolve(req ? req.result : undefined);
      tx.onerror = () => reject(tx.error);
      tx.onabort = () => reject(tx.error || new Error('IndexedDB transaction aborted'));
    });
  },
  // Keys are namespaced per account, so two accounts on one browser never share local files.
  prefix: DAYO.userId ? 'u:' + DAYO.userId + ':' : 'anon:',
  get(key, store = 'kv') { return this.run(store, 'readonly', s => s.get(this.prefix + key)); },
  set(key, val, store = 'kv') { return this.run(store, 'readwrite', s => s.put(val, this.prefix + key)); },
  del(key, store = 'kv') { return this.run(store, 'readwrite', s => s.delete(this.prefix + key)); },
};

// ---------- Constants ----------
const PLATFORMS = {
  web:     { name:'Web',     c:['#38bdf8','#0284c7'] },
  android: { name:'Android', c:['#4ade80','#15803d'] },
  windows: { name:'Windows', c:['#60a5fa','#1d4ed8'] },
  linux:   { name:'Linux',   c:['#fbbf24','#b45309'] },
};
const RUNTIME_LABEL = { android:'Android runtime', windows:'Windows runtime', linux:'Linux runtime' };
const MAX_PACKAGE_BYTES = 500 * 1024 * 1024;
const SIG = {
  ZIP:[0x50,0x4b,0x03,0x04], OLE:[0xd0,0xcf,0x11,0xe0,0xa1,0xb1,0x1a,0xe1], ELF:[0x7f,0x45,0x4c,0x46],
  MZ:[0x4d,0x5a], AR:[0x21,0x3c,0x61,0x72,0x63,0x68,0x3e,0x0a], RPM:[0xed,0xab,0xee,0xdb], SNAP:[0x68,0x73,0x71,0x73],
};
const sig = (h, s) => s.every((v, i) => h[i] === v);
function peArch(h) {
  const off = h[0x3c] | (h[0x3d] << 8) | (h[0x3e] << 16) | (h[0x3f] << 24);
  if (off > 0 && off + 6 <= h.length && h[off] === 0x50 && h[off + 1] === 0x45) {
    const m = h[off + 4] | (h[off + 5] << 8);
    return { 0x14c:'Architecture: x86 (32-bit)', 0x8664:'Architecture: x64 (64-bit)', 0xaa64:'Architecture: ARM64' }[m] || 'Architecture: other';
  }
  return 'Architecture: not read (header outside sample)';
}
const FORMATS = {
  apk:      { platform:'android', label:'APK',      check: h => sig(h, SIG.ZIP) && { note:'Android package (ZIP container). Metadata needs a runtime or parser; not extracted in this build.' } },
  xapk:     { platform:'android', label:'XAPK',     check: h => sig(h, SIG.ZIP) && { note:'Android bundle (ZIP). Contents are not extracted in this build.' } },
  exe:      { platform:'windows', label:'EXE',      check: h => sig(h, SIG.MZ) && { note: peArch(h) } },
  msi:      { platform:'windows', label:'MSI',      check: h => sig(h, SIG.OLE) && { note:'Windows Installer package.' } },
  msix:     { platform:'windows', label:'MSIX',     check: h => sig(h, SIG.ZIP) && { note:'MSIX app package (ZIP container).' } },
  deb:      { platform:'linux',   label:'DEB',      check: h => sig(h, SIG.AR) && { note:'Debian package.' } },
  rpm:      { platform:'linux',   label:'RPM',      check: h => sig(h, SIG.RPM) && { note:'RPM package.' } },
  appimage: { platform:'linux',   label:'AppImage', check: h => sig(h, SIG.ELF) && h[8] === 0x41 && h[9] === 0x49 && { note:'AppImage (ELF executable with AppImage marker).' } },
  snap:     { platform:'linux',   label:'Snap',     check: h => sig(h, SIG.SNAP) && { note:'Snap package (SquashFS).' } },
  flatpak:  { platform:'linux',   label:'Flatpak',  check: () => ({ note:'Flatpak bundle. Only the file extension was checked.' }) },
};

// ---------- State ----------
let installed = loadJSON('dayo_installed', []);
const runtimes = Object.assign({
  android:{ url:'', status:'disconnected', version:'', error:'' },
  windows:{ url:'', status:'disconnected', version:'', error:'' },
  linux:  { url:'', status:'disconnected', version:'', error:'' },
}, loadJSON('dayo_runtimes', {}));
// Connections are not trusted across reloads: reconnect to verify again.
Object.values(runtimes).forEach(r => { r.status = 'disconnected'; r.version = ''; r.error = ''; });
const saveInstalled = () => saveJSON('dayo_installed', installed);
const saveRuntimes = () => saveJSON('dayo_runtimes', runtimes);
const savePinned = () => saveJSON('dayo_pinned', PINNED);
const saveShortcuts = () => saveJSON('dayo_shortcuts', DESKTOP_ICONS.filter(x => x.id.startsWith('sc-')).map(x => x.id.slice(3)));
const runtimeConnected = p => !!runtimes[p] && runtimes[p].status === 'connected';
const appIdFor = rec => (rec.kind === 'web' ? 'web-' : 'pkg-') + rec.id;
const platformOf = rec => rec.kind === 'web' ? 'web' : rec.platform;
function statusFor(rec) {
  if (rec.kind === 'web') return { label:'Native Web App', tone:'ok' };
  return { label: runtimeConnected(rec.platform) ? 'Partially Compatible' : 'Runtime Required', tone:'warn' };
}
const runtimeChip = p => runtimeConnected(p) ? 'Runtime connected' : 'Runtime Disconnected';

// ---------- Dialog ----------
function confirmBox({ title, text, okText = 'OK', danger = false, onOk, onCancel }) {
  const wrap = document.createElement('div');
  wrap.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.38);z-index:9900;display:flex;align-items:center;justify-content:center;';
  wrap.innerHTML = `<div class="panel" style="position:relative;width:440px;max-width:92vw;padding:20px;">
    <div style="font-weight:600;font-size:15px;margin-bottom:10px;">${esc(title)}</div>
    <div style="font-size:13px;color:var(--text-dim);line-height:1.6;white-space:pre-line;">${esc(text)}</div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px;">
      <button class="btn-ghost" data-x="cancel">Cancel</button>
      <button class="btn-primary" data-x="ok" style="${danger ? 'background:#dc2626;' : ''}">${esc(okText)}</button></div></div>`;
  document.body.appendChild(wrap);
  const close = () => wrap.remove();
  wrap.querySelector('[data-x="cancel"]').onclick = () => { close(); if (onCancel) onCancel(); };
  wrap.querySelector('[data-x="ok"]').onclick = () => { close(); if (onOk) onOk(); };
  wrap.addEventListener('mousedown', e => { if (e.target === wrap) { close(); if (onCancel) onCancel(); } });
}

// ---------- Package checks ----------
async function detectPackage(file) {
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  const fmt = FORMATS[ext];
  if (!fmt) return { ok:false, error:`".${ext}" is not a supported package type.` };
  if (file.size === 0) return { ok:false, error:'The file is empty.' };
  if (file.size > MAX_PACKAGE_BYTES) return { ok:false, error:'Files over 500 MB are not accepted.' };
  const head = new Uint8Array(await file.slice(0, 4096).arrayBuffer());
  const r = fmt.check(head);
  if (!r) return { ok:false, error:`The contents don't match a .${ext} file. It may be damaged or renamed.` };
  return { ok:true, platform:fmt.platform, format:fmt.label, note:r.note };
}

// ---------- Registering installed items ----------
function registerInstalled(rec) {
  const id = appIdFor(rec);
  const p = platformOf(rec);
  APP_ICONS[id] = appIconSvg(PLATFORMS[p].c[0], PLATFORMS[p].c[1], rec.kind === 'web' ? GLYPH.globe : GLYPH.bag, 'g_' + id.replace(/[^a-z0-9]/gi, '_'));
  registerApp(id, { name: rec.name, width: 900, height: 600, render: (body, win) => renderInstalledApp(body, win, rec.id) });
}
function unregisterInstalled(rec) {
  const id = appIdFor(rec);
  delete APPS[id];
  const i = PINNED.indexOf(id); if (i >= 0) PINNED.splice(i, 1);
  const d = DESKTOP_ICONS.findIndex(x => x.id === 'sc-' + id); if (d >= 0) DESKTOP_ICONS.splice(d, 1);
  savePinned(); saveShortcuts();
}
function renderInstalledApp(body, win, recId) {
  const rec = installed.find(r => r.id === recId);
  if (!rec) { body.innerHTML = '<div class="empty-state">This app was removed.</div>'; return; }
  if (rec.kind === 'web') {
    body.innerHTML = `<div class="empty-state">${I.globe}<div>Opening ${esc(rec.name)}…</div></div>`;
    rec.lastLaunched = Date.now(); saveInstalled();
    openApp('browser', { url: rec.url });
    setTimeout(() => WM.close(win.id), 0);
    return;
  }
  const p = rec.platform, c = runtimeConnected(p);
  body.innerHTML = `<div style="padding:28px;max-width:580px;margin:0 auto;">
    <div style="display:flex;gap:14px;align-items:center;"><span style="width:56px;height:56px;display:block;">${appIcon(appIdFor(rec))}</span>
      <div><div style="font-size:18px;font-weight:700;">${esc(rec.name)}</div>
      <div style="color:var(--text-dim);font-size:13px;">${PLATFORMS[p].name} · ${esc(rec.format)} · ${fmtSize(rec.size)}</div></div></div>
    <div class="panel" style="margin-top:20px;padding:18px;">
      <div style="font-weight:600;margin-bottom:6px;">${c ? 'Runtime connected, launch not available' : 'Runtime Not Connected'}</div>
      <div style="font-size:13px;color:var(--text-dim);line-height:1.6;">${c
        ? `The ${RUNTIME_LABEL[p]} responds, but this build of Dayo OS has no launch API, so it cannot start "${esc(rec.name)}" yet. Nothing has been run.`
        : `"${esc(rec.name)}" is stored in Dayo OS. It has not been installed or started. It needs a ${RUNTIME_LABEL[p]} to run.`}</div>
      <div style="margin-top:14px;"><button class="btn-primary" data-a="rm">Open Runtime Manager</button></div></div></div>`;
  body.querySelector('[data-a="rm"]').onclick = () => openApp('runtime', { page: p });
}

// ---------- Add / remove ----------
function addPackage(file, done) {
  detectPackage(file).then(d => {
    if (!d.ok) { notify('App Center', d.error, 'appcenter'); return; }
    confirmBox({
      title: `Store ${file.name}?`,
      text: `This is a ${d.format} package for ${PLATFORMS[d.platform].name}. ${d.note}\n\nDayo OS will keep a copy on this device. It will NOT be installed or run. Running it needs a ${RUNTIME_LABEL[d.platform]}.`,
      okText: 'Store package',
      onOk: () => {
        const id = uid();
        IDB.set(id, file, 'blobs').then(() => {
          const rec = { id, kind:'pkg', name: file.name.replace(/\.[^.]+$/, ''), platform:d.platform, format:d.format, size:file.size, note:d.note, file:file.name, added:Date.now(), lastLaunched:null, perms:{} };
          installed.push(rec); saveInstalled(); registerInstalled(rec);
          notify('App Center', `${rec.name} is stored. It is not installed; a ${RUNTIME_LABEL[d.platform]} is needed to run it.`, 'appcenter');
          if (done) done();
        }).catch(() => notify('App Center', 'Could not save the package. Browser storage may be full.', 'appcenter'));
      },
    });
  }).catch(() => notify('App Center', 'Could not read that file.', 'appcenter'));
}
function uninstallRec(rec, done) {
  confirmBox({
    title: `Uninstall ${rec.name}?`,
    text: rec.kind === 'web' ? 'Removes this web app shortcut. Browser data is not affected.' : 'Removes the stored copy of this package from Dayo OS. No program is touched, because none was installed.',
    okText: 'Uninstall', danger: true,
    onOk: async () => {
      const id = appIdFor(rec);
      const open = [...WM.wins.values()].filter(w => w.appId === id).map(w => w.id);
      open.forEach(wid => WM.close(wid));
      installed = installed.filter(r => r.id !== rec.id); saveInstalled();
      unregisterInstalled(rec);
      if (rec.kind === 'pkg') await IDB.del(rec.id, 'blobs').catch(() => {});
      WM.renderTaskbar(); renderDesktopIcons();
      notify('App Center', `${rec.name} was uninstalled.`, 'appcenter');
      if (done) done();
    },
  });
}
function togglePin(id) {
  const i = PINNED.indexOf(id);
  if (i >= 0) PINNED.splice(i, 1); else PINNED.push(id);
  savePinned(); WM.renderTaskbar();
}
function hasShortcut(id) { return DESKTOP_ICONS.some(x => x.id === 'sc-' + id); }
function toggleShortcut(id) {
  const i = DESKTOP_ICONS.findIndex(x => x.id === 'sc-' + id);
  if (i >= 0) DESKTOP_ICONS.splice(i, 1);
  else DESKTOP_ICONS.push({ id:'sc-' + id, label: APPS[id].name, icon: id, action: () => openApp(id) });
  saveShortcuts(); renderDesktopIcons();
}

// ---------- Runtime connection ----------
async function connectRuntime(kind, raw) {
  let u;
  try { u = new URL(raw); } catch (e) { throw new Error('Enter a full address, for example http://127.0.0.1:8787'); }
  if (!/^https?:$/.test(u.protocol)) throw new Error('Only http and https addresses are allowed.');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 4000);
  try {
    const r = await fetch(u.origin + '/dayo/health', { signal: ctrl.signal, headers:{ Accept:'application/json' }, credentials:'omit' });
    if (!r.ok) throw new Error(`The service answered with HTTP ${r.status}.`);
    const j = await r.json();
    if (j.runtime !== kind) throw new Error(`That service reports runtime "${j.runtime || 'unknown'}", not "${kind}".`);
    return { url: u.origin, version: String(j.version || '') };
  } catch (e) {
    if (e.name === 'AbortError') throw new Error('No answer after 4 seconds. Check the service is running and allows requests from this page.');
    if (e instanceof TypeError) throw new Error('Could not reach the service. It may be offline, or it does not allow requests from Dayo OS (CORS).');
    throw e;
  } finally { clearTimeout(timer); }
}

// ---------- Default taskbar / desktop items from last session ----------
const savedPinned = loadJSON('dayo_pinned', null);
if (Array.isArray(savedPinned)) {
  PINNED.length = 0;
  savedPinned.forEach(id => { if (APPS[id] || id.startsWith('pkg-') || id.startsWith('web-')) PINNED.push(id); });
}
installed.forEach(registerInstalled);
// Installed items are registered now, so restore pins/shortcuts that point to them
{
  const pinnedNow = PINNED.filter(id => APPS[id]);
  PINNED.length = 0; pinnedNow.forEach(id => PINNED.push(id));
  ['appcenter','runtime'].forEach(id => { if (!PINNED.includes(id)) PINNED.push(id); });
  savePinned();
  (loadJSON('dayo_shortcuts', []) || []).forEach(id => {
    if (APPS[id] && !hasShortcut(id)) DESKTOP_ICONS.push({ id:'sc-' + id, label: APPS[id].name, icon: id, action: () => openApp(id) });
  });
}

// ---------- App Center ----------
APP_ICONS.appcenter = appIconSvg('#a78bfa', '#6d28d9', GLYPH.bag, 'g_appcenter');
APP_ICONS.runtime = appIconSvg('#64748b', '#334155', GLYPH.gear, 'g_runtime');

function rowHTML(rec) {
  const st = statusFor(rec);
  const p = platformOf(rec);
  return `<div class="app-row" data-rid="${rec.id}">
    <span class="ar-ic">${appIcon(appIdFor(rec))}</span>
    <div style="flex:1;min-width:0;"><div style="font-weight:600;font-size:13px;">${esc(rec.name)}</div>
      <div style="font-size:12px;color:var(--text-dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(PLATFORMS[p].name)} · ${esc(rec.format)} · ${rec.kind === 'web' ? esc(rec.url) : fmtSize(rec.size)}</div></div>
    <span class="chip ${st.tone}">${st.label}</span>
    <button class="btn-ghost" data-act="launch">Launch</button>
    <button class="btn-ghost" data-act="details">Details</button>
    <button class="btn-ghost" data-act="uninstall" title="Uninstall" style="color:#dc2626;">${I.trash}</button>
  </div>`;
}

registerApp('appcenter', {
  name:'App Center', width:920, height:600, single:true,
  render(body, win, opts) {
    const D = win.data;
    D.page = (opts && opts.page) || 'web';
    body.innerHTML = `<div class="settings-layout">
      <div class="settings-sidebar">
        <button class="files-side-item" data-p="web">${I.globe}<span>Web apps</span></button>
        <button class="files-side-item" data-p="android">${I.drive}<span>Android</span></button>
        <button class="files-side-item" data-p="windows">${I.pc}<span>Windows</span></button>
        <button class="files-side-item" data-p="linux">${I.terminal}<span>Linux</span></button>
        <button class="files-side-item" data-p="library">${I.grid}<span>Library</span></button>
      </div>
      <div class="settings-page"></div></div>`;
    const page = body.querySelector('.settings-page');
    const side = body.querySelectorAll('.files-side-item');

    function wireRows() {
      page.querySelectorAll('.app-row[data-rid]').forEach(row => {
        const rec = installed.find(r => r.id === row.dataset.rid); if (!rec) return;
        row.querySelector('[data-act="launch"]').onclick = () => openApp(appIdFor(rec));
        row.querySelector('[data-act="details"]').onclick = () => detailsDialog(rec);
        row.querySelector('[data-act="uninstall"]').onclick = () => uninstallRec(rec, render);
      });
    }
    function detailsDialog(rec) {
      const id = appIdFor(rec), p = platformOf(rec), st = statusFor(rec);
      const perms = Object.assign({ notifications:false, camera:false, microphone:false, location:false }, rec.perms || {});
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.38);z-index:9900;display:flex;align-items:center;justify-content:center;';
      const line = (k, v) => `<div style="display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid var(--border);font-size:13px;"><span style="color:var(--text-dim)">${k}</span><span style="text-align:right;word-break:break-all;">${v}</span></div>`;
      wrap.innerHTML = `<div class="panel" style="position:relative;width:520px;max-width:94vw;max-height:88vh;overflow:auto;padding:20px;">
        <div style="display:flex;gap:12px;align-items:center;margin-bottom:12px;"><span style="width:48px;height:48px;display:block;">${appIcon(id)}</span>
          <div><div style="font-weight:700;font-size:16px;">${esc(rec.name)}</div><div style="font-size:12px;color:var(--text-dim);">${esc(PLATFORMS[p].name)} · ${esc(rec.format)}</div></div></div>
        ${line('Status', `<span class="chip ${st.tone}">${st.label}</span>`)}
        ${line('Runtime', rec.kind === 'web' ? 'Not required' : runtimeChip(p))}
        ${line('Version', '—')}
        ${line('Size', rec.kind === 'web' ? '—' : fmtSize(rec.size))}
        ${line('Source', rec.kind === 'web' ? esc(rec.url) : esc(rec.file))}
        ${line('Added', new Date(rec.added).toLocaleString())}
        ${line('Last launched', rec.lastLaunched ? new Date(rec.lastLaunched).toLocaleString() : 'Never')}
        ${rec.note ? line('Details', esc(rec.note)) : ''}
        <div style="font-weight:600;margin:16px 0 4px;font-size:13px;">Permissions</div>
        <div style="font-size:12px;color:var(--text-dim);margin-bottom:6px;">Saved as your preference. Dayo OS does not enforce these yet.</div>
        ${Object.keys(perms).map(k => `<label style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;font-size:13px;text-transform:capitalize;">${k}<input type="checkbox" data-perm="${k}" ${perms[k] ? 'checked' : ''} style="accent-color:var(--accent);width:16px;height:16px;"></label>`).join('')}
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;flex-wrap:wrap;">
          <button class="btn-ghost" data-x="pin">${PINNED.includes(id) ? 'Unpin from taskbar' : 'Pin to taskbar'}</button>
          <button class="btn-ghost" data-x="sc">${hasShortcut(id) ? 'Remove desktop shortcut' : 'Create desktop shortcut'}</button>
          <button class="btn-primary" data-x="close">Done</button></div></div>`;
      document.body.appendChild(wrap);
      const close = () => wrap.remove();
      wrap.querySelectorAll('[data-perm]').forEach(cb => cb.onchange = () => { rec.perms = Object.assign({}, rec.perms, { [cb.dataset.perm]: cb.checked }); saveInstalled(); });
      wrap.querySelector('[data-x="pin"]').onclick = () => { togglePin(id); close(); render(); };
      wrap.querySelector('[data-x="sc"]').onclick = () => { toggleShortcut(id); close(); };
      wrap.querySelector('[data-x="close"]').onclick = close;
      wrap.addEventListener('mousedown', e => { if (e.target === wrap) close(); });
    }

    function pageWeb() {
      const list = installed.filter(r => r.kind === 'web');
      page.innerHTML = `<h2>Web applications</h2>
        <div class="sp-sub">Add a website as an app. It gets a Start menu entry, and can be pinned or put on the desktop. It opens in Dayo Browser. Sites that block embedding open in a new tab.</div>
        <div class="panel" style="padding:16px;margin-bottom:18px;display:flex;flex-direction:column;gap:8px;">
          <input class="field" data-f="wname" placeholder="App name, for example Notes Online">
          <input class="field" data-f="wurl" placeholder="https://example.com">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
            <span style="font-size:12px;color:var(--text-dim);">Compatibility: Native Web App. Permissions start off.</span>
            <button class="btn-primary" data-a="winstall">${I.download} Install</button></div></div>
        <div>${list.length ? list.map(rowHTML).join('') : '<div class="empty-state">No web apps yet</div>'}</div>`;
      page.querySelector('[data-a="winstall"]').onclick = () => {
        const name = page.querySelector('[data-f="wname"]').value.trim();
        const raw = page.querySelector('[data-f="wurl"]').value.trim();
        let u;
        try { u = new URL(raw); } catch (e) { notify('App Center', 'Enter a full web address starting with https://', 'appcenter'); return; }
        if (!/^https?:$/.test(u.protocol)) { notify('App Center', 'Only http and https addresses can be installed.', 'appcenter'); return; }
        if (!name) { notify('App Center', 'Give the app a name first.', 'appcenter'); return; }
        const rec = { id: uid(), kind:'web', name, platform:'web', format:'Web', url:u.href, size:0, added:Date.now(), lastLaunched:null, perms:{} };
        installed.push(rec); saveInstalled(); registerInstalled(rec);
        notify('App Center', `${name} installed. Find it in Start.`, 'appcenter');
        render();
      };
      wireRows();
    }

    function pagePkg(p) {
      const c = runtimeConnected(p);
      const list = installed.filter(r => r.kind === 'pkg' && r.platform === p);
      const exts = Object.entries(FORMATS).filter(([, v]) => v.platform === p).map(([k]) => k);
      page.innerHTML = `<h2>${PLATFORMS[p].name} applications</h2>
        <div class="sp-sub">Store ${PLATFORMS[p].name} packages on this device. Dayo OS checks the file type and reads basic details. Running them needs a ${RUNTIME_LABEL[p]}.</div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:14px;">
          <span class="chip warn">${c ? 'Runtime connected' : 'Runtime Disconnected'}</span>
          <span class="chip ${c ? 'warn' : 'warn'}">${c ? 'Partially Compatible' : 'Runtime Required'}</span>
          <span style="font-size:12px;color:var(--text-dim);">Accepted: ${exts.map(e => '.' + e).join('  ')}</span>
          <div style="flex:1"></div>
          <button class="btn-ghost" data-a="rm">Open Runtime Manager</button></div>
        <div class="dropzone" data-drop>${I.upload}<div>Drop a package here, or click to choose a file</div>
          <div style="font-size:12px;">Nothing is installed or run. Files are checked, then stored on this device.</div></div>
        <input type="file" hidden data-file accept="${exts.map(e => '.' + e).join(',')}">
        <div>${list.length ? list.map(rowHTML).join('') : '<div class="empty-state">No ' + PLATFORMS[p].name + ' packages stored yet</div>'}</div>`;
      const dz = page.querySelector('[data-drop]'), fi = page.querySelector('[data-file]');
      dz.onclick = () => fi.click();
      dz.ondragover = e => { e.preventDefault(); dz.classList.add('over'); };
      dz.ondragleave = () => dz.classList.remove('over');
      dz.ondrop = e => { e.preventDefault(); dz.classList.remove('over'); const f = e.dataTransfer.files[0]; if (f) addPackage(f, render); };
      fi.onchange = () => { const f = fi.files[0]; fi.value = ''; if (f) addPackage(f, render); };
      page.querySelector('[data-a="rm"]').onclick = () => openApp('runtime', { page: p });
      wireRows();
    }

    function pageLibrary() {
      page.innerHTML = `<h2>Library</h2>
        <div class="sp-sub">Every installed app and stored package, in one place.</div>
        <div id="lib-storage" style="font-size:13px;margin-bottom:12px;color:var(--text-dim);"></div>
        ${installed.length ? `<table class="file-list"><tr><th>Name</th><th>Platform</th><th>Version</th><th>Status</th><th>Runtime</th><th>Size</th><th>Last launched</th><th></th></tr>
        ${installed.map(rec => {
          const st = statusFor(rec), p = platformOf(rec);
          return `<tr data-rid="${rec.id}"><td>${esc(rec.name)}</td><td><span class="chip">${PLATFORMS[p].name.toUpperCase()}</span></td><td>—</td>
            <td><span class="chip ${st.tone}">${st.label}</span></td><td>${rec.kind === 'web' ? 'Not required' : runtimeChip(p)}</td>
            <td>${rec.kind === 'web' ? '—' : fmtSize(rec.size)}</td><td>${rec.lastLaunched ? new Date(rec.lastLaunched).toLocaleDateString() : 'Never'}</td>
            <td style="white-space:nowrap;">
              <button class="tbtn" data-act="launch" title="Launch">${I.play}</button>
              <button class="tbtn" data-act="pin" title="${PINNED.includes(appIdFor(rec)) ? 'Unpin' : 'Pin to taskbar'}">${I.pin}</button>
              <button class="tbtn" data-act="sc" title="Desktop shortcut">${I.copy}</button>
              <button class="tbtn" data-act="details" title="Details">${I.info}</button>
              <button class="tbtn" data-act="uninstall" title="Uninstall" style="color:#dc2626;">${I.trash}</button></td></tr>`;
        }).join('')}</table>` : '<div class="empty-state">Nothing installed yet. Add web apps or upload packages in App Center.</div>'}`;
      page.querySelectorAll('tr[data-rid]').forEach(row => {
        const rec = installed.find(r => r.id === row.dataset.rid); if (!rec) return;
        const id = appIdFor(rec);
        row.querySelector('[data-act="launch"]').onclick = () => openApp(id);
        row.querySelector('[data-act="pin"]').onclick = () => { togglePin(id); render(); };
        row.querySelector('[data-act="sc"]').onclick = () => { toggleShortcut(id); render(); };
        row.querySelector('[data-act="details"]').onclick = () => detailsDialog(rec);
        row.querySelector('[data-act="uninstall"]').onclick = () => uninstallRec(rec, render);
      });
      const el = page.querySelector('#lib-storage');
      const used = installed.reduce((a, r) => a + (r.size || 0), 0);
      el.textContent = `Package storage used by Dayo OS: ${fmtSize(used)}`;
      if (navigator.storage && navigator.storage.estimate) {
        navigator.storage.estimate().then(e => { if (e && e.quota) el.textContent += ` · Browser storage: ${fmtSize(e.usage || 0)} of ${fmtSize(e.quota)}`; }).catch(() => {});
      }
    }

    function render() {
      side.forEach(b => b.classList.toggle('active', b.dataset.p === D.page));
      if (D.page === 'web') pageWeb();
      else if (D.page === 'library') pageLibrary();
      else pagePkg(D.page);
    }
    side.forEach(b => b.onclick = () => { D.page = b.dataset.p; render(); });
    win._openFile = o => { if (o && o.page) { D.page = o.page; render(); } };
    render();
  },
});

// ---------- Runtime Manager ----------
const RT_TEXT = {
  android: { title:'Android runtime', desc:'Runs Android apps (APK/XAPK) on a companion service you host, for example one that controls an Android emulator or device.' },
  windows: { title:'Windows runtime', desc:'Runs Windows programs (EXE/MSI/MSIX) through a compatibility layer such as Wine, or a Windows virtual machine, on a host you control.' },
  linux:   { title:'Linux runtime', desc:'Installs and launches Linux packages (DEB/RPM/AppImage/Snap/Flatpak) inside a Linux host or container you control.' },
};
const RT_SETUP = `<p>1. Run a companion service on a machine you control. It must answer <code>GET /dayo/health</code> with JSON such as <code>{"runtime":"windows","status":"ok","version":"1.0"}</code>.</p>
<p>2. Allow requests from the Dayo OS page origin (CORS). Only the health check is used by this build.</p>
<p>3. Require authentication before any install or launch endpoint. Never expose an unauthenticated shell.</p>
<p>4. Enter the service address above and press Connect.</p>
<p><b>Limit:</b> this build of Dayo OS only checks the health endpoint. Install and launch endpoints are not implemented, so apps will not start even when a runtime is connected.</p>`;

registerApp('runtime', {
  name:'Runtime Manager', width:880, height:600, single:true,
  render(body, win, opts) {
    const D = win.data;
    D.page = (opts && opts.page) || 'android';
    body.innerHTML = `<div class="settings-layout">
      <div class="settings-sidebar">
        <button class="files-side-item" data-p="android">${I.drive}<span>Android</span></button>
        <button class="files-side-item" data-p="windows">${I.pc}<span>Windows</span></button>
        <button class="files-side-item" data-p="linux">${I.terminal}<span>Linux</span></button>
        <button class="files-side-item" data-p="web">${I.globe}<span>Web</span></button>
      </div>
      <div class="settings-page"></div></div>`;
    const page = body.querySelector('.settings-page');
    const side = body.querySelectorAll('.files-side-item');

    function runtimePage(p) {
      const r = runtimes[p], c = r.status === 'connected';
      const pkgs = installed.filter(x => x.kind === 'pkg' && x.platform === p);
      page.innerHTML = `<h2>${RT_TEXT[p].title}</h2><div class="sp-sub">${RT_TEXT[p].desc}</div>
        <div class="panel" style="padding:18px;display:flex;flex-direction:column;gap:12px;">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <span class="chip ${c ? 'ok' : 'warn'}">${c ? 'Connected' : 'Runtime Disconnected'}</span>
            ${c && r.version ? `<span style="font-size:12px;color:var(--text-dim);">Service version ${esc(r.version)}</span>` : ''}</div>
          <div style="font-size:13px;">${c ? 'Connected to ' + esc(r.url) : 'Not connected.'}</div>
          ${r.error ? `<div class="rt-err">${esc(r.error)}</div>` : ''}
          <label style="font-size:12px;color:var(--text-dim);">Companion service address</label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input class="field" style="flex:1;min-width:200px;" data-f="url" placeholder="http://127.0.0.1:8787" value="${esc(r.url)}">
            <button class="btn-primary" data-a="connect">Connect</button>
            <button class="btn-ghost" data-a="disc" ${c ? '' : 'disabled style="opacity:.5"'}>Disconnect</button></div>
          <div style="font-size:12px;color:var(--text-dim);">Connecting sends one request to <code>/dayo/health</code>. In this build, Dayo OS does not upload your package files to the service.</div>
        </div>
        <div class="set-group" style="margin-top:18px;"><h3>Setup</h3><div class="rt-setup">${RT_SETUP}</div></div>
        <div class="set-group"><h3>Stored ${PLATFORMS[p].name} packages</h3>
          ${pkgs.length ? pkgs.map(x => `<div class="app-row"><span class="ar-ic">${appIcon(appIdFor(x))}</span><span class="ar-name">${esc(x.name)}<div style="font-size:12px;color:var(--text-dim);font-weight:400;">${esc(x.format)} · ${fmtSize(x.size)}</div></span><span class="chip warn">Stored · not installed</span></div>`).join('')
            : '<div class="empty-state" style="padding:20px;">No packages yet. Add them in App Center.</div>'}</div>`;
      const btn = page.querySelector('[data-a="connect"]');
      btn.onclick = async () => {
        const url = page.querySelector('[data-f="url"]').value.trim();
        btn.disabled = true; btn.textContent = 'Checking…';
        try {
          const res = await connectRuntime(p, url);
          runtimes[p] = { url: res.url, status:'connected', version: res.version, error:'' };
          saveRuntimes();
          notify('Runtime Manager', `${RT_TEXT[p].title} connected.`, 'runtime');
        } catch (e) {
          runtimes[p] = { url, status:'disconnected', version:'', error: e.message };
          saveRuntimes();
          notify('Runtime Manager', `${RT_TEXT[p].title} is not connected: ${e.message}`, 'runtime');
        }
        runtimePage(p);
      };
      const disc = page.querySelector('[data-a="disc"]');
      if (c) disc.onclick = () => {
        runtimes[p] = Object.assign({}, runtimes[p], { status:'disconnected', version:'', error:'' });
        saveRuntimes(); notify('Runtime Manager', `${RT_TEXT[p].title} disconnected.`, 'runtime'); runtimePage(p);
      };
    }
    function webPage() {
      const n = installed.filter(x => x.kind === 'web').length;
      page.innerHTML = `<h2>Web runtime</h2>
        <div class="sp-sub">Web apps need no extra runtime. They run in Dayo Browser.</div>
        <div class="panel" style="padding:18px;font-size:13px;line-height:1.7;">
          <div><span class="chip ok">Native Web App</span> Browser apps and website shortcuts are supported.</div>
          <div style="margin-top:8px;">Installed web apps: <b>${n}</b></div>
          <div style="margin-top:8px;color:var(--text-dim);">Sites that refuse to be embedded open in a new browser tab. Installing a PWA through a browser's own install prompt is handled by that browser, not by Dayo OS.</div>
          <div style="margin-top:14px;"><button class="btn-primary" data-a="ac">Manage web apps</button></div></div>`;
      page.querySelector('[data-a="ac"]').onclick = () => openApp('appcenter', { page:'web' });
    }
    function render() {
      side.forEach(b => b.classList.toggle('active', b.dataset.p === D.page));
      if (D.page === 'web') webPage(); else runtimePage(D.page);
    }
    side.forEach(b => b.onclick = () => { D.page = b.dataset.p; render(); });
    win._openFile = o => { if (o && o.page) { D.page = o.page; render(); } };
    render();
  },
});
