# מבט כלכלי ובורסאי יומי (מבנה מודולרי ל-GitHub)

מערכת אוטומטית וקלה לתחזוקה שאוספת מדי בוקר חדשות כלכלה ממקורות מאושרים בלבד, מסננת פרסומות וכתבות ממומנות, מאמתת מספרי נייר ומפרסמת **דף נחיתה בעברית (RTL) מותאם גם לנייד** באמצעות GitHub Pages.

## מבנה הפרויקט

- `index.html` — דף הנחיתה המעוצב (טוען אוטומטית את `data/today.json` כשהוא מתארח ב-GitHub Pages).
- `config/sources.json` — רשימה לבנה של מקורות RSS (ישראל, חו״ל, נכסים לא סחירים, כתבים נבחרים) ומילות חסימה לפרסום.
- `config/funds_watchlist.json` — קבוצות המדדים להשוואה (`ת״א 90`, `S&P 500`, `ת״א 35/125`, `אג״ח`).
- `config/verified_securities.json` — מילון אימות רשמי למספרי נייר / ISIN / Ticker (הסקריפט לא ממציא מספרים!).
- `config/delivery.json` — כתובות מייל לשליחה, נושא המייל והגדרות סינון.
- `scripts/fetch_markets.py` — משיכת מדדים ושערים יומיים.
- `scripts/fetch_news.py` — איסוף RSS וחסימה קשיחה של פרסום מפורש.
- `scripts/analyze_llm.py` — סיכום בעברית וסימון `promo_flag="suspected"` לכתבות חשודות כממומנות (Gemini API).
- `scripts/verify_ids.py` — אימות מזהי נייר מול `config/verified_securities.json`.
- `scripts/send_email.py` — שליחת תקציר במייל לנמענים ב-`config/delivery.json`.
- `scripts/main.py` — המנצח שמריץ את כל השלבים ושומר `data/today.json` + ארכיון ב-`data/archive/`.
- `.github/workflows/daily.yml` — התזמון היומי (`cron`).

## הקמה מהירה (כ-10 דקות)

1. צור מאגר חדש ב-GitHub (לדוגמה `daily-economy-briefing`) והעלה לתוכו את כל הקבצים שבתיקייה זו.
2. היכנס ל-**Settings → Pages** והגדר פרסום מהענף `main` (תיקיית root `/`).
3. היכנס ל-**Settings → Secrets and variables → Actions** והוסף:
   - `GEMINI_API_KEY` — מפתח Gemini API (אופציונלי לשלב ראשון; בלעדיו המערכת מציגה כותרות פתוחות מהפידים).
   - לשליחת מייל (אופציונלי): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, והפעל `"send_email_enabled": true` ב-`config/delivery.json`.
4. עדכן את כתובת האתר ב-`config/delivery.json` (`site_url`) ואת שעת ההרצה ב-`.github/workflows/daily.yml` (`cron`).
5. היכנס ללשונית **Actions → Daily Economy Briefing → Run workflow** להרצת בדיקה ראשונה.

## הערות אבטחה ושקיפות

- ב-GitHub Pages בחשבון חינמי האתר **ציבורי** — אל תעלה נתונים אישיים של תיק ההשקעות שלך.
- הנתונים ההתחלתיים בתוך `index.html` הם להמחשת העיצוב בלבד עד להרצת ה-Workflow הראשון.
- המערכת אינה מהווה ייעוץ השקעות או שיווק השקעות.
