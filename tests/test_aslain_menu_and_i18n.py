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


class _FakeAslainApi(object):
    def __init__(self, can_open=True, saved=None):
        self._can_open = can_open
        self._saved = saved
        self.templates = []
        self.control_updates = []

    def canOpenWindow(self):
        return self._can_open

    def setModTemplate(self, linkage, template, callback, buttonHandler=None):
        self.templates.append((linkage, template, callback, buttonHandler))
        return self._saved

    def setControlValue(self, linkage, var_name, value):
        self.control_updates.append((linkage, var_name, value))


class _FakeLegacyApi(object):
    def __init__(self):
        self.templates = []

    def getModSettings(self, linkage, template):
        return None

    def setModTemplate(self, linkage, template, callback):
        self.templates.append((linkage, template, callback))
        return None


class AslainMenuAndI18nTests(unittest.TestCase):
    def _load_mod(self, client_lang='zh_cn', aslain_api=None, legacy_api=None):
        tmpdir = tempfile.mkdtemp(prefix='tpr_aslain_test_')
        orig_cwd = os.getcwd()
        os.chdir(tmpdir)
        self.addCleanup(os.chdir, orig_cwd)

        injected = {}

        def inject(name, module):
            injected[name] = sys.modules.get(name)
            sys.modules[name] = module

        def restore_modules():
            for name, prev in injected.items():
                if prev is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = prev

        self.addCleanup(restore_modules)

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

        if legacy_api is not None:
            legacy_mod = ModuleType('gui.modsSettingsApi')
            legacy_mod.g_modsSettingsApi = legacy_api
            legacy_mod.templates = object()
            inject('gui.modsSettingsApi', legacy_mod)

        spec = importlib.util.spec_from_file_location('mod_tpr_aslain_test', MOD_PATH)
        mod = importlib.util.module_from_spec(spec)
        inject('mod_tpr_aslain_test', mod)
        spec.loader.exec_module(mod)
        self.addCleanup(mod.fini)
        return mod

    def test_localization_en_and_zh_cn_key_parity(self):
        mod = self._load_mod(client_lang='en')
        self.assertEqual(mod._LANGUAGE_CODES, ('auto', 'en', 'zh_cn'))
        self.assertEqual(set(mod._LOCALIZATION.keys()), set(['en', 'zh_cn']))
        self.assertEqual(
            set(mod._LOCALIZATION['en'].keys()),
            set(mod._LOCALIZATION['zh_cn'].keys()),
        )

    def test_client_language_detection_cn_and_en(self):
        mod_cn = self._load_mod(client_lang='cn')
        self.assertEqual(mod_cn._resolve_language_code('auto'), 'zh_cn')
        self.assertEqual(mod_cn._TEXT['mod_name'], '精算击穿准星')

        mod_zh = self._load_mod(client_lang='zh-CN')
        self.assertEqual(mod_zh._resolve_language_code('auto'), 'zh_cn')

        mod_en = self._load_mod(client_lang='en')
        self.assertEqual(mod_en._resolve_language_code('auto'), 'en')
        self.assertEqual(mod_en._TEXT['mod_name'], 'TruePen Reticle')

    def test_aslain_mod_menu_4_tabs_and_button_handler(self):
        api = _FakeAslainApi(can_open=True)
        mod = self._load_mod(client_lang='zh_cn', aslain_api=api)

        self.assertTrue(mod._using_aslain)
        self.assertEqual(len(api.templates), 1)
        linkage, tpl, cb, btn_cb = api.templates[0]
        self.assertEqual(linkage, mod.MOD_ID)
        self.assertIs(cb, mod.on_settings_changed)
        self.assertIs(btn_cb, mod.on_menu_button_clicked)
        self.assertEqual(tpl['modDisplayName'], '精算击穿准星')
        self.assertEqual(tpl['modAuthor'], 'Caph-dev')
        self.assertEqual(tpl['modVersion'], mod.MOD_VERSION)

        tabs = set(c.get('tab') for c in (tpl['column1'] + tpl['column2']))
        self.assertEqual(tabs, set(['准星配色', '概率阈值', '自定义 5 档色', '指示器/文字', '方案图鉴']))
        reticle_by_var = dict((c.get('varName'), c) for c in (tpl['column1'] + tpl['column2']) if c.get('tab') == '准星配色' and c.get('varName'))
        self.assertIn('reticle_style', reticle_by_var)
        self.assertEqual(mod.RETICLE_STYLE_OPTIONS[reticle_by_var['reticle_style']['value']], mod.SETTINGS['reticle_style'])
        for vkey in ('reticle_size', 'reticle_thickness', 'reticle_outline', 'reticle_idle_color'):
            self.assertEqual(reticle_by_var[vkey]['masterVarName'], 'reticle_style')
            self.assertEqual(reticle_by_var[vkey]['masterValue'], [0, 1, 2, 3, 4])
            self.assertIs(reticle_by_var[vkey]['gateHides'], True)
        threshold_items = [c for c in (tpl['column1'] + tpl['column2']) if c.get('tab') == '概率阈值']
        self.assertTrue(all(c.get('masterVarName') == 'color_mode' and c.get('gateHides') is True for c in threshold_items))
        by_var = dict((c.get('varName'), c) for c in threshold_items if c.get('varName'))
        self.assertEqual(by_var['tier_high']['masterValue'], [0, 2])
        self.assertEqual(by_var['tier5_presets']['masterValue'], [0, 2])
        self.assertEqual(by_var['green_threshold']['masterValue'], 1)
        self.assertEqual(by_var['tier3_presets']['masterValue'], 1)
        self.assertEqual(len([c for c in tpl['column2'] if c.get('tab') == '概率阈值']), 0)
        guide_imgs = [c for c in (tpl['column1'] + tpl['column2']) if c.get('type') == 'Image']
        self.assertEqual(len(guide_imgs), 3)
        self.assertEqual(
            set(c['source'] for c in guide_imgs),
            set([
                'coui://gui/gameface/mods/caphhhTpr/guide_palettes_zh.png',
                'coui://gui/gameface/mods/caphhhTpr/guide_thresholds_zh.png',
                'coui://gui/gameface/mods/caphhhTpr/guide_modes_zh.png',
            ]),
        )

        # Ensure removed quick_presets row is absent
        self.assertNotIn('quick_presets', [c.get('varName') for c in (tpl['column1'] + tpl['column2'])])

        # Clicking 5-tier conservative preset
        api.control_updates[:] = []
        btn_cb(mod.MOD_ID, 'tier5_presets', None, 'conservative')
        updated_5 = dict((k, v) for _, k, v in api.control_updates)
        self.assertEqual(updated_5['tier_high'], 95)
        self.assertEqual(updated_5['tier_good'], 75)
        self.assertEqual(updated_5['tier_mid'], 45)
        self.assertEqual(updated_5['tier_low'], 15)

        # Clicking reset_custom_colors clears overrides
        api.control_updates[:] = []
        btn_cb(mod.MOD_ID, 'reset_custom_colors', None, 'reset_custom_colors')
        updated_c = dict((k, v) for _, k, v in api.control_updates)
        self.assertIs(updated_c['custom_tier_colors'], False)
        self.assertEqual(updated_c['tier5_color_5'], 0)

        # Clicking 3-tier 80/20 preset
        api.control_updates[:] = []
        btn_cb(mod.MOD_ID, 'tier3_presets', None, '80_20')
        updated_3 = dict((k, v) for _, k, v in api.control_updates)
        self.assertEqual(updated_3['green_threshold'], 80)
        self.assertEqual(updated_3['red_threshold'], 20)

        # Clicking reset_position immediately resets arcade & sniper offsets
        mod.SETTINGS['offset_x_arcade'] = 0.25
        mod.SETTINGS['offset_y_sniper'] = -0.15
        btn_cb(mod.MOD_ID, 'reset_position', None, 'reset_position')
        self.assertEqual(mod.SETTINGS['offset_x_arcade'], mod.DEFAULT_SETTINGS['offset_x_arcade'])
        self.assertEqual(mod.SETTINGS['offset_y_sniper'], mod.DEFAULT_SETTINGS['offset_y_sniper'])

    def test_language_switch_reregisters_aslain_template(self):
        api = _FakeAslainApi(can_open=True)
        mod = self._load_mod(client_lang='zh_cn', aslain_api=api)
        self.assertEqual(api.templates[-1][1]['modDisplayName'], '精算击穿准星')

        # Switch language dropdown to index 1 ('en')
        mod.on_settings_changed(mod.MOD_ID, {'language': 1})
        self.assertEqual(mod.SETTINGS['language'], 'en')
        self.assertEqual(len(api.templates), 2)
        self.assertEqual(api.templates[-1][1]['modDisplayName'], 'TruePen Reticle')
        tabs_en = set(c.get('tab') for c in (api.templates[-1][1]['column1'] + api.templates[-1][1]['column2']))
        self.assertEqual(tabs_en, set(['Reticle Color', 'Thresholds', '5-Tier Colors', 'Indicator / Text', 'Scheme Guide']))
        guide_imgs_en = [c for c in (api.templates[-1][1]['column1'] + api.templates[-1][1]['column2']) if c.get('type') == 'Image']
        self.assertEqual(
            set(c['source'] for c in guide_imgs_en),
            set([
                'coui://gui/gameface/mods/caphhhTpr/guide_palettes_en.png',
                'coui://gui/gameface/mods/caphhhTpr/guide_thresholds_en.png',
                'coui://gui/gameface/mods/caphhhTpr/guide_modes_en.png',
            ]),
        )

        # Changing palette/threshold refreshes live colored legend template
        mod.on_settings_changed(mod.MOD_ID, {'color_palette': mod._find_option_index(mod.COLOR_PALETTE_OPTIONS, 'high_contrast'), 'tier_high': 95})
        self.assertEqual(len(api.templates), 3)
        all_labels = ' '.join(c.get('text', '') for c in (api.templates[-1][1]['column1'] + api.templates[-1][1]['column2']))
        self.assertIn('#00F5A0', all_labels)
        self.assertIn('95%–100%', all_labels)

    def test_aslain_unavailable_falls_back_to_legacy_modssettingsapi(self):
        aslain_api = _FakeAslainApi(can_open=False)
        legacy_api = _FakeLegacyApi()
        mod = self._load_mod(client_lang='en', aslain_api=aslain_api, legacy_api=legacy_api)

        self.assertFalse(mod._using_aslain)
        self.assertEqual(len(aslain_api.templates), 0)
        self.assertEqual(len(legacy_api.templates), 1)
        legacy_tpl = legacy_api.templates[0][1]
        # Legacy template should not set 'tab'
        for ctrl in legacy_tpl['column1'] + legacy_tpl['column2']:
            self.assertNotIn('tab', ctrl)


if __name__ == '__main__':
    unittest.main()
