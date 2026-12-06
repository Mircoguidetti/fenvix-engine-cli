const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const cp = jest.requireActual('node:child_process');
const CHILD = path.resolve(__dirname, '..', 'child.cjs');
test('a claim is valid for a plain child (child_process via jest.requireActual)', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvj-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout);
  console.log('CHILD-SAW', JSON.stringify(o));
  expect(o).toEqual({ isParent: true, sameHost: true, valid: true });
});
