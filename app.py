import os
import json
import secrets
from datetime import datetime
from functools import wraps
import requests
from flask import Flask, request, redirect, url_for, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "xenon-kuzey-gizli-anahtar-2026")
SAHIP_SIFRE = os.environ.get("SAHIP_SIFRE", "kuzey2146")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "")
DATA_DIR = os.environ.get("DATA_DIR", "/tmp/xenon_data")

os.makedirs(DATA_DIR, exist_ok=True)
USERS_FILE = os.path.join(DATA_DIR, "users.json")
KEYS_FILE = os.path.join(DATA_DIR, "keys.json")
LOGS_FILE = os.path.join(DATA_DIR, "logs.json")

def init_json(filepath):
    if not os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump([], f)

for fp in [USERS_FILE, KEYS_FILE, LOGS_FILE]:
    init_json(fp)

def read_json(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def write_json(filepath, data):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def send_telegram(message):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return False
    api_url = f"https://telegram.org{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": str(OWNER_CHAT_ID),
        "text": f"🛡️ XENON BİLDİRİM\n\n{message}"
    }
    try:
        r = requests.post(api_url, json=payload, timeout=5)
        return r.status_code == 200
    except Exception:
        return False

def add_log(action, actor, detail="", notify=True):
    logs = read_json(LOGS_FILE)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ip = request.headers.get("X-Forwarded-For", request.remote_addr) if request else "Sistem"
    logs.insert(0, {"time": now, "action": action, "actor": actor, "detail": detail, "ip": ip})
    write_json(LOGS_FILE, logs[:200])
    if notify:
        send_telegram(f"İşlem: {action}\nAktör: {actor}\nDetay: {detail}\nIP: {ip}\nZaman: {now}")

def login_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if "role" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrap

def owner_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if session.get("role") != "owner":
            flash("Yalnızca Kurucu erişebilir!", "danger")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrap

HTML_HEAD = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>XENON // Telegram Yönetim</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;font-family:monospace,sans-serif}
body{background:#070709;color:#f1f1f5;min-height:100vh;overflow-x:hidden}
#net{position:fixed;top:0;left:0;width:100%;height:100%;z-index:-1}
.nav{background:rgba(12,12,16,.92);border-bottom:1px solid #ff1e3844;padding:15px 20px;display:flex;justify-content:space-between;align-items:center}
.brand{font-size:1.3rem;font-weight:bold;letter-spacing:3px}
.brand span{color:#ff1e38}
.wrap{max-width:1000px;margin:25px auto;padding:0 15px}
.card{background:rgba(16,16,22,.88);border:1px solid #ff1e3844;border-radius:10px;padding:20px;margin-bottom:20px;box-shadow:0 5px 25px #000}
h2,h3{margin-bottom:14px;border-left:3px solid #ff1e38;padding-left:10px}
.tabs{display:flex;gap:8px;margin-bottom:18px}
.tbtn{flex:1;padding:10px;background:#15151d;border:1px solid #ff1e3844;color:#999;border-radius:6px;cursor:pointer;font-weight:bold}
.tbtn.act,.tbtn:hover{background:#ff1e38;color:#fff}
.fg{margin-bottom:14px}
.lbl{display:block;margin-bottom:5px;font-size:.8rem;color:#aaa}
input,textarea{width:100%;padding:11px;background:#050508;border:1px solid #2b2b36;border-radius:6px;color:#fff}
input:focus,textarea:focus{outline:none;border-color:#ff1e38}
.btn{display:inline-block;padding:10px 16px;background:#ff1e38;color:#fff;border:none;border-radius:6px;font-weight:bold;cursor:pointer;text-decoration:none;text-align:center}
.btn-full{width:100%}
.btn-out{background:transparent;border:1px solid #ff1e38;color:#ff1e38}
.btn-sm{padding:5px 10px;font-size:.78rem}
.alrt{padding:11px 14px;border-radius:6px;margin-bottom:16px;border-left:4px solid #ff1e38;background:#ff1e3822}
.alrt-ok{border-color:#00e676;background:#00e67622;color:#b9f6ca}
.g2{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}
.row{padding:10px;border-bottom:1px solid #ffffff12;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;font-size:.86rem}
.bdg{padding:3px 7px;border-radius:4px;font-size:.74rem;font-weight:bold;background:#ff1e3833;color:#ff6b7d;border:1px solid #ff1e38}
.bdg-ok{background:#00e67622;color:#69f0ae;border-color:#00e676}
.code{background:#040406;border:1px dashed #ff1e38;padding:4px 8px;border-radius:4px;color:#ff5268;user-select:all}
.hid{display:none}
</style>
</head>
<body>
<canvas id="net"></canvas>
<div class="nav">
  <div class="brand">XENON <span>// CORE</span></div>
  <div>
    {% if session.get('role') %}
      <span style="font-size:.85rem;color:#aaa;margin-right:10px">{{ 'KURUCU' if session.get('role')=='owner' else session.get('username','') }}</span>
      <a href="/logout" class="btn btn-out btn-sm">Çıkış</a>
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
"""

HTML_FOOT = """
</div>
<script>
const c=document.getElementById('net'),x=c.getContext('2d');let w,h,p=[];
function rs(){w=c.width=innerWidth;h=c.height=innerHeight}addEventListener('resize',rs);rs();
for(let i=0;i<60;i++)p.push({x:Math.random()*w,y:Math.random()*h,vx:(Math.random()-.5)*.8,vy:(Math.random()-.5)*.8,s:Math.random()*2+1.5});
function loop(){
  x.clearRect(0,0,w,h);
  for(let i=0;i<p.length;i++){
    let a=p[i];a.x+=a.vx;a.y+=a.vy;
    if(a.x<0||a.x>w)a.vx*=-1;if(a.y<0||a.y>h)a.vy*=-1;
    x.beginPath();x.moveTo(a.x,a.y-a.s*1.5);x.lineTo(a.x-a.s*1.3,a.y+a.s);x.lineTo(a.x+a.s*1.3,a.y+a.s);x.closePath();
    x.fillStyle='rgba(255,30,56,.75)';x.fill();
    for(let j=i+1;j<p.length;j++){
      let b=p[j],d=Math.hypot(a.x-b.x,a.y-b.y);
      if(d<130){x.beginPath();x.strokeStyle=`rgba(255,30,56,${.22*(1-d/130)})`;x.lineWidth=.8;x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke()}
    }
  }
  requestAnimationFrame(loop);
}loop();
function stab(id){
  document.querySelectorAll('.tp').forEach(e=>e.classList.add('hid'));
  document.querySelectorAll('.tbtn').forEach(e=>e.classList.remove('act'));
  document.getElementById('t-'+id).classList.remove('hid');
  document.getElementById('b-'+id).classList.add('act');
}
</script>
</body>
</html>
"""

HTML_AUTH = HTML_HEAD + """
  <div style="max-width:440px;margin:20px auto">
    <div class="card">
      <h2 style="text-align:center;border:none;padding:0">SİSTEM ERİŞİM KAPISI</h2>
      <div class="tabs" style="margin-top:16px">
        <button id="b-u" class="tbtn act" onclick="stab('u')">Kullanıcı</button>
        <button id="b-r" class="tbtn" onclick="stab('r')">Kayıt Ol</button>
        <button id="b-o" class="tbtn" onclick="stab('o')">Kurucu</button>
      </div>
      <form id="t-u" class="tp" method="POST" action="/login/user">
        <div class="fg"><div class="lbl">E-POSTA</div><input type="email" name="email" required></div>
        <div class="fg"><div class="lbl">ŞİFRE</div><input type="password" name="password" required></div>
        <button type="submit" class="btn btn-full">GİRİŞ YAP</button>
      </form>
      <form id="t-r" class="tp hid" method="POST" action="/register">
        <div class="fg"><div class="lbl">KULLANICI ADI</div><input type="text" name="username" required></div>
        <div class="fg"><div class="lbl">E-POSTA</div><input type="email" name="email" required></div>
        <div class="fg"><div class="lbl">ŞİFRE</div><input type="password" name="password" required></div>
        <div class="fg"><div class="lbl">ERİŞİM ANAHTARI</div><input type="text" name="access_key" placeholder="XENON-XXXX-XXXX" required></div>
        <button type="submit" class="btn btn-full">KAYDI TAMAMLA</button>
      </form>
      <form id="t-o" class="tp hid" method="POST" action="/login/owner">
        <div class="fg"><div class="lbl">KURUCU ŞİFRESİ</div><input type="password" name="owner_password" required></div>
        <button type="submit" class="btn btn-full">KURUCU GİRİŞİ</button>
      </form>
    </div>
  </div>
""" + HTML_FOOT

HTML_OWNER = HTML_HEAD + """
  <div class="g2">
    <div class="card">
      <h3>Erişim Anahtarı Oluştur</h3>
      <form method="POST" action="/owner/generate-key">
        <div class="fg"><div class="lbl">ANAHTAR NOTU</div><input type="text" name="note" placeholder="Örn: Ahmet"></div>
        <button type="submit" class="btn btn-full">+ YENİ ANAHTAR ÜRET</button>
      </form>
    </div>
    <div class="card">
      <h3>Telegram Bildirim Merkezi</h3>
      <p style="margin-bottom:12px;font-size:.88rem">Durum:
        {% if bot_ready %}<span class="bdg bdg-ok">AKTİF (Owner ID)</span>{% else %}<span class="bdg">EKSİK AYAR</span>{% endif %}
      </p>
      <form method="POST" action="/owner/test-telegram">
        <div class="fg"><div class="lbl">TEST MESAJI</div><input type="text" name="custom_msg" placeholder="Sistem testi..." required></div>
        <button type="submit" class="btn btn-out btn-full">TELEGRAM'A GÖNDER</button>
      </form>
    </div>
  </div>

  <div class="card">
    <h3>Erişim Anahtarları ({{ keys|length }})</h3>
    {% for k in keys %}
