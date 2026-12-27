"""Local IPC for the Pearl window. No socket, browser server or second model."""
import base64
import ctypes
import json
import os
import re
import struct
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from layout_switcher import LayoutSwitcher
from ru_engine_native import NativeEnglishEngine, NativeRussianEngine, SECRET_RE, _norm, is_living_ru_word
from stats_card import estimate_saved, format_saved_time, render_stats_card
from typograph import should_preview_typograph, transform_gap

CHILD = '--pearl-child' in sys.argv and bool(os.environ.get('TOLK_PARENT'))
SELF_TEST = CHILD and '--self-test' in sys.argv
KEYS = dict(theme='pearl_theme', motion='pearl_motion', compact='pearl_compact',
            count='rgb_count', autofix='autofix', hints='autocomplete', layout='layout_switch',
            grammar='grammar_fix', eyo='eyo_fikator', typograph='typograph', multiWord='multi_word', remember='remember_reverts',
            guard='guard', rgb='rgb_enabled', opacity='hud_alpha', delay='pause_ms',
            enabled='enabled', memory='personal_memory', appGuard='app_guard', tone='tone_guard',
            pro='pro_model', ru='ru_enabled', en='en_enabled', hud='hud', position='hud_position',
            ttl='hud_ttl_ms', hold='guard_hold_sec', updates='auto_check_updates', log='debug_log_to_disk')
LIMITS = {'count':(1,3),'opacity':(65,100),'delay':(150,900),'ttl':(1500,8000),'hold':(1,8)}
ENUMS = {'theme':('light','dark','system'),'position':('caret','top_center','bottom_right')}
TOKENS = re.compile(r'https?://\S+|www\.\S+|[\w+.-]+@[\w.-]+|(?:[\w-]+\.)+(?:com|net|org|io|ru|рф|dev|app|me|ai|co)\b(?:/\S*)?|[@#]\w+|\w+(?:[-’' + "'" + r']\w+)*', re.I)
WORD = re.compile('[a-zа-яё]+(?:-[a-zа-яё]+)*', re.I)


def checked(name, val):
    if name in LIMITS:
        lo, hi = LIMITS[name]
        if type(val) not in (int,float) or not lo <= val <= hi:
            raise ValueError(name)
        return val / 100 if name == 'opacity' else float(val) if name == 'hold' else int(val)
    if name in ENUMS and val in ENUMS[name]:
        return val
    if name not in ENUMS and type(val) is bool and (name in KEYS or name=='autostart'):
        return val
    raise ValueError(name)


class PearlBridge:
    def __init__(self, app):
        self.app = app
        self.hwnd = 0
        self.legacy = '--classic' in sys.argv
        self._out_lock = threading.Lock()
        self._last = {}
        self._words = None
        self._buf = ctypes.create_string_buffer(1024)
        self._preview = app.ru._dll.ms_pearl_preview
        self._preview.argtypes = [ctypes.c_void_p,ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_int]
        self._preview.restype = ctypes.c_int

    def send(self, obj):
        line = json.dumps(obj, ensure_ascii=True, separators=(',',':')) + '\n'
        with self._out_lock:
            sys.stdout.buffer.write(line.encode('ascii'))
            sys.stdout.buffer.flush()

    def open(self, root):
        if self.legacy:
            self.app.settings_ui.open(root)
        else:
            self.send({'event':'open'})

    def start(self):
        threading.Thread(target=self.listen, name='pearl-commands', daemon=True).start()

    def listen(self):
        try:
            for raw in os.fdopen(os.dup(sys.stdin.fileno()),'rb'):
                req = {}
                try:
                    req = json.loads(raw)
                    op = req['op']
                    if op == 'tested' and SELF_TEST:
                        return int(req['code'])
                    if op == 'window':
                        self.hwnd = int(req['handle'])
                        self._last.clear()
                        self._words = None
                        continue
                    if op == 'classic':
                        if not SELF_TEST:
                            self.legacy = True
                            self.hwnd = 0
                            self.app.hud.open_settings()
                        continue
                    body = self.handle(req)
                    reply = {'result':body}
                except Exception:
                    reply = {'error':'Не удалось выполнить действие. Проверьте настройки Tolk.'}
                self.send(dict(reply,id=req.get('id'),generation=req.get('generation')))
        except (BrokenPipeError, OSError):
            pass
        if not SELF_TEST:
            self.app.shutdown()
        return 24

    def words(self):
        path = self.app.ru.user_path
        try:
            st = path.stat()
            stamp = (st.st_size, st.st_mtime_ns)
        except FileNotFoundError:
            stamp = None
        if not self._words or self._words[0]!=stamp:
            items = self.app.ru.get_user_words()
            self._words = (stamp,items,{_norm(w) for w in items})
            self._last.clear()
        return self._words

    def state(self):
        a = self.app
        cfg = {k:a.cfg[key] for k,key in KEYS.items()}
        cfg['opacity'] = round(100*cfg['opacity'])
        cfg['autostart'] = a.is_autostart_enabled()
        cfg['pro'] = bool(a.ru.pro_active)
        cfg['words'] = self.words()[1]
        stats = dict(a.stats)
        sec, keys = estimate_saved(stats)
        rgb = a.rgb.snapshot()
        upd = a.updater.snapshot()
        pi = a.pro_installer.snapshot() if getattr(a, 'pro_installer', None) else {'state':'idle','progress':0,'message':''}
        return dict(cfg=cfg,stats=stats,saved=format_saved_time(sec),keys=keys,
                    device=rgb.get('device') or rgb.get('status') or 'Нет подключения',
                    connected=bool(rgb.get('connected')),available=a.ru.pro_available,
                    proInstall=pi,
                    update={k:upd.get(k,'') for k in ('version','state','message','latest_tag')})

    def suggest(self, text, lang):
        a = self.app
        empty = dict(suggestion='', next=[])
        if not text or not a.cfg['enabled'] or not a.cfg[lang+'_enabled']:
            return empty
        match = re.search('[a-zа-яё]+$',text,re.I)
        word = match[0] if match else ''
        ru = a.ru
        fn = ru._dll.ms_complete if lang=='ru' else ru._dll.ms_en_complete
        with ru._lock:
            n = fn(ru._ptr,text.encode(),word.encode(),self._buf,len(self._buf))
        if n<=0:
            return empty
        parts = self._buf.value.decode().split('|')
        if len(parts)<4:
            return empty
        nxt = [(s.split(':')[0],int(s.split(':')[1])) for s in parts[3].split(',') if ':' in s]
        return dict(suggestion=parts[1] if a.cfg['autocomplete'] else '',next=nxt)

    def fix(self, prefix, raw, ignore):
        a = self.app
        cfg = a.cfg
        ru = a.ru
        russian = bool(re.fullmatch('[а-яё]+',raw,re.I))
        if not cfg['ru_enabled' if russian else 'en_enabled']:
            return raw,False
        if cfg['layout_switch']:
            f = a.layout.check_ru_to_en_priority(raw) if russian else a.layout.check_en_to_ru(raw)
            if f:
                return f['newWord'],True
        if not cfg['autofix']:
            return raw,False
        if not russian:
            fx = a.en.find_fix(raw,prefix)
            return (fx['newWord'] if fx else raw),False
        low = _norm(raw)
        if not ignore and (low in ru._session_ignored or is_living_ru_word(low) or
                           (ru.memory and ru.memory.is_known_personal(low))):
            return raw,False
        n = self._preview(ru._ptr,prefix.encode(),raw.encode(),int(ignore),self._buf,len(self._buf))
        return (self._buf.value.decode() if n>0 else raw),False

    def inspect(self, source, ignore=False):
        a = self.app
        _,_,words = self.words()
        result, edits, prev, end = '', [], None, 0
        memo = {}
        last = self._last.get(ignore,{})
        use_typo = bool(a.cfg['enabled'] and a.cfg.get('ru_enabled', True) and a.cfg.get('typograph', True) and should_preview_typograph(source))
        def push_gap(gap_start, gap_end):
            nonlocal result
            gap = source[gap_start:gap_end]
            if not gap:
                return
            if use_typo and ('"' in gap or '--' in gap):
                nxt = source[gap_end:gap_end+1]
                new_gap, g_edits = transform_gap(gap, gap_start, len(result), result[-1] if result else '', nxt)
                edits.extend(g_edits)
                result += new_gap
            else:
                result += gap
        if a.cfg['enabled']:
            for m in TOKENS.finditer(source):
                raw = m[0]
                push_gap(end, m.start())
                end = m.end()
                if (not re.fullmatch('[a-z]+|[а-яё]+',raw,re.I) or len(raw)>48 or
                    (not ignore and _norm(raw) in words) or raw.lower()=='tolk' or
                    (raw.isupper() and len(raw)<=6) or re.search('[а-яёa-z][А-ЯЁA-Z]',raw)):
                    result += raw
                    prev = None
                    continue
                key = (result,raw)
                with a.ru._lock:
                    word,layout = last[key] if key in last else self.fix(result,raw,ignore)
                    memo[key] = (word,layout)
                    if raw.isupper() and len(raw)>1:
                        word = word.upper()
                    elif raw.istitle():
                        word = word[:1].upper()+word[1:]
                    if prev and a.cfg['ru_enabled'] and re.fullmatch('[а-яё]+',word,re.I):
                        pair = a.ru._check_post_pair(word,word,preview_line=result+word)
                        if pair and pair['oldWord']==result[prev['out']:]+word:
                            changed = pair['newWord'][:-len(word)].rstrip()
                            if edits and edits[-1] is prev:
                                edits.pop()
                            prev['word'] = changed
                            if changed != prev['raw']:
                                edits.append(prev)
                            result = result[:prev['out']]+pair['newWord'][:-len(word)]
                prev = dict(start=m.start(),out=len(result),raw=raw,word=word,layout=layout)
                if word!=raw:
                    edits.append(prev)
                result += word
        self._last[ignore] = memo
        push_gap(end, len(source))
        # WebView selection indexes are UTF-16 code units.
        for e in edits:
            e['start'] = len(source[:e['start']].encode('utf-16-le'))//2
            e['out'] = len(result[:e['out']].encode('utf-16-le'))//2
        return dict(source=source,text=result,edits=edits)

    def handle(self, req):
        a = self.app
        op = req['op']
        if op=='state':
            return self.state()
        if op in ('preview','suggest','guard'):
            text = req['text']
            if not isinstance(text,str) or len(text)>400 or '\x00' in text:
                raise ValueError()
            if op=='guard':
                return bool(a.cfg['guard'] and SECRET_RE.search(text))
            if op=='suggest':
                return self.suggest(text,'en' if req.get('lang')=='en' else 'ru')
            return self.inspect(text,req.get('ignore') is True)
        if op=='set':
            name = req['key']
            value = checked(name,req['value'])
            if SELF_TEST and name not in ('theme','compact','enabled','count','delay'):
                raise ValueError()
            if name=='autostart':
                a.set_autostart(value)
            else:
                if name=='pro' and value and not a.ru.pro_available:
                    raise ValueError()
                a.update_setting(KEYS[name],value)
            self._last.clear()
            return True
        if op=='word':
            word = req['word'].strip()
            if req['add'] is True:
                if len(word)>42 or not WORD.fullmatch(word):
                    raise ValueError()
                a.ru.learn_word(word)
            elif req['add'] is False and word in a.ru.get_user_words():
                a.ru.remove_user_word(word)
            else:
                raise ValueError()
            self._words = None
            if (_norm(word) in self.words()[2])!=req['add']:
                raise OSError()
            return self.words()[1]
        if op=='saveCard':
            png_b64 = req.get('png')
            if not isinstance(png_b64,str) or len(png_b64)>8_000_000:
                raise ValueError()
            raw = base64.b64decode(png_b64,validate=True)
            if len(raw)<32 or len(raw)>6_000_000 or raw[:8]!=b'\x89PNG\r\n\x1a\n':
                raise ValueError()
            if raw[12:16]!=b'IHDR' or struct.unpack('>II',raw[16:24])!=(2400,1260):
                raise ValueError()
            if SELF_TEST:
                return True
            cards = a.data_dir/'cards'
            cards.mkdir(parents=True,exist_ok=True)
            dest = cards/datetime.now().strftime('tolk-stats-%Y%m%d-%H%M%S.png')
            tmp = dest.with_suffix('.tmp')
            tmp.write_bytes(raw)
            os.replace(tmp,dest)
            os.startfile(str(dest))
            return True
        if op!='action' or SELF_TEST:
            raise ValueError()
        name = req['name']
        if name=='card':
            dest = a.data_dir/'cards'/datetime.now().strftime('tolk-stats-%Y%m%d-%H%M%S.png')
            label = 'Tolk Pro v5' if a.ru.pro_active else 'Tolk Standard'
            os.startfile(str(render_stats_card(dict(a.stats),dest,model_label=label+' · Rust AVX2')))
        elif name=='folder':
            os.startfile(str(a.data_dir))
        elif name=='reconnect':
            threading.Thread(target=a.rgb.connect_once,daemon=True).start()
        elif name=='rgbDemo':
            if a.cfg['rgb_enabled']:
                a.rgb.set_next_predictions([('т',94),('д',4),('з',1)],lang='ru')
        elif name=='memoryClear':
            a.memory.clear()
            self._last.clear()
        else:
            {'hud':a.preview_hud,'context':a.reset_context_manual,'updates':a.check_updates_manual,
             'install':a.install_update,'installPro':a.install_pro_model,'quit':a.shutdown}[name]()
        return True


def smoke_test(base, defaults, version):
    """Real DLL/UI, no desktop input, autostart, tray, profile or physical devices."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg = dict(defaults)
        ru = NativeRussianEngine(base/'engine',user_path=Path(tmp)/'words.txt')
        ru.set_options(eyo=True,grammar=True,multi_word=True)
        en = NativeEnglishEngine(ru)
        a = SimpleNamespace(ru=ru,en=en,cfg=cfg,stats={},is_autostart_enabled=lambda:False,
              rgb=SimpleNamespace(snapshot=lambda:{}),updater=SimpleNamespace(snapshot=lambda:dict(version=version)),
              layout=LayoutSwitcher(ru,base/'engine'/'en_50k.txt',en_engine=en),update_setting=cfg.__setitem__)
        bridge = PearlBridge(a)
        bridge.open(None)
        return bridge.listen()

