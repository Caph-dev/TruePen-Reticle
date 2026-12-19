# TruePen Reticle

A World of Tanks client mod that replaces the coarse 3-color vanilla armor-penetration reticle (where **6.5% – 93.5%** penetration chance all appear identically yellow) with **exact normal-distribution penetration probability coloring**.

## Features

- **Exact Probability Calculation**: Hooks `_CrosshairShotResults` directly to reuse the client's distance-attenuated penetration, normalization, ricochet, spaced armor, and HEAT jet-loss math with zero duplicate raycasts.
- **Modern HE Untouched**: Leaves Modern HE (direct-fire HE, HESH, Rocket HE, spall HE) completely vanilla.
- **5-Tier Discrete First (4 Modes Total)**:
  - **5-Tier Discrete (Recommended Default)**: 5 crisp, glance-readable action bands (default `90 / 65 / 35 / 10%`) with one-click playstyle presets (*Balanced*, *Safe / Slow Reload*, *Aggressive / Fast*, *Vanilla Split*).
  - **3-Tier Custom Thresholds**: familiar 3-color style with user-defined green/red probability cutoffs (default 75% / 25%).
  - **Built-in Multi-Frame**: pure SWF frame switching (`green` / `yellow` / `orange` / `red` / `purple`) with zero `ColorTransform`. Also used automatically as a fallback if Scaleform tinting is unavailable on a custom crosshair. Optional HUD indicator colors now stay aligned with the active SWF frame.
  - **Continuous RGB Gradient (Legacy / Advanced)**: smooth 0%–100% RGB ramp retained as an optional mode.
- **10 Palettes + Per-Tier Custom Overrides**:
  - Standard family: `standard`, `high_contrast` (magenta → red → yellow → mint), `dim_noise` (dimmed low tiers, bright high tiers), `vanilla_split` (subdivides vanilla's 6.5%–93.5% yellow band).
  - CVD-safe family (Viénot/Machado verified): `reticle_red_blue` (all-type safe red → yellow → blue), `okabe_ito`, `ibm_cvd`, `cividis` (monotonic luminance gold standard), plus `colorblind` and `wargaming_cb`, with `auto` following the in-game colorblind setting.
  - Override any of the 5 tiers (plus the 0%/ricochet highlight) with human-readable named swatches in-game or `#RRGGBB` hex values in `config.json`.
- **Optional Dual-Coding & Multi-Dimensional Indicator**:
  - `alpha_by_tier`: optionally dim low-probability tiers slightly while keeping high tiers crisp and opaque.
  - Optional near-reticle indicator (off by default, supports Ctrl+Left-Drag) with `percent`, `dots` (`●●●●○`), `symbols` (`✓✓ / ✓ / ? / × / —`), or `percent_dots` styles.
- **Aslain Mod Menu (Primary)**: 4-tab UI (*Reticle Color* / *Thresholds* / *5-Tier Colors* / *Indicator / Text*) with dynamic colored `██` swatch legends, interval labels, quick presets, and Simplified Chinese + English localization (plus legacy ModsSettingsAPI fallback).

## Visual Preview & Palette Editor

In `tools/` (gitignored, excluded from `.wotmod` builds):

- [tools/color_modes_preview.html](tools/color_modes_preview.html): Interactive 5-tier palette & threshold editor with drag-to-adjust cutoffs, per-tier color pickers, terrain/shape previews, and `config.json` import/export.
- [tools/color_modes_preview.png](tools/color_modes_preview.png): High-DPI static comparison chart (regenerate with `python tools/generate_color_preview.py`).

## Build & Release

```powershell
python -m unittest discover -s tests -v
python scripts/release.py --build
python build.py --distribute --ingame
```

See [RELEASE.md](RELEASE.md) and [CHANGELOG.md](CHANGELOG.md) for the full release checklist and GitHub Release publishing workflow. Licensed under [GPL-3.0-only](LICENSE).
