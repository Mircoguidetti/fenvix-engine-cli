const s=require('net').createServer();s.on('error',e=>console.log('H listen='+e.code));s.listen(18555,'127.0.0.1',()=>{console.log('H listen=ok');s.close()});
