"""Bundle the trusted UI into Tolk.exe, with no model or external dependencies."""
import base64, json, re
from pathlib import Path
src = Path(__file__).resolve().parent/'ui'
fonts = src.parents[2]/'web-demo'/'assets'
def read(name):
    return (src/name).read_text('utf-8-sig')
def data(path,mime='image/webp'):
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
css=(fonts/'fonts.css').read_text('utf-8-sig')
css='\n'.join(re.findall(r'@font-face\s*\{[^}]*?(?:unbounded-600|unbounded-800|golos-text-[456]00)[^}]*?\}',css))
css=re.sub(r'\./fonts/([^\x27]+.woff2)',lambda m:data(fonts/'fonts'/m[1],'font/woff2'),css)
css+='\n'.join(read(n+'.css') for n in ('app','pages','polish','desktop'))
for i,name in enumerate(('day','night','fixedlight','fixeddark')):
    css=css.replace('@'+name,data(src/f'board{i}.webp'))
pic={p.stem:data(p) for p in sorted(src.glob('*.webp')) if not p.stem.startswith(('board','fix','layout'))}
for n in ('sun','moon'):
    pic[n]=data(src/(n+'.jpg'),'image/jpeg')
js='const icons='+read('icons.json')+',spots='+read('spots.json')+',photo='+json.dumps(pic)+';\n'
js+='\n'.join(read(f+'.js') for f in ('desktop','card','screens','phrases','app'))
html=read('app.html').replace('STYLE_BLOCK',css).replace('SCRIPT_BLOCK',js)
html+='\n<!-- Tabler icons\n'+read('tabler-LICENSE.txt')+'\n-->'
(src/'pearl.html').write_bytes(html.encode())

