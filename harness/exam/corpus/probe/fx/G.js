require('fs').writeFileSync('gen.js','module.exports = { v: 2 };'); console.log('G fresh='+require('./gen.js').v+' served='+process.env.SERVED);
