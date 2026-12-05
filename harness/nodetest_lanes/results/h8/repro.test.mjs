import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
import pg from '/root/h/src/deploy/node_modules/pg/lib/index.js';
test('create then psql', async () => {
  const c = new pg.Client('postgresql://postgres@localhost:54329/postgres'); await c.connect();
  const name = `dett_${process.pid}`;
  await c.query(`drop database if exists ${name}`); const r = await c.query(`create database ${name}`);
  console.log('pid', process.pid, 'cmd', r.command, 'list', (await c.query("select datname from pg_database where datname like 'dett%'")).rows.map(x=>x.datname));
  console.log(execFileSync('psql', ['postgresql://postgres@localhost:54329/postgres', '-Atc', "select string_agg(datname, ',') from pg_database where datname like 'dett%'"]).toString());
  console.log(execFileSync('psql', [`postgresql://postgres@localhost:54329/${name}`, '-Atc', 'select 1']).toString());
  await c.query(`drop database ${name} with (force)`); await c.end();
});
