import { execFileSync } from 'node:child_process';
import { test, expect } from 'vitest';
test('static import, spawns', () => { expect(execFileSync(process.execPath, ['-e', 'process.stdout.write("1")']).toString()).toBe('1'); });
