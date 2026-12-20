# SPDX-License-Identifier: GPL-3.0-only
#
# Build script for packaging caphhh.TruePenReticle as
# <package_stem>-<version>.wotmod.
#
# Bytecode builds use Python 2.7 (matching the WoT client). Set build.json
# software.python or WOT_PYTHON27, or pass --source to package .py directly.
import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile


def read_json(path):
    handle = open(path, 'r')
    try:
        return json.load(handle)
    finally:
        handle.close()


def ensure_dir(path):
    if path and not os.path.isdir(path):
        os.makedirs(path)


def remove_path(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.isfile(path):
        os.remove(path)


def copytree(source, destination):
    ensure_dir(destination)
    for root, dirs, files in os.walk(source):
        relative_root = os.path.relpath(root, source)
        target_root = destination if relative_root == '.' else os.path.join(destination, relative_root)
        ensure_dir(target_root)

        for directory in dirs:
            ensure_dir(os.path.join(target_root, directory))

        for name in files:
            shutil.copy2(os.path.join(root, name), os.path.join(target_root, name))


def zip_folder(source, destination):
    archive = zipfile.ZipFile(destination, 'w', zipfile.ZIP_STORED)
    try:
        for root, dirs, files in os.walk(source):
            relative_root = os.path.relpath(root, source)
            if relative_root == '.':
                relative_root = ''

            for directory in dirs:
                folder_entry = os.path.join(relative_root, directory).replace('\\', '/') + '/'
                info = zipfile.ZipInfo(folder_entry)
                archive.writestr(info, '')

            for name in files:
                full_path = os.path.join(root, name)
                archive_name = os.path.join(relative_root, name).replace('\\', '/')
                info = zipfile.ZipInfo(archive_name)
                info.external_attr = 33206 << 16
                source_handle = open(full_path, 'rb')
                try:
                    archive.writestr(info, source_handle.read())
                finally:
                    source_handle.close()
    finally:
        archive.close()


def _python_version_major_minor(python_executable):
    out = subprocess.check_output(
        [python_executable, '-c', 'import sys; print("%d.%d" % sys.version_info[:2])'],
        stderr=subprocess.STDOUT,
    )
    if isinstance(out, bytes):
        out = out.decode('ascii', 'ignore')
    parts = out.strip().split('.')
    return int(parts[0]), int(parts[1])


def assert_python27(python_executable):
    major, minor = _python_version_major_minor(python_executable)
    if major != 2 or minor != 7:
        raise ValueError(
            'WoT mod bytecode must be built with Python 2.7 (got %d.%d from %s).' % (
                major, minor, python_executable,
            )
        )


def resolve_python27_executable(config):
    """Return path to a Python 2.7 interpreter, or None."""
    here = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(here)
    candidates = []
    py = (config.get('software') or {}).get('python')
    if py:
        py = py.strip()
        if py:
            if not os.path.isabs(py):
                py = os.path.normpath(os.path.join(here, py))
            candidates.append(py)
    env = os.environ.get('WOT_PYTHON27')
    if env:
        candidates.append(env.strip())
    if os.name == 'nt':
        candidates.append(r'C:\Python27\python.exe')
    candidates.append(os.path.join(here, 'tools', 'python27', 'python.exe'))
    # Sibling workspace portable Python 2.7 installations
    candidates.append(os.path.join(parent, 'Current Accuracy and Aim Time', 'tools', 'python27', 'python.exe'))
    candidates.append(os.path.join(parent, 'Colored Damage Stickers', 'tools', 'python27', 'python.exe'))

    seen = set()
    for exe in candidates:
        if not exe or exe in seen:
            continue
        seen.add(exe)
        exe = os.path.normpath(exe)
        if not os.path.isfile(exe):
            continue
        try:
            assert_python27(exe)
            return exe
        except Exception:
            continue
    return None


def detect_client_version(game_folder):
    if not game_folder:
        return None
    version_xml = os.path.join(game_folder, 'version.xml')
    if not os.path.isfile(version_xml):
        return None
    try:
        tree = ET.parse(version_xml)
        node = tree.getroot().find('version')
        if node is not None and node.text:
            match = re.search(r'(\d+\.\d+\.\d+\.\d+)', node.text)
            if match:
                return match.group(1)
    except Exception:
        pass
    return None


def compile_python_sources(python_executable, root_dir):
    if not python_executable:
        raise ValueError('Python 2.7 executable is not configured in build.json or WOT_PYTHON27.')
    assert_python27(python_executable)
    for root, _dirs, files in os.walk(root_dir):
        for name in files:
            if not name.endswith('.py'):
                continue
            source_path = os.path.join(root, name)
            subprocess.check_call([python_executable, '-m', 'py_compile', source_path])


def collect_compiled_file(py_path):
    pyc_path = py_path + 'c'
    if os.path.isfile(pyc_path):
        return pyc_path
    pycache_dir = os.path.join(os.path.dirname(py_path), '__pycache__')
    if os.path.isdir(pycache_dir):
        prefix = os.path.splitext(os.path.basename(py_path))[0] + '.'
        for name in os.listdir(pycache_dir):
            if name.startswith(prefix) and name.endswith('.pyc'):
                return os.path.join(pycache_dir, name)
    raise IOError('Compiled file not found for %s' % py_path)


def copy_python_bytecode(source_dir, destination_dir):
    for root, _dirs, files in os.walk(source_dir):
        for name in files:
            if not name.endswith('.py'):
                continue
            source_path = os.path.join(root, name)
            compiled_path = collect_compiled_file(source_path)
            relative_path = os.path.relpath(source_path, source_dir)
            relative_pyc = os.path.splitext(relative_path)[0] + '.pyc'
            target_path = os.path.join(destination_dir, relative_pyc)
            ensure_dir(os.path.dirname(target_path))
            shutil.copy2(compiled_path, target_path)


def copy_python_sources(source_dir, destination_dir):
    for root, _dirs, files in os.walk(source_dir):
        for name in files:
            if not name.endswith('.py'):
                continue
            source_path = os.path.join(root, name)
            relative_path = os.path.relpath(source_path, source_dir)
            target_path = os.path.join(destination_dir, relative_path)
            ensure_dir(os.path.dirname(target_path))
            shutil.copy2(source_path, target_path)


def build_meta_xml(info):
    root = ET.Element('root')
    ET.SubElement(root, 'id').text = info['id']
    ET.SubElement(root, 'version').text = info['version']
    ET.SubElement(root, 'name').text = info['name']
    ET.SubElement(root, 'description').text = info['description']
    return ET.tostring(root, encoding='utf-8')


def write_file(path, data, mode):
    ensure_dir(os.path.dirname(path))
    handle = open(path, mode)
    try:
        handle.write(data)
    finally:
        handle.close()


def versioned_artifact_names(info):
    mod_version = info.get('version', '0.0.0')
    package_name = info.get('package_name', 'Mod.wotmod')
    if not package_name.lower().endswith('.wotmod'):
        package_name = package_name + '.wotmod'
    stem = package_name[: -len('.wotmod')]
    wotmod_file = '%s-%s.wotmod' % (stem, mod_version)

    archive_name = info.get('archive_name', stem + '.zip')
    if archive_name.lower().endswith('.zip'):
        arch_stem = archive_name[: -len('.zip')]
    else:
        arch_stem = archive_name
    zip_file = '%s-%s.zip' % (arch_stem, mod_version)
    return wotmod_file, zip_file


def cleanup_python_artifacts(source_dir):
    for root, dirs, files in os.walk(source_dir):
        for name in files:
            if name.endswith('.pyc'):
                remove_path(os.path.join(root, name))
        for directory in dirs:
            if directory == '__pycache__':
                remove_path(os.path.join(root, directory))


def _parse_version_tuple(text):
    nums = re.findall(r'\d+', text or '')
    return tuple(int(n) for n in nums)


def _read_wotmod_meta_version(path):
    try:
        archive = zipfile.ZipFile(path, 'r')
        try:
            root = ET.fromstring(archive.read('meta.xml'))
            return (root.findtext('version') or '').strip()
        finally:
            archive.close()
    except Exception:
        return ''


def sha256_file(path):
    digest = hashlib.sha256()
    handle = open(path, 'rb')
    try:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    finally:
        handle.close()
    return digest.hexdigest()


def verify_dependency_checksum(path, packaging):
    expected_map = packaging.get('dependency_sha256') or {}
    if not expected_map:
        return
    name = os.path.basename(path)
    expected = expected_map.get(name)
    if not expected:
        raise ValueError(
            'Dependency %s has no pinned SHA-256 in build.json packaging.dependency_sha256.' % name
        )
    actual = sha256_file(path)
    if actual.lower() != expected.lower():
        raise ValueError(
            'Dependency %s checksum mismatch: got %s expected %s (%s). '
            'Replace it with the official release file.' % (name, actual, expected, path)
        )


def resolve_dependency_wotmod(pattern, game_folder, game_version):
    """Locate the highest-version matching .wotmod in deps/ or game mods/<version>/."""
    search_roots = []
    deps_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'deps')
    if os.path.isdir(deps_dir):
        search_roots.append(deps_dir)
    if game_folder and game_version:
        mods_ver_dir = os.path.join(game_folder, 'mods', game_version)
        if os.path.isdir(mods_ver_dir):
            search_roots.append(mods_ver_dir)

    matches = []
    for root_dir in search_roots:
        for root, _dirs, files in os.walk(root_dir):
            for name in files:
                if fnmatch.fnmatch(name, pattern):
                    full_path = os.path.join(root, name)
                    ver_str = _read_wotmod_meta_version(full_path) or name
                    matches.append((_parse_version_tuple(ver_str), full_path))
        if matches:
            break

    if not matches:
        raise ValueError(
            'Required dependency %r not found in deps/ or %s.' % (
                pattern, os.path.join(game_folder or '<game>', 'mods', game_version or '<version>'),
            )
        )
    matches.sort(key=lambda item: (item[0], os.path.basename(item[1])))
    return matches[-1][1]


def main():
    parser = argparse.ArgumentParser(description='Build caphhh.TruePenReticle WoT mod.')
    parser.add_argument('--ingame', action='store_true', help='Copy build output into the configured WoT folder.')
    parser.add_argument('--distribute', action='store_true', help='Create a distributable zip alongside the .wotmod file.')
    parser.add_argument('--bytecode', action='store_true', help='Force .pyc compile with Python 2.7.')
    parser.add_argument('--source', action='store_true', help='Ship .py source only.')
    args = parser.parse_args()

    config = read_json('build.json')
    game_folder = os.environ.get('WOT_FOLDER') or config['game'].get('folder')
    detected_version = detect_client_version(game_folder)
    game_version = os.environ.get('WOT_VERSION') or detected_version or config['game'].get('version')
    ship_python_source = config.get('packaging', {}).get('ship_python_source', False)
    info = config['info']

    temp_dir = 'temp'
    release_dir = 'release'
    python_dir = 'python'
    wotmod_name, zip_name = versioned_artifact_names(info)
    output_package = os.path.join(release_dir, wotmod_name)
    output_archive = os.path.join(release_dir, zip_name)

    remove_path(temp_dir)
    ensure_dir(temp_dir)
    ensure_dir(release_dir)

    if os.path.isdir(os.path.join('resources', 'gameface')):
        copytree(os.path.join('resources', 'gameface'), os.path.join(temp_dir, 'res'))
    if os.path.isdir(os.path.join('resources', 'in')):
        copytree(os.path.join('resources', 'in'), os.path.join(temp_dir, 'res'))

    use_bytecode = False if args.source else (args.bytecode or not ship_python_source)
    scripts_client = os.path.join(temp_dir, 'res', 'scripts', 'client')
    if use_bytecode:
        python_executable = resolve_python27_executable(config)
        if not python_executable:
            raise ValueError(
                'Python 2.7 not found for bytecode build. Set build.json software.python '
                'or WOT_PYTHON27, or run: python build.py --source'
            )
        compile_python_sources(python_executable, python_dir)
        copy_python_bytecode(python_dir, scripts_client)
    else:
        copy_python_sources(python_dir, scripts_client)

    write_file(os.path.join(temp_dir, 'meta.xml'), build_meta_xml(info), 'wb')
    zip_folder(temp_dir, output_package)
    print('Built %s' % output_package)

    if args.distribute:
        packaging = config.get('packaging', {})
        flat_archive = bool(packaging.get('flat_archive', False))
        dep_patterns = packaging.get('bundle_dependencies') or []
        dist_root = os.path.join(temp_dir, 'distribute')
        if flat_archive:
            ensure_dir(dist_root)
            shutil.copy2(output_package, os.path.join(dist_root, wotmod_name))
            for pattern in dep_patterns:
                dep_path = resolve_dependency_wotmod(pattern, game_folder, game_version)
                verify_dependency_checksum(dep_path, packaging)
                dep_name = os.path.basename(dep_path)
                shutil.copy2(dep_path, os.path.join(dist_root, dep_name))
                print('Bundled dependency: %s (from %s)' % (dep_name, dep_path))
        else:
            dist_mods = os.path.join(dist_root, 'mods', game_version)
            ensure_dir(dist_mods)
            shutil.copy2(output_package, os.path.join(dist_mods, wotmod_name))
            for pattern in dep_patterns:
                dep_path = resolve_dependency_wotmod(pattern, game_folder, game_version)
                verify_dependency_checksum(dep_path, packaging)
                dep_name = os.path.basename(dep_path)
                shutil.copy2(dep_path, os.path.join(dist_mods, dep_name))
                print('Bundled dependency: %s (from %s)' % (dep_name, dep_path))
            if os.path.isdir(os.path.join('resources', 'out')):
                copytree(os.path.join('resources', 'out'), dist_root)
        zip_folder(dist_root, output_archive)
        print('Built %s' % output_archive)

    if args.ingame:
        if not game_folder or not game_version:
            raise ValueError('Set game folder/version in build.json or WOT_FOLDER/WOT_VERSION before using --ingame.')
        target_mods_dir = os.path.join(game_folder, 'mods', game_version)
        ensure_dir(target_mods_dir)
        shutil.copy2(output_package, os.path.join(target_mods_dir, wotmod_name))
        if os.path.isdir(os.path.join('resources', 'out')):
            copytree(os.path.join('resources', 'out'), game_folder)
        print('Copied build output to %s (detected client version: %s)' % (target_mods_dir, game_version))

    if use_bytecode:
        cleanup_python_artifacts(python_dir)
    remove_path(temp_dir)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        sys.stderr.write('%s\n' % error)
        sys.exit(1)
