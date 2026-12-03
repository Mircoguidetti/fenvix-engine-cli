// T (round 3 BLOCKING 5): opens a pseudo-terminal, like a node-pty or `script`/`expect` test of an interactive CLI.
const r = require('child_process').spawnSync('python3', ['-c', 'import os; m, s = os.openpty(); print(os.ttyname(s).rsplit("/", 1)[0])'], { encoding: 'utf8' });
console.log('T pty=' + (r.status === 0 ? 'ok ' + r.stdout.trim() : r.stderr.trim().split('\n').pop()));
