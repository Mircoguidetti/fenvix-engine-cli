'use strict';
// Block J, J-4: the custom Jest runner of the lanes prototype (`--runner=<this file>`), for Jest 29 and 30.
//
// Every lane runs the SERIAL command line with the full file list, so everything before the first file (config,
// globalSetup, the runner main's start) is the serial run's. Then, in runTests:
//   P <pre>  the pre hold, in the runner main, before any file starts
//   after the ack it reads $JLANES_DIR/lane (one file per line, relative to $JLANES_ROOT), written by the engine
//   during the pre hold, and runs only those files, in Jest's own order. Without the file, all files run.
// The per-file holds (S, R, E) are holdenv.js's. Without JLANES_DIR this is Jest's own runner, unchanged.
const fs = require('node:fs');
const path = require('node:path');

const ROOT = process.env.JLANES_ROOT || process.cwd();
const Base = require(require.resolve('jest-runner', { paths: [ROOT] })).default;
const DIR = process.env.JLANES_DIR || '';

function hold(kind, key) {
  fs.writeFileSync(path.join(DIR, 'hold'), `${kind} ${key} ${process.pid}\n`);
  const fd = fs.openSync(path.join(DIR, 'ack'), 'r');
  try {
    const b = Buffer.alloc(64);
    while (fs.readSync(fd, b, 0, 64, null) > 0) { /* to EOF */ }
  } finally { fs.closeSync(fd); }
}

class LaneRunner extends Base {
  async runTests(tests, watcher, ...rest) {
    if (DIR) {
      fs.writeFileSync(path.join(DIR, 'order.txt'), tests.map((t) => path.relative(ROOT, t.path)).join('\n') + '\n');
      hold('P', '<pre>');
      let mine = null;
      try { mine = new Set(fs.readFileSync(path.join(DIR, 'lane'), 'utf8').split('\n').filter(Boolean)); } catch { mine = null; }
      if (mine) tests = tests.filter((t) => mine.has(path.relative(ROOT, t.path)));
    }
    return super.runTests(tests, watcher, ...rest);
  }
}

module.exports = LaneRunner;
