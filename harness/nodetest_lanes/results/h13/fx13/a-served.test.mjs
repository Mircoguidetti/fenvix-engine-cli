import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
test('psql child on the lane service 54329', () => {
  execFileSync('psql', ['postgresql://postgres@127.0.0.1:54329/postgres', '-Atc', 'select 1']);
});
