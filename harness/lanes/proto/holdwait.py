#!/usr/bin/env python3
# holdwait.py REC [REC...] : the reset hold's R-to-rack wait (reset-hold fix, F7), MEASURED from each lane's holdtimes
# (rec/<lane>/holdtimes: "<event> <key> <ns>"; the wait of key K is rack K minus rarr K). Prints, per run, n, p50 and max
# in ms over every lane's holds, split into the holds that took the fingerprint copy (rec/<lane>/rfp-<key>.txt exists)
# and the others, and a rarr with no rack.
import sys, os, statistics
for rec in sys.argv[1:]:
    w = {'copy': [], 'other': []}; open_ = []
    for lane in sorted(os.listdir(rec)):
        p = os.path.join(rec, lane, 'holdtimes')
        if not lane.isdigit() or not os.path.exists(p): continue
        ra = {}
        for ln in open(p):
            f = ln.split()
            if len(f) != 3: continue
            if f[0] == 'rarr': ra[f[1]] = int(f[2])
            elif f[0] == 'rack' and f[1] in ra:
                c = 'copy' if os.path.exists(os.path.join(rec, lane, 'rfp-%s.txt' % f[1])) else 'other'
                w[c].append((int(f[2]) - ra.pop(f[1])) / 1e6)
        open_ += ['%s:%s' % (lane, k) for k in ra]
    out = [rec]
    for c in ('copy', 'other'):
        x = w[c]
        out.append('%s %d' % (c, len(x)) + (' wait-ms p50 %.0f max %.0f' % (statistics.median(x), max(x)) if x else ''))
    print(' | '.join(out) + ((' | no-rack ' + ' '.join(open_)) if open_ else ''))
