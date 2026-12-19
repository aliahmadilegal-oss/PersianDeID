# <img src="persiandeid/studio/assets/persiandeid.svg" width="58" height="58" align="absmiddle" alt=""> PersianDeID

**Persian Legal Document De-identification Framework** · [فارسی](README.md) · [Download source](https://github.com/aliahmadilegal-oss/PersianDeID/archive/refs/heads/main.zip)

**0.11.0 RC5 · Windows packaging candidate.** PersianDeID Studio helps a reviewer identify and mask sensitive spans in Persian legal text. It reads DOCX, text-based PDF and UTF-8 TXT. It can rebuild a Word document or generate a PDF after review. The default pipeline runs locally without an API key or model download.

> Use synthetic inputs first. A successfully exported file may still contain identifiers. Compare the saved file with the original and check whether people could be identified indirectly.

## Try it

Windows x64 requires Edge or Chrome. If you have the [test packages](installer/README.md), run `PersianDeID-Studio-Setup-x64.exe` or extract the entire portable ZIP and open `PersianDeID Studio.exe`. Both packages include Python. A GitHub source archive requires Python 3.10+ installed separately. Extract the entire source tree and open `PersianDeID.cmd`. From the checkout root you can also run:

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
