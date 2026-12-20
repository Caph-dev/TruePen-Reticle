# -*- coding: utf-8 -*-
import importlib.util
import os
import sys
import tempfile
import unittest
from types import ModuleType

MOD_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', 'python', 'gui', 'mods', 'mod_caphhh_truepen_reticle.py')
)


class _EventSlot(object):
    def __init__(self):
        self.handlers = []

    def __iadd__(self, fn):
        self.handlers.append(fn)
        return self

    def __isub__(self, fn):
        if fn in self.handlers:
            self.handlers.remove(fn)
        return self

    def fire(self, *args):
        for fn in list(self.handlers):
            fn(*args)


class _FakeAslainFullApi(object):
    def __init__(self):
        self.templates = []
        self.control_updates = []
        self.live_callbacks = {}
        self.onWindowOpened = _EventSlot()
        self.onWindowClosed = _EventSlot()

    def canOpenWindow(self):
        return True

    def setModTemplate(self, linkage, template, callback, buttonHandler=None):
        self.templates.append((linkage, template, callback, buttonHandler))
        return None

    def setControlValue(self, linkage, var_name, value):
        self.control_updates.append((linkage, var_name, value))

    def registerLiveSettingsChange(self, linkage, callback, fullsettings=False):
        self.live_callbacks[linkage] = callback

    def unregisterLiveSettingsChange(self, linkage, callback):
        self.live_callbacks.pop(linkage, None)


class _FakePreviewModel(object):
    def __init__(self):
        self.payloads = []

    def show(self, data):
        self.payloads.append(data)


class _FakeGamefaceNative(object):
    def __init__(self, owner):
        self.owner = owner
        self.bounds = None
        self.last_sample = None
        self.updates = []
        self.cleared = 0
        self.closed = False
        self.window = self

    def load(self):
        pass

    def update(self, text, hex_color):
        self.last_sample = (text, hex_color)
        self.updates.append(self.last_sample)
        self.bounds = (900, 560, 1020, 600)
        return True

    def clear_sample(self):
        self.last_sample = None
        self.bounds = None
        self.cleared += 1

    def close(self):
        self.closed = True


class GamefaceHudAndPreviewTests(unittest.TestCase):
    def _load_mod(self, aslain_api=None, client_lang='zh_cn'):
        tmpdir = tempfile.mkdtemp(prefix='tpr_gf_test_')
        orig_cwd = os.getcwd()
        os.chdir(tmpdir)
        self.addCleanup(os.chdir, orig_cwd)

        injected = {}

        def inject(name, module):
            injected[name] = sys.modules.get(name)
            sys.modules[name] = module

        def restore():
            for name, prev in injected.items():
                if prev is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = prev

        self.addCleanup(restore)

        helpers_mod = ModuleType('helpers')
        helpers_mod.getLanguageCode = lambda: client_lang
        helpers_mod.getClientLanguage = lambda: client_lang
        inject('helpers', helpers_mod)

        gui_pkg = ModuleType('gui')
        gui_pkg.__path__ = []
        inject('gui', gui_pkg)

        if aslain_api is not None:
            aslain_mod = ModuleType('gui.aslainMenu')
            aslain_mod.g_modsSettingsApi = aslain_api
            aslain_mod.templates = object()
            inject('gui.aslainMenu', aslain_mod)

        spec = importlib.util.spec_from_file_location('mod_tpr_gf_test', MOD_PATH)
        mod = importlib.util.module_from_spec(spec)
        inject('mod_tpr_gf_test', mod)
        spec.loader.exec_module(mod)
        self.addCleanup(mod.fini)
        return mod

    def test_aslain_live_preview_4_columns_and_live_draft_stream(self):
        api = _FakeAslainFullApi()
        mod = self._load_mod(aslain_api=api, client_lang='zh_cn')

        self.assertIsNotNone(mod._MENU_PREVIEW)
        self.assertIn(mod.MOD_ID, api.live_callbacks)
        self.assertEqual(len(api.templates), 1)
        _linkage, tpl, _cb, btn_cb = api.templates[0]

        # 4-column Aslain layout: column1 = Image preview + preview_demo, column3/4 = 4 tabs
        self.assertIn('column3', tpl)
        self.assertIn('column4', tpl)
        self.assertEqual(tpl['column1'][0]['type'], 'Image')
        self.assertEqual(tpl['column1'][0]['height'], 216)
        self.assertEqual(tpl['column1'][0]['source'], 'coui://gui/gameface/mods/caphhhTpr/preview.png')
        self.assertEqual(tpl['column1'][1]['varName'], 'preview_demo')

        # Mount fake preview model when Aslain window opens
        fake_model = _FakePreviewModel()
        mod._mount_preview_model = lambda: fake_model
        api.onWindowOpened.fire()
        self.assertEqual(len(fake_model.payloads), 1)
        first = fake_model.payloads[0]
        self.assertEqual(first['lang'], 'zh_cn')
        self.assertEqual(first['reticleStyle'], mod.SETTINGS['reticle_style'])
        self.assertTrue(first['reticleStyleLabel'])
        self.assertIn('vanillaGunTagType', first)
        self.assertEqual(first['reticleThickness'], 2)
        self.assertTrue(first['reticleOutline'])
        self.assertEqual(len(first['reticleIdleColor']), 3)
        self.assertEqual(len(first['tier5Colors']), 5)
        self.assertEqual(first['showText'], mod.SETTINGS['show_probability_text'])

        # Live settings change streams updated draft immediately (including float StepSlider index for text_font_size)
        api.live_callbacks[mod.MOD_ID](mod.MOD_ID, {
            'reticle_style': 3,  # 'vector_circle'
            'reticle_size': 1.4,
            'reticle_thickness': 3,
            'reticle_outline': False,
            'show_probability_text': True,
            'text_backplate': True,
            'indicator_style': 3,  # 'percent_dots'
            'text_font_size': 7.0,  # index 7 -> 28px
            'alpha_by_tier': True,
            'tier_high': 85,
        })
        self.assertEqual(len(fake_model.payloads), 2)
        second = fake_model.payloads[-1]
        self.assertEqual(second['reticleStyle'], 'vector_circle')
        self.assertAlmostEqual(second['reticleSize'], 1.4)
        self.assertEqual(second['reticleThickness'], 3)
        self.assertFalse(second['reticleOutline'])
        self.assertTrue(second['showText'])
        self.assertTrue(second['backplate'])
        self.assertFalse(mod.SETTINGS['text_backplate'])
        self.assertEqual(second['indicatorStyle'], 'percent_dots')
        self.assertEqual(second['fontSize'], 28)
        self.assertTrue(second['alphaByTier'])
        self.assertEqual(second['tierHigh'], 85)

        # Direct pixel value (e.g. from reset_defaults) stays 16px instead of clamping to max index
        self.assertEqual(mod.normalize_settings_payload({'text_font_size': 16})['text_font_size'], 16)
        self.assertEqual(mod.normalize_settings_payload({'text_font_size': 4.0})['text_font_size'], 20)

        # Clicking 4-cutoff preset updates status note, live draft thresholds & tierNames immediately
        btn_cb(mod.MOD_ID, 'tier5_presets', None, 'aggressive')
        agg = fake_model.payloads[-1]
        self.assertEqual(agg['status'], '已更新预览')
        self.assertEqual((agg['tierHigh'], agg['tierGood'], agg['tierMid'], agg['tierLow']), (80, 55, 30, 10))
        self.assertEqual(len(agg['tierNames']), 5)

        # Closing window clears draft/model cleanly
        api.onWindowClosed.fire()
        self.assertIsNone(mod._MENU_PREVIEW.model)

        # fini() detaches live callbacks
        mod.fini()
        self.assertNotIn(mod.MOD_ID, api.live_callbacks)

    def test_switching_symbol_previews_preserves_existing_style_indices(self):
        api = _FakeAslainFullApi()
        mod = self._load_mod(aslain_api=api)
        model = _FakePreviewModel()
        mod._mount_preview_model = lambda: model
        api.onWindowOpened.fire()
        for index, style, mark in ((2, 'symbols', '××'), (4, 'chevrons', '∨∨'), (3, 'percent_dots', None)):
            api.live_callbacks[mod.MOD_ID](mod.MOD_ID, {'indicator_style': index})
            preview = model.payloads[-1]
            self.assertEqual(preview['indicatorStyle'], style)
            if mark is None:
                self.assertIsNone(preview['tierSymbols'])
            else:
                self.assertEqual(preview['tierSymbols']['tier1'], mark)
                self.assertEqual(preview['tierSymbols']['zero'], '⊘')

    def test_backplate_toggle_republishes_layout_for_unchanged_shot(self):
        mod = self._load_mod()
        mod.BigWorld = type('Screen', (), {'screenWidth': lambda: 1920, 'screenHeight': lambda: 1080})
        mod.SETTINGS.update(text_backplate=False, text_alpha=0.75, alpha_by_tier=True)
        frames = []
        hud = mod._GamefaceProbHud.__new__(mod._GamefaceProbHud)
        hud.deadline = hud.last_layout = hud.last_sample = None
        hud.bounds = (900, 560, 1020, 600)
        hud.scale = type('Scale', (), {'get': lambda: 1})
        hud.model = type('Model', (), {'publish': lambda layout, shot: frames.append((layout, shot))})
        for enabled in (False, True, True, False):
            mod.SETTINGS['text_backplate'] = enabled
            hud.update('5%', '#D62872')
        self.assertEqual([layout['backplate'] for layout, shot in frames], [False, True, False])
        self.assertEqual([layout['alpha'] for layout, shot in frames], [0.75] * 3)

    def test_battle_gameface_hud_render_hit_bounds_and_fallback(self):
        mod = self._load_mod(aslain_api=None, client_lang='en')
        mod.BigWorld = type('FakeBW', (object,), {'screenWidth': staticmethod(lambda: 1920), 'screenHeight': staticmethod(lambda: 1080)})
        mod.SETTINGS['show_probability_text'] = True
        mod.SETTINGS['indicator_style'] = 'percent_dots'
        mod.SETTINGS['show_armor_details'] = True

        created = []

        def fake_ctor(owner):
            inst = _FakeGamefaceNative(owner)
            created.append(inst)
            return inst

        mod._GamefaceProbHud = fake_ctor

        sample = mod.ShotProbabilitySample()
        sample.outcome = 'main_armor'
        sample.probability = 0.923
        sample.penetration_armor = 300.0
        sample.full_pp = 340.0

        mod.RENDERER.update(sample, (24, 255, 64), tier_label='tier5')
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0].updates[-1], ('92% (300/340) ●●●●●', '#18FF40'))
        self.assertTrue(mod.RENDERER.is_point_over_hud(950, 580))
        self.assertFalse(mod.RENDERER.is_point_over_hud(200, 200))

        # Hide clears Gameface sample without destroying window
        mod.RENDERER.hide()
        self.assertEqual(created[0].cleared, 1)
        self.assertFalse(created[0].closed)

        # Fallback marks failed and closes native window
        mod.RENDERER.fallback('simulated error')
        self.assertTrue(mod.RENDERER.failed)
        self.assertTrue(created[0].closed)


if __name__ == '__main__':
    unittest.main()
