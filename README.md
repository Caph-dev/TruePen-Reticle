# TruePen Reticle

English | [简体中文](README.zh-CN.md)

![TruePen Reticle Cover](assets/cover.png)

A World of Tanks client mod that replaces vanilla's coarse 3-color armor-penetration reticle (where **6.5% – 93.5%** penetration chance all appear identically yellow) with **exact normal-distribution penetration probability coloring**.

- **Zero duplicate raycasts**: hooks `_CrosshairShotResults` directly to reuse distance attenuation, normalization, ricochet, spaced armor, and HEAT jet-loss math.
- **Native Scaleform HD vector reticle**: draws razor-sharp, 0-latency vector reticles (`vector_cross`, `vector_cross_gap`, `vector_dot`, `vector_circle`, `vector_chevron`) directly inside `GunMarkerTag.graphics` with exact RGB and pure-black outlines — plus an improved **Vanilla Compatibility Mode (`vanilla`)** with hue-matched multi-frame tinting for vanilla/third-party SWF crosshairs.
- **Modern HE keeps the stock penetration result**: vector mode can still change the reticle’s appearance. Choose Vanilla Compatibility to keep the original reticle shape.
- **Glance-readable by default**: ships with 5 crisp discrete action bands (`80 / 55 / 30 / 10%`) to eliminate jitter during snap shots.
- **Zero-clutter setup**: 5-tab Aslain Mod Menu with a live in-battle reticle, 5-dot/HUD indicator & `3σ` bell-curve preview and English / Simplified Chinese localization (plus legacy `ModsSettingsAPI` fallback).

## Why TruePen?

Under World of Tanks' standard ±25% penetration RNG (`σ = 0.33 × r = 8.25%`), vanilla's single yellow state covers everything from **6.5%** (almost certain bounce) to **93.5%** (near-guaranteed pen). TruePen computes the exact normal CDF probability so you can distinguish hopeless shots from weakspots instantly:

![Same Yellow Example](assets/same_yellow_example.en.png)

## Coloring Modes

Four modes are available — **5-Tier Discrete** is recommended for fast decision-making in random battles, while **Continuous RGB Gradient**, **3-Tier Custom**, and **Built-in SWF Multi-Frame (`native_frames`)** remain selectable. If a custom crosshair does not support Scaleform `ColorTransform`, the mod automatically falls back to `native_frames`.

![Three Core Coloring Modes](assets/coloring_modes.en.png)

## 5-Tier Playstyle Presets

Switch between four one-click tactical presets (*Balanced*, *Safe / Slow Reload*, *Aggressive / Fast*, *Vanilla Split*) or fine-tune every tier boundary individually with sliders:

![5-Tier Playstyle Threshold Presets](assets/threshold_presets.en.png)

## Color Palettes & Colorblind Safety

Choose from **10 built-in palettes** across standard high-visibility and scientific colorblind-safe series, or override any individual tier (plus the `0% / ricochet` highlight) via named in-game swatches or `#RRGGBB` hex values in `config.json`. Setting `color_palette` to `auto` automatically follows the in-game colorblind toggle.

![Color Palettes Overview](assets/palettes_overview.en.png)

All CVD-safe palettes are verified with **Viénot 1999 (Prot/Deut)** and **Machado (Trit)** linear-RGB simulation matrices. **`reticle_red_blue`** keeps minimum adjacent perceptual distance (`Redmean Δ`) above 120 across every vision type, including grayscale:

![Colorblind Safety Comparison](assets/cvd_comparison.en.png)

## Optional Indicators & Dual-Coding

New installations keep the original reticle shape with **High Contrast** colors. The indicator shows penetration chance and **penetration / effective armor** in mm. For example, **10% (124/138)** means 124 mm of average penetration at this range versus 138 mm of effective armor required after accounting for preceding layers. Drag it with `Ctrl + Left-Click`. Under **Indicator / Text**, choose `percent`, `dots`, `percent_dots` or either tactical style:

- **Chevrons** (`chevrons`): down for low chances, up for high chances.
- **Crosses & Checks** (`symbols`): crosses for low chances, checks for high chances.

Double marks indicate the two extremes in five-tier mode. Both styles use `?` for uncertain shots and `⊘` for zero chance or ricochets, even when the separate zero color is off.

The Gameface indicator uses a crisp black outline. Enable **Tactical backplate** (`text_backplate`) to add a translucent dark background. Indicator opacity stays fixed at your chosen value (95% by default), independently of the reticle:

- **`alpha_by_tier`**: dims the reticle at low probabilities (`60% / 72% / 88% / 96% / 100%`) so high-probability weakspots stand out immediately.
- **`distinct_zero_color`**: separates `0%` / forced ricochet / module-only hits from low-probability red using a distinct highlight color.

![Optional HUD Indicators, Dual-Coding Opacity and 0% Highlight](assets/indicator_and_dual_coding.en.png)

## In-Game Configuration

Primary UI integration uses **Aslain Mod Menu** with **5 tabs** and a live Gameface preview (1:1 in-battle reticle & indicator viewport + `3σ` bell curve):

![Aslain Mod Menu Live Preview](assets/mod_menu.en.png)

| Tab | What You Can Adjust |
| --- | --- |
| **Reticle Color** | Master toggle, coloring mode, palette (`auto` or 10 built-ins), reticle style (5 HD vector shapes + Vanilla Compatibility), vector size / thickness / pure-black outline / idle color, `alpha_by_tier`, `distinct_zero_color` |
| **Thresholds** | 1-click playstyle presets, 5-tier cutoffs (`80 / 55 / 30 / 10%`), or 3-tier cutoffs (`75 / 25%`) |
| **5-Tier Colors** | Per-tier named color overrides and `0% / ricochet` highlight color |
| **Indicator / Text** | Optional HUD toggle, indicator style, penetration/armor details, font size, opacity, tactical backplate, shadow, drag lock |
| **Scheme Guide** | Built-in visual reference cards for palettes, threshold presets, and coloring modes |

## Installation

Extract all `.wotmod` files from the release zip directly into `<World_of_Tanks>/mods/<client_version>/`:

```text
<World_of_Tanks>/
└── mods/
    ├── <client_version>/
    │   ├── caphhh.TruePenReticle-<version>.wotmod
    │   ├── aslain.modmenu_<version>.wotmod
    │   └── net.openwg.gameface_<version>.wotmod
    └── configs/
        └── TruePenReticle/
            └── config.json   (auto-created on first launch)
```

- `caphhh.TruePenReticle-<version>.wotmod` (this mod)
- `aslain.modmenu_<version>.wotmod` (bundled unchanged from [Aslain/modmenu](https://github.com/Aslain/modmenu), permitted under its `NOTICE`)
- `net.openwg.gameface_<version>.wotmod` (bundled unchanged from [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface), required by both Aslain Mod Menu and the optional Gameface HUD / live preview)

No `configs/` folder is shipped in the zip — existing user configs are preserved when upgrading.

## Development & Release

```powershell
# Run offline unit tests
python -m unittest discover -s tests -v

# Check version, config, i18n, and Gameface asset parity
python scripts/release.py --check

# Build verified release artifacts (.wotmod, flat .zip, SHA256SUMS.txt)
python scripts/release.py --build

# Build and copy into the configured WoT client for in-game smoke testing
python build.py --distribute --ingame
```

Local-only generators (gitignored, excluded from `.wotmod` builds) live under `tools/` (`color_modes_preview.html`, `generate_color_preview.py`, `generate_assets_showcase.py`, `generate_menu_guides.py`).

See [RELEASE.md](RELEASE.md) and [CHANGELOG.md](CHANGELOG.md) for the release checklist and publishing workflow. Licensed under [GPL-3.0-only](LICENSE).
