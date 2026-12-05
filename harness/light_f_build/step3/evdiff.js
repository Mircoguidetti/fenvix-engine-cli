// usage: node evdiff.js <runA> <runB> (run dirs under runs/): per test line, byte-equal / same events in another order / other events
const fs=require('fs');const [a,b]=process.argv.slice(2);
const M=t=>{const m=new Map();for(const l of fs.readFileSync('runs/'+t+'/trace.jsonl','utf8').split('\n').slice(1)){if(!l)continue;const x=JSON.parse(l);if(x.nodeid)m.set(x.nodeid,x)}return m};
const ma=M(a),mb=M(b);let common=0,eq=0,reord=0,neq=0;
for(const [k,x] of ma){const y=mb.get(k);if(!y)continue;common++;if(JSON.stringify(x)===JSON.stringify(y)){eq++;continue}
const s=v=>JSON.stringify(v.events.map(e=>e.s+'|'+e.o+'|'+e.at).sort());if(s(x)===s(y))reord++;else neq++;}
console.log(`${a} vs ${b}: common tests ${common}; byte-equal lines ${eq}; differ only in order/clock values (same multiset of source|op|site) ${reord}; differ in which events ${neq}`);
