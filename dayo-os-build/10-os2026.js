
/* ================================================================
   Dayo OS — virtual desktops, keyboard snapping, full screen,
   dock reordering, desktop and window menus, Settings search.
   ================================================================ */

const osStyle = document.createElement('style');
osStyle.textContent = `
.window.off-desk { display:none !important; }
#windows.desk-switch { animation: deskIn .28s cubic-bezier(.2,.8,.2,1); }
@keyframes deskIn { from { opacity:.35; transform:translateX(var(--dir, 28px)); } to { opacity:1; transform:none; } }
.dock-item.dragging { opacity:.55; }
.set-search { position:relative; margin:2px 2px 10px; }
.set-search input { width:100%; }
.set-search-list { position:absolute; left:0; right:0; top:calc(100% + 4px); z-index:20; background:var(--panel-bg); border:1px solid var(--border); border-radius:12px; box-shadow:var(--shadow); padding:6px; max-height:260px; overflow:auto; }
.set-search-list button { display:block; width:100%; text-align:left; padding:8px 10px; border-radius:8px; font-size:13px; }
.set-search-list button:hover { background:var(--hover); }
.set-search-list small { display:block; color:var(--text-dim); font-size:11px; margin-top:2px; }
.mb-desk { font-weight:600; font-size:12px; padding:0 8px; border-radius:6px; }
`;
document.head.appendChild(osStyle);

// ---------- Virtual desktops ----------
let desks = loadJSON('dayo_desks', null) || [{ name: 'Desktop 1' }];
let curDesk = 0;
const saveDesks = () => saveJSON('dayo_desks', desks);
const deskOf = w => (w.desk == null ? 0 : w.desk);

function renderDeskButton() {
  const b = menubarEl.querySelector('[data-mb="desk"]');
  if (b) b.textContent = desks[curDesk] ? desks[curDesk].name : 'Desktop';
}
function pickActive() {
  const top = [...WM.wins.values()]
    .filter(w => deskOf(w) === curDesk && !w.minimized)
    .sort((a, b) => (+a.el.style.zIndex) - (+b.el.style.zIndex)).pop();
  WM.active = top ? top.id : null;
  if (top) WM.focus(top.id); else WM.renderTaskbar();
}
function applyDesks() {
  WM.wins.forEach(w => w.el.classList.toggle('off-desk', deskOf(w) !== curDesk));
  renderDeskButton();
  WM.renderTaskbar();
}
function applyDeskWallpaper(i) {
  const desk = desks[i];
  const wp = $('#wallpaper');
  if (!desk || !wp) return;
  if (desk.wallpaper && settings.wallpaper !== 'custom') {
    wp.className = 'wallpaper-' + desk.wallpaper;
    wp.style.backgroundImage = '';
    wp.style.backgroundSize = '';
    wp.style.backgroundPosition = '';
  } else applySettings();
}
function switchDesk(i, dir) {
  if (i < 0 || i >= desks.length || i === curDesk) return;
  const d = dir || (i > curDesk ? 1 : -1);
  curDesk = i;
  const layer = $('#windows');
  layer.style.setProperty('--dir', (d * 28) + 'px');
  layer.classList.remove('desk-switch'); void layer.offsetWidth; layer.classList.add('desk-switch');
  applyDesks();
  applyDeskWallpaper(i);
  pickActive();
}
function moveWinToDesk(id, i) {
  const w = WM.wins.get(id); if (!w || i < 0 || i >= desks.length) return;
  w.desk = i;
  if (i !== curDesk) { w.el.classList.add('off-desk'); if (WM.active === id) pickActive(); else applyDesks(); }
  else applyDesks();
  notify('Desktops', `Moved "${w.title}" to ${desks[i].name}`, 'settings');
}
function newDesk() {
  const suggestions = ['Work', 'Personal', 'Gaming', 'Development', 'Entertainment'];
  const suggestion = suggestions.find(s => !desks.some(d => d.name === s)) || 'Desktop ' + (desks.length + 1);
  modalDialog({ title: 'New workspace', label: 'Workspace name', value: suggestion, okText: 'Create', onOk: v => {
    desks.push({ name: v.slice(0, 24) || suggestion });
    saveDesks();
    switchDesk(desks.length - 1, 1);
  }});
}
function renameDesk() {
  modalDialog({ title: 'Rename desktop', label: 'Name', value: desks[curDesk].name, okText: 'Rename', onOk: v => {
    desks[curDesk].name = v.slice(0, 24); saveDesks(); renderDeskButton();
  }});
}
function deleteDesk(i) {
  if (desks.length < 2) return;
  const fallback = i > 0 ? i - 1 : i + 1;
  const fbNew = fallback > i ? fallback - 1 : fallback;
  WM.wins.forEach(w => {
    const d = deskOf(w);
    if (d === i) w.desk = fbNew;
    else if (d > i) w.desk = d - 1;
  });
  desks.splice(i, 1);
  saveDesks();
  curDesk = Math.min(curDesk > i ? curDesk - 1 : (curDesk === i ? fbNew : curDesk), desks.length - 1);
  applyDesks(); pickActive();
}
function openDeskMenu(x, y) {
  const items = desks.map((d, i) => ({ label: d.name, icon: i === curDesk ? I.check : I.monitor, action: () => switchDesk(i) }));
  items.push({ sep: true }, { label: 'New desktop', icon: I.plus, action: newDesk });
  items.push({ label: 'Rename current desktop', icon: I.edit, action: renameDesk });
  items.push({ label: 'Set workspace wallpaper (next)', icon: I.palette, action: () => {
    const ids = WALLPAPERS.map(w => w.id);
    const cur = desks[curDesk].wallpaper || settings.wallpaper;
    const next = ids[(ids.indexOf(cur) + 1) % ids.length];
    desks[curDesk].wallpaper = next;
    saveDesks();
    applyDeskWallpaper(curDesk);
    notify('Desktops', `Workspace wallpaper set to ${WALLPAPERS.find(w => w.id === next)?.name || next}`, 'settings');
  }});
  if (desks.length > 1) items.push({ label: 'Delete current desktop', icon: I.trash, danger: true, action: () => deleteDesk(curDesk) });
  showContextMenu(x, y, items);
}

// Desktop button in the menu bar
{
  const mbRight = menubarEl.querySelector('.mb-right');
  mbRight.insertAdjacentHTML('afterbegin', `<button class="mb-btn mb-desk" data-mb="desk" title="Desktops (Ctrl+Alt+←/→ to switch)" aria-label="Desktops"></button>`);
  menubarEl.addEventListener('click', e => {
    const b = e.target.closest('[data-mb="desk"]'); if (!b) return;
    const r = b.getBoundingClientRect();
    openDeskMenu(r.left, r.bottom + 4);
  });
}

// Windows open on the current desktop; opening an existing window switches to it
const _wmOpenOS = WM.open;
WM.open = function (appId, opts) {
  const w = _wmOpenOS.call(this, appId, opts);
  if (!w) return w;
  if (w.desk == null) w.desk = curDesk;
  else if (w.desk !== curDesk) switchDesk(w.desk);
  w.el.classList.toggle('off-desk', deskOf(w) !== curDesk);
  if (appId === 'settings' && !w._searchReady) { enhanceSettings(w); w._searchReady = true; }
  renderDeskButton();
  return w;
};
applyDesks();

// ---------- Window and desktop menus (capture phase, so they replace defaults) ----------
document.addEventListener('contextmenu', e => {
  const tb = e.target.closest && e.target.closest('.titlebar');
  if (tb) {
    const w = [...WM.wins.values()].find(x => x.el === tb.closest('.window'));
    if (!w) return;
    e.preventDefault(); e.stopPropagation();
    const items = [
      { label: 'Minimize', icon: I.minus, action: () => WM.minimize(w.id) },
      { label: w.maximized ? 'Restore' : 'Maximize', icon: I.square, action: () => WM.toggleMax(w.id) },
      { label: 'Snap left', icon: I.chevL, action: () => WM.snap(w.id, 'left') },
      { label: 'Snap right', icon: I.chevR, action: () => WM.snap(w.id, 'right') },
    ];
    const others = desks.map((d, i) => ({ d, i })).filter(x => x.i !== deskOf(w));
    if (others.length) { items.push({ sep: true }); others.forEach(x => items.push({ label: 'Move to ' + x.d.name, icon: I.monitor, action: () => moveWinToDesk(w.id, x.i) })); }
    items.push({ sep: true }, { label: 'Close', icon: I.x, danger: true, action: () => WM.close(w.id) });
    showContextMenu(e.clientX, e.clientY, items);
    return;
  }
  const ic = e.target.closest && e.target.closest('.dicon');
  if (ic) {
    const def = DESKTOP_ICONS.find(x => x.id === ic.dataset.id); if (!def) return;
    e.preventDefault(); e.stopPropagation();
    showContextMenu(e.clientX, e.clientY, [
      { label: 'Open', icon: I.play, action: () => def.action() },
      { label: 'Rename', icon: I.edit, action: () => modalDialog({ title: 'Rename', label: 'Name', value: def.label, okText: 'Rename', onOk: v => {
        def.label = v; const labels = loadJSON('dayo_labels', {}); labels[def.id] = v; saveJSON('dayo_labels', labels); renderDesktopIcons();
      } }) },
      { label: 'Change picture…', icon: I.palette, action: () => pickIconPicture(def) },
      ...(loadJSON('dayo_iconimg', {})[def.id] ? [{ label: 'Reset picture', icon: I.refresh, action: () => { const m = loadJSON('dayo_iconimg', {}); delete m[def.id]; saveJSON('dayo_iconimg', m); renderDesktopIcons(); } }] : []),
      { label: def.id.startsWith('sc-') ? 'Delete shortcut' : 'Remove from desktop', icon: I.trash, danger: true, action: () => removeDesktopIcon(def) },
      { sep: true },
      { label: 'Arrange icons', icon: I.grid, action: arrangeIcons },
    ]);
    return;
  }
  const bg = e.target.closest && e.target.closest('#desktop');
  if (bg && (e.target.id === 'wallpaper' || e.target.id === 'icons' || e.target.id === 'desktop')) {
    e.preventDefault(); e.stopPropagation();
    showContextMenu(e.clientX, e.clientY, [
      { label: 'Refresh', icon: I.refresh, action: renderDesktopIcons },
      { label: 'New folder', icon: I.folder, action: () => { const n = fsNode(['Desktop']); let name = 'New folder', i = 2; while (n.children[name]) name = `New folder (${i++})`; n.children[name] = { type: 'folder', children: {} }; fsSave(); notify('Desktop', `Created "${name}"`, 'files'); } },
      { label: 'Create shortcut', icon: I.plus, action: () => showContextMenu(e.clientX, e.clientY, [
        { head: 'Create shortcut' },
        ...Object.values(APPS).sort((a, b) => a.name.localeCompare(b.name)).map(a => ({ label: a.name, icon: appIcon(a.id), action: () => createDesktopShortcut(a.id) })),
      ]) },
      { label: 'Arrange icons', icon: I.grid, action: arrangeIcons },
      { sep: true },
      { label: 'Personalize', icon: I.palette, action: () => openApp('settings', { page: 'personalization' }) },
      { label: 'About Dayo OS', icon: I.about, action: () => openApp('settings', { page: 'system' }) },
    ]);
  }
}, true);

function arrangeIcons() { iconPos = {}; saveJSON('dayo_iconpos', iconPos); renderDesktopIcons(); }
function createDesktopShortcut(appId) {
  const app = APPS[appId];
  if (!app) return;
  if (DESKTOP_ICONS.some(d => d.id === 'sc-' + appId)) {
    notify('Desktop', `A shortcut for ${app.name} is already on the desktop`, 'settings');
    return;
  }
  DESKTOP_ICONS.push({ id: 'sc-' + appId, label: app.name, icon: appId, action: () => openApp(appId) });
  saveShortcuts();
  renderDesktopIcons();
  notify('Desktop', `Shortcut created for ${app.name}`, 'settings');
}
function removeDesktopIcon(def) {
  const i = DESKTOP_ICONS.indexOf(def); if (i < 0) return;
  DESKTOP_ICONS.splice(i, 1);
  if (def.id.startsWith('sc-')) saveShortcuts();
  else { const hidden = loadJSON('dayo_hidden', []); if (!hidden.includes(def.id)) hidden.push(def.id); saveJSON('dayo_hidden', hidden); }
  renderDesktopIcons();
}
// Apply saved labels and hidden built-in icons
{
  const labels = loadJSON('dayo_labels', {});
  const hidden = loadJSON('dayo_hidden', []);
  DESKTOP_ICONS.forEach(d => { if (labels[d.id]) d.label = labels[d.id]; });
  for (let i = DESKTOP_ICONS.length - 1; i >= 0; i--) if (hidden.includes(DESKTOP_ICONS[i].id)) DESKTOP_ICONS.splice(i, 1);
}

// ---------- Dock reordering (drag a pinned app) ----------
let dockDrag = null, suppressDockClick = false;
dockEl.addEventListener('pointerdown', e => {
  const b = e.target.closest('[data-app]');
  if (!b || e.button !== 0) return;
  dockDrag = { id: b.dataset.app, x: e.clientX, y: e.clientY, moved: false };
});
document.addEventListener('pointermove', e => {
  if (!dockDrag) return;
  if (!dockDrag.moved) {
    if (Math.hypot(e.clientX - dockDrag.x, e.clientY - dockDrag.y) < 8 || !PINNED.includes(dockDrag.id)) return;
    dockDrag.moved = true;
  }
  const over = document.elementFromPoint(e.clientX, e.clientY);
  const tgt = over && over.closest && over.closest('#dock [data-app]');
  if (tgt && tgt.dataset.app !== dockDrag.id && PINNED.includes(tgt.dataset.app)) {
    const from = PINNED.indexOf(dockDrag.id), to = PINNED.indexOf(tgt.dataset.app);
    PINNED.splice(from, 1); PINNED.splice(to, 0, dockDrag.id);
    WM.renderTaskbar();
    const el = dockEl.querySelector(`[data-app="${dockDrag.id}"]`); if (el) el.classList.add('dragging');
  }
});
document.addEventListener('pointerup', () => {
  if (!dockDrag) return;
  if (dockDrag.moved) { savePinned(); suppressDockClick = true; WM.renderTaskbar(); }
  dockDrag = null;
});
dockEl.addEventListener('click', e => {
  if (suppressDockClick) { e.stopImmediatePropagation(); e.preventDefault(); suppressDockClick = false; }
}, true);

// ---------- Keep windows reachable after viewport changes ----------
function clampWindowsToViewport() {
  WM.wins.forEach(w => {
    if (w.closing || w.maximized || w.snapped) return;
    const el = w.el;
    const minW = Math.min(300, Math.max(240, innerWidth - 16));
    const minH = Math.min(190, Math.max(160, innerHeight - 90));
    const width = clamp(el.offsetWidth || 760, minW, Math.max(minW, innerWidth - 12));
    const height = clamp(el.offsetHeight || 520, minH, Math.max(minH, innerHeight - 56));
    const x = clamp(el.offsetLeft || 6, 6, Math.max(6, innerWidth - width - 6));
    const y = clamp(el.offsetTop || 6, 6, Math.max(6, innerHeight - height - 6));
    el.style.left = x + 'px';
    el.style.top = y + 'px';
    el.style.width = width + 'px';
    el.style.height = height + 'px';
  });
}
let _clampTimer = null;
window.addEventListener('resize', () => {
  clearTimeout(_clampTimer);
  _clampTimer = setTimeout(clampWindowsToViewport, 60);
});

// ---------- Full screen ----------
function toggleFullscreen() {
  const root = document.documentElement;
  if (!document.fullscreenElement) {
    const p = root.requestFullscreen && root.requestFullscreen();
    if (p && p.catch) p.catch(() => notify('Display', 'The browser did not allow full screen here. Try F11.', 'settings'));
  } else if (document.exitFullscreen) document.exitFullscreen();
}

// ---------- Keyboard: desktops, snapping, full screen ----------
function snapQuarter(id, corner) {
  const w = WM.wins.get(id); if (!w) return;
  const el = w.el;
  if (!w.prevRect) w.prevRect = { x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight };
  const tbH = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--tb-h')) || 0;
  const bottomRes = settings.taskbarPos === 'bottom' ? tbH : 0;
  const topRes = document.body.classList.contains('nav-dock') ? 28 : 0;
  const areaW = innerWidth, areaH = innerHeight - topRes - bottomRes;
  const top = corner[0] === 't', left = corner[1] === 'l';
  el.classList.remove('maximized');
  el.style.cssText = `left:${left ? 0 : areaW / 2}px;top:${top ? 0 : areaH / 2}px;width:${areaW / 2}px;height:${areaH / 2}px;z-index:${el.style.zIndex};`;
  w.maximized = false; w.snapped = corner;
  el.querySelector('.wc-max').innerHTML = I.square;
  WM.focus(id);
}
document.addEventListener('keydown', e => {
  if ($('#desktop').classList.contains('hidden')) return;
  const typing = e.target && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName));
  const activeW = WM.active ? WM.wins.get(WM.active) : null;
  if (settings.shortcutsEnabled === 'off') return;
  if (e.ctrlKey && e.altKey && !e.shiftKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
    e.preventDefault(); switchDesk(curDesk + (e.key === 'ArrowRight' ? 1 : -1)); return;
  }
  if (e.ctrlKey && e.altKey && /^[1-4]$/.test(e.key) && activeW) {
    e.preventDefault(); snapQuarter(activeW.id, ['tl', 'tr', 'bl', 'br'][+e.key - 1]); return;
  }
  if (e.ctrlKey && e.shiftKey && (e.key === 'F' || e.key === 'f')) { e.preventDefault(); toggleFullscreen(); return; }
  if (typing || !activeW || !e.ctrlKey || !e.shiftKey) return;
  if (e.key === 'ArrowLeft') { e.preventDefault(); WM.snap(activeW.id, 'left'); }
  else if (e.key === 'ArrowRight') { e.preventDefault(); WM.snap(activeW.id, 'right'); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); if (!activeW.maximized) WM.toggleMax(activeW.id); }
  else if (e.key === 'ArrowDown') { e.preventDefault(); if (activeW.maximized || activeW.snapped) WM.toggleMax(activeW.id); else WM.snap(activeW.id, 'bottom'); }
});

// ---------- Settings search ----------
function enhanceSettings(win) {
  const side = win.content.querySelector('.settings-sidebar');
  if (!side || side.querySelector('.set-search')) return;
  const wrap = document.createElement('div');
  wrap.className = 'set-search';
  wrap.innerHTML = '<input class="field" type="search" placeholder="Search settings" aria-label="Search settings">';
  side.insertBefore(wrap, side.firstChild);
  const input = wrap.querySelector('input');
  const items = [
    { t:'Accent colour', s:'Colour used across Dayo OS', page:'personalization' },
    { t:'Light or dark theme', s:'Theme', page:'personalization' },
    { t:'Wallpaper', s:'Choose a wallpaper or upload your own', page:'personalization' },
    { t:'Look', s:'macOS or WildOS style', page:'personalization' },
    { t:'Dock and taskbar', s:'Navigation, position, size, alignment and spacing', page:'personalization' },
    { t:'Visual presets', s:'Midnight Glass, Cyber Neon, Crystal and more', page:'personalization' },
    { t:'Keyboard shortcuts', s:'View, search and customize shortcuts', page:'shortcuts' },
    { t:'Motion', s:'System, full or reduced animation', page:'personalization' },
    { t:'Display', s:'Screen and layout', page:'system' },
    { t:'Storage', s:'Space used on this device', page:'system' },
    { t:'Wi-Fi', s:'Turn Wi-Fi simulation on or off', page:'system' },
    { t:'Reset Dayo OS', s:'Clear all data on this device', page:'system' },
    { t:'About Dayo OS', s:'Version and device name', page:'system' },
    { t:'Installed apps', s:'Applications on Dayo OS', page:'apps' },
  ];
  let list = null, hits = [];
  const close = () => { if (list) { list.remove(); list = null; } };
  input.addEventListener('input', () => {
    close();
    const q = input.value.trim().toLowerCase();
    if (!q) return;
    hits = items.filter(i => (i.t + ' ' + i.s).toLowerCase().includes(q));
    list = document.createElement('div');
    list.className = 'set-search-list';
    list.innerHTML = hits.length
      ? hits.map((h, i) => `<button data-i="${i}"><span>${esc(h.t)}</span><small>${esc(h.s)}</small></button>`).join('')
      : '<div style="padding:8px 10px;font-size:13px;color:var(--text-dim)">No matching settings</div>';
    wrap.appendChild(list);
    list.querySelectorAll('button').forEach(b => b.onclick = () => { const h = hits[+b.dataset.i]; win.openFile({ page: h.page }); input.value = ''; close(); });
  });
  input.addEventListener('keydown', e => { if (e.key === 'Escape') { input.value = ''; close(); } if (e.key === 'Enter' && hits[0]) { win.openFile({ page: hits[0].page }); input.value = ''; close(); } });
}
// Settings already open when this module loads (e.g. none at boot) — nothing to enhance yet.
