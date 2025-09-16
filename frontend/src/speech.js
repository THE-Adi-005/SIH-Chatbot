import { tts } from "./api.js";

export async function speak(text, lang = "en", audioRef) {
  const langMap = { en: "en-US", hi: "hi-IN", or: "or-IN" };
  const ll = langMap[lang] || "en-US";

  // Try server TTS
  if (audioRef?.current) {
    try {
      const url = await tts({ text, lang });
      await playAudio(audioRef.current, url);
      return;
    } catch (_) { /* fallback */ }
  }
  // Fallback: browser speech
  await speakWithWebAPI(text, ll);
}

function playAudio(el, url) {
  return new Promise((resolve, reject) => {
    el.src = url;
    el.onended = () => resolve();
    el.onerror = (e) => reject(e);
    el.play().catch(reject);
  });
}

function speakWithWebAPI(text, langTag) {
  return new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = langTag;
    const pick = () => {
      const voices = window.speechSynthesis.getVoices() || [];
      const v = voices.find(v => v.lang === langTag) || voices.find(v => v.lang?.startsWith(langTag.split('-')[0]));
      if (v) u.voice = v;
    };
    if (window.speechSynthesis.getVoices().length === 0) {
      window.speechSynthesis.onvoiceschanged = pick;
    } else pick();
    u.onend = resolve;
    window.speechSynthesis.speak(u);
  });
}
