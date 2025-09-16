# backend/main.py
import io, logging, os
from fastapi import FastAPI, UploadFile, Form, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from dotenv import load_dotenv
from openai import OpenAI

from store import init_db, save_profile, load_profile, next_missing_field, parse_fields
from rag import ingest, search, pack
from stt_tts import stt_from_bytes, is_emergency, answer

load_dotenv()
log = logging.getLogger("uvicorn.error")

app = FastAPI(title="Rural Voice RAG")

# Allow localhost & 127.0.0.1 (Vite dev)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1):5173",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Handle preflight explicitly (helps with streaming)
@app.options("/{rest_of_path:path}")
def preflight(rest_of_path: str):
    return Response(status_code=204)

init_db()

@app.get("/health")
def health():
    return {"ok": True}

# ---------- Manual profile save (form modal) ----------
@app.post("/api/profile")
async def api_profile(
    session_id: str = Form(...),
    name: str = Form(""),
    age: int | None = Form(None),
    gender: str = Form(""),
    status: str = Form(""),
    lang: str = Form("auto")
):
    save_profile(session_id, name, age, gender, status, lang)
    return {"ok": True}

# ---------- Ingest PDFs/TXT ----------
@app.post("/api/ingest")
async def api_ingest(files: list[UploadFile] = File(...)):
    kb = os.path.join(os.path.dirname(__file__), "..", "kb")
    os.makedirs(kb, exist_ok=True)
    for f in files:
        with open(os.path.join(kb, f.filename), "wb") as w:
            w.write(await f.read())
    msg = ingest()
    return {"status": msg}

# ---------- Voice/Text: onboarding + Q&A ----------
@app.post("/api/ask")
async def api_ask(
    session_id: str = Form(...),
    lang: str = Form("auto"),
    text: str = Form(""),
    audio: UploadFile | None = File(None)
):
    prof = load_profile(session_id)
    if not prof:
        save_profile(session_id, lang=lang)
        prof = load_profile(session_id)

    q = (text or "").strip()

    # ----------- AUDIO -> TEXT (robust) -----------
    if not q and audio:
        data = await audio.read()
        q = stt_from_bytes(data, getattr(audio, "filename", "q.webm"), lang)

    # If still nothing, ask to repeat in user's language
    if not q:
        L = prof.get("lang") if prof.get("lang") and prof.get("lang")!="auto" else "en"
        please_repeat = {
          "en":"Sorry, I didn’t catch that. Please say it again after the beep.",
          "hi":"माफ़ कीजिए, मैं सुन नहीं पाया। बीप के बाद दोबारा बोलें।",
          "or":"ଦୟାକରି ପୁଣି କହନ୍ତୁ। ବିପ୍ ପରେ ଆରମ୍ଭ କରନ୍ତୁ।"
        }
        return {"text": please_repeat.get(L, please_repeat["en"]), "lang": L, "stage": "retry"}

    # ----------- Try to parse profile fields -----------
    if q:
        parsed = parse_fields(q)
        if parsed:
            save_profile(session_id, **parsed)
            prof = load_profile(session_id)

    # ----------- Onboarding if something missing -----------
    missing = next_missing_field(prof)
    if missing:
        prompts = {
            "name":  {"en":"What is your name?","hi":"आपका नाम क्या है?","or":"ଆପଣଙ୍କ ନାମ କଣ?"},
            "age":   {"en":"How old are you (in years)?","hi":"आपकी उम्र कितनी है (सालों में)?","or":"ଆପଣଙ୍କ ବୟସ କେତେ (ବର୍ଷରେ)?"},
            "gender":{"en":"What is your gender? (male, female, other)","hi":"आपका लिंग क्या है? (male, female, other)","or":"ଆପଣଙ୍କ ଲିଙ୍ଗ? (male, female, other)"},
            "status":{"en":"Describe your current medical condition (e.g., medically fit, pregnant).","hi":"अपनी वर्तमान स्थिति बताएँ (जैसे medically fit, pregnant)।","or":"ଆପଣଙ୍କ ବର୍ତ୍ତମାନ ସ୍ୱାସ୍ଥ୍ୟ ସ୍ଥିତି କହନ୍ତୁ (ଯେପରି medically fit, pregnant)।"},
            "lang":  {"en":"Which language should I speak? English, Hindi, or Odia?","hi":"मैं किस भाषा में बोलूँ? English, Hindi या Odia?","or":"ମୁଁ କେଉଁ ଭାଷାରେ କହିବି? English, Hindi କିମ୍ବା Odia?"}
        }
        L = prof.get("lang") if prof.get("lang") and prof.get("lang")!="auto" else "en"
        prompt = prompts[missing].get(L, prompts[missing]["en"])
        return {"text": prompt, "lang": L, "stage": "onboarding"}

    # ----------- Profile complete → handle query -----------
    L = prof.get("lang") if prof.get("lang") and prof.get("lang")!="auto" else "en"

    if is_emergency(q):
        emp = {"en":"This sounds serious. Go to the nearest health centre immediately or call local emergency services.",
               "hi":"यह गंभीर है। तुरंत नज़दीकी स्वास्थ्य केन्द्र जाएँ या आपातकालीन सेवा को कॉल करें।",
               "or":"ଏହା ଗୁରୁତର। ତୁର୍କମାନେ ନିକଟସ୍ଥ କେନ୍ଦ୍ରକୁ ଯାଆନ୍ତୁ କିମ୍ବା ଆପାତକାଳୀନ ସେବାକୁ ଫୋନ କରନ୍ତୁ।"}
        return {"text": emp[L], "lang": L}

    # If user just finished onboarding and said nothing else, ask for symptom
    if q.lower() in {"done","that’s it","thats it"}:
        ask_symptom = {"en":"Tell me your health problem.","hi":"अपनी समस्या बताएँ।","or":"ଆପଣଙ୍କ ସମସ୍ୟା କୁହନ୍ତୁ।"}
        return {"text": ask_symptom[L], "lang": L}

    hits = search(q, k=6)
    ctx  = pack(hits)
    pf   = {"name": prof.get("name",""), "age": prof.get("age",""),
            "gender": prof.get("gender",""), "status": prof.get("status",""), "lang": L}
    out = answer(q, L, pf, ctx)
    return {"text": out, "lang": L, "stage": "answer"}

# ---------- TTS (robust + CORS on error) ----------
@app.post("/api/tts")
async def api_tts(text: str = Form(...), lang: str = Form("en")):
    cli = OpenAI()
    try:
        with cli.audio.speech.with_streaming_response.create(
            model="gpt-4o-mini-tts",
            voice="alloy",
            input=text,
            instructions="speak slowly, warm helper"
        ) as resp:
            buf = io.BytesIO()
            for chunk in resp.iter_bytes():
                buf.write(chunk)
            buf.seek(0)
            return StreamingResponse(buf, media_type="audio/mpeg")
    except Exception as e_stream:
        log.warning(f"TTS streaming failed, retrying non-streaming: {e_stream}")
        try:
            speech = cli.audio.speech.create(
                model="gpt-4o-mini-tts",
                voice="alloy",
                input=text,
                instructions="speak slowly, warm helper"
            )
            data = speech.read()
            return StreamingResponse(io.BytesIO(data), media_type="audio/mpeg")
        except Exception as e_non:
            log.exception("TTS error")
            return Response(
                content=f"TTS error: {e_non}",
                media_type="text/plain",
                status_code=500,
                headers={"Access-Control-Allow-Origin": "http://localhost:5173"}
            )
