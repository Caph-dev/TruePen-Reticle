# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Walaxy <wlx0414@foxmail.com>
"""
TruePen Reticle (World of Tanks client mod)

Replaces the coarse 3-state vanilla armor-penetration reticle coloring
(where 6.5% - 93.5% penetration probability all appear identically yellow)
with true normal-distribution penetration probability coloring:

  - Continuous RGB gradient or discrete 5-tier / 3-tier color scales
  - Standard & colorblind palettes (auto-follows in-game colorblind setting)
  - Calibrated Scaleform ColorTransform tinting on the vanilla GunMarker.gunTag
    with automatic fallback to built-in multi-frame colors (green/yellow/orange/red/purple)
  - Preserves the vanilla Modern HE penetration result even with a vector reticle
  - High-contrast probability and armor/penetration HUD with optional backplate

Compatible with embedded Python 2.7 (WoT client) and Python 3 (offline tests).
"""
from __future__ import division

import copy
import json
import math
import os
import sys

try:
    import BigWorld
except ImportError:
    BigWorld = None

try:
    import GUI
except ImportError:
    GUI = None

try:
    from gambiter import g_guiFlash
    from gambiter.flash import COMPONENT_TYPE
except Exception:
    g_guiFlash = None
    COMPONENT_TYPE = None

try:
    from Avatar import PlayerAvatar
except ImportError:
    class PlayerAvatar(object):
        pass

try:
    from AvatarInputHandler import AvatarInputHandler
except ImportError:
    AvatarInputHandler = None

try:
    from AvatarInputHandler import gun_marker_ctrl as _gun_marker_ctrl_module
except ImportError:
    _gun_marker_ctrl_module = None

try:
    from gui.Scaleform.daapi.view.battle.shared.crosshair import plugins as _crosshair_plugins_module
except ImportError:
    _crosshair_plugins_module = None

try:
    from gui.Scaleform.daapi.view.battle.shared.crosshair import container as _crosshair_container_module
except ImportError:
    _crosshair_container_module = None

try:
    from aih_constants import SHOT_RESULT
except ImportError:
    class SHOT_RESULT(object):
        EMPTY = 0
        UNDEFINED = 1
        NOT_PIERCED = 2
        LITTLE_PIERCED = 3
        GREAT_PIERCED = 4

try:
    import gui.InputHandler as InputHandler
except ImportError:
    InputHandler = None

try:
    from gui.shared import g_eventBus, EVENT_BUS_SCOPE, events
except ImportError:
    g_eventBus = None
    EVENT_BUS_SCOPE = None
    events = None

try:
    import Keys
except ImportError:
    Keys = None

try:
    from debug_utils import LOG_CURRENT_EXCEPTION, LOG_WARNING
except ImportError:
    def LOG_WARNING(message):
        print(message)

    def LOG_CURRENT_EXCEPTION():
        import traceback
        traceback.print_exc()


def _legacy_settings_api():
    try:
        from gui.modsSettingsApi import g_modsSettingsApi, templates
        return g_modsSettingsApi, templates
    except ImportError:
        return None, None


try:
    from gui.aslainMenu import g_modsSettingsApi, templates
    _using_aslain = True
except ImportError:
    g_modsSettingsApi, templates = _legacy_settings_api()
    _using_aslain = False


# =============================================================================
# Python 2 / 3 compatibility helpers
# =============================================================================

if sys.version_info[0] >= 3:
    STRING_TYPES = (str,)
    INTEGER_TYPES = (int,)
else:
    STRING_TYPES = (basestring,)
    INTEGER_TYPES = (int, long)

MOD_ID = 'caphhh.truePenReticle'
MOD_NAME = 'TruePen Reticle'
MOD_VERSION = '0.4.0'
LOG_PREFIX = '[TruePenReticle] '

CONFIG_RELATIVE_PATH = os.path.join('mods', 'configs', 'TruePenReticle', 'config.json')

# WoT RNG normal distribution: sigma = 0.33 * piercingPowerRandomization
# For +/-25% shells: sigma = 0.33 * 0.25 = 0.0825 (+/-25% = +/-3.0303 sigma).
PENETRATION_SIGMA_FACTOR = 0.33
_SQRT2 = math.sqrt(2.0)


# =============================================================================
# Localization (First release: Simplified Chinese + English)
# =============================================================================

_LANGUAGE_CODES = ('auto', 'en', 'zh_cn')
_LANGUAGE_NATIVE_NAMES = {
    'en': 'English',
    'zh_cn': '简体中文',
}

_LOCALIZATION = {
    'en': {
        'mod_name': 'TruePen Reticle',
        'mod_desc': 'Colors the reticle by penetration probability calculated from the normal distribution (AP/APCR/HEAT/Legacy HE). Modern HE keeps the stock penetration result, but vector mode can still change the reticle’s appearance.',
        'tab_reticle': 'Reticle Color',
        'tab_thresholds': 'Thresholds',
        'tab_custom_colors': '5-Tier Colors',
        'tab_text': 'Indicator / Text',
        'tab_guide': 'Scheme Guide',
        'guide_palettes_label': 'All 10 Built-in Palettes',
        'guide_thresholds_label': '4-Cutoff Presets (5 Color Bands)',
        'guide_modes_label': '3 Core Coloring Modes',
        'preview_label': 'Live Preview (3σ Distribution)',
        'preview_demo': 'Loop sweep animation',
        'status_applied': 'Preview updated',
        'status_reset_pos': 'Position reset',
        'language': 'Language',
        'language_auto': 'Auto (Game Client)',
        'language_tip': 'Choose UI language (Auto follows the WoT client language). Reopen settings after changing.',
        'color_mode': 'Coloring mode',
        'color_mode_tip': '5-Tier Discrete (recommended default): 5 clear action bands. 3-Tier: classic R/Y/G with custom cutoffs. Native Frames: built-in SWF frames only. Gradient: legacy continuous RGB.',
        'color_palette': 'Color palette',
        'color_palette_tip': 'Auto follows the in-game Colorblind Mode setting.',
        'reticle_style': 'Reticle style',
        'reticle_style_tip': 'Vector modes draw a razor-sharp 0-latency reticle directly inside GunMarker.gunTag with exact RGB and pure black outline (no color shift). Choose Vanilla Compatibility to keep game/custom SWF shapes.',
        'reticle_size': 'Reticle size',
        'reticle_size_tip': 'Scale factor for the built-in vector reticle.',
        'reticle_thickness': 'Line thickness',
        'reticle_thickness_tip': 'Stroke thickness in pixels for the built-in vector reticle (2px is symmetric and sharpest).',
        'reticle_outline': 'Pure black outline',
        'reticle_outline_tip': 'Draws a crisp 1px black outline around the vector reticle for high visibility on bright terrain.',
        'reticle_idle_color': 'Idle color (off target)',
        'reticle_idle_color_tip': 'Vector reticle color when not aiming at an enemy tank.',
        'distinct_zero_color': 'Distinct color for 0% / forced ricochet / crit-only',
        'distinct_zero_color_tip': 'Highlights 0%, forced ricochets and module-only hits. Colorblind native frames share the low-probability color.',
        'alpha_by_tier': 'Dual-code opacity by tier (low prob dimmer)',
        'alpha_by_tier_tip': 'Dims the reticle at low probabilities. Indicator opacity is independent.',
        'reset_defaults': 'Keep master switch and HUD positions',
        'reset_defaults_btn': 'Reset Defaults',
        'info_mechanics': 'Vanilla yellow spans 6.5%-93.5% pen chance (sigma = 8.25%). For Modern HE, vector mode can change the reticle’s appearance without changing the stock penetration result.',
        'tier5_section': '5-Tier & Built-in Multi-Frame cutoffs',
        'tier5_presets': '4-cutoff presets',
        'tier5_preset_balanced': '90/65/35/10',
        'tier5_preset_conservative': '95/75/45/15',
        'tier5_preset_aggressive': '80/55/30/10',
        'tier5_preset_vanilla': '93/70/35/7',
        'tier3_section': '3-Tier custom cutoffs',
        'tier3_presets': '3-Tier quick cutoffs',
        'gradient_threshold_hint': 'Continuous gradient interpolates smoothly across the color ramp; discrete cutoffs are not used.',
        'tier_high': 'Very High >=',
        'tier_good': 'High >=',
        'tier_mid': 'Coin Flip >=',
        'tier_low': 'Low >=',
        'tier_name_5': 'Very High',
        'tier_name_4': 'High',
        'tier_name_3': 'Coin Flip',
        'tier_name_2': 'Low',
        'tier_name_1': 'Very Low',
        'tier_name_0': '0% / Ricochet',
        'custom_tier_colors': 'Override 5-tier colors with custom swatches below',
        'custom_tier_colors_tip': 'When enabled, replaces the active palette colors per tier using the dropdowns (or #RRGGBB in config.json).',
        'tier5_color_5': 'Tier 5 (Very High)',
        'tier5_color_4': 'Tier 4 (High)',
        'tier5_color_3': 'Tier 3 (Coin Flip)',
        'tier5_color_2': 'Tier 2 (Low)',
        'tier5_color_1': 'Tier 1 (Very Low)',
        'zero_color': '0% / Ricochet / Crit-only',
        'reset_custom_colors': 'Custom swatches',
        'reset_custom_colors_btn': 'Reset to Palette Defaults',
        'green_threshold': 'Green threshold >=',
        'red_threshold': 'Red threshold <=',
        'show_probability_text': 'Show indicator near reticle',
        'show_probability_text_tip': 'Drag with Ctrl + left mouse button in battle. Turn off to show only the reticle.',
        'indicator_style': 'Indicator style',
        'indicator_style_tip': 'Down or cross: low chance. Up or check: high chance. Double marks show the extremes in 5-tier mode. A question mark means uncertain; a slashed circle means no penetration or ricochet.',
        'show_armor_details': 'Show penetration / effective armor (mm)',
        'show_armor_details_tip': 'First number is your average penetration at this range; second is the effective armor required, including losses before the main armor. Example: 10% (124/138) means 124 mm average penetration vs 138 mm required.',
        'text_font_size': 'Indicator size',
        'text_alpha': 'Indicator opacity',
        'text_shadow': 'Show indicator shadow',
        'text_backplate': 'Tactical backplate',
        'text_backplate_tip': 'Adds a translucent dark background behind the outlined indicator (Gameface).',
        'disable_dragging': 'Lock indicator position (disable Ctrl+Drag)',
        'reset_position': 'Indicator position',
        'reset_position_btn': 'Reset Arcade & Sniper Position',
        'debug_logging': 'Log reticle and penetration diagnostics [TPR_DEBUG]',
        'opt_auto': 'Auto (Follow Game Colorblind)',
        'opt_tiers_5': '5-Tier Discrete (Recommended)',
        'opt_tiers_3': '3-Tier Custom Thresholds',
        'opt_native_frames': 'Built-in Multi-Frame (No Tint)',
        'opt_gradient': 'Continuous RGB Gradient (Legacy)',
        'opt_standard': 'Standard (Red -> Orange -> Yellow -> Green)',
        'opt_high_contrast': 'High Contrast (Magenta -> Red -> Yellow -> Mint)',
        'opt_dim_noise': 'Dim Noise (Dark Red -> Yellow -> Bright Mint)',
        'opt_vanilla_split': 'Vanilla Split (Subdivide 6.5%-93.5% Yellow)',
        'opt_colorblind': 'Colorblind (Purple -> Pink -> Yellow -> Cyan)',
        'opt_wargaming_cb': 'WoT Colorblind (Purple -> Pink -> Yellow)',
        'opt_reticle_red_blue': 'CVD Red-Blue (All-Type Safe, Red -> Yellow -> Blue)',
        'opt_okabe_ito': 'CVD Okabe-Ito (Vermilion -> Orange -> Yellow -> Blue)',
        'opt_ibm_cvd': 'CVD IBM High-Sat (Indigo -> Magenta -> Orange -> Blue)',
        'opt_cividis': 'CVD Cividis (Dark Navy -> Gray -> Gold, Mono-Lum)',
        'opt_percent': 'Percent (92%)',
        'opt_dots': '5-Dot Energy Bar (5 circles)',
        'opt_symbols': 'Tactical Symbols (Crosses & Checks)',
        'opt_chevrons': 'Tactical Symbols (Chevrons)',
        'opt_percent_dots': 'Percent + 5-Dot Bar',
        'opt_vector_cross': 'HD Vector Crosshair',
        'opt_vector_cross_gap': 'Tactical Hollow Crosshair (Gap + Dot)',
        'opt_vector_dot': 'Precision Center Dot',
        'opt_vector_circle': 'Tactical Circle + Dot',
        'opt_vector_chevron': 'A-Shape Chevron',
        'opt_vanilla': 'Vanilla Compatibility (Default)',
        'col_preset': 'Use Palette Default',
        'col_emerald': 'Emerald Green',
        'col_cyan_green': 'Mint / Cyan-Green',
        'col_lime': 'Lime Yellow-Green',
        'col_yellow': 'Bright Yellow',
        'col_amber': 'Amber Gold',
        'col_orange': 'Orange',
        'col_red': 'Vivid Red',
        'col_dark_red': 'Dim Dark Red',
        'col_magenta': 'Magenta',
        'col_purple': 'Purple',
        'col_cyan': 'Cyan',
        'col_white': 'White',
        'col_slate': 'Cool Slate Gray',
    },
    'zh_cn': {
        'mod_name': '精算击穿准星',
        'mod_desc': '基于正态分布精确计算击穿概率并动态着色准星（AP/APCR/HEAT/传统 HE）。现代 HE 沿用原版击穿判定结果，但矢量模式仍可改变准星外观。',
        'tab_reticle': '准星配色',
        'tab_thresholds': '概率阈值',
        'tab_custom_colors': '自定义 5 档色',
        'tab_text': '指示器/文字',
        'tab_guide': '方案图鉴',
        'guide_palettes_label': '10 套内置配色速览',
        'guide_thresholds_label': '4 档分界阈值预设对比（5 色阶）',
        'guide_modes_label': '三大变色模式对比',
        'preview_label': '实时预览（3σ 正态分布与准星）',
        'preview_demo': '循环扫描演示',
        'status_applied': '已更新预览',
        'status_reset_pos': '指示器位置已重置',
        'language': '界面语言',
        'language_auto': '自动（跟随客户端）',
        'language_tip': '选择插件界面语言（自动跟随游戏客户端语言），更改应用后重新打开设置生效。',
        'color_mode': '准星变色模式',
        'color_mode_tip': '5 档离散色阶（推荐默认）：5 个清晰行动信号；3 档：红黄绿自定义分界；原版多色帧：无滤镜 SWF 内置帧；连续渐变：旧版/进阶平滑 RGB。',
        'color_palette': '配色方案',
        'color_palette_tip': '选择“自动”时跟随游戏内色盲模式开关。',
        'reticle_style': '准星造型',
        'reticle_style_tip': '自绘矢量模式在原生炮口节点内 0 延迟绘制高精度准星，100% 真彩无偏色且带纯黑描边；如需保留原版特殊造型或第三方准星包，可选「原版准星兼容」。',
        'reticle_size': '准星大小',
        'reticle_size_tip': '调整自绘矢量准星的整体缩放比例。',
        'reticle_thickness': '线条粗细',
        'reticle_thickness_tip': '自绘矢量准星线宽（2px 对称最锐利，不发虚）。',
        'reticle_outline': '纯黑清晰描边',
        'reticle_outline_tip': '为矢量准星绘制 1px 纯黑描边，雪地/亮背景下依然清晰可见。',
        'reticle_idle_color': '未瞄准敌车时颜色',
        'reticle_idle_color_tip': '矢量准星在空闲状态（未指敌方坦克）下的显示颜色。',
        'distinct_zero_color': '0% / 强制跳弹 / 仅坏模块单独高亮',
        'distinct_zero_color_tip': '高亮 0%、强制跳弹和仅损伤外部模块的命中。色盲原版色帧下与低概率共用颜色。',
        'alpha_by_tier': '颜色 + 透明度双编码（低概率略暗淡）',
        'alpha_by_tier_tip': '低击穿率时降低准星的不透明度。指示器不透明度单独设置，不随档位变化。',
        'reset_defaults': '保留总开关和指示器位置',
        'reset_defaults_btn': '恢复默认设置',
        'info_mechanics': '原版黄准星覆盖 6.5%~93.5% 击穿率（σ=8.25%）。使用现代 HE 时，矢量模式可改变准星外观，不影响原版击穿判定结果。',
        'tier5_section': '5 档色阶 / 原版内置多色帧分界线',
        'tier5_presets': '4 档分界预设',
        'tier5_preset_balanced': '90/65/35/10',
        'tier5_preset_conservative': '95/75/45/15',
        'tier5_preset_aggressive': '80/55/30/10',
        'tier5_preset_vanilla': '93/70/35/7',
        'tier3_section': '3 档自定义分界线',
        'tier3_presets': '3 档常用分界预设',
        'gradient_threshold_hint': '连续真彩渐变按色带平滑插值，无需设置离散分界阈值。',
        'tier_high': '稳穿 >=',
        'tier_good': '高概率 >=',
        'tier_mid': '五五开 >=',
        'tier_low': '偏低 >=',
        'tier_name_5': '稳穿',
        'tier_name_4': '高概率',
        'tier_name_3': '五五开',
        'tier_name_2': '偏低',
        'tier_name_1': '极低',
        'tier_name_0': '0%/跳弹',
        'custom_tier_colors': '启用下方 5 档自定义颜色覆盖',
        'custom_tier_colors_tip': '开启后，按下方下拉框逐档覆盖当前配色方案（也支持在 config.json 中填 #RRGGBB）。',
        'tier5_color_5': '第 5 档（稳穿）',
        'tier5_color_4': '第 4 档（高概率）',
        'tier5_color_3': '第 3 档（五五开）',
        'tier5_color_2': '第 2 档（偏低）',
        'tier5_color_1': '第 1 档（极低）',
        'zero_color': '0% / 跳弹 / 仅坏模块',
        'reset_custom_colors': '自定义色板重置',
        'reset_custom_colors_btn': '恢复为当前预设默认色',
        'green_threshold': '亮绿阈值 >=',
        'red_threshold': '亮红阈值 <=',
        'show_probability_text': '在准星旁显示击穿指示器',
        'show_probability_text_tip': '战斗中按住 Ctrl + 鼠标左键拖动位置。关闭后仅显示准星。',
        'indicator_style': '指示器样式',
        'indicator_style_tip': '向下箭头或叉号表示低概率，向上箭头或对勾表示高概率。五档模式下双符号表示极低或稳穿。问号表示不确定，禁止符号表示无法击穿或跳弹。',
        'show_armor_details': '显示我方穿深 / 等效装甲（毫米）',
        'show_armor_details_tip': '前一个数值是我方炮弹在当前距离的平均穿深，后一个数值是敌方等效装甲需求（计入命中主装甲前的穿深损耗）。例如 10% (124/138) 表示平均穿深 124 毫米，需要 138 毫米。',
        'text_font_size': '指示器字号',
        'text_alpha': '指示器不透明度',
        'text_shadow': '显示指示器阴影',
        'text_backplate': '战术底板',
        'text_backplate_tip': '在高清描边指示器下方添加半透明深色背景，方便在复杂地形上读数（需 Gameface）。',
        'disable_dragging': '锁定指示器位置（禁用 Ctrl+拖动）',
        'reset_position': '指示器位置重置',
        'reset_position_btn': '重置街机/狙击位置',
        'debug_logging': '记录准星和穿深诊断日志 [TPR_DEBUG]',
        'opt_auto': '自动（跟随游戏色盲设置）',
        'opt_tiers_5': '5 档离散色阶（推荐默认）',
        'opt_tiers_3': '3 档自定义阈值',
        'opt_native_frames': '原版内置多色帧（无滤镜）',
        'opt_gradient': '连续真彩渐变（旧版/进阶）',
        'opt_standard': '标准配色（红 -> 橙 -> 黄 -> 绿）',
        'opt_high_contrast': '高辨识度（紫红 -> 红 -> 明黄 -> 翠青）',
        'opt_dim_noise': '亮度降噪（暗红 -> 明黄 -> 亮翠青）',
        'opt_vanilla_split': '原版盲区细分（细分 6.5%–93.5% 黄区）',
        'opt_colorblind': '色盲增强（紫 -> 粉 -> 黄 -> 青蓝）',
        'opt_wargaming_cb': '原版色盲（紫 -> 粉 -> 明黄）',
        'opt_reticle_red_blue': '色盲全能 · 增强红蓝（红 -> 橘 -> 明黄 -> 蓝）',
        'opt_okabe_ito': '色盲标准 · Okabe-Ito（朱红 -> 橙 -> 黄 -> 蓝）',
        'opt_ibm_cvd': '色盲醒目 · IBM（靛紫 -> 洋红 -> 亮橙 -> 亮蓝）',
        'opt_cividis': '色盲金标准 · Cividis（藏蓝 -> 灰 -> 明黄）',
        'opt_percent': '百分比（92%）',
        'opt_dots': '5 格能量点（圆点）',
        'opt_symbols': '战术符号（叉号与对勾）',
        'opt_chevrons': '战术符号（双向箭头）',
        'opt_percent_dots': '百分比 + 5 格能量点',
        'opt_vector_cross': '高清矢量十字线',
        'opt_vector_cross_gap': '战术中空十字（中心留空 + 小点）',
        'opt_vector_dot': '精准中心点',
        'opt_vector_circle': '战术圆圈 + 中心点',
        'opt_vector_chevron': 'A 字型战术箭头',
        'opt_vanilla': '原版准星兼容（默认）',
        'col_preset': '跟随当前配色预设',
        'col_emerald': '翠绿',
        'col_cyan_green': '翠青绿',
        'col_lime': '荧光黄绿',
        'col_yellow': '明黄',
        'col_amber': '琥珀金黄',
        'col_orange': '橘橙',
        'col_red': '鲜红',
        'col_dark_red': '暗红（降噪）',
        'col_magenta': '紫红 / 洋红',
        'col_purple': '紫色',
        'col_cyan': '青蓝',
        'col_white': '纯白',
        'col_slate': '冷灰蓝',
    },
}


def _normalize_language_code(raw_code):
    if not isinstance(raw_code, STRING_TYPES):
        return 'auto'
    code = raw_code.strip().lower().replace('-', '_')
    if not code or code == 'auto':
        return 'auto'
    language = code.partition('_')[0]
    if language in ('zh', 'cn'):
        return 'zh_cn'
    if code in _LOCALIZATION:
        return code
    if language in _LOCALIZATION:
        return language
    return 'en'


def _detect_client_language():
    raw = None
    try:
        from helpers import getLanguageCode
        raw = getLanguageCode()
    except Exception:
        raw = None
    if not raw:
        try:
            from helpers import getClientLanguage
            raw = getClientLanguage()
        except Exception:
            raw = None
    if not raw or not isinstance(raw, STRING_TYPES):
        return 'en'
    normalized = _normalize_language_code(raw)
    return normalized if normalized in _LOCALIZATION else 'en'


def _resolve_language_code(lang_setting='auto'):
    normalized = _normalize_language_code(lang_setting)
    if normalized == 'auto':
        return _detect_client_language()
    return normalized if normalized in _LOCALIZATION else 'en'


def _get_text_table(lang_setting='auto'):
    return _LOCALIZATION.get(_resolve_language_code(lang_setting), _LOCALIZATION['en'])


def _language_option_labels():
    labels = [_TEXT['language_auto']]
    for code in _LANGUAGE_CODES[1:]:
        labels.append('%s (%s)' % (_LANGUAGE_NATIVE_NAMES.get(code, code), code))
    return labels


_TEXT = _get_text_table('auto')


def log(message):
    try:
        LOG_WARNING(LOG_PREFIX + str(message))
    except Exception:
        pass


_last_debug_log_time = 0.0


def _debug_log(message, force=False):
    global _last_debug_log_time
    if not SETTINGS.get('debug_logging', False):
        return
    now = 0.0
    if BigWorld is not None:
        try:
            now = float(BigWorld.time())
        except Exception:
            now = 0.0
    if not force and now > 0.0 and (now - _last_debug_log_time) < 0.5:
        return
    _last_debug_log_time = now
    log('[TPR_DEBUG] ' + str(message))


# =============================================================================
# Settings & Configuration
# =============================================================================

COLOR_MODE_OPTIONS = ('tiers_5', 'tiers_3', 'native_frames', 'gradient')
COLOR_PALETTE_OPTIONS = (
    'auto',
    'standard',
    'high_contrast',
    'dim_noise',
    'vanilla_split',
    'reticle_red_blue',
    'okabe_ito',
    'ibm_cvd',
    'cividis',
    'colorblind',
    'wargaming_cb',
)
INDICATOR_STYLE_OPTIONS = ('percent', 'dots', 'symbols', 'percent_dots', 'chevrons')
RETICLE_STYLE_OPTIONS = (
    'vector_cross',
    'vector_cross_gap',
    'vector_dot',
    'vector_circle',
    'vector_chevron',
    'vanilla',
)
VECTOR_RETICLE_STYLES = (
    'vector_cross',
    'vector_cross_gap',
    'vector_dot',
    'vector_circle',
    'vector_chevron',
)
RETICLE_IDLE_COLOR_OPTIONS = (
    'white',
    'cyan',
    'emerald',
    'yellow',
    'slate',
)
NAMED_COLOR_OPTIONS = (
    'preset',
    'emerald',
    'cyan_green',
    'lime',
    'yellow',
    'amber',
    'orange',
    'red',
    'dark_red',
    'magenta',
    'purple',
    'cyan',
    'white',
    'slate',
)
TIER5_COLOR_KEYS = (
    'tier5_color_1',
    'tier5_color_2',
    'tier5_color_3',
    'tier5_color_4',
    'tier5_color_5',
)
FONT_SIZE_OPTIONS = (12, 14, 16, 18, 20, 22, 24, 28, 32)

POSITION_SETTING_KEYS = (
    'offset_x_arcade',
    'offset_y_arcade',
    'offset_x_sniper',
    'offset_y_sniper',
)

DEFAULT_SETTINGS = {
    'enabled': True,
    'language': 'auto',
    'reticle_style': 'vanilla',
    'reticle_size': 0.8,
    'reticle_thickness': 2,
    'reticle_outline': True,
    'reticle_idle_color': 'white',
    'color_mode': 'tiers_5',
    'color_palette': 'high_contrast',
    'distinct_zero_color': False,
    'alpha_by_tier': False,
    'custom_tier_colors': False,
    'tier5_color_5': 'preset',
    'tier5_color_4': 'preset',
    'tier5_color_3': 'preset',
    'tier5_color_2': 'preset',
    'tier5_color_1': 'preset',
    'zero_color': 'preset',
    'tier_high': 80,
    'tier_good': 55,
    'tier_mid': 30,
    'tier_low': 10,
    'green_threshold': 75,
    'red_threshold': 25,
    'show_probability_text': True,
    'indicator_style': 'percent',
    'show_armor_details': True,
    'text_font_size': 24,
    'text_backplate': False,
    'text_alpha': 0.95,
    'text_shadow': True,
    'disable_dragging': False,
    'offset_x_arcade': 0.0,
    'offset_y_arcade': 0.045,
    'offset_x_sniper': 0.0,
    'offset_y_sniper': 0.045,
    'preview_demo': True,
    'debug_logging': False,
}

SETTING_OPTIONS = {
    'language': _LANGUAGE_CODES,
    'reticle_style': RETICLE_STYLE_OPTIONS,
    'reticle_idle_color': RETICLE_IDLE_COLOR_OPTIONS,
    'color_mode': COLOR_MODE_OPTIONS,
    'color_palette': COLOR_PALETTE_OPTIONS,
    'indicator_style': INDICATOR_STYLE_OPTIONS,
    'tier5_color_5': NAMED_COLOR_OPTIONS,
    'tier5_color_4': NAMED_COLOR_OPTIONS,
    'tier5_color_3': NAMED_COLOR_OPTIONS,
    'tier5_color_2': NAMED_COLOR_OPTIONS,
    'tier5_color_1': NAMED_COLOR_OPTIONS,
    'zero_color': NAMED_COLOR_OPTIONS,
    'text_font_size': FONT_SIZE_OPTIONS,
}

SETTINGS = copy.deepcopy(DEFAULT_SETTINGS)
SETTINGS_TEMPLATE = None


def _clamp(value, low, high):
    return max(low, min(high, value))


def _to_bool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, INTEGER_TYPES):
        return bool(value)
    if isinstance(value, STRING_TYPES):
        low = value.strip().lower()
        if low in ('1', 'true', 'yes', 'on'):
            return True
        if low in ('0', 'false', 'no', 'off'):
            return False
    return default


def _to_int(value, default):
    try:
        if isinstance(value, bool):
            return default
        return int(round(float(value)))
    except Exception:
        return default


def _to_float(value, default):
    try:
        if isinstance(value, bool):
            return default
        return float(value)
    except Exception:
        return default


def _sanitize_color_override(value):
    if isinstance(value, STRING_TYPES):
        text = value.strip()
        low = text.lower()
        if low in NAMED_COLOR_OPTIONS:
            return low
        if len(text) == 7 and text[0] == '#':
            try:
                int(text[1:], 16)
                return '#' + text[1:].upper()
            except Exception:
                pass
    return 'preset'


def sanitize_settings(raw):
    source = raw if isinstance(raw, dict) else {}
    cleaned = copy.deepcopy(DEFAULT_SETTINGS)

    for key in ('enabled', 'reticle_outline', 'distinct_zero_color', 'alpha_by_tier', 'custom_tier_colors',
                'show_probability_text', 'show_armor_details', 'text_shadow', 'text_backplate',
                'disable_dragging', 'preview_demo', 'debug_logging'):
        cleaned[key] = _to_bool(source.get(key, cleaned[key]), cleaned[key])

    ret_style = source.get('reticle_style', cleaned['reticle_style'])
    cleaned['reticle_style'] = ret_style if ret_style in RETICLE_STYLE_OPTIONS else DEFAULT_SETTINGS['reticle_style']

    cleaned['reticle_size'] = round(_clamp(_to_float(source.get('reticle_size', cleaned['reticle_size']), cleaned['reticle_size']), 0.6, 2.0), 1)
    cleaned['reticle_thickness'] = int(_clamp(_to_int(source.get('reticle_thickness', cleaned['reticle_thickness']), cleaned['reticle_thickness']), 1, 4))

    idle_col = source.get('reticle_idle_color', cleaned['reticle_idle_color'])
    cleaned['reticle_idle_color'] = idle_col if idle_col in RETICLE_IDLE_COLOR_OPTIONS else DEFAULT_SETTINGS['reticle_idle_color']

    lang = source.get('language', cleaned['language'])
    if isinstance(lang, INTEGER_TYPES) and not isinstance(lang, bool):
        idx = int(lang)
        cleaned['language'] = _LANGUAGE_CODES[idx] if 0 <= idx < len(_LANGUAGE_CODES) else DEFAULT_SETTINGS['language']
    else:
        norm_lang = _normalize_language_code(lang)
        cleaned['language'] = norm_lang if norm_lang in _LANGUAGE_CODES else DEFAULT_SETTINGS['language']

    mode = source.get('color_mode', cleaned['color_mode'])
    cleaned['color_mode'] = mode if mode in COLOR_MODE_OPTIONS else DEFAULT_SETTINGS['color_mode']

    palette = source.get('color_palette', cleaned['color_palette'])
    cleaned['color_palette'] = palette if palette in COLOR_PALETTE_OPTIONS else DEFAULT_SETTINGS['color_palette']

    ind_style = source.get('indicator_style', cleaned['indicator_style'])
    cleaned['indicator_style'] = ind_style if ind_style in INDICATOR_STYLE_OPTIONS else DEFAULT_SETTINGS['indicator_style']

    for key in TIER5_COLOR_KEYS + ('zero_color',):
        cleaned[key] = _sanitize_color_override(source.get(key, cleaned[key]))

    # Sanitize 5-tier thresholds (maintain strict descending order: high > good > mid > low)
    t_high = int(_clamp(_to_int(source.get('tier_high', cleaned['tier_high']), cleaned['tier_high']), 55, 99))
    t_good = int(_clamp(_to_int(source.get('tier_good', cleaned['tier_good']), cleaned['tier_good']), 35, 95))
    t_mid = int(_clamp(_to_int(source.get('tier_mid', cleaned['tier_mid']), cleaned['tier_mid']), 15, 80))
    t_low = int(_clamp(_to_int(source.get('tier_low', cleaned['tier_low']), cleaned['tier_low']), 1, 50))
    if t_good >= t_high:
        t_good = max(35, t_high - 5)
    if t_mid >= t_good:
        t_mid = max(15, t_good - 5)
    if t_low >= t_mid:
        t_low = max(1, t_mid - 5)
    cleaned['tier_high'] = t_high
    cleaned['tier_good'] = t_good
    cleaned['tier_mid'] = t_mid
    cleaned['tier_low'] = t_low

    # Sanitize 3-tier thresholds (green > red)
    g_thr = int(_clamp(_to_int(source.get('green_threshold', cleaned['green_threshold']), cleaned['green_threshold']), 50, 99))
    r_thr = int(_clamp(_to_int(source.get('red_threshold', cleaned['red_threshold']), cleaned['red_threshold']), 1, 50))
    if r_thr >= g_thr:
        r_thr = max(1, g_thr - 5)
    cleaned['green_threshold'] = g_thr
    cleaned['red_threshold'] = r_thr

    fs = _to_int(source.get('text_font_size', cleaned['text_font_size']), cleaned['text_font_size'])
    if fs not in FONT_SIZE_OPTIONS:
        fs = min(FONT_SIZE_OPTIONS, key=lambda x: abs(x - fs))
    cleaned['text_font_size'] = fs

    cleaned['text_alpha'] = round(_clamp(_to_float(source.get('text_alpha', cleaned['text_alpha']), cleaned['text_alpha']), 0.1, 1.0), 2)

    for key in POSITION_SETTING_KEYS:
        cleaned[key] = round(_clamp(_to_float(source.get(key, cleaned[key]), cleaned[key]), -0.5, 0.5), 4)

    return cleaned


def _without_position_settings(payload):
    if not isinstance(payload, dict):
        return {}
    return dict((k, v) for k, v in payload.items() if k not in POSITION_SETTING_KEYS)


def _apply_language_setting():
    global _TEXT
    _TEXT = _get_text_table(SETTINGS.get('language', 'auto'))


def load_config():
    global SETTINGS
    loaded = {}
    if os.path.isfile(CONFIG_RELATIVE_PATH):
        try:
            handle = open(CONFIG_RELATIVE_PATH, 'r')
            try:
                loaded = json.load(handle)
            finally:
                handle.close()
        except Exception:
            LOG_CURRENT_EXCEPTION()
            loaded = {}
    SETTINGS = sanitize_settings(loaded)
    _apply_language_setting()
    if not os.path.isfile(CONFIG_RELATIVE_PATH):
        save_config()


def save_config():
    try:
        parent = os.path.dirname(CONFIG_RELATIVE_PATH)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        handle = open(CONFIG_RELATIVE_PATH, 'w')
        try:
            json.dump(SETTINGS, handle, indent=4, sort_keys=True)
        finally:
            handle.close()
    except Exception:
        LOG_CURRENT_EXCEPTION()


# =============================================================================
# Penetration Probability Math
# =============================================================================

def compute_penetration_probability(piercing_percent, randomization=0.25, jet_scale=1.0):
    """
    Compute exact shell penetration probability in [0.0, 1.0] given:
      - piercing_percent: WoT's _CrosshairShotResults piercingPercent
          = 100.0 + (penetrationArmor - remainingMeanPP) / fullPP * 100.0
          (for direct hits: penetrationArmor / fullPP * 100.0)
      - randomization: shell.piercingPowerRandomization (standard = 0.25)
      - jet_scale: HEAT jet penetration loss multiplier in (0, 1] after spaced armor

    WoT penetration RNG follows N(1.0, sigma^2) truncated to [1-r, 1+r] with
    sigma = 0.33 * r (0.0825 for +/-25%, i.e., +/-3.0303 sigma).
    """
    if piercing_percent is None:
        return 0.0
    pp_pct = float(piercing_percent)
    r = float(randomization) if randomization is not None else 0.25
    scale = float(jet_scale) if jet_scale is not None and jet_scale > 0.0 else 1.0
    eff_r = r * scale

    if eff_r <= 1e-6:
        return 1.0 if pp_pct <= 100.0 else 0.0

    low_bound = (1.0 - eff_r) * 100.0
    high_bound = (1.0 + eff_r) * 100.0
    if pp_pct <= low_bound:
        return 1.0
    if pp_pct >= high_bound:
        return 0.0

    sigma = PENETRATION_SIGMA_FACTOR * eff_r
    z = ((pp_pct / 100.0) - 1.0) / sigma
    prob = 0.5 * math.erfc(z / _SQRT2)
    return _clamp(prob, 0.0, 1.0)


def compute_probability_from_remaining_bounds(min_pp_left, max_pp_left, randomization=0.25):
    """
    Compute probability from (minPiercingPower, maxPiercingPower) remaining after
    subtracting main armor. Useful when HEAT jet loss attenuates the +/-r span.
    """
    if min_pp_left is None or max_pp_left is None:
        return 0.0
    min_left = float(min_pp_left)
    max_left = float(max_pp_left)
    if min_left >= 0.0:
        return 1.0
    if max_left <= 0.0:
        return 0.0
    half_span = 0.5 * (max_left - min_left)
    if half_span <= 1e-6:
        return 1.0 if (min_left + max_left) >= 0.0 else 0.0
    mid_left = 0.5 * (min_left + max_left)
    sigma_mm = PENETRATION_SIGMA_FACTOR * half_span
    z = -mid_left / sigma_mm
    return _clamp(0.5 * math.erfc(z / _SQRT2), 0.0, 1.0)


class ShotProbabilitySample(object):
    """Telemetry captured during a single _CrosshairShotResults.getShotResult() call."""

    __slots__ = (
        'outcome',
        'is_modern_he',
        'probability',
        'piercing_percent',
        'penetration_armor',
        'required_pp',
        'full_pp',
        'randomization',
        'shot_result',
        'ricochet',
        'crit_only',
        'trace',
    )

    def __init__(self):
        self.outcome = 'none'         # 'none' | 'modern_he' | 'main_armor' | 'ricochet' | 'no_damage'
        self.is_modern_he = False
        self.probability = None       # float in [0.0, 1.0] or None
        self.piercing_percent = None
        self.penetration_armor = None
        self.required_pp = None
        self.full_pp = 0.0
        self.randomization = 0.25
        self.shot_result = SHOT_RESULT.UNDEFINED
        self.ricochet = False
        self.crit_only = False
        self.trace = None


# Per-call stack for _CrosshairShotResults hooks (reentrant-safe)
_CAPTURE_STACK = []
_LAST_SAMPLE_BY_MARKER = {}
_LAST_SAMPLE = None


def _finalize_sample(sample, shot_result):
    sample.shot_result = shot_result
    if shot_result in (SHOT_RESULT.EMPTY, SHOT_RESULT.UNDEFINED):
        sample.outcome = 'none'
        sample.probability = None
        return sample
    if sample.is_modern_he:
        sample.outcome = 'modern_he'
        sample.probability = None
        return sample
    if sample.outcome == 'main_armor' and sample.probability is not None:
        return sample
    if sample.ricochet:
        sample.outcome = 'ricochet'
        sample.probability = 0.0
        return sample
    # No main-armor layer reached (e.g. stopped by spaced armor or external module only)
    sample.outcome = 'no_damage'
    sample.crit_only = True
    sample.probability = 0.0
    return sample


# =============================================================================
# Color Engine (Perceptual Multi-Stop Gradients, Discrete Tiers, Native Frames)
# =============================================================================

# Calibrated gradient stops: (probability in [0.0, 1.0], (R, G, B))
# Tuned for high contrast & zero muddy mid-tones against dark/bright terrain.
_GRADIENT_STOPS = {
    'standard': (
        (0.000, (255, 28, 28)),     # Vivid Red
        (0.200, (255, 92, 16)),     # Red-Orange
        (0.500, (255, 190, 0)),     # Bright Amber / Gold
        (0.750, (212, 255, 16)),    # Lime-Yellow
        (0.935, (28, 255, 64)),     # Vivid Green
        (1.000, (20, 255, 76)),     # Pure Green
    ),
    'high_contrast': (
        (0.000, (214, 40, 114)),    # Magenta
        (0.220, (255, 48, 32)),     # Vivid Red
        (0.500, (255, 230, 0)),     # Pure Yellow
        (0.750, (156, 255, 26)),    # Lime
        (0.935, (0, 245, 160)),     # Mint Cyan-Green
        (1.000, (0, 255, 178)),     # Bright Mint
    ),
    'dim_noise': (
        (0.000, (140, 45, 45)),     # Dim Dark Red
        (0.250, (200, 90, 40)),     # Muted Brick Orange
        (0.500, (255, 217, 59)),    # Bright Yellow
        (0.750, (110, 255, 62)),    # Vivid Lime Green
        (0.935, (0, 255, 170)),     # Bright Mint
        (1.000, (0, 255, 185)),     # Peak Mint
    ),
    'vanilla_split': (
        (0.000, (236, 48, 48)),     # Vanilla Red
        (0.065, (236, 48, 48)),     # Vanilla Red Edge
        (0.200, (255, 132, 32)),    # Warm Orange
        (0.500, (255, 230, 0)),     # Pure Yellow
        (0.780, (184, 255, 46)),    # Yellow-Green
        (0.935, (46, 230, 64)),     # Vanilla Green
        (1.000, (46, 230, 64)),     # Vanilla Green
    ),
    'reticle_red_blue': (
        (0.000, (215, 25, 28)),     # Strong Red
        (0.250, (244, 109, 67)),    # Warm Coral-Orange
        (0.500, (255, 230, 0)),     # Bright Yellow
        (0.750, (102, 194, 255)),   # Sky Blue
        (0.935, (0, 114, 178)),     # Safe Deep Blue
        (1.000, (0, 102, 168)),
    ),
    'okabe_ito': (
        (0.000, (213, 94, 0)),      # Vermilion
        (0.250, (230, 159, 0)),     # Orange
        (0.500, (240, 228, 66)),    # Yellow
        (0.750, (86, 180, 233)),    # Sky Blue
        (0.935, (0, 114, 178)),     # Blue
        (1.000, (0, 104, 168)),
    ),
    'ibm_cvd': (
        (0.000, (120, 94, 240)),    # Indigo 50
        (0.250, (220, 38, 127)),    # Magenta 50
        (0.500, (254, 97, 0)),      # Orange 40
        (0.750, (255, 176, 0)),     # Gold 20
        (0.935, (100, 143, 255)),   # Ultramarine 40
        (1.000, (86, 132, 255)),
    ),
    'cividis': (
        (0.000, (0, 34, 78)),       # Dark Navy
        (0.250, (53, 69, 108)),     # Slate Blue
        (0.500, (102, 105, 112)),   # Neutral Gray
        (0.750, (148, 142, 119)),   # Olive Gold
        (0.935, (254, 232, 56)),    # Bright Gold-Yellow
        (1.000, (255, 238, 72)),
    ),
    'colorblind': (
        (0.000, (132, 76, 255)),    # Deep Violet
        (0.250, (212, 86, 255)),    # Purple-Pink
        (0.500, (255, 128, 200)),   # Bright Pink
        (0.750, (255, 224, 64)),    # Bright Yellow
        (0.935, (0, 228, 255)),     # Vivid Cyan
        (1.000, (0, 238, 255)),     # Pure Cyan
    ),
    'wargaming_cb': (
        (0.000, (132, 86, 255)),    # WG Purple
        (0.500, (242, 138, 240)),   # WG Pink
        (0.935, (255, 232, 48)),    # WG Yellow
        (1.000, (255, 242, 64)),    # Bright Yellow
    ),
}

_TIER5_COLORS = {
    'standard': (
        (255, 28, 28),      # Tier 1: Very Low (< tier_low)
        (255, 96, 16),      # Tier 2: Low
        (255, 196, 0),      # Tier 3: Medium (coin flip)
        (192, 255, 24),     # Tier 4: High
        (24, 255, 64),      # Tier 5: Very High (>= tier_high)
    ),
    'high_contrast': (
        (214, 40, 114),     # Tier 1: Magenta (distinct from red in peripheral vision)
        (255, 48, 32),      # Tier 2: Vivid Red
        (255, 230, 0),      # Tier 3: Pure Yellow
        (156, 255, 26),     # Tier 4: Lime
        (0, 245, 160),      # Tier 5: Mint Cyan-Green
    ),
    'dim_noise': (
        (140, 45, 45),      # Tier 1: Dim Dark Red (low visual noise)
        (200, 90, 40),      # Tier 2: Brick Orange
        (255, 217, 59),     # Tier 3: Bright Yellow
        (110, 255, 62),     # Tier 4: Vivid Lime
        (0, 255, 170),      # Tier 5: Bright Mint
    ),
    'vanilla_split': (
        (236, 48, 48),      # Tier 1: Vanilla Red
        (255, 132, 32),     # Tier 2: Warm Orange
        (255, 230, 0),      # Tier 3: Pure Yellow
        (184, 255, 46),     # Tier 4: Yellow-Green
        (46, 230, 64),      # Tier 5: Vanilla Green
    ),
    'reticle_red_blue': (
        (215, 25, 28),      # Tier 1: Strong Red
        (244, 109, 67),     # Tier 2: Coral-Orange
        (255, 230, 0),      # Tier 3: Bright Yellow
        (102, 194, 255),    # Tier 4: Sky Blue
        (0, 114, 178),      # Tier 5: Safe Blue
    ),
    'okabe_ito': (
        (213, 94, 0),       # Tier 1: Vermilion
        (230, 159, 0),      # Tier 2: Orange
        (240, 228, 66),     # Tier 3: Yellow
        (86, 180, 233),     # Tier 4: Sky Blue
        (0, 114, 178),      # Tier 5: Blue
    ),
    'ibm_cvd': (
        (120, 94, 240),     # Tier 1: Indigo
        (220, 38, 127),     # Tier 2: Magenta
        (254, 97, 0),       # Tier 3: Orange
        (255, 176, 0),      # Tier 4: Gold
        (100, 143, 255),    # Tier 5: Bright Blue
    ),
    'cividis': (
        (0, 34, 78),        # Tier 1: Dark Navy
        (53, 69, 108),      # Tier 2: Slate Blue
        (102, 105, 112),    # Tier 3: Neutral Gray
        (148, 142, 119),    # Tier 4: Olive Gold
        (254, 232, 56),     # Tier 5: Bright Yellow-Gold
    ),
    'colorblind': (
        (132, 76, 255),     # Tier 1: Violet
        (216, 92, 255),     # Tier 2: Magenta
        (255, 152, 196),    # Tier 3: Pink
        (255, 226, 64),     # Tier 4: Yellow
        (0, 228, 255),      # Tier 5: Cyan
    ),
    'wargaming_cb': (
        (132, 86, 255),     # Tier 1: Purple
        (186, 112, 250),    # Tier 2: Violet-Pink
        (242, 146, 238),    # Tier 3: Pink
        (255, 196, 120),    # Tier 4: Peach-Yellow
        (255, 232, 48),     # Tier 5: Bright Yellow
    ),
}

_TIER3_COLORS = {
    'standard': (
        (255, 28, 28),      # Red
        (255, 184, 0),      # Orange/Amber
        (28, 255, 64),      # Green
    ),
    'high_contrast': (
        (255, 48, 32),      # Vivid Red
        (255, 230, 0),      # Pure Yellow
        (0, 245, 160),      # Mint Cyan-Green
    ),
    'dim_noise': (
        (168, 52, 52),      # Dim Red
        (255, 217, 59),     # Bright Yellow
        (0, 255, 170),      # Bright Mint
    ),
    'vanilla_split': (
        (236, 48, 48),      # Vanilla Red
        (255, 222, 52),     # Vanilla Yellow
        (46, 230, 64),      # Vanilla Green
    ),
    'reticle_red_blue': (
        (215, 25, 28),      # Red
        (255, 230, 0),      # Yellow
        (0, 114, 178),      # Safe Blue
    ),
    'okabe_ito': (
        (213, 94, 0),       # Vermilion
        (240, 228, 66),     # Yellow
        (0, 114, 178),      # Blue
    ),
    'ibm_cvd': (
        (220, 38, 127),     # Magenta
        (255, 176, 0),      # Gold
        (100, 143, 255),    # Bright Blue
    ),
    'cividis': (
        (0, 34, 78),        # Dark Navy
        (102, 105, 112),    # Neutral Gray
        (254, 232, 56),     # Bright Gold-Yellow
    ),
    'colorblind': (
        (132, 76, 255),     # Violet
        (255, 136, 204),    # Pink
        (0, 228, 255),      # Cyan
    ),
    'wargaming_cb': (
        (132, 86, 255),     # Purple
        (242, 146, 238),    # Pink
        (255, 232, 48),     # Yellow
    ),
}

_ZERO_SPECIAL_RGB = {
    'standard': (176, 72, 255),      # Distinct Violet-Purple for 0%/ricochet
    'high_contrast': (140, 96, 255), # Electric Indigo-Violet
    'dim_noise': (116, 76, 152),     # Muted Purple
    'vanilla_split': (168, 72, 255), # Purple
    'reticle_red_blue': (158, 72, 224),
    'okabe_ito': (204, 121, 167),    # Okabe-Ito Reddish Purple
    'ibm_cvd': (245, 248, 255),      # High-contrast White (distinct from indigo/magenta/orange/gold/blue)
    'cividis': (168, 72, 255),
    'colorblind': (100, 100, 128),   # Cool Slate-Gray/Indigo for 0%/ricochet
    'wargaming_cb': (100, 100, 128),
}

# Approximate display RGB for crosshairControls.swf built-in frames so optional
# HUD indicators match native_frames mode cleanly instead of diverging to gradient RGB.
_NATIVE_FRAME_RGB = {
    'green': (58, 224, 58),
    'yellow': (242, 222, 52),
    'orange': (255, 132, 32),
    'red': (236, 48, 48),
    'purple': (168, 72, 255),
    'pink': (242, 146, 238),
}

_NAMED_COLOR_RGB = {
    'emerald': (24, 255, 64),
    'cyan_green': (0, 245, 160),
    'lime': (184, 255, 46),
    'yellow': (255, 230, 0),
    'amber': (255, 196, 0),
    'orange': (255, 112, 24),
    'red': (255, 36, 36),
    'dark_red': (140, 45, 45),
    'magenta': (214, 40, 114),
    'purple': (168, 72, 255),
    'cyan': (0, 228, 255),
    'white': (245, 248, 255),
    'slate': (108, 116, 140),
}

_COLORBLIND_PALETTES = (
    'colorblind',
    'wargaming_cb',
    'reticle_red_blue',
    'okabe_ito',
    'ibm_cvd',
    'cividis',
)

_TIER_ALPHA_MULTIPLIERS = {
    'zero': 0.55,
    'tier1': 0.60,
    'tier2': 0.72,
    'tier3': 0.88,
    'tier4': 0.96,
    'tier5': 1.00,
    'red': 0.68,
    'yellow': 0.88,
    'green': 1.00,
}

_TIER_DOT_BARS = {
    'zero': '○○○○○',
    'tier1': '●○○○○',
    'tier2': '●●○○○',
    'tier3': '●●●○○',
    'tier4': '●●●●○',
    'tier5': '●●●●●',
    'red': '●○○○○',
    'yellow': '●●●○○',
    'green': '●●●●●',
}

def _symbol_scale(low, high):
    return {
        'zero': '⊘',
        'tier1': low * 2, 'tier2': low, 'tier3': '?', 'tier4': high, 'tier5': high * 2,
        'red': low, 'yellow': '?', 'green': high,
    }


_TIER_SYMBOLS = {
    'symbols': _symbol_scale('×', '✓'),
    'chevrons': _symbol_scale('∨', '∧'),
}


def _hex_to_rgb(hex_str):
    if not isinstance(hex_str, STRING_TYPES):
        return None
    s = hex_str.strip()
    if len(s) == 7 and s[0] == '#':
        try:
            return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
        except Exception:
            return None
    return None


def _resolve_override_rgb(override_val, fallback_rgb):
    if not override_val or override_val == 'preset':
        return fallback_rgb
    if override_val in _NAMED_COLOR_RGB:
        return _NAMED_COLOR_RGB[override_val]
    parsed = _hex_to_rgb(override_val)
    if parsed is not None:
        return parsed
    return fallback_rgb


def get_resolved_tier5_colors(settings=None, is_colorblind=False):
    cfg = settings if settings is not None else SETTINGS
    palette = resolve_effective_palette(cfg.get('color_palette', DEFAULT_SETTINGS['color_palette']), is_colorblind)
    base = list(_TIER5_COLORS.get(palette, _TIER5_COLORS['standard']))
    if cfg.get('custom_tier_colors', False):
        for idx, key in enumerate(TIER5_COLOR_KEYS):
            base[idx] = _resolve_override_rgb(cfg.get(key, 'preset'), base[idx])
    return tuple(base)


def get_resolved_zero_color(settings=None, is_colorblind=False):
    cfg = settings if settings is not None else SETTINGS
    palette = resolve_effective_palette(cfg.get('color_palette', DEFAULT_SETTINGS['color_palette']), is_colorblind)
    base = _ZERO_SPECIAL_RGB.get(palette, _ZERO_SPECIAL_RGB['standard'])
    if cfg.get('custom_tier_colors', False):
        base = _resolve_override_rgb(cfg.get('zero_color', 'preset'), base)
    return base


def evaluate_tier_alpha_multiplier(tier_label, settings=None):
    cfg = settings if settings is not None else SETTINGS
    if not cfg.get('alpha_by_tier', False):
        return 1.0
    return float(_TIER_ALPHA_MULTIPLIERS.get(tier_label, 1.0))


def resolve_effective_palette(palette_setting, is_colorblind):
    if palette_setting == 'auto':
        return 'colorblind' if is_colorblind else 'standard'
    if palette_setting in _GRADIENT_STOPS:
        return palette_setting
    return 'standard'


def interpolate_gradient_rgb(probability, palette_name):
    stops = _GRADIENT_STOPS.get(palette_name, _GRADIENT_STOPS['standard'])
    p = _clamp(float(probability), 0.0, 1.0)
    if p <= stops[0][0]:
        return stops[0][1]
    for idx in range(len(stops) - 1):
        p0, c0 = stops[idx]
        p1, c1 = stops[idx + 1]
        if p <= p1:
            span = max(1e-6, p1 - p0)
            t = (p - p0) / span
            r = int(round(c0[0] + (c1[0] - c0[0]) * t))
            g = int(round(c0[1] + (c1[1] - c0[1]) * t))
            b = int(round(c0[2] + (c1[2] - c0[2]) * t))
            return (int(_clamp(r, 0, 255)), int(_clamp(g, 0, 255)), int(_clamp(b, 0, 255)))
    return stops[-1][1]


def evaluate_reticle_color(sample, settings=None, is_colorblind=False):
    """
    Map a ShotProbabilitySample to:
      (rgb_tuple, fallback_frame_name, tier_label)
    Assumes sample.outcome is one of ('main_armor', 'ricochet', 'no_damage').
    """
    cfg = settings if settings is not None else SETTINGS
    palette = resolve_effective_palette(cfg.get('color_palette', DEFAULT_SETTINGS['color_palette']), is_colorblind)
    mode = cfg.get('color_mode', 'tiers_5')
    distinct_zero = bool(cfg.get('distinct_zero_color', False))

    prob = 0.0 if sample.probability is None else _clamp(float(sample.probability), 0.0, 1.0)
    prob_pct = prob * 100.0
    is_zero_special = (
        sample.outcome in ('ricochet', 'no_damage') or prob <= 0.0005
    )

    t_high = float(cfg.get('tier_high', DEFAULT_SETTINGS['tier_high']))
    t_good = float(cfg.get('tier_good', DEFAULT_SETTINGS['tier_good']))
    t_mid = float(cfg.get('tier_mid', DEFAULT_SETTINGS['tier_mid']))
    t_low = float(cfg.get('tier_low', 10))
    g_thr = float(cfg.get('green_threshold', 75))
    r_thr = float(cfg.get('red_threshold', 25))

    # Determine native multi-frame fallback name (always valid in crosshairControls.swf!)
    if palette not in _COLORBLIND_PALETTES:
        if distinct_zero and is_zero_special:
            fallback_frame = 'purple'
        elif mode == 'tiers_3':
            if prob_pct >= g_thr:
                fallback_frame = 'green'
            elif prob_pct > r_thr:
                fallback_frame = 'orange'
            else:
                fallback_frame = 'red'
        else:
            if prob_pct >= t_high:
                fallback_frame = 'green'
            elif prob_pct >= t_good:
                fallback_frame = 'yellow'
            elif prob_pct >= t_mid:
                fallback_frame = 'orange'
            else:
                fallback_frame = 'red'
    else:
        # Colorblind native frames: yellow (high), pink (mid), purple (low)
        if mode == 'tiers_3':
            if prob_pct >= g_thr:
                fallback_frame = 'yellow'
            elif prob_pct > r_thr:
                fallback_frame = 'pink'
            else:
                fallback_frame = 'purple'
        else:
            if prob_pct >= t_high:
                fallback_frame = 'yellow'
            elif prob_pct >= t_good:
                fallback_frame = 'yellow'
            elif prob_pct >= t_mid:
                fallback_frame = 'pink'
            else:
                fallback_frame = 'purple'

    # Determine tier label for 5-tier / native frame classification
    if prob_pct >= t_high:
        tier5_label, tier5_idx = 'tier5', 4
    elif prob_pct >= t_good:
        tier5_label, tier5_idx = 'tier4', 3
    elif prob_pct >= t_mid:
        tier5_label, tier5_idx = 'tier3', 2
    elif prob_pct >= t_low:
        tier5_label, tier5_idx = 'tier2', 1
    else:
        tier5_label, tier5_idx = 'tier1', 0

    # Determine target RGB
    if distinct_zero and is_zero_special:
        rgb = _NATIVE_FRAME_RGB.get(fallback_frame, get_resolved_zero_color(cfg, is_colorblind)) \
            if mode == 'native_frames' else get_resolved_zero_color(cfg, is_colorblind)
        return rgb, fallback_frame, 'zero'

    if mode == 'tiers_5':
        colors = get_resolved_tier5_colors(cfg, is_colorblind)
        return colors[tier5_idx], fallback_frame, tier5_label

    if mode == 'tiers_3':
        colors = _TIER3_COLORS.get(palette, _TIER3_COLORS['standard'])
        if prob_pct >= g_thr:
            rgb, label = colors[2], 'green'
        elif prob_pct > r_thr:
            rgb, label = colors[1], 'yellow'
        else:
            rgb, label = colors[0], 'red'
        return rgb, fallback_frame, label

    if mode == 'native_frames':
        # Match optional HUD color to the active SWF frame color instead of diverging to gradient RGB
        rgb = _NATIVE_FRAME_RGB.get(fallback_frame, _NATIVE_FRAME_RGB['orange'])
        return rgb, fallback_frame, tier5_label

    # Legacy/advanced continuous RGB gradient
    rgb = interpolate_gradient_rgb(prob, palette)
    return rgb, fallback_frame, tier5_label


def rgb_to_hex(rgb):
    return '#%02X%02X%02X' % (int(rgb[0]), int(rgb[1]), int(rgb[2]))


def rgb_to_uint(rgb):
    return ((int(_clamp(rgb[0], 0, 255)) & 0xFF) << 16) | ((int(_clamp(rgb[1], 0, 255)) & 0xFF) << 8) | (int(_clamp(rgb[2], 0, 255)) & 0xFF)


def get_idle_reticle_rgb(settings=None):
    cfg = settings if settings is not None else SETTINGS
    key = cfg.get('reticle_idle_color', 'white')
    return _NAMED_COLOR_RGB.get(key, _NAMED_COLOR_RGB['white'])


# =============================================================================
# Scaleform GunMarker.gunTag Vector Renderer & Calibrated Vanilla Tinting
# =============================================================================

# Calibrated peak RGB of the 'pink' frame inside crosshairControls.swf for each
# GUN_TAG_SHOT_RESULT_TYPES style (measured directly from DefineBitsLossless2):
#   0  = A_noob_52       (252, 207, 255)
#   3  = X_noob_55       (250, 182, 255)
#   6  = Dot_colored_59  (223, 144, 234)
#   9  = O_colored_62    (242, 203, 247)
#   12 = A_colored_65    (253, 210, 255)
_PINK_FRAME_BASE_RGB = {
    0: (252.0, 207.0, 255.0),
    3: (250.0, 182.0, 255.0),
    6: (223.0, 144.0, 234.0),
    9: (242.0, 203.0, 247.0),
    12: (253.0, 210.0, 255.0),
}
_DEFAULT_PINK_BASE_RGB = (242.0, 195.0, 248.0)

# Calibrated (core_rgb, outline_rgb) of all built-in frames for gunTag styles
# whose 'pink' frame has a strongly colored magenta border (X_noob_55 & A_noob_52).
# Selecting the optimal base frame eliminates blue/red border halos in vanilla mode.
_CALIBRATED_VANILLA_FRAMES = {
    3: (
        ('pink', (250.0, 175.0, 255.0), (113.0, 7.0, 125.0)),
        ('green', (128.0, 255.0, 26.0), (5.0, 46.0, 1.0)),
        ('yellow', (244.0, 193.0, 40.0), (38.0, 28.0, 0.0)),
        ('purple', (109.0, 95.0, 255.0), (49.0, 35.0, 71.0)),
        ('red', (255.0, 12.0, 0.0), (36.0, 0.0, 0.0)),
    ),
    0: (
        ('pink', (252.0, 207.0, 255.0), (143.0, 75.0, 149.0)),
        ('green', (74.0, 221.0, 0.0), (39.0, 103.0, 0.0)),
        ('yellow', (255.0, 215.0, 1.0), (125.0, 96.0, 0.0)),
        ('purple', (168.0, 169.0, 255.0), (82.0, 88.0, 165.0)),
    ),
}


def compute_pink_color_multipliers(target_rgb, gun_tag_type=None):
    """
    Compute (r_mul, g_mul, b_mul) to transform the bright 'pink' frame of
    crosshairControls.swf into target_rgb while preserving black outlines
    (offset = 0.0 -> black (0,0,0) stays (0,0,0)).
    """
    base = _DEFAULT_PINK_BASE_RGB if gun_tag_type is None else _PINK_FRAME_BASE_RGB.get(gun_tag_type, _DEFAULT_PINK_BASE_RGB)
    base_r, base_g, base_b = base
    r_mul = _clamp(float(target_rgb[0]) / base_r, 0.0, 1.85)
    g_mul = _clamp(float(target_rgb[1]) / base_g, 0.0, 1.85)
    b_mul = _clamp(float(target_rgb[2]) / base_b, 0.0, 1.85)
    return (r_mul, g_mul, b_mul)


def compute_vanilla_tint(target_rgb, gun_tag_type=None):
    """
    Choose the optimal built-in SWF base frame and (r_mul, g_mul, b_mul) for
    vanilla compatibility mode. For styles whose 'pink' frame carries a heavily
    colored border (e.g. X_noob_55), chooses a hue-matched base frame so green,
    lime, yellow, and mint reticles do not inherit blue/magenta border halos.
    """
    candidates = _CALIBRATED_VANILLA_FRAMES.get(gun_tag_type) if gun_tag_type is not None else None
    if not candidates:
        return 'pink', compute_pink_color_multipliers(target_rgb, gun_tag_type)

    tr = float(target_rgb[0])
    tg = float(target_rgb[1])
    tb = float(target_rgb[2])
    best_score = None
    best_result = ('pink', compute_pink_color_multipliers(target_rgb, gun_tag_type))

    for frame_name, core_rgb, bdr_rgb in candidates:
        muls = []
        core_err = 0.0
        out_bdr = []
        for idx, tgt in enumerate((tr, tg, tb)):
            base = core_rgb[idx]
            if base <= 1.0:
                mul = 0.0
            else:
                mul = _clamp(tgt / base, 0.0, 1.85)
            muls.append(mul)
            achieved = min(255.0, base * mul)
            core_err += abs(achieved - tgt)
            out_bdr.append(min(255.0, bdr_rgb[idx] * mul))

        # Penalize bright wrong-hue borders (e.g. bright blue border on green/mint,
        # or bright red border on yellow/lime) while keeping core accuracy primary.
        bdr_penalty = 0.0
        if tg > tb + 20.0 and out_bdr[2] > out_bdr[1] + 15.0:
            bdr_penalty += (out_bdr[2] - out_bdr[1]) * 1.6
        if tg > 140.0 and tr > 140.0 and out_bdr[0] > out_bdr[1] + 40.0:
            bdr_penalty += (out_bdr[0] - out_bdr[1]) * 0.7
        if tg > tr + 40.0 and out_bdr[0] > out_bdr[1] + 20.0:
            bdr_penalty += (out_bdr[0] - out_bdr[1]) * 1.4

        score = core_err + bdr_penalty
        if best_score is None or score < best_score:
            best_score = score
            best_result = (frame_name, (muls[0], muls[1], muls[2]))

    return best_result


def _draw_vector_reticle(graphics, style, rgb, alpha_mul=1.0, size=1.0, thickness=2, outline=True):
    """
    Draw a crisp, pixel-symmetric vector reticle directly into GunMarkerTag.graphics.
    Coordinates are centered at (0, 0) in gunTag's native Scaleform space.
    """
    color_int = rgb_to_uint(rgb)
    alpha = float(_clamp(alpha_mul, 0.1, 1.0))
    outline_alpha = float(_clamp(0.92 * alpha, 0.15, 0.95))
    sc = float(_clamp(size, 0.6, 2.0))
    thick = int(_clamp(round(float(thickness)), 1, 4))
    half_t = thick * 0.5
    op = 1.0

    graphics.clear()
    graphics.lineStyle(0.0, 0, 0.0)

    if style == 'vector_cross':
        arm = float(int(round(14.0 * sc)))
        if outline:
            graphics.beginFill(0x000000, outline_alpha)
            graphics.drawRect(-half_t - op, -arm - op, thick + 2.0 * op, 2.0 * arm + 2.0 * op)
            graphics.drawRect(-arm - op, -half_t - op, 2.0 * arm + 2.0 * op, thick + 2.0 * op)
            graphics.endFill()
        graphics.beginFill(color_int, alpha)
        graphics.drawRect(-half_t, -arm, float(thick), 2.0 * arm)
        graphics.drawRect(-arm, -half_t, 2.0 * arm, float(thick))
        graphics.endFill()
        return True

    if style == 'vector_cross_gap':
        arm = float(int(round(15.0 * sc)))
        gap = float(int(round(4.0 * sc)))
        seg = max(4.0, arm - gap)
        dot_r = max(1.2, thick * 0.65)
        if outline:
            graphics.beginFill(0x000000, outline_alpha)
            graphics.drawRect(-half_t - op, -arm - op, thick + 2.0 * op, seg + 2.0 * op)
            graphics.drawRect(-half_t - op, gap - op, thick + 2.0 * op, seg + 2.0 * op)
            graphics.drawRect(-arm - op, -half_t - op, seg + 2.0 * op, thick + 2.0 * op)
            graphics.drawRect(gap - op, -half_t - op, seg + 2.0 * op, thick + 2.0 * op)
            graphics.drawCircle(0.0, 0.0, dot_r + op)
            graphics.endFill()
        graphics.beginFill(color_int, alpha)
        graphics.drawRect(-half_t, -arm, float(thick), seg)
        graphics.drawRect(-half_t, gap, float(thick), seg)
        graphics.drawRect(-arm, -half_t, seg, float(thick))
        graphics.drawRect(gap, -half_t, seg, float(thick))
        graphics.drawCircle(0.0, 0.0, dot_r)
        graphics.endFill()
        return True

    if style == 'vector_dot':
        rad = max(2.2, (2.2 + thick * 0.65) * sc)
        if outline:
            graphics.beginFill(0x000000, outline_alpha)
            graphics.drawCircle(0.0, 0.0, rad + op)
            graphics.endFill()
        graphics.beginFill(color_int, alpha)
        graphics.drawCircle(0.0, 0.0, rad)
        graphics.endFill()
        return True

    if style == 'vector_circle':
        ring_r = float(int(round(9.0 * sc)))
        ring_w = max(1.5, float(thick))
        dot_r = max(1.5, thick * 0.75)
        if outline:
            graphics.lineStyle(ring_w + 2.0 * op, 0x000000, outline_alpha)
            graphics.drawCircle(0.0, 0.0, ring_r)
            graphics.lineStyle(0.0, 0, 0.0)
            graphics.beginFill(0x000000, outline_alpha)
            graphics.drawCircle(0.0, 0.0, dot_r + op)
            graphics.endFill()
        graphics.lineStyle(ring_w, color_int, alpha)
        graphics.drawCircle(0.0, 0.0, ring_r)
        graphics.lineStyle(0.0, 0, 0.0)
        graphics.beginFill(color_int, alpha)
        graphics.drawCircle(0.0, 0.0, dot_r)
        graphics.endFill()
        return True

    if style == 'vector_chevron':
        half_w = float(int(round(11.0 * sc)))
        leg_h = float(int(round(10.0 * sc)))
        stroke_w = max(1.8, float(thick))
        if outline:
            graphics.lineStyle(stroke_w + 2.0 * op, 0x000000, outline_alpha)
            graphics.moveTo(-half_w, leg_h)
            graphics.lineTo(0.0, 0.0)
            graphics.lineTo(half_w, leg_h)
        graphics.lineStyle(stroke_w, color_int, alpha)
        graphics.moveTo(-half_w, leg_h)
        graphics.lineTo(0.0, 0.0)
        graphics.lineTo(half_w, leg_h)
        graphics.lineStyle(0.0, 0, 0.0)
        return True

    return False


class _GunMarkerTintController(object):
    """
    Controls gun marker visuals on CrosshairPanelContainer:
      - Vector Mode: hides vanilla gunTag.tag bitmap and draws a crisp,
        zero-latency vector reticle directly into GunMarkerTag.graphics with exact
        RGB and pure black outline.
      - Vanilla Compatibility Mode: selects an optimal calibrated SWF base frame
        and applies ColorTransform to GunMarker.gunTag for arbitrary RGB.
      - Automatic Fallback: gracefully degrades vector -> vanilla tint -> built-in
        multi-frame names ('green', 'yellow', 'orange', 'red', 'purple', 'pink').
    """

    def __init__(self):
        self._vector_supported = None  # None = untested, True = works, False = fallback
        self._logged_vector_fallback = False
        self._tint_supported = None    # None = untested, True = works, False = fallback
        self._logged_fallback = False
        # State keyed by (id(container), marker_name) -> dict(...)
        self._marker_state = {}

    def reset(self):
        self._marker_state.clear()
        self._vector_supported = None
        self._logged_vector_fallback = False
        self._tint_supported = None
        self._logged_fallback = False

    def clear_cache(self):
        # Invalidate cached draw signatures so next tick re-applies updated settings,
        # while preserving ownership flags ('vector', 'tinted', 'base_alpha') so
        # switching vector <-> vanilla mid-battle cleans up properly.
        for state in self._marker_state.values():
            if isinstance(state, dict):
                state['rgb'] = None
                state['frame'] = None
                state['vector_sig'] = None

    def is_vector_mode_requested(self, settings=None):
        cfg = settings if settings is not None else SETTINGS
        return (cfg.get('reticle_style', DEFAULT_SETTINGS['reticle_style']) in VECTOR_RETICLE_STYLES) and (self._vector_supported is not False)

    @staticmethod
    def _resolve_gun_tag_child(gun_tag):
        if gun_tag is None:
            return None
        child = getattr(gun_tag, 'tag', None)
        if child is None and hasattr(gun_tag, 'getChildByName'):
            try:
                child = gun_tag.getChildByName('tag')
            except Exception:
                child = None
        return child

    def _clear_vector_on_gun_tag(self, gun_tag):
        if gun_tag is None:
            return
        try:
            graphics = getattr(gun_tag, 'graphics', None)
            if graphics is not None and hasattr(graphics, 'clear'):
                graphics.clear()
        except Exception:
            pass
        try:
            child = self._resolve_gun_tag_child(gun_tag)
            if child is not None:
                child.visible = True
        except Exception:
            pass

    def reset_container_tints(self, container):
        if container is None:
            self._marker_state.clear()
            return
        cid = id(container)
        for (stored_cid, marker_name), state in list(self._marker_state.items()):
            if stored_cid != cid:
                continue
            if state and (state.get('tinted') or state.get('vector')):
                try:
                    gun_tag = self._resolve_gun_tag(container, marker_name)
                    if gun_tag is not None:
                        if state.get('vector'):
                            self._clear_vector_on_gun_tag(gun_tag)
                        if state.get('tinted'):
                            base_alpha = state.get('base_alpha')
                            self._set_color_transform(gun_tag, 1.0, 1.0, 1.0, alpha_value=base_alpha)
                except Exception:
                    pass
            self._marker_state.pop((stored_cid, marker_name), None)

    @staticmethod
    def _get_active_marker_name(container, marker_type):
        gun_markers = getattr(container, '_CrosshairPanelContainer__gunMarkers', None)
        if gun_markers is None:
            return None
        try:
            comp = gun_markers.getComponentByType(marker_type, isActive=True)
        except Exception:
            comp = None
        if comp is None:
            return None
        try:
            return comp.getName()
        except Exception:
            return None

    @staticmethod
    def _resolve_gun_tag(container, marker_name):
        if container is None or not marker_name:
            return None
        flash_obj = getattr(container, 'flashObject', None)
        marker_mc = None

        if flash_obj is not None:
            # Path 1: direct property / child on CrosshairPanelContainer (_level0.root.main)
            marker_mc = getattr(flash_obj, marker_name, None)
            if marker_mc is None and hasattr(flash_obj, 'getChildByName'):
                try:
                    marker_mc = flash_obj.getChildByName(marker_name)
                except Exception:
                    marker_mc = None
            # Path 2: inside gunMarkersContainer
            if marker_mc is None:
                gm_container = getattr(flash_obj, 'gunMarkersContainer', None)
                if gm_container is not None:
                    marker_mc = getattr(gm_container, marker_name, None)
                    if marker_mc is None and hasattr(gm_container, 'getChildByName'):
                        try:
                            marker_mc = gm_container.getChildByName(marker_name)
                        except Exception:
                            marker_mc = None

        # Path 3: via component.movie.root.main
        if marker_mc is None:
            comp = getattr(container, 'component', None)
            movie = getattr(comp, 'movie', None) if comp is not None else None
            root = getattr(movie, 'root', None) if movie is not None else None
            main = getattr(root, 'main', None) if root is not None else None
            if main is not None:
                marker_mc = getattr(main, marker_name, None)
                if marker_mc is None and hasattr(main, 'getChildByName'):
                    try:
                        marker_mc = main.getChildByName(marker_name)
                    except Exception:
                        marker_mc = None

        if marker_mc is None:
            return None

        gun_tag = getattr(marker_mc, 'gunTag', None)
        if gun_tag is None and hasattr(marker_mc, 'getChildByName'):
            try:
                gun_tag = marker_mc.getChildByName('gunTag')
            except Exception:
                gun_tag = None
        return gun_tag

    @staticmethod
    def _set_color_transform(gun_tag, r_mul, g_mul, b_mul, alpha_value=None):
        if gun_tag is None:
            return False
        transform = getattr(gun_tag, 'transform', None)
        if transform is None:
            return False
        ct = getattr(transform, 'colorTransform', None)
        if ct is None:
            return False
        ct.redMultiplier = float(r_mul)
        ct.greenMultiplier = float(g_mul)
        ct.blueMultiplier = float(b_mul)
        if alpha_value is not None and hasattr(ct, 'alphaMultiplier'):
            ct.alphaMultiplier = float(_clamp(alpha_value, 0.1, 1.0))
        ct.redOffset = 0.0
        ct.greenOffset = 0.0
        ct.blueOffset = 0.0
        transform.colorTransform = ct
        return True

    @staticmethod
    def _read_alpha_multiplier(gun_tag):
        try:
            transform = getattr(gun_tag, 'transform', None)
            ct = getattr(transform, 'colorTransform', None) if transform is not None else None
            if ct is not None and hasattr(ct, 'alphaMultiplier'):
                return float(ct.alphaMultiplier)
        except Exception:
            pass
        return None

    def is_custom_active(self, container, marker_type):
        marker_name = self._get_active_marker_name(container, marker_type)
        if not marker_name:
            return False
        state = self._marker_state.get((id(container), marker_name))
        return bool(state and (state.get('custom') or state.get('vector')))

    def restore_vanilla(self, container, marker_type, vanilla_color_name):
        marker_name = self._get_active_marker_name(container, marker_type)
        if not marker_name:
            return False
        key = (id(container), marker_name)
        state = self._marker_state.get(key)

        if state and (state.get('tinted') or state.get('vector')):
            try:
                gun_tag = self._resolve_gun_tag(container, marker_name)
                if gun_tag is not None:
                    if state.get('vector'):
                        self._clear_vector_on_gun_tag(gun_tag)
                    if state.get('tinted'):
                        base_alpha = state.get('base_alpha')
                        self._set_color_transform(gun_tag, 1.0, 1.0, 1.0, alpha_value=base_alpha)
            except Exception:
                pass

        changed = True
        try:
            container.as_setGunMarkerColorS(marker_name, vanilla_color_name)
        except Exception:
            changed = False
        self._marker_state[key] = {
            'frame': vanilla_color_name,
            'rgb': None,
            'alpha': 1.0,
            'base_alpha': None,
            'custom': False,
            'tinted': False,
            'vector': False,
            'vector_sig': None,
        }
        return changed

    def apply_vector_reticle(self, container, marker_type, target_rgb, alpha_mul=1.0, settings=None, custom_flag=True):
        """
        Render the configured vector crosshair directly inside GunMarkerTag.graphics
        and hide the underlying vanilla bitmap child (`gunTag.tag`).
        Returns True on success, False if vector drawing is disabled or unavailable.
        """
        cfg = settings if settings is not None else SETTINGS
        style = cfg.get('reticle_style', DEFAULT_SETTINGS['reticle_style'])
        if style not in VECTOR_RETICLE_STYLES or self._vector_supported is False:
            return False

        marker_name = self._get_active_marker_name(container, marker_type)
        if not marker_name:
            return False

        key = (id(container), marker_name)
        prev = self._marker_state.get(key) or {}
        eff_alpha_mul = round(_clamp(float(alpha_mul), 0.1, 1.0), 2)
        q_rgb = (int(target_rgb[0]) & 0xFE, int(target_rgb[1]) & 0xFE, int(target_rgb[2]) & 0xFE)
        size = round(_clamp(float(cfg.get('reticle_size', DEFAULT_SETTINGS['reticle_size'])), 0.6, 2.0), 1)
        thickness = int(_clamp(round(float(cfg.get('reticle_thickness', 2))), 1, 4))
        outline = bool(cfg.get('reticle_outline', True))
        sig = (style, q_rgb, eff_alpha_mul, size, thickness, outline)

        try:
            gun_tag = self._resolve_gun_tag(container, marker_name)
            if gun_tag is None:
                raise RuntimeError('gunTag DisplayObject not found for %s' % marker_name)
            graphics = getattr(gun_tag, 'graphics', None)
            if graphics is None or not hasattr(graphics, 'beginFill') or not hasattr(graphics, 'clear'):
                raise RuntimeError('gunTag.graphics unavailable for %s' % marker_name)

            # Always ensure vanilla bitmap child stays hidden (setType() may recreate it)
            child = self._resolve_gun_tag_child(gun_tag)
            if child is not None:
                try:
                    if getattr(child, 'visible', True):
                        child.visible = False
                except Exception:
                    child.visible = False

            # Reset ColorTransform to identity if coming from vanilla tinted mode
            if prev.get('tinted'):
                try:
                    self._set_color_transform(gun_tag, 1.0, 1.0, 1.0, alpha_value=prev.get('base_alpha'))
                except Exception:
                    pass

            if prev.get('vector') and prev.get('vector_sig') == sig:
                if prev.get('custom') != bool(custom_flag):
                    prev['custom'] = bool(custom_flag)
                return True

            ok = _draw_vector_reticle(
                graphics,
                style,
                target_rgb,
                alpha_mul=eff_alpha_mul,
                size=size,
                thickness=thickness,
                outline=outline,
            )
            if not ok:
                raise RuntimeError('Unsupported vector reticle style: %s' % style)

            self._vector_supported = True
            self._marker_state[key] = {
                'frame': None,
                'rgb': q_rgb,
                'alpha': eff_alpha_mul,
                'base_alpha': None,
                'custom': bool(custom_flag),
                'tinted': False,
                'vector': True,
                'vector_sig': sig,
            }
            _debug_log('Vector reticle drawn marker=%s style=%s rgb=%s aMul=%.2f size=%.1f thick=%d' % (
                marker_name, style, target_rgb, eff_alpha_mul, size, thickness,
            ))
            return True
        except Exception as err:
            self._vector_supported = False
            if not self._logged_vector_fallback:
                self._logged_vector_fallback = True
                log('Scaleform gunTag.graphics unavailable (%r); falling back to vanilla reticle tinting.' % (err,))
            try:
                gun_tag = self._resolve_gun_tag(container, marker_name)
                self._clear_vector_on_gun_tag(gun_tag)
            except Exception:
                pass
            return False

    def apply_probability_color(self, container, marker_type, target_rgb, fallback_frame, gun_tag_type=None, force_native=False, alpha_mul=1.0, settings=None):
        cfg = settings if settings is not None else SETTINGS
        style = cfg.get('reticle_style', DEFAULT_SETTINGS['reticle_style'])
        if style in VECTOR_RETICLE_STYLES and self._vector_supported is not False:
            if self.apply_vector_reticle(container, marker_type, target_rgb, alpha_mul=alpha_mul, settings=cfg, custom_flag=True):
                return True

        marker_name = self._get_active_marker_name(container, marker_type)
        if not marker_name:
            return False
        key = (id(container), marker_name)
        prev = self._marker_state.get(key) or {}
        eff_alpha_mul = round(_clamp(float(alpha_mul), 0.1, 1.0), 2)

        # Clean up prior vector drawing if transitioning to vanilla compatibility mode
        if prev.get('vector'):
            try:
                gun_tag_prev = self._resolve_gun_tag(container, marker_name)
                self._clear_vector_on_gun_tag(gun_tag_prev)
            except Exception:
                pass

        use_tint = (not force_native) and (self._tint_supported is not False)
        if use_tint:
            # Quantize to 2-step RGB to avoid redundant Scaleform updates on tiny jitter
            q_rgb = (int(target_rgb[0]) & 0xFE, int(target_rgb[1]) & 0xFE, int(target_rgb[2]) & 0xFE)
            base_frame, (r_mul, g_mul, b_mul) = compute_vanilla_tint(target_rgb, gun_tag_type)
            if (prev.get('custom') and prev.get('tinted') and not prev.get('vector')
                    and prev.get('frame') == base_frame
                    and prev.get('rgb') == q_rgb and prev.get('alpha', 1.0) == eff_alpha_mul):
                return True
            try:
                gun_tag = self._resolve_gun_tag(container, marker_name)
                if gun_tag is None:
                    raise RuntimeError('gunTag DisplayObject not found for %s' % marker_name)
                base_alpha = prev.get('base_alpha')
                if base_alpha is None:
                    base_alpha = self._read_alpha_multiplier(gun_tag)
                if prev.get('frame') != base_frame:
                    container.as_setGunMarkerColorS(marker_name, base_frame)
                target_alpha = None
                if base_alpha is not None and (eff_alpha_mul < 0.999 or prev.get('alpha', 1.0) < 0.999):
                    target_alpha = base_alpha * eff_alpha_mul
                ok = self._set_color_transform(gun_tag, r_mul, g_mul, b_mul, alpha_value=target_alpha)
                if not ok:
                    raise RuntimeError('gunTag.transform.colorTransform unavailable for %s' % marker_name)
                self._tint_supported = True
                self._marker_state[key] = {
                    'frame': base_frame,
                    'rgb': q_rgb,
                    'alpha': eff_alpha_mul,
                    'base_alpha': base_alpha,
                    'custom': True,
                    'tinted': True,
                    'vector': False,
                    'vector_sig': None,
                }
                _debug_log('Tint applied marker=%s tagType=%s base=%s rgb=%s mul=(%.2f,%.2f,%.2f) aMul=%.2f' % (
                    marker_name, gun_tag_type, base_frame, target_rgb, r_mul, g_mul, b_mul, eff_alpha_mul,
                ))
                return True
            except Exception as err:
                self._tint_supported = False
                if not self._logged_fallback:
                    self._logged_fallback = True
                    log('Scaleform ColorTransform unavailable (%r); falling back to built-in multi-frame colors.' % (err,))

        # Native multi-frame mode (or automatic fallback)
        if prev.get('tinted'):
            try:
                gun_tag = self._resolve_gun_tag(container, marker_name)
                if gun_tag is not None:
                    base_alpha = prev.get('base_alpha')
                    self._set_color_transform(gun_tag, 1.0, 1.0, 1.0, alpha_value=base_alpha)
            except Exception:
                pass
        if prev.get('custom') and not prev.get('tinted') and not prev.get('vector') and prev.get('frame') == fallback_frame:
            return True
        try:
            container.as_setGunMarkerColorS(marker_name, fallback_frame)
        except Exception:
            return False
        self._marker_state[key] = {
            'frame': fallback_frame,
            'rgb': None,
            'alpha': 1.0,
            'base_alpha': None,
            'custom': True,
            'tinted': False,
            'vector': False,
            'vector_sig': None,
        }
        _debug_log('Native frame applied marker=%s frame=%s' % (marker_name, fallback_frame))
        return True


TINT_CONTROLLER = _GunMarkerTintController()


# =============================================================================
# Probability and armor/penetration HUD
# =============================================================================

_HUD_ALIAS = 'caphhh_tpr_prob_text'
_HUD_SHADOW_ALIAS = 'caphhh_tpr_prob_text_shadow'


def _get_active_offset_keys():
    try:
        avatar = BigWorld.player() if BigWorld is not None else None
        handler = getattr(avatar, 'inputHandler', None)
        mode_name = getattr(handler, 'ctrlModeName', '')
        if mode_name == 'sniper':
            return 'offset_x_sniper', 'offset_y_sniper'
    except Exception:
        pass
    return 'offset_x_arcade', 'offset_y_arcade'


def _classify_tier_for_indicator(sample, settings=None):
    cfg = settings if settings is not None else SETTINGS
    prob = 0.0 if sample.probability is None else _clamp(float(sample.probability), 0.0, 1.0)
    if sample.outcome in ('ricochet', 'no_damage') or prob <= 0.0005:
        if cfg.get('distinct_zero_color', False):
            return 'zero'
    prob_pct = prob * 100.0
    if cfg.get('color_mode') == 'tiers_3':
        if prob_pct >= float(cfg.get('green_threshold', 75)):
            return 'green'
        if prob_pct > float(cfg.get('red_threshold', 25)):
            return 'yellow'
        return 'red'
    if prob_pct >= float(cfg.get('tier_high', DEFAULT_SETTINGS['tier_high'])):
        return 'tier5'
    if prob_pct >= float(cfg.get('tier_good', DEFAULT_SETTINGS['tier_good'])):
        return 'tier4'
    if prob_pct >= float(cfg.get('tier_mid', DEFAULT_SETTINGS['tier_mid'])):
        return 'tier3'
    if prob_pct >= float(cfg.get('tier_low', 10)):
        return 'tier2'
    return 'tier1'


def _format_probability_text(sample, settings=None, tier_label=None):
    cfg = settings if settings is not None else SETTINGS
    if sample is None or sample.outcome in ('none', 'modern_he') or sample.probability is None:
        return ''
    style = cfg.get('indicator_style', 'percent')
    label = tier_label if tier_label is not None else _classify_tier_for_indicator(sample, cfg)

    if style == 'dots':
        return _TIER_DOT_BARS.get(label, '●●●○○')
    if style in _TIER_SYMBOLS:
        if sample.probability <= 0 or sample.outcome in ('ricochet', 'no_damage'):
            label = 'zero'
        return _TIER_SYMBOLS[style][label]

    pct = int(round(_clamp(sample.probability, 0.0, 1.0) * 100.0))
    text = '%d%%' % pct
    if cfg.get('show_armor_details', DEFAULT_SETTINGS['show_armor_details']) and sample.outcome == 'main_armor':
        if sample.required_pp is not None and sample.full_pp > 0.0:
            text = '%d%% (%d/%d)' % (pct, int(round(sample.full_pp)), int(round(sample.required_pp)))
    if style == 'percent_dots':
        return '%s %s' % (text, _TIER_DOT_BARS.get(label, '●●●○○'))
    return text


class ProbabilityTextRenderer(object):
    """Lightweight optional HUD renderer (GUIFlash preferred, GUI.Text fallback)."""

    def __init__(self):
        self._visible = True
        self._gui_text = None
        self._gui_shadow = None
        self._gf_created = False
        self._gf_shadow = False
        self._last_visual = None
        self._last_text = None
        self._last_rgb = None
        self._last_pos = None
        self._last_sample = None
        self._last_tier = None

    def _screen_size(self):
        if BigWorld is not None:
            try:
                return max(1, int(BigWorld.screenWidth())), max(1, int(BigWorld.screenHeight()))
            except Exception:
                pass
        return 1920, 1080

    def _compute_pixel_pos(self):
        x_key, y_key = _get_active_offset_keys()
        ox = float(SETTINGS.get(x_key, 0.0))
        oy = float(SETTINGS.get(y_key, 0.045))
        sw, sh = self._screen_size()
        return int(round(sw * (0.5 + ox))), int(round(sh * (0.5 + oy)))

    def is_point_over_hud(self, px, py):
        if not self._visible or not SETTINGS['show_probability_text']:
            return False
        cx, cy = self._compute_pixel_pos()
        return abs(px - cx) <= 60 and abs(py - cy) <= 24

    def on_visibility(self, event):
        try:
            self._visible = bool(event.ctx.get('visible', True))
        except Exception:
            self._visible = True
        if not self._visible:
            self.hide()

    def _destroy_guiflash(self):
        if not self._gf_created or g_guiFlash is None:
            self._gf_created = False
            return
        for alias in (_HUD_ALIAS, _HUD_SHADOW_ALIAS):
            try:
                g_guiFlash.deleteComponent(alias)
            except Exception:
                pass
        self._gf_created = False

    def _destroy_gui_text(self):
        if GUI is not None:
            for item in (self._gui_text, self._gui_shadow):
                if item is not None:
                    try:
                        GUI.delRoot(item)
                    except Exception:
                        pass
        self._gui_text = None
        self._gui_shadow = None

    def hide(self):
        self._last_text = None
        self._last_rgb = None
        self._last_pos = None
        self._destroy_guiflash()
        self._destroy_gui_text()

    def destroy(self):
        self._last_sample = None
        self._last_tier = None
        self.hide()

    def refresh_last(self):
        if self._last_sample is not None and self._last_rgb is not None:
            self.update(self._last_sample, self._last_rgb, force=True, tier_label=self._last_tier)

    def update(self, sample, rgb, force=False, tier_label=None):
        if not self._visible or not SETTINGS.get('enabled', True) or not SETTINGS['show_probability_text']:
            if self._last_text is not None:
                self.hide()
            return
        text = _format_probability_text(sample, SETTINGS, tier_label=tier_label)
        if not text:
            if self._last_text is not None:
                self.hide()
            return

        self._last_sample = sample
        self._last_tier = tier_label
        px, py = self._compute_pixel_pos()
        q_rgb = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
        eff_alpha = SETTINGS['text_alpha']
        visual = (q_rgb, eff_alpha, SETTINGS['text_font_size'], SETTINGS['text_shadow'])
        if not force and text == self._last_text and visual == self._last_visual and (px, py) == self._last_pos:
            return
        self._last_visual = visual
        self._last_text = text
        self._last_rgb = q_rgb
        self._last_pos = (px, py)

        alpha = eff_alpha
        font_size = int(SETTINGS['text_font_size'])
        draw_shadow = bool(SETTINGS.get('text_shadow', True))
        hex_color = rgb_to_hex(q_rgb)

        if g_guiFlash is not None and COMPONENT_TYPE is not None:
            self._update_guiflash(g_guiFlash, COMPONENT_TYPE, text, hex_color, px, py, font_size, alpha, draw_shadow)
        elif GUI is not None:
            self._update_gui_text(GUI, text, q_rgb, px, py, alpha, draw_shadow)

    def _update_guiflash(self, flash, component_type, text, hex_color, px, py, font_size, alpha, draw_shadow):
        sw, sh = self._screen_size()
        rel_x = int(round(px - sw * 0.5))
        rel_y = int(round(py - sh * 0.5))
        html_main = '<font face="$FieldFont" size="%d" color="%s"><b>%s</b></font>' % (font_size, hex_color, text)
        html_shadow = '<font face="$FieldFont" size="%d" color="#000000"><b>%s</b></font>' % (font_size, text)

        try:
            if self._gf_created and self._gf_shadow != draw_shadow:
                self._destroy_guiflash()
            if not self._gf_created:
                self._gf_shadow = draw_shadow
                if draw_shadow:
                    flash.createComponent(_HUD_SHADOW_ALIAS, component_type.LABEL, {
                        'x': rel_x + 1, 'y': rel_y + 1, 'width': 220, 'height': 40,
                        'alignX': 'center', 'alignY': 'center',
                        'text': html_shadow, 'alpha': alpha * 0.75, 'shadow': None,
                    })
                flash.createComponent(_HUD_ALIAS, component_type.LABEL, {
                    'x': rel_x, 'y': rel_y, 'width': 220, 'height': 40,
                    'alignX': 'center', 'alignY': 'center',
                    'text': html_main, 'alpha': alpha, 'shadow': None,
                })
                self._gf_created = True
            else:
                if draw_shadow:
                    flash.updateComponent(_HUD_SHADOW_ALIAS, {
                        'x': rel_x + 1, 'y': rel_y + 1, 'text': html_shadow, 'alpha': alpha * 0.75, 'visible': True,
                    })
                flash.updateComponent(_HUD_ALIAS, {
                    'x': rel_x, 'y': rel_y, 'text': html_main, 'alpha': alpha, 'visible': True,
                })
        except Exception:
            self._destroy_guiflash()

    def _update_gui_text(self, gui, text, rgb, px, py, alpha, draw_shadow):
        sw, sh = self._screen_size()
        clip_x = (float(px) / float(sw)) * 2.0 - 1.0
        clip_y = 1.0 - (float(py) / float(sh)) * 2.0
        a_byte = int(round(_clamp(alpha, 0.0, 1.0) * 255.0))
        try:
            if draw_shadow:
                if self._gui_shadow is None:
                    self._gui_shadow = gui.Text('')
                    self._gui_shadow.horizontalAnchor = 'CENTER'
                    self._gui_shadow.verticalAnchor = 'CENTER'
                    gui.addRoot(self._gui_shadow)
                self._gui_shadow.text = text
                self._gui_shadow.colour = (0, 0, 0, int(a_byte * 0.75))
                self._gui_shadow.position = (clip_x + 2.0 / sw, clip_y - 2.0 / sh, 0.71)
            elif self._gui_shadow is not None:
                gui.delRoot(self._gui_shadow)
                self._gui_shadow = None

            if self._gui_text is None:
                self._gui_text = gui.Text('')
                self._gui_text.horizontalAnchor = 'CENTER'
                self._gui_text.verticalAnchor = 'CENTER'
                gui.addRoot(self._gui_text)
            self._gui_text.text = text
            self._gui_text.colour = (int(rgb[0]), int(rgb[1]), int(rgb[2]), a_byte)
            self._gui_text.position = (clip_x, clip_y, 0.7)
        except Exception:
            self._destroy_gui_text()


def _now_clock():
    if BigWorld is not None:
        try:
            return float(BigWorld.time())
        except Exception:
            pass
    import time
    return time.time()


class _GamefaceProbHud(object):
    """Independent fullscreen Wulf/Gameface Canvas window for optional probability (%) text."""

    def __init__(self, owner):
        from frameworks.wulf import ViewModel, ViewSettings, WindowFlags, WindowLayer, WindowStatus
        from gui.impl.gen import R
        from gui.impl.pub import ViewImpl, WindowImpl
        from helpers import dependency
        from skeletons.account_helpers.settings_core import ISettingsCore

        class ProbHudModel(ViewModel):
            __slots__ = ('onFrame',)

            def _initialize(self):
                super(ProbHudModel, self)._initialize()
                self._addStringProperty('layout')
                self._addStringProperty('sample')
                self.onFrame = self._addCommand('onFrame')

            def publish(self, layout, sample):
                with self.transaction():
                    if layout is not None:
                        self._setString(0, json.dumps(layout, separators=(',', ':')))
                    self._setString(1, json.dumps(sample, separators=(',', ':')))

        layout_id = R.mods.caphhhTpr.views.ProbHud()
        if not layout_id:
            raise ValueError('ProbHud Gameface layout unavailable')
        self.owner = owner
        self.scale = dependency.instance(ISettingsCore).interfaceScale
        self.model = ProbHudModel(properties=2, commands=1)
        content = ViewImpl(ViewSettings(layout_id, model=self.model))
        self.window = WindowImpl(
            WindowFlags.WINDOW | WindowFlags.WINDOW_FULLSCREEN,
            content=content,
            layer=WindowLayer.MARKER,
            name='CaphhhPprHud',
        )
        self.destroying = WindowStatus.DESTROYING
        self.model.onFrame += self._on_frame
        self.window.onStatusChanged += self._on_status
        self.last_layout = None
        self.last_sample = None
        self.bounds = None
        self.deadline = _now_clock() + 5.0

    def _on_frame(self, args):
        if self.owner is None or self.last_sample is None:
            return
        if args.get('failed'):
            self.owner.fallback('Gameface canvas draw failed')
            return
        if self.bounds is None:
            self.owner.hide_legacy()
            log('Probability text renderer backend=Gameface')
        self.bounds = (args['left'], args['top'], args['right'], args['bottom'])
        self.deadline = None

    def _on_status(self, status):
        if self.owner is not None and status == self.destroying:
            self.window = None
            self.owner.fallback('Gameface window closed')

    def clear_sample(self):
        if self.last_sample is not None:
            self.last_sample = None
            self.bounds = None
            self.model.publish(None, None)

    def close(self):
        self.owner = None
        if self.window is not None:
            try:
                self.window.onStatusChanged -= self._on_status
                self.model.onFrame -= self._on_frame
                self.window.destroy()
            except Exception:
                LOG_CURRENT_EXCEPTION()
            self.window = None

    def update(self, text, hex_color):
        if BigWorld is None:
            return False
        if self.deadline is not None and _now_clock() >= self.deadline:
            if self.owner is not None:
                self.owner.fallback('Gameface first frame timed out')
            return False
        x_key, y_key = _get_active_offset_keys()
        sw = max(1, int(BigWorld.screenWidth()))
        sh = max(1, int(BigWorld.screenHeight()))
        layout_key = (
            sw, sh, self.scale.get(),
            SETTINGS[x_key], SETTINGS[y_key],
            SETTINGS['text_font_size'], SETTINGS['text_alpha'], SETTINGS['text_shadow'], SETTINGS['text_backplate'],
        )
        sample_payload = {'text': text, 'color': hex_color}
        if layout_key != self.last_layout or sample_payload != self.last_sample:
            layout_payload = None
            if layout_key != self.last_layout:
                layout_payload = {
                    'width': sw,
                    'height': sh,
                    'scale': layout_key[2],
                    'x': layout_key[3],
                    'y': layout_key[4],
                    'fontSize': layout_key[5],
                    'alpha': layout_key[6],
                    'shadow': layout_key[7],
                    'backplate': layout_key[8],
                }
            self.last_layout = layout_key
            self.last_sample = sample_payload
            self.model.publish(layout_payload, sample_payload)
        return self.bounds is not None


class _BattleProbHud(ProbabilityTextRenderer):
    """Gameface-first optional probability (%) / indicator HUD with GUIFlash / GUI.Text fallback."""

    def __init__(self):
        super(_BattleProbHud, self).__init__()
        self.native = None
        self.failed = False

    def _close_native(self):
        native, self.native = self.native, None
        if native is not None:
            try:
                native.close()
            except Exception:
                LOG_CURRENT_EXCEPTION()

    def fallback(self, reason):
        self.failed = True
        self._close_native()
        log('Gameface HUD unavailable (%s); falling back to legacy text renderer.' % reason)
        if self._visible and self._last_sample is not None and self._last_rgb is not None:
            super(_BattleProbHud, self).update(
                self._last_sample, self._last_rgb, force=True,
                tier_label=self._last_tier,
            )

    def hide_legacy(self):
        super(_BattleProbHud, self).hide()

    def hide(self):
        if self.native is not None:
            try:
                self.native.clear_sample()
            except Exception:
                LOG_CURRENT_EXCEPTION()
        super(_BattleProbHud, self).hide()

    def destroy(self):
        self._close_native()
        self.failed = False
        super(_BattleProbHud, self).destroy()

    def on_visibility(self, event):
        try:
            self._visible = bool(event.ctx.get('visible', True))
        except Exception:
            self._visible = True
        if not self._visible:
            _HUD_DRAG.end_drag(save=True)
            self.hide()

    def is_point_over_hud(self, px, py):
        if not self._visible or not SETTINGS['show_probability_text']:
            return False
        if self.native is not None and self.native.bounds is not None:
            left, top, right, bottom = self.native.bounds
            return (left - 6) <= px <= (right + 6) and (top - 6) <= py <= (bottom + 6)
        return super(_BattleProbHud, self).is_point_over_hud(px, py)

    def refresh_last(self):
        if self._last_sample is not None and self._last_rgb is not None:
            self.update(
                self._last_sample, self._last_rgb, force=True,
                tier_label=self._last_tier,
            )

    def update(self, sample, rgb, force=False, tier_label=None):
        if not self._visible or not SETTINGS.get('enabled', True) or not SETTINGS['show_probability_text']:
            if self._last_text is not None or (self.native is not None and self.native.last_sample is not None):
                self.hide()
            return
        text = _format_probability_text(sample, SETTINGS, tier_label=tier_label)
        if not text:
            if self._last_text is not None or (self.native is not None and self.native.last_sample is not None):
                self.hide()
            return

        self._last_sample = sample
        self._last_rgb = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
        self._last_tier = tier_label
        if not self.failed and BigWorld is not None:
            try:
                if self.native is None:
                    self.native = _GamefaceProbHud(self)
                    window = self.native.window
                    if window is None:
                        raise RuntimeError('Gameface HUD window unavailable')
                    window.load()
                if self.native is None:
                    return
                if self.native.update(text, rgb_to_hex(self._last_rgb)) or self.failed:
                    return
            except Exception as error:
                self.fallback(repr(error))
                return
        super(_BattleProbHud, self).update(sample, rgb, force=force, tier_label=tier_label)


RENDERER = _BattleProbHud()


class _HudDragController(object):
    """Optional Ctrl + Left Click dragging for the probability (%) text HUD."""

    def __init__(self):
        self._drag_start = None
        self._left_down = False
        self._input = None
        self._start_ox = 0.0
        self._start_oy = 0.0
        self._x_key = 'offset_x_arcade'
        self._y_key = 'offset_y_arcade'

    def install(self):
        if self._input is not None or InputHandler is None or Keys is None or GUI is None:
            return
        try:
            handler = InputHandler.g_instance
            handler.onKeyDown += self._on_key_down
            try:
                handler.onKeyUp += self._on_key_up
            except Exception:
                handler.onKeyDown -= self._on_key_down
                raise
            self._input = handler
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def uninstall(self):
        self._left_down = False
        self.end_drag(save=True)
        handler, self._input = self._input, None
        if handler is None:
            return
        try:
            handler.onKeyDown -= self._on_key_down
            handler.onKeyUp -= self._on_key_up
        except Exception:
            LOG_CURRENT_EXCEPTION()

    @staticmethod
    def _cursor_pixels(mx, my):
        if BigWorld is None:
            return float(mx), float(my)
        sw = max(1.0, float(BigWorld.screenWidth()))
        sh = max(1.0, float(BigWorld.screenHeight()))
        fx, fy = float(mx), float(my)
        if -1.5 <= fx <= 1.5 and -1.5 <= fy <= 1.5:
            return (fx + 1.0) * 0.5 * sw, (1.0 - fy) * 0.5 * sh
        return fx, fy

    @staticmethod
    def _is_key_down(code):
        if BigWorld is None or code is None:
            return False
        try:
            return bool(BigWorld.isKeyDown(code))
        except Exception:
            return False

    def _try_begin_drag(self):
        if GUI is None or SETTINGS.get('disable_dragging', False) or not SETTINGS['show_probability_text']:
            return
        try:
            cursor = GUI.mcursor()
            if not cursor.inWindow:
                return
            px, py = self._cursor_pixels(*cursor.position)
        except Exception:
            return
        if not RENDERER.is_point_over_hud(px, py):
            return
        self._x_key, self._y_key = _get_active_offset_keys()
        self._start_ox = float(SETTINGS.get(self._x_key, 0.0))
        self._start_oy = float(SETTINGS.get(self._y_key, 0.045))
        self._drag_start = (px, py)

    def _on_key_down(self, event):
        try:
            is_left = Keys is not None and event.isMouseButton() and event.key == Keys.KEY_LEFTMOUSE
        except Exception:
            is_left = False
        if self._left_down or not is_left:
            return
        self._left_down = True
        if SETTINGS.get('enabled', True) and event.isCtrlDown():
            self._try_begin_drag()

    def _on_key_up(self, event):
        try:
            if Keys is not None and event.isMouseButton() and event.key == Keys.KEY_LEFTMOUSE:
                self._left_down = False
                self.end_drag(save=True)
                return
            if self._drag_start is not None and not event.isCtrlDown():
                self.end_drag(save=True)
        except Exception:
            pass

    def end_drag(self, save=True):
        if self._drag_start is None:
            return
        self._drag_start = None
        if save:
            save_config()
            RENDERER.refresh_last()

    def on_mouse_delta(self, dx, dy):
        start = self._drag_start
        if start is None:
            return
        if SETTINGS.get('disable_dragging', False) or not SETTINGS.get('enabled', True):
            self.end_drag(save=False)
            return
        if BigWorld is None or GUI is None or not self._is_key_down(getattr(Keys, 'KEY_LEFTMOUSE', None)):
            self._left_down = False
            self.end_drag(save=True)
            return
        try:
            cursor = GUI.mcursor()
            if not cursor.inWindow:
                return
            sw = max(1.0, float(BigWorld.screenWidth()))
            sh = max(1.0, float(BigWorld.screenHeight()))
            px, py = self._cursor_pixels(*cursor.position)
            new_ox = _clamp(self._start_ox + (px - start[0]) / sw, -0.5, 0.5)
            new_oy = _clamp(self._start_oy + (py - start[1]) / sh, -0.5, 0.5)
            SETTINGS[self._x_key] = round(new_ox, 4)
            SETTINGS[self._y_key] = round(new_oy, 4)
            RENDERER.refresh_last()
        except Exception:
            pass


_HUD_DRAG = _HudDragController()


# =============================================================================
# Hooking Infrastructure (Instance & Classmethod Safe)
# =============================================================================

HOOKS_INSTALLED = False


def _positional(args, kwargs, index, name, default=None):
    if index < len(args):
        return args[index]
    return kwargs.get(name, default)


def _mouse_deltas(args, kwargs):
    if len(args) >= 2 and not hasattr(args[0], 'dx'):
        return float(args[0]), float(args[1])
    if len(args) == 1 and hasattr(args[0], 'dx'):
        return float(getattr(args[0], 'dx', 0.0)), float(getattr(args[0], 'dy', 0.0))
    return float(kwargs.get('dx', 0.0)), float(kwargs.get('dy', 0.0))


def install_hook(target_cls, attr_name, hook_func):
    if target_cls is None or not hasattr(target_cls, attr_name):
        return False
    raw_attr = target_cls.__dict__.get(attr_name)
    is_classmethod = isinstance(raw_attr, classmethod)
    orig_func = raw_attr.__func__ if is_classmethod else getattr(target_cls, attr_name)
    if getattr(orig_func, '_caphhh_tpr_wrapped', False):
        return False

    # Keep the hook chain intact for other mods. Only pending marker cleanup
    # and battle teardown need to run after switching off mid-battle.
    cleanup = hook_func in (hook_on_gun_marker_state_changed, hook_set_enabled,
                            hook_on_become_non_player, hook_on_become_player)

    def wrapper(*args, **kwargs):
        if not SETTINGS['enabled'] and not (cleanup and TINT_CONTROLLER._marker_state):
            return orig_func(*args, **kwargs)
        return hook_func(orig_func, *args, **kwargs)

    wrapper._caphhh_tpr_wrapped = True
    wrapper._caphhh_tpr_original = orig_func
    setattr(target_cls, attr_name, classmethod(wrapper) if is_classmethod else wrapper)
    return True


# =============================================================================
# Core Shot Result & Crosshair Hooks
# =============================================================================

def hook_get_shot_result(original, cls, *args, **kwargs):
    global _LAST_SAMPLE
    sample = ShotProbabilitySample()
    _CAPTURE_STACK.append(sample)
    try:
        result = original(cls, *args, **kwargs)
    finally:
        if _CAPTURE_STACK:
            _CAPTURE_STACK.pop()

    try:
        _finalize_sample(sample, result)
        gun_marker = _positional(args, kwargs, 0, 'gunMarker')
        if gun_marker is not None:
            _LAST_SAMPLE_BY_MARKER[id(gun_marker)] = sample
            if len(_LAST_SAMPLE_BY_MARKER) > 64:
                _LAST_SAMPLE_BY_MARKER.clear()
                _LAST_SAMPLE_BY_MARKER[id(gun_marker)] = sample
        _LAST_SAMPLE = sample
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return result


def hook_shot_result_modern_he(original, cls, *args, **kwargs):
    if _CAPTURE_STACK:
        _CAPTURE_STACK[-1].is_modern_he = True
    return original(cls, *args, **kwargs)


def hook_shot_result_default(original, cls, *args, **kwargs):
    if _CAPTURE_STACK:
        try:
            sample = _CAPTURE_STACK[-1]
            full_pp = _positional(args, kwargs, 2, 'fullPiercingPower', 0.0)
            shell = _positional(args, kwargs, 3, 'shell', None)
            sample.full_pp = float(full_pp) if full_pp is not None else 0.0
            if SETTINGS['debug_logging']:
                sample.trace = {'shell': str(getattr(shell, 'kind', 'unknown')), 'layers': []}
            if shell is not None:
                rand_val = getattr(shell, 'piercingPowerRandomization', None)
                if rand_val is not None:
                    sample.randomization = float(rand_val)
        except Exception:
            LOG_CURRENT_EXCEPTION()
    return original(cls, *args, **kwargs)


def hook_collect_debug_piercing_data(original, cls, *args, **kwargs):
    if _CAPTURE_STACK:
        try:
            sample = _CAPTURE_STACK[-1]
            if not sample.is_modern_he:
                pen_armor = _positional(args, kwargs, 1, 'penetrationArmor', None)
                min_pp_left = _positional(args, kwargs, 3, 'minPPower', None)
                max_pp_left = _positional(args, kwargs, 4, 'maxPPower', None)
                piercing_pct = _positional(args, kwargs, 5, 'piercingPercent', None)
                mat_info = _positional(args, kwargs, 6, 'matInfo', None)
                if sample.trace is not None:
                    sample.trace['layers'].append({
                        'penetrationArmor': pen_armor, 'minPPower': min_pp_left,
                        'maxPPower': max_pp_left, 'piercingPercent': piercing_pct,
                        'vehicleDamageFactor': getattr(mat_info, 'vehicleDamageFactor', None),
                    })

                if pen_armor is None:
                    sample.ricochet = True
                elif mat_info is not None and getattr(mat_info, 'vehicleDamageFactor', 0) > 0:
                    sample.outcome = 'main_armor'
                    sample.penetration_armor = float(pen_armor)
                    sample.piercing_percent = float(piercing_pct) if piercing_pct is not None else None

                    # Check if HEAT jet loss narrowed the +/-r span relative to full_pp * r
                    r = sample.randomization
                    expected_half = sample.full_pp * r
                    use_bounds = False
                    if min_pp_left is not None and max_pp_left is not None and expected_half > 5.0:
                        min_left, max_left = float(min_pp_left), float(max_pp_left)
                        obs_half = 0.5 * (max_left - min_left)
                        if 0.0 < obs_half < (expected_half - 1.5):
                            use_bounds = True
                            sample.probability = compute_probability_from_remaining_bounds(min_left, max_left, r)
                            # Map the zero-residual threshold back to the original roll's mm scale.
                            mid_left = 0.5 * (min_left + max_left)
                            sample.required_pp = max(0.0, sample.full_pp - mid_left * expected_half / obs_half)
                    if not use_bounds:
                        sample.probability = compute_penetration_probability(piercing_pct, r)
                        sample.required_pp = (sample.full_pp * sample.piercing_percent / 100.0
                                              if sample.piercing_percent is not None else None)
                    if sample.trace is not None:
                        sample.trace['mainLayer'] = len(sample.trace['layers']) - 1
                        sample.trace['method'] = 'bounds' if use_bounds else 'piercingPercent'
        except Exception:
            LOG_CURRENT_EXCEPTION()
    return original(cls, *args, **kwargs)


# Keep penetration traces independent of the tint logger's cooldown. A transition
# into a discrepant reading must be visible even during a rapid aim sweep.
_last_pen_trace = {}


def _log_penetration_trace(sample, marker_type, marker_state, previous, shot_result):
    if sample.trace is None or sample.outcome != 'main_armor':
        return
    now = _now_clock()
    direct = None
    if sample.full_pp > 0:
        direct = compute_penetration_probability(100.0 * sample.penetration_armor / sample.full_pp,
                                                 sample.randomization)
    discrepancy = direct is not None and abs(direct - sample.probability) >= 0.05
    source = 'marker' if _LAST_SAMPLE_BY_MARKER.get(id(marker_state)) is sample else 'fallback'
    fresh = sample is _LAST_SAMPLE and sample is not previous
    key = (discrepancy, source, fresh)
    last_time, last_key = _last_pen_trace.get(marker_type, (0, None))
    if key == last_key and 0 <= now - last_time < (0.15 if discrepancy else 0.5):
        return
    _last_pen_trace[marker_type] = (now, key)
    record = dict(sample.trace, marker=str(marker_type), source=source, fresh=fresh,
                  shotResult=shot_result, sampleResult=sample.shot_result,
                  fullPiercingPower=sample.full_pp, requiredPP=sample.required_pp,
                  randomization=sample.randomization,
                  probability=sample.probability, directProbability=direct,
                  discrepancy=discrepancy, hud=_format_probability_text(sample))
    _debug_log('PEN ' + json.dumps(record, separators=(',', ':'), default=str), force=True)


def _get_plugin_is_colorblind(plugin):
    colors = getattr(plugin, '_ShotResultIndicatorPlugin__colors', None)
    if isinstance(colors, dict):
        if colors.get(SHOT_RESULT.NOT_PIERCED) == 'purple':
            return True
    try:
        settings_core = getattr(plugin, 'settingsCore', None)
        if settings_core is not None:
            return bool(settings_core.getSetting('isColorBlind'))
    except Exception:
        pass
    return False


def _get_plugin_gun_tag_type(plugin):
    try:
        parent = getattr(plugin, '_parentObj', None)
        view_id = parent.getViewID() if parent is not None and hasattr(parent, 'getViewID') else None
        key_map = getattr(_crosshair_plugins_module, '_SETTINGS_KEY_TO_VIEW_ID', None)
        if isinstance(key_map, dict) and view_id is not None:
            for key, mapped_view_id in key_map.items():
                if mapped_view_id == view_id:
                    cfg = plugin._getSettings(key)
                    if isinstance(cfg, dict) and 'gunTagType' in cfg:
                        return int(cfg['gunTagType'])
    except Exception:
        pass
    return None


def hook_on_gun_marker_state_changed(original, self, *args, **kwargs):
    marker_type = _positional(args, kwargs, 0, 'markerType')
    if not SETTINGS.get('enabled', True):
        try:
            parent = getattr(self, '_parentObj', None)
            if parent is not None:
                TINT_CONTROLLER.reset_container_tints(parent)
                cache = getattr(self, '_ShotResultIndicatorPlugin__cache', None)
                if isinstance(cache, dict):
                    cache.clear()
        except Exception:
            LOG_CURRENT_EXCEPTION()
        return original(self, *args, **kwargs)

    if not getattr(self, '_ShotResultIndicatorPlugin__isEnabled', False):
        return original(self, *args, **kwargs)

    try:
        gun_marker_state = _positional(args, kwargs, 1, 'gunMarkerState')
        support_markers_info = _positional(args, kwargs, 2, 'supportMarkersInfo')
        previous = _LAST_SAMPLE
        shot_result = self._getShotResult(gun_marker_state, support_markers_info)
        sample = _LAST_SAMPLE_BY_MARKER.get(id(gun_marker_state), _LAST_SAMPLE)
        parent = getattr(self, '_parentObj', None)
        colors = getattr(self, '_ShotResultIndicatorPlugin__colors', None) or {}
        cache = getattr(self, '_ShotResultIndicatorPlugin__cache', None)

        if parent is None:
            return None

        # Leave non-enemy aims and Modern HE mathematically vanilla.
        # When vector reticle mode is active, keep the vector shape steady using
        # the idle color (off-target) or vanilla 3-state RGB (Modern HE).
        if sample is None or sample.outcome in ('none', 'modern_he') or sample.is_modern_he:
            vanilla_color = colors.get(shot_result, 'normal')
            if TINT_CONTROLLER.is_vector_mode_requested(SETTINGS):
                idle_rgb = get_idle_reticle_rgb(SETTINGS)
                if sample is not None and (sample.outcome == 'modern_he' or sample.is_modern_he):
                    vec_rgb = _NATIVE_FRAME_RGB.get(vanilla_color, idle_rgb)
                else:
                    vec_rgb = idle_rgb
                if TINT_CONTROLLER.apply_vector_reticle(
                    parent, marker_type, vec_rgb, alpha_mul=1.0, settings=SETTINGS, custom_flag=False
                ):
                    if isinstance(cache, dict):
                        cache[marker_type] = shot_result
                    RENDERER.hide()
                    return None
            was_custom = TINT_CONTROLLER.is_custom_active(parent, marker_type)
            prev_cached = cache.get(marker_type) if isinstance(cache, dict) else None
            if was_custom or prev_cached != shot_result:
                if was_custom:
                    ok = TINT_CONTROLLER.restore_vanilla(parent, marker_type, vanilla_color)
                else:
                    ok = parent.setGunMarkerColor(marker_type, vanilla_color)
                if ok and isinstance(cache, dict):
                    cache[marker_type] = shot_result
            RENDERER.hide()
            return None

        # Custom probability coloring for AP / APCR / APHE / HEAT / Legacy HE
        is_cb = _get_plugin_is_colorblind(self)
        gun_tag_type = _get_plugin_gun_tag_type(self)
        rgb, fallback_frame, tier_label = evaluate_reticle_color(sample, SETTINGS, is_colorblind=is_cb)
        alpha_mul = evaluate_tier_alpha_multiplier(tier_label, SETTINGS)
        force_native = (SETTINGS.get('color_mode') == 'native_frames')
        ok = TINT_CONTROLLER.apply_probability_color(
            parent,
            marker_type,
            rgb,
            fallback_frame,
            gun_tag_type=gun_tag_type,
            force_native=force_native,
            alpha_mul=alpha_mul,
            settings=SETTINGS,
        )
        if ok and isinstance(cache, dict):
            # Always keep a valid SHOT_RESULT enum in vanilla's cache so
            # __setEnabled iterating self.__colors[shotResult] never KeyErrors.
            cache[marker_type] = shot_result
        RENDERER.update(sample, rgb, tier_label=tier_label)
        if SETTINGS['debug_logging']:
            try:
                _log_penetration_trace(sample, marker_type, gun_marker_state, previous, shot_result)
            except Exception:
                LOG_CURRENT_EXCEPTION()
        return None
    except Exception:
        LOG_CURRENT_EXCEPTION()
        return original(self, *args, **kwargs)


def hook_set_enabled(original, self, *args, **kwargs):
    try:
        parent = getattr(self, '_parentObj', None)
        TINT_CONTROLLER.reset_container_tints(parent)
        RENDERER.hide()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return original(self, *args, **kwargs)


def hook_invalidate_gun_markers(original, self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    try:
        TINT_CONTROLLER.clear_cache()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return result


def hook_on_become_player(original, self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    try:
        TINT_CONTROLLER.reset()
        _LAST_SAMPLE_BY_MARKER.clear()
        _last_pen_trace.clear()
        RENDERER.hide()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return result


def hook_on_become_non_player(original, self, *args, **kwargs):
    try:
        _HUD_DRAG.end_drag(save=True)
        TINT_CONTROLLER.reset()
        _LAST_SAMPLE_BY_MARKER.clear()
        _last_pen_trace.clear()
        RENDERER.destroy()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return original(self, *args, **kwargs)


def hook_update_vehicle_health(original, self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    try:
        vehicle_id = _positional(args, kwargs, 0, 'vehicleID')
        health = _positional(args, kwargs, 1, 'health')
        own_id = getattr(self, 'playerVehicleID', None)
        if vehicle_id is not None and own_id is not None and vehicle_id == own_id and health is not None and health <= 0:
            RENDERER.hide()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return result


def hook_avatar_handle_mouse_event(original, self, *args, **kwargs):
    result = original(self, *args, **kwargs)
    if _HUD_DRAG._drag_start is None:
        return result
    try:
        dx, dy = _mouse_deltas(args, kwargs)
        _HUD_DRAG.on_mouse_delta(dx, dy)
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return result


# =============================================================================
# Aslain Mod Menu (Primary) + Legacy ModsSettingsAPI / ModsListAPI Fallback
# =============================================================================

_TIER5_PRESETS = {
    'balanced': {'tier_high': 90, 'tier_good': 65, 'tier_mid': 35, 'tier_low': 10},
    'conservative': {'tier_high': 95, 'tier_good': 75, 'tier_mid': 45, 'tier_low': 15},
    'aggressive': {'tier_high': 80, 'tier_good': 55, 'tier_mid': 30, 'tier_low': 10},
    'vanilla_split': {'tier_high': 93, 'tier_good': 70, 'tier_mid': 35, 'tier_low': 7},
}

_TIER3_PRESETS = {
    '75_25': {'green_threshold': 75, 'red_threshold': 25},
    '80_20': {'green_threshold': 80, 'red_threshold': 20},
    '85_15': {'green_threshold': 85, 'red_threshold': 15},
}

_VISUAL_REFRESH_KEYS = (
    'language',
    'color_mode',
    'color_palette',
    'distinct_zero_color',
    'custom_tier_colors',
    'tier5_color_1',
    'tier5_color_2',
    'tier5_color_3',
    'tier5_color_4',
    'tier5_color_5',
    'zero_color',
    'tier_high',
    'tier_good',
    'tier_mid',
    'tier_low',
    'green_threshold',
    'red_threshold',
)


def _format_swatch(rgb):
    return '<font color="%s"><b>██</b></font>' % rgb_to_hex(rgb)


def _build_tier5_legend_html(settings=None):
    cfg = settings if settings is not None else SETTINGS
    is_cb = _preview_is_colorblind()
    colors = get_resolved_tier5_colors(cfg, is_colorblind=is_cb)
    th = int(cfg.get('tier_high', DEFAULT_SETTINGS['tier_high']))
    tg = int(cfg.get('tier_good', DEFAULT_SETTINGS['tier_good']))
    tm = int(cfg.get('tier_mid', DEFAULT_SETTINGS['tier_mid']))
    tl = int(cfg.get('tier_low', 10))
    lines = [
        '%s %s %d%%–100%%' % (_format_swatch(colors[4]), _TEXT['tier_name_5'], th),
        '%s %s %d%%–%d%%' % (_format_swatch(colors[3]), _TEXT['tier_name_4'], tg, max(tg, th - 1)),
        '%s %s %d%%–%d%%' % (_format_swatch(colors[2]), _TEXT['tier_name_3'], tm, max(tm, tg - 1)),
        '%s %s %d%%–%d%%' % (_format_swatch(colors[1]), _TEXT['tier_name_2'], tl, max(tl, tm - 1)),
        '%s %s 0%%–%d%%' % (_format_swatch(colors[0]), _TEXT['tier_name_1'], max(0, tl - 1)),
    ]
    if cfg.get('distinct_zero_color', False):
        z_rgb = get_resolved_zero_color(cfg, is_colorblind=is_cb)
        lines.append('%s %s' % (_format_swatch(z_rgb), _TEXT['tier_name_0']))
    split = 2 if _resolve_language_code(cfg.get('language', 'auto')) == 'en' else 3
    return '  '.join(lines[:split]) + '\n' + '  '.join(lines[split:])


def _option_label(key, value):
    if key == 'language':
        if value == 'auto':
            return _TEXT['language_auto']
        return '%s (%s)' % (_LANGUAGE_NATIVE_NAMES.get(value, value), value)
    if key in ('color_mode', 'color_palette', 'indicator_style', 'reticle_style'):
        return _TEXT.get('opt_' + str(value), str(value))
    if key == 'reticle_idle_color':
        return _TEXT.get('col_' + str(value), str(value))
    if key in TIER5_COLOR_KEYS or key == 'zero_color':
        if value in _NAMED_COLOR_RGB:
            return _TEXT.get('col_' + str(value), str(value))
        if value == 'preset':
            return _TEXT.get('col_preset', 'Preset')
        return str(value)
    return str(value)


def _find_option_index(options, value):
    for idx, opt in enumerate(options):
        if opt == value:
            return idx
    return 0


def _make_checkbox(var_name, tab=None):
    item = {
        'type': 'CheckBox',
        'text': _TEXT[var_name],
        'value': bool(SETTINGS[var_name]),
        'varName': var_name,
    }
    tip_key = var_name + '_tip'
    if tip_key in _TEXT:
        item['tooltip'] = _TEXT[tip_key]
    if tab:
        item['tab'] = tab
    return item


def _menu_options(var_name):
    options = SETTING_OPTIONS[var_name]
    value = SETTINGS[var_name]
    if options is NAMED_COLOR_OPTIONS and value.startswith('#'):
        return options + (value,)
    return options


def _make_dropdown(var_name, tab=None):
    options = _menu_options(var_name)
    if var_name == 'language':
        labels = _language_option_labels()
    else:
        labels = [_option_label(var_name, opt) for opt in options]
    item = {
        'type': 'Dropdown',
        'text': _TEXT[var_name],
        'value': _find_option_index(options, SETTINGS[var_name]),
        'options': [{'label': label} for label in labels],
        'varName': var_name,
    }
    tip_key = var_name + '_tip'
    if tip_key in _TEXT:
        item['tooltip'] = _TEXT[tip_key]
    if tab:
        item['tab'] = tab
    return item


def _make_step_slider(var_name, tab=None):
    options = SETTING_OPTIONS[var_name]
    item = {
        'type': 'StepSlider',
        'text': _TEXT[var_name],
        'value': _find_option_index(options, SETTINGS[var_name]),
        'options': [{'label': str(opt)} for opt in options],
        'varName': var_name,
    }
    tip_key = var_name + '_tip'
    if tip_key in _TEXT:
        item['tooltip'] = _TEXT[tip_key]
    if tab:
        item['tab'] = tab
    return item


def _make_slider(var_name, minimum, maximum, step, tab=None, fmt=None):
    item = {
        'type': 'Slider',
        'text': _TEXT[var_name],
        'value': SETTINGS[var_name],
        'minimum': minimum,
        'maximum': maximum,
        'snapInterval': step,
        'format': fmt if fmt is not None else ('{{value}}%' if step >= 1 else '{{value}}'),
        'varName': var_name,
    }
    tip_key = var_name + '_tip'
    if tip_key in _TEXT:
        item['tooltip'] = _TEXT[tip_key]
    if tab:
        item['tab'] = tab
    return item


def _make_label(text_key, tab=None):
    item = {'type': 'Label', 'text': _TEXT[text_key]}
    if tab:
        item['tab'] = tab
    return item


def _make_button_row(var_name, text_key, button_specs, tab=None):
    buttons = []
    for name, label, width in button_specs:
        buttons.append({'name': name, 'text': label, 'width': width, 'height': 28})
    item = {
        'type': 'Button',
        'varName': var_name,
        'text': _TEXT[text_key] if text_key else '',
        'buttons': buttons,
    }
    if tab:
        item['tab'] = tab
    return item


def _make_raw_label(text, tab=None):
    item = {'type': 'Label', 'text': text}
    if tab:
        item['tab'] = tab
    return item


def _gate_by_color_mode(item, allowed_indices):
    item['masterVarName'] = 'color_mode'
    item['masterValue'] = list(allowed_indices) if len(allowed_indices) > 1 else allowed_indices[0]
    item['gateHides'] = True
    return item


def _gate_by_vector_reticle(item):
    item['masterVarName'] = 'reticle_style'
    item['masterValue'] = list(range(len(VECTOR_RETICLE_STYLES)))
    item['gateHides'] = True
    return item


def _make_tier5_slider(var_name, minimum, maximum, step, tier_idx, tab=None):
    item = _make_slider(var_name, minimum, maximum, step, tab=tab)
    colors = get_resolved_tier5_colors(SETTINGS, is_colorblind=_preview_is_colorblind())
    th = int(SETTINGS['tier_high'])
    tg = int(SETTINGS['tier_good'])
    tm = int(SETTINGS['tier_mid'])
    tl = int(SETTINGS.get('tier_low', 10))
    ranges = {
        4: '(%d%%–100%%)' % th,
        3: '(%d%%–%d%%)' % (tg, max(tg, th - 1)),
        2: '(%d%%–%d%%)' % (tm, max(tm, tg - 1)),
        1: '(%d%%–%d%%)' % (tl, max(tl, tm - 1)),
    }
    item['text'] = '%s %s %s' % (_format_swatch(colors[tier_idx]), _TEXT[var_name], ranges.get(tier_idx, ''))
    return item


def _preview_is_colorblind():
    try:
        from helpers import dependency
        from skeletons.account_helpers.settings_core import ISettingsCore
        return bool(dependency.instance(ISettingsCore).getSetting('isColorBlind'))
    except Exception:
        return False


def _preview_vanilla_gun_tag_type():
    try:
        from helpers import dependency
        from skeletons.account_helpers.settings_core import ISettingsCore
        core = dependency.instance(ISettingsCore)
        for key in ('sniper', 'arcade'):
            cfg = core.getSetting(key)
            if isinstance(cfg, dict) and 'gunTagType' in cfg:
                return int(cfg['gunTagType'])
    except Exception:
        pass
    return 3


def _preview_payload(draft, status_message=''):
    lang_code = _resolve_language_code(draft.get('language', 'auto'))
    text_tbl = _LOCALIZATION.get(lang_code, _LOCALIZATION['en'])
    mode = draft.get('color_mode', 'tiers_5')
    is_cb = _preview_is_colorblind()
    palette = resolve_effective_palette(draft['color_palette'], is_cb)
    tier5_colors = [list(c) for c in get_resolved_tier5_colors(draft, is_colorblind=is_cb)]
    tier3_colors = [list(c) for c in _TIER3_COLORS.get(palette, _TIER3_COLORS['standard'])]
    zero_color = list(get_resolved_zero_color(draft, is_colorblind=is_cb))
    grad_stops = [[p, list(c)] for p, c in _GRADIENT_STOPS.get(palette, _GRADIENT_STOPS['standard'])]
    return {
        'mode': mode,
        'modeLabel': text_tbl.get('opt_' + mode, mode),
        'reticleStyle': draft['reticle_style'],
        'reticleStyleLabel': text_tbl.get('opt_' + draft['reticle_style'], draft['reticle_style']),
        'vanillaGunTagType': _preview_vanilla_gun_tag_type(),
        'reticleSize': float(draft['reticle_size']),
        'reticleThickness': int(draft.get('reticle_thickness', 2)),
        'reticleOutline': bool(draft.get('reticle_outline', True)),
        'reticleIdleColor': list(get_idle_reticle_rgb(draft)),
        'palette': palette,
        'isCbPalette': palette in _COLORBLIND_PALETTES,
        'distinctZero': bool(draft.get('distinct_zero_color', False)),
        'alphaByTier': bool(draft.get('alpha_by_tier', False)),
        'tier5Colors': tier5_colors,
        'tier3Colors': tier3_colors,
        'zeroColor': zero_color,
        'zeroLabel': text_tbl.get('tier_name_0', '0% / Ricochet'),
        'gradientStops': grad_stops,
        'tierHigh': int(draft['tier_high']),
        'tierGood': int(draft['tier_good']),
        'tierMid': int(draft['tier_mid']),
        'tierLow': int(draft.get('tier_low', 10)),
        'tierNames': [
            text_tbl.get('tier_name_1', 'Very Low'),
            text_tbl.get('tier_name_2', 'Low'),
            text_tbl.get('tier_name_3', 'Coin Flip'),
            text_tbl.get('tier_name_4', 'High'),
            text_tbl.get('tier_name_5', 'Very High'),
        ],
        'greenThreshold': int(draft.get('green_threshold', 75)),
        'redThreshold': int(draft.get('red_threshold', 25)),
        'showText': bool(draft['show_probability_text']),
        'indicatorStyle': draft.get('indicator_style', 'percent'),
        'tierSymbols': _TIER_SYMBOLS.get(draft['indicator_style']),
        'showArmor': bool(draft['show_armor_details']),
        'fontSize': int(draft['text_font_size']),
        'textAlpha': float(draft.get('text_alpha', 0.95)),
        'textShadow': bool(draft.get('text_shadow', True)),
        'backplate': draft['text_backplate'],
        'demo': bool(draft.get('preview_demo', True)),
        'lang': lang_code,
        'status': status_message or '',
    }


def _mount_preview_model():
    from frameworks.wulf import ViewSettings, ViewModel
    from gui.impl.gen import R
    from gui.impl.pub import ViewImpl
    from helpers import dependency
    from skeletons.gui.impl import IGuiLoader
    from openwg_gameface import gf_mod_inject

    class PreviewModel(ViewModel):
        def _initialize(self):
            super(PreviewModel, self)._initialize()
            self._addStringProperty('tprDraft')
            base = 'coui://gui/gameface/mods/caphhhTpr/'
            gf_mod_inject(self, 'CaphTprPreview', scripts=[base + 'draw.js', base + 'menu.js'])

        def show(self, data):
            with self.transaction():
                self._setString(0, json.dumps(data, separators=(',', ':')))

    manager = dependency.instance(IGuiLoader).windowsManager
    host = manager.getViewByLayoutID(R.views.mods.aslain.ModMenu())
    if host is None:
        return None
    key = R.mods.caphhhTpr.views.Preview()
    child = host.getChildView(key)
    if child is None:
        child = ViewImpl(ViewSettings(key, model=PreviewModel(properties=2)))
        host.setChildView(key, child)
    return child.getViewModel()


def _reset_color_values():
    values = {'custom_tier_colors': False}  # type: dict[str, object]
    for key in TIER5_COLOR_KEYS + ('zero_color',):
        values[key] = 'preset'
    return values


class _MenuPreview(object):
    """Live Gameface HTML/Canvas preview mounted inside Aslain Mod Menu."""

    def __init__(self, api):
        self.api = api
        self.model = None
        self.pending = None
        self.draft = None
        self.message = ''

    def preview_controls(self):
        image = {
            'type': 'Image',
            'varName': 'tpr_preview',
            'width': 380,
            'height': 216,
            'containerWidth': 380,
            'containerHeight': 216,
            'align': 'center',
            'valign': 'center',
            'source': 'coui://gui/gameface/mods/caphhhTpr/preview.png',
            'label': _TEXT['preview_label'],
            'labelAlign': 'center',
        }
        return [image, _make_checkbox('preview_demo')]

    def refresh(self):
        self.closed()
        self.draft = copy.deepcopy(SETTINGS)
        self.message = ''
        if BigWorld is not None and hasattr(BigWorld, 'callback'):
            self.pending = BigWorld.callback(0.1, self._mount)
        else:
            self._mount()

    def _mount(self):
        self.pending = None
        try:
            self.model = _mount_preview_model()
            if self.model is not None:
                self._render()
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def closed(self):
        if self.pending is not None and BigWorld is not None and hasattr(BigWorld, 'cancelCallback'):
            try:
                BigWorld.cancelCallback(self.pending)
            except Exception:
                pass
        self.pending = None
        self.model = None
        self.draft = None

    def _render(self):
        if self.model is None or self.draft is None:
            return
        self.model.show(_preview_payload(self.draft, self.message))

    def changed(self, linkage, settings):
        if linkage != MOD_ID or self.draft is None:
            return
        source = copy.deepcopy(self.draft)
        source.update(normalize_settings_payload(settings))
        self.draft = sanitize_settings(source)
        self.message = ''
        self._render()

    def on_button(self, linkage, var_name, value=None, name=None):
        if linkage != MOD_ID:
            return
        action = name or value
        on_menu_button_clicked(linkage, var_name, value, name)
        if self.draft is not None:
            patch = None
            if var_name == 'tier5_presets' and action in _TIER5_PRESETS:
                patch = _TIER5_PRESETS[action]
            elif var_name == 'tier3_presets' and action in _TIER3_PRESETS:
                patch = _TIER3_PRESETS[action]
            elif var_name == 'reset_custom_colors':
                patch = _reset_color_values()
            elif var_name == 'reset_defaults':
                patch = _without_position_settings(DEFAULT_SETTINGS)
                patch.pop('enabled', None)
            if patch is not None:
                merged = copy.deepcopy(self.draft)  # type: dict[str, object]
                merged.update(normalize_settings_payload(patch))
                self.draft = sanitize_settings(merged)
        if var_name == 'reset_position':
            self.message = _TEXT['status_reset_pos']
        else:
            self.message = _TEXT['status_applied']
        self._render()

    def attach(self):
        self.api.registerLiveSettingsChange(MOD_ID, self.changed, fullsettings=True)
        self.api.onWindowOpened += self.refresh
        self.api.onWindowClosed += self.closed

    def detach(self):
        self.closed()
        try:
            self.api.onWindowOpened -= self.refresh
            self.api.onWindowClosed -= self.closed
            self.api.unregisterLiveSettingsChange(MOD_ID, self.changed)
        except Exception:
            pass


def _create_menu_preview(api):
    if all(hasattr(api, name) for name in (
        'setControlValue', 'onWindowOpened', 'onWindowClosed',
        'registerLiveSettingsChange', 'unregisterLiveSettingsChange',
    )):
        return _MenuPreview(api)
    return None


_MENU_PREVIEW = None


def _make_guide_image(var_name, stem, width_px, height_px, label_key, tab=None):
    lang_code = _resolve_language_code(SETTINGS.get('language', 'auto'))
    suffix = 'zh' if lang_code == 'zh_cn' else 'en'
    item = {
        'type': 'Image',
        'varName': var_name,
        'width': width_px,
        'height': height_px,
        'containerWidth': width_px,
        'containerHeight': height_px,
        'align': 'center',
        'valign': 'center',
        'source': 'coui://gui/gameface/mods/caphhhTpr/%s_%s.png' % (stem, suffix),
        'label': _TEXT[label_key],
        'labelAlign': 'center',
    }
    if tab:
        item['tab'] = tab
    return item


def build_settings_template():
    if _using_aslain:
        tab_reticle = _TEXT['tab_reticle']
        tab_thresholds = _TEXT['tab_thresholds']
        tab_custom = _TEXT['tab_custom_colors']
        tab_text = _TEXT['tab_text']
        tab_guide = _TEXT['tab_guide']

        legend_html = _build_tier5_legend_html(SETTINGS)

        armor_details = _make_checkbox('show_armor_details', tab=tab_text)
        armor_details.update(masterVarName='indicator_style', masterValue=[0, 3], gateHides=True)
        col1 = [
            # Tab 1: Reticle Style & Color
            _make_dropdown('color_mode', tab=tab_reticle),
            _make_dropdown('color_palette', tab=tab_reticle),
            _make_dropdown('reticle_style', tab=tab_reticle),
            _gate_by_vector_reticle(_make_slider('reticle_size', 0.6, 2.0, 0.1, tab=tab_reticle, fmt='{{value}}x')),
            _gate_by_vector_reticle(_make_slider('reticle_thickness', 1, 4, 1, tab=tab_reticle, fmt='{{value}}px')),
            _gate_by_vector_reticle(_make_checkbox('reticle_outline', tab=tab_reticle)),
            _gate_by_vector_reticle(_make_dropdown('reticle_idle_color', tab=tab_reticle)),
            # Tab 2: Thresholds (show only the controls matching current color_mode)
            _gate_by_color_mode(_make_label('tier5_section', tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_tier5_slider('tier_high', 55, 99, 1, 4, tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_tier5_slider('tier_good', 35, 95, 1, 3, tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_tier5_slider('tier_mid', 15, 80, 1, 2, tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_tier5_slider('tier_low', 1, 50, 1, 1, tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_label('tier5_presets', tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_button_row('tier5_presets', None, (
                ('balanced', _TEXT['tier5_preset_balanced'], 88),
                ('conservative', _TEXT['tier5_preset_conservative'], 88),
                ('aggressive', _TEXT['tier5_preset_aggressive'], 88),
                ('vanilla_split', _TEXT['tier5_preset_vanilla'], 84),
            ), tab=tab_thresholds), (0, 2)),
            _gate_by_color_mode(_make_label('tier3_section', tab=tab_thresholds), (1,)),
            _gate_by_color_mode(_make_slider('green_threshold', 50, 99, 1, tab=tab_thresholds), (1,)),
            _gate_by_color_mode(_make_slider('red_threshold', 1, 50, 1, tab=tab_thresholds), (1,)),
            _gate_by_color_mode(_make_label('tier3_presets', tab=tab_thresholds), (1,)),
            _gate_by_color_mode(_make_button_row('tier3_presets', None, (
                ('75_25', '75% / 25%', 92),
                ('80_20', '80% / 20%', 92),
                ('85_15', '85% / 15%', 92),
            ), tab=tab_thresholds), (1,)),
            _gate_by_color_mode(_make_label('gradient_threshold_hint', tab=tab_thresholds), (3,)),
            # Tab 3: Custom 5-Tier Named Colors
            _make_checkbox('custom_tier_colors', tab=tab_custom),
            _make_dropdown('tier5_color_5', tab=tab_custom),
            _make_dropdown('tier5_color_4', tab=tab_custom),
            _make_dropdown('tier5_color_3', tab=tab_custom),
            # Tab 4: Optional Indicator / Text
            _make_checkbox('show_probability_text', tab=tab_text),
            _make_dropdown('indicator_style', tab=tab_text),
            armor_details,
            _make_step_slider('text_font_size', tab=tab_text),
            _make_slider('text_alpha', 0.1, 1.0, 0.05, tab=tab_text),
            # Tab 5: Visual Scheme Guide (2x Retina PNG cards tailored for menu width)
            _make_guide_image('guide_palettes', 'guide_palettes', 380, 388, 'guide_palettes_label', tab=tab_guide),
        ]

        col2 = [
            # Tab 1: Live swatch legend, dual-coding, language, info, debug & reset
            _make_raw_label(legend_html, tab=tab_reticle),
            _make_checkbox('distinct_zero_color', tab=tab_reticle),
            _make_checkbox('alpha_by_tier', tab=tab_reticle),
            _make_dropdown('language', tab=tab_reticle),
            _make_label('info_mechanics', tab=tab_reticle),
            _make_checkbox('debug_logging', tab=tab_reticle),
            _make_button_row('reset_defaults', 'reset_defaults', (
                ('reset_defaults', _TEXT['reset_defaults_btn'], 160),
            ), tab=tab_reticle),
            # Tab 3: Custom 5-Tier Named Colors (remaining + legend + reset)
            _make_raw_label(legend_html, tab=tab_custom),
            _make_dropdown('tier5_color_2', tab=tab_custom),
            _make_dropdown('tier5_color_1', tab=tab_custom),
            _make_dropdown('zero_color', tab=tab_custom),
            _make_button_row('reset_custom_colors', 'reset_custom_colors', (
                ('reset_custom_colors', _TEXT['reset_custom_colors_btn'], 190),
            ), tab=tab_custom),
            # Tab 4: Optional Indicator / Text style & position reset
            _make_checkbox('text_backplate', tab=tab_text),
            _make_checkbox('text_shadow', tab=tab_text),
            _make_checkbox('disable_dragging', tab=tab_text),
            _make_button_row('reset_position', 'reset_position', (
                ('reset_position', _TEXT['reset_position_btn'], 210),
            ), tab=tab_text),
            # Tab 5: Visual Scheme Guide (right column balanced to left column height)
            _make_guide_image('guide_thresholds', 'guide_thresholds', 380, 228, 'guide_thresholds_label', tab=tab_guide),
            _make_guide_image('guide_modes', 'guide_modes', 380, 160, 'guide_modes_label', tab=tab_guide),
        ]

        if _MENU_PREVIEW is not None:
            # Aslain pins column1 (live Gameface Canvas preview) & column2 (quick controls)
            # above the 4 tabs (column3 & column4 folded underneath).
            top_controls = [
                _make_raw_label(legend_html),
                _make_dropdown('color_mode'),
                _make_dropdown('color_palette'),
            ]
            # Remove controls already pinned in top_controls from Tab 1
            pinned_vars = set(('color_mode', 'color_palette'))
            tab_col1 = [c for c in col1 if not (c.get('tab') == tab_reticle and c.get('varName') in pinned_vars)]
            tab_col2 = [c for c in col2 if not (c.get('tab') == tab_reticle and c.get('text') == legend_html)]
            return {
                'modDisplayName': _TEXT['mod_name'],
                'modDescription': _TEXT['mod_desc'],
                'modAuthor': 'Caph-dev',
                'modVersion': MOD_VERSION,
                'enabled': bool(SETTINGS['enabled']),
                'column1': _MENU_PREVIEW.preview_controls(),
                'column2': top_controls,
                'column3': tab_col1,
                'column4': tab_col2,
            }

        return {
            'modDisplayName': _TEXT['mod_name'],
            'modDescription': _TEXT['mod_desc'],
            'modAuthor': 'Caph-dev',
            'modVersion': MOD_VERSION,
            'enabled': bool(SETTINGS['enabled']),
            'column1': col1,
            'column2': col2,
        }

    # Legacy ModsSettingsAPI fallback (flat 2-column layout)
    col1 = [
        _make_dropdown('language'),
        _make_dropdown('reticle_style'),
        _make_slider('reticle_size', 0.6, 2.0, 0.1, fmt='{{value}}x'),
        _make_slider('reticle_thickness', 1, 4, 1, fmt='{{value}}px'),
        _make_checkbox('reticle_outline'),
        _make_dropdown('reticle_idle_color'),
        _make_dropdown('color_mode'),
        _make_dropdown('color_palette'),
        _make_checkbox('distinct_zero_color'),
        _make_checkbox('alpha_by_tier'),
        _make_slider('tier_high', 55, 99, 1),
        _make_slider('tier_good', 35, 95, 1),
        _make_slider('tier_mid', 15, 80, 1),
        _make_slider('tier_low', 1, 50, 1),
    ]
    col2 = [
        _make_slider('green_threshold', 50, 99, 1),
        _make_slider('red_threshold', 1, 50, 1),
        _make_checkbox('show_probability_text'),
        _make_dropdown('indicator_style'),
        _make_checkbox('show_armor_details'),
        _make_dropdown('text_font_size'),
        _make_slider('text_alpha', 0.1, 1.0, 0.05),
        _make_checkbox('text_backplate'),
        _make_checkbox('text_shadow'),
        _make_checkbox('disable_dragging'),
        _make_checkbox('debug_logging'),
    ]
    return {
        'modDisplayName': _TEXT['mod_name'],
        'enabled': bool(SETTINGS['enabled']),
        'column1': col1,
        'column2': col2,
    }


def _apply_control_values_to_menu(values):
    """Push preset/default values into Aslain Mod Menu's live draft controls."""
    if g_modsSettingsApi is not None and hasattr(g_modsSettingsApi, 'setControlValue'):
        for key, val in values.items():
            control_val = _find_option_index(SETTING_OPTIONS[key], val) if key in SETTING_OPTIONS else val
            try:
                g_modsSettingsApi.setControlValue(MOD_ID, key, control_val)
            except Exception:
                LOG_CURRENT_EXCEPTION()
        return True
    return False


def on_menu_button_clicked(linkage, var_name, value=None, name=None):
    global SETTINGS
    if linkage != MOD_ID:
        return
    action = name or value
    try:
        if var_name == 'reset_position':
            for key in POSITION_SETTING_KEYS:
                SETTINGS[key] = DEFAULT_SETTINGS[key]
            save_config()
            RENDERER.refresh_last()
            return

        if var_name == 'tier5_presets' and action in _TIER5_PRESETS:
            preset = _TIER5_PRESETS[action]
            if not _apply_control_values_to_menu(preset):
                on_settings_changed(MOD_ID, preset)
            return

        if var_name == 'tier3_presets' and action in _TIER3_PRESETS:
            preset = _TIER3_PRESETS[action]
            if not _apply_control_values_to_menu(preset):
                on_settings_changed(MOD_ID, preset)
            return

        if var_name == 'reset_custom_colors':
            reset_colors = _reset_color_values()
            if not _apply_control_values_to_menu(reset_colors):
                on_settings_changed(MOD_ID, reset_colors)
            return

        if var_name == 'reset_defaults':
            reset_values = _without_position_settings(DEFAULT_SETTINGS)
            reset_values.pop('enabled', None)
            if not _apply_control_values_to_menu(reset_values):
                on_settings_changed(MOD_ID, reset_values)
            return
    except Exception:
        LOG_CURRENT_EXCEPTION()


def normalize_settings_payload(raw_settings):
    normalized = copy.deepcopy(raw_settings) if isinstance(raw_settings, dict) else {}
    for var_name in SETTING_OPTIONS:
        if var_name not in normalized:
            continue
        options = _menu_options(var_name)
        raw_value = normalized[var_name]
        if isinstance(raw_value, bool):
            continue
        if var_name == 'text_font_size' and isinstance(raw_value, INTEGER_TYPES + (float,)):
            num = int(round(float(raw_value)))
            if num in options:
                normalized[var_name] = num
            else:
                idx = int(_clamp(num, 0, len(options) - 1))
                normalized[var_name] = options[idx]
        elif isinstance(raw_value, INTEGER_TYPES + (float,)):
            idx = int(_clamp(int(round(float(raw_value))), 0, len(options) - 1))
            normalized[var_name] = options[idx]
    return normalized


def apply_runtime_settings():
    global _LAST_SAMPLE
    if not SETTINGS['enabled']:
        _LAST_SAMPLE = None
        _LAST_SAMPLE_BY_MARKER.clear()
        _HUD_DRAG.end_drag(save=False)
        _HUD_DRAG.uninstall()
        RENDERER.destroy()
        return
    TINT_CONTROLLER.clear_cache()
    _HUD_DRAG.install()
    if not SETTINGS['show_probability_text']:
        _HUD_DRAG.end_drag(save=False)
        RENDERER.hide()
    else:
        RENDERER.refresh_last()


def _reregister_settings_template():
    global SETTINGS_TEMPLATE
    if g_modsSettingsApi is None or not hasattr(g_modsSettingsApi, 'setModTemplate'):
        return
    try:
        SETTINGS_TEMPLATE = build_settings_template()
        if _using_aslain:
            btn_handler = _MENU_PREVIEW.on_button if _MENU_PREVIEW is not None else on_menu_button_clicked
            g_modsSettingsApi.setModTemplate(MOD_ID, SETTINGS_TEMPLATE, on_settings_changed, btn_handler)
        else:
            g_modsSettingsApi.setModTemplate(MOD_ID, SETTINGS_TEMPLATE, on_settings_changed)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def on_settings_changed(linkage, new_settings):
    global SETTINGS
    if linkage != MOD_ID or not isinstance(new_settings, dict):
        return
    prev_snapshot = dict((k, SETTINGS.get(k)) for k in _VISUAL_REFRESH_KEYS)
    merged = copy.deepcopy(SETTINGS)
    changes = _without_position_settings(normalize_settings_payload(new_settings))
    for key, val in changes.items():
        if key in DEFAULT_SETTINGS:
            merged[key] = val
    SETTINGS = sanitize_settings(merged)
    _apply_language_setting()
    save_config()
    apply_runtime_settings()
    if any(SETTINGS.get(k) != prev_snapshot.get(k) for k in _VISUAL_REFRESH_KEYS):
        _reregister_settings_template()


def register_mod_settings():
    global SETTINGS_TEMPLATE, g_modsSettingsApi, templates, _using_aslain, _MENU_PREVIEW
    if _using_aslain:
        try:
            can_open = getattr(g_modsSettingsApi, 'canOpenWindow', None)
            if g_modsSettingsApi is not None and (can_open is None or can_open()):
                _MENU_PREVIEW = _create_menu_preview(g_modsSettingsApi)
                SETTINGS_TEMPLATE = build_settings_template()
                btn_handler = _MENU_PREVIEW.on_button if _MENU_PREVIEW is not None else on_menu_button_clicked
                saved = g_modsSettingsApi.setModTemplate(
                    MOD_ID, SETTINGS_TEMPLATE, on_settings_changed, btn_handler
                )
                if _MENU_PREVIEW is not None:
                    _MENU_PREVIEW.attach()
                if saved:
                    on_settings_changed(MOD_ID, saved)
                log('Aslain Mod Menu registered (live Gameface preview=%s).' % (_MENU_PREVIEW is not None))
                return
        except Exception:
            LOG_CURRENT_EXCEPTION()
        _MENU_PREVIEW = None
        native_api = g_modsSettingsApi
        g_modsSettingsApi, templates = _legacy_settings_api()
        _using_aslain = False
        if g_modsSettingsApi is native_api:
            g_modsSettingsApi, templates = None, None

    if g_modsSettingsApi is None:
        return

    SETTINGS_TEMPLATE = build_settings_template()
    try:
        saved = g_modsSettingsApi.getModSettings(MOD_ID, SETTINGS_TEMPLATE)
    except Exception:
        saved = None
    if saved:
        on_settings_changed(MOD_ID, saved)
        try:
            g_modsSettingsApi.registerCallback(MOD_ID, on_settings_changed)
        except Exception:
            pass
        log('ModSettingsAPI settings loaded.')
        return
    try:
        api_settings = g_modsSettingsApi.setModTemplate(MOD_ID, SETTINGS_TEMPLATE, on_settings_changed)
        if api_settings:
            on_settings_changed(MOD_ID, api_settings)
        log('ModSettingsAPI template registered.')
    except Exception:
        LOG_CURRENT_EXCEPTION()


def show_mod_settings_window():
    try:
        from helpers import dependency
        from gui.modsSettingsApi.skeleton import IModsSettingsApiInternal
        from gui.modsSettingsApi.view import loadView
        loadView(dependency.instance(IModsSettingsApiInternal))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def register_mods_list():
    try:
        from gui.modsListApi import g_modsListApi
    except ImportError:
        return
    try:
        g_modsListApi.addModification(
            id=MOD_ID,
            name=_TEXT['mod_name'],
            description=_TEXT['mod_desc'],
            icon='',
            enabled=True,
            login=False,
            lobby=True,
            callback=show_mod_settings_window,
        )
        log('ModsListAPI registered.')
    except Exception:
        LOG_CURRENT_EXCEPTION()


# =============================================================================
# Lifecycle
# =============================================================================

MOD_INITIALIZED = False


def install_hooks():
    global HOOKS_INSTALLED
    if HOOKS_INSTALLED:
        return

    if _gun_marker_ctrl_module is not None:
        shot_cls = getattr(_gun_marker_ctrl_module, '_CrosshairShotResults', None)
        if shot_cls is not None:
            install_hook(shot_cls, 'getShotResult', hook_get_shot_result)
            install_hook(shot_cls, '_CrosshairShotResults__shotResultModernHE', hook_shot_result_modern_he)
            install_hook(shot_cls, '_CrosshairShotResults__shotResultDefault', hook_shot_result_default)
            install_hook(shot_cls, '_CrosshairShotResults__collectDebugPiercingData', hook_collect_debug_piercing_data)

    if _crosshair_plugins_module is not None:
        plugin_cls = getattr(_crosshair_plugins_module, 'ShotResultIndicatorPlugin', None)
        if plugin_cls is not None:
            install_hook(plugin_cls, '_ShotResultIndicatorPlugin__onGunMarkerStateChanged', hook_on_gun_marker_state_changed)
            install_hook(plugin_cls, '_ShotResultIndicatorPlugin__setEnabled', hook_set_enabled)

    if _crosshair_container_module is not None:
        container_cls = getattr(_crosshair_container_module, 'CrosshairPanelContainer', None)
        if container_cls is not None:
            install_hook(container_cls, 'invalidateGunMarkers', hook_invalidate_gun_markers)

    install_hook(PlayerAvatar, 'onBecomePlayer', hook_on_become_player)
    install_hook(PlayerAvatar, 'onBecomeNonPlayer', hook_on_become_non_player)
    install_hook(PlayerAvatar, 'destroy', hook_on_become_non_player)
    install_hook(PlayerAvatar, 'updateVehicleHealth', hook_update_vehicle_health)

    if AvatarInputHandler is not None:
        install_hook(AvatarInputHandler, 'handleMouseEvent', hook_avatar_handle_mouse_event)

    HOOKS_INSTALLED = True


def init():
    global MOD_INITIALIZED
    if MOD_INITIALIZED:
        return
    MOD_INITIALIZED = True

    load_config()
    install_hooks()
    if g_eventBus is not None and events is not None and EVENT_BUS_SCOPE is not None:
        try:
            g_eventBus.addListener(events.GameEvent.GUI_VISIBILITY, RENDERER.on_visibility, scope=EVENT_BUS_SCOPE.BATTLE)
        except Exception:
            LOG_CURRENT_EXCEPTION()
    register_mod_settings()
    if not _using_aslain and g_modsSettingsApi is not None:
        register_mods_list()
    apply_runtime_settings()
    log('Loaded v%s successfully.' % MOD_VERSION)


def fini():
    global MOD_INITIALIZED, _MENU_PREVIEW
    if not MOD_INITIALIZED:
        return
    MOD_INITIALIZED = False

    try:
        if _MENU_PREVIEW is not None:
            _MENU_PREVIEW.detach()
            _MENU_PREVIEW = None
        if g_eventBus is not None and events is not None and EVENT_BUS_SCOPE is not None:
            try:
                g_eventBus.removeListener(events.GameEvent.GUI_VISIBILITY, RENDERER.on_visibility, scope=EVENT_BUS_SCOPE.BATTLE)
            except Exception:
                pass
        _HUD_DRAG.uninstall()
        TINT_CONTROLLER.reset()
        _LAST_SAMPLE_BY_MARKER.clear()
        _last_pen_trace.clear()
        RENDERER.destroy()
    finally:
        log('Unloaded.')


init()
