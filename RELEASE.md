# Release Guide / 发版指南

This document defines the clean, single-command release workflow for this mod.  
All version/config checks and packaging are automated via [scripts/release.py](scripts/release.py).

## Prerequisites / 前置条件

- Python 3.8+ (for tests & `scripts/release.py`)
- Python 2.7 interpreter (for WoT client `.pyc` bytecode compilation via `build.py`; configured in `build.json` or `WOT_PYTHON27`)
- [GitHub CLI (`gh`)](https://cli.github.com/) logged in via `gh auth login` (only needed for `--publish`)

## Versioning Rules / 版本号规则

- Follow [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH` (no leading `v`).
- **Two sources must always stay identical** (enforced automatically by `scripts/release.py --check`):
  1. `build.json` → `info.version`
  2. `python/gui/mods/mod_caphhh_truepen_reticle.py` → `MOD_VERSION`
- Use `python scripts/release.py --bump X.Y.Z` to update both atomically.
- Git tag format: `vX.Y.Z`.

## Standard Release Checklist / 标准发版流程

1. **Bump version** (skip for initial `0.1.0`):
   ```powershell
   python scripts/release.py --bump 0.2.0
   ```
2. **Update [CHANGELOG.md](CHANGELOG.md)**: add a `## [0.2.0] - YYYY-MM-DD` section describing user-facing changes.
3. **Run checks & build distributable artifacts**:
   ```powershell
   python scripts/release.py --build
   ```
   This automatically:
   - Checks `build.json` ↔ `MOD_VERSION` version parity
   - Checks `mods/configs/TruePenReticle/config.json` ↔ `DEFAULT_SETTINGS` parity (the release zip intentionally omits `mods/configs/`; the mod auto-creates `config.json` on first launch)
   - Checks all 6 bilingual `guide_*_{zh,en}.png` assets exist in `resources/gameface/`
   - Runs `python -m unittest discover -s tests -v`
   - Runs `python build.py --distribute` (Python 2.7 `.pyc` build; bundles unchanged `aslain.modmenu_*.wotmod` and `net.openwg.gameface_*.wotmod` from `deps/` or `<game_folder>/mods/<game_version>/` into a flat zip with no version folder)
   - Verifies `.wotmod` contains `meta.xml` with the expected version and all 6 guide PNGs, and the `.zip` is flat containing only the mod and its required dependencies (no `configs/` or version folders)
   - Verifies every bundled dependency matches its pinned official SHA-256 in `build.json` → `packaging.dependency_sha256` (build fails on any byte difference)
   - Writes `release/SHA256SUMS.txt`
4. **In-game smoke test / 实机冒烟测试**:
   ```powershell
   python build.py --distribute --ingame
   ```
   Verify in Garage (Aslain Mod Menu → live preview + Scheme Guide tab) and in a training room (AP/HEAT tinting and optional HUD indicator). For Modern HE, verify that both reticle modes keep the stock penetration result: vector mode uses the selected shape, while Vanilla Compatibility keeps the original shape.
5. **Commit, tag, and publish to GitHub Release**:
   ```powershell
   git add -A
   git commit -m "chore(release): v0.2.0"
   git tag v0.2.0
   git push origin main --tags
   python scripts/release.py --publish
   ```
   `--publish` reads the target repo dynamically from `git remote get-url origin` (no hardcoded repo name), extracts the matching section from `CHANGELOG.md` as release notes, and uploads:
   - `release/<archive>-<version>.zip` (flat bundle containing only `caphhh.TruePenReticle-<version>.wotmod` + unchanged `aslain.modmenu_*.wotmod` and `net.openwg.gameface_*.wotmod`; extract into `<WoT>/mods/<version>/`)
   - `release/<package>-<version>.wotmod` (standalone mod package)
   - `release/SHA256SUMS.txt`

## Troubleshooting / 常见问题

- **Config drift error**: run `python scripts/release.py --sync-config` to regenerate the default `config.json` directly from `DEFAULT_SETTINGS`.
- **Guide images out of date**: if you modified any palette colors, run `python tools/generate_menu_guides.py` and `python tools/generate_assets_showcase.py` before `--build`.
