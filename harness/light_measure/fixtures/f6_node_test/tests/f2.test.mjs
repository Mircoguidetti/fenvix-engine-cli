import { test } from 'node:test';
import assert from 'node:assert/strict';
import { heavy } from '../heavy.mjs';

test('f2 one', () => { assert.equal(heavy, 42); });
test('f2 two', () => { assert.equal(1 + 1, 2); });
test('f2 three', () => { assert.ok(true); });
