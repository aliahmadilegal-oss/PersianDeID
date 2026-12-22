"""Inspect the staged Git snapshot. No document content or secret values are logged."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SENSITIVE = re.compile(
    rb"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{25,}|"
    rb"github_pat_[A-Za-z0-9_]{25,}|sk-[A-Za-z0-9_-]{24,}|AKIA[A-Z0-9]{16}|"
    rb"(?:[A-Z]:[\\/]+Users[\\/]|/(?:workspace/scratch|home|Users|mnt/data)/)[^\s]+)"
)
ROOT_FILES = {".gitignore", ".gitattributes", "pyproject.toml", "CITATION.cff", "NOTICE", "LICENSE",
              "PersianDeID.cmd", "PersianDeID_Evaluate.cmd", "PersianDeID_Check_Form.cmd",
              "PersianDeID_Check_Kinship.cmd", "PersianDeID_Word_Score.cmd",
              "installer/START.md", "installer/README.md", "installer/build.py",
              "installer/launcher.c", "installer/setup.nsi", "installer/version.rc",
              "installer/test-windows.ps1", ".github/workflows/windows-package.yml",
              ".github/workflows/ai-desktop-check.yml", "tools/approved.sha256", "models/requirements-ner.txt"}
ROOT_FILES.update("installer/desktop/" + name for name in (
    "SHA256SUMS.txt", "inputs.py", "ci.sh", "windows.sha256", "verify_candidate.py",
    "README.md", "Window.cs", "application.sha256", "assemble.py",
    "check.py", "desktop.nsi", "install.py", "make.sh",
    "progress.c", "progress.rc", "spec.json", "studio.patch",
    "test_resume.py", "windows.lock", "worker.py",
))
CODE = re.compile(r"(?:persiandeid/(?:core/|bench/|studio/)?\w+\.py|"
                  r"persiandeid/studio/(?:studio\.(?:html|css|js)|spider\.js)|"
                  r"tests/\w+\.(?:py|cjs)|tools/\w+\.py|examples/\w+\.py|"
                  r"(?:docs/|models/|examples/)?[A-Za-z0-9_.-]+\.md)", re.ASCII)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def allowed(path, data, approved):
    if path in approved:
        return sha256(data).hexdigest() == approved[path]
    if path not in ROOT_FILES and not CODE.fullmatch(path):
        return False
    if b"\x00" in data or SENSITIVE.search(data):
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def main():
    manifest = git("show", ":tools/approved.sha256").decode("ascii")
    approved = {line[66:]:line[:64] for line in manifest.splitlines()}
    seen = set()
    failed = 0
    for record in git("ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, raw = record.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        path = raw.decode("utf8", "replace")
        seen.add(path)
        if mode != "100644" or stage != "0" or not allowed(path, git("cat-file", "blob", oid), approved):
            print("Blocked staged item", len(seen), "— inspect locally with git ls-files --stage")
            failed += 1
    missing = len((set(approved) | ROOT_FILES) - seen)
    print(f"Checked {len(seen)} paths. Blocked {failed}. Missing {missing}.")
    return int(bool(failed or missing))


if __name__ == "__main__":
    sys.exit(main())
