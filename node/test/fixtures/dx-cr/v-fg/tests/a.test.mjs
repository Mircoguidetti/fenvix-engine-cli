import { test, expect } from 'vitest';
import * as cp from 'node:child_process';
test('a: even ms (no child in this test)', () => { expect(Date.now() % 2).toBe(0); });
test('a: spawns', () => { cp.spawnSync(process.execPath, ['-e', '1']); });
