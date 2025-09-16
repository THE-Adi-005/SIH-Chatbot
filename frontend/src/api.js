import axios from "axios";
const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";
const API = axios.create({ baseURL: API_BASE });

export async function saveProfile(p){
  const fd = new FormData();
  Object.entries(p).forEach(([k,v])=>fd.append(k, v ?? ""));
  return API.post("/api/profile", fd);
}
export async function ask({ sessionId, lang, text, audioBlob }){
  const fd = new FormData();
  fd.append("session_id", sessionId);
  fd.append("lang", lang || "auto");
  fd.append("text", text || "");
  if(audioBlob) fd.append("audio", audioBlob);
  const r = await API.post("/api/ask", fd);
  return r.data;
}
export async function tts({ text, lang }){
  const fd = new FormData();
  fd.append("text", text);
  fd.append("lang", lang || "en");
  const r = await API.post("/api/tts", fd, { responseType: "blob" });
  return URL.createObjectURL(r.data);
}
export async function ingest(files){
  const fd = new FormData();
  for(const f of files) fd.append("files", f, f.name);
  const r = await API.post("/api/ingest", fd);
  return r.data;
}
