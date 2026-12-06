import { test, expect } from 'vitest';
test('b pure', () => { expect(Date.now()).toBeGreaterThan(0); });
