const $=id=>document.getElementById(id)
const all=q=>[...document.querySelectorAll(q)]
const lab=!!$('live')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const trace=()=>fetch('./assets/trace.json').then(r=>r.json())
const pct=v=>(v*100).toLocaleString('ru-RU',{maximumFractionDigits:1})+'%'
let records,step='ffn',index=0,cell=-1,values,geo
const isDark=()=>document.documentElement.dataset.theme==='dark'
function applyTheme(dark){
  document.documentElement.dataset.theme=dark?'dark':'light'
  try{localStorage.setItem('tolk_theme',dark?'dark':'light')}catch{}
  const btn=$('themeToggle')
  if(btn){
    btn.setAttribute('aria-pressed',String(dark))
    const lbl=btn.querySelector('.theme-lbl')
    if(lbl)lbl.textContent=dark?'Светлая':'Тёмная'
  }
  if(records&&location.hash==='#inside')update()
}
if($('themeToggle')){
  let saved=''
  try{saved=localStorage.getItem('tolk_theme')||''}catch{}
  applyTheme(saved==='dark')
  $('themeToggle').onclick=()=>applyTheme(!isDark())
}
function toggleMenu(show){
  $('nav').classList.toggle('open',show)
  $('menu').setAttribute('aria-expanded',show)
}
$('menu').onclick=()=>toggleMenu(!$('nav').classList.contains('open'))
document.addEventListener('keydown',e=>{if(e.key==='Escape')toggleMenu(false)})
document.addEventListener('click',e=>{if(!e.target.closest('#menu')) toggleMenu(false)})
function route(){
  const inside=location.hash==='#inside'
  if(!lab && (location.hash==='#demo'||inside)){location.replace('lab.html'+(inside?'#inside':''));return}
  let active=lab?(inside?2:1):(location.hash==='#faq'?3:0)
  all('nav a').forEach((a,i)=>i===active?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'))
  if(!lab)return
  $('live').hidden=inside
  $('inside').hidden=!inside
  if(inside)showInside()
  else if(!loaded) start()
  scrollTo({top:0,behavior:'instant'})
}
function home(){
  const area=document.querySelector('.exhibit'),board=area.querySelector('.board')
  area.addEventListener('pointermove',ev=>{
    if(ev.pointerType!=='mouse'||reduced.matches)return
    const r=area.getBoundingClientRect(),x=(ev.clientX-r.left)/r.width-.5,y=(ev.clientY-r.top)/r.height-.5
    board.style.transform='perspective(1200px) rotateY('+x*10+'deg) rotateX('+(-y*10)+'deg)'
  })
  area.addEventListener('pointerleave',()=>board.style.transform='')
  all('[data-lang]').forEach(b=>b.onclick=()=>{
    $('photo').src='assets/board'+b.dataset.lang+'.webp'
    all('[data-lang]').forEach(c=>c.setAttribute('aria-pressed',c===b))
    if(!reduced.matches)all('.cap').forEach((c,i)=>c.animate([{translate:'0px 0px'},{translate:'0px -14px'},{translate:'0px 0px'}],{duration:480,delay:i*65}))
  })
  const film=$('film'),video=film.querySelector('video')
  const openFilm=()=>{film.showModal();video.play().catch(()=>{})}
  if($('watch'))$('watch').onclick=openFilm
  if($('posterPlay'))$('posterPlay').onclick=openFilm
  $('close').onclick=()=>film.close()
  film.onclose=()=>video.pause()
  film.onclick=e=>{if(e.target===film)film.close()}
  if($('layers'))trace().then(d=>illustrate(d[0].layers)).catch(()=>{})
}
// Six 16x16 planes, one per RuPhrase layer. The travelling light is illustrative.
function illustrate(layers){
  const el=$('layers'),ctx=el.getContext('2d')
  let running=false,id,last=-100
  const sets=layers.map(a=>{
    const rms=Math.sqrt(a.reduce((s,n)=>s+n*n,0)/a.length)
    return a.map(x=>Math.tanh(x/rms*.86))
  })
  function point(i,x,y){
    return [134+i*94+(x-7.5)*9,249-i*13+(y-7.5)*14+(x-7.5)*5.5]
  }
  function draw(t){
    if(running&&!reduced.matches)id=requestAnimationFrame(draw)
    if(t-last<34)return
    last=t
    const dpr=Math.min(devicePixelRatio,2),w=Math.ceil(el.clientWidth*dpr),h=Math.ceil(el.clientHeight*dpr)
    if(el.width!==w||el.height!==h){el.width=w;el.height=h}
    ctx.resetTransform();ctx.clearRect(0,0,w,h)
    const s=Math.min(w/710,h/407)
    ctx.translate((w-720*s)/2,(h-422*s)/2);ctx.scale(s,s)
    const phase=reduced.matches?3.4:((t*.00092+2)%9)-1.5
    for(let i=0;i<6;i++){
      const glow=Math.exp(-((phase-i)**2)*1.6)
      const [cx,cy]=point(i,7.5,7.5)
      const g=ctx.createRadialGradient(cx,cy,0,cx,cy,165)
      g.addColorStop(0,'rgba(61,251,181,'+(.06+.28*glow)+')');g.addColorStop(1,'#00cb8800')
      ctx.fillStyle=g;ctx.fillRect(cx-166,cy-166,332,332)
      ctx.beginPath()
      for(const [x,y] of [[-1,-1],[16,-1],[16,16],[-1,16]])ctx.lineTo(...point(i,x,y))
      ctx.closePath();ctx.fillStyle='#182624d4';ctx.fill()
      ctx.strokeStyle='rgba(151,252,205,'+(.26+.6*glow)+')';ctx.lineWidth=1;ctx.stroke()
      for(let j=0;j<256;j++){
        const [x,y]=point(i,j%16,j>>4),v=sets[i][j],a=Math.abs(v)
        ctx.globalAlpha=Math.min(1,.15+a*.84+glow*.23)
        ctx.fillStyle=v<0?'#ff7851':'#74ffca'
        const r=1.1+a*1.52+glow*.45
        ctx.beginPath();ctx.ellipse(x,y,r*.84,r*1.18,-.34,0,Math.PI*2);ctx.fill()
      }
      ctx.globalAlpha=1
      if(i<5)for(let k=0;k<14;k++){
        const [x,y]=point(i,12+(k*7)%4,(k*7)%16)
        const [u,v]=point(i+1,4+(k*3)%9,(k*11)%16)
        const a=(phase-i)*1.33-k*.035
        ctx.strokeStyle=k%3?'#5cffc755':'#ff623e70';ctx.lineWidth=.85
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke()
        if(a>0&&a<1){
          ctx.fillStyle='#e2fff9';ctx.shadowColor='#69ffb5';ctx.shadowBlur=8*s
          ctx.beginPath();ctx.arc(x+(u-x)*a,y+(v-y)*a,2.1,0,Math.PI*2);ctx.fill();ctx.shadowBlur=0
        }
      }
    }
  }
  function play(){cancelAnimationFrame(id);last=-100;draw(performance.now())}
  new IntersectionObserver(([entry])=>{running=entry.isIntersecting;play()}).observe(el)
  new ResizeObserver(play).observe(el)
  reduced.addEventListener('change',play)
}
function bar(parent,key,prob,highlight=false){
  const row=document.createElement('div')
  row.className='bar'
  row.innerHTML='<div><span></span><b></b></div><div><i></i></div>'
  row.querySelector('span').textContent=key
  row.querySelector('b').textContent=pct(prob)
  if(highlight)row.classList.add('mint')
  row.querySelector('i').style.width=(prob*100)+'%'
  parent.append(row)
}
async function showInside(){
  if(records){update();return}
  try{records=await trace()}catch{$('winner').textContent='Ошибка загрузки. Обновите страницу.';return}
  $('layer').value='6';$('head').value='3'
  $('five').onclick=()=>{index=0;update()}
  $('one').onclick=()=>{index=1;update()}
  $('head').onchange=$('layer').onchange=update
  all('[data-step]').forEach(b=>b.onclick=()=>{step=b.dataset.step;cell=-1;update()})
  const canvas=$('cells')
  new ResizeObserver(paint).observe(canvas)
  canvas.onpointermove=canvas.onpointerdown=e=>{
    if(!geo)return
    const {x,y,size,cols}=geo,r=canvas.getBoundingClientRect()
    const c=Math.floor((e.clientX-r.left-x)/size),row=Math.floor((e.clientY-r.top-y)/size)
    if(c>=0&&c<cols&&row>=0&&row<16){cell=row*cols+c;paint()}
  }
  canvas.onkeydown=e=>{
    const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-geo.cols,ArrowDown:geo.cols}[e.key]
    if(delta){e.preventDefault();cell=Math.max(0,Math.min(cell+delta,values.length-1));paint()}
  }
  update()
}
function update(){
  const a=records[index],l=+$('layer').value-1,h=+$('head').value-1
  $('five').setAttribute('aria-pressed',!index);$('one').setAttribute('aria-pressed',!!index)
  $('winner').textContent=index?'минуту':'минут'
  $('try').href='lab.html?example='+(index?'one':'five')
  $('attention').replaceChildren();$('scores').replaceChildren()
  const attnRow=a.attn[l][h],topAttn=Math.max(...attnRow)
  const labels=['Начало','Буду','через',index?'одну':'пять']
  attnRow.forEach((v,i)=>bar($('attention'),labels[i],v,v===topAttn))
  const arcBox=$('attn-arc')
  if(arcBox){
    const dk=isDark(),xs=[90,260,430,600],y=108
    const hiCol=dk?'#4ce4a8':'#007950',hiBg=dk?'#1b352b':'#e2f7ee',hiBr=dk?'#2c644e':'#9adcc1'
    const loCol=dk?'#5e6460':'#a8a69d',loBg=dk?'#232624':'#f3f1e9',loBr=dk?'#343835':'#dfddd4',loTxt=dk?'#9da39f':'#555752'
    let paths='',nodes=''
    attnRow.forEach((v,i)=>{
      if(i===3)return
      const hi=v===topAttn,lift=36+(2-i)*24,w=hi?4.2:1.6+v*3
      const col=hi?hiCol:loCol,op=hi?0.95:Math.max(0.26,v*1.4)
      const cx=(xs[3]+xs[i])/2,cy=y-lift
      paths+=`<path d="M ${xs[3]} ${y-16} Q ${cx} ${cy-28} ${xs[i]} ${y-16}" fill="none" stroke="${col}" stroke-width="${w}" stroke-opacity="${op}" stroke-linecap="round"/>`
      if(hi){
        paths+=`<circle cx="${xs[i]}" cy="${y-16}" r="5.5" fill="${hiCol}"/><rect x="${cx-44}" y="${cy-40}" width="88" height="24" rx="12" fill="${hiBg}" stroke="${hiBr}"/><text x="${cx}" y="${cy-24}" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="12" font-weight="700" fill="${hiCol}">${pct(v)}</text>`
      }
    })
    labels.forEach((lbl,i)=>{
      const hi=attnRow[i]===topAttn||i===3
      nodes+=`<rect x="${xs[i]-58}" y="${y-12}" width="116" height="36" rx="18" fill="${hi?hiBg:loBg}" stroke="${hi?hiBr:loBr}"/><text x="${xs[i]}" y="${y+11}" text-anchor="middle" font-family="Unbounded,sans-serif" font-size="13.5" font-weight="600" fill="${hi?hiCol:loTxt}">${lbl}</text>`
    })
    arcBox.innerHTML=`<svg viewBox="0 0 690 142" aria-hidden="true">${paths}<circle cx="${xs[3]}" cy="${y-16}" r="5.5" fill="${hiCol}"/>${nodes}</svg>`
  }
  for(const w of ['минут','минуту'])bar($('scores'),w,a.rank[w],w===$('winner').textContent)
  $('ending').textContent='После «'+a.context+'минут» буквенная модель даёт букве «у» '+pct(a.u)+'.'
  all('[data-step]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.step===step))
  $('meaning').textContent=({before:'После внимания сеть нормализует 256 чисел, которые описывают последнее слово с учётом контекста.',ffn:'Внутренний блок слоя преобразует 256 входных значений в 640 активаций. Выберите ячейку, чтобы увидеть её значение.',layers:'Сеть сжимает 640 активаций до 256 поправок и складывает их с вектором слова. '+(l===5?'Дальше модель оценивает варианты продолжения.':'Результат поступает в следующий слой.')})[step]
  values=a[step][l]
  paint()
}
function paint(){
  const canvas=$('cells'),w=canvas.clientWidth,h=canvas.clientHeight
  if(!w||!values)return
  const ctx=canvas.getContext('2d'),d=Math.min(3,devicePixelRatio)
  canvas.width=w*d;canvas.height=h*d;ctx.scale(d,d)
  const cols=values.length/16,size=Math.min((w-2)/cols,(h-2)/16),x=(w-size*cols)/2,y=(h-16*size)/2
  geo={x,y,size,cols}
  const rms=Math.sqrt(values.reduce((s,n)=>s+n*n,0)/values.length)
  const dk=isDark()
  ctx.fillStyle=dk?'#181a19':'#f4f2ea';ctx.fillRect(0,0,w,h)
  values.forEach((v,i)=>{
    const l=x+i%cols*size,t=y+Math.floor(i/cols)*size
    ctx.fillStyle=v<0?(dk?'#ff754c':'#f05228'):(dk?'#52ebb0':'#0da36e');ctx.globalAlpha=(dk?.12:.14)+.86*Math.tanh(Math.abs(v)/rms*.92)
    ctx.beginPath();ctx.roundRect(l+size*.12,t+size*.12,size*.76,size*.76,size*.2);ctx.fill()
    if(cell===i){ctx.strokeStyle=dk?'#f5f3ec':'#171816';ctx.lineWidth=1.8;ctx.globalAlpha=1;ctx.strokeRect(l,t,size,size)}
  })
  const fmt=n=>(n>=0?'+':'−')+Math.abs(n).toFixed(6).replace('.',',')
  $('value').textContent=cell===-1?'Наведите или выберите ячейку':'№ '+(cell+1)+'  /  '+fmt(values[cell])
}
let loaded=false
async function start(){
  loaded=true
  try{
    const live=await import('./typing.js')
    await live.launch()
  }catch(error){console.error(error);$('state').innerHTML='<button onclick="location.reload()">Не удалось загрузить модель. Повторить ↻</button>'}
}
if(!lab)home()
addEventListener('hashchange',route)
route()
