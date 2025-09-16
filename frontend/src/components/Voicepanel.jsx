import { useRef, useState } from "react";
import { ask } from "../api.js";
import { speak } from "../speech.js";

const SILENCE_MS = 1200; // stop ~1.2s after last voice activity
const THRESH = 0.02;     // mic level threshold

export default function Voicepanel({ sid, lang, onMessage }){
  const [recOn, setRecOn] = useState(false);
  const [q, setQ] = useState("");
  const [live, setLive] = useState("");
  const audioRef = useRef(null);
  const recogRef = useRef(null);
  const mrRef = useRef(null);
  const streamRef = useRef(null);

  function startRecognition(){
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    const r = new SR();
    r.lang = ({en:"en-US", hi:"hi-IN", or:"or-IN"}[lang] || "en-US");
    r.interimResults = true;
    r.continuous = true;
    r.onresult = (e) => {
      let txt = "";
      for(let i=e.resultIndex;i<e.results.length;i++){
        txt += e.results[i][0].transcript + " ";
      }
      setLive(txt.trim());
    };
    r.start();
    return r;
  }

  async function start(){
    // 1) Get the next question/greeting and speak it
    const prompt = await ask({ sessionId: sid, lang, text: "" });
    onMessage && onMessage("", prompt.text);
    await speak(prompt.text, prompt.lang || lang || "en", audioRef);

    // 2) Record with VAD (silence auto-stop) + live transcript
    const s = await navigator.mediaDevices.getUserMedia({ audio: { noiseSuppression:true, echoCancellation:true } });
    streamRef.current = s;

    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = ctx.createMediaStreamSource(s);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024; src.connect(analyser);
    const buf = new Uint8Array(analyser.frequencyBinCount);

    const mr = new MediaRecorder(s);
    const chunks = [];
    mr.ondataavailable = e => chunks.push(e.data);
    mr.onstop = async ()=>{
      recogRef.current?.stop?.(); setLive("");
      ctx.close();

      const type = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" :
                   (MediaRecorder.isTypeSupported("audio/mp4") ? "audio/mp4" : "audio/webm");
      const ext = type === "audio/mp4" ? "m4a" : "webm";
      const blob = new Blob(chunks, { type });
      const file = new File([blob], `q.${ext}`, { type });

      const userShown = live || "(voice)";
      const r = await ask({ sessionId: sid, lang, text: "", audioBlob: file });
      onMessage && onMessage(userShown, r.text);
      await speak(r.text, r.lang || lang || "en", audioRef);

      s.getTracks().forEach(t=>t.stop());
      setRecOn(false);
    };

    // VAD loop
    let lastTalk = Date.now(), liveFlag = true;
    (function loop(){
      if(!liveFlag) return;
      analyser.getByteTimeDomainData(buf);
      let level = 0;
      for (let i=0;i<buf.length;i++){
        const v = (buf[i]-128)/128;
        if (Math.abs(v) > level) level = Math.abs(v);
      }
      if (level > THRESH) lastTalk = Date.now();
      if (Date.now() - lastTalk > SILENCE_MS && mr.state === "recording"){
        mr.stop(); liveFlag = false;
      } else {
        requestAnimationFrame(loop);
      }
    })();

    mr.start(); mrRef.current = mr; setRecOn(true);
    recogRef.current = startRecognition();

    // Hard cap safety
    setTimeout(()=>{ if (mr.state === "recording") { mr.stop(); } }, 20000);
  }

  function stop(){
    try { mrRef.current?.state==="recording" && mrRef.current.stop(); } catch {}
    try { recogRef.current?.stop?.(); } catch {}
    try { streamRef.current?.getTracks().forEach(t=>t.stop()); } catch {}
    setRecOn(false);
  }

  async function sendText(){
    const r = await ask({ sessionId: sid, lang, text: q });
    onMessage && onMessage(q, r.text);
    await speak(r.text, r.lang || lang || "en", audioRef);
    setQ("");
  }

  return (
    <>
      <div className="controls">
        {!recOn ? <button className="button" onClick={start}>🎙️ Speak</button>
                 : <button className="button" onClick={stop}>⏹ Stop</button>}
        <input className="input" placeholder="or type here" value={q} onChange={e=>setQ(e.target.value)}/>
        <button className="button primary" onClick={sendText}>Send</button>
      </div>
      {recOn && live && <div className="msg user"><div className="bubble">{live}</div></div>}
      <audio ref={audioRef} hidden />
    </>
  );
}
