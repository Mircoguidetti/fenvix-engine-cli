# lane_hba.py ORIG_PG_HBA JOB_ADDRESS > pg_hba.conf : the lane database authenticates the job exactly as the job's
# service does (coordinator, rule 10, 2026-12-04, after scan-c's plur F9). The job's client reaches the service through
# Docker's published port, so the service sees it at its network's gateway (JOB_ADDRESS); in the lane the job's client
# reaches the lane server through the engine proxy, from 127.0.0.1 or ::1. So the lane's pg_hba is the service's own
# file with its `host*` lines taken in order, every line that matches JOB_ADDRESS kept with its address replaced by
# 127.0.0.1/32 and ::1/128, and every other host line dropped (it never applied to the job's client): the first line
# that matches a (database, user) is the same line, with the same method, as at the service. `local` lines (the
# engine's pg_basebackup over the unix socket) stay as they are. A host line this cannot decide (host names, samehost,
# samenet, an include) fails: exit 1, the lane's database does not start (fail-closed).
import ipaddress, sys
if len(sys.argv) < 3 or not sys.argv[2].strip(): sys.exit("no job address: the measured address differs from docker's gateway (pgcopy.sh gateway.check)")
orig, addr = sys.argv[1], ipaddress.ip_address(sys.argv[2])
out = ['# fenvix lane: host lines as the service applies them to the job at %s, seen here from the proxy' % addr]
for l in open(orig).read().splitlines():
    f = l.split('#', 1)[0].split()
    if not f: continue
    if f[0].startswith('include'): sys.exit('pg_hba include: not decided')
    if f[0] == 'local': out.append(l); continue
    if f[0] not in ('host', 'hostssl', 'hostnossl', 'hostgssenc', 'hostnogssenc') or len(f) < 5: sys.exit('pg_hba line not decided: %s' % l)
    a, rest = f[3], f[4:]
    if '/' in a: ok = addr in ipaddress.ip_network(a, strict=False)
    elif a == 'all': ok = True
    else:
        try:
            ipaddress.ip_address(a); ok = addr in ipaddress.ip_network('%s/%s' % (a, rest[0]), strict=False); rest = rest[1:]
        except ValueError:
            sys.exit('pg_hba line not decided (host name, samehost or samenet): %s' % l)
    if ok:
        for loop in ('127.0.0.1/32', '::1/128'): out.append(' '.join([f[0], f[1], f[2], loop] + rest))
print('\n'.join(out))
