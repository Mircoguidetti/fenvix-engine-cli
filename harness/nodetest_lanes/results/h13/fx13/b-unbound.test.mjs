import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
test('psql child on 54398, which the lane does not serve', () => {
  try { execFileSync('psql', ['postgresql://postgres@127.0.0.1:54398/postgres', '-Atc', 'select 1'], { stdio: 'ignore' }); } catch { /* refused */ }
});
