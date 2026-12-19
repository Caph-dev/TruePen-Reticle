// SPDX-License-Identifier: GPL-3.0-only
// OpenWG Gameface script injected into Aslain Mod Menu for the live bell-curve & reticle preview.
(function () {
    'use strict';
    var id, model, timer, observer, subscription, state, hud, note, host, fontStyle;
    var selector = '.mm-opts[data-mod="caphhh.truePenReticle"] .mm-image-frame';
    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var fontCss = [
        "@font-face{font-family:'CaphTprSans';font-style:normal;font-weight:400;src:url('coui://gui/gameface/fonts/Warhelios-Regular.ttf') format('truetype')}",
        "@font-face{font-family:'CaphTprSans';font-style:normal;font-weight:600;src:url('coui://gui/gameface/fonts/Warhelios-Bold.ttf') format('truetype')}",
        "@font-face{font-family:'CaphTprSans';font-style:normal;font-weight:700;src:url('coui://gui/gameface/fonts/Warhelios-Bold.ttf') format('truetype')}",
        "@font-face{font-family:'CaphTprZh';font-style:normal;font-weight:400;src:url('coui://gui/gameface/fonts/WarheliosZHCN-Medium.ttf') format('truetype')}",
        "@font-face{font-family:'CaphTprZh';font-style:normal;font-weight:600;src:url('coui://gui/gameface/fonts/WarheliosZHCN-Bold.ttf') format('truetype')}",
        "@font-face{font-family:'CaphTprZh';font-style:normal;font-weight:700;src:url('coui://gui/gameface/fonts/WarheliosZHCN-Bold.ttf') format('truetype')}"
    ].join('');

    function ensureFonts() {
        var existing = document.getElementById('caphhh-ppr-fonts');
        if (existing) {
            fontStyle = existing;
            return;
        }
        var head = document.head || document.getElementsByTagName('head')[0] || document.documentElement;
        if (!head) return;
        fontStyle = document.createElement('style');
        fontStyle.id = 'caphhh-ppr-fonts';
        fontStyle.textContent = fontCss;
        head.appendChild(fontStyle);
    }

    function paint() {
        if (!hud || !state) return;
        var demo = !!state.demo && !reduced;
        // 6.4s cycle: 0..0.82 sweeps 122%..78% armor (low->high prob); 0.82..0.91 ricochet 0%; 0.91..1.00 off-target idle
        var phase = demo ? ((Date.now() % 6400) / 6400) : 0.66;
        window.CaphTprHud.presentMenuPreview(hud, state, phase);
        if (demo) timer = window.setTimeout(paint, 50);
    }

    function surface(tag) {
        var node = document.createElement(tag);
        node.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;';
        if (tag === 'canvas') {
            node.width = 380;
            node.height = 216;
        }
        host.appendChild(node);
        return node;
    }

    function escapeRegExp(s) {
        return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }

    function updateLabelTextNodes(node, patterns) {
        for (var i = 0; i < node.childNodes.length; i++) {
            var child = node.childNodes[i];
            if (child.nodeType === 3) {
                var txt = child.nodeValue;
                var updated = txt;
                for (var p = 0; p < patterns.length; p++) {
                    updated = updated.replace(patterns[p].re, patterns[p].rep);
                }
                if (updated !== txt) child.nodeValue = updated;
            } else if (child.nodeType === 1) {
                updateLabelTextNodes(child, patterns);
            }
        }
    }

    function syncTierLabels(cur) {
        if (!cur || !cur.tierNames || cur.tierNames.length !== 5) return;
        var root = document.querySelector('.mm-opts[data-mod="caphhh.truePenReticle"]');
        if (!root) return;
        var th = Number(cur.tierHigh);
        var tg = Number(cur.tierGood);
        var tm = Number(cur.tierMid);
        var tl = Number(cur.tierLow);
        if (isNaN(th) || isNaN(tg) || isNaN(tm) || isNaN(tl)) return;
        var ranges = [
            '0%\u2013' + Math.max(0, tl - 1) + '%',
            tl + '%\u2013' + Math.max(tl, tm - 1) + '%',
            tm + '%\u2013' + Math.max(tm, tg - 1) + '%',
            tg + '%\u2013' + Math.max(tg, th - 1) + '%',
            th + '%\u2013100%'
        ];
        var patterns = [];
        for (var t = 0; t < 5; t++) {
            var esc = escapeRegExp(cur.tierNames[t]);
            patterns.push({
                re: new RegExp('(' + esc + '\\s+>=\\s*\\()\\d+%[\u2013-]\\d+%(\\))', 'g'),
                rep: '$1' + ranges[t] + '$2'
            });
            patterns.push({
                re: new RegExp('(' + esc + '\\s+)\\d+%[\u2013-]\\d+%', 'g'),
                rep: '$1' + ranges[t]
            });
        }
        var labels = root.querySelectorAll('.mm-comp-label');
        for (var j = 0; j < labels.length; j++) {
            updateLabelTextNodes(labels[j], patterns);
        }
    }

    function refresh() {
        window.clearTimeout(timer);
        if (!host || !model || !model.tprDraft) return;
        state = JSON.parse(model.tprDraft);
        syncTierLabels(state);
        if (note) {
            note.textContent = state.status || '';
            note.style.display = state.status ? 'block' : 'none';
        }
        paint();
    }

    function mount() {
        var target = document.querySelector(selector);
        if (target === host) {
            if (state) syncTierLabels(state);
            return;
        }
        window.clearTimeout(timer);
        host = target;
        state = hud = note = null;
        if (!host) return;
        ensureFonts();
        hud = surface('canvas');
        note = surface('div');
        note.style.cssText = 'position:absolute;right:8rem;bottom:18rem;padding:2rem 6rem;border-radius:3rem;font-size:11rem;color:#EBF8FF;background-color:rgba(0,0,0,0.72);pointer-events:none;display:none;';
        refresh();
    }

    function onData(data, indexes, ids) {
        if (ids.indexOf(subscription) !== -1) refresh();
    }

    function connect() {
        if (!window.CaphTprHud) {
            timer = window.setTimeout(connect, 50);
            return;
        }
        var ids = window.subViews.ids();
        for (var i = 0; i < ids.length; i++) {
            var candidate = window.subViews.get(ids[i]).model;
            if (candidate && candidate.ModInjectModel && candidate.ModInjectModel.name === 'CaphTprPreview') {
                id = ids[i];
                model = candidate;
                break;
            }
        }
        if (!model) return;
        subscription = viewEnv.addDataChangedCallback('model', id, true);
        engine.on('viewEnv.onDataChanged', onData);
        var optsRoot = document.getElementById('mm-opts');
        if (optsRoot) {
            observer = new MutationObserver(mount);
            observer.observe(optsRoot, {childList: true, subtree: true});
        }
        mount();
    }

    window.addEventListener('unload', function () {
        window.clearTimeout(timer);
        if (observer) observer.disconnect();
        if (fontStyle && fontStyle.parentNode) fontStyle.parentNode.removeChild(fontStyle);
        if (model) {
            engine.off('viewEnv.onDataChanged', onData);
            viewEnv.removeDataChangedCallback(subscription, id);
        }
    });
    connect();
}());
