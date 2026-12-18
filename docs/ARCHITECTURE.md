# معماری | Architecture

پردازش محلی در سه بخش انجام می‌شود. ساختار اصلی پردازش RC4 حفظ شده و فایل‌ها در فضای نام مشترک `persiandeid` قرار گرفته‌اند.

| Step | Modules | Data boundary |
| --- | --- | --- |
| Open | [studio_host](../persiandeid/studio/studio_host.py), [studio.js](../persiandeid/studio/studio.js) | The local UI sends a selected file to a loopback server using an ephemeral session token. |
| Parse | [intake](../persiandeid/core/intake.py), [word_layout](../persiandeid/core/word_layout.py) | Extract blocks and preserve a mapping to original offsets. Unsupported structures may yield warnings. |
| Detect | [detector](../persiandeid/core/detector.py), [unified](../persiandeid/core/unified.py) | Merge regex, structural rules, legal context and optional local NER evidence. |
| Decide | [studio_review](../persiandeid/studio/studio_review.py) | Apply field selection and REMOVE, KEEP or REVIEW decisions for a document and batch. Review pending choices individually. |
| Verify | [repeat_check](../persiandeid/core/repeat_check.py), [word_layout](../persiandeid/core/word_layout.py) | Re-scan the draft for remaining candidates, check repetitions and verify rebuilt Word text. |
| Export | [print_word](../persiandeid/studio/print_word.py) | Convert the reviewed draft via LibreOffice or a compatible local browser. The output layout may change. |
| Measure | [Bench](../persiandeid/bench) | Separate opt-in workflow for labelled experiments. Studio does not require an archive manifest. |

A source checkout uses the pinned vendor copies. Installed Python builds declare dependencies in [pyproject.toml](../pyproject.toml). See [privacy](../PRIVACY.md) for temporary-file behavior and [model setup](../models/README.md) for the offline model contract.
