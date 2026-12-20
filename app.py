import os
import sqlite3
import secrets
import hashlib
import hmac
import html
import threading
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

import requests
from flask import (
    Flask, request, redirect, url_for,
    session, render_template_string, flash
)

# ---------------- CONFIG ----------------

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

DB_PATH = os.environ.get("DB_PATH", "/tmp/xenon.db")
OWNER_PASSWORD = os.environ.get("SAHIP_SIFRE", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "")

if not OWNER_PASSWORD:
    raise RuntimeError("SAHIP_SIFRE ortam değişkeni ayarlanmamış.")

# ---------------- DATABASE ----------------

def connect():
    folder = os.path.dirname(DB_PATH)
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(DB_PATH, timeout=20)
    db.row_factory = sqlite3.Row
    return db


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def init_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS access_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_hash TEXT UNIQUE NOT NULL,
                key_preview TEXT NOT NULL,
                used_by TEXT,
                created TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                created TEXT NOT NULL
            )
        """)


init_db()

# ---------------- SECURITY ----------------

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        300000
    ).hex()


def hash_key(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    submitted = request.form.get("csrf", "")
    stored = session.get("csrf", "")
    return bool(stored) and hmac.compare_digest(submitted, stored)


@app.before_request
def security_headers():
    pass


@app.after_request
def add_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
    PERMANENT_SESSION_LIFETIME=3600
)


# ---------------- TELEGRAM & LOGS ----------------

def telegram_send(message):
    if not BOT_TOKEN or not OWNER_CHAT_ID:
        return

    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={
                "chat_id": OWNER_CHAT_ID,
                "text": message[:4000]
            },
            timeout=8
        )
    except requests.RequestException:
        pass


def log_event(message):
    try:
        with connect() as db:
            db.execute(
                "INSERT INTO logs(message, created) VALUES (?, ?)",
                (message[:500], now())
            )

        threading.Thread(
            target=telegram_send,
            args=("XENON LOG\n" + message[:3500],),
            daemon=True
        ).start()
    except sqlite3.Error:
        app.logger.exception("Log kaydedilemedi")


# ---------------- AUTH ----------------

def owner_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "owner":
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def user_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "user":
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


# ---------------- DESIGN ----------------

BASE = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>XENON CONTROL</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#07080c;color:#eee;
 font-family:Arial,sans-serif;min-height:100vh;
 overflow-x:hidden
}
canvas{position:fixed;inset:0;z-index:-1;opacity:.38}
header{
 padding:22px;text-align:center;
 border-bottom:1px solid #5c1025;
 background:rgba(12,8,13,.94)
}
h1{
 color:#ff254b;letter-spacing:7px;
 text-shadow:0 0 20px #d00035;
 margin:0 0 7px
}
main{
 width:min(94%,850px);margin:35px auto;padding:25px;
 background:rgba(15,16,23,.96);
 border:1px solid #6d1930;border-radius:12px;
 box-shadow:0 0 35px rgba(170,0,45,.18)
}
h2{color:#ff3658}
h3{color:#ff7188}
input,button{
 width:100%;padding:13px;margin:8px 0;
 border-radius:6px;border:1px solid #542033;
 background:#090b11;color:white;font-size:15px
}
button{
 background:#a30d31;border:0;font-weight:bold;
 cursor:pointer;transition:.2s
}
button:hover{background:#ed1745;box-shadow:0 0 15px #b90036}
a{color:#ff657e}
.item{
 background:#10131b;border:1px solid #421b2b;
 padding:13px;margin:9px 0;border-radius:7px;
 overflow-wrap:anywhere
}
.small{color:#999;font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
.stat{padding:18px;background:#11141c;border:1px solid #492033;border-radius:8px}
.stat b{display:block;color:#ff3658;font-size:25px;margin-top:7px}
.notice{padding:12px;background:#25101a;border:1px solid #81223b;border-radius:7px;margin:12px 0}
hr{border:0;border-top:1px solid #44202d;margin:22px 0}
nav{display:flex;gap:14px;flex-wrap:wrap;margin:15px 0}
nav a{text-decoration:none}
footer{text-align:center;color:#666;padding:20px;font-size:12px}
</style>
</head>
<body>
<canvas id="network"></canvas>
<header>
<h1>X E N O N</h1>
<div class="small">SECURE CONTROL SYSTEM • CONTROL PANEL</div>
</header>
<main>
{% with messages = get_flashed_messages() %}
{% for message in messages %}
<div class="notice">{{ message }}</div>
{% endfor %}
{% endwith %}
{{ content|safe }}
</main>
<footer>XENON CONTROL SYSTEM</footer>
<script>
const c=document.getElementById("network");
const x=c.getContext("2d");
let w,h,points=[];
function resize(){
 w=c.width=innerWidth;
 h=c.height=innerHeight;
 points=Array.from({length:55},()=>({
  x:Math.random()*w,y:Math.random()*h,
  vx:(Math.random()-.5)*.45,
  vy:(Math.random()-.5)*.45
 }));
}
function draw(){
 x.clearRect(0,0,w,h);
 points.forEach((p,i)=>{
  p.x+=p.vx;p.y+=p.vy;
  if(p.x<0||p.x>w)p.vx*=-1;
  if(p.y<0||p.y>h)p.vy*=-1;
  x.fillStyle="#ff244b";
  x.fillRect(p.x,p.y,2,2);
  for(let j=i+1;j<points.length;j++){
   const q=points[j];
   const d=Math.hypot(p.x-q.x,p.y-q.y);
   if(d<120){
    x.strokeStyle="rgba(255,35,75,"+(1-d/120)*.3+")";
    x.beginPath();x.moveTo(p.x,p.y);x.lineTo(q.x,q.y);x.stroke();
   }
  }
 });
 requestAnimationFrame(draw);
}
addEventListener("resize",resize);
resize();draw();
</script>
</body>
</html>
"""


def page(content):
    return render_template_string(BASE, content=content)


def csrf_input():
    return f'<input type="hidden" name="csrf" value="{html.escape(csrf_token())}">'


# ---------------- LOGIN ----------------

@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("role") == "owner":
        return redirect(url_for("admin"))

    if session.get("role") == "user":
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        if not check_csrf():
            flash("Güvenlik doğrulaması başarısız.")
            return redirect(url_for("login"))

        mode = request.form.get("mode", "user")
        password = request.form.get("password", "")

        if mode == "owner":
            if hmac.compare_digest(password, OWNER_PASSWORD):
                session.clear()
                session.permanent = True
                session["role"] = "owner"
                log_event("Kurucu oturum açtı.")
                return redirect(url_for("admin"))

            log_event("Başarısız kurucu giriş denemesi.")

        else:
            email = request.form.get("email", "").strip().lower()

            with connect() as db:
                user = db.execute(
                    "SELECT * FROM users WHERE email=?",
                    (email,)
                ).fetchone()

            if user:
                expected = hash_password(password, user["salt"])
                if hmac.compare_digest(expected, user["password_hash"]):
                    session.clear()
                    session.permanent = True
                    session["role"] = "user"
                    session["email"] = email
                    log_event("Kullanıcı giriş yaptı: " + email)
                    return redirect(url_for("dashboard"))

            log_event("Başarısız kullanıcı giriş denemesi.")

        flash("Giriş bilgileri hatalı.")

    content = f"""
    <h2>GİRİŞ SİSTEMİ</h2>
    <form method="post">
      {csrf_input()}
      <input type="hidden" name="mode" value="user">
      <h3>Kullanıcı girişi</h3>
      <input name="email" type="email" placeholder="E-posta" required maxlength="180">
      <input name="password" type="password" placeholder="Şifre" required>
      <button type="submit">KULLANICI GİRİŞİ</button>
    </form>
    <hr>
    <form method="post">
      {csrf_input()}
      <input type="hidden" name="mode" value="owner">
      <h3>Kurucu girişi</h3>
      <input name="password" type="password" placeholder="Kurucu şifresi" required>
      <button type="submit">KURUCU PANELİ</button>
    </form>
    <p class="small">Hesabın yok mu? <a href="/register">Kayıt oluştur</a></p>
    """
    return page(content)


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not check_csrf():
            flash("Güvenlik doğrulaması başarısız.")
            return redirect(url_for("register"))

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        access_key = request.form.get("access_key", "").strip()

        if len(email) > 180 or "@" not in email:
            flash("Geçerli bir e-posta gir.")
            return redirect(url_for("register"))

        if len(password) < 10:
            flash("Şifre en az 10 karakter olmalı.")
            return redirect(url_for("register"))

        if len(access_key) < 10:
            flash("Geçerli bir erişim anahtarı gir.")
            return redirect(url_for("register"))

        salt = secrets.token_hex(16)
        password_hash = hash_password(password, salt)
        key_hash = hash_key(access_key)

        try:
            with connect() as db:
                key_row = db.execute(
                    "SELECT * FROM access_keys WHERE key_hash=? AND used_by IS NULL",
                    (key_hash,)
                ).fetchone()

                if not key_row:
                    flash("Erişim anahtarı geçersiz veya kullanılmış.")
                    return redirect(url_for("register"))

                db.execute(
                    "INSERT INTO users(email,password_hash,salt,created) VALUES(?,?,?,?)",
                    (email, password_hash, salt, now())
                )

                db.execute(
                    "UPDATE access_keys SET used_by=? WHERE id=?",
                    (email, key_row["id"])
                )

            log_event("Yeni kullanıcı kaydoldu: " + email)
            flash("Kayıt başarılı. Giriş yapabilirsin.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Bu e-posta zaten kayıtlı.")
            return redirect(url_for("register"))

    content = f"""
    <h2>YENİ HESAP</h2>
    <form method="post">
      {csrf_input()}
      <input type="email" name="email" placeholder="E-posta" required maxlength="180">
      <input type="password" name="password" placeholder="Şifre (en az 10 karakter)" required minlength="10">
      <input type="text" name="access_key" placeholder="Erişim anahtarı" required>
      <button type="submit">HESAP OLUŞTUR</button>
    </form>
    <p><a href="/">Giriş sayfasına dön</a></p>
    """
    return page(content)


# ---------------- USER DASHBOARD ----------------

@app.route("/dashboard")
@user_required
def dashboard():
    email = html.escape(session.get("email", ""))

    content = f"""
    <h2>KULLANICI PANELİ</h2>
    <div class="item">Hoş geldin: <b>{email}</b></div>
    <div class="item">Hesabın aktif.</div>
    <a href="/logout">Oturumu kapat</a>
    """
    return page(content)


# ---------------- ADMIN PANEL ----------------

@app.route("/admin")
@owner_required
def admin():
    with connect() as db:
        user_count = db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        key_count = db.execute(
            "SELECT COUNT(*) FROM access_keys WHERE used_by IS NULL"
        ).fetchone()[0]

        log_count = db.execute(
            "SELECT COUNT(*) FROM logs"
        ).fetchone()[0]

        users = db.execute(
            "SELECT email,created FROM users ORDER BY id DESC LIMIT 30"
        ).fetchall()

        logs = db.execute(
            "SELECT message,created FROM logs ORDER BY id DESC LIMIT 30"
        ).fetchall()

        keys = db.execute(
            "SELECT key_preview,used_by,created FROM access_keys ORDER BY id DESC LIMIT 20"
        ).fetchall()

    user_html = "".join(
        f'<div class="item">{html.escape(u["email"])}'
        f'<div class="small">{html.escape(u["created"])}</div></div>'
        for u in users
    ) or '<div class="item">Henüz kullanıcı yok.</div>'

    log_html = "".join(
        f'<div class="item">{html.escape(l["message"])}'
        f'<div class="small">{html.escape(l["created"])}</div></div>'
        for l in logs
    ) or '<div class="item">Henüz log yok.</div>'

    key_html = "".join(
        f'<div class="item">{html.escape(k["key_preview"])}'
        f'<div class="small">Durum: {("Kullanıldı: " + html.escape(k["used_by"])) if k["used_by"] else "Kullanılabilir"}'
        f' • {html.escape(k["created"])}</div></div>'
        for k in keys
    ) or '<div class="item">Henüz anahtar yok.</div>'

    content = f"""
    <h2>KURUCU KONTROL PANELİ</h2>
    <nav>
      <a href="/admin">Panel</a>
      <a href="/logout">Çıkış yap</a>
    </nav>

    <div class="grid">
      <div class="stat">Kayıtlı kullanıcı<b>{user_count}</b></div>
      <div class="stat">Boş erişim anahtarı<b>{key_count}</b></div>
      <div class="stat">Toplam log<b>{log_count}</b></div>
    </div>

    <hr>
    <h3>ERİŞİM ANAHTARI OLUŞTUR</h3>
    <form method="post" action="/admin/create-key">
      {csrf_input()}
      <button type="submit">YENİ ANAHTAR ÜRET</button>
    </form>

    <h3>KULLANICILAR</h3>
    {user_html}

    <h3>ERİŞİM ANAHTARLARI</h3>
    {key_html}

    <h3>SİSTEM LOGLARI</h3>
    {log_html}
    """
    return page(content)


# ---------------- CREATE KEY ----------------

@app.route("/admin/create-key", methods=["POST"])
@owner_required
def create_key():
    if not check_csrf():
        flash("Güvenlik doğrulaması başarısız.")
        return redirect(url_for("admin"))

    key = "XENON-" + secrets.token_urlsafe(18)
    preview = key[:12] + "..."

    with connect() as db:
        db.execute(
            "INSERT INTO access_keys(key_hash,key_preview,created) VALUES(?,?,?)",
            (hash_key(key), preview, now())
        )

    log_event("Kurucu yeni erişim anahtarı oluşturdu.")

    content = f"""
    <h2>ANAHTAR OLUŞTURULDU</h2>
    <div class="notice">Bu anahtarı şimdi kopyala. Güvenlik nedeniyle tekrar gösterilmeyecek.</div>
    <div class="item" id="newkey">{html.escape(key)}</div>
    <button onclick="navigator.clipboard.writeText(document.getElementById('newkey').innerText)">ANAHTARI KOPYALA</button>
    <p><a href="/admin">Kurucu paneline dön</a></p>
    """
    return page(content)


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    role = session.get("role")
    session.clear()

    if role == "owner":
        log_event("Kurucu oturumu kapattı.")
    elif role == "user":
        log_event("Kullanıcı oturumu kapattı.")

    return redirect(url_for("login"))


# ---------------- HEALTH CHECK ----------------

@app.route("/health")
def health():
    try:
        with connect() as db:
            db.execute("SELECT 1")
        return {"status": "ok", "database": "connected"}, 200
    except Exception:
        app.logger.exception("Health check failed")
        return {"status": "error"}, 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))