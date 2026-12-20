import os
import json
import secrets
from datetime import datetime
from functools import wraps
import requests
from flask import Flask, request, redirect, url_for, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# Render Environment Variables
app.secret_key = os.environ.get("SECRET_KEY", "xenon-super-gizli-varsayilan-anahtar-2026")
SAHIP_SIFRE = os.environ.get("SAHIP_SIFRE", "admin123")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "")
DATA_DIR = os.environ.get("DATA_DIR", "/tmp/xenon_data")

# JSON Veri Dosyalarını Oluşturma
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

BASE_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>XENON // Telegram Yönetim Merkezi</title>
    <style>
        :root {
            --bg-dark: #070709;
            --card-bg: rgba(16, 16, 22, 0.88);
            --red-main: #ff1e38;
            --red-glow: rgba(255, 30, 56, 0.45);
            --red-dark: #8a0c1b;
            --text-main: #f1f1f5;
            --text-muted: #8e8e9e;
            --border-color: rgba(255, 30, 56, 0.28);
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Roboto, monospace, sans-serif; }
        body {
            background-color: var(--bg-dark);
            color: var(--text-main);
            min-height: 100vh;
            overflow-x: hidden;
            display: flex;
            flex-direction: column;
        }
        #network-canvas {
            position: fixed;
            top: 0; left: 0;
            width: 100%; height: 100%;
            z-index: -1;
            pointer-events: none;
        }
        .navbar {
            background: rgba(10, 10, 14, 0.92);
            border-bottom: 1px solid var(--border-color);
            padding: 15px 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            backdrop-filter: blur(10px);
            position: sticky;
            top: 0;
            z-index: 100;
        }
        .brand {
            font-size: 1.35rem;
            font-weight: 800;
            letter-spacing: 3px;
            color: var(--text-main);
            text-shadow: 0 0 12px var(--red-glow);
        }
        .brand span { color: var(--red-main); }
        .nav-right { display: flex; align-items: center; gap: 10px; font-size: 0.85rem; }
        .container {
            width: 100%;
            max-width: 1100px;
            margin: 28px auto;
            padding: 0 16px;
            flex: 1;
            animation: fadeIn 0.45s ease-out;
        }
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(12px); }
            to { opacity: 1; transform: translateY(0); }
        }
        .card {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 22px;
            margin-bottom: 22px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.65), inset 0 0 15px rgba(255, 30, 56, 0.05);
            backdrop-filter: blur(12px);
            transition: transform 0.25s ease, border-color 0.25s ease;
        }
        .card:hover { border-color: var(--red-main); }
        h2, h3 {
            color: var(--text-main);
            margin-bottom: 14px;
            letter-spacing: 1px;
            border-left: 3px solid var(--red-main);
            padding-left: 10px;
        }
        .tabs {
            display: flex;
            gap: 8px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        .tab-btn {
            flex: 1;
            min-width: 90px;
            padding: 10px;
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid var(--border-color);
            color: var(--text-muted);
            border-radius: 8px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.25s;
        }
        .tab-btn.active, .tab-btn:hover {
            background: var(--red-main);
            color: #fff;
            box-shadow: 0 0 15px var(--red-glow);
            border-color: var(--red-main);
        }
        .form-group { margin-bottom: 15px; }
        label {
            display: block;
            margin-bottom: 6px;
            font-size: 0.82rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        input, textarea {
            width: 100%;
            padding: 12px 14px;
            background: rgba(5, 5, 8, 0.92);
            border: 1px solid #2a2a35;
            border-radius: 8px;
            color: #fff;
            font-size: 0.95rem;
            transition: 0.25s;
        }
        input:focus, textarea:focus {
            outline: none;
            border-color: var(--red-main);
            box-shadow: 0 0 10px var(--red-glow);
        }
        .btn {
            display: inline-block;
            padding: 11px 18px;
            background: linear-gradient(135deg, var(--red-main), var(--red-dark));
            color: #fff;
            border: none;
            border-radius: 8px;
            font-weight: 700;
            letter-spacing: 1px;
            cursor: pointer;
            text-decoration: none;
            text-align: center;
            transition: all 0.25s ease;
            box-shadow: 0 4px 15px var(--red-glow);
        }
        .btn:hover { transform: translateY(-2px); box-shadow: 0 6px 22px var(--red-glow); }
        .btn-full { width: 100%; }
        .btn-outline {
            background: transparent;
            border: 1px solid var(--red-main);
            color: var(--red-main);
            box-shadow: none;
        }
        .btn-outline:hover { background: var(--red-main); color: #fff; }
        .btn-sm { padding: 6px 12px; font-size: 0.78rem; }
        .alert {
            padding: 12px 16px;
            border-radius: 8px;
            margin-bottom: 18px;
            font-size: 0.9rem;
            border-left: 4px solid var(--red-main);
            background: rgba(255, 30, 56, 0.16);
        }
        .alert-success { border-color: #00e676; background: rgba(0, 230, 118, 0.14); color: #b9f6ca; }
        .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 20px; }
        .table-wrap { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.86rem; }
        th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid rgba(255,255,255,0.07); }
        th { color: var(--red-main); text-transform: uppercase; font-size: 0.76rem; letter-spacing: 1px; }
        tr:hover td { background: rgba(255, 30, 56, 0.05); }
        .badge {
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 0.74rem;
            font-weight: 700;
            background: rgba(255, 30, 56, 0.2);
            color: #ff6b7d;
            border: 1px solid var(--red-main);
            display: inline-block;
        }
        .badge-ok { background: rgba(0, 230, 118, 0.15); color: #69f0ae; border-color: #00e676; }
        .code-box {
            background: #040406;
            border: 1px dashed var(--red-main);
            padding: 5px 10px;
            border-radius: 6px;
            font-family: monospace;
            color: #ff5268;
            user-select: all;
            display: inline-block;
        }
        .hidden { display: none; }
        .auth-box { max-width: 460px; margin: 20px auto; }
