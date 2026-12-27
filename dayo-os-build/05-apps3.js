
/* ================================================================
   Dayo OS — apps part 3: Browser, Mail, Calendar, Clock, Store.
   ================================================================ */

const appStyle3 = document.createElement('style');
appStyle3.textContent = `
/* Browser */
.br-wrap { display:flex; flex-direction:column; height:100%; }
.br-bar { display:flex; align-items:center; gap:6px; padding:8px 10px; border-bottom:1px solid var(--border); }
.br-url { flex:1; display:flex; align-items:center; gap:8px; background:var(--input-bg); border-radius:999px; padding:0 14px; height:34px; }
.br-url input { flex:1; background:none; border:none; outline:none; font-size:13px; color:var(--text); }
.br-page { flex:1; overflow:auto; padding:34px 40px; }
.br-home { max-width:620px; margin:30px auto; text-align:center; }
.br-home h1 { font-size:34px; font-weight:700; margin-bottom:6px; }
.br-home .br-sub { color:var(--text-dim); margin-bottom:22px; }
.br-search { display:flex; align-items:center; gap:10px; background:var(--input-bg); border:1px solid var(--border); border-radius:999px; padding:0 18px; height:48px; margin-bottom:28px; }
.br-search input { flex:1; background:none; border:none; outline:none; font-size:15px; color:var(--text); }
.br-tiles { display:grid; grid-template-columns:repeat(auto-fill, minmax(120px,1fr)); gap:12px; }
.br-tile { padding:16px 10px; border-radius:12px; background:var(--input-bg); font-size:13px; display:flex; flex-direction:column; align-items:center; gap:8px; }
.br-tile:hover { background:var(--hover); }
.br-tile .bt-ic { width:36px; height:36px; }
.br-tile .bt-ic svg { width:100%; height:100%; }
.br-article { max-width:640px; margin:0 auto; line-height:1.7; font-size:15px; }
.br-article h1 { font-size:26px; margin-bottom:10px; }
.br-tabs { display:flex; gap:4px; padding:6px 8px 0; background:var(--input-bg); }
.br-tab { padding:6px 12px; border-radius:8px 8px 0 0; font-size:12px; max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; background:var(--hover); }
.br-tab.active { background:var(--window-bg); font-weight:600; }
/* Mail */
.mail-layout { display:flex; height:100%; }
.mail-side { width:170px; flex:none; border-right:1px solid var(--border); padding:10px 8px; }
.mail-list { width:250px; flex:none; border-right:1px solid var(--border); overflow:auto; }
.mail-item { padding:11px 14px; border-bottom:1px solid var(--border); cursor:pointer; }
.mail-item:hover { background:var(--hover); }
.mail-item.active { background:var(--accent-soft); }
.mail-item.unread .mi-from { font-weight:700; }
.mail-item .mi-from { font-size:13px; display:flex; justify-content:space-between; gap:8px; }
.mail-item .mi-from span:last-child { font-weight:400; color:var(--text-dim); font-size:11px; }
.mail-item .mi-subj { font-size:13px; margin-top:2px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.mail-item .mi-prev { font-size:12px; color:var(--text-dim); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.mail-read { flex:1; overflow:auto; padding:22px 26px; }
.mail-read h2 { font-size:19px; margin-bottom:8px; }
.mail-read .mr-meta { font-size:12px; color:var(--text-dim); margin-bottom:18px; padding-bottom:12px; border-bottom:1px solid var(--border); }
.mail-read .mr-body { font-size:14px; line-height:1.7; white-space:pre-wrap; }
.mail-compose { display:flex; flex-direction:column; gap:8px; padding:16px 20px; flex:1; }
.mail-compose input, .mail-compose textarea { background:var(--input-bg); border:1px solid var(--border); border-radius:8px; padding:9px 12px; font-size:13px; color:var(--text); outline:none; font-family:inherit; }
.mail-compose textarea { flex:1; resize:none; }
/* Calendar */
.cal-wrap { display:flex; flex-direction:column; height:100%; }
.cal-head { display:flex; align-items:center; gap:10px; padding:12px 16px; }
.cal-head h2 { font-size:18px; flex:1; }
.cal-grid { flex:1; display:grid; grid-template-columns:repeat(7,1fr); grid-auto-rows:minmax(60px,1fr); border-top:1px solid var(--border); }
.cal-dow { font-size:11px; text-align:center; padding:7px 0; color:var(--text-dim); font-weight:600; border-bottom:1px solid var(--border); }
.cal-day { border-right:1px solid var(--border); border-bottom:1px solid var(--border); padding:5px 6px; cursor:pointer; overflow:hidden; font-size:12px; }
.cal-day:hover { background:var(--hover); }
.cal-day.other { color:var(--text-dim); opacity:.5; }
.cal-day.today .cd-num { background:var(--accent); color:#fff; }
.cal-day .cd-num { display:inline-flex; width:24px; height:24px; align-items:center; justify-content:center; border-radius:50%; font-weight:600; }
.cal-ev { font-size:11px; background:var(--accent-soft); color:var(--accent); border-radius:5px; padding:2px 5px; margin-top:3px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
/* Clock */
.clock-wrap { display:flex; flex-direction:column; height:100%; }
.clock-tabs { display:flex; gap:4px; padding:10px; justify-content:center; }
.clock-body { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:14px; }
.clock-big { font-size:64px; font-weight:300; font-variant-numeric:tabular-nums; }
.clock-sub { color:var(--text-dim); font-size:14px; }
.clock-inputs { display:flex; gap:8px; align-items:center; }
.clock-inputs input { width:64px; text-align:center; font-size:18px; }
/* Store */
.store-wrap { padding:20px 24px; overflow:auto; height:100%; }
.store-hero { border-radius:16px; padding:26px; color:#fff; background:linear-gradient(135deg, var(--accent), #0f172a); margin-bottom:20px; }
.store-hero h2 { font-size:22px; margin-bottom:6px; }
.store-hero p { font-size:13px; opacity:.9; }
.store-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:12px; }
.store-card { display:flex; gap:12px; align-items:center; padding:14px; border-radius:12px; border:1px solid var(--border); }
.store-card .sc-ic { width:46px; height:46px; flex:none; }
.store-card .sc-ic svg { width:100%; height:100%; }
.store-card .sc-name { font-size:13px; font-weight:600; }
.store-card .sc-desc { font-size:12px; color:var(--text-dim); }
`;
document.head.appendChild(appStyle3);

// ---------- Browser ----------
const BR_SITES = {
  'dayo://home': null,
  'dayo://about': { title:'About Dayo OS', html:`<h1>About Dayo OS</h1><p>Dayo OS is a free, private desktop that runs right inside your browser. It looks and works like the Windows you already know: a Start menu in the corner, a taskbar at the bottom, and windows you can drag and snap.</p><p>There is no account and no tracking. Your files live in this browser on this device.</p>` },
  'dayo://news': { title:'News', html:`<h1>Dayo OS Weekly</h1><p>Welcome to the first release of Dayo OS. This version includes Files, Write, Tables, Slides, Notes, Mail, Calendar, Music, Photos, Paint, Terminal and more.</p><p>Tip: press Ctrl+Esc to open Start, and Alt+Tab to switch windows.</p>` },
  'dayo://help': { title:'Help', html:`<h1>Help</h1><p><b>Start:</b> press the Windows key or Ctrl+Esc.</p><p><b>Snap a window:</b> drag it to the left, right or top edge.</p><p><b>Themes:</b> open Settings → Personalization.</p><p><b>Terminal:</b> type <i>help</i> to see commands.</p>` },
};
registerApp('browser', {
  name:'Browser', width:900, height:600,
  render(body, win, opts) {
    const D = win.data;
    D.hist = ['dayo://home']; D.hi = 0;
    body.innerHTML = `
      <div class="br-wrap">
        <div class="br-tabs"><div class="br-tab active">New tab</div></div>
        <div class="br-bar">
          <button class="tbtn" data-a="back">${I.back}</button>
          <button class="tbtn" data-a="fwd">${I.fwd}</button>
          <button class="tbtn" data-a="reload">${I.refresh}</button>
          <button class="tbtn" data-a="home">${I.home}</button>
          <div class="br-url">${I.lock}<input spellcheck="false" placeholder="Search or type an address"></div>
          <button class="tbtn" data-a="ext" title="Open web address in a new browser tab">${I.external}</button>
        </div>
        <div class="br-page"></div>
      </div>`;
    const page = body.querySelector('.br-page');
    const input = body.querySelector('.br-url input');
    const tabTitle = body.querySelector('.br-tab');
    function homeHTML() {
      const tiles = [['Dayo News','dayo://news','book'],['About Dayo OS','dayo://about','about'],['Help','dayo://help','help'],['Mail','app:mail','mail'],['Calendar','app:calendar','calendar'],['Notes','app:notes','note']];
      return `<div class="br-home"><h1>Dayo</h1><div class="br-sub">Search the web or open something on Dayo OS</div>
        <form class="br-search" data-a="searchform">${I.search}<input placeholder="Search the web" name="q"></form>
        <div class="br-tiles">${tiles.map(([t,u,ic]) => `<button class="br-tile" data-u="${u}"><span class="bt-ic">${I[ic] ? '' : ''}${ic === 'book' || ic === 'about' || ic === 'help' ? appIcon('browser') : appIcon(u.replace('app:',''))}</span>${esc(t)}</button>`).join('')}</div></div>`;
    }
    function go(url, push = true) {
      url = (url || '').trim();
      if (!url) return;
      if (push) { D.hist = D.hist.slice(0, D.hi + 1); D.hist.push(url); D.hi = D.hist.length - 1; }
      if (url === 'dayo://home' || url === '') { input.value = ''; tabTitle.textContent = 'New tab'; page.innerHTML = homeHTML(); wireHome(); return; }
      if (url.startsWith('app:')) { openApp(url.slice(4)); return; }
      if (BR_SITES[url]) {
        const s = BR_SITES[url];
        input.value = url; tabTitle.textContent = s.title;
        page.innerHTML = `<div class="br-article">${s.html}</div>`;
        return;
      }
      // Web address or search: the sandbox can't load arbitrary sites, so show a page card.
      const isUrl = /^https?:\/\//i.test(url) || /^[\w-]+(\.[\w-]+)+(\/.*)?$/.test(url);
      const target = isUrl ? (/^https?:\/\//i.test(url) ? url : 'https://' + url) : 'https://duckduckgo.com/?q=' + encodeURIComponent(url);
      input.value = isUrl ? target : url;
      tabTitle.textContent = isUrl ? target.replace(/^https?:\/\//, '') : url + ' — Search';
      page.innerHTML = `<div class="empty-state" style="max-width:460px;margin:30px auto;">${I.globe}
        <div style="font-size:15px;font-weight:600;color:var(--text);">${esc(isUrl ? target : 'Search: ' + url)}</div>
        <div style="font-size:13px;">Websites open in a separate browser tab for the best experience.</div>
        <button class="btn-primary" data-a="openext" style="margin-top:12px;">Open in new tab</button></div>`;
      page.querySelector('[data-a="openext"]').onclick = () => window.open(target, '_blank', 'noopener');
      win.data.lastExt = target;
    }
    function wireHome() {
      page.querySelectorAll('.br-tile').forEach(t => t.onclick = () => go(t.dataset.u));
      const f = page.querySelector('[data-a="searchform"]');
      if (f) f.onsubmit = e => { e.preventDefault(); go(f.q.value); };
    }
    body.querySelector('[data-a="back"]').onclick = () => { if (D.hi > 0) { D.hi--; go(D.hist[D.hi], false); } };
    body.querySelector('[data-a="fwd"]').onclick = () => { if (D.hi < D.hist.length - 1) { D.hi++; go(D.hist[D.hi], false); } };
    body.querySelector('[data-a="reload"]').onclick = () => go(D.hist[D.hi], false);
    body.querySelector('[data-a="home"]').onclick = () => go('dayo://home');
    body.querySelector('[data-a="ext"]').onclick = () => { if (D.lastExt) window.open(D.lastExt, '_blank', 'noopener'); };
    input.addEventListener('keydown', e => { if (e.key === 'Enter') go(input.value); });
    go((opts && opts.url) || 'dayo://home', false);
  },
});

// ---------- Mail ----------
const MAIL_SEED = [
  { id:'m1', from:'Dayo OS Team', email:'hello@dayo-os.local', subject:'Welcome aboard!', body:'Hi there,\n\nWelcome to Dayo OS. Your mail, calendar and notes all stay on this device.\n\nHave a great day,\nThe Dayo OS team', date: Date.now() - 3600e3, unread:true, folder:'inbox' },
  { id:'m2', from:'Calendar', email:'calendar@dayo-os.local', subject:'Reminder: Try the Start menu', body:'Press the Windows key or Ctrl+Esc to open Start.', date: Date.now() - 86400e3, unread:false, folder:'inbox' },
];
registerApp('mail', {
  name:'Mail', width:820, height:560, single:true,
  render(body, win) {
    const D = win.data;
    D.msgs = loadJSON('dayo_mail', MAIL_SEED);
    D.folder = 'inbox'; D.cur = null;
    const saveMail = () => saveJSON('dayo_mail', D.msgs);
    body.innerHTML = `
      <div class="mail-layout">
        <div class="mail-side">
          <button class="tbtn" data-a="compose" style="width:100%;justify-content:center;margin-bottom:10px;">${I.edit} New mail</button>
          <button class="files-side-item" data-f="inbox">${I.mail}<span>Inbox</span></button>
          <button class="files-side-item" data-f="sent">${I.send}<span>Sent</span></button>
          <button class="files-side-item" data-f="trash">${I.trash}<span>Trash</span></button>
        </div>
        <div class="mail-list"></div>
        <div class="mail-pane" style="flex:1;display:flex;flex-direction:column;min-width:0;"></div>
      </div>`;
    const listEl = body.querySelector('.mail-list');
    const pane = body.querySelector('.mail-pane');
    function renderSide() { body.querySelectorAll('[data-f]').forEach(b => b.classList.toggle('active', b.dataset.f === D.folder)); }
    function renderList() {
      renderSide();
      const msgs = D.msgs.filter(m => m.folder === D.folder).sort((a, b) => b.date - a.date);
      listEl.innerHTML = msgs.length ? msgs.map(m => `
        <div class="mail-item ${m.unread ? 'unread' : ''} ${D.cur === m.id ? 'active' : ''}" data-id="${m.id}">
          <div class="mi-from"><span>${esc(D.folder === 'sent' ? 'To: ' + m.email : m.from)}</span><span>${new Date(m.date).toLocaleDateString()}</span></div>
          <div class="mi-subj">${esc(m.subject || '(no subject)')}</div>
          <div class="mi-prev">${esc((m.body || '').slice(0, 80))}</div></div>`).join('')
        : '<div class="empty-state" style="padding:30px;">No messages</div>';
      listEl.querySelectorAll('.mail-item').forEach(el => el.onclick = () => { D.cur = el.dataset.id; const m = D.msgs.find(x => x.id === D.cur); if (m) { m.unread = false; saveMail(); } renderList(); renderRead(); });
    }
    function renderRead() {
      const m = D.msgs.find(x => x.id === D.cur);
      if (!m) { pane.innerHTML = `<div class="empty-state">${I.mail}<div>Select a message to read</div></div>`; return; }
      pane.innerHTML = `<div class="mail-read">
        <div class="app-toolbar" style="border:none;padding:0 0 12px;">
          <button class="tbtn" data-a="reply">${I.reply} Reply</button>
          <button class="tbtn" data-a="trash">${I.trash} ${m.folder === 'trash' ? 'Delete forever' : 'Delete'}</button></div>
        <h2>${esc(m.subject || '(no subject)')}</h2>
        <div class="mr-meta">From ${esc(m.from)} &lt;${esc(m.email)}&gt; · ${new Date(m.date).toLocaleString()}</div>
        <div class="mr-body">${esc(m.body)}</div></div>`;
      pane.querySelector('[data-a="reply"]').onclick = () => compose({ to: m.email, subject: 'Re: ' + m.subject });
      pane.querySelector('[data-a="trash"]').onclick = () => {
        if (m.folder === 'trash') D.msgs = D.msgs.filter(x => x.id !== m.id); else m.folder = 'trash';
        D.cur = null; saveMail(); renderList(); renderRead();
      };
    }
    function compose(prefill = {}) {
      D.cur = null; renderList();
      pane.innerHTML = `<div class="mail-compose">
        <div style="font-weight:600;font-size:15px;">New message</div>
        <input data-f="to" placeholder="To" value="${esc(prefill.to || '')}">
        <input data-f="subject" placeholder="Subject" value="${esc(prefill.subject || '')}">
        <textarea data-f="body" placeholder="Write your message…"></textarea>
        <div style="display:flex;gap:8px;justify-content:flex-end;">
          <button class="btn-ghost" data-a="discard">Discard</button>
          <button class="btn-primary" data-a="send">${I.send} Send</button></div></div>`;
      const f = k => pane.querySelector(`[data-f="${k}"]`);
      pane.querySelector('[data-a="discard"]').onclick = () => renderRead();
      pane.querySelector('[data-a="send"]').onclick = () => {
        const to = f('to').value.trim();
        if (!to) { notify('Mail', 'Add a recipient first', 'mail'); return; }
        D.msgs.push({ id: uid(), from:'You', email: to, subject: f('subject').value || '(no subject)', body: f('body').value, date: Date.now(), unread:false, folder:'sent' });
        saveMail(); D.folder = 'sent'; D.cur = null; renderList(); renderRead();
        notify('Mail', 'Message sent (saved to Sent on this device)', 'mail');
      };
      f('to').focus();
    }
    body.querySelector('[data-a="compose"]').onclick = () => compose();
    body.querySelectorAll('[data-f]').forEach(b => {
      if (b.tagName !== 'BUTTON') return;
    });
    body.querySelectorAll('.mail-side button[data-f]').forEach(b => b.onclick = () => { D.folder = b.dataset.f; D.cur = null; renderList(); renderRead(); });
    renderList(); renderRead();
  },
});

// ---------- Calendar ----------
registerApp('calendar', {
  name:'Calendar', width:820, height:580, single:true,
  render(body, win) {
    const D = win.data;
    const now = new Date();
    D.y = now.getFullYear(); D.m = now.getMonth();
    D.events = loadJSON('dayo_calendar', {});
    body.innerHTML = `<div class="cal-wrap">
      <div class="cal-head">
        <button class="tbtn" data-a="prev">${I.chevL}</button>
        <h2></h2>
        <button class="tbtn" data-a="today">Today</button>
        <button class="tbtn" data-a="next">${I.chevR}</button>
        <button class="tbtn" data-a="add">${I.plus} Event</button>
      </div>
      <div class="cal-grid"></div></div>`;
    const grid = body.querySelector('.cal-grid');
    const h2 = body.querySelector('h2');
    const key = (y, m, d) => `${y}-${pad2(m + 1)}-${pad2(d)}`;
    function render() {
      h2.textContent = new Date(D.y, D.m, 1).toLocaleDateString(undefined, { month:'long', year:'numeric' });
      const dows = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
      let html = dows.map(d => `<div class="cal-dow">${d}</div>`).join('');
      const first = new Date(D.y, D.m, 1).getDay();
      const days = new Date(D.y, D.m + 1, 0).getDate();
      const prevDays = new Date(D.y, D.m, 0).getDate();
      const t = new Date();
      for (let i = 0; i < 42; i++) {
        let dayNum, y = D.y, m = D.m, other = false;
        if (i < first) { dayNum = prevDays - first + i + 1; m = D.m - 1; other = true; }
        else if (i >= first + days) { dayNum = i - first - days + 1; m = D.m + 1; other = true; }
        else dayNum = i - first + 1;
        const dt = new Date(y, m, dayNum);
        const k = key(dt.getFullYear(), dt.getMonth(), dt.getDate());
        const isToday = dt.toDateString() === t.toDateString();
        const evs = D.events[k] || [];
        html += `<div class="cal-day ${other ? 'other' : ''} ${isToday ? 'today' : ''}" data-k="${k}">
          <span class="cd-num">${dt.getDate()}</span>${evs.slice(0, 3).map(e => `<div class="cal-ev">${esc(e.time ? e.time + ' ' : '')}${esc(e.title)}</div>`).join('')}</div>`;
      }
      grid.innerHTML = html;
      grid.querySelectorAll('.cal-day').forEach(c => c.onclick = () => addEvent(c.dataset.k));
    }
    function addEvent(k) {
      modalDialog({ title: 'New event on ' + k, label: 'Event title (use "10:30 Meeting" for a time)', value: '', okText: 'Add', onOk: v => {
        const mt = v.match(/^(\d{1,2}:\d{2})\s+(.*)$/);
        const ev = mt ? { time: mt[1], title: mt[2] } : { time: '', title: v };
        (D.events[k] = D.events[k] || []).push(ev);
        saveJSON('dayo_calendar', D.events); render();
      }});
    }
    body.querySelector('[data-a="prev"]').onclick = () => { D.m--; if (D.m < 0) { D.m = 11; D.y--; } render(); };
    body.querySelector('[data-a="next"]').onclick = () => { D.m++; if (D.m > 11) { D.m = 0; D.y++; } render(); };
    body.querySelector('[data-a="today"]').onclick = () => { const n = new Date(); D.y = n.getFullYear(); D.m = n.getMonth(); render(); };
    body.querySelector('[data-a="add"]').onclick = () => { const n = new Date(); addEvent(key(n.getFullYear(), n.getMonth(), n.getDate())); };
    render();
  },
});

// ---------- Clock (clock, stopwatch, timer) ----------
registerApp('clock', {
  name:'Clock', width:420, height:500, single:true,
  render(body, win) {
    const D = win.data;
    D.tab = 'clock'; D.sw = 0; D.swRun = false; D.swStart = 0; D.tmLeft = 0; D.tmRun = false; D.tmEnd = 0; D.iv = null;
    body.innerHTML = `<div class="clock-wrap">
      <div class="clock-tabs seg">
        <button data-t="clock" class="active">Clock</button><button data-t="stopwatch">Stopwatch</button><button data-t="timer">Timer</button></div>
      <div class="clock-body"></div></div>`;
    const bodyEl = body.querySelector('.clock-body');
    function fmtMs(ms) { const s = Math.floor(ms / 1000); return `${pad2(Math.floor(s / 3600))}:${pad2(Math.floor(s % 3600 / 60))}:${pad2(s % 60)}`; }
    function render() {
      body.querySelectorAll('[data-t]').forEach(b => b.classList.toggle('active', b.dataset.t === D.tab));
      if (D.tab === 'clock') {
        const n = new Date();
        bodyEl.innerHTML = `<div class="clock-big">${fmtTime(n)}</div><div class="clock-sub">${fmtDateLong(n)}</div>`;
      } else if (D.tab === 'stopwatch') {
        bodyEl.innerHTML = `<div class="clock-big" data-live="sw">${fmtMs(D.sw)}</div>
          <div style="display:flex;gap:10px;"><button class="btn-primary" data-a="swgo">${D.swRun ? 'Pause' : 'Start'}</button><button class="btn-ghost" data-a="swreset">Reset</button></div>`;
        bodyEl.querySelector('[data-a="swgo"]').onclick = () => {
          if (D.swRun) { D.sw += Date.now() - D.swStart; D.swRun = false; } else { D.swStart = Date.now(); D.swRun = true; }
          render();
        };
        bodyEl.querySelector('[data-a="swreset"]').onclick = () => { D.sw = 0; D.swRun = false; render(); };
      } else {
        const left = D.tmRun ? Math.max(0, D.tmEnd - Date.now()) : D.tmLeft;
        bodyEl.innerHTML = `<div class="clock-big" data-live="tm">${fmtMs(left)}</div>
          ${D.tmRun || D.tmLeft ? '' : `<div class="clock-inputs"><input type="number" min="0" value="5" data-f="h"> h <input type="number" min="0" max="59" value="0" data-f="m"> m <input type="number" min="0" max="59" value="0" data-f="s"> s</div>`}
          <div style="display:flex;gap:10px;"><button class="btn-primary" data-a="tmgo">${D.tmRun ? 'Pause' : 'Start'}</button><button class="btn-ghost" data-a="tmreset">Reset</button></div>`;
        bodyEl.querySelector('[data-a="tmgo"]').onclick = () => {
          if (D.tmRun) { D.tmLeft = Math.max(0, D.tmEnd - Date.now()); D.tmRun = false; }
          else {
            if (!D.tmLeft) {
              const h = +bodyEl.querySelector('[data-f="h"]').value || 0, m = +bodyEl.querySelector('[data-f="m"]').value || 0, s = +bodyEl.querySelector('[data-f="s"]').value || 0;
              D.tmLeft = (h * 3600 + m * 60 + s) * 1000;
              if (!D.tmLeft) return;
            }
            D.tmEnd = Date.now() + D.tmLeft; D.tmRun = true;
          }
          render();
        };
        bodyEl.querySelector('[data-a="tmreset"]').onclick = () => { D.tmRun = false; D.tmLeft = 0; render(); };
      }
    }
    body.querySelectorAll('[data-t]').forEach(b => b.onclick = () => { D.tab = b.dataset.t; render(); });
    D.iv = setInterval(() => {
      if (!body.isConnected) { clearInterval(D.iv); return; }
      if (D.tab === 'clock') { const el = bodyEl.querySelector('.clock-big'); if (el) el.textContent = fmtTime(new Date()); }
      if (D.tab === 'stopwatch' && D.swRun) { const el = bodyEl.querySelector('[data-live="sw"]'); if (el) el.textContent = fmtMs(D.sw + Date.now() - D.swStart); }
      if (D.tab === 'timer' && D.tmRun) {
        const left = Math.max(0, D.tmEnd - Date.now());
        const el = bodyEl.querySelector('[data-live="tm"]'); if (el) el.textContent = fmtMs(left);
        if (left === 0) { D.tmRun = false; D.tmLeft = 0; notify('Clock', 'Timer finished', 'clock'); render(); }
      }
    }, 250);
    win.data.onClose = () => clearInterval(D.iv);
    render();
  },
});

// ---------- Store ----------
const STORE_ITEMS = [
  { name:'Dayo Themes Pack', desc:'Extra wallpapers and accent colours.', icon:'paint' },
  { name:'Dayo Games', desc:'Small games to play in your browser.', icon:'files' },
  { name:'Dayo Sync', desc:'Keep notes in sync across devices (coming soon).', icon:'browser' },
];
registerApp('store', {
  name:'Store', width:760, height:540, single:true,
  render(body) {
    body.innerHTML = `<div class="store-wrap">
      <div class="store-hero"><h2>Dayo Store</h2><p>Your apps and themes. Everything here runs privately in your browser — no account needed.</p></div>
      <div class="store-grid">${STORE_ITEMS.map(s => `
        <div class="store-card"><span class="sc-ic">${appIcon(s.icon)}</span>
        <div style="flex:1;"><div class="sc-name">${esc(s.name)}</div><div class="sc-desc">${esc(s.desc)}</div></div>
        <button class="btn-ghost" data-n="${esc(s.name)}">Get</button></div>`).join('')}</div></div>`;
    body.querySelectorAll('[data-n]').forEach(b => b.onclick = () => notify('Dayo Store', `${b.dataset.n} will be available in a future update.`, 'store'));
  },
});
