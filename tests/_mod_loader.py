"""Load a fresh mod with isolated game modules and a disposable config directory."""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from types import ModuleType

MOD_PATH = Path(__file__).resolve().parents[1] / 'python/gui/mods/mod_caphhh_truepen_reticle.py'


def fake_module(name, **attributes):
    module = ModuleType(name)
    vars(module).update(attributes)
    return module


def load_mod_module(testcase, name='mod_tpr_under_test', *, client_lang=None, aslain_api=None, legacy_api=None):
    tmp = tempfile.TemporaryDirectory(prefix='tpr_test_')
    testcase.addCleanup(tmp.cleanup)
    testcase.addCleanup(os.chdir, os.getcwd())
    os.chdir(tmp.name)

    def inject(module):
        key = module.__name__
        if key in sys.modules:
            testcase.addCleanup(sys.modules.__setitem__, key, sys.modules[key])
        else:
            testcase.addCleanup(sys.modules.pop, key, None)
        sys.modules[key] = module

    if client_lang is not None:
        inject(fake_module('helpers', getLanguageCode=lambda: client_lang, getClientLanguage=lambda: client_lang))
        inject(fake_module('gui', __path__=[]))
        for key, api in (('gui.aslainMenu', aslain_api), ('gui.modsSettingsApi', legacy_api)):
            if api is not None:
                inject(fake_module(key, g_modsSettingsApi=api, templates=object()))

    spec = importlib.util.spec_from_file_location(name, MOD_PATH)
    if spec is None or spec.loader is None:
        raise ImportError('Cannot load mod from %s' % MOD_PATH)
    module = importlib.util.module_from_spec(spec)
    inject(module)
    spec.loader.exec_module(module)
    testcase.addCleanup(module.fini)
    return module
