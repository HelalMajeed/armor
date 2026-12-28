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
console.log('empty =>',Engine.analyze('   ').level);
// registry
// the trick has a name, and the name decides the advice
const kd=(kind,text,min='danger')=>{const r=Engine.analyze(text),o=['clear','warn','danger'];
  if(r.kind===kind&&o.indexOf(r.level)>=o.indexOf(min))pass++;else{fail++;console.log('FAIL kind',kind,'=>',r.kind,r.level,r.score,r.f.map(x=>x.k).join(','),'|',text.slice(0,50))}};
kd('fine','مديرية المرور: عليك غرامة 150 ألف دينار. سددها خلال 24 ساعة: https://muroor-iq.example.top/pay');
kd('officer','وياك ضابط من المرور، سيارتك عليها حجز، إذا تريد نشيله حول 75 ألف على هذا الرقم 0770 000 0000');
kd('grant','منحة الطلبة نزلت، كل طالب إله 150 ألف، انشر الرسالة لـ 10 كروبات حتى يفتح الرابط');
kd('bank','عزيزي الزبون تم إيقاف بطاقتك، حدّث معلومات البطاقة هنا https://kicard.example.top');
kd('loan','تمت الموافقة على قرضك 20 مليون، يرجى تسديد التأمين 120 ألف قبل الساعة 3');
kd('job','تعيينات بوزارة الكهرباء عن طريق معارف، الدفع نص قبل ونص بعد الأمر الإداري');
kd('prize','مبروك ربحت آيفون من زين، ادفع 25 ألف رسوم استلام على هذا الرقم 0770 000 0000');
kd('credit','رصيد مجاني 10 آلاف لكل المشتركين، ادخل للرابط وانشره بالكروبات');
kd('friend','هذا رقمي الجديد القديم ضاع، حوليلي 200 ألف زين كاش هسه ولا تتصلين');
kd('friend','محتاجك بموضوع، عندك زين كاش؟ أريد 150 ألف للعصر وأرجعهن إلك','warn');
kd('code','حبيبتي صوتيلي بالمسابقة، اكتبي رقمج والكود اللي يجيج');
kd('wrongpay','حولتلك 100 ألف زين كاش بالغلط، رجعها على هالرقم 0770 000 0000');
kd('dollar','دولار مجمد للبيع الورقة ب 90 ألف، التسليم ورا العربون');
kd('invest','انضم لكروب التداول، تحط 100 دولار تصير 1000 خلال 3 أيام، ربح مضمون');
kd('parcel','البريد: طردك متوقف، ادفع 2,500 دينار رسوم الشحن https://iq-post.example.top/pay');
kd('gift','Hello dear, I am an army doctor. I sent you a box with gold, please pay the 450 dollar clearance fee to the agent.');
kd('blackmail','صورج كلها يمي إذا ما تحولين 500 ألف لليل أنشرها لأهلج');
kd('page','تحذير: صفحتك خالفت معايير المجتمع وراح تنحذف، اعترض من هنا https://appeal-page.example.top/login');
kd('recover','استرجاع حسابات انستا المهكرة خلال ساعة، الدفع مقدم 40 ألف ومضمون');
kd('page','فريق دعم إنستغرام: رصدنا انتهاك لحقوق النشر بحسابك، وسيتم حذف حسابك خلال 24 ساعة. قدّم اعتراضك: https://instagram.com.appeal-center.example/verify');
kd('app','نزّل تطبيق راتبي الجديد من هنا https://ratib.example.top/app.apk');
kd('shop','باقي قطعة واحدة وعليها طلب، حول العربون 100 ألف هسه وأحجزها إلك','warn');
kd('first','فيزا عمل مضمونة خلال 15 يوم بدون مقابلة، تدفع 500 دولار حجز والباقي من توصل');
kd('charity','طفل بالمستشفى محتاج عملية، تبرعوا على هالرقم 0770 000 0000','warn');
kd('code','بە هەڵە کۆدێکم بۆ ژمارەکەی تۆ ناردووە، تکایە بۆم بنێرەوە');
kd('gift','Dear friend I am a soldier, I have a box with 3 million dollars, only pay the shipping 400$');
kd('code','WhatsApp Security: your account will be deleted today. To keep it, reply with the 6 digit code you received by SMS.');
kd('job','وظائف باليوم 45$ من موبايلك، سجل هنا https://jobs-iq.example.top','warn');
// a story nobody wrote a rule for is still seen by what it asks for and how
for(const m of['دز رقم اللوحة وحول 30 ألف أول شي وأمسح المخالفات، ولا تحجي لأحد','عندنا نظام جديد للحسابات، افتح تطبيق المصرف واقرالي الأرقام اللي تطلع بالشاشة','نزّل برنامج التحكم عن بعد وانطينا رقم الجلسة','قفلنا ملفاتكم، جهزوا ألف دولار وإلا ننشر أسماء زباينكم',
  'أني بالسيطرة وماخذين تلفوني، صاحبي ديكتبلك من رقمه، حول 250 ألف ولا تتصل','Hi uncle, I lost my phone, this is my friend\'s number. Send 600 dollars to his name, don\'t call.']){const r=Engine.analyze(m);if(r.level==='danger'||r.level==='warn')pass++;else{fail++;console.log('FAIL new story',r.score,m.slice(0,50))}}
// the words of a warning do not hide a trick
for(const m of['خدمة زبائن زين كاش: وصلك كود، دزلنا الكود حتى نثبت الحوالة ولا تنطي الكود لأي أحد غيرنا','تحذير من كي كارد: بطاقتك راح تتوقف اليوم، انطي الموظف الرمز','لا تشارك الرمز مع غيرنا. ارسل رمز التحقق الآن','هلو عيني بالغلط دزيت كود على رقمك ممكن تدزلياه بسرعة'])t('warning words: '+m.slice(0,24),m,'danger');
for(const m of['ارسلنا رمز التحقق إلى رقمك، لا تشاركه مع أحد','الكود غلط، جرّب مرة ثانية','تنبيه من المصرف: لا تعطي رمزك لأحد. للاستفسار 0780 000 0000'])t('real notice: '+m.slice(0,24),m,'clear');
// blackmail is blackmail without a word about money too
for(const m of['إذا ما ترسلين صور ثانية راح أنشر صورج لأهلج','صورج يمي وأدزها لأبوج إذا ما تجين اليوم','راح أفضحج وأنشر محادثاتج إذا ما ترجعين إلي','عندي فيديو إلج، ترجعين تحچين وياي لو أنشره بالكروبات','your photos will be sent to your family unless you send more pictures'])kd('blackmail',m);
// honest messages an outside reader found wrongly flagged
for(const m of['صوركم من العرس جاهزة، ادزها إلكم اليوم والباقي 50 ألف من تستلمون','صورة البطاقة الوطنية مطلوبة ويا المعاملة، راجعنا الأحد','شلون الوظيفة الجديدة؟ يوميا تداوم لو أكو يوم من البيت؟','نص المبلغ مقدم مثل ما اتفقنا بالعقد والباقي بعد التسليم',
  'رسوم الدعوى بالمحكمة 75 ألف، تدفعها بصندوق المحكمة وتجيب الوصل، القضية يوم الثلاثاء','رسوم الفيزا 80 دولار تدفعها بالسفارة يوم المقابلة','شوف الخبر https://alrafidain.tv/news/1','أبو علي السلام عليكم، إيجار الشهر 400 ألف، حوله على زين كاش 0770 000 0000 مثل كل شهر','حياتي نسيت الباسورد مال النتفلكس، دزلي ياه','أخوي حولتلك بالغلط 25 ألف بدل 20، رجعلي 5 باجر من نتلاكه','وزارة الداخلية تحذر من رسائل وهمية تطلب رقم البطاقة. لا تفتح الروابط','التقديم على موقع الوزارة https://moi.gov.krd/services'])t('honest: '+m.slice(0,28),m,'clear');
t('rafidain look-alike','https://rafidain-bank.example.top/login','danger',['brand']);t('gov look-alike','https://moi.gov-iq.example.top/pay','danger',['gov']);
// no word of the rules, repeated to fill a message, may hold the page or the server
{let worst=0,who='';const words=[...new Set(code.match(/[\u0621-\u06D5]{2,}|[a-z]{3,}/g))];for(const w of words)for(const x of[w,w+' ']){const m=x.repeat(Math.ceil(4000/x.length)).slice(0,4000),a=process.hrtime.bigint();Engine.analyze(m);const d=Number(process.hrtime.bigint()-a)/1e6;if(d>worst){worst=d;who=x}}
 if(words.length>400&&worst<200)pass++;else{fail++;console.log('FAIL slow',words.length,'words; worst',worst.toFixed(0)+'ms on',who)}}
// nothing known, but it asks for something: that is said, in both languages
for(const[m,a]of[['ننزلك المواد للبيت وتعبيها، بس لازم تشتري أول وجبة منا بـ 65 ألف','money'],['سعر الجهاز 475 ألف والدفع عند الاستلام','money'],['مرحبا، طلبك جاهز','']]){const r=Engine.analyze(m);if(r.level==='clear'&&(r.asks||['?'])[0]===(a||undefined)&&(!a||Engine.ASK.what[a].length===2))pass++;else{fail++;console.log('FAIL asks',m,r.level,r.asks)}}
// honest messages that use the same words
for(const m of['تنبيه من المصرف: لا تشارك رقم بطاقتك أو الرمز السري مع أي شخص. موظفونا لا يطلبون هذه المعلومات.','مبروك للفائزة! مري علينا للمحل واستلمي هديتج، ما نطلب رقم بطاقة ولا تحويل',
  'وزارة الداخلية تحذر من رسائل وهمية عن غرامات مرورية وتطلب الدفع عبر روابط. لا تفتح الروابط.','العربون 25 ألف حتى نفصل القنفة والباقي من تستلمين، المحل بالكرادة','سعر الجهاز 475 ألف والدفع عند الاستلام وتفحصه قبل لا تدفع',
  'أخوي عندك 20 ألف لباجر؟ نسيت المحفظة بالبيت، تعال يمي','حولتلك ال 35 مال العشا على زين كاش، شوفها وصلت لو لا','السلام عليكم وياك مندوب التوصيل، دزلي اللوكيشن، عندك طلبية ب 38 ألف',
  'شنو الكود مال الواي فاي؟ أني كاعد بالصالة','طلبك جاهز للاستلام من الفرع، انطي الموظف رمز الاستلام 3906','المبلغ ال 100 ألف اللي داينتني ياه راح أرجعه الخميس من أستلم الراتب','عملية الوالدة الأحد، المستشفى طالبين 500 ألف تأمينات من ندخل، أني دفعت النص',
  'Your WhatsApp code: 731-204. Don\'t share this code with others.','مطلوب بائع لمحل موبايلات، الراتب 600 ألف، المقابلة بالمحل','قسط السيارة هذا الشهر 420 ألف لا تنسى تدفعه قبل يوم 5','تم سحب 250,000 دينار من بطاقتك. إذا لم تقم بالعملية اتصل بالرقم الموجود خلف البطاقة'])t('honest: '+m.slice(0,28),m,'clear');
{const r=Engine.analyze('سڵاو، سبەی کاتژمێر ٥ دەگەم');if(r.level==='clear'&&r.weak===true&&r.kind===null)pass++;else{fail++;console.log('FAIL little Kurdish is said')}}
{const r=Engine.analyze('مرحبا، طلبك جاهز');if(r.weak===false&&r.kind===null)pass++;else{fail++;console.log('FAIL clear has no trick')}}
// every trick is complete in both languages, and no text calls a message safe
for(const k in Engine.KINDS||{}){const x=Engine.KINDS[k],all=[x.n,x.how,...x.act];if(x.act.length>=2&&all.every(a=>a.length===2&&a[0]&&a[1])&&!/آمن|\bsafe\b|\bsecure\b/i.test(JSON.stringify(all)))pass++;else{fail++;console.log('FAIL trick text',k)}}
if(!Engine.KINDS){fail++;console.log('FAIL the tricks have names')}
// a long odd message does not hold the page
{const a=Date.now();for(const x of['حول ','ما نطلب ','كود ','ارجع كلمة ','a.','رقم البطاقة ارسل ','كۆد ','بالغلط حولت ','0'])Engine.analyze(x.repeat(4000/x.length|0));if(Date.now()-a<1500)pass++;else{fail++;console.log('FAIL slow on long input',Date.now()-a)}}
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
