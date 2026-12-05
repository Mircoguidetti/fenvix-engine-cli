import { test } from 'node:test';
import net from 'node:net';
test('connects to 54399, which no lane service bound', async () => {
  await new Promise((res) => { const s = net.connect(54399, '127.0.0.1', () => { s.end(); res(); }); s.on('error', () => res()); });
});
