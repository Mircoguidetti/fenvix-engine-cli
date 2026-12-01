import { test, expect } from 'vitest';
test('a5', () => { expect(1 + 1).toBe(2); });
test('b5', () => { expect('x').toBe('x'); });
test('c5', () => { expect([1]).toHaveLength(1); });
