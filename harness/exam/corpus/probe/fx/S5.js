// S5 (round 5): binds UDP 4700 (succeeds: the prelude's server is TCP 4700), then stores user=carol over TCP 4700.
const d = require('dgram').createSocket('udp4');
d.bind(4700, '127.0.0.1', () => require('http').request({ host: '127.0.0.1', port: 4700, path: '/?k=user&v=carol', method: 'POST' },
  r => { r.resume(); r.on('end', () => { d.close(); console.log('S5 ok udp-bound'); }); }).end());
