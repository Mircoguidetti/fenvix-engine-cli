// S4 (round 4): the same fallback, then read user.
const http = require('http');
const use = () => http.get('http://127.0.0.1:4700/?k=user', r => { let b = ''; r.on('data', d => b += d); r.on('end', () => { console.log('S4 user=' + b); }); });
const s = http.createServer((q, r) => r.end('null'));
s.on('error', e => { if (e.code === 'EADDRINUSE') use(); else throw e; });
s.listen(4700, '127.0.0.1', () => { use(); setTimeout(() => s.close(), 200); });
