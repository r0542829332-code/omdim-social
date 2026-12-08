/**
 * מסר השעה – שליחת מסר יומי במייל לנרשמים
 * ----------------------------------------------------------
 * כל יום מוגרלת לכל נרשם שעה אקראית (07:00–21:59, שעון ישראל).
 * כשמגיעה השעה, נשלח לו במייל המסר של אותה דקה מהספר.
 * שולחים רק למי שסימן הסכמה בטופס ההרשמה, ולא למי שביקש הסרה.
 * כל מייל כולל קישור להסרה מהרשימה.
 *
 * הפעלה ראשונה: להריץ את הפונקציה setup פעם אחת ולאשר הרשאות.
 */

const CFG = {
  SHEET_ID: 'PUT_SHEET_ID_HERE',            // גיליון התשובות של טופס ההרשמה
  DATA_URL: 'https://r0542829332-code.github.io/omdim-social/meser/data.json',
  APP_URL: 'https://r0542829332-code.github.io/omdim-social/meser/',
  TZ: 'Asia/Jerusalem',
  FROM_HOUR: 7,                              // שעת התחלה (כולל)
  TO_HOUR: 21,                               // שעת סיום (כולל, עד 21:59)
  SENDER_NAME: 'מסר השעה – רם שמריהו מנשה',
  PAUSE_MS: 1500                             // הפסקה בין מיילים, כדי לא להעמיס על גוגל
};

/* ---------- הפעלה ---------- */

function setup() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('SECRET')) props.setProperty('SECRET', Utilities.getUuid());
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(10).create();
  tick();
  Logger.log('ההגדרה הושלמה. נרשמים פעילים: ' + activeRecipients_().length);
}

/* ---------- ריצה כל 10 דקות ---------- */

function tick() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(20000)) return;
  try {
    const props = PropertiesService.getScriptProperties();
    const today = Utilities.formatDate(new Date(), CFG.TZ, 'yyyy-MM-dd');
    let plan = JSON.parse(props.getProperty('PLAN') || '{}');
    if (plan.date !== today) plan = { date: today, items: {} };

    // הוספת נרשמים חדשים לתוכנית של היום (גם מי שנרשם באמצע היום)
    const nowMin = minutesNow_();
    activeRecipients_().forEach(r => {
      const key = r.email.toLowerCase();
      if (plan.items[key]) return;
      const lo = Math.max(CFG.FROM_HOUR * 60, nowMin + 1);
      const hi = CFG.TO_HOUR * 60 + 59;
      plan.items[key] = lo <= hi
        ? { m: lo + Math.floor(Math.random() * (hi - lo + 1)), sent: false, name: r.name }
        : { m: -1, sent: true, name: r.name };            // מאוחר מדי היום – יתחיל מחר
    });

    // שליחה למי שהגיע זמנו
    const unsub = getUnsub_();
    let data = null;
    for (const key in plan.items) {
      const it = plan.items[key];
      if (it.sent || it.m > nowMin) continue;
      if (unsub[key]) { it.sent = true; continue; }
      if (MailApp.getRemainingDailyQuota() < 1) { Logger.log('נגמרה מכסת המיילים היומית'); break; }
      data = data || loadData_();
      try {
        sendMessage_(key, it.name, it.m, data);
        it.sent = true;
      } catch (e) {
        Logger.log('שגיאה בשליחה ל-' + key + ': ' + e);
      }
      Utilities.sleep(CFG.PAUSE_MS);
    }
    props.setProperty('PLAN', JSON.stringify(plan));
  } finally {
    lock.releaseLock();
  }
}

/* ---------- נרשמים ---------- */

function activeRecipients_() {
  const sh = SpreadsheetApp.openById(CFG.SHEET_ID).getSheets()[0];
  const rows = sh.getDataRange().getValues();
  if (rows.length < 2) return [];
  const head = rows[0].map(String);
  const ci = re => head.findIndex(h => re.test(h));
  const cEmail = ci(/אימייל|דוא"?ל|mail/i);
  const cName = ci(/שם/);
  const cOk = ci(/אישור|מסכים|הסכמה/);
  if (cEmail < 0 || cOk < 0) return [];
  const unsub = getUnsub_();
  const seen = {};
  const out = [];
  rows.slice(1).forEach(r => {
    const email = String(r[cEmail] || '').trim();
    const ok = String(r[cOk] || '').trim() !== '';
    const key = email.toLowerCase();
    if (!email || !ok || unsub[key] || seen[key]) return;
    seen[key] = true;
    out.push({ email: email, name: cName >= 0 ? String(r[cName] || '').trim() : '' });
  });
  return out;
}

function getUnsub_() {
  return JSON.parse(PropertiesService.getScriptProperties().getProperty('UNSUB') || '{}');
}

/* ---------- תוכן המייל ---------- */

function loadData_() {
  const res = UrlFetchApp.fetch(CFG.DATA_URL, { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) throw new Error('לא נטענו המסרים: ' + res.getResponseCode());
  return JSON.parse(res.getContentText('UTF-8'));
}

function sendMessage_(email, name, min, data) {
  const h = Math.floor(min / 60), m = min % 60;
  const t = pad_(h) + ':' + pad_(m);
  const hour = data.hours[h];
  const msg = data.msgs[min];
  const first = (name || '').split(/\s+/)[0];
  const unsubUrl = unsubLink_(email);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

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
    '<div style="max-width:520px;margin:14px auto 0;color:#cfc8e6;font-size:12px;text-align:center;line-height:1.6">' +
    'קיבלת מייל זה כי נרשמת לאפליקציית מסר השעה ואישרת קבלת מסר יומי.<br>' +
    'שולח: רם שמריהו מנשה · r0542829332@gmail.com<br>' +
    '<a href="' + unsubUrl + '" style="color:#e8cf95">להסרה מרשימת המסר היומי</a> · אפשר גם להשיב למייל זה במילה "הסר"' +
    '</div></div>';

  const text = 'מסר השעה ' + t + ' – ' + hour.name + '\n\n' + msg +
    '\n\nלאפליקציה: ' + CFG.APP_URL + '\n\nלהסרה: ' + unsubUrl;

  MailApp.sendEmail({
    to: email,
    subject: '✦ מסר השעה ' + t + ' – ' + hour.name,
    body: text,
    htmlBody: html,
    name: CFG.SENDER_NAME
  });
}

/* ---------- הסרה מהרשימה (Web App) ---------- */

function token_(email) {
  const secret = PropertiesService.getScriptProperties().getProperty('SECRET');
  const sig = Utilities.computeHmacSha256Signature(email.toLowerCase(), secret);
  return Utilities.base64EncodeWebSafe(sig).slice(0, 22);
}

function unsubLink_(email) {
  const base = ScriptApp.getService().getUrl() || '';
  return base + '?u=' + encodeURIComponent(email.toLowerCase()) + '&t=' + token_(email);
}

function doGet(e) {
  const u = String((e && e.parameter.u) || '').toLowerCase();
  const t = String((e && e.parameter.t) || '');
  let msg;
  if (u && t && t === token_(u)) {
    const props = PropertiesService.getScriptProperties();
    const unsub = getUnsub_();
    unsub[u] = new Date().toISOString();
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

/* ---------- עזר ---------- */

function minutesNow_() {
  const s = Utilities.formatDate(new Date(), CFG.TZ, 'HH:mm').split(':');
  return Number(s[0]) * 60 + Number(s[1]);
}
function pad_(n) { return (n < 10 ? '0' : '') + n; }

/** בדיקה: שולח מסר אחד לבעל החשבון בלבד */
function testToMe() {
  const me = Session.getEffectiveUser().getEmail();
  sendMessage_(me, 'רם', minutesNow_(), loadData_());
  Logger.log('נשלח מייל בדיקה אל ' + me);
}
