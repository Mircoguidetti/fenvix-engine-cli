const { parentPort, workerData } = require('node:worker_threads');
const cp = require('node:child_process');
parentPort.postMessage(cp.spawnSync(process.execPath, workerData, { encoding: 'utf8' }).stdout);
