import os from 'node:os';
import { spawnSync } from 'node:child_process';
const HOST = os.hostname();          // module level: read once, at import
const PID = process.pid;
export function writeClaim(f, fs) { fs.writeFileSync(f, JSON.stringify({ pid: PID, host: HOST, until: Date.now() + 59000 })); }
export function check(child, f) { return JSON.parse(spawnSync(process.execPath, [child, f], { encoding: 'utf8' }).stdout); }
