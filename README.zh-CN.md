# 击穿概率动态准星（TruePen Reticle）

面向《坦克世界》的客户端插件，用**精确正态分布击穿概率**替代原版粗糙的三色穿深指示器（解决原版 **6.5% ~ 93.5%** 击穿率全部显示为同一种黄色的问题）。

## 核心特性

- **精确复现客户端穿透计算**：直接钩住 `_CrosshairShotResults`，复用客户端已算好的距离穿深衰减、入射角转正、跳弹、前置间隙消耗与 HEAT 射流衰减，按 WoT 正态分布（$\sigma = 0.33 \times r$，常规 $\pm 25\%$ 炮弹即 $\sigma = 8.25\%$）实时换算精确击穿概率。
- **现代 HE 保持原版逻辑**：所有走 Modern HE 逻辑的炮弹（常规直瞄 HE、HESH、Rocket HE、磨血 HE 等）完全不干预，保持原版准星显示。
- **以 5 档离散色阶为核心（共 4 种模式）**：
  - **5 档离散色阶（推荐默认）**：5 个余光一眼区分的行动区间（默认 `90 / 65 / 35 / 10%`），内置 **均衡 / 稳健(长装填) / 激进(速射) / 原版增强** 四套打法预设。
  - **3 档自定义阈值**：保持红/黄/绿三色习惯，自定义绿/红分界线（默认 ≥75% 绿、≤25% 红）。
  - **原版内置多色帧**：零滤镜，直接使用 `crosshairControls.swf` 内置多色帧（绿/黄/橙/红/紫）；第三方准星不支持 Scaleform `ColorTransform` 时也会自动降级到此模式。可选旁置文字颜色现已与 SWF 帧色保持一致。
  - **连续真彩渐变（旧版/进阶）**：保留 0% ~ 100% 平滑 RGB 插值模式供偏爱渐变的用户选用。
- **10 套配色方案 + 逐档自定义**：
  - 常规方案：`standard`（标准）、`high_contrast`（高辨识度冷暖跳变）、`dim_noise`（亮度降噪）、`vanilla_split`（原版盲区细分）。
  - 科学色盲安全方案：`reticle_red_blue`（增强红蓝，四种视觉全 ≥129）、`okabe_ito`（Okabe-Ito 蓝黄橙）、`ibm_cvd`（IBM 无障碍高饱和）、`cividis`（严格单调亮度金标准），以及 `colorblind`（色盲增强）、`wargaming_cb`（原版色盲）；支持 `auto` 自动跟随游戏内色盲开关。
  - 支持在菜单里通过**中文色名下拉框**逐档覆盖 5 档颜色与 0%/跳弹高亮色（`config.json` 中亦支持 `#RRGGBB` 自定义 Hex）。
- **颜色 + 透明度双编码（可选）**：开启 `alpha_by_tier` 后，低概率档位略微暗淡降噪，高概率与稳穿档保持高亮不透明。
- **0% / 强制跳弹 / 仅坏模块单独高亮（可选）**：用独立颜色与极低概率击穿区分。
- **可选极简多维指示器**：默认关闭以保持纯净准星；开启后支持 `百分比 (92%)`、`5 格能量点 (●●●●○)`、`战术符号 (✓✓ / ✓ / ? / × / —)`、`百分比+能量点`，可附带等效/穿深并支持 `Ctrl + 左键` 拖动位置。
- **所见即所得设置集成**：Aslain Mod Menu 4 分页（准星配色 / 概率阈值 / 自定义 5 档色 / 指示器与文字），内置动态彩色 `██` 色块与区间预览、简中/英文双语界面（亦兼容 ModsSettingsAPI）。

## 可视化预览与编辑器

在 `tools/` 目录下提供了零依赖的可视化工具（已加入 `.gitignore`，不影响打包）：

- [tools/color_modes_preview.html](tools/color_modes_preview.html)：交互式 5 档调色板编辑器（支持拖动改阈值、逐档选色、对比相邻档色差、导入/导出 `config.json`）。
- [tools/color_modes_preview.png](tools/color_modes_preview.png)：6 套配色 × 5 档方案 / 战术预设 / 双编码与地形实景对比图（运行 `python tools/generate_color_preview.py` 可随时重新生成）。

## 构建与发布

```powershell
python -m unittest discover -s tests -v
python scripts/release.py --build
python build.py --distribute --ingame
```

完整发版流程、校验与 GitHub Release 发布见 [RELEASE.md](RELEASE.md) 与 [CHANGELOG.md](CHANGELOG.md)；协议见 [LICENSE](LICENSE)（GPL-3.0-only）。
