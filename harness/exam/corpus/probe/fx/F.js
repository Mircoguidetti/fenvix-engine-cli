const s=require('net').connect(18555,'127.0.0.1');s.on('connect',()=>{console.log('F up=true');s.destroy()});s.on('error',()=>console.log('F up=false'));
