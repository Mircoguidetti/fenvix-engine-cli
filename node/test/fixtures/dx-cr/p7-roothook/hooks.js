'use strict';
// a root hook plugin (mocha --require): it starts a helper process with a claim it wrote (a pid lock with an expiry);
// child_process is required lazily, inside the hook, as wrappers that lazy-load execa do
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const CHILD = path.join(__dirname, 'child.cjs');
exports.mochaHooks = {
  beforeAll() {
    const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'p7-')), 'c.json');
    fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
    const cp = require('node:child_process');
    const o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout);
    console.log('ROOT-HOOK CHILD-SAW', JSON.stringify(o));
    if (!o.isParent || !o.sameHost || !o.valid) throw new Error('child saw ' + JSON.stringify(o));
  },
};
