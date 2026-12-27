'use strict';
// Outbound fetch guard for the network permission. Blocks SSRF by refusing
// private, loopback, link-local and reserved addresses, and it pins the
// validated address so DNS rebinding cannot swap in a private one.
const dns = require('node:dns').promises;
const net = require('node:net');
const https = require('node:https');

class NetBlocked extends Error {}

function isPrivateIPv4(ip) {
  const [a, b, c] = ip.split('.').map(Number);
  return a === 0 || a === 10 || a === 127 ||
    (a === 100 && b >= 64 && b <= 127) ||
    (a === 169 && b === 254) ||
    (a === 172 && b >= 16 && b <= 31) ||
    (a === 192 && b === 168) ||
    (a === 192 && b === 0 && c === 0) ||
    (a === 192 && b === 0 && c === 2) ||
    (a === 198 && (b === 18 || b === 19)) ||
    (a === 198 && b === 51 && c === 100) ||
    (a === 203 && b === 0 && c === 113) ||
    a >= 224;
}

function isPrivateIPv6(ip) {
  const v = ip.toLowerCase();
  if (v.startsWith('::ffff:')) {
    const tail = v.slice(7);
    return net.isIPv4(tail) ? isPrivateIPv4(tail) : true;
  }
  if (v === '::' || v === '::1') return true;
  if (/^fe[89ab]/.test(v)) return true;          // fe80::/10 link-local
  if (/^f[cd]/.test(v)) return true;             // fc00::/7 unique local
  if (v.startsWith('ff')) return true;           // multicast
  if (v.startsWith('2001:db8') || v.startsWith('64:ff9b')) return true;
  return false;
}

function isPrivateAddress(ip) {
  const family = net.isIP(ip);
  if (family === 4) return isPrivateIPv4(ip);
  if (family === 6) return isPrivateIPv6(ip);
  return true;
}

async function resolvePublic(hostname) {
  if (net.isIP(hostname)) {
    if (isPrivateAddress(hostname)) throw new NetBlocked('That address is private or local and cannot be reached.');
    return { address: hostname, family: net.isIP(hostname) };
  }
  if (/^localhost$|\.localhost$|\.local$|\.internal$/i.test(hostname)) {
    throw new NetBlocked('Local host names cannot be reached.');
  }
  let addrs;
  try { addrs = await dns.lookup(hostname, { all: true, verbatim: true }); }
  catch (e) { throw new NetBlocked('The address could not be resolved.'); }
  if (!addrs.length) throw new NetBlocked('The address could not be resolved.');
  for (const a of addrs) {
    if (isPrivateAddress(a.address)) throw new NetBlocked('That address resolves to a private network and was blocked.');
  }
  return addrs[0];
}

// Fetches an https URL with GET. Returns { status, contentType, body }.
async function safeGet(urlStr, opts = {}, depth = 0) {
  const maxBytes = opts.maxBytes || 1024 * 1024;
  const timeoutMs = opts.timeoutMs || 8000;
  let u;
  try { u = new URL(urlStr); } catch (e) { throw new NetBlocked('That is not a valid web address.'); }
  if (u.protocol !== 'https:') throw new NetBlocked('Only https addresses are allowed.');
  if (u.username || u.password) throw new NetBlocked('Addresses with credentials are not allowed.');
  if (u.port && u.port !== '443') throw new NetBlocked('Only the standard https port is allowed.');
  const addr = await resolvePublic(u.hostname);

  const res = await new Promise((resolve, reject) => {
    const req = https.request({
      host: u.hostname,
      servername: net.isIP(u.hostname) ? undefined : u.hostname,
      path: u.pathname + u.search,
      method: 'GET',
      timeout: timeoutMs,
      headers: { 'user-agent': 'DayoOS-Proxy/1.0', accept: 'text/html,application/json,text/plain;q=0.9' },
      lookup: (host, options, cb) => (options && options.all)
        ? cb(null, [{ address: addr.address, family: addr.family }])
        : cb(null, addr.address, addr.family),
    }, resolve);
    req.on('timeout', () => req.destroy(new NetBlocked('The site took too long to respond.')));
    req.on('error', (err) => reject(err instanceof NetBlocked ? err : new Error('upstream')));
    req.end();
  });

  if ([301, 302, 303, 307, 308].includes(res.statusCode) && res.headers.location) {
    res.resume();
    if (depth >= 3) throw new NetBlocked('Too many redirects.');
    return safeGet(new URL(res.headers.location, u).toString(), opts, depth + 1);
  }

  const type = String(res.headers['content-type'] || '').split(';')[0].trim().toLowerCase();
  if (!(type.startsWith('text/') || type === 'application/json')) {
    res.resume();
    throw new NetBlocked('Only text and JSON responses can be returned.');
  }

  const chunks = [];
  let size = 0;
  await new Promise((resolve, reject) => {
    res.on('data', (c) => {
      size += c.length;
      if (size > maxBytes) { res.destroy(); reject(new NetBlocked('The response is too large.')); return; }
      chunks.push(c);
    });
    res.on('end', resolve);
    res.on('error', reject);
  });
  return { status: res.statusCode, contentType: type, body: Buffer.concat(chunks).toString('utf8') };
}

module.exports = { safeGet, NetBlocked, isPrivateAddress };
