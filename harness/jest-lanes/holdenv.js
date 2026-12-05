'use strict';
// Block J, J-4: the per-file holds of the Jest lanes prototype, as a test environment that wraps the project's own.
//
//   S <key>  before the project's environment is set up (the file's start: nothing of the file has run)
//   R <key>  at jest-circus `test_fn_start` of the FIRST test of the file (after its beforeAll and beforeEach hooks,
//            before its body): the reset hold. Per file, not per process: Jest's workers are persistent, and the
//            environment is created once per file.
//   E <key>  after the project's environment is torn down (the file's handles are closed)
//
// A hold writes "<kind> <key>\n" to $JLANES_DIR/hold (a FIFO) and blocks until the controller writes a line to
// $JLANES_DIR/ack (a FIFO). Without JLANES_DIR the environment is the project's, unchanged.
// $JLANES_BASE_ENV names the project's environment module (absolute path).
const fs = require('node:fs');
const path = require('node:path');

const baseModule = require(process.env.JLANES_BASE_ENV);
// a project's environment exports the class; jest-environment-node exports it as TestEnvironment
const Base = baseModule.TestEnvironment || baseModule.default || baseModule;
const DIR = process.env.JLANES_DIR || '';
const ROOT = process.env.JLANES_ROOT || process.cwd();

function hold(kind, file) {
  if (!DIR) return;
  const key = path.relative(ROOT, file);
  fs.writeFileSync(path.join(DIR, 'hold'), `${kind} ${key} ${process.pid}\n`);
  const fd = fs.openSync(path.join(DIR, 'ack'), 'r');
  try {
    const b = Buffer.alloc(64);
    while (fs.readSync(fd, b, 0, 64, null) > 0) { /* drain to EOF: the controller closes after one line */ }
  } finally { fs.closeSync(fd); }
}

class HoldEnvironment extends Base {
  constructor(config, context) {
    super(config, context);
    this.jlanesFile = context.testPath;
    this.jlanesReset = false;
  }

  async setup() {
    hold('S', this.jlanesFile);
    await super.setup();
  }

  async handleTestEvent(event, state) {
    if (super.handleTestEvent) await super.handleTestEvent(event, state);
    if (event.name === 'test_fn_start' && !this.jlanesReset) {
      this.jlanesReset = true;
      hold('R', this.jlanesFile);
    }
  }

  async teardown() {
    await super.teardown();
    hold('E', this.jlanesFile);
  }
}

module.exports = HoldEnvironment;
