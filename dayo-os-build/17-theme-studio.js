
/* ================================================================
   Dayo OS — Theme Studio (Phase 4). The dedicated personalization
   app. Every control writes through the Phase 4 engine in
   08-design2026.js (applySettings), so changes are live, persisted
   with the existing synced settings store, and inherited by all
   apps. Imported themes are validated data only — never code.
   ================================================================ */

GLYPH.palette = '<path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-.9-.7-1.3-.7-2.2 0-1 .8-1.6 1.9-1.6H17a4 4 0 0 0 4-4c0-4.7-4-8.5-9-8.5z"/><circle cx="7.5" cy="10.5" r="1.1" fill="#fff" stroke="none"/><circle cx="12" cy="7.5" r="1.1" fill="#fff" stroke="none"/><circle cx="16.5" cy="10.5" r="1.1" fill="#fff" stroke="none"/>';
APP_ICONS.themestudio = appIconSvg('#a34bff', '#087bff', GLYPH.palette, 'g_themestudio');
if (!DESKTOP_ICONS.some(d => d.id === 'themestudio')) {
  DESKTOP_ICONS.push({ id:'themestudio', label:'Theme Studio', icon:'themestudio', action:() => openApp('themestudio') });
}

const TS_PALETTES = ['#087bff','#35d8ff','#a34bff','#7c3aed','#db2777','#dc2626','#ea580c','#d97706','#16a34a','#0f766e','#0891b2','#05091b','#667085','#cbd5e1'];

const tsStyle = document.createElement('style');
tsStyle.textContent = `
.ts-layout { display:flex; height:100%; min-height:0; }
.ts-side { width:196px; flex:none; border-right:1px solid var(--border); padding:12px; display:flex; flex-direction:column; gap:4px; background:var(--sidebar-bg); overflow:auto; }
.ts-side-btn { display:flex; align-items:center; gap:9px; padding:9px 10px; border-radius:9px; font-size:13.5px; text-align:left; color:var(--text-dim); }
.ts-side-btn svg { width:18px; height:18px; flex:none; }
.ts-side-btn:hover { background:var(--hover); color:var(--text); }
.ts-side-btn.active { background:var(--active); color:var(--text); font-weight:600; }
.ts-main { flex:1; min-width:0; overflow:auto; padding:20px 22px; }
.ts-main h2 { font-size:20px; margin-bottom:4px; font-family:var(--font-head); }
.ts-row { display:flex; align-items:center; gap:12px; margin:10px 0; flex-wrap:wrap; }
.ts-lab { width:186px; flex:none; font-size:13.5px; color:var(--text-dim); }
.ts-seg { margin:0; }
.ts-range { flex:1; min-width:140px; max-width:320px; accent-color:var(--accent); }
.ts-val { width:66px; font-size:12.5px; color:var(--text-dim); font-variant-numeric:tabular-nums; }
.ts-theme-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(212px,1fr)); gap:14px; margin:12px 0 20px; }
.ts-theme-card { border:1px solid var(--border); border-radius:14px; padding:12px; background:var(--panel-bg); }
.ts-theme-card.active { border-color:var(--accent); box-shadow:0 0 0 3px var(--accent-soft); }
.ts-theme-prev { height:74px; border-radius:10px; position:relative; overflow:hidden; margin-bottom:10px; }
.ts-theme-win { position:absolute; inset:14px 18px; border:1px solid; border-radius:8px; padding:6px; }
.ts-theme-win span { display:block; width:34px; height:7px; border-radius:4px; }
.ts-theme-name { font-weight:600; font-size:14px; display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
.ts-theme-desc { font-size:12px; color:var(--text-dim); min-height:30px; margin:2px 0; }
.ts-theme-meta { font-size:11.5px; color:var(--text-faint); margin-bottom:8px; }
.ts-chip { font-size:10px; padding:2px 7px; border-radius:999px; background:var(--accent-soft); color:var(--accent); font-weight:600; }
.ts-rowbtns { display:flex; gap:6px; flex-wrap:wrap; align-items:center; }
.ts-rowbtns .tbtn { border:1px solid var(--border); border-radius:8px; padding:5px 10px; font-size:12.5px; background:var(--input-bg); }
.ts-rowbtns .tbtn:disabled { opacity:.55; cursor:default; }
.ts-fav-on { color:var(--warning) !important; }
.ts-danger { color:var(--error); }
.ts-sec { font-size:15px; margin:18px 0 4px; }
.ts-editor-head { display:flex; justify-content:space-between; gap:12px; align-items:center; flex-wrap:wrap; margin-bottom:14px; }
.ts-cur-name { font-size:16px; font-weight:700; }
.ts-muted { color:var(--text-dim); font-size:12.5px; line-height:1.55; }
.ts-editor-grid { display:grid; grid-template-columns:minmax(300px,1fr) minmax(280px,1fr); gap:20px; align-items:start; }
.ts-token-row { display:flex; align-items:center; gap:8px; margin:8px 0; }
.ts-token-row label { width:128px; flex:none; font-size:13px; color:var(--text-dim); }
.ts-token-row input[type="color"] { width:44px; height:32px; border:1px solid var(--border); border-radius:8px; background:none; padding:2px; cursor:pointer; flex:none; }
.ts-hex { width:98px; font-family:ui-monospace, Menlo, Consolas, monospace; font-size:12.5px; flex:none; }
.ts-token-row .tbtn { border:1px solid var(--border); border-radius:8px; width:32px; height:32px; flex:none; }
.ts-palette { display:flex; gap:6px; flex-wrap:wrap; }
.ts-pal { width:30px; height:30px; border-radius:8px; border:1px solid var(--border); cursor:pointer; flex:none; }
.ts-preview { border-radius:16px; border:1px solid var(--border); padding:22px; min-height:300px; }
.ts-pv-win { border:1px solid; border-radius:12px; overflow:hidden; }
.ts-pv-bar { display:flex; align-items:center; gap:8px; padding:9px 12px; border-bottom:1px solid; }
.ts-pv-dot { width:10px; height:10px; border-radius:50%; flex:none; }
.ts-pv-title { font-size:13px; font-weight:600; }
.ts-pv-body { padding:14px; font-size:13px; }
.ts-pv-btn { background:var(--accent); color:#fff; padding:6px 12px; border-radius:8px; font-size:12px; display:inline-block; }
.ts-pv-btn2 { border:1px solid; padding:6px 12px; border-radius:8px; font-size:12px; display:inline-block; }
.ts-pv-dock { margin:18px auto 0; width:fit-content; display:flex; gap:8px; padding:8px 12px; border:1px solid; border-radius:16px; }
.ts-pv-dock span { width:26px; height:26px; border-radius:8px; display:block; }
.ts-wp-preview { position:relative; height:170px; border-radius:16px; overflow:hidden; border:1px solid var(--border); margin:12px 0; background:var(--input-bg); }
.ts-wp-preview img { width:100%; height:100%; object-fit:cover; display:block; }
.ts-wp-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(152px,1fr)); gap:12px; margin:10px 0 18px; }
.ts-wp-card { border:1px solid var(--border); border-radius:12px; overflow:hidden; background:var(--panel-bg); cursor:pointer; }
.ts-wp-card.active { border-color:var(--accent); box-shadow:0 0 0 3px var(--accent-soft); }
.ts-wp-thumb { height:82px; position:relative; }
.ts-wp-thumb img { width:100%; height:100%; object-fit:cover; display:block; }
.ts-wp-meta { display:flex; align-items:center; gap:4px; padding:6px 8px; font-size:12px; }
.ts-wp-name { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ts-wp-meta .tbtn { flex:none; padding:3px 6px; border-radius:6px; font-size:12px; }
.ts-app-row { display:flex; align-items:center; gap:10px; padding:7px 0; border-bottom:1px solid var(--border); }
.ts-appic { width:34px; height:34px; flex:none; }
.ts-appic svg, .ts-appic img { width:100%; height:100%; }
.ts-flex { flex:1; min-width:0; font-size:13.5px; }
.ts-sel { min-width:220px; max-width:100%; }
.ts-fontsample { border:1px solid var(--border); border-radius:14px; padding:18px; margin:14px 0; background:var(--panel-bg); overflow:hidden; }
.ts-lockprev { position:relative; height:180px; border-radius:16px; overflow:hidden; border:1px solid var(--border); margin:12px 0; color:#fff; text-align:center; }
.ts-lockprev img { width:100%; height:100%; object-fit:cover; display:block; }
.ts-lockprev .ts-locktime { position:absolute; left:0; right:0; font-weight:200; text-shadow:0 4px 24px rgba(0,0,0,.45); z-index:1; }
.ts-lockprev .ts-lockdate { position:absolute; left:0; right:0; text-shadow:0 1px 6px rgba(0,0,0,.4); z-index:1; }
@media (max-width:760px) {
  .ts-layout { flex-direction:column; }
  .ts-side { width:auto; flex-direction:row; overflow-x:auto; border-right:none; border-bottom:1px solid var(--border); }
  .ts-side-btn { white-space:nowrap; }
  .ts-editor-grid { grid-template-columns:1fr; }
  .ts-lab { width:132px; }
}
`;
document.head.appendChild(tsStyle);

function tsFmtVal(k, v) {
  if (k === 'taskbarHeight') return +v === 0 ? 'Auto' : Math.round(v) + 'px';
  if (k === 'fontSize') return v + 'px';
  if (k === 'letterSpacing') return (+v).toFixed(2) + 'em';
  if (k === 'lineHeight') return (+v).toFixed(2);
  if (['winOpacity','borderIntensity','dockOpacity','taskbarOpacity','dockIconScale','taskbarIconScale','animIntensity','lockDim'].includes(k)) return Math.round(v) + '%';
  if (['blur','dockBlur','taskbarBlur','lockBlur'].includes(k)) return Math.round(v) + 'px';
  return v;
}
function tsRefreshAppSurfaces() {
  renderDesktopIcons();
  if (WM) WM.renderTaskbar();
  if (typeof renderDock === 'function') renderDock();
  if (typeof renderMenubar === 'function') renderMenubar();
  const sm = $('#start-menu');
  if (sm && !sm.classList.contains('hidden') && typeof renderStartMenu === 'function') renderStartMenu();
}

registerApp('themestudio', {
  name:'Theme Studio', width:1020, height:660, single:true,
  render(body, win) {
    const D = win.data;
    D.tab = D.tab || 'gallery';
    body.innerHTML = `
      <div class="ts-layout">
        <aside class="ts-side" aria-label="Theme Studio sections">
          <button class="ts-side-btn" data-tab="gallery">${I.palette}<span>Theme Gallery</span></button>
          <button class="ts-side-btn" data-tab="editor">${I.edit}<span>Theme Editor</span></button>
          <button class="ts-side-btn" data-tab="appearance">${I.sun}<span>Appearance</span></button>
          <button class="ts-side-btn" data-tab="wallpaper">${I.image}<span>Wallpapers</span></button>
          <button class="ts-side-btn" data-tab="shell">${I.pc}<span>Dock &amp; Taskbar</span></button>
          <button class="ts-side-btn" data-tab="icons">${I.grid}<span>Icons</span></button>
          <button class="ts-side-btn" data-tab="type">${I.bold}<span>Typography</span></button>
          <button class="ts-side-btn" data-tab="lock">${I.lock}<span>Lock &amp; Cursor</span></button>
        </aside>
        <main class="ts-main"></main>
      </div>`;
    const main = body.querySelector('.ts-main');
    const segRow = (key, label, opts, current) => {
      const cur = current !== undefined ? current : settings[key];
      return `<div class="ts-row"><span class="ts-lab">${label}</span><div class="seg ts-seg" data-set="${key}" role="group" aria-label="${label}">${opts.map(o => `<button data-v="${o[0]}" class="${String(cur) === String(o[0]) ? 'active' : ''}">${o[1]}</button>`).join('')}</div></div>`;
    };
    const sliderRow = (key, label, min, max, step) =>
      `<div class="ts-row"><span class="ts-lab">${label}</span><input class="ts-range" type="range" data-range="${key}" min="${min}" max="${max}" step="${step}" value="${settings[key]}" aria-label="${label}"><span class="ts-val" data-val="${key}">${tsFmtVal(key, settings[key])}</span></div>`;
    function regridDesktopIcons() {
      const step = settings.desktopIconGap === 'compact' ? 84 : settings.desktopIconGap === 'airy' ? 124 : 104;
      iconPos = {};
      DESKTOP_ICONS.forEach((ic, i) => { iconPos[ic.id] = { x:12, y:12 + i * step }; });
      saveJSON('dayo_iconpos', iconPos);
      renderDesktopIcons();
    }
    function handleSetting(k, v) {
      settings[k] = v;
      if (k === 'desktopIconGap') regridDesktopIcons();
    }
    function wireCommon(scope) {
      scope.querySelectorAll('[data-set]').forEach(seg => seg.querySelectorAll('button').forEach(b => b.onclick = () => {
        handleSetting(seg.dataset.set, b.dataset.v);
        applySettings(); render();
      }));
      scope.querySelectorAll('[data-range]').forEach(r => {
        r.oninput = () => {
          const k = r.dataset.range;
          settings[k] = parseFloat(r.value);
          applySettings();
          const val = scope.querySelector(`[data-val="${k}"]`);
          if (val) val.textContent = tsFmtVal(k, settings[k]);
        };
        r.onchange = () => applySettings();
      });
    }
    function openImagePicker(accept, onFile) {
      const input = document.createElement('input');
      input.type = 'file'; input.accept = accept;
      input.onchange = () => { if (input.files[0]) onFile(input.files[0]); };
      input.click();
    }
    function themeCard(t) {
      const id = t.id, tok = themeTokensOf(t), mode = themeMode(t);
      const active = (settings.preset === 'custom' && settings.customThemeId === id) || settings.preset === id;
      const fav = (settings.favThemes || []).includes(id);
      const isCustom = !PRESET_IDS.includes(id);
      return `<div class="ts-theme-card ${active ? 'active' : ''}">
        <div class="ts-theme-prev" style="background:linear-gradient(135deg,${tok.primary},${tok.secondary} 55%,${tok.accent})"><span class="ts-theme-win" style="background:${tok.window};border-color:${tok.border}"><span style="background:${tok.primary}"></span></span></div>
        <div class="ts-theme-name">${esc(t.name)} ${isCustom ? '<span class="ts-chip">Custom</span>' : ''}</div>
        <div class="ts-theme-desc">${esc(t.desc || 'Your custom theme.')}</div>
        <div class="ts-theme-meta">${mode === 'dark' ? 'Dark' : 'Light'} · Primary ${esc(tok.primary)}</div>
        <div class="ts-rowbtns">
          <button class="tbtn" data-apply="${id}" ${active ? 'disabled' : ''}>${active ? 'Current' : 'Apply'}</button>
          <button class="tbtn ${fav ? 'ts-fav-on' : ''}" data-fav-theme="${id}" aria-label="Favorite ${esc(t.name)}" aria-pressed="${fav}" title="Favorite">${I.star}</button>
          <button class="tbtn" data-dup-theme="${id}">Duplicate</button>
          ${isCustom ? `<button class="tbtn" data-ren-theme="${id}">Rename</button><button class="tbtn" data-exp-theme="${id}">Export</button><button class="tbtn ts-danger" data-del-theme="${id}">Delete</button>` : ''}
        </div></div>`;
    }
    function wireThemeCards(scope) {
      scope.querySelectorAll('[data-apply]').forEach(b => b.onclick = () => { applyThemeById(b.dataset.apply); render(); });
      scope.querySelectorAll('[data-fav-theme]').forEach(b => b.onclick = () => {
        const id = b.dataset.favTheme;
        const favs = settings.favThemes || (settings.favThemes = []);
        const i = favs.indexOf(id);
        if (i >= 0) favs.splice(i, 1); else favs.unshift(id);
        applySettings(); render();
      });
      scope.querySelectorAll('[data-dup-theme]').forEach(b => b.onclick = () => {
        const ct = duplicateTheme(b.dataset.dupTheme);
        if (ct) { notify('Theme Studio', `Duplicated as "${ct.name}".`, 'themestudio'); render(); }
      });
      scope.querySelectorAll('[data-ren-theme]').forEach(b => b.onclick = () => {
        const t = getThemeById(b.dataset.renTheme); if (!t) return;
        modalDialog({ title:'Rename theme', label:'Theme name', value:t.name, okText:'Rename', onOk:v => { renameTheme(t.id, v); render(); } });
      });
      scope.querySelectorAll('[data-exp-theme]').forEach(b => b.onclick = () => exportThemeById(b.dataset.expTheme));
      scope.querySelectorAll('[data-del-theme]').forEach(b => b.onclick = () => {
        const t = getThemeById(b.dataset.delTheme); if (!t) return;
        modalDialog({ title:'Delete theme', label:`Type DELETE to delete "${t.name}"`, value:'', okText:'Delete', onOk:v => {
          if (v === 'DELETE') { deleteCustomTheme(t.id); notify('Theme Studio', `Deleted "${t.name}".`, 'themestudio'); }
          else notify('Theme Studio', 'Deletion cancelled.', 'themestudio');
          render();
        } });
      });
    }
    function renderGallery() {
      const recents = (settings.recentThemes || []).map(getThemeById).filter(Boolean);
      const favs = (settings.favThemes || []).map(getThemeById).filter(Boolean);
      const customs = customThemeList();
      main.innerHTML = `
        <h2>Theme Gallery</h2>
        <div class="sp-sub">Ten complete built-in themes plus your own. Applying a theme restyles the whole desktop and every app instantly.</div>
        <div class="ts-rowbtns" style="margin:6px 0 4px;">
          <button class="btn-primary" data-a="new-theme">Create custom theme</button>
          <button class="btn-ghost" data-a="import-theme">Import theme file…</button>
          <button class="btn-ghost" data-a="reset-default">Reset to Midnight Glass</button>
        </div>
        ${recents.length ? `<div class="ts-sec">Recently used</div><div class="ts-rowbtns">${recents.map(t => `<button class="tbtn" data-apply="${t.id}" style="border:1px solid var(--border);border-radius:999px;padding:5px 12px;">${esc(t.name)}</button>`).join('')}</div>` : ''}
        ${favs.length ? `<div class="ts-sec">Favorites</div><div class="ts-theme-grid">${favs.map(themeCard).join('')}</div>` : ''}
        <div class="ts-sec">Built-in themes</div>
        <div class="ts-theme-grid">${PRESETS.map(themeCard).join('')}</div>
        <div class="ts-sec">Your themes</div>
        ${customs.length ? `<div class="ts-theme-grid">${customs.map(themeCard).join('')}</div>` : '<div class="ts-muted">No custom themes yet. Create one here, duplicate a built-in, or import a .dayo-theme.json file.</div>'}
        <div class="ts-muted" style="margin-top:12px;">Theme files are JSON data (format “dayo-theme”, version 1) with hex colors only. Imports are validated and can never run code. Custom wallpapers and photos stay on this device.</div>`;
      wireThemeCards(main);
      main.querySelector('[data-a="new-theme"]').onclick = () => {
        const ct = duplicateTheme(currentTheme().id);
        if (ct) { applyThemeById(ct.id, true); D.tab = 'editor'; render(); notify('Theme Studio', `Created "${ct.name}". Fine-tune its colors in the editor.`, 'themestudio'); }
      };
      main.querySelector('[data-a="reset-default"]').onclick = () => { applyThemeById('midnight-glass'); render(); };
      main.querySelector('[data-a="import-theme"]').onclick = () =>
        openImagePicker('.json,application/json', f => importThemeFile(f)
          .then(t => { notify('Theme Studio', `Imported and applied "${t.name}".`, 'themestudio'); D.tab = 'editor'; render(); })
          .catch(err => notify('Theme Studio', err.message, 'themestudio')));
    }
    function renderEditor() {
      const cur = currentTheme();
      const baseTok = PRESET_IDS.includes(cur.id) ? themeTokensOf(cur) : themeBaseTokens(cur);
      const tok = (settings.preset === 'custom' && settings.themeTokens) ? settings.themeTokens : themeTokensOf(cur);
      main.innerHTML = `
        <h2>Theme Editor</h2>
        <div class="sp-sub">Every change applies to your desktop immediately. Editing a built-in theme first saves your own custom copy — built-ins are never modified.</div>
        <div class="ts-editor-head">
          <div><div class="ts-cur-name">${esc(cur.name)}</div><div class="ts-muted">${PRESET_IDS.includes(cur.id) ? 'Built-in theme' : 'Custom theme'} · ${themeMode(cur) === 'dark' ? 'Dark' : 'Light'} · edits save to your custom copy</div></div>
          <div class="ts-rowbtns">
            <button class="btn-ghost" data-a="ed-dup">Duplicate</button>
            <button class="btn-ghost" data-a="ed-export">Export…</button>
            <button class="btn-ghost" data-a="ed-reset">Reset theme</button>
          </div>
        </div>
        <div class="ts-editor-grid">
          <div>
            ${THEME_TOKEN_KEYS.map(k => `<div class="ts-token-row"><label for="tok-${k}">${THEME_TOKEN_LABELS[k]}</label><input type="color" id="tok-${k}" data-token="${k}" value="${tok[k]}" aria-label="${THEME_TOKEN_LABELS[k]}"><input class="field ts-hex" data-token-hex="${k}" value="${tok[k]}" spellcheck="false" aria-label="${THEME_TOKEN_LABELS[k]} hex"><button class="tbtn" data-token-reset="${k}" title="Reset ${THEME_TOKEN_LABELS[k]} to the theme default" aria-label="Reset ${THEME_TOKEN_LABELS[k]}">↺</button></div>`).join('')}
            <h3 style="margin:16px 0 8px;font-size:13.5px;">Preset palettes (set Primary)</h3>
            <div class="ts-palette">${TS_PALETTES.map(c => `<button class="ts-pal" data-pal="${c}" style="background:${c}" title="${c}" aria-label="Set primary color ${c}"></button>`).join('')}</div>
            <div class="ts-muted" style="margin-top:8px;">Dayo brand — Midnight #05091B · Electric Blue #087BFF · Cyan #35D8FF · Violet #A34BFF. Tip: use “Duplicate” to keep named variants, and Export to share a theme file.</div>
          </div>
          <div>
            <div class="ts-preview" id="ts-preview" style="background:${tok.background}">
              <div class="ts-pv-win" id="ts-pv-win" style="background:${tok.window};border-color:${tok.border}">
                <div class="ts-pv-bar" id="ts-pv-bar" style="border-color:${tok.border}"><span class="ts-pv-dot" id="ts-pv-dot" style="background:${tok.primary}"></span><span class="ts-pv-title" id="ts-pv-title" style="color:${tok.text}">Preview window</span></div>
                <div class="ts-pv-body" id="ts-pv-body" style="color:${tok.text}">Body text on the window color.<div class="ts-muted" id="ts-pv-muted" style="color:${tok.muted}">Muted secondary text</div>
                  <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;"><span class="ts-pv-btn" id="ts-pv-btn" style="background:${tok.primary}">Primary button</span><span class="ts-pv-btn2" id="ts-pv-btn2" style="border-color:${tok.border};color:${tok.text}">Surface</span></div>
                  <div style="margin-top:10px;font-size:11.5px;"><span id="ts-pv-ok" style="color:${tok.success}">● Success</span> <span id="ts-pv-warn" style="color:${tok.warning}">● Warning</span> <span id="ts-pv-err" style="color:${tok.error}">● Error</span></div>
                </div>
              </div>
              <div class="ts-pv-dock" id="ts-pv-dock" style="background:${tok.surface};border-color:${tok.border}"><span style="background:${tok.primary}"></span><span style="background:${tok.secondary}"></span><span style="background:${tok.accent}"></span></div>
            </div>
            <div class="ts-muted" style="margin-top:8px;">Live preview — the same colors are already on your real desktop behind this window.</div>
          </div>
        </div>`;
      const paintPreview = m => {
        const set = (sel, prop, val) => { const el = main.querySelector(sel); if (el && val) el.style[prop] = val; };
        set('#ts-preview', 'background', m.background);
        set('#ts-pv-win', 'background', m.window); set('#ts-pv-win', 'borderColor', m.border);
        set('#ts-pv-bar', 'borderColor', m.border); set('#ts-pv-dot', 'background', m.primary);
        set('#ts-pv-title', 'color', m.text); set('#ts-pv-body', 'color', m.text);
        set('#ts-pv-muted', 'color', m.muted); set('#ts-pv-btn', 'background', m.primary);
        set('#ts-pv-btn2', 'borderColor', m.border); set('#ts-pv-btn2', 'color', m.text);
        set('#ts-pv-ok', 'color', m.success); set('#ts-pv-warn', 'color', m.warning); set('#ts-pv-err', 'color', m.error);
        set('#ts-pv-dock', 'background', m.surface); set('#ts-pv-dock', 'borderColor', m.border);
      };
      const currentMap = () => {
        const m = {};
        main.querySelectorAll('[data-token]').forEach(inp => { m[inp.dataset.token] = inp.value; });
        return m;
      };
      main.querySelectorAll('[data-token]').forEach(inp => {
        inp.oninput = () => {
          if (setThemeToken(inp.dataset.token, inp.value)) {
            const hexEl = main.querySelector(`[data-token-hex="${inp.dataset.token}"]`);
            if (hexEl) hexEl.value = inp.value;
            paintPreview(currentMap());
          }
        };
        inp.onchange = () => render();
      });
      main.querySelectorAll('[data-token-hex]').forEach(inp => {
        inp.onchange = () => {
          const k = inp.dataset.tokenHex;
          if (setThemeToken(k, inp.value)) { inp.value = normHex(inp.value); render(); }
          else { notify('Theme Studio', 'Use a hex color like #087bff.', 'themestudio'); const cur2 = currentTheme(); inp.value = (settings.themeTokens || themeTokensOf(cur2))[k] || '#000000'; }
        };
      });
      main.querySelectorAll('[data-token-reset]').forEach(b => b.onclick = () => {
        const k = b.dataset.tokenReset;
        if (setThemeToken(k, baseTok[k])) render();
      });
      main.querySelectorAll('[data-pal]').forEach(b => b.onclick = () => { if (setThemeToken('primary', b.dataset.pal)) render(); });
      main.querySelector('[data-a="ed-dup"]').onclick = () => {
        const ct = duplicateTheme(cur.id);
        if (ct) { notify('Theme Studio', `Duplicated as "${ct.name}".`, 'themestudio'); render(); }
      };
      main.querySelector('[data-a="ed-export"]').onclick = () => exportThemeById(cur.id);
      main.querySelector('[data-a="ed-reset"]').onclick = () => {
        if (settings.preset === 'custom') {
          const ct = currentTheme();
          ct.tokens = { ...themeBaseTokens(ct) };
          settings.themeTokens = { ...ct.tokens };
          if (ct.tokens.primary) settings.accent = ct.tokens.primary;
          applySettings();
        } else applyThemeById(cur.id, true);
        notify('Theme Studio', 'Theme reset to its defaults.', 'themestudio');
        render();
      };
    }
    function renderAppearance() {
      if (!settings.motion) settings.motion = 'system';
      main.innerHTML = `
        <h2>Appearance</h2><div class="sp-sub">Mode, corners, shadows, glass, density and motion for the whole desktop.</div>
        ${segRow('appearance', 'Color mode', [['theme','Use theme'],['light','Light'],['dark','Dark'],['system','System']])}
        ${segRow('corners', 'Window corners', [['rounded','Rounded'],['square','Squared']])}
        ${segRow('shadowStyle', 'Window shadows', [['default','Default'],['soft','Soft'],['none','None']])}
        ${segRow('glass', 'Glassmorphism', [['on','On'],['off','Off']])}
        ${sliderRow('winOpacity', 'Window transparency', 60, 100, 1)}
        ${sliderRow('blur', 'Background blur', 0, 36, 1)}
        ${sliderRow('borderIntensity', 'Border intensity', 20, 100, 1)}
        ${segRow('density', 'UI density', [['comfortable','Comfortable'],['compact','Compact']])}
        ${sliderRow('animIntensity', 'Animation intensity', 0, 100, 1)}
        ${segRow('motion', 'Motion preference', [['system','System'],['full','Full'],['reduced','Reduced motion']])}
        <div class="ts-muted" style="margin:10px 0;">“System” follows your browser’s light/dark setting and switches automatically. Animation intensity below 35% behaves like reduced motion. Transparency and blur are capped to keep text readable and the desktop smooth.</div>
        <div class="ts-rowbtns" style="margin-top:14px;"><button class="btn-ghost ts-danger" data-a="reset-pers">Reset all personalization</button></div>
        <div class="ts-muted" style="margin-top:6px;">Restores appearance, dock, taskbar, icon, font, wallpaper and lock choices to Dayo defaults. Your custom themes and uploaded wallpapers are kept.</div>`;
      wireCommon(main);
      main.querySelector('[data-a="reset-pers"]').onclick = () => modalDialog({ title:'Reset personalization', label:'Type RESET to restore all appearance defaults', value:'', okText:'Reset', onOk:v => {
        if (v === 'RESET') { resetPersonalization(); notify('Theme Studio', 'Personalization reset to Dayo defaults.', 'themestudio'); }
        render();
      } });
    }
    function wpThumb(entry, active) {
      if (entry.kind === 'custom') return `<div class="ts-wp-thumb"><img alt="" src="${entry.url}"></div>`;
      return `<div class="ts-wp-thumb wallpaper-${entry.id}"></div>`;
    }
    function renderWallpaper() {
      const entries = wallpaperEntries();
      const curId = settings.wallpaper === 'custom' ? 'lib:' + settings.customWallpaperId : settings.wallpaper;
      const curEntry = entries.find(e => e.id === curId) || entries[0];
      const byId = id => entries.find(e => e.id === id);
      const recent = (settings.recentWallpapers || []).map(byId).filter(Boolean);
      main.innerHTML = `
        <h2>Wallpaper Manager</h2><div class="sp-sub">Built-in Dayo gradients and solids, plus your own uploaded images. Uploads are validated (PNG, JPEG, WebP or GIF, max 8 MB) and downscaled for storage.</div>
        <div class="ts-wp-preview">${curEntry && curEntry.kind === 'custom' ? `<img alt="" src="${curEntry.url}">` : `<div class="wallpaper-${curEntry ? curEntry.id : 'aurora'}" style="position:absolute;inset:0"></div>`}</div>
        ${segRow('wallpaperFit', 'Image fit', [['fill','Fill'],['fit','Fit'],['stretch','Stretch'],['center','Center'],['tile','Tile']])}
        ${segRow('wallpaperSlideshow', 'Slideshow', [['off','Off'],['30s','Every 30s'],['2m','Every 2 min'],['10m','Every 10 min']])}
        ${segRow('wallpaperRandom', 'Random order', [['off','In order'],['on','Random']])}
        <div class="ts-rowbtns" style="margin:8px 0;">
          <button class="btn-primary" data-a="wp-upload">Upload image…</button>
          <button class="btn-ghost" data-a="wp-shuffle">Shuffle now</button>
        </div>
        <div class="ts-muted">Fit applies to uploaded images. Random order is used by the slideshow. Dayo ships original CSS gradients only — download a free image (for example from Unsplash or Pexels under their licences) and upload it here; Dayo never hotlinks or scrapes other sites. Uploaded wallpapers are stored in this browser on this device.</div>
        ${recent.length ? `<div class="ts-sec">Recently used</div><div class="ts-wp-grid">${recent.map(e => `<div class="ts-wp-card ${e.id === curId ? 'active' : ''}" data-apply-wp="${e.id}" role="button" tabindex="0" aria-label="Apply ${esc(e.name)}">${wpThumb(e)}<div class="ts-wp-meta"><span class="ts-wp-name">${esc(e.name)}</span></div></div>`).join('')}</div>` : ''}
        <div class="ts-sec">All wallpapers</div>
        <div class="ts-wp-grid">${entries.map(e => {
          const fav = (settings.favWallpapers || []).includes(e.id);
          return `<div class="ts-wp-card ${e.id === curId ? 'active' : ''}" data-apply-wp="${e.id}" role="button" tabindex="0" aria-label="Apply ${esc(e.name)}">${wpThumb(e)}<div class="ts-wp-meta"><span class="ts-wp-name">${esc(e.name)}</span><button class="tbtn ${fav ? 'ts-fav-on' : ''}" data-fav-wp="${e.id}" aria-label="Favorite ${esc(e.name)}" aria-pressed="${fav}">${I.star}</button>${e.kind === 'custom' ? `<button class="tbtn ts-danger" data-del-wp="${e.libId}" aria-label="Remove ${esc(e.name)}">Remove</button>` : ''}</div></div>`;
        }).join('')}</div>`;
      wireCommon(main);
      const favSet = settings.favWallpapers || (settings.favWallpapers = []);
      main.querySelectorAll('[data-apply-wp]').forEach(card => {
        const act = () => { if (setActiveWallpaper(card.dataset.applyWp)) render(); };
        card.onclick = e => { if (!e.target.closest('[data-fav-wp],[data-del-wp]')) act(); };
        card.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); act(); } };
      });
      main.querySelectorAll('[data-fav-wp]').forEach(b => b.onclick = () => {
        const id = b.dataset.favWp; const i = favSet.indexOf(id);
        if (i >= 0) favSet.splice(i, 1); else favSet.unshift(id);
        applySettings(); render();
      });
      main.querySelectorAll('[data-del-wp]').forEach(b => b.onclick = () => {
        const item = customWallpapers.find(w => w.id === b.dataset.delWp);
        if (item && removeCustomWallpaper(item.id)) { notify('Theme Studio', `Removed "${item.name}".`, 'themestudio'); render(); }
      });
      main.querySelector('[data-a="wp-shuffle"]').onclick = () => {
        const pool = wallpaperEntries();
        if (pool.length < 2) { notify('Theme Studio', 'Add another wallpaper first.', 'themestudio'); return; }
        let pick; let guard = 0;
        do { pick = pool[Math.floor(Math.random() * pool.length)]; } while (pick.id === curId && guard++ < 10);
        if (setActiveWallpaper(pick.id)) render();
      };
      main.querySelector('[data-a="wp-upload"]').onclick = () => openImagePicker('image/png,image/jpeg,image/webp,image/gif', f =>
        safeImageDataURL(f, 8 * 1024 * 1024).then(url => {
          const item = addCustomWallpaper(url, (f.name || 'My wallpaper').replace(/\.[^.]+$/, ''));
          customWP = url;
          try { IDB.set('custom_wp', url).catch(() => {}); } catch (e) { /* ignore */ }
          store.set('dayo_wallpaper', JSON.stringify(url));
          settings.customWallpaperId = item.id; settings.wallpaper = 'custom';
          rememberWallpaper('lib:' + item.id);
          applySettings();
          notify('Theme Studio', `Wallpaper "${item.name}" applied.`, 'themestudio');
          render();
        }).catch(err => notify('Theme Studio', err.message, 'themestudio')));
    }
    function renderShell() {
      if (!settings.dockAuto) settings.dockAuto = 'off';
      const mag = settings.dockMag === 'on' ? 'on' : 'off';
      main.innerHTML = `
        <h2>Dock &amp; Taskbar</h2><div class="sp-sub">Style the floating dock (macOS look) and the taskbar (WildOS look). Changes apply to the real shell immediately.</div>
        <div class="ts-sec" style="margin-top:6px;">Dock</div>
        ${segRow('dockPos', 'Dock position', [['bottom','Bottom'],['left','Left'],['right','Right']])}
        ${segRow('dockSize', 'Dock size', [['compact','Compact'],['standard','Standard'],['large','Large']])}
        ${sliderRow('dockIconScale', 'Dock icon size', 80, 125, 1)}
        ${segRow('dockSpacing', 'Dock spacing', [['compact','Tight'],['standard','Standard'],['airy','Airy']])}
        ${segRow('dockMaterial', 'Dock material', [['glass','Glass'],['solid','Solid'],['minimal','Minimal']])}
        ${sliderRow('dockOpacity', 'Dock transparency', 30, 100, 1)}
        ${sliderRow('dockBlur', 'Dock blur', 0, 36, 1)}
        ${segRow('dockRadius', 'Dock corners', [['small','Squared'],['pill','Rounded'],['large','Very round']])}
        ${segRow('dockMag', 'Magnification', [['on','Zoom on hover'],['off','Off']], mag)}
        ${segRow('dockAuto', 'Auto-hide', [['off','Always shown'],['on','Auto-hide']], settings.dockAuto)}
        ${segRow('dockIndicators', 'Running indicators', [['all','Running + active'],['running','Running only'],['off','Off']])}
        ${segRow('dockHoverAnim', 'Hover animation', [['on','On'],['off','Off']])}
        <div class="ts-sec">Taskbar</div>
        ${segRow('taskbarPos', 'Taskbar position', [['bottom','Bottom'],['top','Top'],['left','Left'],['right','Right']])}
        ${segRow('taskbarSize', 'Taskbar size', [['small','Small'],['medium','Medium'],['large','Large']])}
        ${sliderRow('taskbarHeight', 'Taskbar height', 0, 76, 1)}
        ${sliderRow('taskbarIconScale', 'Taskbar icon size', 80, 130, 1)}
        ${segRow('taskbarMaterial', 'Taskbar material', [['glass','Glass'],['solid','Solid'],['minimal','Minimal']])}
        ${sliderRow('taskbarOpacity', 'Taskbar transparency', 30, 100, 1)}
        ${sliderRow('taskbarBlur', 'Taskbar blur', 0, 36, 1)}
        ${segRow('showClock', 'Clock', [['on','Shown'],['off','Hidden']])}
        ${segRow('showDate', 'Date', [['on','Shown'],['off','Hidden']])}
        ${segRow('showTray', 'System tray icons', [['on','Shown'],['off','Hidden']])}
        ${segRow('startStyle', 'Start button', [['logo','Logo'],['label','Logo + Start'],['accent','Accent tile']])}
        ${segRow('taskbarIndicators', 'Running indicators', [['on','On'],['off','Off']])}
        <div class="ts-muted">Taskbar height 0 follows the size preset above. Dock options take effect in the macOS look; taskbar options in the WildOS look — switch looks in Settings → Personalization.</div>`;
      wireCommon(main);
    }
    function renderIcons() {
      const apps = Object.values(APPS).filter(a => a.id !== 'themestudio' || true).sort((a, b) => a.name.localeCompare(b.name));
      main.innerHTML = `
        <h2>Icons</h2><div class="sp-sub">Restyle every app icon across the desktop, dock, taskbar, Start menu and Launchpad.</div>
        ${segRow('iconStyle', 'Icon style', [['colorful','Colorful'],['rounded','Rounded'],['minimal','Minimal'],['mono','Mono']])}
        ${segRow('desktopIconSize', 'Desktop icon size', [['small','Small'],['standard','Standard'],['large','Large']])}
        ${segRow('desktopIconGap', 'Desktop icon spacing', [['compact','Compact'],['standard','Standard'],['airy','Airy']])}
        <div class="ts-muted">Spacing re-grids desktop icons from the top-left. Minimal mutes saturation; Mono renders icons grayscale. (True outline/filled redraws would need a second icon set — the styles here are filter finishes over the original Dayo icons, which are original artwork inspired by open icon conventions.)</div>
        <div class="ts-sec">Custom app icons</div>
        <div class="ts-rowbtns" style="margin-bottom:8px;"><button class="btn-ghost" data-a="icons-reset-all">Restore all default icons</button></div>
        ${apps.map(a => `<div class="ts-app-row"><span class="ts-appic">${appIcon(a.id)}</span><span class="ts-flex">${esc(a.name)}${appCustomIcons[a.id] ? '' : ' <span class="ts-muted">· default</span>'}</span><button class="btn-ghost" data-icon-up="${a.id}">Upload…</button>${appCustomIcons[a.id] ? `<button class="btn-ghost" data-icon-reset="${a.id}">Restore default</button>` : ''}</div>`).join('')}
        <div class="ts-muted" style="margin-top:10px;">Custom icons (PNG/JPEG/WebP/GIF, max 2 MB, stored downscaled) replace that app’s icon everywhere. Desktop shortcut pictures can also be changed from the desktop icon’s right-click menu, as before.</div>`;
      wireCommon(main);
      main.querySelectorAll('[data-icon-up]').forEach(b => b.onclick = () => {
        const id = b.dataset.iconUp;
        openImagePicker('image/png,image/jpeg,image/webp,image/gif', f =>
          safeImageDataURL(f, 2 * 1024 * 1024).then(url => {
            if (url.length > 940000) { notify('Theme Studio', 'That icon is too large after processing. Try a smaller or square image.', 'themestudio'); return; }
            appCustomIcons[id] = url;
            saveJSON('dayo_appicons', appCustomIcons);
            tsRefreshAppSurfaces();
            notify('Theme Studio', `Custom icon set for ${APPS[id] ? APPS[id].name : id}.`, 'themestudio');
            render();
          }).catch(err => notify('Theme Studio', err.message, 'themestudio')));
      });
      main.querySelectorAll('[data-icon-reset]').forEach(b => b.onclick = () => {
        delete appCustomIcons[b.dataset.iconReset];
        saveJSON('dayo_appicons', appCustomIcons);
        tsRefreshAppSurfaces();
        render();
      });
      main.querySelector('[data-a="icons-reset-all"]').onclick = () => {
        appCustomIcons = {};
        saveJSON('dayo_appicons', appCustomIcons);
        tsRefreshAppSurfaces();
        notify('Theme Studio', 'All app icons restored to defaults.', 'themestudio');
        render();
      };
    }
    function renderType() {
      const draft = D.fontDraft = {
        fontUI: settings.fontUI, fontTitle: settings.fontTitle, fontHead: settings.fontHead,
        fontSize: settings.fontSize, fontWeight: settings.fontWeight,
        lineHeight: settings.lineHeight, letterSpacing: settings.letterSpacing,
      };
      const selRow = (key, label) => `<div class="ts-row"><span class="ts-lab">${label}</span><select class="field ts-sel" data-fontsel="${key}" aria-label="${label}">${Object.entries(FONT_STACKS).map(([v, s]) => `<option value="${v}" ${draft[key] === v ? 'selected' : ''}>${s.label}</option>`).join('')}</select></div>`;
      const rangeRow = (key, label, min, max, step) => `<div class="ts-row"><span class="ts-lab">${label}</span><input class="ts-range" type="range" data-font-range="${key}" min="${min}" max="${max}" step="${step}" value="${draft[key]}" aria-label="${label}"><span class="ts-val" id="fv-${key}">${tsFmtVal(key, draft[key])}</span></div>`;
      main.innerHTML = `
        <h2>Typography Studio</h2><div class="sp-sub">Preview fonts and sizes below first — nothing changes until you press Apply. The preview is live as you adjust.</div>
        ${selRow('fontUI', 'Interface font')}
        ${selRow('fontTitle', 'Window title font')}
        ${selRow('fontHead', 'Heading font')}
        ${rangeRow('fontSize', 'Font size', 12, 17, 0.5)}
        <div class="ts-row"><span class="ts-lab">Font weight</span><div class="seg ts-seg" data-fontweight role="group" aria-label="Font weight">${[400,500,600,700].map(w => `<button data-w="${w}" class="${draft.fontWeight === w ? 'active' : ''}">${w}</button>`).join('')}</div></div>
        ${rangeRow('lineHeight', 'Line height', 1.15, 1.8, 0.05)}
        ${rangeRow('letterSpacing', 'Letter spacing', -0.02, 0.08, 0.01)}
        <div class="ts-fontsample" id="ts-fontsample">
          <div id="ts-sample-head" style="font-size:19px;font-weight:700;margin-bottom:4px;">Dayo OS — designed around you</div>
          <div id="ts-sample-title" style="font-size:14px;font-weight:600;margin-bottom:6px;">WindowTitle Sample 12345</div>
          <div id="ts-sample-body">The quick brown fox jumps over the lazy dog. Readable text at every size, with comfortable line height and spacing for long documents, notes and mail.</div>
        </div>
        <div class="ts-rowbtns">
          <button class="btn-primary" data-a="font-apply">Apply fonts</button>
          <button class="btn-ghost" data-a="font-reset">Reset preview</button>
        </div>
        <div class="ts-muted" style="margin-top:10px;">Dayo OS makes no external requests (its security policy blocks web fonts), so these stacks use font families installed on your device. If you have fonts installed locally (for example a locally installed Google Font), matching names will pick them up automatically where available.</div>`;
      const paint = () => {
        const sample = main.querySelector('#ts-fontsample');
        if (!sample) return;
        sample.style.fontFamily = (FONT_STACKS[draft.fontUI] || FONT_STACKS.system).css;
        sample.style.fontSize = draft.fontSize + 'px';
        sample.style.fontWeight = String(draft.fontWeight);
        sample.style.lineHeight = String(draft.lineHeight);
        sample.style.letterSpacing = draft.letterSpacing + 'em';
        const head = main.querySelector('#ts-sample-head');
        const title = main.querySelector('#ts-sample-title');
        if (head) head.style.fontFamily = (FONT_STACKS[draft.fontHead] || FONT_STACKS.system).css;
        if (title) title.style.fontFamily = (FONT_STACKS[draft.fontTitle] || FONT_STACKS.system).css;
      };
      main.querySelectorAll('[data-fontsel]').forEach(s => s.onchange = () => { draft[s.dataset.fontsel] = s.value; paint(); });
      main.querySelectorAll('[data-font-range]').forEach(r => r.oninput = () => {
        draft[r.dataset.fontRange] = parseFloat(r.value);
        const lab = main.querySelector('#fv-' + r.dataset.fontRange);
        if (lab) lab.textContent = tsFmtVal(r.dataset.fontRange, draft[r.dataset.fontRange]);
        paint();
      });
      main.querySelectorAll('[data-fontweight] button').forEach(b => b.onclick = () => {
        draft.fontWeight = +b.dataset.w;
        main.querySelectorAll('[data-fontweight] button').forEach(x => x.classList.toggle('active', x === b));
        paint();
      });
      main.querySelector('[data-a="font-apply"]').onclick = () => {
        Object.assign(settings, draft);
        applySettings();
        notify('Theme Studio', 'Typography applied.', 'themestudio');
        render();
      };
      main.querySelector('[data-a="font-reset"]').onclick = () => renderType();
      paint();
    }
    function renderLock() {
      const now = new Date();
      const effWall = settings.lockWallpaper === 'match' ? settings.wallpaper : settings.lockWallpaper;
      const isCustom = effWall === 'custom' && typeof customWP === 'string' && customWP;
      main.innerHTML = `
        <h2>Lock Screen &amp; Cursor</h2><div class="sp-sub">Personalize the lock screen (authentication itself is unchanged and handled by your Dayo account) and pointer feedback.</div>
        ${segRow('lockWallpaper', 'Lock wallpaper', [['match','Follow desktop'],['midnight','Midnight'],['dayo-blue','Dayo Blue'],['ocean','Ocean'],['solid-midnight','Midnight Solid']])}
        ${segRow('lockClockStyle', 'Clock style', [['large','Large'],['compact','Compact']])}
        ${segRow('lockDate', 'Date display', [['show','Shown'],['hide','Hidden']])}
        ${sliderRow('lockBlur', 'Background blur', 0, 16, 1)}
        ${sliderRow('lockDim', 'Dark overlay', 0, 70, 1)}
        ${segRow('lockAccent', 'Accent glow', [['off','Off'],['on','Theme accent']])}
        <div class="ts-lockprev">
          ${isCustom ? `<img alt="" src="${customWP}">` : `<div class="wallpaper-${effWall}" style="position:absolute;inset:0"></div>`}
          <div style="position:absolute;inset:0;background:#000;opacity:${settings.lockDim / 100};pointer-events:none;"></div>
          <div class="ts-locktime" style="top:${settings.lockClockStyle === 'compact' ? '14%' : '22%'};font-size:${settings.lockClockStyle === 'compact' ? '40px' : '56px'};">${esc(fmtTime(now).replace(/\s[AP]M$/, ''))}</div>
          ${settings.lockDate === 'show' ? `<div class="ts-lockdate" style="top:${settings.lockClockStyle === 'compact' ? 'calc(14% + 52px)' : 'calc(22% + 68px)'};font-size:14px;">${esc(fmtDateLong(now))}</div>` : ''}
        </div>
        <div class="ts-sec">Cursor &amp; interaction</div>
        ${segRow('cursorStyle', 'Desktop cursor', [['default','Default'],['pointer','Pointer'],['crosshair','Crosshair'],['text','Text'],['move','Move'],['grab','Grab']])}
        ${segRow('hoverLift', 'Button hover lift', [['off','Off'],['on','On']])}
        ${segRow('clickFeedback', 'Click feedback', [['on','On'],['off','Off']])}
        ${segRow('focusStrong', 'Focus outline', [['off','Standard'],['on','Strong']])}
        ${segRow('buttonAnim', 'Button animation', [['on','On'],['off','Off']])}
        <div class="ts-muted">The cursor choice changes the desktop pointer only; resize handles keep their own cursors so windows stay easy to grab. Browsers do not offer a reliable cross-platform cursor-size setting, so size is not included. Keyboard focus outlines remain visible in every mode.</div>`;
      wireCommon(main);
    }
    const RENDERERS = { gallery:renderGallery, editor:renderEditor, appearance:renderAppearance, wallpaper:renderWallpaper, shell:renderShell, icons:renderIcons, type:renderType, lock:renderLock };
    function render() {
      body.querySelectorAll('.ts-side-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === D.tab));
      (RENDERERS[D.tab] || renderGallery)();
    }
    body.querySelectorAll('.ts-side-btn').forEach(b => b.onclick = () => { D.tab = b.dataset.tab; render(); });
    render();
  },
});
