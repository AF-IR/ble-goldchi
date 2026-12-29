# 🪙 ble-goldchi — ربات قیمت گلدچی (Bale + Vercel)

ربات پیام‌رسان **بله** برای ارسال قیمت لحظه‌ای ارزهای دیجیتال از **نوبیتکس** به کانال [@GoldChi](https://ble.ir/GoldChi) با واترمارک ثابت و دکمه‌های شیشه‌ای (inline) + پنل مدیریت گرافیکی تحت وب.

## ✨ امکانات
- 📊 قیمت ۸ ارز محبوب (BTC, ETH, BNB, SOL, XRP, DOGE, TRX, LTC) — تومان + تتر + درصد تغییر روزانه
- 🕒 تاریخ شمسی و ساعت تهران در پیام
- 📢 واترمارک ثابت انتهای همه پیام‌ها + دکمه‌های لینک عضویت
- ⏰ ارسال زمان‌بندی‌شده (پیش‌فرض هر ۹۰ دقیقه، قابل تغییر از پنل یا دستور `/interval`)
- 🖥 پنل ادمین گرافیکی در `/` یا `/admin` (رمز سمت سرور در متغیر محیطی)
- 🧠 حافظه Upstash Redis (لاگ، شمارنده، فاصله ارسال، قفل ضد ارسال تکراری)
- 🤖 دستورات: `/start` `/price` `/help` `/id` و ادمین: `/post` `/status` `/interval 90`

## 🚀 استقرار روی Vercel
متغیرهای محیطی (Environment Variables):

| Key | توضیح |
|---|---|
| `BALE_BOT_TOKEN` | توکن ربات بله |
| `CHANNEL_ID` | شناسه کانال (5107422630) |
| `ADMIN_ID` | شناسه ادمین (1231318374) |
| `ADMIN_PASSWORD` | رمز پنل وب |
| `CRON_TOKEN` | توکن رندوم برای فراخوانی زمان‌بندی |
| `WEBHOOK_SECRET` | سکرت وبهوک (اختیاری ولی توصیه‌شده) |
| `UPSTASH_REDIS_REST_URL` | آدرس REST آپستش |
| `UPSTASH_REDIS_REST_TOKEN` | توکن REST آپستش |
| `NOBITEX_API_KEY` / `NOBITEX_SECRET_KEY` | کلیدهای نوبیتکس (فعلا فقط endpoint عمومی لازم است) |

### مسیرها
- `POST /api/webhook` — وبهوک بله
- `GET /api/cron?token=...` — بررسی زمان‌بندی (اگر فاصله گذشته باشد پست می‌کند)
- `GET /api/cron?token=...&force=1` — ارسال فوری
- `GET /api/setup?token=...` — تنظیم خودکار وبهوک روی دامنه فعلی
- `GET /api/health` — سلامت
- `GET /` — پنل ادمین

## ⏰ زمان‌بندی
دو لایه:
1. **Vercel Cron** (پلن Hobby روزانه) — `vercel.json`
2. **Google Apps Script** (`google-apps-script.gs`) — هر ۱۵ دقیقه `/api/cron` را صدا می‌زند؛ خود سایت با Redis تصمیم می‌گیرد که فاصله ارسال گذشته یا نه. (روش اصلی برای فاصله ۹۰ دقیقه‌ای)

## 🧪 تست محلی
```bash
python3 -c "import goldchi_core as g; print(g.build_market_message(g.fetch_stats()))"
```

بدون هیچ dependency خارجی — فقط stdlib پایتون. ✅