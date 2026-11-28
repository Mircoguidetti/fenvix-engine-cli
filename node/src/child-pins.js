'use strict';
// Preload for a Node child process that test code starts under --det (P3 option 4, founder D1 = A, 2026-11-28,
// experiment build claude/p3-exp-pins): the child sees the same pinned host name and CPU count as the test process
// (design A, src/volatile.js), so a value the test and its child compare (codex-multi-auth's file lock names its owner
// by a hash of os.hostname(); ironcurtain sizes a workload from os.cpus()) agrees between them.
//
// Only these pins: the child runs no other control of the engine (no virtual clock, pid, seeds or trace). Loaded with
// `--require` through the child's NODE_OPTIONS (src/children.js), so only Node children get it; a non-Node child (a
// shell `hostname`, `nproc`) still sees the machine.
const os = require('node:os');
const volatile = require('./volatile');

const patcher = { set(o, k, v) { Object.defineProperty(o, k, { value: v, writable: true, configurable: true }); } };
patcher.set(os, 'hostname', () => volatile.PINNED_HOSTNAME);
volatile.pinCpus(patcher);
