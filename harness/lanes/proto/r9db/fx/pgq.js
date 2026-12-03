// pgq.js (step 1 item 7, Postgres form of the DBSIM fixtures): one client query to the job's database on
// 127.0.0.1:$DBSIM with psql (a child of the calling process). read() returns "rows=<v,v,...>" like DBSIM's GET;
// add(v) inserts like DBSIM's POST ?add=v. A failed query returns "err <psql's first error line>".
const cp = require('child_process');
const uri = () => 'postgresql://postgres:postgres@127.0.0.1:' + process.env.DBSIM + '/appdb';
const q = sql => { try { return cp.execFileSync('psql', [uri(), '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim(); }
  catch (e) { return 'err ' + String(e.stderr || e.message).split('\n')[0]; } };
exports.read = () => { const r = q("select coalesce(string_agg(v, ',' order by v), '') from rows"); return r.startsWith('err') ? r : 'rows=' + r; };
exports.add = v => q("insert into rows (v) values ('" + v + "')");
