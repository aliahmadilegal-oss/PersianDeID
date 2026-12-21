# راهنمای اجرا | Setup

## نصب نسخهٔ AI Desktop برای ویندوز x64

[راهنمای نصب RC5.1.2 و هش فایل](DESKTOP.md) را ببینید. نصاب به‌طور پیش‌فرض مدل‌ها را دانلود می‌کند. برای وارد کردن پوشه‌های مدل، گزینهٔ No را انتخاب کنید.

## بسته‌های پایهٔ RC5 بدون مدل

[راهنمای اجرای آزمایشی](../installer/START.md) و [روش ساخت و کنترل بسته](../installer/README.md) را ببینید. نسخهٔ نصب‌شده برای کاربر فعلی است. پیش از نصب مجدد پنجره را ببندید. برای حذف به بخش برنامه‌های نصب‌شدهٔ ویندوز بروید. بسته امضای دیجیتال ندارد. قبل از اجرا، SHA-256 فایل را با مقدار منتشرشده از منبع مورد اعتماد مقایسه کنید. ابزارهای حفاظتی سیستم را خاموش نکنید.

در هر دو نسخهٔ نصبی و قابل حمل، Python داخلی استفاده می‌شود. حالت پایه مدل لازم ندارد و در نصب، چیزی دانلود نمی‌شود. برای رابط برنامه به Edge یا Chrome نصب‌شده نیاز دارید. راه‌اندازی مدل‌های محلی و ابزارهای Bench در نسخهٔ سورس مستند شده‌اند.

## اجرای سورس در ویندوز

۱. [سورس](https://github.com/aliahmadilegal-oss/PersianDeID/archive/refs/heads/main.zip) را کامل استخراج کنید. فایل فرمان را از داخل ZIP اجرا نکنید. برای تکرار یک آزمایش، شناسهٔ کامیت را هم یادداشت کنید.

۲. Python 3.10 یا بالاتر و Edge یا Chrome لازم است. در PowerShell از ریشهٔ سورس می‌توانید نسخه را با `py -3 --version` ببینید. اگر لانچر py موجود نیست از `python --version` استفاده کنید.

۳. فایل `PersianDeID.cmd` را اجرا کنید. روش جایگزین برای بررسی خطاهای راه‌اندازی در همان پنجرهٔ فرمان:

```powershell
py -3 -B -E -m persiandeid --window
```

۴. برای بررسی پایه بدون باز کردن پنجره، `py -3 -B -E -S -m examples.review` را اجرا کنید. باید «تلفن: (حذف شده)، ماده ۲۱۹ قانون مدنی» ببینید. مثال، خروجی فارسی را با UTF-8 می‌نویسد. اگر خروجی را در فایل ذخیره کردید، آن را با همین کدگذاری باز کنید. اجرای عادی به نصب پکیج با pip نیاز ندارد.

۵. مثال راهنمای [صفحهٔ اصلی](../README.md) را امتحان کنید. اگر PDF ساخته نشد، یکسان بودن پیش‌نمایش با خروجی Word و دسترسی به LibreOffice یا مرورگر سازگار را بررسی کنید. از غیرفعال کردن ابزارهای حفاظتی سیستم خودداری کنید.

## Developer checkout

Run the following from the checkout root. The baseline source tree supplies pypdf and typing_extensions in `vendor/`. No environment is created on first launch. Set up the [optional NER environment](../models/README.md) separately. The Windows launcher checks a local `.venv-ner` before trying the system launcher.

```sh
python -B -E -m persiandeid
python -B -E -S -m unittest discover -s tests
python -B -E -S tests/check_form.py
python -B -E -S tests/check_kinship.py
python -B -E -S tests/word_console.py
```

For JavaScript checks, use Node with Blob support and make `python3` (Windows: `py -3`) available. No npm dependencies are required.

```sh
node tests/test_flow.cjs
node tests/test_walker.cjs
```

Optional integration checks use python-docx 1.2.0 for `python -B tests/integration_word.py` and LibreOffice for the real PDF export test. Without LibreOffice that test is skipped. Tkinter is only needed for the optional annotation window.

## Wheel for development

Build in a clean checkout using Python with pip, setuptools 77+ and wheel already available:

```sh
python -m pip wheel --no-deps --no-index --no-build-isolation --wheel-dir dist .
```

Install in a new environment with an approved local wheelhouse containing matching pypdf and typing_extensions builds. Replace WHEELHOUSE with the path to that directory.

```sh
python -m pip install --no-index --find-links WHEELHOUSE dist/persiandeid-0.11.0rc5-py3-none-any.whl
```

The wheel contains Python code and UI assets. It does not include an interpreter or the checkout's tests and vendored dependencies. For the offline source workflow keep the checkout intact.
