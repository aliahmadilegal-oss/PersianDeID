# PersianDeID Studio AI Desktop · Windows x64 Public Release

[یادداشت انتشار · Release notes](RELEASE-RC5.1.2.md) · [Download RC5.1.2](https://github.com/aliahmadilegal-oss/PersianDeID/releases/download/v0.11.0-rc.5.1.2/PersianDeID-AI-RC5.1.2-Desktop-x64.exe) · [Code signing policy](CODE_SIGNING.md) · [Source and build](../installer/desktop/README.md) · [Privacy](../PRIVACY.md) · [Limitations](LIMITATIONS.md)

## نصب و اولین اجرا

- نسخهٔ عمومی برای ویندوز ۱۰ و ۱۱ با معماری x64 طراحی شده است. نصب موفق روی یک سیستم ویندوز ۱۱ گزارش شده است. به WebView2 Runtime، نسخهٔ ۴٫۷٫۲ یا بالاتر ‎.NET Framework و حدود ۴ گیگابایت فضای آزاد نیاز دارید. Python همراه برنامه است.
- نام فایل نصب `PersianDeID-AI-RC5.1.2-Desktop-x64.exe` است. حجم دقیق آن ۱۹۲٬۴۶۶٬۲۸۴ بایت است. فایل امضای دیجیتال ندارد. پیش از اجرا هش را بررسی کنید. اگر ویندوز هشدار داد، محافظت را غیرفعال نکنید.
- با انتخاب پیش‌فرض **Yes**، نصب‌کننده دو مدل را از Hugging Face می‌گیرد. حجم دریافت تا حدود ۱٬۳۰۵ مگابایت است. اگر ارتباط قطع شد، با Retry یا اجرای دوبارهٔ نصب، ادامهٔ دریافت را امتحان کنید. سرور باید از ادامهٔ دانلود پشتیبانی کند.
- برای نصب آفلاین **No** را بزنید و ابتدا پوشهٔ کامل Peyma و بعد Combined را انتخاب کنید. نام و نسخهٔ دقیق فایل‌ها در [فهرست مدل‌ها](../installer/desktop/spec.json) آمده است.
- در پایان می‌توانید تیک میانبر دسکتاپ و اجرای برنامه را تغییر دهید و Finish را بزنید. مدل‌ها پس از نصب روی رایانه اجرا می‌شوند. تحلیل نخست ممکن است بیشتر زمان ببرد. PDF ممکن است به LibreOffice یا Edge یا Chrome در پس‌زمینه نیاز داشته باشد.
- ابتدا با متن ساختگی امتحان کنید. هر ۲۲ فیلد استاندارد فعال است و گزینهٔ «همهٔ اعداد» جداگانه خاموش است. حالت پیش‌فرض نسخهٔ AI قواعد و هر دو مدل محلی است. برای تغییر، تنظیمات را باز کنید. تصمیم‌های مشکوک، عنوان‌ها، جدول‌ها و هر فایل خروجی را قبل از اشتراک‌گذاری بررسی کنید.
- برای حذف، از قسمت Apps ویندوز همان نسخه را انتخاب کنید. گزارش فنی نصب در `%TEMP%\PersianDeID-Setup-5.1.2.log` است. لاگ خام، مسیرها و اسناد واقعی را در گزارش عمومی نفرستید.

## English quick start

Use Windows x64 with WebView2 Runtime, .NET Framework 4.7.2 or later and 4 GB free. Verify the unsigned installer before launch. Leave **Yes** selected for a resumable model download (up to 1.31 GB), or use **No** and select the complete, matching Peyma and Combined directories in that order. The installer includes Python and the CPU runtime. It tests the models locally with synthetic text. Finish offers shortcut and launch choices.

The AI build defaults to rules and both models, with 22 standard fields enabled. Faster configurations are available in Settings. Output needs human review, including layout, indirect identifiers and hidden content. Scanned images are outside scope. PDF export can use LibreOffice or Edge/Chrome headlessly. No accuracy percentage is claimed.

## SHA-256

```text
fc9a803273dc2079572dde4ef8ddaf6c78c06f50156dc20b91eabedb0a35d421  PersianDeID-AI-RC5.1.2-Desktop-x64.exe
```

```powershell
Get-FileHash -Algorithm SHA256 .\PersianDeID-AI-RC5.1.2-Desktop-x64.exe
```

A reported Windows 11 installation resumed Peyma from a partial file and reused a complete Combined model. The installed weights matched their reference hashes. This is a limited pilot, not a clean-machine or accuracy certification.
