"""The Postgres fingerprint of a lane's private server (method change M2, block A trip section 5; amendment 20261203).

A port of new-brain `rule11-iso-probes/d1docker/fp2.sh` (fingerprint v2, closed by enumeration from the server), with
pg_class's item built apart so that its `relfilenode` column can be kept ('plain') or written as 'jobstart' / 'new'
('canon': equal to the value at job start for that oid, or not). Every other column is kept in both forms. The
amendment's decision 1 adds relfilenode to the declared limits next to D5; P5 measures with and without.

Per connectable database (shared catalogs only in the job's database, as fp2's SHAREDDB):
  - user tables and materialized views (relpersistence 'p'): live rows in ctid order;
  - every permanent sequence: last_value and is_called;
  - every pg_catalog table except pg_statistic and pg_statistic_ext_data, without the volatile columns relpages,
    reltuples, relallvisible, relfrozenxid, relminmxid, datfrozenxid, datminmxid;
  - pg_class: every row, the same columns, relfilenode kept or canonicalised.
Server: pg_settings (name=setting), postgresql.auto.conf, pg_prepared_xacts, pg_replication_slots, pg_subscription.
Also reported, not hashed: the number of unlogged relations per database.

The engine connects to the lane server's own socket (never through the lane's proxy, so it adds no hashed bytes) with
the service image's own psql, run inside the service's root (hook interface amendment 20261203 point 3: same version as
the server, never the host's client): Conn.psql is that command, e.g. ['chroot', <image root>, '/usr/local/bin/psql'].
The engine authenticates with the service's own credentials (point 4). Any error raises FingerprintError (fail-closed:
the caller counts the boundary as failed).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from dataclasses import dataclass

VOLATILE = ('relpages', 'reltuples', 'relallvisible', 'relfrozenxid', 'relminmxid', 'datfrozenxid', 'datminmxid')
SKIP_CATALOGS = ('pg_statistic', 'pg_statistic_ext_data', 'pg_class')


class FingerprintError(Exception):
    pass


@dataclass
class Conn:
    host: str              # a TCP host, or the server's socket directory as seen by `psql` (inside the service root)
    port: int
    user: str
    password: str
    database: str          # the job's database: shared catalogs are hashed only there (fp2's SHAREDDB)
    psql: list             # the image's own psql command (required: there is no default client)
    timeout: float = 60.0


def _uri(c: Conn, db: str) -> str:
    from urllib.parse import quote
    return 'postgresql://%s:%s@/%s?host=%s&port=%d&connect_timeout=10&application_name=fenvix-fingerprint' % (
        quote(c.user, safe=''), quote(c.password or '', safe=''), quote(db, safe=''), quote(c.host, safe=''), c.port)


def _q(c: Conn, db: str, sql: str) -> str:
    if not c.psql:
        raise FingerprintError('no psql command (the image has none: the job runs in one lane)')
    try:
        r = subprocess.run([*c.psql, '-d', _uri(c, db), '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                           capture_output=True, text=True, timeout=c.timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise FingerprintError('psql on %s:%s/%s: %s' % (c.host, c.port, db, e))
    if r.returncode != 0:
        raise FingerprintError('psql on %s:%s/%s: %s' % (c.host, c.port, db, r.stderr.strip()[:500]))
    return r.stdout


def _lit(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def databases(c: Conn) -> list[str]:
    return _q(c, c.database, 'select datname from pg_database where datallowconn order by 1').split()


def _gen(shared_db: str) -> str:
    """fp2's generator, minus pg_class (built apart): one 'name hash' line per item."""
    return """select string_agg(q, ' union all ') from (
 select format('select %%L||%%L||md5(coalesce(string_agg(t::text, %%L order by t.ctid),%%L)) from %%s t', c.oid::regclass::text, ' ', '|', '', c.oid::regclass) q
   from pg_class c join pg_namespace n on n.oid=c.relnamespace
  where c.relkind in ('r','m') and n.nspname not in ('pg_catalog','information_schema','pg_toast') and c.relpersistence='p'
 union all
 select format('select %%L||%%L||last_value::text||is_called::text from %%s', c.oid::regclass::text, ' ', c.oid::regclass)
   from pg_class c where c.relkind='S' and c.relpersistence='p'
 union all
 select format('select %%L||%%L||md5(coalesce(string_agg(r, %%L order by r),%%L)) from (select (%%s)::text r from %%s) s', c.relname, ' ', '|', '',
        coalesce((select string_agg(quote_ident(a.attname), ',' order by a.attnum) from pg_attribute a where a.attrelid=c.oid and a.attnum>0 and not a.attisdropped
           and a.attname not in (%s)), 'null'), c.oid::regclass)
   from pg_class c where c.relnamespace='pg_catalog'::regnamespace and c.relkind='r' and c.relname not in (%s)
     and (c.relisshared = false or current_database()=%s)
) x""" % (','.join(_lit(v) for v in VOLATILE), ','.join(_lit(v) for v in SKIP_CATALOGS), _lit(shared_db))


def _pg_class_rows(c: Conn, db: str) -> list[tuple[str, str, str]]:
    cols = [x for x in _q(c, db, "select attname from pg_attribute where attrelid='pg_class'::regclass and attnum>0 "
                                 "and not attisdropped order by attnum").split() if x not in VOLATILE and x != 'relfilenode']
    sql = "select c.oid::text||chr(31)||c.relfilenode::text||chr(31)||(%s)::text from pg_class c order by c.oid" % (
        'row(' + ','.join('c.' + a for a in cols) + ')')
    out = []
    for line in _q(c, db, sql).splitlines():
        oid, fn, row = line.split('\x1f', 2)
        out.append((oid, fn, row))
    return out


SERVER = """select 'settings '||md5(string_agg(name||'='||setting, ',' order by name)) from pg_settings
 union all select 'autoconf '||md5(pg_read_file('postgresql.auto.conf'))
 union all select 'prepared_xacts '||md5(coalesce(string_agg(gid||'/'||database||'/'||owner, ',' order by gid),'')) from pg_prepared_xacts
 union all select 'repl_slots '||md5(coalesce(string_agg(slot_name||'/'||slot_type||'/'||coalesce(database::text,''), ',' order by slot_name),'')) from pg_replication_slots
 union all select 'subscriptions '||md5(coalesce(string_agg(s::text, ',' order by s.oid),'')) from pg_subscription s"""


def jobstart(c: Conn) -> dict[tuple[str, str], str]:
    """(database, oid) -> relfilenode, taken once from the copy before any lane runs (the canon form's reference)."""
    js = {}
    for db in databases(c):
        for line in _q(c, db, 'select oid, relfilenode from pg_class order by oid').splitlines():
            oid, fn = line.split('|')
            js[(db, oid)] = fn
    return js


def _h(lines) -> str:
    return hashlib.sha256(('\n'.join(lines) + '\n').encode()).hexdigest()[:16]


def fingerprint(c: Conn, js: dict, detail: bool = False) -> dict:
    """{'plain': {db: hash}, 'canon': {db: hash}, 'server': hash, 'unlogged': {db: n}} (+ 'items' with detail=True)."""
    dbs = databases(c)
    plain, canon, unlogged, items_out = {}, {}, {}, {}
    for db in dbs:
        sql = _q(c, db, _gen(c.database)).strip()
        items = sorted(_q(c, db, sql).splitlines()) if sql else []
        rows = _pg_class_rows(c, db)
        p_rows = sorted('%s|%s' % (row, fn) for oid, fn, row in rows)
        c_rows = sorted('%s|%s' % (row, 'jobstart' if js.get((db, oid)) == fn else 'new') for oid, fn, row in rows)
        p_items = sorted(items + ['pg_class ' + _h(p_rows)])
        c_items = sorted(items + ['pg_class ' + _h(c_rows)])
        plain[db], canon[db] = _h(p_items), _h(c_items)
        unlogged[db] = int(_q(c, db, "select count(*) from pg_class where relpersistence='u'").strip())
        if detail:
            items_out[db] = {'plain': p_items, 'canon': c_items}
    server = _h(sorted(_q(c, c.database, SERVER).splitlines()))
    out = {'plain': plain, 'canon': canon, 'server': server, 'unlogged': unlogged}
    if detail:
        out['items'] = items_out
    return out


def digest(fp: dict, form: str = 'canon') -> str:
    """The one string per service the hook contract carries (hook interface amendment point 1): every database's hash
    in the given form and the server hash."""
    return hashlib.sha256(repr((sorted(fp[form].items()), fp['server'])).encode()).hexdigest()[:32]


def equal(a: dict, b: dict, form: str) -> bool:
    """Two fingerprints are equal in a form ('plain' or 'canon') when every database's hash and the server hash are."""
    return a[form] == b[form] and a['server'] == b['server']
