"""Verify extracted Windows dependencies against a reviewed source inventory."""
from hashlib import file_digest, sha256
from pathlib import Path


def inventory(folder):
    digest = sha256()
    for path in sorted(folder.rglob('*')):
        rel = path.relative_to(folder)
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink: {rel}')
        if rel.parts[0] == 'bin' or path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f'Unexpected vendor entry: {rel}')
        # pip rewrites these installation records for the host, including script paths.
        if (len(rel.parts) == 2 and rel.parts[0].endswith('.dist-info')
                and rel.name in {'RECORD', 'REQUESTED', 'INSTALLER'}):
            continue
        with path.open('rb') as src:
            content = file_digest(src, 'sha256').digest()
        digest.update(rel.as_posix().encode() + b'\0' + content)
    return digest.hexdigest()


def verify_dependencies(folder):
    if inventory(folder) != Path(__file__).with_name('windows.sha256').read_text().strip():
        raise ValueError('Windows dependency inventory changed. Review inputs before rebuilding.')
