# noise.py RUN CLASSES_TXT PORT PASSWORD [SCHEMA_PRISMA] : for each relation that classes.py calls mixed (NCLASS: other classes, comma-separated), at each CAPDUMP
# hold (rec/1 = serial A, rec/2 = serial B), the columns whose values differ A against B (the multiset of the column's
# values, so row order does not matter), and each column's source from the job-start catalog (a throwaway server on
# PORT from the engine's pgcopy): db = a column default evaluated in Postgres (now/clock_timestamp/random uuid/nextval)
# or a trigger that assigns it (on this table, or any trigger function setting it to a Postgres clock/random value); app = no such default or trigger (the client sends it; with the Prisma schema, its
# @default(uuid()/cuid()/now()) or @updatedAt names how); unknown otherwise.
import os, re, sys, json, subprocess, collections
RUN, CLS, PORT, PW = sys.argv[1:5]; PRISMA = sys.argv[5] if len(sys.argv) > 5 else None
mixed = set()
for l in open(CLS):
    p = l.split()
    if len(p) > 2 and p[2] in os.environ.get('NCLASS', 'mixed').split(',') and not p[1].startswith('pg_'): mixed.add((p[0], p[1].replace('"', '')))
def rec(t):
    t = t[1:-1]; out = []; i = 0; n = len(t)
    while i <= n:
        if i < n and t[i] == '"':
            i += 1; v = []
            while i < n:
                if t[i] == '"' and i + 1 < n and t[i+1] == '"': v.append('"'); i += 2
                elif t[i] == '\\' and i + 1 < n: v.append(t[i+1]); i += 2
                elif t[i] == '"': i += 1; break
                else: v.append(t[i]); i += 1
            out.append(''.join(v))
            i += 1   # the comma
        else:
            j = t.find(',', i); j = n if j < 0 else j
            out.append(t[i:j] if j > i else None); i = j + 1
    return out
def q(db, sql):
    r = subprocess.run(['psql', '-h', '127.0.0.1', '-p', PORT, '-U', os.environ.get('CATUSER', 'postgres'), '-d', db, '-AtX', '-F', '\t', '-c', sql], capture_output=True, text=True, env={**os.environ, 'PGPASSWORD': PW})
    return [x.split('\t') for x in r.stdout.splitlines()]
prisma = {}
if PRISMA:
    model = None
    for l in open(PRISMA):
        m = re.match(r'\s*model\s+(\w+)', l)
        if m: model = m.group(1); continue
        if model and l.strip() == '}': model = None; continue
        m = re.match(r'\s+(\w+)\s+\S+(.*)', l)
        if model and m:
            a = m.group(2); mm = re.search(r'@map\("([^"]+)"\)', a); col = mm.group(1) if mm else m.group(1)
            d = re.search(r'@default\(([^)]*\)?)\)', a); u = '@updatedAt' in a
            prisma[(model, col)] = ('@default(%s)' % d.group(1) if d else '') + (' @updatedAt' if u else '')
res = {}
for hold in sorted(d for d in os.listdir(RUN + '/rec/1') if d.startswith('rdump-')):
    for f in sorted(os.listdir(RUN + '/rec/1/' + hold)):
        db, rel = f[:-4].split('.', 1); relu = rel.replace('"', '')
        if (db, relu) not in mixed and (db, 'public.' + relu) not in mixed and (db, relu.split('.', 1)[-1]) not in mixed: continue
        pa, pb = RUN + '/rec/1/' + hold + '/' + f, RUN + '/rec/2/' + hold + '/' + f
        if not os.path.exists(pb): continue
        A = [rec(x) for x in open(pa).read().splitlines()]; B = [rec(x) for x in open(pb).read().splitlines()]
        if A == B: continue
        cols = q(db, "select a.attname, coalesce(pg_get_expr(d.adbin, d.adrelid),''), a.attidentity, a.attnotnull from pg_attribute a left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum where a.attrelid='%s'::regclass and a.attnum>0 and not a.attisdropped order by a.attnum" % rel.replace("'", "''"))
        trig = q(db, "select p.prosrc from pg_trigger t join pg_proc p on p.oid=t.tgfoid where t.tgrelid='%s'::regclass and not t.tgisinternal" % rel.replace("'", "''"))
        w = len(cols)
        for i, (name, dflt, ident, nn) in enumerate(cols):
            va = sorted(str(r[i]) if i < len(r) else '<short>' for r in A); vb = sorted(str(r[i]) if i < len(r) else '<short>' for r in B)
            if va == vb: continue
            key = (db, relu, name)
            if key in res: res[key]['holds'].append(hold[6:]); continue
            src, why = 'unknown', ''
            if re.search(r'now\(\)|CURRENT_TIMESTAMP|clock_timestamp|statement_timestamp|transaction_timestamp|gen_random_uuid|uuid_generate|random\(|nextval', dflt, re.I) or ident in ('a', 'd'):
                src, why = 'db', 'default ' + (dflt or 'identity')
            elif any(re.search(r'NEW\.\"?%s\"?\s*(:=|=)' % re.escape(name), t[0] or '', re.I) for t in trig):
                src, why = 'db', 'a trigger assigns NEW.%s' % name
            elif any(re.search(r'\"?%s\"?\s*=\s*(now\(\)|CURRENT_TIMESTAMP|clock_timestamp|gen_random_uuid)' % re.escape(name), t[0] or '', re.I) for t in q(db, "select p.prosrc from pg_proc p where p.prorettype='trigger'::regtype")):
                src, why = 'db', 'a trigger function (on another table) sets it to a Postgres clock or random value'
            else:
                pk = prisma.get((relu.split('.', 1)[-1], name))
                src = 'app'; why = ('no database default%s; Prisma %s' % (' (default ' + dflt + ')' if dflt else '', pk)) if pk else ('no database default or trigger' + (' (default ' + dflt + ', not volatile)' if dflt else ''))
            res[key] = {'src': src, 'why': why, 'holds': [hold[6:]], 'width': w, 'ex': (va[:1], vb[:1])}
print(json.dumps({'%s|%s|%s' % k: v for k, v in res.items()}, default=str))
