# mirror_if.py HOSTIF_JSON : M3b (block A step-1 trip, section 5), run inside a lane's network namespace before the
# runner starts. The lane gets the host's interface table: every host link but lo rebuilt as an `ifb` link (it drops
# whatever is sent to it) with the host's name, index, MAC, MTU, flags (up, multicast, arp) and IPv4/IPv6 addresses;
# the routes the kernel adds for those addresses are deleted, so no route leads out. A netlink GETLINK or GETADDR dump,
# and os.networkInterfaces(), then read what they read in serial. HOSTIF_JSON: {"link": `ip -j link`, "addr": `ip -j
# addr`}, taken by the engine in the host network namespace at job start. Prints one line per link; exit 1 on failure.
import json, subprocess, sys
d = json.load(open(sys.argv[1]))
def ip(*a):
    r = subprocess.run(['ip'] + list(a), capture_output=True, text=True)
    if r.returncode: print('ip %s: %s' % (' '.join(a), r.stderr.strip()), file=sys.stderr); sys.exit(1)
addrs = {x['ifname']: x.get('addr_info', []) for x in d['addr']}
for l in sorted(d['link'], key=lambda x: x['ifindex']):
    name = l['ifname']
    if name == 'lo': continue
    ip(*(['link', 'add', 'name', name, 'index', str(l['ifindex'])] + (['address', l['address']] if l.get('address') else []) + ['type', 'ifb']))   # ifb takes its MAC only at creation
    ip('link', 'set', 'dev', name, 'mtu', str(l['mtu']))
    fl = l.get('flags', [])
    ip('link', 'set', 'dev', name, 'multicast', 'on' if 'MULTICAST' in fl else 'off')
    ip('link', 'set', 'dev', name, 'arp', 'off' if 'NOARP' in fl else 'on')
    for a in addrs.get(name, []):
        if a.get('family') not in ('inet', 'inet6') or a.get('scope') == 'link': continue
        args = ['addr', 'add', '%s/%s' % (a['local'], a['prefixlen'])]
        if a.get('broadcast'): args += ['broadcast', a['broadcast']]
        ip(*(args + ['dev', name, 'noprefixroute']))
    if 'UP' in fl: ip('link', 'set', 'dev', name, 'up')
    print('mirrored %s index %s' % (name, l['ifindex']))
# no route out: anything the kernel added besides the loopback's table goes
for fam in ('-4', '-6'):
    r = subprocess.run(['ip', fam, '-j', 'route', 'show', 'table', 'all'], capture_output=True, text=True)
    for rt in json.loads(r.stdout or '[]'):
        if rt.get('dev') and rt['dev'] != 'lo' and rt.get('table') != 'local':
            subprocess.run(['ip', fam, 'route', 'del', rt['dst'], 'dev', rt['dev']] + (['table', rt['table']] if rt.get('table') and rt['table'] != 'main' else []), capture_output=True)
