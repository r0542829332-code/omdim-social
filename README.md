# עומדים על הרגליים – פרסום אוטומטי לפייסבוק ולאינסטגרם

המערכת רצה ב-GitHub Actions, בחינם ובלי מחשב או דפדפן פתוחים.
פעם ביום היא בודקת את הפרקים בתוכנית שלך בספוטיפיי. לכל פרק שעוד לא פורסם (עד 2 פרקים ביום) היא:
1. יוצרת סרטון אנכי באורך 45 שניות: הכריכה, גל קול, כותרת בעברית וקטע מהפרק.
2. כותבת כיתוב בעברית בעזרת Gemini, עם קישור לספוטיפיי והאשטגים.
3. מפרסמת אותו כסרטון בעמוד הפייסבוק וכ-Reel באינסטגרם.

בפיד יש כבר 52 פרקים, ולכן בחודש הראשון המערכת תפרסם פרק אחר פרק לפי הסדר.

**עלות: 0 ₪.** המערכת משתמשת בגרסאות החינמיות של GitHub Actions, של Meta Graph API ושל Gemini.

---

## הגדרה חד-פעמית (כ-30–40 דקות)

### שלב 1: הפעלת פיד RSS בספוטיפיי ✅ (בוצע ב-27.11)
כתובת הפיד שלך: `https://anchor.fm/s/f5558ea8/podcast/rss`

1. נכנסים ל-Spotify for Creators ← **Settings** ← **Availability**.
2. ליד **RSS Distribution** לוחצים **Turn on**. ההפעלה גם מפיצה את התוכנית לאפליקציות פודקאסט נוספות, למשל Apple Podcasts ו-Amazon.
3. מעתיקים את כתובת ה-RSS שמופיעה שם. היא נראית בערך כך: `https://anchor.fm/s/xxxxxxx/podcast/rss`.

### שלב 2: חשבונות Meta
1. **עמוד פייסבוק:** דרוש עמוד (Page) ולא פרופיל אישי, כי ה-API של פייסבוק לא מאפשר לפרסם אוטומטית בפרופיל אישי. אם אין לך עמוד, פותחים אחד בשם "עומדים על הרגליים".
2. **חשבון אינסטגרם מקצועי:** באפליקציית אינסטגרם נכנסים להגדרות ← סוג חשבון ← עוברים לחשבון **Creator** או **Business**. אחר כך **מקשרים אותו לעמוד הפייסבוק**.
3. **אפליקציית מפתחים:** נכנסים ל-https://developers.facebook.com ← My Apps ← **Create App**.
   - סוג: **Other** ← **Business**.
   - מוסיפים את המוצרים **Facebook Login for Business** ו-**Instagram** (Instagram API with Facebook Login).
   - האפליקציה יכולה להישאר במצב Development, כי אתה מפרסם רק לחשבונות שלך ולא צריך אישור מ-Meta.
4. **הפקת טוקן קבוע:**
   - פותחים את https://developers.facebook.com/tools/explorer ובוחרים את האפליקציה.
   - Permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish`, `business_management`.
   - לוחצים **Generate Access Token** ומאשרים.
   - פותחים את https://developers.facebook.com/tools/debug/accesstoken, מדביקים את הטוקן ולוחצים **Extend Access Token**. כך מקבלים טוקן ארוך טווח.
   - חוזרים ל-Explorer עם הטוקן הארוך ומריצים: `me/accounts`. בתשובה, ליד העמוד שלך מופיעים `id`, שהוא **FB_PAGE_ID**, ו-`access_token`, שהוא **FB_PAGE_TOKEN**. טוקן עמוד שנוצר מטוקן ארוך טווח לא פג.
   - מריצים: `{FB_PAGE_ID}?fields=instagram_business_account`. ה-`id` שחוזר הוא **IG_USER_ID**.

### שלב 3: GitHub
1. פותחים חשבון ב-https://github.com, אם עוד אין לך.
2. יוצרים מאגר חדש (**New repository**), למשל `omdim-social`, מסוג **Public**. מאגר ציבורי מקבל דקות ריצה ללא הגבלה, והסרטונים צריכים כתובת ציבורית בשביל אינסטגרם. הטוקנים לא נחשפים, כי הם נשמרים כ-Secrets מוצפנים.
3. מעלים את כל הקבצים מהתיקייה הזו: **Add file** ← **Upload files**. את התיקייה `.github` צריך להעלות גם כן. אם היא לא מופיעה, גוררים אותה מה-Finder.
4. נכנסים ל-**Settings** ← **Secrets and variables** ← **Actions**:
   - בלשונית **Secrets** ← **New repository secret** מוסיפים:
     - `GEMINI_API_KEY`: מפתח ה-Gemini שלך מ-Google AI Studio.
     - `FB_PAGE_ID`
     - `FB_PAGE_TOKEN`
     - `IG_USER_ID`
   - בלשונית **Variables** ← **New repository variable** מוסיפים:
     - `FEED_URL`: `https://anchor.fm/s/f5558ea8/podcast/rss`
     - `MAX_PER_RUN`: `2` (כמה פרקים לפרסם ביום).
5. **Settings** ← **Actions** ← **General** ← Workflow permissions ← מסמנים **Read and write permissions** ← Save.

### שלב 4: בדיקה ראשונה
1. **Actions** ← "פרסום פרקים לפייסבוק ואינסטגרם" ← **Run workflow**. בשדה mode כותבים `make` (בדיקה בלבד, בלי פרסום).
2. בסוף הריצה מורידים מ-**Artifacts** את `out`, שבו נמצאים הסרטון והכיתוב, ובודקים שהם נראים טוב.
3. מריצים שוב, הפעם עם `publish`. מכאן והלאה המערכת רצה לבד כל יום בשעה 18:17 (שעון ישראל, בחורף).

---

## שינויים נפוצים
- **שעת הפרסום:** בקובץ `.github/workflows/post.yml`, בשורה `cron`. השעה כתובה לפי UTC, כלומר שעתיים פחות משעון ישראל בחורף.
- **כמות ביום:** המשתנה `MAX_PER_RUN`.
- **סגנון הכיתוב:** בקובץ `post.py`, בפונקציה `caption_for`.
- **אורך הקטע בסרטון:** המשתנה `CLIP_SECONDS` (ברירת המחדל: 45 שניות; אינסטגרם מקבל עד 90).

## אם משהו נכשל
GitHub שולח מייל כשריצה נכשלת, ובלשונית **Actions** אפשר לראות את השגיאה המלאה.
- `OAuthException`: הטוקן לא תקין או שחסרה הרשאה. חוזרים לשלב 2.4.
- `Instagram processing error`: אינסטגרם לא הצליח להוריד את הסרטון. בודקים שהמאגר ציבורי.
