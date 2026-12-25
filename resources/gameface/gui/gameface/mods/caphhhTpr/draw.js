// SPDX-License-Identifier: GPL-3.0-only
// Shared Canvas 2D renderer for both in-battle Gameface HUD and Aslain Mod Menu preview.
(function (root) {
    'use strict';

    var SIGMA_FACTOR = 0.33;
    var SQRT2 = Math.SQRT2;

    var DEFAULT_GRADIENT_STOPS = [
        [0.000, [214, 40, 114]],
        [0.220, [255, 48, 32]],
        [0.500, [255, 230, 0]],
        [0.750, [156, 255, 26]],
        [0.935, [0, 245, 160]],
        [1.000, [0, 255, 178]]
    ];

    var DEFAULT_TIER5 = [[214, 40, 114], [255, 48, 32], [255, 230, 0], [156, 255, 26], [0, 245, 160]];
    var DEFAULT_TIER3 = [DEFAULT_TIER5[1], DEFAULT_TIER5[2], DEFAULT_TIER5[4]];

    var NATIVE_FRAME_RGB = {
        green: [58, 224, 58],
        yellow: [242, 222, 52],
        orange: [255, 132, 32],
        red: [236, 48, 48],
        pink: [242, 146, 238],
        purple: [168, 72, 255]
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
        green: 1.00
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
        var tHigh = Number(cfg.tierHigh || 80);
        var tGood = Number(cfg.tierGood || 55);
        var tMid = Number(cfg.tierMid || 30);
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
            else frame = 'red';
        } else {
            if (mode === 'tiers_3') frame = (pct >= gThr) ? 'yellow' : ((pct > rThr) ? 'pink' : 'purple');
            else if (pct >= tGood) frame = 'yellow';
            else if (pct >= tMid) frame = 'pink';
            else frame = 'purple';
        }

        var rgb, label;
        if (distinctZero && (isZeroSpecial || prob <= 0.0005)) {
            rgb = (mode === 'native_frames') ? (NATIVE_FRAME_RGB[frame] || NATIVE_FRAME_RGB.purple) : (cfg.zeroColor || [140, 96, 255]);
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
        // Python supplies the selected scale used for battle and legacy HUD text.
        if (cfg.tierSymbols) return cfg.tierSymbols[isRicochet ? 'zero' : label];
        var txt = pctInt + '%';
        if (cfg.showArmor !== false && !isRicochet) {
            txt = pctInt + '% (340/' + curArmor + ')';
        }
        if (style === 'percent_dots') {
            return txt + ' ' + (TIER_DOTS[label] || '●●●○○');
        }
        return txt;
    }

    function tokenizeHudText(text) {
        // A tactical mark occupies one fixed slot, even for double chevrons or checks.
        if ('∨∧×✓?⊘'.indexOf(text.charAt(0)) !== -1) return [{ type: text }];
        var tokens = [];
        var buf = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '●' || ch === '○') {
                if (buf) {
                    tokens.push({ type: 'text', val: buf });
                    buf = '';
                }
                tokens.push({ type: ch === '●' ? 'dot_full' : 'dot_empty' });
            } else {
                buf += ch;
            }
        }
        if (buf) tokens.push({ type: 'text', val: buf });
        return tokens;
    }

    function tokenWidth(ctx, tok, size) {
        if (tok.type === 'text') return Math.ceil(ctx.measureText(tok.val).width);
        if (tok.type === 'dot_full' || tok.type === 'dot_empty') return size * 0.84;
        return size * 1.60;
    }

    function traceSymbol(ctx, symbol, x, y, size) {
        var mark = symbol.charAt(0);
        var paired = symbol.length === 2;
        var i, cx, cy;
        if (mark === '∨' || mark === '∧') {
            var rise = (mark === '∧' ? 1 : -1) * size * (paired ? 0.16 : 0.23);
            for (i = 0; i < symbol.length; i++) {
                cy = y + (paired ? (i - 0.5) * size * 0.42 : 0);
                ctx.moveTo(x - size * 0.39, cy + rise);
                ctx.lineTo(x, cy - rise);
                ctx.lineTo(x + size * 0.39, cy + rise);
            }
        } else if (mark === '×' || mark === '✓') {
            var half = size * (paired ? 0.22 : 0.32);
            for (i = 0; i < symbol.length; i++) {
                cx = x + (paired ? (i - 0.5) * size * 0.72 : 0);
                if (mark === '×') {
                    ctx.moveTo(cx - half, y - half);
                    ctx.lineTo(cx + half, y + half);
                    ctx.moveTo(cx - half, y + half);
                    ctx.lineTo(cx + half, y - half);
                } else {
                    ctx.moveTo(cx - half, y);
                    ctx.lineTo(cx - half * 0.28, y + half * 0.78);
                    ctx.lineTo(cx + half, y - half * 0.85);
                }
            }
        } else if (mark === '?') {
            ctx.arc(x, y - size * 0.19, size * 0.22, Math.PI, Math.PI * 2.27);
            ctx.lineTo(x, y + size * 0.10);
            ctx.lineTo(x, y + size * 0.14);
            ctx.moveTo(x, y + size * 0.40);
            ctx.lineTo(x, y + size * 0.42);
        } else {
            var r = size * 0.37;
            var d = r * Math.SQRT1_2;
            ctx.arc(x, y, r, 0, Math.PI * 2);
            ctx.moveTo(x - d, y + d);
            ctx.lineTo(x + d, y - d);
        }
    }

    function drawVectorGlyph(ctx, type, gx, gy, size, colorHex, outlineW, shadowOnly) {
        var innerW, outerW;
        ctx.beginPath();
        if (type === 'dot_full') {
            ctx.arc(gx, gy, size * 0.30, 0, Math.PI * 2);
            outerW = outlineW * 0.8;
        } else if (type === 'dot_empty') {
            ctx.arc(gx, gy, size * 0.25, 0, Math.PI * 2);
            outerW = Math.max(2.6, size * 0.26);
            innerW = Math.max(1.2, size * 0.10);
        } else {
            traceSymbol(ctx, type, gx, gy, size);
            innerW = Math.max(1.6, size * 0.14);
            outerW = innerW + outlineW * 0.8;
        }
        ctx.lineWidth = outerW;
        ctx.strokeStyle = '#000000';
        ctx.stroke();
        if (type === 'dot_full') {
            ctx.fillStyle = shadowOnly ? '#000000' : colorHex;
            ctx.fill();
        } else if (!shadowOnly) {
            ctx.lineWidth = innerW;
            ctx.strokeStyle = type === 'dot_empty' ? 'rgba(220, 228, 238, 0.70)' : colorHex;
            ctx.stroke();
        }
    }

    // Use fillText for both edges and ink: Gameface can omit strokeText and Canvas shadows.
    function drawHudLabel(ctx, text, x, y, color, radius, shadowOnly) {
        var diagonal = radius * Math.SQRT1_2;
        ctx.fillStyle = '#000000';
        ctx.fillText(text, x + radius, y);
        ctx.fillText(text, x, y + radius);
        ctx.fillText(text, x + diagonal, y + diagonal);
        if (shadowOnly) return;
        ctx.fillText(text, x - radius, y);
        ctx.fillText(text, x, y - radius);
        ctx.fillText(text, x - diagonal, y - diagonal);
        ctx.fillText(text, x - diagonal, y + diagonal);
        ctx.fillText(text, x + diagonal, y - diagonal);
        ctx.fillStyle = color;
        ctx.fillText(text, x, y);
    }

    function fontSpec(weight, sizePx, isZh) {
        if (isZh) {
            return weight + ' ' + sizePx + 'px "CaphTprZh", "WarheliosZHCN", "CaphTprSans", sans-serif';
        }
        return weight + ' ' + sizePx + 'px "CaphTprSans", "Warhelios", "CaphTprZh", sans-serif';
    }

    function measureHudWidth(ctx, text, size, isZh) {
        if (!text) return 0;
        ctx.save();
        ctx.font = fontSpec(700, size, isZh);
        var tokens = tokenizeHudText(text);
        var totalW = 0;
        for (var i = 0; i < tokens.length; i++) {
            totalW += tokenWidth(ctx, tokens[i], size);
        }
        ctx.restore();
        return totalW;
    }

    function drawBackplate(ctx, x, y, w, h, radius) {
        // Gameface supports arc(), but not Canvas roundRect().
        var q = Math.PI / 2;
        ctx.beginPath();
        ctx.arc(x + w - radius, y + radius, radius, -q, 0);
        ctx.arc(x + w - radius, y + h - radius, radius, 0, q);
        ctx.arc(x + radius, y + h - radius, radius, q, 2 * q);
        ctx.arc(x + radius, y + radius, radius, 2 * q, 3 * q);
        ctx.closePath();
        ctx.fillStyle = 'rgba(5, 9, 14, 0.68)';
        ctx.fill();
    }

    function drawHudText(ctx, text, cx, cy, fontSize, colorHex, alpha, shadow, backplate, isZh) {
        if (!text) return null;
        var size = clamp(Number(fontSize) || 24, 8, 48);
        var outlineW = Math.max(2.2, size * 0.21);
        ctx.save();
        ctx.font = fontSpec(700, size, isZh);
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.globalAlpha = clamp(alpha === undefined ? 0.95 : alpha, 0.05, 1.0);

        var tokens = tokenizeHudText(text);
        var totalW = 0;
        var widths = [];
        for (var i = 0; i < tokens.length; i++) {
            var tw = tokenWidth(ctx, tokens[i], size);
            widths.push(tw);
            totalW += tw;
        }
        var textW = Math.ceil(totalW);
        var textH = Math.ceil(size * (backplate ? 1.5 : 1.25));
        var startX = Math.round(cx - totalW * 0.5);
        var centerX = startX + totalW * 0.5;
        var inset = backplate ? Math.ceil(size * 0.36) : 0;
        if (backplate) {
            drawBackplate(ctx, startX - inset, cy - textH * 0.5, textW + 2 * inset, textH, size * 0.24);
        }

        // Paint the whole shadow behind the row, never over an adjacent glyph or the backplate.
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        var opacity = ctx.globalAlpha;
        var color = colorHex || '#FFFFFF';
        for (var pass = shadow ? 0 : 1; pass <= 1; pass++) {
            var shadowOnly = pass === 0;
            var offset = shadowOnly ? Math.max(1, Math.round(size * 0.075)) : 0;
            ctx.globalAlpha = shadowOnly ? opacity * 0.75 : opacity;
            var cursorX = startX + offset;
            for (var j = 0; j < tokens.length; j++) {
                var tok = tokens[j];
                var w = widths[j];
                if (tok.type === 'text') {
                    drawHudLabel(ctx, tok.val, cursorX, cy + offset, color, outlineW * 0.5, shadowOnly);
                } else {
                    drawVectorGlyph(ctx, tok.type, cursorX + w * 0.5, cy + offset, size, color, outlineW, shadowOnly);
                }
                cursorX += w;
            }
        }
        ctx.restore();

        var padX = Math.max(10, inset), padY = 6;
        return {
            left: Math.floor(centerX - textW * 0.5 - padX),
            top: Math.floor(cy - textH * 0.5 - padY),
            right: Math.ceil(centerX + textW * 0.5 + padX),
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
        var box = drawHudText(ctx, state.text, cx, cy, state.fontSize, state.color, state.alpha, state.shadow, state.backplate);
        if (onBounds && box) onBounds(box);
    }

    // Manual dashed vertical line (Coherent Gameface Canvas 2D does not support setLineDash)
    function drawDashedVLine(ctx, x, y0, y1, dashLen, gapLen) {
        var rx = Math.round(x) + 0.5;
        ctx.beginPath();
        for (var y = y0; y < y1; y += dashLen + gapLen) {
            ctx.moveTo(rx, y);
            ctx.lineTo(rx, Math.min(y1, y + dashLen));
        }
        ctx.stroke();
    }

    function tierLabelText(evLabel, cfg, isZh) {
        var names = (cfg.tierNames && cfg.tierNames.length === 5)
            ? cfg.tierNames
            : (isZh ? ['极低', '偏低', '五五开', '高概率', '稳穿'] : ['Very Low', 'Low', 'Coin Flip', 'High', 'Very High']);
        if (evLabel === 'zero') return cfg.zeroLabel || (isZh ? '0%/跳弹' : '0% / Ricochet');
        if (evLabel === 'tier5' || evLabel === 'green') return names[4];
        if (evLabel === 'tier4') return names[3];
        if (evLabel === 'tier3' || evLabel === 'yellow') return names[2];
        if (evLabel === 'tier2') return names[1];
        return names[0];
    }

    function shortLabel(text, maxLen) {
        if (!text) return '';
        var s = String(text);
        var p = s.indexOf('（');
        if (p > 0) s = s.slice(0, p);
        var p2 = s.indexOf('(');
        if (p2 > 0) s = s.slice(0, p2);
        s = s.replace(/\s+$/, '');
        return s.length > maxLen ? s.slice(0, maxLen - 1) + '…' : s;
    }

    function drawPreviewReticle(ctx, cx, cy, style, size, thick, outline, colorHex, alpha, cfg) {
        var sc = clamp(Number(size) || 0.8, 0.6, 2.0);
        var t = clamp(Math.round(Number(thick) || 2), 1, 4);
        var useOutline = (outline === undefined) ? true : !!outline;
        var op = 1.0;

        ctx.save();
        ctx.globalAlpha = clamp(alpha === undefined ? 1.0 : alpha, 0.1, 1.0);
        if (style === 'vector_cross') {
            var arm = Math.max(8, Math.min(28, Math.round(14 * sc)));
            var ht = t * 0.5;
            if (useOutline) {
                ctx.fillStyle = '#000000';
                ctx.fillRect(cx - ht - op, cy - arm - op, t + op * 2, arm * 2 + op * 2);
                ctx.fillRect(cx - arm - op, cy - ht - op, arm * 2 + op * 2, t + op * 2);
            }
            ctx.fillStyle = colorHex;
            ctx.fillRect(cx - ht, cy - arm, t, arm * 2);
            ctx.fillRect(cx - arm, cy - ht, arm * 2, t);
        } else if (style === 'vector_cross_gap') {
            var armG = Math.round(15 * sc);
            var gap = Math.round(4 * sc);
            var seg = Math.max(4, armG - gap);
            var htG = t * 0.5;
            var dotG = Math.max(1.2, t * 0.65);
            if (useOutline) {
                ctx.fillStyle = '#000000';
                ctx.fillRect(cx - htG - op, cy - armG - op, t + op * 2, seg + op * 2);
                ctx.fillRect(cx - htG - op, cy + gap - op, t + op * 2, seg + op * 2);
                ctx.fillRect(cx - armG - op, cy - htG - op, seg + op * 2, t + op * 2);
                ctx.fillRect(cx + gap - op, cy - htG - op, seg + op * 2, t + op * 2);
                ctx.beginPath();
                ctx.arc(cx, cy, dotG + op, 0, Math.PI * 2);
                ctx.fill();
            }
            ctx.fillStyle = colorHex;
            ctx.fillRect(cx - htG, cy - armG, t, seg);
            ctx.fillRect(cx - htG, cy + gap, t, seg);
            ctx.fillRect(cx - armG, cy - htG, seg, t);
            ctx.fillRect(cx + gap, cy - htG, seg, t);
            ctx.beginPath();
            ctx.arc(cx, cy, dotG, 0, Math.PI * 2);
            ctx.fill();
        } else if (style === 'vector_dot') {
            var dotR = Math.max(2.2, Math.min(11, (2.2 + t * 0.65) * sc));
            if (useOutline) {
                ctx.beginPath();
                ctx.arc(cx, cy, dotR + op, 0, Math.PI * 2);
                ctx.fillStyle = '#000000';
                ctx.fill();
            }
            ctx.beginPath();
            ctx.arc(cx, cy, dotR, 0, Math.PI * 2);
            ctx.fillStyle = colorHex;
            ctx.fill();
        } else if (style === 'vector_circle') {
            var ringR = Math.max(6, Math.min(20, Math.round(9 * sc)));
            var ringW = Math.max(1.5, t);
            var dotC = Math.max(1.5, t * 0.75);
            if (useOutline) {
                ctx.beginPath();
                ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
                ctx.strokeStyle = '#000000';
                ctx.lineWidth = ringW + op * 2;
                ctx.stroke();
                ctx.beginPath();
                ctx.arc(cx, cy, dotC + op, 0, Math.PI * 2);
                ctx.fillStyle = '#000000';
                ctx.fill();
            }
            ctx.beginPath();
            ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
            ctx.strokeStyle = colorHex;
            ctx.lineWidth = ringW;
            ctx.stroke();
            ctx.beginPath();
            ctx.arc(cx, cy, dotC, 0, Math.PI * 2);
            ctx.fillStyle = colorHex;
            ctx.fill();
        } else if (style === 'vector_chevron') {
            var chW = Math.max(7, Math.min(22, Math.round(11 * sc)));
            var chH = Math.max(6, Math.min(20, Math.round(10 * sc)));
            var chStroke = Math.max(1.8, t);
            ctx.lineCap = 'round';
            ctx.lineJoin = 'round';
            ctx.beginPath();
            ctx.moveTo(cx - chW, cy + chH);
            ctx.lineTo(cx, cy);
            ctx.lineTo(cx + chW, cy + chH);
            if (useOutline) {
                ctx.strokeStyle = '#000000';
                ctx.lineWidth = chStroke + op * 2;
                ctx.stroke();
            }
            ctx.strokeStyle = colorHex;
            ctx.lineWidth = chStroke;
            ctx.stroke();
        } else {
            // Vanilla compatibility preview: mirror the player's actual WoT gunTagType shape
            // (measured directly from crosshairControls.swf bitmaps: no fabricated dot on A-chevron)
            var vType = Number(cfg.vanillaGunTagType);
            if (isNaN(vType)) vType = 3;
            var group = Math.floor(clamp(vType, 0, 14) / 3);
            if (group === 1) {
                // type 3..5: X_noob_55 (thin 1px 28px cross with dark border)
                var vArm = 14;
                ctx.fillStyle = 'rgba(0,0,0,0.85)';
                ctx.fillRect(cx - 1.5, cy - vArm - 1, 3, vArm * 2 + 2);
                ctx.fillRect(cx - vArm - 1, cy - 1.5, vArm * 2 + 2, 3);
                ctx.fillStyle = colorHex;
                ctx.fillRect(cx - 0.5, cy - vArm, 1, vArm * 2);
                ctx.fillRect(cx - vArm, cy - 0.5, vArm * 2, 1);
            } else if (group === 2) {
                // type 6..8: Dot_colored_59 (10px filled circle dot)
                ctx.beginPath();
                ctx.arc(cx, cy, 5.5, 0, Math.PI * 2);
                ctx.fillStyle = 'rgba(0,0,0,0.85)';
                ctx.fill();
                ctx.beginPath();
                ctx.arc(cx, cy, 4.5, 0, Math.PI * 2);
                ctx.fillStyle = colorHex;
                ctx.fill();
            } else if (group === 3) {
                // type 9..11: O_colored_62 (16px hollow ring, no center dot)
                ctx.beginPath();
                ctx.arc(cx, cy, 8, 0, Math.PI * 2);
                ctx.strokeStyle = 'rgba(0,0,0,0.85)';
                ctx.lineWidth = 4.2;
                ctx.stroke();
                ctx.beginPath();
                ctx.arc(cx, cy, 8, 0, Math.PI * 2);
                ctx.strokeStyle = colorHex;
                ctx.lineWidth = 2.2;
                ctx.stroke();
            } else if (group === 0) {
                // type 0..2: A_noob_52 (compact sharp inverted-V, no center dot)
                ctx.lineCap = 'round';
                ctx.lineJoin = 'miter';
                ctx.beginPath();
                ctx.moveTo(cx - 6, cy + 7);
                ctx.lineTo(cx, cy - 5);
                ctx.lineTo(cx + 6, cy + 7);
                ctx.strokeStyle = 'rgba(0,0,0,0.85)';
                ctx.lineWidth = 3.2;
                ctx.stroke();
                ctx.strokeStyle = colorHex;
                ctx.lineWidth = 1.4;
                ctx.stroke();
            } else {
                // type 12..14: A_colored_65 (tall sharp inverted-V, no center dot)
                ctx.lineCap = 'round';
                ctx.lineJoin = 'miter';
                ctx.beginPath();
                ctx.moveTo(cx - 12, cy + 14);
                ctx.lineTo(cx, cy - 11);
                ctx.lineTo(cx + 12, cy + 14);
                ctx.strokeStyle = 'rgba(0,0,0,0.85)';
                ctx.lineWidth = 4.2;
                ctx.stroke();
                ctx.strokeStyle = colorHex;
                ctx.lineWidth = 2.0;
                ctx.stroke();
            }
        }
        ctx.restore();
    }

    // Aslain Mod Menu live 380x216 in-battle reticle + indicator + 3σ bell-curve preview
    function presentMenuPreview(canvas, cfg, phase) {
        var ctx = canvas.getContext('2d');
        if (!ctx) return;
        var W = canvas.width;
        var H = canvas.height;
        var isZh = (cfg.lang === 'zh_cn');
        ctx.clearRect(0, 0, W, H);

        // Outer sleek card background
        var bg = ctx.createLinearGradient(0, 0, 0, H);
        bg.addColorStop(0, '#141a22');
        bg.addColorStop(1, '#0b0f14');
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, W, H);
        ctx.strokeStyle = 'rgba(255,255,255,0.10)';
        ctx.lineWidth = 1;
        ctx.strokeRect(0.5, 0.5, W - 1, H - 1);

        // Current demo sample along cycle:
        //   0.00..0.82: sweeps 122%..78% armor (low -> coin flip -> high -> sure pen)
        //   0.82..0.91: forced ricochet / 0%
        //   0.91..1.00: off-target idle state (shows reticleIdleColor)
        var isIdle = phase > 0.91;
        var isRicochet = !isIdle && (phase > 0.82);
        var curRatio = (isRicochet || isIdle) ? 125.0 : (122.0 - (phase / 0.82) * 44.0);
        var curArmor = Math.round(340.0 * curRatio / 100.0);
        var curProb = (isRicochet || isIdle) ? 0.0 : penetrationProb(curRatio, 0.25);
        var curEv = evaluateSample(curProb, isRicochet, cfg);
        var idleRgb = (cfg.reticleIdleColor && cfg.reticleIdleColor.length === 3) ? cfg.reticleIdleColor : [245, 248, 255];
        var retStyle = cfg.reticleStyle || 'vanilla';
        var vanilla = retStyle === 'vanilla';
        var idleHex = vanilla ? '#FFFFFF' : rgbToHex(idleRgb);
        var curHex = isIdle ? idleHex : rgbToHex(curEv.rgb);
        var retAlpha = isIdle ? 1.0 : curEv.alphaMul;
        var pctInt = Math.round(curProb * 100);

        // =====================================================================
        // 1. Top-Left: Live In-Battle Reticle & Indicator Viewport (196 x 114)
        // =====================================================================
        var vpX = 10, vpY = 8, vpW = 196, vpH = 114;
        var vpGrad = ctx.createRadialGradient(vpX + vpW * 0.5, vpY + 44, 0, vpX + vpW * 0.5, vpY + 44, 94);
        if (vpGrad) {
            vpGrad.addColorStop(0, '#1c2530');
            vpGrad.addColorStop(1, '#090d12');
            ctx.fillStyle = vpGrad;
        } else {
            ctx.fillStyle = '#111720';
        }
        ctx.fillRect(vpX, vpY, vpW, vpH);
        ctx.strokeStyle = 'rgba(255,255,255,0.12)';
        ctx.lineWidth = 1;
        ctx.strokeRect(vpX + 0.5, vpY + 0.5, vpW - 1, vpH - 1);

        var retCx = vpX + Math.round(vpW * 0.5);
        var retCy = vpY + 42;

        // Subtle sniper scope reference hairlines
        ctx.strokeStyle = 'rgba(200, 220, 240, 0.09)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(vpX + 12, retCy + 0.5);
        ctx.lineTo(vpX + vpW - 12, retCy + 0.5);
        ctx.moveTo(retCx + 0.5, vpY + 7);
        ctx.lineTo(retCx + 0.5, vpY + 77);
        ctx.stroke();

        // Tactical dispersion aiming circle
        ctx.beginPath();
        ctx.arc(retCx, retCy, 31, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(132, 214, 118, 0.52)';
        ctx.lineWidth = 1.2;
        ctx.stroke();

        // Live 1:1 scale reticle at center of aiming circle
        drawPreviewReticle(
            ctx, retCx, retCy,
            retStyle, cfg.reticleSize, cfg.reticleThickness, cfg.reticleOutline,
            curHex, retAlpha, cfg
        );

        // Live indicator (5-dots / percent / symbols) directly beneath aiming circle
        // Scales proportionally across the full 12..32 fontSize range, only fitting if wider than viewport.
        var indCy = vpY + 95;
        var hudTxt = formatIndicatorText(pctInt, curArmor, isRicochet, curEv.label, cfg);
        var rawFont = clamp(Number(cfg.fontSize) || 24, 10, 36);
        var desiredFont = clamp(rawFont * 0.72, 8.5, 24);
        var measuredW = measureHudWidth(ctx, hudTxt, desiredFont, isZh);
        var maxTextW = vpW - 10 - (cfg.backplate ? 2 * Math.ceil(desiredFont * 0.36) : 0);
        var vpFont = (measuredW > maxTextW && measuredW > 0)
            ? Math.max(8.5, desiredFont * (maxTextW / measuredW))
            : desiredFont;

        if (isIdle) {
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.font = fontSpec(600, 10, isZh);
            ctx.fillStyle = 'rgba(180, 196, 216, 0.65)';
            ctx.fillText(isZh ? '未瞄准敌车（空闲态）' : 'Off Target (Idle)', retCx, indCy);
        } else if (cfg.showText !== false) {
            drawHudText(ctx, hudTxt, retCx, indCy, vpFont, curHex, cfg.textAlpha, cfg.textShadow, cfg.backplate, isZh);
        } else {
            // Show subtle ghost preview of indicator style even when HUD toggle is OFF
            drawHudText(ctx, hudTxt, retCx, indCy - 4, Math.min(vpFont, 12.5), curHex, 0.28, false, false, isZh);
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.font = fontSpec(600, 9, isZh);
            ctx.fillStyle = 'rgba(165, 180, 200, 0.62)';
            ctx.fillText(isZh ? '指示器未开启' : 'Indicator Off', retCx, vpY + vpH - 7);
        }

        // =====================================================================
        // 2. Top-Right: Live Telemetry & Reticle Spec Readout
        // =====================================================================
        var infoX = vpX + vpW + 10;
        var infoW = W - infoX - 10;

        // Big probability / state headline + tier badge
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        var bigTxt = isIdle ? (isZh ? '空闲' : 'IDLE') : (isRicochet ? '0%' : (pctInt + '%'));
        ctx.font = fontSpec(700, 19, isZh);
        ctx.fillStyle = curHex;
        ctx.fillText(bigTxt, infoX, vpY + 15);
        var bigW = Math.ceil(ctx.measureText(bigTxt).width);

        var badgeTxt = isIdle ? (isZh ? '未指敌车' : 'Off Target') : tierLabelText(curEv.label, cfg, isZh);
        ctx.font = fontSpec(600, 10, isZh);
        var badgeW = Math.min(infoW - bigW - 6, Math.ceil(ctx.measureText(badgeTxt).width) + 12);
        var badgeX = infoX + bigW + 6;
        ctx.fillStyle = isIdle ? 'rgba(255,255,255,0.08)' : rgbCss(curEv.rgb, 0.18);
        ctx.fillRect(badgeX, vpY + 6, badgeW, 17);
        ctx.strokeStyle = isIdle ? 'rgba(255,255,255,0.22)' : rgbCss(curEv.rgb, 0.55);
        ctx.lineWidth = 1;
        ctx.strokeRect(badgeX + 0.5, vpY + 6.5, badgeW - 1, 16);
        ctx.fillStyle = curHex;
        ctx.textAlign = 'center';
        ctx.fillText(badgeTxt, badgeX + badgeW * 0.5, vpY + 15);

        // Armor vs Penetration line
        ctx.textAlign = 'left';
        ctx.font = fontSpec(600, 11, isZh);
        ctx.fillStyle = 'rgba(222, 232, 244, 0.90)';
        var armorLine = isIdle
            ? (vanilla ? (isZh ? '空闲态跟随原版准星' : 'Idle follows game reticle')
                       : (isZh ? '空闲态显示自定义空闲色' : 'Idle state uses idle color'))
            : (isRicochet
                ? (isZh ? '340 穿 · 强制跳弹 / 0%' : '340 pen · Ricochet / 0%')
                : (isZh ? ('340 穿 vs ' + curArmor + ' 等效') : ('340 pen vs ' + curArmor + 'mm')));
        ctx.fillText(armorLine, infoX, vpY + 37);

        // Subtle divider
        ctx.fillStyle = 'rgba(255,255,255,0.08)';
        ctx.fillRect(infoX, vpY + 48, infoW, 1);

        // Reticle style + specs
        ctx.font = fontSpec(600, 11, isZh);
        ctx.fillStyle = 'rgba(232, 240, 250, 0.92)';
        var styleName = shortLabel(cfg.reticleStyleLabel || retStyle, isZh ? 12 : 21);
        ctx.fillText(styleName, infoX, vpY + 61);

        ctx.font = fontSpec(400, 10, isZh);
        ctx.fillStyle = 'rgba(176, 192, 212, 0.84)';
        var specLine;
        if (retStyle === 'vanilla') {
            specLine = isZh ? '原版样式 · 多底帧防偏色' : 'Vanilla Shape · Multi-Frame';
        } else {
            var szTxt = (Number(cfg.reticleSize) || 0.8).toFixed(1) + 'x';
            var thTxt = Math.round(Number(cfg.reticleThickness) || 2) + 'px';
            var olTxt = (cfg.reticleOutline === false) ? (isZh ? '无描边' : 'No Outline') : (isZh ? '黑描边' : 'Outline');
            specLine = szTxt + ' · ' + thTxt + ' · ' + olTxt;
        }
        ctx.fillText(specLine, infoX, vpY + 77);

        // Mode label
        ctx.fillStyle = 'rgba(158, 174, 196, 0.80)';
        ctx.fillText(shortLabel(cfg.modeLabel || cfg.mode, isZh ? 12 : 21), infoX, vpY + 93);

        // Idle swatch + indicator size readout at bottom of info panel
        if (!vanilla) {
            ctx.fillStyle = idleHex;
            ctx.fillRect(infoX, vpY + 104, 9, 9);
            ctx.strokeStyle = 'rgba(0,0,0,0.85)';
            ctx.lineWidth = 1;
            ctx.strokeRect(infoX + 0.5, vpY + 104.5, 8, 8);
        }
        ctx.fillStyle = 'rgba(165, 180, 198, 0.82)';
        ctx.font = fontSpec(400, 10, isZh);
        var indStateTxt = cfg.showText !== false
            ? (isZh ? ('空闲 · 字号 ' + rawFont + 'px') : ('Idle · HUD ' + rawFont + 'px'))
            : (isZh ? '空闲 · 指示器已关' : 'Idle · HUD Off');
        ctx.fillText(indStateTxt, infoX + 14, vpY + 109);

        // =====================================================================
        // 3. Bottom: Compact 3σ Normal Distribution Bell Curve
        // =====================================================================
        var left = 16, right = W - 16, top = 132, bottom = H - 28;
        var plotW = right - left;
        var plotH = bottom - top;
        var sigma = 8.25; // +/-25% -> 75%..125%

        for (var px = 0; px < plotW; px++) {
            var ratio = 125.0 - (px / Math.max(1, plotW - 1)) * 50.0;
            var z = (ratio - 100.0) / sigma;
            var density = Math.exp(-0.5 * z * z);
            var prob = penetrationProb(ratio, 0.25);
            var ev = evaluateSample(prob, false, cfg);
            var colH = Math.max(1, Math.round(density * plotH));
            ctx.fillStyle = rgbCss(ev.rgb, 0.74 * ev.alphaMul);
            ctx.fillRect(left + px, bottom - colH, 1.5, colH);
        }

        // Crisp white bell curve outline
        ctx.beginPath();
        for (var i = 0; i <= plotW; i += 2) {
            var r2 = 125.0 - (i / plotW) * 50.0;
            var z2 = (r2 - 100.0) / sigma;
            var y2 = bottom - Math.exp(-0.5 * z2 * z2) * plotH;
            if (i === 0) ctx.moveTo(left + i, y2);
            else ctx.lineTo(left + i, y2);
        }
        ctx.strokeStyle = 'rgba(240, 246, 255, 0.85)';
        ctx.lineWidth = 1.4;
        ctx.stroke();

        // Axis baseline
        ctx.strokeStyle = 'rgba(255,255,255,0.22)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(left, bottom + 0.5);
        ctx.lineTo(right, bottom + 0.5);
        ctx.stroke();

        // Vanilla 6.5% / 50% / 93.5% dashed reference lines
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.32)';
        var xMinProb = left + ((125.0 - 112.5) / 50.0) * plotW;
        var xMean = left + 0.5 * plotW;
        var xMaxProb = left + ((125.0 - 87.5) / 50.0) * plotW;
        drawDashedVLine(ctx, xMinProb, top + 2, bottom, 3, 3);
        drawDashedVLine(ctx, xMean, top + 2, bottom, 3, 3);
        drawDashedVLine(ctx, xMaxProb, top + 2, bottom, 3, 3);

        // Sweep cursor on curve
        if (!isRicochet && !isIdle) {
            var cx = left + ((125.0 - curRatio) / 50.0) * plotW;
            var cz = (curRatio - 100.0) / sigma;
            var cy = bottom - Math.exp(-0.5 * cz * cz) * plotH;
            ctx.strokeStyle = '#FFFFFF';
            ctx.lineWidth = 1.4;
            ctx.beginPath();
            ctx.moveTo(cx, top);
            ctx.lineTo(cx, bottom);
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(cx, cy, 4.0, 0, Math.PI * 2);
            ctx.fillStyle = curHex;
            ctx.fill();
            ctx.strokeStyle = '#000000';
            ctx.lineWidth = 1.4;
            ctx.stroke();
        }

        // Axis ticks
        ctx.fillStyle = 'rgba(195, 208, 224, 0.78)';
        ctx.font = fontSpec(600, 9, false);
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillText('0%', left + 10, bottom + 3);
        ctx.fillText('6.5%', xMinProb, bottom + 3);
        ctx.fillText('50%', xMean, bottom + 3);
        ctx.fillText('93.5%', xMaxProb, bottom + 3);
        ctx.fillText('100%', right - 12, bottom + 3);

        // Bottom caption
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.font = fontSpec(400, 9, isZh);
        ctx.fillStyle = 'rgba(165, 180, 198, 0.78)';
        var foot = isZh
            ? '虚线区间 6.5%~93.5%（等效 112.5%~87.5%）原版全亮黄'
            : 'Dashed 6.5%-93.5% (112.5%-87.5% armor) is all yellow in vanilla';
        ctx.fillText(foot, W * 0.5, H - 2);
    }

    root.CaphTprHud = {
        presentHud: presentHud,
        presentMenuPreview: presentMenuPreview,
        evaluateSample: evaluateSample,
        penetrationProb: penetrationProb
    };
}(window));
