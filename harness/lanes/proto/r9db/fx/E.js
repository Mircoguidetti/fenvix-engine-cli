const fs=require('fs'),os=require('os'),p=require('path');const d=fs.mkdtempSync(p.join(os.tmpdir(),'e-'));fs.writeFileSync(d+'/y','y');
console.log('E own='+fs.readFileSync(d+'/y','utf8')+' a='+fs.readFileSync('side/fxdir/a.txt','utf8').trim());
