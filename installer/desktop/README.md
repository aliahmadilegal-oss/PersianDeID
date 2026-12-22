# AI Desktop for Windows x64

[Public beta notes and setup](../../docs/DESKTOP.md) · [Base packaging](../README.md) · [Code signing policy](../../docs/CODE_SIGNING.md)

The tested binary identifies as RC5.1.2. Its shared Python engine is 0.11.0rc5. The AI edition applies [the desktop changes](studio.patch) to four Studio files at packaging time. This keeps the source-only build usable without a model runtime. The in-app version line can show RC5.1, while Windows Apps identifies the installer revision.

The [WinForms host](Window.cs) uses WebView2 with a temporary profile. The [worker](worker.py) runs the [installer](install.py) and the native [progress window](progress.c). Model weights stay outside Git and are verified against [pinned revisions and digests](spec.json). The installation check runs synthetic text only.

## Build a development copy

Use Linux x86-64, Python 3.11+, Git, Mono with WinForms, NSIS 3.11, MinGW-w64 POSIX, unzip and curl. Start from a clean checkout. Run the [baseline build](../README.md) first. Paths below are relative to the repository root. Use a fresh working directory outside the checkout. Only use trusted inputs. Review the dependencies and their licenses before redistribution.

```sh
set -eu
D=$(mktemp -d)
unzip -q dist/windows/PersianDeID-Studio-Portable-x64.zip -d "$D"
curl -fLsS https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4402.50/microsoft.web.webview2.1.0.4402.50.nupkg -o "$D/sdk.zip"
curl -fLsS https://download-r2.pytorch.org/whl/cpu/torch-2.15.0%2Bcpu-cp314-cp314-win_amd64.whl -o "$D/torch.whl"
echo "8c145170f1ad54edd1ef1da3c872a4a8ada202e24894893df4ed2fc75a8322af  $D/torch.whl" | sha256sum -c -
python3 -m pip install --only-binary=:all: --no-deps --no-compile --platform win_amd64 --python-version 3.14 --implementation cp --abi cp314 --target "$D/windows" -r installer/desktop/windows.lock
unzip -q "$D/torch.whl" -d "$D/windows"
python3 -B installer/desktop/test_resume.py
python3 -B installer/desktop/assemble.py "$D/PersianDeID Studio" "$D/sdk.zip" "$D/windows" "$D/out"
ls "$D/out/design"
```

The script checks the baseline manifest, SDK and packaged application source. It does not promise identical executable bytes. Tool versions, timestamps and packaging metadata can change. Do not substitute a rebuild for a verified release asset. The published checksum refers to the original installer.

Test on a disposable Windows account. Verify both model sources, interrupted downloads, the two Finish choices, shortcuts, the local window, all three analysis modes, synthetic Word and PDF output and uninstall. Do not submit documents or unredacted logs in public issues.

## Unsigned build check

The [GitHub-hosted check](../../.github/workflows/ai-desktop-check.yml) tests the packaging changes in the signing preparation branch. It does not publish releases or request signatures. The temporary, unsigned CI artifact is for inspection only. Do not distribute or install it over the published RC5.1.2 build.

The assembly script uses the NSIS product version for the launcher, desktop host and transfer DLL. The [input check](inputs.py) compares extracted dependencies with a reviewed inventory from the original Windows distribution. It skips the unused top-level script directory and pip-generated RECORD, REQUESTED and INSTALLER metadata. The digest covers relative paths and file content. Review upstream sources, licenses and diffs before changing the lock or digest.

After a local build run `python3 -B installer/desktop/verify_candidate.py "$D/out"` with 7-Zip available. This extracts the installer, checks the embedded payload and compares its files against staging. The Windows job independently reads file properties. Neither check measures document accuracy or substitutes for interactive installation. Future signing requires SignPath approval, an explicit allowlist of first-party outputs, manual release approval and final signed Windows checks. See the [Code signing policy](../../docs/CODE_SIGNING.md).
