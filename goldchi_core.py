# -*- coding: utf-8 -*-
"""GoldChi core: prices, message formatting, Bale API, Upstash Redis helpers."""
import json
import time
import urllib.request
import urllib.parse
import urllib.error
import datetime

NOBITEX = "https://apiv2.nobitex.ir"
BALE = "https://tapi.bale.ai"
UA = "TraderBot/GoldChi-1.0.0"
LINE = "━" * 22
TZ_IR = datetime.timezone(datetime.timedelta(hours=3, minutes=30))

COINS = [
    ("btc",  "₿",  "بیت‌کوین",   "BTC"),
    ("eth",  "💠", "اتریوم",     "ETH"),
    ("bnb",  "🔶", "بایننس‌کوین", "BNB"),
    ("sol",  "◎",  "سولانا",     "SOL"),
    ("xrp",  "✖️", "ریپل",       "XRP"),
    ("doge", "🐕", "دوج‌کوین",   "DOGE"),
    ("trx",  "🔺", "ترون",       "TRX"),
    ("ltc",  "🥈", "لایت‌کوین",  "LTC"),
]
SRC = ",".join(c[0] for c in COINS)

WATERMARK_TEXT = (
    "\n" + LINE + "\n"
    "📢 قیمت جهانی رو از دست نده گلد چی\n"
    "🔗 ble.ir/join/HaifASLDFZ\n"
    "🔗 @GoldChi\n"
    + LINE
)


def http_json(url, method="GET", headers=None, data=None, timeout=20):
    hdr = {"User-Agent": UA}
    if headers:
        hdr.update(headers)
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        hdr["Content-Type"] = "application/json"
    req = urllib.request.Request(url, method=method, headers=hdr)
    try:
        with urllib.request.urlopen(req, body, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {"ok": False}
    except Exception as e:
        return 0, {"ok": False, "error": str(e)}


# ---------------- Nobitex ----------------
def fetch_stats():
    url = NOBITEX + "/market/stats?" + urllib.parse.urlencode(
        {"srcCurrency": SRC, "dstCurrency": "rls,usdt"})
    st, d = http_json(url)
    if st != 200 or d.get("status") != "ok":
        raise RuntimeError("nobitex stats failed: %s %s" % (st, d))
    return d["stats"]


def _toman(rls_str):
    """Rials string -> toman int."""
    return int(round(float(rls_str) / 10.0))


def _fmt_toman(v):
    return "{:,}".format(v).replace(",", "٬")


def _fmt_usdt(v):
    v = float(v)
    if v >= 1000:
        return "{:,.2f}".format(v)
    if v >= 1:
        return "{:.3f}".format(v).rstrip("0").rstrip(".")
    return "{:.5f}".format(v).rstrip("0").rstrip(".")


def _change_emoji(c):
    c = float(c)
    if c > 0:
        return "🟢 ▲ +"
    if c < 0:
        return "🔴 ▼ "
    return "⚪️ ▬ "


def build_market_message(stats):
    now = datetime.datetime.now(TZ_IR)
    jy, jm, jd = gregorian_to_jalali(now.year, now.month, now.day)
    fa_months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
                 "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
    date_s = "%d %s %d" % (jd, fa_months[jm - 1], jy)
    time_s = now.strftime("%H:%M")

    head = (LINE + "\n"
            "🪙 وضعیت بازار ارز دیجیتال | گلدچی 🪙\n"
            "🗓 %s  ⏰ %s (تهران)\n"
            "📡 منبع: نوبیتکس\n" % (date_s, time_s) + LINE + "\n\n")
    rows = []
    for key, emoji, fa, sym in COINS:
        r = stats.get(key + "-rls")
        u = stats.get(key + "-usdt")
        if not r:
            continue
        toman = _fmt_toman(_toman(r["latest"]))
        ch = r.get("dayChange", "0")
        line1 = "%s %s (%s)" % (emoji, fa, sym)
        line2 = "💵 %s تومان" % toman
        parts = ["%s%s%%" % (_change_emoji(ch), ch)]
        if u:
            parts.append("🌍 $%s" % _fmt_usdt(u["latest"]))
        rows.append(line1 + "\n" + line2 + "\n" + "  ".join(parts))
    body = "\n\n".join(rows)
    foot = "\n\n" + LINE + "\n📊 قیمت‌ها لحظه‌ای از صرافی نوبیتکس | تومان"
    return head + body + foot + WATERMARK_TEXT


def build_watermark_keyboard():
    return {"inline_keyboard": [
        [{"text": "🔗 عضویت در گلدچی", "url": "https://ble.ir/join/HaifASLDFZ"}],
        [{"text": "📢 کانال گلدچی", "url": "https://ble.ir/GoldChi"}],
    ]}


# ---------------- Bale ----------------
def bale_call(token, method, payload=None):
    url = "%s/bot%s/%s" % (BALE, token, method)
    return http_json(url, method="POST" if payload is not None else "GET",
                     data=payload if payload is not None else None)


def bale_send(token, chat_id, text, keyboard=True):
    payload = {"chat_id": chat_id, "text": text}
    if keyboard:
        payload["reply_markup"] = build_watermark_keyboard()
    return bale_call(token, "sendMessage", payload)


# ---------------- Upstash ----------------
def redis_cmd(url, token, *args):
    st, d = http_json(url, method="POST",
                      headers={"Authorization": "Bearer " + token},
                      data=list(args))
    return d.get("result")


def redis_pipeline(url, token, cmds):
    st, d = http_json(url + "/pipeline", method="POST",
                      headers={"Authorization": "Bearer " + token},
                      data=cmds)
    return d


# ---------------- Jalali ----------------
def gregorian_to_jalali(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy - 1600
    gm2 = gm - 1
    gd2 = gd - 1
    g_day_no = (365 * gy2 + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400)
    g_day_no += g_d_m[gm2]
    if gm2 > 1 and ((gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)):
        g_day_no += 1
    g_day_no += gd2
    j_day_no = g_day_no - 79
    j_np = j_day_no // 12053
    j_day_no %= 12053
    jy = 979 + 33 * j_np + 4 * (j_day_no // 1461)
    j_day_no %= 1461
    if j_day_no >= 366:
        jy += (j_day_no - 1) // 365
        j_day_no = (j_day_no - 1) % 365
    if j_day_no < 186:
        jm = 1 + j_day_no // 31
        jd = 1 + j_day_no % 31
    else:
        jm = 7 + (j_day_no - 186) // 30
        jd = 1 + (j_day_no - 186) % 30
    return jy, jm, jd