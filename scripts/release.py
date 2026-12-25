# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-only
"""
Unified release engineering CLI for TruePen Reticle.

No hardcoded version numbers, repository names, or per-version wrapper scripts.

Commands:
    python scripts/release.py --check         # Validate version, configs, assets, i18n & unit tests
    python scripts/release.py --sync-config   # Regenerate default config.json from DEFAULT_SETTINGS
    python scripts/release.py --bump 0.2.0    # Update build.json and MOD_VERSION atomically
    python scripts/release.py --build         # Run --check, build .wotmod + .zip, verify contents & write SHA256SUMS.txt
    python scripts/release.py --publish       # Create/update GitHub Release v<version> using gh CLI & git remote origin
"""
import argparse
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BUILD_JSON = os.path.join(ROOT_DIR, 'build.json')
MOD_PY = os.path.join(ROOT_DIR, 'python', 'gui', 'mods', 'mod_caphhh_truepen_reticle.py')
CONFIG_PATHS = (
    os.path.join(ROOT_DIR, 'mods', 'configs', 'TruePenReticle', 'config.json'),
)
GAMEFACE_DIR = os.path.join(ROOT_DIR, 'resources', 'gameface', 'gui', 'gameface', 'mods', 'caphhhTpr')
REQUIRED_GAMEFACE_FILES = (
    'ProbHud.html',
    'draw.js',
    'menu.js',
    'view.js',
    'preview.png',
    'guide_palettes_zh.png',
    'guide_palettes_en.png',
    'guide_thresholds_zh.png',
    'guide_thresholds_en.png',
    'guide_modes_zh.png',
    'guide_modes_en.png',
)
CHANGELOG_MD = os.path.join(ROOT_DIR, 'CHANGELOG.md')
RELEASE_DIR = os.path.join(ROOT_DIR, 'release')
SEMVER_RE = re.compile(r'^\d+\.\d+\.\d+$')
MOD_VERSION_RE = re.compile(r"^(MOD_VERSION\s*=\s*)'([^']+)'", re.MULTILINE)


def read_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=4, sort_keys=True)
        f.write('\n')


def load_mod_module():
    tmpdir = tempfile.mkdtemp(prefix='tpr_rel_')
    orig_cwd = os.getcwd()
    os.chdir(tmpdir)
    try:
        spec = importlib.util.spec_from_file_location('mod_tpr_release_check', MOD_PY)
        if spec is None or spec.loader is None:
            raise ImportError('Cannot load mod from %s' % MOD_PY)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        os.chdir(orig_cwd)


def get_build_version():
    cfg = read_json(BUILD_JSON)
    return cfg['info']['version']


def get_source_version():
    with open(MOD_PY, 'r', encoding='utf-8') as f:
        text = f.read()
    m = MOD_VERSION_RE.search(text)
    if not m:
        raise RuntimeError('MOD_VERSION not found in %s' % MOD_PY)
    return m.group(2)


def versioned_names(cfg):
    info = cfg['info']
    ver = info['version']
    pkg = info['package_name']
    if not pkg.lower().endswith('.wotmod'):
        pkg += '.wotmod'
    pkg_stem = pkg[:-len('.wotmod')]
    arch = info.get('archive_name', pkg_stem + '.zip')
    if arch.lower().endswith('.zip'):
        arch_stem = arch[:-len('.zip')]
    else:
        arch_stem = arch
    return '%s-%s.wotmod' % (pkg_stem, ver), '%s-%s.zip' % (arch_stem, ver)


def sync_configs():
    mod = load_mod_module()
    defaults = mod.DEFAULT_SETTINGS
    for path in CONFIG_PATHS:
        write_json(path, defaults)
        print('Synced config: %s' % os.path.relpath(path, ROOT_DIR))


def bump_version(new_ver):
    if not SEMVER_RE.match(new_ver):
        raise ValueError('Version must match MAJOR.MINOR.PATCH (got %r)' % (new_ver,))
    cfg = read_json(BUILD_JSON)
    old_ver = cfg['info']['version']
    cfg['info']['version'] = new_ver
    write_json(BUILD_JSON, cfg)

    with open(MOD_PY, 'r', encoding='utf-8') as f:
        text = f.read()
    updated, count = MOD_VERSION_RE.subn(lambda m: "%s'%s'" % (m.group(1), new_ver), text, count=1)
    if count != 1:
        raise RuntimeError('Failed to update MOD_VERSION in %s' % MOD_PY)
    with open(MOD_PY, 'w', encoding='utf-8', newline='\n') as f:
        f.write(updated)
    print('Bumped version: %s -> %s (build.json & MOD_VERSION)' % (old_ver, new_ver))


def run_checks(skip_tests=False):
    errors = []
    build_ver = get_build_version()
    src_ver = get_source_version()
    if build_ver != src_ver:
        errors.append('Version mismatch: build.json=%s vs MOD_VERSION=%s' % (build_ver, src_ver))
    elif not SEMVER_RE.match(build_ver):
        errors.append('Invalid semver version: %s' % build_ver)

    mod = load_mod_module()
    defaults = mod.DEFAULT_SETTINGS
    for path in CONFIG_PATHS:
        rel = os.path.relpath(path, ROOT_DIR)
        if not os.path.isfile(path):
            errors.append('Missing config file: %s' % rel)
            continue
        data = read_json(path)
        if data != defaults:
            missing = sorted(set(defaults.keys()) - set(data.keys()))
            extra = sorted(set(data.keys()) - set(defaults.keys()))
            diff = sorted(k for k in set(defaults.keys()) & set(data.keys()) if data[k] != defaults[k])
            errors.append('Config drift in %s (missing=%s extra=%s diff=%s)' % (rel, missing, extra, diff))

    for fname in REQUIRED_GAMEFACE_FILES:
        fpath = os.path.join(GAMEFACE_DIR, fname)
        if not os.path.isfile(fpath) or os.path.getsize(fpath) == 0:
            errors.append('Missing/empty Gameface asset: %s' % os.path.relpath(fpath, ROOT_DIR))

    en_keys = set(mod._LOCALIZATION.get('en', {}).keys())
    zh_keys = set(mod._LOCALIZATION.get('zh_cn', {}).keys())
    if en_keys != zh_keys:
        errors.append('Localization key mismatch: en-only=%s zh-only=%s' % (sorted(en_keys - zh_keys), sorted(zh_keys - en_keys)))

    if errors:
        for err in errors:
            sys.stderr.write('[ERROR] %s\n' % err)
        return False

    print('[OK] Version parity: %s' % build_ver)
    print('[OK] Default config synced with DEFAULT_SETTINGS (%d keys)' % len(defaults))
    print('[OK] Gameface assets present (%d files)' % len(REQUIRED_GAMEFACE_FILES))
    print('[OK] Localization parity EN/ZH-CN (%d keys)' % len(en_keys))

    if not skip_tests:
        res = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=ROOT_DIR)
        if res.returncode != 0:
            return False
    return True


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_wotmod(wotmod_path, expected_version):
    with zipfile.ZipFile(wotmod_path, 'r') as z:
        names = set(z.namelist())
        if 'meta.xml' not in names:
            raise RuntimeError('meta.xml missing from %s' % wotmod_path)
        meta_root = ET.fromstring(z.read('meta.xml'))
        meta_ver = (meta_root.findtext('version') or '').strip()
        if meta_ver != expected_version:
            raise RuntimeError('meta.xml version mismatch: got %s expected %s' % (meta_ver, expected_version))
        for fname in REQUIRED_GAMEFACE_FILES:
            entry = 'res/gui/gameface/mods/caphhhTpr/' + fname
            if entry not in names:
                raise RuntimeError('Missing packaged asset in wotmod: %s' % entry)
    print('[OK] Verified %s (meta.xml v%s + all %d Gameface assets)' % (
        os.path.basename(wotmod_path), expected_version, len(REQUIRED_GAMEFACE_FILES),
    ))


def verify_release_zip(zip_path, expected_wotmod_name, flat_archive=True, dep_patterns=(), dep_checksums=None):
    with zipfile.ZipFile(zip_path, 'r') as z:
        names = z.namelist()
        config_entries = [n for n in names if 'configs/' in n]
        if config_entries:
            raise RuntimeError('Release zip must not contain configs/: %s' % config_entries)
        if flat_archive:
            nested = [n for n in names if '/' in n or '\\' in n]
            if nested:
                raise RuntimeError('Flat release zip must not contain folders: %s' % nested)
            basenames = list(names)
        else:
            basenames = [os.path.basename(n) for n in names if not n.endswith('/')]

        expected_set = set()
        if basenames.count(expected_wotmod_name) != 1:
            raise RuntimeError('Expected exactly one %s in %s, got %s' % (
                expected_wotmod_name, zip_path, basenames,
            ))
        expected_set.add(expected_wotmod_name)

        bundled = []
        for pattern in dep_patterns:
            matched = [n for n in basenames if fnmatch.fnmatch(n, pattern)]
            if len(matched) != 1:
                raise RuntimeError('Expected exactly one %r in %s, got %s' % (
                    pattern, zip_path, matched,
                ))
            dep_name = matched[0]
            if dep_checksums is not None:
                expected = dep_checksums.get(dep_name)
                if not expected:
                    raise RuntimeError('Bundled dependency %s has no pinned SHA-256 in build.json' % dep_name)
                actual = hashlib.sha256(z.read(dep_name)).hexdigest()
                if actual.lower() != expected.lower():
                    raise RuntimeError('Bundled dependency %s checksum mismatch in %s: got %s expected %s' % (
                        dep_name, zip_path, actual, expected,
                    ))
            expected_set.add(dep_name)
            bundled.append(dep_name)

        extra = sorted(set(basenames) - expected_set)
        if extra:
            raise RuntimeError('Unexpected extra entries in release zip %s: %s' % (zip_path, extra))

    print('[OK] Verified %s (flat=%s, entries=%s)' % (
        os.path.basename(zip_path), flat_archive, [expected_wotmod_name] + bundled,
    ))


def build_release(use_source=False, regen_guides=False):
    if regen_guides:
        subprocess.check_call([sys.executable, os.path.join(ROOT_DIR, 'tools', 'generate_menu_guides.py')], cwd=ROOT_DIR)
    if not run_checks():
        return 1

    cfg = read_json(BUILD_JSON)
    cmd = [sys.executable, os.path.join(ROOT_DIR, 'build.py'), '--distribute']
    if use_source:
        cmd.append('--source')
    subprocess.check_call(cmd, cwd=ROOT_DIR)
    lines = _verified_checksums(cfg)
    sums_path = os.path.join(RELEASE_DIR, 'SHA256SUMS.txt')
    with open(sums_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('[OK] Wrote %s' % os.path.relpath(sums_path, ROOT_DIR))
    for line in lines:
        print('     ' + line)
    return 0


def _verified_checksums(cfg):

    wotmod_name, zip_name = versioned_names(cfg)
    wotmod_path = os.path.join(RELEASE_DIR, wotmod_name)
    zip_path = os.path.join(RELEASE_DIR, zip_name)
    packaging = cfg.get('packaging', {})
    verify_wotmod(wotmod_path, cfg['info']['version'])
    verify_release_zip(
        zip_path,
        wotmod_name,
        flat_archive=bool(packaging.get('flat_archive', False)),
        dep_patterns=tuple(packaging.get('bundle_dependencies') or ()),
        dep_checksums=packaging.get('dependency_sha256') or {},
    )

    digest = sha256_file(wotmod_path)
    with zipfile.ZipFile(zip_path) as archive:
        if hashlib.sha256(archive.read(wotmod_name)).hexdigest() != digest:
            raise RuntimeError('Bundled mod differs from standalone wotmod')
    return ['%s  %s' % (digest, wotmod_name), '%s  %s' % (sha256_file(zip_path), zip_name)]


def detect_github_repo():
    out = subprocess.check_output(['git', 'remote', 'get-url', 'origin'], cwd=ROOT_DIR, text=True).strip()
    m = re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$', out)
    if not m:
        raise RuntimeError('Cannot parse GitHub owner/repo from origin URL: %s' % out)
    return m.group(1)


def extract_changelog_notes(version):
    if not os.path.isfile(CHANGELOG_MD):
        return 'Release **%s**.' % version
    with open(CHANGELOG_MD, 'r', encoding='utf-8') as f:
        content = f.read()
    pattern = re.compile(r'^##\s+\[' + re.escape(version) + r'\][^\n]*\n(.*?)(?=^##\s+\[|\Z)', re.MULTILINE | re.DOTALL)
    m = pattern.search(content)
    if m and m.group(1).strip():
        return m.group(1).strip()
    return 'Release **%s**.' % version


def publish_release(dry_run=False):
    cfg = read_json(BUILD_JSON)
    ver = cfg['info']['version']
    tag = 'v' + ver
    wotmod_name, zip_name = versioned_names(cfg)
    assets = [
        os.path.join(RELEASE_DIR, zip_name),
        os.path.join(RELEASE_DIR, wotmod_name),
        os.path.join(RELEASE_DIR, 'SHA256SUMS.txt'),
    ]
    for path in assets:
        if not os.path.isfile(path):
            raise RuntimeError('Missing release asset: %s (run --build first)' % path)

    if ver != get_source_version():
        raise RuntimeError('Source version differs from build.json')
    with open(assets[2], encoding='utf-8') as manifest:
        if manifest.read().splitlines() != _verified_checksums(cfg):
            raise RuntimeError('SHA256SUMS.txt does not match release assets')
    repo = detect_github_repo()
    notes = extract_changelog_notes(ver)
    title = '%s - %s' % (ver, cfg['info']['name'])

    if dry_run:
        print('[DRY-RUN] repo=%s tag=%s title=%s' % (repo, tag, title))
        print('[DRY-RUN] assets=%s' % [os.path.basename(a) for a in assets])
        return 0

    subprocess.check_call(['gh', 'auth', 'status'], cwd=ROOT_DIR)
    exists = subprocess.run(['gh', 'release', 'view', tag, '--repo', repo], cwd=ROOT_DIR,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if exists:
        subprocess.check_call(['gh', 'release', 'upload', tag, '--repo', repo, '--clobber'] + assets, cwd=ROOT_DIR)
        subprocess.check_call(['gh', 'release', 'edit', tag, '--repo', repo, '--title', title, '--notes', notes], cwd=ROOT_DIR)
    else:
        subprocess.check_call(['gh', 'release', 'create', tag, '--repo', repo, '--title', title, '--notes', notes] + assets, cwd=ROOT_DIR)
    print('[OK] Published: https://github.com/%s/releases/tag/%s' % (repo, tag))
    return 0


def main():
    parser = argparse.ArgumentParser(description='Release engineering CLI for TruePen Reticle.')
    parser.add_argument('--check', action='store_true', help='Validate versions, configs, assets, i18n & tests.')
    parser.add_argument('--skip-tests', action='store_true', help='Skip unittest during --check.')
    parser.add_argument('--sync-config', action='store_true', help='Regenerate default config.json from DEFAULT_SETTINGS.')
    parser.add_argument('--bump', metavar='X.Y.Z', help='Update build.json and MOD_VERSION atomically.')
    parser.add_argument('--build', action='store_true', help='Run checks, build .wotmod + .zip, verify & checksum.')
    parser.add_argument('--regen-guides', action='store_true', help='Regenerate menu guide PNGs before --build.')
    parser.add_argument('--source', action='store_true', help='Pass --source to build.py (testing only).')
    parser.add_argument('--publish', action='store_true', help='Create/update GitHub Release using gh CLI.')
    parser.add_argument('--dry-run', action='store_true', help='Preview --publish without calling GitHub.')
    args = parser.parse_args()

    if not any((args.check, args.sync_config, args.bump, args.build, args.publish)):
        args.check = True

    if args.bump:
        bump_version(args.bump)
    if args.sync_config:
        sync_configs()
    if args.build:
        rc = build_release(use_source=args.source, regen_guides=args.regen_guides)
        if rc != 0:
            return rc
    elif args.check:
        if not run_checks(skip_tests=args.skip_tests):
            return 1
    if args.publish:
        return publish_release(dry_run=args.dry_run)
    return 0


if __name__ == '__main__':
    sys.exit(main())
