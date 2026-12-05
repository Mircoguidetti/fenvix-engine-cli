// One worker process for every file, as rekey's apps/api config (Vitest 2: forks singleFork; here Vitest 5:
// maxWorkers 1, isolate false), and a small heap: what a finished file's hooks hold must be collectable, as without detjs
export default { test: { include: ['t/**/*.test.mjs'], pool: 'forks', maxWorkers: 1, isolate: false, fileParallelism: false, execArgv: ['--expose-gc'] } };
