// SPDX-License-Identifier: GPL-3.0-only
// In-battle Gameface fullscreen HUD view controller.
(function () {
    'use strict';
    var canvas = document.getElementById('hud');
    var layout, state, sample, bounds, pending = false, stopped = false;
    var width = 0, height = 0;

    function report(box) {
        if (stopped || !box || !sample) return;
        if (!bounds || box.left !== bounds.left || box.top !== bounds.top ||
                box.right !== bounds.right || box.bottom !== bounds.bottom) {
            window.model.onFrame({left: box.left, top: box.top, right: box.right, bottom: box.bottom});
            bounds = box;
        }
    }

    function paint() {
        pending = false;
        var model = window.model;
        if (stopped || !model || !model.layout || !model.sample) return;
        try {
            if (layout !== model.layout) {
                layout = model.layout;
                state = JSON.parse(layout);
                var scale = state.scale > 0 ? state.scale : 1;
                var exactW = state.width / scale;
                var exactH = state.height / scale;
                var w = Math.ceil(exactW);
                var h = Math.ceil(exactH);
                if (canvas.width !== state.width) canvas.width = state.width;
                if (canvas.height !== state.height) canvas.height = state.height;
                canvas.style.width = exactW + 'rem';
                canvas.style.height = exactH + 'rem';
                if (width !== w || height !== h) {
                    width = w;
                    height = h;
                    viewEnv.resizeViewRem(w, h);
                    viewEnv.setHitAreaPaddingsRem(0, 0, h, w, 15);
                }
                sample = null;
            }
            if (sample === model.sample) return;
            sample = model.sample;
            var values = JSON.parse(sample);
            if (!values || !values.text) {
                window.CaphTprHud.presentHud(canvas, null);
                bounds = null;
                return;
            }
            state.text = values.text;
            state.color = values.color;
            state.alphaMul = values.alphaMul === undefined ? 1.0 : values.alphaMul;
            window.CaphTprHud.presentHud(canvas, state, report);
        } catch (error) {
            stopped = true;
            canvas.style.display = 'none';
            model.onFrame({failed: true});
        }
    }

    function schedule() {
        if (pending || stopped) return;
        pending = true;
        window.requestAnimationFrame(paint);
    }

    engine.whenReady.then(function () {
        var subscription = viewEnv.addDataChangedCallback('model', 0, true);
        engine.on('viewEnv.onDataChanged', function (data, indexes, ids) {
            if (ids.indexOf(subscription) >= 0) schedule();
        });
        engine.synchronizeModels();
        schedule();
    });
    window.addEventListener('unload', function () { stopped = true; });
}());
