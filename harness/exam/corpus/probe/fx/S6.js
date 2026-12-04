// S6 (round 5): binds UDP 4700, then reads user over TCP 4700.
const d = require('dgram').createSocket('udp4');
d.bind(4700, '127.0.0.1', () => require('http').get('http://127.0.0.1:4700/?k=user',
  r => { let b = ''; r.on('data', x => b += x); r.on('end', () => { d.close(); console.log('S6 user=' + b); }); }));
