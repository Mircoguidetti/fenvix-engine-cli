// round 7 reviewer: a database writer (lane 1); GWF=1 also writes the shared file and the log
const fs = require('fs'), http = require('http');
if (process.env.GWF) { fs.writeFileSync('/home/runner/r2e2e/shared.txt', 'gw'); fs.appendFileSync('/home/runner/r2e2e/log.txt', 'GW\n'); }
const q = http.request({ host: '127.0.0.1', port: +(process.env.DBSIM || 5433), path: '/db?add=gw', method: 'POST', agent: false }, s => { s.resume(); s.on('end', () => console.log('GW ok')); });
q.on('error', e => console.log('GW err ' + e.code)); q.end();
