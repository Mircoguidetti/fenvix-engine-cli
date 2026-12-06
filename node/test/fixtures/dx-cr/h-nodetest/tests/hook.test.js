const { test, before } = require('node:test');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const cp = require('node:child_process');
const CHILD = path.resolve(__dirname, '..', 'child.cjs');
let f;
before(() => {
  f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvh-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
});
test('claim written in the before-all hook is valid for a plain child', () => {
  const o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout);
  console.log('CHILD-SAW', JSON.stringify(o));
  if (!o.isParent || !o.sameHost) throw new Error('child saw ' + JSON.stringify(o));
});
