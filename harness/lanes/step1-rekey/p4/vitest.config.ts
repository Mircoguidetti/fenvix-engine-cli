// P4 fixture project (block A step-1 trip, probe P4): M3a's counter-fixtures. One fresh fork per file (M5).
// cache: false, so Vitest's default sequencer orders files by size: a, x, b, c (padding below keeps that order).
import { defineConfig } from 'vitest/config';
export default defineConfig({ test: { pool: 'forks', include: ['test/*.test.ts'], cache: false } });
