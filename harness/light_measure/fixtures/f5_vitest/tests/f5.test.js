import { test, expect } from 'vitest';
import { heavy } from '../heavy.js';
test('a5', () => { expect(heavy).toBe(42); });
test('b5', () => { expect('x').toBe('x'); });
test('c5', () => { expect([1]).toHaveLength(1); });
