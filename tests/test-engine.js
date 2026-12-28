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
ma('nothing set',[],[],'danger','missing','missing');
ma('spf only',['v=spf1 include:_spf.google.com ~all'],[],'danger','ok','missing');
ma('dmarc only',['google-site-verification=abc'],['v=DMARC1; p=reject'],'danger','missing','enforced');
ma('spf plus all',['v=spf1 +all'],['v=DMARC1; p=reject'],'danger','open','enforced');
ma('bare all',['v=spf1 a mx all'],['v=DMARC1; p=quarantine'],'danger','open','enforced');
ma('monitor only',['v=spf1 mx -all'],['v=DMARC1; p=none; rua=mailto:d@x.example'],'warn','ok','none');
ma('neutral spf',['v=spf1 a ?all'],['v=DMARC1;p=quarantine'],'warn','neutral','enforced');
ma('fully set',['other=1','v=spf1 include:mail.example -all'],['v=DMARC1; p=reject; sp=reject'],'clear','ok','enforced');
ma('case and spaces',[' V=SPF1 mx ~all '],['V=DMARC1 ; P=Quarantine'],'clear','ok','enforced');
ma('not a dmarc record',['v=spf1 -all'],['v=spf1 -all'],'danger','ok','missing');
const od=(v,want)=>{const r=Engine.orgDomain(v);if(r===want)pass++;else{fail++;console.log('FAIL orgDomain',v,'=>',r)}};
od('example.com','example.com');od('shop.example.com','example.com');od('a.b.example.com','example.com');od('shop.example.com.iq','example.com.iq');od('example.com.iq','example.com.iq');od('uni.edu.iq','uni.edu.iq');od('mail.uni.edu.iq','uni.edu.iq');od('example.iq','example.iq');od('www2.example.iq','example.iq');od('armor.radiant-iraq.com','radiant-iraq.com');od('shop.example.co.uk','example.co.uk');
const cd=(v,want)=>{const r=Engine.cleanDomain(v);if(r===want)pass++;else{fail++;console.log('FAIL cleanDomain',v,'=>',r)}};
cd('YourShop.iq','yourshop.iq');cd(' https://www.yourshop.iq/products?x=1 ','yourshop.iq');cd('info@yourshop.com.iq','yourshop.com.iq');cd('yourshop.iq:8080','yourshop.iq');
cd('shop',null);cd('',null);cd('my shop.iq',null);cd('185.22.10.4',null);cd('@handle',null);
// score
const ITEMS=[{id:'a',w:18},{id:'b',w:14},{id:'c',w:68}];
if(Engine.score({a:true,c:true},ITEMS)===86&&Engine.score({},ITEMS)===0)pass++;else{fail++;console.log('FAIL score')}
console.log(`${pass} passed, ${fail} failed`);process.exit(fail?1:0);
