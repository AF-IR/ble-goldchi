/**
 * ⏰ GoldChi Scheduler — Google Apps Script
 * ------------------------------------------------------------
 * این اسکریپت هر ۱ ساعت سایت ربات را صدا می‌زند.
 * خود سایت با Upstash Redis بررسی می‌کند که آیا فاصله ارسال
 * (پیش‌فرض ۳۲ ساعت، قابل تنظیم از پنل ادمین) گذشته یا نه؛
 * اگر گذشته باشد پیام قیمت دلاری را به کانال @GoldChi می‌فرستد.
 *
 * 🛠 راه‌اندازی (یک‌بار):
 * 1) به https://script.google.com بروید و یک پروژه جدید بسازید.
 * 2) این کد را کامل جای‌گذاری کنید.
 * 3) تابع setupTrigger را یک‌بار Run کنید (اجازه دسترسی بدهید).
 * 4) تمام! هر ساعت بررسی می‌شود و هر ۳۲ ساعت پست می‌شود.
 */

var BASE_URL = 'https://ble-goldchi.vercel.app';
var CRON_TOKEN = 'GCX_2361bd77bc54f85c2fc87c5e03ec1dec';

function pingScheduler() {
  var url = BASE_URL + '/api/cron?token=' + encodeURIComponent(CRON_TOKEN);
  try {
    var res = UrlFetchApp.fetch(url, { muteHttpExceptions: true, followRedirects: true });
    Logger.log('status=%s body=%s', res.getResponseCode(), res.getContentText());
  } catch (e) {
    Logger.log('ERROR: ' + e);
  }
}

/** ارسال فوری (تستی) — دستی Run کنید */
function forcePost() {
  var url = BASE_URL + '/api/cron?force=1&token=' + encodeURIComponent(CRON_TOKEN);
  var res = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
  Logger.log('status=%s body=%s', res.getResponseCode(), res.getContentText());
}

/** یک‌بار اجرا کنید تا تریگر هر ۱ ساعت ساخته شود */
function setupTrigger() {
  var triggers = ScriptApp.getProjectTriggers();
  for (var i = 0; i < triggers.length; i++) {
    if (triggers[i].getHandlerFunction() === 'pingScheduler') {
      ScriptApp.deleteTrigger(triggers[i]);
    }
  }
  ScriptApp.newTrigger('pingScheduler').timeBased().everyHours(1).create();
  Logger.log('✅ Trigger created: every 1 hour');
}