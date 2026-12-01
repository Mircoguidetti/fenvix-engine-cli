import { test, expect } from 'vitest';
import { heavy } from '../heavy.js';
test('a2', () => { expect(heavy).toBe(42); });
test('b2', () => { expect('x').toBe('x'); });
test('c2', () => { expect([1]).toHaveLength(1); });
