/**
 * ============================================================================
 *  מסר השעה – שליחת מסר יומי במייל לנרשמים
 *  Google Apps Script  ·  בעלים: רם שמריהו מנשה
 * ============================================================================
 *
 *  מה הסקריפט עושה
 *  ---------------
 *  (שני מצבים – ראו CFG.MODE: 'group' = מסר אחד ביום לכולם דרך קבוצת גוגל,
 *   'personal' = מייל אישי לכל נרשם בשעה אקראית משלו. התיאור למטה הוא של המצב האישי.)
 *  1. קורא את גיליון התשובות של טופס ההרשמה לאפליקציה "מסר השעה".
 *  2. כל יום מגריל לכל נרשם שעה אקראית בין 07:00 ל-21:59 (שעון ישראל).
 *  3. כשמגיעה השעה שהוגרלה, שולח לנרשם במייל את המסר של אותה דקה מהספר.
 *  4. שולח רק למי שסימן הסכמה בטופס, ולא שולח למי שביקש הסרה.
 *  5. בכל מייל יש קישור הסרה. לחיצה עליו מסירה את הנרשם מיד ולתמיד.
 *  6. מנהל שתי לשוניות מעקב בגיליון:
 *       • "מעקב נרשמים" – מתי כל גולש נרשם, האם אישר, סטטוס, תאריך הסרה,
 *                          כמה מיילים קיבל ומתי האחרון.
 *       • "יומן שליחות" – שורה לכל מייל שנשלח (או נכשל), עם תאריך ושעה.
 *
 *  איך זה רץ
 *  ---------
 *  • טריגר זמן מפעיל את הפונקציה tick() כל 10 דקות, בענן של גוגל.
 *    לא צריך שהמחשב יהיה דלוק.
 *  • המסרים נטענים מהקובץ data.json באתר האפליקציה בגיטהב,
 *    כך שהם תמיד זהים למה שמופיע באפליקציה.
 *
 *  הפעלה ראשונה (פעם אחת)
 *  ----------------------
 *  1. להדביק את מזהה הגיליון ב-CFG.SHEET_ID למטה.
 *  2. להריץ את setup() ולאשר את ההרשאות שגוגל מבקש.
 *  3. לפרסם את הסקריפט כ-Web App (Deploy → New deployment → Web app,
 *     Execute as: Me, Who has access: Anyone) – זה קישור ההסרה.
 *  4. להריץ testToMe() כדי לקבל מייל בדיקה לעצמך.
 *
 *  כללים שהסקריפט שומר עליהם
 *  -------------------------
 *  • חוק הספאם: שולחים רק למי שאישר; בכל מייל פרטי השולח וקישור הסרה;
 *    המייל כולל תוכן בלבד (בלי קישור קנייה), ולכן אינו מסומן "פרסומת".
 *  • מגבלות גוגל: הפסקה של 1.5 שניות בין מיילים, ועצירה כשנגמרת
 *    מכסת השליחה היומית (בערך 100 מיילים ביום בחשבון רגיל).
 *  • מניעת כפילויות: מנעול (LockService) מונע שתי ריצות במקביל,
 *    וכל נרשם מקבל לכל היותר מייל אחד ביום.
 *
 *  איפה נשמר המידע
 *  ---------------
 *  • Script Properties (הגדרות הסקריפט):
 *      SECRET – מפתח סודי לחתימת קישורי ההסרה (נוצר אוטומטית).
 *      PLAN   – התוכנית של היום: לכל נרשם השעה שהוגרלה והאם נשלח.
 *      UNSUB  – רשימת מי שהוסר, עם תאריך ההסרה.
 *  • הגיליון – תשובות הטופס + לשוניות המעקב.
 * ============================================================================
 */


/* ============================================================================
 *  הגדרות – זה המקום היחיד שצריך לשנות
 * ========================================================================== */

const CFG = {
  SHEET_ID: '1cm9n6KXQi43FWfwzoKxfu5gaLJbhRDF7vOpNTw7YKkk',                // מזהה גיליון התשובות של טופס ההרשמה
  DATA_URL: 'https://r0542829332-code.github.io/omdim-social/meser/data.json',
  APP_URL:  'https://r0542829332-code.github.io/omdim-social/meser/',
  // כתובת קישור ההסרה הציבורית (ה-Web App שפורסם). חשוב: לא להשתמש בכתובת /dev – היא עובדת רק לבעלים.
  UNSUB_URL: 'https://script.google.com/macros/s/AKfycbxC2cnYl_M2Fnj2z3SmmOLgYd7UlmAIOabplzi8pVtsnrrRNiI0IUKAU3CwknGmKfqD/exec',
  TZ: 'Asia/Jerusalem',                         // אזור הזמן לכל החישובים
  FROM_HOUR: 7,                                 // השעה המוקדמת ביותר לשליחה (כולל)
  TO_HOUR: 21,                                  // השעה המאוחרת ביותר (כולל, עד 21:59)
  SENDER_NAME: 'מסר השעה – רם שמריהו מנשה',     // שם השולח שהנמען רואה
  SENDER_EMAIL: 'r0542829332@gmail.com',        // מוצג בתחתית המייל (חובה לפי חוק)
  PAUSE_MS: 1500,                               // הפסקה בין מיילים
  // מצב שליחה:
  //   'group'    – מסר אחד ביום לכולם, דרך קבוצת גוגל (בלי מגבלת 100 נמענים; גוגל מנהל הסרה)
  //   'personal' – מייל אישי לכל נרשם בשעה אקראית משלו (עד ~100 נרשמים ביום)
  MODE: 'group',
  GROUP_EMAIL: 'meser-hashaa-yomi@googlegroups.com',
  GROUP_URL: 'https://groups.google.com/g/meser-hashaa-yomi',
  TAB_PEOPLE: 'מעקב נרשמים',                    // שם לשונית מעקב הנרשמים
  TAB_LOG: 'יומן שליחות'                        // שם לשונית יומן השליחות
};


/* ============================================================================
 *  הפעלה ראשונה
 * ========================================================================== */

/**
 * מכין את הכול: מפתח סודי, טריגר כל 10 דקות, ולשוניות המעקב.
 * להריץ פעם אחת. הרצה נוספת בטוחה – היא מוחקת טריגרים ישנים ויוצרת מחדש.
 */
function setup() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('SECRET')) props.setProperty('SECRET', Utilities.getUuid());

  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(10).create();

  ensureTabs_();
  tick();
  Logger.log('ההגדרה הושלמה. נרשמים פעילים: ' + readRegistrations_().filter(r => r.active).length);
}


/* ============================================================================
 *  הריצה הקבועה – כל 10 דקות
 * ========================================================================== */

/**
 * 1. בונה (או ממשיך) את תוכנית היום: שעה אקראית לכל נרשם פעיל.
 * 2. שולח את המסר לכל מי שהגיעה השעה שלו ועוד לא קיבל היום.
 * 3. מעדכן את לשונית "מעקב נרשמים".
 */
function tick() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(20000)) return;              // ריצה אחרת כבר פועלת
  try {
    const props = PropertiesService.getScriptProperties();
    const today = Utilities.formatDate(new Date(), CFG.TZ, 'yyyy-MM-dd');
    const nowMin = minutesNow_();
    const regs = readRegistrations_();

    // --- תוכנית היום ---
    let plan = JSON.parse(props.getProperty('PLAN') || '{}');
    if (plan.date !== today) plan = { date: today, items: {} };

    regs.filter(r => r.active).forEach(r => {
      if (plan.items[r.key]) return;             // כבר יש לו שעה להיום
      const lo = Math.max(CFG.FROM_HOUR * 60, nowMin + 1);
      const hi = CFG.TO_HOUR * 60 + 59;
      plan.items[r.key] = lo <= hi
        ? { m: lo + Math.floor(Math.random() * (hi - lo + 1)), sent: false, name: r.name, email: r.email }
        : { m: -1, sent: true, name: r.name, email: r.email };   // נרשם מאוחר מדי – מתחיל מחר
    });

    // --- מצב קבוצה: מסר אחד ביום לכל חברי הקבוצה ---
    if (CFG.MODE === 'group') {
      if (!plan.group) {
        const lo = Math.max(CFG.FROM_HOUR * 60, nowMin + 1), hi = CFG.TO_HOUR * 60 + 59;
        plan.group = lo <= hi ? { m: lo + Math.floor(Math.random() * (hi - lo + 1)), sent: false }
                              : { m: -1, sent: true };
      }
      if (!plan.group.sent && plan.group.m <= nowMin && MailApp.getRemainingDailyQuota() > 0) {
        const data = loadData_();
        try {
          sendGroup_(plan.group.m, data);
          plan.group.sent = true;
          logSend_(CFG.GROUP_EMAIL, plan.group.m, data, 'נשלח לקבוצה');
        } catch (e) {
          logSend_(CFG.GROUP_EMAIL, plan.group.m, data, 'שגיאה: ' + e.message);
        }
      }
      props.setProperty('PLAN', JSON.stringify(plan));
      updatePeopleTab_(regs, plan);
      return;
    }

    // --- מצב אישי: שליחה למי שהגיע זמנו ---
    const unsub = getUnsub_();
    let data = null;
    for (const key in plan.items) {
      const it = plan.items[key];
      if (it.sent || it.m > nowMin) continue;
      if (unsub[key]) { it.sent = true; continue; }          // הוסר בינתיים
      if (MailApp.getRemainingDailyQuota() < 1) {
        Logger.log('נגמרה מכסת המיילים היומית – ממשיכים מחר');
        break;
      }
      data = data || loadData_();
      try {
        sendMessage_(it.email || key, it.name, it.m, data);
        it.sent = true;
        logSend_(it.email || key, it.m, data, 'נשלח');
      } catch (e) {
        logSend_(it.email || key, it.m, data, 'שגיאה: ' + e.message);
      }
      Utilities.sleep(CFG.PAUSE_MS);
    }
    props.setProperty('PLAN', JSON.stringify(plan));

    // --- עדכון לשונית מעקב הנרשמים ---
    updatePeopleTab_(regs, plan);
  } finally {
    lock.releaseLock();
  }
}


/* ============================================================================
 *  קריאת הנרשמים מתשובות הטופס
 * ========================================================================== */

/**
 * מחזיר רשימת נרשמים (בלי כפילויות לפי מייל), עם:
 *   email, key (מייל באותיות קטנות), name,
 *   registered (תאריך ושעת ההרשמה הראשונה מתוך חותמת הזמן של הטופס),
 *   consent (האם סימן הסכמה), unsubAt (תאריך הסרה, אם הוסר),
 *   active (מקבל מיילים: אישר ולא הוסר).
 */
function readRegistrations_() {
  const sh = SpreadsheetApp.openById(CFG.SHEET_ID).getSheets()[0];   // הלשונית הראשונה = תשובות הטופס
  const rows = sh.getDataRange().getValues();
  if (rows.length < 2) return [];

  const head = rows[0].map(String);
  const col = re => head.findIndex(h => re.test(h));
  const cTime  = col(/חותמת זמן|timestamp/i);
  const cEmail = col(/אימייל|דוא"?ל|mail/i);
  const cName  = col(/שם/);
  const cOk    = col(/אישור|מסכים|הסכמה/);
  if (cEmail < 0) return [];

  const unsub = getUnsub_();
  const byKey = {};
  rows.slice(1).forEach(r => {
    const email = String(r[cEmail] || '').trim();
    if (!email) return;
    const key = email.toLowerCase();
    const consent = cOk >= 0 && String(r[cOk] || '').trim() !== '';
    const when = cTime >= 0 && r[cTime] instanceof Date ? r[cTime] : null;
    const prev = byKey[key];
    if (!prev) {
      byKey[key] = { email, key, name: cName >= 0 ? String(r[cName] || '').trim() : '',
                     registered: when, consent };
    } else {
      // אותו גולש נרשם שוב: שומרים את תאריך ההרשמה הראשון, ומעדכנים הסכמה ושם
      if (when && (!prev.registered || when < prev.registered)) prev.registered = when;
      prev.consent = prev.consent || consent;
      if (cName >= 0 && r[cName]) prev.name = String(r[cName]).trim();
    }
  });

  return Object.values(byKey).map(p => {
    p.unsubAt = unsub[p.key] || '';
    p.active = p.consent && !p.unsubAt;
    return p;
  });
}

/** רשימת מי שהוסר: { מייל: תאריך הסרה } */
function getUnsub_() {
  return JSON.parse(PropertiesService.getScriptProperties().getProperty('UNSUB') || '{}');
}


/* ============================================================================
 *  לשוניות המעקב בגיליון
 * ========================================================================== */

/** יוצר את לשוניות המעקב אם הן חסרות, עם שורת כותרות */
function ensureTabs_() {
  const ss = SpreadsheetApp.openById(CFG.SHEET_ID);
  const tabs = [
    [CFG.TAB_PEOPLE, ['אימייל', 'שם', 'נרשם בתאריך', 'אישר קבלת מסר', 'סטטוס',
                      'תאריך הסרה', 'מיילים שנשלחו', 'מייל אחרון נשלח', 'השעה שהוגרלה להיום']],
    [CFG.TAB_LOG,    ['תאריך', 'שעת שליחה', 'אימייל', 'שעת המסר', 'שם השעה', 'תוצאה']]
  ];
  tabs.forEach(([name, head]) => {
    let sh = ss.getSheetByName(name);
    if (!sh) sh = ss.insertSheet(name);
    if (sh.getLastRow() === 0) {
      sh.appendRow(head);
      sh.getRange(1, 1, 1, head.length).setFontWeight('bold').setBackground('#f1e6d2');
      sh.setFrozenRows(1);
      sh.setRightToLeft(true);
    }
  });
}

/** מוסיף שורה ליומן השליחות */
function logSend_(email, min, data, result) {
  ensureTabs_();
  const now = new Date();
  const h = Math.floor(min / 60);
  SpreadsheetApp.openById(CFG.SHEET_ID).getSheetByName(CFG.TAB_LOG).appendRow([
    Utilities.formatDate(now, CFG.TZ, 'dd/MM/yyyy'),
    Utilities.formatDate(now, CFG.TZ, 'HH:mm'),
    email,
    pad_(h) + ':' + pad_(min % 60),
    data && data.hours[h] ? data.hours[h].name : '',
    result
  ]);
}

/**
 * כותב מחדש את לשונית "מעקב נרשמים": שורה לכל גולש, ממוינת לפי תאריך הרשמה
 * (החדשים למעלה). מספר המיילים נספר מתוך יומן השליחות.
 */
function updatePeopleTab_(regs, plan) {
  ensureTabs_();
  const ss = SpreadsheetApp.openById(CFG.SHEET_ID);

  // ספירת מיילים מתוך היומן
  const log = ss.getSheetByName(CFG.TAB_LOG).getDataRange().getValues().slice(1);
  const count = {}, last = {};
  log.forEach(r => {
    if (String(r[5]) !== 'נשלח') return;
    const k = String(r[2]).toLowerCase();
    count[k] = (count[k] || 0) + 1;
    last[k] = r[0] + ' ' + r[1];
  });

  const fmt = d => d ? Utilities.formatDate(d, CFG.TZ, 'dd/MM/yyyy HH:mm') : '';
  const rows = regs
    .sort((a, b) => (b.registered || 0) - (a.registered || 0))
    .map(p => {
      const it = plan.items[p.key];
      const today = it && it.m >= 0 ? pad_(Math.floor(it.m / 60)) + ':' + pad_(it.m % 60) + (it.sent ? ' (נשלח)' : '') : '';
      return [
        p.email,
        p.name,
        fmt(p.registered),
        p.consent ? 'כן' : 'לא',
        p.unsubAt ? 'הוסר' : (p.consent ? 'פעיל' : 'לא אישר'),
        p.unsubAt ? Utilities.formatDate(new Date(p.unsubAt), CFG.TZ, 'dd/MM/yyyy HH:mm') : '',
        count[p.key] || 0,
        last[p.key] || '',
        today
      ];
    });

  const sh = ss.getSheetByName(CFG.TAB_PEOPLE);
  if (sh.getLastRow() > 1) sh.getRange(2, 1, sh.getLastRow() - 1, 9).clearContent();
  if (rows.length) sh.getRange(2, 1, rows.length, 9).setValues(rows);
}


/* ============================================================================
 *  תוכן המייל
 * ========================================================================== */

/** טוען את 1,440 המסרים ואת שמות השעות מהאתר */
function loadData_() {
  const res = UrlFetchApp.fetch(CFG.DATA_URL, { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) throw new Error('לא נטענו המסרים: ' + res.getResponseCode());
  return JSON.parse(res.getContentText('UTF-8'));
}

/**
 * שולח מייל אחד: המסר של הדקה min.
 * בתחתית כל מייל (קבוע, בכל מייל): פרטי השולח וקישור הסרה אישי.
 */
function sendMessage_(email, name, min, data) {
  const h = Math.floor(min / 60), m = min % 60;
  const t = pad_(h) + ':' + pad_(m);
  const hour = data.hours[h];
  const msg = data.msgs[min];
  const first = (name || '').split(/\s+/)[0];
  const unsubUrl = unsubLink_(email);
  const esc = s => String(s).replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const html =
    '<div dir="rtl" style="background:#1b1d55;padding:28px 12px;font-family:Arial,sans-serif">' +
      '<div style="max-width:520px;margin:0 auto;background:#fbf8f2;border:2px solid #c9a35c;border-radius:6px;padding:28px 22px;text-align:center;color:#1f2a3a">' +
        '<div style="color:#8a6a3c;font-size:18px;letter-spacing:6px">✦ ❖ ✦</div>' +
        '<div style="font-size:15px;color:#5c5547;margin-top:6px">' + (first ? 'שלום ' + esc(first) + ', ' : '') + 'המסר שלך לשעה</div>' +
        '<div style="font-size:52px;font-weight:bold;color:#1f2a3a;direction:ltr;margin:6px 0">' + t + '</div>' +
        '<div style="display:inline-block;background:#f1e6d2;border-radius:999px;padding:6px 16px;font-size:15px">' + esc(hour.name) + '</div>' +
        '<div style="width:160px;height:1px;background:#8a6a3c;margin:20px auto"></div>' +
        '<div style="font-size:22px;line-height:1.6;font-family:Georgia,serif">' + esc(msg) + '</div>' +
        '<div style="margin-top:26px"><a href="' + CFG.APP_URL + '" style="background:#1f2a3a;color:#fbf8f2;text-decoration:none;padding:12px 24px;border-radius:999px;font-size:16px;display:inline-block">למסר של הרגע הזה באפליקציה</a></div>' +
        '<div style="font-size:13px;color:#5c5547;margin-top:22px">מתוך הספר "מסר השעה" – 1,440 ניצוצות של אור קבלי</div>' +
      '</div>' +
      // ---- תחתית קבועה: פרטי שולח + קישור הסרה (מופיע בכל מייל) ----
      '<div style="max-width:520px;margin:14px auto 0;color:#cfc8e6;font-size:12px;text-align:center;line-height:1.7">' +
        'קיבלת מייל זה כי נרשמת לאפליקציית מסר השעה ואישרת קבלת מסר יומי.<br>' +
        'שולח: רם שמריהו מנשה · ' + CFG.SENDER_EMAIL + '<br>' +
        '<a href="' + unsubUrl + '" style="color:#e8cf95;font-weight:bold">להסרה מרשימת המסר היומי – לחצו כאן</a><br>' +
        'אפשר גם להשיב למייל זה במילה "הסר".' +
      '</div>' +
    '</div>';

  const text =
    'מסר השעה ' + t + ' – ' + hour.name + '\n\n' + msg +
    '\n\nלאפליקציה: ' + CFG.APP_URL +
    '\n\n---\nקיבלת מייל זה כי נרשמת לאפליקציית מסר השעה ואישרת קבלת מסר יומי.' +
    '\nשולח: רם שמריהו מנשה · ' + CFG.SENDER_EMAIL +
    '\nלהסרה מהרשימה: ' + unsubUrl + '\n(או השיבו למייל במילה "הסר")';

  MailApp.sendEmail({
    to: email,
    subject: '✦ מסר השעה ' + t + ' – ' + hour.name,
    body: text,
    htmlBody: html,
    name: CFG.SENDER_NAME
  });
}


/**
 * מצב קבוצה: שולח את המסר של הדקה min לכתובת קבוצת הגוגל.
 * גוגל מעביר אותו לכל החברים ומוסיף בתחתית קישור עזיבה (הסרה) משלו.
 * תשובות למייל מגיעות אליך (replyTo), לא לכל הקבוצה.
 */
function sendGroup_(min, data) {
  const h = Math.floor(min / 60), t = pad_(h) + ':' + pad_(min % 60);
  const hour = data.hours[h], msg = data.msgs[min];
  const esc = s => String(s).replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const html =
    '<div dir="rtl" style="background:#1b1d55;padding:28px 12px;font-family:Arial,sans-serif">' +
      '<div style="max-width:520px;margin:0 auto;background:#fbf8f2;border:2px solid #c9a35c;border-radius:6px;padding:28px 22px;text-align:center;color:#1f2a3a">' +
        '<div style="color:#8a6a3c;font-size:18px;letter-spacing:6px">✦ ❖ ✦</div>' +
        '<div style="font-size:15px;color:#5c5547;margin-top:6px">המסר היומי שלך – לשעה</div>' +
        '<div style="font-size:52px;font-weight:bold;color:#1f2a3a;direction:ltr;margin:6px 0">' + t + '</div>' +
        '<div style="display:inline-block;background:#f1e6d2;border-radius:999px;padding:6px 16px;font-size:15px">' + esc(hour.name) + '</div>' +
        '<div style="width:160px;height:1px;background:#8a6a3c;margin:20px auto"></div>' +
        '<div style="font-size:22px;line-height:1.6;font-family:Georgia,serif">' + esc(msg) + '</div>' +
        '<div style="margin-top:26px"><a href="' + CFG.APP_URL + '" style="background:#1f2a3a;color:#fbf8f2;text-decoration:none;padding:12px 24px;border-radius:999px;font-size:16px;display:inline-block">למסר של הרגע הזה באפליקציה</a></div>' +
        '<div style="font-size:13px;color:#5c5547;margin-top:22px">מתוך הספר "מסר השעה" – 1,440 ניצוצות של אור קבלי</div>' +
      '</div>' +
      '<div style="max-width:520px;margin:14px auto 0;color:#cfc8e6;font-size:12px;text-align:center;line-height:1.7">' +
        'קיבלת מייל זה כי הצטרפת לרשימת המסר היומי של אפליקציית מסר השעה.<br>' +
        'שולח: רם שמריהו מנשה · ' + CFG.SENDER_EMAIL + '<br>' +
        'להסרה: קישור העזיבה שגוגל מוסיף בתחתית מייל זה, או השיבו למייל במילה "הסר".' +
      '</div>' +
    '</div>';
  const text = 'מסר השעה ' + t + ' – ' + hour.name + '\n\n' + msg + '\n\nלאפליקציה: ' + CFG.APP_URL +
    '\n\n---\nקיבלת מייל זה כי הצטרפת לרשימת המסר היומי של אפליקציית מסר השעה.\nשולח: רם שמריהו מנשה · ' + CFG.SENDER_EMAIL +
    '\nלהסרה: קישור העזיבה בתחתית המייל, או השיבו במילה "הסר".';
  MailApp.sendEmail({ to: CFG.GROUP_EMAIL, replyTo: CFG.SENDER_EMAIL, subject: '✦ מסר השעה ' + t + ' – ' + hour.name,
                      body: text, htmlBody: html, name: CFG.SENDER_NAME });
}


/* ============================================================================
 *  הסרה מהרשימה – Web App
 * ========================================================================== */

/** חתימה אישית לכל מייל, כדי שאי אפשר יהיה להסיר מישהו אחר */
function token_(email) {
  const secret = PropertiesService.getScriptProperties().getProperty('SECRET');
  const sig = Utilities.computeHmacSha256Signature(email.toLowerCase(), secret);
  return Utilities.base64EncodeWebSafe(sig).slice(0, 22);
}

/** קישור ההסרה האישי של נמען */
function unsubLink_(email) {
  const base = CFG.UNSUB_URL || '';
  if (!/\/exec$/.test(base)) throw new Error('חסרה כתובת הסרה ציבורית (CFG.UNSUB_URL) – לא שולחים');
  return base + '?u=' + encodeURIComponent(email.toLowerCase()) + '&t=' + token_(email);
}

/**
 * הדף שנפתח כשלוחצים על קישור ההסרה.
 * רושם את הנמען ברשימת ההסרה עם תאריך ושעה, ומאשר לו שהוסר.
 */
function doGet(e) {
  const u = String((e && e.parameter.u) || '').toLowerCase();
  const t = String((e && e.parameter.t) || '');
  let msg;
  if (u && t && t === token_(u)) {
    const props = PropertiesService.getScriptProperties();
    const unsub = getUnsub_();
    if (!unsub[u]) unsub[u] = new Date().toISOString();
    props.setProperty('UNSUB', JSON.stringify(unsub));
    msg = 'הוסרת מרשימת המסר היומי. לא יישלחו אליך מיילים נוספים.';
  } else {
    msg = 'הקישור אינו תקין. אפשר להשיב למייל במילה "הסר" ונסיר אותך.';
  }
  return HtmlService.createHtmlOutput(
    '<div dir="rtl" style="font-family:Arial,sans-serif;text-align:center;padding:40px;color:#1f2a3a">' +
    '<h2>מסר השעה</h2><p style="font-size:18px">' + msg + '</p></div>'
  ).setTitle('מסר השעה – הסרה');
}

/**
 * הסרה ידנית – למי שהשיב "הסר" במייל.
 * לשנות את הכתובת ולהריץ פעם אחת.
 */
function removeManually() {
  const email = 'someone@example.com';
  const unsub = getUnsub_();
  unsub[email.toLowerCase()] = new Date().toISOString();
  PropertiesService.getScriptProperties().setProperty('UNSUB', JSON.stringify(unsub));
  Logger.log('הוסר: ' + email);
}


/* ============================================================================
 *  עזר ובדיקה
 * ========================================================================== */

/** הדקה הנוכחית ביממה (0–1439) לפי שעון ישראל */
function minutesNow_() {
  const s = Utilities.formatDate(new Date(), CFG.TZ, 'HH:mm').split(':');
  return Number(s[0]) * 60 + Number(s[1]);
}

/** מספר דו-ספרתי: 5 → "05" */
function pad_(n) { return (n < 10 ? '0' : '') + n; }

/** בדיקה: שולח מסר אחד לבעל החשבון בלבד, ורושם אותו ביומן */
function testToMe() {
  const me = Session.getEffectiveUser().getEmail();
  const data = loadData_();
  const min = minutesNow_();
  sendMessage_(me, 'רם', min, data);
  logSend_(me, min, data, 'נשלח (בדיקה)');
  Logger.log('נשלח מייל בדיקה אל ' + me);
}

/** בדיקה: שולח עכשיו מסר אחד לקבוצה (לכל החברים), ורושם ביומן */
function testGroupNow() {
  const data = loadData_();
  const min = minutesNow_();
  sendGroup_(min, data);
  logSend_(CFG.GROUP_EMAIL, min, data, 'נשלח לקבוצה (בדיקה)');
  Logger.log('נשלח מסר בדיקה לקבוצה ' + CFG.GROUP_EMAIL);
}
