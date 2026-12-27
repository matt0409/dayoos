
/* ================================================================
   Dayo OS — apps part 2: Music, Photos, Settings, Terminal,
   Calculator, Paint.
   ================================================================ */

const appStyle2 = document.createElement('style');
appStyle2.textContent = `
/* Music */
.music-wrap { display:flex; flex-direction:column; height:100%; }
.music-main { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:14px; padding:20px; }
.music-disc { width:150px; height:150px; border-radius:50%; background:conic-gradient(from 0deg, #1f2937, #374151, #1f2937, #4b5563, #1f2937); display:flex; align-items:center; justify-content:center; box-shadow:0 10px 30px rgba(0,0,0,.3); position:relative; }
.music-disc::after { content:''; width:52px; height:52px; border-radius:50%; background:var(--accent); }
.music-disc.playing { animation:spin 6s linear infinite; }
.music-title { font-size:19px; font-weight:700; }
.music-artist { color:var(--text-dim); font-size:13px; }
.music-viz { width:100%; max-width:420px; height:64px; }
.music-progress { width:100%; max-width:420px; height:6px; border-radius:3px; background:var(--input-bg); overflow:hidden; cursor:pointer; }
.music-progress .mp-fill { height:100%; background:var(--accent); width:0%; }
.music-controls { display:flex; align-items:center; gap:14px; }
.music-controls .mc-btn { width:44px; height:44px; border-radius:50%; display:flex; align-items:center; justify-content:center; background:var(--input-bg); }
.music-controls .mc-btn:hover { background:var(--hover); }
.music-controls .mc-btn svg { width:20px; height:20px; }
.music-controls .mc-play { width:58px; height:58px; background:var(--accent); color:#fff; }
.music-controls .mc-play:hover { background:var(--accent); filter:brightness(1.12); }
.music-controls .mc-play svg { width:24px; height:24px; }
.music-list { border-top:1px solid var(--border); max-height:170px; overflow:auto; }
.music-track { display:flex; align-items:center; gap:12px; width:100%; padding:10px 16px; text-align:left; }
.music-track:hover { background:var(--hover); }
.music-track.active { background:var(--accent-soft); }
.music-track .mt-ic { width:34px; height:34px; flex:none; }
.music-track .mt-ic svg { width:100%; height:100%; }
.music-track .mt-name { font-size:13px; font-weight:500; }
.music-track .mt-artist { font-size:12px; color:var(--text-dim); }
/* Photos */
.photos-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(150px, 1fr)); gap:12px; padding:16px; }
.photo-thumb { border-radius:12px; overflow:hidden; cursor:pointer; border:1px solid var(--border); aspect-ratio:4/3; background:var(--input-bg); }
.photo-thumb img { width:100%; height:100%; object-fit:cover; }
.photo-thumb:hover { outline:2px solid var(--accent); }
.photo-viewer { position:absolute; inset:0; background:#0a0a0a; display:flex; flex-direction:column; z-index:2; }
.photo-viewer .pv-img { flex:1; display:flex; align-items:center; justify-content:center; overflow:hidden; }
.photo-viewer img { max-width:100%; max-height:100%; object-fit:contain; }
.photo-viewer .pv-bar { display:flex; align-items:center; gap:10px; padding:10px 14px; color:#fff; }
.photo-viewer .pv-bar .pv-name { flex:1; font-size:13px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.photo-viewer .pv-bar button { width:38px; height:38px; border-radius:50%; background:rgba(255,255,255,.12); color:#fff; display:flex; align-items:center; justify-content:center; }
.photo-viewer .pv-bar button:hover { background:rgba(255,255,255,.25); }
.photo-viewer .pv-bar button svg { width:18px; height:18px; }
/* Settings */
.settings-layout { display:flex; height:100%; }
.settings-sidebar { width:200px; flex:none; border-right:1px solid var(--border); padding:12px 8px; overflow:auto; }
.settings-page { flex:1; overflow:auto; padding:22px 26px; }
.settings-page h2 { font-size:20px; margin-bottom:4px; }
.settings-page .sp-sub { color:var(--text-dim); font-size:13px; margin-bottom:18px; }
.set-group { margin-bottom:22px; }
.set-group > h3 { font-size:13px; font-weight:600; margin-bottom:10px; }
.seg { display:inline-flex; background:var(--input-bg); border-radius:10px; padding:3px; gap:2px; }
.seg button { padding:7px 16px; border-radius:8px; font-size:13px; }
.seg button.active { background:var(--window-bg); box-shadow:0 1px 4px rgba(0,0,0,.15); font-weight:600; }
.swatch-row { display:flex; gap:10px; flex-wrap:wrap; }
.swatch { width:36px; height:36px; border-radius:50%; border:3px solid transparent; }
.swatch.active { border-color:var(--text); }
.wp-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(130px, 1fr)); gap:12px; }
.wp-card { border-radius:12px; overflow:hidden; border:2px solid var(--border); cursor:pointer; }
.wp-card.active { border-color:var(--accent); }
.wp-card .wp-prev { height:74px; }
.wp-card .wp-name { font-size:12px; padding:7px 10px; background:var(--input-bg); }
.about-logo { width:84px; height:84px; margin-bottom:12px; }
.storage-bar { height:10px; border-radius:5px; background:var(--input-bg); overflow:hidden; margin:8px 0; }
.storage-bar .sb-fill { height:100%; background:var(--accent); }
.app-row { display:flex; align-items:center; gap:12px; padding:9px 10px; border-radius:10px; }
.app-row:hover { background:var(--hover); }
.app-row .ar-ic { width:36px; height:36px; flex:none; }
.app-row .ar-ic svg { width:100%; height:100%; }
.app-row .ar-name { flex:1; font-size:13px; font-weight:500; }
/* Terminal */
.terminal-wrap { background:#0c0c0c; color:#e6e6e6; height:100%; display:flex; flex-direction:column; font-family:Consolas,"Cascadia Mono",Menlo,monospace; font-size:13.5px; }
.terminal-out { flex:1; overflow:auto; padding:12px 14px; white-space:pre-wrap; word-break:break-word; line-height:1.55; }
.terminal-out .t-prompt { color:#4ade80; }
.terminal-out .t-dim { color:#8b93a7; }
.terminal-out .t-accent { color:#38bdf8; }
.terminal-out .t-warn { color:#fbbf24; }
.terminal-in { display:flex; align-items:center; gap:8px; padding:0 14px 12px; }
.terminal-in .t-prompt { color:#4ade80; flex:none; }
.terminal-in input { flex:1; background:none; border:none; outline:none; color:#e6e6e6; font-family:inherit; font-size:inherit; caret-color:#4ade80; }
/* Calculator */
.calc-wrap { display:flex; flex-direction:column; height:100%; padding:14px; gap:12px; }
.calc-display { background:var(--input-bg); border-radius:14px; padding:18px; text-align:right; min-height:86px; display:flex; flex-direction:column; justify-content:flex-end; overflow:hidden; }
.calc-display .cd-expr { font-size:14px; color:var(--text-dim); min-height:18px; }
.calc-display .cd-val { font-size:36px; font-weight:600; overflow:hidden; text-overflow:ellipsis; }
.calc-grid { flex:1; display:grid; grid-template-columns:repeat(4, 1fr); gap:8px; }
.calc-btn { border-radius:12px; background:var(--input-bg); font-size:17px; font-weight:500; display:flex; align-items:center; justify-content:center; }
.calc-btn:hover { background:var(--hover); }
.calc-btn.op { background:var(--accent-soft); color:var(--accent); font-weight:600; }
.calc-btn.eq { background:var(--accent); color:#fff; font-weight:700; }
.calc-btn.eq:hover { filter:brightness(1.12); }
/* Paint */
.paint-wrap { display:flex; flex-direction:column; height:100%; }
.paint-canvas-wrap { flex:1; position:relative; background:#fff; overflow:hidden; }
.paint-canvas-wrap canvas { position:absolute; inset:0; cursor:crosshair; touch-action:none; }
.paint-colors { display:flex; gap:7px; align-items:center; }
.paint-swatch { width:26px; height:26px; border-radius:50%; border:2px solid rgba(0,0,0,.15); }
.paint-swatch.active { border-color:var(--accent); transform:scale(1.15); }
`;
document.head.appendChild(appStyle2);

// ---------- Music ----------
const SONGS = [
  { title:'Dayo Sunrise', artist:'Dayo Sound Team', bpm:116, wave:'square',
    notes:[[72,1],[76,1],[79,1],[84,2],[79,1],[76,1],[72,1],[74,1],[76,2],[79,2],[76,1],[74,1],[72,2],[0,2],[76,1],[79,1],[84,1],[86,2],[84,1],[79,1],[76,1],[74,1],[72,3],[0,1]] },
  { title:'Midnight Drive', artist:'Neon Coast', bpm:92, wave:'triangle',
    notes:[[57,2],[60,2],[64,2],[62,2],[60,2],[57,2],[55,2],[57,4],[0,2],[57,2],[60,2],[64,2],[67,2],[64,2],[62,2],[60,2],[57,4],[0,2]] },
  { title:'Pixel Quest', artist:'8-Bit Heroes', bpm:140, wave:'square',
    notes:[[72,.5],[72,.5],[72,1],[76,1],[79,1],[76,1],[79,2],[0,1],[81,.5],[81,.5],[81,1],[79,1],[76,1],[74,1],[72,2],[0,2],[74,.5],[74,.5],[74,1],[72,1],[76,1],[79,1],[76,1],[74,1],[72,3],[0,1]] },
  { title:'Ocean Breeze', artist:'Coastal Club', bpm:100, wave:'sine',
    notes:[[64,2],[67,2],[71,2],[72,2],[71,2],[67,2],[64,2],[62,2],[64,4],[0,2],[64,2],[67,2],[71,2],[74,2],[71,2],[67,2],[64,2],[62,2],[64,4],[0,2]] },
];
registerApp('music', {
  name:'Music', width:520, height:640, single:true,
  render(body, win) {
    const D = win.data;
    D.idx = 0; D.playing = false; D.oscs = []; D.timer = null; D.raf = null; D.startAt = 0; D.total = 0;
    body.innerHTML = `
      <div class="music-wrap">
        <div class="music-main">
          <div class="music-disc"></div>
          <div style="text-align:center;"><div class="music-title"></div><div class="music-artist"></div></div>
          <canvas class="music-viz" width="420" height="64"></canvas>
          <div class="music-progress"><div class="mp-fill"></div></div>
          <div class="music-controls">
            <button class="mc-btn" data-a="prev">${I.prev}</button>
            <button class="mc-btn mc-play" data-a="play">${I.play}</button>
            <button class="mc-btn" data-a="next">${I.next}</button>
          </div>
        </div>
        <div class="music-list"></div>
      </div>`;
    const disc = body.querySelector('.music-disc');
    const titleEl = body.querySelector('.music-title');
    const artistEl = body.querySelector('.music-artist');
    const listEl = body.querySelector('.music-list');
    const playBtn = body.querySelector('[data-a="play"]');
    const fillEl = body.querySelector('.mp-fill');
    const viz = body.querySelector('.music-viz');
    const vctx = viz.getContext('2d');
    let analyser = null;
    const midi = m => 440 * Math.pow(2, (m - 69) / 12);
    function renderList() {
      listEl.innerHTML = SONGS.map((s, i) =>
        `<button class="music-track ${i === D.idx ? 'active' : ''}" data-i="${i}"><span class="mt-ic">${appIcon('music')}</span><span><div class="mt-name">${esc(s.title)}</div><div class="mt-artist">${esc(s.artist)}</div></span></button>`).join('');
      listEl.querySelectorAll('.music-track').forEach(b => b.onclick = () => playSong(+b.dataset.i));
    }
    function showSong() {
      const s = SONGS[D.idx];
      titleEl.textContent = s.title; artistEl.textContent = s.artist;
      renderList();
    }
    function stopAll() {
      D.oscs.forEach(o => { try { o.stop(); } catch(e) {} });
      D.oscs = [];
      if (D.timer) { clearInterval(D.timer); D.timer = null; }
      if (D.raf) { cancelAnimationFrame(D.raf); D.raf = null; }
      D.playing = false;
      playBtn.innerHTML = I.play;
      disc.classList.remove('playing');
      fillEl.style.width = '0%';
    }
    function drawViz() {
      const W = viz.width, H = viz.height;
      vctx.clearRect(0, 0, W, H);
      if (!analyser) return;
      const data = new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(data);
      const bars = 28, bw = W / bars;
      for (let i = 0; i < bars; i++) {
        const v = data[Math.floor(i * data.length / bars / 1.4)] / 255;
        const h = Math.max(3, v * H);
        vctx.fillStyle = settings.accent;
        vctx.beginPath();
        vctx.roundRect(i * bw + 2, H - h, bw - 4, h, 3);
        vctx.fill();
      }
      D.raf = requestAnimationFrame(drawViz);
    }
    function playSong(i) {
      const ctx = AudioBus.ensure(); if (!ctx) return;
      stopAll();
      D.idx = i; showSong();
      const song = SONGS[i];
      if (!analyser) { analyser = ctx.createAnalyser(); analyser.fftSize = 128; analyser.connect(AudioBus.gain); }
      const beat = 60 / song.bpm;
      let t = ctx.currentTime + 0.08;
      D.startAt = t;
      D.total = song.notes.reduce((a, n) => a + n[1] * beat, 0);
      song.notes.forEach(([m, b]) => {
        const dur = b * beat;
        if (m > 0) {
          const o = ctx.createOscillator(); o.type = song.wave; o.frequency.value = midi(m);
          const g = ctx.createGain();
          g.gain.setValueAtTime(0.0001, t);
          g.gain.exponentialRampToValueAtTime(0.2, t + 0.02);
          g.gain.exponentialRampToValueAtTime(0.0001, t + dur * 0.94);
          o.connect(g); g.connect(analyser);
          o.start(t); o.stop(t + dur);
          D.oscs.push(o);
        }
        t += dur;
      });
      D.playing = true;
      playBtn.innerHTML = I.pause;
      disc.classList.add('playing');
      drawViz();
      D.timer = setInterval(() => {
        const el = ctx.currentTime - D.startAt;
        fillEl.style.width = clamp(el / D.total * 100, 0, 100) + '%';
        if (el >= D.total) playSong((D.idx + 1) % SONGS.length);
      }, 120);
    }
    playBtn.onclick = () => { if (D.playing) stopAll(); else playSong(D.idx); };
    body.querySelector('[data-a="next"]').onclick = () => playSong((D.idx + 1) % SONGS.length);
    body.querySelector('[data-a="prev"]').onclick = () => playSong((D.idx - 1 + SONGS.length) % SONGS.length);
    body.querySelector('.music-progress').onclick = () => { /* seek restarts song */ playSong(D.idx); };
    win.data.onClose = stopAll;
    showSong();
  },
});

// ---------- Photos ----------
registerApp('photos', {
  name:'Photos', width:800, height:560, single:true,
  render(body, win, opts) {
    const D = win.data;
    D.viewing = null;
    function images() {
      return fsList(['Pictures']).filter(f => f.type === 'file' && ['svg','png','jpg','jpeg','gif','webp'].includes((f.ext || '').toLowerCase()));
    }
    function imgSrc(f) {
      if (f.ext === 'svg') return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(f.content || '');
      return /^data:image\/(?:png|jpe?g|gif|webp);base64,[a-z0-9+/=]+$/i.test(f.content || '') ? f.content : '';
    }
    function renderGrid() {
      const imgs = images();
      body.innerHTML = imgs.length ? `<div class="photos-grid">${imgs.map((f, i) =>
        `<div class="photo-thumb" data-i="${i}"><img src="${imgSrc(f)}" alt="${esc(f.name)}"></div>`).join('')}</div>`
        : `<div class="empty-state">${I.image}<div>No photos yet</div><div style="font-size:12px;">Save a drawing in Paint or add images to Pictures.</div></div>`;
      body.querySelectorAll('.photo-thumb').forEach(t => t.onclick = () => showViewer(+t.dataset.i));
    }
    function showViewer(i) {
      const imgs = images();
      if (!imgs.length) return;
      D.viewing = i;
      const f = imgs[i];
      body.innerHTML = `<div class="photo-viewer">
        <div class="pv-img"><img src="${imgSrc(f)}"></div>
        <div class="pv-bar">
          <button data-a="prev">${I.chevL}</button>
          <span class="pv-name">${esc(f.name)} · ${i + 1} of ${imgs.length}</span>
          <button data-a="next">${I.chevR}</button>
          <button data-a="close">${I.x}</button>
        </div></div>`;
      body.querySelector('[data-a="prev"]').onclick = () => showViewer((i - 1 + imgs.length) % imgs.length);
      body.querySelector('[data-a="next"]').onclick = () => showViewer((i + 1) % imgs.length);
      body.querySelector('[data-a="close"]').onclick = renderGrid;
    }
    renderGrid();
    if (opts && opts.file && opts.file.path) {
      const name = opts.file.path[opts.file.path.length-1];
      const idx = images().findIndex(f => f.name === name);
      if (idx >= 0) showViewer(idx);
    }
    win._openFile = o => { if (o && o.file && o.file.path) { const name = o.file.path[o.file.path.length-1]; const idx = images().findIndex(f => f.name === name); if (idx >= 0) showViewer(idx); } };
  },
});

// ---------- Settings ----------
registerApp('settings', {
  name:'Settings', width:840, height:580, single:true,
  render(body, win, opts) {
    const D = win.data;
    D.page = (opts && opts.page) || 'personalization';
    body.innerHTML = `
      <div class="settings-layout">
        <div class="settings-sidebar">
          <button class="files-side-item" data-p="personalization">${I.palette}<span>Personalization</span></button>
          <button class="files-side-item" data-p="system">${I.pc}<span>System</span></button>
          <button class="files-side-item" data-p="apps">${I.grid}<span>Apps</span></button>
          <button class="files-side-item" data-p="backup">${BK_ICON}<span>Backup &amp; Recovery</span></button>
          <button class="files-side-item" data-p="updates">${UPD_ICON}<span>Updates</span></button>
          <button class="files-side-item" data-p="shortcuts">${I.keyboard}<span>Keyboard</span></button>
        </div>
        <div class="settings-page"></div>
      </div>`;
    const pageEl = body.querySelector('.settings-page');
    function render() {
      body.querySelectorAll('.files-side-item').forEach(b => b.classList.toggle('active', b.dataset.p === D.page));
      if (D.page === 'personalization') renderPersonalization();
      else if (D.page === 'system') renderSystem();
      else if (D.page === 'backup') BK_RENDER(pageEl);
      else if (D.page === 'updates') UPD_RENDER(pageEl);
      else if (D.page === 'shortcuts') renderShortcuts();
      else renderApps();
    }
    function renderPersonalization() {
      const activePreset = PRESET_IDS.includes(settings.preset) ? settings.preset : (settings.theme === 'dark' ? 'midnight-glass' : 'pure-light');
      pageEl.innerHTML = `
        <h2>Personalization</h2><div class="sp-sub">Make Dayo OS yours. For themes, wallpapers, fonts, icons and every visual detail in one place, open the dedicated app:</div>
        <div style="margin:2px 0 14px;"><button class="btn-primary" data-a="open-studio">Open Theme Studio</button></div>
        <div class="set-group"><h3>Theme</h3>
          <div class="seg" data-s="theme">
            <button data-v="light" class="${settings.theme === 'light' ? 'active' : ''}">Light</button>
            <button data-v="dark" class="${settings.theme === 'dark' ? 'active' : ''}">Dark</button>
          </div></div>
        <div class="set-group"><h3>Visual preset</h3>
          <div class="preset-grid">${PRESETS.map(p => `<button class="preset-card ${activePreset === p.id ? 'active' : ''}" data-preset="${p.id}" aria-pressed="${activePreset === p.id}"><span class="preset-swatch preset-${p.id}"></span><span>${p.name}</span><small>${p.theme === 'dark' ? 'Dark' : 'Light'} · ${p.accent}</small></button>`).join('')}</div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">Presets apply a coordinated Dayo design-token set across the desktop and every app. Accent and wallpaper below remain adjustable.</div></div>
        <div class="set-group"><h3>Accent colour</h3>
          <div class="swatch-row">${ACCENTS.map(a => `<button class="swatch ${settings.accent === a ? 'active' : ''}" data-a="${a}" style="background:${a}" title="${a}"></button>`).join('')}</div></div>
        <div class="set-group"><h3>Wallpaper</h3>
          <div class="wp-grid">${WALLPAPERS.map(w => `<div class="wp-card ${settings.wallpaper === w.id ? 'active' : ''}" data-w="${w.id}"><div class="wp-prev wallpaper-${w.id}"></div><div class="wp-name">${w.name}</div></div>`).join('')}</div></div>
        <div class="set-group"><h3>Look</h3>
          <div class="seg" data-s="look">
            <button data-v="macos" class="${settings.look === 'macos' ? 'active' : ''}">macOS</button>
            <button data-v="wildos" class="${settings.look !== 'macos' ? 'active' : ''}">WildOS</button>
          </div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">macOS: floating dock, menu bar, traffic-light buttons. WildOS: Start corner, bottom taskbar, Windows-style frames.</div></div>
        <div class="set-group"><h3>Dock and taskbar</h3>
          <div class="seg" data-s="dockAuto"><button data-v="off" class="${settings.dockAuto === 'on' ? '' : 'active'}">Always shown</button><button data-v="on" class="${settings.dockAuto === 'on' ? 'active' : ''}">Auto-hide</button></div>
          <div class="seg" data-s="dockMag" style="margin-top:8px"><button data-v="off" class="${settings.dockMag === 'on' ? '' : 'active'}">No zoom</button><button data-v="on" class="${settings.dockMag === 'on' ? 'active' : ''}">Zoom on hover</button></div>
          <div class="seg" data-s="dockPos" style="margin-top:8px"><button data-v="bottom" class="${(settings.dockPos || 'bottom') === 'bottom' ? 'active' : ''}">Dock bottom</button><button data-v="left" class="${settings.dockPos === 'left' ? 'active' : ''}">Dock left</button><button data-v="right" class="${settings.dockPos === 'right' ? 'active' : ''}">Dock right</button></div>
          <div class="seg" data-s="dockSize" style="margin-top:8px"><button data-v="compact" class="${settings.dockSize === 'compact' ? 'active' : ''}">Dock compact</button><button data-v="standard" class="${!settings.dockSize || settings.dockSize === 'standard' ? 'active' : ''}">Dock standard</button><button data-v="large" class="${settings.dockSize === 'large' ? 'active' : ''}">Dock large</button></div>
          <div class="seg" data-s="dockAlign" style="margin-top:8px"><button data-v="left" class="${settings.dockAlign === 'left' ? 'active' : ''}">Dock align left/start</button><button data-v="center" class="${!settings.dockAlign || settings.dockAlign === 'center' ? 'active' : ''}">Dock centered</button><button data-v="right" class="${settings.dockAlign === 'right' ? 'active' : ''}">Dock align right/end</button></div>
          <div class="seg" data-s="dockSpacing" style="margin-top:8px"><button data-v="compact" class="${settings.dockSpacing === 'compact' ? 'active' : ''}">Dock spacing tight</button><button data-v="standard" class="${!settings.dockSpacing || settings.dockSpacing === 'standard' ? 'active' : ''}">Dock spacing standard</button><button data-v="airy" class="${settings.dockSpacing === 'airy' ? 'active' : ''}">Dock spacing airy</button></div>
          <div class="seg" data-s="dockMaterial" style="margin-top:8px"><button data-v="glass" class="${!settings.dockMaterial || settings.dockMaterial === 'glass' ? 'active' : ''}">Glass dock</button><button data-v="solid" class="${settings.dockMaterial === 'solid' ? 'active' : ''}">Solid dock</button><button data-v="minimal" class="${settings.dockMaterial === 'minimal' ? 'active' : ''}">Minimal dock</button></div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">Auto-hide shows the dock (macOS look) or taskbar (WildOS look) at the screen edge. Zoom enlarges dock icons under the pointer. Dock position applies to the floating dock.</div></div>
        <div class="set-group"><h3>Motion</h3>
          <div class="seg" data-s="motion">
            <button data-v="system" class="${!settings.motion || settings.motion === 'system' ? 'active' : ''}">System</button>
            <button data-v="full" class="${settings.motion === 'full' ? 'active' : ''}">Full</button>
            <button data-v="reduced" class="${settings.motion === 'reduced' ? 'active' : ''}">Reduced</button>
          </div></div>
        <div class="set-group"><h3>Notification sound</h3>
          <div class="seg" data-s="notifSound">
            <button data-v="off" class="${!(settings.notifSound === true || settings.notifSound === 'on') ? 'active' : ''}">Off</button>
            <button data-v="on" class="${settings.notifSound === true || settings.notifSound === 'on' ? 'active' : ''}">On</button>
          </div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">A short chime when a notification toast appears. Do Not Disturb (Focus assist) silences toasts and sound.</div></div>
        <div class="set-group"><h3>Custom wallpaper</h3>
          <button class="btn-ghost" data-wp-upload>Upload image…</button>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">Stored on this device only. Maximum 8 MB.</div></div>
        <div class="set-group"><h3>Taskbar position</h3>
          <div class="seg" data-s="taskbarPos">
            <button data-v="bottom" class="${settings.taskbarPos === 'bottom' ? 'active' : ''}">Bottom</button>
            <button data-v="left" class="${settings.taskbarPos === 'left' ? 'active' : ''}">Left</button>
            <button data-v="right" class="${settings.taskbarPos === 'right' ? 'active' : ''}">Right</button>
          </div></div>
        <div class="set-group"><h3>Taskbar size</h3>
          <div class="seg" data-s="taskbarSize">
            <button data-v="small" class="${settings.taskbarSize === 'small' ? 'active' : ''}">Small</button>
            <button data-v="medium" class="${settings.taskbarSize === 'medium' ? 'active' : ''}">Medium</button>
            <button data-v="large" class="${settings.taskbarSize === 'large' ? 'active' : ''}">Large</button>
          </div></div>`;
      pageEl.querySelectorAll('.seg').forEach(seg => seg.querySelectorAll('button').forEach(b => b.onclick = () => {
        settings[seg.dataset.s] = b.dataset.v;
        if (seg.dataset.s === 'theme') { settings.preset = b.dataset.v === 'dark' ? 'midnight-glass' : 'pure-light'; settings.appearance = b.dataset.v; }
        applySettings(); render();
      }));
      const studioBtn = pageEl.querySelector('[data-a="open-studio"]');
      if (studioBtn) studioBtn.onclick = () => openApp('themestudio');
      pageEl.querySelectorAll('.preset-card').forEach(card => card.onclick = () => {
        const preset = PRESETS.find(p => p.id === card.dataset.preset);
        if (!preset) return;
        settings.preset = preset.id;
        settings.theme = preset.theme;
        settings.accent = preset.accent;
        settings.wallpaper = preset.wallpaper;
        settings.appearance = 'theme';
        applySettings(); render();
      });
      pageEl.querySelectorAll('.swatch').forEach(s => s.onclick = () => {
        if (settings.preset === 'custom' && typeof setThemeToken === 'function') setThemeToken('primary', s.dataset.a);
        else { settings.accent = s.dataset.a; applySettings(); }
        render();
      });
      pageEl.querySelectorAll('.wp-card').forEach(c => c.onclick = () => { settings.wallpaper = c.dataset.w; applySettings(); render(); });
    }
    function renderShortcuts() {
      const enabled = settings.shortcutsEnabled !== 'off';
      const lpKey = settings.launchpadKey || 'f4';
      const wgKey = settings.widgetsKey || 'ctrl+alt+w';
      const lpCombos = { 'f4': 'F4', 'ctrl+alt+space': 'Ctrl+Alt+Space', 'ctrl+alt+l': 'Ctrl+Alt+L' };
      const wgCombos = { 'ctrl+alt+w': 'Ctrl+Alt+W', 'ctrl+alt+g': 'Ctrl+Alt+G', 'ctrl+alt+space': 'Ctrl+Alt+Space' };
      const conflict = lpKey === wgKey;
      pageEl.innerHTML = `
        <h2>Keyboard shortcuts</h2><div class="sp-sub">View, search and customize Dayo OS shortcuts. Start and Escape always work so you can never get stuck.</div>
        <div class="set-group"><h3>Shortcuts</h3>
          <div class="seg"><button data-v="on" class="${enabled ? 'active' : ''}">Enabled</button><button data-v="off" class="${!enabled ? 'active' : ''}">Disabled</button></div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">When disabled, window-switching and snapping shortcuts stop working. Some combinations are reserved by your browser or operating system and may not reach Dayo OS.</div></div>
        <div class="set-group"><h3>Customize</h3>
          <div class="shortcut-row"><span class="sc-desc">Launchpad</span><select id="sc-lp" aria-label="Launchpad shortcut">${Object.entries(lpCombos).map(([v, label]) => `<option value="${v}" ${v === lpKey ? 'selected' : ''}>${label}</option>`).join('')}</select></div>
          <div class="shortcut-row"><span class="sc-desc">Widgets panel</span><select id="sc-wg" aria-label="Widgets shortcut">${Object.entries(wgCombos).map(([v, label]) => `<option value="${v}" ${v === wgKey ? 'selected' : ''}>${label}</option>`).join('')}</select></div>
          ${conflict ? '<div style="font-size:12px;color:#b45309;margin:6px 2px;">These two shortcuts are currently the same key combination, so one of the panels will win. Choose different combinations.</div>' : ''}
          <button class="btn-ghost" data-a="sc-reset" style="margin-top:10px;">Reset defaults</button></div>
        <div class="set-group"><h3>All shortcuts</h3>
          <input id="sc-search" class="field" type="search" placeholder="Search shortcuts" aria-label="Search shortcuts" style="width:100%;margin-bottom:8px;">
          <div id="sc-list"></div></div>`;
      const rows = [
        { k: lpCombos[lpKey] || 'F4', d: 'Open or close Launchpad' },
        { k: wgCombos[wgKey] || 'Ctrl+Alt+W', d: 'Show or hide the Widgets panel' },
        { k: 'Alt+Tab', d: 'Switch between open windows (keep Alt held; Shift+Tab goes backward)' },
        { k: 'Alt+F4', d: 'Close the active window (your browser may intercept this)' },
        { k: 'Ctrl+Shift+Tab', d: 'Cycle backward through open windows' },
        { k: 'Win / Ctrl+Esc', d: 'Open Start and global search' },
        { k: 'Win/Ctrl+D', d: 'Show desktop, or restore windows' },
        { k: 'Ctrl+Alt+←/→', d: 'Switch workspace' },
        { k: 'Ctrl+Alt+1–4', d: 'Snap active window to a screen corner' },
        { k: 'Ctrl+Shift+←/→', d: 'Snap active window to the left or right half' },
        { k: 'Ctrl+Shift+↑/↓', d: 'Maximize active window, or restore it' },
        { k: 'Ctrl+Shift+F', d: 'Toggle browser full screen' },
        { k: 'Esc', d: 'Close menus, Launchpad, widgets and Mission Control' },
        { k: 'Double-click title bar', d: 'Maximize or restore a window' },
      ];
      const listEl = pageEl.querySelector('#sc-list');
      const searchEl = pageEl.querySelector('#sc-search');
      const draw = () => {
        const q = (searchEl.value || '').toLowerCase();
        const hits = rows.filter(r => (r.k + ' ' + r.d).toLowerCase().includes(q));
        listEl.innerHTML = hits.length
          ? hits.map(r => `<div class="shortcut-row"><span class="sc-keys">${esc(r.k)}</span><span class="sc-desc">${esc(r.d)}</span></div>`).join('')
          : '<div style="font-size:13px;color:var(--text-dim);padding:8px 2px;">No matching shortcuts</div>';
      };
      searchEl.addEventListener('input', draw);
      draw();
      pageEl.querySelectorAll('.seg button').forEach(b => b.onclick = () => { settings.shortcutsEnabled = b.dataset.v; applySettings(); render(); });
      pageEl.querySelector('#sc-lp').onchange = e => { settings.launchpadKey = e.target.value; applySettings(); render(); };
      pageEl.querySelector('#sc-wg').onchange = e => { settings.widgetsKey = e.target.value; applySettings(); render(); };
      pageEl.querySelector('[data-a="sc-reset"]').onclick = () => {
        delete settings.launchpadKey; delete settings.widgetsKey; settings.shortcutsEnabled = 'on';
        applySettings(); render();
      };
    }
    function renderSystem() {
      const used = fsSize(FS);
      const total = 16 * 1024 * 1024;
      const currentUser = (DAYO.user && DAYO.user.username) || (DAYO.guest ? 'Guest' : 'Dayo User');
      pageEl.innerHTML = `
        <h2>System</h2><div class="sp-sub">About this device.</div>
        <div style="display:flex;gap:18px;align-items:center;margin-bottom:20px;">
          <div class="about-logo">${logoSvg()}</div>
          <div><div style="font-size:22px;font-weight:700;">Dayo OS</div>
          <div style="color:var(--text-dim);font-size:13px;">Version 1.0 “Sunrise” · Web Edition</div>
          <div style="color:var(--text-dim);font-size:13px;">User: ${esc(currentUser)} · Browser environment</div></div>
        </div>
        <div class="set-group"><h3>Storage</h3>
          <div style="font-size:13px;">${fmtSize(used)} used in Dayo Drive</div>
          <div class="storage-bar"><div class="sb-fill" style="width:${clamp(used / total * 100, used ? 1 : 0, 100)}%"></div></div>
          <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">Virtual Dayo Drive usage. Signed-in accounts sync to the server allowance; guest data remains in this browser.</div></div>
        <div class="set-group"><h3>Quick toggles</h3>
          <div class="seg" data-s="wifi"><button data-v="true" class="${settings.wifi ? 'active' : ''}">Wi-Fi on</button><button data-v="false" class="${!settings.wifi ? 'active' : ''}">Wi-Fi off</button></div>
        </div>
        <div class="set-group"><h3>Reset</h3>
          <button class="btn-ghost" data-a="reset" style="color:#e81123;">Reset Dayo OS (clear all data)</button></div>`;
      pageEl.querySelectorAll('.seg button').forEach(b => b.onclick = () => { settings.wifi = b.dataset.v === 'true'; applySettings(); renderTray(); render(); });
      pageEl.querySelector('[data-a="reset"]').onclick = () => {
        ['dayo_fs','dayo_settings','dayo_notes','dayo_recent','dayo_iconpos','dayo_iconimg','dayo_welcomed','dayo_calendar','dayo_mail','dayo_mail_sent','dayo_pinned','dayo_shortcuts','dayo_installed','dayo_runtimes','dayo_desks','dayo_labels','dayo_lp_folders','dayo_notifications','dayo_wallpaper','dayo_after_restore','dayo_hidden','dayo_wingeom','dayo_searches','dayo_appicons'].forEach(k => store.del(k));
        location.reload();
      };
    }
    function renderApps() {
      pageEl.innerHTML = `<h2>Apps</h2><div class="sp-sub">Everything installed on Dayo OS.</div>` +
        Object.values(APPS).map(a => `<div class="app-row"><span class="ar-ic">${appIcon(a.id)}</span><span class="ar-name">${esc(a.name)}</span><button class="btn-ghost" data-app="${a.id}">Open</button></div>`).join('');
      pageEl.querySelectorAll('[data-app]').forEach(b => b.onclick = () => openApp(b.dataset.app));
    }
    body.querySelectorAll('.files-side-item').forEach(b => b.onclick = () => { D.page = b.dataset.p; render(); });
    win._openFile = o => { if (o && o.page) { D.page = o.page; render(); } };
    render();
  },
});

// ---------- Terminal ----------
registerApp('terminal', {
  name:'Terminal', width:720, height:480, single:true,
  render(body, win) {
    const D = win.data;
    D.cwd = []; D.history = []; D.hi = -1;
    body.innerHTML = `<div class="terminal-wrap"><div class="terminal-out"></div>
      <div class="terminal-in"><span class="t-prompt"></span><input spellcheck="false" autocomplete="off"></div></div>`;
    const out = body.querySelector('.terminal-out');
    const input = body.querySelector('input');
    const promptEl = body.querySelector('.t-prompt');
    function promptStr() { return `dayo@dayo-os:~${D.cwd.length ? '/' + D.cwd.join('/') : ''}$`; }
    function print(html) { out.innerHTML += html + '\n'; out.scrollTop = out.scrollHeight; }
    function printText(t) { print(esc(t)); }
    function updatePrompt() { promptEl.textContent = promptStr(); }
    const HELP = `Dayo OS Terminal — available commands:
  help              Show this help
  ls [path]         List files
  cd <folder>       Change directory (cd .. goes up, cd ~ goes home)
  pwd               Print working directory
  cat <file>        Print a file's contents
  echo <text>       Print text
  clear             Clear the terminal
  whoami            Who am I?
  date              Current date and time
  neofetch          System information
  open <app>        Open an app (files, write, music, ...)
  theme dark|light  Switch theme
  dayo              Show the Dayo OS banner
  exit              Close the terminal`;
    const BANNER = `
        \\  |  /
      .-\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"-.
     /   .-\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"-.
    |   /  Dayo OS  \\   |
     \\   '-\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"-'
      '-\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"-'
        /  |  \\
`;
    function run(raw) {
      const line = raw.trim();
      print(`<span class="t-prompt">${esc(promptStr())}</span> ${esc(raw)}`);
      if (!line) return;
      D.history.push(line); D.hi = D.history.length;
      const [cmd, ...args] = line.split(/\s+/);
      const arg = args.join(' ');
      switch (cmd.toLowerCase()) {
        case 'help': printText(HELP); break;
        case 'clear': out.innerHTML = ''; break;
        case 'pwd': printText('/home/dayo' + (D.cwd.length ? '/' + D.cwd.join('/') : '')); break;
        case 'whoami': printText('dayo'); break;
        case 'date': printText(new Date().toString()); break;
        case 'echo': printText(arg); break;
        case 'dayo': print(BANNER); break;
        case 'version': printText('Dayo OS 1.0 "Sunrise" (Web Edition)'); break;
        case 'ls': {
          const target = arg ? resolvePath(arg) : D.cwd;
          const node = fsNode(target);
          if (!node || node.type !== 'folder') { printText(`ls: cannot access '${arg}': No such file or directory`); break; }
          const items = fsList(target);
          print(items.length ? items.map(i => i.type === 'folder' ? `<span class="t-accent">${esc(i.name)}/</span>` : esc(i.name)).join('  ') : '<span class="t-dim">(empty)</span>');
          break;
        }
        case 'cd': {
          if (!arg || arg === '~') { D.cwd = []; break; }
          if (arg === '..') { D.cwd.pop(); break; }
          const target = resolvePath(arg);
          const node = fsNode(target);
          if (!node || node.type !== 'folder') { printText(`cd: no such directory: ${arg}`); break; }
          D.cwd = target; break;
        }
        case 'cat': {
          if (!arg) { printText('cat: missing file name'); break; }
          const target = resolvePath(arg);
          const node = fsNode(target);
          if (!node || node.type !== 'file') { printText(`cat: ${arg}: No such file`); break; }
          printText((node.content || '').replace(/<[^>]*>/g, ''));
          break;
        }
        case 'open': {
          const app = (arg || '').toLowerCase();
          if (APPS[app]) { printText(`Opening ${APPS[app].name}…`); openApp(app); }
          else printText(`open: unknown app '${arg}'. Try: ${Object.keys(APPS).join(', ')}`);
          break;
        }
        case 'theme': {
          if (arg === 'dark' || arg === 'light') { settings.theme = arg; applySettings(); printText(`Theme set to ${arg}`); }
          else printText('Usage: theme dark|light');
          break;
        }
        case 'neofetch': {
          print(`<span class="t-accent">dayo@dayo-os</span>
-----------------
OS: Dayo OS 1.0 "Sunrise" (Web Edition)
Host: DayoPC
Kernel: dayo-kernel 6.9.0-dayo
Shell: dayo-sh 1.0
Theme: ${settings.theme} · Accent ${settings.accent}
Storage: ${fmtSize(fsSize(FS))} used
Uptime: ${Math.floor((Date.now() - (D.bootTime || Date.now())) / 1000)}s`);
          break;
        }
        case 'exit': win.close(); break;
        default: printText(`dayo-sh: command not found: ${cmd}. Type "help" for commands.`);
      }
      updatePrompt();
    }
    function resolvePath(p) {
      if (p.startsWith('~')) p = p.slice(1);
      const parts = p.split('/').filter(Boolean);
      let base = p.startsWith('/') ? [] : [...D.cwd];
      for (const part of parts) { if (part === '..') base.pop(); else if (part !== '.') base.push(part); }
      return base;
    }
    D.bootTime = Date.now();
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') { run(input.value); input.value = ''; }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (D.hi > 0) { D.hi--; input.value = D.history[D.hi] || ''; } }
      else if (e.key === 'ArrowDown') { e.preventDefault(); if (D.hi < D.history.length) { D.hi++; input.value = D.history[D.hi] || ''; } }
    });
    body.addEventListener('click', () => input.focus());
    print(BANNER);
    printText('Dayo OS Terminal — type "help" to get started.');
    updatePrompt();
    setTimeout(() => input.focus(), 50);
  },
});

// ---------- Calculator ----------
registerApp('calculator', {
  name:'Calculator', width:340, height:500, single:true,
  render(body, win) {
    const D = win.data;
    D.cur = '0'; D.prev = null; D.op = null; D.waiting = false;
    body.innerHTML = `
      <div class="calc-wrap" tabindex="0">
        <div class="calc-display"><div class="cd-expr"></div><div class="cd-val">0</div></div>
        <div class="calc-grid">
          <button class="calc-btn" data-k="clear">C</button><button class="calc-btn" data-k="neg">±</button><button class="calc-btn" data-k="pct">%</button><button class="calc-btn op" data-k="op" data-v="/">÷</button>
          <button class="calc-btn" data-k="d" data-v="7">7</button><button class="calc-btn" data-k="d" data-v="8">8</button><button class="calc-btn" data-k="d" data-v="9">9</button><button class="calc-btn op" data-k="op" data-v="*">×</button>
          <button class="calc-btn" data-k="d" data-v="4">4</button><button class="calc-btn" data-k="d" data-v="5">5</button><button class="calc-btn" data-k="d" data-v="6">6</button><button class="calc-btn op" data-k="op" data-v="-">−</button>
          <button class="calc-btn" data-k="d" data-v="1">1</button><button class="calc-btn" data-k="d" data-v="2">2</button><button class="calc-btn" data-k="d" data-v="3">3</button><button class="calc-btn op" data-k="op" data-v="+">+</button>
          <button class="calc-btn" data-k="back">⌫</button><button class="calc-btn" data-k="d" data-v="0">0</button><button class="calc-btn" data-k="d" data-v=".">.</button><button class="calc-btn eq" data-k="eq">=</button>
        </div>
      </div>`;
    const wrap = body.querySelector('.calc-wrap');
    const valEl = body.querySelector('.cd-val');
    const exprEl = body.querySelector('.cd-expr');
    function show() { valEl.textContent = D.cur; exprEl.textContent = D.prev != null && D.op ? `${D.prev} ${D.op}` : ''; }
    function calc(a, b, op) {
      a = parseFloat(a); b = parseFloat(b);
      switch (op) { case '+': return a + b; case '-': return a - b; case '*': return a * b; case '/': return b === 0 ? NaN : a / b; }
      return b;
    }
    function press(k, v) {
      if (k === 'd') {
        if (D.waiting) { D.cur = v === '.' ? '0.' : v; D.waiting = false; }
        else if (D.cur === '0' && v !== '.') D.cur = v;
        else if (v === '.' && D.cur.includes('.')) return;
        else D.cur += v;
      } else if (k === 'op') {
        if (D.prev != null && D.op && !D.waiting) { D.cur = String(Math.round(calc(D.prev, D.cur, D.op) * 1e10) / 1e10); }
        D.prev = D.cur; D.op = v; D.waiting = true;
      } else if (k === 'eq') {
        if (D.prev != null && D.op) {
          const r = calc(D.prev, D.cur, D.op);
          D.cur = isNaN(r) ? 'Error' : String(Math.round(r * 1e10) / 1e10);
          D.prev = null; D.op = null; D.waiting = true;
        }
      } else if (k === 'clear') { D.cur = '0'; D.prev = null; D.op = null; D.waiting = false; }
      else if (k === 'back') { D.cur = D.cur.length > 1 ? D.cur.slice(0, -1) : '0'; }
      else if (k === 'neg') { D.cur = String(-parseFloat(D.cur)); }
      else if (k === 'pct') { D.cur = String(parseFloat(D.cur) / 100); }
      show();
    }
    wrap.querySelectorAll('.calc-btn').forEach(b => b.onclick = () => { press(b.dataset.k, b.dataset.v); wrap.focus(); });
    wrap.addEventListener('keydown', e => {
      if (/[0-9.]/.test(e.key)) press('d', e.key);
      else if (e.key === '+') press('op', '+');
      else if (e.key === '-') press('op', '-');
      else if (e.key === '*' || e.key === 'x') press('op', '*');
      else if (e.key === '/') { e.preventDefault(); press('op', '/'); }
      else if (e.key === 'Enter' || e.key === '=') press('eq');
      else if (e.key === 'Backspace') press('back');
      else if (e.key === 'Escape') press('clear');
    });
    show();
    setTimeout(() => wrap.focus(), 50);
  },
});

// ---------- Paint ----------
registerApp('paint', {
  name:'Paint', width:800, height:580,
  render(body, win) {
    const D = win.data;
    D.color = '#2563eb'; D.size = 5; D.eraser = false; D.drawing = false; D.last = null;
    const COLORS = ['#111827','#ef4444','#f97316','#f59e0b','#22c55e','#3b82f6','#8b5cf6','#ec4899','#ffffff'];
    body.innerHTML = `
      <div class="paint-wrap">
        <div class="app-toolbar">
          <div class="paint-colors">${COLORS.map(c => `<button class="paint-swatch ${c === D.color ? 'active' : ''}" data-c="${c}" style="background:${c}" title="${c}"></button>`).join('')}
            <input type="color" data-a="custom" value="#2563eb" style="width:30px;height:30px;border:none;background:none;cursor:pointer;" title="Custom colour"></div>
          <div class="tb-sep"></div>
          <span style="font-size:12px;color:var(--text-dim);">Size</span>
          <input type="range" data-a="size" min="1" max="30" value="5" style="accent-color:var(--accent);">
          <button class="tbtn" data-a="eraser">${I.eraser} Eraser</button>
          <button class="tbtn" data-a="clear">${I.trash} Clear</button>
          <div style="flex:1"></div>
          <button class="tbtn" data-a="save">${I.save} Save to Pictures</button>
        </div>
        <div class="paint-canvas-wrap"><canvas></canvas></div>
      </div>`;
    const wrap = body.querySelector('.paint-canvas-wrap');
    const canvas = body.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    function resize() {
      const r = wrap.getBoundingClientRect();
      const img = document.createElement('canvas');
      img.width = canvas.width; img.height = canvas.height;
      if (canvas.width) img.getContext('2d').drawImage(canvas, 0, 0);
      canvas.width = r.width; canvas.height = r.height;
      ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, canvas.width, canvas.height);
      if (img.width) ctx.drawImage(img, 0, 0);
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    }
    function pos(e) { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
    canvas.addEventListener('pointerdown', e => { D.drawing = true; D.last = pos(e); canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => {
      if (!D.drawing) return;
      const p = pos(e);
      ctx.strokeStyle = D.eraser ? '#ffffff' : D.color;
      ctx.lineWidth = D.eraser ? D.size * 3 : D.size;
      ctx.beginPath(); ctx.moveTo(D.last.x, D.last.y); ctx.lineTo(p.x, p.y); ctx.stroke();
      D.last = p;
    });
    const stop = () => D.drawing = false;
    canvas.addEventListener('pointerup', stop);
    canvas.addEventListener('pointercancel', stop);
    body.querySelectorAll('.paint-swatch').forEach(s => s.onclick = () => {
      D.color = s.dataset.c; D.eraser = false;
      body.querySelectorAll('.paint-swatch').forEach(x => x.classList.toggle('active', x === s));
      body.querySelector('[data-a="eraser"]').classList.remove('active');
    });
    body.querySelector('[data-a="custom"]').addEventListener('input', e => { D.color = e.target.value; D.eraser = false; });
    body.querySelector('[data-a="size"]').addEventListener('input', e => D.size = +e.target.value);
    body.querySelector('[data-a="eraser"]').onclick = e => { D.eraser = !D.eraser; e.currentTarget.classList.toggle('active', D.eraser); };
    body.querySelector('[data-a="clear"]').onclick = () => { ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, canvas.width, canvas.height); };
    body.querySelector('[data-a="save"]').onclick = () => {
      const pics = fsNode(['Pictures']);
      let name = 'Drawing.png', i = 2;
      while (pics.children[name]) name = `Drawing ${i++}.png`;
      pics.children[name] = { type:'file', ext:'png', content: canvas.toDataURL('image/png'), modified: Date.now() };
      fsSave();
      notify('Paint', `Saved "${name}" to Pictures`, 'paint');
    };
    new ResizeObserver(resize).observe(wrap);
    resize();
  },
});
