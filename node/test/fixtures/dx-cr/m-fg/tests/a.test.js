const cp = require('node:child_process');
describe('a', () => it('a spawns a child', () => { cp.spawnSync(process.execPath, ['-e', '1']); }));
