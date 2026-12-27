const $=s=>document.getElementById(s),ico=n=>icons[n]||'',root=document.documentElement;
const model={ready:true,complete:(text,w,lang)=>rpc('suggest',{text,lang})},osMode=matchMedia('(prefers-color-scheme: dark)');
const pages={home:['Обзор','layout-dashboard'],fix:['Исправления','text-spellcheck'],hint:['Подсказки','bulb'],dict:['Словарь','book-2'],rgb:['Подсветка','keyboard'],prefs:['Настройки','settings']};
const modes={light:['Светлая','sun'],dark:['Тёмная','moon'],system:['Как в системе','device-desktop']};
const options={
 autofix:['Исправление опечаток','Исправлять ошибки при нажатии пробела','text-spellcheck'],
 layout:['Смена раскладки','Исправлять слова, набранные в другой раскладке','language'],
 hints:['Подсказки по Tab','Предлагать продолжение слова или фразы','arrow-bar-to-right'],
 multiWord:['Пропущенные пробелы','Разделять слова, набранные слитно','space'],
 grammar:['Грамматика','Учитывать соседние слова при исправлении','letter-case'],
 eyo:['Буква «ё»','Различать «все» и «всё» по контексту','book-2'],
 typograph:['Типограф («» и —)','В русской раскладке заменять "" на «» и -- на длинное тире —','typography'],
 guard:['Защита при отправке','Предупреждать при вводе пароля или PIN и нажатии Enter','shield-check'],
 rgb:['Подсветка букв','Выделять самые вероятные продолжения слова','bulb'],
};
const defaults={compact:false,motion:true,opacity:80,remember:false,theme:'light',autofix:true,layout:true,multiWord:true,hints:true,eyo:true,grammar:true,typograph:true,guard:true,delay:350,words:[],rgb:true,count:3};
let state={...defaults,words:[]},canSave=true;
Object.assign(options,extraOpts,desktopOpts);
let page='home',active=true,undo=null,exampleIndex=0,custom=false,showHint=0,fixes=0,completion='',lastResult=null;
const field=$('entry'),samples=['Увидимся заврта','Ghbdtn','Какдела','Я согалсен','Это прекарсно','Большое спаисбо'];
field.value=samples[0];
function mode(){
 const m=state.theme;
 window.ipc.postMessage(JSON.stringify({op:'theme',value:m}));
 root.dataset.theme=m==='system'?(osMode.matches?'dark':'light'):m;
 document.querySelectorAll('[data-mode]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.mode===m));
 if($('lookNote'))$('lookNote').textContent=state.theme==='system'?'Оформление меняется вместе с темой устройства. Сейчас выбрана '+modes[root.dataset.theme][0].toLowerCase()+' тема.':canSave?'Выбор сохранится при следующем запуске.':'Сейчас выбор действует до закрытия страницы.';
 refreshArt();
}
osMode.addEventListener('change',mode);
const nav=(p,[nm,icon])=>'<button class="navItem" aria-label="'+nm+'" title="'+nm+'" data-page="'+p+'">'+ico(icon)+'<span class="label">'+nm+'</span></button>';
Object.entries(pages).forEach(([p,info])=>$(p==='prefs'?'prefs':'nav').insertAdjacentHTML('beforeend',nav(p,info)));
$('mode').innerHTML=Object.entries(modes).map(([m,[nm,icon]])=>'<button data-mode="'+m+'" aria-label="'+nm+'" title="'+nm+'">'+ico(icon)+'</button>').join('');
mode();
$('privacy').innerHTML=ico('shield-check')+'Текст остаётся на устройстве';$('privacy').setAttribute('aria-label','Текст остаётся на устройстве');$('privacy').onclick=()=>$('dialog').showModal();
$('dismiss').innerHTML=ico('x');$('all').innerHTML='Типы исправлений '+ico('chevron-right');
$('example').innerHTML=ico('arrows-shuffle')+'Другой пример';$('clear').innerHTML=ico('x');$('space').innerHTML='Пробел '+ico('space');$('space').setAttribute('aria-label','Нажать пробел');
function row(k){let [label,copy,ic]=options[k];return '<div class="option">'+ico(ic)+'<div class="descr"><h3>'+label+'</h3><p>'+copy+'</p></div><button role="switch" class="switch" data-opt="'+k+'" aria-label="'+label+'" aria-checked="'+state[k]+'"></button></div>'}
function select(label,id,values,val){return '<div class="option"><label class="descr" for="'+id+'"><h3>'+label+'</h3></label><select id="'+id+'">'+values.map(([k,n])=>'<option value="'+k+'" '+(String(val)===String(k)?'selected':'')+'>'+n+'</option>').join('')+'</select></div>'}
function optionsSync(){
 document.querySelectorAll('[data-opt]').forEach(x=>x.setAttribute('aria-checked',String(state[x.dataset.opt])));
}
function pauseState(){$('pauseNote').hidden=active||page==='home'||page==='prefs'}
$('resume').onclick=()=>{active=state.enabled=true;save();status();refreshDetail();if(page==='hint')endFocus($('typeDemo'))};
function status(){
 pauseState();
 $('status').textContent=active?'TOLK включён':'Пауза';
 $('subtitle').textContent=active?(state.autofix?'Исправляет текст при наборе':'Исправление опечаток выключено'):'Текст остаётся без изменений';
 $('home').classList.toggle('paused',!active);
 $('power').innerHTML=active?ico('player-pause-filled')+'Приостановить':ico('player-play-filled')+'Включить';
 $('space').disabled=!active||!model.ready;
}
$('power').onclick=()=>{active=state.enabled=!active;save();undo=null;status();preview()};
function switchTo(p){
 page=p;
 if(requestedPage()!==p){try{history.pushState(null,'','#'+p)}catch{location.hash=p}}
 document.querySelectorAll('[data-page]').forEach(x=>x.dataset.page===p?x.setAttribute('aria-current','page'):x.removeAttribute('aria-current'));
 $('pageTitle').textContent=pages[p][0];$('home').hidden=p!=='home';$('detail').hidden=p==='home';
 document.title='TOLK · '+pages[p][0];
 pauseState();renderPage();decorate();refreshArt();window.scrollTo(0,0);
 if(p==='hint'&&matchMedia('(pointer:fine)').matches)endFocus($('typeDemo'));
 if(p==='fix')fitText($('before'));
 document.querySelectorAll('main>section:not([hidden])').forEach(el=>{
  if(state.motion&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
   el.animate([{opacity:.78,transform:'translateY(3px)'},{opacity:1,transform:'none'}],{duration:165,easing:'ease-out'})
 });
}
function renderPage(){
 clearTimeout(waitTab);clearTimeout(showHint);
 $('detail').dataset.section=page;
 if(page==='home'){
  $('detail').innerHTML='';$('quick').innerHTML=['autofix','layout','hints'].map(row).join('');status();preview();
 }else ({fix:fixPage,hint:hintPage,dict:dictionary,rgb:keyboardPage,prefs:settingsPage}[page])()
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b){
  if(e.target.closest('.option .descr')&&!String(getSelection()).trim())e.target.closest('.option').querySelector('.switch')?.click();
  return
 }
 if(b.dataset.mode){state.theme=b.dataset.mode;save();mode()}
 if(b.dataset.page)switchTo(b.dataset.page);
 if(b.dataset.opt){let k=b.dataset.opt;state[k]=!state[k];save();optionsSync();if(page==='home')undo=null;if(page==='home'){status();preview()}refreshDetail(k)}
 
});
$('all').onclick=()=>switchTo('fix');
function focusEnd(){field.focus();field.setSelectionRange(field.value.length,field.value.length);syncScroll()}
function syncScroll(){$('tint').scrollLeft=field.scrollLeft}
field.onscroll=syncScroll;
function lineHint(text,ok=false){$('hint').className='feedback'+(ok?' success':'');$('hint').textContent=text}
function action(text,fn){const b=document.createElement('button');b.textContent=text;b.onclick=fn;$('hint').append(b)}
let previewSeq=0;
async function preview(){
 const seq=++previewSeq;
 $('home').classList.remove('corrected');
 clearTimeout(showHint);completion='';const s=field.value;
 $('clear').disabled=!s;
 $('tint').textContent=s;syncScroll();
 const r=s?await inspectPhrase(s):{source:s,text:s,edits:[]};if(seq!==previewSeq||s!==field.value||page!=='home')return;
 lastResult=r;
 paintWords($('tint'),r);syncScroll();
 if(!model.ready)return lineHint('Загружаем локальную модель…');
 if(!active)return lineHint('Проверка приостановлена.');
 if(undo?.result===s){
  paintWords($('tint'),undo.r,true);$('tint').append(' ');syncScroll();$('home').classList.add('corrected');
  lineHint(amount(undo.r.edits.length)+' на пробеле.',true);action('Отменить',revert);return
 }
 if(r.edits.length)return lineHint('Нажмите пробел, чтобы исправить '+(r.edits[0].layout?'раскладку.':'текст.'));
 if(!s)return lineHint('Введите свой текст или выберите другой пример.');
 lineHint('Проверка срабатывает на пробеле. Backspace отменяет правку.');
 if(state.hints&&s.trim())showHint=setTimeout(async()=>{
  const w=s.match(/[a-zа-яё]+$/i)?.[0]||'';
  const a=await model.complete(s,w,/[а-яё]/i.test(s)?'ru':'en');
  if(seq!==previewSeq||!a.suggestion||field.value!==s||page!=='home'||field.selectionEnd!==s.length)return;
  completion=a.suggestion;lineHint('Подсказка');action(completion+'  ·  Tab',accept)
 },state.delay)
}
function accept(){if(!completion)return;field.value+=completion;undo=null;custom=true;focusEnd();preview()}
function revert(){
 if(!undo)return;
 const {raw,r}=undo;field.value=raw;
 undo=null;custom=true;focusEnd();preview().then(()=>{if(field.value===raw){clearTimeout(showHint);lineHint('Исправление отменено.')}})
}
async function apply(){
 const s=field.value;
 if(!active||!model.ready)return;
 field.value=s+' ';undo=null;focusEnd();$('tint').textContent=field.value;syncScroll();
 const seq=++previewSeq;
 const r=await inspectPhrase(s);
 if(!active||page!=='home'||!field.value.startsWith(s+' '))return;
 if(seq!==previewSeq){
  if(r.edits.length&&field.selectionStart===field.value.length){
    field.value=r.text+field.value.slice(s.length);focusEnd();preview()
  }
  return
 }
 if(!r.edits.length){
  if(!s.trim()){focusEnd();return}
  undo=null;field.value=s.trimEnd()+' ';focusEnd();preview();lineHint('Правок нет. Продолжайте печатать.');return
 }
 field.value=r.text+' ';undo={raw:s,result:field.value,r};custom=true;focusEnd();preview()
}
function nextSample(){exampleIndex=(exampleIndex+1)%samples.length;field.value=samples[exampleIndex];custom=false;undo=null;focusEnd();preview()}
$('example').onclick=nextSample;
$('clear').onclick=()=>{
 const raw=field.value,prior=undo;
 undo=null;field.value='';custom=true;focusEnd();preview();
 lineHint('Поле очищено.');action('Вернуть текст',()=>{field.value=raw;undo=prior;focusEnd();preview()})
};
$('space').onclick=apply;
field.addEventListener('input',e=>{
 custom=true;undo=null;
 if(e.data===' '&&field.selectionEnd===field.value.length&&active&&model.ready){field.value=field.value.slice(0,-1);apply();return}
 preview()
});
field.addEventListener('keydown',async e=>{
 if(e.isComposing)return;
 if(e.key==='Escape'){completion='';clearTimeout(showHint);lineHint('Продолжайте печатать.');return}
 if(e.key==='Backspace'&&undo?.result===field.value&&field.selectionStart===field.selectionEnd&&field.selectionEnd===field.value.length){e.preventDefault();revert();return}
 if(e.key==='Tab'&&!e.shiftKey&&completion&&field.selectionEnd===field.value.length){e.preventDefault();accept();return}
 if(e.key==='Enter'&&active&&model.ready){e.preventDefault();const original=field.value;if(state.guard&&await rpc('guard',{text:original})){lineHint('Похоже на секрет. В этом окне текст никуда не отправляется.');return}if(original===field.value)apply()}
 if(e.key===' '&&active&&model.ready&&field.selectionStart===field.selectionEnd&&field.selectionEnd===field.value.length){e.preventDefault();apply()}
});
document.addEventListener('keydown',e=>{if(page==='hint'&&e.key==='Tab'&&!e.shiftKey&&e.target.matches('[data-page=hint]')&&$('offer').textContent){e.preventDefault();$('useTab').click();return}
 if(page==='home'&&!$('dialog').open&&e.key===' '&&e.target===document.body&&active&&model.ready){e.preventDefault();apply()}});
function requestedPage(){const q=location.hash.slice(1);return Object.hasOwn(pages,q)?q:'home'}
window.addEventListener('hashchange',()=>{if(page!==requestedPage())switchTo(requestedPage())});
startDesktop();
