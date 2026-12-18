# Third-party components

The Apache-2.0 project license covers original PersianDeID work. Retain the separate notices below with redistributed components. These records describe the private RC4 source checkout. A future installer needs its own inventory including the interpreter and packaging runtime.

| Shipped component | Evidence in this tree |
| --- | --- |
| pypdf 6.21.4, source copy | [BSD-3-Clause](vendor/pypdf-6.21.4.dist-info/licenses/LICENSE), including its [embedded glyph notices](vendor/pypdf/_codecs/adobe_glyphs.py) |
| typing_extensions 4.16.0, version from the bundled distribution directory | [Python Software Foundation license and included terms](vendor/typing_extensions-4.16.0.dist-info/licenses/LICENSE) |
| Noto Naskh Arabic Regular and Bold, Noto Sans Arabic WOFF2 | [SIL OFL 1.1 and Debian notices](persiandeid/studio/assets/Noto-LICENSE.txt) |
| DM Mono Regular | [SIL OFL 1.1](persiandeid/studio/assets/DMMono-OFL.txt) |
| Space Grotesk Bold | [SIL OFL 1.1](persiandeid/studio/assets/SpaceGrotesk-OFL.txt) |

The source checkout keeps pre-existing third-party files byte-for-byte. The development wheel uses declared Python dependencies instead of copying vendor. See [fixture provenance](docs/SOURCES.fa.md). No Titr font, browser, LibreOffice, Python interpreter, test-only python-docx, PyTorch, Transformers, model weights, or training datasets are distributed here.

## Optional local inference

HooshvareLab lists Apache-2.0 on the [Peyma model card](https://huggingface.co/HooshvareLab/bert-fa-base-uncased-ner-peyma) and [combined model card](https://huggingface.co/HooshvareLab/bert-base-parsbert-ner-uncased), checked 2026-12-18. See [exact configured revisions](models/README.md). Preserve and check version-specific notices before distributing a model pack. A model card does not establish rights to distribute its datasets.
