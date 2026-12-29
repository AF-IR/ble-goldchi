# -*- coding: utf-8 -*-
"""GoldChi Bale bot — Vercel serverless entry (webhook + cron + admin API)."""
import os
import json
import time
import secrets
import hashlib
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import goldchi_core as core
from routing import effective_path

BOT_TOKEN = os.environ.get("BALE_BOT_TOKEN", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "5107422630")
ADMIN_ID = os.environ.get("ADMIN_ID", "1231318374")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
CRON_TOKEN = os.environ.get("CRON_TOKEN", "")
UPSTASH_URL = os.environ.get("UPSTASH_REDIS_REST_URL", "")
UPSTASH_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

DEFAULT_INTERVAL = 115200  # 32 hours in seconds


def redis(*args):
    if not UPSTASH_URL or not UPSTASH_TOKEN:
        return None
    try:
        return core.redis_cmd(UPSTASH_URL, UPSTASH_TOKEN, *args)
    except Exception:
        return None


def log_event(kind, ok, detail=""):
    try:
        now = int(time.time())
        core.redis_pipeline(UPSTASH_URL, UPSTASH_TOKEN, [
            ["LPUSH", "goldchi:log", json.dumps(
                {"t": now, "kind": kind, "ok": bool(ok), "d": detail[:300]},
                ensure_ascii=False)],
            ["LTRIM", "goldchi:log", "0", "99"],
            ["INCR", "goldchi:count:" + kind],
            ["SET", "goldchi:last:" + kind, str(now)],
        ])
    except Exception:
        pass


def post_market_price(trigger="manual"):
    try:
        stats = core.fetch_stats()
        msg = core.build_market_message(stats)
        st, resp = core.bale_send(BOT_TOKEN, int(CHANNEL_ID), msg)
        ok = st == 200 and resp.get("ok")
        log_event("post:" + trigger, ok,
                  "" if ok else json.dumps(resp, ensure_ascii=False))
        return ok, resp
    except Exception as e:
        log_event("post:" + trigger, False, str(e))
        return False, {"ok": False, "error": str(e)}


def maybe_scheduled_post():
    """Called on webhook/cron hits; posts if interval elapsed (Upstash lock)."""
    interval = int(redis("GET", "goldchi:interval") or DEFAULT_INTERVAL)
    enabled = redis("GET", "goldchi:enabled")
    if enabled == "0":
        return
    last = int(redis("GET", "goldchi:last:auto") or 0)
    now = int(time.time())
    if now - last < interval:
        return
    got = redis("SET", "goldchi:lock", str(now), "NX", "EX", "120")
    if got != "OK":
        return
    ok, _ = post_market_price("auto")
    if ok:
        redis("SET", "goldchi:last:auto", str(now))


def session_token():
    return hashlib.sha256(("goldchi:" + ADMIN_PASSWORD).encode()).hexdigest()


ADMIN_PAGE = """<!DOCTYPE html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>پنل مدیریت گلدچی 🪙</title>
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;700;900&display=swap" rel="stylesheet">
<style>
:root{--bg:#0b0d10;--panel:rgba(255,255,255,.06);--line:rgba(255,255,255,.14);
--txt:#e9ecef;--mut:#9aa4b2;--acc:#f5c542;--acc2:#ffe08a;--ok:#3ddc97;--err:#f87171}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--txt);font-family:Vazirmatn,Tahoma,sans-serif;
min-height:100vh;background-image:radial-gradient(ellipse at 20% -10%,rgba(245,197,66,.15),transparent 50%),radial-gradient(ellipse at 90% 110%,rgba(245,197,66,.08),transparent 50%)}
.wrap{max-width:900px;margin:0 auto;padding:28px 16px}
h1{font-weight:900;font-size:26px;color:var(--acc)}
.sub{color:var(--mut);font-size:13px;margin:6px 0 22px}
.glass{background:var(--panel);backdrop-filter:blur(18px);border:1px solid var(--line);
border-radius:18px;padding:20px;margin-bottom:16px;box-shadow:0 18px 50px rgba(0,0,0,.35)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.stat .n{font-size:24px;font-weight:900;color:var(--acc2)}
.stat .l{color:var(--mut);font-size:12px;margin-top:4px}
button{font-family:inherit;background:linear-gradient(135deg,var(--acc),#d4a017);
color:#14100a;border:0;border-radius:12px;padding:11px 18px;font-weight:700;
font-size:14px;cursor:pointer;margin:4px 2px;transition:.2s}
button:hover{transform:translateY(-2px);box-shadow:0 8px 22px rgba(245,197,66,.3)}
button.ghost{background:transparent;color:var(--acc);border:1px solid var(--acc)}
input,select{font-family:inherit;background:rgba(255,255,255,.07);color:var(--txt);
border:1px solid var(--line);border-radius:12px;padding:11px 14px;font-size:14px;width:100%;margin:6px 0}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{padding:8px 6px;border-bottom:1px solid rgba(255,255,255,.07);text-align:right}
.ok{color:var(--ok)}.err{color:var(--err)}
#login{max-width:360px;margin:14vh auto}
.hide{display:none}
.badge{display:inline-block;padding:3px 10px;border-radius:20px;font-size:12px;
border:1px solid var(--line);color:var(--mut)}
pre{white-space:pre-wrap;background:rgba(0,0,0,.35);border:1px solid var(--line);
border-radius:12px;padding:14px;font-size:12px;line-height:1.9;max-height:420px;overflow:auto}
</style></head><body>
<div class="wrap">
<div id="login" class="glass">
<h1>🪙 گلدچی</h1><p class="sub">ورود به پنل مدیریت ربات</p>
<input type="password" id="pw" placeholder="رمز مدیریت" onkeydown="if(event.key==='Enter')login()">
<button onclick="login()">ورود 🔐</button>
<p id="lerr" class="err" style="font-size:13px;margin-top:8px"></p>
</div>
<div id="panel" class="hide">
<h1>🪙 پنل مدیریت گلدچی</h1>
<p class="sub">ربات قیمت دلاری ارز دیجیتال — کانال @GoldChi <span class="badge" id="health">…</span></p>
<div class="grid">
<div class="glass stat"><div class="n" id="sPosts">-</div><div class="l">📤 کل ارسال‌ها</div></div>
<div class="glass stat"><div class="n" id="sAuto">-</div><div class="l">⏰ ارسال زمان‌بندی‌شده</div></div>
<div class="glass stat"><div class="n" id="sLast">-</div><div class="l">🕒 آخرین ارسال</div></div>
<div class="glass stat"><div class="n" id="sInt">-</div><div class="l">⏱ فاصله ارسال (ساعت)</div></div>
</div>
<div class="glass">
<h3 style="margin-bottom:10px">⚙️ عملیات</h3>
<button onclick="act('post')">📤 ارسال فوری قیمت به کانال</button>
<button onclick="act('preview')" class="ghost">👁 پیش‌نمایش پیام</button>
<button onclick="act('toggle')" class="ghost" id="btnToggle">⏸ توقف/فعال‌سازی زمان‌بندی</button>
<button onclick="act('webhook')" class="ghost">🔗 تنظیم مجدد وبهوک</button>
<div style="display:flex;gap:8px;align-items:center;margin-top:10px">
<input type="number" id="interval" placeholder="فاصله ارسال به ساعت (مثلا 32)" style="max-width:260px">
<button onclick="setInterval_()">ثبت ⏱</button>
</div>
<p id="msg" style="font-size:13px;margin-top:8px;color:var(--acc2)"></p>
</div>
<div class="glass"><h3 style="margin-bottom:10px">👁 پیش‌نمایش پیام</h3><pre id="preview">برای دیدن پیش‌نمایش دکمه بالا را بزنید…</pre></div>
<div class="glass"><h3 style="margin-bottom:10px">📜 گزارش رویدادها</h3>
<table><thead><tr><th>زمان</th><th>نوع</th><th>وضعیت</th><th>جزئیات</th></tr></thead>
<tbody id="log"></tbody></table></div>
</div></div>
<script>
let PW='';
async function api(action,extra){
 const r=await fetch('/api/index?__path=/api/admin',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify(Object.assign({password:PW,action},extra||{}))});
 return r.json();
}
async function login(){
 PW=document.getElementById('pw').value;
 const d=await api('status');
 if(d.ok){document.getElementById('login').classList.add('hide');
  document.getElementById('panel').classList.remove('hide');render(d);loadLog();}
 else document.getElementById('lerr').textContent='رمز اشتباه است ❌';
}
function faTime(t){if(!t)return '—';return new Date(t*1000).toLocaleString('fa-IR',{timeZone:'Asia/Tehran'});}
function render(d){
 document.getElementById('sPosts').textContent=d.posts??'-';
 document.getElementById('sAuto').textContent=d.auto??'-';
 document.getElementById('sLast').textContent=faTime(d.last_post);
 document.getElementById('sInt').textContent=((d.interval||115200)/3600).toFixed(1).replace('.0','');
 document.getElementById('health').textContent=d.enabled==='0'?'⏸ زمان‌بندی متوقف':'✅ فعال';
 document.getElementById('interval').value=Math.round((d.interval||115200)/3600);
}
async function act(a){
 document.getElementById('msg').textContent='در حال انجام…';
 const d=await api(a);
 document.getElementById('msg').textContent=d.ok?('✅ انجام شد: '+(d.note||a)):'❌ خطا: '+(d.error||'');
 if(a==='preview'&&d.ok)document.getElementById('preview').textContent=d.text;
 const s=await api('status');if(s.ok)render(s);loadLog();
}
async function setInterval_(){
 const h=parseFloat(document.getElementById('interval').value||'32');
 const d=await api('interval',{minutes:Math.round(h*60)});
 document.getElementById('msg').textContent=d.ok?'✅ فاصله ارسال ثبت شد: '+h+' ساعت':'❌ خطا';
 const s=await api('status');if(s.ok)render(s);
}
async function loadLog(){
 const d=await api('log');if(!d.ok)return;
 document.getElementById('log').innerHTML=(d.items||[]).map(x=>
  `<tr><td>${faTime(x.t)}</td><td>${x.kind}</td><td class="${x.ok?'ok':'err'}">${x.ok?'✅':'❌'}</td><td>${(x.d||'').slice(0,80)}</td></tr>`).join('');
}
</script></body></html>"""


def admin_action(body):
    pw = body.get("password", "")
    if not ADMIN_PASSWORD or not secrets.compare_digest(str(pw), ADMIN_PASSWORD):
        return {"ok": False, "error": "unauthorized"}
    action = body.get("action", "")
    if action == "status":
        return {
            "ok": True,
            "posts": int(redis("GET", "goldchi:count:post:auto") or 0)
                     + int(redis("GET", "goldchi:count:post:manual") or 0)
                     + int(redis("GET", "goldchi:count:post:cron") or 0)
                     + int(redis("GET", "goldchi:count:post:admin") or 0),
            "auto": int(redis("GET", "goldchi:count:post:auto") or 0),
            "last_post": int(redis("GET", "goldchi:last:post:auto") or 0)
                         or int(redis("GET", "goldchi:last:post:manual") or 0)
                         or int(redis("GET", "goldchi:last:post:cron") or 0)
                         or int(redis("GET", "goldchi:last:post:admin") or 0),
            "interval": int(redis("GET", "goldchi:interval") or DEFAULT_INTERVAL),
            "enabled": redis("GET", "goldchi:enabled") or "1",
        }
    if action == "post":
        ok, resp = post_market_price("admin")
        return {"ok": ok, "note": "پیام قیمت ارسال شد", "resp": resp}
    if action == "preview":
        try:
            stats = core.fetch_stats()
            return {"ok": True, "text": core.build_market_message(stats)}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    if action == "interval":
        m = max(5, min(10080, int(body.get("minutes", 1920))))  # up to 7 days
        redis("SET", "goldchi:interval", str(m * 60))
        return {"ok": True}
    if action == "toggle":
        cur = redis("GET", "goldchi:enabled") or "1"
        redis("SET", "goldchi:enabled", "0" if cur == "1" else "1")
        return {"ok": True, "note": "وضعیت زمان‌بندی تغییر کرد"}
    if action == "log":
        raw = redis("LRANGE", "goldchi:log", "0", "29") or []
        items = []
        for r in raw:
            try:
                items.append(json.loads(r))
            except Exception:
                pass
        return {"ok": True, "items": items}
    if action == "webhook":
        return setup_webhook(body.get("base_url", ""))
    return {"ok": False, "error": "unknown action"}


def setup_webhook(base_url):
    if not base_url:
        return {"ok": False, "error": "base_url required"}
    url = base_url.rstrip("/") + "/api/webhook"
    payload = {"url": url}
    if WEBHOOK_SECRET:
        payload["secret_token"] = WEBHOOK_SECRET
    st, resp = core.bale_call(BOT_TOKEN, "setWebhook", payload)
    ok = st == 200 and resp.get("ok")
    log_event("webhook", ok, url)
    return {"ok": ok, "url": url, "resp": resp}


def handle_update(update):
    msg = update.get("message") or update.get("edited_message") or {}
    text = (msg.get("text") or "").strip()
    chat = msg.get("chat") or {}
    frm = msg.get("from") or {}
    chat_id = chat.get("id")
    user_id = str(frm.get("id", ""))
    if not chat_id or not text:
        return
    low = text.lower()
    if low in ("/start", "start"):
        core.bale_send(BOT_TOKEN, chat_id,
            "🪙 به ربات گلدچی خوش آمدید!\n\n"
            "📊 دستور /price — قیمت دلاری لحظه‌ای ارزهای دیجیتال\n"
            "ℹ️ دستور /help — راهنما\n\n"
            "📢 کانال ما: @GoldChi")
        return
    if low in ("/price", "/prices", "price", "قیمت"):
        try:
            stats = core.fetch_stats()
            core.bale_send(BOT_TOKEN, chat_id,
                           core.build_market_message(stats))
            log_event("cmd:price", True, user_id)
        except Exception as e:
            core.bale_send(BOT_TOKEN, chat_id,
                           "⚠️ خطا در دریافت قیمت. کمی بعد دوباره تلاش کنید.")
            log_event("cmd:price", False, str(e))
        return
    if low in ("/help", "help", "راهنما"):
        core.bale_send(BOT_TOKEN, chat_id,
            "ℹ️ راهنمای گلدچی\n\n"
            "/price 📊 قیمت دلاری ۸ ارز محبوب + تتر\n"
            "/id 🆔 نمایش شناسه چت\n\n"
            "📢 @GoldChi")
        return
    if low == "/id":
        core.bale_send(BOT_TOKEN, chat_id,
                       "🆔 شناسه شما: %s\n🆔 شناسه چت: %s" % (user_id, chat_id))
        return
    if user_id == str(ADMIN_ID):
        if low in ("/post", "/send"):
            ok, _ = post_market_price("manual")
            core.bale_send(BOT_TOKEN, chat_id,
                           "✅ پیام قیمت به کانال ارسال شد." if ok
                           else "❌ ارسال ناموفق بود.")
            return
        if low == "/status":
            last = redis("GET", "goldchi:last:post:auto") or "0"
            iv = redis("GET", "goldchi:interval") or str(DEFAULT_INTERVAL)
            en = redis("GET", "goldchi:enabled") or "1"
            core.bale_send(BOT_TOKEN, chat_id,
                "📊 وضعیت ربات\n⏱ فاصله: %s ساعت\n%s\n🕒 آخرین ارسال خودکار: %s"
                % (round(int(iv) / 3600, 1),
                   "✅ فعال" if en != "0" else "⏸ متوقف",
                   time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(last)))))
            return
        if low.startswith("/interval"):
            try:
                # /interval 32  → hours
                h = float(text.split()[1])
                m = max(5, min(10080, int(h * 60)))
                redis("SET", "goldchi:interval", str(m * 60))
                core.bale_send(BOT_TOKEN, chat_id,
                               "✅ فاصله ارسال: %s ساعت" % round(m / 60, 1))
            except Exception:
                core.bale_send(BOT_TOKEN, chat_id,
                               "فرمت: /interval 32  (به ساعت)")
            return


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj, ctype="application/json; charset=utf-8"):
        data = obj if isinstance(obj, bytes) else json.dumps(
            obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        path, q = effective_path(self.headers, self.path)
        if path in ("", "/api", "/api/index", "/admin", "/api/admin"):
            self._send(200, ADMIN_PAGE.encode("utf-8"),
                       "text/html; charset=utf-8")
            return
        if path == "/api/health":
            self._send(200, {"ok": True, "service": "ble-goldchi",
                             "time": int(time.time())})
            return
        if path == "/api/cron":
            tok = q.get("token", [""])[0]
            auth = self.headers.get("Authorization", "")
            is_vercel_cron = auth == "Bearer " + os.environ.get("CRON_SECRET", "\x00")
            if not (CRON_TOKEN and (tok == CRON_TOKEN or is_vercel_cron)):
                self._send(401, {"ok": False, "error": "unauthorized"})
                return
            force = q.get("force", ["0"])[0] == "1"
            if force:
                ok, resp = post_market_price("cron")
                if ok:
                    redis("SET", "goldchi:last:auto", str(int(time.time())))
                self._send(200, {"ok": ok, "posted": ok, "resp": resp})
                return
            before = int(redis("GET", "goldchi:last:post:auto") or 0)
            maybe_scheduled_post()
            after = int(redis("GET", "goldchi:last:post:auto") or 0)
            self._send(200, {"ok": True, "posted": after > before})
            return
        if path == "/api/setup":
            tok = q.get("token", [""])[0]
            if not (CRON_TOKEN and tok == CRON_TOKEN):
                self._send(401, {"ok": False})
                return
            host = self.headers.get("x-forwarded-host") or self.headers.get("Host", "")
            base = "https://" + host
            r = setup_webhook(base)
            core.bale_call(BOT_TOKEN, "deleteWebhook",
                           {"drop_pending_updates": True})
            r2 = setup_webhook(base)
            self._send(200, {"setup": r, "resetup": r2})
            return
        self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path, _q = effective_path(self.headers, self.path)
        if path == "/api/webhook":
            if WEBHOOK_SECRET:
                got = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
                if got != WEBHOOK_SECRET:
                    self._send(401, {"ok": False})
                    return
            update = self._body()
            try:
                handle_update(update)
            except Exception:
                log_event("webhook:err", False, traceback.format_exc()[-300:])
            try:
                maybe_scheduled_post()
            except Exception:
                pass
            self._send(200, {"ok": True})
            return
        if path == "/api/admin":
            try:
                self._send(200, admin_action(self._body()))
            except Exception as e:
                self._send(200, {"ok": False, "error": str(e)})
            return
        self._send(404, {"ok": False})