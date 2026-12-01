import { test, expect } from 'vitest';
test('a2', () => { expect(1 + 1).toBe(2); });
test('b2', () => { expect('x').toBe('x'); });
test('c2', () => { expect([1]).toHaveLength(1); });
