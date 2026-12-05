import { test } from 'node:test';
import net from 'node:net';
test('connects to the lane service on 54329', async () => {
  await new Promise((res, rej) => { const s = net.connect(54329, '127.0.0.1', () => { s.end(); res(); }); s.on('error', rej); });
});
