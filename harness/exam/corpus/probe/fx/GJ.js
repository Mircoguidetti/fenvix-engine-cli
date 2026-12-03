// round 7 reviewer: lane 2's first file; TDN=1: appends to the shared log; TDNDB=1: inserts a row
if (process.env.TDN) require('fs').appendFileSync('/home/runner/r2e2e/log.txt', 'GJ\n');
if (process.env.TDNDB) { const q = require('http').request({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db?add=gj', method: 'POST', agent: false }, s => { s.resume(); s.on('end', () => console.log('GJ ok')); }); q.on('error', e => console.log('GJ err ' + e.code)); q.end(); }
else console.log('GJ ok');
