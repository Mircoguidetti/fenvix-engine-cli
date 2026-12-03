// c (slice 2): an abstract-namespace unix socket (private per network namespace, shared in serial): a door under M3a
import { test, expect } from 'vitest';
import net from 'node:net';
test('c abstract socket', async () => {
  const code = await new Promise((r) => { const c = net.connect('\0fenvix-p4-abstract'); c.on('connect', () => { c.destroy(); r('connected'); }); c.on('error', (e: any) => r(e.code)); });
  expect(code).toBe('ECONNREFUSED');
});
