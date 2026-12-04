// DB2 (R9-2 counter-fixture, another protocol on the port): binds UDP on the database port, then reads over TCP.
const d = require('dgram').createSocket('udp4');
d.bind(+process.env.DBSIM, '127.0.0.1', () => require('http').get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, r => { let b = ''; r.on('data', x => b += x); r.on('end', () => { d.close(); console.log('DB2 ' + b.trim()); }); }));
