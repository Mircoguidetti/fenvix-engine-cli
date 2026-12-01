import { test, expect } from 'vitest';
import { heavy } from '../heavy.js';
test('a3', () => { expect(heavy).toBe(42); });
test('b3', () => { expect('x').toBe('x'); });
test('c3', () => { expect([1]).toHaveLength(1); });
