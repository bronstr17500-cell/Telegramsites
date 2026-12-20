import os, re, json, time, random, string, base64, socket, ssl, threading
import urllib.request, urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOT_TOKEN = os.getenv("BOT_TOKEN", "9077473218:AAEIIUi8lnePXQTsnVWqFCXl0g20_7tj5T8").strip()
SAHIP_SIFRE = "2146kuzey"
PORT = int(os.getenv("PORT", 10000))
DOSYA = "xenon_pro.json"
API = "https://telegram.org" + BOT_TOKEN
ctx = ssl._create_unverified_context()

AI_ROLLER = {
    "Normal Asistan": "Sen yardımcı ve zeki bir VIP asistansın. Akıcı Türkçe cevap ver.",
    "Kod Yazarı": "Sen uzman bir Python geliştiricisisin. Temiz kod ve kısa Türkçe açıklama ver.",
    "Siber Güvenlik": "Sen etik hackerlık ve ağ güvenliği uzmanısın. Eğitici Türkçe bilgi ver.",
    "İngilizce Hocası": "Sen profesyonel bir İngilizce öğretmenisin. Hataları düzelt ve Türkçe açıkla.",
    "Kanka Modu": "Sen kullanıcının samimi kankasısın. Doğal, sıcak ve esprili Türkçe konuş."
}

v = {
    "users": {}, "dondurulmus": {}, "keys": {}, "xp": {}, "kasa": {},
    "notlar": {}, "klanlar": {}, "uye_klan": {}, "cekilis": None,
    "destek": [], "giris_serisi": {}, "kutu_zaman": {}, "ai_rol": {},
    "son_cevap": {}, "sahipler": [], "bakim": False, "off": 0
}

if os.path.exists(DOSYA):
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            d = json.load(f)
        for k in v:
            d.setdefault(k, v[k])
        v = d
    except Exception:
        pass

def kaydet():
    try:
        with open(DOSYA, "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def vip_aktif(uid):
    uid = str(uid)
    if uid in v["sahipler"] or uid in v["dondurulmus"]:
        return True
    if uid in v["users"]:
        if v["users"][uid] == 0 or v["users"][uid] > time.time():
            return True
        del v["users"][uid]
        kaydet()
    return False

def kalan_metin(uid):
    uid = str(uid)
    if uid in v["sahipler"]:
        return "SINIRSIZ (ROOT)"
    if uid in v["dondurulmus"]:
        k = int(v["dondurulmus"][uid])
        return f"DONDURULDU ({k//3600}s {(k%3600)//60}dk)"
    if uid in v["users"]:
        b = v["users"][uid]
        if b == 0:
            return "SINIRSIZ VIP"
        k = int(b - time.time())
        if k <= 0:
            del v["users"][uid]
            kaydet()
            return "SURE DOLDU"
        return f"{k//86400}g {(k%86400)//3600}s {(k%3600)//60}dk"
    return "STANDART UYE"

def vip_ekle(uid, sn):
    uid = str(uid)
    if sn == 0:
        v["users"][uid] = 0
        v["dondurulmus"].pop(uid, None)
    elif uid in v["dondurulmus"]:
        v["dondurulmus"][uid] += sn
    else:
        m = v["users"].get(uid, 0)
        if m == 0 and uid in v["users"]:
            return
        v["users"][uid] = (m if m > time.time() else time.time()) + sn
    kaydet()

def key_uret(sn):
    k = "XENON-" + "".join(random.choices("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", k=8))
    v["keys"][k] = sn
    kaydet()
    return k

def ai_sor(uid, mesaj):
    uid = str(uid)
    rol = AI_ROLLER.get(v["ai_rol"].get(uid, "Normal Asistan"))
    try:
        payload = json.dumps({
            "model": "openai",
            "messages": [{"role": "system", "content": rol}, {"role": "user", "content": mesaj}],
            "seed": random.randint(1, 99999)
        }).encode("utf-8")
        req = urllib.request.Request("https://pollinations.ai", data=payload, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=25, context=ctx).read().decode("utf-8"))
        cevap = res["choices"][0]["message"]["content"].strip()
        if cevap:
            v["son_cevap"][uid] = cevap
            kaydet()
            return cevap
    except Exception:
        pass
    try:
        q = urllib.parse.quote(f"{rol}\nSoru: {mesaj}")
        cevap2 = urllib.request.urlopen(urllib.request.Request(f"https://pollinations.ai{q}", headers={"User-Agent": "Mozilla/5.0"}), timeout=25, context=ctx).read().decode("utf-8").strip()
        if cevap2:
            v["son_cevap"][uid] = cevap2
            kaydet()
            return cevap2
    except Exception:
        pass
    return "AI sunucusu su an yogun, tekrar deneyin."

def tg_api(m, p):
    try:
        req = urllib.request.Request(f"{API}/{m}", json.dumps(p).encode("utf-8"), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=15, context=ctx).read().decode("utf-8"))
    except Exception:
        return {}

def tg_bot_loop():
    if not BOT_TOKEN or "BURAYA" in BOT_TOKEN:
        return
    tg_api("deleteWebhook", {"drop_pending_updates": False})
    off = v.get("off", 0)
    while True:
        try:
            res = tg_api("getUpdates", {"offset": off, "timeout": 20})
            if res.get("ok"):
                for u in res.get("result", []):
                    off = u["update_id"] + 1
                    v["off"] = off
                    msg = u.get("message", {})
                    cid = msg.get("chat", {}).get("id")
                    uid = str(msg.get("from", {}).get("id", ""))
                    txt = msg.get("text", "").strip()
                    if not cid or not txt:
                        continue
                    if txt == "/start":
                        tg_api("sendMessage", {"chat_id": cid, "text": f"🔴 XENON-V10 AKTIF!\nID: {uid}\nDurum: {kalan_metin(uid)}\nXP: {v['xp'].get(uid,0)}"})
                    elif txt == SAHIP_SIFRE:
                        if uid not in v["sahipler"]:
                            v["sahipler"].append(uid)
                        kaydet()
                        tg_api("sendMessage", {"chat_id": cid, "text": "👑 Kurucu yetkisi verildi!"})
                    elif txt.upper() in v["keys"]:
                        sn = v["keys"].pop(txt.upper())
                        vip_ekle(uid, sn)
                        tg_api("sendMessage", {"chat_id": cid, "text": f"✅ Key aktif! {kalan_metin(uid)}"})
                    else:
                        v["xp"][uid] = v["xp"].get(uid, 0) + 5
                        c = ai_sor(uid, txt)
                        tg_api("sendMessage", {"chat_id": cid, "text": c[:4000]})
        except Exception:
            time.sleep(3)

HTML_PART1 = (
    "\x3c!DOCTYPE html\x3e\x3chtml lang='tr'\x3e\x3chead\x3e\x3cmeta charset='UTF-8'\x3e"
    "\x3cmeta name='viewport' content='width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no'\x3e"
    "\x3ctitle\x3eXENON PRO // CYBER-OS\x3c/title\x3e\x3cstyle\x3e"
    ":root{--bg:#050505;--p:#0d0d10;--i:#141419;--r:#ff003c;--g:rgba(255,0,60,.35);--t:#e2e8f0;--d:#64748b;--b:#2a1017}"
    "*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}"
    "body{background:var(--bg);background-image:linear-gradient(rgba(255,0,60,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,0,60,.04) 1px,transparent 1px);background-size:22px 22px;color:var(--t);font-family:monospace;padding:10px}"
    ".w{max-width:640px;margin:auto}.top{background:var(--p);border:1px solid var(--r);box-shadow:0 0 15px var(--g);padding:14px;border-radius:6px;margin-bottom:10px;display:flex;justify-content:space-between;align-items:center}"
    ".logo{font-size:16px;font-weight:bold;color:#fff}.sub{font-size:10px;color:var(--r)}"
    ".hud{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:10px}"
    ".hb{background:var(--p);border:1px solid var(--b);border-left:3px solid var(--r);padding:8px;border-radius:4px;text-align:center}"
    ".hl{font-size:9px;color:var(--d)}.hv{font-size:11px;font-weight:bold;color:#fff;margin-top:2px}"
    ".nav{display:grid;grid-template-columns:repeat(5,1fr);gap:4px;margin-bottom:10px}"
    ".tb{background:var(--p);border:1px solid var(--b);color:var(--d);padding:10px 2px;font-family:inherit;font-size:10px;font-weight:bold;border-radius:4px;cursor:pointer}"
    ".tb.on{background:rgba(255,0,60,.2);border-color:var(--r);color:#fff;box-shadow:0 0 8px var(--g)}"
    ".sec{display:none}.sec.on{display:block}.c{background:var(--p);border:1px solid var(--b);border-radius:6px;padding:12px;margin-bottom:10px}"
    ".ch{font-size:12px;font-weight:bold;color:var(--r);border-bottom:1px solid var(--b);padding-bottom:6px;margin-bottom:10px}"
    "input,textarea,select{width:100%;background:var(--i);border:1px solid #38141e;color:#fff;padding:10px;border-radius:4px;font-family:inherit;font-size:13px;margin-bottom:8px}"
    ".btn{width:100%;background:linear-gradient(90deg,#990024,#ff003c);color:#fff;border:1px solid var(--r);padding:10px;font-family:inherit;font-size:12px;font-weight:bold;border-radius:4px;cursor:pointer;margin-bottom:6px}"
    ".btn2{width:100%;background:transparent;color:var(--r);border:1px solid var(--r);padding:9px;font-family:inherit;font-size:11px;font-weight:bold;border-radius:4px;cursor:pointer;margin-bottom:6px}"
    ".grid2{display:grid;grid-template-columns:1fr 1fr;gap:6px}"
    ".chat{height:240px;overflow-y:auto;background:#070709;border:1px solid var(--b);padding:10px;border-radius:4px;margin-bottom:8px;display:flex;flex-direction:column;gap:8px}"
    ".m-u{align-self:flex-end;background:#3a0814;border:1px solid var(--r);padding:8px 10px;border-radius:8px 8px 0 8px;max-width:85%;font-size:12px}"
    ".m-b{align-self:flex-start;background:#121216;border:1px solid #2d151c;padding:8px 10px;border-radius:8px 8px 8px 0;max-width:90%;font-size:12px;white-space:pre-wrap}"
    ".out{background:#000;border-left:3px solid var(--r);padding:9px;margin-top:6px;font-size:11px;word-break:break-all}"
    ".al{background:rgba(255,0,60,.25);border:1px solid var(--r);padding:8px;border-radius:4px;margin-bottom:10px;text-align:center;font-size:11px;display:none}"