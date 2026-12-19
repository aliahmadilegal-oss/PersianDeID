# حریم خصوصی | Privacy

در حالت پایه برای پردازش سند به حساب کاربری، سرویس ابری یا کلید API نیاز ندارید. نرم‌افزار یک پنجرهٔ محلی باز می‌کند. متن، تصمیم‌ها و پیش‌نویس‌ها را مانند اصل سند محرمانه در نظر بگیرید.

| Stage | What happens |
| --- | --- |
| Open | The browser reads selected files or pasted text. Studio communicates with a Python server on 127.0.0.1. The session URL contains an access token. Do not share it. |
| Review | The page and server keep per-document session state in memory. Closing one document and clearing all history have different effects. Hiding a value only changes its display. |
| Output | Downloaded files stay where the user or browser saves them. A draft can still contain sensitive information. Reports may reveal field counts and document characteristics. |
| Temporary data | The app creates a temporary browser profile. PDF conversion can write draft DOCX or HTML, a converter profile and a PDF to a temporary directory. Cleanup is best effort. Crashes, backups, operating-system caches, browser activity or sync can leave copies. |
| Field selection | The latest applied selection is held in the current window. Open documents retain their own choices. New sessions start with all 22 standard fields. |
| Windows package | Setup copies application files under the current user’s LocalAppData, adds shortcuts and registers an uninstall entry. The self-test processes a synthetic example in memory. Uninstalling does not remove exported documents or browser history. |
| Local evaluation | The optional Bench window writes private annotation JSON beside the selected collection, including fingerprints and spans. A separate report can contain category codes, local case IDs and counts. Treat both as private. |
| Optional models | The application uses locally supplied models in offline mode. Verify model sources independently before enabling them. |

از پوشهٔ غیرهمگام‌سازی‌شده و دستگاه مورداعتماد استفاده کنید. در پایان، تاریخچهٔ نشست را پاک کنید و محل ذخیرهٔ خروجی‌ها را ببینید. فایل‌های واقعی، شناسه‌ها، تصویر صفحه، نشانی نشست، مسیر سیستم و گزارش‌های خصوصی جایی در Issues یا Pull Requests ندارند.

Studio does not provide secure disk erasure, access control for a shared desktop, or protection against processes that already have access to the user's account. [Limitations](docs/LIMITATIONS.md)
