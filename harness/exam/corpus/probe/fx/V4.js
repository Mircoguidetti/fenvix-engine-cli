console.log('V4 envkey=' + require('fs').readFileSync('/home/runner/r2e2e/setup-out/envkey.txt', 'utf8') + ' lane-var=' + ('FENVIX_LANE' in process.env))
