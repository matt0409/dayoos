// ---- Update Center (Settings > Updates) ----
// Shows the installed version, verified update packages, release notes, compatibility,
// data migrations, rollback and history. Every change is confirmed with the account
// password (and 2FA code when enabled) and happens on the server. Nothing here runs update code.
const UPD_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg>';
const UPD_STATE = { status: null, root: null };

(function updStyle() {
  const st = document.createElement('style');
  st.textContent = `
.upd-kv { display:grid; grid-template-columns:max-content 1fr; gap:4px 14px; font-size:13px; margin:6px 0 0; }
.upd-kv dt { opacity:.65; } .upd-kv dd { margin:0; }
.upd-notes { white-space:pre-wrap; font-size:13px; line-height:1.5; max-height:200px; overflow:auto; margin:8px 0; padding:8px 10px; border-radius:8px; background:rgba(127,127,127,.08); }
.upd-list { margin:6px 0; padding-left:18px; font-size:13px; }
.upd-warn { color:#b45309; font-size:13px; margin-top:6px; }
.upd-ok { color:#15803d; font-size:13px; margin-top:6px; }
.upd-table { width:100%; border-collapse:collapse; font-size:12px; margin-top:6px; }
.upd-table th, .upd-table td { text-align:left; padding:6px 6px; border-bottom:1px solid var(--border, rgba(0,0,0,.08)); vertical-align:top; }
.upd-fail { color:#b91c1c; }
.upd-muted { font-size:12px; opacity:.7; }`;
  document.head.appendChild(st);
})();

function UPD_RENDER(pageEl) {
  if (!DAYO.signedIn) {
    pageEl.innerHTML = `<h2>Updates</h2><div class="sp-sub">Sign in to check for updates. Guest use stays in this browser and is not connected to the update service.</div>`;
    return;
  }
  pageEl.innerHTML = `<h2>Updates</h2>
    <div class="sp-sub">Dayo OS checks for signed updates and installs only after you confirm. Your data is backed up before any change.</div>
    <div id="upd-root"><div class="bk-loading">Checking update status…</div></div>`;
  UPD_STATE.root = pageEl.querySelector('#upd-root');
  UPD_STATE.root.addEventListener('click', updClick);
  UPD_STATE.root.addEventListener('change', updFileChosen);
  updLoad();
}

async function updLoad() {
  if (!UPD_STATE.root) return;
  try {
    UPD_STATE.status = await DAYO.api('GET', '/api/update/status');
    updDraw();
  } catch (e) {
    UPD_STATE.root.innerHTML = '<div class="bk-error"></div>';
    UPD_STATE.root.firstChild.textContent = bkErrMsg(e);
  }
}

const UPD_KIND = { install: 'Update', migrate: 'Data migration', rollback: 'Roll back', check: 'Check' };
const UPD_CHANGE = { added: 'added', renamed: 'renamed', removed: 'removed', kept: 'kept' };

function updWhen(iso) { return iso ? bkDate(iso) : '—'; }

function updDraw() {
  const s = UPD_STATE.status;
  const root = UPD_STATE.root;
  if (!s || !root) return;
  const src = s.source;
  let sourceLine;
  if (src.configured) sourceLine = `Signed updates from ${esc(src.host || 'the configured source')}. Checked once a day, and on request.`;
  else if (!src.signingKey) sourceLine = 'Not configured. The server has no update signing key, so no update can be verified or installed.';
  else sourceLine = 'Not configured. This server has no update feed. You can still import a signed update file.';
  let lastCheck = '';
  if (s.lastCheck) {
    const lc = s.lastCheck;
    const what = lc.result === 'update_found' ? `Found ${esc(lc.version)}.`
      : lc.result === 'up_to_date' ? 'You have the latest version.'
      : lc.result === 'failed' ? `Failed: ${esc(lc.error ? lc.error.message : 'unknown error')}`
      : esc(lc.result);
    lastCheck = `<div class="upd-muted">Last check ${esc(updWhen(lc.at))}. ${what}</div>`;
  }

  let html = `
    <div class="bk-card">
      <h3>Installed: Dayo OS ${esc(s.current.version)}</h3>
      <dl class="upd-kv">
        <dt>Installed on</dt><dd>${esc(updWhen(s.current.installedAt))}</dd>
        <dt>Data format</dt><dd>${esc(String(s.pending.dataSchema))} of ${esc(String(s.pending.appSchema))}</dd>
        <dt>Bundle checksum</dt><dd>${esc(s.current.bundleSha256 || 'unknown')}</dd>
        <dt>Update source</dt><dd>${sourceLine}</dd>
      </dl>
      ${lastCheck}
      <div class="bk-row" style="margin-top:10px;gap:8px;flex-wrap:wrap">
        <button class="bk-btn bk-primary" data-act="check" ${src.configured ? '' : 'disabled'}>Check for updates</button>
        <button class="bk-btn" data-act="import">Import update file…</button>
        <input type="file" accept=".dayo-update,application/json" data-upd-file hidden>
      </div>
      ${src.configured ? '' : '<div class="upd-muted" style="margin-top:6px">Check for updates is off until the server owner sets an update source and signing key.</div>'}
    </div>`;

  if (s.availableError) {
    html += `<div class="bk-card"><h3>Update file problem</h3><div class="bk-error"></div>
      <div class="bk-row" style="margin-top:8px"><button class="bk-btn" data-act="dismiss">Remove this file</button></div></div>`;
    root.innerHTML = html;
    root.querySelector('.bk-error').textContent = s.availableError.message;
    return;
  }

  if (s.available) {
    const a = s.available;
    const compatHtml = a.compat.ok
      ? '<div class="upd-ok">Compatible with this installation.</div>'
      : `<div class="upd-warn">Cannot install yet:<ul class="upd-list">${a.compat.problems.map(p => `<li>${esc(p)}</li>`).join('')}</ul></div>`;
    const migr = a.migrations.length
      ? `<div style="font-size:13px;margin-top:8px"><b>Data changes (${a.migrations.length})</b></div><ul class="upd-list">${a.migrations.map(m => `<li>${esc(m)}</li>`).join('')}</ul>`
      : '<div class="upd-muted" style="margin-top:8px">No changes to your saved settings.</div>';
    const log = a.changelog.length ? `<div style="font-size:13px;margin-top:8px"><b>Changelog</b></div><ul class="upd-list">${a.changelog.map(c => `<li>${esc(c)}</li>`).join('')}</ul>` : '';
    html += `
    <div class="bk-card">
      <h3>Update available: Dayo OS ${esc(a.version)} ${a.channel !== 'stable' ? `<span class="upd-muted">(${esc(a.channel)})</span>` : ''}</h3>
      <div class="upd-muted">Released ${esc(updWhen(a.releasedAt))}. Source: ${a.source === 'import' ? 'imported file' : 'update server'}. Signature verified. Checksum ${esc(a.sha256.slice(0, 16))}.</div>
      <div style="font-size:13px;margin-top:8px"><b>Release notes</b></div>
      <div class="upd-notes"></div>
      ${log}
      ${migr}
      ${compatHtml}
      <div class="bk-row" style="margin-top:10px;gap:8px">
        <button class="bk-btn bk-primary" data-act="install" ${a.compat.ok ? '' : 'disabled'}>Install ${esc(a.version)}…</button>
        <button class="bk-btn" data-act="dismiss">Remove this update</button>
      </div>
    </div>`;
  } else {
    html += `<div class="bk-card"><h3>Updates</h3><div class="upd-muted">${s.lastCheck && s.lastCheck.result === 'up_to_date' ? 'Dayo OS is up to date.' : 'No update is ready to install.'}</div></div>`;
  }

  if (s.pending.required) {
    html += `<div class="bk-card"><h3>Your data needs migrating</h3>
      <div class="upd-muted">Your saved data is in format ${esc(String(s.pending.dataSchema))}; this version uses format ${esc(String(s.pending.appSchema))}. A backup is made first, and only the listed changes are applied.</div>
      <div class="bk-row" style="margin-top:8px"><button class="bk-btn bk-primary" data-act="migrate">Migrate my data…</button></div></div>`;
  }
  if (s.pending.dataAhead) {
    html += `<div class="bk-card"><div class="upd-warn">Your data is in a newer format than this version of Dayo OS. Some settings may not appear until you update again.</div></div>`;
  }
  if (s.rollback.available) {
    html += `<div class="bk-card"><h3>Go back to Dayo OS ${esc(s.rollback.version)}</h3>
      <div class="upd-muted">Puts back the previous web app. Your data is not changed. If the newer update changed your settings, restore the "Before update" backup in Backup &amp; Recovery.</div>
      <div class="bk-row" style="margin-top:8px"><button class="bk-btn bk-danger" data-act="rollback">Roll back…</button></div></div>`;
  }

  const rows = s.history.map(h => {
    const what = `${UPD_KIND[h.type] || h.type}${h.from ? ` ${esc(h.from)}` : ''}${h.to && h.to !== h.from ? ` → ${esc(h.to)}` : ''}`;
    const detail = h.status === 'failed'
      ? `<span class="upd-fail">${esc(h.error ? h.error.message : 'Failed')}</span>${h.step ? ` <span class="upd-muted">(step: ${esc(h.step)})</span>` : ''}`
      : (h.changes !== undefined ? `${esc(String(h.changes))} data change${h.changes === 1 ? '' : 's'}` : 'Done')
        + (h.safetyBackupId ? ` · <span class="upd-muted">backup ${esc(h.safetyBackupId)}</span>` : '');
    return `<tr><td>${esc(updWhen(h.at))}</td><td>${what}</td><td>${esc(h.status)}</td><td>${detail}</td></tr>`;
  }).join('');
  html += `<div class="bk-card"><h3>Update history</h3>
    ${s.history.length ? `<table class="upd-table"><thead><tr><th>When</th><th>Action</th><th>Result</th><th>Details</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="upd-muted">No updates or checks yet.</div>'}
    <div class="bk-row" style="margin-top:8px"><button class="bk-btn" data-act="report" ${s.history.some(h => h.status === 'failed') ? '' : 'disabled'}>Copy error report</button></div>
  </div>`;

  html += `<div class="bk-card"><h3>What updates change</h3>
    <ul class="upd-list">
      <li>Only the Dayo OS web app is replaced. Server code is never replaced from here.</li>
      <li>Packages must be signed. Unsigned, altered or wrongly signed files are refused.</li>
      <li>Your passwords, sessions and two-factor settings are never changed by an update.</li>
      <li>Data changes only add missing defaults, rename settings without overwriting, or remove a listed setting. A backup comes first.</li>
      <li>If anything fails, the previous app file is restored and the failure is recorded here.</li>
    </ul>
    <div class="upd-muted">Built-in apps ship inside the Dayo OS web app, so they update with it. Separately installed apps are not supported in this version.</div>
  </div>`;

  root.innerHTML = html;
  const notes = root.querySelector('.upd-notes');
  if (notes && s.available) notes.textContent = s.available.notes || 'No release notes were provided.';
  if (UPD_STATE.importNote) { notify('Update', UPD_STATE.importNote, 'settings'); UPD_STATE.importNote = null; }
}

async function updClick(e) {
  const b = e.target.closest('[data-act]');
  if (!b || b.disabled) return;
  const act = b.dataset.act;
  try {
    if (act === 'check') {
      b.disabled = true;
      UPD_STATE.status = await DAYO.api('POST', '/api/update/check', {});
      notify('Updates', UPD_STATE.status.available ? `Dayo OS ${UPD_STATE.status.available.version} is ready to review.` : 'No newer version was found.', 'settings');
      return updDraw();
    }
    if (act === 'import') return UPD_STATE.root.querySelector('[data-upd-file]').click();
    if (act === 'dismiss') {
      UPD_STATE.status = await DAYO.api('POST', '/api/update/dismiss', {});
      return updDraw();
    }
    if (act === 'report') return updCopyReport();
    if (act === 'install') return updInstall();
    if (act === 'migrate') return updMigrate();
    if (act === 'rollback') return updRollback();
  } catch (err) {
    notify('Updates', bkErrMsg(err), 'settings');
    updLoad();
  }
}

async function updFileChosen(e) {
  const input = e.target.closest('[data-upd-file]');
  if (!input || !input.files || !input.files[0]) return;
  const file = input.files[0];
  input.value = '';
  if (file.size > 8 * 1024 * 1024) { notify('Updates', 'That file is too large to be a Dayo OS update.', 'settings'); return; }
  try {
    const text = await file.text();
    UPD_STATE.status = await DAYO.api('POST', '/api/update/import', { package: text });
    UPD_STATE.importNote = `Dayo OS ${UPD_STATE.status.available.version} imported and verified. Review it below.`;
    updDraw();
  } catch (err) {
    notify('Updates', bkErrMsg(err), 'settings');
  }
}

async function updInstall() {
  const s = UPD_STATE.status;
  const a = s.available;
  const v = await bkDialog({
    title: `Install Dayo OS ${a.version}?`,
    message: `Before anything changes, a backup of your data is saved under Backup & Recovery (“Before update”). The app is then replaced, and ${a.migrations.length} data change${a.migrations.length === 1 ? '' : 's'} ${a.migrations.length === 1 ? 'is' : 'are'} applied. If any step fails, the previous app is put back.`,
    fields: bkAuthFields([{ name: 'confirm', label: 'Type UPDATE to confirm', placeholder: 'UPDATE', autocomplete: 'off' }]),
    confirmLabel: `Install ${a.version}`,
    validate: (vals) => (vals.confirm === 'UPDATE' ? null : 'Type UPDATE to confirm.'),
  });
  if (!v) return;
  try {
    const r = await DAYO.api('POST', '/api/update/install', { ...bkAuthPayload(v), confirm: 'UPDATE' });
    UPD_STATE.status = r.status;
    updDraw();
    const reload = await bkDialog({
      title: `Dayo OS ${r.version} is installed`,
      message: 'Reload Dayo OS to start the new version. Your open windows will close.',
      fields: [],
      confirmLabel: 'Reload now',
    });
    if (reload) window.location.reload();
  } catch (err) {
    notify('Update did not finish', bkErrMsg(err), 'settings');
    updLoad();
  }
}

async function updMigrate() {
  const v = await bkDialog({
    title: 'Migrate your data?',
    message: 'A backup of your data is saved first. Only the changes listed for this update are applied. Existing values are kept.',
    fields: bkAuthFields([{ name: 'confirm', label: 'Type MIGRATE to confirm', placeholder: 'MIGRATE', autocomplete: 'off' }]),
    confirmLabel: 'Migrate',
    validate: (vals) => (vals.confirm === 'MIGRATE' ? null : 'Type MIGRATE to confirm.'),
  });
  if (!v) return;
  try {
    const r = await DAYO.api('POST', '/api/update/migrate', { ...bkAuthPayload(v), confirm: 'MIGRATE' });
    UPD_STATE.status = r.status;
    notify('Data migrated', `${r.changes.length} change${r.changes.length === 1 ? '' : 's'} applied. A backup was kept.`, 'settings');
    updDraw();
  } catch (err) {
    notify('Migration did not finish', bkErrMsg(err), 'settings');
    updLoad();
  }
}

async function updRollback() {
  const s = UPD_STATE.status;
  const v = await bkDialog({
    title: `Go back to Dayo OS ${s.rollback.version}?`,
    message: 'This puts back the previous web app. Your data is not changed by this step.',
    fields: bkAuthFields([{ name: 'confirm', label: 'Type ROLLBACK to confirm', placeholder: 'ROLLBACK', autocomplete: 'off' }]),
    danger: true,
    confirmLabel: 'Roll back',
    validate: (vals) => (vals.confirm === 'ROLLBACK' ? null : 'Type ROLLBACK to confirm.'),
  });
  if (!v) return;
  try {
    const r = await DAYO.api('POST', '/api/update/rollback', { ...bkAuthPayload(v), confirm: 'ROLLBACK' });
    UPD_STATE.status = r.status;
    notify('Rolled back', `Dayo OS ${r.version} is in place. Reload to start it.`, 'settings');
    updDraw();
  } catch (err) {
    notify('Roll back did not finish', bkErrMsg(err), 'settings');
    updLoad();
  }
}

// Error report: versions, times, step and error text only. No account data, keys or file contents.
async function updCopyReport() {
  const s = UPD_STATE.status;
  const lines = [`Dayo OS update error report`, `Installed: ${s.current.version} (data format ${s.pending.dataSchema}/${s.pending.appSchema})`, `Bundle checksum: ${s.current.bundleSha256 || 'unknown'}`, ''];
  for (const h of s.history.filter(x => x.status === 'failed')) {
    lines.push(`${h.at} | ${h.type} | ${h.from || '?'} -> ${h.to || '?'} | step ${h.step || '?'} | ${h.error ? h.error.code + ': ' + h.error.message : 'unknown'}`);
  }
  const text = lines.join('\n');
  const done = () => notify('Updates', 'Error report copied. It contains versions and error messages only.', 'settings');
  if (!(navigator.clipboard && navigator.clipboard.writeText)) { notify('Updates', 'Clipboard is not available in this browser.', 'settings'); return; }
  let allowed = true;
  try { allowed = await Broker.request('settings', 'clipboard', 'Updates wants to copy an error report (versions and error messages only) to your clipboard.'); } catch (e) { allowed = false; }
  if (!allowed) { notify('Updates', 'Clipboard access was denied by the permission settings.', 'settings'); return; }
  navigator.clipboard.writeText(text).then(done, () => notify('Updates', text.slice(0, 200), 'settings'));
}

// Background notification: tell the user once per version when a verified update is waiting.
async function updNotifyCheck() {
  if (!DAYO.signedIn) return;
  try {
    const s = await DAYO.api('GET', '/api/update/status');
    if (s.unseen && s.available) {
      notify('Update available', `Dayo OS ${s.available.version} is ready to review. Open Settings > Updates.`, 'settings');
      await DAYO.api('POST', '/api/update/seen', { version: s.available.version });
    }
  } catch (e) { /* offline or signed out: try again later */ }
}
setTimeout(updNotifyCheck, 6000);
setInterval(updNotifyCheck, 30 * 60 * 1000);
