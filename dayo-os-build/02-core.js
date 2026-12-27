
/* ================================================================
   Dayo OS — core: utils, icons, file system, settings, window
   manager, taskbar, Start menu, panels, boot/login/power.
   ================================================================ */

// ---------- Utilities ----------
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid = () => Math.random().toString(36).slice(2, 10);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const pad2 = n => String(n).padStart(2, '0');
function fmtTime(d) { d = d || new Date(); let h = d.getHours(); const m = pad2(d.getMinutes()); const ap = h >= 12 ? 'PM' : 'AM'; h = h % 12 || 12; return `${h}:${m} ${ap}`; }
function fmtDate(d) { d = d || new Date(); return `${d.getMonth()+1}/${d.getDate()}/${d.getFullYear()}`; }
function fmtDateLong(d) { d = d || new Date(); return d.toLocaleDateString(undefined, { weekday:'long', month:'long', day:'numeric', year:'numeric' }); }
function hexToRgba(hex, a) { const n = parseInt(hex.slice(1), 16); return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`; }

// ---------- Storage (safe localStorage) ----------
// The store is in memory and synced to the server for the signed-in account (see 00-auth.js).
// Nothing is written to localStorage, so data does not stay in plain text in the browser.
const store = {
  get(k) { return Object.prototype.hasOwnProperty.call(memStore, k) ? memStore[k] : null; },
  set(k, v) { memStore[k] = String(v); persist(k, memStore[k]); },
  del(k) { delete memStore[k]; persist(k, null); },
};
function loadJSON(k, fallback) { try { const v = store.get(k); return v ? JSON.parse(v) : fallback; } catch(e) { return fallback; } }
function saveJSON(k, v) { store.set(k, JSON.stringify(v)); }

// ---------- Icons ----------
const I = {
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  keyboard:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M6 14h.01M18 14h.01M9 14h6"/></svg>',
  wifi:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2.5 9a15 15 0 0 1 19 0M5.5 12.5a10 10 0 0 1 13 0M8.5 16a5 5 0 0 1 7 0"/><circle cx="12" cy="19" r="1.2" fill="currentColor" stroke="none"/></svg>',
  wifiOff:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2.5 9a15 15 0 0 1 6-3.4M21.5 9a15 15 0 0 0-6.4-3.2M5.5 12.5a10 10 0 0 1 3.2-2M18.5 12.5a10 10 0 0 0-3.4-2"/><circle cx="12" cy="19" r="1.2" fill="currentColor" stroke="none"/><path d="M3 3l18 18"/></svg>',
  bluetooth:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 8l10 8-5 4V4l5 4L7 16"/></svg>',
  moon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/></svg>',
  sun:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  volume:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/></svg>',
  volumeX:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M16 9l6 6M22 9l-6 6"/></svg>',
  bell:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 9a6 6 0 1 0-12 0c0 6-2.5 7-2.5 7h17S18 15 18 9"/><path d="M10 20a2.2 2.2 0 0 0 4 0"/></svg>',
  bellOff:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 9a6 6 0 1 0-12 0c0 6-2.5 7-2.5 7h17S18 15 18 9"/><path d="M10 20a2.2 2.2 0 0 0 4 0"/><path d="M3 3l18 18"/></svg>',
  x:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 5l14 14M19 5L5 19"/></svg>',
  minus:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 12h14"/></svg>',
  square:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="5" width="14" height="14" rx="1.5"/></svg>',
  restore:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="8" y="8" width="12" height="12" rx="1.5"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg>',
  power:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v8"/><path d="M6.3 6.5a8 8 0 1 0 11.4 0"/></svg>',
  user:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5"/></svg>',
  folder:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  file:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/></svg>',
  plus:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>',
  trash:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
  edit:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 3l4 4L8 20l-5 1 1-5z"/></svg>',
  save:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 3h12l4 4v14H5z"/><path d="M8 3v5h8V3M8 21v-7h8v7"/></svg>',
  play:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>',
  pause:'<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>',
  next:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 6l8 6-8 6z"/><rect x="16" y="6" width="2.5" height="12" rx="1"/></svg>',
  prev:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18 6l-8 6 8 6z"/><rect x="5.5" y="6" width="2.5" height="12" rx="1"/></svg>',
  refresh:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/></svg>',
  home:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/></svg>',
  back:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 5l-7 7 7 7"/></svg>',
  fwd:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 5l7 7-7 7"/></svg>',
  up:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 15l7-7 7 7"/></svg>',
  check:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M4 12.5l5 5L20 6.5"/></svg>',
  info:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="8" r="1.1" fill="currentColor" stroke="none"/></svg>',
  image:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-4 4 3 3-2 4 3"/></svg>',
  music:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/></svg>',
  grid:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>',
  list:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 6h13M8 12h13M8 18h13"/><circle cx="4" cy="6" r="1.2" fill="currentColor" stroke="none"/><circle cx="4" cy="12" r="1.2" fill="currentColor" stroke="none"/><circle cx="4" cy="18" r="1.2" fill="currentColor" stroke="none"/></svg>',
  lock:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  shield:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l8 3v6c0 4.5-3.2 7.7-8 9-4.8-1.3-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/></svg>',
  zap:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2L4 14h6l-1 8 9-12h-6z"/></svg>',
  globe:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg>',
  download:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 19h16"/></svg>',
  upload:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 15V3M7 8l5-5 5 5"/><path d="M4 19h16"/></svg>',
  copy:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
  eye:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3.5-6.5 10-6.5S22 12 22 12s-3.5 6.5-10 6.5S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  star:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-3-5.4 3 1.1-6L3.2 9.4l6.1-.8z"/></svg>',
  heart:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20.5S3.5 15.5 3.5 9.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8.5 2.5c0 6-8.5 11-8.5 11z"/></svg>',
  code:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/></svg>',
  mic:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
  camera:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 8h3l2-2.5h6L17 8h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/></svg>',
  print:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 8V3h10v5"/><rect x="4" y="8" width="16" height="8" rx="2"/><path d="M7 14h10v7H7z"/></svg>',
  share:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.2 10.8l7.6-3.6M8.2 13.2l7.6 3.6"/></svg>',
  monitor:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/></svg>',
  battery:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="8" width="18" height="8" rx="2"/><path d="M22 11v2"/></svg>',
  palette:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-.9-.7-1.3-.7-2.2 0-1 .8-1.6 1.9-1.6H17a4 4 0 0 0 4-4c0-4.7-4-8.5-9-8.5z"/><circle cx="7.5" cy="10.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="7.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="16.5" cy="10.5" r="1.1" fill="currentColor" stroke="none"/></svg>',
  bold:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M7 4h6a3.5 3.5 0 0 1 0 7H7zM7 11h7a3.5 3.5 0 0 1 0 7H7z"/></svg>',
  italic:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M10 4h7M7 20h7M14 4L10 20"/></svg>',
  underline:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M7 4v6a5 5 0 0 0 10 0V4M5 20h14"/></svg>',
  alignL:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M4 11h10M4 16h13"/></svg>',
  alignC:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M7 11h10M5 16h14"/></svg>',
  alignR:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M10 11h10M7 16h13"/></svg>',
  bullet:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4.5" cy="6" r="1.3" fill="currentColor" stroke="none"/><circle cx="4.5" cy="12" r="1.3" fill="currentColor" stroke="none"/><circle cx="4.5" cy="18" r="1.3" fill="currentColor" stroke="none"/></svg>',
  numbered:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 6h11M10 12h11M10 18h11"/><path d="M4 6h1v4M3 10h2M6 6H3M6 10H3M4 14v4M3 18h2M6 18H3"/></svg>',
  send:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 3L10 14M21 3l-7 18-4-7-7-4z"/></svg>',
  reply:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 10L4 15l5 5"/><path d="M4 15h9a7 7 0 0 1 7 7v1"/></svg>',
  stop:'<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
  flag:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 21V4"/><path d="M5 4h12l-2.5 4L17 12H5"/></svg>',
  timer:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/></svg>',
  eraser:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 20l-4-4L15 4l5 5-8 8H7z"/><path d="M13 6l5 5M4 20h16"/></svg>',
  brush:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 4l6 6-8.5 8.5a2.1 2.1 0 0 1-3 0L4 14a2.1 2.1 0 0 1 0-3z"/><path d="M12 6l6 6"/></svg>',
  fill:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l7 8-7 10-7-10z"/><path d="M5 11h14"/></svg>',
  terminal:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/></svg>',
  calc:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><circle cx="8.5" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="15.5" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="8.5" cy="16" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="16" r="1.1" fill="currentColor" stroke="none"/><circle cx="15.5" cy="16" r="1.1" fill="currentColor" stroke="none"/></svg>',
  mail:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>',
  calendar:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>',
  clock:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>',
  store:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8h12l-1 12H7z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/></svg>',
  note:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 4h14v12l-4 4H5z"/><path d="M15 20v-4h4"/><path d="M8 9h8M8 13h5"/></svg>',
  slides:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M7 12l3-3 3 2 4-4"/><path d="M12 16v3M8 21h8"/></svg>',
  tables:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 9h16M4 14h16M9.5 4v16M15 4v16"/></svg>',
  write:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/></svg>',
  files:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  pc:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/></svg>',
  bin:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
  browser:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg>',
  photos:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-4 4 3 3-2 4 3"/></svg>',
  settings:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/></svg>',
  video:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="6" width="13" height="12" rx="2"/><path d="M16 10l5-3v10l-5-3"/></svg>',
  game:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 8h10a5 5 0 0 1 5 5v1a3 3 0 0 1-5.4 1.8L15 14H9l-1.6 1.8A3 3 0 0 1 2 14v-1a5 5 0 0 1 5-5z"/><path d="M8 11v4M6 13h4"/><circle cx="16.5" cy="11.5" r=".9" fill="currentColor" stroke="none"/><circle cx="18.5" cy="14" r=".9" fill="currentColor" stroke="none"/></svg>',
  help:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5A2.5 2.5 0 1 1 12 12v1.5"/><circle cx="12" cy="17" r="1.1" fill="currentColor" stroke="none"/></svg>',
  about:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="8" r="1.1" fill="currentColor" stroke="none"/></svg>',
  maximize:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/></svg>',
  minimize:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3v5H3M16 3v5h5M8 21v-5H3M16 21v-5h5"/></svg>',
  more:'<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>',
  chevD:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>',
  chevR:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 6l6 6-6 6"/></svg>',
  chevL:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 6l-6 6 6 6"/></svg>',
  external:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 4h6v6M20 4L10 14"/><path d="M20 14v6H4V4h6"/></svg>',
  pin:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 21s-6-5.3-6-10a6 6 0 0 1 12 0c0 4.7-6 10-6 10z"/><circle cx="12" cy="11" r="2.2"/></svg>',
  key:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="8" cy="15" r="4.5"/><path d="M11 12l9-9M17 4l3 3M14 7l3 3"/></svg>',
  drive:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="8" width="18" height="8" rx="2"/><circle cx="7" cy="12" r="1" fill="currentColor" stroke="none"/><path d="M17 12h.01"/></svg>',
  cpu:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="10" y="10" width="4" height="4"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>',
  ram:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="8" width="18" height="8" rx="1.5"/><path d="M7 8V5M11 8V5M15 8V5M19 8V5M7 16v3M11 16v3M15 16v3M19 16v3"/></svg>',
  update:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/></svg>',
  fingerprint:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 11a3 3 0 0 1 3 3c0 2.5-.5 4.5-1.5 6M9 14c0 2.8-.6 5-1.7 6.5M6.5 10.5A6 6 0 0 1 18 10c.2 1.5.2 3 .1 4.5M4.6 13.5A9 9 0 0 1 19.5 9M12 17v4"/></svg>',
  gamepad:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 8h10a5 5 0 0 1 5 5v1a3 3 0 0 1-5.4 1.8L15 14H9l-1.6 1.8A3 3 0 0 1 2 14v-1a5 5 0 0 1 5-5z"/><path d="M8 11v4M6 13h4"/></svg>',
  sparkle:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/></svg>',
  book:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 5a2 2 0 0 1 2-2h14v16H6a2 2 0 0 0-2 2z"/><path d="M4 19a2 2 0 0 1 2-2h14"/></svg>',
  archive:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/></svg>',
  backup:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l7 3v5c0 4.5-3 7.6-7 9-4-1.4-7-4.5-7-9V6z"/><path d="M12 8v4l2.5 2.5"/></svg>',
  remote:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="8" y="3" width="8" height="18" rx="2"/><circle cx="12" cy="17" r="1.4"/><path d="M11 6h2"/></svg>',
  pdf:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 17c1.5 0 1.5-2 3-2s1.5 2 3 2"/></svg>',
  capture:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 8h3l2-2.5h6L17 8h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/></svg>',
  voice:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
  link:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg>',
  rewind:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5l-6 7 6 7M19 5l-6 7 6 7"/></svg>',
  game2:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 8h10a5 5 0 0 1 5 5v1a3 3 0 0 1-5.4 1.8L15 14H9l-1.6 1.8A3 3 0 0 1 2 14v-1a5 5 0 0 1 5-5z"/><path d="M8 11v4M6 13h4"/><circle cx="16.5" cy="11.5" r=".9" fill="currentColor" stroke="none"/><circle cx="18.5" cy="14" r=".9" fill="currentColor" stroke="none"/></svg>',
};

// App icons: gradient tile + white glyph (48x48)
function appIconSvg(c1, c2, glyph, gid) {
  return `<svg viewBox="0 0 48 48"><defs><linearGradient id="${gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${c1}"/><stop offset="1" stop-color="${c2}"/></linearGradient></defs><rect x="2" y="2" width="44" height="44" rx="12" fill="url(#${gid})"/><g transform="translate(12,12)" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${glyph}</g></svg>`;
}
const GLYPH = {
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" fill="#fff" stroke="none"/>',
  doc:'<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>',
  grid:'<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 9h16M4 14h16M9.5 4v16M15 4v16"/>',
  slides:'<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M7 12l3-3 3 2 4-4"/><path d="M12 16v3M8 21h8"/>',
  note:'<path d="M5 4h14v12l-4 4H5z"/><path d="M15 20v-4h4"/><path d="M8 9h8M8 13h5"/>',
  music:'<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
  photo:'<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-4 4 3 3-2 4 3"/>',
  gear:'<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/>',
  terminal:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
  calc:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><circle cx="8.5" cy="12" r="1.1" fill="#fff" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="#fff" stroke="none"/><circle cx="15.5" cy="12" r="1.1" fill="#fff" stroke="none"/><circle cx="8.5" cy="16" r="1.1" fill="#fff" stroke="none"/><circle cx="12" cy="16" r="1.1" fill="#fff" stroke="none"/><circle cx="15.5" cy="16" r="1.1" fill="#fff" stroke="none"/>',
  paint:'<path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-.9-.7-1.3-.7-2.2 0-1 .8-1.6 1.9-1.6H17a4 4 0 0 0 4-4c0-4.7-4-8.5-9-8.5z"/><circle cx="7.5" cy="10.5" r="1.1" fill="#fff" stroke="none"/><circle cx="12" cy="7.5" r="1.1" fill="#fff" stroke="none"/><circle cx="16.5" cy="10.5" r="1.1" fill="#fff" stroke="none"/>',
  globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  bag:'<path d="M6 8h12l-1 12H7z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  monitor:'<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/>',
  trash:'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
  video:'<rect x="3" y="6" width="13" height="12" rx="2"/><path d="M16 10l5-3v10l-5-3"/>',
};
const APP_ICONS = {
  files:   appIconSvg('#60a5fa','#2563eb', GLYPH.folder, 'g_files'),
  write:   appIconSvg('#818cf8','#4338ca', GLYPH.doc, 'g_write'),
  tables:  appIconSvg('#4ade80','#15803d', GLYPH.grid, 'g_tables'),
  slides:  appIconSvg('#fb923c','#ea580c', GLYPH.slides, 'g_slides'),
  notes:   appIconSvg('#fbbf24','#d97706', GLYPH.note, 'g_notes'),
  music:   appIconSvg('#f472b6','#a855f7', GLYPH.music, 'g_music'),
  photos:  appIconSvg('#2dd4bf','#0e7490', GLYPH.photo, 'g_photos'),
  settings:appIconSvg('#9ca3af','#4b5563', GLYPH.gear, 'g_settings'),
  terminal:appIconSvg('#4b5563','#111827', GLYPH.terminal, 'g_terminal'),
  calculator:appIconSvg('#38bdf8','#0369a1', GLYPH.calc, 'g_calc'),
  paint:   appIconSvg('#fb7185','#be123c', GLYPH.paint, 'g_paint'),
  browser: appIconSvg('#7dd3fc','#0284c7', GLYPH.globe, 'g_browser'),
  calendar:appIconSvg('#f87171','#b91c1c', GLYPH.calendar, 'g_calendar'),
  mail:    appIconSvg('#a78bfa','#6d28d9', GLYPH.mail, 'g_mail'),
  store:   appIconSvg('#34d399','#047857', GLYPH.bag, 'g_store'),
  clock:   appIconSvg('#818cf8','#3730a3', GLYPH.clock, 'g_clock'),
  pc:      appIconSvg('#60a5fa','#1e40af', GLYPH.monitor, 'g_pc'),
  bin:     appIconSvg('#9ca3af','#6b7280', GLYPH.trash, 'g_bin'),
  videos:  appIconSvg('#f87171','#7c3aed', GLYPH.video, 'g_videos'),
};
let appCustomIcons = loadJSON('dayo_appicons', {}) || {};
function appIcon(id) {
  const c = appCustomIcons[id];
  if (typeof c === 'string' && c.length < 950000 && /^data:image\/(png|jpeg|webp|gif);base64,[a-z0-9+/=]+$/i.test(c)) {
    return `<img class="app-custom-icon" alt="" src="${c}">`;
  }
  return APP_ICONS[id] || APP_ICONS.files;
}
const LOGO_TEMPLATE = `<svg viewBox="0 0 256 256" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Dayo OS logo"><defs><linearGradient id="dlBg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e6edf8"/></linearGradient><linearGradient id="dlD" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="0.5" stop-color="#2563eb"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs><rect width="256" height="256" rx="56" fill="url(#dlBg)"/><path fill="url(#dlD)" fill-rule="evenodd" d="M70 50 H148 C198 50 206 96 206 128 C206 160 198 206 148 206 H70 Z M100 82 V174 H144 C168 174 176 152 176 128 C176 104 168 82 144 82 Z"/><path fill="#ffffff" opacity="0.3" d="M100 82 H144 C168 82 176 104 176 128 C170 112 160 110 144 110 H100 Z"/></svg>`;
// Each copy of the logo gets its own gradient ids. Duplicate ids break gradients when one copy is hidden.
let _logoN = 0;
function logoSvg() { const n = ++_logoN; return LOGO_TEMPLATE.split('dlBg').join('dlBg' + n).split('dlD').join('dlD' + n); }

// ---------- Virtual file system ----------
const WELCOME_TEXT = `Welcome to Dayo OS!

Dayo OS is your own free operating system — laid out like Windows,
with a Start menu in the corner, a taskbar along the bottom, and
windows that snap to the side. If you can use Windows, you can use
Dayo OS.

Things to try:
  • Open Files and look around your folders
  • Write a document in Write, then save it
  • Make a spreadsheet in Tables
  • Open Terminal and type "help"
  • Change the theme and accent colour in Settings
  • Press the Windows key (or Ctrl+Esc) for the Start menu
  • Drag a window to the left or right edge to snap it

No account. No tracking. Your files stay on this device.

— The Dayo OS team`;

const ART = {
  sunrise: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"><defs><linearGradient id="s1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff9a56"/><stop offset=".55" stop-color="#ff5e7a"/><stop offset="1" stop-color="#7b2d8e"/></linearGradient><linearGradient id="w1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff7a6b"/><stop offset="1" stop-color="#3b2d6e"/></linearGradient></defs><rect width="800" height="320" fill="url(#s1)"/><circle cx="400" cy="300" r="70" fill="#ffd166"/><path d="M0 320 L140 200 L260 320 Z" fill="#5b2a6e"/><path d="M180 320 L330 180 L480 320 Z" fill="#47205c"/><path d="M430 320 L580 210 L720 320 Z" fill="#5b2a6e"/><path d="M620 320 L800 230 L800 320 Z" fill="#47205c"/><rect y="320" width="800" height="180" fill="url(#w1)"/><rect x="360" y="330" width="80" height="150" fill="#ffd166" opacity=".25"/><path d="M0 360h800M0 400h800M0 440h800" stroke="#ffffff" stroke-opacity=".12" stroke-width="3"/></svg>`,
  mountains: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"><defs><linearGradient id="s2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#e0f2fe"/></linearGradient><linearGradient id="w2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#0369a1"/></linearGradient></defs><rect width="800" height="330" fill="url(#s2)"/><circle cx="640" cy="90" r="46" fill="#fef9c3"/><path d="M0 330 L180 130 L330 330 Z" fill="#475569"/><path d="M180 130 L230 180 L200 195 L175 175 L150 195 L130 180 Z" fill="#f8fafc"/><path d="M220 330 L420 90 L620 330 Z" fill="#334155"/><path d="M420 90 L480 150 L450 168 L420 145 L395 168 L365 150 Z" fill="#f8fafc"/><path d="M520 330 L680 170 L800 330 Z" fill="#475569"/><path d="M680 170 L720 210 L695 222 L672 205 L652 222 L632 210 Z" fill="#f8fafc"/><rect y="330" width="800" height="170" fill="url(#w2)"/><path d="M0 360h800M0 400h800M0 440h800" stroke="#ffffff" stroke-opacity=".18" stroke-width="3"/></svg>`,
  ocean: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"><defs><linearGradient id="s3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b1e3a"/><stop offset="1" stop-color="#155e75"/></linearGradient><linearGradient id="w3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0e7490"/><stop offset="1" stop-color="#082f49"/></linearGradient></defs><rect width="800" height="300" fill="url(#s3)"/><circle cx="150" cy="90" r="34" fill="#e2e8f0"/><circle cx="138" cy="82" r="30" fill="#0b1e3a" opacity=".85"/><g fill="#ffffff"><circle cx="300" cy="70" r="2.5"/><circle cx="420" cy="120" r="2"/><circle cx="540" cy="60" r="2.5"/><circle cx="660" cy="140" r="2"/><circle cx="730" cy="80" r="2.5"/><circle cx="240" cy="150" r="2"/><circle cx="480" cy="180" r="2"/></g><path d="M0 300 Q100 270 200 300 T400 300 T600 300 T800 300 V500 H0 Z" fill="url(#w3)"/><path d="M0 340 Q100 315 200 340 T400 340 T600 340 T800 340" fill="none" stroke="#67e8f9" stroke-width="3" opacity=".5"/><path d="M0 390 Q100 368 200 390 T400 390 T600 390 T800 390" fill="none" stroke="#67e8f9" stroke-width="3" opacity=".3"/><path d="M0 440 Q100 420 200 440 T400 440 T600 440 T800 440" fill="none" stroke="#67e8f9" stroke-width="3" opacity=".2"/></svg>`,
};

function defaultFS() {
  const now = Date.now();
  const f = (ext, content) => ({ type:'file', ext, content, modified: now });
  const d = children => ({ type:'folder', children });
  return d({
    'Desktop': d({}),
    'Documents': d({
      'Welcome to Dayo OS.txt': f('txt', WELCOME_TEXT),
      'My Ideas.txt': f('txt', 'Ideas for Dayo OS:\n\n1. \n2. \n3. \n'),
      'Budget.csv': f('csv', 'Item,Cost\nGroceries,2500\nTransport,800\nInternet,1299\nSchool supplies,650\n'),
    }),
    'Pictures': d({
      'Sunrise.svg': f('svg', ART.sunrise),
      'Mountains.svg': f('svg', ART.mountains),
      'Ocean.svg': f('svg', ART.ocean),
    }),
    'Music': d({}),
    'Downloads': d({}),
    'Videos': d({}),
    'Recycle Bin': d({}),
  });
}
let FS = loadJSON('dayo_fs', null) || defaultFS();
function fsSave() { saveJSON('dayo_fs', FS); }
function fsNode(path) { let n = FS; for (const p of path) { if (!n || n.type !== 'folder' || !n.children[p]) return null; n = n.children[p]; } return n; }
function fsList(path) { const n = fsNode(path); if (!n || n.type !== 'folder') return []; return Object.entries(n.children).map(([name, node]) => ({ name, ...node })); }
function fsParent(path) { return fsNode(path.slice(0, -1)); }
function fsWrite(path, node) { const p = fsParent(path); if (p) { const name = typeof sanitizeFilename === 'function' ? sanitizeFilename(path[path.length-1]) : path[path.length-1]; p.children[name] = node; fsSave(); } }
function fsDelete(path) {
  const p = fsParent(path); if (!p) return;
  const name = path[path.length-1];
  const node = p.children[name]; if (!node) return;
  delete p.children[name];
  if (path[0] !== 'Recycle Bin' && FS.children['Recycle Bin']) {
    let unique = name, i = 2;
    while (FS.children['Recycle Bin'].children[unique]) unique = `${name} (${i++})`;
    FS.children['Recycle Bin'].children[unique] = node;
  }
  fsSave();
}
function fsExists(path) { return !!fsNode(path); }
function fsSize(node) {
  if (!node) return 0;
  if (node.type === 'file') return (node.content || '').length;
  return Object.values(node.children || {}).reduce((a, c) => a + fsSize(c), 0);
}
function fmtSize(n) { if (n < 1024) return n + ' B'; if (n < 1048576) return (n/1024).toFixed(1) + ' KB'; return (n/1048576).toFixed(1) + ' MB'; }

// ---------- Settings ----------
const DEFAULT_SETTINGS = {
  theme:'light', accent:'#087bff', wallpaper:'dayo-blue', preset:'pure-light',
  taskbarPos:'bottom', taskbarSize:'medium', dockPos:'bottom', dockSize:'standard',
  brightness:100, volume:80, wifi:true, bluetooth:false, focus:false, nightlight:false,
};
let settings = Object.assign({}, DEFAULT_SETTINGS, loadJSON('dayo_settings', {}));
const ACCENTS = ['#087bff','#2563eb','#7c3aed','#a34bff','#db2777','#dc2626','#0f766e','#b45309'];
const WALLPAPERS = [
  { id:'aurora', name:'Aurora' }, { id:'dayo-blue', name:'Dayo Blue' }, { id:'sunset', name:'Sunset' }, { id:'forest', name:'Forest' },
  { id:'midnight', name:'Midnight' }, { id:'bloom', name:'Bloom' }, { id:'ocean', name:'Ocean' },
  { id:'grape', name:'Grape' }, { id:'mono', name:'Mono' },
];
const PRESETS = [
  { id:'midnight-glass', name:'Midnight Glass', desc:'Deep midnight surfaces with electric blue and cyan glass.', theme:'dark', accent:'#087bff', wallpaper:'aurora', tokens:{ primary:'#087bff', secondary:'#35d8ff', accent:'#a34bff', background:'#05091b', surface:'#0a1020', window:'#081226', border:'#94c5ff', text:'#f4f7ff', muted:'#a8b3c7', success:'#22c55e', warning:'#f59e0b', error:'#ef4444' } },
  { id:'pure-light', name:'Pure Light', desc:'Bright, clean surfaces with the Dayo blue accent.', theme:'light', accent:'#087bff', wallpaper:'dayo-blue', tokens:{ primary:'#087bff', secondary:'#38bdf8', accent:'#7c3aed', background:'#eef4ff', surface:'#ffffff', window:'#ffffff', border:'#101828', text:'#101828', muted:'#667085', success:'#16a34a', warning:'#b45309', error:'#dc2626' } },
  { id:'cyber-neon', name:'Cyber Neon', desc:'Near-black canvas, cyan glow, violet highlights.', theme:'dark', accent:'#087bff', wallpaper:'aurora', tokens:{ primary:'#087bff', secondary:'#35d8ff', accent:'#a34bff', background:'#020617', surface:'#020617', window:'#030712', border:'#35d8ff', text:'#eefcff', muted:'#9be8ff', success:'#22c55e', warning:'#f59e0b', error:'#ff4d6d' } },
  { id:'crystal', name:'Crystal Blue', desc:'Frosted translucent whites and icy blues.', theme:'light', accent:'#0891b2', wallpaper:'bloom', tokens:{ primary:'#0891b2', secondary:'#35d8ff', accent:'#a34bff', background:'#dbeafe', surface:'#ffffff', window:'#ffffff', border:'#bcd7f5', text:'#172554', muted:'#536a8a', success:'#16a34a', warning:'#b45309', error:'#dc2626' } },
  { id:'violet-dreams', name:'Violet Dreams', desc:'Rich violet plum with magenta-pink energy.', theme:'dark', accent:'#a34bff', wallpaper:'grape', tokens:{ primary:'#a34bff', secondary:'#ff71ce', accent:'#35d8ff', background:'#1d1035', surface:'#241243', window:'#2a1450', border:'#d8b4fe', text:'#fff5ff', muted:'#d8b4fe', success:'#4ade80', warning:'#fbbf24', error:'#f87171' } },
  { id:'minimal-pro', name:'Minimal Pro', desc:'Quiet neutrals and restrained contrast for focus.', theme:'light', accent:'#334155', wallpaper:'mono', tokens:{ primary:'#334155', secondary:'#64748b', accent:'#0f172a', background:'#f8fafc', surface:'#ffffff', window:'#f9fafb', border:'#111827', text:'#111827', muted:'#6b7280', success:'#16a34a', warning:'#b45309', error:'#dc2626' } },
  { id:'aurora', name:'Aurora', desc:'Northern-light teals and cyans over deep navy.', theme:'dark', accent:'#35d8ff', wallpaper:'aurora', tokens:{ primary:'#35d8ff', secondary:'#5eead4', accent:'#a34bff', background:'#05091b', surface:'#081426', window:'#0b1e3a', border:'#35d8ff', text:'#f0fdff', muted:'#a5f3fc', success:'#34d399', warning:'#fbbf24', error:'#fb7185' } },
  { id:'retro-wave', name:'Retro Wave', desc:'Synthwave magenta and violet on dark plum.', theme:'dark', accent:'#a34bff', wallpaper:'grape', tokens:{ primary:'#ff71ce', secondary:'#a34bff', accent:'#35d8ff', background:'#12061f', surface:'#1d1035', window:'#1d1035', border:'#ff71ce', text:'#fff5ff', muted:'#e9b8ff', success:'#4ade80', warning:'#f59e0b', error:'#f87171' } },
  { id:'deep-space', name:'Deep Space', desc:'Calm indigo depths with soft starlight accents.', theme:'dark', accent:'#6366f1', wallpaper:'midnight', tokens:{ primary:'#6366f1', secondary:'#22d3ee', accent:'#818cf8', background:'#020617', surface:'#0f172a', window:'#0b1120', border:'#94a3b8', text:'#e2e8f0', muted:'#94a3b8', success:'#22c55e', warning:'#f59e0b', error:'#ef4444' } },
  { id:'ocean-breeze', name:'Ocean Breeze', desc:'Sea-glass teals and sky blues, cool and airy.', theme:'dark', accent:'#0ea5e9', wallpaper:'ocean', tokens:{ primary:'#0ea5e9', secondary:'#2dd4bf', accent:'#38bdf8', background:'#082f49', surface:'#0c3a5b', window:'#06283d', border:'#2dd4bf', text:'#ecfeff', muted:'#a5f3fc', success:'#34d399', warning:'#fbbf24', error:'#fb7185' } },
];
const PRESET_IDS = PRESETS.map(p => p.id);
function applySettings() {
  const root = document.documentElement;
  if (!PRESET_IDS.includes(settings.preset) && settings.preset !== 'custom') settings.preset = settings.theme === 'dark' ? 'midnight-glass' : 'pure-light';
  if (!/^#[0-9a-f]{6}$/i.test(settings.accent || '')) settings.accent = '#087bff';
  root.dataset.theme = settings.theme;
  root.dataset.preset = settings.preset;
  document.body.dataset.taskbarPos = settings.taskbarPos;
  document.body.dataset.preset = settings.preset;
  root.style.setProperty('--accent', settings.accent);
  root.style.setProperty('--accent-soft', hexToRgba(settings.accent, 0.14));
  const sizes = { small:[40,32], medium:[48,38], large:[58,46] };
  const [tbh, tbi] = sizes[settings.taskbarSize] || sizes.medium;
  root.style.setProperty('--tb-h', tbh + 'px');
  root.style.setProperty('--tb-icon', tbi + 'px');
  const wp = 'wallpaper-' + settings.wallpaper;
  $('#wallpaper').className = wp;
  $('#login-wallpaper').className = 'login-wallpaper ' + wp;
  $('#lock-wallpaper').className = 'lock-wallpaper ' + wp;
  $('#brightness-overlay').style.opacity = ((100 - settings.brightness) / 100 * 0.85).toFixed(2);
  $('#nightlight-overlay').style.opacity = settings.nightlight ? '1' : '0';
  if (AudioBus.gain) AudioBus.gain.gain.value = settings.volume / 100;
  saveJSON('dayo_settings', settings);
}

// ---------- Audio bus (shared volume) ----------
const AudioBus = {
  ctx: null, gain: null,
  ensure() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
      this.gain = this.ctx.createGain();
      this.gain.gain.value = settings.volume / 100;
      this.gain.connect(this.ctx.destination);
    }
    if (this.ctx.state === 'suspended') this.ctx.resume();
    return this.ctx;
  },
};

// ---------- Notifications ----------
let notifications = (loadJSON('dayo_notifications', []) || [])
  .filter(n => n && typeof n.title === 'string' && typeof n.body === 'string')
  .slice(0, 30);
function saveNotifications() { saveJSON('dayo_notifications', notifications.slice(0, 30)); updateTrayBadge(); }
function updateTrayBadge() {
  const badge = $('#tray-badge');
  if (!badge) return;
  const unread = notifications.filter(n => !n.read).length;
  badge.textContent = unread > 9 ? '9+' : String(unread);
  badge.classList.toggle('show', unread > 0);
}
function syncNotifDnd() {
  const btn = $('#notif-dnd');
  if (btn) { btn.textContent = settings.focus ? 'Do Not Disturb on' : 'Do Not Disturb'; btn.setAttribute('aria-pressed', settings.focus ? 'true' : 'false'); }
}
function notify(title, body, appId) {
  const n = { id: uid(), title, body, appId: appId || 'settings', time: Date.now() };
  notifications.unshift(n);
  notifications = notifications.slice(0, 30);
  saveNotifications();
  renderNotifs();
  // Focus assist doubles as Do Not Disturb: history is kept, the toast is not shown.
  if (settings.focus) return;
  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.innerHTML = `<span class="t-ic">${appIcon(n.appId)}</span><div><div class="t-title">${esc(title)}</div><div class="t-body">${esc(body)}</div></div>`;
  toast.onclick = () => { openApp(n.appId); dismiss(); };
  $('#toasts').appendChild(toast);
  if (settings.notifSound === true || settings.notifSound === 'on' || settings.notifSound === 'true') {
    try {
      const ctx = AudioBus.ensure();
      if (ctx) {
        const osc = ctx.createOscillator(), gain = ctx.createGain();
        osc.type = 'sine'; osc.frequency.value = 880;
        gain.gain.setValueAtTime(0.0001, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.08, ctx.currentTime + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.18);
        osc.connect(gain); gain.connect(AudioBus.gain); osc.start(); osc.stop(ctx.currentTime + 0.2);
      }
    } catch (e) { /* sound is optional */ }
  }
  const dismiss = () => { toast.classList.add('out'); setTimeout(() => toast.remove(), 320); };
  setTimeout(dismiss, 5200);
}
function renderNotifs() {
  syncNotifDnd();
  const list = $('#notif-list');
  if (!notifications.length) { list.innerHTML = '<div class="notif-empty">No notifications</div>'; return; }
  list.innerHTML = notifications.map(n => `
    <div class="notif-item"><span class="n-ic">${appIcon(n.appId)}</span>
      <div><div class="n-title">${esc(n.title)}</div><div class="n-body">${esc(n.body)}</div>
      <div class="n-time">${new Date(n.time).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'})}</div></div></div>`).join('');
}

// ---------- Context menu ----------
function showContextMenu(x, y, items) {
  const cm = $('#context-menu');
  cm.innerHTML = items.map((it, i) => {
    if (it.sep) return '<div class="cm-sep"></div>';
    if (it.head) return `<div class="cm-head">${esc(it.head)}</div>`;
    return `<button data-i="${i}" class="${it.danger ? 'cm-danger' : ''}">${it.icon || ''}<span>${esc(it.label)}</span></button>`;
  }).join('');
  cm.classList.remove('hidden');
  const r = cm.getBoundingClientRect();
  cm.style.left = clamp(x, 4, innerWidth - r.width - 4) + 'px';
  cm.style.top = clamp(y, 4, innerHeight - r.height - 4) + 'px';
  cm.querySelectorAll('button').forEach(b => b.onclick = () => { hideContextMenu(); items[+b.dataset.i].action && items[+b.dataset.i].action(); });
}
function hideContextMenu() { $('#context-menu').classList.add('hidden'); }

// ---------- Recent files ----------
let recentFiles = loadJSON('dayo_recent', []);
function addRecent(name, appId, opts) {
  recentFiles = recentFiles.filter(r => !(r.name === name && r.appId === appId));
  recentFiles.unshift({ name, appId, opts: opts || {}, time: Date.now() });
  recentFiles = recentFiles.slice(0, 6);
  saveJSON('dayo_recent', recentFiles);
}

// ---------- App registry ----------
const APPS = {};
const PINNED = ['files','write','tables','slides','notes','browser','music','photos','paint','terminal','calculator','calendar','mail','store','clock','settings','themestudio'];
function registerApp(id, def) { APPS[id] = Object.assign({ id, name:id, width:760, height:520, single:false }, def); }
function openApp(appId, opts) { return WM.open(appId, opts || {}); }

// ---------- Window manager ----------
const WM = {
  wins: new Map(), z: 10, active: null, cascade: 0,
  open(appId, opts) {
    const app = APPS[appId];
    if (!app) return null;
    if (app.single) {
      // A window that is closing (its close animation is still running) is not reused; it is about to go.
      const ex = [...this.wins.values()].find(w => w.appId === appId && !w.closing);
      if (ex) { this.focus(ex.id); if (opts && (opts.file || opts.page) && ex.openFile) ex.openFile(opts); return ex; }
    }
    const id = uid();
    const el = document.createElement('div');
    el.className = 'window'; el.dataset.id = id;
    let w = Math.min(opts.width || app.width, innerWidth - 24);
    let h = Math.min(opts.height || app.height, innerHeight - 70);
    const off = (this.cascade++ % 7) * 30;
    let x = clamp((innerWidth - w) / 2 + off - 50, 6, Math.max(6, innerWidth - w - 6));
    let y = clamp((innerHeight - h) / 2 + off - 50, 6, Math.max(6, innerHeight - h - 6));
    // Restore the last free-floating geometry for this app, clamped to the visible desktop.
    if (opts.x == null && opts.y == null && !opts.width && !opts.height) {
      const saved = (loadJSON('dayo_wingeom', {}) || {})[appId];
      if (saved && isFinite(saved.w) && isFinite(saved.h)) {
        w = clamp(saved.w, Math.min(300, innerWidth - 12), innerWidth - 12);
        h = clamp(saved.h, Math.min(190, innerHeight - 60), innerHeight - 60);
        x = clamp(saved.x || 6, 6, Math.max(6, innerWidth - w - 6));
        y = clamp(saved.y || 6, 6, Math.max(6, innerHeight - h - 6));
      }
    }
    if (opts.x != null) x = opts.x; if (opts.y != null) y = opts.y;
    el.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px;z-index:${++this.z};`;
    el.innerHTML = `
      <div class="titlebar">
        <span class="win-icon">${appIcon(appId)}</span>
        <span class="win-title">${esc(opts.title || app.name)}</span>
        <div class="win-controls">
          <button class="wc-min" title="Minimize">${I.minus}</button>
          <button class="wc-max" title="Maximize">${I.square}</button>
          <button class="wc-close" title="Close">${I.x}</button>
        </div>
      </div>
      <div class="content"></div>`;
    ['n','s','e','w','ne','nw','se','sw'].forEach(d => { const hd = document.createElement('div'); hd.className = 'rh rh-' + d; hd.dataset.dir = d; el.appendChild(hd); });
    $('#windows').appendChild(el);
    const win = {
      id, appId, el, title: opts.title || app.name,
      minimized:false, maximized:false, prevRect:null, snapped:null, data:{},
      content: el.querySelector('.content'),
      setTitle(t) { this.title = t; el.querySelector('.win-title').textContent = t; },
      close() { WM.close(id); }, minimize() { WM.minimize(id); },
      toggleMax() { WM.toggleMax(id); }, focus() { WM.focus(id); },
      openFile(o) { if (this._openFile) this._openFile(o); },
    };
    this.wins.set(id, win);
    el.querySelector('.wc-close').onclick = () => this.close(id);
    el.querySelector('.wc-min').onclick = () => this.minimize(id);
    el.querySelector('.wc-max').onclick = () => this.toggleMax(id);
    el.querySelector('.titlebar').addEventListener('mousedown', e => { if (e.target.closest('.win-controls')) return; this.startDrag(e, win); });
    el.querySelector('.titlebar').addEventListener('dblclick', e => { if (!e.target.closest('.win-controls')) this.toggleMax(id); });
    el.querySelectorAll('.rh').forEach(hd => hd.addEventListener('mousedown', e => this.startResize(e, win, hd.dataset.dir)));
    el.addEventListener('mousedown', () => this.focus(id), true);
    this.renderTaskbar();
    this.focus(id);
    // Error boundary: an app that throws while opening shows a recovery panel. It never leaves a half-built window.
    try {
      app.render(win.content, win, opts);
    } catch (err) {
      if (typeof DAYO_LOG !== 'undefined') DAYO_LOG.record('app crashed while opening', err, { appId });
      win.crashed = true;
      win.content.innerHTML = `<div class="app-crash" role="alert" style="padding:22px;font-size:14px;line-height:1.5">
        <b>${esc(app.name || appId)} could not open.</b>
        <div style="opacity:.75;margin:6px 0 14px;word-break:break-word">${esc(String((err && err.message) || err).slice(0, 300))}</div>
        <div style="font-size:12px;opacity:.7;margin-bottom:14px">The error was logged. Restart the app, or close it. Your saved data is not affected.</div>
        <button class="bk-btn bk-primary" data-crash-restart>Restart app</button>
        <button class="bk-btn" data-crash-close style="margin-left:8px">Close</button>
      </div>`;
      win.content.querySelector('[data-crash-restart]').onclick = () => { this.close(id); openApp(appId, opts); };
      win.content.querySelector('[data-crash-close]').onclick = () => this.close(id);
    }
    return win;
  },
  focus(id) {
    const win = this.wins.get(id); if (!win) return;
    if (win.minimized) { win.minimized = false; win.el.style.display = ''; }
    win.el.style.zIndex = ++this.z;
    this.active = id;
    this.wins.forEach(w => w.el.classList.toggle('inactive', w.id !== id));
    this.renderTaskbar();
  },
  close(id) {
    const win = this.wins.get(id); if (!win) return;
    if (win.data.onClose) win.data.onClose();
    // Remember free-floating geometry per app (not maximized/snapped states).
    if (!win.maximized && !win.snapped) {
      const geom = loadJSON('dayo_wingeom', {}) || {};
      geom[win.appId] = { x: win.el.offsetLeft, y: win.el.offsetTop, w: win.el.offsetWidth, h: win.el.offsetHeight };
      saveJSON('dayo_wingeom', geom);
    }
    this.wins.delete(id);
    const instant = typeof motionReduced === 'function' && motionReduced();
    win.closing = true;
    if (instant) win.el.remove();
    else { win.el.classList.add('closing'); setTimeout(() => win.el.remove(), 170); }
    if (this.active === id) {
      const rest = [...this.wins.values()].filter(w => !w.minimized);
      this.active = rest.length ? rest[rest.length-1].id : null;
      if (this.active) this.focus(this.active);
    }
    this.renderTaskbar();
  },
  minimize(id) {
    const win = this.wins.get(id); if (!win) return;
    win.minimized = true; win.el.style.display = 'none';
    if (this.active === id) {
      const rest = [...this.wins.values()].filter(w => !w.minimized);
      this.active = rest.length ? rest[rest.length-1].id : null;
      if (this.active) this.focus(this.active);
    }
    this.renderTaskbar();
  },
  toggleMax(id) {
    const win = this.wins.get(id); if (!win) return;
    const el = win.el;
    if (win.maximized) {
      const r = win.prevRect || { x:80, y:60, w:760, h:520 };
      el.style.cssText = `left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;z-index:${el.style.zIndex};`;
      el.classList.remove('maximized');
      win.maximized = false; win.snapped = null;
      el.querySelector('.wc-max').innerHTML = I.square;
    } else {
      win.prevRect = { x:el.offsetLeft, y:el.offsetTop, w:el.offsetWidth, h:el.offsetHeight };
      const tb = settings.taskbarPos === 'bottom' ? 0 : 0;
      el.style.cssText = `left:0;top:0;width:${innerWidth}px;height:${innerHeight - (settings.taskbarPos==='bottom' ? parseInt(getComputedStyle(document.documentElement).getPropertyValue('--tb-h')) : 0)}px;z-index:${el.style.zIndex};`;
      el.classList.add('maximized');
      win.maximized = true; win.snapped = null;
      el.querySelector('.wc-max').innerHTML = I.restore;
    }
    this.focus(id);
  },
  snap(id, side) {
    const win = this.wins.get(id); if (!win) return;
    const el = win.el;
    if (!win.prevRect) win.prevRect = { x:el.offsetLeft, y:el.offsetTop, w:el.offsetWidth, h:el.offsetHeight };
    const tbH = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--tb-h'));
    const tbW = settings.taskbarPos === 'left' || settings.taskbarPos === 'right' ? tbH : 0;
    const availW = innerWidth - tbW, availH = innerHeight - (settings.taskbarPos === 'bottom' ? tbH : 0);
    const x0 = settings.taskbarPos === 'left' ? tbH : 0;
    if (side === 'left') el.style.cssText = `left:${x0}px;top:0;width:${availW/2}px;height:${availH}px;z-index:${el.style.zIndex};`;
    if (side === 'right') el.style.cssText = `left:${x0 + availW/2}px;top:0;width:${availW/2}px;height:${availH}px;z-index:${el.style.zIndex};`;
    if (side === 'bottom') el.style.cssText = `left:${x0}px;top:${availH/2}px;width:${availW}px;height:${availH/2}px;z-index:${el.style.zIndex};`;
    if (side === 'top') { this.toggleMax(id); return; }
    el.classList.remove('maximized');
    win.snapped = side;
    el.querySelector('.wc-max').innerHTML = I.square;
    this.focus(id);
  },
  startDrag(e, win) {
    if (e.button !== 0) return;
    const el = win.el;
    let rect = { x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight };
    const wasMax = win.maximized || win.snapped;
    const startX = e.clientX, startY = e.clientY;
    let dragging = false, snapSide = null;
    const preview = $('#snap-preview');
    const onMove = ev => {
      const dx = ev.clientX - startX, dy = ev.clientY - startY;
      if (!dragging && Math.hypot(dx, dy) > 3) {
        dragging = true; document.body.classList.add('dragging');
        if (wasMax) {
          const prev = win.prevRect || { w:760, h:520 };
          const ratio = ev.clientX / innerWidth;
          rect = { x: ev.clientX - prev.w * ratio, y: 0, w: prev.w, h: prev.h };
          el.classList.remove('maximized');
          win.maximized = false; win.snapped = null;
          el.querySelector('.wc-max').innerHTML = I.square;
        }
      }
      if (!dragging) return;
      let nx = rect.x + dx, ny = rect.y + dy;
      // Keep at least part of the title bar reachable on every edge.
      nx = clamp(nx, -(rect.w - 90), innerWidth - 70);
      ny = clamp(ny, 0, innerHeight - 56);
      el.style.left = nx + 'px'; el.style.top = ny + 'px';
      // snap detection
      snapSide = null;
      const tbH = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--tb-h'));
      const tbW = settings.taskbarPos === 'left' || settings.taskbarPos === 'right' ? tbH : 0;
      const x0 = settings.taskbarPos === 'left' ? tbH : 0;
      const availW = innerWidth - tbW, availH = innerHeight - (settings.taskbarPos === 'bottom' ? tbH : 0);
      if (ev.clientY <= 2) snapSide = 'top';
      else if (ev.clientX <= x0 + 2) snapSide = 'left';
      else if (ev.clientX >= x0 + availW - 2) snapSide = 'right';
      else if (ev.clientY >= innerHeight - (settings.taskbarPos === 'bottom' ? tbH : 0) - 2) snapSide = 'bottom';
      if (snapSide) {
        preview.classList.remove('hidden');
        if (snapSide === 'top') preview.style.cssText = `left:${x0}px;top:0;width:${availW}px;height:${availH}px;`;
        if (snapSide === 'left') preview.style.cssText = `left:${x0}px;top:0;width:${availW/2}px;height:${availH}px;`;
        if (snapSide === 'right') preview.style.cssText = `left:${x0 + availW/2}px;top:0;width:${availW/2}px;height:${availH}px;`;
        if (snapSide === 'bottom') preview.style.cssText = `left:${x0}px;top:${availH/2}px;width:${availW}px;height:${availH/2}px;`;
      } else preview.classList.add('hidden');
    };
    const onUp = () => {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
      document.body.classList.remove('dragging');
      preview.classList.add('hidden');
      if (dragging && snapSide) this.snap(win.id, snapSide);
    };
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  },
  startResize(e, win, dir) {
    if (e.button !== 0 || win.maximized) return;
    const el = win.el;
    const start = { x: e.clientX, y: e.clientY, l: el.offsetLeft, t: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight };
    document.body.classList.add('dragging');
    const onMove = ev => {
      const dx = ev.clientX - start.x, dy = ev.clientY - start.y;
      let { l, t, w, h } = start;
      if (dir.includes('e')) w = Math.max(300, start.w + dx);
      if (dir.includes('s')) h = Math.max(190, start.h + dy);
      if (dir.includes('w')) { w = Math.max(300, start.w - dx); l = start.l + (start.w - w); }
      if (dir.includes('n')) { h = Math.max(190, start.h - dy); t = start.t + (start.h - h); }
      el.style.cssText = `left:${l}px;top:${t}px;width:${w}px;height:${h}px;z-index:${el.style.zIndex};`;
    };
    const onUp = () => {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
      document.body.classList.remove('dragging');
    };
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  },
  renderTaskbar() {
    const bar = $('#taskbar-apps');
    const running = new Map();
    this.wins.forEach(w => running.set(w.appId, w));
    const html = [];
    PINNED.forEach(appId => {
      const app = APPS[appId]; if (!app) return;
      const w = running.get(appId);
      const isActive = w && this.active === w.id && !w.minimized;
      html.push(`<button class="tb-app ${isActive ? 'active' : ''}" data-app="${appId}" title="${esc(app.name)}">${appIcon(appId)}${w ? '<span class="tb-dot"></span>' : ''}</button>`);
    });
    // non-pinned running windows
    this.wins.forEach(w => {
      if (PINNED.includes(w.appId)) return;
      const isActive = this.active === w.id && !w.minimized;
      html.push(`<button class="tb-app ${isActive ? 'active' : ''}" data-app="${w.appId}" data-win="${w.id}" title="${esc(w.title)}">${appIcon(w.appId)}<span class="tb-dot"></span></button>`);
    });
    bar.innerHTML = html.join('');
    bar.querySelectorAll('.tb-app').forEach(b => b.onclick = () => {
      const winId = b.dataset.win;
      if (winId) {
        const w = this.wins.get(winId);
        if (w.minimized || this.active !== winId) this.focus(winId); else this.minimize(winId);
      } else {
        // Pinned apps group their windows: click focuses the app, and clicking
        // while one of its windows is active cycles to the next window.
        const appWins = [...this.wins.values()].filter(x => x.appId === b.dataset.app);
        if (!appWins.length) openApp(b.dataset.app);
        else {
          const curIdx = appWins.findIndex(x => x.id === this.active && !x.minimized);
          if (curIdx >= 0 && appWins.length > 1) this.focus(appWins[(curIdx + 1) % appWins.length].id);
          else if (curIdx >= 0) this.minimize(appWins[curIdx].id);
          else this.focus((appWins.filter(x => !x.minimized).pop() || appWins[appWins.length - 1]).id);
        }
      }
    });
  },
  closeAll() { [...this.wins.keys()].forEach(id => this.close(id)); },
  minimizeAll() { this.wins.forEach(w => { if (!w.minimized) this.minimize(w.id); }); },
};

// ---------- Panels ----------
const panels = ['start-menu','quick-settings','notif-panel','calendar-pop'];
function closePanels(except) { panels.forEach(p => { if (p !== except) $('#' + p).classList.add('hidden'); }); $('#start-power-menu').classList.add('hidden'); hideContextMenu(); }
function togglePanel(id) {
  const el = $('#' + id);
  const willShow = el.classList.contains('hidden');
  closePanels(id);
  el.classList.toggle('hidden', !willShow);
  if (willShow && id === 'start-menu') { startAllApps = false; const ab = $('#start-all'); if (ab) ab.textContent = 'All apps ›'; renderStartMenu(); setTimeout(() => $('#start-search').focus(), 30); }
  if (willShow && id === 'quick-settings') renderQuickSettings();
  if (willShow && id === 'notif-panel') renderNotifs();
  if (willShow && id === 'calendar-pop') renderCalendarPop();
}
document.addEventListener('mousedown', e => {
  if (!e.target.closest('#start-menu,#start-btn,#start-power-menu,[data-start],[data-mb="start"]')) $('#start-menu').classList.add('hidden');
  if (!e.target.closest('#quick-settings,#tray-icons,#clock-btn,[data-mb="qs"]')) $('#quick-settings').classList.add('hidden');
  if (!e.target.closest('#notif-panel,#clock-btn,[data-mb="notif"]')) $('#notif-panel').classList.add('hidden');
  if (!e.target.closest('#calendar-pop,#clock-btn')) $('#calendar-pop').classList.add('hidden');
  if (!e.target.closest('#context-menu')) hideContextMenu();
  if (!e.target.closest('#start-power-menu,#start-power')) $('#start-power-menu').classList.add('hidden');
});

// ---------- Start menu ----------
const APP_INFO = {
  files:{ d:'Organize folders and files', c:'Productivity' }, write:{ d:'Write and edit documents', c:'Productivity' },
  tables:{ d:'Spreadsheets and CSV files', c:'Productivity' }, slides:{ d:'Build presentations', c:'Productivity' },
  notes:{ d:'Quick notes', c:'Productivity' }, mail:{ d:'Local mail demo', c:'Productivity' },
  calendar:{ d:'Events and schedule', c:'Productivity' }, music:{ d:'Built-in synth music player', c:'Media' },
  photos:{ d:'Pictures library', c:'Media' }, paint:{ d:'Draw on a canvas', c:'Media' },
  browser:{ d:'Dayo internal web pages', c:'Web' }, store:{ d:'Featured Dayo apps', c:'Web' },
  appcenter:{ d:'Web apps and packages', c:'Web' }, calculator:{ d:'Calculator', c:'Utilities' },
  clock:{ d:'Clock, timer and stopwatch', c:'Utilities' }, terminal:{ d:'Simulated Dayo shell', c:'System' },
  settings:{ d:'Personalization and system settings', c:'System' }, themestudio:{ d:'Themes, wallpapers, fonts and desktop styling', c:'System' }, security:{ d:'Account, sessions and permissions', c:'System' },
  runtime:{ d:'Package runtimes', c:'System' }, monitor:{ d:'Performance and app health', c:'System' },
  diagnostics:{ d:'System checks and error log', c:'System' },
};
const SEARCH_SETTINGS_PAGES = [
  { name: 'Personalization', page: 'personalization', sub: 'Themes, wallpaper, dock and taskbar' },
  { name: 'System settings', page: 'system', sub: 'About, storage and reset' },
  { name: 'Apps settings', page: 'apps', sub: 'Installed applications' },
  { name: 'Backup & Recovery settings', page: 'backup', sub: 'Backups and restore' },
  { name: 'Updates settings', page: 'updates', sub: 'Signed Dayo OS updates' },
  { name: 'Keyboard shortcuts', page: 'shortcuts', sub: 'View and customize shortcuts' },
];
let startAllApps = false;
function rememberSearch(q) {
  const text = String(q || '').trim().slice(0, 40);
  if (!text) return;
  const list = (loadJSON('dayo_searches', []) || []).filter(s => s.toLowerCase() !== text.toLowerCase());
  list.unshift(text);
  saveJSON('dayo_searches', list.slice(0, 8));
}
function searchVirtualFiles(q, out, path = []) {
  if (out.length >= 6) return;
  const node = fsNode(path);
  if (!node || node.type !== 'folder') return;
  for (const [name, child] of Object.entries(node.children || {})) {
    if (out.length >= 6) return;
    if (!path.length && name === 'Recycle Bin') continue;
    if (name.toLowerCase().includes(q)) out.push({ name, path: [...path, name], type: child.type, ext: child.ext || '' });
    if (child.type === 'folder') searchVirtualFiles(q, out, [...path, name]);
  }
}
function fileSearchIcon(f) {
  if (f.type === 'folder') return 'files';
  if (f.ext === 'csv') return 'tables';
  if (f.ext === 'slides') return 'slides';
  if (['svg','png','jpg','jpeg','gif','webp'].includes(f.ext)) return 'photos';
  return 'write';
}
function renderStartMenu() {
  const q = ($('#start-search').value || '').toLowerCase().trim();
  const grid = $('#start-pinned');
  const title = $('#start-section-title');
  const recTitle = $('#start-rec-title');
  const rec = $('#start-recommended');
  const closeStart = () => $('#start-menu').classList.add('hidden');
  if (q) {
    title.textContent = 'Search';
    recTitle.style.display = 'none'; rec.style.display = 'none';
    const groups = [];
    const apps = Object.values(APPS)
      .filter(a => { const info = APP_INFO[a.id] || {}; return (a.name + ' ' + (info.d || '') + ' ' + (info.c || '') + ' ' + a.id).toLowerCase().includes(q); })
      .sort((a, b) => a.name.localeCompare(b.name));
    if (apps.length) groups.push({ title: 'Apps', items: apps.map(a => ({ icon: a.id, name: a.name, sub: (APP_INFO[a.id] || {}).d || '', act: () => openApp(a.id) })) });
    const files = [];
    searchVirtualFiles(q, files);
    if (files.length) groups.push({ title: 'Files', items: files.map(f => ({ icon: fileSearchIcon(f), name: f.name, sub: f.path.slice(0, -1).join(' / ') || 'Home', act: () => { if (f.type === 'folder') openApp('files', { path: f.path }); else openFileAt(f.path); } })) });
    const notes = (loadJSON('dayo_notes', []) || []).filter(n => ((n.title || '') + ' ' + (n.body || '')).toLowerCase().includes(q)).slice(0, 4);
    if (notes.length) groups.push({ title: 'Notes', items: notes.map(n => ({ icon: 'notes', name: n.title || 'Untitled note', sub: 'Note · ' + new Date(n.updated || Date.now()).toLocaleDateString(), act: () => openApp('notes') })) });
    const pages = SEARCH_SETTINGS_PAGES.filter(p => (p.name + ' ' + p.sub).toLowerCase().includes(q));
    if (pages.length) groups.push({ title: 'Settings', items: pages.map(p => ({ icon: 'settings', name: p.name, sub: p.sub, act: () => openApp('settings', { page: p.page }) })) });
    const shortcuts = DESKTOP_ICONS.filter(d => d.label.toLowerCase().includes(q));
    if (shortcuts.length) groups.push({ title: 'Desktop shortcuts', items: shortcuts.map(d => ({ icon: d.icon, name: d.label, sub: 'Desktop shortcut', act: () => d.action() })) });
    const recent = recentFiles.filter(r => r.name.toLowerCase().includes(q)).slice(0, 4);
    if (recent.length) groups.push({ title: 'Recent', items: recent.map(r => ({ icon: r.appId, name: r.name, sub: APPS[r.appId]?.name || '', act: () => openApp(r.appId, r.opts) })) });
    grid.innerHTML = groups.length
      ? groups.map((g, gi) => `<div class="search-group"><div class="search-group-title">${esc(g.title)}</div>${g.items.map((it, ii) => `<button class="search-item" data-g="${gi}" data-i="${ii}"><span class="si-ic">${appIcon(it.icon)}</span><span><div class="si-name">${esc(it.name)}</div>${it.sub ? `<div class="si-sub">${esc(it.sub)}</div>` : ''}</span></button>`).join('')}</div>`).join('')
      : `<div class="notif-empty" style="grid-column:1/-1">No results for “${esc(q)}”</div>`;
    grid.querySelectorAll('.search-item').forEach(b => b.onclick = () => {
      rememberSearch(q);
      const it = groups[+b.dataset.g]?.items[+b.dataset.i];
      closeStart();
      if (it) it.act();
    });
    return;
  }
  if (startAllApps) {
    title.textContent = 'All apps';
    recTitle.style.display = 'none'; rec.style.display = 'none';
    const byCat = new Map();
    Object.values(APPS).sort((a, b) => a.name.localeCompare(b.name)).forEach(a => {
      const cat = (APP_INFO[a.id] || {}).c || 'Apps';
      if (!byCat.has(cat)) byCat.set(cat, []);
      byCat.get(cat).push(a);
    });
    grid.innerHTML = [...byCat.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([cat, list]) =>
      `<div class="search-group"><div class="search-group-title">${esc(cat)}</div>${list.map(a => `<button class="search-item" data-app="${a.id}"><span class="si-ic">${appIcon(a.id)}</span><span><div class="si-name">${esc(a.name)}</div><div class="si-sub">${esc((APP_INFO[a.id] || {}).d || '')}</div></span></button>`).join('')}</div>`).join('');
    grid.querySelectorAll('.search-item').forEach(b => b.onclick = () => { openApp(b.dataset.app); closeStart(); });
    return;
  }
  title.textContent = 'Pinned';
  recTitle.style.display = ''; rec.style.display = '';
  const searches = loadJSON('dayo_searches', []) || [];
  const recentSearchHtml = searches.length
    ? `<div class="search-group"><div class="search-group-title">Recent searches <button class="search-clear" data-clear-searches>Clear</button></div>${searches.map(s => `<button class="search-item" data-search="${esc(s)}"><span class="si-ic">${I.search}</span><span class="si-name">${esc(s)}</span></button>`).join('')}</div>`
    : '';
  grid.innerHTML = recentSearchHtml + PINNED.filter(id => APPS[id]).map(id =>
    `<button class="start-item" data-app="${id}"><span class="si-ic">${appIcon(id)}</span><span class="si-name">${esc(APPS[id].name)}</span></button>`).join('');
  grid.querySelectorAll('[data-search]').forEach(b => b.onclick = () => { $('#start-search').value = b.dataset.search; renderStartMenu(); $('#start-search').focus(); });
  const clearBtn = grid.querySelector('[data-clear-searches]');
  if (clearBtn) clearBtn.onclick = e => { e.stopPropagation(); saveJSON('dayo_searches', []); renderStartMenu(); };
  rec.innerHTML = recentFiles.length ? recentFiles.map((r, i) =>
    `<button class="rec-item" data-i="${i}"><span class="rec-ic">${appIcon(r.appId)}</span><div><div class="rec-name">${esc(r.name)}</div><div class="rec-sub">${esc(APPS[r.appId]?.name || '')} · ${new Date(r.time).toLocaleDateString()}</div></div></button>`).join('')
    : `<button class="rec-item" data-app="write"><span class="rec-ic">${appIcon('write')}</span><div><div class="rec-name">Welcome to Dayo OS.txt</div><div class="rec-sub">Write · Documents</div></div></button>`;
  rec.querySelectorAll('.rec-item').forEach(b => b.onclick = () => {
    const i = b.dataset.i;
    if (i != null && recentFiles[+i]) { const r = recentFiles[+i]; openApp(r.appId, r.opts); }
    else openApp('write', { file: { path: ['Documents','Welcome to Dayo OS.txt'] } });
    closeStart();
  });
  grid.querySelectorAll('.start-item').forEach(b => b.onclick = () => { openApp(b.dataset.app); closeStart(); });
}

// ---------- Quick settings ----------
function renderQuickSettings() {
  const toggles = [
    { key:'wifi', name:'Wi-Fi', state: settings.wifi ? 'Connected · DayoNet' : 'Off', icon: settings.wifi ? I.wifi : I.wifiOff },
    { key:'bluetooth', name:'Bluetooth', state: settings.bluetooth ? 'On' : 'Off', icon: I.bluetooth },
    { key:'theme', name:'Dark mode', state: settings.theme === 'dark' ? 'On' : 'Off', icon: settings.theme === 'dark' ? I.moon : I.sun },
    { key:'nightlight', name:'Night light', state: settings.nightlight ? 'On' : 'Off', icon: I.sun },
    { key:'focus', name:'Focus assist', state: settings.focus ? 'On' : 'Off', icon: I.bellOff },
  ];
  $('#qs-toggles').innerHTML = toggles.map(t => {
    const on = t.key === 'theme' ? settings.theme === 'dark' : settings[t.key];
    return `<button class="qs-toggle ${on ? 'on' : ''}" data-key="${t.key}"><span class="qs-ic">${t.icon}</span><span><div class="qs-name">${t.name}</div><div class="qs-state">${t.state}</div></span></button>`;
  }).join('');
  $('#qs-toggles').querySelectorAll('.qs-toggle').forEach(b => b.onclick = () => {
    const k = b.dataset.key;
    if (k === 'theme') {
      settings.theme = settings.theme === 'dark' ? 'light' : 'dark';
      settings.preset = settings.theme === 'dark' ? 'midnight-glass' : 'pure-light';
    }
    else settings[k] = !settings[k];
    applySettings(); renderQuickSettings(); renderTray();
  });
  $('#qs-brightness').value = settings.brightness;
  $('#qs-volume').value = settings.volume;
}
$('#qs-brightness').addEventListener('input', e => { settings.brightness = +e.target.value; applySettings(); });
$('#qs-volume').addEventListener('input', e => { settings.volume = +e.target.value; applySettings(); });

// ---------- Tray & clock ----------
function renderTray() {
  const el = $('#tray-icons');
  el.innerHTML = `
    <button class="tray-btn ${settings.wifi ? '' : 'off'}" title="Wi-Fi">${settings.wifi ? I.wifi : I.wifiOff}</button>
    <button class="tray-btn ${settings.bluetooth ? '' : 'off'}" title="Bluetooth">${I.bluetooth}</button>
    <button class="tray-btn ${settings.volume === 0 ? 'off' : ''}" title="Volume">${settings.volume === 0 ? I.volumeX : I.volume}</button>
    <button class="tray-btn" title="Notifications" aria-label="Notifications">${I.bell}<span class="tray-badge" id="tray-badge"></span></button>`;
  const [wifiBtn, btBtn, volBtn, bellBtn] = el.querySelectorAll('.tray-btn');
  wifiBtn.onclick = e => { e.stopPropagation(); settings.wifi = !settings.wifi; applySettings(); renderTray(); notify('Wi-Fi', settings.wifi ? 'Connected to DayoNet' : 'Wi-Fi turned off', 'settings'); };
  btBtn.onclick = e => { e.stopPropagation(); settings.bluetooth = !settings.bluetooth; applySettings(); renderTray(); };
  volBtn.onclick = e => { e.stopPropagation(); togglePanel('quick-settings'); };
  bellBtn.onclick = e => { e.stopPropagation(); togglePanel('notif-panel'); };
  updateTrayBadge();
}
let _batteryBound = false;
function updateBatteryStatus() {
  const el = $('#qs-battery-text');
  if (!el) return;
  const unavailable = () => { el.textContent = 'Battery status unavailable in this browser'; };
  if (!navigator.getBattery) { unavailable(); return; }
  navigator.getBattery().then(battery => {
    const show = () => { el.textContent = `Battery ${Math.round(battery.level * 100)}%${battery.charging ? ' · Charging' : ''}`; };
    show();
    if (!_batteryBound) {
      _batteryBound = true;
      battery.addEventListener('levelchange', show);
      battery.addEventListener('chargingchange', show);
    }
  }).catch(unavailable);
}
function tickClock() {
  const now = new Date();
  $('#tray-time').textContent = fmtTime(now);
  $('#tray-date').textContent = fmtDate(now);
  const lt = $('#lock-time'); if (lt) lt.textContent = fmtTime(now).replace(/\s[AP]M$/, '');
  const ld = $('#lock-date'); if (ld) ld.textContent = fmtDateLong(now);
}
setInterval(tickClock, 1000);

// ---------- Desktop icons ----------
const DESKTOP_ICONS = [
  { id:'pc', label:'This PC', icon:'pc', action:() => openApp('files', { path: [] }) },
  { id:'bin', label:'Recycle Bin', icon:'bin', action:() => openApp('files', { path: ['Recycle Bin'] }) },
  { id:'write', label:'Write', icon:'write', action:() => openApp('write') },
  { id:'browser', label:'Browser', icon:'browser', action:() => openApp('browser') },
  { id:'music', label:'Music', icon:'music', action:() => openApp('music') },
  { id:'photos', label:'Photos', icon:'photos', action:() => openApp('photos') },
  { id:'settings', label:'Settings', icon:'settings', action:() => openApp('settings') },
];
let iconPos = loadJSON('dayo_iconpos', {});
function renderDesktopIcons() {
  const wrap = $('#icons');
  wrap.innerHTML = '';
  DESKTOP_ICONS.forEach((ic, i) => {
    const el = document.createElement('div');
    el.className = 'dicon'; el.dataset.id = ic.id;
    const pos = iconPos[ic.id] || { x: 12, y: 12 + i * 104 };
    el.style.left = pos.x + 'px'; el.style.top = pos.y + 'px';
    el.innerHTML = `<span class="dicon-ic">${appIcon(ic.icon)}</span><span class="dicon-label">${esc(ic.label)}</span>`;
    el.addEventListener('click', e => {
      if (e.ctrlKey || e.metaKey) el.classList.toggle('selected');
      else { $$('.dicon').forEach(d => d.classList.remove('selected')); el.classList.add('selected'); }
    });
    el.addEventListener('dblclick', () => ic.action());
    el.addEventListener('contextmenu', e => {
      e.preventDefault(); e.stopPropagation();
      showContextMenu(e.clientX, e.clientY, [
        { label:'Open', icon:I.play, action:() => ic.action() },
        { sep:true },
        { label:'Personalize', icon:I.palette, action:() => openApp('settings', { page:'personalization' }) },
        { label:'About Dayo OS', icon:I.about, action:() => openApp('settings', { page:'system' }) },
      ]);
    });
    // drag (moves the whole selection together when several icons are selected)
    el.addEventListener('mousedown', e => {
      if (e.button !== 0) return;
      const group = el.classList.contains('selected') && $$('.dicon.selected').length ? $$('.dicon.selected') : [el];
      const starts = group.map(g => ({ el: g, id: g.dataset.id, x: g.offsetLeft, y: g.offsetTop }));
      const sx = e.clientX, sy = e.clientY;
      let moved = false;
      const onMove = ev => {
        if (Math.hypot(ev.clientX - sx, ev.clientY - sy) > 4) moved = true;
        if (!moved) return;
        const dx = ev.clientX - sx, dy = ev.clientY - sy;
        starts.forEach(s => {
          s.el.style.left = clamp(s.x + dx, 0, innerWidth - 92) + 'px';
          s.el.style.top = clamp(s.y + dy, 0, innerHeight - 130) + 'px';
        });
      };
      const onUp = () => {
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
        if (moved) { starts.forEach(s => { iconPos[s.id] = { x: s.el.offsetLeft, y: s.el.offsetTop }; }); saveJSON('dayo_iconpos', iconPos); }
      };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    });
    wrap.appendChild(el);
  });
}
$('#desktop').addEventListener('contextmenu', e => {
  if (e.target.closest('.window,#taskbar,.panel,.dicon')) return;
  e.preventDefault();
  showContextMenu(e.clientX, e.clientY, [
    { label:'Refresh', icon:I.refresh, action:() => renderDesktopIcons() },
    { label:'New folder', icon:I.folder, action:() => { const n = fsNode(['Desktop']); let name = 'New folder', i = 2; while (n.children[name]) name = `New folder (${i++})`; n.children[name] = { type:'folder', children:{} }; fsSave(); notify('Desktop', `Created "${name}"`, 'files'); } },
    { sep:true },
    { label:'Display settings', icon:I.monitor, action:() => openApp('settings', { page:'personalization' }) },
    { label:'About Dayo OS', icon:I.about, action:() => openApp('settings', { page:'system' }) },
  ]);
});
$('#desktop').addEventListener('mousedown', e => {
  if (e.target === $('#wallpaper') || e.target === $('#icons')) $$('.dicon').forEach(d => d.classList.remove('selected'));
});

// ---------- Calendar popover ----------
let calPopCursor = null;
function renderCalendarPop() {
  if (!calPopCursor) calPopCursor = new Date();
  calPopCursor.setDate(1);
  const y = calPopCursor.getFullYear(), m = calPopCursor.getMonth();
  $('#cal-pop-title').textContent = calPopCursor.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
  const events = loadJSON('dayo_calendar', {}) || {};
  const keyOf = d => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  const today = new Date();
  const first = new Date(y, m, 1).getDay();
  const days = new Date(y, m + 1, 0).getDate();
  const prevDays = new Date(y, m, 0).getDate();
  let html = ['Su','Mo','Tu','We','Th','Fr','Sa'].map(d => `<span class="cal-dow">${d}</span>`).join('');
  for (let i = 0; i < 42; i++) {
    let dayNum, yy = y, mm = m, other = false;
    if (i < first) { dayNum = prevDays - first + i + 1; mm = m - 1; other = true; }
    else if (i >= first + days) { dayNum = i - first - days + 1; mm = m + 1; other = true; }
    else dayNum = i - first + 1;
    const dt = new Date(yy, mm, dayNum);
    const k = keyOf(dt);
    const has = (events[k] || []).length > 0;
    html += `<button class="cal-cell ${other ? 'other' : ''} ${dt.toDateString() === today.toDateString() ? 'today' : ''} ${has ? 'has-events' : ''}" data-k="${k}" aria-label="${esc(dt.toDateString())}${has ? ', has events' : ''}">${dt.getDate()}</button>`;
  }
  const grid = $('#cal-pop-grid');
  grid.innerHTML = html;
  grid.querySelectorAll('.cal-cell').forEach(c => c.onclick = () => { closePanels(); openApp('calendar'); });
}
$('#cal-pop-prev').onclick = () => { if (!calPopCursor) calPopCursor = new Date(); calPopCursor.setMonth(calPopCursor.getMonth() - 1); renderCalendarPop(); };
$('#cal-pop-next').onclick = () => { if (!calPopCursor) calPopCursor = new Date(); calPopCursor.setMonth(calPopCursor.getMonth() + 1); renderCalendarPop(); };
$('#cal-pop-today').onclick = () => { calPopCursor = new Date(); renderCalendarPop(); };

// ---------- Keyboard shortcuts ----------
let altTab = { active:false, index:0, wins:[] };
let showDesktopSaved = null;
function toggleShowDesktop() {
  if (showDesktopSaved) {
    const ids = showDesktopSaved;
    showDesktopSaved = null;
    ids.forEach(id => { const w = WM.wins.get(id); if (w && w.minimized) WM.focus(id); });
  } else {
    showDesktopSaved = [...WM.wins.values()].filter(w => !w.minimized && !w.closing).map(w => w.id);
    WM.minimizeAll();
  }
  WM.renderTaskbar();
}
function matchesCombo(e, combo) {
  if (!combo) return false;
  const parts = String(combo).toLowerCase().split('+').map(s => s.trim()).filter(Boolean);
  const keyPart = parts[parts.length - 1];
  const mod = { ctrl: false, alt: false, shift: false, meta: false };
  parts.slice(0, -1).forEach(p => { if (p in mod) mod[p] = true; });
  return (!!e.ctrlKey === mod.ctrl) && (!!e.altKey === mod.alt) && (!!e.shiftKey === mod.shift) && (!!e.metaKey === mod.meta)
    && e.key.toLowerCase() === keyPart;
}
document.addEventListener('keydown', e => {
  if (e.key === 'Meta') { e.preventDefault(); togglePanel('start-menu'); return; }
  if (e.ctrlKey && e.key === 'Escape') { e.preventDefault(); togglePanel('start-menu'); return; }
  if (e.key === 'Escape') {
    if (altTab.active) { altTab.active = false; $('#alt-tab').classList.add('hidden'); return; }
    closePanels(); return;
  }
  if (settings.shortcutsEnabled === 'off') return;
  if (e.altKey && (e.key === 'F4' || e.key === 'f')) {
    e.preventDefault();
    const w = WM.active ? WM.wins.get(WM.active) : null;
    if (w) WM.close(w.id);
    return;
  }
  if (e.altKey && e.key === 'Tab') {
    e.preventDefault();
    let wins = [...WM.wins.values()].filter(w => !w.closing);
    if (typeof deskOf === 'function' && typeof curDesk === 'number') wins = wins.filter(w => deskOf(w) === curDesk);
    wins.sort((a, b) => (+b.el.style.zIndex || 0) - (+a.el.style.zIndex || 0));
    if (!wins.length) return;
    if (!altTab.active) {
      altTab.active = true; altTab.wins = wins;
      altTab.index = wins.length > 1 ? (e.shiftKey ? wins.length - 1 : 1) : 0;
    } else {
      altTab.wins = wins;
      altTab.index = (altTab.index + (e.shiftKey ? -1 : 1) + wins.length) % wins.length;
    }
    const ov = $('#alt-tab');
    ov.innerHTML = altTab.wins.map((w, i) => `<div class="alt-item ${i === altTab.index ? 'sel' : ''}"><span class="alt-ic">${appIcon(w.appId)}</span><span class="alt-name">${esc(w.title)}${w.minimized ? ' · minimized' : ''}</span></div>`).join('');
    ov.classList.remove('hidden');
    return;
  }
  if (e.ctrlKey && e.shiftKey && e.key === 'Tab') {
    const wins = [...WM.wins.values()].filter(w => !w.closing && !w.minimized);
    if (wins.length > 1) {
      e.preventDefault();
      const idx = wins.findIndex(w => w.id === WM.active);
      const next = wins[(idx - 1 + wins.length) % wins.length];
      if (next) WM.focus(next.id);
    }
    return;
  }
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'd') { e.preventDefault(); toggleShowDesktop(); }
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'm') { e.preventDefault(); toggleShowDesktop(); }
});
document.addEventListener('keyup', e => {
  if (e.key === 'Alt' && altTab.active) {
    altTab.active = false;
    $('#alt-tab').classList.add('hidden');
    const w = altTab.wins[altTab.index];
    if (w && WM.wins.has(w.id)) {
      if (typeof switchDesk === 'function' && typeof deskOf === 'function' && deskOf(w) !== curDesk) switchDesk(deskOf(w));
      WM.focus(w.id);
    }
  }
});

// ---------- Boot / login / lock / shutdown ----------
let booted = false;
function bootSequence() {
  $('#shutdown-screen').classList.add('hidden');
  $('#desktop').classList.add('hidden');
  $('#login').classList.add('hidden');
  const boot = $('#boot');
  boot.classList.remove('hidden');
  const msgs = ['Starting Dayo OS…', 'Loading kernel…', 'Preparing your desktop…', 'Almost ready…'];
  let i = 0;
  $('#boot-status').textContent = msgs[0];
  const iv = setInterval(() => { i++; if (i < msgs.length) $('#boot-status').textContent = msgs[i]; }, 650);
  setTimeout(() => {
    clearInterval(iv);
    boot.classList.add('hidden');
    if (DAYO.signedIn || DAYO.guest) enterDesktop(); else showLogin();
  }, 2600);
}
function enterDesktop() {
  $('#login').classList.add('hidden');
  $('#lock-screen').classList.add('hidden');
  $('#desktop').classList.remove('hidden');
  if (!booted) {
    booted = true;
    renderDesktopIcons();
    renderTray();
    tickClock();
    applySettings();
    if (!store.get('dayo_welcomed')) {
      store.set('dayo_welcomed', '1');
      setTimeout(() => notify('Welcome to Dayo OS', 'Press the Windows key or Ctrl+Esc to open Start. Drag windows to the edges to snap them.', 'settings'), 900);
    }
  }
}
function lockScreen() {
  closePanels();
  $('#desktop').classList.add('hidden');
  $('#lock-screen').classList.remove('hidden');
  tickClock();
}
function shutdownOS() {
  WM.closeAll();
  closePanels();
  $('#desktop').classList.add('hidden');
  $('#lock-screen').classList.add('hidden');
  $('#login').classList.add('hidden');
  $('#shutdown-screen').classList.remove('hidden');
  $('#shutdown-text').textContent = 'Dayo OS is off';
}
function doPower(action) {
  closePanels();
  if (action === 'shutdown') shutdownOS();
  else if (action === 'restart') { WM.closeAll(); bootSequence(); }
  else if (action === 'lock' || action === 'sleep') lockScreen();
}
$('#login-power-btn').onclick = () => shutdownOS();
$('#power-on-btn').onclick = () => bootSequence();
$('#start-btn').innerHTML = logoSvg();
$('#start-btn').onclick = e => { e.stopPropagation(); togglePanel('start-menu'); };
$('#clock-btn').onclick = e => { e.stopPropagation(); togglePanel('calendar-pop'); };
$('#start-search').addEventListener('input', renderStartMenu);
$('#start-search').addEventListener('keydown', e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    const items = $$('#start-menu .start-item, #start-menu .search-item, #start-menu .rec-item').filter(el => el.offsetParent !== null);
    if (!items.length) return;
    e.preventDefault();
    const idx = items.indexOf(document.activeElement);
    const next = e.key === 'ArrowDown' ? items[(idx + 1) % items.length] : items[(idx - 1 + items.length) % items.length];
    next.focus();
  } else if (e.key === 'Enter') {
    const first = $('#start-menu .search-item, #start-menu .start-item, #start-menu .rec-item');
    if (first) { e.preventDefault(); first.click(); }
  }
});
$('#start-all').onclick = () => { startAllApps = !startAllApps; $('#start-all').textContent = startAllApps ? '‹ Back' : 'All apps ›'; $('#start-search').value = ''; renderStartMenu(); $('#start-search').focus(); };
$('#start-power').onclick = e => { e.stopPropagation(); $('#start-power-menu').classList.toggle('hidden'); };
$('#start-power-menu').querySelectorAll('button').forEach(b => b.onclick = () => doPower(b.dataset.power));
$('#start-user').onclick = () => { openApp('settings', { page:'system' }); $('#start-menu').classList.add('hidden'); };
$('#notif-clear').onclick = () => { notifications = []; saveNotifications(); renderNotifs(); };
$('#notif-dnd').onclick = () => { settings.focus = !settings.focus; applySettings(); syncNotifDnd(); notify('Notifications', settings.focus ? 'Do Not Disturb is on. New notifications will be saved silently.' : 'Do Not Disturb is off.', 'settings'); };
$('#notif-app-settings').onclick = () => { closePanels(); if (APPS.security) openApp('security', { page: 'permissions' }); else openApp('settings'); };
