'use strict';
const fs = require('node:fs'); const os = require('node:os');
const w = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
process.stdout.write(JSON.stringify({ isParent: w.pid === process.ppid, sameHost: w.host === os.hostname(), valid: w.until > Date.now() }));
