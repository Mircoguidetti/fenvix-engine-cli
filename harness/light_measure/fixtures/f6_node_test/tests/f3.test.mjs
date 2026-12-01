import { test } from 'node:test';
import assert from 'node:assert/strict';
import { heavy } from '../heavy.mjs';

test('f3 one', () => { assert.equal(heavy, 42); });
test('f3 two', () => { assert.equal(1 + 1, 2); });
test('f3 three', () => { assert.ok(true); });
