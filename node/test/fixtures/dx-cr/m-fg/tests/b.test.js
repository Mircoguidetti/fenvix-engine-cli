const assert = require('node:assert/strict');
describe('b', () => {
  let t;
  before(() => { t = Date.now(); });
  it('b: an even millisecond', () => { assert.equal(t % 2, 0); });
});
