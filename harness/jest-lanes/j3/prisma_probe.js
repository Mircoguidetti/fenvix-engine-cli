'use strict';
// J-3: what Prisma's library query engine asks the system for while it does its job, counted between two markers
// (the same method as docs/NATIVE-AUDITS.md for unrs). Run from the project directory under strace -f:
//   strace -f -qq -e trace=<set> -o out node prisma_probe.js
// The engine is loaded and connected BEFORE MARK-START (so loading and the first connect are measured separately,
// between MARK-LOAD and MARK-START), then 50 queries run between MARK-START and MARK-END.
const fs = require('node:fs');
const path = require('node:path');
const { PrismaClient } = require(path.join(process.cwd(), 'node_modules/@prisma/client'));
const mark = (m) => fs.writeSync(1, `${m}\n`);
(async () => {
  mark('MARK-LOAD');
  const p = new PrismaClient({ datasources: { db: { url: process.env.DATABASE_URL } } });
  await p.$connect();
  mark('MARK-START');
  for (let i = 0; i < 50; i++) await p.$queryRaw`select ${i}::int as n, now() as t`;
  mark('MARK-END');
  await p.$disconnect();
})().catch((e) => { console.error(e); process.exit(1); });
