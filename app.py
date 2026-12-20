import os
import json
import base64
import secrets
from datetime import datetime
from functools import wraps
import requests
from flask import Flask, request, redirect, url_for, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# Render Ortam Değişkenleri (Environment Variables)
app.secret_key = os.environ.get("SECRET_KEY", "xenon-super-gizli-anahtar-2026")
SAHIP_SIFRE = os.environ.get("SAHIP_SIFRE", "kuzey2146")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9077473218:AAEaGM9NPESDQSY9Z2TOgFCv7AaQsh86HhA")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "8112587073")
DATA_DIR = os.environ.get("DATA_DIR", "/tmp/xenon_data")

# JSON Veri Klasörü ve Dosyaları
os.makedirs(DATA_DIR, exist_ok=True)
USERS_FILE = os.path.join(DATA_DIR, "users.json")
KEYS_FILE = os.path.join(DATA_DIR, "keys.json")
LOGS_FILE = os.path.join(DATA_DIR, "logs.json")

def init_json(filepath, default_data):
    if not os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=4)

init_json(USERS_FILE, [])
init_json(KEYS_FILE, [])
init_json(LOGS_FILE, [])

def read_json(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def write_json(filepath, data):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def send_telegram(message):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return False
    url = f"https://telegram.org{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": OWNER_CHAT_ID,
        "text": f"🛡️ *XENON SİSTEM BİLDİRİMİ*\n\n{message}",
        "parse_mode": "Markdown"
    }
    try:
        resp = requests.post(url, json=payload, timeout=5)
        return resp.status_code == 200
    except Exception:
        return False

def add_log(action, actor, detail="", notify=True):
    logs = read_json(LOGS_FILE)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ip = request.headers.get("X-Forwarded-For", request.remote_addr) if request else "Sistem"
    entry = {
        "time": now,
        "action": action,
        "actor": actor,
        "detail": detail,
        "ip": ip
    }
    logs.insert(0, entry)
    write_json(LOGS_FILE, logs[:200])
    if notify:
        tg_msg = f"📌 *İşlem:* {action}\n👤 *Aktör:* {actor}\n📝 *Detay:* {detail}\n🌐 *IP:* `{ip}`\n🕒 *Zaman:* {now}"
        send_telegram(tg_msg)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "role" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated

def owner_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "owner":
            flash("Bu alana yalnızca Kurucu erişebilir!", "danger")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated

# Filtreye takılmayan saf HTML/CSS/JS arayüz motoru
UI_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>XENON // Telegram Yönetim Merkezi</title>
<style>
:root{--bg:#070709;--card:rgba(16,16,22,.88);--red:#ff1e38;--glow:rgba(255,30,56,.45);--rdk:#8a0c1b;--txt:#f1f1f5;--mut:#8e8e9e;--brd:rgba(255,30,56,.28)}
*{box-sizing:border-box;margin:0;padding:0;font-family:'Segoe UI',Roboto,monospace,sans-serif}
body{background:var(--bg);color:var(--txt);min-height:100vh;overflow-x:hidden;display:flex;flex-direction:column}
#net{position:fixed;top:0;left:0;width:100%;height:100%;z-index:-1;pointer-events:none}
.nav{background:rgba(10,10,14,.92);border-bottom:1px solid var(--brd);padding:15px 22px;display:flex;justify-content:space-between;align-items:center;backdrop-filter:blur(10px);position:sticky;top:0;z-index:100}
.brand{font-size:1.35rem;font-weight:800;letter-spacing:3px;text-shadow:0 0 12px var(--glow)}
.brand span{color:var(--red)}
.wrap{width:100%;max-width:1100px;margin:28px auto;padding:0 16px;flex:1;animation:fade .45s ease-out}
@keyframes fade{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.card{background:var(--card);border:1px solid var(--brd);border-radius:12px;padding:22px;margin-bottom:22px;box-shadow:0 8px 32px rgba(0,0,0,.65);backdrop-filter:blur(12px);transition:.25s}
.card:hover{border-color:var(--red)}
h2,h3{margin-bottom:14px;letter-spacing:1px;border-left:3px solid var(--red);padding-left:10px}
.tabs{display:flex;gap:8px;margin-bottom:20px;flex-wrap:wrap}
.tbtn{flex:1;min-width:90px;padding:10px;background:rgba(255,255,255,.04);border:1px solid var(--brd);color:var(--mut);border-radius:8px;cursor:pointer;font-weight:600;transition:.25s}
.tbtn.act,.tbtn:hover{background:var(--red);color:#fff;box-shadow:0 0 15px var(--glow);border-color:var(--red)}
.fg{margin-bottom:15px}
.lbl{display:block;margin-bottom:6px;font-size:.82rem;color:var(--mut);text-transform:uppercase;letter-spacing:1px}
input,textarea{width:100%;padding:12px 14px;background:rgba(5,5,8,.92);border:1px solid #2a2a35;border-radius:8px;color:#fff;font-size:.95rem;transition:.25s}
input:focus,textarea:focus{outline:none;border-color:var(--red);box-shadow:0 0 10px var(--glow)}
.btn{display:inline-block;padding:11px 18px;background:linear-gradient(135deg,var(--red),var(--rdk));color:#fff;border:none;border-radius:8px;font-weight:700;letter-spacing:1px;cursor:pointer;text-decoration:none;text-align:center;transition:.25s;box-shadow:0 4px 15px var(--glow)}
.btn:hover{transform:translateY(-2px);box-shadow:0 6px 22px var(--glow)}
.btn-full{width:100%}
.btn-out{background:transparent;border:1px solid var(--red);color:var(--red);box-shadow:none}
.btn-out:hover{background:var(--red);color:#fff}
.btn-sm{padding:6px 12px;font-size:.78rem}
.alrt{padding:12px 16px;border-radius:8px;margin-bottom:18px;font-size:.9rem;border-left:4px solid var(--red);background:rgba(255,30,56,.16)}
.alrt-ok{border-color:#00e676;background:rgba(0,230,118,.14);color:#b9f6ca}
.g2{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:20px}
.tw{overflow-x:auto}
.tbl{width:100%;border-collapse:collapse;margin-top:10px;font-size:.86rem}
.tbl th,.tbl td{padding:10px 12px;text-align:left;border-bottom:1px solid rgba(255,255,255,.07)}
.tbl th{color:var(--red);text-transform:uppercase;font-size:.76rem;letter-spacing:1px}
.bdg{padding:3px 8px;border-radius:4px;font-size:.74rem;font-weight:700;background:rgba(255,30,56,.2);color:#ff6b7d;border:1px solid var(--red);display:inline-block}
.bdg-ok{background:rgba(0,230,118,.15);color:#69f0ae;border-color:#00e676}
.code{background:#040406;border:1px dashed var(--red);padding:5px 10px;border-radius:6px;font-family:monospace;color:#ff5268;user-select:all;display:inline-block}
.hid{display:none}
</style>
</head>
<body>
<canvas id="net"></canvas>
<div class="nav">
  <div class="brand">XENON <span>// CORE</span></div>
  <div>
    {% if session.get('role') %}
      <span style="font-size:.85rem;color:var(--mut);margin-right:10px">{{ '👑 KURUCU' if session.get('role')=='owner' else '👤 '+session.get('username','') }}</span>
      <a href="{{ url_for('logout') }}" class="btn btn-out btn-sm">Çıkış</a>
    {% endif %}
  </div>
</div>
<div class="wrap">
  {% with messages = get_flashed_messages(with_categories=true) %}
    {% if messages %}
      {% for cat, msg in messages %}
        <div class="alrt {{ 'alrt-ok' if cat=='success' else '' }}">{{ msg }}</div>
      {% endfor %}
    {% endif %}
  {% endwith %}

  {% if page == 'auth' %}
  <div style="max-width:460px;margin:20px auto">
    <div class="card">
      <h2 style="text-align:center;border:none;padding:0">SİSTEM ERİŞİM KAPISI</h2>
      <p style="text-align:center;color:var(--mut);font-size:.85rem;margin-bottom:20px">Yetkili giriş yöntemini seçin</p>
      <div class="tabs">
        <button id="b-u" class="tbtn act" onclick="stab('u')">Kullanıcı</button>
        <button id="b-r" class="tbtn" onclick="stab('r')">Kayıt Ol</button>
        <button id="b-o" class="tbtn" onclick="stab('o')">Kurucu</button>
      </div>
      <form id="t-u" class="tp" method="POST" action="{{ url_for('login_user') }}">
        <div class="fg"><div class="lbl">E-Posta Adresi</div><input type="email" name="email" placeholder="ornek@xenon.net" required></div>
        <div class="fg"><div class="lbl">Şifre</div><input type="password" name="password" placeholder="••••••••" required></div>
        <button type="submit" class="btn btn-full">GİRİŞ YAP</button>
      </form>
      <form id="t-r" class="tp hid" method="POST" action="{{ url_for('register_user') }}">
        <div class="fg"><div class="lbl">Kullanıcı Adı</div><input type="text" name="username" placeholder="KodAdınız" required></div>
        <div class="fg"><div class="lbl">E-Posta Adresi</div><input type="email" name="email" placeholder="ornek@xenon.net" required></div>
        <div class="fg"><div class="lbl">Şifre</div><input type="password" name="password" placeholder="Güçlü bir şifre" required></div>
        <div class="fg"><div class="lbl">Kurucu Erişim Anahtarı</div><input type="text" name="access_key" placeholder="XENON-XXXX-XXXX" required></div>
        <button type="submit" class="btn btn-full">KAYDI TAMAMLA</button>
      </form>
      <form id="t-o" class="tp hid" method="POST" action="{{ url_for('login_owner') }}">
        <div class="fg"><div class="lbl">Kurucu Ana Şifresi</div><input type="password" name="owner_password" placeholder="Sistem Kurucu Şifresi" required></div>
        <button type="submit" class="btn btn-full">KURUCU OTURUMU AÇ</button>
      </form>
    </div>
  </div>
  {% elif page == 'owner' %}
  <div class="g2">
    <div class="card">
      <h3>🔑 Erişim Anahtarı Oluştur</h3>
