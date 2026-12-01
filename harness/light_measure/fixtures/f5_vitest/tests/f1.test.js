import { test, expect } from 'vitest';
import { heavy } from '../heavy.js';
test('a1', () => { expect(heavy).toBe(42); });
test('b1', () => { expect('x').toBe('x'); });
test('c1', () => { expect([1]).toHaveLength(1); });
