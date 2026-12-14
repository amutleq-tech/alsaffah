# منصة السفاح للمزادات (Al-Saffah Auctions) - الخادم البرمجي (Backend API)

نظام خادم متكامل مبني بـ **Python FastAPI** لإدارة منصة المزادات الحية (سيارات، أرقام لوحات مميزة، بضائع ومعدات) مع محفظة تأمين للمزايدين.

## الملفات المرفقة
- `main.py`: الخادم الرئيسي وقاعدة البيانات ونقاط النهاية (REST API).
- `requirements.txt`: المكتبات المطلوبة للتشغيل محلياً أو على السحابة.

## التشغيل المحلي
1. تثبيت المكتبات:
   ```bash
   pip install -r requirements.txt
   ```
2. تشغيل الخادم:
   ```bash
   uvicorn main:app --reload --port 8000
   ```
3. فتح التوثيق التفاعلي لاختبار جميع نقاط البرمجة مباشرة من المتصفح:
   `http://127.0.0.1:8000/docs`

## النشر على GitHub و Render
1. ارفع ملفات `main.py` و `requirements.txt` إلى مستودعك في **GitHub**.
2. في **Render** اختر **New Web Service** واربطه بالمستودع.
3. اجعل أمر التشغيل (Start Command):
   ```bash
   uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
4. أضف متغير البيئة `ADMIN_KEY` بكلمة المرور السرية الخاصة بلوحة الإدارة (الافتراضي: `alsaffah-admin-2026`).
