
/* ================================================================
   Dayo OS — account layer. The server is the source of truth for
   account data. This file reads the boot data the server embeds in
   the page, and sends changes back over authenticated, CSRF-checked
   requests. Passwords and session tokens never touch browser storage.
   ================================================================ */

const DAYO_BOOT = window.__DAYO_BOOT || null;
const DAYO = {
  serverOk: !!DAYO_BOOT,
  boot: DAYO_BOOT,
  signedIn: !!(DAYO_BOOT && DAYO_BOOT.user),
  user: DAYO_BOOT ? DAYO_BOOT.user : null,
  userId: DAYO_BOOT ? DAYO_BOOT.userId || null : null,
  csrf: DAYO_BOOT ? DAYO_BOOT.csrf || '' : '',
  session: DAYO_BOOT ? DAYO_BOOT.session || null : null,
  perms: DAYO_BOOT && DAYO_BOOT.perms ? DAYO_BOOT.perms : { apps: {} },
  auth: DAYO_BOOT ? DAYO_BOOT.auth : { accounts: 0, registration: false },

  // Every request is same-origin JSON. Changes carry the CSRF token; the server
  // also checks the Origin header, so a page on another site cannot make them.
  async api(method, path, body, opts = {}) {
    const headers = { Accept: 'application/json' };
    if (method !== 'GET') headers['X-CSRF-Token'] = this.csrf;
    const init = { method, headers, credentials: 'same-origin', cache: 'no-store', redirect: 'error', keepalive: !!opts.keepalive };
    if (body !== undefined) { headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(path, init); }
    catch (e) {
      const err = new Error('Could not reach the Dayo OS server. Check the connection and try again.');
      err.status = 0; throw err;
    }
    let data = null;
    if ((res.headers.get('content-type') || '').includes('json')) {
      try { data = await res.json(); } catch (e) { data = null; }
    }
    if (!res.ok) {
      const err = new Error((data && data.message) || `Request failed (${res.status}).`);
      err.status = res.status; err.code = data && data.error; err.data = data;
      if (err.code === 'unauthenticated' && this.signedIn && !opts.noExpire) this.expired();
      throw err;
    }
    return data;
  },

  // Keeps the signed-in page in step with the server. A 401 means the session ended.
  expired() {
    if (this._expiring) return;
    this._expiring = true;
    try { sessionStorage.setItem('dayo_notice', 'Your session ended. Sign in again.'); } catch (e) { /* private mode */ }
    location.reload();
  },

  async download(path, filename) {
    const res = await fetch(path, { credentials: 'same-origin', cache: 'no-store' });
    if (!res.ok) throw new Error('The download could not be created.');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
};

// In-memory copy of this account's data. Seeded from the server's boot data.
const memStore = Object.create(null);
if (DAYO_BOOT && DAYO_BOOT.data) Object.assign(memStore, DAYO_BOOT.data);

// Guest mode: no account. Data stays in this browser under a separate prefix,
// never on the server. It is not encrypted, and a browser user can read it.
const GUEST_PREFIX = 'guest:';
const GUEST_FLAG = 'dayo-guest';
DAYO.guest = !DAYO.signedIn && (() => { try { return localStorage.getItem(GUEST_FLAG) === '1'; } catch (e) { return false; } })();
if (DAYO.guest) {
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && k.startsWith(GUEST_PREFIX)) memStore[k.slice(GUEST_PREFIX.length)] = localStorage.getItem(k);
    }
  } catch (e) { /* storage unavailable: start empty */ }
  if (memStore['__perms']) { try { DAYO.perms = { apps: JSON.parse(memStore['__perms']) || {} }; } catch (e) { /* ignore */ } }
}

// ---- Saving: debounced per key, sent to the server
const _dirty = Object.create(null);
const _timers = Object.create(null);
function _isJSON(s) { try { JSON.parse(s); return true; } catch (e) { return false; } }
function persist(k, raw) {
  if (DAYO.guest) {
    try { if (raw === null) localStorage.removeItem(GUEST_PREFIX + k); else localStorage.setItem(GUEST_PREFIX + k, raw); }
    catch (e) { if (typeof notify === 'function') notify('Storage', 'This browser has no room left for local data.', 'settings'); }
    return;
  }
  if (!DAYO.signedIn) return;
  _dirty[k] = raw;
  clearTimeout(_timers[k]);
  _timers[k] = setTimeout(() => flushKey(k), 350);
}
// Retry state per key. A failed save stays queued and is retried with backoff (2 s, 4 s, ... up to 60 s),
// and immediately when the browser comes back online. Nothing is dropped silently.
const _retry = Object.create(null);
let _saveOutage = false;
function _scheduleRetry(k) {
  const r = _retry[k] || (_retry[k] = { attempts: 0, timer: null });
  r.attempts++;
  clearTimeout(r.timer);
  r.timer = setTimeout(() => flushKey(k), Math.min(60000, 2000 * 2 ** (r.attempts - 1)));
  if (!_saveOutage) {
    _saveOutage = true;
    DAYO_LOG.record('save failed', 'Changes could not be saved yet. Dayo OS will keep retrying.', {});
    if (typeof notify === 'function') notify('Storage', 'Changes could not be saved yet. Dayo OS keeps retrying and will save them when the connection returns.', 'settings');
  }
}
function _saveStateChanged() {
  if (!Object.keys(_dirty).length && !Object.keys(_retry).length && _saveOutage) {
    _saveOutage = false;
    if (typeof notify === 'function') notify('Storage', 'All changes are saved.', 'settings');
  }
}
// For Diagnostics: what is still waiting to be saved.
function DAYO_SAVE_STATE() {
  return { pending: Object.keys(_dirty).length, retrying: Object.keys(_retry).length, outage: _saveOutage };
}
async function flushKey(k, opts = {}) {
  clearTimeout(_timers[k]);
  if (!(k in _dirty)) return;
  const raw = _dirty[k];
  delete _dirty[k];
  try {
    if (raw === null) await DAYO.api('DELETE', '/api/data/' + k, undefined, opts);
    else await DAYO.api('PUT', '/api/data/' + k, { value: _isJSON(raw) ? raw : JSON.stringify(raw) }, opts);
    if (_retry[k]) { clearTimeout(_retry[k].timer); delete _retry[k]; }
    _saveStateChanged();
  } catch (e) {
    if (e.status === 401) return;
    // A newer edit made while this save was in flight wins over the older one.
    if (!(k in _dirty)) _dirty[k] = raw;
    if (e.status === 413) {
      DAYO_LOG.record('save rejected', e.message, {});
      if (typeof notify === 'function') notify('Storage', e.message, 'settings');
      return;
    }
    _scheduleRetry(k);
  }
}
function flushAll(opts) { Object.keys(_dirty).forEach(k => flushKey(k, opts)); }
window.addEventListener('pagehide', () => flushAll({ keepalive: true }));
window.addEventListener('online', () => flushAll());
window.addEventListener('beforeunload', (e) => {
  if (Object.keys(_dirty).length || Object.keys(_retry).length) { e.preventDefault(); e.returnValue = ''; }
});

// ---- Safe image input: real decoding, metadata and scripts stripped by re-encoding
async function safeImageDataURL(file, maxBytes = 8 * 1048576) {
  const rejectLog = reason => { try { if (typeof secLogClient === 'function') secLogClient('upload_rejected', { reason }); } catch (e) { /* logging is best-effort */ } };
  if (!file) { rejectLog('no file chosen'); throw new Error('No file chosen.'); }
  if (file.size > maxBytes) { rejectLog('file too large'); throw new Error(`Choose an image under ${Math.round(maxBytes / 1048576)} MB.`); }
  const head = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const png = head[0] === 0x89 && head[1] === 0x50 && head[2] === 0x4e && head[3] === 0x47;
  const jpg = head[0] === 0xff && head[1] === 0xd8 && head[2] === 0xff;
  const gif = head[0] === 0x47 && head[1] === 0x49 && head[2] === 0x46;
  const webp = head[0] === 0x52 && head[1] === 0x49 && head[8] === 0x57 && head[9] === 0x45 && head[10] === 0x42 && head[11] === 0x50;
  if (!(png || jpg || gif || webp)) { rejectLog('unsupported image type'); throw new Error('Only PNG, JPEG, GIF or WebP images are allowed.'); }
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((resolve, reject) => {
      const i = new Image();
      i.onload = () => resolve(i);
      i.onerror = () => { rejectLog('image could not be decoded'); reject(new Error('That image could not be read.')); };
      i.src = url;
    });
    const max = 1920;
    const s = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(img.naturalWidth * s));
    c.height = Math.max(1, Math.round(img.naturalHeight * s));
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return jpg ? c.toDataURL('image/jpeg', 0.92) : c.toDataURL('image/png');
  } finally {
    URL.revokeObjectURL(url);
  }
}
