const assert = require('node:assert/strict'); const os = require('node:os');
describe('b', () => {
  let pid, host, t;
  before(() => { pid = process.pid; host = os.hostname(); t = Date.now(); });
  it('b: the pid and host the before hook read are the test body\'s', () => {
    console.log('B-SAW', JSON.stringify({ hookPid: pid, bodyPid: process.pid, hookHost: host, bodyHost: os.hostname(), hookT: new Date(t).toISOString(), bodyT: new Date().toISOString() }));
    assert.equal(pid, process.pid); assert.equal(host, os.hostname());
  });
});
