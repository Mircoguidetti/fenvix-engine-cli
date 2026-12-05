'use strict';
// Amendment 2 (a): bcrypt 6's NATIVE part alone, between markers: gen_salt / gen_salt_sync with fixed 16 bytes, and
// encrypt (hash) / compare, sync and async. strace -f over getrandom, openat, read, ... must show no getrandom and no
// /dev/urandom or /dev/random open between the markers.
const fs = require('node:fs');
const path = require('node:path');
const mark = (m) => fs.writeSync(1, `${m}\n`);
const b = require(path.join(process.cwd(), 'node_modules/node-gyp-build'))(path.join(process.cwd(), 'node_modules/bcrypt'));
const fixed = Buffer.alloc(16, 7);
(async () => {
  mark('MARK-START');
  for (let i = 0; i < 20; i++) {
    const s = b.gen_salt_sync('b', 4, fixed);
    const h = b.encrypt_sync('pw' + i, s);
    b.compare_sync('pw' + i, h);
    const s2 = await new Promise((r, j) => b.gen_salt('b', 4, fixed, (e, v) => (e ? j(e) : r(v))));
    const h2 = await new Promise((r, j) => b.encrypt('pw' + i, s2, (e, v) => (e ? j(e) : r(v))));
    await new Promise((r, j) => b.compare('pw' + i, h2, (e, v) => (e ? j(e) : r(v))));
  }
  mark('MARK-END');
})().catch((e) => { console.error(e); process.exit(1); });
