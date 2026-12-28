"""Pearl regression checks with real models and a disposable profile. No global input."""
import json
import os
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch, MagicMock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'src'))
import app
from pearl_bridge import PearlBridge, checked


class PearlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile=tempfile.TemporaryDirectory()
        path=Path(cls.profile.name)
        cls.profile_path=path
        (path/'user_words.txt').write_text('спасибки\n',encoding='utf-8')
        (path/'config.json').write_text(json.dumps({'pause_ms':425,'rgb_enabled':False,
                                        'other_setting':'keep','pro_model':False}),encoding='utf-8')
        cls.patches=patch.multiple(app,DATA_DIR=path,CONFIG_PATH=path/'config.json',
            STATS_PATH=path/'stats.json',LOG_PATH=path/'debug.log', STARTUP_LNK=path/'unused.lnk',
            AUTORUN_VALUE='', AppGuard=MagicMock(),FloatingHUD=MagicMock(),KeyboardHook=MagicMock(),
            OpenRGBController=MagicMock(),SettingsWindow=MagicMock())
        cls.patches.start()
        cls.runtime=app.MakesSenseApp(start_minimized=True)
        cls.runtime.rgb.snapshot.return_value={}
        cls.bridge=PearlBridge(cls.runtime)

    @classmethod
    def tearDownClass(cls):
        cls.runtime.shutdown()
        cls.patches.stop()
        cls.profile.cleanup()

    def test_existing_profile(self):
        b=self.bridge
        data=b.state()['cfg']
        self.assertEqual(data['delay'],425)
        self.assertIn('спасибки',data['words'])
        self.assertFalse(data['rgb'])
        b.handle(dict(op='set',key='theme',value='dark'))
        cfg=app.load_config()
        self.assertEqual(cfg['pearl_theme'],'dark')
        self.assertEqual(cfg['other_setting'],'keep')
        self.assertFalse(cfg['rgb_enabled'])
        self.assertEqual(b.inspect('спасибки')['text'],'спасибки')
        self.assertEqual(b.inspect('спасибки',True)['text'],'спасибо')
        self.assertEqual(b.inspect('спасибки')['text'],'спасибки')

    def test_pure_preview(self):
        ru=self.runtime.ru
        ru.line='другой контекст'
        self.assertEqual(self.bridge.inspect('Првиет. Какдела? Я приду заврта!')['text'],
                         'Привет. Как дела? Я приду завтра!')
        self.assertEqual(self.bridge.inspect('🚀 Првиет!')['edits'][0]['start'],3)
        self.assertEqual(self.bridge.inspect('одеть куртку!')['text'],'надеть куртку!')
        self.assertEqual(self.bridge.inspect('Ghbdtn!')['text'],'Привет!')
        self.assertEqual(self.bridge.suggest('Доброе ','ru')['suggestion'],'утро')
        self.assertEqual(self.bridge.suggest('Приве','ru')['next'][0][0],'т')
        self.assertEqual(ru.line,'другой контекст')

    def test_controls(self):
        b=self.bridge
        b.handle(dict(op='set', key='count',value=1))
        self.assertEqual(self.runtime.rgb.prediction_count,1)
        b.handle(dict(op='set', key='enabled',value=False))
        self.assertEqual(b.inspect('првиет')['text'],'првиет')
        b.handle(dict(op='set', key='enabled',value=True))
        self.assertEqual(b.inspect('првиет')['text'],'привет')
        b.handle(dict(op='word',word='првиет',add=True))
        self.assertEqual(b.inspect('првиет')['text'],'првиет')
        b.handle(dict(op='word',word='првиет',add=False))
        self.assertEqual(b.inspect('првиет')['text'],'привет')
        self.assertEqual(self.runtime.en.find_fix('Tolk'),None)

    def test_validation(self):
        for name,value in [('theme','orange'),('delay',-1),('unknown',True),('rgb','true')]:
            with self.assertRaises(ValueError):
                checked(name,value)
        with self.assertRaises(ValueError):
            self.bridge.handle(dict(op='word',word='two words',add=True))

    def test_save_card(self):
        import base64, struct
        hdr = b'\x89PNG\r\n\x1a\n' + struct.pack('>I4sII5B', 13, b'IHDR', 2400, 1260, 8, 6, 0, 0, 0) + b'\x00'*4
        with patch('pearl_bridge.os.startfile') as opener:
            self.assertTrue(self.bridge.handle(dict(op='saveCard', png=base64.b64encode(hdr).decode())))
            opener.assert_called_once()
            saved = Path(opener.call_args.args[0])
            self.assertTrue(saved.is_file())
            self.assertEqual(saved.read_bytes(), hdr)
        for bad in ('not-base64!!!', base64.b64encode(b'not-a-png'*8).decode(),
                    base64.b64encode(hdr.replace(struct.pack('>II', 2400, 1260), struct.pack('>II', 100, 100))).decode()):
            with self.assertRaises(ValueError):
                self.bridge.handle(dict(op='saveCard', png=bad))

    def test_pro_installer(self):
        import hashlib, io, zipfile
        from updater import ProModelInstaller
        payload = b'TOLK_PRO_FAKE_WEIGHTS_1234567890'
        sha = hashlib.sha256(payload).hexdigest()
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('engine/ru_phrase_pro.bin', payload)
        zip_bytes = zbuf.getvalue()

        class FakeResp(io.BytesIO):
            headers = {'Content-Length': str(len(zip_bytes))}
            def geturl(self): return 'https://github.com/Oxyg1/tolk/releases/latest/download/Tolk-Pro-Model-v5.zip'
            def __enter__(self): return self
            def __exit__(self, *a): return False

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            got = []
            inst = ProModelInstaller(dest, fallback_url='', expected_sha256=sha, on_installed=lambda p: (got.append(p), True)[1])
            with patch('updater.urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
                inst._run()
            self.assertEqual(inst.snapshot()['state'], 'installed')
            self.assertEqual(got, [dest / 'ru_phrase_pro.bin'])
            self.assertEqual((dest / 'ru_phrase_pro.bin').read_bytes(), payload)
            self.assertFalse((dest / 'Tolk-Pro-Model-v5.part').exists())

            # Fallback from failing GitHub mirror to raw Hugging Face .bin mirror
            class RawResp(io.BytesIO):
                headers = {'Content-Length': str(len(payload))}
                def geturl(self): return 'https://huggingface.co/Pulse114/tolk-weights/resolve/main/ru_phrase_pro.bin'
                def __enter__(self): return self
                def __exit__(self, *a): return False
            fb = ProModelInstaller(dest / 'fb', expected_sha256=sha, on_installed=lambda p: True)
            with patch('updater.urllib.request.urlopen', side_effect=[TimeoutError('gh timeout'), RawResp(payload)]):
                fb._run()
            self.assertEqual(fb.snapshot()['state'], 'installed')
            self.assertEqual((dest / 'fb' / 'ru_phrase_pro.bin').read_bytes(), payload)

            bad = ProModelInstaller(dest / 'bad', fallback_url='', expected_sha256='0' * 64)
            with patch('updater.urllib.request.urlopen', return_value=FakeResp(zip_bytes)):
                bad._run()
            self.assertEqual(bad.snapshot()['state'], 'error')
            self.assertFalse((dest / 'bad' / 'ru_phrase_pro.bin').exists())

            untrusted = ProModelInstaller(dest / 'evil', url='http://evil.example/pro.zip', fallback_url='', expected_sha256=sha)
            untrusted._run()
            self.assertEqual(untrusted.snapshot()['state'], 'error')

    def test_typograph(self):
        from typograph import can_replace_dash, smart_quote
        b = self.bridge
        # Smart quotes + em-dash together with neural typo fix
        self.assertEqual(b.inspect('"Првиет" -- сказал он.')['text'], '«Привет» — сказал он.')
        # Double quotes in a row -> «»
        self.assertEqual(b.inspect('""')['text'], '«»')
        # Pure English / CLI code stays completely untouched
        self.assertEqual(b.inspect('git commit --amend -m "fix"')['text'], 'git commit --amend -m "fix"')
        # Triple hyphen stays untouched
        self.assertEqual(b.inspect('привет --- мир')['text'], 'привет --- мир')
        # Toggle off disables typograph cleanly
        b.handle(dict(op='set', key='typograph', value=False))
        self.assertEqual(b.inspect('"Привет" -- тест')['text'], '"Привет" -- тест')
        b.handle(dict(op='set', key='typograph', value=True))
        # Direct runtime helpers
        self.assertEqual(smart_quote(''), '«')
        self.assertEqual(smart_quote('«'), '»')
        self.assertEqual(smart_quote('а'), '»')
        self.assertTrue(can_replace_dash('привет -'))
        self.assertFalse(can_replace_dash('привет --'))
        self.assertFalse(can_replace_dash('flag-'))

    def test_clean_spawn_env(self):
        from updater import _clean_spawn_env
        app_root = Path(sys.executable).resolve().parent
        old_path = os.environ.get('PATH', '')
        old_meipass = os.environ.get('_MEIPASS')
        try:
            os.environ['_MEIPASS'] = str(app_root / '_internal')
            os.environ['PATH'] = os.pathsep.join([str(app_root / '_internal'), str(app_root), r'C:\Windows\System32'])
            cleaned = _clean_spawn_env()
            self.assertNotIn('_MEIPASS', cleaned)
            parts = [os.path.normcase(p) for p in cleaned['PATH'].split(os.pathsep)]
            self.assertNotIn(os.path.normcase(str(app_root / '_internal')), parts)
            self.assertIn(os.path.normcase(r'C:\Windows\System32'), parts)
        finally:
            os.environ['PATH'] = old_path
            if old_meipass is None:
                os.environ.pop('_MEIPASS', None)
            else:
                os.environ['_MEIPASS'] = old_meipass

    def test_layout_semicolon_and_memory_filter(self):
        from layout_switcher import LayoutSwitcher
        from personal_memory import PersonalMemory
        ls = LayoutSwitcher(self.runtime.ru, BASE / 'engine' / 'en_50k.txt', en_engine=self.runtime.en)
        for raw, expected in [('ghjljk;fq', 'продолжай'), ('Ghjljk;fq', 'Продолжай'),
                              ('GHJLJK:FQ', 'ПРОДОЛЖАЙ'), ('ghjljk;fq!', 'продолжай!'),
                              ('ghjljk;fq/', 'продолжай.'), ('ghjljk;fq?', 'продолжай,'),
                              ('(ghjljk;fq', '(продолжай')]:
            with self.subTest(raw=raw):
                sw = ls.check_en_to_ru(raw)
                self.assertIsNotNone(sw)
                self.assertEqual(sw['newWord'], expected)
        for keep in ('https://a.b', 'git', 'a/b'):
            self.assertIsNone(ls.check_en_to_ru(keep))
        # Verify VK_RETURN fixes final EN->RU word ('ghjljk;fq') and Russian typo ('сикнул') before Enter.
        rt = self.runtime
        rt._reset_context()
        rt.app_guard.is_ignored_app.return_value = False
        rt.app_guard.is_password_field.return_value = False
        scheduled = []
        with patch.object(rt, '_schedule', side_effect=lambda delay, fn, *args: scheduled.append((fn.__name__, args))), \
             patch.object(app, 'is_down', return_value=False), \
             patch.object(app, 'get_foreground_hwnd', return_value=0):
            rt._raw_token = 'ghjljk;fq'
            rt._lang = 'en'
            self.assertTrue(rt._on_keydown(app.VK_RETURN, 0))
            self.assertEqual(scheduled[-1], ('_apply_layout_switch', ('ghjljk;fq', 'продолжай', 'ru', '\n', False)))
            rt._reset_context()
            rt._lang = 'ru'
            rt.ru.line = 'тебе сикнул'
            rt._raw_token = 'сикнул'
            self.assertTrue(rt._on_keydown(app.VK_RETURN, 0))
            self.assertEqual(scheduled[-1][0], '_apply_fix')
            self.assertEqual(scheduled[-1][1][:2], ('сикнул', 'скинул'))
            self.assertEqual(scheduled[-1][1][3], '\n')
            # Verify smart punctuation attach after Space-triggered fix ('привет ' + '.' -> 'привет.').
            rt._reset_context()
            rt._lang = 'ru'
            rt.ru.line = 'привет '
            rt._last_fix = (app.time.monotonic(), 'првиет', 'привет', 'ru', False, ' ')
            with patch.object(app, 'vk_to_char', return_value='.'), \
                 patch.object(app, 'is_russian_layout', return_value=True):
                self.assertTrue(rt._on_keydown(0xBF, 0))
            self.assertEqual(scheduled[-1], ('_apply_punct_attach', ('.',)))
            self.assertEqual(rt.ru.line, 'привет.')
            # Verify EN-layout ';' is NOT attached right after an RU fix if layout isn't RU yet.
            rt._reset_context()
            rt._lang = 'ru'
            rt.ru.line = 'привет '
            rt._last_fix = (app.time.monotonic(), 'ghbdtn', 'привет', 'ru', True, ' ')
            prev_len = len(scheduled)
            with patch.object(app, 'vk_to_char', return_value=';'), \
                 patch.object(app, 'is_russian_layout', return_value=False):
                self.assertFalse(rt._on_keydown(0xBA, 0))
            self.assertEqual(len(scheduled), prev_len)
        with tempfile.TemporaryDirectory() as td:
            pm = PersonalMemory(Path(td) / 'pm.json')
            for w in ('привет', 'ввввввввввв', 'фффффффф', 'вцццццц'):
                pm.observe('', w)
            self.assertEqual(list(pm.words.keys()), ['привет'])


if __name__=='__main__':
    unittest.main()

