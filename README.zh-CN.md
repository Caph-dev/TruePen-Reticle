# 精算击穿准星（TruePen Reticle）

[English](README.md) | 简体中文

![TruePen Reticle 封面](assets/cover.png)

面向《坦克世界》的客户端插件，用**精确正态分布击穿概率**替代原版粗糙的三色穿深指示器（解决原版 **6.5% ~ 93.5%** 击穿率全部显示为同一种黄色的问题）。

- **零重复射线计算**：直接钩住 `_CrosshairShotResults`，复用客户端距离穿深衰减、入射角转正、跳弹、前置间隙与 HEAT 射流衰减结果。
- **原生 Scaleform 高清矢量准星**：直接在 `GunMarkerTag.graphics` 中零延迟绘制 5 种高清矢量造型（高清十字线 / 战术中空十字 / 精准中心点 / 战术圆圈 / A 字型箭头），100% 真彩无偏色且带纯黑描边；同时保留**原版准星兼容模式（`vanilla`）**及多底帧防偏色优化，兼容原版与第三方 SWF 准星包。
- **现代 HE 沿用原版击穿判定结果**：矢量模式仍可改变准星外观。如需保留原有准星造型，请选择「原版准星兼容」。
- **默认 5 档离散色阶**：按 `80 / 55 / 30 / 10%` 划分为 5 个余光一眼区分的行动区间，甩炮无色差抖动。
- **所见即所得设置菜单**：Aslain Mod Menu 5 分页 + 实时实战准星、5 格能量点/指示器与 `3σ` 钟形曲线预览 + 简中/英文双语（亦兼容 `ModsSettingsAPI` 回退）。

## 为什么需要 TruePen？

在《坦克世界》常规炮弹 ±25% 穿深随机浮动（`σ = 0.33 × r = 8.25%`）下，原版的“黄色”覆盖了从 **6.5%**（几乎必跳）到 **93.5%**（接近稳穿）的巨大区间。TruePen 实时计算精确正态累积概率，让你一眼区分打不穿的硬装甲与可击穿弱点：

![原版同黄不同命示例](assets/same_yellow_example.zh-CN.png)

## 变色模式

内置 4 种变色模式 —— 默认推荐 **5 档离散色阶**，同时保留 **连续真彩渐变**、**3 档自定义阈值** 与零滤镜的 **原版 SWF 多色帧（`native_frames`）**；若第三方准星不支持 Scaleform `ColorTransform`，会自动降级至 `native_frames`。

![三大变色模式](assets/coloring_modes.zh-CN.png)

## 5 档打法阈值预设

提供 4 套一键战术预设（**均衡 / 稳健(长装填) / 激进(速射) / 原版增强**），也支持用滑块自由微调每条分界线：

![5 档打法阈值方案](assets/threshold_presets.zh-CN.png)

## 配色方案与色盲安全

内置 **10 套配色方案**（涵盖常规高辨识系列与科学色盲安全系列），并支持在菜单通过色名下拉框逐档覆盖 5 档颜色与 `0% / 跳弹` 高亮色（`config.json` 中亦支持 `#RRGGBB` Hex）。`color_palette` 设为 `auto` 时会自动跟随游戏内色盲开关。

![配色方案总览](assets/palettes_overview.zh-CN.png)

所有色盲安全方案均经过 **Viénot 1999（红/绿）** 与 **Machado（蓝黄）** 线性 RGB 矩阵校验。推荐的 **`增强红蓝（reticle_red_blue）`** 在全部视觉类型（含纯灰度）下的相邻最小色差（`Redmean Δ`）均 ≥ 123：

![色盲安全验证对比](assets/cvd_comparison.zh-CN.png)

## 可选指示器与双编码

首次安装默认保留原版准星造型，采用**高辨识度**配色。指示器默认显示击穿百分比和**等效穿深需求 / 初始穿深**（毫米）。例如 **10% (138/124)** 表示计入前置损耗后需要 138 毫米穿深，炮弹在当前距离、穿过前置层之前的平均穿深为 124 毫米。战斗中按住 **`Ctrl + 左键`** 可拖动位置。在「指示器/文字」中可选百分比、能量点、百分比 + 能量点，或两套战术符号：

- **双向箭头**（`chevrons`）：低概率向下，高概率向上。
- **叉号与对勾**（`symbols`）：低概率显示叉号，高概率显示对勾。

五档模式下，双符号表示极低或稳穿。两套方案均用 `?` 表示不确定，用 `⊘` 表示无法击穿或跳弹，无需开启独立高亮色。

Gameface 指示器默认采用高清黑色描边。在复杂地形上可开启**战术底板**（`text_backplate`），为读数添加半透明深色背景。指示器不透明度独立设置（默认 95%），不受准星档位影响：

- **`alpha_by_tier`（透明度双编码）**：低概率档位适当压暗准星（`60% / 72% / 88% / 96% / 100%`），让高概率弱点更突出。
- **`distinct_zero_color`（0% / 跳弹高亮）**：用独立颜色把 `0%` / 强制跳弹 / 仅坏模块与极低概率击穿区分开。

![指示器样式与双编码预览](assets/indicator_and_dual_coding.zh-CN.png)

## 游戏内设置

主菜单集成于 **Aslain Mod Menu**（共 **5 个分页**，内置 Gameface 实时实战准星、5 格能量点/指示器与 `3σ` 正态曲线预览）：

![Aslain Mod Menu 实时预览](assets/mod_menu.zh-CN.png)

| 分页 | 可配置项 |
| --- | --- |
| **准星配色** | 总开关、变色模式、配色方案（`auto` 或 10 套内置）、准星造型（5 种高清矢量 + 原版准星兼容）、矢量大小/线宽/纯黑描边/空闲色、透明度双编码、0%/跳弹独立高亮 |
| **概率阈值** | 一键打法预设、5 档分界线（默认 `80 / 55 / 30 / 10%`）或 3 档分界线（默认 `75 / 25%`） |
| **自定义 5 档色** | 逐档覆盖 5 档颜色与 `0% / 跳弹` 高亮色 |
| **指示器/文字** | 可选 HUD 开关、指示器样式、等效穿深需求/初始穿深、字号、透明度、战术底板、阴影、拖动锁定 |
| **方案图鉴** | 内置中英双语配色、阈值预设与变色模式图鉴 |

## 安装说明

将发布 `.zip` 中的所有 `.wotmod` 文件直接解压放入 `<坦克世界目录>/mods/<当前版本号>/`（zip 内无版本号文件夹，也没有 `configs/` 文件夹）：

```text
<坦克世界目录>/
└── mods/
    ├── <当前版本号>/
    │   ├── caphhh.TruePenReticle-<version>.wotmod
    │   ├── aslain.modmenu_<version>.wotmod
    │   └── net.openwg.gameface_<version>.wotmod
    └── configs/
        └── TruePenReticle/
            └── config.json   （首次启动自动生成）
```

- `caphhh.TruePenReticle-<version>.wotmod`（本插件本体）
- `aslain.modmenu_<version>.wotmod`（原样附带自 [Aslain/modmenu](https://github.com/Aslain/modmenu)，依据其 `NOTICE` 允许原样随包分发）
- `net.openwg.gameface_<version>.wotmod`（原样附带自 [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface)，为 Aslain Mod Menu 与实时预览 / Gameface HUD 的必要依赖）

插件首次启动会自动生成 `mods/configs/TruePenReticle/config.json`，覆盖升级不会影响已有配置。

## 开发与发布

```powershell
# 运行离线单元测试
python -m unittest discover -s tests -v

# 校验版本、默认配置、双语词条与 Gameface 资源一致性
python scripts/release.py --check

# 构建完整发布产物（.wotmod、扁平 .zip、SHA256SUMS.txt）
python scripts/release.py --build

# 构建并复制到本地配置的 WoT 客户端做实机冒烟测试
python build.py --distribute --ingame
```

本地可视化与生成脚本位于 `tools/` 目录（已加入 `.gitignore`，不打入 `.wotmod`）：`color_modes_preview.html`、`generate_color_preview.py`、`generate_assets_showcase.py`、`generate_menu_guides.py`。

完整发版清单与 GitHub Release 发布流程见 [RELEASE.md](RELEASE.md) 与 [CHANGELOG.md](CHANGELOG.md)；开源协议见 [LICENSE](LICENSE)（GPL-3.0-only）。
