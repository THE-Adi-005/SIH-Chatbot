# backend/rag.py
import os, re
from pathlib import Path
from typing import List, Dict
from pypdf import PdfReader
import chromadb
from chromadb.config import Settings
from openai import OpenAI

VPATH = os.path.join(os.path.dirname(__file__), "..", "vstore")
KBDIR = os.path.join(os.path.dirname(__file__), "..", "kb")

def _client():
    Path(VPATH).mkdir(parents=True, exist_ok=True)
    c = chromadb.PersistentClient(path=VPATH, settings=Settings(allow_reset=False))
    return c.get_or_create_collection("kb", metadata={"hnsw:space":"cosine"})

def _extract_text(p: Path) -> str:
    if p.suffix.lower()==".pdf":
        txt=[]
        try:
            r = PdfReader(str(p))
            for pg in r.pages: txt.append(pg.extract_text() or "")
        except Exception: pass
        return "\n".join(txt)
    if p.suffix.lower()==".txt":
        return p.read_text(encoding="utf-8", errors="ignore")
    return ""

def _chunks(s: str, size=1200, overlap=250) -> List[str]:
    s = re.sub(r"\s+"," ", s).strip()
    out=[]; i=0
    while i < len(s):
        j = min(i+size, len(s))
        out.append(s[i:j]); i = j - overlap; 
        if i < 0: i = 0
    return out

def _embed(texts: List[str]) -> List[List[float]]:
    cli = OpenAI()
    r = cli.embeddings.create(model="text-embedding-3-small", input=texts)
    return [d.embedding for d in r.data]

def ingest() -> str:
    coll = _client()
    files = [p for p in Path(KBDIR).glob("*") if p.suffix.lower() in (".pdf",".txt")]
    added=0
    for f in files:
        raw = _extract_text(f)
        if not raw or len(raw)<50: continue
        ch = _chunks(raw)
        ids = [f"{f.name}-{i}" for i in range(len(ch))]
        em = _embed(ch)
        coll.add(ids=ids, documents=ch, embeddings=em, metadatas=[{"source":f.name}]*len(ch))
        added += len(ch)
    return f"Ingested {len(files)} files → {added} chunks."

def search(q: str, k=6) -> List[Dict]:
    coll = _client()
    qvec = _embed([q])[0]
    res = coll.query(query_embeddings=[qvec], n_results=k, include=["documents","metadatas","distances"])
    hits=[]
    if res and res.get("documents"):
        for t, m, d in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            hits.append({"text":t, "source":m.get("source","kb"), "score":float(d)})
    return hits

def pack(hits: List[Dict], limit=2800) -> str:
    buf=[]; used=0
    for h in hits:
        part = f"[{h['source']}]\n{h['text']}\n"
        if used + len(part) > limit: break
        buf.append(part); used += len(part)
    return "\n---\n".join(buf)
