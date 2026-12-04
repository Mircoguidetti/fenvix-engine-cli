// S10 (round 6): reads user from the runner main's mock API.
require('http').get({ host: '127.0.0.1', port: 4700, path: '/?k=user', agent: false }, r => { let b = ''; r.on('data', d => b += d); r.on('end', () => console.log('S10 user=' + b)); });
