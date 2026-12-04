// DB4 (R9-2 control, later in the same lane): reads the database stand-in again after DB1's connection left a
// TIME-WAIT socket on the port; it must stay PROVEN (TIME-WAIT cannot take a new connect).
require('http').get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, r => { let b = ''; r.on('data', d => b += d); r.on('end', () => console.log('DB4 ' + b.trim())); });
