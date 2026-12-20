
import os
import re
import json
import hmac
import time
import secrets
import hashlib
import threading
import urllib.parse
import urllib.request
from datetime import datetime
from functools import wraps

from flask import (
    Flask, request, redirect, url_for,
    session, render_template_string, flash
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

FOUNDER_PASSWORD = os.environ.get("kuzey2146", "")
BOT_TOKEN = os.environ.get("9077473218:AAEaGM9NPESDQSY9Z2TOgFCv7AaQsh86HhA", "")
OWNER_CHAT_ID = os.environ.get("8112587073", "")

DATA_DIR = os.environ.get("DATA_DIR", "/tmp/xenon_data")
os.makedirs(DATA_DIR, exist_ok=True)
DATA_FILE = os.path.join(DATA_DIR, "data.json")

lock = threading.RLock()


def load_data():
    with lock:
        if not os.path.exists(DATA_FILE):
            return {"users": [], "keys": [], "logs": []}
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                "users": data.get("users", []),
                "keys": data.get("keys", []),
                "logs": data.get("logs", [])
            }
        except (json.JSONDecodeError, OSError):
            return {"users": [], "keys": [], "logs": []}


def save_data(data):
    with lock:
        temp = DATA_FILE + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, DATA_FILE)


def log_event(message):
    data = load_data()
    data["logs"].insert(0, {
        "message": str(message)[:300],
        "time": datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    })
    data["logs"] = data["logs"][:200]
    save_data(data)


def telegram_send(message):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = urllib.parse.urlencode({
            "chat_id": OWNER_CHAT_ID,
            "text": message
        }).encode()
        req = urllib.request.Request(url, data=payload)
        urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        pass


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 200000
    ).hex()
    return salt, hashed


def verify_password(password, salt, hashed):
    _, check = hash_password(password, salt)
    return hmac.compare_digest(check, hashed)


def founder_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("founder"):
            return redirect(url_for("founder_login"))
        return fn(*args, **kwargs)
    return wrapper


def user_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


STYLE = """
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#080808;color:#eee;
 font-family:Arial,sans-serif;min-height:100vh;
 overflow-x:hidden
}
body:before{
 content:"";position:fixed;inset:0;z-index:-1;
 background:
 radial-gradient(circle at 20% 20%,#4b000033,transparent 35%),
 radial-gradient(circle at 80% 70%,#80000022,transparent 35%),
 linear-gradient(130deg,#080808,#160606,#080808);
}
body:after{
 content:"";position:fixed;inset:0;z-index:-1;
 background-image:
 linear-gradient(30deg,transparent 49.7%,#ff22220d 50%,transparent 50.3%),
 linear-gradient(150deg,transparent 49.7%,#ff22220d 50%,transparent 50.3%);
 background-size:90px 90px;
 animation:move 20s linear infinite;
}
@keyframes move{to{background-position:180px 180px}}
.wrap{width:min(900px,92%);margin:45px auto}
.panel{
 background:#111d;border:1px solid #6d1010;
 border-radius:15px;padding:25px;
 box-shadow:0 0 30px #ff000018
}
h1{color:#ff3030;letter-spacing:3px}
h2{color:#ff4545}
input,button{
 width:100%;padding:13px;margin:8px 0;
 border-radius:8px;border:1px solid #552020;
 background:#171717;color:white
}
button{
 background:#a90000;border:0;font-weight:bold;
 cursor:pointer
}
button:hover{background:#e00000}
a{color:#ff5555;text-decoration:none}
.card{
 background:#191111;padding:15px;margin:10px 0;
 border:1px solid #481515;border-radius:9px;
 overflow-wrap:anywhere
}
small{color:#aaa}
</style>
"""


def page(title, content):
    return render_template_string("""
    <!doctype html><html lang="tr"><head>
    <meta charset="utf-8"><meta name="viewport"
    content="width=device-width,initial-scale=1">
    <title>{{title}} | XENON</title>
    """ + STYLE + """
    </head><body><div class="wrap">
    <div class="panel">
    <h1>XENON</h1>
    <small>ADVANCED SECURITY PANEL</small>
    <hr style="border-color:#451010">
    {% with messages=get_flashed_messages() %}
      {% for message in messages %}
        <div class="card">{{message}}</div>
      {% endfor %}
    {% endwith %}
    """ + content + """
    </div></div></body></html>
    """, title=title)


@app.route("/")
def home():
    return page("Ana Sayfa", """
    <h2>Hoş geldin</h2>
    <p>XENON yönetim sistemine giriş yap.</p>
    <a href="/login">Kullanıcı girişi</a><br><br>
    <a href="/register">Kayıt ol</a><br><br>
    <a href="/founder">Kurucu paneli</a>
    """)


@app.route("/founder", methods=["GET", "POST"])
def founder_login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if FOUNDER_PASSWORD and hmac.compare_digest(
            password, FOUNDER_PASSWORD
        ):
            session.clear()
            session["founder"] = True
            log_event("Kurucu giriş yaptı")
            telegram_send("XENON: Kurucu giriş yaptı.")
            return redirect("/admin")
        flash("Kurucu şifresi hatalı veya ayarlanmamış.")
    return page("Kurucu Girişi", """
    <h2>Kurucu Girişi</h2>
    <form method="post">
    <input type="password" name="password"
    placeholder="Kurucu şifresi" required>
    <button>Giriş yap</button>
    </form>
    <a href="/">Geri dön</a>
    """)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        access_key = request.form.get("access_key", "").strip()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Geçerli bir e-posta gir.")
            return redirect("/register")
        if len(password) < 8:
            flash("Şifre en az 8 karakter olmalı.")
            return redirect("/register")

        data = load_data()
        if any(u["email"] == email for u in data["users"]):
            flash("Bu e-posta zaten kayıtlı.")
            return redirect("/register")

        key = next(
            (k for k in data["keys"]
             if k["code"] == access_key and not k["used"]),
            None
        )
        if not key:
            flash("Erişim anahtarı geçersiz.")
            return redirect("/register")

        salt, hashed = hash_password(password)
        data["users"].append({
            "email": email,
            "salt": salt,
            "password": hashed,
            "created": datetime.now().strftime("%d.%m.%Y %H:%M")
        })
        key["used"] = True
        save_data(data)
        log_event("Yeni kullanıcı: " + email)
        telegram_send("XENON yeni kayıt: " + email)
        flash("Kayıt başarılı. Giriş yapabilirsin.")
        return redirect("/login")

    return page("Kayıt", """
    <h2>Yeni Hesap</h2>
    <form method="post">
    <input name="email" type="email" placeholder="E-posta" required>
    <input name="password" type="password"
    placeholder="Şifre (en az 8 karakter)" required>
    <input name="access_key" placeholder="Erişim anahtarı" required>
    <button>Kayıt ol</button>
    </form>
    <a href="/login">Giriş yap</a>
    """)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        data = load_data()

        user = next(
            (u for u in data["users"] if u["email"] == email),
            None
        )
        if user and verify_password(
            password, user["salt"], user["password"]
        ):
            session.clear()
            session["user"] = email
            log_event("Kullanıcı giriş yaptı: " + email)
            return redirect("/dashboard")

        flash("E-posta veya şifre hatalı.")

    return page("Giriş", """
    <h2>Kullanıcı Girişi</h2>
    <form method="post">
    <input name="email" type="email" placeholder="E-posta" required>
    <input name="password" type="password" placeholder="Şifre" required>
    <button>Giriş yap</button>
    </form>
    <a href="/register">Hesap oluştur</a>
    """)


@app.route("/dashboard")
@user_required
def dashboard():
    return page("Panel", f"""
    <h2>Kullanıcı Paneli</h2>
    <div class="card">Hoş geldin: {session["user"]}</div>
    <a href="/logout">Çıkış yap</a>
    """)


@app.route("/admin")
@founder_required
def admin():
    data = load_data()
    users = "".join(
        f'<div class="card">{u["email"]}<br>'
        f'<small>{u["created"]}</small></div>'
        for u in data["users"]
    ) or "<p>Henüz kullanıcı yok.</p>"

    keys = "".join(
        f'<div class="card">{k["code"]} — '
        f'{"Kullanıldı" if k["used"] else "Aktif"}</div>'
        for k in data["keys"]
    ) or "<p>Anahtar yok.</p>"

    logs = "".join(
        f'<div class="card">{x["time"]}<br>{x["message"]}</div>'
        for x in data["logs"]
    ) or "<p>Log yok.</p>"

    return page("Kurucu Paneli", f"""
    <h2>Kurucu Paneli</h2>
    <div class="card">Kullanıcı sayısı: {len(data["users"])}</div>
    <div class="card">Anahtar sayısı: {len(data["keys"])}</div>
    <h2>Erişim Anahtarı Oluştur</h2>
    <form method="post" action="/create-key">
    <button>Anahtar oluştur</button>
    </form>
    <h2>Kullanıcılar</h2>{users}
    <h2>Erişim Anahtarları</h2>{keys}
    <h2>Sistem Logları</h2>{logs}
    <a href="/logout">Çıkış yap</a>
    """)


@app.route("/create-key", methods=["POST"])
@founder_required
def create_key():
    data = load_data()
    code = "XENON-" + secrets.token_hex(5).upper()
    data["keys"].append({"code": code, "used": False})
    save_data(data)
    log_event("Yeni erişim anahtarı oluşturuldu")
    flash("Oluşturulan anahtar: " + code)
    return redirect("/admin")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/health")
def health():
    return {"status": "ok", "app": "XENON"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
