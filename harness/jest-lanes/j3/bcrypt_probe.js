'use strict';
// J-4 C5 (Amendment 1): bcrypt 6, audited by route 1 -- strace between markers, as docs/NATIVE-AUDITS.md for unrs.
// Run from the project directory: strace -f -qq -e trace=<set> -o out node bcrypt_probe.js
// Loaded before MARK-START. Between the markers: genSalt (sync and async), hash (sync and async), compare (sync and
// async), with fixed and fresh salts, 20 rounds each at cost 4.
const fs = require('node:fs');
const path = require('node:path');
const mark = (m) => fs.writeSync(1, `${m}\n`);
mark('MARK-LOAD');
const bcrypt = require(path.join(process.cwd(), 'node_modules/bcrypt'));
(async () => {
  const fixed = '$2b$04$abcdefghijklmnopqrstuu';
  mark('MARK-START-HASH');
  for (let i = 0; i < 20; i++) {
    const h = bcrypt.hashSync('pw' + i, fixed);
    if (!bcrypt.compareSync('pw' + i, h)) throw new Error('compare');
    await bcrypt.hash('pw' + i, fixed);
    await bcrypt.compare('pw' + i, h);
  }
  mark('MARK-END-HASH');
  mark('MARK-START-SALT');
  for (let i = 0; i < 20; i++) { bcrypt.genSaltSync(4); await bcrypt.genSalt(4); }
  mark('MARK-END-SALT');
})().catch((e) => { console.error(e); process.exit(1); });
