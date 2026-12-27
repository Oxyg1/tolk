function inspectPhrase(text,ignore=false){return rpc('preview',{text,ignore})}
function paintWords(node,r,final=false){
 const text=final?r.text:r.source,parts=document.createDocumentFragment();
 let cursor=0;
 for(const e of r.edits){
  const pos=final?e.out:e.start,word=final?e.word:e.raw;
  const part=document.createElement('strong');
  if(final)part.className='ok';
  part.textContent=word;parts.append(text.slice(cursor,pos),part);
  cursor=pos+word.length;
 }
 parts.append(text.slice(cursor));node.replaceChildren(parts)
}
function amount(n){return n+' '+(n%100>=11&&n%100<=14?'исправлений':n%10===1?'исправление':n%10>=2&&n%10<=4?'исправления':'исправлений')}
function endFocus(t){
 t.focus({preventScroll:true});t.setSelectionRange(t.value.length,t.value.length)
}
function fitText(t){
 t.style.height='auto';t.style.height=t.scrollHeight+2+'px'
}
function fixPage(){
 inner(`<div class="compare">
 <div class="panes"><div class="pane writing"><div class="paneLabel"><label for="before">Ваш текст</label>${btn('eraseFix','x','Очистить текст')}</div>
 <div class="sourceText"><div id="prior" aria-hidden="true"></div><textarea rows="1" id="before" spellcheck="false" maxlength="320" aria-describedby="pairInfo" placeholder="Напишите фразу"></textarea></div></div>
 <span class="bridge">${ico('arrow-right')}</span>
 <div class="pane result"><div class="paneLabel"><span>После TOLK</span>${btn('copyFix','copy','Скопировать результат')}</div>
 <output id="after" for="before"></output></div></div>
 <div class="studyFoot">${cycle()}<span role="status" id="pairInfo"></span></div></div>
 ${heading('При наборе')}<div class="stack">${['autofix','layout','multiWord','grammar','eyo','typograph'].map(row).join('')}</div>
 ${heading('При отправке')}${row('guard')}${row('tone')}${row('appGuard')}${rangeRow('hold','Второй Enter',1,8,.5,' с')}${heading('Языки')}${row('ru')}${row('en')}`);
 const t=$('before');
 t.value=fixDraft??pairs[changing];
 t.closest('.writing').onclick=e=>{if(!e.target.closest('button,textarea,label'))endFocus(t)};
 t.oninput=()=>{fixDraft=t.value;showPair()};
 $('cycle').onclick=()=>{changing=(changing+1)%pairs.length;t.value=fixDraft=pairs[changing];showPair();endFocus(t)};
 $('eraseFix').onclick=()=>{
  const old=t.value;t.value=fixDraft='';showPair();t.focus();
  const b=document.createElement('button');b.textContent='Вернуть текст';b.className='link';
  b.onclick=()=>{t.value=fixDraft=old;showPair();endFocus(t)};
  $('pairInfo').replaceChildren(b)
 };
 $('copyFix').onclick=async()=>{
  const text=$('after').textContent,info=$('pairInfo'),button=$('copyFix');
  try{
   await navigator.clipboard.writeText(text);
   if($('after')?.textContent!==text)return;
   info.textContent='Результат скопирован';button.innerHTML=ico('check');
   setTimeout(()=>{if(button.isConnected&&info.textContent==='Результат скопирован')showPair()},1700)
  }catch{
   const range=document.createRange();range.selectNodeContents($('after'));
   getSelection().removeAllRanges();getSelection().addRange(range);info.textContent='Нажмите Ctrl+C для копирования'
  }
 };
 showPair()
}
let pairSeq=0;
async function showPair(){
 const x=$('before'),w=x.value,seq=++pairSeq;
 $('copyFix').disabled=true;
 $('prior').textContent=w;fitText(x);
 const r=w?await inspectPhrase(w):{source:'',text:'',edits:[]};
 if(!x.isConnected||seq!==pairSeq||w!==x.value)return;
 const n=r.edits.length;
 const o=$('after'),info=$('pairInfo'),copy=$('copyFix');
 x.closest('.compare').classList.toggle('longText',w.length>25||w.includes('\n'));
 paintWords($('prior'),r);fitText(x);
 if(w.trim())paintWords(o,r,true);else o.textContent='Здесь появится результат';
 o.classList.toggle('blank',!w.trim());
 copy.disabled=!w.trim();copy.innerHTML=ico('copy');$('eraseFix').disabled=!w;
 info.classList.toggle('positive',!!n);
 const locked=state.words.some(v=>same(v,w.trim()));
 info.textContent=notePause()||(!w.trim()?'Введите слово или фразу':n?amount(n):locked?'Слово в исключениях':'Без изменений');
}
window.addEventListener('resize',()=>{if($('before'))fitText($('before'))});

