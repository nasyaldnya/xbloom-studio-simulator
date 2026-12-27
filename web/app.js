'use strict';
const $=id=>document.getElementById(id);
const replayOnly = document.documentElement.dataset.deployment === 'pages';
const dict=Object.fromEntries(`
view|محاكي الماكينة|Simulator|模拟器
files|البرامج الثابتة|Firmware|固件
compare|مقارنة إصدارين|Compare versions|版本对比
protocol|دليل المطور|Developer guide|开发指南
demo|إعادة تشغيل مسجّلة|Recorded replay|记录回放
local|محاكاة محلية|Local simulation|本地仿真
replay|تشغيل التسجيل|Play replay|播放
run|بدء الاختبار|Run test|开始测试
stop|إيقاف الاختبار|Stop test|停止测试
reset|من البداية|Restart|重播
pause|إيقاف مؤقت|Pause|暂停
export|تصدير السجل ↓|Export trace ↓|导出记录 ↓
history|القراءات عبر الزمن|Telemetry|遥测曲线
stream|سجل رسائل البلوتوث|BLE message log|蓝牙消息记录
time|الوقت|Time|时间
command|الأمر|Command|指令
status|الحالة|Status|状态
bytes|الحمولة|Payload|载荷
foot|مشروع مجتمعي مستقل • المحاكاة محلية ولا تتصل بماكينة حقيقية • الأوقات افتراضية|Independent community project • Local only, no physical machine • Virtual time|独立社区项目 • 仅本地模拟，不连接实体设备 • 虚拟时间
fileHelp|اختر ملف BIN من جهازك لكل خانة. يبقى الملف في ذاكرة الخادم المحلي. استخدم فقط صورًا موثوقة تملك حق استخدامها. أغلق الخادم لمسحها.|Select a BIN file for each slot. Files stay in local server memory. Only use trusted images you may lawfully use. Closing the server clears them.|每个槽位选择一个 BIN 文件。文件仅保存在本地服务内存中。仅使用可信且有权使用的固件。退出服务后清除。
compat|توافق الإصدارات|Compatibility|兼容性
profile|تعريفات مضمّنة لإصداري 12.0D.500 و12.0D.530 فقط. إذا لم تُعرف البصمة، تُعرض معلومات الملف ويُمنع التنفيذ إلى أن يُضاف تعريف محلي. التفاصيل في README.|Built-in profiles for 12.0D.500 and 12.0D.530 only. Unknown images can be inspected but need a local profile to run. See README.|内置 12.0D.500 和 12.0D.530 配置。未知固件只显示信息，需添加本地配置才能运行。请参阅 README。
load|اختر ملفًا محليًا|Choose local file|选择本地文件
clear|إزالة|Remove|移除
open|فتح في المحاكي|Open simulator|打开模拟器
missing|يلزم تعريف محلي|Local profile required|需要本地配置
custom|تعريف تجريبي|Experimental profile|实验配置
empty|خانة فارغة|Empty slot|空槽
wrong|تعذّر التحميل. تحقق من الملف والتعريف وحجم الملف حتى 128 كيلوبايت.|Cannot load. Check profile and image size (maximum 128 KiB).|无法加载。请检查配置与文件大小（最大128 KiB）。
failure|تعذّر إكمال الاختبار. راجع السجل.|Test incomplete. Check the trace.|测试未完成，请查看记录。
offline|تعذّر الوصول للخادم المحلي. أعد تشغيل lab.py ثم حدّث الصفحة.|Local server unavailable. Restart lab.py and reload.|无法连接本地服务。重启 lab.py 后刷新页面。
grind|الطحن · 16 غ|Grind · 16 g|研磨 · 16 g
water|الماء · 50 مل|Water · 50 ml|出水 · 50 ml
scale|الميزان والتصفير|Scale and tare|称重与去皮
brew|تحضير · 248 مل|Brew · 248 ml|冲煮 · 248 ml
calibrate|معايرة الطاحونة|Grinder calibration|研磨校准
boot|إقلاع بارد|Cold boot|冷启动
ready|الشاشة الرئيسية|Home|主界面
adjust|ضبط الطاحونة|Adjusting grinder|调整研磨
grinding|طحن البن|Grinding|研磨中
pour|صب الماء|Pouring|注水中
done|اكتمل الاختبار|Test complete|测试完成
idle|بانتظار البدء|Not started|等待开始
running|قيد التشغيل|Running|运行中
rpm|سرعة الطاحونة|Grinder speed|研磨转速
ground|البن المطحون|Ground coffee|已磨咖啡
volume|حجم الماء|Water volume|出水量
weight|قراءة الميزان|Scale reading|秤读数
temp|حرارة المتحكم|Controller reading|控制器温度
target|الحرارة المطلوبة|Target temperature|目标温度
note|الخط المتقطّع هو الهدف. القراءة من المتحكم وليست حرارة الكوب.|Dashed line is the target. Controller reading, not cup temperature.|虚线为目标温度。读数来自控制器，不代表杯中温度。
axis|المحور الأفقي بالثواني الافتراضية. الشرطة تعني غياب القراءة.|Horizontal axis in virtual seconds. A dash means no reading.|横轴为虚拟秒。短横线表示无数据。
need|حمّل إصدارين في صفحة البرامج الثابتة للمقارنة المحلية.|Load two images in Firmware for local comparison.|请在固件页加载两个版本进行本地对比。
pairNote|اختبار موحّد من إقلاع بارد لكل إصدار. الفرق = B − A. النتائج تخص النموذج الافتراضي فقط.|Identical cold-start test. Difference = B − A. Results apply to the model only.|相同冷启动测试。差值 = B − A。结果仅适用于模拟模型。
delta|الفرق|Difference|差值
measure|المقياس|Metric|指标
duration|مدة الطحن|Grinding duration|研磨时长
peak|أقصى حرارة|Peak temperature|峰值温度
maxRpm|أقصى سرعة|Peak RPM|最高转速
latest|آخر قراءة|Last reading|最新读数
noData|بانتظار البيانات|Awaiting samples|等待数据
record|تسجيل|Recording|记录
slot|ملف محلي|Local image|本地固件
wifi|لا تتوفر قياسات Wi-Fi مؤكدة. الاتصال بين المتصفح والخادم محلي ولا يمثل بروتوكول الماكينة اللاسلكي.|No verified Wi-Fi measurements. The local web server is not the machine's Wi-Fi protocol.|暂无已验证的 Wi-Fi 数据。本地网页服务并非机器的 Wi-Fi 协议。
guide|استخدم السجل المصدّر لبناء قارئ بيانات على iOS أو سطح المكتب. يحاكي المحرك بايتات البلوتوث عبر UART2 دون بث لاسلكي. TX من العميل، وRX من الفيرموير. تأكد من سلامة الإطار قبل تفسيره.|Use exported traces for an iOS or desktop parser. The engine models BLE bytes via UART2 without radio traffic. TX comes from the client and RX from firmware. Validate frames before decoding.|可用导出的记录开发 iOS 或桌面解析器。引擎通过 UART2 模拟蓝牙数据，不使用无线电。TX 来自客户端，RX 来自固件。解析前请校验帧。
ack|الإقرار وحده لا يثبت انتهاء العملية. راقب أحداث البدء والتوقف والكميات والنهاية.|Acknowledgement alone does not prove completion. Check start, stop, volume and end events.|确认响应并不代表完成。请检查开始、停止、水量和结束事件。
`.trim().split('\n').map(line=>{const [k,...v]=line.split('|');return [k,v]}));
const locales=['ar','en','zh'];
let lang=locales.indexOf(localStorage.getItem('lang'));
if(lang<0)lang=locales.indexOf('en');
let tab='view',src='brew',scenario='grind',pair='demo',test='grind';
let recordings={},images={},jobs={},pos=108000,playing=false,signal=6,overlay=2,busy=false,previous=0;
const t=k=>dict[k]?.[lang]||k;
const names=['','','rpm','ground','volume','weight','temp','target'],units=['','','rpm','g','ml','g','°C','°C'];
const scenarios=['grind','water','scale','brew','calibrate'];
const slots=['A','B'],live=()=>src.startsWith('live'), key=()=>src.slice(-1);
const blank=()=>({points:[],events:[],status:'idle'});
const isBrew = () => src.startsWith('brew') || (live() && jobs[key()]?.scenario === 'brew');
const dataset=()=> (live()?jobs[key()]:recordings[src])||blank();
const version=k=>['B','brew530'].includes(k)?'12.0D.530':'12.0D.500';
const esc=v=>String(v??'—').replace(/[&<>"']/g,x=>'&#'+x.charCodeAt(0)+';');
const fmt=ms=>String(Math.floor(ms/60000)).padStart(2,'0')+':'+String(Math.floor(ms/1000)%60).padStart(2,'0');
const opts=(id,rows,v)=>{$(id).replaceChildren(...rows.map(([k,s])=>new Option(s,k,false,String(k)===String(v))))};
const running=()=>slots.some(k=>jobs[k]?.status==='running');
const localTag=k=>k+' · '+(images[k]?.version||t('empty'));
const enActions={8100:'Handshake',8001:'Recipe',8002:'Start',8003:'Scale',8006:'Grinder',8007:'Brewer',3500:'Motor',3502:'Calibration',4506:'Water',8012:'Exit grinder',8013:'Exit brewer',8014:'Exit scale',8023:'Screen',8102:'Dose',8104:'Brew setup',8500:'Tare',40506:'Grinding',40507:'Grind stop',40510:'Pour start',40511:'Pour stop',40512:'End',40513:'Unconfirmed end',40521:'Machine info',40523:'µl · float32 LE',20501:'g · float32 LE',10507:'g · float32 LE',40526:'Gear'};
Object.assign(dict,{
 overview:['قراءات التحضير','Brew telemetry','冲煮遥测'],
 stage:['الصبّة الحالية','Pour','当前注水段'],progress:['الماء المصبوب','Water progress','注水进度'],
 black:['أسود','Black','黑色'],white:['أبيض','White','白色'],noPhoto:['استورد صور الماكينة من التطبيق الرسمي لتظهر هنا.','Import the official machine photos to display them here.','导入官方设备图片后即可在此显示。']
});
Object.assign(dict, {
 shareTitle:['استيراد وصفة xBloom','Import an xBloom recipe','导入 xBloom 配方'],
 shareLabel:['رابط المشاركة','Share link','分享链接'],
 shareLoad:['عرض الوصفة','Preview recipe','预览配方'],
 sharePending:['جارٍ جلب الوصفة…','Loading recipe…','正在加载配方…'],
 shareInvalid:['أدخل رابط مشاركة صالحًا من xBloom.','Enter a valid xBloom share link.','请输入有效的 xBloom 分享链接。'],
 shareFailed:['تعذّر جلب الوصفة من xBloom.','Unable to load the recipe from xBloom.','无法从 xBloom 加载配方。'],
 shareMissing:['بيانات الصبّات ناقصة في رد xBloom. لا يمكن تشغيل الوصفة بهذه البيانات.','xBloom returned incomplete pour data. This recipe cannot run with these fields.','xBloom 返回的注水数据不完整，无法运行此配方。'],
 sharePreview:['لمعاينة الوصفة. تشغيلها يتطلب حمولة J15 المترجمة للفيرموير.','Recipe preview. Running it requires a compiled J15 firmware payload.','配方预览。运行需要编译好的 J15 固件载荷。'],
 dose:['الجرعة','Dose','粉量'], grindSetting:['درجة الطحن','Grind setting','研磨度'],
 ratio:['نسبة الماء للبن','Water ratio','水粉比'], pourCount:['عدد الصبّات','Pour count','注水段数'],
 flowRate:['التدفق','Flow','流速'], pauseSeconds:['الانتظار','Pause','等待']
});
let shareState = null;
function renderShare() {
 const box = $('share-result');
 box.replaceChildren();
 if (!shareState) return;
 const { recipe, message } = shareState;
 const add = (tag, content, parent = box) => {
  const node = document.createElement(tag);
  node.textContent = content;
  parent.append(node);
  return node;
 };
 if (!recipe) {
  add('p', t(message));
  return;
 }
 add('h2', recipe.name).dir = 'auto';
 const fields = [['dose', recipe.dose, 'g'], ['grindSetting', recipe.grind, ''],
   ['rpm', recipe.rpm, 'rpm'], ['ratio', recipe.ratio, ''], ['pourCount', recipe.pourCount, '']];
 const summary = add('dl', '');
 for (const [name, value, unit] of fields) {
  add('dt', t(name), summary);
  add('dd', value == null ? '—' : String(value) + (unit ? ' ' + unit : ''), summary).dir = 'ltr';
 }
 const complete = recipe.pours.length > 0
  && (recipe.pourCount == null || recipe.pours.length === recipe.pourCount)
  && recipe.pours.every(p => p.volume != null && p.temperature != null);
 add('p', t(complete ? 'sharePreview' : 'shareMissing'));
 if (!recipe.pours.length) return;
 const table = add('table', '');
 const columns = [['volume','volume','ml'], ['temp','temperature','°C'],
   ['flowRate','flowRate','ml/s'], ['pauseSeconds','pausing','s']];
 const title = add('tr','',table.createTHead());
 add('th','#',title);
 columns.forEach(([name]) => add('th', t(name), title));
 const body = table.createTBody();
 recipe.pours.forEach((pour, i) => {
  const row = add('tr','',body);
  add('td', i + 1, row);
  columns.forEach(([,key,unit]) => add('td', pour[key] == null ? '—' : pour[key] + ' ' + unit, row).dir = 'ltr');
 });
}
$('share-form').onsubmit = async event => {
 event.preventDefault();
 const button = $('share-form').querySelector('button');
 button.disabled = true;
 shareState = { message:'sharePending' };
 renderShare();
 try {
  const response = await fetch('/api/share', {
   method:'POST', headers:{ 'X-J15':'local' }, body:$('share-url').value,
  });
  const data = await response.json();
  shareState = response.ok ? { recipe:data } :
   { message:data.error === 'invalid_share' ? 'shareInvalid' : 'shareFailed' };
 } catch {
  shareState = { message:'shareFailed' };
 } finally {
  button.disabled = false;
  renderShare();
 }
};
Object.assign(dict, {
 logShort:['TX طلب من التطبيق، وRX رد أو إشعار من الفيرموير. الوقت افتراضي.','TX is a client request. RX is a firmware reply or notification. Time is virtual.','TX 是客户端请求，RX 是固件响应或通知。时间为虚拟时间。'],
 logLink:['طريقة قراءة السجل','How to read the log','如何读日志'],
 logColumns:['أعمدة السجل','Log columns','日志字段'],
 logTime:['الثواني منذ بدء المحاكاة. ملف JSON يستخدم الملّي ثانية.','Seconds since the simulation started. JSON uses milliseconds.','自仿真启动起的秒数。JSON 使用毫秒。'],
 logCode:['معرّف الرسالة بالأرقام العشرية، ويظهر وصفها بجانبه.','Decimal message identifier followed by its meaning.','十进制消息编号及其含义。'],
 logStatus:['الحالة تظهر بالصيغة السداسية. الشرطة في سطر TX تعني أن هذا السجل لا يضع حالة للطلب.','Shown in hex. A dash on a TX row means no status was logged for the request.','状态为十六进制。TX 行的短横线表示请求没有记录状态。'],
 logBytes:['بايتات البيانات فقط بصيغة سداسية. الرأس وCRC غير معروضين في الجدول.','Payload bytes in hex. The table omits the frame header and CRC.','十六进制载荷字节。表格省略帧头和 CRC。'],
 logExample:['مثال من تحضير 530','Worked example from brew 530','530 冲煮示例'],
 logUpload:['أقرّ الفيرموير استلام الوصفة بالحالة C1.','Firmware acknowledged recipe upload with C1.','固件以 C1 确认已接收配方。'],
 logUploadTx:['طلب رفع الوصفة.','Client requests recipe upload.','客户端请求上传配方。'],
 logPour:['بدأت الصبّة الثانية. الحمولة 01000000 تساوي 1 بترتيب Little Endian، والترقيم يبدأ من صفر.','Second pour starts. 01000000 decodes to 1 as LE32. Pour indices start at zero.','第二段注水开始。01000000 按 LE32 解码为 1，段索引从零开始。'],
 logEnd:['إشارة نهاية الجلسة. راجع حجم الماء في القياسات.','End event. Check the water amount in telemetry.','结束事件。请结合遥测确认水量。'],
 logExport:['صدّر JSON للحصول على أحداث الجلسة والعينات. تعرض هذه الشاشة أحدث 60 رسالة عند الوقت المختار.','Export JSON for session events and samples. The view shows up to 60 recent messages at the selected time.','导出 JSON 获取会话事件和样本。界面显示选定时间点之前最多 60 条消息。'],
 logSources:['الماء والميزان يُفكّان من إشعارات البلوتوث في تشغيل 530. خطوط الحرارة تأتي من القيم الداخلية للمتحكم الافتراضي.','On 530, water and scale values are decoded from BLE notifications. The temperature traces come from internal virtual controller values.','530 的水量与称重来自蓝牙通知。温度曲线来自虚拟控制器内部值。'],
 replayFoot:['إعادة تشغيل بيانات مسجّلة · التوقيت افتراضي','Recorded replay · virtual time','实验记录回放 · 虚拟时间'],
 logFull:['الدليل الكامل والأمثلة على GitHub','Full guide and examples on GitHub','GitHub 完整指南与示例']
});
function renderLogGuide() {
 const rows = [
  ['26.500 s', 'TX 8001', t('logUploadTx')],
  ['26.860 s', 'RX 8001 · C1', t('logUpload')],
  ['94.412 s', 'RX 40510 · 01000000', t('logPour')],
  ['201.002 s', 'RX 40512 · C1', t('logEnd')]
 ];
 const columns = [['time','logTime'],['TX / RX','logShort'],['command','logCode'],['status','logStatus'],['bytes','logBytes']];
 $('log-guide').innerHTML = '<h2>'+t('logColumns')+'</h2><dl class="log-columns">'
   + columns.map(([name, desc]) => '<dt>'+t(name)+'</dt><dd>'+t(desc)+'</dd>').join('')
   + '</dl><h2>'+t('logExample')+'</h2><div class="log-examples"><table><tbody>'
   + rows.map(([time,code,desc])=>'<tr><td dir="ltr">'+time+'</td><td dir="ltr">'+code+'</td><td>'+desc+'</td></tr>').join('')
   + '</tbody></table></div><p>'+t('logExport')+'</p><p>'+t('logSources')
   + '</p><a href="https://github.com/nasyaldnya/xbloom-studio-simulator/blob/main/docs/'
   + (['protocol.ar.md', 'protocol.md', 'protocol.zh-CN.md'][lang]) + '">'+t('logFull')+'</a>';
}
const labelsByCode={
8100:['مصافحة','握手'],8001:['رفع الوصفة','上传配方'],8002:['تشغيل','启动'],8003:['الميزان','电子秤'],8006:['الطاحونة','研磨机'],8007:['الماء','出水'],3500:['المحرك','电机'],3502:['معايرة','校准'],4506:['صب','注水'],8012:['خروج الطاحونة','退出研磨'],8013:['خروج الماء','退出出水'],8014:['خروج الميزان','退出称重'],8023:['الشاشة','屏幕'],8102:['الجرعة','粉量'],8104:['تهيئة التحضير','冲煮设置'],8500:['تصفير','去皮'],40506:['بدء الطحن','开始研磨'],40507:['توقف الطحن','停止研磨'],40510:['بدء الصب','开始注水'],40511:['توقف الصب','停止注水'],40512:['النهاية','结束'],40513:['نهاية غير مؤكدة','结束未确认'],40521:['معلومات الماكينة','设备信息'],40526:['موضع الترس','齿轮位置']};
let actionMap={};
function language(){
 renderLogGuide();
 renderShare();
 actionMap=Object.fromEntries(Object.entries(enActions).map(([id,label])=>[id,lang===1?label:labelsByCode[id]?.[lang===0?0:1]||label]));
 $('lang').value=locales[lang];document.documentElement.lang=locales[lang];document.documentElement.dir=lang?'ltr':'rtl';
 document.querySelectorAll('[data-i]').forEach(e=>e.textContent=t(e.dataset.i));
 if(replayOnly)document.querySelector('footer').textContent=t('replayFoot');
 for(const id of ['source','scenario','pairSource','test','signal','overlay'])$(id).setAttribute('aria-label',t(({source:'files',scenario:'run',pairSource:'compare',test:'run',signal:'measure',overlay:'measure'})[id]));
 $('guide').innerHTML='<h2>Bluetooth LE · UART2</h2><p>'+t('guide')+'</p>'+['Service · 0000e0ff-3c17-d293-8e48-14fe2e4da212','FFE1 · 0000ffe1-0000-1000-8000-00805f9b34fb · TX','FFE2 · 0000ffe2-0000-1000-8000-00805f9b34fb · RX','58 | device | function | code LE16 | size LE32 | status | payload | CRC-16/KERMIT LE16'].map(s=>'<code>'+s+'</code><br>').join('')+'<p>'+t('ack')+'</p><h2>Wi-Fi</h2><p>'+t('wifi')+'</p>';
 $('dictionary').innerHTML='<h2>'+t('command')+'</h2><table>'+Object.entries(actionMap).map(([k,v])=>'<tr><td>'+k+'</td><td dir="ltr">'+v+'</td></tr>').join('')+'</table>';
 files();menus();show(tab);
}
function menus(){
 opts('source',[...(recordings.brew530 ? [['brew530',t('record')+' · 530 · '+t('brew')]] : []),['brew',t('record')+' · 500 · '+t('brew')],...slots.map(k=>[k,t('record')+' · '+version(k).slice(-3)+' · '+t('grind')]),...slots.filter(k=>images[k]?.version).map(k=>['live'+k,localTag(k)])],src);
 opts('pairSource',replayOnly ? [['demo',t('demo')]] : [['demo',t('demo')],['local',t('local')]],pair);
 $('pairSource').hidden=replayOnly;
 for(const [id,val] of [['scenario',scenario],['test',test]])opts(id,scenarios.map(k=>[k,t(k)]),val);
 for(const [id,val] of [['signal',signal],['overlay',overlay]])opts(id,[2,3,4,5,6,7].map(k=>[k,t(names[k])]),val);
 $('scenario').hidden=!live();$('test').hidden=pair==='demo';
}
function show(name){
 tab=name;$('notice').textContent='';$('title').textContent=t(name);
 document.querySelectorAll('main>section').forEach(e=>e.hidden=e.id!==tab);
 document.querySelectorAll('nav button').forEach(e=>e.classList.toggle('active',e.dataset.tab===tab));render();
}
function notify(msg){$('notice').textContent=t(msg)}
async function api(path,body){
 const r=await fetch('/api/'+path,body===undefined?{}:{method:'POST',headers:{'X-J15':'local'},body});
 if(!r.ok)throw Error('HTTP '+r.status);return r.json();
}
async function safe(fn){
 if(busy)return; busy=true;
 try{await fn()}catch(e){notify('offline')}finally{busy=false;render()}
}
function files(){
 $('slots').innerHTML=slots.map(k=>{
 const info=images[k];
 return '<article><h2>'+localTag(k)+'</h2>'+(info?'<code>SHA-256 · '+info.sha+'</code><code>'+info.size+' B · MSP '+info.msp+' · Reset '+info.reset+'</code><p>'+(!info.version?t('missing'):info.experimental?t('custom'):'J15 · '+info.version)+'</p>':'<p>BIN · ≤ 128 KiB</p>')+
 '<input type="file" accept=".bin" hidden id="file'+k+'"><button class="primary" id="pick'+k+'">'+t('load')+'</button>'+(info?.version?'<button id="open'+k+'">'+t('open')+'</button>':'')+(info?'<button id="clear'+k+'">'+t('clear')+'</button>':'')+'</article>'}).join('');
 for(const k of slots){
 $('pick'+k).onclick=()=>$('file'+k).click();
 $('file'+k).onchange=async e=>{
 const f=e.target.files[0];if(!f)return;
 if(running()||f.size>131072||f.size<1024)return notify('wrong');
 try{images[k]=await api('load/'+k,f);delete jobs[k];$('notice').textContent='';files();menus()}
 catch{notify('wrong')}
 };
 if($('open'+k))$('open'+k).onclick=()=>{choose('live'+k);show('view')};
 if($('clear'+k))$('clear'+k).onclick=()=>safe(async()=>{if(running())return;await api('clear/'+k,'');delete images[k];delete jobs[k];if(src==='live'+k)choose('brew');files();menus()});
 }
}
function plot(id, series, col, events = []) {
 const canvas = $(id), width = canvas.clientWidth, height = canvas.clientHeight;
 if (!width) return;
 const scale = window.devicePixelRatio || 1;
 canvas.width = width * scale;
 canvas.height = height * scale;
 canvas.setAttribute('aria-label', t(names[col]));
 const ctx = canvas.getContext('2d');
 ctx.scale(scale, scale);
 const traces = series.map(([points, color], index) => ({
  points, color, column: col, label: series.length > 1 ? (index ? 'B' : 'A') : t(names[col])
 }));
 if (id === 'chart' && col === 6 && series.length) {
  traces.push({ points: series[0][0], color: '#f3c888', column: 7, dashed: true, label: t('target') });
 }
 const values = traces.flatMap(trace => trace.points.map(p => p[trace.column])).filter(Number.isFinite);
 const end = Math.max(1000, ...traces.map(trace => trace.points.at(-1)?.[0] || 0));
 const min = Math.min(0, ...values);
 const maximum = Math.max(1, ...values);
 const interval = (maximum - min) / 4;
 const step = Math.ceil(interval / (10 ** Math.floor(Math.log10(interval)))) * 10 ** Math.floor(Math.log10(interval));
 const max = min + step * 4;
 const left = 44, right = width - 20, top = 13, bottom = height - 27;
 const x = ms => left + (right - left) * ms / end;
 const y = value => top + (bottom - top) * (max - value) / (max - min);
 const owner = canvas.parentElement;
 let tooltip = owner.querySelector('.chart-hover');
 if (!tooltip) {
  tooltip = document.createElement('div');
  tooltip.className = 'chart-hover';
  tooltip.hidden = true;
  owner.append(tooltip);
 }
 const paint = cursor => {
  ctx.clearRect(0, 0, width, height);
  ctx.font = '11px Consolas, monospace';
  ctx.textAlign = 'right';
  ctx.fillStyle = '#a8a3ae';
  for (let i = 0; i <= 4; i++) {
   const value = min + step * i;
   ctx.strokeStyle = '#302e36';
   ctx.setLineDash(i ? [3,4] : []);
   ctx.beginPath(); ctx.moveTo(left, y(value)); ctx.lineTo(right, y(value)); ctx.stroke();
   ctx.fillText(String(Number(value.toFixed(2))), left - 8, y(value) + 4);
  }
  ctx.textAlign = 'center';
  for (let i = 0; i <= 4; i++) ctx.fillText(fmt(end * i / 4), x(end * i / 4), height - 5);
  if (!values.length) ctx.fillText(t('noData'), width / 2, height / 2);
  const stops = events.filter(e => e[1] === 'RX' && e[2] === 40510);
  stops.forEach(([ms], index) => {
   ctx.strokeStyle = '#71697c'; ctx.setLineDash([2,5]);
   ctx.beginPath(); ctx.moveTo(x(ms), top + 12); ctx.lineTo(x(ms), bottom); ctx.stroke();
   ctx.fillStyle = '#c5becd'; ctx.fillText(String(index + 1), x(ms), top + 8);
  });
  for (const trace of traces) {
   const segments = [];
   let segment = [];
   for (const point of trace.points) {
    if (Number.isFinite(point[trace.column])) segment.push([x(point[0]), y(point[trace.column])]);
    else if (segment.length) { segments.push(segment); segment = []; }
   }
   if (segment.length) segments.push(segment);
   ctx.strokeStyle = trace.color;
   ctx.lineWidth = trace.dashed ? 1.3 : 2;
   ctx.setLineDash(trace.dashed ? [5,5] : []);
   for (const points of segments) {
    if (id === 'chart' && !trace.dashed) {
     const fill = ctx.createLinearGradient(0, top, 0, bottom);
     fill.addColorStop(0, trace.color + '36');
     fill.addColorStop(1, trace.color + '00');
     ctx.beginPath(); ctx.moveTo(points[0][0], bottom);
     points.forEach(([px,py]) => ctx.lineTo(px,py));
     ctx.lineTo(points.at(-1)[0], bottom); ctx.closePath();
     ctx.fillStyle = fill; ctx.fill();
    }
    ctx.beginPath(); ctx.moveTo(...points[0]);
    points.slice(1).forEach(point => ctx.lineTo(...point));
    ctx.stroke();
   }
  }
  tooltip.hidden = cursor == null || !values.length;
  if (tooltip.hidden) return;
  ctx.setLineDash([3,3]); ctx.lineWidth = 1; ctx.strokeStyle = '#a8a3ae';
  ctx.beginPath(); ctx.moveTo(x(cursor), top); ctx.lineTo(x(cursor), bottom); ctx.stroke();
  const readings = [];
  for (const trace of traces) {
   if (cursor < (trace.points[0]?.[0] ?? Infinity) || cursor > (trace.points.at(-1)?.[0] ?? -1)) continue;
   const nearest = trace.points.reduce((a,b)=>Math.abs(b[0]-cursor)<Math.abs(a[0]-cursor)?b:a);
   const value = nearest[trace.column];
   if (!Number.isFinite(value)) continue;
   readings.push(trace.label + '  ' + value + ' ' + units[trace.column]);
   ctx.beginPath(); ctx.arc(x(nearest[0]), y(value), 3.6, 0, Math.PI * 2);
   ctx.fillStyle = trace.color; ctx.fill();
  }
  tooltip.textContent = fmt(cursor) + (readings.length ? '\n' + readings.join('\n') : '');
  tooltip.style.left = Math.max(4, Math.min(owner.clientWidth - tooltip.offsetWidth - 7, canvas.offsetLeft + x(cursor) + 10)) + 'px';
  tooltip.style.top = canvas.offsetTop + 12 + 'px';
 };
 canvas.onpointermove = event => {
  canvas.cursorMs = Math.max(0, Math.min(end, end * (event.offsetX - left) / (right - left)));
  paint(canvas.cursorMs);
 };
 canvas.onpointerleave = canvas.onblur = () => { canvas.cursorMs = null; paint(null); };
 canvas.onkeydown = event => {
  if (!['ArrowLeft','ArrowRight','Escape'].includes(event.key)) return;
  event.preventDefault();
  canvas.cursorMs = event.key === 'Escape' ? null : Math.max(0, Math.min(end, (canvas.cursorMs ?? 0) + (event.key === 'ArrowRight' ? 1 : -1) * end / 20));
  paint(canvas.cursorMs);
 };
 paint(canvas.cursorMs == null ? null : Math.min(end, canvas.cursorMs));
}

function render(){
 const local=tab==='compare'?pair==='local':live();
 $('mode').textContent=t(tab==='protocol'?'guideBadge':tab==='files'?'local':local?'local':'demo');
 if(tab==='compare')return compare();
 if(tab!=='view')return;
 const ds=dataset(),end=ds.points.at(-1)?.[0]||0;
 if(live())pos=end;
 const points=ds.points.filter(p=>p[0]<=pos),last=points.at(-1)||[],ev=ds.events.filter(p=>p[0]<=pos),active=ds.status==='running';
 const state=({1:'ready',2:'adjust',3:'water',4:'water',5:'scale',34:'grinding',35:'pour',37:'boot',38:'boot',39:'calibrate'})[last[1]]||'boot';
 const finished=pos>=end&&ds.status==='done';
 $('screen').textContent=finished?t('done'):!['idle','running','done'].includes(ds.status)?t('failure'):!last.length?t(ds.status==='idle'?'idle':'boot'):t(state)+' · '+last[1];

 $('version').textContent='V'+(live()?images[key()]?.version:version(src));
 $('start').textContent=t(live()?(active?'stop':'run'):playing?'pause':'replay');
 $('start').disabled=busy||live()&&running()&&!active;
 $('scenario').disabled=running();$('reset').hidden=live();$('speed').hidden=live();
 $('time').textContent=fmt(pos)+(live()?'':' / '+fmt(end));$('seek').disabled=live();$('seek').max=end;$('seek').value=pos;
 const pour=ev.filter(row=>row[2]===40510).length;
 const head=isBrew()?'<div class="metric"><span>'+t('stage')+'</span><b dir="ltr">'+pour+' / 4</b></div><div class="metric"><span>'+t('progress')+'</span><b dir="ltr">'+Math.round((last[4]||0)*100/248)+' <small>%</small></b></div>':'';
 $('metrics').innerHTML=head+(isBrew()?[4,5,6,7]:[2,3,4,5,6,7]).map(n=>'<button class="metric '+(signal===n?'active':'')+'" data-signal="'+n+'" aria-pressed="'+(signal===n)+'"><span>'+t(names[n])+'</span><b dir="ltr">'+(last[n]??'—')+' <small>'+units[n]+'</small></b></button>').join('');
 $('single-chart').hidden=isBrew();
 $('brew-temperature').hidden=!isBrew();
 $('brew-charts').hidden=!isBrew();
 if(isBrew()){
  window.renderBrewCharts({
   points,events:ev,signal,duration:end,
   names:Object.fromEntries(['overview','temp','target','weight','volume','noData','time'].map(name=>[name,t(name)]))
  });
 }
 plot('chart',[[points,'#d2edaa']],signal,ev);$('legend').textContent=t(signal===6?'note':'axis');
 $('count').textContent='BLE · '+ev.length;
 $('packets').innerHTML='<table><thead><tr><th>'+t('time')+'</th><th>TX / RX</th><th>'+t('command')+'</th><th>'+t('status')+'</th><th>'+t('bytes')+'</th></tr></thead><tbody>'+ev.slice(-60).reverse().map(([ms,dir,id,st,p])=>'<tr><td dir="ltr">'+(ms/1000).toFixed(3)+' s</td><td>'+dir+'</td><td dir="ltr">'+id+' · '+(actionMap[id]||'')+'</td><td>'+(st?.toString(16).toUpperCase()||'—')+'</td><td dir="ltr">'+esc(p||'—')+'</td></tr>').join('')+'</tbody></table>';
}
function pairData(){return slots.map(k=>(pair==='local'?jobs:recordings)[k]||blank())}
function compare(){
 const ds=pairData(),local=pair==='local',can=slots.every(k=>images[k]?.version);
 $('both').hidden=!local;$('both').textContent=t(running()?'stop':'run');$('both').disabled=busy||!can&&!running();$('test').disabled=running();
 $('comparisonInfo').textContent=t(local&&!can?'need':'pairNote');
 if(local&&ds.some(d=>d.scenario!==test)){
 $('table').textContent=t('noData');plot('dual',[],overlay);$('keys').textContent='';$('download').disabled=true;return
 }
 $('download').disabled=false;
 const labels=slots.map(k=>local?localTag(k):k+' · '+version(k));$('keys').textContent='🟢 '+labels[0]+'      🔵 '+labels[1]+'    ·   '+units[overlay];
 function summary(d){
 const time=code=>d.events.find(e=>e[1]==='RX'&&e[2]===code)?.[0];
 const peak=k=>{const v=d.points.filter(p=>k!==2||(p[0]>=time(40506)&&p[0]<=time(40507))).map(p=>p[k]).filter(Number.isFinite);return v.length?Math.max(...v):null};
 return [(time(40507)-time(40506))/1000,peak(2),peak(3),peak(4),peak(6),d.points.at(-1)?.[5]];
 }
 const [a,b]=ds.map(summary),num=x=>Number.isFinite(x)?Number(x.toFixed(3)):'—';
 const row=(vals,tag='td')=>'<tr>'+vals.map(v=>'<'+tag+'>'+esc(v)+'</'+tag+'>').join('')+'</tr>';
 $('table').innerHTML='<table>'+row([t('measure'),...labels,t('delta')],'th')+row([t('status'),...ds.map(d=>dict[d.status]?t(d.status):t('failure')),'—'])+
 ['duration','maxRpm','ground','volume','peak','weight'].map((n,i)=>row([t(n)+' ('+['s','rpm','g','ml','°C','g'][i]+')',num(a[i]),num(b[i]),Number.isFinite(a[i])&&Number.isFinite(b[i])?num(b[i]-a[i]):'—'])).join('')+'</table>';
 plot('dual',[[ds[0].points,'#d2edaa'],[ds[1].points,'#a9bdff']],overlay)
}
function choose(k){src=k;playing=false;pos=0;signal=k.startsWith('brew')?6:2;menus();render()}
function save(data){
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));link.download='xbloom-studio-'+Date.now()+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000)
}
function launch(keys,kind){
 safe(async()=>{
 const stop=running();
 for(const k of keys){
 if(stop){await api('stop/'+k,'');jobs[k]=blank()}
 else{await api('start/'+k,kind);jobs[k]={...blank(),status:'running',scenario:kind}}
 }
 })
}
$('start').onclick=()=>{
 if(live()){signal=({scale:5,grind:2,water:4,brew:6,calibrate:2})[scenario];menus();launch([key()],scenario);return}
 if(pos>=dataset().points.at(-1)[0])pos=0;playing=!playing;previous=performance.now();render()
};
$('both').onclick=()=>launch(slots,test);
$('lang').onchange=e=>{lang=locales.indexOf(e.target.value);localStorage.setItem('lang',e.target.value);language()};
$('seek').oninput=e=>{playing=false;pos=Number(e.target.value);render()};
$('reset').onclick=()=>{playing=false;pos=0;render()};
$('source').onchange=e=>choose(e.target.value);
$('scenario').onchange=e=>scenario=e.target.value;
$('test').onchange=e=>test=e.target.value;
$('pairSource').onchange=e=>{pair=e.target.value;menus();render()};
$('metrics').onclick=event=>{
 const card=event.target.closest('[data-signal]');
 if(!card)return;
 signal=Number(card.dataset.signal);
 $('signal').value=signal;
 render();
};
$('signal').onchange=e=>{signal=+e.target.value;render()};
$('overlay').onchange=e=>{overlay=+e.target.value;render()};
$('export').onclick=()=>save({version:$('version').textContent,source:src,...dataset()});
$('download').onclick=()=>save({source:pair,labels:$('keys').textContent,tests:pairData()});
document.querySelectorAll('[data-tab]').forEach(e=>e.onclick=()=>show(e.dataset.tab));
window.onresize=render;
dict.guideBadge=['مرجع محلي','Local reference','本地参考'];
async function init(){
 const colors=['black','white'];
 if(replayOnly){
  $('share-recipe').hidden=true;
  document.querySelector('nav [data-tab="files"]').hidden=true;
 }
 if(colors.length){
  $('colors').hidden=false;
  for(const color of ['black','white']){
   const btn=document.createElement('button');btn.dataset.i=color;
   btn.onclick=()=>{
    $('machine').src=(replayOnly ? './photos/' : './')+color+'.png';
    $('machine').hidden=false;
    $('visual').querySelector('p').hidden=true;
    for(const el of $('colors').children)el.setAttribute('aria-pressed',el===btn);
   };btn.disabled=!colors.includes(color);$('colors').append(btn)
  }
  $('colors').querySelector('button:not(:disabled)').click()
 }
 recordings=await (await fetch('./data/trials.json')).json();
 if(recordings.brew530){
  src='brew530';
  pos=recordings.brew530.points.at(-1)[0];
 }
 language();
 setInterval(()=>{
 if(!playing||tab!=='view'||live()){previous=performance.now();return}
 const now=performance.now(),end=dataset().points.at(-1)[0];
 pos=Math.min(end,pos+(now-previous)*parseFloat($('speed').value));previous=now;
 if(pos>=end)playing=false;render()
 },150);
 if(replayOnly)return;
 let polling=false;
 setInterval(async()=>{
 if(polling||busy)return;polling=true;
 try{const state=await api('status');if(!busy&&running()){for(const k of slots)if(jobs[k]?.status==='running')jobs[k]={...state[k],scenario:jobs[k].scenario};render()}}
 catch{notify('offline')}finally{polling=false}
 },1000);
}
init().catch(()=>notify('offline'));
