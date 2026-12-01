import { test, expect } from 'vitest';
test('a1', () => { expect(1 + 1).toBe(2); });
test('b1', () => { expect('x').toBe('x'); });
test('c1', () => { expect([1]).toHaveLength(1); });
