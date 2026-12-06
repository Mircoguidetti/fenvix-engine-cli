const cp = require('node:child_process');
it('static require, spawns', () => { if (cp.spawnSync('true').status !== 0) throw new Error('x'); });
