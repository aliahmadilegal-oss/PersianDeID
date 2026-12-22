"""Build the offline x64 Studio package on Linux. No downloads or publication."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY_SHA = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
PREFIX = 'x86_64-w64-mingw32-'
APP = 'PersianDeID Studio.exe'
FIXED = ('LICENSE', 'NOTICE', 'PRIVACY.md', 'THIRD_PARTY_NOTICES.md',
         'persiandeid/__init__.py', 'persiandeid/__main__.py',
         'persiandeid/studio/studio.html', 'persiandeid/studio/studio.css',
         'persiandeid/studio/studio.js', 'persiandeid/studio/spider.js')
MODULES = {
    'core': '__init__ algorithm common context08 detector fields identity_sections intake '
            'kinship legal_context ner_extended ner_lab occupation patterns phone project_fields '
            'repeat_check review runtime_info sections table_scope unified verify word_layout',
    'studio': '__init__ export launch print_word session smoke studio_host studio_review',
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}


def lines(files):
    return ''.join(f'{value}  {path}\n' for path, value in files.items())


def source(stage):
    paths = list(FIXED)
    for folder, modules in MODULES.items():
        paths.extend(f'persiandeid/{folder}/{m}.py' for m in modules.split())
    for line in (ROOT / 'tools/approved.sha256').read_text('ascii').splitlines():
        expected, name = line.split('  ', 1)
        if name.startswith(('vendor/', 'persiandeid/studio/assets/')) or name in (
                'persiandeid/studio/demo.txt', 'persiandeid/core/synthetic_demo.txt', 'installer/studio.ico'):
            if digest(ROOT / name) != expected:
                raise ValueError(f'Unverified component: {name}')
            if name != 'installer/studio.ico':
                paths.append(name)
    for name in paths:
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
            raise ValueError(name)
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, stage / name)


def runtime(bundle, stage, original):
    if digest(bundle) != PY_SHA:
        raise ValueError('Expected the official Python 3.14.11 embeddable x64 zip')
    folder = stage / 'runtime'
    with ZipFile(bundle) as z:
        for name in z.namelist():
            if name not in ('python.cat', 'python314._pth'):
                z.extract(name, folder)
    (folder / 'python314._pth').write_bytes(b'python314.zip\r\n.\r\n..\\vendor\r\n..\r\n')
    if not original:
        # Preserve member bytes and timestamps. Let the outer solid compressor see the bytecode.
        archive = folder / 'python314.zip'
        before = archive.rename(folder.parent.parent / 'stdlib-original.zip')
        with ZipFile(before) as src, ZipFile(archive, 'w') as dst:
            for info in src.infolist():
                dst.writestr(ZipInfo(info.filename, info.date_time), src.read(info), ZIP_STORED)
        with ZipFile(before) as src, ZipFile(archive) as dst:
            if src.namelist() != dst.namelist() or any(src.read(n) != dst.read(n) for n in src.namelist()):
                raise ValueError('Changed standard library')


def launcher(work, output, version, numbers, product="PersianDeID Studio"):
    for name in ('studio.ico', 'version.rc', 'launcher.c', 'setup.nsi'):
        shutil.copyfile(HERE / name, work / name)
    rc = (work / 'version.rc').read_text('utf8')
    rc = rc.replace('FILE_VERSION', ','.join(numbers)).replace('DISPLAY_VERSION', f'"{version}"')
    rc = rc.replace('VALUE "ProductName", "PersianDeID Studio"', f'VALUE "ProductName", "{product}"')
    (work / 'version.rc').write_text(rc, encoding='utf8')
    gcc = shutil.which(PREFIX + 'gcc-posix') or PREFIX + 'gcc'
    subprocess.run([PREFIX + 'windres', '--preprocessor=' + gcc,
                    '--preprocessor-arg=-E', '--preprocessor-arg=-xc', '--preprocessor-arg=-DRC_INVOKED', '-J', 'rc', '-O', 'coff',
                    '-i', 'version.rc', '-o', 'version.o'], cwd=work, check=True)
    subprocess.run([gcc, '-std=c11', '-municode', '-mwindows', '-Os', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Werror', '-s', '-Wl,--no-insert-timestamp',
                    '-Wl,--nxcompat,--dynamicbase,--high-entropy-va', 'launcher.c', 'version.o',
                    '-o', output], cwd=work, check=True)


def nsis(work, stage, setup, version, numbers):
    files = sorted(inventory(stage))
    dirs = set()
    commands = ['!macro InstallFiles']
    prior = None
    for name in files:
        if not re.fullmatch(r'[A-Za-z0-9_./ -]+', name) or '..' in Path(name).parts:
            raise ValueError(name)
        path = Path(name)
        dirs.update(path.parents)
        folder = str(path.parent).replace('/', '\\')
        if folder != prior:
            suffix = '' if folder == '.' else '\\' + folder
            commands.append('SetOutPath "$INSTDIR\\pending' + suffix + '"')
            prior = folder
        commands.append(f'File "stage/{name}"')
    commands.extend(['!macroend', '!macro RemoveFiles base'])
    for name in files + ['Uninstall.exe']:
        commands.append('Delete "' + '$' + '{base}\\' + name.replace('/', '\\') + '"')
    for d in sorted(dirs, key=lambda x: (-len(x.parts), str(x))):
        suffix = '' if d == Path('.') else '\\' + str(d).replace('/', '\\')
        commands.append('RMDir "' + '$' + '{base}' + suffix + '"')
    commands.append('!macroend')
    (work / 'payload.nsh').write_text('\n'.join(commands) + '\n', encoding='utf-8')
    size = sum((stage / n).stat().st_size for n in files)
    subprocess.run(['makensis', '-V2', '-INPUTCHARSET', 'UTF8', '-DOUTPUT=' + str(setup),
                    '-DVERSION=' + version, '-DVERSION4=' + '.'.join(numbers),
                    f'-DSIZE_KB={size // 1024 + 128}', 'setup.nsi'], cwd=work, check=True)
    extracted = work / 'extracted'
    subprocess.run([shutil.which('7z') or '7z', 'x', '-y', '-o' + str(extracted), str(setup)],
                   stdout=subprocess.DEVNULL, check=True)
    matches = list(extracted.rglob('MANIFEST.sha256'))
    if len(matches) != 1:
        raise ValueError('Expected exactly one installed manifest')
    if inventory(matches[0].parent) != inventory(stage):
        raise ValueError('Installer verification failure')


def portable(stage, path):
    with ZipFile(path, 'w') as z:
        for name in inventory(stage):
            info = ZipInfo('PersianDeID Studio/' + name, date_time=(2026, 12, 19, 0, 0, 0))
            z.writestr(info, (stage / name).read_bytes(), ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        actual = {name.split('/', 1)[1]: sha256(z.read(name)).hexdigest() for name in z.namelist()}
        if actual != inventory(stage):
            raise ValueError('Portable verification failure')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('python_zip', type=Path)
    parser.add_argument('--nsis-notice', type=Path, default=Path('/usr/share/doc/nsis/copyright'))
    parser.add_argument('--out', type=Path, default=ROOT / 'dist/windows')
    parser.add_argument('--original-stdlib', action='store_true', help='Compare nested compression')
    args = parser.parse_args()
    version = re.search(r'__version__ = "([\d.]+rc\d+)"',
                        (ROOT / 'persiandeid/__init__.py').read_text('utf8'))[1]
    numbers = re.split(r'\.|rc', version)
    dest = args.out.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix='studio-') as tmp:
        work = Path(tmp)
        stage = work / 'stage'
        setup = work / 'PersianDeID-Studio-Setup-x64.exe'
        archive = work / 'PersianDeID-Studio-Portable-x64.zip'
        source(stage)
        runtime(args.python_zip, stage, args.original_stdlib)
        shutil.copyfile(args.nsis_notice, stage / 'NSIS-NOTICES.txt')
        shutil.copyfile(HERE / 'START.md', stage / 'START.md')
        launcher(work, stage / APP, version, numbers)
        (stage / 'MANIFEST.sha256').write_bytes(lines(inventory(stage)).encode('utf-8'))
        nsis(work, stage, setup, version, numbers)
        portable(stage, archive)
        results = {}
        for file in (setup, archive):
            results[file.name] = digest(file)
            shutil.copyfile(file, dest / file.name)
            print(file.name, file.stat().st_size, results[file.name])
        (dest / 'SHA256SUMS.txt').write_bytes(lines(results).encode('ascii'))
        print(f'Verified {len(inventory(stage))} files in each package.')


if __name__ == '__main__':
    main()
