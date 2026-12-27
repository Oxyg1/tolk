// Composition coordinates are in CSS pixels. Use the same renders and type as Pearl.
const photos={}, ink='#1c1d1b', paper='#faf9f4', coal='#1b1c1b', orange='#ff5729', mint='#5de8b4'
let ctx, canvas, keys
async function loadArt({images,spots}) {
  keys=spots
  await Promise.all(Object.entries(images).map(async ([name,url])=>{
    const im=new Image()
    im.src=url
    await im.decode()
    photos[name]=im
  }))
  for(const font of ['800 100px Unbounded','600 40px Unbounded','600 40px "Golos Text"','500 20px "Golos Text"','400 20px "Golos Text"'])
    await document.fonts.load(font,'АбвЯёTolk0123')
}
function begin(w,h,ratio=1){
  canvas=document.createElement('canvas')
  canvas.width=w*ratio
  canvas.height=h*ratio
  ctx=canvas.getContext('2d',{alpha:false})
  ctx.scale(ratio,ratio)
  ctx.imageSmoothingQuality='high'
}
function box(x,y,w,h,r,col){
  ctx.fillStyle=col
  ctx.beginPath()
  ctx.roundRect(x,y,w,h,r)
  ctx.fill()
}
function grad(x,y,u,v,a,b){
  const g=ctx.createLinearGradient(x,y,u,v)
  g.addColorStop(0,a)
  g.addColorStop(1,b)
  return g
}
function line(d,x,y,color,width=2){
  ctx.save()
  ctx.translate(x,y)
  ctx.strokeStyle=color
  ctx.lineWidth=width
  ctx.lineCap=ctx.lineJoin='round'
  ctx.stroke(new Path2D(d))
  ctx.restore()
}
function text(s,x,y,size,color=ink,weight=600,align='left',tracking=-.04,face='Golos Text'){
  ctx.font=weight+' '+size+'px "'+face+'"'
  ctx.letterSpacing=size*tracking+'px'
  ctx.textAlign=align
  if(color){ctx.fillStyle=color;ctx.fillText(s,x,y)}
  return ctx.measureText(s).width
}
function logo(x,y,size,color) {
  const w=text('TOLK',x,y,size,color,800,'left',-.044,'Unbounded')
  const d=size*.173
  box(x+w+size*.045,y-d,d,d,d/2,orange)
}
function board(dark,x,y,w) {
  const im=photos['board'+Number(dark)], mw=im.width, mh=im.height
  const layer=document.createElement('canvas'), fade=document.createElement('canvas')
  layer.width=fade.width=mw
  layer.height=fade.height=mh
  const m=layer.getContext('2d'), v=fade.getContext('2d')
  m.drawImage(im,0,0)
  v.filter='blur(39px)'
  v.scale(mw/775,mh/370)
  v.fill(new Path2D('M37 114 L658 15 Q688 23 708 101 L745 233 L104 355 Q61 336 53 248 Z'))
  m.globalCompositeOperation='destination-in'
  m.drawImage(fade,0,0)
  for(const dx of [true,false]){
    const f=m.createLinearGradient(0,0,dx?mw:0,dx?0:mh)
    for(const [t,col] of [[0,'transparent'],[.085,'black'],[.915,'black'],[1,'transparent']]) f.addColorStop(t,col)
    m.fillStyle=f
    m.fillRect(0,0,mw,mh)
  }
  ctx.drawImage(layer,x,y,w,w*mh/mw)
}
function cover({en=false,dark=false,social=false}){
  const h=social?640:408, fg=dark?paper:ink, dy=(h-408)/2
  begin(1280,h,social?1:1.5)
  box(0,0,1280,h,0,grad(260,5,1140,h,dark?'#252625':'#fdfcf8',dark?'#151614':'#edeae1'))
  board(dark,455,dy+1,842)
  logo(66,dy+163,108,fg)
  text(en?'Autocorrect as you type.':'Автокоррекция на лету',70,dy+220,32,fg,600)
  const before=en?'Thnaks':'Спсаибо',after=en?'Thanks':'Спасибо'
  const x=71+text(before,71,dy+310,36,dark?'#ff8b67':'#c94116',500)
  line('M0 0 H43 M33 -10 L43 0 L33 10',x+23,dy+298,dark?'#aaa9a1':'#86857d',2.6)
  const end=x+89+text(after,x+89,dy+310,36,dark?mint:'#007957')
  box(end+5,dy+279,3,38,1.5,dark?mint:'#007957')
  if(social){
    text('Windows   /   RU + EN',71,76,23,'#595954',500)
    text('Работает локально',71,h-58,23,'#595954',500)
    text('github.com/Oxyg1/tolk',1208,h-58,23,ink,600,'right')
  }
  return canvas.toDataURL()
}
function diagram(en) {
  begin(1120,404,1.5)
  box(0,0,1120,404,0,grad(50,0,900,350,'#fffcf6','#efede6'))
  text(en?'Same typo. Two endings.':'Одна опечатка. Два окончания.',55,78,40,ink,600,'left',-.045,'Unbounded')
  const headers=en?['Context','Typo','Correction']:['Контекст','Опечатка','Исправление']
  for(const [i,x] of [58,414,808].entries()) text(headers[i],x,149,22,'#68685f',500,'left',-.02)
  for(let i=0;i<2;i++){
    const y=225+i*106
    box(58,y-56,1000,1,0,'#1c1d1b25')
    const left=58+text('Буду через ',58,y+10,35,ink,500)
    text(i?'одну':'пять',left,y+10,35,'#006d52')
    text('минту',414,y+10,35,'#c6431b')
    line('M0 0 H121 M111 -10 L121 0 L111 10',614,y,'#77776f',2.5)
    text(i?'минуту':'минут',808,y+10,40,'#006d52')
  }
  return canvas.toDataURL()
}

// Motion is sampled at 20 fps. Hold the typo at the loop seam for a readable poster.
const clamp=x=>Math.min(1,Math.max(0,x))
function ease(t){const x=clamp(t);return x*x*(3-2*x)}
const progress=(t,start,n)=>ease((t-start)/n)
function sample(name,f) {
  if(name==='typo') {
    const t=(f+61)%128
    const times=[0,3,6,9,13,16,19,23,29,34,38,43,47,51,54,76]
    const chars=times.filter(n=>n<=t).length
    const age=t-times[chars-1]
    return {name,chars,lit:1-progress(age,1,chars===16?10:4),fixed:t>=76,alpha:1-progress(t,113,12)}
  }
  if(name==='layout')return {name,t:Math.min(93,Math.max(14,f))}
  if(name==='context')return {name,i:f<71?0:1,t:Math.max(7,Math.min(70,f%71))}
  const guard=name==='guard'
  const t=(f+(guard?26:21))%(guard?100:98)
  const count=Math.floor(t/3)+1
  const down=progress(t,42,3)-progress(t,46,5)
  return {name,count:Math.min(guard?9:7,count),hint:progress(t,28,5),hit:t>=45,down,alpha:1-progress(t,85,11)}
}
function frame(arg){
  if(arg.name==='typo')typing(arg)
  else {
    begin(940,320)
    box(0,0,940,320,0,grad(30,0,760,320,'#fffef9','#eeeae2'))
    if(arg.name==='layout')layout(arg.t)
    else if(arg.name==='context')context(arg)
    else actionKey(arg)
  }
  return canvas.toDataURL()
}
function typing({chars,lit,fixed,alpha}) {
  begin(1000,460)
  const im=photos.keys110,litIm=photos.keys111
  const s='Увидимся заврта '
  const width=878, ox=61,oy=134
  box(0,0,1000,460,0,grad(0,0,150,460,'#242523','#191a19'))
  ctx.save()
  ctx.translate(ox,oy)
  ctx.scale(width/im.width,width/im.width)
  // Extend the neutral margins without altering the key positions.
  const layer=document.createElement('canvas')
  layer.width=im.width;layer.height=im.height
  const g=layer.getContext('2d')
  g.drawImage(im,0,0)
  if(lit){
    const c=s[chars-1], key=c===' '?'SPACE':c.toUpperCase()
    const [,,x,y,w,hh]=keys.find(a=>a[1]===key)
    g.globalAlpha=lit
    g.drawImage(litIm,x,y+9,w,hh,x,y+9,w,hh)
    g.globalAlpha=1
  }
  g.globalCompositeOperation='destination-in'
  for(const dx of [true,false]){
    const fade=g.createLinearGradient(0,0,dx?im.width:0,dx?0:im.height)
    const m=dx ? .048 : .072
    for(const [t,col] of [[0,'transparent'],[m,'black'],[1-m,'black'],[1,'transparent']])fade.addColorStop(t,col)
    g.fillStyle=fade;g.fillRect(0,0,im.width,im.height)
  }
  ctx.drawImage(layer,0,0)
  ctx.restore()
  ctx.globalAlpha=alpha
  const size=65, left=500-text('Увидимся завтра',0,0,size,null)/2
  let x=left+text(s.slice(0,Math.min(chars,9)),left,104,size,paper)
  x+=text(fixed?'завтра':s.slice(9,chars),x,104,size,fixed?mint:chars===15?'#ff8e69':paper)
  box(x+(fixed?15:6),52,4,63,2,fixed?mint:'#ff6736')
  ctx.globalAlpha=1
}
// Tapered keycaps, with a fixed base and a short vertical switch travel.
function keycap(cx,cy,w,h,label,style,pressed=0,sz=39){
  const [side,bottom,top,face,fg]={
    coral:['#fa5724','#a12e0d','#ff8252','#ff541e','#291a13'],
    mint:['#14c894','#057053','#73f0c1','#2cdaa1','#092f24'],
    dark:['#383733','#11110f','#514f4c','#2b2b29','#fffdf7'],
    white:['#e8e4d8','#aca797','#ffffff','#f6f3eb','#22221f']
  }[style]
  ctx.save()
  ctx.translate(cx,cy)
  const d=h*(.25-.15*pressed),y=h*.56-d
  ctx.shadowColor='#271f1236'
  ctx.shadowBlur=22-6*pressed
  ctx.shadowOffsetY=12-5*pressed
  box(-w/2,-h*.23,w,h*.79,13,bottom)
  ctx.shadowColor='transparent'
  const rim=ctx.createLinearGradient(-w/2,0,w/2,0)
  for(const [p,col] of [[0,bottom],[.08,side],[.22,bottom],[.84,bottom],[.97,side],[1,bottom]])rim.addColorStop(p,col)
  const l=w/2, b=h*.54, topY=y-h*.8+12
  ctx.beginPath()
  ctx.moveTo(-l+5,topY)
  ctx.lineTo(-l,b-13)
  ctx.quadraticCurveTo(-l,b,-l+14,b)
  ctx.lineTo(l-14,b)
  ctx.quadraticCurveTo(l,b,l,b-13)
  ctx.lineTo(l-5,topY)
  ctx.closePath()
  ctx.fillStyle=rim;ctx.fill()
  ctx.fillStyle=grad(0,y-3,0,b,'#00000000','#00000030')
  ctx.fill()
  box(-w/2+5,y-h*.8,w-10,h*.8,13,grad(0,y-h*.8,0,y,top,side))
  box(-w/2+7,y-h*.8+2,w-14,h*.8-5,11,grad(0,y-h*.8,0,y,top,face))
  text(label,0,y-h*.4+sz*.34,sz,fg,600,'center',-.04,'Unbounded')
  ctx.restore()
}
function layout(t){
  const x=470
  const flip=progress(t,36,16)-progress(t,81,12)
  const lang=flip>.5?'RU':'EN'
  const raw='GHBDTN', converted='ПРИВЕТ'
  text('EN',x-100,74,27,lang==='EN'?'#bd4019':'#75746c',600,'center')
  line('M-42 0 H42 M32 -10 L42 0 L32 10',x,65,'#85827c',2.4)
  text('RU',x+100,74,27,lang==='RU'?'#007256':'#75746c',600,'center')
  for(let i=0;i<6;i++){
    const u=progress(t,30+i*3,11)-progress(t,81+i,7)
    const r=u>.5
    const a=1-Math.abs(2*u-1)
    ctx.save()
    ctx.translate(165+122*i,186-18*a)
    ctx.scale(1,1-.42*a)
    keycap(0,0,111,113,r?converted[i]:raw[i],r?'mint':'dark',0,41)
    ctx.restore()
  }
}
function context({i,t}){
  const hit=t>=27
  const a=1-progress(t,58,12)
  const prefix=i?'одну':'пять'
  const raw='минту', word=i?'минуту':'минут'
  const x=470
  for(let j=0;j<2;j++){
    const active=j===i, ox=x+(j?111:-111)
    const selection=active?a:1-a
    box(ox-101,54,202,72,36,'#e4e1d9')
    ctx.globalAlpha=selection
    box(ox-101,54,202,72,36,ink)
    ctx.globalAlpha=1
    text(j?'одну':'пять',ox,102,34,selection>.5?paper:'#605e58',600,'center')
  }
  const left=179
  const mid=left+text('Через ',left,233,66,ink)
  for(const [label,value,opacity,dy,col] of [[prefix,hit?word:raw,a,-14*(1-a),hit?'#007454':'#c94318'],[i?'пять':'одну',raw,1-a,14*a,'#c94318']]){
    if(!opacity)continue
    ctx.globalAlpha=opacity
    const end=mid+text(label+' ',mid,233+dy,66,ink)
    text(value,end,233+dy,66,col)
  }
  ctx.globalAlpha=1
}
function actionKey({name,count,hint,hit,down,alpha}){
  const guard=name==='guard'
  const base=(guard?'PIN: ••••':'Доброе ').slice(0,count)
  const x=75,y=180
  ctx.globalAlpha=alpha
  let end=x+text(base,x,y,64,ink,600)
  if(!guard){
    ctx.globalAlpha=alpha*hint
    const w=text('утро',end+10,y,64,hit?'#007454':'#85847c')+10
    if(hit)end+=w
    ctx.globalAlpha=alpha
  }
  if(!guard||!hit)box(end+(guard||hit?5:1),y-51,4,62,2,hit?'#007454':orange)
  if(guard&&hit){
    line('M3 11 V7 A7 7 0 0 1 17 7 V11 M0 11H20V26H0Z M10 17V20',x+2,215,'#bd4019',2.7)
    text('Enter Guard',x+38,237,26,'#bd4019')
  }
  ctx.globalAlpha=1
  keycap(732,156,246,147,guard?'Enter':'Tab',hit&&alpha>.4?(guard?'coral':'mint'):'dark',down,42)
}
