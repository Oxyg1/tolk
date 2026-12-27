// From the repo root: python native/pearl/bundle.py && node docs/marketing/source/render.cjs
// Needs Node 20+, Playwright, Chrome and ffmpeg on PATH. Optional filters: covers, ui, typo, layout, tab, context, guard.
const fs = require('node:fs')
const path = require('node:path')
const { spawn, execFileSync } = require('node:child_process')
const { once } = require('node:events')
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright')
const ui = 'native/pearl/ui/'
const assets = 'docs/assets/'
const select = key => process.argv.length < 3 || process.argv.slice(2).includes(key)
const read = file => fs.readFileSync(file, 'utf8')
function png(file,input){
  execFileSync('ffmpeg',['-v','error','-y','-i','pipe:0','-frames:v','1','-pix_fmt','rgb24','-compression_level','9','-pred','mixed',file],{input})
}
const write = (file,url) => png(file,Buffer.from(url.split(',')[1],'base64'))

async function exportGif(page, name, frames) {
  const dst = assets+'demo-'+name+'.gif'
  const filter = 'split[a][b];[a]palettegen=reserve_transparent=1[p];[b][p]paletteuse=dither=none:diff_mode=rectangle'
  const ff = spawn('ffmpeg',['-v','error','-y','-threads','2','-f','image2pipe','-framerate','20','-i','pipe:0','-filter_complex',filter,'-loop','0',dst],{stdio:['pipe','ignore','inherit']})
  const done = once(ff,'close')
  try {
    let last, buf
    for (let i=0;i<frames;i++) {
      const t=await page.evaluate(([n,f])=>sample(n,f),[name,i])
      const sig=JSON.stringify(t)
      if (sig!==last) {
        const url=await page.evaluate(arg=>frame(arg),t)
        buf=Buffer.from(url.split(',')[1],'base64')
        last=sig
      }
      if (!ff.stdin.write(buf)) await once(ff.stdin,'drain')
    }
  } finally {ff.stdin.end()}
  if ((await done)[0]!==0) throw Error('ffmpeg failed on '+name)
  console.log(dst,fs.statSync(dst).size)
}

// Capture the shipped HTML/CSS with a deterministic desktop state, never a user's session.
async function shot(browser, theme) {
  const p=await browser.newPage({offline:true,viewport:{width:1090,height:695},deviceScaleFactor:1.5})
  const errors=[]
  p.on('pageerror', e=>errors.push(String(e)))
  await p.addInitScript(theme=>{
    window.ipc={postMessage(raw){
      const {id,op,text}=JSON.parse(raw)
      if (!id) return
      const result=op==='state'?{
        cfg:{enabled:true,theme,words:[],motion:false,ru:true,en:true,pro:false},
        available:true,stats:{fixed:0,completed:0,switched:0,guarded:0},update:{state:'idle'},device:'CPU'
      }:op==='preview'?{source:text,text:'Увидимся завтра',edits:text.trim().endsWith('завтра')?[]:[{raw:'заврта',word:'завтра',start:9,out:9}]}:{next:[]}
      queueMicrotask(()=>window.receive({id,result}))
    }}
  },theme)
  await p.goto(require('node:url').pathToFileURL(path.resolve(ui+'pearl.html')).href)
  await p.evaluate(()=>document.fonts.ready)
  await p.waitForTimeout(350)
  if (theme==='dark') {
    await p.locator('#space').click()
    await p.locator('#entry').evaluate(node=>node.blur())
    await p.mouse.move(0,0)
    await p.waitForTimeout(500)
  }
  if(errors.length) throw Error(errors.join('\n'))
  png(assets+'pearl-'+theme+'.png',await p.screenshot())
  await p.close()
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome'})
  try{
    const p=await browser.newPage({offline:true})
    const fonts=read(ui+'pearl.html').match(/@font-face\s*{[^}]+}/g).join('\n')
    await p.setContent('<style>'+fonts+'</style>')
    await p.addScriptTag({path:path.join(__dirname,'art.js')})
    const images={}
    for(const key of ['board0','board1','keys110','keys111'])
      images[key]='data:image/webp;base64,'+fs.readFileSync(ui+key+'.webp').toString('base64')
    await p.evaluate(data=>loadArt(data),{images,spots:JSON.parse(read(ui+'spots.json'))})
    if(select('covers')) {
      for (const en of [false,true]) {
        for(const dark of [false,true]){
          const file='cover-'+(en?'en':'ru')+(dark?'-dark':'')+'.png'
          write(assets+file,await p.evaluate(arg=>cover(arg),{en,dark}))
        }
        write(assets+(en?'card-mintu-en':'card-mintu')+'.png',await p.evaluate(en=>diagram(en),en))
      }
      write('docs/marketing/social-preview-1280x640.png',await p.evaluate(()=>cover({social:true})))
    }
    if(select('ui'))for(const theme of ['light','dark'])await shot(browser,theme)
    for (const [name,n] of Object.entries({typo:128,layout:100,tab:98,context:142,guard:100}))
      if(select(name))await exportGif(p,name,n)
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
