const fs=require('fs');
const html=fs.readFileSync(process.argv[2],'utf8');
const code=html.slice(html.indexOf('/*ENGINE-START'),html.indexOf('/*ENGINE-END*/'));
const Engine=new Function(code+';return Engine')();
let pass=0,fail=0;
// registry
const REG=[{h:'dijlacoffee_demo',ph:'07700000101'},{h:'nakhlastudio_demo',ph:'07800000202'}];
const lk=(q,lv)=>{const r=Engine.lookup(q,REG);if(r.level===lv)pass++;else{fail++;console.log('FAIL lookup',q,'=>',r.level)}};
lk('@dijlacoffee_demo','ok');lk('https://instagram.com/dijlacoffee_demo','ok');lk('@dijlacofee_demo','like');lk('dijlac0ffee_demo','like');
lk('0770 000 0101','ok');lk('+964 770 000 0101','ok');lk('٠٧٧٠٠٠٠٠١٠١','ok');lk('0770 000 0999','none');lk('@unknownshop_demo','none');lk('','empty');
// email spoofing verdicts
const ma=(name,spf,dm,level,s,d)=>{const r=Engine.mailAuth(spf,dm);if(r.level===level&&r.spf===s&&r.dmarc===d)pass++;else{fail++;console.log('FAIL mailAuth',name,JSON.stringify(r))}};
// What stops a forged email is DMARC with an order in it (quarantine or reject). SPF alone only says who may send.
ma('nothing set',[],[],'danger','missing','missing');
ma('spf only',['v=spf1 include:_spf.google.com ~all'],[],'warn','ok','missing');
ma('dmarc with an order and no spf: a forged email fails it',['google-site-verification=abc'],['v=DMARC1; p=reject'],'clear','missing','enforced');
ma('spf plus all lets everybody pass, dmarc or not',['v=spf1 +all'],['v=DMARC1; p=reject'],'danger','open','enforced');
ma('bare all',['v=spf1 a mx all'],['v=DMARC1; p=quarantine'],'danger','open','enforced');
ma('monitor only',['v=spf1 mx -all'],['v=DMARC1; p=none; rua=mailto:d@x.example'],'warn','ok','none');
ma('neutral spf, dmarc with an order',['v=spf1 a ?all'],['v=DMARC1;p=quarantine'],'clear','neutral','enforced');
ma('neutral spf alone',['v=spf1 a ?all'],['v=DMARC1;p=none'],'danger','neutral','none');
ma('spf with no end is neutral',['v=spf1 include:_spf.google.com'],[],'danger','neutral','missing');
ma('spf that hands over to another record',['v=spf1 redirect=_spf.google.com'],['v=DMARC1; p=none'],'warn','ok','none');
ma('a name that only looks like all',['v=spf1 include:all.mail.example -all'],[],'warn','ok','missing');
ma('two spf records count as none',['v=spf1 mx ~all','v=spf1 include:_spf.google.com ~all'],[],'danger','double','missing');
ma('two dmarc records count as none',['v=spf1 mx ~all'],['v=DMARC1; p=reject','v=DMARC1; p=none'],'warn','ok','double');
ma('an order for nobody',['v=spf1 mx ~all'],['v=DMARC1; p=quarantine; pct=0'],'warn','ok','none');
ma('an order for half of it',['v=spf1 mx ~all'],['v=DMARC1; p=quarantine; pct=50'],'warn','ok','part');
ma('reject for half: the other half is set aside',[],['v=DMARC1; p=reject; pct=50'],'clear','missing','enforced');
ma('an order in test mode',['v=spf1 mx ~all'],['v=DMARC1; p=quarantine; t=y'],'warn','ok','none');
ma('reject in test mode still sets aside',['v=spf1 mx ~all'],['v=DMARC1; p=reject; t=y'],'clear','ok','enforced');
ma('the names under the domain are left open',['v=spf1 mx ~all'],['v=DMARC1; p=reject; sp=none'],'warn','ok','sub');
ma('the whole internet is on the list',['v=spf1 ip4:0.0.0.0/0 -all'],['v=DMARC1; p=reject'],'danger','open','enforced');
ma('spaces around the first tag',['v=spf1 mx ~all'],['v = DMARC1; p=reject'],'clear','ok','enforced');
for(const [n,end,level,s] of [['a record that is not there',[],'danger','lost'],['two records',['v=spf1 mx ~all','v=spf1 a ~all'],'danger','lost'],['one that lets everybody in',['v=spf1 +all'],'danger','open'],['a good one',['v=spf1 mx -all'],'warn','ok']]){const r=Engine.mailAuth(['v=spf1 redirect=_spf.x.example'],[],end);if(r.level===level&&r.spf===s)pass++;else{fail++;console.log('FAIL mailAuth handed over to '+n,JSON.stringify(r))}}
{const r=Engine.mailAuth(['v=spf1 ip4:0.0.0.0/0 redirect=_spf.x.example'],['v=DMARC1; p=reject'],['v=spf1 mx -all']);if(r.spf==='open')pass++;else{fail++;console.log('FAIL mailAuth open before it hands over',JSON.stringify(r))}}
ma('sp is not p',['v=spf1 mx ~all'],['v=DMARC1; sp=reject; p=none'],'warn','ok','none');
ma('fully set',['other=1','v=spf1 include:mail.example -all'],['v=DMARC1; p=reject; sp=reject'],'clear','ok','enforced');
ma('case and spaces',[' V=SPF1 mx ~all '],['V=DMARC1 ; P=Quarantine'],'clear','ok','enforced');
ma('not a dmarc record',['v=spf1 -all'],['v=spf1 -all'],'warn','ok','missing');
const od=(v,want)=>{const r=Engine.orgDomain(v);if(r===want)pass++;else{fail++;console.log('FAIL orgDomain',v,'=>',r)}};
od('example.com','example.com');od('shop.example.com','example.com');od('a.b.example.com','example.com');od('shop.example.com.iq','example.com.iq');od('example.com.iq','example.com.iq');od('uni.edu.iq','uni.edu.iq');od('mail.uni.edu.iq','uni.edu.iq');od('example.iq','example.iq');od('www2.example.iq','example.iq');od('armor.radiant-iraq.com','radiant-iraq.com');od('shop.example.co.uk','example.co.uk');
const cd=(v,want)=>{const r=Engine.cleanDomain(v);if(r===want)pass++;else{fail++;console.log('FAIL cleanDomain',v,'=>',r)}};
cd('YourShop.iq','yourshop.iq');cd(' https://www.yourshop.iq/products?x=1 ','yourshop.iq');cd('info@yourshop.com.iq','yourshop.com.iq');cd('yourshop.iq:8080','yourshop.iq');
cd('shop',null);cd('',null);cd('my shop.iq',null);cd('185.22.10.4',null);cd('@handle',null);
// score
const ITEMS=[{id:'a',w:18},{id:'b',w:14},{id:'c',w:68}];
if(Engine.score({a:true,c:true},ITEMS)===86&&Engine.score({},ITEMS)===0)pass++;else{fail++;console.log('FAIL score')}
console.log(`${pass} passed, ${fail} failed`);process.exit(fail?1:0);
