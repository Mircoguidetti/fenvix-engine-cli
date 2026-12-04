const cp = require('child_process');
const c = cp.spawn(process.execPath, ['-e', "require('net').createServer(s => s.end('hi')).listen(4555, '127.0.0.1')"], { detached: true, stdio: 'ignore' });
c.unref(); setTimeout(() => console.log('X2 ok'), 500);
