// S8 (round 5, R8-1 counter-fixture, the other lane): listens on TCP 4700 with reusePort in its own window and GETs user
// 20 times through 4700; prints whether any answer was S7's "dave" (serial: yes, S7 ran before in the same prelude).
const http = require('http'), srv = http.createServer((q, r) => r.end('null'));
srv.listen({ port: 4700, host: '127.0.0.1', reusePort: true }, async () => {
  const get = () => new Promise(res => http.get({ host: '127.0.0.1', port: 4700, path: '/?k=user', agent: false }, r => { let b = ''; r.on('data', x => b += x); r.on('end', () => res(b)); }));
  let seen = false; for (let i = 0; i < 20; i++) if ((await get()) === '"dave"') seen = true;
  srv.close(); console.log('S8 saw-dave=' + seen); });
