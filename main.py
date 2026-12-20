
import os
import time
import json
import sqlite3
import secrets
import hashlib
import threading
import urllib.request
import urllib.parse

from flask import Flask, request, session, redirect, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

APP_NAME = "XENON ULTURA"
PORT = int(os.environ.get("PORT", 10000))

OWNER_PASSWORD = os.environ.get("SAHIP_SIFRE", "")
SECRET_KEY = os.environ.get("SECRET_KEY", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "")

DB_PATH = os.environ.get("DB_PATH", "/tmp/xenon.db")

if not OWNER_PASSWORD or not SECRET_KEY:
    raise RuntimeError("SAHIP_SIFRE ve SECRET_KEY Render ayarlarına eklenmeli.")

os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True
)

# ---------------- DATABASE ----------------

def db():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""
        CREATE TABLE IF NOT EXISTS logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""
        CREATE TABLE IF NOT EXISTS access_keys(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            used INTEGER DEFAULT 0,
            created TEXT DEFAULT CURRENT_TIMESTAMP
        )""")

# ---------------- TELEGRAM ----------------

def telegram_send(message):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": OWNER_CHAT_ID,
        "text": message
    }).encode()

    try:
        req = urllib.request.Request(url, data=data)
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:
        print("Telegram gönderim hatası:", e)

def add_log(message):
    with db() as con:
        con.execute(
            "INSERT INTO logs(message) VALUES(?)",
            (message,)
        )
    print("[XENON LOG]", message)
    telegram_send("🔴 XENON LOG\n\n" + message)

def telegram_api(method, params=None):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    data = urllib.parse.urlencode(params or {}).encode()
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode())

def telegram_commands():
    offset = None

    while True:
        try:
            params = {"timeout": 20}
            if offset is not None:
                params["offset"] = offset

            result = telegram_api("getUpdates", params)

            for update in result.get("result", []):
                offset = update["update_id"] + 1

                msg = update.get("message", {})
                chat_id = str(msg.get("chat", {}).get("id", ""))
                command = msg.get("text", "").split("@")[0].strip()

                if chat_id != str(OWNER_CHAT_ID):
                    continue

                if command == "/start":
                    telegram_send(
                        "🛡 XENON ULTURA\n"
                        "/status - Sistem durumu\n"
                        "/log - Son loglar\n"
                        "/users - Kullanıcı sayısı"
                    )

                elif command == "/status":
                    telegram_send(
                        "🟢 XENON AKTİF\n"
                        f"Çalışma zamanı: {time.strftime('%H:%M:%S')}"
                    )

                elif command == "/users":
                    with db() as con:
                        count = con.execute(
                            "SELECT COUNT(*) FROM users"
                        ).fetchone()[0]
                    telegram_send(f"👥 Toplam kullanıcı: {count}")

                elif command == "/log":
                    with db() as con:
                        rows = con.execute(
                            "SELECT message, created FROM logs "
                            "ORDER BY id DESC LIMIT 10"
                        ).fetchall()

                    if not rows:
                        telegram_send("Henüz log bulunmuyor.")
                    else:
                        text = "📋 SON XENON LOGLARI\n\n"
                        for row in rows:
                            text += f"• {row['created']}\n{row['message']}\n\n"
                        telegram_send(text[:4000])

        except Exception as e:
            print("Telegram bot hatası:", e)
            time.sleep(5)

# ---------------- HTML ----------------

PAGE = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>XENON ULTURA</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#08090d;color:#eee;
 font-family:Arial,sans-serif;min-height:100vh
}
canvas{position:fixed;inset:0;z-index:-1}
main{max-width:850px;margin:35px auto;padding:15px}
.panel{
 background:rgba(15,15,22,.95);
 border:1px solid #9b1028;border-radius:15px;
 padding:25px;box-shadow:0 0 35px #a0002530
}
h1{color:#ff304b;letter-spacing:6px}
h2{color:#ff4058}
input,button{
 width:100%;padding:13px;margin:7px 0;
 border-radius:7px;border:1px solid #72202e;
 background:#11131a;color:white
}
button{background:#a50d2b;font-weight:bold;cursor:pointer}
button:hover{background:#e21d40}
.card{padding:15px;background:#17151b;border-radius:9px;margin:12px 0}
a{color:#ff536a}
small{color:#999}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
</style>
</head>
<body>
<canvas id="bg"></canvas>
<main><div class="panel">
<h1>XENON</h1>
<small>ULTURA SECURITY CONTROL SYSTEM</small>
<hr style="border-color:#4b1724">

{% if not role %}
<h2>Giriş sistemi</h2>

<h3>Kurucu girişi</h3>
<form method="post" action="/owner">
<input name="password" type="password" placeholder="Kurucu şifresi" required>
<button>GİRİŞ YAP</button>
</form>

<h3>Kullanıcı girişi</h3>
<form method="post" action="/login">
<input name="email" type="email" placeholder="E-posta" required>
<input name="password" type="password" placeholder="Şifre" required>
<button>GİRİŞ</button>
</form>

<h3>Kayıt oluştur</h3>
<form method="post" action="/register">
<input name="email" type="email" placeholder="E-posta" required>
<input name="password" type="password" placeholder="En az 8 karakter" required>
<button>KAYIT OL</button>
</form>

<h3>Anahtarla giriş</h3>
<form method="post" action="/keylogin">
<input name="key" placeholder="Erişim anahtarı" required>
<button>ANAHTARLA GİR</button>
</form>

{% else %}
<h2>KONTROL MERKEZİ</h2>
<div class="card">
Durum: <b style="color:#36dc8c">AKTİF</b><br>
Rol: {{ role }}
</div>

{% if role == "owner" %}
<div class="card">
<h3>Yönetim</h3>
<form method="post" action="/createkey">
<button>YENİ ERİŞİM ANAHTARI ÜRET</button>
</form>
<form method="post" action="/users">
<button>KULLANICILARI GÖR</button>
</form>
<form method="post" action="/logs">
<button>SON LOGLARI GÖR</button>
</form>
{% if result %}
<pre>{{ result }}</pre>
{% endif %}
</div>
{% else %}
<p>Kullanıcı paneline hoş geldin.</p>
{% endif %}

<form method="post" action="/logout">
<button>GÜVENLİ ÇIKIŞ</button>
</form>
{% endif %}
<p><small>XENON ULTURA // SYSTEM ONLINE</small></p>
</div></main>

<script>
const c=document.getElementById("bg"),x=c.getContext("2d");
let p=[];
function resize(){
 c.width=innerWidth;c.height=innerHeight;
 p=Array.from({length:65},()=>({
 x:Math.random()*c.width,y:Math.random()*c.height,
 vx:(Math.random()-.5)*.5,vy:(Math.random()-.5)*.5
 }));
}
function draw(){
 x.clearRect(0,0,c.width,c.height);
 p.forEach((a,i)=>{
 a.x+=a.vx;a.y+=a.vy;
 if(a.x<0||a.x>c.width)a.vx*=-1;
 if(a.y<0||a.y>c.height)a.vy*=-1;
 x.fillStyle="#ff304b";x.fillRect(a.x,a.y,2,2);
 for(let j=i+1;j<p.length;j++){
 let b=p[j],d=Math.hypot(a.x-b.x,a.y-b.y);
 if(d<120){
 x.strokeStyle="rgba(255,35,65,"+(1-d/120)*.3+")";
 x.beginPath();x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke();
 }
 }
 });
 requestAnimationFrame(draw);
}
resize();draw();onresize=resize;
</script>
</body></html>
"""

def render(role=None, result=""):
    return render_template_string(PAGE, role=role, result=result)

# ---------------- ROUTES ----------------

@app.route("/")
def home():
    return render(session.get("role"))

@app.route("/owner", methods=["POST"])
def owner_login():
    password = request.form.get("password", "")
    if secrets.compare_digest(password, OWNER_PASSWORD):
        session.clear()
        session["role"] = "owner"
        add_log("Kurucu panele giriş yaptı.")
        return redirect("/")
    add_log("Başarısız kurucu giriş denemesi.")
    return "Kurucu şifresi hatalı.", 401

@app.route("/register", methods=["POST"])
def register():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if len(password) < 8 or "@" not in email:
        return "Geçerli e-posta ve en az 8 karakterli şifre gerekli.", 400

    try:
        with db() as con:
            con.execute(
                "INSERT INTO users(email,password) VALUES(?,?)",
                (email, generate_password_hash(password))
            )
        add_log("Yeni kullanıcı kaydı: " + email)
        return "Kayıt başarılı. Ana sayfadan giriş yapabilirsin."
    except sqlite3.IntegrityError:
        return "Bu e-posta zaten kayıtlı.", 409

@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    with db() as con:
        user = con.execute(
            "SELECT * FROM users WHERE email=?", (email,)
        ).fetchone()

    if user and check_password_hash(user["password"], password):
        session.clear()
        session["role"] = "user"
        add_log("Kullanıcı giriş yaptı: " + email)
        return redirect("/")

    add_log("Başarısız kullanıcı giriş denemesi: " + email)
    return "Giriş bilgileri hatalı.", 401

@app.route("/keylogin", methods=["POST"])
def keylogin():
    key = request.form.get("key", "")

    with db() as con:
        item = con.execute(
            "SELECT * FROM access_keys WHERE key=? AND used=0",
            (key,)
        ).fetchone()

        if item:
            con.execute(
                "UPDATE access_keys SET used=1 WHERE id=?",
                (item["id"],)
            )

    if item:
        session.clear()
        session["role"] = "key-user"
        add_log("Erişim anahtarı kullanıldı.")
        return redirect("/")

    return "Anahtar geçersiz veya daha önce kullanılmış.", 401

@app.route("/createkey", methods=["POST"])
def create_key():
    if session.get("role") != "owner":
        return "Yetkisiz erişim.", 403

    key = secrets.token_urlsafe(24)

    with db() as con:
        con.execute(
            "INSERT INTO access_keys(key) VALUES(?)", (key,)
        )

    add_log("Kurucu yeni erişim anahtarı oluşturdu.")
    return render("owner", "YENİ ANAHTAR:\n" + key)

@app.route("/users", methods=["POST"])
def users():
    if session.get("role") != "owner":
        return "Yetkisiz erişim.", 403

    with db() as con:
        rows = con.execute(
            "SELECT id,email,created FROM users ORDER BY id DESC LIMIT 50"
        ).fetchall()

    result = "\n".join(
        f"{r['id']} | {r['email']} | {r['created']}" for r in rows
    ) or "Kullanıcı yok."

    return render("owner", result)

@app.route("/logs", methods=["POST"])
def logs():
    if session.get("role") != "owner":
        return "Yetkisiz erişim.", 403

    with db() as con:
        rows = con.execute(
            "SELECT message,created FROM logs ORDER BY id DESC LIMIT 30"
        ).fetchall()

    result = "\n".join(
        f"{r['created']} | {r['message']}" for r in rows
    ) or "Log yok."

    return render("owner", result)

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/")

# ---------------- START ----------------

init_db()

if BOT_TOKEN and OWNER_CHAT_ID:
    threading.Thread(
        target=telegram_commands,
        daemon=True
    ).start()
    print("Telegram log sistemi aktif.")
else:
    print("Telegram ayarlanmamış; panel Telegram olmadan çalışacak.")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
