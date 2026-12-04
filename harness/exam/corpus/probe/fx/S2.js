require('http').get('http://127.0.0.1:4700/?k=user', r => { let b = ''; r.on('data', d => b += d); r.on('end', () => console.log('S2 user=' + b)); });
