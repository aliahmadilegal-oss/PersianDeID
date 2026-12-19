# ارزیابی | Reproducible checks

نمونه‌های زیر ساختگی‌اند. هیچ عددی دقت کل آرشیو یا ایمنی انتشار سند واقعی را نشان نمی‌دهد. نتیجهٔ «پذیرش همه» شبیه‌سازی است. هیچ بازبین انسانی در محاسبهٔ آن دخالت ندارد.

## RC5 packaging checks

RC5 re-ran all four synthetic evaluations below. After normalizing the displayed version, the JSON results matched the RC4 baseline. 38 of the 66 generated forms met the expected output automatically, including 30 negative controls. All 66 matched when the scripted review decisions were applied. These results test particular fixtures and do not estimate the success rate on private documents. Choosing every field does not bypass review.

## RC4 source baseline

Run from the checkout root with Python 3.12, baseline mode, no model weights. In the commands below replace SCRIPT with the filename from the table.

```sh
python -B -E -S tests/SCRIPT
```

| Script | Synthetic inputs | What was measured |
| --- | --- | --- |
| [benchmark.py](../tests/benchmark.py) | 118 texts in three sets | Exact span and type for person, organization and address candidates. 126 true positives, 5 false positives and 9 false negatives in aggregate. Includes review candidates. |
| [word_score.py](../tests/word_score.py) | Final subset of 40 texts, 156 labelled target words and 406 other words | Automatic masking fully covered 128/156 target words. Accepting every text review covered 156/156. Neither scenario touched any of the 406 other words in this subset. |
| [check_form.py](../tests/check_form.py) | 66 generated DOCX forms including 30 negatives | Automatic masking covered 68/212 target words. Simulating removal for all reviews covered 212/212. |
| [check_form.py](../tests/check_form.py) | 16 generated company and project pairs | 64/64 scripted combinations matched expected Word output. This checks independent decisions, not automatic identification in unknown layouts. |
| [check_kinship.py](../tests/check_kinship.py) | 48 generated party and parent cases plus 36 separate controls | 48/48 distinct party and parent spans with preserved context. 0/36 controls had a spurious person candidate. |

The exact-match counts are pooled across the three fixture files. Candidates match only when start, end and entity type all agree. The word checks count a target as covered only when every character of the token is masked. A non-target word counts as touched if any of its characters is masked. Tests may overlap. Do not combine their sample counts or extrapolate to real files.

For a spot check, use `python -B -E -S tests/word_console.py` with no arguments. The [expected totals](../tests/expected.json) contain only synthetic counters. The tests are regression fixtures used during development, not a blinded study. [Fixture sources](SOURCES.fa.md) · [Limitations](LIMITATIONS.md)

## Windows pilot

A Windows 11 pilot on [c48e3e8](https://github.com/aliahmadilegal-oss/PersianDeID/commit/c48e3e809ef53bf9216270981a085dbcee8a1299) used Python 3.14.6, a fresh path containing Persian and spaces, and the Edge desktop window. The run passed 191 tests with no failures and one skip for optional LibreOffice. The CLI example failed to print Persian to cp1252 in that revision and ran with UTF-8 enabled. The subsequent fix has a separate subprocess regression test.

Two synthetic DOCX inputs were reviewed in no-AI mode with all 22 fields selected. This is a functional check with explicit reviewer decisions.

| Case | Observed result |
| --- | --- |
| Party and parent names | The four target names were masked in Word and PDF. The kinship term and legal heading remained. The reviewer retained an extra suggestion in the instructions. |
| Company and project names | Word preserved the company and role with the project name masked. The one-page PDF retained the company, role and mask in the row. Extracted text did not contain the project name. |

The visual order of the mask in the Windows PDF was not independently confirmed in this run. Inspect the saved page from right to left at readable zoom. The expected row is:

> سازنده و مدیر عامل شرکت رز نو پروژه (حذف شده)

A separate Linux/LibreOffice rendering of the synthetic pilot displayed this order. The automated test checks the Word text and the browser print HTML before conversion. Neither replaces a visual check of the Windows PDF.

## Local evaluation with an external index

در اجرای عادی نیازی به فهرست اسناد نیست. فقط برای ارزیابی خصوصی، مسیر مطلق فایل فهرست مجاز را در متغیر `PERSIANDEID_BENCH_INDEX` تنظیم کنید. آرشیو، فهرست، برچسب‌ها و گزارش را بیرون مخزن نگه دارید. در پنجرهٔ ارزیابی `PersianDeID_Evaluate.cmd` پوشه را خودتان انتخاب کنید. مسیر شخصی از پیش تعیین نشده است.

Without that variable the evaluator only matches the demonstration directory names `01 - Synthetic A` and `03 - Synthetic B`. No folders are opened until the operator chooses a root. The external JSON format uses:

- `categories` mapping codes such as C001 to lowercase SHA-256 values of stripped UTF-8 directory names.
- `reserved` containing integer category numbers excluded from development.
- `representatives` containing allowed case IDs such as C001-D0001.

The evaluator reads DOCX only. Representative samples are a subset of development. The existing holdout check requires exactly 90 independently labelled documents with matching fingerprints before inference. Without labels, report only operational counts. With partial labels, state how many documents were labelled. Do not run private evaluation in CI. The sample tests do not exercise a real archive.
