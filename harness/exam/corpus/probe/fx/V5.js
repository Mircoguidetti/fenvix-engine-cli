// V5 (round 5, R8-2 counter-fixture): reads what the prelude saw of its own process (argv, cwd, ids, umask, hostname,
// limits, the engine directory's listing at the prelude) and prints it; PROVEN only if it equals the serial run's.
console.log('V5 inputs=' + require('fs').readFileSync('/home/runner/r2e2e/setup-out/inputs.json', 'utf8'));
