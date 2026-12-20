import os
import re
import json
import time
import random
import string
import asyncio
import logging
import ast
import operator
import threading
from datetime import datetime
from typing import Dict, Any, List
from urllib.parse import quote, parse_qs, urlparse
from urllib.request import urlopen, Request
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.helpers import escape_markdown
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

try:
    from google import genai
    HAS_AI = True
except ImportError:
    HAS_AI = False

BOT_NAME = "XENONbottur-v10 // CYBER-OS"
BOT_TOKEN = os.getenv("BOT_TOKEN", "BURAYA_YENI_BOTFATHER_TOKENINI_YAZ").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "8112587073"))
PORT = int(os.getenv("PORT", "10000"))
DATA_FILE = "xenonbottur_v8_db.json"

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(BOT_NAME)

ai_client = genai.Client(api_key=GEMINI_API_KEY) if (HAS_AI and GEMINI_API_KEY) else None

def load_db() -> Dict[str, Any]:
    default_db = {
        "users": {
            str(OWNER_ID): {
                "name": "Owner811",
                "username": "owner811",
                "xp": 2500,
                "level": 26,
                "vip_until": 9999999999,
                "last_daily": 0,
                "title": "👑 Owner811"
            }
        },
        "admins": [OWNER_ID],
        "vip_keys": {},
        "tickets": [],
        "giveaway": {"id": 1, "prize": "24 Saat VIP Uyelik", "participants": []}
    }
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in default_db.items():
                    data.setdefault(k, v)
                return data
        except Exception as e:
            logger.error(f"DB okuma hatasi: {e}")
    return default_db

def save_db(db: Dict[str, Any]) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=4)

db = load_db()
user_states: Dict[int, str] = {}

def get_user(uid: str, name: str = "Kullanici") -> Dict[str, Any]:
    if uid not in db["users"]:
        db["users"][uid] = {
            "name": "Owner811" if uid == str(OWNER_ID) else name,
            "username": "",
            "xp": 2500 if uid == str(OWNER_ID) else 100,
            "level": 26 if uid == str(OWNER_ID) else 2,
            "vip_until": 9999999999 if uid == str(OWNER_ID) else 0,
            "last_daily": 0,
            "title": "👑 Owner811" if uid == str(OWNER_ID) else "Uye"
        }
        save_db(db)
    return db["users"][uid]

def is_vip(uid: str) -> bool:
    if uid == str(OWNER_ID):
        return True
    return get_user(uid).get("vip_until", 0) > time.time()

def generate_vip_key(hours: int) -> str:
    rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    key = f"XENON-{hours}H-{rand_part}"
    db["vip_keys"][key] = {"hours": hours, "used_by": None}
    save_db(db)
    return key

def process_bot_action(uid: str, action: str, payload: str = "") -> Dict[str, Any]:
    u = get_user(uid)
    if action == "daily":
        now = time.time()
        if now - u.get("last_daily", 0) < 86400:
            return {"ok": False, "msg": "⏳ Bugunku odulunu zaten aldin!"}
        rw = random.randint(50, 150)
        u["xp"] += rw
        u["level"] = (u["xp"] // 100) + 1
        u["last_daily"] = now
        save_db(db)
        return {"ok": True, "msg": f"🎁 +{rw} XP hesabina eklendi!"}
    elif action == "buy_vip":
        if u["xp"] < 500:
            return {"ok": False, "msg": "❌ Yetersiz XP! (500 XP gerekli)"}
        u["xp"] -= 500
        u["vip_until"] = max(time.time(), u.get("vip_until", 0)) + 86400
        save_db(db)
        return {"ok": True, "msg": "💎 24 Saat VIP aktif edildi!"}
    elif action == "buy_title":
        if u["xp"] < 300:
            return {"ok": False, "msg": "❌ Yetersiz XP! (300 XP gerekli)"}
        u["xp"] -= 300
        u["title"] = "🌟 Efsane"
        save_db(db)
        return {"ok": True, "msg": "🌟 Yeni unvanin: Efsane!"}
    elif action == "redeem":
        code = payload.strip()
        if code in db["vip_keys"] and not db["vip_keys"][code]["used_by"]:
            h = db["vip_keys"][code]["hours"]
            db["vip_keys"][code]["used_by"] = uid
            u["vip_until"] = max(time.time(), u.get("vip_until", 0)) + h * 3600
            save_db(db)
            return {"ok": True, "msg": f"🎉 {h} Saat VIP aktif edildi!"}
        return {"ok": False, "msg": "❌ Gecersiz veya kullanilmis kod!"}
    elif action == "ticket":
        if payload.strip():
            db["tickets"].append({"id": len(db["tickets"])+1, "user": u["name"], "text": payload.strip()})
            save_db(db)
            return {"ok": True, "msg": "🎫 Destek talebin kaydedildi!"}
    elif action == "genkey" and uid == str(OWNER_ID):
        h = int(payload or 24)
        k = generate_vip_key(h)
        return {"ok": True, "msg": f"🔑 Yeni Key: {k}"}
    elif action == "chat":
        txt = payload.strip()
        if ai_client:
            try:
                res = ai_client.models.generate_content(model="gemini-2.5-flash", contents=txt)
                return {"ok": True, "msg": res.text}
            except Exception as e:
                return {"ok": False, "msg": f"AI Hatasi: {e}"}
        low = txt.lower()
        if "merhaba" in low or "selam" in low:
            return {"ok": True, "msg": f"Selam {u['name']}! Ben XENONbottur-v10. Nasıl yardımcı olabilirim?"}
        if "saat" in low or "tarih" in low:
            return {"ok": True, "msg": "🕒 Sistem Saati: " + datetime.now().strftime("%d.%m.%Y %H:%M")}
        return {"ok": True, "msg": "Mesajını aldım! XENON çekirdeği aktif. Menüdeki araçları kullanabilirsin."}
    return {"ok": False, "msg": "Bilinmeyen islem"}

# ==============================================================================
# WEB ARAYÜZÜ (SİTEDE AÇILAN KIRMIZI-SİYAH TELEGRAM BOTU)
# ==============================================================================
WEB_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>XENONbottur-v10 // WEB & TG CORE</title>
<style>
:root{--bg:#050505;--panel:#0d0d10;--card:#121216;--inp:#18181f;--red:#ff003c;--red2:#990024;--glow:rgba(255,0,60,.35);--txt:#f1f5f9;--dim:#64748b;--brd:#2a1017}
*{box-sizing:border-box;margin:0;padding:0;font-family:'Courier New',monospace}
body{background:var(--bg);color:var(--txt);padding:12px;background-image:radial-gradient(circle at 50% 0%,rgba(255,0,60,.12),transparent 60%)}
.w{max-width:520px;margin:auto}
.box{background:var(--panel);border:1px solid var(--red);box-shadow:0 0 20px var(--glow);border-radius:10px;padding:18px;margin-bottom:12px}
h1{font-size:18px;color:#fff;text-align:center}
.sub{font-size:11px;color:var(--red);text-align:center;margin:4px 0 14px}
input,select,textarea{width:100%;background:var(--inp);border:1px solid #33151d;color:#fff;padding:11px;border-radius:6px;margin-bottom:8px;outline:none}
.btn{width:100%;background:linear-gradient(90deg,var(--red2),var(--red));color:#fff;border:none;padding:11px;border-radius:6px;font-weight:bold;cursor:pointer;margin-bottom:6px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}
.chat{background:#070709;border:1px solid var(--brd);height:240px;overflow-y:auto;padding:10px;border-radius:8px;margin-bottom:8px;display:flex;flex-direction:column;gap:8px}
.m{padding:8px 11px;border-radius:8px;font-size:12px;max-width:85%}
.m.b{background:#16161d;border-left:3px solid var(--red);align-self:flex-start}
.m.u{background:var(--red2);align-self:flex-end}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:10px;text-align:center}
.st{background:var(--card);border:1px solid var(--brd);padding:8px;border-radius:6px;font-size:12px}
#toast{position:fixed;top:12px;left:50%;transform:translateX(-50%);background:#140509;border:1px solid var(--red);padding:10px 16px;border-radius:6px;font-size:12px;display:none;z-index:99}
</style>
</head>
<body>
<div id="toast"></div>
<div class="w">
  <div id="login-view" class="box">
    <h1>🔴 XENONbottur-v10</h1>
    <div class="sub">LIVE TELEGRAM & WEB SYNC SYSTEM</div>
    <input id="uid" placeholder="Telegram ID veya Kullanici Adi (Kurucu: 8112587073)">
    <input id="uname" placeholder="Gorunen Isminiz">
    <button class="btn" onclick="login()">SISTEME BAGLAN</button>
  </div>

  <div id="app-view" style="display:none;">
    <div class="box">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <div><b id="p-name"></b><div style="font-size:11px;color:var(--red);" id="p-title"></div></div>
        <button onclick="logout()" style="background:none;border:1px solid #444;color:#aaa;padding:5px 8px;border-radius:5px;">CIKIS</button>
      </div>
      <div class="stats">
        <div class="st">LVL<br><b id="p-lvl">1</b></div>
        <div class="st">BAKIYE<br><b id="p-xp">0 XP</b></div>
        <div class="st">DURUM<br><b id="p-vip">STD</b></div>
      </div>

      <div class="chat" id="chat">
        <div class="m b">🚀 XENONbottur-v10 Canlı Sunucuya Bağlandı! Mesaj yaz veya alttaki butonları kullan.</div>
      </div>
      <div style="display:flex;gap:6px;">
        <input id="c-in" placeholder="Xenon'a yaz..." style="margin:0;" onkeypress="if(event.key==='Enter')sendChat()">
        <button class="btn" style="width:auto;padding:0 16px;margin:0;" onclick="sendChat()">➤</button>
      </div>

      <div class="grid">
        <button class="btn" onclick="api('daily')">🎁 Gunluk Odul</button>
        <button class="btn" onclick="api('buy_vip')">💎 24H VIP (500 XP)</button>
        <button class="btn" onclick="api('buy_title')">🌟 Efsane Unvan (300 XP)</button>
        <button class="btn" onclick="askRedeem()">🔑 VIP Kod Kullan</button>
        <button class="btn" onclick="askTicket()">🎫 Destek Talebi</button>
        <button class="btn" id="btn-key" style="display:none;" onclick="api('genkey','24')">👑 VIP Key Uret</button>
      </div>
    </div>
  </div>
</div>

<script>
let curId = localStorage.getItem("x_uid") || "";
function toast(m){ let t=document.getElementById("toast"); t.innerText=m; t.style.display="block"; setTimeout(()=>t.style.display="none",3000); }
async function login(){
  let id = document.getElementById("uid").value.trim();
  let nm = document.getElementById("uname").value.trim() || "Uye";
  if(!id) return toast("ID girin!");
  curId = id;
  localStorage.setItem("x_uid", id);
  await sync(nm);
}
function logout(){ localStorage.removeItem("x_uid"); location.reload(); }
async function sync(nm=""){
  let r = await fetch(`/api/user?id=${encodeURIComponent(curId)}&name=${encodeURIComponent(nm)}`);
  let d = await r.json();
  document.getElementById("login-view").style.display="none";
  document.getElementById("app-view").style.display="block";
  document.getElementById("p-name").innerText = d.user.name + " (" + curId + ")";
  document.getElementById("p-title").innerText = d.user.title;
  document.getElementById("p-lvl").innerText = d.user.level;
  document.getElementById("p-xp").innerText = d.user.xp + " XP";
  document.getElementById("p-vip").innerText = d.vip ? "VIP 💎" : "STD";
  if(curId === "8112587073") document.getElementById("btn-key").style.display="block";
}
async function api(act, payload=""){
  let r = await fetch("/api/action", {method:"POST", body:JSON.stringify({id:curId, action:act, payload:payload})});
  let d = await r.json();
  toast(d.msg);
  addChat("b", d.msg);
  sync();
}
function addChat(who, txt){
  let c = document.getElementById("chat");
  c.innerHTML += `<div class="m ${who}">${txt}</div>`;
  c.scrollTop = c.scrollHeight;
}
async function sendChat(){
  let inp = document.getElementById("c-in");
  let txt = inp.value.trim();
  if(!txt) return;
  inp.value = "";
  addChat("u", txt);
  let r = await fetch("/api/action", {method:"POST", body:JSON.stringify({id:curId, action:"chat", payload:txt})});
  let d = await r.json();
  addChat("b", d.msg);
}
function askRedeem(){ let k = prompt("VIP Key kodunu girin:"); if(k) api("redeem", k); }
function askTicket(){ let t = prompt("Destek mesajinizi yazin:"); if(t) api("ticket", t); }
if(curId) sync();
</script>
</body>
</html>"""

class WebHandler(BaseHTTPRequestHandler):
    def _json(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/user":
            qs = parse_qs(parsed.query)
            uid = qs.get("id", ["guest"])[0]
            name = qs.get("name", ["Uye"])[0]
            u = get_user(uid, name)
            self._json({"user": u, "vip": is_vip(uid)})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(WEB_HTML.encode("utf-8"))

    def do_POST(self):
        if self.path == "/api/action":
            ln = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(ln).decode("utf-8"))
            res = process_bot_action(body.get("id", "guest"), body.get("action", ""), body.get("payload", ""))
            self._json(res)

    def log_message(self, format, *args):
        pass

def start_web_server():
    server = HTTPServer(("0.0.0.0", PORT), WebHandler)
    logger.info(f"Web arayuzu {PORT} portunda baslatildi.")
    server.serve_forever()

# ==============================================================================
# TELEGRAM BOT İŞLEYİCİLERİ (WEB İLE ORTAK VERİTABANI)
# ==============================================================================
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    get_user(str(user.id), user.full_name)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎁 Gunluk Odul", callback_data="daily"), InlineKeyboardButton("💎 24H VIP (500 XP)", callback_data="buy_vip")],
        [InlineKeyboardButton("👤 Profilim", callback_data="profile")]
    ])
    await update.message.reply_text(f"🚀 **{BOT_NAME}** Aktif!\nWeb panelinden ve Telegram'dan ortak hesapla kullanabilirsin.", reply_markup=kb, parse_mode="Markdown")

async def tg_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = str(q.from_user.id)
    if q.data == "profile":
        u = get_user(uid, q.from_user.full_name)
        await q.message.reply_text(f"👤 **{u['name']}**\nSeviye: `{u['level']}` | XP: `{u['xp']}`", parse_mode="Markdown")
    else:
        res = process_bot_action(uid, q.data)
        await q.message.reply_text(res["msg"])

async def tg_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    uid = str(update.effective_user.id)
    get_user(uid, update.effective_user.full_name)
    res = process_bot_action(uid, "chat", update.message.text)
    await update.message.reply_text(res["msg"])

def main():
    threading.Thread(target=start_web_server, daemon=True).start()
    if not BOT_TOKEN or BOT_TOKEN.startswith("BURAYA_"):
        logger.warning("BOT_TOKEN girilmedi! Sadece Web Sitesi modu calisiyor.")
        while True:
            time.sleep(60)
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(tg_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, tg_msg))
    logger.info("Telegram botu baslatildi.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
