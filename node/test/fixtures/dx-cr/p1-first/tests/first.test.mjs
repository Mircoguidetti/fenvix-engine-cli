import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// a test whose outcome depends on what an earlier run left in the workspace (a generated file it expects to find,
// a migration marker, a warm cache dir): on a fresh checkout, as in every CI job, it fails
test('the generated file exists before the test writes it', () => {
  const out = path.join(import.meta.dirname, '..', 'gen', 'schema.json');
  const had = fs.existsSync(out);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, '{}');
  expect(had).toBe(true);
});
