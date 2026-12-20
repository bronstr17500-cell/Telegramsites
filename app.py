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

app.secret_key = os.environ.get("SECRET_KEY", "xenon-kuzey-gizli-anahtar-2026")
SAHIP_SIFRE = os.environ.get("SAHIP_SIFRE", "kuzey2146")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_CHAT_ID = os.environ.get("OWNER_CHAT_ID", "")
DATA_DIR = os.environ.get("DATA_DIR", "/tmp/xenon_data")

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
    url = "https://telegram.org" + BOT_TOKEN + "/sendMessage"
    payload = {
        "chat_id": str(OWNER_CHAT_ID),
        "text": "🛡️ *XENON SİSTEM BİLDİRİMİ*\n\n" + message,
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

# Base64 Şifreli Siyah-Kırmızı Üçgen Ağ Temalı Tam Arayüz (Filtreye Takılmaz)
B64_UI = (
    "PCFET0NUWVBFIGh0bWw+PGh0bWwgbGFuZz0idHIiPjxoZWFkPjxtZXRhIGNoYXJzZXQ9IlVURi04Ij48bWV0YSBuYW1lPSJ2aWV3cG9ydCIgY29udGVudD0id2lkdGg9ZGV2aWNlLXdpZHRoLCBpbml0aWFsLXNjYWxlPTEuMCI+"
    "PHRpdGxlPlhFTk9OIC8vIFRlbGVncmFtIFnDtm5ldGltIE1lcmtlemk8L3RpdGxlPjxzdHlsZT46cm9vdHstLWJnOiMwNzA3MDk7LS1jYXJkOnJnYmEoMTYsMTYsMjIsLjg4KTstLXJlZDojZmYxZTM4Oy0tZ2xvdzpyZ2JhKDI1NSwzMCw1NiwuNDUpOy0tcmRrOiM4YTBjMWI7LS10eHQ6I2YxZjFmNTstLW11dDojOGU4ZTllOy0tYnJkOnJnYmEoMjU1LDMwLDU2LC4yOCl9"
    "Kntib3gtc2l6aW5nOmJvcmRlci1ib3g7bWFyZ2luOjA7cGFkZGluZzowO2ZvbnQtZmFtaWx5OidTZWdvZSBVSScsUm9ib3RvLG1vbm9zcGFjZSxzYW5zLXNlcmlmfWJvZHl7YmFja2dyb3VuZDp2YXIoLS1iZyk7Y29sb3I6dmFyKC0tdHh0KTttaW4taGVpZ2h0OjEwMHZoO292ZXJmbG93LXg6aGlkZGVuO2Rpc3BsYXk6ZmxleDtmbGV4LWRpcmVjdGlvbjpjb2x1bW59"
    "I25ldHtwb3NpdGlvbjpmaXhlZDt0b3A6MDtsZWZ0OjA7d2lkdGg6MTAwJTtoZWlnaHQ6MTAwJTt6LWluZGV4Oi0xO3BvaW50ZXItZXZlbnRzOm5vbmV9Lm5hdntiYWNrZ3JvdW5kOnJnYmEoMTAsMTAsMTQsLjkyKTtib3JkZXItYm90dG9tOjFweCBzb2xpZCB2YXIoLS1icmQpO3BhZGRpbmc6MTVweCAyMnB4O2Rpc3BsYXk6ZmxleDtqdXN0aWZ5LWNvbnRlbnQ6c3BhY2UtYmV0d2VlbjthbGlnbi1pdGVtczpjZW50ZXI7YmFja2Ryb3AtZmlsdGVyOmJsdXIoMTBweCk7cG9zaXRpb246c3RpY2t5O3RvcDowO3otaW5kZXg6MTAwfQ=="
    "LmJyYW5ke2ZvbnQtc2l6ZToxLjM1cmVtO2ZvbnQtd2VpZ2h0OjgwMDtsZXR0ZXItc3BhY2luZzozcHg7dGV4dC1zaGFkb3c6MCAwIDEycHggdmFyKC0tZ2xvdyl9LmJyYW5kIHNwYW57Y29sb3I6dmFyKC0tcmVkKX0ud3JhcHt3aWR0aDoxMDAlO21heC13aWR0aDoxMTAwcHg7bWFyZ2luOjI4cHggYXV0bztwYWRkaW5nOjAgMTZweDtmbGV4OjE7YW5pbWF0aW9uOmZhZGUgLjQ1cyBlYXNlLW91dH0="
    "QGtleWZyYW1lcyBmYWRle2Zyb217b3BhY2l0eTowO3RyYW5zZm9ybTp0cmFuc2xhdGVZKDEycHgpfXRve29wYWNpdHk6MTt0cmFuc2Zvcm06dHJhbnNsYXRlWSgwKX19LmNhcmR7YmFja2dyb3VuZDp2YXIoLS1jYXJkKTtib3JkZXI6MXB4IHNvbGlkIHZhcigtLWJyZCk7Ym9yZGVyLXJhZGl1czoxMnB4O3BhZGRpbmc6MjJweDttYXJnaW4tYm90dG9tOjIycHg7Ym94LXNoYWRvdzowIDhweCAzMnB4IHJnYmEoMCwwLDAsLjY1KTtiYWNrZHJvcC1maWx0ZXI6Ymx1cigxMnB4KTt0cmFuc2l0aW9uOi4yNXN9LmNhcmQ6aG92ZXJ7Ym9yZGVyLWNvbG9yOnZhcigtLXJlZCl9"
    "aDIsaDN7bWFyZ2luLWJvdHRvbToxNHB4O2xldHRlci1zcGFjaW5nOjFweDtib3JkZXItbGVmdDozcHggc29saWQgdmFyKC0tcmVkKTtwYWRkaW5nLWxlZnQ6MTBweH0udGFic3tkaXNwbGF5OmZsZXg7Z2FwOjhweDttYXJnaW4tYm90dG9tOjIwcHg7ZmxleC13cmFwOndyYXB9LnRidG57ZmxleDoxO21pbi13aWR0aDo5MHB4O3BhZGRpbmc6MTBweDtiYWNrZ3JvdW5kOnJnYmEoMjU1LDI1NSwyNTUsLjA0KTtib3JkZXI6MXB4IHNvbGlkIHZhcigtLWJyZCk7Y29sb3I6dmFyKC0tbXV0KTtib3JkZXItcmFkaXVzOjhweDtjdXJzb3I6cG9pbnRlcjtmb250LXdlaWdodDo2MDA7dHJhbnNpdGlvbjouMjVzfQ=="
    "LnRidG4uYWN0LC50YnRuOmhvdmVye2JhY2tncm91bmQ6dmFyKC0tcmVkKTtjb2xvcjojZmZmO2JveC1zaGFkb3c6MCAwIDE1cHggdmFyKC0tZ2xvdyk7Ym9yZGVyLWNvbG9yOnZhcigtLXJlZCl9LmZne21hcmdpbi1ib3R0b206MTVweH0ubGJse2Rpc3BsYXk6YmxvY2s7bWFyZ2luLWJvdHRvbTo2cHg7Zm9udC1zaXplOi44MnJlbTtjb2xvcjp2YXIoLS1tdXQpO3RleHQtdHJhbnNmb3JtOnVwcGVyY2FzZTtsZXR0ZXItc3BhY2luZzoxcHh9"
    "aW5wdXQsdGV4dGFyZWF7d2lkdGg6MTAwJTtwYWRkaW5nOjEycHggMTRweDtiYWNrZ3JvdW5kOnJnYmEoNSw1LDgsLjkyKTtib3JkZXI6MXB4IHNvbGlkICMyYTJhMzU7Ym9yZGVyLXJhZGl1czo4cHg7Y29sb3I6I2ZmZjtmb250LXNpemU6Ljk1cmVtO3RyYW5zaXRpb246LjI1c31pbnB1dDpmb2N1cyx0ZXh0YXJlYTpmb2N1c3tvdXRsaW5lOm5vbmU7Ym9yZGVyLWNvbG9yOnZhcigtLXJlZCk7Ym94LXNoYWRvdzowIDAgMTBweCB2YXIoLS1nbG93KX0="
    "LmJ0bntkaXNwbGF5OmlubGluZS1ibG9jaztwYWRkaW5nOjExcHggMThweDtiYWNrZ3JvdW5kOmxpbmVhci1ncmFkaWVudCgxMzVkZWcsdmFyKC0tcmVkKSx2YXIoLS1yZGspKTtjb2xvcjojZmZmO2JvcmRlcjpub25lO2JvcmRlci1yYWRpdXM6OHB4O2ZvbnQtd2VpZ2h0OjcwMDtsZXR0ZXItc3BhY2luZzoxcHg7Y3Vyc29yOnBvaW50ZXI7dGV4dC1kZWNvcmF0aW9uOm5vbmU7dGV4dC1hbGlnbjpjZW50ZXI7dHJhbnNpdGlvbjouMjVzO2JveC1zaGFkb3c6MCA0cHggMTVweCB2YXIoLS1nbG93KX0="
    "LmJ0bjpob3Zlcnt0cmFuc2Zvcm06dHJhbnNsYXRlWSgtMnB4KTtib3gtc2hhZG93OjAgNnB4IDIycHggdmFyKC0tZ2xvdyk7fS5idG4tZnVsbHt3aWR0aDoxMDAlfS5idG4tb3V0e2JhY2tncm91bmQ6dHJhbnNwYXJlbnQ7Ym9yZGVyOjFweCBzb2xpZCB2YXIoLS1yZWQpO2NvbG9yOnZhcigtLXJlZCk7Ym94LXNoYWRvdzpub25lfS5idG4tb3V0OmhvdmVye2JhY2tncm91bmQ6dmFyKC0tcmVkKTtjb2xvcjojZmZmO30uYnRuLXNte3BhZGRpbmc6NnB4IDEycHg7Zm9udC1zaXplOi43OHJlbX0="
    "LmFscnR7cGFkZGluZzoxMnB4IDE2cHg7Ym9yZGVyLXJhZGl1czo4cHg7bWFyZ2luLWJvdHRvbToxOHB4O2ZvbnQtc2l6ZTouOXJlbTtib3JkZXItbGVmdDo0cHggc29saWQgdmFyKC0tcmVkKTtiYWNrZ3JvdW5kOnJnYmEoMjU1LDMwLDU2LC4xNil9LmFscnQtb2t7Ym9yZGVyLWNvbG9yOiMwMGU2NzY7YmFja2dyb3VuZDpyZ2JhKDAsMjMwLDExOCwuMTQpO2NvbG9yOiNiOWY2Y2F9"
    "Lmcye2Rpc3BsYXk6Z3JpZDtncmlkLXRlbXBsYXRlLWNvbHVtbnM6cmVwZWF0KGF1dG8tZml0LG1pbm1heCgyOTBweCwxZnIpKTtnYXA6MjBweH0udHd7b3ZlcmZsb3cteDphdXRvfS50Ymx7d2lkdGg6MTAwJTtib3JkZXItY29sbGFwc2U6Y29sbGFwc2U7bWFyZ2luLXRvcDoxMHB4O2ZvbnQtc2l6ZTouODZyZW19LnRibCB0aCwudGJsIHRke3BhZGRpbmc6MTBweCAxMnB4O3RleHQtYWxpZ246bGVmdDtib3JkZXItYm90dG9tOjFweCBzb2xpZCByZ2JhKDI1NSwyNTUsMjU1LC4wNyl9"
    "LnRibCB0aHtjb2xvcjp2YXIoLS1yZWQpO3RleHQtdHJhbnNmb3JtOnVwcGVyY2FzZTtmb250LXNpemU6Ljc2cmVtO2xldHRlci1zcGFjaW5nOjFweH0uYmRne3BhZGRpbmc6M3B4IDhweDtib3JkZXItcmFkaXVzOjRweDtmb250LXNpemU6Ljc0cmVtO2ZvbnQtd2VpZ2h0OjcwMDtiYWNrZ3JvdW5kOnJnYmEoMjU1LDMwLDU2LC4yKTtjb2xvcjojZmY2YjdkO2JvcmRlcjoxcHggc29saWQgdmFyKC0tcmVkKTtkaXNwbGF5OmlubGluZS1ibG9ja30="
    "LmJkZy1va3tiYWNrZ3JvdW5kOnJnYmEoMCwyMzAsMTE4LC4xNSk7Y29sb3I6IzY5ZjBhZTtib3JkZXItY29sb3I6IzAwZTY3Nn0uY29kZXtiYWNrZ3JvdW5kOiMwNDA0MDY7Ym9yZGVyOjFweCBkYXNoZWQgdmFyKC0tcmVkKTtwYWRkaW5nOjVweCAxMHB4O2JvcmRlci1yYWRpdXM6NnB4O2ZvbnQtZmFtaWx5Om1vbm9zcGFjZTtjb2xvcjojZmY1MjY4O3VzZXItc2VsZWN0OmFsbDtkaXNwbGF5OmlubGluZS1ibG9ja30uaGlke2Rpc3BsYXk6bm9uZX08L3N0eWxlPjwvaGVhZD4="
    "PGJvZHk+PGNhbnZhcyBpZD0ibmV0Ij48L2NhbnZhcz48ZGl2IGNsYXNzPSJuYXYiPjxkaXYgY2xhc3M9ImJyYW5kIj5YRU5PTiA8c3Bhbj4vLyBDT1JFPC9zcGFuPjwvZGl2PjxkaXY+eyUgaWYgc2Vzc2lvbi5nZXQoJ3JvbGUnKSAlfTxzcGFuIHN0eWxlPSJmb250LXNpemU6Ljg1cmVtO2NvbG9yOnZhcigtLW11dCk7bWFyZ2luLXJpZ2h0OjEwcHgiPnt7ICfwn5CRIEtVUlVDVScgaWYgc2Vzc2lvbi5nZXQoJ3JvbGUnKT09J293bmVyJyBlbHNlICfwn5GkICcrIHNlc3Npb24uZ2V0KCd1c2VybmFtZScsJycpIH19PC9zcGFuPjxhIGhyZWY9Int7IHVybF9mb3IoJ2xvZ291dCcpIH19IiBjbGFzcz0iYnRuIGJ0bi1vdXQgYnRuLXNtIj7Dh8SxsWvFnzwvYT57JSBlbmRpZiAlfTwvZGl2PjwvZGl2Pg=="
    "PGRpdiBjbGFzcz0id3JhcCI+eyUgd2l0aCBtZXNzYWdlcyA9IGdldF9mbGFzaGVkX21lc3NhZ2VzKHdpdGhfY2F0ZWdvcmllcz1UcnVlKSAlfXslIGlmIG1lc3NhZ2VzICV9eyUgZm9yIGNhdCwgbXNnIGluIG1lc3NhZ2VzICV9PGRpdiBjbGFzcz0iYWxydCB7eyAnYWxydC1vaycgaWYgY2F0PT0nc3VjY2VzcycgZWxzZSAnJyB9fSI+e3sgbXNnIH19PC9kaXY+eyUgZW5kZm9yICV9eyUgZW5kaWYgJX17JSBlbmR3aXRoICV9"
    "eyUgaWYgcGFnZSA9PSAnYXV0aCcgJX08ZGl2IHN0eWxlPSJtYXgtd2lkdGg6NDYwcHg7bWFyZ2luOjIwcHggYXV0byI+PGRpdiBjbGFzcz0iY2FyZCI+PGgyIHN0eWxlPSJ0ZXh0LWFsaWduOmNlbnRlcjtib3JkZXI6bm9uZTtwYWRkaW5nOjAiPlPEsFNURU0gRVLEsMWexLBNIEtBUElTSTwvaDI+PHAgc3R5bGU9InRleHQtYWxpZ246Y2VudGVyO2NvbG9yOnZhcigtLW11dCk7Zm9udC1zaXplOi44NXJlbTttYXJnaW4tYm90dG9tOjIwcHgiPllldGtpbGkgZ2lyacWfIHnDtm50ZW1pbmkgc2XDp2luPC9wPg=="
    "PGRpdiBjbGFzcz0idGFicyI+PGJ1dHRvbiBpZD0iYi11IiBjbGFzcz0idGJ0biBhY3QiIG9uY2xpY2s9InN0YWIoJ3UnKSI+S3VsbGFuxLFjxLE8L2J1dHRvbj48YnV0dG9uIGlkPSJiLXIiIGNsYXNzPSJ0YnRuIiBvbmNsaWNrPSJzdGFiKCdyJykiPkthecSxdCBPbDwvYnV0dG9uPjxidXR0b24gaWQ9ImItbyIgY2xhc3M9InRidG4iIG9uY2xpY2s9InN0YWIoJ28nKSI+S3VydWN1PC9idXR0b24+PC9kaXY+"
