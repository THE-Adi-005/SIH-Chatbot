# backend/store.py
import sqlite3, os, re

DB = os.path.join(os.path.dirname(__file__), "..", "bot.db")

def init_db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS profile(
        id TEXT PRIMARY KEY,
        name TEXT, age INTEGER, gender TEXT, status TEXT, lang TEXT
    )""")
    con.commit(); con.close()

def save_profile(pid, name=None, age=None, gender=None, status=None, lang=None):
    con = sqlite3.connect(DB)
    con.execute("INSERT OR IGNORE INTO profile(id,name,age,gender,status,lang) VALUES(?,?,?,?,?,?)",
                (pid, "", None, "", "", "auto"))
    fields = {"name": name, "age": age, "gender": gender, "status": status, "lang": lang}
    sets, vals = [], []
    for k,v in fields.items():
        if v is not None and v != "":
            sets.append(f"{k}=?"); vals.append(v)
    if sets:
        vals.append(pid)
        con.execute(f"UPDATE profile SET {', '.join(sets)} WHERE id=?", vals)
    con.commit(); con.close()

def load_profile(pid):
    con = sqlite3.connect(DB)
    cur = con.execute("SELECT id,name,age,gender,status,lang FROM profile WHERE id=?", (pid,))
    row = cur.fetchone(); con.close()
    if not row: return {}
    k = ["id","name","age","gender","status","lang"]
    return dict(zip(k,row))

FIELDS_ORDER = ["name","age","gender","status","lang"]

def next_missing_field(p):
    p = p or {}
    for f in FIELDS_ORDER:
        v = (p.get(f) or "").strip() if isinstance(p.get(f), str) else p.get(f)
        if not v:
            return f
    return None

def parse_fields(text:str):
    t = text.strip()
    out = {}
    m = re.search(r"(?:my name is|name is|i am|i'm)\s+([A-Za-z][A-Za-z\s]{1,30})", t, re.I)
    if m: out["name"] = m.group(1).strip()
    m = re.search(r"(\d{1,2})\s*(?:years?|yrs?)?", t, re.I)
    if m:
        age = int(m.group(1))
        if 0 < age < 120: out["age"] = age
    if re.search(r"\b(female|woman|girl)\b", t, re.I): out["gender"]="female"
    elif re.search(r"\b(male|man|boy)\b", t, re.I): out["gender"]="male"
    elif re.search(r"\b(other|nonbinary|trans)\b", t, re.I): out["gender"]="other"
    if re.search(r"\bpregnan", t, re.I): out["status"]="pregnant"
    elif re.search(r"\bfit|healthy\b", t, re.I): out["status"]="medically fit"
    if re.search(r"\benglish\b", t, re.I): out["lang"]="en"
    elif re.search(r"\bhindi\b|\bहिंदी\b", t, re.I): out["lang"]="hi"
    elif re.search(r"\bodia\b|\boriya\b|\bଓଡ଼ିଆ\b", t, re.I): out["lang"]="or"
    return out
