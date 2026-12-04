const fs=require('fs'),cp=require('child_process'),os=require('os'),p=require('path');
fs.writeFileSync('side/fxdir/new.txt','n'); fs.writeFileSync('side/st/rv-lock','1');
cp.execSync('touch -d 2001-01-01 side/st/rv-old.txt'); cp.execSync('echo 1 > /dev/shm/rv-flag');
fs.writeFileSync(fs.mkdtempSync(p.join(os.tmpdir(),'a-'))+'/x','x'); console.log('A ok');
