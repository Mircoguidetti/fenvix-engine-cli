import { test, expect, beforeAll } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import * as cp from 'node:child_process';
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
let f;
beforeAll(() => { f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvvh-')), 'c.json'); fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 })); });
test('claim from beforeAll', () => { const o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout); console.log('CHILD-SAW', JSON.stringify(o)); expect(o).toEqual({ isParent: true, sameHost: true, valid: true }); });
