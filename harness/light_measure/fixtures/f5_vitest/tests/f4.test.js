import { test, expect } from 'vitest';
import { heavy } from '../heavy.js';
test('a4', () => { expect(heavy).toBe(42); });
test('b4', () => { expect('x').toBe('x'); });
test('c4', () => { expect([1]).toHaveLength(1); });
