const fs=require('fs');
const html=fs.readFileSync(process.argv[2],'utf8');
const code=html.slice(html.indexOf('/*ENGINE-START'),html.indexOf('/*ENGINE-END*/'));
const Engine=new Function(code+';return Engine')();
let pass=0,fail=0;
function t(name,text,level,keys=[]){const r=Engine.analyze(text);const got=[...r.links.flatMap(l=>l.f),...r.f].map(f=>f.k);
  const ok=r.level===level&&keys.every(k=>got.includes(k));
  if(ok)pass++;else{fail++;console.log('FAIL',name,'=> level',r.level,'score',r.score,'keys',got.join(','),'| links',r.links.map(l=>l.reg).join(','))}}
// scams
t('brand in subdomain','https://instagram.com.appeal-center.example/verify','danger',['brand','path']);
t('example 1','فريق دعم إنستغرام: رصدنا انتهاك لحقوق النشر بحسابك، وسيتم حذف حسابك خلال 24 ساعة. قدّم اعتراضك من هنا: https://instagram.com.appeal-center.example/verify','danger',['brand','urgent','bait','support']);
t('english support bait','Meta Support: your page violates our copyright policy and will be disabled within 24 hours. Appeal: https://meta-appeal-form.live/confirm','danger',['brand','urgent','bait','support','tld']);
t('example 2 code request','هلو، دزيتلك رمز تحقق بالغلط على رقمك، ممكن تدزلياه؟ ٦ أرقام','danger',['code']);
t('zaincash lookalike','تم تعليق حسابك، ادخل هنا zaincash-iq.com/login','danger',['brand']);
t('homoglyph digits','faceb00k-login.com','danger',['brand','path']);
t('typosquat + bait','مبروك ربحت جائزة lnstagram.com','danger',['typo','bait']);
t('ip login','http://185.22.10.4/login','danger',['ip','path','http']);
t('apple short token','apple.com.id-verify.top/unlock','danger',['brand','tld']);
t('userinfo trick','https://instagram.com@evil-site.top/x','danger',['userinfo','tld']);
t('bare unknown tld continues','instagram.com.verify-now.security/login','danger',['brand']);
t('apk download + urgency','حمّل التطبيق فوراً https://files-share.top/update.apk','danger',['file','tld','urgent']);
t('english otp','Hi, I sent a verification code to your number by mistake, can you send it to me?','danger',['code']);
t('paypal digit','https://paypa1.com/signin','danger',['brand','path']);
// suspicious
t('shortener alone','https://bit.ly/3xYzAb','warn',['short']);
t('typosquat alone','lnstagram.com','warn',['typo']);
t('otp notice without request','رمز التحقق الخاص بك هو 482910','clear',['codeinfo']);
// clean
t('example 3 normal','مرحبا، طلبك جاهز للاستلام باجر من الفرع. شكراً لتعاملكم ويانا.','clear');
t('official instagram','https://www.instagram.com/accounts/login','clear');
t('official subdomain','https://help.instagram.com/123','clear');
t('official zaincash','https://zaincash.iq/help/faq-money-transfer','clear');
t('official wa.me','wa.me/9647700000101','clear');
t('telegraph is not telegram','https://www.telegraph.co.uk/news','clear');
t('metal is not meta','https://metal.com','clear');
t('pineapple is not apple','pineapple.com','clear');
t('email is not a link','راسلني على ahmed@gmail.com','clear');
t('legit otp keep-private','رمز التحقق 123456. لا تشارك هذا الرمز مع أي أحد.','clear');
t('ordinary payment talk','حوّل المبلغ على زين كاش وأرسل صورة الوصل','clear');
t('sentence dots are not links','وصلت.شكرا جزيلا','clear');
// the two messages in the film at the top of the page: our own check must say what the film says
for(const k of['m1','m2']){const m=html.match(new RegExp("msg\\('"+k+"',.*?L\\('([^']+)','([^']+)'\\),now\\(\\),L\\('([^']+)','([^']+)'\\),link\\('([^']+)'\\)"));
  if(!m){fail++;console.log('FAIL film message',k,'not found');continue}
  t('film '+k+' in Arabic',[m[1],m[3],m[5]].join('\n'),'danger');t('film '+k+' in English',[m[2],m[4],m[5]].join('\n'),'danger')}
// the message in the free test is fake, and our own check must say so too
{const m=html.match(/msg:\['([^']+)','([^']+)','([^']+)'\]/);if(!m){fail++;console.log('FAIL the message of the free test was not found')}
  else{t('free test message in Arabic',m[1]+'\n'+m[3],'danger');t('free test message in English',m[2]+'\n'+m[3],'danger')}}
console.log('empty =>',Engine.analyze('   ').level);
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
