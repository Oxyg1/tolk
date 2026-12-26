const desktopOpts={
 memory:['Личная память','Учитывать слова и сочетания, которые вы часто используете','history'],
 appGuard:['Автопауза','Пропускать поля паролей, терминалы и редакторы кода','lock'],
 tone:['Фильтр грубости','Задерживать отправку резких сообщений','shield-check'],
 ru:['Русский','Исправления и подсказки на русском','language'],
 en:['English','Исправления и подсказки на английском','language'],
 hud:['Всплывающее окно','Показывать продолжение текста поверх приложений','eye'],
 pro:['Модель Pro','Расширенная модель для русского языка','sparkles'],
 autostart:['Запускать с Windows','Открывать Tolk в трее при входе в систему','device-desktop'],
 updates:['Проверять обновления','Периодически обращаться к GitHub','refresh'],
 log:['Отладочный журнал','Сохранять события на диске. Они могут содержать введённый текст.','file-text']
};
let seq=0,live,baseline={},writes=0,revision=0,toastTimer,reading=false,pollTimer=0;
const pending=new Map();
function rpc(op,payload={}){
 const id=++seq;
 return new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{pending.delete(id);reject(Error('Tolk не ответил вовремя'))},12000);
  pending.set(id,{resolve,reject,timer});
  window.ipc.postMessage(JSON.stringify({id,op,...payload}))
 })
}
window.receive=({id,result,error})=>{
 const r=pending.get(id);if(!r)return;
 pending.delete(id);clearTimeout(r.timer);
 error?r.reject(Error(error)):r.resolve(result)
};
function notice(text){clearTimeout(toastTimer);$('toast').hidden=false;$('toast').textContent=text;toastTimer=setTimeout(()=>$('toast').hidden=true,3600)}
window.addEventListener('unhandledrejection',e=>notice(e.reason?.message||'Действие недоступно'));
async function change(op,payload){
 revision++;writes++;
 try{return await rpc(op,payload)}finally{writes--;revision++}
}
function save(){
 for(const key of Object.keys(baseline)){
  if(key==='words'||baseline[key]===state[key])continue;
  const value=state[key];baseline[key]=value;
  change('set',{key,value}).catch(e=>{notice(e.message);sync()})
 }
}
async function editWord(word,add){
 const words=await change('word',{word,add});
 state.words=words;baseline.words=words
}
function cmdRow(title,sub,cmd,label,id=''){
 return `<div class="option"><div class="descr"><h3>${title}</h3><p id="${id||'sub-'+cmd}">${sub}</p></div><button class="key" data-cmd="${cmd}">${label}</button></div>`
}
function rangeRow(id,label,min,max,step,suffix){
 return `<div class="option slide"><label for="${id}">${label}</label><input id="${id}" type="range" min="${min}" max="${max}" step="${step}" value="${state[id]}" data-pref="${id}" data-suffix="${suffix}"><output id="v${id}">${state[id]}${suffix}</output></div>`
}
function hudPlacement(){
 return `<div class="option"><label for="position">Положение окна</label><select id="position" data-pref="position"><option value="caret">У курсора</option><option value="top_center">Сверху</option><option value="bottom_right">Справа внизу</option></select></div>`+
 cmdRow('Проверить окно','Показать пример поверх Tolk','hud','Показать')
}
function systemSection(){
 return heading('Windows')+row('autostart')+row('updates')+row('log')+
 cmdRow('Папка Tolk','Словарь, настройки и карточки статистики','folder','Открыть')+
 cmdRow('Tolk '+live.update.version,'Проверка по запросу через GitHub','updates','Проверить','updateInfo')+
 cmdRow('Выйти из Tolk','Остановить исправления и закрыть приложение','quit','Выйти')
}
function syncProUI(){
 const pi=live?.proInstall||{state:'idle',progress:0,message:''};
 const busy=['downloading','verifying','loading'].includes(pi.state);
 const btnTxt=busy?(pi.state==='downloading'?(pi.progress?pi.progress+'%':'Загрузка…'):pi.state==='verifying'?'Проверка…':'Подключение…'):pi.state==='error'?'Повторить':'Установить Pro';
 const subTxt=busy?(pi.message||'Загрузка Pro v5…'):pi.state==='error'?(pi.message?pi.message+'. Попробуйте ещё раз.':'Не удалось скачать. Попробуйте ещё раз.'):'Точнее контекст и 0% неизвестных слов · 16,4 МБ с GitHub';
 const homeWrap=$('quick');
 if(page==='home'&&homeWrap){
  let hRow=homeWrap.querySelector('[data-pro-home]');
  if(live.available){if(hRow)hRow.remove()}
  else{
   if(!hRow){
    homeWrap.insertAdjacentHTML('beforeend',`<div class="option" data-pro-home="1">${ico('sparkles')}<div class="descr"><h3>Модель Pro v5</h3><p></p></div><button class="key hot" data-cmd="installPro"></button></div>`);
    hRow=homeWrap.querySelector('[data-pro-home]');
   }
   hRow.querySelector('p').textContent=subTxt;
   const hb=hRow.querySelector('button');hb.textContent=btnTxt;hb.disabled=busy;
  }
 }
 let slot=document.querySelector('[data-pro-slot]')||document.querySelector('[data-opt="pro"]')?.closest('.option');
 if(slot){
  slot.dataset.proSlot='1';
  const desc=slot.querySelector('.descr p');
  const sw=slot.querySelector('[data-opt="pro"]');
  const btn=slot.querySelector('[data-cmd="installPro"]');
  if(live.available){
   if(btn)btn.remove();
   if(!sw)slot.insertAdjacentHTML('beforeend',`<button role="switch" class="switch" data-opt="pro" aria-label="Модель Pro" aria-checked="${String(!!state.pro)}"></button>`);
   else{sw.disabled=false;sw.setAttribute('aria-checked',String(!!state.pro))}
   if(desc)desc.textContent='Расширенная 24K-BPE модель для русского языка';
  }else{
   if(sw)sw.remove();
   if(!btn)slot.insertAdjacentHTML('beforeend','<button class="key hot" data-cmd="installPro"></button>');
   const b=slot.querySelector('[data-cmd="installPro"]');
   b.textContent=btnTxt;b.disabled=busy;
   if(desc)desc.textContent=subTxt;
  }
 }
}
function updateLabels(){
 if($('device'))$('device').textContent=live.device;
 if($('updateInfo')){
  const u=live.update,b=$('updateInfo').parentNode.nextElementSibling;
  $('updateInfo').textContent=u.message||'Проверка по запросу через GitHub';
  b.disabled=['downloading','checking','verifying','launching'].includes(u.state);
  b.dataset.cmd=u.state==='available'?'install':'updates';
  b.textContent=u.state==='available'?'Обновить':'Проверить'
 }
 if($('usage')){
  for(const name of ['fixed','completed','switched','guarded','saved','keys']){
   const node=$('stat-'+name);if(node)node.textContent=String(live.stats[name]??live[name]??0)
  }
 }
 syncProUI()
}
function decorate(){
 if(page==='home'){
  const stats={fixed:'Исправлений',completed:'Подсказок принято',switched:'Смен раскладки',guarded:'Проверок Enter',keys:'Сэкономлено нажатий',saved:'Выиграно времени'};
  $('usage').innerHTML=heading('Статистика','<button class="link" data-cmd="card">'+ico('device-floppy')+'Карточка PNG</button>')+
   '<div class="figures">'+Object.entries(stats).map(([k,v])=>`<div><b id="stat-${k}"></b>${v}</div>`).join('')+'</div>'+
   cmdRow('Контекст набора','Время и нажатия указаны приблизительно. Сброс контекста сохранит статистику.','context','Сбросить контекст')
 }
 if($('position'))$('position').value=state.position;
 updateLabels()
}
document.addEventListener('input',e=>{
 const k=e.target.dataset.pref;if(!k)return;
 state[k]=k==='position'?e.target.value:+e.target.value;
 if($('v'+k))$('v'+k).textContent=state[k]+e.target.dataset.suffix;
 save()
});
document.addEventListener('click',async e=>{
 const b=e.target.closest('[data-cmd]');if(!b)return;
 const name=b.dataset.cmd;
 if(name==='quit'&&!confirm('Завершить Tolk и остановить исправления?'))return;
 if(name==='memoryClear'&&!confirm('Удалить выученные слова и связи? Отменить это действие нельзя.'))return;
 if(name==='install'&&!confirm('Скачать обновление с GitHub и перезапустить Tolk?'))return;
 b.disabled=true;
 try{
  if(name==='card'){
   try{
    const png=await renderPearlCard(live);
    await rpc('saveCard',{png});
   }catch{
    await rpc('action',{name:'card'});
   }
   notice('Карточка PNG сохранена');
  }else{
   await rpc('action',{name});
   if(name==='context')notice('Контекст сброшен');
   if(name==='memoryClear')notice('Личная память очищена');
   if(name==='rgbDemo'&&!state.rgb)notice('Сначала включите подсветку');
   if(name==='installPro'){notice('Загрузка модели Pro v5…');await sync()}
  }
 }finally{b.disabled=false;updateLabels()}
});
function schedulePoll(){
 clearTimeout(pollTimer);
 if(window.pearlTest)return;
 const busy=['downloading','verifying','loading'].includes(live?.proInstall?.state)||['checking','downloading','verifying','launching'].includes(live?.update?.state);
 pollTimer=setTimeout(()=>{if(!document.hidden)sync();else schedulePoll()},busy?450:2200);
}
async function sync(initial=false){
 if(writes||reading)return;
 const v=revision;reading=true;
 try{
  const wasAvail=live?.available;
  const fresh=await rpc('state');
  if(v!==revision)return;
  live=fresh;
  const wordsChanged=JSON.stringify(fresh.cfg.words)!==JSON.stringify(state.words);
  const changed=Object.keys(fresh.cfg).some(k=>k!=='words'&&state[k]!==fresh.cfg[k]);
  Object.assign(state,fresh.cfg);baseline={...state};active=state.enabled;
  if(initial){mode();switchTo(requestedPage())}
  else if(changed||wordsChanged||wasAvail!==fresh.available){
   if(changed)mode();status();optionsSync();pauseState();
   if(page==='dict'&&wordsChanged)wordlist();
   if(page==='home')preview();else refreshDetail();
   if(wasAvail===false&&fresh.available)notice('Модель Pro v5 установлена и подключена');
  }
  updateLabels()
 }finally{reading=false;schedulePoll()}
}
async function startDesktop(){
 await sync(true);
 window.ipc.postMessage(JSON.stringify({op:'ready'}));
 if(window.pearlTest){selfTest();return}
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync()});
 schedulePoll()
}
async function selfTest(){
 let code=31;
 const wait=async f=>{for(let i=0;i<150;i++){if(f())return;await new Promise(r=>setTimeout(r,20))}throw Error('timeout')};
 try{
  await wait(()=>lastResult?.text==='Увидимся завтра');
  if(window.pearlTest===2){
   code=40;if(state.theme!=='dark'||root.dataset.theme!=='dark')throw Error();
   document.querySelector('aside [data-mode=light]').click();await wait(()=>writes===0);
  }
  code++;await apply();await wait(()=>field.value.trim()==='Увидимся завтра');revert();
  code++;switchTo('fix');await wait(()=>$('after').textContent==='Привет, как дела?');
  code++;switchTo('hint');await wait(()=>$('offer').textContent==='утро');$('typeDemo').dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',bubbles:true}));if($('typeDemo').value!=='Доброе утро')throw Error();
  code++;switchTo('dict');await addWord('првиет');if(!(await inspectPhrase('првиет')).edits.length)await editWord('првиет',false);else throw Error();
  code++;switchTo('rgb');await wait(()=>document.querySelector('.prediction b')?.textContent==='Т');
  code++;switchTo('prefs');document.querySelector('.look[data-mode=dark]').click();await wait(()=>writes===0);
  if((await rpc('state')).cfg.theme!=='dark')throw Error();
  code++;const png=await renderPearlCard(live);if(!png||!(await rpc('saveCard',{png})))throw Error();
  code=0
 }finally{window.ipc.postMessage(JSON.stringify({op:'tested',code}))}
}
