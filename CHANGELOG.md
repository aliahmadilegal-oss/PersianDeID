# Changes | تغییرات

## AI Desktop RC5.1.2 · Public release · 2026-12-22

- The Windows x64 edition opens Studio in a WebView2 desktop window and starts with rules and both local models. The shared engine remains 0.11.0rc5.
- Setup can resume interrupted model downloads, verify existing files or import two local folders. A progress window reports the transfer. Finish offers desktop shortcut and launch choices.
- See [setup, limits and checksum](docs/DESKTOP.md) and [installer sources](installer/desktop/README.md). The installer is unsigned. Check all outputs manually.

## 0.11.0rc5 · Windows test build · 2026-12-19

- Studio starts with all 22 standard fields enabled. Deselecting one field in a broad selection preserves the review step for dates and amounts. The all-digits option is independent.
- Added a per-user Windows x64 installer, a portable build and an offline package check. Both builds use the embedded Python runtime and the baseline local pipeline. Model weights and the optional Bench tools stay separate.
- Added [build instructions and Windows checks](installer/README.md).

- Fixed the review example on Windows output streams using cp1252. The example now emits UTF-8 without requiring a Python startup flag. No detection rules changed.
- Added regression checks for Persian output and for the order of the company, project label and mask in the right-to-left print source. See the [pilot observations](docs/BENCHMARK.md#windows-pilot).

## 0.11.0rc4 · Source preview · 2026-12-18

سورس در سه بخش Core، Studio و Bench سامان‌دهی شد. برای اجرای آزمایشی ویندوز فایل `PersianDeID.cmd` را باز کنید. این نسخه شامل نصب‌کننده یا وزن مدل نیست.

- Ported the existing detection rules and local review interface to the persiandeid package. Updated the Windows commands, UI branding, local protocol and output names.
- Separated private archive metadata from the checkout. The default evaluation profile matches only generated examples. Supply an explicit [external index](docs/BENCHMARK.md) for local experiments.
- Replaced a stored layout inventory with generated table cases. Preserved synthetic aggregate checks for forms, party/parent fields, organization/project boundaries and labelled words.
- Moved optional model discovery to `PERSIANDEID_MODELS`. The old revision marker is still readable. Keep the original model directories intact. Use a separate copy for annotation migration and retain the original private labels.
- Documented source setup, limitations, local data handling, third-party components and citation metadata.

The baseline checks do not establish accuracy for real filings. A Windows installer, real-model validation, scientific deposit and DOI are outside this source preview.
