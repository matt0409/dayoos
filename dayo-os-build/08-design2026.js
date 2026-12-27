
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

/* ================= Phase 4: Personalization engine =================
   One centralized source of truth: settings + the token helpers below.
   applyPersonalization() runs at the end of every applySettings() call
   (see the nav wrapper) and pushes values into CSS variables / body
   classes / inline shell styles, so every compatible surface updates
   live without a reload. Imported themes are data only: token keys are
   allow-listed and every value must be a hex color. */
for (let i = WALLPAPERS.length - 1; i >= 0; i--) {
  if (WALLPAPERS.findIndex(w => w.id === WALLPAPERS[i].id) < i) WALLPAPERS.splice(i, 1);
}
WALLPAPERS.push(
  { id:'solid-midnight', name:'Midnight Solid' }, { id:'solid-white', name:'White Solid' },
  { id:'solid-black', name:'Black Solid' }, { id:'gradient-dayo', name:'Dayo Gradient' },
  { id:'gradient-dawn', name:'Dawn Gradient' },
);

const persStyle = document.createElement('style');
persStyle.textContent = `
.wallpaper-solid-midnight { background:#05091b; }
.wallpaper-solid-white { background:#f8fafc; }
.wallpaper-solid-black { background:#000; }
.wallpaper-gradient-dayo { background:linear-gradient(135deg,#05091b 0%,#087bff 55%,#35d8ff 85%,#a34bff 115%); }
.wallpaper-gradient-dawn { background:linear-gradient(180deg,#fef3c7 0%,#fda4af 45%,#a78bfa 100%); }
.wallpaper-custom { background:radial-gradient(900px 600px at 18% 8%, rgba(56,189,248,.35), transparent 60%), linear-gradient(135deg,#05091b 0%, #087bff 60%, #35d8ff 100%); }
.window { background:color-mix(in srgb, var(--window-bg) var(--win-opacity,100%), transparent); }
.window, .panel, #taskbar, #dock, #start-menu, #quick-settings, #notif-panel { border-color:color-mix(in srgb, var(--border) var(--border-intensity,100%), transparent); }
body.corners-square .window { border-radius:5px; }
body.corners-square .panel { border-radius:6px; }
body.shadow-none .window { box-shadow:none; }
body.shadow-soft .window { box-shadow:var(--shadow-sm); }
body.glass-off .panel, body.glass-off #taskbar, body.glass-off #dock, body.glass-off #menubar { backdrop-filter:none; -webkit-backdrop-filter:none; }
body.density-compact { --space-4:12px; --space-5:15px; --space-6:18px; }
body.density-compact .titlebar { height:37px; }
body.anim-subtle *, body.anim-subtle *::before, body.anim-subtle *::after { transition-duration:.06s !important; animation-duration:.06s !important; }
body.anim-off *, body.anim-off *::before, body.anim-off *::after { transition-duration:.01ms !important; animation-duration:.01ms !important; animation-iteration-count:1 !important; }
body[data-cursor="pointer"] { cursor:pointer; }
body[data-cursor="crosshair"] { cursor:crosshair; }
body[data-cursor="text"] { cursor:text; }
body[data-cursor="move"] { cursor:move; }
body[data-cursor="grab"] { cursor:grab; }
body.px-hover .btn-ghost:hover, body.px-hover .btn-primary:hover { transform:translateY(-1px); }
body.px-click .btn-ghost:active, body.px-click .btn-primary:active { transform:scale(.96); }
body.px-no-btnanim .tbtn, body.px-no-btnanim .btn-ghost, body.px-no-btnanim .btn-primary { transition:none; }
body.px-focus-strong :focus-visible { outline-width:3px; outline-offset:2px; }
body.icon-rounded .dicon-ic svg, body.icon-rounded .tb-app > svg, body.icon-rounded .dock-item > svg { border-radius:26%; overflow:hidden; }
body.icon-minimal .dicon-ic, body.icon-minimal .tb-app, body.icon-minimal .dock-item { filter:saturate(.55) contrast(.96); opacity:.94; }
body.icon-mono .dicon-ic, body.icon-mono .tb-app, body.icon-mono .dock-item { filter:grayscale(1) contrast(1.08); }
.app-custom-icon { width:100%; height:100%; object-fit:cover; border-radius:22%; display:block; }
.tb-app .app-custom-icon { width:calc(24px * var(--taskbar-icon-scale,1)); height:calc(24px * var(--taskbar-icon-scale,1)); }
.dock-item .app-custom-icon { width:calc(46px * var(--dock-icon-scale,1)); height:calc(46px * var(--dock-icon-scale,1)); }
.win-icon .app-custom-icon { width:20px; height:20px; border-radius:5px; }
body.dicon-size-small .dicon { width:76px; }
body.dicon-size-small .dicon-ic { width:36px; height:36px; }
body.dicon-size-large .dicon { width:104px; }
body.dicon-size-large .dicon-ic { width:56px; height:56px; }
.tb-app > svg { width:calc(24px * var(--taskbar-icon-scale,1)); height:calc(24px * var(--taskbar-icon-scale,1)); }
.dock-item > svg { width:calc(46px * var(--dock-icon-scale,1)); height:calc(46px * var(--dock-icon-scale,1)); }
body.tb-no-clock #clock-btn { display:none; }
body.tb-no-date #tray-date { display:none; }
body.tb-no-tray #tray-icons { display:none; }
body.tb-start-label #start-btn { width:auto; padding:0 10px; gap:6px; }
body.tb-start-accent #start-btn { background:var(--accent); border-radius:10px; }
body.tb-no-indicators .tb-dot { display:none; }
body.dock-no-indicators .dock-dot { display:none !important; }
body.dock-running-only .dock-item.active .dock-dot { background:var(--text-dim); }
body.dock-no-hover-anim .dock-item { transition:none; }
body.dock-no-hover-anim .dock-item:hover { transform:none; }
[data-taskbar-pos="top"] #taskbar { top:0; bottom:auto; border-top:none; border-bottom:1px solid var(--border); }
[data-taskbar-pos="top"] #windows { top:var(--tb-h); }
#lock-screen::after { content:''; position:absolute; inset:0; background:#000; opacity:var(--lock-dim,.25); pointer-events:none; }
.lock-clock, .lock-hint { z-index:1; }
body.lock-compact #lock-time { font-size:52px; }
body.lock-compact .lock-clock { top:12%; }
body.lock-date-hidden #lock-date { display:none; }
body.lock-accent .lock-hint { color:var(--accent-2); }
body.lock-accent #lock-time { text-shadow:0 4px 28px var(--accent); }
.chip.ok { color:var(--success); }
.chip.warn { color:var(--warning); }
.win-title { font-family:var(--font-title); }
.settings-page h2, .set-group > h3, .mc-title { font-family:var(--font-head); }
`;
document.head.appendChild(persStyle);

function normHex(v) {
  if (typeof v !== 'string') return null;
  const s = v.trim();
  if (/^#[0-9a-f]{6}$/i.test(s)) return s.toLowerCase();
  if (/^#[0-9a-f]{3}$/i.test(s)) return '#' + s.slice(1).split('').map(c => c + c).join('').toLowerCase();
  return null;
}
const THEME_TOKEN_KEYS = ['primary','secondary','accent','background','surface','window','border','text','muted','success','warning','error'];
const THEME_TOKEN_LABELS = { primary:'Primary color', secondary:'Secondary color', accent:'Accent color', background:'Background color', surface:'Surface color', window:'Window color', border:'Border color', text:'Text color', muted:'Muted text color', success:'Success color', warning:'Warning color', error:'Error color' };
const FONT_STACKS = {
  system:     { label:'Dayo Sans (system)', css:'"Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif' },
  rounded:    { label:'Rounded', css:'ui-rounded, "SF Pro Rounded", "Segoe UI", system-ui, sans-serif' },
  serif:      { label:'Serif', css:'Georgia, "Times New Roman", serif' },
  mono:       { label:'Monospace', css:'ui-monospace, "SF Mono", Menlo, Consolas, monospace' },
  accessible: { label:'Accessible', css:'Verdana, Tahoma, Arial, sans-serif' },
  classic:    { label:'Classic', css:'"Helvetica Neue", Helvetica, Arial, sans-serif' },
};
function numClamp(v, def, min, max) { const n = parseFloat(v); return isFinite(n) ? clamp(n, min, max) : def; }
function sanitizePersonalization() {
  const d = {
    appearance:'theme', corners:'rounded', shadowStyle:'default', glass:'on', winOpacity:100, blur:22,
    borderIntensity:100, density:'comfortable', animIntensity:80,
    iconStyle:'colorful', desktopIconSize:'standard', desktopIconGap:'standard',
    dockBlur:28, dockOpacity:100, dockRadius:'pill', dockIconScale:100, dockIndicators:'all', dockHoverAnim:'on',
    taskbarMaterial:'glass', taskbarOpacity:100, taskbarBlur:22, taskbarHeight:0, taskbarIconScale:100,
    showClock:'on', showDate:'on', showTray:'on', startStyle:'logo', taskbarIndicators:'on',
    fontUI:'system', fontTitle:'system', fontHead:'system', fontSize:14, fontWeight:400, lineHeight:1.45, letterSpacing:0,
    lockWallpaper:'match', lockClockStyle:'large', lockDate:'show', lockBlur:0, lockDim:25, lockAccent:'off',
    cursorStyle:'default', hoverLift:'off', clickFeedback:'on', focusStrong:'off', buttonAnim:'on',
    wallpaperFit:'fill', wallpaperSlideshow:'off', wallpaperRandom:'off',
  };
  for (const k in d) if (settings[k] === undefined) settings[k] = d[k];
  const seg = (k, vals, def) => { if (!vals.includes(settings[k])) settings[k] = def; };
  seg('appearance', ['theme','light','dark','system'], 'theme');
  seg('corners', ['rounded','square'], 'rounded');
  seg('shadowStyle', ['default','soft','none'], 'default');
  seg('glass', ['on','off'], 'on');
  seg('density', ['comfortable','compact'], 'comfortable');
  seg('iconStyle', ['colorful','rounded','minimal','mono'], 'colorful');
  seg('desktopIconSize', ['small','standard','large'], 'standard');
  seg('desktopIconGap', ['compact','standard','airy'], 'standard');
  seg('dockRadius', ['small','pill','large'], 'pill');
  seg('dockIndicators', ['all','running','off'], 'all');
  seg('dockHoverAnim', ['on','off'], 'on');
  seg('taskbarMaterial', ['glass','solid','minimal'], 'glass');
  seg('showClock', ['on','off'], 'on'); seg('showDate', ['on','off'], 'on'); seg('showTray', ['on','off'], 'on');
  seg('startStyle', ['logo','label','accent'], 'logo');
  seg('taskbarIndicators', ['on','off'], 'on');
  seg('fontUI', Object.keys(FONT_STACKS), 'system'); seg('fontTitle', Object.keys(FONT_STACKS), 'system'); seg('fontHead', Object.keys(FONT_STACKS), 'system');
  seg('lockWallpaper', ['match','midnight','dayo-blue','ocean','solid-midnight'], 'match');
  seg('lockClockStyle', ['large','compact'], 'large');
  seg('lockDate', ['show','hide'], 'show');
  seg('lockAccent', ['on','off'], 'off');
  seg('cursorStyle', ['default','pointer','crosshair','text','move','grab'], 'default');
  seg('hoverLift', ['on','off'], 'off'); seg('clickFeedback', ['on','off'], 'on');
  seg('focusStrong', ['on','off'], 'off'); seg('buttonAnim', ['on','off'], 'on');
  seg('wallpaperFit', ['fill','fit','stretch','center','tile'], 'fill');
  seg('wallpaperSlideshow', ['off','30s','2m','10m'], 'off');
  seg('wallpaperRandom', ['on','off'], 'off');
  settings.winOpacity = numClamp(settings.winOpacity, 100, 60, 100);
  settings.blur = numClamp(settings.blur, 22, 0, 36);
  settings.borderIntensity = numClamp(settings.borderIntensity, 100, 20, 100);
  settings.animIntensity = numClamp(settings.animIntensity, 80, 0, 100);
  settings.dockBlur = numClamp(settings.dockBlur, 28, 0, 36);
  settings.dockOpacity = numClamp(settings.dockOpacity, 100, 30, 100);
  settings.dockIconScale = numClamp(settings.dockIconScale, 100, 80, 125);
  settings.taskbarOpacity = numClamp(settings.taskbarOpacity, 100, 30, 100);
  settings.taskbarBlur = numClamp(settings.taskbarBlur, 22, 0, 36);
  settings.taskbarHeight = numClamp(settings.taskbarHeight, 0, 0, 76);
  settings.taskbarIconScale = numClamp(settings.taskbarIconScale, 100, 80, 130);
  settings.fontSize = numClamp(settings.fontSize, 14, 12, 17);
  settings.fontWeight = [400,500,600,700].includes(+settings.fontWeight) ? +settings.fontWeight : 400;
  settings.lineHeight = numClamp(settings.lineHeight, 1.45, 1.15, 1.8);
  settings.letterSpacing = Math.round(numClamp(settings.letterSpacing, 0, -0.02, 0.08) * 100) / 100;
  settings.lockBlur = numClamp(settings.lockBlur, 0, 0, 16);
  settings.lockDim = numClamp(settings.lockDim, 25, 0, 70);
  for (const k of ['favThemes','recentThemes','favWallpapers','recentWallpapers']) {
    if (!Array.isArray(settings[k])) settings[k] = [];
    settings[k] = settings[k].filter(x => typeof x === 'string').slice(0, 24);
  }
  if (!Array.isArray(settings.customThemes)) settings.customThemes = [];
  settings.customThemes = settings.customThemes.filter(t => t && typeof t.id === 'string' && t.tokens && typeof t.tokens === 'object').slice(0, 24);
  if (settings.preset === 'custom') {
    const ct = settings.customThemes.find(t => t.id === settings.customThemeId);
    if (!ct) settings.preset = settings.theme === 'dark' ? 'midnight-glass' : 'pure-light';
    else settings.themeTokens = ct.tokens;
  }
}
function builtinTheme(id) { return PRESETS.find(p => p.id === id) || null; }
function customThemeList() { if (!Array.isArray(settings.customThemes)) settings.customThemes = []; return settings.customThemes; }
function themeMode(t) { return (t && (t.mode || t.theme)) || 'dark'; }
function themeTokensOf(t) { return t && t.tokens ? { ...t.tokens } : {}; }
function getThemeById(id) { return builtinTheme(id) || customThemeList().find(t => t.id === id) || null; }
function currentTheme() {
  if (settings.preset === 'custom') return customThemeList().find(t => t.id === settings.customThemeId) || builtinTheme('midnight-glass');
  return builtinTheme(settings.preset) || builtinTheme('pure-light');
}
function themeBaseTokens(ct) {
  const b = builtinTheme(ct && ct.baseId) || builtinTheme(themeMode(ct) === 'dark' ? 'midnight-glass' : 'pure-light');
  return { ...b.tokens };
}
function rememberTheme(id) {
  settings.recentThemes = [id, ...(settings.recentThemes || []).filter(x => x !== id)].slice(0, 6);
}
function applyThemeById(id, silent) {
  const t = getThemeById(id); if (!t) return false;
  if (PRESET_IDS.includes(id)) {
    settings.preset = id; settings.theme = t.theme; settings.accent = t.tokens.primary;
    settings.wallpaper = t.wallpaper; settings.appearance = 'theme';
    delete settings.customThemeId; delete settings.themeTokens;
  } else {
    settings.preset = 'custom'; settings.customThemeId = id;
    settings.theme = themeMode(t); settings.themeTokens = { ...t.tokens };
    settings.accent = t.tokens.primary; settings.appearance = 'theme';
    if (t.wallpaper) settings.wallpaper = t.wallpaper;
  }
  rememberTheme(id);
  applySettings();
  if (!silent) notify('Theme Studio', `Applied "${t.name}".`, 'themestudio');
  return true;
}
function ensureEditableTheme() {
  if (settings.preset === 'custom') {
    const ct = customThemeList().find(t => t.id === settings.customThemeId);
    if (ct) return ct;
  }
  const base = currentTheme();
  const ct = { id:'custom-' + uid(), name: base.name + ' (custom)', mode: themeMode(base), wallpaper: base.wallpaper, tokens: { ...themeTokensOf(base) }, baseId: PRESET_IDS.includes(base.id) ? base.id : (base.baseId || null), builtin:false };
  customThemeList().push(ct);
  if (customThemeList().length > 24) customThemeList().shift();
  settings.preset = 'custom'; settings.customThemeId = ct.id;
  settings.themeTokens = { ...ct.tokens }; settings.theme = ct.mode;
  return ct;
}
function setThemeToken(key, value) {
  const hex = normHex(value);
  if (!hex || !THEME_TOKEN_KEYS.includes(key)) return false;
  const ct = ensureEditableTheme();
  ct.tokens[key] = hex; settings.themeTokens = { ...ct.tokens };
  if (key === 'primary') settings.accent = hex;
  applySettings();
  return true;
}
function duplicateTheme(id) {
  const t = getThemeById(id); if (!t) return null;
  const ct = { id:'custom-' + uid(), name: uniqueThemeName(t.name + ' copy'), mode: themeMode(t), wallpaper: t.wallpaper, tokens: themeTokensOf(t), baseId: PRESET_IDS.includes(id) ? id : (t.baseId || null), builtin:false };
  customThemeList().push(ct);
  applySettings();
  return ct;
}
function uniqueThemeName(name) {
  const names = new Set([...PRESETS.map(p => p.name), ...customThemeList().map(t => t.name)]);
  let out = name, i = 2;
  while (names.has(out)) out = name + ' ' + (i++);
  return out.slice(0, 40);
}
function renameTheme(id, name) {
  const ct = customThemeList().find(t => t.id === id); if (!ct) return false;
  ct.name = String(name || '').trim().slice(0, 40) || ct.name;
  applySettings();
  return true;
}
function deleteCustomTheme(id) {
  const i = customThemeList().findIndex(t => t.id === id); if (i < 0) return false;
  const was = settings.preset === 'custom' && settings.customThemeId === id;
  customThemeList().splice(i, 1);
  settings.favThemes = (settings.favThemes || []).filter(x => x !== id);
  settings.recentThemes = (settings.recentThemes || []).filter(x => x !== id);
  if (was) applyThemeById('midnight-glass', true); else applySettings();
  return true;
}
function validateThemeImport(obj) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw new Error('Theme file must be a JSON object.');
  if (obj.format !== 'dayo-theme') throw new Error('Not a Dayo theme file (format must be "dayo-theme").');
  if (obj.version !== 1) throw new Error('Unsupported theme version.');
  if (typeof obj.name !== 'string' || !obj.name.trim() || obj.name.length > 40) throw new Error('Theme name must be 1-40 characters.');
  if (obj.mode !== undefined && obj.mode !== 'light' && obj.mode !== 'dark') throw new Error('mode must be "light" or "dark".');
  const mode = obj.mode === 'light' ? 'light' : 'dark';
  const base = builtinTheme(mode === 'dark' ? 'midnight-glass' : 'pure-light');
  const tokens = {};
  const src = obj.tokens || {};
  if (typeof src !== 'object' || Array.isArray(src)) throw new Error('tokens must be an object.');
  for (const k of Object.keys(src)) {
    if (!THEME_TOKEN_KEYS.includes(k)) throw new Error('Unsupported token: ' + k);
    const v = normHex(src[k]);
    if (!v) throw new Error('Invalid color for ' + k + ': only #rgb/#rrggbb hex is allowed.');
    tokens[k] = v;
  }
  if (obj.wallpaper !== undefined && !WALLPAPERS.some(w => w.id === obj.wallpaper)) throw new Error('Unknown wallpaper id.');
  return { id:'custom-' + uid(), name: obj.name.trim(), mode, wallpaper: obj.wallpaper || base.wallpaper, tokens:{ ...base.tokens, ...tokens }, baseId: base.id, builtin:false };
}
function importThemeObject(obj) {
  const t = validateThemeImport(obj);
  t.name = uniqueThemeName(t.name);
  customThemeList().push(t);
  applyThemeById(t.id, true);
  return t;
}
async function importThemeFile(file) {
  if (!file) throw new Error('No file chosen.');
  if (file.size > 256 * 1024) throw new Error('Theme file is too large (max 256 KB).');
  let obj;
  try { obj = JSON.parse(await file.text()); } catch (e) { throw new Error('That file is not valid JSON.'); }
  return importThemeObject(obj);
}
function exportThemeById(id) {
  const t = getThemeById(id); if (!t) return;
  const payload = { format:'dayo-theme', version:1, name:t.name, mode:themeMode(t), wallpaper:t.wallpaper, tokens:themeTokensOf(t) };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type:'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = t.name.toLowerCase().replace(/[^a-z0-9]+/g, '-') + '.dayo-theme.json';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
const PERS_KEYS = ['appearance','corners','shadowStyle','glass','winOpacity','blur','borderIntensity','density','animIntensity','iconStyle','desktopIconSize','desktopIconGap','dockBlur','dockOpacity','dockRadius','dockIconScale','dockIndicators','dockHoverAnim','taskbarMaterial','taskbarOpacity','taskbarBlur','taskbarHeight','taskbarIconScale','showClock','showDate','showTray','startStyle','taskbarIndicators','fontUI','fontTitle','fontHead','fontSize','fontWeight','lineHeight','letterSpacing','lockWallpaper','lockClockStyle','lockDate','lockBlur','lockDim','lockAccent','cursorStyle','hoverLift','clickFeedback','focusStrong','buttonAnim','wallpaperFit','wallpaperSlideshow','wallpaperRandom'];
function resetPersonalization() {
  for (const k of PERS_KEYS) delete settings[k];
  delete settings.customThemeId; delete settings.themeTokens;
  settings.preset = 'midnight-glass'; settings.theme = 'dark';
  settings.accent = '#087bff'; settings.wallpaper = 'aurora'; settings.appearance = 'theme';
  const bm = builtinTheme('midnight-glass');
  if (bm) settings.accent = bm.tokens.primary;
  sanitizePersonalization();
  applySettings();
}
/* ---- Custom wallpaper library (IndexedDB on this device, like custom_wp) ---- */
let customWallpapers = [];
function saveCustomWallpapers() { try { IDB.set('custom_wps', customWallpapers).catch(() => {}); } catch (e) { /* storage unavailable */ } }
IDB.get('custom_wps').then(v => {
  if (Array.isArray(v)) customWallpapers = v.filter(w => w && typeof w.url === 'string' && w.url.startsWith('data:image/')).slice(0, 12);
  if (!customWallpapers.length && typeof customWP === 'string' && customWP) {
    customWallpapers = [{ id:'custom-main', name:'My wallpaper', url:customWP }];
    saveCustomWallpapers();
  }
}).catch(() => {});
function wallpaperEntries() {
  const seen = new Set(); const out = [];
  for (const w of WALLPAPERS) { if (seen.has(w.id)) continue; seen.add(w.id); out.push({ id:w.id, name:w.name, kind:'builtin' }); }
  for (const w of customWallpapers) out.push({ id:'lib:' + w.id, name:w.name, kind:'custom', url:w.url, libId:w.id });
  return out;
}
function rememberWallpaper(id) {
  settings.recentWallpapers = [id, ...(settings.recentWallpapers || []).filter(x => x !== id)].slice(0, 8);
}
function setActiveWallpaper(entryId) {
  if (entryId.startsWith('lib:')) {
    const item = customWallpapers.find(w => w.id === entryId.slice(4));
    if (!item) return false;
    customWP = item.url; settings.customWallpaperId = item.id; settings.wallpaper = 'custom';
  } else {
    if (!WALLPAPERS.some(w => w.id === entryId)) return false;
    settings.wallpaper = entryId; delete settings.customWallpaperId;
  }
  rememberWallpaper(entryId);
  applySettings();
  return true;
}
function addCustomWallpaper(url, name) {
  const item = { id:'wp-' + uid(), name: (name || 'My wallpaper').slice(0, 40), url };
  customWallpapers.unshift(item);
  customWallpapers = customWallpapers.slice(0, 12);
  saveCustomWallpapers();
  return item;
}
function removeCustomWallpaper(id) {
  const i = customWallpapers.findIndex(w => w.id === id); if (i < 0) return false;
  const was = settings.wallpaper === 'custom' && settings.customWallpaperId === id;
  customWallpapers.splice(i, 1);
  saveCustomWallpapers();
  settings.favWallpapers = (settings.favWallpapers || []).filter(x => x !== 'lib:' + id);
  settings.recentWallpapers = (settings.recentWallpapers || []).filter(x => x !== 'lib:' + id);
  if (was) {
    if (customWallpapers.length) { customWP = customWallpapers[0].url; settings.customWallpaperId = customWallpapers[0].id; rememberWallpaper('lib:' + customWallpapers[0].id); }
    else { customWP = null; settings.wallpaper = 'aurora'; delete settings.customWallpaperId; }
  }
  applySettings();
  return true;
}
let wpSlideTimer = 0;
function restartWallpaperSlideshow() {
  const mode = settings.wallpaperSlideshow || 'off';
  clearInterval(wpSlideTimer); wpSlideTimer = 0;
  if (mode === 'off') return;
  const ms = mode === '30s' ? 30000 : mode === '2m' ? 120000 : 600000;
  wpSlideTimer = setInterval(() => {
    const pool = wallpaperEntries();
    if (pool.length < 2) return;
    const cur = settings.wallpaper === 'custom' ? 'lib:' + settings.customWallpaperId : settings.wallpaper;
    let pick;
    if (settings.wallpaperRandom === 'on') {
      do { pick = pool[Math.floor(Math.random() * pool.length)]; } while (pick.id === cur);
    } else {
      const i = pool.findIndex(p => p.id === cur);
      pick = pool[((i < 0 ? 0 : i) + 1) % pool.length];
    }
    setActiveWallpaper(pick.id);
  }, ms);
}
const THEME_INLINE_VARS = ['--accent','--accent-2','--accent-3','--accent-soft','--text','--text-dim','--text-faint','--window-bg','--window-bg-translucent','--panel-bg','--taskbar-bg','--sidebar-bg','--input-bg','--hover','--active','--focus-ring','--app-bg','--success','--warning','--error'];
function applyThemeTokens(root) {
  for (const v of THEME_INLINE_VARS) root.style.removeProperty(v);
  const tok = themeTokensOf(currentTheme());
  if (tok.success) root.style.setProperty('--success', tok.success);
  if (tok.warning) root.style.setProperty('--warning', tok.warning);
  if (tok.error) root.style.setProperty('--error', tok.error);
  if (tok.background) root.style.setProperty('--app-bg', tok.background);
  if (settings.preset === 'custom' && settings.themeTokens) {
    const ct = settings.themeTokens;
    root.style.setProperty('--accent', ct.primary);
    root.style.setProperty('--accent-2', ct.secondary);
    root.style.setProperty('--accent-3', ct.accent);
    root.style.setProperty('--accent-soft', hexToRgba(ct.primary, 0.14));
    root.style.setProperty('--focus-ring', hexToRgba(ct.primary, 0.55));
    root.style.setProperty('--text', ct.text);
    root.style.setProperty('--text-dim', ct.muted);
    root.style.setProperty('--text-faint', hexToRgba(ct.muted, 0.72));
    root.style.setProperty('--window-bg', ct.window);
    root.style.setProperty('--window-bg-translucent', hexToRgba(ct.window, 0.82));
    root.style.setProperty('--panel-bg', hexToRgba(ct.surface, 0.88));
    root.style.setProperty('--taskbar-bg', hexToRgba(ct.surface, 0.8));
    root.style.setProperty('--sidebar-bg', hexToRgba(ct.secondary, 0.07));
    root.style.setProperty('--input-bg', hexToRgba(ct.text, 0.08));
    root.style.setProperty('--hover', hexToRgba(ct.secondary, 0.1));
    root.style.setProperty('--active', hexToRgba(ct.primary, 0.16));
  }
}
function applyPersonalization() {
  sanitizePersonalization();
  const root = document.documentElement, body = document.body;
  let eff = settings.theme === 'dark' ? 'dark' : 'light';
  if (settings.appearance === 'light' || settings.appearance === 'dark') eff = settings.appearance;
  else if (settings.appearance === 'system') eff = (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  settings.theme = eff;
  if (settings.appearance !== 'theme' && settings.preset !== 'custom') {
    const p = builtinTheme(settings.preset);
    if (p && p.theme !== eff) {
      settings.preset = eff === 'dark' ? 'midnight-glass' : 'pure-light';
      const np = builtinTheme(settings.preset);
      if (np) settings.accent = np.tokens.primary;
    }
  }
  root.dataset.theme = eff; root.dataset.preset = settings.preset;
  body.dataset.preset = settings.preset;
  applyThemeTokens(root);
  root.style.setProperty('--font-ui', (FONT_STACKS[settings.fontUI] || FONT_STACKS.system).css);
  root.style.setProperty('--font-title', (FONT_STACKS[settings.fontTitle] || FONT_STACKS.system).css);
  root.style.setProperty('--font-head', (FONT_STACKS[settings.fontHead] || FONT_STACKS.system).css);
  root.style.setProperty('--ui-font-size', settings.fontSize + 'px');
  root.style.setProperty('--ui-weight', String(settings.fontWeight));
  root.style.setProperty('--line-height', String(settings.lineHeight));
  root.style.setProperty('--letter-spacing', settings.letterSpacing + 'em');
  root.style.setProperty('--glass-blur', (settings.glass === 'off' ? 0 : settings.blur) + 'px');
  root.style.setProperty('--win-opacity', settings.winOpacity + '%');
  root.style.setProperty('--border-intensity', settings.borderIntensity + '%');
  root.style.setProperty('--lock-dim', (settings.lockDim / 100).toFixed(2));
  body.classList.toggle('corners-square', settings.corners === 'square');
  body.classList.toggle('shadow-none', settings.shadowStyle === 'none');
  body.classList.toggle('shadow-soft', settings.shadowStyle === 'soft');
  body.classList.toggle('glass-off', settings.glass === 'off');
  body.classList.toggle('density-compact', settings.density === 'compact');
  body.classList.toggle('anim-subtle', settings.animIntensity >= 35 && settings.animIntensity < 75);
  body.classList.toggle('anim-off', settings.animIntensity < 35);
  body.classList.toggle('icon-rounded', settings.iconStyle === 'rounded');
  body.classList.toggle('icon-minimal', settings.iconStyle === 'minimal');
  body.classList.toggle('icon-mono', settings.iconStyle === 'mono');
  body.classList.toggle('dicon-size-small', settings.desktopIconSize === 'small');
  body.classList.toggle('dicon-size-large', settings.desktopIconSize === 'large');
  body.classList.toggle('tb-no-clock', settings.showClock === 'off');
  body.classList.toggle('tb-no-date', settings.showDate === 'off');
  body.classList.toggle('tb-no-tray', settings.showTray === 'off');
  body.classList.toggle('tb-no-indicators', settings.taskbarIndicators === 'off');
  body.classList.toggle('dock-no-indicators', settings.dockIndicators === 'off');
  body.classList.toggle('dock-running-only', settings.dockIndicators === 'running');
  body.classList.toggle('dock-no-hover-anim', settings.dockHoverAnim === 'off');
  body.classList.toggle('px-hover', settings.hoverLift === 'on');
  body.classList.toggle('px-click', settings.clickFeedback === 'on');
  body.classList.toggle('px-no-btnanim', settings.buttonAnim === 'off');
  body.classList.toggle('px-focus-strong', settings.focusStrong === 'on');
  body.dataset.cursor = settings.cursorStyle || 'default';
  body.classList.toggle('lock-compact', settings.lockClockStyle === 'compact');
  body.classList.toggle('lock-date-hidden', settings.lockDate === 'hide');
  body.classList.toggle('lock-accent', settings.lockAccent === 'on');
  const dockLook = (settings.look || 'wildos') === 'macos';
  if (!dockLook) {
    const h = settings.taskbarHeight > 0 ? settings.taskbarHeight : ({ small:40, medium:48, large:58 }[settings.taskbarSize] || 48);
    root.style.setProperty('--tb-h', h + 'px');
    root.style.setProperty('--tb-icon', Math.round(h * 0.78) + 'px');
  }
  root.style.setProperty('--taskbar-icon-scale', settings.taskbarIconScale / 100);
  root.style.setProperty('--dock-icon-scale', settings.dockIconScale / 100);
  if (dockEl) {
    const mat = settings.dockMaterial || 'glass';
    const op = mat === 'minimal' ? 0 : settings.dockOpacity;
    dockEl.style.background = `color-mix(in srgb, var(--panel-bg) ${op}%, transparent)`;
    const db = mat === 'minimal' ? 0 : settings.dockBlur;
    const blurCss = db ? `blur(${db}px) saturate(1.5)` : 'none';
    dockEl.style.backdropFilter = blurCss; dockEl.style.webkitBackdropFilter = blurCss;
    dockEl.style.borderRadius = settings.dockRadius === 'small' ? '12px' : settings.dockRadius === 'large' ? '30px' : '22px';
    dockEl.style.borderColor = mat === 'minimal' ? 'transparent' : '';
  }
  const tb = $('#taskbar');
  if (tb) {
    const tm = settings.taskbarMaterial || 'glass';
    tb.style.background = tm === 'minimal' ? 'transparent' : `color-mix(in srgb, var(--taskbar-bg) ${tm === 'solid' ? 100 : settings.taskbarOpacity}%, transparent)`;
    const tbl = tm === 'minimal' ? 0 : settings.taskbarBlur;
    const tblCss = tbl ? `blur(${tbl}px) saturate(1.5)` : 'none';
    tb.style.backdropFilter = tblCss; tb.style.webkitBackdropFilter = tblCss;
    tb.style.borderColor = tm === 'minimal' ? 'transparent' : '';
  }
  const sb = $('#start-btn');
  if (sb) {
    const v = settings.startStyle || 'logo';
    if (sb.dataset.pxVariant !== v) {
      sb.dataset.pxVariant = v;
      sb.innerHTML = logoSvg() + (v === 'label' ? '<span>Start</span>' : '');
    }
  }
  body.classList.toggle('tb-start-label', settings.startStyle === 'label');
  body.classList.toggle('tb-start-accent', settings.startStyle === 'accent');
  const lw = $('#lock-wallpaper');
  if (lw) {
    if (settings.lockWallpaper && settings.lockWallpaper !== 'match' && settings.wallpaper !== 'custom') {
      lw.className = 'lock-wallpaper wallpaper-' + settings.lockWallpaper;
      lw.style.backgroundImage = '';
    }
    lw.style.filter = settings.lockBlur ? `blur(${settings.lockBlur}px)` : '';
  }
  restartWallpaperSlideshow();
}
if (window.matchMedia) {
  try {
    const mq = matchMedia('(prefers-color-scheme: dark)');
    const onScheme = () => { if (settings.appearance === 'system') applySettings(); };
    if (mq.addEventListener) mq.addEventListener('change', onScheme);
    else if (mq.addListener) mq.addListener(onScheme);
  } catch (e) { /* system scheme unavailable */ }
}

// ---------- Motion + custom wallpaper ----------
let customWP = null;
function motionReduced() {
  if (settings.motion === 'reduced') return true;
  if (settings.animIntensity != null && +settings.animIntensity < 35) return true;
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
  const fitMap = { fill:['cover','no-repeat','center'], fit:['contain','no-repeat','center'], stretch:['100% 100%','no-repeat','center'], center:['auto','no-repeat','center'], tile:['auto','repeat','left top'] };
  const fit = fitMap[settings.wallpaperFit] || fitMap.fill;
  const setImg = el => { if (!el) return; el.style.backgroundImage = `url("${customWP}")`; el.style.backgroundSize = fit[0]; el.style.backgroundRepeat = fit[1]; el.style.backgroundPosition = fit[2]; };
  const clearImg = el => { if (!el) return; el.style.backgroundImage = ''; el.style.backgroundSize = ''; el.style.backgroundRepeat = ''; el.style.backgroundPosition = ''; };
  if (settings.wallpaper === 'custom' && customWP) {
    wp.className = '';
    setImg(wp);
    const lwp = $('#login-wallpaper'); if (lwp) { lwp.className = 'login-wallpaper'; setImg(lwp); }
    const lkw = $('#lock-wallpaper'); if (lkw) { lkw.className = 'lock-wallpaper'; setImg(lkw); }
  } else {
    clearImg(wp); clearImg($('#login-wallpaper')); clearImg($('#lock-wallpaper'));
  }
  applyPersonalization();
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
