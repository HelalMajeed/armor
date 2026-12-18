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
console.log('empty =>',Engine.analyze('   ').level);
// registry
const REG=[{h:'dijlacoffee_demo',ph:'07700000101'},{h:'nakhlastudio_demo',ph:'07800000202'}];
const lk=(q,lv)=>{const r=Engine.lookup(q,REG);if(r.level===lv)pass++;else{fail++;console.log('FAIL lookup',q,'=>',r.level)}};
lk('@dijlacoffee_demo','ok');lk('https://instagram.com/dijlacoffee_demo','ok');lk('@dijlacofee_demo','like');lk('dijlac0ffee_demo','like');
lk('0770 000 0101','ok');lk('+964 770 000 0101','ok');lk('٠٧٧٠٠٠٠٠١٠١','ok');lk('0770 000 0999','none');lk('@unknownshop_demo','none');lk('','empty');
// score
const ITEMS=[{id:'a',w:18},{id:'b',w:14},{id:'c',w:68}];
if(Engine.score({a:true,c:true},ITEMS)===86&&Engine.score({},ITEMS)===0)pass++;else{fail++;console.log('FAIL score')}
console.log(`${pass} passed, ${fail} failed`);process.exit(fail?1:0);
