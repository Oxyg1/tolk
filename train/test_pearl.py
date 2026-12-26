"""Pearl regression checks with real models and a disposable profile. No global input."""
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch, MagicMock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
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
            AppGuard=MagicMock(),FloatingHUD=MagicMock(),KeyboardHook=MagicMock(),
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


if __name__=='__main__':
    unittest.main()

