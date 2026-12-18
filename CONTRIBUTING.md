# مشارکت | Contributing

برای گزارش یک خطا آن را با نام‌ها، شماره‌ها و متن ساختگی بازسازی کنید. مشخص کنید کدام کلمه باید حذف یا حفظ می‌شد. در خطای جدول، شکل ردیف‌ها را با محتوای ساختگی توضیح دهید. در گزارش عمومی سند واقعی نفرستید.

1. Work on a branch and keep changes focused. Add a failing synthetic example plus a nearby case that must remain unchanged.
2. Run the [Python and JavaScript checks](docs/INSTALL.md). For detection changes, compare [synthetic scores](docs/BENCHMARK.md) before and after. Report false positives and misses separately.
3. Stage only intended files. Review the complete staged diff and run `python -B tools/check_index.py` from a Git checkout. The script reads the Git index, not untracked files. It is a manual check, not an installed hook.
4. The [pin list](tools/approved.sha256) covers approved fixture data, optional requirements, static assets and vendored files. Changes require a source and license review before updating individual SHA-256 entries. A matching hash is not proof of safe content.
5. Do not commit client documents, screenshots, private indexes, local reports, model weights, credentials or machine paths. A path and pattern check cannot detect all sensitive text. Inspect staged changes yourself before pushing.

Please describe the limitations of any new detection rule. Retain dependency licenses. Report sensitive problems through [SECURITY.md](SECURITY.md).
