# روش و داده‌های آزمون نسخهٔ ۰٫۱۱

- [Microsoft Presidio Analyzer](https://presidio.dataprivacystack.org/analyzer/) نقش قرائن اطراف در ارزیابی پیشنهادها را توضیح می‌دهد. در PersianDeID این ایده با تحلیل مستقل عنوان، ردیف، پهنای سلول و حد توقف در فرم فارسی اجرا شده است.
- [Text Anonymization Benchmark](https://github.com/NorskRegnesentral/text-anonymization-benchmark) برای طراحی سنجشِ رخدادها و توجه به تکرار اشاره‌ها مطالعه شد. امتیازهای PersianDeID شمارش کلمات و عبارت‌های علامت‌خورده در آزمون‌های داخلی است. هیچ‌یک از اعداد، نتیجهٔ اجرای بنچمارک TAB نیست.
- چند نام کوچک در داده‌های ساختگی از [مثال‌های فارسی Faker](https://faker.readthedocs.io/en/latest/locales/fa_IR.html) انتخاب شد. [مجوز پروژه](https://github.com/joke2k/faker/blob/master/LICENSE.txt) از نوع MIT است. نام‌ها صرفاً برای آزمون به کار رفته‌اند. کد، پایگاه داده یا بستهٔ Faker همراه برنامه توزیع نمی‌شود.
- [QomSSLab/Anonymized_Cases](https://huggingface.co/datasets/QomSSLab/Anonymized_Cases) برای استفاده نیاز به پذیرش شرایط دسترسی داشت. هیچ رأی، فایل، وزن یا داده‌ای از این مجموعه به پروژه اضافه نشد.

چیدمان دو جدول از گزارش ساختار بدون متن بازسازی شد. محتوای آزمایشی ساختگی است. سند خصوصی، فهرست اسامی استخراج‌شده و تصویر کاربر در این بسته قرار ندارند. برنامه برای این قابلیت به هیچ‌یک از وب‌سایت‌های بالا متصل نمی‌شود. مجوزهای وابستگی‌های قبلی در THIRD_PARTY_NOTICES.md و پوشه‌های مربوط آمده‌اند.
