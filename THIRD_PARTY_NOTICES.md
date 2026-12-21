# Third-party components

The Apache-2.0 project license covers original PersianDeID work. Retain the separate notices below with redistributed components. The source checkout and the Windows package have separate inventories below.

| Shipped component | Evidence in this tree |
| --- | --- |
| pypdf 6.21.4, source copy | [BSD-3-Clause](vendor/pypdf-6.21.4.dist-info/licenses/LICENSE), including its [embedded glyph notices](vendor/pypdf/_codecs/adobe_glyphs.py) |
| typing_extensions 4.16.0, version from the bundled distribution directory | [Python Software Foundation license and included terms](vendor/typing_extensions-4.16.0.dist-info/licenses/LICENSE) |
| Noto Naskh Arabic Regular and Bold, Noto Sans Arabic WOFF2 | [SIL OFL 1.1 and Debian notices](persiandeid/studio/assets/Noto-LICENSE.txt) |
| DM Mono Regular | [SIL OFL 1.1](persiandeid/studio/assets/DMMono-OFL.txt) |
| Space Grotesk Bold | [SIL OFL 1.1](persiandeid/studio/assets/SpaceGrotesk-OFL.txt) |

The source checkout keeps pre-existing third-party files byte-for-byte. The development wheel uses declared Python dependencies instead of copying vendor. See [fixture provenance](docs/SOURCES.fa.md). No Titr font, browser, LibreOffice, Python interpreter, test-only python-docx, PyTorch, Transformers, model weights, or training datasets are distributed here.

## Windows x64 package

The setup and portable packages additionally include the [official CPython 3.14.11 embeddable distribution](https://www.python.org/downloads/release/python-31411/). See `runtime/LICENSE.txt` for the Python license, Microsoft redistributable terms and bundled third-party notices. The build adjusts the isolated import path, omits the original catalog and may repackage the standard library archive without changing individual files. It does not patch interpreter binaries. The application launcher is compiled from this project’s C source with MinGW-w64. Setup uses NSIS 3.11 and its LZMA decompressor. See `NSIS-NOTICES.txt` in the package for attribution and full terms from the Debian NSIS distribution. No installer, runtime or model is downloaded at application startup.

## AI Desktop RC5.1.2

The Windows AI installer uses NSIS with zlib compression. It includes a WinForms host and Microsoft.Web.WebView2 SDK 1.0.4402.50 components. See `desktop/WebView2-LICENSE.txt` and `desktop/WebView2-NOTICE.txt` in the installed application. WebView2 Runtime is a system prerequisite.

The AI runtime includes PyTorch 2.15.0+cpu and [the Windows Python dependencies](installer/desktop/windows.lock), including Transformers, Tokenizers, NumPy and Safetensors. Retain the license files in the installed vendor tree and distribution metadata. Model weights are downloaded separately or imported locally at setup. See the [model manifest](installer/desktop/spec.json).

## Optional local inference

HooshvareLab lists Apache-2.0 on the [Peyma model card](https://huggingface.co/HooshvareLab/bert-fa-base-uncased-ner-peyma) and [combined model card](https://huggingface.co/HooshvareLab/bert-base-parsbert-ner-uncased), checked 2026-12-18. See [exact configured revisions](models/README.md). Preserve and check version-specific notices before distributing a model pack. A model card does not establish rights to distribute its datasets.
