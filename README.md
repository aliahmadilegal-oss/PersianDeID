# <img src="persiandeid/studio/assets/persiandeid.svg" width="58" height="58" align="absmiddle" alt=""> PersianDeID

**هویت‌زدایی اسناد حقوقی فارسی** · [English](README.en.md) · [راهنمای اجرا](docs/INSTALL.md) · [روش ارزیابی](docs/BENCHMARK.md) · [محدودیت‌ها](docs/LIMITATIONS.md)

**PersianDeID Studio AI Desktop · RC5.1.2 · بتای عمومی**

[دانلود نصاب ویندوز x64، حدود ۱۹۲ مگابایت](https://github.com/aliahmadilegal-oss/PersianDeID/releases/download/v0.11.0-rc.5.1.2/PersianDeID-AI-RC5.1.2-Desktop-x64.exe) · [صفحهٔ انتشار](https://github.com/aliahmadilegal-oss/PersianDeID/releases/tag/v0.11.0-rc.5.1.2) · [راهنمای نصب و بررسی فایل](docs/DESKTOP.md) · [دریافت سورس](https://github.com/aliahmadilegal-oss/PersianDeID/archive/refs/heads/main.zip)

PersianDeID Studio روی رایانهٔ شما مواردی مثل نام اشخاص، شمارهٔ تماس و شناسه‌های پرونده را برای بازبینی پیشنهاد می‌کند. می‌توانید هر پیشنهاد را جداگانه بپذیرید یا رد کنید، پیش‌نویس را اصلاح کنید و از آن Word و PDF بگیرید. نسخهٔ پایه به مدل یا کلید API نیاز ندارد.

> خروجی همیشه به بررسی انسانی نیاز دارد. موفقیت در ذخیرهٔ فایل به معنی حذف تمام نشانه‌های هویت نیست. برای اولین اجرا فقط از نمونهٔ ساختگی استفاده کنید.

نصاب این نسخه امضای دیجیتال ندارد. [سیاست امضای کد | Code signing policy](docs/CODE_SIGNING.md) · [استناد به همین نسخه](CITATION.cff)

## شروع با ویندوز

۱. در ویندوز x64، فایل `PersianDeID-AI-RC5.1.2-Desktop-x64.exe` (حدود ۱۹۲ مگابایت) را پیش از اجرا با هش راهنما تطبیق دهید. برای اجرای برنامه به WebView2 نیاز دارید. برای دریافت دو مدل محلی (حدود ۱٫۳۱ گیگابایت) **Yes** و برای معرفی پوشه‌های مدل **No** را انتخاب کنید. Python همراه نصاب است. حالت پیش‌فرض از قواعد و هر دو مدل استفاده می‌کند.

اگر نسخهٔ پایه را از [سورس](docs/INSTALL.md) اجرا می‌کنید، به Python نسخهٔ ۳٫۱۰ یا بالاتر و Edge یا Chrome نیاز دارید. فایل `PersianDeID.cmd` را از پوشهٔ استخراج‌شده باز کنید. در این حالت مدل لازم نیست.

۲. «ورود متن» را بزنید و جملهٔ ساختگی زیر را وارد کنید.

> تلفن: ۰۹۱۲۳۴۵۶۷۸۹، ماده ۲۱۹ قانون مدنی

۳. «شروع» را بزنید. انتظار داریم شماره با «(حذف شده)» جایگزین شود و «ماده ۲۱۹ قانون مدنی» باقی بماند. در شروع هر نشست هر ۲۲ فیلد فعال‌اند. از «انتخاب فیلدها» تیک هر مورد غیرضروری را بردارید. انتخاب تأییدشده برای سندهای جدید همان نشست می‌ماند. «همهٔ اعداد» گزینه‌ای جدا و در ابتدا خاموش است.

۴. پیشنهادها را بررسی کنید. پیش‌نویس و فایل ذخیره‌شده را جداگانه با اصل مقایسه کنید. در سندهای جدولی، ردیف‌ها و خانه‌های مجاور را هم ببینید.

## برای توسعه‌دهندگان

در ریشهٔ مخزن با Python 3.10+ اجرا کنید. وابستگی‌های پایه در پوشهٔ vendor موجود است.

```sh
python -B -E -m persiandeid
python -B -E -S -m examples.review
python -B -E -S -m unittest discover -s tests
```

| بخش | وظیفه |
| --- | --- |
| [Core](persiandeid/core) | استخراج و نرمال‌سازی متن، قواعد شناسایی و تحلیل بافت حقوقی |
| [Studio](persiandeid/studio) | رابط فارسی، تصمیم‌گیری برای هر سند و ساخت خروجی |
| [Bench](persiandeid/bench) | ارزیابی محلی با فهرست مجاز و برچسب‌گذاری مستقل |
| [Tests](tests) | آزمون‌های ساختگی قابل تکرار |
| [Installer](installer/README.md) | ساخت و آزمون بستهٔ ویندوز با Python همراه |
| [Models](models) | تنظیم مدل‌های اختیاری بدون توزیع وزن‌ها |

[معماری](docs/ARCHITECTURE.md) · [حریم خصوصی](PRIVACY.md) · [گزارش امنیتی](SECURITY.md) · [مشارکت](CONTRIBUTING.md) · [تغییرات](CHANGELOG.md) · [استناد](CITATION.cff)

**علی احمدی** · کد اصلی تحت [Apache-2.0](LICENSE) · [اطلاعات اجزای ثالث](THIRD_PARTY_NOTICES.md)
