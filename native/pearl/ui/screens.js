const extraOpts={
 remember:['Запоминать отмены','Добавлять слово в словарь после повторной отмены в приложениях','history'],
 compact:['Компактный вид','Меньше расстояния между строками настроек','adjustments-horizontal'],
 motion:['Плавные переходы','Анимация экранов, кнопок и клавиш','switch-horizontal']
};
let waitTab,changing=0,testPhrase=0,hintDraft='Доброе ',rgbDraft='Приве',boardLang=1,fixDraft=null;
const pairs=['Првиет, как дела?','Я приду заврта.','Ghbdtn!','Какдела?','"Првиет" -- сказал он.','Надо одеть куртку.','Теперь все хорошо.'],phrases=['Доброе ','С днём ','На самом ','спаси'];
const night=()=>Number(root.dataset.theme==='dark');
const same=(a,b)=>a.toLowerCase()===b.toLowerCase();
function refreshArt(){
 root.classList.toggle('tight',!!state.compact);
 root.classList.toggle('still',!state.motion);
 document.querySelectorAll('[data-object]').forEach(x=>x.src=photo[x.dataset.object+night()]);
 if($('board'))paintBoard();
}
function refreshDetail(k){
 if(page==='fix')showPair();
 if(page==='hint')suggest(true);
 if(page==='rgb')paintBoard();
 if(page==='prefs')refreshArt();
}
const art=k=>`<img class="object" data-object="${k}" alt="">`;
const cycle=()=>`<button class="link" id="cycle">${ico('arrows-shuffle')}Другой пример</button>`;
const heading=(label,action='')=>`<div class="lineTitle"><h2>${label}</h2>${action}</div>`;
const btn=(id,icon,label,cl='clear')=>`<button id="${id}" type="button" class="${cl}" aria-label="${label}" title="${label}">${ico(icon)}</button>`;
const inner=html=>$('detail').innerHTML=html;
const notePause=()=>!active?'Проверка на паузе':!model.ready?'Загрузка модели…':'';
function slider(id,label,min,max,step,suffix){
 return `<div class="option slide"><label for="${id}">${label}</label><input id="${id}" type="range" min="${min}" max="${max}" step="${step}" value="${state[id]}"><output for="${id}" id="v${id}">${state[id]}${suffix}</output></div>`
}
function hintPage(){
 inner(`<div class="study sugg"><button id="tabKey" aria-label="Принять подсказку" title="Принять подсказку">${art('tab')}</button>
 <div class="copy"><label for="typeDemo">Начните фразу ${ico('pencil')}</label>
 <div class="demoInput"><input class="feature" id="typeDemo" spellcheck="false" autocomplete="off" maxlength="48" placeholder="Начните фразу"><div class="ghost" aria-hidden="true"><span id="prefix"></span><span id="offer"></span></div></div>
 <div class="studyFoot">${cycle()}<button id="useTab" class="link">${ico('arrow-bar-to-right')} Принять</button></div></div></div>
 <p class="meta message" aria-live="polite" id="offerInfo"></p>
 ${heading('Поведение')}${row('hints')}<div class="sliders">
 ${slider('delay','Задержка подсказки',150,900,25,' мс')}
 ${slider('opacity','Непрозрачность окна',65,100,5,'%')}
 </div>${heading('Горячие клавиши')}
 <div class="keyGuide"><div class="minirow"><kbd>Tab</kbd> Принять продолжение</div><div class="minirow"><kbd>Esc</kbd> Скрыть подсказку</div></div>${heading("Модель и окно подсказок")}${row("pro")}${row("hud")}${rangeRow("ttl","Время показа",1500,8000,500," мс")}${hudPlacement()}`);
 const t=$('typeDemo');t.value=hintDraft;
 t.oninput=()=>{hintDraft=t.value;suggest(false)};
 let end=true;
 t.addEventListener('selectionchange',()=>{
  const next=t.selectionStart===t.value.length&&t.selectionEnd===t.value.length;
  if(end!==next&&t.isConnected&&document.activeElement===t){end=next;suggest(false)}
 });
 t.onscroll=()=>{$('prefix').parentElement.style.transform='translateX(-'+t.scrollLeft+'px)'};
 $('cycle').onclick=()=>{testPhrase=(testPhrase+1)%phrases.length;t.value=hintDraft=phrases[testPhrase];endFocus(t);suggest(true)};
 $('tabKey').onclick=$('useTab').onclick=use;
 t.onkeydown=e=>{
  if(e.isComposing)return;
  if(e.key==='Escape'&&($('offer').textContent||waitTab)){hideSuggestion();$('offerInfo').textContent='Подсказка скрыта.'}
  if(e.key==='Tab'&&!e.shiftKey&&$('offer').textContent){e.preventDefault();use()}
 };
 function use(){
  const s=$('offer').textContent;if(!s)return;
  if(state.motion&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
   $('tabKey').querySelector('img').animate([{transform:'translateY(0)'},{transform:'translateY(5px) scale(.978)',offset:.3},{transform:'translateY(0)'}],{duration:218,easing:'ease-out'});
  t.value+=s;hintDraft=t.value;hideSuggestion();endFocus(t);$('prefix').textContent=t.value;
  $('offerInfo').textContent='Подсказка принята. Продолжайте печатать.'
 }
 for(const id of ['delay','opacity']){
  const range=$(id);const meter=()=>{range.style.setProperty('--pos',(range.value-range.min)/(range.max-range.min)*100+'%');range.setAttribute('aria-valuetext', $('v'+id).textContent)};meter();range.oninput=()=>{
   state[id]=+range.value;save();$('v'+id).textContent=range.value+(id==='delay'?' мс':'%');
   meter();if(id==='delay')suggest(false);else $('offer').style.opacity=state.opacity/100
  }
 }
 suggest(true)
}
let offerSeq=0;
function hideSuggestion(){offerSeq++;
 clearTimeout(waitTab);waitTab=0;$('offer').textContent='';$('tabKey').disabled=$('useTab').disabled=true;
}
function suggest(now){
 hideSuggestion();const stamp=offerSeq;
 const t=$('typeDemo'),s=t.value;
 $('prefix').textContent=s;
 t.parentNode.classList.toggle('lengthy',s.length>15);
 $('opacity').disabled=$('delay').disabled=!state.hints;
 $('offerInfo').textContent=notePause()||(!state.hints?'Подсказки выключены.':'');
 if(!s||!state.hints||!active||!model.ready)return;
 if(t.selectionEnd!==s.length||t.selectionStart!==s.length)return;
 async function complete(){
  if(page!=='hint'||t!==$('typeDemo'))return;waitTab=0;
  const w=s.match(/[а-яёa-z]+$/i)?.[0]||'';
  const o=(await model.complete(s,w,/[а-яё]/i.test(s)?'ru':'en')).suggestion||'';
  if(page!=='hint'||t!==$('typeDemo')||s!==t.value||stamp!==offerSeq)return;
  $('offer').textContent=o;$('offer').style.opacity=state.opacity/100;
  $('useTab').disabled=$('tabKey').disabled=!o;
  $('offerInfo').textContent=o?'Нажмите Tab, чтобы добавить «'+o.trim()+'».':'Пока нет подсказки. Введите ещё пару букв.'
 }
 if(now)complete();else waitTab=setTimeout(complete,state.delay);
}
function dictionary(){
 inner(`<div class="study lex">${art('dict')}<div class="copy"><h2>Новое слово</h2>
 <p>Имена, названия и сленг из этого списка TOLK оставит без изменений.</p>
 <form id="new"><input id="word" maxlength="42" aria-label="Слово" autocomplete="off" spellcheck="false" placeholder="Например, Спасибки"><button class="key hot">${ico('plus')}Добавить</button></form></div></div>
 <div id="note" role="status" class="meta message"></div>
 ${heading('Исключения <span class="amount" id="num"></span>',`<div class="search">${ico('search')}<input type="search" id="filter" autocomplete="off" placeholder="Поиск" aria-label="Поиск по словам"></div>`)}
 <div id="dictList"></div>
 ${heading('Автоматическое добавление')}${row('remember')}${row('memory')}${cmdRow('Очистить личную память','Словарь исключений сохранится','memoryClear','Очистить')}`);
 $('new').onsubmit=e=>{e.preventDefault();addWord($('word').value.trim())};
 $('filter').oninput=wordlist;
 $('word').oninput=()=>{if($('word').hasAttribute('aria-invalid')){$('word').removeAttribute('aria-invalid');$('note').textContent=''}};
 wordlist()
}
async function addWord(w){
 const invalid=msg=>{$('word').setAttribute('aria-invalid','true');$('note').textContent=msg;$('word').focus();$('word').select()};
 if(!w)return invalid('Введите слово, которое TOLK будет пропускать.');
 if(!/^[a-zа-яё]+(-[a-zа-яё]+)*$/i.test(w))return invalid('Введите одно слово из букв. Можно использовать дефис.')
 if(state.words.some(x=>same(x,w)))return invalid('Это слово уже есть в словаре.')
 await editWord(w,true);if(page!=='dict')return;$('word').removeAttribute('aria-invalid');$('word').value='';$('filter').value='';$('note').textContent='«'+w+'» добавлено. TOLK оставит это слово без изменений.';wordlist();$('word').focus()
}
function wordlist(){
 const list=$('dictList'),q=$('filter').value.trim().toLowerCase();
 list.replaceChildren();$('num').textContent=state.words.length;
 const words=state.words.filter(w=>w.toLowerCase().includes(q));
 $('num').textContent=q?words.length+' из '+state.words.length:state.words.length;
 if(!state.words.length&&!q){
  list.innerHTML=`<div class="empty"><h3>Словарь пока пуст</h3><p>Добавьте своё слово или выберите пример</p><div id="seeds"></div></div>`;
  for(const w of ['Спасибки','Привееет','Созвон']){
   const b=document.createElement('button');b.className='key';b.innerHTML=ico('plus')+w;b.onclick=()=>addWord(w);$('seeds').append(b)
  }return
 }
 if(!words.length){list.innerHTML='<div class="empty"><h3>Совпадений нет</h3><button class="link" id="clearSearch">Очистить поиск</button></div>';$('clearSearch').onclick=()=>{$('filter').value='';wordlist();$('filter').focus()};return}
 for(const s of words){
  const line=document.createElement('div'),word=document.createElement('span'),del=document.createElement('button'),test=document.createElement('button');
  line.className='option';word.textContent=s;test.className='link';test.textContent='Проверить';test.setAttribute('aria-label','Проверить слово '+s);
  test.onclick=async()=>{
   const f=(await inspectPhrase(s,true)).edits[0];if(!line.isConnected)return;
   $('note').textContent=notePause()||(f?'Без словаря «'+s+'» → «'+f.word+'». Со словарём «'+s+'».':'«'+s+'» остаётся без изменений. Слово есть в исключениях.')
  };
  del.className='clear';del.setAttribute('aria-label','Удалить '+s);del.title='Удалить из словаря';del.innerHTML=ico('trash');
  del.onclick=async()=>{
   await editWord(s,false);if(page!=='dict')return;wordlist();
   $('note').textContent='«'+s+'» удалено. ';const undoBtn=document.createElement('button');undoBtn.textContent='Отменить';
   undoBtn.onclick=async()=>{await editWord(s,true);if(page!=='dict')return;wordlist();$('note').textContent='Слово восстановлено.'};
   $('note').append(undoBtn);undoBtn.focus()
  };
  line.append(word,test,del);list.append(line)
 }
}

function choices(id,labels){
 return `<div class="seg" id="${id}">${labels.map(([value,txt])=>`<button data-val="${value}" aria-pressed="${value===state[id]}">${txt}</button>`).join('')}</div>`
}
const imgCache=new Map(),drafts=['hell','Приве'];
function boardImage(id){
 if(!imgCache.has(id)){const img=new Image();img.src=photo[id];imgCache.set(id,img)}
 return imgCache.get(id)
}
let drawId=0;
function keyboardPage(){
 inner(`<div class="typing"><label for="rgbInput">Пробный набор</label>
 <div class="typeStrip"><input id="rgbInput" aria-label="Введите начало слова" spellcheck="false" maxlength="70" autocomplete="off" placeholder="Начните печатать">${btn('erase','x','Очистить')}<div class="seg" id="alphabet"><button data-lang="1">RU</button><button data-lang="0">EN</button></div></div></div>
 <div class="instrument"><div class="boardWrap"><canvas width="1856" height="654" id="board" aria-label="Клавиатура с прогнозом. Набирайте текст в поле выше или нажимайте буквы здесь."></canvas><i id="press" hidden aria-hidden="true"></i></div>
 <div class="reading"><span>Следующие клавиши</span><div id="pred" role="status"></div></div></div>
 ${heading('Параметры подсветки')}
 ${row('rgb')}<div class="option"><div class="descr"><h3>Количество клавиш</h3><p>До трёх вариантов по вероятности</p></div>${choices('count',[[1,'1'],[2,'2'],[3,'3']])}</div>
 <p class="meta footnote">${ico('info-circle')} Это предпросмотр. На совместимой клавиатуре Tolk подсвечивает буквы при наборе в приложениях.</p>
 ${cmdRow('Клавиатура','AJAZZ AK980 или OpenRGB','reconnect','Подключить','device')}
 ${cmdRow('Проверить подсветку','Показать три буквы на физической клавиатуре','rgbDemo','Проверить')}`);
 const t=$('rgbInput'),board=$('board');t.value=rgbDraft;t.setSelectionRange(t.value.length,t.value.length);
 t.oninput=()=>{rgbDraft=t.value;const last=rgbDraft.match(/[а-яёa-z](?=[^а-яёa-z]*$)/i)?.[0];if(last)boardLang=Number(!/[a-z]/i.test(last));drafts[boardLang]=rgbDraft;paintBoard()};
 const move=()=>{if(t.isConnected&&board.caret!==t.selectionStart)paintBoard()};
 t.addEventListener('selectionchange',move);
 t.onkeyup=move;t.onclick=move;
 function press(k){
  if(!state.motion||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const hit=spots.find(a=>a[boardLang]===k);
  if(!hit)return;
  const [,,x,y,w,h]=hit,p=$('press');
  p.hidden=false;Object.assign(p.style,{left:(x+6)/18.56+'%',top:(y+14)/6.54+'%',width:(w-12)/18.56+'%',height:(h-11)/6.54+'%'});
  p.getAnimations().forEach(a=>a.cancel());
  p.animate([{opacity:1,transform:'scale(.96)'},{opacity:0,transform:'scale(1)'}],{duration:170,easing:'ease-out'});
 }
 t.onkeydown=e=>{if(!e.ctrlKey&&!e.metaKey&&!e.altKey)press(({Backspace:'BACK',Delete:'DEL',' ':'SPACE',ArrowLeft:'LT',ArrowRight:'RT'})[e.key]||e.key.toUpperCase())};
 $('erase').onclick=()=>{t.value='';t.oninput();t.focus()};
 $('count').onclick=e=>{let b=e.target.closest('button');if(b){state.count=+b.dataset.val;save();paintBoard()}};
 $('alphabet').onclick=e=>{let b=e.target.closest('button');if(b){boardLang=+b.dataset.lang;t.value=drafts[boardLang];t.oninput();t.focus()}};
 function hitAt(e){
  const r=board.getBoundingClientRect(),u=(e.clientX-r.left)*1856/r.width,v=(e.clientY-r.top)*654/r.height;
  const hit=spots.find(([a,b,x,y,w,h])=>u>=x&&u<=x+w&&v>=y+8&&v<=y+h+8);
  return hit?.[+board.dataset.ru]
 }
 const canType=k=>k&&(k.length===1||['BACK','DEL','LT','RT','UP','DN','END','SPACE','ENTER'].includes(k));
 board.onpointermove=e=>{board.style.cursor=canType(hitAt(e))?'pointer':'default'};
 board.onclick=e=>{const k=hitAt(e);if(canType(k))board.typeKey(k)};
 board.typeKey=k=>{let a=t.selectionStart,z=t.selectionEnd;press(k);
  if(k==='BACK'){t.setRangeText('',a===z?Math.max(0,a-1):a,z,'end')}
  else if(k==='DEL'){t.setRangeText('',a,a===z?Math.min(t.value.length,z+1):z,'end')}
  else if(k==='LT'||k==='RT'){let p=Math.max(0,a+(k==='LT'?-1:1));t.setSelectionRange(p,p)}
  else if(k==='UP'){t.setSelectionRange(0,0)}
  else if(['ENTER','END','DN'].includes(k)){endFocus(t);paintBoard();return}
  else if((k.length===1||k==='SPACE')&&t.value.length-z+a<70)t.setRangeText(k==='SPACE'?' ':a>0?k.toLowerCase():k,a,z,'end');
  else return;
  t.oninput();t.focus({preventScroll:true})
 };
 paintBoard()
}
async function paintBoard(){
 if(!$('board'))return;
 const t=$('rgbInput'),s=t.value.slice(0,t.selectionStart),w=s.match(/[а-яёa-z]+$/i)?.[0]||'',ru=boardLang,board=$('board');
 $('erase').disabled=!t.value;const ticket=++drawId;
 board.dataset.ru=ru;board.caret=t.selectionStart;
 for(const b of $('alphabet').children)b.setAttribute('aria-pressed',+b.dataset.lang===ru);
 for(const b of $('count').children){b.setAttribute('aria-pressed',+b.dataset.val===state.count);b.disabled=!state.rgb}
 const guesses=active&&state.rgb&&model.ready&&s?(await model.complete(s,w,ru?'ru':'en')).next.filter(([c,pc])=>pc>0&&spots.some(a=>a[ru]===c.toUpperCase()||c===' ')).slice(0,state.count):[];
 if(ticket!==drawId||!board.isConnected)return;
 const pred=$('pred');pred.replaceChildren();
 if(!guesses.length)pred.textContent=notePause()||(!state.rgb?'Подсветка выключена':s?'Введите ещё пару букв':'Начните печатать');
 const base='keys'+night()+ru,main=boardImage(base+'0'),lit=boardImage(base+'1');
 await Promise.all([main.decode(),lit.decode()]);
 if(ticket!==drawId||!board.isConnected)return;
 const ctx=board.getContext('2d');ctx.drawImage(main,0,0);
 guesses.forEach(([ch,pc],j)=>{
  const name=ch===' '?'SPACE':ch.toUpperCase();
  const [, ,x,y,w,h]=spots.find(a=>a[ru]===name);
  const top=y+9;ctx.globalAlpha=[1,.88,.81][j];ctx.drawImage(lit,x,top,w,h,x,top,w,h);ctx.globalAlpha=1;
  const a=document.createElement('button');a.className='prediction';a.title='Ввести '+(ch===' '?'пробел':name);a.onclick=()=>board.typeKey(name);
  const cap=document.createElement('b');cap.textContent=ch===' '?'Пробел':name;a.append(cap,' '+pc+'%');pred.append(a)
 });
}
function settingsPage(){
 inner(`<h2>Оформление</h2><div class="looks" role="group" aria-label="Выбор темы">
 ${Object.entries(modes).map(([m,[nm,icon]])=>`<button class="look" aria-pressed="${state.theme===m}" data-mode="${m}"><div class="thumb">${m!=='dark'?'<img src="'+photo.sun+'" alt="">':''}${m!=='light'?'<img src="'+photo.moon+'" alt="">':''}</div><span>${ico(icon)}${nm}<i>${ico('check')}</i></span></button>`).join('')}
 </div><p class="meta" id="lookNote"></p>
 ${heading('Интерфейс')}${row('compact')}${row('motion')}
 ${heading('Данные на устройстве')}
 <div class="option">${ico('book-2')}<div class="descr"><h3>Личный словарь</h3><p>${state.words.length?'Сохранено слов: '+state.words.length:'Пока нет исключений'}</p></div><button class="link" data-page="dict">Открыть ${ico('chevron-right')}</button></div>
 <div class="option">${ico('restore')}<div class="descr"><h3>Сбросить оформление</h3><p>Вернуть исходную тему, отступы и анимацию</p></div><button class="key" id="reset">Сбросить</button></div>
 <div id="resetMsg" role="status" class="message meta"></div>
 <p class="meta footnote">${ico('info-circle')} Изменения сохраняются в профиле Windows.</p>${systemSection()}`);
 $('reset').onclick=()=>{
  const prior={theme:state.theme,compact:state.compact,motion:state.motion};Object.assign(state,{theme:'light',compact:false,motion:true});optionsSync();save();mode();
  $('resetMsg').textContent='Настройки сброшены. ';
  const b=document.createElement('button');b.textContent='Отменить';b.onclick=()=>{Object.assign(state,prior);optionsSync();mode();save();$('resetMsg').textContent='Прежние настройки восстановлены.'};$('resetMsg').append(b)
 };
 mode()
}
