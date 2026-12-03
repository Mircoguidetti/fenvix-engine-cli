// DB2 (R9-2 counter-fixture, another protocol on the port), Postgres form: binds UDP on the database port, then queries.
const d = require('dgram').createSocket('udp4');
d.bind(+process.env.DBSIM, '127.0.0.1', () => { const r = require('./pgq.js').read(); d.close(); console.log('DB2 ' + r); });
