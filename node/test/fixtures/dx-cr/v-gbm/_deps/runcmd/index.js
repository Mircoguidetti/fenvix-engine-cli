'use strict';
const cp = process.getBuiltinModule('node:child_process');
exports.run = (args) => cp.spawnSync(process.execPath, args, { encoding: 'utf8' }).stdout;
