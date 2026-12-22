#!/bin/bash
# Called from the project root on a disposable Debian runner, without credentials.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
fetch() {
    curl --fail --silent --show-error --location --proto '=https' --retry 3 "$1" -o "$tmp/$2"
}
fetch 'https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip' runtime.zip
python3 -B installer/build.py "$tmp/runtime.zip" --out "$tmp/base"
unzip -q "$tmp/base/PersianDeID-Studio-Portable-x64.zip" -d "$tmp"
fetch 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4402.50/microsoft.web.webview2.1.0.4402.50.nupkg' sdk.zip
fetch 'https://download-r2.pytorch.org/whl/cpu/torch-2.15.0%2Bcpu-cp314-cp314-win_amd64.whl' torch.whl
echo "8c145170f1ad54edd1ef1da3c872a4a8ada202e24894893df4ed2fc75a8322af  $tmp/torch.whl" | sha256sum -c -
python3 -m pip --isolated install --disable-pip-version-check --only-binary=:all: --no-deps \
    --no-compile --platform win_amd64 --python-version 3.14 --implementation cp --abi cp314 \
    --target "$tmp/windows" -r installer/desktop/windows.lock
unzip -q "$tmp/torch.whl" -d "$tmp/windows"
python3 -B installer/desktop/assemble.py "$tmp/PersianDeID Studio" "$tmp/sdk.zip" "$tmp/windows" "$tmp/out"
python3 -B installer/desktop/verify_candidate.py "$tmp/out"
mkdir -p dist/ai-check
cp "$tmp/out/design/PersianDeID-AI-RC5.1.2-Desktop-x64.exe" dist/ai-check/PersianDeID-AI-UNSIGNED-CI.exe
cd dist/ai-check
sha256sum PersianDeID-AI-UNSIGNED-CI.exe > SHA256SUMS.txt
