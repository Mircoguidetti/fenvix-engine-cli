require('http').request({ host: '127.0.0.1', port: 4700, path: '/?k=user&v=alice', method: 'POST' }, r => { r.resume(); r.on('end', () => console.log('S1 ok')); }).end();
