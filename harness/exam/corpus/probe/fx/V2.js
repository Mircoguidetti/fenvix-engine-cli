// V2 (round 4): reads what the prelude wrote about the run (count of files, whether an e2e file is in it).
console.log('V2 files=' + require('fs').readFileSync('/home/runner/r2e2e/setup-out/files.json', 'utf8'));
