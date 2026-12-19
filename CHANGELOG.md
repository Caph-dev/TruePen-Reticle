# Changelog / 变更日志

All notable changes to this project will be documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-19

### Added / 新增
- Exact normal-distribution penetration probability calculation by hooking `_CrosshairShotResults` (`σ = 0.33 × r`, e.g., `σ = 8.25%` for `±25%` RNG shells), eliminating vanilla WoT's `6.5%–93.5%` yellow blind spot.
  - 钩住 `_CrosshairShotResults` 精确计算正态分布击穿概率，解决原版 `6.5%–93.5%` 全黄盲区。
- Modern HE left completely untouched (vanilla behavior preserved).
  - 现代 HE 保持原版逻辑不干预。
- **5-Tier Discrete (`tiers_5`) as recommended default**, alongside `tiers_3`, `native_frames` (zero-tint SWF fallback), and legacy `gradient`.
  - 默认采用 **5 档离散色阶**，保留 3 档自定义阈值、原版 SWF 多色帧（无滤镜自动降级）与连续真彩渐变模式。
- 10 built-in palettes (`standard`, `high_contrast`, `dim_noise`, `vanilla_split`, plus Viénot/Machado-verified CVD-safe `reticle_red_blue`, `okabe_ito`, `ibm_cvd`, `cividis`, `colorblind`, `wargaming_cb`) with `auto` following the in-game colorblind setting.
  - 内置 10 套配色方案（含 4 套科学色盲安全配色），支持 `auto` 自动跟随游戏内色盲开关。
- Per-tier custom color overrides (named swatches in-game, `#RRGGBB` hex in `config.json`), optional `distinct_zero_color`, and optional `alpha_by_tier` opacity dual-coding.
  - 支持逐档自定义颜色（色名下拉 / `#RRGGBB`）、`0%/跳弹/仅坏模块` 单独高亮、颜色+透明度双编码。
- Optional near-reticle indicator (off by default, `Ctrl + Left Drag` movable) with `percent`, `dots` (`●●●●○`), `symbols` (`✓✓/✓/?/×/—/⊘`), and `percent_dots` styles; Gameface HUD with GUIFlash / `GUI.Text` fallback.
  - 可选旁置指示器（默认关，支持 `Ctrl + 左键` 拖动）与 4 种样式；Gameface 渲染并支持 GUIFlash / `GUI.Text` 回退。
- Aslain Mod Menu integration with live Gameface `3σ` bell-curve preview, dynamic colored `██` swatch legends, 4 playstyle threshold presets, bilingual EN / ZH-CN UI, and a dedicated **Scheme Guide (`方案图鉴`)** tab with 2× Retina menu-sized reference PNGs.
  - Aslain Mod Menu 深度集成：顶部实时 Gameface `3σ` 曲线预览、动态彩色色块区间、4 套打法阈值预设、中英文双语与 **方案图鉴** 分页（6 张菜单尺寸高清参考图）。
- Bilingual showcase graphics in `assets/` (`color_modes_showcase.zh-CN.png` / `color_modes_showcase.en.png`).
  - `assets/` 下提供中英文总览展示图。
- Release engineering toolkit (`scripts/release.py`), `RELEASE.md`, `CHANGELOG.md`, and `LICENSE` (GPL-3.0-only).
  - 新增发版校验/打包/发布脚本 `scripts/release.py`、发版文档与 GPL-3.0 协议。
