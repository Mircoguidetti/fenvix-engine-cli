# summary.py OUTDIR : the report's tables from the runs under OUTDIR (serial-*, serialdet-*, lanejob-*), measurement only.
import glob, json, os, statistics, subprocess, sys
O = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__))
def times(d):
    t = {}
    for line in open(d + '/times.txt'):
        c = line.split(); t[c[0]] = (int(c[1]) / 1000.0, c[3] if len(c) > 3 else '', ' '.join(c[4:]))
    return t
runs = sorted(glob.glob(O + '/serial-*') + glob.glob(O + '/serialdet-*') + glob.glob(O + '/lanejob-*'))
for d in runs:
    if not os.path.exists(d + '/times.txt'): continue
    t = times(d); tot = sum(v[0] for v in t.values())
    print('%s total %.1f s | %s' % (os.path.basename(d), tot, ' '.join('%s %.1f%s' % (k, v[0], '(' + v[2] + ')' if v[2] else '') for k, v in t.items())))
ser = [d for d in runs if os.path.basename(d).startswith('serial-')]
for d in runs:
    if os.path.basename(d).startswith('serial-'): continue
    for raw in ([False, True] if 'lanejob' in d else [False]):
        out = subprocess.run([sys.executable, H + '/compare_n.py'] + ser + ['--', d] + (['--raw'] if raw else []), capture_output=True, text=True).stdout
        print('%s%s: %s' % (os.path.basename(d), ' raw' if raw else '', ' | '.join(l.split(':')[0] + ' ' + l.rsplit('differences ', 1)[1] for l in out.splitlines() if 'differences' in l)))
for d in sorted(glob.glob(O + '/lanejob-*')):
    for k in ('s2', 'rls', 's3', 's4'):
        p = '%s/%s/phases.txt' % (d, k)
        if os.path.exists(p): print('%s %s phases: %s' % (os.path.basename(d), k, open(p).read().replace('\n', ' ')))
        walls = []
        for hf in sorted(glob.glob('%s/%s/rec/[0-9]/holdtimes' % (d, k))):
            ts = [int(l.split()[2]) for l in open(hf)]
            walls.append('%.1f' % ((ts[-1] - ts[0]) / 1e9) if ts else '-')
        print('%s %s lane walls (first to last hold, s): %s' % (os.path.basename(d), k, ' / '.join(walls)))
