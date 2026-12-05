// fenvix-light trace hook (copied from harness/light_f/trace_hook.cjs at claude/block-f eff1c49ee; loaded with
// NODE_OPTIONS=--require only on the traced install #T and the traced setup load, never on a job or a copy source).
// Records, for every Node process of a traced install or setup step, into FX_TRACE_DIR/node-<pid>.jsonl:
//   {"env": NAME}            a process.env name the process read (get / has / a value read through enumeration)
//   {"enum": true}           the process enumerated process.env outside a child-process spawn
//   {"net": METHOD, "url": U} an outgoing HTTP(S) request (http/https request/get, global fetch)
//   {"sock": N, "dest": D, "req": null}        a net.Socket connect (TCP, TLS, unix)
//   {"sock": N, "req": U}                       socket N is request U's own socket (code review round 2, R2-2: the
//                                               request's `socket` event, or undici's sendHeaders for fetch; the
//                                               raw socket under a TLS socket with it). No async context is used.
//   {"lookup": HOST} / {"dnsq": METHOD}         dns.lookup, and dns.resolve*/Resolver queries (R2-3)
//   {"sock": N, "attempt": "ip:port"} / {"sock": N, "peer": "ip:port"}   its connection attempts and its peer
//   {"dgram": D}                                a UDP send (code review round 1, D4: every socket is judged)
// A spawn copies process.env to the child: that copy is not a read by this process (the child is traced itself
// when it is Node; other programs are listed from strace's execve lines).
'use strict';
const fs = require('fs');
const path = require('path');
const DIR = process.env.FX_TRACE_DIR;
if (DIR) {
  const out = path.join(DIR, `node-${process.pid}.jsonl`);
  const seen = new Set();
  const rec = (key, obj) => {
    if (seen.has(key)) return;
    seen.add(key);
    try { fs.appendFileSync(out, JSON.stringify(obj) + '\n'); } catch (e) { /* tracing never fails the step */ }
  };
  rec('argv', { argv: process.argv.slice(0, 4), cwd: process.cwd(), ppid: process.ppid });
  let inSpawn = 0;
  const real = process.env;
  const own = (n) => typeof n === 'string' && !n.startsWith('FX_');
  const proxy = new Proxy(real, {
    get(t, n) { if (own(n) && !inSpawn) rec('e:' + n, { env: n }); return Reflect.get(t, n); },
    has(t, n) { if (own(n) && !inSpawn) rec('e:' + n, { env: n }); return Reflect.has(t, n); },
    ownKeys(t) { if (!inSpawn) rec('enum', { enum: true }); return Reflect.ownKeys(t); },
    set(t, n, v) { t[n] = v; return true; },
    deleteProperty(t, n) { delete t[n]; return true; },
    defineProperty(t, n, d) { t[n] = d.value; return true; },
    getOwnPropertyDescriptor(t, n) {
      if (own(n) && !inSpawn) rec('e:' + n, { env: n });
      return Reflect.getOwnPropertyDescriptor(t, n);
    },
  });
  try { process.env = proxy; } catch (e) { rec('noproxy', { noproxy: String(e) }); }
  let nrec = 0;
  const put = (obj) => {
    if (nrec++ > 200000) return;
    try { fs.appendFileSync(out, JSON.stringify(obj) + '\n'); } catch (e) { /* tracing never fails the step */ }
  };
  const cp = require('child_process');
  for (const fn of ['spawn', 'spawnSync', 'execFile', 'execFileSync', 'exec', 'execSync', 'fork']) {
    const orig = cp[fn];
    if (typeof orig !== 'function') continue;
    cp[fn] = function (...a) { inSpawn++; try { return orig.apply(this, a); } finally { inSpawn--; } };
  }
  const urlOf = (a) => {
    try {
      if (typeof a[0] === 'string' || a[0] instanceof URL) return String(a[0]);
      const o = a[0] || {};
      return `${o.protocol || ''}//${o.hostname || o.host || ''}${o.port ? ':' + o.port : ''}${o.path || ''}`;
    } catch (e) { return '?'; }
  };
  for (const mod of ['http', 'https']) {
    const m = require(mod);
    for (const fn of ['request', 'get']) {
      const orig = m[fn];
      m[fn] = function (...a) {
        const u = urlOf(a);
        rec('n:' + u, { net: (a[0] && a[0].method) || (a[1] && a[1].method) || 'GET', url: u, mod });
        const r = orig.apply(this, a);
        try { r.once('socket', (sk) => claim(sk, u)); } catch (e) { /* never fail the step */ }
        return r;
      };
    }
  }
  if (typeof globalThis.fetch === 'function') {
    const of = globalThis.fetch;
    globalThis.fetch = function (input, init) {
      const u = typeof input === 'string' ? input : (input && input.url) || String(input);
      rec('n:' + u, { net: (init && init.method) || 'GET', url: u, mod: 'fetch' });
      return of.call(this, input, init);
    };
  }
  // a request's own socket, and the raw socket under it when it is TLS over another socket (a proxy tunnel)
  const claim = (sk, u) => {
    for (let x = sk, i = 0; x && i < 4; x = x._parent, i++) {
      if (x.__fxSock) put({ sock: x.__fxSock, req: u });
      else { try { Object.defineProperty(x, '__fxClaim', { value: u, writable: true }); } catch (e) { /* ignore */ } }
    }
  };
  try {
    require('diagnostics_channel').subscribe('undici:client:sendHeaders', (m) => {
      try { claim(m.socket, `${m.request.origin}${m.request.path}`); } catch (e) { /* ignore */ }
    });
  } catch (e) { /* ignore */ }
  const net = require('net');
  const oconnect = net.Socket.prototype.connect;
  let sockN = 0;
  net.Socket.prototype.connect = function (...a) {
    try {
      const req = null;
      let o = Array.isArray(a[0]) ? a[0][0] : a[0];
      let dest;
      if (o && typeof o === 'object') dest = o.path ? 'unix:' + o.path : `${o.host || 'localhost'}:${o.port}`;
      else if (typeof o === 'string' && isNaN(Number(o))) dest = 'unix:' + o;
      else dest = `${typeof a[1] === 'string' ? a[1] : 'localhost'}:${o}`;
      const id = `${process.pid}.${++sockN}`;
      try { Object.defineProperty(this, '__fxSock', { value: id, writable: true }); } catch (e) { /* ignore */ }
      put({ sock: id, dest, req });
      if (this.__fxClaim) put({ sock: id, req: this.__fxClaim });
      this.on('connectionAttempt', (ip, port) => put({ sock: id, attempt: `${ip}:${port}`, req }));
      this.once('connect', () => put({ sock: id, peer: `${this.remoteAddress}:${this.remotePort}`, req }));
    } catch (e) { /* never fail the step */ }
    return oconnect.apply(this, a);
  };
  const dns = require('dns');
  const wrapQ = (obj, label) => {
    if (!obj) return;
    for (const k of Object.getOwnPropertyNames(obj)) {
      if (!/^(resolve|reverse)/.test(k) || typeof obj[k] !== 'function') continue;
      const o = obj[k];
      obj[k] = function (...a) { put({ dnsq: `${label}.${k}`, name: typeof a[0] === 'string' ? a[0] : '' }); return o.apply(this, a); };
    }
  };
  wrapQ(dns, 'dns');
  wrapQ(dns.promises, 'dns.promises');
  wrapQ(dns.Resolver && dns.Resolver.prototype, 'Resolver');
  wrapQ(dns.promises && dns.promises.Resolver && dns.promises.Resolver.prototype, 'promises.Resolver');
  for (const [obj, label] of [[dns, 'dns'], [dns.promises, 'dns.promises']]) {
    if (!obj || typeof obj.lookup !== 'function') continue;
    const ol = obj.lookup;
    obj.lookup = function (h, ...a) { put({ lookup: String(h) }); return ol.call(this, h, ...a); };
  }
  const dgram = require('dgram');
  const osend = dgram.Socket.prototype.send;
  dgram.Socket.prototype.send = function (...a) {
    try {
      const rest = a.slice(1).filter((x) => typeof x !== 'function' && typeof x !== 'object');
      put({ dgram: rest.map(String).join(' ') || 'connected' });
    } catch (e) { /* never fail the step */ }
    return osend.apply(this, a);
  };
}
