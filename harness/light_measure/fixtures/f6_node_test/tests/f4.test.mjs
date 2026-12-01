import { test } from 'node:test';
import assert from 'node:assert/strict';
import { heavy } from '../heavy.mjs';

test('f4 one', () => { assert.equal(heavy, 42); });
test('f4 two', () => { assert.equal(1 + 1, 2); });
test('f4 three', () => { assert.ok(true); });
