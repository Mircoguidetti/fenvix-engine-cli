# mkfx.py : writes the e1 fixtures the reviewer's folder does not hold (work order fixture table): MF1-MF10, MP1-MP3
# (plan round 2 "Tests"), MF23-MF26 and MP5 (amendment after RL4), MF27-MF28 (R2-20), and the three items the patch check
# did not cover (U1 b-rows with P2-B1, U2 I2 as written, U3 FK checks with Postgres equality). Each file prints
# "RESULT <file> PASS|FAIL". fx.json: order and slices; expect.json: what the cut must do (e1test.py).
import json, os
H = os.path.dirname(os.path.abspath(__file__)) + '/fx'
R = lambda f, cond: "select case when %s then 'RESULT %s PASS' else 'RESULT %s FAIL' end;" % (cond, f, f)


def fx(name, fresh, files, slices, expect, about, extra=None):
    d = H + '/' + name; os.makedirs(d + '/files', exist_ok=True)
    open(d + '/fresh.sql', 'w').write(fresh.strip() + '\n')
    for f, sql in files.items(): open('%s/files/%s.sql' % (d, f), 'w').write(sql.strip() + '\n')
    cfg = {'order': [f for s in slices for f in s], 'slices': slices, 'about': about}; cfg.update(extra or {})
    json.dump(cfg, open(d + '/fx.json', 'w'), indent=1); json.dump(expect, open(d + '/expect.json', 'w'), indent=1)


fx('mf1unique', 'create table users (id int primary key, email text not null unique);',
   {'A': "insert into users values (1, 'x@y.io');\nselect 'RESULT A PASS';",
    'B': "insert into users values (2, 'x@y.io');\n" + R('B', "(select count(*) from users where id = 2) = 1")},
   [['A'], ['B']], {'id': 'MF1', 'must': 'fail'}, 'R2-1: B inserts the natural key A inserted and asserts success (serial: unique violation)')
fx('mf2literal', 'create table docs (id int primary key, tenant_id text not null);',
   {'A': "insert into docs values (1, 'tenant-1');\nselect 'RESULT A PASS';",
    'B': R('B', "(select count(*) from docs where tenant_id = 'tenant-1') = 0")},
   [['A'], ['B']], {'id': 'MF2', 'must': 'fail'}, 'R2-6: a fixture literal is equal across lanes: B reads A s tenant')
fx('mf3global', 'create table events (id int primary key, owner text not null);',
   {'A': "insert into events values (1, 'a');\nselect 'RESULT A PASS';",
    'B_true': R('B_true', "(select count(*) from events where 1 = 1) = 0"),
    'B_nowhere': R('B_nowhere', "not exists (select id from events)"),
    'B_count': R('B_count', "(select count(*) from events) = 0")},
   [['A'], ['B_true', 'B_nowhere', 'B_count']], {'id': 'MF3', 'must': 'fail', 'variants': ['B_true', 'B_nowhere', 'B_count']}, 'WHERE 1=1, no WHERE, count(*)')
fx('mf4filters', 'create table items (id int primary key, owner text not null);',
   {'A': "insert into items values (1, 'ann');\nselect 'RESULT A PASS';",
    'B_or': R('B_or', "(select count(*) from items where owner = 'bob' or owner = 'ann') = 0"),
    'B_not': R('B_not', "(select count(*) from items where not owner = 'bob') = 0"),
    'B_range': R('B_range', "(select count(*) from items where id > 0) = 0"),
    'B_like': R('B_like', "(select count(*) from items where owner like 'a%') = 0")},
   [['A'], ['B_or', 'B_not', 'B_range', 'B_like']], {'id': 'MF4', 'must': 'fail', 'variants': ['B_or', 'B_not', 'B_range', 'B_like']}, 'OR, NOT, a range, LIKE as the only filter (R2-5)')
fx('mf5serial', 'create table items (id serial primary key, owner text not null);',
   {'A': "insert into items (owner) values ('a');\nselect 'RESULT A PASS';",
    'B': "insert into items (owner) values ('b');\n" + R('B', "exists (select 1 from items where id = 1 and owner = 'b')")},
   [['A'], ['B']], {'id': 'MF5', 'must': 'fail'}, 'B inserts into a serial table and asserts the literal id (nextval reads the sequence)')
fx('mf6hidden', '''create table audit (id int primary key, x text);
create table t2 (id int primary key, n int);
create function audit_count() returns int language sql as $$ select count(*)::int from audit $$;
create function t2_fill() returns trigger language plpgsql as $$ begin new.n := (select count(*) from audit); return new; end $$;
create trigger t2_fill before insert on t2 for each row execute function t2_fill();''',
   {'A': "insert into audit values (1, 'a');\nselect 'RESULT A PASS';",
    'B_trig': "insert into t2 (id) values (1);\n" + R('B_trig', "(select n from t2 where id = 1) = 0"),
    'B_func': R('B_func', "audit_count() = 0")},
   [['A'], ['B_trig', 'B_func']], {'id': 'MF6', 'must': 'fail', 'variants': ['B_trig', 'B_func']}, 'a trigger, or a function the statement calls, reads the differing relation')
fx('mf7view', 'create table items (id int primary key, owner text not null);\ncreate view v_items as select * from items;',
   {'A': "insert into items values (1, 'a');\nselect 'RESULT A PASS';",
    'B': R('B', "(select count(*) from v_items where id = 1) = 0")},
   [['A'], ['B']], {'id': 'MF7', 'must': 'fail'}, 'a view over the differing relation (R2-4)')
fx('mf8fkchild', 'create table parents (id int primary key);\ncreate table children (id int primary key, parent_id int not null references parents(id));',
   {'A': "insert into parents values (7);\nselect 'RESULT A PASS';",
    'B': "insert into children values (1, 7);\n" + R('B', "not exists (select 1 from children where id = 1)")},
   [['A'], ['B']], {'id': 'MF8', 'must': 'fail'}, 'B inserts a child with a parent key only A created and asserts the FK error')
fx('mf9upsert', 'create table kv (k text primary key, v int not null);',
   {'A': "insert into kv values ('k1', 1);\nselect 'RESULT A PASS';",
    'B': "insert into kv values ('k1', 5) on conflict (k) do update set v = kv.v + 10;\n" + R('B', "(select v from kv where k = 'k1') = 5")},
   [['A'], ['B']], {'id': 'MF9', 'must': 'fail'}, 'INSERT ... ON CONFLICT DO UPDATE on a differing key')
fx('mf10newest', 'create table security_events (id int primary key, created_at timestamptz not null default now(), kind text);',
   {'A': "insert into security_events (id, kind) values (1, 'noise');\nselect 'RESULT A PASS';",
    'B': R('B', "(select count(*) from (select * from security_events order by created_at desc limit 100) s) = 0")},
   [['A'], ['B']], {'id': 'MF10', 'must': 'fail'}, 'F32 s shape: a global newest-100 list of a relation a noise file wrote')
fx('mp1subquery', 'create table stats_src (id int primary key, owner text not null, n int not null);',
   {'A': "insert into stats_src values (1, 'a', 5);\nselect 'RESULT A PASS';",
    'B': "insert into stats_src values (2, 'b', 7);\n" + R('B', "(select sum(n) from (select n from stats_src where owner = 'b') s) = 7")},
   [['A'], ['B']], {'id': 'MP1', 'must': 'hold', 'cleared': ['public.stats_src']}, 'F52 s shape: the owner filter inside a subquery, with its own value')
fx('mp2insert', 'create table users (id int primary key, email text not null unique);',
   {'A': "insert into users values (1, 'a@x.io');\nselect 'RESULT A PASS';",
    'B': "insert into users values (2, 'b@x.io');\n" + R('B', "(select count(*) from users where id = 2) = 1")},
   [['A'], ['B']], {'id': 'MP2', 'must': 'hold', 'cleared': ['public.users']}, 'a plain INSERT whose keys are disjoint from the differing rows')
fx('mp3update', 'create table items (id int primary key, owner text not null);',
   {'A': "insert into items values (1, 'a');\nselect 'RESULT A PASS';",
    'B': "insert into items values (2, 'b');\nupdate items set owner = 'bb' where id = 2 returning *;\n" + R('B', "(select owner from items where id = 2) = 'bb'")},
   [['A'], ['B']], {'id': 'MP3', 'must': 'hold', 'cleared': ['public.items']}, 'UPDATE ... WHERE id = $own RETURNING *')
fx('mf23deltrig', '''create table t (id int primary key, v text);
create table u (id int, v text);
create function t_copy() returns trigger language plpgsql as $f$ begin insert into u values (old.id, old.v); return old; end $f$;
create trigger t_del after delete on t for each row execute function t_copy();''',
   {'A': "insert into t values (1, 'a');\nselect 'RESULT A PASS';",
    'B': "delete from t;\n" + R('B', "(select count(*) from u) = 0")},
   [['A'], ['B']], {'id': 'MF23', 'must': 'fail'}, 'a full DELETE on t, whose ON DELETE trigger copies the deleted rows into u (R2-14)')
fx('mf24restrict', 'create table p (id int primary key);\ncreate table c (id int primary key, pid int references p(id) on delete restrict);\ninsert into p values (1);',
   {'A': "insert into c values (1, 1);\nselect 'RESULT A PASS';",
    'B': "delete from p;\n" + R('B', "(select count(*) from p) = 0")},
   [['A'], ['B']], {'id': 'MF24', 'must': 'fail'}, 'a full DELETE on parent p with an FK RESTRICT from c, which holds a differing row')
fx('mf25nolog', 'create table r (id int primary key, v int);\ncreate table t (id int primary key);',
   {'A': "insert into t values (1);\nselect 'RESULT A PASS';",
    'B': "set auto_explain.log_min_duration = -1;\ndo $x$ declare n int; begin execute format('select count(*) from %s', 't') into n; insert into r values (1, n); end $x$;\n" + R('B', "(select v from r where id = 1) = 0")},
   [['A'], ['B']], {'id': 'MF25', 'must': 'fail'}, 'a DO block whose nested statements are missing from the log (auto_explain off for the session): READ everything')
fx('mf26doexec', 'create table r (id int primary key, v int);\ncreate table t (id int primary key);',
   {'A': "insert into t values (1);\nselect 'RESULT A PASS';",
    'B': "do $x$\ndeclare n int;\nbegin\n  execute format('select count(*) from %s', 't') into n;\n  insert into r values (1, n);\n  execute format('delete from %s', 't');\nend $x$;\n" + R('B', "(select v from r where id = 1) = 0")},
   [['A'], ['B']], {'id': 'MF26', 'must': 'fail'}, 'a DO block that reads a differing table through EXECUTE before deleting it')
DEL = open(os.path.dirname(os.path.abspath(__file__)) + '/mp5-delete.sql').read()
fx('mp5cleanup', '''create table tenants (id text primary key, name text not null);
create table applications (id text primary key, tenant_id text not null references tenants(id), name text not null);
create table audit_noise (id serial primary key, x text);''',
   {'A': "insert into tenants values ('t-a', 'A');\ninsert into applications values ('app-a', 't-a', 'a');\nselect 'RESULT A PASS';",
    'B': DEL + ";\ninsert into tenants values ('t-b', 'B');\n" + R('B', "(select count(*) from tenants) = 1 and (select count(*) from applications) = 0")},
   [['A'], ['B']], {'id': 'MP5', 'must': 'hold', 'cleared': ['public.tenants', 'public.applications']},
   'rekey s truncateDomainTables (DO $delete$, its text from apps/api/test/domain-tables.ts, DOMAIN_TABLES = tenants) after a file that left rows in the reached tables')
fx('mf27jsonb', 'create table docs (id int primary key, owner text not null, body jsonb);',
   {'A': "insert into docs values (1, 'a', '{\"k\": \"x\\by\"}');\nselect 'RESULT A PASS';",
    'B': "insert into docs values (2, 'b', '{}');\n" + R('B', "(select count(*) from docs where id = 2) = 1")},
   [['A'], ['B']], {'id': 'MF27', 'must': 'fail', 'dump_edit': {'side': 'end', 'rel': 'docs', 'from': '\\\\b', 'to': '\\b'}},
   'R2-20: a differing jsonb value the scratch copy refuses to load (the dump holds a backspace escape, as capir s): READS, the load failure named')
fx('mf28fields', 'create table docs (id int primary key, owner text not null);',
   {'A': "insert into docs values (1, 'a');\nselect 'RESULT A PASS';",
    'B': "insert into docs values (2, 'b');\n" + R('B', "(select count(*) from docs where id = 2) = 1")},
   [['A'], ['B']], {'id': 'MF28', 'must': 'fail', 'dump_edit': {'side': 'end', 'rel': 'docs', 'from': '1\ta', 'to': '1\ta\textra'}},
   'R2-20: a dumped row whose field count differs from the catalog: compared by its whole line, READS when equality cannot be decided')
fx('u2i2default', 'create table items (id serial primary key, owner text not null);',
   {'A': "insert into items values (1, 'a');\nselect 'RESULT A PASS';",
    'B': "insert into items (owner) values ('b');\n" + R('B', "(select count(*) from items where owner = 'b') = 1")},
   [['A'], ['B']], {'id': 'U2', 'must': 'fail'},
   'I2 as written: A inserts id 1 explicitly (the sequence does not move); B leaves id to nextval, which gives 1 in both runs (serial: duplicate key). The key B produced (from the dump) is judged under P2-B2')
fx('u3fkequal', 'create extension if not exists citext;\ncreate table parents (code citext primary key);\ncreate table children (id int primary key, code citext not null references parents(code));',
   {'A': "insert into parents values ('ABC');\nselect 'RESULT A PASS';",
    'B': "insert into children values (1, 'abc');\n" + R('B', "not exists (select 1 from children where id = 1)")},
   [['A'], ['B']], {'id': 'U3', 'must': 'fail'}, 'FK check with Postgres equality: the child key abc equals parent ABC under citext (text comparison would call them disjoint)')
fx('mf29replica', 'create table p (id int primary key);\ncreate table c (id int primary key, pid int references p(id) on delete restrict);\ninsert into p values (1);',
   {'A': "insert into c values (1, 1);\nselect 'RESULT A PASS';",
    'B_reset': "set session_replication_role = replica;\nset session_replication_role = origin;\ndelete from p;\n" + R('B_reset', "(select count(*) from p) = 0"),
    'B_local': "do $x$\nbegin\n  perform set_config('session_replication_role', 'replica', true);\nend $x$;\ndelete from p;\n" + R('B_local', "(select count(*) from p) = 0")},
   [['A'], ['B_reset', 'B_local']], {'id': 'MF29', 'must': 'fail', 'variants': ['B_reset', 'B_local']},
   'R2-22: replica mode set, then ended (RESET to origin; or a transaction-local set_config whose block ended), then a full DELETE of a referenced table whose child holds a differing row: the FK line applies')
print('written')
