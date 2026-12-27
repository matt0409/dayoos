// ---- Centralized error log and global error boundary ----
// Loaded first, so it catches errors from the rest of the page.
// Every error goes into one local log. Signed-in accounts also send their reports to the
// server (per account, capped and rate limited). Guest errors stay in this browser.
const DAYO_LOG = (() => {
  const MAX_LOCAL = 200;
  const MAX_QUEUE = 200;
  const entries = [];
  const queue = [];
  let flushTimer = null;
  let flushing = false;
  let lastFlushError = null;

  const clip = (v, n) => String(v == null ? '' : v).slice(0, n);
  function describe(err) {
    if (err && typeof err === 'object') return { message: clip(err.message || String(err), 500), stack: clip(err.stack || '', 1200) };
    return { message: clip(err == null ? 'Unknown error' : err, 500), stack: '' };
  }
  function record(source, err, extra = {}) {
    const d = describe(err);
    const entry = {
      id: Date.now().toString(36) + Math.random().toString(36).slice(2, 7),
      at: new Date().toISOString(),
      source: clip(source, 60) || 'browser',
      appId: extra.appId ? clip(extra.appId, 40) : null,
      message: d.message,
      stack: d.stack,
    };
    entries.unshift(entry);
    if (entries.length > MAX_LOCAL) entries.pop();
    queue.push(entry);
    if (queue.length > MAX_QUEUE) queue.shift();
    try { console.error('[dayo]', entry.source, entry.message); } catch (e) { /* console unavailable */ }
    scheduleFlush(3000);
    return entry;
  }
  function scheduleFlush(ms) {
    if (flushTimer) return;
    flushTimer = setTimeout(() => { flushTimer = null; flush(); }, ms);
  }
  async function flush() {
    if (flushing || !queue.length) return;
    if (typeof DAYO === 'undefined' || !DAYO.signedIn || DAYO.guest) return;
    flushing = true;
    const batch = queue.splice(0, 20).map(({ source, appId, message, stack, at }) => ({ source, appId, message, stack, at }));
    try {
      await DAYO.api('POST', '/api/diagnostics/client-errors', { errors: batch });
      lastFlushError = null;
    } catch (e) {
      if (e.status === 401) { queue.unshift(...batch.map(b => ({ ...b, id: 'r' }))); }
      else {
        // Put the reports back for the next try, and keep a note of why they did not go.
        queue.unshift(...batch.map(b => ({ ...b, id: 'r' })));
        lastFlushError = e.message || 'Could not send error reports.';
        if (queue.length > MAX_QUEUE) queue.splice(MAX_QUEUE);
        scheduleFlush(30000);
      }
    } finally {
      flushing = false;
    }
  }

  window.addEventListener('error', (e) => record('uncaught error', e.error || e.message));
  window.addEventListener('unhandledrejection', (e) => record('unhandled promise', e.reason));
  setInterval(() => flush(), 60000);

  return {
    record,
    list: () => entries.slice(),
    flush,
    pendingCount: () => queue.length,
    lastFlushError: () => lastFlushError,
    clearLocal: () => { entries.length = 0; },
  };
})();
