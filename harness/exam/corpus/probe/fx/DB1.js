// DB1 (R9-2 control): reads from the lane's database stand-in (DBSIM, a server outside the job's tree) on 127.0.0.1.
require('http').get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, r => { let b = ''; r.on('data', d => b += d); r.on('end', () => console.log('DB1 ' + b.trim())); });
