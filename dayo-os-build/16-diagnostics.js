// ---- Dayo Diagnostics ----
// Runs real checks against the browser, the page and the server, and lists recorded errors.
// A check that cannot run is shown as "not available" with the reason. It is never shown as passed.
GLYPH.pulse = '<path d="M3 12h4l2-4 3 8 2-4h7" fill="none"/>';
APP_ICONS.diagnostics = appIconSvg('#f97316', '#c2410c', GLYPH.pulse, 'g_diag');

const DG_STYLE_ID = 'dg-style';
(function dgStyle() {
  if (document.getElementById(DG_STYLE_ID)) return;
  const st = document.createElement('style');
  st.id = DG_STYLE_ID;
  st.textContent = `
.dg { padding:16px 18px; font-size:13px; overflow:auto; height:100%; box-sizing:border-box; }
.dg h2 { margin:0 0 4px; font-size:18px; }
.dg-verdict { margin:10px 0 14px; padding:10px 12px; border-radius:10px; font-weight:600; }
.dg-verdict.ok { background:rgba(22,163,74,.12); color:#15803d; }
.dg-verdict.warn { background:rgba(234,179,8,.14); color:#92400e; }
.dg-verdict.fail { background:rgba(220,38,38,.12); color:#b91c1c; }
.dg-table { width:100%; border-collapse:collapse; margin-bottom:14px; }
.dg-table th, .dg-table td { text-align:left; padding:6px 8px; border-bottom:1px solid rgba(127,127,127,.2); vertical-align:top; }
.dg-badge { display:inline-block; min-width:74px; text-align:center; font-size:11px; font-weight:700; padding:2px 8px; border-radius:999px; }
.dg-badge.ok { background:#dcfce7; color:#166534; } .dg-badge.warn { background:#fef9c3; color:#854d0e; }
.dg-badge.fail { background:#fee2e2; color:#991b1b; } .dg-badge.na { background:#e5e7eb; color:#374151; }
.dg h3 { font-size:14px; margin:16px 0 6px; }
.dg-err { font-family:ui-monospace,Menlo,Consolas,monospace; font-size:12px; border-bottom:1px solid rgba(127,127,127,.2); padding:6px 0; word-break:break-word; }
.dg-err .t { opacity:.6; } .dg-err pre { white-space:pre-wrap; margin:4px 0 0; opacity:.8; font-size:11px; }
.dg-row { display:flex; gap:8px; flex-wrap:wrap; margin:10px 0; align-items:center; }
.dg-muted { opacity:.7; font-size:12px; }
`;
  document.head.appendChild(st);
})();

const DG_LABEL = { ok: 'Passed', warn: 'Warning', fail: 'Failed', na: 'Not available' };
const DG_MB = (n) => (n == null ? '?' : (Math.round((n / 1048576) * 10) / 10) + ' MB');
const DG_DUR = (s) => (s >= 3600 ? Math.floor(s / 3600) + ' h ' + Math.floor((s % 3600) / 60) + ' min' : s >= 60 ? Math.floor(s / 60) + ' min' : s + ' s');
const DG_TIME = (iso) => { const d = new Date(iso); return isNaN(d) ? '—' : d.toLocaleString(); };

// Each check returns { id, label, status: ok|warn|fail|na, detail }.
async function dgRunChecks() {
  const out = [];
  const add = (id, label, status, detail) => out.push({ id, label, status, detail });
  let system = null;

  add('browser', 'Browser connection', navigator.onLine ? 'ok' : 'warn',
    navigator.onLine ? 'The browser reports a connection.' : 'The browser reports it is offline. Changes are kept and saved when the connection returns.');

  const t0 = performance.now();
  try {
    const r = await fetch('/healthz', { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    add('server', 'Dayo OS server', 'ok', `Answered in ${Math.round(performance.now() - t0)} ms.`);
  } catch (e) {
    add('server', 'Dayo OS server', 'fail', 'No answer from the server: ' + (e.message || 'network error') + '.');
  }

  if (!DAYO.signedIn) {
    add('account', 'Account checks', 'na', 'Guest mode. Server checks need a signed-in account. Your data is kept in this browser only.');
  } else {
    try {
      system = await DAYO.api('GET', '/api/diagnostics');
      add('system', 'Server resources', 'ok', `Up ${DG_DUR(system.server.uptimeSec)}. Memory ${system.memory.rssMB} MB, heap ${system.memory.heapUsedMB} of ${system.memory.heapTotalMB} MB. Load ${system.host.loadavg[0]}.`);
    } catch (e) { add('system', 'Server resources', 'fail', e.message); }
    try {
      const k = await DAYO.api('GET', '/api/data/keys');
      add('data', 'Saved data', 'ok', `${k.keys.length} item${k.keys.length === 1 ? '' : 's'} readable. ${DG_MB(k.totalBytes)} used of ${DG_MB(k.quotaBytes)}.`);
    } catch (e) { add('data', 'Saved data', 'fail', e.message); }
    try {
      const b = await DAYO.api('GET', '/api/backup/settings');
      add('backup', 'Backups', 'ok', b.frequency === 'off' ? 'Automatic backups are off. Manual backups still work.' : `Automatic ${b.frequency} backups, keeping ${b.keep}.`);
    } catch (e) { add('backup', 'Backups', 'fail', e.message); }
    try {
      const u = await DAYO.api('GET', '/api/update/status');
      add('update', 'Updates', u.source.configured ? 'ok' : 'na',
        u.source.configured ? `Dayo OS ${u.current.version}. Signed updates come from ${u.source.host}.`
          : `Dayo OS ${u.current.version}. No update source is configured on this server, so no updates are offered.`);
    } catch (e) { add('update', 'Updates', 'fail', e.message); }
  }

  try {
    const probe = 'dayo_diag_probe';
    localStorage.setItem(probe, '1');
    const back = localStorage.getItem(probe) === '1';
    localStorage.removeItem(probe);
    add('local', 'Browser storage', back ? 'ok' : 'fail', back ? 'Local storage can be written and read back.' : 'Local storage did not return the value it was given.');
  } catch (e) {
    add('local', 'Browser storage', 'fail', 'Local storage is blocked or full: ' + (e.message || 'unknown error') + '.');
  }
  if (navigator.storage && navigator.storage.estimate) {
    try {
      const est = await navigator.storage.estimate();
      add('quota', 'Browser storage quota', 'ok', `${DG_MB(est.usage)} used of ${DG_MB(est.quota)} available to this site.`);
    } catch (e) { add('quota', 'Browser storage quota', 'na', 'The browser did not report storage use.'); }
  } else {
    add('quota', 'Browser storage quota', 'na', 'This browser does not report storage use.');
  }

  const save = DAYO_SAVE_STATE();
  if (!DAYO.signedIn) add('saves', 'Unsaved changes', 'na', 'Guest mode saves to this browser immediately.');
  else if (save.pending || save.retrying) add('saves', 'Unsaved changes', 'warn', `${save.pending} change(s) waiting, ${save.retrying} retrying. They are kept and sent automatically.`);
  else add('saves', 'Unsaved changes', 'ok', 'Nothing is waiting to be saved.');

  const onScreen = document.querySelectorAll('.window').length;
  const inRegistry = WM.wins.size;
  add('windows', 'Window registry', onScreen === inRegistry ? 'ok' : 'fail',
    onScreen === inRegistry ? `${inRegistry} open window${inRegistry === 1 ? '' : 's'}, matching the screen.`
      : `${onScreen} window(s) on screen but ${inRegistry} in the registry. This is a bug in window management.`);

  if (performance.memory) {
    const m = performance.memory;
    add('heap', 'Page memory', 'ok', `JavaScript heap ${DG_MB(m.usedJSHeapSize)} of a ${DG_MB(m.jsHeapSizeLimit)} limit.`);
  } else {
    add('heap', 'Page memory', 'na', 'This browser does not report page memory.');
  }

  const recent = DAYO_LOG.list();
  const hour = recent.filter(e => Date.now() - Date.parse(e.at) < 3600000).length;
  add('errors', 'Errors this session', hour ? 'warn' : 'ok',
    hour ? `${hour} error(s) in the last hour. They are listed below.` : (recent.length ? `${recent.length} error(s) this session, none in the last hour.` : 'No errors recorded in this browser.'));
  if (DAYO_LOG.lastFlushError()) add('report', 'Sending error reports', 'warn', DAYO_LOG.lastFlushError());
  return { checks: out, system };
}

function dgVerdict(checks) {
  const fails = checks.filter(c => c.status === 'fail').length;
  const warns = checks.filter(c => c.status === 'warn').length;
  const na = checks.filter(c => c.status === 'na').length;
  const tail = na ? ` ${na} check(s) not available here.` : '';
  if (fails) return { cls: 'fail', text: `${fails} check${fails === 1 ? '' : 's'} failed${warns ? `, ${warns} warning${warns === 1 ? '' : 's'}` : ''}.${tail}` };
  if (warns) return { cls: 'warn', text: `${warns} warning${warns === 1 ? '' : 's'}. Nothing has failed.${tail}` };
  return { cls: 'ok', text: `All checks that can run here passed.${tail}` };
}

registerApp('diagnostics', {
  name: 'Diagnostics', width: 900, height: 640, single: true,
  render(body, win) {
    const D = win.data;
    D.state = { checks: null, system: null, server: null, running: false, error: null };
    body.innerHTML = `<div class="dg">
      <h2>Diagnostics</h2>
      <div class="dg-muted">Real checks of this browser, this page and the Dayo OS server. Nothing here is simulated.</div>
      <div class="dg-row">
        <button class="bk-btn bk-primary" data-dg="run">Run checks</button>
        <button class="bk-btn" data-dg="copy">Copy report</button>
        <button class="bk-btn" data-dg="clear-local">Clear browser log</button>
        <button class="bk-btn" data-dg="clear-server" ${DAYO.signedIn ? '' : 'disabled'}>Clear account reports</button>
        <span class="dg-muted" data-dg="stamp"></span>
      </div>
      <div data-dg="out"><div class="dg-muted">Running checks…</div></div>
    </div>`;
    const out = body.querySelector('[data-dg="out"]');
    const stamp = body.querySelector('[data-dg="stamp"]');

    async function refresh() {
      if (D.state.running) return;
      D.state.running = true;
      stamp.textContent = 'Checking…';
      try {
        const r = await dgRunChecks();
        D.state.checks = r.checks; D.state.system = r.system;
        D.state.server = DAYO.signedIn ? await DAYO.api('GET', '/api/diagnostics/errors').catch(e => ({ error: e.message })) : null;
        D.state.error = null;
        stamp.textContent = 'Last checked ' + new Date().toLocaleTimeString();
      } catch (e) {
        D.state.error = e.message || 'The checks could not run.';
        stamp.textContent = 'Checks did not complete';
      } finally {
        D.state.running = false;
        draw();
      }
    }

    function draw() {
      const s = D.state;
      if (s.error) { out.innerHTML = `<div class="dg-verdict fail">${esc(s.error)}</div>`; return; }
      if (!s.checks) { out.innerHTML = '<div class="dg-muted">Running checks…</div>'; return; }
      const v = dgVerdict(s.checks);
      const rows = s.checks.map(c => `<tr><td style="width:150px">${esc(c.label)}</td><td style="width:100px"><span class="dg-badge ${c.status}">${DG_LABEL[c.status]}</span></td><td>${esc(c.detail)}</td></tr>`).join('');
      const local = DAYO_LOG.list();
      const serverErrs = s.server && s.server.server ? s.server.server : [];
      const accountErrs = s.server && s.server.client ? s.server.client : [];
      const errRow = (e, where) => `<div class="dg-err"><span class="t">${esc(DG_TIME(e.at))} · ${esc(where)}${e.appId ? ' · ' + esc(e.appId) : ''} · ${esc(e.source || e.route || '')}</span><div>${esc(e.message)}</div>${e.stack ? `<pre>${esc(e.stack.split('\n').slice(0, 4).join('\n'))}</pre>` : ''}</div>`;
      const errors = [
        ...local.map(e => errRow(e, 'this browser')),
        ...accountErrs.map(e => errRow(e, 'account report')),
        ...serverErrs.map(e => errRow({ ...e, source: e.code }, 'server')),
      ];
      const sys = s.system ? `<h3>Server</h3><table class="dg-table"><tr><td style="width:150px">Version</td><td>${esc(s.system.server.version)}</td></tr>
        <tr><td>Uptime</td><td>${esc(DG_DUR(s.system.server.uptimeSec))}</td></tr>
        <tr><td>Runtime</td><td>${esc(s.system.server.node)} on ${esc(s.system.server.platform)} ${esc(s.system.server.arch)}</td></tr>
        <tr><td>Process memory</td><td>${s.system.memory.rssMB} MB resident, ${s.system.memory.heapUsedMB} of ${s.system.memory.heapTotalMB} MB heap</td></tr>
        <tr><td>Host</td><td>${s.system.host.cpus} CPU(s), load ${s.system.host.loadavg.join(' / ')}, ${s.system.host.freeMemMB} of ${s.system.host.totalMemMB} MB memory free</td></tr>
        <tr><td>Data on disk</td><td>${s.system.storage.dataDirBytes == null ? 'Unknown' : DG_MB(s.system.storage.dataDirBytes)}</td></tr></table>` : '';
      out.innerHTML = `
        <div class="dg-verdict ${v.cls}">${esc(v.text)}</div>
        <table class="dg-table">${rows}</table>
        ${sys}
        <h3>Recent errors (${errors.length})</h3>
        ${errors.length ? errors.join('') : '<div class="dg-muted">No errors recorded. Errors from this browser, the account and the server appear here as they happen.</div>'}
        ${s.server && s.server.error ? `<div class="dg-muted" style="margin-top:8px">Server error list could not be loaded: ${esc(s.server.error)}</div>` : ''}`;
    }

    function report() {
      const s = D.state;
      if (!s.checks) return 'Run checks first.';
      const lines = [
        'Dayo OS diagnostic report',
        'Generated: ' + new Date().toISOString(),
        'Browser: ' + navigator.userAgent,
        '',
        ...s.checks.map(c => `[${DG_LABEL[c.status]}] ${c.label}: ${c.detail}`),
      ];
      if (s.system) lines.push('', 'Server version ' + s.system.server.version + ', node ' + s.system.server.node + ', uptime ' + s.system.server.uptimeSec + ' s');
      const all = [...DAYO_LOG.list().map(e => ['browser', e]), ...((s.server && s.server.client) || []).map(e => ['account', e]), ...((s.server && s.server.server) || []).map(e => ['server', e])];
      lines.push('', `Errors (${all.length}):`);
      for (const [where, e] of all.slice(0, 50)) lines.push(`${e.at} [${where}] ${e.message}`);
      lines.push('', 'This report contains no file contents, passwords or session data.');
      return lines.join('\n');
    }

    body.addEventListener('click', async (e) => {
      const b = e.target.closest('[data-dg]');
      if (!b || b.disabled) return;
      const act = b.dataset.dg;
      if (act === 'run') return refresh();
      if (act === 'copy') {
        const text = report();
        if (navigator.clipboard && navigator.clipboard.writeText) {
          let allowed = true;
          try { allowed = await Broker.request('diagnostics', 'clipboard', 'Diagnostics wants to copy its report (no file contents or passwords) to your clipboard.'); } catch (e) { allowed = false; }
          if (!allowed) notify('Diagnostics', 'Clipboard access was denied by the permission settings.', 'diagnostics');
          else navigator.clipboard.writeText(text).then(() => notify('Diagnostics', 'Report copied. It contains no file contents or passwords.', 'diagnostics'), () => notify('Diagnostics', 'The browser blocked clipboard access.', 'diagnostics'));
        } else notify('Diagnostics', 'Clipboard is not available in this browser.', 'diagnostics');
        return;
      }
      if (act === 'clear-local') { DAYO_LOG.clearLocal(); notify('Diagnostics', 'Browser error log cleared.', 'diagnostics'); return refresh(); }
      if (act === 'clear-server') {
        try { await DAYO.api('POST', '/api/diagnostics/clear-client', {}); notify('Diagnostics', 'Account error reports cleared.', 'diagnostics'); }
        catch (err) { notify('Diagnostics', err.message, 'diagnostics'); }
        return refresh();
      }
    });

    D.onClose = () => clearInterval(D.timer);
    D.timer = setInterval(() => { if (win.el.isConnected && !win.minimized) refresh(); }, 20000);
    refresh();
  },
});
