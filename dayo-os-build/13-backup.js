
/* ================================================================
   Dayo OS — Backup & Recovery (Settings > Backup & Recovery).
   Talks only to the server's /api/backup routes. Every destructive
   step asks for the account password (and 2FA code if enabled) and,
   for restores, a typed RESTORE. Restores keep a safety copy.
   ================================================================ */

const bkStyle = document.createElement('style');
bkStyle.textContent = `
.bk-card { border:1px solid var(--border, rgba(0,0,0,.1)); border-radius:12px; padding:14px 16px; margin:12px 0; background:var(--surface, rgba(255,255,255,.6)); }
.bk-card h3 { margin:0 0 8px; font-size:14px; }
.bk-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; }
.bk-stat b { display:block; font-size:15px; }
.bk-stat span { font-size:12px; opacity:.7; }
.bk-row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:8px; }
.bk-row.end { justify-content:flex-end; }
.bk-row input[type=text], .bk-row input[type=number], .bk-row input[type=password], .bk-row select, .bk-field input {
  padding:7px 9px; border-radius:8px; border:1px solid var(--border, rgba(0,0,0,.15)); font:inherit; min-width:0; }
.bk-btn { padding:7px 12px; border-radius:8px; border:1px solid var(--border, rgba(0,0,0,.15)); background:transparent; cursor:pointer; font:inherit; }
.bk-btn:hover { filter:brightness(.97); }
.bk-primary { background:#2563eb; color:#fff; border-color:#2563eb; }
.bk-danger { background:#dc2626; color:#fff; border-color:#dc2626; }
.bk-small { padding:4px 8px; font-size:12px; }
.bk-table { width:100%; border-collapse:collapse; font-size:13px; }
.bk-table th, .bk-table td { text-align:left; padding:7px 6px; border-bottom:1px solid var(--border, rgba(0,0,0,.08)); vertical-align:top; }
.bk-table th { font-size:12px; opacity:.7; font-weight:600; }
.bk-status-stored { color:#15803d; } .bk-status-missing, .bk-status-corrupted, .bk-status-not_found { color:#dc2626; }
.bk-msg { font-size:12.5px; opacity:.85; margin-top:6px; }
.bk-error { color:#dc2626; padding:14px; }
.bk-loading { padding:24px; opacity:.6; }
.bk-ov { position:fixed; inset:0; background:rgba(0,0,0,.4); display:flex; align-items:center; justify-content:center; z-index:99999; }
.bk-box { background:#fff; color:#111; border-radius:14px; padding:20px; width:min(440px,92vw); box-shadow:0 20px 60px rgba(0,0,0,.35); }
.bk-box h3 { margin:0 0 6px; }
.bk-box p { font-size:13px; line-height:1.5; margin:0 0 10px; }
.bk-field { display:flex; flex-direction:column; gap:4px; margin:8px 0; font-size:12.5px; }
.bk-field input { width:100%; box-sizing:border-box; }
.bk-err { color:#dc2626; font-size:12.5px; min-height:16px; margin-top:6px; }
.bk-doc { font-size:12.5px; line-height:1.55; }
.bk-doc ul { margin:4px 0 10px 18px; padding:0; }
@media (max-width:640px) { .bk-grid { grid-template-columns:1fr; } }
`;
document.head.appendChild(bkStyle);

const BK_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/></svg>';
const BK_KIND = { manual: 'Manual', auto: 'Scheduled', 'pre-restore': 'Before restore', import: 'Imported' };
const BK_STATUS = { stored: 'Stored', missing: 'File missing', ok: 'OK', corrupted: 'Corrupted', not_found: 'Not found' };
const BK_STATE = { root: null, list: [], settings: null, limits: null, undo: null };

function bkBytes(n) { return n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(1) + ' MB'; }
function bkDate(iso) { if (!iso) return '—'; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString(); }
function bkErrMsg(e) { return (e && e.message) || 'Something went wrong. Try again.'; }
function bkNote(text) { notify('Backup', text, 'settings'); }

// Dialog for passwords, codes and typed confirmations. Resolves to the field values, or null on cancel.
function bkDialog(opts) {
  return new Promise(resolve => {
    const ov = document.createElement('div'); ov.className = 'bk-ov';
    const box = document.createElement('div'); box.className = 'bk-box';
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true');
    const h = document.createElement('h3'); h.textContent = opts.title; box.appendChild(h);
    const p = document.createElement('p'); p.textContent = opts.message; box.appendChild(p);
    const inputs = {};
    (opts.fields || []).forEach(f => {
      const lab = document.createElement('label'); lab.className = 'bk-field';
      const span = document.createElement('span'); span.textContent = f.label; lab.appendChild(span);
      const inp = document.createElement('input');
      inp.type = f.type || 'text'; inp.autocomplete = f.autocomplete || 'off'; inp.maxLength = f.max || 200;
      inp.spellcheck = false; if (f.placeholder) inp.placeholder = f.placeholder;
      lab.appendChild(inp); box.appendChild(lab); inputs[f.name] = inp;
    });
    const err = document.createElement('div'); err.className = 'bk-err'; err.setAttribute('role', 'alert'); box.appendChild(err);
    const row = document.createElement('div'); row.className = 'bk-row end';
    const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'bk-btn'; cancel.textContent = 'Cancel';
    const ok = document.createElement('button'); ok.type = 'button'; ok.className = 'bk-btn ' + (opts.danger ? 'bk-danger' : 'bk-primary'); ok.textContent = opts.confirmLabel || 'OK';
    row.append(cancel, ok); box.appendChild(row); ov.appendChild(box); document.body.appendChild(ov);
    const close = (v) => { ov.remove(); resolve(v); };
    cancel.onclick = () => close(null);
    ok.onclick = () => {
      const vals = {}; for (const k in inputs) vals[k] = inputs[k].value;
      const msg = opts.validate ? opts.validate(vals) : null;
      if (msg) { err.textContent = msg; return; }
      close(vals);
    };
    ov.addEventListener('keydown', e => {
      if (e.key === 'Escape') close(null);
      if (e.key === 'Enter' && e.target.tagName === 'INPUT') ok.click();
    });
    setTimeout(() => { const first = Object.values(inputs)[0] || cancel; first.focus(); }, 30);
  });
}

// Fields every re-authentication needs: password, plus the 2FA code when enabled.
function bkAuthFields(extra = []) {
  const f = [{ name: 'password', label: 'Account password', type: 'password', autocomplete: 'current-password' }];
  if (DAYO.user && DAYO.user.twoFactor) f.push({ name: 'code', label: 'Authenticator code', max: 8, autocomplete: 'one-time-code' });
  return [...f, ...extra];
}
const bkAuthPayload = (v) => ({ password: v.password, code: v.code ? v.code.replace(/\s/g, '') : undefined });

// Run an action, show any error in plain words, and refresh the page afterwards.
async function bkAction(fn) {
  try { await fn(); }
  catch (e) { bkNote(bkErrMsg(e)); }
  if (BK_STATE.root) await bkLoad(BK_STATE.root, true);
}

function BK_RENDER(pageEl) {
  if (!DAYO.signedIn) {
    pageEl.innerHTML = `<h2>Backup &amp; Recovery</h2><div class="sp-sub">Backups need an account. Guest data stays in this browser only and is not backed up to the server.</div>`;
    return;
  }
  pageEl.innerHTML = `<h2>Backup &amp; Recovery</h2>
    <div class="sp-sub">Encrypted copies of your Dayo OS data, kept on the server. Restoring never happens without your confirmation.</div>
    <div id="bk-root"><div class="bk-loading">Loading backups…</div></div>`;
  BK_STATE.root = pageEl.querySelector('#bk-root');
  bkLoad(BK_STATE.root);
}

async function bkLoad(root, keepPreview) {
  try {
    const [s, l] = await Promise.all([DAYO.api('GET', '/api/backup/settings'), DAYO.api('GET', '/api/backup/list')]);
    BK_STATE.settings = s; BK_STATE.list = l.backups; BK_STATE.limits = l.limits;
    bkDraw(root, keepPreview);
  } catch (e) {
    root.innerHTML = `<div class="bk-error"></div>`;
    root.firstChild.textContent = bkErrMsg(e);
  }
}

function bkDraw(root, keepPreview) {
  const s = BK_STATE.settings;
  const list = BK_STATE.list;
  const stored = list.filter(b => b.status === 'stored').length;
  const lastAuto = list.find(b => b.kind === 'auto');
  const undo = list.find(b => b.kind === 'pre-restore');
  BK_STATE.undo = undo || null;
  const prev = keepPreview ? root.querySelector('#bk-preview') : null;
  const prevHTML = prev ? prev.innerHTML : '';

  root.innerHTML = `
    <div class="bk-card"><div class="bk-grid">
      <div class="bk-stat"><b>${esc(lastAuto ? bkDate(lastAuto.createdAt) : 'None yet')}</b><span>Last scheduled backup</span></div>
      <div class="bk-stat"><b>${esc(s.frequency === 'off' ? 'Off' : bkDate(s.nextAutoAt))}</b><span>Next scheduled backup</span></div>
      <div class="bk-stat"><b>${stored}</b><span>Backups stored on the server</span></div>
    </div></div>

    <div class="bk-card"><h3>Schedule</h3>
      <div class="bk-row">
        <label>Automatic backups <select id="bk-freq">
          <option value="off"${s.frequency === 'off' ? ' selected' : ''}>Off</option>
          <option value="daily"${s.frequency === 'daily' ? ' selected' : ''}>Daily</option>
          <option value="weekly"${s.frequency === 'weekly' ? ' selected' : ''}>Weekly</option></select></label>
        <label>Keep <input id="bk-keep" type="number" min="1" max="30" value="${s.keep}" style="width:64px"> scheduled backups</label>
        <button class="bk-btn bk-primary" data-act="save-schedule">Save schedule</button>
      </div>
      <div class="bk-msg">Scheduled backups run while the Dayo OS server is running. Each one is saved only if the data has been due since the last one.</div>
    </div>

    <div class="bk-card"><h3>Back up now</h3>
      <div class="bk-row">
        <input id="bk-label" type="text" maxlength="80" placeholder="Label (optional), e.g. before update" style="flex:1;min-width:180px">
        <button class="bk-btn bk-primary" data-act="create">Back up now</button>
      </div>
      <div class="bk-msg">Manual backups are kept until you delete them (up to ${BK_STATE.limits.manualMax}).</div>
      ${undo ? `<div class="bk-row"><span class="bk-msg">Last restore can be undone (safety copy from ${esc(bkDate(undo.createdAt))}).</span><button class="bk-btn" data-act="undo">Undo last restore</button></div>` : ''}
    </div>

    <div class="bk-card"><h3>Backup history</h3>
      ${list.length ? `<div style="overflow-x:auto"><table class="bk-table"><thead><tr>
        <th>Date</th><th>Label</th><th>Type</th><th>Items</th><th>Size</th><th>Status</th><th></th></tr></thead><tbody>
        ${list.map(b => `<tr>
          <td>${esc(bkDate(b.createdAt))}</td>
          <td>${esc(b.label || '—')}</td>
          <td>${esc(BK_KIND[b.kind] || b.kind)}</td>
          <td>${b.keyCount}</td>
          <td>${esc(bkBytes(b.totalBytes))}</td>
          <td class="bk-status-${esc(b.status)}">${esc(BK_STATUS[b.status] || b.status)}</td>
          <td style="white-space:nowrap">
            <button class="bk-btn bk-small" data-act="preview" data-id="${esc(b.id)}">Preview</button>
            <button class="bk-btn bk-small" data-act="verify" data-id="${esc(b.id)}">Verify</button>
            <button class="bk-btn bk-small" data-act="download" data-id="${esc(b.id)}">Download</button>
            <button class="bk-btn bk-small" data-act="restore" data-id="${esc(b.id)}"${b.status !== 'stored' ? ' disabled' : ''}>Restore</button>
            <button class="bk-btn bk-small" data-act="delete" data-id="${esc(b.id)}">Delete</button>
          </td></tr>`).join('')}
        </tbody></table></div>`
      : '<div class="bk-msg">No backups yet. Use “Back up now” or turn on automatic backups.</div>'}
      <div id="bk-preview">${prevHTML}</div>
    </div>

    <div class="bk-card"><h3>Import a backup file</h3>
      <div class="bk-msg">Choose a Dayo OS backup file you downloaded earlier. It is checked before it is added. Nothing changes until you restore it.</div>
      <div class="bk-row">
        <input id="bk-file" type="file" accept=".json,application/json">
        <input id="bk-import-pass" type="password" placeholder="Passphrase used for this file" autocomplete="off" style="min-width:220px">
        <button class="bk-btn bk-primary" data-act="import">Check and add</button>
      </div>
    </div>

    <div class="bk-card bk-doc"><h3>What is backed up, and where</h3>
      <ul>
        <li><b>Backed up:</b> desktop layout (icon positions, labels, pictures, pinned apps, desktops), settings and theme, wallpaper, installed apps and their configuration, shortcuts, your files and folders in Dayo OS, and data saved by Dayo apps.</li>
        <li><b>Stored:</b> on the Dayo OS server, encrypted with the server key. Downloaded copies are encrypted again with your passphrase.</li>
        <li><b>Not backed up:</b> your password (only a hash lives on the server, and it is never in a backup), your 2FA setup, active sessions, app permissions, the security event log, and guest-mode data kept only in this browser.</li>
        <li><b>Cannot be recovered:</b> a forgotten account password, data deleted before the last backup, a downloaded file whose passphrase you lost, and a backup whose server file was removed with no other copy.</li>
      </ul>
      <div class="bk-msg">Full documentation: docs/BACKUP.md in the Dayo OS project.</div>
    </div>`;

  root.querySelector('#bk-file').value = '';
}

// Event delegation for the whole page.
document.addEventListener('click', async (ev) => {
  const btn = ev.target.closest && ev.target.closest('#bk-root [data-act]');
  if (!btn || !BK_STATE.root || !BK_STATE.root.contains(btn)) return;
  const act = btn.dataset.act, id = btn.dataset.id;
  const root = BK_STATE.root;

  if (act === 'save-schedule') {
    return bkAction(async () => {
      const frequency = root.querySelector('#bk-freq').value;
      const keep = Number(root.querySelector('#bk-keep').value);
      await DAYO.api('PUT', '/api/backup/settings', { frequency, keep });
      bkNote('Backup schedule saved.');
    });
  }

  if (act === 'create') {
    return bkAction(async () => {
      const label = root.querySelector('#bk-label').value.trim();
      await DAYO.api('POST', '/api/backup/create', { label });
      bkNote('Backup created.');
    });
  }

  if (act === 'verify') {
    return bkAction(async () => {
      const r = await DAYO.api('POST', `/api/backup/${id}/verify`, {});
      bkNote(r.message);
    });
  }

  if (act === 'preview') {
    try {
      const r = await DAYO.api('POST', `/api/backup/${id}/preview`, {});
      bkShowPreview(r, id);
    } catch (e) { bkNote(bkErrMsg(e)); }
    return;
  }

  if (act === 'restore') {
    const v = await bkDialog({
      title: 'Restore this backup?',
      message: 'Your current data will be replaced with the data in this backup. A safety copy of your current data is kept, so the restore can be undone. Your password, sessions and app permissions are not changed.',
      fields: bkAuthFields([{ name: 'confirm', label: 'Type RESTORE to confirm', placeholder: 'RESTORE', autocomplete: 'off' }]),
      confirmLabel: 'Restore', danger: true,
      validate: (x) => (x.confirm !== 'RESTORE' ? 'Type RESTORE exactly to confirm.' : (!x.password ? 'Enter your account password.' : null)),
    });
    if (!v) return;
    return bkAction(async () => {
      const r = await DAYO.api('POST', `/api/backup/${id}/restore`, { ...bkAuthPayload(v), confirm: 'RESTORE' });
      bkAfterRestore(r);
    });
  }

  if (act === 'undo') {
    const v = await bkDialog({
      title: 'Undo the last restore?',
      message: 'Your data goes back to the state it was in just before the last restore.',
      fields: bkAuthFields([{ name: 'confirm', label: 'Type RESTORE to confirm', placeholder: 'RESTORE', autocomplete: 'off' }]),
      confirmLabel: 'Undo restore', danger: true,
      validate: (x) => (x.confirm !== 'RESTORE' ? 'Type RESTORE exactly to confirm.' : (!x.password ? 'Enter your account password.' : null)),
    });
    if (!v) return;
    return bkAction(async () => {
      const r = await DAYO.api('POST', '/api/backup/undo', { ...bkAuthPayload(v), confirm: 'RESTORE' });
      bkAfterRestore(r);
    });
  }

  if (act === 'delete') {
    const v = await bkDialog({
      title: 'Delete this backup?',
      message: 'The backup is removed from the server and cannot be restored afterwards. Download it first if you want to keep a copy.',
      fields: bkAuthFields(), confirmLabel: 'Delete backup', danger: true,
      validate: (x) => (!x.password ? 'Enter your account password.' : null),
    });
    if (!v) return;
    return bkAction(async () => {
      await DAYO.api('POST', `/api/backup/${id}/delete`, bkAuthPayload(v));
      bkNote('Backup deleted.');
    });
  }

  if (act === 'download') {
    const v = await bkDialog({
      title: 'Download backup',
      message: 'The file is encrypted with a passphrase. You need that passphrase to open or restore it later. Dayo OS does not keep it.',
      fields: [
        { name: 'pass', label: 'Passphrase (at least 12 characters)', type: 'password', autocomplete: 'new-password' },
        { name: 'again', label: 'Repeat the passphrase', type: 'password', autocomplete: 'new-password' },
      ],
      confirmLabel: 'Download',
      validate: (x) => (x.pass.length < 12 ? 'Use at least 12 characters.' : (x.pass !== x.again ? 'The two passphrases do not match.' : null)),
    });
    if (!v) return;
    try {
      if (!(await Broker.request('settings', 'downloads', 'Settings wants to save your encrypted backup file to this device.'))) { bkNote('Download denied by the permission settings.'); return; }
    } catch (e) { bkNote(e.message || 'Download was not allowed.'); return; }
    return bkAction(async () => {
      const res = await fetch(`/api/backup/${id}/download`, {
        method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': DAYO.csrf },
        body: JSON.stringify({ passphrase: v.pass }),
      });
      if (!res.ok) {
        let msg = 'The backup could not be downloaded.';
        try { msg = (await res.json()).message || msg; } catch (e) { /* keep default */ }
        throw new Error(msg);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `dayo-backup-${id.slice(0, 6)}.dayo-backup.json`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      bkNote('Encrypted backup downloaded. Keep the passphrase somewhere safe.');
    });
  }
});

// Import: file size and format are checked on the server before anything is saved.
document.addEventListener('click', (ev) => {
  const btn = ev.target.closest && ev.target.closest('#bk-root [data-act="import"]');
  if (!btn) return;
  bkAction(async () => {
    const input = BK_STATE.root.querySelector('#bk-file');
    const pass = BK_STATE.root.querySelector('#bk-import-pass').value;
    const f = input.files && input.files[0];
    if (!f) throw new Error('Choose a backup file first.');
    if (f.size > 32 * 1048576) throw new Error('That file is too large to be a Dayo OS backup.');
    if (!pass) throw new Error('Enter the passphrase this backup was created with.');
    const text = await f.text();
    const r = await DAYO.api('POST', '/api/backup/import', { archive: text, passphrase: pass });
    bkNote('Backup checked and added to the history.');
    BK_STATE.root.querySelector('#bk-import-pass').value = '';
    bkShowPreview(await DAYO.api('POST', `/api/backup/${r.id}/preview`, {}), r.id);
  });
});

function bkShowPreview(r, id) {
  const box = BK_STATE.root.querySelector('#bk-preview');
  const c = r.counts;
  box.innerHTML = `
    <div class="bk-card" style="margin-top:12px">
      <h3>Preview: ${esc(bkDate(r.backup.createdAt))}${r.backup.label ? ' — ' + esc(r.backup.label) : ''}</h3>
      <div class="bk-msg">Restoring this backup would change your data as follows. Nothing has changed yet.</div>
      <div class="bk-row"><span>New: <b>${c.added}</b></span><span>Changed: <b>${c.changed}</b></span><span>Removed: <b>${c.removed}</b></span><span>Unchanged: <b>${c.unchanged}</b></span></div>
      <div style="max-height:180px;overflow:auto;margin-top:8px"><table class="bk-table"><tbody>
        ${r.items.map(it => `<tr><td>${esc(it.key)}</td><td>${esc({ added: 'New', changed: 'Changed', removed: 'Removed', unchanged: 'Unchanged' }[it.status])}</td><td>${esc(bkBytes(it.bytes))}</td></tr>`).join('')}
      </tbody></table></div>
      <div class="bk-msg"><b>Not part of any backup:</b> ${r.notIncluded.map(esc).join('; ')}.</div>
      <div class="bk-row end"><button class="bk-btn" data-act="restore" data-id="${esc(id)}">Restore this backup…</button></div>
    </div>`;
}

function bkAfterRestore(r) {
  const msg = `Backup restored (${r.restored} items). Undo is available under Backup & Recovery.`;
  try { sessionStorage.setItem('dayo_after_restore', msg); } catch (e) { /* ignore */ }
  setTimeout(() => location.reload(), 300);
}

try {
  const after = sessionStorage.getItem('dayo_after_restore');
  if (after) { sessionStorage.removeItem('dayo_after_restore'); setTimeout(() => bkNote(after), 1500); }
} catch (e) { /* storage unavailable */ }
