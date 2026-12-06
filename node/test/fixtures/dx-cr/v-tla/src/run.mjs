export const run = async (args) => { const cp = await import('node:child_process'); return cp.spawnSync(process.execPath, args, { encoding: 'utf8' }).stdout; };
