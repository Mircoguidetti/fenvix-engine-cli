// A file that starts child processes runs on the real clock and timers (DX-1; DX-2's second line supersedes P3 for
// such files: new-brain main-eng-review-detjs-child-pid-clock, DX-11). The outer test times this file too.
import { test, expect } from 'vitest';
import { spawnSync } from 'node:child_process';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

test('a test that started a child process: its timers are real (a 1.5 s sleep takes 1.5 s)', async () => {
  expect(spawnSync(process.execPath, ['-e', '0']).status).toBe(0);
  const t0 = Date.now();
  await sleep(1500);
  expect(Date.now() - t0).toBeGreaterThanOrEqual(1400);
}, 30000);

test('async spawn: a poll loop for a file a detached helper writes passes', async () => {
  const { spawn } = await import('node:child_process');
  const fs = await import('node:fs');
  const os = await import('node:os');
  const path = await import('node:path');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'det-child-async-'));
  const marker = path.join(dir, 'marker.txt');
  const helper = `setTimeout(() => require('node:fs').writeFileSync(${JSON.stringify(marker)}, 'close'), 300);`;
  const launcher = `require('node:child_process').spawn(process.execPath, ['-e', ${JSON.stringify(helper)}], { detached: true, stdio: 'ignore' }).unref();`;
  await new Promise((r) => spawn(process.execPath, ['-e', launcher], { stdio: 'ignore' }).on('exit', r));
  const deadline = Date.now() + 4000;
  while (Date.now() < deadline) {
    if (fs.existsSync(marker)) break;
    await sleep(20);
  }
  expect(fs.readFileSync(marker, 'utf8')).toBe('close');
});

