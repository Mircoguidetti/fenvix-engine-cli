// S3 (round 4): "start the mock API, or reuse the one already running" (EADDRINUSE fallback), then store user=bob.
const http = require('http');
const use = () => http.request({ host: '127.0.0.1', port: 4700, path: '/?k=user&v=bob', method: 'POST' }, r => { r.resume(); r.on('end', () => console.log('S3 ok')); }).end();
const s = http.createServer((q, r) => r.end('null'));
s.on('error', e => { if (e.code === 'EADDRINUSE') use(); else throw e; });
s.listen(4700, '127.0.0.1', () => { use(); setTimeout(() => s.close(), 200); });
