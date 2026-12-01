import { defineConfig } from 'vitest/config';
export default defineConfig({ test: { setupFiles: ['./setup.js'], include: ['tests/**/*.test.js'] } });
