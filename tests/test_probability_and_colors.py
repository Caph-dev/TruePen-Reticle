# -*- coding: utf-8 -*-
import importlib.util
import os
import sys
import tempfile
import unittest

MOD_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', 'python', 'gui', 'mods', 'mod_caphhh_truepen_reticle.py')
)


def load_mod_module(testcase):
    tmpdir = tempfile.mkdtemp(prefix='tpr_test_')
    orig_cwd = os.getcwd()
    os.chdir(tmpdir)
    testcase.addCleanup(os.chdir, orig_cwd)

    spec = importlib.util.spec_from_file_location('mod_tpr_under_test', MOD_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules['mod_tpr_under_test'] = module
    testcase.addCleanup(sys.modules.pop, 'mod_tpr_under_test', None)
    spec.loader.exec_module(module)
    testcase.addCleanup(module.fini)
    return module


class PenetrationProbabilityMathTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_mod_module(self)

    def test_article_reference_points_340_pen(self):
        # 340 pen vs various effective armor thicknesses (+/-25% RNG, sigma=8.25%)
        p_min_pp = self.mod.compute_penetration_probability(87.5, 0.25)
        p_300 = self.mod.compute_penetration_probability(300.0 / 340.0 * 100.0, 0.25)
        p_340 = self.mod.compute_penetration_probability(100.0, 0.25)
        p_380 = self.mod.compute_penetration_probability(380.0 / 340.0 * 100.0, 0.25)
        p_max_pp = self.mod.compute_penetration_probability(112.5, 0.25)

        self.assertAlmostEqual(p_min_pp, 0.9351, places=3)
        self.assertAlmostEqual(p_300, 0.9231, places=3)
        self.assertAlmostEqual(p_340, 0.5000, places=4)
        self.assertAlmostEqual(p_380, 0.0769, places=3)
        self.assertAlmostEqual(p_max_pp, 0.0649, places=3)
        # 300mm is ~12x more likely to penetrate than 380mm
        self.assertAlmostEqual(p_300 / p_380, 12.0, delta=0.1)

    def test_truncation_bounds_25_percent(self):
        self.assertEqual(self.mod.compute_penetration_probability(75.0, 0.25), 1.0)
        self.assertEqual(self.mod.compute_penetration_probability(50.0, 0.25), 1.0)
        self.assertEqual(self.mod.compute_penetration_probability(125.0, 0.25), 0.0)
        self.assertEqual(self.mod.compute_penetration_probability(180.0, 0.25), 0.0)

    def test_remaining_bounds_heat_jet_loss(self):
        # 340 pen direct hit vs 300 armor -> remaining min=-45, max=+125
        p_direct = self.mod.compute_probability_from_remaining_bounds(-45.0, 125.0, 0.25)
        self.assertAlmostEqual(p_direct, 0.9231, places=3)
        # Guaranteed pen when min_left >= 0
        self.assertEqual(self.mod.compute_probability_from_remaining_bounds(0.0, 100.0, 0.25), 1.0)
        # Impossible pen when max_left <= 0
        self.assertEqual(self.mod.compute_probability_from_remaining_bounds(-100.0, 0.0, 0.25), 0.0)

    def test_gradient_colors_distinguish_300_vs_380(self):
        s_high = self.mod.ShotProbabilitySample()
        s_high.outcome = 'main_armor'
        s_high.probability = 0.923

        s_low = self.mod.ShotProbabilitySample()
        s_low.outcome = 'main_armor'
        s_low.probability = 0.077

        cfg = self.mod.sanitize_settings({'color_mode': 'gradient', 'color_palette': 'standard'})
        rgb_high, frame_high, _ = self.mod.evaluate_reticle_color(s_high, cfg, is_colorblind=False)
        rgb_low, frame_low, _ = self.mod.evaluate_reticle_color(s_low, cfg, is_colorblind=False)

        # High prob is green-dominant, low prob is red-dominant
        self.assertGreater(rgb_high[1], rgb_high[0])
        self.assertGreater(rgb_low[0], rgb_low[1] * 3)
        self.assertEqual(frame_high, 'green')
        self.assertEqual(frame_low, 'red')

    def test_tiers_5_and_tiers_3_and_distinct_zero(self):
        s = self.mod.ShotProbabilitySample()
        s.outcome = 'ricochet'
        s.probability = 0.0

        cfg_zero = self.mod.sanitize_settings({'color_mode': 'tiers_5', 'distinct_zero_color': True, 'color_palette': 'standard'})
        rgb_zero, frame_zero, label_zero = self.mod.evaluate_reticle_color(s, cfg_zero, is_colorblind=False)
        self.assertEqual(label_zero, 'zero')
        self.assertEqual(frame_zero, 'purple')
        self.assertGreater(rgb_zero[2], 200)  # Purple has high blue

        s_mid = self.mod.ShotProbabilitySample()
        s_mid.outcome = 'main_armor'
        s_mid.probability = 0.80
        cfg_3 = self.mod.sanitize_settings({'color_mode': 'tiers_3', 'green_threshold': 75, 'red_threshold': 25})
        _rgb, frame_3, label_3 = self.mod.evaluate_reticle_color(s_mid, cfg_3, is_colorblind=False)
        self.assertEqual(frame_3, 'green')
        self.assertEqual(label_3, 'green')

    def test_colorblind_auto_palette(self):
        s = self.mod.ShotProbabilitySample()
        s.outcome = 'main_armor'
        s.probability = 0.95
        cfg = self.mod.sanitize_settings({'color_mode': 'gradient', 'color_palette': 'auto'})
        rgb_cb, frame_cb, _ = self.mod.evaluate_reticle_color(s, cfg, is_colorblind=True)
        # Cyan for colorblind high prob (high G and B, low R)
        self.assertLess(rgb_cb[0], 30)
        self.assertGreater(rgb_cb[2], 200)
        self.assertEqual(frame_cb, 'yellow')

    def test_sanitize_settings_enforces_descending_thresholds(self):
        cleaned = self.mod.sanitize_settings({
            'tier_high': 60,
            'tier_good': 80,
            'tier_mid': 70,
            'tier_low': 65,
            'green_threshold': 55,
            'red_threshold': 60,
        })
        self.assertGreater(cleaned['tier_high'], cleaned['tier_good'])
        self.assertGreater(cleaned['tier_good'], cleaned['tier_mid'])
        self.assertGreater(cleaned['tier_mid'], cleaned['tier_low'])
        self.assertGreater(cleaned['green_threshold'], cleaned['red_threshold'])

    def test_pink_multipliers_preserve_black_and_reach_target(self):
        r_mul, g_mul, b_mul = self.mod.compute_pink_color_multipliers((28, 255, 64), gun_tag_type=6)
        # Applying multipliers to Dot_colored pink (223, 144, 234) should reproduce target
        self.assertAlmostEqual(223.0 * r_mul, 28.0, delta=1.0)
        self.assertAlmostEqual(144.0 * g_mul, 255.0, delta=1.0)
        self.assertAlmostEqual(234.0 * b_mul, 64.0, delta=1.0)

    def test_default_mode_is_tiers_5_and_new_palettes_work(self):
        self.assertEqual(self.mod.DEFAULT_SETTINGS['color_mode'], 'tiers_5')
        self.assertEqual(self.mod.COLOR_MODE_OPTIONS[0], 'tiers_5')

        s_low = self.mod.ShotProbabilitySample()
        s_low.outcome = 'main_armor'
        s_low.probability = 0.05
        s_high = self.mod.ShotProbabilitySample()
        s_high.outcome = 'main_armor'
        s_high.probability = 0.95

        for pal in ('high_contrast', 'dim_noise', 'vanilla_split'):
            cfg = self.mod.sanitize_settings({'color_mode': 'tiers_5', 'color_palette': pal})
            rgb_low, frame_low, label_low = self.mod.evaluate_reticle_color(s_low, cfg, is_colorblind=False)
            rgb_high, frame_high, label_high = self.mod.evaluate_reticle_color(s_high, cfg, is_colorblind=False)
            self.assertEqual(label_low, 'tier1')
            self.assertEqual(label_high, 'tier5')
            self.assertEqual(frame_low, 'red')
            self.assertEqual(frame_high, 'green')
            self.assertNotEqual(rgb_low, rgb_high)

        # dim_noise low tier must be noticeably dimmer than high tier
        cfg_dim = self.mod.sanitize_settings({'color_mode': 'tiers_5', 'color_palette': 'dim_noise'})
        rgb_d1, _, _ = self.mod.evaluate_reticle_color(s_low, cfg_dim, is_colorblind=False)
        rgb_d5, _, _ = self.mod.evaluate_reticle_color(s_high, cfg_dim, is_colorblind=False)
        lum_d1 = 0.299 * rgb_d1[0] + 0.587 * rgb_d1[1] + 0.114 * rgb_d1[2]
        lum_d5 = 0.299 * rgb_d5[0] + 0.587 * rgb_d5[1] + 0.114 * rgb_d5[2]
        self.assertLess(lum_d1 * 1.8, lum_d5)

    def test_custom_named_and_hex_tier5_overrides(self):
        s_high = self.mod.ShotProbabilitySample()
        s_high.outcome = 'main_armor'
        s_high.probability = 0.95
        s_mid = self.mod.ShotProbabilitySample()
        s_mid.outcome = 'main_armor'
        s_mid.probability = 0.50
        s_zero = self.mod.ShotProbabilitySample()
        s_zero.outcome = 'ricochet'
        s_zero.probability = 0.0

        cfg = self.mod.sanitize_settings({
            'color_mode': 'tiers_5',
            'custom_tier_colors': True,
            'distinct_zero_color': True,
            'tier5_color_5': 'cyan',
            'tier5_color_3': '#12abef',
            'zero_color': 'white',
        })
        self.assertEqual(cfg['tier5_color_3'], '#12ABEF')
        rgb_5, _, _ = self.mod.evaluate_reticle_color(s_high, cfg)
        rgb_3, _, _ = self.mod.evaluate_reticle_color(s_mid, cfg)
        rgb_0, _, _ = self.mod.evaluate_reticle_color(s_zero, cfg)
        self.assertEqual(rgb_5, (0, 228, 255))
        self.assertEqual(rgb_3, (0x12, 0xAB, 0xEF))
        self.assertEqual(rgb_0, (245, 248, 255))

        # Invalid override falls back safely to 'preset'
        bad = self.mod.sanitize_settings({'tier5_color_5': 'not_a_color'})
        self.assertEqual(bad['tier5_color_5'], 'preset')

    def test_native_frames_rgb_matches_frame_color(self):
        s_mid = self.mod.ShotProbabilitySample()
        s_mid.outcome = 'main_armor'
        s_mid.probability = 0.50
        cfg = self.mod.sanitize_settings({'color_mode': 'native_frames', 'color_palette': 'standard'})
        rgb, frame, tier = self.mod.evaluate_reticle_color(s_mid, cfg)
        self.assertEqual(frame, 'orange')
        self.assertEqual(tier, 'tier3')
        self.assertEqual(rgb, self.mod._NATIVE_FRAME_RGB['orange'])

    def test_indicator_styles_and_alpha_by_tier(self):
        s = self.mod.ShotProbabilitySample()
        s.outcome = 'main_armor'
        s.probability = 0.923
        s.penetration_armor = 300.0
        s.full_pp = 340.0

        self.assertEqual(
            self.mod._format_probability_text(s, {'indicator_style': 'percent', 'show_armor_details': True}),
            '92% (300/340)',
        )
        self.assertEqual(
            self.mod._format_probability_text(s, {'indicator_style': 'dots'}, tier_label='tier5'),
            '●●●●●',
        )
        self.assertEqual(
            self.mod._format_probability_text(s, {'indicator_style': 'symbols'}, tier_label='tier5'),
            '✓✓',
        )
        self.assertEqual(
            self.mod._format_probability_text(s, {'indicator_style': 'percent_dots', 'show_armor_details': False}, tier_label='tier5'),
            '92% ●●●●●',
        )
        s_zero = self.mod.ShotProbabilitySample()
        s_zero.outcome = 'ricochet'
        s_zero.probability = 0.0
        self.assertEqual(
            self.mod._format_probability_text(s_zero, {'indicator_style': 'symbols', 'distinct_zero_color': True}, tier_label='zero'),
            '⊘',
        )

        self.assertEqual(self.mod.evaluate_tier_alpha_multiplier('tier1', {'alpha_by_tier': False}), 1.0)
        self.assertLess(self.mod.evaluate_tier_alpha_multiplier('tier1', {'alpha_by_tier': True}), 0.7)
        self.assertEqual(self.mod.evaluate_tier_alpha_multiplier('tier5', {'alpha_by_tier': True}), 1.0)

    def test_tactical_symbols_follow_cutoffs_and_distinguish_zero_without_special_color(self):
        sample = self.mod.ShotProbabilitySample()
        sample.outcome = 'main_armor'
        for style, five, three in (
            ('symbols', ('××', '×', '?', '✓', '✓✓'), ('×', '?', '✓')),
            ('chevrons', ('∨∨', '∨', '?', '∧', '∧∧'), ('∨', '?', '∧')),
        ):
            cfg = self.mod.sanitize_settings({
                'indicator_style': style, 'distinct_zero_color': False,
                'tier_high': 90, 'tier_good': 60, 'tier_mid': 40, 'tier_low': 15,
                'green_threshold': 85, 'red_threshold': 15,
            })
            for mode in ('tiers_5', 'gradient', 'native_frames', 'tiers_3'):
                cfg['color_mode'] = mode
                cases = zip((0.01, 0.15, 0.40, 0.60, 0.90), five)
                if mode == 'tiers_3':
                    cases = zip((0.15, 0.16, 0.85), three)
                for probability, expected in cases:
                    sample.probability = probability
                    label = self.mod.evaluate_reticle_color(sample, cfg)[2]
                    self.assertEqual(self.mod._format_probability_text(sample, cfg, label), expected)
                    self.assertEqual(self.mod._format_probability_text(sample, cfg), expected)
            sample.probability = 0.0
            for outcome in ('main_armor', 'ricochet', 'no_damage'):
                sample.outcome = outcome
                self.assertEqual(self.mod._format_probability_text(sample, cfg, 'red'), '⊘')
            sample.outcome = 'main_armor'

    def test_tier5_legend_html_contains_swatches_and_ranges(self):
        cfg = self.mod.sanitize_settings({
            'color_mode': 'tiers_5',
            'color_palette': 'high_contrast',
            'distinct_zero_color': True,
            'tier_high': 95,
            'tier_good': 75,
            'tier_mid': 45,
            'tier_low': 15,
        })
        legend = self.mod._build_tier5_legend_html(cfg)
        self.assertIn('#00F5A0', legend)
        self.assertIn('95%–100%', legend)
        self.assertIn('75%–94%', legend)
        self.assertIn('45%–74%', legend)
        self.assertIn('15%–44%', legend)
        self.assertIn('0%–14%', legend)
        self.assertIn('#8C60FF', legend)

    def test_scientific_cvd_palettes_and_cividis_monotonic_luminance(self):
        def rel_lum(rgb):
            def to_lin(c):
                x = c / 255.0
                return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
            return 0.2126 * to_lin(rgb[0]) + 0.7152 * to_lin(rgb[1]) + 0.0722 * to_lin(rgb[2])

        s_low = self.mod.ShotProbabilitySample()
        s_low.outcome = 'main_armor'
        s_low.probability = 0.05
        s_high = self.mod.ShotProbabilitySample()
        s_high.outcome = 'main_armor'
        s_high.probability = 0.95

        for pal in ('reticle_red_blue', 'okabe_ito', 'ibm_cvd', 'cividis'):
            self.assertIn(pal, self.mod.COLOR_PALETTE_OPTIONS)
            self.assertIn(pal, self.mod._COLORBLIND_PALETTES)
            cfg = self.mod.sanitize_settings({'color_mode': 'tiers_5', 'color_palette': pal})
            rgb_lo, frame_lo, lbl_lo = self.mod.evaluate_reticle_color(s_low, cfg)
            rgb_hi, frame_hi, lbl_hi = self.mod.evaluate_reticle_color(s_high, cfg)
            self.assertEqual(lbl_lo, 'tier1')
            self.assertEqual(lbl_hi, 'tier5')
            self.assertEqual(frame_lo, 'purple')
            self.assertEqual(frame_hi, 'yellow')
            self.assertNotEqual(rgb_lo, rgb_hi)

        # Cividis must be strictly monotonically increasing in luminance (grayscale-safe)
        civ_lums = [rel_lum(c) for c in self.mod._TIER5_COLORS['cividis']]
        for i in range(4):
            self.assertLess(civ_lums[i], civ_lums[i + 1])


if __name__ == '__main__':
    unittest.main()
