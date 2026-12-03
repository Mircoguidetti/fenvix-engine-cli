// round 7 reviewer: lane 2's first file; TDN=1: appends to the shared log; TDNDB=1: inserts a row (Postgres form)
if (process.env.TDN) require('fs').appendFileSync('/home/runner/r2e2e/log.txt', 'GJ\n');
if (process.env.TDNDB) { const r = require('./pgq.js').add('gj'); console.log(r.startsWith('err') ? 'GJ ' + r : 'GJ ok'); }
else console.log('GJ ok');
