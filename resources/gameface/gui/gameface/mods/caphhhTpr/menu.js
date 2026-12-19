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
        "@font-face{font-family:'CaphTprSans';font-style:normal;font-weight:700;src:url('coui://gui/gameface/fonts/Warhelios-Bold.ttf') format('truetype')}"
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
        // 5.6s cycle: 0..0.86 sweeps 78%..122% effective armor; 0.86..1.00 shows ricochet 0%
        var phase = demo ? ((Date.now() % 5600) / 5600) : 0.23;
        window.CaphTprHud.presentMenuPreview(hud, state, phase);
        if (demo) timer = window.setTimeout(paint, 50);
    }

    function surface(tag) {
        var node = document.createElement(tag);
        node.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;';
        if (tag === 'canvas') {
            node.width = 380;
            node.height = 180;
        }
        host.appendChild(node);
        return node;
    }

    function refresh() {
        window.clearTimeout(timer);
        if (!host || !model || !model.tprDraft) return;
        state = JSON.parse(model.tprDraft);
        if (note) {
            note.textContent = state.status || '';
            note.style.display = state.status ? 'block' : 'none';
        }
        paint();
    }

    function mount() {
        var target = document.querySelector(selector);
        if (target === host) return;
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
