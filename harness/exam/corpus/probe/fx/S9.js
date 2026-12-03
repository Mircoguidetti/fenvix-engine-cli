// S9 (round 6): stores user=erin in the runner main's mock API (the main listens during the file's window).
require('http').request({ host: '127.0.0.1', port: 4700, path: '/?k=user&v=erin', method: 'POST', agent: false }, r => { r.resume(); r.on('end', () => console.log('S9 ok')); }).end();
