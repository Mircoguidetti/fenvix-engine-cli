// round 7 reviewer: a database writer (lane 1), Postgres form; GWF=1 also writes the shared file and the log
const fs = require('fs');
if (process.env.GWF) { fs.writeFileSync('/home/runner/r2e2e/shared.txt', 'gw'); fs.appendFileSync('/home/runner/r2e2e/log.txt', 'GW\n'); }
const r = require('./pgq.js').add('gw'); console.log(r.startsWith('err') ? 'GW ' + r : 'GW ok');
