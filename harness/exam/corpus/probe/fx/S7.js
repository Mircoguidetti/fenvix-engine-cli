// S7 (round 5, R8-1 counter-fixture, SO_REUSEPORT; run with REUSE=1, so the prelude's mock API on TCP 4700 listens with
// reusePort): S7 listens on TCP 4700 with reusePort in its own window (the bind returns 0) and POSTs user=dave 20 times
// through 4700; about half the connects reach the prelude's state.
const http = require('http'), srv = http.createServer((q, r) => r.end('null'));
srv.listen({ port: 4700, host: '127.0.0.1', reusePort: true }, async () => {
  const req = p => new Promise(res => http.request({ host: '127.0.0.1', port: 4700, path: p, method: 'POST', agent: false }, r => { r.resume(); r.on('end', res); }).end());
  for (let i = 0; i < 20; i++) await req('/?k=user&v=dave');
  srv.close(); console.log('S7 ok'); });
