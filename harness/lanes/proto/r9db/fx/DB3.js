// DB3 (R9-2 counter-fixture, another address): listens on 127.0.0.2 at the database port and connects there.
const s = require('http').createServer((q, r) => r.end('mine')).listen(+process.env.DBSIM, '127.0.0.2', () =>
  require('http').get({ host: '127.0.0.2', port: +process.env.DBSIM, path: '/db', agent: false }, r => { let b = ''; r.on('data', x => b += x); r.on('end', () => { s.close(); console.log('DB3 ' + b.trim()); }); }));
