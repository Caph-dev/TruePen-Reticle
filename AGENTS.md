# AGENTS.md

Guidelines for coding agents working in **TruePen Reticle** (`caphhh.truePenReticle`), a World of Tanks client mod (GPL-3.0-only) that replaces vanilla's 3-state armor-penetration reticle coloring with exact normal-distribution penetration probability coloring.

## Repository Layout

- `python/gui/mods/mod_caphhh_truepen_reticle.py` — Single-file core mod (~3,390 lines), organized into sections: Py2/3 compat, localization (`_LOCALIZATION`), settings/config (`DEFAULT_SETTINGS`), probability math, color engine, `_GunMarkerTintController` (Scaleform `ColorTransform`), optional HUD (`_GamefaceProbHud` / `_BattleProbHud` / `_HudDragController`), hooks (`_CrosshairShotResults`, `ShotResultIndicatorPlugin`, `CrosshairPanelContainer`, `PlayerAvatar`, `AvatarInputHandler`), Aslain Mod Menu + legacy `ModsSettingsAPI` fallback, and lifecycle (`init`/`fini`).
- `resources/gameface/gui/gameface/mods/caphhhTpr/` — Gameface ES5 frontend & packaged images:
  - `ProbHud.html`, `view.js` — In-battle fullscreen transparent HUD view.
  - `menu.js` — Injected into Aslain Mod Menu for the live `3σ` bell-curve & reticle preview.
  - `draw.js` — Shared Canvas 2D renderer (`window.CaphTprHud`) used by both `view.js` and `menu.js`.
  - `preview.png` and 6 bilingual guide PNGs (`guide_{palettes,thresholds,modes}_{zh,en}.png`).
- `resources/gameface/gui/gen_resources/caphhh_tpr_hud.json` — Gameface layout manifest (`R.mods.caphhhTpr.views.ProbHud` and `Preview`).
- `mods/configs/TruePenReticle/config.json` — Canonical default config (must match `DEFAULT_SETTINGS`; omitted from release zips because the mod auto-creates it on first launch).
- `tests/` — Offline Python 3 `unittest` suite (4 files):
  - `test_probability_and_colors.py` — Math, tiers, gradients, palettes, CVD checks, overrides, indicator styles, legend HTML.
  - `test_hooks_and_tint_controller.py` — Shot-result hooks, Modern HE passthrough, Scaleform tinting & fallback, alpha dual-coding, position-key protection.
  - `test_aslain_menu_and_i18n.py` — EN/ZH-CN parity, language detection/switching, Aslain menu template, legacy API fallback.
  - `test_gameface_hud_and_preview.py` — Menu preview draft stream and in-battle Gameface HUD bounds/fallback.
- `build.json`, `build.py` — Packaging config and builder (compiles `.pyc` via Python 2.7 into `.wotmod` and flat distributable `.zip`).
- `scripts/release.py` — Unified release engineering CLI (`--check`, `--sync-config`, `--bump`, `--build`, `--publish`).
- `README.md`, `README.zh-CN.md`, `RELEASE.md`, `CHANGELOG.md` — Project docs and release checklist.
- `assets/` — Showcase PNGs (`color_modes_showcase.{en,zh-CN}.png`); `release/` binaries and `tools/` (Python 2.7 bundle, HTML/PNG preview and guide generators) are gitignored and excluded from `.wotmod` builds.

## Common Commands (Windows PowerShell 5.1)

Do not use `&&` / `||` chaining in PowerShell 5.1; use `;` and check `$LASTEXITCODE`.

```powershell
# Run offline unit tests
python -m unittest discover -s tests -v

# Check version parity, default config parity, Gameface assets, i18n parity, and tests
python scripts/release.py --check
python scripts/release.py --check --skip-tests

# Sync mods/configs/TruePenReticle/config.json from DEFAULT_SETTINGS
python scripts/release.py --sync-config

# Atomically bump version in build.json and MOD_VERSION
python scripts/release.py --bump X.Y.Z

# Full verified release build (writes release/*.wotmod, release/*.zip, release/SHA256SUMS.txt)
python scripts/release.py --build
python scripts/release.py --build --regen-guides

# Build and copy into configured WoT client for in-game smoke testing
python build.py --distribute --ingame

# Dry-run GitHub Release publishing (uses `gh` CLI and `git remote origin`)
python scripts/release.py --publish --dry-run
```

## Critical Constraints & Invariants

1. **Python 2.7 + Python 3 Dual Compatibility**
   - `build.py` compiles `python/` with **Python 2.7** (matching the WoT client; resolved via `build.json` `software.python`, `WOT_PYTHON27`, `C:\Python27\python.exe`, `tools/python27/python.exe`, or sibling workspace folders), while `tests/` and `scripts/release.py` import the same file in **Python 3**.
   - Keep `from __future__ import division`, use `STRING_TYPES` / `INTEGER_TYPES`, and avoid Python 3-only syntax (f-strings, type annotations, walrus operator, `nonlocal`, keyword-only args).
   - Guard all WoT client imports (`BigWorld`, `GUI`, `Avatar`, `gambiter`, `gui.aslainMenu`, `gui.modsSettingsApi`, etc.) with `try/except ImportError` (or `Exception` where appropriate) so offline import and tests stay clean.

2. **Enforced Parity Checks (`scripts/release.py --check`)**
   - **Version parity**: `build.json` → `info.version` and `mod_caphhh_truepen_reticle.py` → `MOD_VERSION` must match (`MAJOR.MINOR.PATCH`, no leading `v`). Always use `--bump`.
   - **Config parity**: `mods/configs/TruePenReticle/config.json` must exactly equal `DEFAULT_SETTINGS` (currently 32 keys). Run `--sync-config` after changing defaults.
   - **Localization parity**: `_LOCALIZATION['en']` and `_LOCALIZATION['zh_cn']` must have identical key sets (currently 108 keys).
   - **Required Gameface files**: All 11 entries in `REQUIRED_GAMEFACE_FILES` in `scripts/release.py` must exist, be non-empty, and be packaged under `res/gui/gameface/mods/caphhhTpr/`.

3. **Core Mod Behavior**
   - **Reuse client math, never double-raycast**: Hook `_CrosshairShotResults` (`getShotResult`, `__shotResultModernHE`, `__shotResultDefault`, `__collectDebugPiercingData`) using the reentrant-safe per-call stack.
   - **Modern HE stays vanilla**: Do not alter `_CrosshairShotResults__shotResultModernHE` behavior.
   - **Probability & JS renderer sync**: `PENETRATION_SIGMA_FACTOR = 0.33` (±25% RNG → σ = 0.0825). `draw.js` mirrors `SIGMA_FACTOR`, Abramowitz & Stegun `erfc`, `TIER_ALPHAS`, `TIER_DOTS`, `TIER_SYMBOLS`, `NATIVE_FRAME_RGB`, and fallback color defaults. Update both Python and `draw.js` when changing those constants.
   - **Scaleform tinting & fallback**: `_GunMarkerTintController` tints the calibrated `pink` frame of `crosshairControls.swf` with `offset = 0.0` so black outlines stay black. If Scaleform tinting fails on a custom crosshair, automatically fall back to `native_frames`.
   - **Optional HUD & drag position safety**: `show_probability_text` defaults to `False`. `_BattleProbHud` tries `_GamefaceProbHud` and falls back to GUIFlash / `GUI.Text`. `POSITION_SETTING_KEYS` (`offset_{x,y}_{arcade,sniper}`) are controlled by Ctrl+Left-Drag and intentionally ignored in settings callbacks.
   - **Menu UI**: Aslain Mod Menu (`gui.aslainMenu`) is primary and builds **5 tabs** in `build_settings_template()` (`tab_reticle`, `tab_thresholds`, `tab_custom_colors`, `tab_text`, `tab_guide` — note `README.md` still mentions 4 tabs; code is source of truth). Keep the legacy `gui.modsSettingsApi` fallback working.

4. **Gameface Frontend Conventions**
   - Write **ES5** JavaScript (`var`, `function`) in `resources/gameface/gui/gameface/mods/caphhhTpr/*.js` for Coherent/Gameface compatibility.
   - `menu.js` mounts onto `.mm-opts[data-mod="caphhh.truePenReticle"] .mm-image-frame` and connects to the `CaphTprPreview` subview model; `view.js` subscribes to `model` and stops cleanly on error (`model.onFrame({failed: true})`).

5. **Packaging & Asset Regeneration**
   - Keep `packaging.flat_archive: true` intact: release `.zip` must be flat (no subdirectories, no `configs/`) and contain only `caphhh.TruePenReticle-<version>.wotmod` plus unchanged `aslain.modmenu_*.wotmod` and `net.openwg.gameface_*.wotmod` resolved from `deps/` or `<game_folder>/mods/<game_version>/`.
   - **Bundled dependencies MUST be byte-identical to the official upstream release files** — mod portal reviewers verify the exact bundled binary and reject locally modified/recompiled copies.
     - Official sources: Aslain Mod Menu from GitHub `Aslain/modmenu` release asset; OpenWG Gameface from GitLab `openwg/wot.gameface` release asset. Verify the downloaded file against the publisher's published SHA-256 before use.
     - Place the verified official file in `deps/` (gitignored, preferred over the game folder) and pin its SHA-256 in `build.json` → `packaging.dependency_sha256`. `build.py` and `scripts/release.py --build` fail on checksum mismatch or any dependency without a pinned hash.
     - Never trust `<game_folder>/mods/<game_version>/` copies without a checksum match: local game/modpack installs may contain recompiled `.pyc` variants (e.g. Aslain Mod Menu 2.1.22 recompiled copy had a different SHA-256 and failed review). If the game folder copy differs, overwrite it with the official file from `deps/`.
     - When updating a dependency version, download the official release, verify its SHA-256, replace the old pinned entry in `build.json`, and rebuild the release.
   - When resubmitting a release after replacing a bundled dependency, overwrite both the local `release/` artifacts and the GitHub Release assets for the existing tag (`python scripts/release.py --publish`), then sync the local tag to the updated commit.
   - `build.py` cleans `python/` bytecode artifacts after bytecode builds; pass `--source` only for local testing.
   - If you change palette colors, threshold presets, or coloring modes, regenerate the 6 guide PNGs (`python tools/generate_menu_guides.py` or `scripts/release.py --build --regen-guides`) and showcase images (`python tools/generate_assets_showcase.py`) when `tools/` is present locally.

## Git Commit Conventions

Use [Conventional Commits](https://www.conventionalcommits.org/) for all commit messages:

```text
<type>[optional scope]: <short imperative summary>
```

- **Allowed types**:
  - `feat` — New user-facing feature (e.g., `feat(palette): add new CVD-safe color scheme`).
  - `fix` — Bug fix (e.g., `fix(tint): restore vanilla frame when leaving target`).
  - `docs` — Documentation-only changes (e.g., `docs: update README menu tab count`).
  - `refactor` — Code restructuring without behavior changes.
  - `test` — Adding or updating offline unit tests.
  - `chore` — Release, build, config, or maintenance tasks (e.g., `chore(release): v0.2.0`).
- Keep the subject concise, specific, and imperative (no trailing period).
- Include optional scope when helpful (e.g., `tint`, `hud`, `menu`, `i18n`, `release`, `gameface`).
- Keep commits focused on a single logical change; do not mix unrelated edits or commit gitignored artifacts (`release/*.wotmod`, `release/*.zip`, `release/SHA256SUMS.txt`, `tools/`).

## Verification Before Finishing

- Run `python -m unittest discover -s tests -v` after any Python change.
- Run `python scripts/release.py --check` when touching version, `DEFAULT_SETTINGS`, `config.json`, `_LOCALIZATION`, or Gameface assets.
- Keep `git status` clean of unintended changes; never commit `release/*.wotmod`, `release/*.zip`, `release/SHA256SUMS.txt`, or `tools/`.
