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


class _FakeColorTransform(object):
    def __init__(self):
        self.redMultiplier = 1.0
        self.greenMultiplier = 1.0
        self.blueMultiplier = 1.0
        self.alphaMultiplier = 0.85
        self.redOffset = 0.0
        self.greenOffset = 0.0
        self.blueOffset = 0.0
        self.alphaOffset = 0.0


class _FakeTransform(object):
    def __init__(self, fail_write=False):
        self._ct = _FakeColorTransform()
        self.fail_write = fail_write
        self.write_count = 0

    @property
    def colorTransform(self):
        ct = _FakeColorTransform()
        ct.__dict__.update(self._ct.__dict__)
        return ct

    @colorTransform.setter
    def colorTransform(self, value):
        if self.fail_write:
            raise RuntimeError('PyGFxValue cannot assign colorTransform')
        self._ct = value
        self.write_count += 1


class _FakeGraphics(object):
    def __init__(self, fail=False):
        self.fail = fail
        self.ops = []
        self.clear_count = 0

    def clear(self):
        if self.fail:
            raise RuntimeError('graphics.clear failed')
        self.clear_count += 1
        self.ops = []

    def lineStyle(self, thickness=0.0, color=0, alpha=0.0):
        if self.fail:
            raise RuntimeError('graphics.lineStyle failed')
        self.ops.append(('lineStyle', thickness, color, alpha))

    def beginFill(self, color, alpha=1.0):
        if self.fail:
            raise RuntimeError('graphics.beginFill failed')
        self.ops.append(('beginFill', color, alpha))

    def endFill(self):
        self.ops.append(('endFill',))

    def drawRect(self, x, y, w, h):
        self.ops.append(('drawRect', x, y, w, h))

    def drawCircle(self, x, y, r):
        self.ops.append(('drawCircle', x, y, r))

    def moveTo(self, x, y):
        self.ops.append(('moveTo', x, y))

    def lineTo(self, x, y):
        self.ops.append(('lineTo', x, y))


class _FakeTagChild(object):
    def __init__(self):
        self.visible = True


class _FakeGunTag(object):
    def __init__(self, fail_write=False, with_graphics=False, fail_graphics=False):
        self.transform = _FakeTransform(fail_write=fail_write)
        if with_graphics:
            self.graphics = _FakeGraphics(fail=fail_graphics)
            self.tag = _FakeTagChild()


class _FakeMarkerMC(object):
    def __init__(self, fail_write=False, with_graphics=False, fail_graphics=False):
        self.gunTag = _FakeGunTag(fail_write=fail_write, with_graphics=with_graphics, fail_graphics=fail_graphics)


class _FakeFlashObject(object):
    def __init__(self, fail_write=False, with_graphics=False, fail_graphics=False):
        self.arcadeGunMarker = _FakeMarkerMC(fail_write=fail_write, with_graphics=with_graphics, fail_graphics=fail_graphics)


class _FakeGunMarkerComponent(object):
    def __init__(self, name):
        self._name = name

    def getName(self):
        return self._name


class _FakeGunMarkers(object):
    def __init__(self, name='arcadeGunMarker'):
        self._comp = _FakeGunMarkerComponent(name)

    def getComponentByType(self, marker_type, isActive=True):
        return self._comp


class _FakeContainer(object):
    def __init__(self, fail_write=False, with_graphics=False, fail_graphics=False):
        self.flashObject = _FakeFlashObject(fail_write=fail_write, with_graphics=with_graphics, fail_graphics=fail_graphics)
        self._CrosshairPanelContainer__gunMarkers = _FakeGunMarkers('arcadeGunMarker')
        self.color_calls = []

    def getViewID(self):
        return 1

    def as_setGunMarkerColorS(self, name, color_name):
        self.color_calls.append((name, color_name))

    def setGunMarkerColor(self, marker_type, color_name):
        self.as_setGunMarkerColorS('arcadeGunMarker', color_name)
        return True


class _FakeMatInfo(object):
    def __init__(self, vehicle_damage_factor=1.0):
        self.vehicleDamageFactor = vehicle_damage_factor


class _FakeShell(object):
    def __init__(self, rand=0.25):
        self.piercingPowerRandomization = rand


class HooksAndTintControllerTests(unittest.TestCase):
    def _load_with_fakes(self):
        tmpdir = tempfile.mkdtemp(prefix='tpr_hook_test_')
        orig_cwd = os.getcwd()
        os.chdir(tmpdir)
        self.addCleanup(os.chdir, orig_cwd)

        # Fresh classes with exact WoT class names so __private name mangling matches real client
        class _CrosshairShotResults(object):
            @classmethod
            def __collectDebugPiercingData(cls, piercingList, penArmor, cos, minPP, maxPP, ppPct, matInfo, res):
                return None

            @classmethod
            def __shotResultDefault(cls, gunMarker, collisions, fullPP, shell, minPP, maxPP, entity):
                mode = gunMarker.get('mode', 'main')
                if mode == 'ricochet':
                    cls.__collectDebugPiercingData([], None, 0.1, 255.0, 425.0, 1000.0, _FakeMatInfo(1.0), 2)
                    return 2
                if mode == 'crit_only':
                    cls.__collectDebugPiercingData([], 20.0, 1.0, 235.0, 405.0, 5.88, _FakeMatInfo(0.0), 4)
                    return 2
                armor = gunMarker['armor']
                loss = gunMarker.get('loss', 0.0)
                if loss:
                    cls.__collectDebugPiercingData([], loss, 1.0, 0, 0, None, _FakeMatInfo(0.0), 4)
                pp_pct = 100.0 + (armor + loss - fullPP) / fullPP * 100.0
                span = gunMarker.get('span', fullPP * shell.piercingPowerRandomization)
                min_left = fullPP - span - armor - loss
                max_left = fullPP + span - armor - loss
                res = 4 if pp_pct <= minPP else (3 if pp_pct < maxPP else 2)
                cls.__collectDebugPiercingData([], armor, 1.0, min_left, max_left, pp_pct, _FakeMatInfo(1.0), res)
                return res

            @classmethod
            def __shotResultModernHE(cls, gunMarker, collisions, fullPP, shell, minPP, maxPP, entity):
                return gunMarker.get('he_result', 3)

            @classmethod
            def getShotResult(cls, gunMarker, excludeTeam=0, piercingMultiplier=1.0):
                if gunMarker.get('mode') == 'none':
                    return 1
                if gunMarker.get('mode') == 'modern_he':
                    return cls.__shotResultModernHE(gunMarker, [], 70.0, _FakeShell(0.25), 87.5, 112.5, None)
                return cls.__shotResultDefault(gunMarker, [], gunMarker.get('full_pp', 340.0), _FakeShell(0.25), 87.5, 112.5, None)

        class ShotResultIndicatorPlugin(object):
            def __init__(self, container):
                self._parentObj = container
                self.__isEnabled = True
                self.__cache = {}
                self.__colors = {
                    0: '', 1: 'normal', 2: 'red', 3: 'orange', 4: 'green',
                }
                self.__shotResultResolver = _CrosshairShotResults

            def _getSettings(self, key):
                return {'gunTagType': 6}

            def _getShotResult(self, gunMarkerState, supportMarkersInfo):
                return self.__shotResultResolver.getShotResult(gunMarkerState)

            def __setEnabled(self, viewID):
                if self.__isEnabled:
                    for mtype, shot_res in self.__cache.items():
                        self._parentObj.setGunMarkerColor(mtype, self.__colors[shot_res])

            def __onGunMarkerStateChanged(self, markerType, gunMarkerState, supportMarkersInfo):
                if not self.__isEnabled:
                    return
                res = self._getShotResult(gunMarkerState, supportMarkersInfo)
                if self.__cache.get(markerType) == res:
                    return
                if self._parentObj.setGunMarkerColor(markerType, self.__colors[res]):
                    self.__cache[markerType] = res

        gmc_mod = ModuleType('AvatarInputHandler.gun_marker_ctrl')
        gmc_mod._CrosshairShotResults = _CrosshairShotResults

        plugins_mod = ModuleType('gui.Scaleform.daapi.view.battle.shared.crosshair.plugins')
        plugins_mod.ShotResultIndicatorPlugin = ShotResultIndicatorPlugin
        plugins_mod._SETTINGS_KEY_TO_VIEW_ID = {'arcade': 1}

        spec = importlib.util.spec_from_file_location('mod_tpr_hook_test', MOD_PATH)
        mod = importlib.util.module_from_spec(spec)
        sys.modules['mod_tpr_hook_test'] = mod
        self.addCleanup(sys.modules.pop, 'mod_tpr_hook_test', None)

        spec.loader.exec_module(mod)
        self.addCleanup(mod.fini)

        # Inject fake WoT modules and re-install hooks cleanly
        mod._gun_marker_ctrl_module = gmc_mod
        mod._crosshair_plugins_module = plugins_mod
        mod.HOOKS_INSTALLED = False
        mod.install_hooks()
        return mod, _CrosshairShotResults, ShotResultIndicatorPlugin

    def test_trace_reports_hud_sample_and_layer_loss_without_changing_probability(self):
        import json
        mod, _, plugin_cls = self._load_with_fakes()
        plugin = plugin_cls(_FakeContainer())
        aim = plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged
        logs = []
        mod.LOG_WARNING = logs.append
        mod._now_clock = lambda: 10.0
        direct = {'armor': 118.0, 'full_pp': 124.0}
        layered = dict(direct, loss=20.4)
        aim(1, layered, None)
        baseline = mod._LAST_SAMPLE.probability
        self.assertFalse(any('[TPR_DEBUG] PEN ' in line for line in logs))
        mod.SETTINGS.update(debug_logging=True, indicator_style='percent', show_armor_details=True)
        aim(1, direct, None)
        aim(1, layered, None)
        self.assertEqual(mod._LAST_SAMPLE.probability, baseline)
        aim(1, layered, None)
        aim(2, dict(layered, span=22.0), None)
        aim(1, {'mode': 'modern_he'}, None)
        records = [json.loads(line.split(' PEN ', 1)[1]) for line in logs if '[TPR_DEBUG] PEN ' in line]
        normal, discrepant, narrowed = records
        self.assertEqual(normal['hud'], '72% (118/124)')
        self.assertEqual(discrepant['hud'], '8% (138/124)')
        self.assertAlmostEqual(discrepant['requiredPP'], 138.4)
        self.assertEqual(discrepant['method'], 'piercingPercent')
        self.assertTrue(discrepant['fresh'] and discrepant['discrepancy'])
        self.assertEqual(discrepant['source'], 'marker')
        self.assertEqual(discrepant['directProbability'], normal['probability'])
        self.assertEqual(discrepant['fullPiercingPower'], 124.0)
        self.assertEqual(discrepant['layers'][0]['penetrationArmor'], 20.4)
        main = discrepant['layers'][discrepant['mainLayer']]
        self.assertEqual(main['penetrationArmor'], 118.0)
        self.assertAlmostEqual(main['piercingPercent'], 100.0 * 138.4 / 124.0)
        self.assertAlmostEqual(main['minPPower'], -45.4)
        self.assertAlmostEqual(main['maxPPower'], 16.6)
        self.assertEqual(narrowed['method'], 'bounds')
        self.assertLess(narrowed['probability'], baseline)
        self.assertAlmostEqual(narrowed['requiredPP'], 124 + 14.4 * 31 / 22)
        self.assertEqual(narrowed['hud'], '2% (144/124)')

    def test_recorded_ap_readouts_use_client_percent_without_previous_layer_callbacks(self):
        mod, _, _ = self._load_with_fakes()
        mod.SETTINGS.update(debug_logging=False, show_armor_details=True, indicator_style='percent')
        for full, armor, pct, low, high, expected in (
            (124.46215616861979, 117.89528677917177, 110.79294383455236, -45, 17, '10% (138/124)'),
            (123.47312350802952, 117.63625386772942, 111.47061802383162, -46, 16, '8% (138/123)'),
        ):
            sample = mod.ShotProbabilitySample()
            sample.full_pp = full
            mod._CAPTURE_STACK.append(sample)
            try:
                mod.hook_collect_debug_piercing_data(lambda *args: None, None, [], armor, 1.0,
                                                     low, high, pct, _FakeMatInfo(), 3)
            finally:
                mod._CAPTURE_STACK.pop()
            self.assertEqual(mod._format_probability_text(sample), expected)
            self.assertAlmostEqual(sample.required_pp, armor + 20)
            self.assertEqual(sample.penetration_armor, armor)
            self.assertEqual(sample.probability, mod.compute_penetration_probability(pct))
            dots = mod._format_probability_text(sample, {'indicator_style': 'percent_dots', 'show_armor_details': True})
            self.assertTrue(dots.startswith(expected + ' '))

    def test_yellow_band_300_vs_380_updates_color_transform_smoothly(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        container = _FakeContainer(fail_write=False)
        plugin = plugin_cls(container)

        # Aim at 300mm (92.3% pen, vanilla LITTLE_PIERCED=3)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        ct_300 = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        # Should switch frame to 'pink' once and tint greenish (greenMultiplier > redMultiplier)
        self.assertEqual(container.color_calls, [('arcadeGunMarker', 'pink')])
        self.assertGreater(ct_300.greenMultiplier, ct_300.redMultiplier)
        # Alpha preserved!
        self.assertAlmostEqual(ct_300.alphaMultiplier, 0.85)

        # Sweep to 380mm (7.7% pen, STILL vanilla LITTLE_PIERCED=3!)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 380.0, 'full_pp': 340.0}, None)
        ct_380 = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        # Should NOT redundantly call as_setGunMarkerColorS('pink') again, but MUST update ColorTransform to red!
        self.assertEqual(container.color_calls, [('arcadeGunMarker', 'pink')])
        self.assertGreater(ct_380.redMultiplier, ct_380.greenMultiplier * 2.0)

        # View switch (__setEnabled) must NOT KeyError on cache and must reset ColorTransform to identity
        plugin._ShotResultIndicatorPlugin__setEnabled(1)
        ct_reset = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_reset.redMultiplier, 1.0)
        self.assertAlmostEqual(ct_reset.greenMultiplier, 1.0)
        self.assertAlmostEqual(ct_reset.blueMultiplier, 1.0)

    def test_modern_he_stays_completely_vanilla(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        container = _FakeContainer(fail_write=False)
        plugin = plugin_cls(container)

        # First tint with AP at 300mm
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertTrue(mod.TINT_CONTROLLER.is_custom_active(container, 1))

        # Switch to Modern HE (vanilla LITTLE_PIERCED=3 -> 'orange')
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'modern_he', 'he_result': 3}, None)
        ct_he = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_he.redMultiplier, 1.0)
        self.assertAlmostEqual(ct_he.greenMultiplier, 1.0)
        self.assertAlmostEqual(ct_he.blueMultiplier, 1.0)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'orange'))
        self.assertFalse(mod.TINT_CONTROLLER.is_custom_active(container, 1))

    def test_scaleform_failure_falls_back_to_native_multiframe(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        container = _FakeContainer(fail_write=True)
        plugin = plugin_cls(container)

        # 92.3% -> 'green' fallback frame
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'green'))
        self.assertIs(mod.TINT_CONTROLLER._tint_supported, False)

        # 50% -> 'orange' fallback frame
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 340.0, 'full_pp': 340.0}, None)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'orange'))

        # 7.7% -> 'red' fallback frame
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 380.0, 'full_pp': 340.0}, None)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'red'))

    def test_ricochet_and_off_target_restore_normal(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        mod.SETTINGS['distinct_zero_color'] = True
        container = _FakeContainer(fail_write=False)
        plugin = plugin_cls(container)

        # Ricochet -> distinct purple tint
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'ricochet'}, None)
        ct_ric = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertGreater(ct_ric.blueMultiplier, ct_ric.greenMultiplier)

        # Move off enemy -> identity ColorTransform + 'normal' frame
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'none'}, None)
        ct_off = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_off.redMultiplier, 1.0)
        self.assertAlmostEqual(ct_off.greenMultiplier, 1.0)
        self.assertAlmostEqual(ct_off.blueMultiplier, 1.0)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'normal'))

    def test_crit_only_and_disable_mod_restores_vanilla(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        mod.SETTINGS['distinct_zero_color'] = True
        container = _FakeContainer(fail_write=False)
        plugin = plugin_cls(container)

        # Crit-only external module hit (0% vehicle HP damage) -> 0% / purple
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'crit_only'}, None)
        ct_crit = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertGreater(ct_crit.blueMultiplier, ct_crit.greenMultiplier)
        self.assertTrue(mod.TINT_CONTROLLER.is_custom_active(container, 1))

        # Disable mod -> next marker update restores identity ColorTransform and vanilla frame
        mod.SETTINGS['enabled'] = False
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        ct_off = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_off.redMultiplier, 1.0)
        self.assertAlmostEqual(ct_off.greenMultiplier, 1.0)
        self.assertAlmostEqual(ct_off.blueMultiplier, 1.0)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'orange'))

    def test_disabled_shots_bypass_sampling_until_reenabled(self):
        mod, shot_cls, plugin_cls = self._load_with_fakes()
        container = _FakeContainer()
        plugin = plugin_cls(container)
        marker = {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}
        update = plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged
        update(1, marker, None)
        previous = mod._LAST_SAMPLE
        mod.SETTINGS['enabled'] = False
        mod.apply_runtime_settings()
        sample_class = mod.ShotProbabilitySample
        mod.ShotProbabilitySample = lambda: self.fail('disabled shot allocated a sample')
        update(1, marker, None)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'orange'))
        self.assertEqual(shot_cls.getShotResult(marker), shot_cls.getShotResult._caphhh_tpr_original(shot_cls, marker))
        self.assertIsNone(mod._LAST_SAMPLE)
        self.assertFalse(mod._LAST_SAMPLE_BY_MARKER)
        mod.ShotProbabilitySample = sample_class
        mod.SETTINGS['enabled'] = True
        mod.apply_runtime_settings()
        update(1, marker, None)
        self.assertIsNotNone(mod._LAST_SAMPLE)
        self.assertIsNot(mod._LAST_SAMPLE, previous)
        self.assertTrue(mod.TINT_CONTROLLER.is_custom_active(container, 1))

    def test_position_keys_ignored_in_settings_callback(self):
        mod, _shot_cls, _plugin_cls = self._load_with_fakes()
        mod.SETTINGS['offset_x_arcade'] = 0.12
        mod.on_settings_changed(mod.MOD_ID, {'color_mode': 0, 'offset_x_arcade': 0.45})
        self.assertEqual(mod.SETTINGS['color_mode'], 'tiers_5')
        self.assertAlmostEqual(mod.SETTINGS['offset_x_arcade'], 0.12)
        mod.on_settings_changed(mod.MOD_ID, {'color_mode': 1})
        self.assertEqual(mod.SETTINGS['color_mode'], 'tiers_3')

    def test_alpha_by_tier_dual_coding_and_restore(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        mod.SETTINGS['alpha_by_tier'] = True
        mod.SETTINGS['color_mode'] = 'tiers_5'
        container = _FakeContainer(fail_write=False)
        plugin = plugin_cls(container)

        # Low probability (7.7% -> tier1 -> 0.60x of baseline 0.85)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 380.0, 'full_pp': 340.0}, None)
        ct_low = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_low.alphaMultiplier, 0.85 * 0.60, places=3)

        # High probability (92.3% -> tier5 -> 1.00x of baseline 0.85)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        ct_high = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_high.alphaMultiplier, 0.85, places=3)

        # Moving off target restores baseline alpha 0.85 cleanly
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 380.0, 'full_pp': 340.0}, None)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'none'}, None)
        ct_off = container.flashObject.arcadeGunMarker.gunTag.transform._ct
        self.assertAlmostEqual(ct_off.alphaMultiplier, 0.85, places=3)

    def test_vector_reticle_all_styles_idle_modern_he_and_cleanup(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        mod.SETTINGS['reticle_style'] = 'vector_cross'
        mod.SETTINGS['color_palette'] = 'high_contrast'
        mod.SETTINGS['alpha_by_tier'] = True

        container = _FakeContainer(with_graphics=True)
        plugin = plugin_cls(container)
        gun_tag = container.flashObject.arcadeGunMarker.gunTag

        # 1. Off-target battle start draws crisp vector crosshair in idle color & hides vanilla bitmap tag
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'none'}, None)
        self.assertFalse(gun_tag.tag.visible)
        self.assertTrue(mod.TINT_CONTROLLER._vector_supported)
        fills = [op for op in gun_tag.graphics.ops if op[0] == 'beginFill']
        self.assertIn(('beginFill', 0x000000, 0.92), fills)
        self.assertIn(('beginFill', mod.rgb_to_uint(mod._NAMED_COLOR_RGB['white']), 1.0), fills)

        # 2. Aiming at 300mm (92.3% -> high_contrast tier5 Mint 0x00F5A0) draws exact RGB without touching ColorTransform
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertEqual(container.color_calls, [])
        fills = [op for op in gun_tag.graphics.ops if op[0] == 'beginFill']
        self.assertIn(('beginFill', 0x00F5A0, 1.0), fills)
        self.assertAlmostEqual(gun_tag.transform._ct.redMultiplier, 1.0)

        # 3. Simulated gunTag.setType() recreating tag child gets re-hidden on next tick
        gun_tag.tag = _FakeTagChild()
        self.assertTrue(gun_tag.tag.visible)
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertFalse(gun_tag.tag.visible)

        # 4. Modern HE keeps vanilla 3-state color (LITTLE_PIERCED=3 -> 'orange') on the same vector shape
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'modern_he', 'he_result': 3}, None)
        fills_he = [op for op in gun_tag.graphics.ops if op[0] == 'beginFill']
        self.assertIn(('beginFill', mod.rgb_to_uint(mod._NATIVE_FRAME_RGB['orange']), 1.0), fills_he)

        # 5. Exercise all remaining vector styles cleanly
        for style, expected_op in (
            ('vector_cross_gap', 'drawCircle'),
            ('vector_dot', 'drawCircle'),
            ('vector_circle', 'lineStyle'),
            ('vector_chevron', 'lineTo'),
        ):
            mod.SETTINGS['reticle_style'] = style
            mod.TINT_CONTROLLER.clear_cache()
            plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 380.0, 'full_pp': 340.0}, None)
            op_names = [op[0] for op in gun_tag.graphics.ops]
            self.assertIn(expected_op, op_names, 'Missing %s for %s' % (expected_op, style))
            self.assertFalse(gun_tag.tag.visible)

        # 6. Switching to vanilla compatibility mode clears graphics & restores vanilla tag visibility
        mod.SETTINGS['reticle_style'] = 'vanilla'
        mod.TINT_CONTROLLER.clear_cache()
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertTrue(gun_tag.tag.visible)
        self.assertEqual(gun_tag.graphics.ops, [])
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'pink'))

        # 7. Re-enable vector mode, then disable mod -> clears vector graphics & restores vanilla
        mod.SETTINGS['reticle_style'] = 'vector_cross'
        mod.TINT_CONTROLLER.clear_cache()
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertFalse(gun_tag.tag.visible)
        mod.SETTINGS['enabled'] = False
        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertTrue(gun_tag.tag.visible)
        self.assertEqual(gun_tag.graphics.ops, [])

    def test_vector_graphics_failure_falls_back_to_improved_vanilla_tint(self):
        mod, _shot_cls, plugin_cls = self._load_with_fakes()
        mod.SETTINGS['reticle_style'] = 'vector_cross'
        mod.SETTINGS['color_palette'] = 'high_contrast'
        container = _FakeContainer(with_graphics=True, fail_graphics=True)
        plugin = plugin_cls(container)
        gun_tag = container.flashObject.arcadeGunMarker.gunTag

        plugin._ShotResultIndicatorPlugin__onGunMarkerStateChanged(1, {'mode': 'main', 'armor': 300.0, 'full_pp': 340.0}, None)
        self.assertIs(mod.TINT_CONTROLLER._vector_supported, False)
        self.assertTrue(gun_tag.tag.visible)
        self.assertEqual(container.color_calls[-1], ('arcadeGunMarker', 'pink'))

    def test_improved_vanilla_tint_selects_hue_matched_frame_for_x_noob_55(self):
        mod, _shot_cls, _plugin_cls = self._load_with_fakes()
        # X_noob_55 (tagType=3): pink frame has saturated magenta border (113, 7, 125).
        # Improved vanilla tint must avoid blue/red border halos on green/lime/mint/yellow.
        frame_lime, _ = mod.compute_vanilla_tint((156, 255, 26), gun_tag_type=3)
        frame_mint, _ = mod.compute_vanilla_tint((0, 245, 160), gun_tag_type=3)
        frame_yellow, _ = mod.compute_vanilla_tint((255, 230, 0), gun_tag_type=3)
        frame_mag, _ = mod.compute_vanilla_tint((214, 40, 114), gun_tag_type=3)
        self.assertEqual(frame_lime, 'green')
        self.assertEqual(frame_mint, 'purple')
        self.assertEqual(frame_yellow, 'yellow')
        self.assertEqual(frame_mag, 'pink')

        # Dot_colored_59 (tagType=6) keeps calibrated 'pink' frame
        frame_dot, _ = mod.compute_vanilla_tint((24, 255, 64), gun_tag_type=6)
        self.assertEqual(frame_dot, 'pink')


if __name__ == '__main__':
    unittest.main()
