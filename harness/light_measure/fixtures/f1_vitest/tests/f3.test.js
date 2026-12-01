import { test, expect } from 'vitest';
test('a3', () => { expect(1 + 1).toBe(2); });
test('b3', () => { expect('x').toBe('x'); });
test('c3', () => { expect([1]).toHaveLength(1); });
