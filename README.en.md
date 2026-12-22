# <img src="persiandeid/studio/assets/persiandeid.svg" width="58" height="58" align="absmiddle" alt=""> PersianDeID

**Persian Legal Document De-identification Framework** · [فارسی](README.md) · [Download source](https://github.com/aliahmadilegal-oss/PersianDeID/archive/refs/heads/main.zip)

[Cite RC5.1.2](https://doi.org/10.5281/zenodo.25525028) · [Project DOI for all versions](https://doi.org/10.5281/zenodo.25525027)

**PersianDeID Studio AI Desktop · RC5.1.2 · Public beta**

[Windows x64 installer, 192 MB](https://github.com/aliahmadilegal-oss/PersianDeID/releases/download/v0.11.0-rc.5.1.2/PersianDeID-AI-RC5.1.2-Desktop-x64.exe) · [Release](https://github.com/aliahmadilegal-oss/PersianDeID/releases/tag/v0.11.0-rc.5.1.2) · [Code signing policy](docs/CODE_SIGNING.md) · [Setup and checksum](docs/DESKTOP.md) · [Desktop build](installer/desktop/README.md)

PersianDeID Studio helps a reviewer identify and mask sensitive spans in Persian legal documents. It reads DOCX, text-based PDF and UTF-8 TXT. Review individual suggestions and export a Word document or PDF. Document processing runs locally without an API key.

> Use synthetic inputs first. A successfully exported file may still contain identifiers. Compare the saved file with the original and check whether people could be identified indirectly.

## Try it

Verify the unsigned `PersianDeID-AI-RC5.1.2-Desktop-x64.exe` (192 MB) before running it. This edition includes Python and uses WebView2. Choose **Yes** to download both models (up to 1.31 GB) or **No** to import complete local folders. Rules, Peyma and Combined run locally by default.

For the base edition without AI, extract the entire source archive and open `PersianDeID.cmd` with Python 3.10+ and Edge or Chrome installed. Alternatively, run this command from the checkout root.

```sh
python -B -E -m persiandeid
```

Select **ورود متن** (paste text) and paste this synthetic example:

> تلفن: ۰۹۱۲۳۴۵۶۷۸۹، ماده ۲۱۹ قانون مدنی

Each session starts with all 22 standard fields enabled. New documents inherit your last confirmed selection within the session. The separate all-digits option starts off. Choose **شروع** (start). The phone number should become **(حذف شده)** while the citation to article 219 remains. Select **انتخاب فیلدها** to change scope. Resolve pending decisions before choosing **بازبینی و خروجی**. Review each exported file.

## Reproduce the checks

```sh
python -B -E -S -m examples.review
python -B -E -S -m unittest discover -s tests
python -B -E -S tests/benchmark.py
```

[Setup](docs/INSTALL.md) · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/BENCHMARK.md) · [Limitations](docs/LIMITATIONS.md) · [Optional models](models/README.md)

[Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Citation](CITATION.cff)

Ali Ahmadi · [Apache-2.0](LICENSE) for original project code · [Third-party notices](THIRD_PARTY_NOTICES.md)
