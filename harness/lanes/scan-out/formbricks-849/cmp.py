import re,sys,collections
def load(p):
    d={}
    for l in open(p):
        m=re.match(r'(F\d+|OF\d+) lane (\d+) .*-> (PROVEN|UNPROVEN)(?:: (.*))?$',l.strip())
        if m: d[m.group(1)]=(m.group(2),m.group(3),m.group(4) or '')
    return d
def kinds(r):
    k=set()
    for x in r.split(' | '):
        if not x: continue
        if '6379' in x: k.add('Valkey/Redis')
        elif '50051' in x: k.add('SpiceDB')
        elif ':53' in x: k.add('DNS')
        elif 'door' in x: k.add('door:'+re.sub(r'\d{3,}','N',x)[:60])
        else: k.add(re.sub(r'\d+','N',x)[:70])
    return k
for app in ('formbricks','unitae'):
    a=load('%s-probe-5fc/out/analyze_m.txt'%app); b=load('%s-probe-849/out/analyze_m.txt'%app)
    print('==',app,len(a),len(b))
    for p,d in (('5fc',a),('849',b)):
        c=collections.Counter(k for v in d.values() if v[1]=='UNPROVEN' for k in kinds(v[2]))
        print(p,dict(c))
    for f in sorted(set(a)|set(b),key=lambda x:int(re.sub(r'\D','',x))):
        if a.get(f,('',''))[1]!=b.get(f,('',''))[1] or a.get(f)!=b.get(f):
            print(f,'5fc:',a.get(f),'| 849:',b.get(f))
