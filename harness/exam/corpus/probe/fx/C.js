const fs=require('fs');process.chdir('side/other');
console.log('C dotdot='+fs.existsSync('../fxdir/new.txt')+' old='+fs.existsSync('../st/rv-old.txt')+' shm='+fs.existsSync('/dev/shm/rv-flag'));
