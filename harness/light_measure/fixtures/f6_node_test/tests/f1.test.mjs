import { test } from 'node:test';
import assert from 'node:assert/strict';
import { heavy } from '../heavy.mjs';

test('f1 one', () => { assert.equal(heavy, 42); });
test('f1 two', () => { assert.equal(1 + 1, 2); });
test('f1 three', () => { assert.ok(true); });
