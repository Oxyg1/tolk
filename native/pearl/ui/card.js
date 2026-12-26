const CARD_MON=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
const CARD_SHORT=['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек'];
function cardGroup(n){return String(Math.max(0,Math.round(+n||0))).replace(/\B(?=(\d{3})+(?!\d))/g,' ')}
function cardPeriod(since){
 const now=new Date(),d2=now.getDate(),m2=now.getMonth(),y2=now.getFullYear();
 const m=typeof since==='string'&&since.match(/^(\d{2})\.(\d{2})\.(\d{4})$/);
 if(!m)return `${d2} ${CARD_MON[m2]} ${y2}`;
 const d1=+m[1],m1=+m[2]-1,y1=+m[3];
 if(m1<0||m1>11||(d1===d2&&m1===m2&&y1===y2))return `${d2} ${CARD_MON[m2]} ${y2}`;
 if(y1===y2&&m1===m2)return `${d1}–${d2} ${CARD_MON[m2]} ${y2}`;
 if(y1===y2)return `${d1} ${CARD_SHORT[m1]} – ${d2} ${CARD_SHORT[m2]} ${y2}`;
 return `${d1} ${CARD_SHORT[m1]} ${y1} – ${d2} ${CARD_SHORT[m2]} ${y2}`;
}
function cardHeroSrc(){
 const raw=getComputedStyle(root).getPropertyValue('--hero')||'';
 const m=raw.match(/data:image\/[^'"\)\s]+/);
 return m?m[0]:'';
}
async function renderPearlCard(data){
 const s=data?.stats||{},dark=root.dataset.theme==='dark',pro=!!data?.cfg?.pro;
 const fixed=Math.max(0,Math.round(+s.fixed||0)),switched=Math.max(0,Math.round(+s.switched||0));
 const completed=Math.max(0,Math.round(+s.completed||0)),guarded=Math.max(0,Math.round(+s.guarded||0));
 const src=cardHeroSrc();
 const board=new Image();board.src=src;
 await Promise.all([
  src?board.decode():Promise.resolve(),
  ...['800 120px Unbounded','600 40px Unbounded','500 24px "Golos Text"','600 32px "Golos Text"','400 20px "Golos Text"']
   .map(f=>document.fonts.load(f,'TOLK0123456789Яяё'))
 ]);
 const canvas=document.createElement('canvas');canvas.width=2400;canvas.height=1260;
 const c=canvas.getContext('2d');c.scale(2,2);
 const ink=dark?'#f7f5ef':'#21211f',muted=dark?'#bebcb6':'#61605c',line=dark?'#ffffff26':'#24221a23',orange='#ff5825',mint=dark?'#74e3be':'#16765c';
 const box=(x,y,w,h,r,fill)=>{c.fillStyle=fill;c.beginPath();c.roundRect(x,y,w,h,r);c.fill()};
 const dot=(x,y,r,col)=>box(x-r,y-r,2*r,2*r,r,col);
 const type=(t,x,y,size,weight=500,color=ink,font='Golos Text',tracking=0,align='left')=>{
  c.font=weight+' '+size+'px "'+font+'"';c.letterSpacing=tracking+'px';c.textAlign=align;c.fillStyle=color;c.fillText(t,x,y);return c.measureText(t).width;
 };
 const stroke=(d,x,y,col,w=2)=>{c.save();c.translate(x,y);c.strokeStyle=col;c.lineWidth=w;c.lineCap='round';c.lineJoin='round';c.stroke(new Path2D(d));c.restore()};
 const bg=c.createLinearGradient(0,0,350,630);bg.addColorStop(0,dark?'#262628':'#fffefa');bg.addColorStop(1,dark?'#161617':'#f1efe9');box(0,0,1200,630,0,bg);
 if(board.naturalWidth){
  const mask=document.createElement('canvas');mask.width=board.naturalWidth;mask.height=board.naturalHeight;
  const m=mask.getContext('2d');m.drawImage(board,0,0);m.globalCompositeOperation='destination-in';
  for(const dx of [true,false]){
   const f=m.createLinearGradient(0,0,dx?mask.width:0,dx?0:mask.height);
   for(const [t,col] of [[0,'transparent'],[.085,'black'],[.915,'black'],[1,'transparent']])f.addColorStop(t,col);
   m.fillStyle=f;m.fillRect(0,0,mask.width,mask.height);
  }
  c.imageSmoothingQuality='high';
  const ax=432,ay=57,aw=775,ah=aw*board.naturalHeight/board.naturalWidth;
  const vig=document.createElement('canvas');vig.width=board.naturalWidth;vig.height=board.naturalHeight;
  const v=vig.getContext('2d');v.filter='blur(39px)';
  v.setTransform(board.naturalWidth/aw,0,0,board.naturalHeight/ah,-ax*board.naturalWidth/aw,-ay*board.naturalHeight/ah);
  v.fill(new Path2D('M469 171 L1090 72 Q1120 80 1140 158 L1177 290 L536 412 Q493 393 485 305 Z'));
  m.drawImage(vig,0,0);c.drawImage(mask,ax,ay,aw,ah);
 }
 box(60,43,38,11,4,ink);box(73,56,11,24,4,ink);dot(93,75,5,orange);
 type('TOLK',111,73,30,800,ink,'Unbounded',-1.6);
 box(235,47,1,29,0,line);type('Моя статистика',256,69,21,500,muted,'Golos Text',-.45);
 type(cardPeriod(s.since),1140,69,20,500,muted,'Golos Text',-.35,'right');
 const heroTxt=fixed>=10000?cardGroup(fixed):String(fixed);
 c.font='800 149px "Unbounded"';c.letterSpacing='-4px';
 const heroW=c.measureText(heroTxt).width,heroSz=heroW>395?Math.max(76,Math.floor(149*395/heroW)):149;
 type(heroTxt,53,274,heroSz,800,ink,'Unbounded',heroSz<149?-2.5:-4);
 type('опечаток исправлено',62,336,34,600,ink,'Golos Text',-1.2);
 const keys=fixed*9+switched*14+completed*8;
 type('≈ '+cardGroup(keys)+' нажатий сэкономлено',63,374,21,400,muted,'Golos Text',-.35);
 box(60,418,1080,1,0,line);
 const cap=(x,d)=>{
  c.save();c.shadowColor=dark?'#0009':'#38260024';c.shadowBlur=14;c.shadowOffsetY=6;
  box(x,454,44,40,11,dark?'#313134':'#d6d3cb');c.restore();
  box(x,453,44,38,10,dark?'#535357':'#ffffff');
  const k=c.createLinearGradient(x,453,x,491);k.addColorStop(0,dark?'#48484c':'#f4f3ef');k.addColorStop(1,dark?'#3b3b3e':'#fefdf9');
  box(x+1,454,42,36,9,k);stroke(d,x+10,460,ink,1.9);
 };
 const sec=Math.round(fixed*1.8+switched*3.5+completed*1.5);
 const parts=sec<60?[[sec,1],['с',0]]:sec<3600?(sec%60?[[Math.floor(sec/60),1],['мин',0],[sec%60,1],['с',0]]:[[Math.floor(sec/60),1],['мин',0]]):(Math.floor((sec%3600)/60)?[[Math.floor(sec/3600),1],['ч',0],[Math.floor((sec%3600)/60),1],['мин',0]]:[[Math.floor(sec/3600),1],['ч',0]]);
 const items=[[60,switched,'Смен раскладки','M3 8H21M16 3L21 8L16 13M21 16H3M8 11L3 16L8 21'],[324,completed,'Подсказок принято','M3 12H17M11 6L17 12L11 18M21 5V19'],[600,guarded,'Отправок остановлено','M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6ZM8 12L11 15L16 9'],[898,null,'Экономия времени','M12 2A10 10 0 1 1 11.99 2M12 6V12L16 14']];
 for(const [x,n,label,d] of items){
  cap(x,d);
  if(n!==null)type(cardGroup(n),x+60,487,37,600,ink,'Unbounded',-1.5);
  else {let a=x+56;a+=type('≈',a,483,22,500,muted)+5;for(const [t,b] of parts)a+=type(String(t),a,485,b?30:19,600,ink,b?'Unbounded':'Golos Text',-.8)+(b?5:12);}
  type(label,x,528,19,500,muted,'Golos Text',-.25);
 }
 box(60,559,1080,1,0,line);
 type('github.com/Oxyg1/tolk',60,603,19,600,ink,'Golos Text',-.3);
 const tw=type((pro?'Tolk Pro v5':'Tolk Standard')+' работает локально',1140,603,18,500,muted,'Golos Text',-.2,'right');
 dot(1124-tw,597,5,mint);
 return canvas.toDataURL('image/png').split(',')[1];
}
