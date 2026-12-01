import { test, expect } from 'vitest';
test('a4', () => { expect(1 + 1).toBe(2); });
test('b4', () => { expect('x').toBe('x'); });
test('c4', () => { expect([1]).toHaveLength(1); });
