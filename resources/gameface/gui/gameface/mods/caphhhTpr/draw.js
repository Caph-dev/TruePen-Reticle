// SPDX-License-Identifier: GPL-3.0-only
// Shared Canvas 2D renderer for both in-battle Gameface HUD and Aslain Mod Menu preview.
(function (root) {
    'use strict';

    var SIGMA_FACTOR = 0.33;
    var SQRT2 = Math.SQRT2;

    var DEFAULT_GRADIENT_STOPS = [
        [0.000, [255, 28, 28]],
        [0.200, [255, 92, 16]],
        [0.500, [255, 190, 0]],
        [0.750, [212, 255, 16]],
        [0.935, [28, 255, 64]],
        [1.000, [20, 255, 76]]
    ];

    var DEFAULT_TIER5 = [[255, 28, 28], [255, 96, 16], [255, 196, 0], [192, 255, 24], [24, 255, 64]];
    var DEFAULT_TIER3 = [[255, 28, 28], [255, 184, 0], [28, 255, 64]];

    var NATIVE_FRAME_RGB = {
        green: [74, 235, 64],
        yellow: [255, 220, 64],
        orange: [255, 150, 0],
        red: [240, 32, 32],
        pink: [236, 148, 242],
        purple: [156, 138, 255]
    };

    var TIER_ALPHAS = {
        zero: 0.55,
        tier1: 0.60,
        tier2: 0.72,
        tier3: 0.88,
        tier4: 0.96,
        tier5: 1.00,
        red: 0.68,
        yellow: 0.88,
        green: 1.00,
        gradient: 1.00
    };

    var TIER_DOTS = {
        zero: '○○○○○',
        tier1: '●○○○○',
        tier2: '●●○○○',
        tier3: '●●●○○',
        tier4: '●●●●○',
        tier5: '●●●●●',
        red: '●○○○○',
        yellow: '●●●○○',
        green: '●●●●●'
    };

    var TIER_SYMBOLS = {
        zero: '⊘',
        tier1: '—',
        tier2: '×',
        tier3: '?',
        tier4: '✓',
        tier5: '✓✓',
        red: '×',
        yellow: '?',
        green: '✓'
    };

    function clamp(v, lo, hi) {
        return v < lo ? lo : (v > hi ? hi : v);
    }

    // Abramowitz & Stegun 7.1.26 approximation for erfc(x), max error < 1.5e-7
    function erfc(x) {
        var sign = x >= 0 ? 1 : -1;
        var ax = Math.abs(x);
        var t = 1.0 / (1.0 + 0.3275911 * ax);
        var y = (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t;
        var res = y * Math.exp(-ax * ax);
        return sign >= 0 ? res : 2.0 - res;
    }

    function penetrationProb(ratioPct, r) {
        var rand = r || 0.25;
        var low = (1.0 - rand) * 100.0;
        var high = (1.0 + rand) * 100.0;
        if (ratioPct <= low) return 1.0;
        if (ratioPct >= high) return 0.0;
        var sigma = SIGMA_FACTOR * rand;
        var z = ((ratioPct / 100.0) - 1.0) / sigma;
        return clamp(0.5 * erfc(z / SQRT2), 0.0, 1.0);
    }

    function rgbCss(rgb, alpha) {
        var a = alpha === undefined ? 1 : clamp(alpha, 0, 1);
        return 'rgba(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ',' + a.toFixed(3) + ')';
    }

    function rgbToHex(rgb) {
        return '#' + [rgb[0], rgb[1], rgb[2]].map(function (c) {
            return ('0' + clamp(Math.round(c), 0, 255).toString(16)).slice(-2);
        }).join('').toUpperCase();
    }

    function interpolateGradient(prob, stops) {
        var list = (stops && stops.length >= 2) ? stops : DEFAULT_GRADIENT_STOPS;
        var p = clamp(prob, 0, 1);
        if (p <= list[0][0]) return list[0][1];
        for (var i = 0; i < list.length - 1; i++) {
            var p0 = list[i][0], c0 = list[i][1];
            var p1 = list[i + 1][0], c1 = list[i + 1][1];
            if (p <= p1) {
                var t = (p - p0) / Math.max(1e-6, p1 - p0);
                return [
                    Math.round(c0[0] + (c1[0] - c0[0]) * t),
                    Math.round(c0[1] + (c1[1] - c0[1]) * t),
                    Math.round(c0[2] + (c1[2] - c0[2]) * t)
                ];
            }
        }
        return list[list.length - 1][1];
    }

    function evaluateSample(prob, isZeroSpecial, cfg) {
        var mode = cfg.mode || 'tiers_5';
        var distinctZero = !!cfg.distinctZero;
        var isCbPalette = !!cfg.isCbPalette;
        var pct = clamp(prob, 0, 1) * 100.0;
        var tHigh = Number(cfg.tierHigh || 90);
        var tGood = Number(cfg.tierGood || 65);
        var tMid = Number(cfg.tierMid || 35);
        var tLow = Number(cfg.tierLow || 10);
        var gThr = Number(cfg.greenThreshold || 75);
        var rThr = Number(cfg.redThreshold || 25);

        var tier5Idx = 0, tier5Label = 'tier1';
        if (pct >= tHigh) { tier5Idx = 4; tier5Label = 'tier5'; }
        else if (pct >= tGood) { tier5Idx = 3; tier5Label = 'tier4'; }
        else if (pct >= tMid) { tier5Idx = 2; tier5Label = 'tier3'; }
        else if (pct >= tLow) { tier5Idx = 1; tier5Label = 'tier2'; }

        var frame = 'red';
        if (!isCbPalette) {
            if (distinctZero && (isZeroSpecial || prob <= 0.0005)) frame = 'purple';
            else if (mode === 'tiers_3') frame = (pct >= gThr) ? 'green' : ((pct > rThr) ? 'orange' : 'red');
            else if (pct >= tHigh) frame = 'green';
            else if (pct >= tGood) frame = 'yellow';
            else if (pct >= tMid) frame = 'orange';
            else if (pct >= tLow) frame = 'red';
            else frame = distinctZero ? 'purple' : 'red';
        } else {
            if (mode === 'tiers_3') frame = (pct >= gThr) ? 'yellow' : ((pct > rThr) ? 'pink' : 'purple');
            else if (pct >= tGood) frame = 'yellow';
            else if (pct >= tMid) frame = 'pink';
            else frame = 'purple';
        }

        var rgb, label;
        if (distinctZero && (isZeroSpecial || prob <= 0.0005)) {
            rgb = (mode === 'native_frames') ? (NATIVE_FRAME_RGB[frame] || NATIVE_FRAME_RGB.purple) : (cfg.zeroColor || [176, 72, 255]);
            label = 'zero';
        } else if (mode === 'tiers_5') {
            var c5 = (cfg.tier5Colors && cfg.tier5Colors.length === 5) ? cfg.tier5Colors : DEFAULT_TIER5;
            rgb = c5[tier5Idx];
            label = tier5Label;
        } else if (mode === 'tiers_3') {
            var c3 = (cfg.tier3Colors && cfg.tier3Colors.length === 3) ? cfg.tier3Colors : DEFAULT_TIER3;
            if (pct >= gThr) { rgb = c3[2]; label = 'green'; }
            else if (pct > rThr) { rgb = c3[1]; label = 'yellow'; }
            else { rgb = c3[0]; label = 'red'; }
        } else if (mode === 'native_frames') {
            rgb = NATIVE_FRAME_RGB[frame] || NATIVE_FRAME_RGB.orange;
            label = tier5Label;
        } else {
            rgb = interpolateGradient(prob, cfg.gradientStops);
            label = tier5Label;
        }

        var alphaMul = cfg.alphaByTier ? (TIER_ALPHAS[label] || 1.0) : 1.0;
        return { rgb: rgb, label: label, alphaMul: alphaMul };
    }

    function formatIndicatorText(pctInt, curArmor, isRicochet, label, cfg) {
        var style = cfg.indicatorStyle || 'percent';
        if (style === 'dots') return TIER_DOTS[label] || '●●●○○';
        if (style === 'symbols') return TIER_SYMBOLS[label] || '?';
        var txt = pctInt + '%';
        if (cfg.showArmor && !isRicochet) {
            txt = pctInt + '% (' + curArmor + '/340)';
        }
        if (style === 'percent_dots') {
            return txt + ' ' + (TIER_DOTS[label] || '●●●○○');
        }
        return txt;
    }

    function drawHudText(ctx, text, cx, cy, fontSize, colorHex, alpha, shadow) {
        if (!text) return null;
        var size = clamp(Number(fontSize) || 16, 10, 48);
        ctx.save();
        ctx.font = '700 ' + size + 'px "CaphTprSans", "Warhelios", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.globalAlpha = clamp(alpha === undefined ? 0.95 : alpha, 0.05, 1.0);

        var metrics = ctx.measureText(text);
        var textW = Math.max(24, Math.ceil(metrics.width));
        var textH = Math.ceil(size * 1.25);

        if (shadow) {
            ctx.shadowColor = 'rgba(0, 0, 0, 0.85)';
            ctx.shadowBlur = 4;
            ctx.shadowOffsetX = 1;
            ctx.shadowOffsetY = 1;
        }
        ctx.lineWidth = Math.max(2.5, size * 0.16);
        ctx.lineJoin = 'round';
        ctx.strokeStyle = 'rgba(0, 0, 0, 0.88)';
        ctx.strokeText(text, cx, cy);

        ctx.shadowColor = 'transparent';
        ctx.fillStyle = colorHex || '#FFFFFF';
        ctx.fillText(text, cx, cy);
        ctx.restore();

        var padX = 10, padY = 6;
        return {
            left: Math.floor(cx - textW * 0.5 - padX),
            top: Math.floor(cy - textH * 0.5 - padY),
            right: Math.ceil(cx + textW * 0.5 + padX),
            bottom: Math.ceil(cy + textH * 0.5 + padY)
        };
    }

    // In-battle fullscreen canvas presentation
    function presentHud(canvas, state, onBounds) {
        var ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        if (!state || !state.text) return;

        var cx = Math.round(canvas.width * (0.5 + (Number(state.x) || 0)));
        var cy = Math.round(canvas.height * (0.5 + (Number(state.y) || 0)));
        var effectiveAlpha = clamp((Number(state.alpha) || 0.95) * (state.alphaMul === undefined ? 1.0 : Number(state.alphaMul)), 0.08, 1.0);
        var box = drawHudText(ctx, state.text, cx, cy, state.fontSize, state.color, effectiveAlpha, state.shadow);
        if (onBounds && box) onBounds(box);
    }

    // Aslain Mod Menu live 380x180 bell-curve + reticle + indicator preview
    function presentMenuPreview(canvas, cfg, phase) {
        var ctx = canvas.getContext('2d');
        if (!ctx) return;
        var W = canvas.width;
        var H = canvas.height;
        ctx.clearRect(0, 0, W, H);

        // Dark sleek card background
        var bg = ctx.createLinearGradient(0, 0, 0, H);
        bg.addColorStop(0, '#141920');
        bg.addColorStop(1, '#0c1015');
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, W, H);
        ctx.strokeStyle = 'rgba(255,255,255,0.10)';
        ctx.lineWidth = 1;
        ctx.strokeRect(0.5, 0.5, W - 1, H - 1);

        // Bell curve plot box
        var left = 16, right = W - 16, top = 48, bottom = H - 34;
        var plotW = right - left;
        var plotH = bottom - top;
        var sigma = 8.25; // +/-25% -> 75%..125%

        // Draw filled bell curve columns colored by live settings
        for (var px = 0; px < plotW; px++) {
            var ratio = 75.0 + (px / Math.max(1, plotW - 1)) * 50.0;
            var z = (ratio - 100.0) / sigma;
            var density = Math.exp(-0.5 * z * z);
            var prob = penetrationProb(ratio, 0.25);
            var ev = evaluateSample(prob, false, cfg);
            var colH = Math.max(1, Math.round(density * plotH));
            ctx.fillStyle = rgbCss(ev.rgb, 0.72 * ev.alphaMul);
            ctx.fillRect(left + px, bottom - colH, 1.5, colH);
        }

        // Crisp white top bell curve outline
        ctx.beginPath();
        for (var i = 0; i <= plotW; i += 2) {
            var r2 = 75.0 + (i / plotW) * 50.0;
            var z2 = (r2 - 100.0) / sigma;
            var y2 = bottom - Math.exp(-0.5 * z2 * z2) * plotH;
            if (i === 0) ctx.moveTo(left + i, y2);
            else ctx.lineTo(left + i, y2);
        }
        ctx.strokeStyle = 'rgba(240, 246, 255, 0.85)';
        ctx.lineWidth = 1.5;
        ctx.stroke();

        // Axis baseline
        ctx.strokeStyle = 'rgba(255,255,255,0.22)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(left, bottom + 0.5);
        ctx.lineTo(right, bottom + 0.5);
        ctx.stroke();

        // Vanilla minPP (87.5%) and maxPP (112.5%) dashed lines
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.35)';
        var xMinPP = left + ((87.5 - 75.0) / 50.0) * plotW;
        var xMaxPP = left + ((112.5 - 75.0) / 50.0) * plotW;
        var xMean = left + 0.5 * plotW;
        [xMinPP, xMean, xMaxPP].forEach(function (vx) {
            ctx.beginPath();
            ctx.moveTo(Math.round(vx) + 0.5, top + 4);
            ctx.lineTo(Math.round(vx) + 0.5, bottom);
            ctx.stroke();
        });
        ctx.restore();

        // Axis ticks
        ctx.fillStyle = 'rgba(195, 208, 224, 0.78)';
        ctx.font = '600 10px "CaphTprSans", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillText('75%', left + 10, bottom + 4);
        ctx.fillText('87.5%', xMinPP, bottom + 4);
        ctx.fillText('100%', xMean, bottom + 4);
        ctx.fillText('112.5%', xMaxPP, bottom + 4);
        ctx.fillText('125%', right - 12, bottom + 4);

        // Current demo sample along curve (0..0.86 sweeps 78%..122%; 0.86..1.00 ricochet 0%)
        var isRicochet = phase > 0.86;
        var curRatio = isRicochet ? 125.0 : (78.0 + (phase / 0.86) * 44.0);
        var curArmor = Math.round(340.0 * curRatio / 100.0);
        var curProb = isRicochet ? 0.0 : penetrationProb(curRatio, 0.25);
        var curEv = evaluateSample(curProb, isRicochet, cfg);
        var curHex = rgbToHex(curEv.rgb);

        // Sweep cursor line & marker dot
        if (!isRicochet) {
            var cx = left + ((curRatio - 75.0) / 50.0) * plotW;
            var cz = (curRatio - 100.0) / sigma;
            var cy = bottom - Math.exp(-0.5 * cz * cz) * plotH;
            ctx.strokeStyle = '#FFFFFF';
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.moveTo(cx, top);
            ctx.lineTo(cx, bottom);
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(cx, cy, 4.5, 0, Math.PI * 2);
            ctx.fillStyle = curHex;
            ctx.fill();
            ctx.strokeStyle = '#000000';
            ctx.lineWidth = 1.5;
            ctx.stroke();
        }

        // Top-left reticle icon (A-chevron + center dot with alpha_by_tier applied!)
        var retX = 32, retY = 23;
        ctx.save();
        ctx.globalAlpha = curEv.alphaMul;
        ctx.strokeStyle = '#000000';
        ctx.lineWidth = 4.5;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.beginPath();
        ctx.moveTo(retX - 11, retY + 7);
        ctx.lineTo(retX, retY - 6);
        ctx.lineTo(retX + 11, retY + 7);
        ctx.stroke();
        ctx.strokeStyle = curHex;
        ctx.lineWidth = 2.4;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(retX, retY + 1, 3.2, 0, Math.PI * 2);
        ctx.fillStyle = curHex;
        ctx.fill();
        ctx.strokeStyle = '#000000';
        ctx.lineWidth = 1.2;
        ctx.stroke();
        ctx.restore();

        // Demo headline + mode subline
        var pctInt = Math.round(curProb * 100);
        var isZh = (cfg.lang === 'zh_cn');
        var headline = isRicochet
            ? (isZh ? '340 穿 · 强制跳弹 / 0%' : '340 pen · Ricochet / 0%')
            : (isZh ? ('340 穿 vs ' + curArmor + ' 等效 → ' + pctInt + '%') : ('340 pen vs ' + curArmor + 'mm → ' + pctInt + '%'));
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.font = '700 13px "CaphTprSans", sans-serif';
        ctx.fillStyle = curHex;
        ctx.fillText(headline, 54, 17);

        ctx.font = '400 11px "CaphTprSans", sans-serif';
        ctx.fillStyle = 'rgba(205, 215, 228, 0.78)';
        ctx.fillText(cfg.modeLabel || cfg.mode, 54, 33);

        // Live optional indicator preview badge on top-right when showText is enabled
        if (cfg.showText) {
            var hudTxt = formatIndicatorText(pctInt, curArmor, isRicochet, curEv.label, cfg);
            var previewFont = clamp(Number(cfg.fontSize) || 16, 12, 20);
            var effAlpha = clamp((Number(cfg.textAlpha) || 0.95) * curEv.alphaMul, 0.1, 1.0);
            drawHudText(ctx, hudTxt, W - 64, 24, previewFont, curHex, effAlpha, cfg.textShadow);
        }

        // Bottom caption
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.font = '400 10px "CaphTprSans", sans-serif';
        ctx.fillStyle = 'rgba(165, 180, 198, 0.75)';
        var foot = isZh
            ? '虚线区间 87.5%~112.5% 原版全亮黄（6.5%~93.5%）'
            : 'Dashed 87.5%-112.5% is all yellow in vanilla (6.5%-93.5%)';
        ctx.fillText(foot, W * 0.5, H - 3);
    }

    root.CaphTprHud = {
        presentHud: presentHud,
        presentMenuPreview: presentMenuPreview,
        evaluateSample: evaluateSample,
        penetrationProb: penetrationProb
    };
}(window));
