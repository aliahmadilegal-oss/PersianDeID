# Optional offline NER | مدل‌های محلی

نسخهٔ پایه بدون مدل کار می‌کند. وزن و محیط اجرای مدل را جدا و فقط از منبع قابل اعتماد تهیه کنید. پوشهٔ مدل‌ها را با متغیر محیطی `PERSIANDEID_MODELS` مشخص کنید. این مسیر باید به پوشهٔ والد دو زیردایرکتوری جدول اشاره کند. در نسخهٔ سورس مسیر پیش‌فرض همین پوشه است.

| Directory | HooshvareLab repository | Required revision |
| --- | --- | --- |
| peyma | HooshvareLab/bert-fa-base-uncased-ner-peyma | 8b7b63371aa8f1fdad62c0f82d462a22b91b37ab |
| combined | HooshvareLab/bert-base-parsbert-ner-uncased | 3d87e20bbca18f8d8d9d545cacd198aee69371fd |

Each local model directory needs its config, tokenizer, weights and a `persiandeid_model_revision.json` file with keys `repo` and `revision` equal to the corresponding row. RC4 marker filenames remain readable. The marker is a provenance check, not a signature. Keep weights outside Git. The union mode needs both models. No model is downloaded by Studio.

The optional [CPU dependency list](requirements-ner.txt) records an earlier environment. The private migration tests use model doubles. Real inference, dependencies and weights need independent validation before release. See [notices](../THIRD_PARTY_NOTICES.md).
