
/* ================================================================
   Dayo OS — apps part 1: Files, Write, Tables, Slides, Notes.
   ================================================================ */

// App-specific styles (injected so the OS stays one file)
const appStyle = document.createElement('style');
appStyle.textContent = `
/* Files */
.files-layout { display:flex; height:100%; }
.files-sidebar { width:190px; flex:none; border-right:1px solid var(--border); padding:10px 8px; overflow:auto; }
.files-side-item { display:flex; align-items:center; gap:10px; width:100%; padding:8px 10px; border-radius:9px; font-size:13px; text-align:left; }
.files-side-item:hover { background:var(--hover); }
.files-side-item.active { background:var(--accent-soft); color:var(--accent); font-weight:600; }
.files-side-item svg { width:17px; height:17px; flex:none; }
.files-main { flex:1; display:flex; flex-direction:column; min-width:0; }
.files-crumbs { display:flex; align-items:center; gap:2px; padding:8px 12px; border-bottom:1px solid var(--border); font-size:13px; flex:none; overflow:hidden; }
.files-crumbs button { padding:4px 8px; border-radius:6px; white-space:nowrap; }
.files-crumbs button:hover { background:var(--hover); }
.files-crumbs .crumb-sep { color:var(--text-dim); }
.files-crumbs .crumb-cur { font-weight:600; }
.files-scroll { flex:1; overflow:auto; padding:14px; }
.file-grid { display:grid; grid-template-columns:repeat(auto-fill, 96px); gap:6px; }
.file-item { display:flex; flex-direction:column; align-items:center; gap:7px; padding:12px 6px; border-radius:10px; cursor:pointer; }
.file-item:hover { background:var(--hover); }
.file-item.selected { background:var(--accent-soft); }
.file-item .fi-ic { width:46px; height:46px; }
.file-item .fi-ic svg { width:100%; height:100%; }
.file-item .fi-name { font-size:12px; text-align:center; line-height:1.25; word-break:break-word; max-height:30px; overflow:hidden; }
.file-list { width:100%; border-collapse:collapse; font-size:13px; }
.file-list th { text-align:left; padding:6px 10px; color:var(--text-dim); font-weight:500; border-bottom:1px solid var(--border); }
.file-list td { padding:7px 10px; border-bottom:1px solid var(--border); }
.file-list tr:hover td { background:var(--hover); }
.file-list tr.selected td { background:var(--accent-soft); }
.file-list .fl-ic { width:26px; height:26px; display:inline-block; vertical-align:middle; margin-right:8px; }
.file-list .fl-ic svg { width:100%; height:100%; }
.files-search { width:170px; }
/* Write */
.write-editor { flex:1; overflow:auto; padding:26px 34px; }
.write-doc { max-width:720px; margin:0 auto; min-height:100%; outline:none; font-size:15px; line-height:1.65; }
.write-doc h1 { font-size:26px; margin:14px 0 8px; }
.write-doc h2 { font-size:20px; margin:12px 0 6px; }
.write-doc ul, .write-doc ol { padding-left:26px; }
.write-toolbar select { background:var(--input-bg); border:1px solid var(--border); border-radius:7px; padding:5px 6px; font-size:13px; }
/* Tables */
.tables-wrap { flex:1; overflow:auto; }
.tables-grid { border-collapse:collapse; font-size:13px; }
.tables-grid th, .tables-grid td { border:1px solid var(--border); min-width:96px; padding:6px 8px; }
.tables-grid th { background:var(--input-bg); color:var(--text-dim); font-weight:600; text-align:center; min-width:34px; }
.tables-grid td { outline:none; }
.tables-grid td:focus { background:var(--accent-soft); box-shadow:inset 0 0 0 2px var(--accent); }
.tables-grid td.num { text-align:right; }
/* Slides */
.slides-layout { display:flex; height:100%; }
.slides-list { width:170px; flex:none; border-right:1px solid var(--border); padding:10px; overflow:auto; display:flex; flex-direction:column; gap:8px; }
.slide-thumb { border:2px solid var(--border); border-radius:10px; padding:10px; min-height:84px; cursor:pointer; background:var(--input-bg); }
.slide-thumb.active { border-color:var(--accent); }
.slide-thumb .st-num { font-size:10px; color:var(--text-dim); }
.slide-thumb .st-title { font-size:12px; font-weight:600; margin-top:3px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.slide-thumb .st-body { font-size:11px; color:var(--text-dim); margin-top:2px; overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }
.slides-editor { flex:1; padding:26px 34px; overflow:auto; }
.slides-editor input { width:100%; font-size:26px; font-weight:700; border:none; background:none; outline:none; padding:6px 0; border-bottom:2px solid var(--border); margin-bottom:14px; }
.slides-editor textarea { width:100%; min-height:220px; border:none; background:none; outline:none; font-size:16px; line-height:1.6; resize:vertical; }
.present-overlay { position:fixed; inset:0; background:#000; z-index:9800; display:flex; align-items:center; justify-content:center; color:#fff; }
.present-slide { max-width:900px; width:88%; text-align:center; }
.present-slide h1 { font-size:52px; margin-bottom:22px; }
.present-slide p { font-size:24px; line-height:1.6; color:#d4d4d4; white-space:pre-wrap; }
.present-nav { position:absolute; bottom:26px; left:0; right:0; display:flex; justify-content:center; gap:12px; }
.present-nav button { width:48px; height:48px; border-radius:50%; background:rgba(255,255,255,.14); color:#fff; display:flex; align-items:center; justify-content:center; }
.present-nav button:hover { background:rgba(255,255,255,.28); }
.present-nav svg { width:20px; height:20px; }
/* Notes */
.notes-layout { display:flex; height:100%; }
.notes-list { width:230px; flex:none; border-right:1px solid var(--border); display:flex; flex-direction:column; }
.notes-list .nl-items { flex:1; overflow:auto; padding:8px; }
.note-item { padding:10px 12px; border-radius:10px; cursor:pointer; margin-bottom:4px; }
.note-item:hover { background:var(--hover); }
.note-item.active { background:var(--accent-soft); }
.note-item .ni-title { font-size:13px; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.note-item .ni-preview { font-size:12px; color:var(--text-dim); margin-top:2px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.note-item .ni-time { font-size:11px; color:var(--text-dim); margin-top:3px; }
.notes-editor { flex:1; display:flex; flex-direction:column; padding:18px 24px; }
.notes-editor input { font-size:20px; font-weight:700; border:none; background:none; outline:none; padding:4px 0 10px; border-bottom:1px solid var(--border); margin-bottom:12px; }
.notes-editor textarea { flex:1; border:none; background:none; outline:none; font-size:14px; line-height:1.65; resize:none; }
`;
document.head.appendChild(appStyle);

// ---------- Shared dialog ----------
function modalDialog({ title, label, value = '', okText = 'OK', onOk }) {
  const wrap = document.createElement('div');
  wrap.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.38);z-index:9900;display:flex;align-items:center;justify-content:center;';
  wrap.innerHTML = `<div class="panel" style="position:relative;width:380px;max-width:92vw;padding:20px;">
    <div style="font-weight:600;font-size:15px;margin-bottom:12px;">${esc(title)}</div>
    ${label ? `<div style="font-size:13px;color:var(--text-dim);margin-bottom:6px;">${esc(label)}</div>` : ''}
    <input class="field" style="width:100%;" value="${esc(value)}">
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;">
      <button class="btn-ghost" data-x="cancel">Cancel</button>
      <button class="btn-primary" data-x="ok">${esc(okText)}</button>
    </div></div>`;
  document.body.appendChild(wrap);
  const input = wrap.querySelector('input');
  const prevFocus = document.activeElement;
  input.focus(); input.select();
  const close = () => {
    wrap.remove();
    if (prevFocus && typeof prevFocus.focus === 'function') prevFocus.focus();
  };
  wrap.querySelector('[data-x="cancel"]').onclick = close;
  wrap.querySelector('[data-x="ok"]').onclick = () => { const v = input.value.trim(); if (v) { close(); onOk(v); } };
  input.addEventListener('keydown', e => { if (e.key === 'Enter') wrap.querySelector('[data-x="ok"]').click(); if (e.key === 'Escape') close(); });
  wrap.addEventListener('keydown', e => {
    if (e.key !== 'Tab') return;
    const focusable = [...wrap.querySelectorAll('button, input, select, textarea, [href], [tabindex]:not([tabindex="-1"])')]
      .filter(el => !el.disabled && el.offsetParent !== null);
    if (!focusable.length) return;
    const first = focusable[0], last = focusable[focusable.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
  wrap.addEventListener('mousedown', e => { if (e.target === wrap) close(); });
}

// Write documents are user-authored HTML. Parse without executing, then keep
// only inert formatting markup/attributes before the content is rendered again.
function sanitizeWriteHTML(html) {
  const ALLOWED = new Set(['a','b','blockquote','br','div','em','font','h1','h2','h3','i','li','ol','p','span','strong','sub','sup','u','ul']);
  const doc = new DOMParser().parseFromString(String(html || ''), 'text/html');
  const safeStyle = value => value.split(';').map(part => part.trim()).filter(part =>
    /^(text-align|font-size|font-weight|font-style|text-decoration)\s*:/i.test(part)).join('; ');
  const walk = node => {
    [...node.childNodes].forEach(child => {
      if (child.nodeType !== 1) return;
      const tag = child.tagName.toLowerCase();
      if (!ALLOWED.has(tag)) {
        child.replaceWith(...child.childNodes);
        walk(node);
        return;
      }
      [...child.attributes].forEach(attr => {
        const name = attr.name.toLowerCase();
        const value = attr.value.trim();
        if (name === 'style') {
          const cleaned = safeStyle(value);
          if (cleaned) child.setAttribute('style', cleaned); else child.removeAttribute(attr.name);
        } else if (name === 'href') {
          if (!/^(https?:|mailto:|#|\/)/i.test(value)) child.removeAttribute(attr.name);
        } else if (!['class','title','align','color','face','size'].includes(name)) {
          child.removeAttribute(attr.name);
        }
      });
      walk(child);
    });
  };
  walk(doc.body);
  return doc.body.innerHTML;
}

function fileIconFor(name, node) {
  if (node.type === 'folder') return appIcon('files');
  const ext = (node.ext || '').toLowerCase();
  if (ext === 'csv') return appIcon('tables');
  if (['svg','png','jpg','jpeg','gif','webp'].includes(ext)) return appIcon('photos');
  if (ext === 'slides') return appIcon('slides');
  return appIcon('write');
}
function openFileAt(path) {
  const node = fsNode(path); if (!node || node.type !== 'file') return;
  const name = path[path.length - 1];
  const ext = (node.ext || '').toLowerCase();
  const appId = ext === 'csv' ? 'tables' : ext === 'slides' ? 'slides' : ['svg','png','jpg','jpeg','gif','webp'].includes(ext) ? 'photos' : 'write';
  addRecent(name, appId, { file: { path } });
  openApp(appId, { file: { path } });
}

// ---------- Files ----------
registerApp('files', {
  name:'Files', width:840, height:550, single:true,
  render(body, win, opts) {
    const D = win.data;
    D.path = (opts && opts.path) || [];
    D.history = [D.path]; D.hi = 0;
    D.view = 'grid'; D.search = ''; D.selected = null;
    body.innerHTML = `
      <div class="files-layout">
        <div class="files-sidebar"></div>
        <div class="files-main">
          <div class="app-toolbar">
            <button class="tbtn" data-a="back" title="Back">${I.back}</button>
            <button class="tbtn" data-a="fwd" title="Forward">${I.fwd}</button>
            <button class="tbtn" data-a="up" title="Up">${I.up}</button>
            <div class="tb-sep"></div>
            <button class="tbtn" data-a="newfolder">${I.plus} New folder</button>
            <button class="tbtn" data-a="newfile">${I.file} New file</button>
            <div style="flex:1"></div>
            <input class="field files-search" placeholder="Search" data-a="search">
            <button class="tbtn" data-a="view" title="Toggle view">${I.list}</button>
          </div>
          <div class="files-crumbs"></div>
          <div class="files-scroll"></div>
          <div class="app-statusbar"><span data-a="count"></span><span style="flex:1"></span><span>Dayo Drive · ${fmtSize(fsSize(FS))} used</span></div>
        </div>
      </div>`;
    const sidebar = body.querySelector('.files-sidebar');
    const crumbs = body.querySelector('.files-crumbs');
    const scroll = body.querySelector('.files-scroll');
    const countEl = body.querySelector('[data-a="count"]');
    const sideItems = [
      { label:'Home', icon:I.home, path:[] },
      { label:'Desktop', icon:I.monitor, path:['Desktop'] },
      { label:'Documents', icon:I.write, path:['Documents'] },
      { label:'Pictures', icon:I.photos, path:['Pictures'] },
      { label:'Music', icon:I.music, path:['Music'] },
      { label:'Downloads', icon:I.download, path:['Downloads'] },
      { label:'Videos', icon:I.video, path:['Videos'] },
      { label:'Recycle Bin', icon:I.bin, path:['Recycle Bin'] },
    ];
    function navigate(path, push = true) {
      D.path = path;
      if (push) { D.history = D.history.slice(0, D.hi + 1); D.history.push(path); D.hi = D.history.length - 1; }
      render();
    }
    function render() {
      // sidebar
      sidebar.innerHTML = sideItems.map((s, i) =>
        `<button class="files-side-item ${JSON.stringify(s.path) === JSON.stringify(D.path) ? 'active' : ''}" data-i="${i}">${s.icon}<span>${s.label}</span></button>`).join('');
      sidebar.querySelectorAll('.files-side-item').forEach(b => b.onclick = () => navigate(sideItems[+b.dataset.i].path));
      // crumbs
      const parts = ['Home', ...D.path];
      crumbs.innerHTML = parts.map((p, i) => {
        const pth = D.path.slice(0, i);
        const cur = i === parts.length - 1;
        return `${i ? '<span class="crumb-sep">›</span>' : ''}<button data-p="${esc(JSON.stringify(pth))}" class="${cur ? 'crumb-cur' : ''}">${esc(p)}</button>`;
      }).join('');
      crumbs.querySelectorAll('button').forEach(b => b.onclick = () => navigate(JSON.parse(b.dataset.p)));
      // items
      let items = fsList(D.path);
      items.sort((a, b) => (a.type === b.type ? a.name.localeCompare(b.name) : a.type === 'folder' ? -1 : 1));
      if (D.search) items = items.filter(i => i.name.toLowerCase().includes(D.search.toLowerCase()));
      countEl.textContent = `${items.length} item${items.length === 1 ? '' : 's'}`;
      if (!items.length) {
        scroll.innerHTML = `<div class="empty-state">${I.folder}<div>${D.search ? 'No results' : 'This folder is empty'}</div></div>`;
        return;
      }
      if (D.view === 'grid') {
        scroll.innerHTML = `<div class="file-grid">${items.map(it =>
          `<div class="file-item ${D.selected === it.name ? 'selected' : ''}" data-name="${esc(it.name)}">
            <span class="fi-ic">${fileIconFor(it.name, it)}</span><span class="fi-name">${esc(it.name)}</span></div>`).join('')}</div>`;
        scroll.querySelectorAll('.file-item').forEach(el => wireItem(el, items));
      } else {
        scroll.innerHTML = `<table class="file-list"><tr><th>Name</th><th>Type</th><th>Size</th><th>Modified</th></tr>${items.map(it =>
          `<tr data-name="${esc(it.name)}" class="${D.selected === it.name ? 'selected' : ''}">
            <td><span class="fl-ic">${fileIconFor(it.name, it)}</span>${esc(it.name)}</td>
            <td>${it.type === 'folder' ? 'Folder' : (it.ext || 'file').toUpperCase()}</td>
            <td>${it.type === 'folder' ? '—' : fmtSize((it.content || '').length)}</td>
            <td>${new Date(it.modified).toLocaleDateString()}</td></tr>`).join('')}</table>`;
        scroll.querySelectorAll('tr[data-name]').forEach(el => wireItem(el, items));
      }
    }
    function wireItem(el, items) {
      const name = el.dataset.name;
      const it = items.find(i => i.name === name);
      el.addEventListener('click', () => { D.selected = name; render(); });
      el.addEventListener('dblclick', () => { if (it.type === 'folder') navigate([...D.path, name]); else openFileAt([...D.path, name]); });
      el.addEventListener('contextmenu', e => {
        e.preventDefault(); e.stopPropagation();
        const inBin = D.path[0] === 'Recycle Bin';
        const menu = [
          { label:'Open', icon:I.play, action:() => it.type === 'folder' ? navigate([...D.path, name]) : openFileAt([...D.path, name]) },
          { sep:true },
          { label:'Rename', icon:I.edit, action:() => modalDialog({ title:'Rename', label:'New name', value:name, okText:'Rename', onOk: v => {
            const parent = fsNode(D.path); if (!parent || parent.children[v]) return;
            parent.children[v] = parent.children[name]; delete parent.children[name]; fsSave(); render();
          }})},
          inBin
            ? { label:'Delete permanently', icon:I.trash, danger:true, action:() => { const p = fsNode(D.path); delete p.children[name]; fsSave(); render(); } }
            : { label:'Delete', icon:I.trash, danger:true, action:() => { fsDelete([...D.path, name]); render(); notify('Files', `"${name}" moved to Recycle Bin`, 'files'); } },
        ];
        showContextMenu(e.clientX, e.clientY, menu);
      });
    }
    scroll.addEventListener('contextmenu', e => {
      if (e.target.closest('.file-item,tr')) return;
      e.preventDefault();
      showContextMenu(e.clientX, e.clientY, [
        { label:'New folder', icon:I.folder, action:() => newFolder() },
        { label:'New file', icon:I.file, action:() => newFile() },
        { sep:true },
        { label:'Refresh', icon:I.refresh, action:() => render() },
      ]);
    });
    function newFolder() {
      const n = fsNode(D.path); if (!n) return;
      let name = 'New folder', i = 2; while (n.children[name]) name = `New folder (${i++})`;
      n.children[name] = { type:'folder', children:{} }; fsSave(); render();
    }
    function newFile() {
      const n = fsNode(D.path); if (!n) return;
      modalDialog({ title:'New file', label:'File name (e.g. Notes.txt)', value:'Untitled.txt', okText:'Create', onOk: v => {
        if (n.children[v]) return;
        const ext = v.split('.').pop().toLowerCase();
        n.children[v] = { type:'file', ext, content:'', modified: Date.now() }; fsSave(); render();
      }});
    }
    // toolbar
    body.querySelector('[data-a="back"]').onclick = () => { if (D.hi > 0) { D.hi--; navigate(D.history[D.hi], false); } };
    body.querySelector('[data-a="fwd"]').onclick = () => { if (D.hi < D.history.length - 1) { D.hi++; navigate(D.history[D.hi], false); } };
    body.querySelector('[data-a="up"]').onclick = () => { if (D.path.length) navigate(D.path.slice(0, -1)); };
    body.querySelector('[data-a="newfolder"]').onclick = newFolder;
    body.querySelector('[data-a="newfile"]').onclick = newFile;
    body.querySelector('[data-a="view"]').onclick = e => { D.view = D.view === 'grid' ? 'list' : 'grid'; e.currentTarget.innerHTML = D.view === 'grid' ? I.list : I.grid; render(); };
    body.querySelector('[data-a="search"]').addEventListener('input', e => { D.search = e.target.value; render(); });
    win._openFile = o => { if (o && o.path) navigate(o.path); };
    render();
  },
});

// ---------- Write ----------
registerApp('write', {
  name:'Write', width:780, height:560,
  render(body, win, opts) {
    const D = win.data;
    D.filePath = null; D.dirty = false;
    body.innerHTML = `
      <div style="display:flex;flex-direction:column;height:100%;">
        <div class="app-toolbar write-toolbar">
          <button class="tbtn" data-a="new">${I.plus} New</button>
          <button class="tbtn" data-a="open">${I.folder} Open</button>
          <button class="tbtn" data-a="save">${I.save} Save</button>
          <button class="tbtn" data-a="saveas">Save as</button>
          <div class="tb-sep"></div>
          <button class="tbtn" data-a="bold" title="Bold">${I.bold}</button>
          <button class="tbtn" data-a="italic" title="Italic">${I.italic}</button>
          <button class="tbtn" data-a="underline" title="Underline">${I.underline}</button>
          <div class="tb-sep"></div>
          <button class="tbtn" data-a="h1">H1</button>
          <button class="tbtn" data-a="h2">H2</button>
          <button class="tbtn" data-a="p">Normal</button>
          <div class="tb-sep"></div>
          <select data-a="size"><option value="">Size</option><option value="3">Small</option><option value="4">Normal</option><option value="5">Large</option><option value="6">Huge</option></select>
          <div class="tb-sep"></div>
          <button class="tbtn" data-a="left">${I.alignL}</button>
          <button class="tbtn" data-a="center">${I.alignC}</button>
          <button class="tbtn" data-a="right">${I.alignR}</button>
          <button class="tbtn" data-a="ul">${I.bullet}</button>
          <button class="tbtn" data-a="ol">${I.numbered}</button>
        </div>
        <div class="write-editor"><div class="write-doc" contenteditable="true" spellcheck="false"></div></div>
        <div class="app-statusbar"><span data-a="words">0 words</span><span data-a="chars"></span><span style="flex:1"></span><span data-a="fname">Untitled</span></div>
      </div>`;
    const doc = body.querySelector('.write-doc');
    const wordsEl = body.querySelector('[data-a="words"]');
    const charsEl = body.querySelector('[data-a="chars"]');
    const fnameEl = body.querySelector('[data-a="fname"]');
    function updateStatus() {
      const text = doc.innerText || '';
      const words = text.trim() ? text.trim().split(/\s+/).length : 0;
      wordsEl.textContent = `${words} word${words === 1 ? '' : 's'}`;
      charsEl.textContent = `${text.length} characters`;
    }
    function loadFile(path) {
      const node = fsNode(path); if (!node) return;
      D.filePath = path;
      const c = node.content || '';
      doc.innerHTML = c.includes('<') ? sanitizeWriteHTML(c) : esc(c).replace(/\n/g, '<br>');
      win.setTitle(path[path.length-1] + ' — Write');
      fnameEl.textContent = path.join(' / ');
      D.dirty = false; updateStatus();
    }
    function saveTo(path) {
      const name = path[path.length-1];
      const ext = name.split('.').pop().toLowerCase() || 'txt';
      fsWrite(path, { type:'file', ext, content: sanitizeWriteHTML(doc.innerHTML), modified: Date.now() });
      D.filePath = path; D.dirty = false;
      win.setTitle(name + ' — Write');
      fnameEl.textContent = path.join(' / ');
      addRecent(name, 'write', { file: { path } });
      notify('Write', `Saved "${name}"`, 'write');
    }
    function save() {
      if (D.filePath) saveTo(D.filePath);
      else body.querySelector('[data-a="saveas"]').click();
    }
    doc.addEventListener('input', () => { D.dirty = true; updateStatus(); });
    doc.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); } });
    const cmd = (c, v) => { doc.focus(); document.execCommand(c, false, v); };
    body.querySelector('[data-a="bold"]').onclick = () => cmd('bold');
    body.querySelector('[data-a="italic"]').onclick = () => cmd('italic');
    body.querySelector('[data-a="underline"]').onclick = () => cmd('underline');
    body.querySelector('[data-a="h1"]').onclick = () => cmd('formatBlock', 'H1');
    body.querySelector('[data-a="h2"]').onclick = () => cmd('formatBlock', 'H2');
    body.querySelector('[data-a="p"]').onclick = () => cmd('formatBlock', 'P');
    body.querySelector('[data-a="left"]').onclick = () => cmd('justifyLeft');
    body.querySelector('[data-a="center"]').onclick = () => cmd('justifyCenter');
    body.querySelector('[data-a="right"]').onclick = () => cmd('justifyRight');
    body.querySelector('[data-a="ul"]').onclick = () => cmd('insertUnorderedList');
    body.querySelector('[data-a="ol"]').onclick = () => cmd('insertOrderedList');
    body.querySelector('[data-a="size"]').onchange = e => { if (e.target.value) cmd('fontSize', e.target.value); e.target.value = ''; };
    body.querySelector('[data-a="new"]').onclick = () => { D.filePath = null; doc.innerHTML = ''; win.setTitle('Untitled — Write'); fnameEl.textContent = 'Untitled'; updateStatus(); };
    body.querySelector('[data-a="save"]').onclick = save;
    body.querySelector('[data-a="saveas"]').onclick = () => modalDialog({ title:'Save as', label:'File name (saved in Documents)', value: D.filePath ? D.filePath[D.filePath.length-1] : 'Untitled.txt', okText:'Save', onOk: v => saveTo(['Documents', v]) });
    body.querySelector('[data-a="open"]').onclick = () => {
      const files = fsList(['Documents']).filter(f => f.type === 'file');
      if (!files.length) { notify('Write', 'No documents in Documents yet', 'write'); return; }
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.38);z-index:9900;display:flex;align-items:center;justify-content:center;';
      wrap.innerHTML = `<div class="panel" style="position:relative;width:400px;max-width:92vw;padding:20px;">
        <div style="font-weight:600;font-size:15px;margin-bottom:12px;">Open from Documents</div>
        <div style="display:flex;flex-direction:column;gap:4px;max-height:300px;overflow:auto;">${files.map(f => `<button class="rec-item" data-n="${esc(f.name)}"><span class="rec-ic">${fileIconFor(f.name, f)}</span><span class="rec-name">${esc(f.name)}</span></button>`).join('')}</div>
        <div style="display:flex;justify-content:flex-end;margin-top:14px;"><button class="btn-ghost" data-x="cancel">Cancel</button></div></div>`;
      document.body.appendChild(wrap);
      wrap.querySelector('[data-x="cancel"]').onclick = () => wrap.remove();
      wrap.addEventListener('mousedown', e => { if (e.target === wrap) wrap.remove(); });
      wrap.querySelectorAll('.rec-item').forEach(b => b.onclick = () => { wrap.remove(); loadFile(['Documents', b.dataset.n]); });
    };
    win._openFile = o => { if (o && o.file && o.file.path) loadFile(o.file.path); };
    if (opts && opts.file && opts.file.path) loadFile(opts.file.path);
    updateStatus();
  },
});

// ---------- Tables ----------
registerApp('tables', {
  name:'Tables', width:820, height:560,
  render(body, win, opts) {
    const D = win.data;
    D.rows = 8; D.cols = 5; D.filePath = null;
    body.innerHTML = `
      <div style="display:flex;flex-direction:column;height:100%;">
        <div class="app-toolbar">
          <button class="tbtn" data-a="new">${I.plus} New</button>
          <button class="tbtn" data-a="open">${I.folder} Open</button>
          <button class="tbtn" data-a="save">${I.save} Save</button>
          <button class="tbtn" data-a="saveas">Save as</button>
          <div class="tb-sep"></div>
          <button class="tbtn" data-a="addrow">${I.plus} Row</button>
          <button class="tbtn" data-a="addcol">${I.plus} Column</button>
          <button class="tbtn" data-a="delrow">${I.trash} Row</button>
          <button class="tbtn" data-a="delcol">${I.trash} Column</button>
        </div>
        <div class="tables-wrap"><table class="tables-grid"></table></div>
        <div class="app-statusbar"><span data-a="info"></span><span style="flex:1"></span><span data-a="fname">Untitled</span></div>
      </div>`;
    const table = body.querySelector('.tables-grid');
    const infoEl = body.querySelector('[data-a="info"]');
    const fnameEl = body.querySelector('[data-a="fname"]');
    const colName = i => { let s = ''; i++; while (i > 0) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; };
    function cellVal(r, c) { const td = table.querySelector(`td[data-r="${r}"][data-c="${c}"]`); return td ? td.dataset.raw ?? td.textContent : ''; }
    function evalCell(td) {
      const raw = td.dataset.raw ?? td.textContent;
      if (raw.startsWith('=')) {
        try {
          let expr = raw.slice(1);
          expr = expr.replace(/SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)/gi, (m, c1, r1, c2, r2) => {
            let sum = 0;
            for (let r = +r1; r <= +r2; r++) for (let c = colIndex(c1); c <= colIndex(c2); c++) sum += parseFloat(cellVal(r - 1, c)) || 0;
            return sum;
          });
          expr = expr.replace(/([A-Z]+)(\d+)/gi, (m, c, r) => parseFloat(cellVal(+r - 1, colIndex(c))) || 0);
          if (!/^[\d\s+\-*/().%]*$/.test(expr)) throw new Error('bad');
          td.textContent = String(Math.round(Function('"use strict";return(' + expr + ')')() * 100) / 100);
        } catch(e) { td.textContent = '#ERROR'; }
      }
    }
    function colIndex(letters) { let n = 0; for (const ch of letters.toUpperCase()) n = n * 26 + (ch.charCodeAt(0) - 64); return n - 1; }
    function render() {
      let html = '<tr><th></th>';
      for (let c = 0; c < D.cols; c++) html += `<th>${colName(c)}</th>`;
      html += '</tr>';
      for (let r = 0; r < D.rows; r++) {
        html += `<tr><th>${r + 1}</th>`;
        for (let c = 0; c < D.cols; c++) html += `<td contenteditable="true" spellcheck="false" data-r="${r}" data-c="${c}"></td>`;
        html += '</tr>';
      }
      table.innerHTML = html;
      table.querySelectorAll('td').forEach(td => {
        td.addEventListener('blur', () => { td.dataset.raw = td.textContent; evalCell(td); });
        td.addEventListener('focus', () => { if (td.dataset.raw != null) td.textContent = td.dataset.raw; infoEl.textContent = colName(+td.dataset.c) + (+td.dataset.r + 1); });
        td.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); td.blur(); } });
      });
      infoEl.textContent = `${D.rows} rows × ${D.cols} columns`;
    }
    function toCSV() {
      const lines = [];
      for (let r = 0; r < D.rows; r++) {
        const row = [];
        for (let c = 0; c < D.cols; c++) row.push(`"${(cellVal(r, c) || '').replace(/"/g, '""')}"`);
        lines.push(row.join(','));
      }
      return lines.join('\n');
    }
    function fromCSV(csv) {
      const lines = csv.trim().split(/\r?\n/);
      D.rows = Math.max(1, lines.length);
      D.cols = 1;
      const data = lines.map(l => {
        const cells = []; let cur = '', inQ = false;
        for (let i = 0; i < l.length; i++) { const ch = l[i];
          if (ch === '"') { if (inQ && l[i+1] === '"') { cur += '"'; i++; } else inQ = !inQ; }
          else if (ch === ',' && !inQ) { cells.push(cur); cur = ''; }
          else cur += ch;
        }
        cells.push(cur); D.cols = Math.max(D.cols, cells.length); return cells;
      });
      render();
      data.forEach((row, r) => row.forEach((v, c) => { const td = table.querySelector(`td[data-r="${r}"][data-c="${c}"]`); if (td) { td.textContent = v; td.dataset.raw = v; } }));
    }
    function saveTo(path) {
      const name = path[path.length-1];
      fsWrite(path, { type:'file', ext:'csv', content: toCSV(), modified: Date.now() });
      D.filePath = path; win.setTitle(name + ' — Tables'); fnameEl.textContent = path.join(' / ');
      addRecent(name, 'tables', { file: { path } });
      notify('Tables', `Saved "${name}"`, 'tables');
    }
    function save() { if (D.filePath) saveTo(D.filePath); else body.querySelector('[data-a="saveas"]').click(); }
    body.querySelector('[data-a="new"]').onclick = () => { D.rows = 8; D.cols = 5; D.filePath = null; render(); win.setTitle('Untitled — Tables'); fnameEl.textContent = 'Untitled'; };
    body.querySelector('[data-a="save"]').onclick = save;
    body.querySelector('[data-a="saveas"]').onclick = () => modalDialog({ title:'Save as', label:'File name (saved in Documents)', value: D.filePath ? D.filePath[D.filePath.length-1] : 'Untitled.csv', okText:'Save', onOk: v => saveTo(['Documents', v]) });
    body.querySelector('[data-a="open"]').onclick = () => {
      const files = fsList(['Documents']).filter(f => f.type === 'file' && f.ext === 'csv');
      if (!files.length) { notify('Tables', 'No spreadsheets in Documents yet', 'tables'); return; }
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.38);z-index:9900;display:flex;align-items:center;justify-content:center;';
      wrap.innerHTML = `<div class="panel" style="position:relative;width:400px;max-width:92vw;padding:20px;">
        <div style="font-weight:600;font-size:15px;margin-bottom:12px;">Open spreadsheet</div>
        <div style="display:flex;flex-direction:column;gap:4px;max-height:300px;overflow:auto;">${files.map(f => `<button class="rec-item" data-n="${esc(f.name)}"><span class="rec-ic">${fileIconFor(f.name, f)}</span><span class="rec-name">${esc(f.name)}</span></button>`).join('')}</div>
        <div style="display:flex;justify-content:flex-end;margin-top:14px;"><button class="btn-ghost" data-x="cancel">Cancel</button></div></div>`;
      document.body.appendChild(wrap);
      wrap.querySelector('[data-x="cancel"]').onclick = () => wrap.remove();
      wrap.addEventListener('mousedown', e => { if (e.target === wrap) wrap.remove(); });
      wrap.querySelectorAll('.rec-item').forEach(b => b.onclick = () => {
        wrap.remove();
        const path = ['Documents', b.dataset.n];
        const node = fsNode(path);
        D.filePath = path; win.setTitle(b.dataset.n + ' — Tables'); fnameEl.textContent = path.join(' / ');
        fromCSV(node.content || '');
      });
    };
    body.querySelector('[data-a="addrow"]').onclick = () => { D.rows++; render(); };
    body.querySelector('[data-a="addcol"]').onclick = () => { D.cols++; render(); };
    body.querySelector('[data-a="delrow"]').onclick = () => { if (D.rows > 1) { D.rows--; render(); } };
    body.querySelector('[data-a="delcol"]').onclick = () => { if (D.cols > 1) { D.cols--; render(); } };
    win._openFile = o => { if (o && o.file && o.file.path) { const n = fsNode(o.file.path); if (n) { D.filePath = o.file.path; win.setTitle(o.file.path[o.file.path.length-1] + ' — Tables'); fnameEl.textContent = o.file.path.join(' / '); fromCSV(n.content || ''); } } };
    render();
    if (opts && opts.file && opts.file.path) win._openFile(opts);
  },
});

// ---------- Slides ----------
registerApp('slides', {
  name:'Slides', width:860, height:580,
  render(body, win, opts) {
    const D = win.data;
    D.slides = [{ title:'Welcome to Dayo OS', body:'This is your first slide.\nEdit the title and text, add more slides, then press Present.' }];
    D.cur = 0; D.filePath = null;
    body.innerHTML = `
      <div style="display:flex;flex-direction:column;height:100%;">
        <div class="app-toolbar">
          <button class="tbtn" data-a="new">${I.plus} Slide</button>
          <button class="tbtn" data-a="dup">${I.copy} Duplicate</button>
          <button class="tbtn" data-a="del">${I.trash} Delete</button>
          <div class="tb-sep"></div>
          <button class="tbtn" data-a="save">${I.save} Save</button>
          <button class="tbtn" data-a="saveas">Save as</button>
          <div style="flex:1"></div>
          <button class="tbtn" data-a="present">${I.play} Present</button>
        </div>
        <div class="slides-layout">
          <div class="slides-list"></div>
          <div class="slides-editor">
            <input data-a="title" placeholder="Slide title">
            <textarea data-a="body" placeholder="Slide text…"></textarea>
          </div>
        </div>
        <div class="app-statusbar"><span data-a="count"></span><span style="flex:1"></span><span data-a="fname">Untitled</span></div>
      </div>`;
    const listEl = body.querySelector('.slides-list');
    const titleEl = body.querySelector('[data-a="title"]');
    const bodyEl = body.querySelector('[data-a="body"]');
    const countEl = body.querySelector('[data-a="count"]');
    const fnameEl = body.querySelector('[data-a="fname"]');
    function render() {
      listEl.innerHTML = D.slides.map((s, i) =>
        `<div class="slide-thumb ${i === D.cur ? 'active' : ''}" data-i="${i}"><div class="st-num">Slide ${i + 1}</div><div class="st-title">${esc(s.title || 'Untitled')}</div><div class="st-body">${esc(s.body || '')}</div></div>`).join('');
      listEl.querySelectorAll('.slide-thumb').forEach(t => t.onclick = () => { D.cur = +t.dataset.i; syncEditor(); render(); });
      countEl.textContent = `${D.slides.length} slide${D.slides.length === 1 ? '' : 's'}`;
    }
    function syncEditor() { titleEl.value = D.slides[D.cur].title; bodyEl.value = D.slides[D.cur].body; }
    titleEl.addEventListener('input', () => { D.slides[D.cur].title = titleEl.value; render(); });
    bodyEl.addEventListener('input', () => { D.slides[D.cur].body = bodyEl.value; render(); });
    body.querySelector('[data-a="new"]').onclick = () => { D.slides.push({ title:'New slide', body:'' }); D.cur = D.slides.length - 1; syncEditor(); render(); };
    body.querySelector('[data-a="dup"]').onclick = () => { D.slides.splice(D.cur + 1, 0, { ...D.slides[D.cur] }); D.cur++; syncEditor(); render(); };
    body.querySelector('[data-a="del"]').onclick = () => { if (D.slides.length > 1) { D.slides.splice(D.cur, 1); D.cur = Math.max(0, D.cur - 1); syncEditor(); render(); } };
    function saveTo(path) {
      const name = path[path.length-1];
      fsWrite(path, { type:'file', ext:'slides', content: JSON.stringify(D.slides), modified: Date.now() });
      D.filePath = path; win.setTitle(name + ' — Slides'); fnameEl.textContent = path.join(' / ');
      addRecent(name, 'slides', { file: { path } });
      notify('Slides', `Saved "${name}"`, 'slides');
    }
    body.querySelector('[data-a="save"]').onclick = () => { if (D.filePath) saveTo(D.filePath); else body.querySelector('[data-a="saveas"]').click(); };
    body.querySelector('[data-a="saveas"]').onclick = () => modalDialog({ title:'Save as', label:'File name (saved in Documents)', value: D.filePath ? D.filePath[D.filePath.length-1] : 'Presentation.slides', okText:'Save', onOk: v => saveTo(['Documents', v]) });
    body.querySelector('[data-a="present"]').onclick = () => {
      let i = 0;
      const ov = document.createElement('div');
      ov.className = 'present-overlay';
      const show = () => {
        const s = D.slides[i];
        ov.innerHTML = `<div class="present-slide"><h1>${esc(s.title || 'Untitled')}</h1><p>${esc(s.body || '')}</p></div>
          <div class="present-nav"><button data-n="prev">${I.chevL}</button><button data-n="next">${I.chevR}</button><button data-n="exit">${I.x}</button></div>`;
        ov.querySelector('[data-n="prev"]').onclick = e => { e.stopPropagation(); i = Math.max(0, i - 1); show(); };
        ov.querySelector('[data-n="next"]').onclick = e => { e.stopPropagation(); i = Math.min(D.slides.length - 1, i + 1); show(); };
        ov.querySelector('[data-n="exit"]').onclick = e => { e.stopPropagation(); ov.remove(); };
      };
      ov.onclick = () => { i = Math.min(D.slides.length - 1, i + 1); show(); };
      ov.onkeydown = e => { if (e.key === 'Escape') ov.remove(); if (e.key === 'ArrowRight') { i = Math.min(D.slides.length - 1, i + 1); show(); } if (e.key === 'ArrowLeft') { i = Math.max(0, i - 1); show(); } };
      document.body.appendChild(ov);
      ov.focus && ov.setAttribute('tabindex', '0'); ov.focus();
      show();
    };
    win._openFile = o => {
      if (o && o.file && o.file.path) {
        const n = fsNode(o.file.path); if (!n) return;
        try { D.slides = JSON.parse(n.content || '[]'); } catch(e) { D.slides = [{ title:'Presentation', body:'' }]; }
        if (!D.slides.length) D.slides = [{ title:'Presentation', body:'' }];
        D.cur = 0; D.filePath = o.file.path;
        win.setTitle(o.file.path[o.file.path.length-1] + ' — Slides');
        fnameEl.textContent = o.file.path.join(' / ');
        syncEditor(); render();
      }
    };
    syncEditor(); render();
    if (opts && opts.file && opts.file.path) win._openFile(opts);
  },
});

// ---------- Notes ----------
registerApp('notes', {
  name:'Notes', width:760, height:540, single:true,
  render(body, win) {
    const D = win.data;
    D.notes = loadJSON('dayo_notes', [{ id: uid(), title:'Welcome to Notes', body:'Your notes are saved automatically on this device.\n\nTry writing something, then close and reopen Notes — it will still be here.', updated: Date.now() }]);
    D.cur = D.notes[0] ? D.notes[0].id : null;
    D.query = '';
    body.innerHTML = `
      <div class="notes-layout">
        <div class="notes-list">
          <div class="app-toolbar" style="border-bottom:1px solid var(--border);">
            <button class="tbtn" data-a="new">${I.plus} New</button>
            <button class="tbtn" data-a="del">${I.trash}</button>
          </div>
          <div style="padding:8px;"><input class="field" style="width:100%;" placeholder="Search notes" data-a="search"></div>
          <div class="nl-items"></div>
        </div>
        <div class="notes-editor">
          <input data-a="title" placeholder="Note title">
          <textarea data-a="body" placeholder="Start typing…"></textarea>
          <div class="app-statusbar" style="border:none;padding:8px 0 0;"><span data-a="saved">Saved</span></div>
        </div>
      </div>`;
    const itemsEl = body.querySelector('.nl-items');
    const titleEl = body.querySelector('[data-a="title"]');
    const bodyEl = body.querySelector('[data-a="body"]');
    const savedEl = body.querySelector('[data-a="saved"]');
    function save() { saveJSON('dayo_notes', D.notes); savedEl.textContent = 'Saved ' + new Date().toLocaleTimeString([], {hour:'numeric', minute:'2-digit'}); }
    function render() {
      const list = D.notes.filter(n => !D.query || (n.title + n.body).toLowerCase().includes(D.query.toLowerCase()));
      itemsEl.innerHTML = list.length ? list.map(n =>
        `<div class="note-item ${n.id === D.cur ? 'active' : ''}" data-id="${n.id}">
          <div class="ni-title">${esc(n.title || 'Untitled')}</div>
          <div class="ni-preview">${esc(n.body || 'No additional text')}</div>
          <div class="ni-time">${new Date(n.updated).toLocaleDateString()}</div></div>`).join('')
        : '<div class="empty-state" style="padding:20px;">No notes</div>';
      itemsEl.querySelectorAll('.note-item').forEach(el => el.onclick = () => { D.cur = el.dataset.id; sync(); render(); });
    }
    function sync() {
      const n = D.notes.find(x => x.id === D.cur);
      titleEl.value = n ? n.title : ''; bodyEl.value = n ? n.body : '';
    }
    titleEl.addEventListener('input', () => { const n = D.notes.find(x => x.id === D.cur); if (n) { n.title = titleEl.value; n.updated = Date.now(); save(); render(); } });
    bodyEl.addEventListener('input', () => { const n = D.notes.find(x => x.id === D.cur); if (n) { n.body = bodyEl.value; n.updated = Date.now(); save(); render(); } });
    body.querySelector('[data-a="new"]').onclick = () => { const n = { id: uid(), title:'', body:'', updated: Date.now() }; D.notes.unshift(n); D.cur = n.id; save(); sync(); render(); titleEl.focus(); };
    body.querySelector('[data-a="del"]').onclick = () => { D.notes = D.notes.filter(n => n.id !== D.cur); D.cur = D.notes[0] ? D.notes[0].id : null; save(); sync(); render(); };
    body.querySelector('[data-a="search"]').addEventListener('input', e => { D.query = e.target.value; render(); });
    sync(); render();
  },
});
