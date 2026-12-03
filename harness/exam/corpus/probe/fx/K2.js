const s = require('net').connect(4555, '127.0.0.1');
s.on('connect', () => { console.log('K2 up=true'); s.destroy() }); s.on('error', () => console.log('K2 up=false'))
