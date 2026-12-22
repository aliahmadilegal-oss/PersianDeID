"""Check an unpacked build against its final NSIS artifact. Does not run the EXE."""
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile


def sha(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def check_metadata(file, version):
    # Check the strings actually shipped. Windows independently reads VersionInfo in CI.
    data = file.read_bytes()
    if data[:2] != b'MZ':
        raise ValueError(f'Not a Windows binary: {file.name}')
    for name, value in (('ProductName', 'PersianDeID'), ('ProductVersion', version),
                        ('FileVersion', version)):
        key = (name + '\0').encode('utf-16le')
        expected = (value + '\0').encode('utf-16le')
        if not any((key + pad + expected) in data for pad in (b'', b'\0\0')):
            raise ValueError(f'Unexpected {name} in {file.name}')


def verify(out):
    build = out/'tmp'/'setup'
    stage = out/'stage'
    setup, = (out/'design').glob('*.exe')
    version = re.search(r'^!define PD_VERSION "([0-9]+(?:\.[0-9]+){3})"$',
                        (build/'desktop.nsi').read_text(), re.M)[1]
    launch = stage/'PersianDeID Studio.exe'
    window = stage/'desktop'/'StudioWindow.exe'
    progress = build/'progress.dll'
    for file in (setup, launch, window, progress):
        check_metadata(file, version)
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([shutil.which('7z') or '7z', 'x', '-tNsis', '-y', '-o'+folder, str(setup.resolve())],
                       stdout=subprocess.DEVNULL, check=True)
        extracted = Path(folder)/'$PLUGINSDIR'
        for name in ('payload.zip', 'worker.py', 'install.py', 'check.py',
                     'spec.json', 'digest', 'progress.dll'):
            if sha(extracted/name) != sha(build/name):
                raise ValueError(name)
        if sha(extracted/'desktop'/window.name) != sha(window):
            raise ValueError(window.name)
        if sha(extracted/'payload.zip') != (extracted/'digest').read_text().strip():
            raise ValueError('Embedded digest mismatch')
        with ZipFile(extracted/'payload.zip') as archive:
            names = archive.namelist()
            expected = {p.relative_to(stage).as_posix() for p in stage.rglob('*') if p.is_file()}
            if len(names) != len(expected) or set(names) != expected:
                raise ValueError('Payload inventory mismatch')
            for name in names:
                if name.startswith('models/') or name.endswith(('.safetensors', 'pytorch_model.bin')):
                    raise ValueError('Unexpected model weights')
                with archive.open(name) as f:
                    if file_digest(f, 'sha256').hexdigest() != sha(stage/name):
                        raise ValueError(name)
    print(f'Checked {len(names)} files and four first-party Windows binaries at {version}')
    print(f'{sha(setup)}  {setup.name}')


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
