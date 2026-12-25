# Changelog / 变更日志

All notable changes to this project will be documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.4.0] - 2026-12-25

### Changed / 变更
- The indicator now shows penetration before effective armor: **10% (124/138)** means 124 mm average penetration at this range versus 138 mm effective armor required after preceding layers. This matches the mainstream penetration / armor order used by industry-standard penetration calculators. Only the readout order changed; penetration chance, colors and calculations are unchanged.
  - 指示器数值顺序改为「我方穿深在前、敌方等效装甲在后」：**10% (124/138)** 表示当前距离平均穿深 124 毫米，计入前置损耗后所需等效穿深 138 毫米。与主流穿深计算器保持一致的「穿深 / 装甲」顺序。仅调整显示顺序，击穿概率、配色和计算均不变。
- Updated the English and Simplified Chinese setting tips, README examples and Gameface preview sample to the new order.
  - 同步更新中英文设置说明、README 示例和 Gameface 预览示例为新顺序。

## [0.3.0] - 2026-12-21

### Added / 新增
- Choose **Chevrons** or **Crosses & Checks** under Indicator / Text. Both use vector marks in Gameface, a question mark for uncertain shots and a slashed circle for zero chance or ricochets. Existing tactical symbol users keep checks for high chances.
  - 在「指示器/文字」中可选「双向箭头」或「叉号与对勾」。两套战术符号在 Gameface 中均为矢量绘制，问号表示不确定，禁止符号表示无法击穿或跳弹。原战术符号用户保留高概率对勾。

### Changed / 变更
- New installs use Vanilla Compatibility, High Contrast and 80/55/30/10% tiers, with percentage and penetration details enabled. Existing settings are preserved.
  - 首次安装默认使用原版准星兼容、高辨识度配色和 80/55/30/10% 五档阈值，开启百分比和穿深详情。升级保留已有设置。
- Sharper Gameface indicator outlines, larger dots and an optional tactical backplate. Tier-based dimming now affects only the reticle.
  - 强化 Gameface 指示器描边，放大能量点，新增可选战术底板。按档位调整透明度仅影响准星。
- Clarified in the English and Simplified Chinese settings and README that Modern HE keeps the stock penetration result, but vector mode can still change the reticle’s appearance. Penetration calculations are unchanged.
  - 更新中英文设置说明和 README，明确现代 HE 沿用原版击穿判定结果，但矢量模式仍可改变准星外观。击穿计算不变。

### Fixed / 修复
- The indicator now shows required / initial penetration at the current range. The first number includes losses before the main armor, so a layered hit can read **8% (138/124)** instead of **8% (118/124)**. The penetration chance is unchanged.
  - 指示器改为显示「等效穿深需求 / 当前距离的初始穿深」。前一个数值计入命中主装甲前的穿深损耗，例如多层装甲下的 **8% (118/124)** 现显示为 **8% (138/124)**。击穿率不变。
- Indicator shadows now cover the full readout, including armor values, dots and tactical symbols, in battle and in the live preview.
  - 修复实战和预览中指示器阴影不完整的问题，阴影覆盖百分比、装甲读数、能量点和战术符号。
- Preserved custom hex colors when saving settings. Fixed English threshold labels, automatic colorblind swatches, hollow crosshair sizing and the vanilla idle preview.
  - 保存设置时保留自定义 Hex 颜色，修正英文阈值标签、自动色盲配色图例、中空十字尺寸和原版准星空闲预览。
- Matched gradient opacity to the preview, separated zero from low chances in standard native frames and fixed legacy HUD color and shadow updates.
  - 渐变模式透明度与预览一致，标准原版色帧区分零概率和低概率，修正旧版 HUD 的颜色与阴影刷新。
- Aslain now shows armor details only for percentage styles and clarifies which settings are kept on reset.
  - Aslain 菜单仅在百分比样式下显示装甲读数选项，并明确恢复默认时保留总开关和指示器位置。

## [0.2.1] - 2026-12-20

### Fixed / 修复
- **Release zip bundles the byte-identical official Aslain Mod Menu 2.1.22**: the earlier upload picked up the locally recompiled copy from the game folder (three `.pyc` files differed from the official release), which failed third-party review. `deps/aslain.modmenu_2.1.22.wotmod` now holds the official asset (`SHA-256 99a43fc522882a146fbf8f671e64d6a74e72bd98bc3770c3ce83f22668699dfe`), and `build.json` pins official SHA-256 values for both bundled dependencies; `build.py` and `scripts/release.py --build` fail if a bundled file differs by even one byte.
  - 发布 zip 改为附带与官方一致的 Aslain Mod Menu 2.1.22 原版文件：此前误打包了游戏目录中被本地重编译过的副本（3 个 `.pyc` 与官方发布不一致），导致审核无法验证。现已在 `build.json` 中固定两个依赖的官方 SHA-256，构建与发布校验发现任何字节差异即失败。
- **Coherent Gameface preview crash**: fixed `createRadialGradient()` inner radius (`r0 = 0`) with a null guard in `draw.js`, resolving the blank Aslain Mod Menu preview canvas in v0.2.0.
  - 修复 Coherent Gameface 中 `createRadialGradient()` 内半径非 `0` 返回 `null` 导致菜单实时预览空白的问题。
- **Missing Chinese text in Gameface Canvas**: prioritized `CaphTprZh` / `WarheliosZHCN` in `ctx.font` when Chinese UI is active so all CJK labels render crisply alongside Latin/digits.
  - 修复中文模式下 Gameface Canvas 仅加载西文字体导致预览区内中文全部不显示的问题。
- **Authentic vanilla reticle preview**: read the player's actual in-game `gunTagType` from `ISettingsCore` (`sniper` / `arcade`) and render the exact matching `crosshairControls.swf` vanilla shape instead of a generic placeholder.
  - 原版准星预览改为直接读取游戏 `ISettingsCore` 中的真实 `gunTagType`，按 `crosshairControls.swf` 实测几何还原对应准星造型。
- **Live indicator font-size preview & StepSlider normalization**: removed the hard `11px` clamp when combining `percent_dots` + `show_armor_details`, scaled indicator font smoothly across `12–32px` inside the widened preview viewport, and fixed `normalize_settings_payload()` for float `StepSlider` indices and direct pixel values.
  - 修复调整「指示器字号」在预览区无变化的问题（取消 `11px` 硬截断，改为全范围动态等比缩放，并修复 `StepSlider` 浮点索引与像素值归一 Bug）。
- **Threshold preset button layout**: moved `4-cutoff presets` / `3-Tier quick cutoffs` labels onto dedicated lines above the button rows so labels no longer wrap into narrow vertical strips; balanced English 5-tier legend wrapping (`2 + 3`).
  - 修复「概率阈值」页中 `4 档分界预设` / `3 档常用分界预设` 标题被 4 个按钮挤成竖排折行的问题，并优化英文版 5 档图例换行排版。

### Docs / 文档
- Added bilingual Aslain Mod Menu live-preview screenshots (`assets/mod_menu.en.png`, `assets/mod_menu.zh-CN.png`) and updated `README.md` / `README.zh-CN.md`.
  - 新增中英文 Aslain Mod Menu 实机预览截图并同步更新双语 README。

## [0.2.0] - 2026-12-19

### Added / 新增
- **Native Scaleform HD Vector Reticle (`gunTag.graphics`)** with zero-latency C++ tracking, exact RGB rendering, and crisp pure-black outline (default: `vector_cross`):
  - 5 built-in vector shapes: **HD Vector Crosshair (`vector_cross`)**, **Tactical Hollow Crosshair (`vector_cross_gap`)**, **Precision Center Dot (`vector_dot`)**, **Tactical Circle + Dot (`vector_circle`)**, and **A-Shape Chevron (`vector_chevron`)**.
  - Customizable `reticle_size` (`0.6x–2.0x`), `reticle_thickness` (`1px–4px`), `reticle_outline` (pure-black 1px outline), and `reticle_idle_color` (off-target neutral color).
  - Keeps Modern HE 100% mathematically vanilla (3-state colors on the active vector shape) and automatically falls back if `gunTag.graphics` is unavailable.
  - 新增**原生 Scaleform `gunTag.graphics` 自绘高清矢量准星**（默认 `vector_cross`）：零延迟原生跟随、100% 真彩无偏色与纯黑描边，提供 **高清十字线 / 战术中空十字 / 精准中心点 / 战术圆圈 / A 字型箭头** 5 种造型，支持大小、线宽、纯黑描边与空闲色自定义；现代 HE 保持原版 3 态逻辑，异常时自动回退。
- **Improved Vanilla Reticle Compatibility Mode (`vanilla`)**:
  - Selectable directly in Aslain Mod Menu under `Reticle style` (`准星造型` → `原版准星染色（优化兼容模式）`), preserving vanilla or third-party SWF reticle shapes.
  - Hue-matched multi-frame calibration (`compute_vanilla_tint`) eliminates the purple/blue/red border halo color shift on `X_noob_55` (`tagType=3`) and `A_noob_52` (`tagType=0`).
  - 保留并优化**原版准星染色兼容模式 (`vanilla`)**，可在菜单「准星造型」中手动切换；新增按目标色相自动选底帧的防偏色校准，消除 `X_noob_55` / `A_noob_52` 紫红描边导致的绿/黄/翠青偏蓝偏暗问题。
- **Upgraded Aslain Mod Menu Live Preview (`380 × 216`)**:
  - Added an in-battle reticle viewport (1:1 real-scale reticle inside an aiming circle + live 5-dot / percent / symbol indicator right beneath it, including off-target idle state) alongside live telemetry and the `3σ` normal-distribution bell curve.
  - 升级 Aslain 菜单顶部实时预览（`380 × 216`）：新增左上「实战准星 + 5 格能量点/指示器」1:1 同屏预览视口（含未瞄准空闲态演示）、右上实时规格面板与下方 `3σ` 正态分布曲线。

### Improved / 优化
- Gameface HUD and menu preview now load `WarheliosZHCN` CJK fonts and render `● / ○ / ✓ / ⊘` as crisp vector glyphs instead of fallback bitmap characters.
  - Gameface HUD 与菜单预览加载 `WarheliosZHCN` 中文字体，并将 `● / ○ / ✓ / ⊘` 改为纯矢量图形绘制，彻底清晰不发虚。
- Live syncing of 5-tier range labels in Aslain Mod Menu (`syncTierLabels`) and ascending `0% → 100%` probability axis orientation on the preview bell curve and threshold guides.
  - Aslain 菜单内 5 档区间文字实时联动更新，预览曲线与阈值图鉴统一为左低右高（`0% → 100%`）。
- Bypass shot-result sampling cleanly when the mod is disabled until re-enabled.
  - 插件禁用时干净跳过采样逻辑，减少无效开销并在重新启用后即时恢复。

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
