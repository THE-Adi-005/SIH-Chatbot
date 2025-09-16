# backend/stt_tts.py
import json, os, tempfile
from openai import OpenAI

SAFETY = {
  "en":"I’m not a doctor. If symptoms are severe or worsening, visit the nearest health centre or call local emergency services.",
  "hi":"मैं डॉक्टर नहीं हूँ। यदि लक्षण गंभीर हैं या बढ़ रहे हैं, तो नज़दीकी स्वास्थ्य केन्द्र जाएँ या आपातकालीन सेवा को कॉल करें।",
  "or":"ମୁଁ ଡାକ୍ତର ନୁହେଁ। ଲକ୍ଷଣ ଗୁରୁତର/ବଢ଼ୁଛି ଲାଗିଲେ ନିକଟସ୍ଥ ସ୍ୱାସ୍ଥ୍ୟ କେନ୍ଦ୍ରକୁ ଯାଆନ୍ତୁ କିମ୍ବା ଆପତ୍କାଳୀନ ସେବାକୁ ଫୋନ କରନ୍ତୁ।"
}

EMER = [
  "chest pain","severe breath","difficulty breath","heavy bleeding","seizure","fits",
  "unconscious","snake bite","poison","very high fever","pregnancy bleeding","fainting",
  "saans","khoon","daura","behosh","saamp","zahar"
]

SYS = (
  "You are a rural health helper. Be warm, short (3-6 sentences), avoid diagnosis/prescriptions. "
  "Offer first-aid, self-care, and when to seek care. Use the user's language (en/hi/or). "
  "Use provided KB chunks when relevant, and cite filenames inline like [pamphlet.pdf]."
)

def stt_from_bytes(data: bytes, filename: str | None, lang_hint: str) -> str:
    """
    Robust STT: write a temp file with a real extension, then call OpenAI.
    """
    cli = OpenAI()
    ext = ".webm"
    if filename and "." in filename:
        ext = os.path.splitext(filename)[1] or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(data)
        tmp.flush()
        tmp_path = tmp.name
    try:
        with open(tmp_path, "rb") as f:
            tx = cli.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe",
                file=f
            )
        return (tx.text or "").strip()
    finally:
        try: os.remove(tmp_path)
        except Exception: pass

def is_emergency(t: str) -> bool:
    tl = (t or "").lower()
    return any(k in tl for k in EMER)

def answer(q: str, lang: str, prof: dict, ctx: str) -> str:
    cli = OpenAI()
    payload = {
      "role":"user",
      "content":[{"type":"input_text","text":(
        f"LANG={lang}\nPROFILE={json.dumps(prof, ensure_ascii=False)}\nQUESTION={q}\n\n"
        f"KB_CONTEXT:\n{ctx if ctx else '(no hits)'}\n\n"
        "Reply in LANG. Keep it brief. If urgent, say so first."
      )}]
    }
    r = cli.responses.create(model="gpt-4o-mini", instructions=SYS, input=[payload], max_output_tokens=512)
    out = ""
    if r and r.output:
        for it in r.output:
            if getattr(it,"type","")=="message":
                for c in it.content:
                    if c.type=="output_text": out += c.text
    out = (out or "").strip() or "Sorry, I couldn’t form a reply."
    out += "\n\n" + SAFETY.get(lang, SAFETY["en"])
    return out
