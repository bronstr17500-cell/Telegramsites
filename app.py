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

for fp in [USERS_FILE, KEYS_FILE, LOGS_FILE]:
    if not os.path.exists(fp):
        with open(fp, "w", encoding="utf-8") as f:
            json.dump([], f)

def read_json(fp):
    try:
        with open(fp, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def write_json(fp, data):
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def send_telegram(msg):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": str(OWNER_CHAT_ID),
        "text": f"XENON SISTEM BILDIRIMI\n\n{msg}"
    }
    try:
        r = requests.post(url, json=payload, timeout=5)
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
        send_telegram(f"Islem: {action}\nAktor: {actor}\nDetay: {detail}\nIP: {ip}\nZaman: {now}")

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
            flash("Yalnizca Kurucu erisebilir!", "danger")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrap

BASE_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>XENON // Telegram Yonetim</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;font-family:monospace,sans-serif}
body{background:#070709;color:#f1f1f5;min-height:100vh;overflow-x:hidden}
#net{position:fixed;top:0;left:0;width:100%;height:100%;z-index:-1}
.nav{background:rgba(12,12,16,.92);border-bottom:1px solid #ff1e3844;padding:15px 20px;display:flex;justify-content:space-between;align-items:center}
.brand{font-size:1.3rem;font-weight:bold;letter-spacing:3px}.brand span{color:#ff1e38}
.wrap{max-width:1000px;margin:25px auto;padding:0 15px}
.card{background:rgba(16,16,22,.88);border:1px solid #ff1e3844;border-radius:10px;padding:20px;margin-bottom:20px;box-shadow:0 5px 25px #000}
h2,h3{margin-bottom:14px;border-left:3px solid #ff1e38;padding-left:10px}
.tabs{display:flex;gap:8px;margin-bottom:18px}
.tbtn{flex:1;padding:10px;background:#15151d;border:1px solid #ff1e3844;color:#999;border-radius:6px;cursor:pointer;font-weight:bold}
.tbtn.act,.tbtn:hover{background:#ff1e38;color:#fff}
.fg{margin-bottom:14px}.lbl{display:block;margin-bottom:5px;font-size:.8rem;color:#aaa}
input,textarea{width:100%;padding:11px;background:#050508;border:1px solid #2b2b36;border-radius:6px;color:#fff}
input:focus,textarea:focus{outline:none;border-color:#ff1e38}
.btn{display:inline-block;padding:10px 16px;background:#ff1e38;color:#fff;border:none;border-radius:6px;font-weight:bold;cursor:pointer;text-decoration:none;text-align:center}
.btn-full{width:100%}.btn-out{background:transparent;border:1px solid #ff1e38;color:#ff1e38}.btn-sm{padding:5px 10px;font-size:.78rem}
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
      <a href="/logout" class="btn btn-out btn-sm">Cikis</a>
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
  <div style="max-width:440px;margin:20px auto">
    <div class="card">
      <h2 style="text-align:center;border:none;padding:0">SISTEM ERISIM KAPISI</h2>
      <div class="tabs" style="margin-top:16px">
        <button id="b-u" class="tbtn act" onclick="stab('u')">Kullanici</button>
        <button id="b-r" class="tbtn" onclick="stab('r')">Kayit Ol</button>
        <button id="b-o" class="tbtn" onclick="stab('o')">Kurucu</button>
      </div>
      <form id="t-u" class="tp" method="POST" action="/login/user">
        <div class="fg"><div class="lbl">E-POSTA</div><input type="email" name="email" required></div>
        <div class="fg"><div class="lbl">SIFRE</div><input type="password" name="password" required></div>
        <button type="submit" class="btn btn-full">GIRIS YAP</button>
      </form>
      <form id="t-r" class="tp hid" method="POST" action="/register">
        <div class="fg"><div class="lbl">KULLANICI ADI</div><input type="text" name="username" required></div>
        <div class="fg"><div class="lbl">E-POSTA</div><input type="email" name="email" required></div>
        <div class="fg"><div class="lbl">SIFRE</div><input type="password" name="password" required></div>
        <div class="fg"><div class="lbl">ERISIM ANAHTARI</div><input type="text" name="access_key" placeholder="XENON-XXXX-XXXX" required></div>
        <button type="submit" class="btn btn-full">KAYDI TAMAMLA</button>
      </form>
      <form id="t-o" class="tp hid" method="POST" action="/login/owner">
        <div class="fg"><div class="lbl">KURUCU SIFRESI</div><input type="password" name="owner_password" required></div>
        <button type="submit" class="btn btn-full">KURUCU GIRISI</button>
      </form>
    </div>
  </div>

  {% elif page == 'owner' %}
  <div class="g2">
    <div class="card">
      <h3>Erisim Anahtari Olustur</h3>
      <form method="POST" action="/owner/generate-key">
        <div class="fg"><div class="lbl">ANAHTAR NOTU</div><input type="text" name="note" placeholder="Orn: Ahmet"></div>
        <button type="submit" class="btn btn-full">+ YENI ANAHTAR URET</button>
      </form>
    </div>
    <div class="card">
      <h3>Telegram Bildirim Merkezi</h3>
      <p style="margin-bottom:12px;font-size:.88rem">Durum:
        {% if bot_ready %}<span class="bdg bdg-ok">AKTIF (Owner ID)</span>{% else %}<span class="bdg">EKSIK AYAR</span>{% endif %}
      </p>
      <form method="POST" action="/owner/test-telegram">
        <div class="fg"><div class="lbl">TEST MESAJI</div><input type="text" name="custom_msg" placeholder="Sistem testi..." required></div>
        <button type="submit" class="btn btn-out btn-full">TELEGRAM'A GONDER</button>
      </form>
    </div>
  </div>

  <div class="card">
    <h3>Erisim Anahtarlari ({{ keys|length }})</h3>
    {% for k in keys %}
    <div class="row">
      <div><span class="code">{{ k.key }}</span> ({{ k.note or '-' }})</div>
      <div>
        {% if k.used %}<span class="bdg">KULLANILDI: {{ k.used_by }}</span>{% else %}<span class="bdg bdg-ok">AKTIF</span>{% endif %}
        <form method="POST" action="/owner/delete-key/{{ k.key }}" style="display:inline">
          <button type="submit" class="btn btn-out btn-sm">Sil</button>
        </form>
      </div>
    </div>
    {% else %}<p>Henuz anahtar yok.</p>{% endfor %}
  </div>

  <div class="card">
    <h3>Kayitli Kullanicilar ({{ users|length }})</h3>
    {% for u in users %}
    <div class="row">
      <div><b>{{ u.username }}</b> ({{ u.email }}) - {{ u.created_at }}</div>
      <div>
        {% if u.banned %}<span class="bdg">ASKIDA</span>{% else %}<span class="bdg bdg-ok">AKTIF</span>{% endif %}
        <form method="POST" action="/owner/toggle-ban/{{ u.email }}" style="display:inline">
          <button type="submit" class="btn btn-out btn-sm">{{ 'Ac' if u.banned else 'Askiya Al' }}</button>
        </form>
      </div>
    </div>
    {% else %}<p>Henuz kullanici yok.</p>{% endfor %}
  </div>

  <div class="card">
    <h3>Sistem Guvenlik Loglari ({{ logs|length }})</h3>
    <div style="max-height:320px;overflow-y:auto">
      {% for l in logs %}
      <div style="padding:9px;border-bottom:1px solid #ffffff12;font-size:.84rem">
        <span class="bdg">{{ l.action }}</span> <b>{{ l.actor }}</b> - {{ l.detail }}
        <div style="color:#888;font-size:.75rem;margin-top:3px">{{ l.time }} | IP: {{ l.ip }}</div>
      </div>
      {% else %}<p>Log kaydi yok.</p>{% endfor %}
    </div>
  </div>

  {% elif page == 'user' %}
  <div class="g2">
    <div class="card">
      <h3>Operator Profili</h3>
      <p style="margin-bottom:8px"><b>Kod Adi:</b> {{ session.get('username') }}</p>
      <p style="margin-bottom:8px"><b>E-Posta:</b> {{ session.get('user_email') }}</p>
      <p><b>Yetki:</b> <span class="bdg bdg-ok">ONAYLI UYE</span></p>
    </div>
    <div class="card">
      <h3>Kurucuya Rapor Gonder</h3>
      <form method="POST" action="/panel/notify">
        <div class="fg"><div class="lbl">MESAJINIZ</div><textarea name="report_text" rows="3" required></textarea></div>
        <button type="submit" class="btn btn-full">KURUCUYA ILET</button>
      </form>
    </div>
  </div>
  {% endif %}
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
      if(d<130){x.beginPath();x.strokeStyle='rgba(255,30,56,'+(.22*(1-d/130))+')';x.lineWidth=.8;x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke()}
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
</html>"""

@app.route("/")
def index():
    if session.get("role") == "owner":
        return redirect(url_for("owner_panel"))
    if session.get("role") == "user":
        return redirect(url_for("user_panel"))
    return render_template_string(BASE_HTML, page="auth")

@app.route("/login/owner", methods=["POST"])
def login_owner():
    pw = request.form.get("owner_password", "")
    if secrets.compare_digest(pw, SAHIP_SIFRE):
        session.clear()
        session["role"] = "owner"
        add_log("Kurucu Girisi", "KURUCU", "Kurucu paneline giris yapildi.")
        flash("Hos geldin Kurucu.", "success")
        return redirect(url_for("owner_panel"))
    add_log("Hatali Kurucu Girisi", "Bilinmeyen", "Yanlis kurucu sifresi!")
    flash("Hatali kurucu sifresi!", "danger")
    return redirect(url_for("index"))

@app.route("/login/user", methods=["POST"])
def login_user():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    for u in read_json(USERS_FILE):
        if u["email"] == email and check_password_hash(u["password_hash"], password):
            if u.get("banned"):
                flash("Hesabiniz askiya alinmis.", "danger")
                return redirect(url_for("index"))
            session.clear()
            session["role"] = "user"
            session["user_email"] = u["email"]
            session["username"] = u["username"]
            add_log("Kullanici Girisi", u["username"], f"E-posta: {email}")
            flash(f"Hos geldin, {u['username']}.", "success")
            return redirect(url_for("user_panel"))
    add_log("Basarisiz Giris", email, "Hatali e-posta veya sifre.")
    flash("E-posta veya sifre hatali!", "danger")
    return redirect(url_for("index"))

@app.route("/register", methods=["POST"])
def register_user():
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    access_key = request.form.get("access_key", "").strip()
    keys = read_json(KEYS_FILE)
    valid_key = next((k for k in keys if k["key"] == access_key and not k["used"]), None)
    if not valid_key:
        add_log("Gecersiz Anahtar", email, f"Anahtar: {access_key}")
        flash("Erisim anahtari gecersiz veya kullanilmis!", "danger")
        return redirect(url_for("index"))
    users = read_json(USERS_FILE)
    if any(u["email"] == email for u in users):
        flash("Bu e-posta zaten kayitli.", "danger")
        return redirect(url_for("index"))
    valid_key["used"] = True
    valid_key["used_by"] = email
    write_json(KEYS_FILE, keys)
    users.append({
        "username": username,
        "email": email,
        "password_hash": generate_password_hash(password),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "banned": False
    })
    write_json(USERS_FILE, users)
    add_log("Yeni Kayit", username, f"E-posta: {email} | Anahtar: {access_key}")
    flash("Kayit basarili! Giris yapabilirsiniz.", "success")
    return redirect(url_for("index"))

@app.route("/owner")
@owner_required
def owner_panel():
    return render_template_string(
        BASE_HTML,
        page="owner",
        users=read_json(USERS_FILE),
        keys=read_json(KEYS_FILE),
        logs=read_json(LOGS_FILE),
        bot_ready=bool(BOT_TOKEN and OWNER_CHAT_ID)
    )

@app.route("/owner/generate-key", methods=["POST"])
@owner_required
def generate_key():
    note = request.form.get("note", "").strip()
    code = f"XENON-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    keys = read_json(KEYS_FILE)
    keys.insert(0, {"key": code, "note": note, "used": False, "used_by": None})
    write_json(KEYS_FILE, keys)
    add_log("Anahtar Uretildi", "KURUCU", f"Anahtar: {code} | Not: {note}")
    flash(f"Yeni anahtar: {code}", "success")
    return redirect(url_for("owner_panel"))

@app.route("/owner/delete-key/<key_val>", methods=["POST"])
@owner_required
def delete_key(key_val):
    keys = [k for k in read_json(KEYS_FILE) if k["key"] != key_val]
    write_json(KEYS_FILE, keys)
    add_log("Anahtar Silindi", "KURUCU", f"Anahtar: {key_val}")
    flash("Anahtar silindi.", "success")
    return redirect(url_for("owner_panel"))

@app.route("/owner/toggle-ban/<email>", methods=["POST"])
@owner_required
def toggle_ban(email):
    users = read_json(USERS_FILE)
    for u in users:
        if u["email"] == email:
            u["banned"] = not u.get("banned", False)
            write_json(USERS_FILE, users)
            durum = "Askida" if u["banned"] else "Aktif"
            add_log("Kullanici Durumu", "KURUCU", f"{email} -> {durum}")
            flash("Kullanici durumu guncellendi.", "success")
            break
    return redirect(url_for("owner_panel"))

@app.route("/owner/test-telegram", methods=["POST"])
@owner_required
def test_telegram():
    msg = request.form.get("custom_msg", "").strip()
    if send_telegram(f"Kurucu Mesaji:\n{msg}"):
        flash("Telegram bildirimi gonderildi!", "success")
    else:
        flash("Telegram gonderimi basarisiz! Token ve Chat ID kontrol edin.", "danger")
    return redirect(url_for("owner_panel"))

@app.route("/panel")
@login_required
def user_panel():
    if session.get("role") == "owner":
        return redirect(url_for("owner_panel"))
    return render_template_string(BASE_HTML, page="user")

@app.route("/panel/notify", methods=["POST"])
@login_required
def user_notify_owner():
    text = request.form.get("report_text", "").strip()
    if text:
        add_log("Kullanici Raporu", session.get("username", "Uye"), text, notify=True)
        flash("Mesajiniz Kurucu Telegram'ina iletildi.", "success")
    return redirect(url_for("user_panel"))

@app.route("/logout")
def logout():
    session.clear()
    flash("Cikis yapildi.", "success")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
